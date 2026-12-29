# -*- coding: utf-8 -*-
"""
LAK Live Camera Engine (ON/OFF Streaming + Real OpenCV Edge Detection Overlay)
Supports:
  1. Luckfox RV1106 Hardware ISP RTSP Stream (`rtsp://172.32.0.93/live/0` via `rkipc`)
  2. Raspberry Pi 3 / Remote Board HTTP Snapshot / MJPEG (`http://<ip>:8090/snapshot.jpg` or `/stream.mjpg`)
  3. Local USB UVC / OTG Camera (`USB Cam #0`, `USB Cam #1` via OpenCV DirectShow / V4L2)
  4. High-Detail Optical Digital-Twin Simulation Feed (renders realistic wood/plastic template on matte bed
     under current `(X, Y)` gantry coordinates, Ring-LED illumination & real OpenCV contour edge detection!)
"""

import os
import sys
import time
import math
import socket
import threading
import urllib.parse
import urllib.request
from typing import Optional, Dict, Any, Tuple, List

import numpy as np

try:
    import cv2
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from .lak_config import LAKMachineConfig, LAK_EXPORT_DIR


class LAKLiveCameraManager:
    """
    Thread-safe ON/OFF camera streamer for LAK Studio.
    When OFF (`enabled=False`), closes all sockets/devices so CPU and network usage stay at 0%.
    When ON (`enabled=True`), streams frames at ~20-25 FPS with optional real-time contour edge overlay.
    """

    def __init__(self, cfg: LAKMachineConfig, gantry, scanner):
        self.cfg = cfg
        self.gantry = gantry
        self.scanner = scanner

        self._lock = threading.RLock()
        self.enabled: bool = False
        self._stop_evt = threading.Event()
        self._worker: Optional[threading.Thread] = None

        # Live runtime state
        self.active_backend_label: str = "TẮT (OFF)"
        self.is_real_hardware_feed: bool = False
        self.last_error: str = ""
        self.fps: float = 0.0
        self.frame_seq: int = 0
        self._latest_rgb: Optional[np.ndarray] = None
        self._latest_edge_info: Dict[str, Any] = {
            "edge_locked": False,
            "nearest_dist_mm": 999.0,
            "nearest_offset_mm": [0.0, 0.0],
            "contour_px_count": 0,
        }

        # Pre-built procedural grain noise for realistic optical digital-twin simulation
        rng = np.random.default_rng(1106)
        self._sim_noise = rng.integers(-10, 11, size=(480, 640, 1), dtype=np.int16)

    # --------------------------------------------------------------------------
    # PUBLIC ON / OFF & CONFIGURATION API
    # --------------------------------------------------------------------------
    def set_enabled(self, turn_on: bool) -> Dict[str, Any]:
        want = bool(turn_on)
        with self._lock:
            if want == self.enabled and (not want or (self._worker and self._worker.is_alive())):
                return self.get_status()
            self.enabled = want

        if want:
            self._start_worker()
            self.gantry.log(
                f"[CAMERA] Đã BẬT Xem Camera ({self.cfg.camera_source_mode} | URL={self.cfg.get_effective_camera_url()})."
            )
        else:
            self._stop_worker()
            self.gantry.log("[CAMERA] Đã TẮT Xem Camera (giải phóng luồng video).")
        return self.get_status()

    def toggle(self) -> Dict[str, Any]:
        return self.set_enabled(not self.enabled)

    def reconnect(self) -> Dict[str, Any]:
        if self.enabled:
            self._stop_worker()
            self.enabled = True
            self._start_worker()
            self.gantry.log(f"[CAMERA] Đang kết nối lại nguồn camera: {self.cfg.get_effective_camera_url()}...")
        return self.get_status()

    def update_camera_options(
        self,
        source_mode: Optional[str] = None,
        camera_url: Optional[str] = None,
        usb_index: Optional[int] = None,
        show_edge_overlay: Optional[bool] = None,
        show_reticle: Optional[bool] = None,
        flip_h: Optional[bool] = None,
        flip_v: Optional[bool] = None,
    ) -> Dict[str, Any]:
        need_reopen = False
        with self._lock:
            if source_mode is not None and source_mode != self.cfg.camera_source_mode:
                self.cfg.camera_source_mode = str(source_mode)
                need_reopen = True
            if camera_url is not None and camera_url.strip() != self.cfg.camera_url:
                self.cfg.camera_url = camera_url.strip()
                need_reopen = True
            if usb_index is not None and int(usb_index) != self.cfg.camera_usb_index:
                self.cfg.camera_usb_index = int(usb_index)
                need_reopen = True
            if show_edge_overlay is not None:
                self.cfg.camera_edge_overlay = bool(show_edge_overlay)
            if show_reticle is not None:
                self.cfg.camera_reticle = bool(show_reticle)
            if flip_h is not None:
                self.cfg.camera_flip_h = bool(flip_h)
            if flip_v is not None:
                self.cfg.camera_flip_v = bool(flip_v)
            self.cfg.save()

        if need_reopen and self.enabled:
            self.reconnect()
        return self.get_status()

    def save_snapshot_png(self) -> str:
        """Saves the current annotated live camera frame to `lak_exports/cam_snapshots/`."""
        frame = self.get_latest_rgb_frame()
        if frame is None:
            raise RuntimeError("Chưa có khung hình camera! Hãy bật '📷 Xem Cam' trước khi chụp.")
        snap_dir = os.path.join(LAK_EXPORT_DIR, "cam_snapshots")
        os.makedirs(snap_dir, exist_ok=True)
        chip_tag = "RV1106" if self.cfg.controller_chip == "luckfox_rv1106" else "PI3"
        ts = time.strftime("%Y%m%d_%H%M%S")
        mx, my = self.gantry.mpos_mm
        out_path = os.path.join(snap_dir, f"LAK_CAM_{chip_tag}_X{mx:.0f}_Y{my:.0f}_{ts}.png")
        if HAS_PIL:
            Image.fromarray(frame).save(out_path)
        elif HAS_CV2:
            cv2.imwrite(out_path, cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
        else:
            raise RuntimeError("Thiếu thư viện PIL/OpenCV để lưu ảnh PNG.")
        self.gantry.log(f"[CAMERA] Đã chụp & lưu ảnh kiểm tra tiêu cự: {out_path}")
        return out_path

    def get_latest_rgb_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            return None if self._latest_rgb is None else self._latest_rgb.copy()

    def get_latest_jpeg_bytes(self, quality: int = 80) -> Optional[bytes]:
        frame = self.get_latest_rgb_frame()
        if frame is None:
            return None
        if HAS_CV2:
            ok, buf = cv2.imencode(".jpg", cv2.cvtColor(frame, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), quality])
            if ok:
                return buf.tobytes()
        if HAS_PIL:
            import io
            bio = io.BytesIO()
            Image.fromarray(frame).save(bio, format="JPEG", quality=quality)
            return bio.getvalue()
        return None

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "source_mode": self.cfg.camera_source_mode,
                "effective_url": self.cfg.get_effective_camera_url(),
                "usb_index": self.cfg.camera_usb_index,
                "active_backend": self.active_backend_label,
                "is_real_hardware": self.is_real_hardware_feed,
                "fps": round(self.fps, 1),
                "frame_seq": self.frame_seq,
                "last_error": self.last_error,
                "edge_overlay": self.cfg.camera_edge_overlay,
                "reticle": self.cfg.camera_reticle,
                "flip_h": self.cfg.camera_flip_h,
                "flip_v": self.cfg.camera_flip_v,
                "edge_info": dict(self._latest_edge_info),
            }

    # --------------------------------------------------------------------------
    # BACKGROUND STREAM WORKER
    # --------------------------------------------------------------------------
    def _start_worker(self) -> None:
        self._stop_evt.clear()
        self._worker = threading.Thread(target=self._capture_loop, daemon=True)
        self._worker.start()

    def _stop_worker(self) -> None:
        self._stop_evt.set()
        w = self._worker
        if w and w.is_alive() and threading.current_thread() is not w:
            w.join(timeout=1.2)
        with self._lock:
            self.enabled = False
            self.fps = 0.0
            self.active_backend_label = "TẮT (OFF)"
            self.is_real_hardware_feed = False
            self._latest_rgb = None

    @staticmethod
    def _is_url_port_reachable(url: str, timeout: float = 0.25) -> bool:
        """Fast 250ms TCP reachability pre-check so FFmpeg VideoCapture never hangs 20s when board is unplugged."""
        try:
            parsed = urllib.parse.urlparse(url)
            host = parsed.hostname
            if not host:
                return False
            port = parsed.port
            if port is None:
                if parsed.scheme == "rtsp":
                    port = 554
                elif parsed.scheme == "https":
                    port = 443
                else:
                    port = 80
            with socket.create_connection((host, int(port)), timeout=timeout):
                return True
        except OSError:
            return False

    def _open_cv2_source(self, mode: str) -> Tuple[Optional[Any], str, bool]:
        """Attempts to open real OpenCV VideoCapture according to selected `source_mode` without blocking."""
        if not HAS_CV2 or mode == "sim":
            return None, "MÔ PHỎNG QUANG HỌC (DIGITAL TWIN)", False

        # Low-latency TCP FFmpeg options for artifact-free Luckfox RV1106 `rkipc` HEVC/H.264 RTSP over WiFi/LAN
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|fflags;nobuffer|flags;low_delay|stimeout;1500000"

        eff_url = self.cfg.get_effective_camera_url()

        if mode in ("rtsp_or_http", "auto"):
            if eff_url.startswith(("rtsp://", "http://", "https://")):
                if not self._is_url_port_reachable(eff_url, timeout=0.25):
                    return None, f"MÔ PHỎNG (Chưa kết nối bo {eff_url})", False
                if not eff_url.endswith(".jpg"):
                    try:
                        cap = cv2.VideoCapture(eff_url, cv2.CAP_FFMPEG)
                        if cap is not None and cap.isOpened():
                            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                            ok, frm = cap.read()
                            if ok and frm is not None and frm.size > 0:
                                tag = "LIVE RTSP (Luckfox RV1106 rkipc)" if eff_url.startswith("rtsp://") else "LIVE HTTP STREAM (Pi/Board)"
                                return cap, tag, True
                        if cap is not None:
                            cap.release()
                    except Exception as exc:
                        with self._lock:
                            self.last_error = f"Không mở được stream {eff_url}: {exc}"
                else:
                    return None, f"ĐANG ĐỌC HTTP SNAPSHOT ({eff_url})", False

            return None, f"MÔ PHỎNG (Chờ tín hiệu {eff_url})", False

        if mode == "usb_uvc":
            idx = int(self.cfg.camera_usb_index)
            try:
                api_pref = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
                cap = cv2.VideoCapture(idx, api_pref)
                if cap is not None and cap.isOpened():
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, max(640, self.cfg.cam_w))
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, max(360, self.cfg.cam_h))
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    ok, frm = cap.read()
                    if ok and frm is not None and frm.size > 0:
                        return cap, f"LIVE USB UVC CAM #{idx}", True
                if cap is not None:
                    cap.release()
            except Exception as exc:
                with self._lock:
                    self.last_error = f"Không tìm thấy USB Cam #{idx}: {exc}"

            return None, f"KHÔNG THẤY USB CAM #{idx} -> Tạm hiện Mô Phỏng", False

        return None, "MÔ PHỎNG QUANG HỌC (Chưa cắm Cam thực)", False

    def _try_http_snapshot(self, url: str) -> Optional[np.ndarray]:
        """Fast single-frame HTTP `/snapshot.jpg` pull for lightweight embedded agents."""
        if not HAS_CV2 or not url.startswith(("http://", "https://")):
            return None
        snap_url = url if url.endswith(".jpg") else (url.rstrip("/") + "/snapshot.jpg")
        try:
            req = urllib.request.Request(snap_url, headers={"Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=0.45) as resp:
                raw = resp.read()
            arr = np.frombuffer(raw, dtype=np.uint8)
            bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if bgr is not None and bgr.size > 0:
                return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        except Exception:
            return None
        return None

    def _capture_loop(self) -> None:
        mode = self.cfg.camera_source_mode
        eff_url = self.cfg.get_effective_camera_url()
        cap, label, is_real = self._open_cv2_source(mode)

        with self._lock:
            self.active_backend_label = label
            self.is_real_hardware_feed = is_real
            if is_real:
                self.last_error = ""

        t_fps0 = time.perf_counter()
        frames_counted = 0
        last_retry_ts = time.perf_counter()

        try:
            while not self._stop_evt.is_set():
                t0 = time.perf_counter()
                rgb: Optional[np.ndarray] = None

                # 1) Read from open OpenCV VideoCapture if active
                if cap is not None:
                    ok, bgr = cap.read()
                    if ok and bgr is not None and bgr.size > 0:
                        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    else:
                        cap.release()
                        cap = None
                        is_real = False
                        with self._lock:
                            self.is_real_hardware_feed = False
                            self.active_backend_label = "MẤT TÍN HIỆU CAM -> Đang thử kết nối lại..."

                # 2) Or try HTTP snapshot endpoint if configured for HTTP board agent
                if rgb is None and mode in ("http_snapshot", "rtsp_or_http", "auto") and eff_url.startswith("http") and self._is_url_port_reachable(eff_url, timeout=0.15):
                    snap_rgb = self._try_http_snapshot(eff_url)
                    if snap_rgb is not None:
                        rgb = snap_rgb
                        if not is_real:
                            is_real = True
                            with self._lock:
                                self.is_real_hardware_feed = True
                                self.active_backend_label = f"LIVE HTTP SNAPSHOT ({eff_url})"

                # 3) Periodic auto-reconnect every 4.5s if user selected real camera mode but board wasn't ready yet
                if rgb is None and mode in ("rtsp_or_http", "usb_uvc") and (t0 - last_retry_ts >= 4.5):
                    last_retry_ts = t0
                    cap, label, is_real = self._open_cv2_source(mode)
                    with self._lock:
                        self.active_backend_label = label
                        self.is_real_hardware_feed = is_real

                # 4) Fallback to Optical Digital-Twin Camera Frame so view is ALWAYS responsive & clear
                if rgb is None:
                    rgb = self._render_simulated_optical_frame()

                # Apply user flip options
                if self.cfg.camera_flip_h:
                    rgb = np.ascontiguousarray(rgb[:, ::-1, :])
                if self.cfg.camera_flip_v:
                    rgb = np.ascontiguousarray(rgb[::-1, :, :])

                # Run real OpenCV contour edge detection + optical reticle overlay
                annotated, edge_info = self._annotate_frame(rgb, is_real)

                frames_counted += 1
                dt_fps = time.perf_counter() - t_fps0
                cur_fps = self.fps
                if dt_fps >= 0.5:
                    cur_fps = frames_counted / dt_fps
                    frames_counted = 0
                    t_fps0 = time.perf_counter()

                with self._lock:
                    self._latest_rgb = annotated
                    self._latest_edge_info = edge_info
                    self.fps = cur_fps
                    self.frame_seq += 1

                elapsed = time.perf_counter() - t0
                sleep_s = max(0.008, 0.042 - elapsed)
                self._stop_evt.wait(sleep_s)
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

    # --------------------------------------------------------------------------
    # REALISTIC DIGITAL-TWIN OPTICAL FRAME & REAL OPENCV CONTOUR OVERLAY
    # --------------------------------------------------------------------------
    def _render_simulated_optical_frame(self) -> np.ndarray:
        """
        Synthesizes a 640x480 (Pi 3 OV5647 4:3) or 640x360 (Luckfox RV1106 SC3336 16:9) downward camera image
        at the gantry's live `(mx, my)` coordinates, including matte green contrast bed, wood/plastic template
        surface texture, coaxial Ring-LED illumination, and subtle vignette!
        """
        W = max(320, min(640, int(self.cfg.cam_w)))
        H = max(240, min(480, int(self.cfg.cam_h)))
        snap = self.scanner.get_camera_viewport_snapshot()
        led_on = bool(snap["ring_led_on"])
        mat = snap["material"]
        fov_x, fov_y = float(snap["fov_mm"][0]), float(snap["fov_mm"][1])
        sx = W / max(1.0, fov_x)
        sy = H / max(1.0, fov_y)

        # Matte contrast cutting/scanning bed background
        bg_col = np.array([22, 58, 48] if led_on else [11, 26, 23], dtype=np.uint8)
        img = np.broadcast_to(bg_col, (H, W, 3)).copy()

        # Draw physical template polygon & inner holes using OpenCV (fast C++) or PIL
        if HAS_CV2 and len(snap["template_outer_local"]) >= 3:
            pts_o = np.array(
                [[int(round(W * 0.5 + dx * sx)), int(round(H * 0.5 - dy * sy))] for dx, dy in snap["template_outer_local"]],
                dtype=np.int32,
            )
            if mat == "plastic_light":
                tpl_col = (224, 238, 248) if led_on else (112, 126, 138)
            elif mat == "plastic_dark":
                tpl_col = (44, 52, 66) if led_on else (24, 28, 36)
            else:
                tpl_col = (196, 140, 82) if led_on else (104, 72, 42)

            mask = np.zeros((H, W), dtype=np.uint8)
            cv2.fillPoly(mask, [pts_o], 255)
            for hl in snap["template_holes_local"]:
                if len(hl) >= 3:
                    pts_h = np.array(
                        [[int(round(W * 0.5 + dx * sx)), int(round(H * 0.5 - dy * sy))] for dx, dy in hl],
                        dtype=np.int32,
                    )
                    cv2.fillPoly(mask, [pts_h], 0)

            img[mask > 0] = tpl_col
            if mat == "wood":
                # Subtle horizontal wood-grain bands inside template mask
                ys_grid = np.linspace(0, 18.0, H, dtype=np.float32)[:, None]
                grain = (np.sin(ys_grid * 3.2) * (11.0 if led_on else 5.0)).astype(np.int16)
                wood_layer = np.clip(img.astype(np.int16) + grain[:, :, None], 0, 255).astype(np.uint8)
                img = np.where(mask[:, :, None] > 0, wood_layer, img)

        # Add subtle sensor grain + coaxial Ring LED radial brightness falloff
        noise_crop = self._sim_noise[:H, :W, :]
        img16 = img.astype(np.int16) + (noise_crop if led_on else (noise_crop // 2))
        if led_on:
            yy = np.linspace(-1.0, 1.0, H, dtype=np.float32)[:, None]
            xx = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
            r2 = xx * xx + yy * yy
            ring_boost = (14.0 * np.exp(-((r2 - 0.18) ** 2) / 0.22) - 9.0 * r2).astype(np.int16)
            img16 = img16 + ring_boost[:, :, None]

        return np.clip(img16, 0, 255).astype(np.uint8)

    def _annotate_frame(self, rgb: np.ndarray, is_real: bool) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Runs OpenCV contour edge detection and draws precision optical crosshair & millimeter HUD."""
        out = rgb.copy()
        H, W = out.shape[:2]
        cx0, cy0 = int(W // 2), int(H // 2)
        mm_px_x = self.cfg.fov_x_mm / max(1.0, float(W))
        mm_px_y = self.cfg.fov_y_mm / max(1.0, float(H))

        edge_info: Dict[str, Any] = {
            "edge_locked": False,
            "nearest_dist_mm": 999.0,
            "nearest_offset_mm": [0.0, 0.0],
            "contour_px_count": 0,
        }

        if HAS_CV2 and self.cfg.camera_edge_overlay:
            hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
            mat = self.scanner.setup.material
            if mat == "plastic_dark":
                bg_mask = cv2.inRange(hsv, (32, 38, 20), (92, 255, 255))
                fg_mask = cv2.bitwise_not(bg_mask)
            elif mat == "plastic_light":
                fg_mask = cv2.inRange(hsv, (0, 0, 115), (180, 95, 255))
            else:
                green_bg = cv2.inRange(hsv, (32, 38, 18), (92, 255, 255))
                dark_bg = cv2.inRange(hsv, (0, 0, 0), (180, 255, 48))
                fg_mask = cv2.bitwise_not(cv2.bitwise_or(green_bg, dark_bg))

            kernel = np.ones((3, 3), np.uint8)
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
            contours, _ = cv2.findContours(fg_mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
            valid_cnts = [c for c in contours if cv2.contourArea(c) >= 180.0]

            if valid_cnts:
                cv2.drawContours(out, valid_cnts, -1, (34, 235, 115), 2, lineType=cv2.LINE_AA)
                all_pts = np.vstack([c[:, 0, :] for c in valid_cnts]).astype(np.float64)
                d_mm = np.hypot((all_pts[:, 0] - cx0) * mm_px_x, (all_pts[:, 1] - cy0) * mm_px_y)
                idx = int(np.argmin(d_mm))
                best_mm = float(d_mm[idx])
                px_e, py_e = int(round(all_pts[idx, 0])), int(round(all_pts[idx, 1]))
                dx_mm = round((all_pts[idx, 0] - cx0) * mm_px_x, 2)
                dy_mm = round(-(all_pts[idx, 1] - cy0) * mm_px_y, 2)

                edge_info = {
                    "edge_locked": best_mm <= 42.0,
                    "nearest_dist_mm": round(best_mm, 2),
                    "nearest_offset_mm": [dx_mm, dy_mm],
                    "contour_px_count": int(len(all_pts)),
                }
                if best_mm <= 42.0:
                    cv2.line(out, (cx0, cy0), (px_e, py_e), (253, 224, 71), 1, lineType=cv2.LINE_AA)
                    cv2.circle(out, (px_e, py_e), 6, (253, 224, 71), 2, lineType=cv2.LINE_AA)

        if HAS_CV2 and self.cfg.camera_reticle:
            # 10 mm & 25 mm optical calibration circles + center crosshair + millimeter scale bar
            r10_px = max(8, int(round(10.0 / mm_px_x)))
            r25_px = max(20, int(round(25.0 / mm_px_x)))
            cv2.circle(out, (cx0, cy0), r10_px, (56, 189, 248), 1, lineType=cv2.LINE_AA)
            cv2.circle(out, (cx0, cy0), r25_px, (30, 100, 145), 1, lineType=cv2.LINE_AA)
            cv2.line(out, (cx0 - 28, cy0), (cx0 + 28, cy0), (248, 113, 113), 1, lineType=cv2.LINE_AA)
            cv2.line(out, (cx0, cy0 - 28), (cx0, cy0 + 28), (248, 113, 113), 1, lineType=cv2.LINE_AA)

            # Bottom-right 20mm scale ruler bar
            bar_px = max(20, int(round(20.0 / mm_px_x)))
            bx1, by1 = W - 16, H - 14
            bx0 = bx1 - bar_px
            cv2.line(out, (bx0, by1), (bx1, by1), (226, 238, 255), 2)
            cv2.line(out, (bx0, by1 - 5), (bx0, by1 + 5), (226, 238, 255), 2)
            cv2.line(out, (bx1, by1 - 5), (bx1, by1 + 5), (226, 238, 255), 2)
            cv2.putText(out, "20 mm", (bx0 + 4, by1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (226, 238, 255), 1, cv2.LINE_AA)

            # Top-left HUD status pill
            mx, my = self.gantry.mpos_mm
            src_tag = "LIVE HW" if is_real else "SIM CAM"
            hud_txt = f"{src_tag} | X={mx:.1f} Y={my:.1f}mm | FOV {self.cfg.fov_x_mm:.0f}x{self.cfg.fov_y_mm:.0f}mm"
            cv2.rectangle(out, (6, 6), (min(W - 6, 395), 28), (9, 16, 28), -1)
            cv2.putText(
                out, hud_txt, (12, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.43,
                (52, 211, 153) if is_real else (103, 232, 249), 1, cv2.LINE_AA
            )

        return out, edge_info
