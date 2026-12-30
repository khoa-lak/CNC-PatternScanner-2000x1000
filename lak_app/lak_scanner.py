# -*- coding: utf-8 -*-
"""
LAK Realtime Optical 2D Pattern Scanner Engine
Streams point-by-point contour acquisition in real time, generates live coaxial camera viewport frames,
computes post-scan dimensional verification vs predicted envelope, and gates DWG/DXF export on operator Check-OK!
"""

import time
import math
import threading
from typing import Dict, Any, List, Tuple, Optional, Callable

import numpy as np

try:
    import cv2
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

from .lak_config import LAKMachineConfig, LAKPatternEnvelopeSetup
from .lak_gantry import LAKGantryController


def lak_rdp_simplify(points: np.ndarray, epsilon: float = 0.20) -> np.ndarray:
    """Ramer-Douglas-Peucker polyline simplification in millimeters."""
    if len(points) < 3:
        return points.copy()
    p0, p1 = points[0], points[-1]
    line_vec = p1 - p0
    line_len = float(np.linalg.norm(line_vec))
    if line_len < 1e-9:
        dists = np.linalg.norm(points - p0, axis=1)
    else:
        dx_p = p0[0] - points[:, 0]
        dy_p = p0[1] - points[:, 1]
        dists = np.abs(line_vec[0] * dy_p - line_vec[1] * dx_p) / line_len
    idx = int(np.argmax(dists))
    if float(dists[idx]) > epsilon:
        left = lak_rdp_simplify(points[: idx + 1], epsilon)
        right = lak_rdp_simplify(points[idx:], epsilon)
        return np.vstack([left[:-1], right])
    return np.vstack([p0, p1])


def lak_polygon_area_mm2(pts: np.ndarray) -> float:
    if len(pts) < 3:
        return 0.0
    x = pts[:, 0]
    y = pts[:, 1]
    return 0.5 * float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def lak_polygon_perimeter_mm(pts: np.ndarray) -> float:
    if len(pts) < 2:
        return 0.0
    diffs = np.roll(pts, -1, axis=0) - pts
    return float(np.sum(np.hypot(diffs[:, 0], diffs[:, 1])))


class LAKRealtimeScannerEngine:
    def __init__(
        self,
        cfg: LAKMachineConfig,
        gantry: LAKGantryController,
        on_scan_event: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        self.cfg = cfg
        self.gantry = gantry
        self.on_scan_event = on_scan_event
        self.camera_mgr = None
        self._lock = threading.RLock()

        self.setup = LAKPatternEnvelopeSetup()
        # Scan workflow state: 'IDLE' | 'SCANNING' | 'REVIEW_READY' | 'APPROVED'
        self.scan_phase: str = "IDLE"
        self.scan_substage: str = ""
        self.progress_pct: float = 0.0
        self.epsilon_mm: float = 0.22
        self.top_face_ratio: float = 0.65  # 0.40..0.92: flat-field glare & shadow rejection threshold
        self.strong_antishadow: bool = False
        self.approved_ok: bool = False

        # Live & Completed Contours (list of pattern dicts so multi-part or single-part with holes works cleanly)
        self._raw_outer_pts: List[List[float]] = []
        self._raw_holes: List[Dict[str, Any]] = []
        self._raster_scanlines: List[List[float]] = []
        self._last_cam_edge: Optional[Dict[str, Any]] = None
        self._scan_started_ts: float = 0.0
        self._scan_duration_s: float = 0.0
        self._last_scan_cam_rgb: Optional[np.ndarray] = None
        self._last_single_shot_bgr: Optional[np.ndarray] = None
        self._last_single_shot_mpos: Tuple[float, float] = (0.0, 0.0)
        self._bg_ref_bgr: Optional[np.ndarray] = None
        self._idle_preview_ts: float = 0.0
        self._idle_preview_rgb: Optional[np.ndarray] = None
        self._idle_preview_norm_cnts: List[np.ndarray] = []
        self._idle_preview_lock_norm: Optional[Tuple[float, float]] = None
        self._idle_preview_busy: bool = False
        self._idle_last_frame_seq: int = -1
        self._geom_cache_sig: Optional[Tuple[Any, ...]] = None
        self._geom_cache_val: Optional[Dict[str, Any]] = None

        # Virtual physical template placed on the table ONLY in offline pure-simulation mode
        self._virtual_outer: np.ndarray = np.zeros((0, 2), dtype=np.float64)
        self._virtual_holes: List[np.ndarray] = []
        self._rebuild_virtual_template()

    def attach_camera_manager(self, cam_mgr: Any) -> None:
        self.camera_mgr = cam_mgr

    @property
    def has_glare_reference(self) -> bool:
        with self._lock:
            return self.strong_antishadow

    def toggle_strong_antishadow_mode(self) -> bool:
        """
        Toggles between Standard ('CHUẨN') and Extra-Strong ('MẠNH') 2D Flat-Field Anti-Glare & Cast-Shadow Filter.
        Works LIVE right while the part is on the table (NEVER subtracts the part from itself!).
        """
        with self._lock:
            self._bg_ref_bgr = None
            self.strong_antishadow = not self.strong_antishadow
            new_mode = self.strong_antishadow
            self._idle_preview_ts = 0.0
            cur_pct = self.top_face_ratio * 100.0
        self.gantry.log(
            f"[ANTI-SHADOW] Chế độ Khử Đèn & Bóng Đổ: {'🔥 MẠNH (Tăng cường lọc bóng đổ trên mặt mẫu & bàn)' if new_mode else '✨ CHUẨN (Khử mặt sáng đèn tự động)'}."
        )
        self.set_top_face_ratio(cur_pct)
        return new_mode

    def capture_glare_reference_frame(self) -> bool:
        return self.toggle_strong_antishadow_mode()

    def clear_glare_reference_frame(self) -> None:
        with self._lock:
            self._bg_ref_bgr = None
            self.strong_antishadow = False
            self._idle_preview_ts = 0.0
        self.set_top_face_ratio(self.top_face_ratio * 100.0)

    def get_live_antiglare_preview_rgb(self, box_w: int = 640, box_h: int = 360) -> Optional[np.ndarray]:
        """
        Zero-Lag 25 FPS Live Camera + Async Anti-Shadow Contour Preview:
        NEVER blocks the Tkinter GUI thread! Always grabs the latest live 25 FPS camera frame in <1ms,
        dispatches heavy Watershed segmentation to a background worker thread (~6 Hz), and overlays the
        latest detected normalized contours onto the live 25 FPS video frame!
        """
        if self.camera_mgr is None or not HAS_CV2:
            return None
        live_rgb = self.camera_mgr.get_latest_resized_rgb(box_w, box_h)
        if live_rgb is None:
            return None

        now = time.perf_counter()
        cur_fseq = int(getattr(self.camera_mgr, "frame_seq", 0))
        should_kick = False
        with self._lock:
            if (not self._idle_preview_busy) and (now - self._idle_preview_ts >= 0.14) and (cur_fseq != self._idle_last_frame_seq or self._idle_preview_ts == 0.0):
                self._idle_preview_busy = True
                self._idle_last_frame_seq = cur_fseq
                should_kick = True
            norm_cnts = list(self._idle_preview_norm_cnts)
            lock_pt = self._idle_preview_lock_norm

        if should_kick:
            def _bg_seg_job() -> None:
                try:
                    bgr_in = self.camera_mgr.get_latest_raw_bgr(allow_simulated=True)
                    if bgr_in is not None:
                        fg_m, _, _, _, edge_meta = self._segment_real_frame_foreground(bgr_in, None, work_w=640)
                        fh_m, fw_m = fg_m.shape[:2]
                        cnts_m, _ = cv2.findContours(fg_m, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
                        n_list: List[np.ndarray] = []
                        bpad = 4
                        for c_it in cnts_m:
                            if cv2.contourArea(c_it) >= 36.0:
                                pts_raw = c_it[:, 0, :]
                                # Split out artificial frame-border clamp segments so only physical object edges glow green!
                                on_bdr = (
                                    (pts_raw[:, 0] <= bpad) | (pts_raw[:, 0] >= fw_m - 1 - bpad)
                                    | (pts_raw[:, 1] <= bpad) | (pts_raw[:, 1] >= fh_m - 1 - bpad)
                                )
                                if not np.any(on_bdr):
                                    pts_f = pts_raw[::max(1, len(pts_raw) // 320)].astype(np.float32)
                                    pts_f[:, 0] /= float(fw_m)
                                    pts_f[:, 1] /= float(fh_m)
                                    # Close loop explicitly with first point
                                    n_list.append(np.vstack([pts_f, pts_f[0:1]]))
                                else:
                                    # Extract contiguous interior physical edge arcs
                                    n_pts = len(pts_raw)
                                    rolled_idx = int(np.argmax(on_bdr))
                                    pts_r = np.roll(pts_raw, -rolled_idx, axis=0)
                                    bdr_r = np.roll(on_bdr, -rolled_idx)
                                    seg_start = None
                                    for idx_p in range(n_pts):
                                        if not bdr_r[idx_p]:
                                            if seg_start is None:
                                                seg_start = idx_p
                                        else:
                                            if seg_start is not None and (idx_p - seg_start) >= 6:
                                                arc = pts_r[seg_start:idx_p:max(1, (idx_p - seg_start) // 220)].astype(np.float32)
                                                arc[:, 0] /= float(fw_m)
                                                arc[:, 1] /= float(fh_m)
                                                n_list.append(arc)
                                            seg_start = None
                                    if seg_start is not None and (n_pts - seg_start) >= 6:
                                        arc = pts_r[seg_start:n_pts:max(1, (n_pts - seg_start) // 220)].astype(np.float32)
                                        arc[:, 0] /= float(fw_m)
                                        arc[:, 1] /= float(fh_m)
                                        n_list.append(arc)
                        l_norm = None
                        if edge_meta.get("edge_locked") and "lock_uv" in edge_meta:
                            l_norm = edge_meta["lock_uv"]
                        with self._lock:
                            self._idle_preview_norm_cnts = n_list
                            self._idle_preview_lock_norm = l_norm
                            self._last_cam_edge = edge_meta
                            self._idle_preview_ts = time.perf_counter()
                except Exception:
                    pass
                finally:
                    with self._lock:
                        self._idle_preview_busy = False

            threading.Thread(target=_bg_seg_job, daemon=True).start()

        # Overlay latest async physical edge arcs onto crisp 25 FPS live frame (< 0.15 ms!)
        out_rgb = live_rgb.copy()
        oh, ow = out_rgb.shape[:2]
        if norm_cnts:
            scaled_polys = [
                np.column_stack([np.round(nc[:, 0] * ow), np.round(nc[:, 1] * oh)]).astype(np.int32).reshape(-1, 1, 2)
                for nc in norm_cnts if len(nc) >= 2
            ]
            if scaled_polys:
                cv2.polylines(out_rgb, scaled_polys, isClosed=False, color=(34, 235, 115), thickness=2, lineType=cv2.LINE_AA)
        if lock_pt is not None:
            px_l, py_l = int(round(lock_pt[0] * ow)), int(round(lock_pt[1] * oh))
            cv2.line(out_rgb, (ow // 2, oh // 2), (px_l, py_l), (253, 224, 71), 1, lineType=cv2.LINE_AA)
            cv2.circle(out_rgb, (px_l, py_l), 6, (253, 224, 71), 2, lineType=cv2.LINE_AA)
        return out_rgb

    def get_last_scan_cam_rgb(self, box_w: int = 184, box_h: int = 108) -> Optional[np.ndarray]:
        with self._lock:
            frm = self._last_scan_cam_rgb
        if frm is None or not HAS_CV2:
            return frm
        fh, fw = frm.shape[:2]
        sc = min(max(64, box_w) / float(fw), max(48, box_h) / float(fh))
        return cv2.resize(frm, (max(64, int(fw * sc)), max(48, int(fh * sc))), interpolation=cv2.INTER_AREA)

    def _segment_real_frame_foreground(
        self,
        bgr: np.ndarray,
        bg_bright_hint: Optional[bool] = None,
        work_w: int = 640,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, bool, Dict[str, Any]]:
        """
        Top-Face Plateau ('Mặt Trên') & Anti-Table-Reflection Optical Detector:
          1. Neutralizes top-left `rkipc` yellow OSD timestamp box.
          2. Eliminates light reflected up from the black table ('ánh sáng phản lên từ mặt bàn' — including colored
             LED reflections, lamp sheen, and base bounce-light): NO dark-pixel chroma amplification, high table-glare
             rejection floor, and strict `(a*, b*)` surface-color match to the sample's top face.
          3. Isolates the sample's TOP FACE ('mặt trên') instead of its shaded side-wall / BOTTOM FACE ('mặt dưới'):
             Measures the bright top-face interior plateau `(L_top, a_top, b_top)`, cuts at
             `T_top = bg_base + top_face_ratio * (L_top - bg_base)` (`default 75%`), and stops geodesic region
             growth at `90°` internal bevel/crease edges (`gmag >= 22`) so vertical side-walls & bottom hole rims drop out!
        """
        h0, w0 = bgr.shape[:2]
        W = max(320, int(work_w))
        H = max(180, int(round(h0 * (float(W) / float(w0)))))
        small_raw = cv2.resize(bgr, (W, H), interpolation=cv2.INTER_AREA)

        # 1. Clean sparse rkipc OSD timestamp digit strokes BEFORE flipping (so neither preview nor edge detector sees upside-down text!)
        work_unflipped = small_raw.copy()
        oh_osd, ow_osd = max(8, int(0.062 * H)), max(24, int(0.195 * W))
        patch_osd = work_unflipped[:oh_osd, :ow_osd]
        gray_osd = cv2.cvtColor(patch_osd, cv2.COLOR_BGR2GRAY)
        med_osd = float(np.median(gray_osd))
        if med_osd <= 165.0:
            st_osd = gray_osd > min(245.0, med_osd + 46.0)
            r_osd = float(np.count_nonzero(st_osd)) / float(oh_osd * ow_osd)
            if 0.003 <= r_osd <= 0.24:
                d_osd = cv2.dilate(st_osd.astype(np.uint8) * 255, np.ones((3, 3), np.uint8), iterations=1)
                bg_osd = np.median(patch_osd[d_osd == 0], axis=0).astype(np.uint8) if np.any(d_osd == 0) else np.array([int(med_osd)] * 3, dtype=np.uint8)
                patch_osd[d_osd > 0] = bg_osd

        work = work_unflipped
        if self.cfg.camera_flip_h and self.cfg.camera_flip_v:
            work = cv2.flip(work, -1)
        elif self.cfg.camera_flip_h:
            work = cv2.flip(work, 1)
        elif self.cfg.camera_flip_v:
            work = cv2.flip(work, 0)
        small = work

        k_blur = 5 if W < 900 else 7
        blur_bgr = cv2.GaussianBlur(work, (k_blur, k_blur), 0)
        gray = cv2.cvtColor(blur_bgr, cv2.COLOR_BGR2GRAY)
        lab_u8 = cv2.cvtColor(blur_bgr, cv2.COLOR_BGR2LAB)
        lab_ab = lab_u8[:, :, 1:3].astype(np.float32)

        b_margin = max(8, W // 64)
        b_pix = np.concatenate([
            gray[:b_margin, :].ravel(), gray[-b_margin:, :].ravel(),
            gray[:, :b_margin].ravel(), gray[:, -b_margin:].ravel(),
        ])
        bg_med = float(np.median(b_pix))
        bg_is_bright = bool(bg_med > 145.0) if bg_bright_hint is None else bg_bright_hint

        mat = self.setup.material
        want_dark_obj = (mat == "plastic_dark") or (mat != "plastic_light" and bg_is_bright)
        lum = ((255 - gray) if want_dark_obj else gray).astype(np.float32)

        # True color + luminance gradient magnitude (captures sharp physical bevel/step edges much cleaner than gray alone!)
        gx_l = cv2.Sobel(lum, cv2.CV_32F, 1, 0, ksize=3)
        gy_l = cv2.Sobel(lum, cv2.CV_32F, 0, 1, ksize=3)
        gmag = cv2.magnitude(gx_l, gy_l)

        with self._lock:
            tf_ratio = max(0.35, min(0.92, float(self.top_face_ratio)))
            strong_mode = bool(self.strong_antishadow)

        scale_area = (float(W) / 640.0) ** 2
        min_obj_px = 180.0 * scale_area
        max_obj_px = 0.94 * float(W * H)
        cx0, cy0 = 0.5 * W, 0.5 * H
        fg = np.zeros((H, W), dtype=np.uint8)
        edge_band = np.zeros((H, W), dtype=np.uint8)

        # 2. 2-Pass Masked Harmonic + Quadratic Illumination Field `table_illum(x, y)`:
        #    Tracks localized spotlight lamp cones & curved glare across the table so glare -> 0 and cast shadows -> <= 0!
        gw_s, gh_s = 36, 20
        sub_b = cv2.resize(lum, (gw_s, gh_s), interpolation=cv2.INTER_AREA)
        yy_s, xx_s = np.mgrid[0:gh_s, 0:gw_s].astype(np.float32)
        xn = (xx_s / float(gw_s - 1)) * 2.0 - 1.0
        yn = (yy_s / float(gh_s - 1)) * 2.0 - 1.0
        p15 = float(np.percentile(sub_b, 15))
        p35 = float(np.percentile(sub_b, 35))
        p55 = float(np.percentile(sub_b, 55))
        bg_cap = min(p35, p15 + 24.0)
        is_border = (xx_s <= 1) | (xx_s >= gw_s - 2) | (yy_s <= 1) | (yy_s >= gh_s - 2)
        bg_mask = (is_border & (sub_b <= min(p55, p15 + 32.0))) | (sub_b <= bg_cap)
        if int(np.count_nonzero(bg_mask)) < 18:
            bg_mask = sub_b <= p35

        A_all = np.column_stack([
            np.ones(gw_s * gh_s, dtype=np.float32),
            xn.ravel(), yn.ravel(), (xn * xn).ravel(), (xn * yn).ravel(), (yn * yn).ravel(),
        ])
        z_all = sub_b.ravel()
        m_fit = bg_mask.ravel()
        coeffs = None
        for _ in range(2):
            if int(np.count_nonzero(m_fit)) < 16:
                break
            coeffs, _, _, _ = np.linalg.lstsq(A_all[m_fit], z_all[m_fit], rcond=None)
            resid = z_all - (A_all @ coeffs)
            m_new = resid <= 15.0
            if int(np.count_nonzero(m_new)) >= 24:
                m_fit = m_new

        if coeffs is not None:
            quad_sub = np.clip((A_all @ coeffs).reshape(gh_s, gw_s), 5.0, 240.0).astype(np.float32)
            # Harmonic diffusion fill over foreground cells so localized spotlight lamp cones outside the part are tracked accurately!
            bg_known = m_fit.reshape(gh_s, gw_s)
            harm = sub_b.copy()
            harm[~bg_known] = quad_sub[~bg_known]
            for _ in range(10):
                sm = cv2.blur(harm, (3, 3))
                harm[~bg_known] = sm[~bg_known]
            bg_sub = cv2.GaussianBlur(harm, (5, 5), 0)
            table_illum = cv2.resize(bg_sub, (W, H), interpolation=cv2.INTER_CUBIC)
        else:
            table_illum = np.full((H, W), float(np.percentile(lum, 25)), dtype=np.float32)

        delta = lum - table_illum
        core_d = delta[int(0.08 * H) : int(0.92 * H), int(0.08 * W) : int(0.92 * W)]
        d_peak = float(np.percentile(core_d, 96)) if core_d.size > 0 else float(delta.max())

        eff_ratio = min(0.93, tf_ratio + (0.12 if strong_mode else 0.0))
        norm_u = max(0.0, min(1.0, (eff_ratio - 0.35) / 0.58))

        if d_peak >= 24.0 and int(np.count_nonzero(gmag >= 40.0)) >= int(32 * scale_area):
            # Stage 3A: Dominant Top-Face Seed + Spatially-Normalized Relative Height `rel_h`
            t_seed = max(22.0, (0.44 + 0.26 * norm_u) * d_peak)
            k_c0 = np.ones((7, 7) if W >= 1000 else (5, 5), np.uint8)
            coarse = cv2.morphologyEx(((delta >= t_seed).astype(np.uint8)) * 255, cv2.MORPH_OPEN, k_c0)
            cnts_0, _ = cv2.findContours(coarse, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            best_c = None
            best_sc = -1.0
            for c0 in cnts_0:
                a0 = cv2.contourArea(c0)
                if a0 < min_obj_px or a0 > max_obj_px:
                    continue
                M0 = cv2.moments(c0)
                mcx = (M0["m10"] / M0["m00"]) if M0["m00"] > 0 else cx0
                mcy = (M0["m01"] / M0["m00"]) if M0["m00"] > 0 else cy0
                dc = math.hypot((mcx - cx0) / W, (mcy - cy0) / H)
                sc0 = a0 / (1.0 + 2.5 * dc)
                if sc0 > best_sc:
                    best_sc = sc0
                    best_c = c0

            if best_c is not None:
                obj_m = np.zeros((H, W), dtype=np.uint8)
                cv2.drawContours(obj_m, [best_c], 0, 255, thickness=cv2.FILLED)
                er_k = np.ones((9, 9) if W >= 1000 else (7, 7), np.uint8)
                er = cv2.erode(obj_m, er_k, iterations=1)
                if int(np.count_nonzero(er)) < 25:
                    er = obj_m

                top_px = (er > 0) & (delta >= np.percentile(delta[er > 0], 45))
                ab_top = np.median(lab_ab[top_px], axis=0) if np.any(top_px) else np.median(lab_ab[er > 0], axis=0)
                chroma_err = np.hypot(lab_ab[:, :, 0] - ab_top[0], lab_ab[:, :, 1] - ab_top[1])
                obj_med_delta = max(25.0, float(np.median(delta[top_px])) if np.any(top_px) else d_peak)

                # Spatially-smooth local top-face illumination envelope (handles uneven lamp on left vs right side of part!)
                top_sub = cv2.resize(np.maximum(delta, 0.0), (gw_s, gh_s), interpolation=cv2.INTER_AREA)
                obj_sub = cv2.resize(er, (gw_s, gh_s), interpolation=cv2.INTER_NEAREST) > 0
                if int(np.count_nonzero(obj_sub)) >= 4:
                    t_env = np.full((gh_s, gw_s), obj_med_delta, dtype=np.float32)
                    t_env[obj_sub] = np.maximum(0.55 * obj_med_delta, top_sub[obj_sub])
                    for _ in range(8):
                        sm_t = cv2.blur(t_env, (3, 3))
                        t_env[~obj_sub] = sm_t[~obj_sub]
                    local_top_delta = np.maximum(25.0, cv2.resize(cv2.GaussianBlur(t_env, (5, 5), 0), (W, H), interpolation=cv2.INTER_CUBIC))
                else:
                    local_top_delta = np.full((H, W), obj_med_delta, dtype=np.float32)

                rel_h = delta / local_top_delta

                # Also measure table chromaticity so cast shadows on bright/colored tables (which keep table chroma!) are rejected!
                bg_sample_m = (delta <= 0.18 * obj_med_delta)
                if want_dark_obj and int(np.count_nonzero(bg_sample_m)) >= 50:
                    ab_bg = np.median(lab_ab[bg_sample_m], axis=0)
                    bg_chroma_dist = np.hypot(lab_ab[:, :, 0] - ab_bg[0], lab_ab[:, :, 1] - ab_bg[1])
                    # Dark cast shadow on a light table dims L* by 25-55% while preserving table chroma & soft penumbra!
                    is_cast_shadow_on_light_bg = (rel_h < (0.62 + 0.16 * norm_u)) & (bg_chroma_dist <= 7.5)
                else:
                    is_cast_shadow_on_light_bg = np.zeros((H, W), dtype=bool)

                # Stage 3B: Edge-Snapped Gradient-Ridge Watershed (`cv2.watershed`)
                # Snaps the boundary directly onto the highest sharp physical bevel/edge gradient ridge (`max gmag`),
                # completely rejecting soft cast-shadow penumbras, table bounce-light halos, and shaded 3D side-walls!
                chroma_tol = 11.5 if strong_mode else 14.0
                fg_rel_min = (0.56 if strong_mode else 0.48) + 0.24 * norm_u
                bg_rel_max = (0.40 if strong_mode else 0.30) + 0.18 * norm_u
                if bg_rel_max >= fg_rel_min - 0.08:
                    bg_rel_max = fg_rel_min - 0.08

                # Connected foreground plateau walk (strictly above side-wall/shadow level & stopped by internal step ridges!)
                step_barrier = (gmag >= (26.0 if W >= 1000 else 22.0)) & (rel_h < 0.68)
                fg_walk = ((rel_h >= fg_rel_min) & (chroma_err <= chroma_tol) & (~step_barrier) & (~is_cast_shadow_on_light_bg)).astype(np.uint8) * 255
                seed_core = ((er > 0) & (rel_h >= fg_rel_min) & (chroma_err <= chroma_tol + 1.5)).astype(np.uint8) * 255

                n_lbl, lbl_img = cv2.connectedComponents(fg_walk)
                if n_lbl > 1 and int(np.count_nonzero(seed_core)) > 0:
                    s_ids = np.unique(lbl_img[seed_core > 0])
                    s_ids = s_ids[s_ids > 0]
                    lut = np.zeros(n_lbl, dtype=np.uint8)
                    lut[s_ids] = 255
                    fg_conn = lut[lbl_img]
                else:
                    fg_conn = obj_m

                # Close narrow surface shadow bands across the part face BEFORE eroding definite foreground seed,
                # so an overhead shadow band across the part never splits it, while true outer edges stay crisp!
                fg_filled = np.zeros((H, W), dtype=np.uint8)
                cnts_fc, _ = cv2.findContours(fg_conn, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                for c_fc in cnts_fc:
                    if cv2.contourArea(c_fc) >= min_obj_px * 0.35:
                        cv2.drawContours(fg_filled, [c_fc], 0, 255, thickness=cv2.FILLED)
                if int(np.count_nonzero(fg_filled)) == 0:
                    fg_filled = obj_m

                k3 = np.ones((3, 3), np.uint8)
                k5 = np.ones((5, 5), np.uint8)
                sure_fg = cv2.erode(fg_filled, k5 if W >= 1000 else k3, iterations=1)
                raw_bg = ((rel_h <= bg_rel_max) | (chroma_err > chroma_tol + 6.5) | is_cast_shadow_on_light_bg) & (fg_filled == 0)
                sure_bg = cv2.erode((raw_bg.astype(np.uint8)) * 255, k3, iterations=1)
                # Only mark frame border as background where the part does NOT extend across the border!
                sure_bg[:2, :][fg_filled[:2, :] == 0] = 255
                sure_bg[-2:, :][fg_filled[-2:, :] == 0] = 255
                sure_bg[:, :2][fg_filled[:, :2] == 0] = 255
                sure_bg[:, -2:][fg_filled[:, -2:] == 0] = 255
                sure_bg[sure_fg > 0] = 0

                markers = np.zeros((H, W), dtype=np.int32)
                markers[sure_bg > 0] = 1
                markers[sure_fg > 0] = 2

                # Watershed topography = 3-channel physical edge gradient ridge map!
                grad_u8 = np.clip(gmag * 2.4, 0.0, 255.0).astype(np.uint8)
                grad_3ch = cv2.merge([grad_u8, grad_u8, grad_u8])
                cv2.watershed(grad_3ch, markers)
                outer_cand = ((markers == 2).astype(np.uint8)) * 255
                outer_cand = cv2.morphologyEx(outer_cand, cv2.MORPH_CLOSE, k5 if W >= 1000 else k3)
                outer_cand = cv2.morphologyEx(outer_cand, cv2.MORPH_OPEN, k3)

                cnts_o, _ = cv2.findContours(outer_cand, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                border_pad = max(4, W // 110)
                best_outer = None
                best_osc = -1.0
                for co in cnts_o:
                    ao = cv2.contourArea(co)
                    if ao < min_obj_px or ao > max_obj_px:
                        continue
                    pts_o = co[:, 0, :]
                    in_b = (
                        (pts_o[:, 0] > border_pad) & (pts_o[:, 0] < W - 1 - border_pad)
                        & (pts_o[:, 1] > border_pad) & (pts_o[:, 1] < H - 1 - border_pad)
                    )
                    ep_o = pts_o[in_b] if int(np.count_nonzero(in_b)) >= 12 else pts_o
                    if float(np.percentile(gmag[ep_o[:, 1], ep_o[:, 0]], 75)) < 32.0:
                        continue
                    Mo = cv2.moments(co)
                    mcx = (Mo["m10"] / Mo["m00"]) if Mo["m00"] > 0 else cx0
                    mcy = (Mo["m01"] / Mo["m00"]) if Mo["m00"] > 0 else cy0
                    dc = math.hypot((mcx - cx0) / W, (mcy - cy0) / H)
                    osc = ao / (1.0 + 2.5 * dc)
                    if osc > best_osc:
                        best_osc = osc
                        best_outer = co

                if best_outer is not None:
                    cv2.drawContours(fg, [best_outer], 0, 255, thickness=cv2.FILLED)

                    # Stage 3C: True Physical Through-Hole Extraction (Rejects Recessed Pocket Shadows & Cast Shadows on Face!)
                    t_hole_rel = 0.54 + 0.14 * norm_u
                    hole_cand = ((fg > 0) & (rel_h < t_hole_rel)).astype(np.uint8) * 255
                    hole_cand = cv2.morphologyEx(hole_cand, cv2.MORPH_OPEN, k3)
                    cnts_h, _ = cv2.findContours(hole_cand, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                    outer_er = cv2.erode(fg, np.ones((7, 7) if W >= 1000 else (5, 5), np.uint8))
                    min_hole_c = 22.0 * scale_area
                    core_rel_max = 0.25 if strong_mode else 0.34

                    for hc in cnts_h:
                        if cv2.contourArea(hc) < min_hole_c:
                            continue
                        x_b, y_b, w_b, h_b = cv2.boundingRect(hc)
                        hm = np.zeros((h_b, w_b), dtype=np.uint8)
                        cv2.drawContours(hm, [hc - np.array([[x_b, y_b]])], 0, 255, thickness=cv2.FILLED)
                        hm_px = max(1, int(np.count_nonzero(hm)))
                        if int(np.count_nonzero(outer_er[y_b : y_b + h_b, x_b : x_b + w_b][hm > 0])) < int(0.84 * hm_px):
                            continue
                        h_rels = rel_h[y_b : y_b + h_b, x_b : x_b + w_b][hm > 0]
                        h_grads = gmag[hc[:, 0, 1], hc[:, 0, 0]]
                        if (
                            h_rels.size > 0
                            and float(np.percentile(h_rels, 22)) <= core_rel_max
                            and float(np.percentile(h_grads, 75)) >= 28.0
                        ):
                            cv2.drawContours(fg, [hc], 0, 0, thickness=cv2.FILLED)

        preview_rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        cnts, _ = cv2.findContours(fg, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        valid_cnts = [c for c in cnts if cv2.contourArea(c) >= 36.0 * scale_area]

        mm_sc = max(0.05, float(self.cfg.manual_scale_factor))
        mm_px_x = (self.cfg.fov_x_mm / float(W)) * mm_sc
        mm_px_y = (self.cfg.fov_y_mm / float(H)) * mm_sc
        edge_meta: Dict[str, Any] = {"edge_locked": False, "nearest_dist_mm": 999.0, "nearest_offset_mm": [0.0, 0.0]}

        if valid_cnts:
            line_th = 3 if W >= 1000 else 2
            cv2.drawContours(preview_rgb, valid_cnts, -1, (34, 235, 115), line_th, lineType=cv2.LINE_AA)
            all_pts = np.vstack([c[:, 0, :] for c in valid_cnts])
            inside = (all_pts[:, 0] > 8) & (all_pts[:, 0] < W - 8) & (all_pts[:, 1] > 8) & (all_pts[:, 1] < H - 8)
            cand_pts = all_pts[inside] if np.any(inside) else all_pts
            d_mm = np.hypot((cand_pts[:, 0] - cx0) * mm_px_x, (cand_pts[:, 1] - cy0) * mm_px_y)
            bi = int(np.argmin(d_mm))
            best_mm = float(d_mm[bi])
            px_e, py_e = int(cand_pts[bi, 0]), int(cand_pts[bi, 1])
            dx_mm = round((px_e - cx0) * mm_px_x, 2)
            dy_mm = round(-(py_e - cy0) * mm_px_y, 2)
            edge_meta = {
                "edge_locked": best_mm <= 55.0,
                "nearest_dist_mm": round(best_mm, 2),
                "nearest_offset_mm": [dx_mm, dy_mm],
                "lock_uv": (float(px_e) / float(W), float(py_e) / float(H)),
            }
            if best_mm <= 55.0:
                cv2.line(preview_rgb, (int(cx0), int(cy0)), (px_e, py_e), (253, 224, 71), 1, lineType=cv2.LINE_AA)
                cv2.circle(preview_rgb, (px_e, py_e), 7, (253, 224, 71), 2, lineType=cv2.LINE_AA)

        icx, icy = int(cx0), int(cy0)
        cv2.line(preview_rgb, (icx - 14, icy), (icx + 14, icy), (248, 113, 113), 1)
        cv2.line(preview_rgb, (icx, icy - 14), (icx, icy + 14), (248, 113, 113), 1)
        return fg, edge_band, preview_rgb, bg_is_bright, edge_meta

    # --------------------------------------------------------------------------
    # VIRTUAL 2D TEMPLATE GENERATOR (SCALED TO USER'S ENTERED ENVELOPE SETUP!)
    # --------------------------------------------------------------------------
    def update_setup(self, new_data: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            for k, v in new_data.items():
                if hasattr(self.setup, k):
                    field_type = type(getattr(self.setup, k))
                    if field_type is bool:
                        setattr(self.setup, k, bool(v))
                    elif field_type is float:
                        setattr(self.setup, k, float(v))
                    else:
                        setattr(self.setup, k, str(v))
            self._rebuild_virtual_template()
        pred = self.setup.predict_envelope(self.cfg)
        self._emit_event()
        return pred

    def _rebuild_virtual_template(self) -> None:
        """
        Builds a realistic physical 2D wood/plastic template sitting inside the operator's setup area
        (with realistic slight dimensional variance +-1.5..4mm so post-scan comparison shows true inspection value!).
        """
        x0 = float(self.setup.origin_x_mm)
        y0 = float(self.setup.origin_y_mm)
        w = max(40.0, float(self.setup.expected_width_x_mm))
        h = max(40.0, float(self.setup.expected_length_y_mm))
        cx = x0 + 0.5 * w
        cy = y0 + 0.5 * h
        preset = self.setup.sim_shape_preset

        holes: List[np.ndarray] = []
        n_outer = 260

        if preset == "shoe_sole_pvc":
            # Organic asymmetric 2D PVC footwear / ergonomic template + 2 alignment holes
            t = np.linspace(0, 2 * math.pi, n_outer, endpoint=False)
            rx = 0.485 * w * (1.0 - 0.14 * np.sin(t) - 0.09 * np.cos(2 * t))
            ry = 0.492 * h * (1.0 + 0.03 * np.cos(3 * t))
            xs = cx + rx * np.cos(t) + 0.055 * w * np.sin(2 * t)
            ys = cy + ry * np.sin(t)
            outer = np.column_stack([xs, ys])
            th = np.linspace(0, 2 * math.pi, 48, endpoint=False)
            r_h = min(w, h) * 0.075
            holes.append(np.column_stack([cx + 0.02 * w + r_h * np.cos(th), cy - 0.26 * h + r_h * np.sin(th)]))
            holes.append(np.column_stack([cx - 0.02 * w + r_h * np.cos(th), cy + 0.27 * h + r_h * np.sin(th)]))

        elif preset == "chair_leg_mdf":
            # Curved wooden furniture back-leg / armrest template + mortise slot + 2 dowel holes
            n_side = 80
            u = np.linspace(0.0, 1.0, n_side)
            arch = 0.16 * w * np.sin(math.pi * u)
            half_t = 0.31 * w * (1.0 - 0.28 * u + 0.12 * np.sin(2 * math.pi * u))
            left_x = cx - half_t + arch
            right_x = cx + half_t + arch
            ys_up = y0 + 0.01 * h + 0.98 * h * u
            top_cap_u = np.linspace(0.0, 1.0, 20)[1:-1]
            bot_cap_u = np.linspace(0.0, 1.0, 20)[1:-1]
            top_cap = np.column_stack([
                left_x[-1] + (right_x[-1] - left_x[-1]) * top_cap_u,
                np.full_like(top_cap_u, ys_up[-1]) + 0.012 * h * np.sin(math.pi * top_cap_u)
            ])
            bot_cap = np.column_stack([
                right_x[0] + (left_x[0] - right_x[0]) * bot_cap_u,
                np.full_like(bot_cap_u, ys_up[0]) - 0.010 * h * np.sin(math.pi * bot_cap_u)
            ])
            outer = np.vstack([
                np.column_stack([left_x, ys_up]),
                top_cap,
                np.column_stack([right_x[::-1], ys_up[::-1]]),
                bot_cap,
            ])
            # Rectangular mortise cutout + circular dowel hole
            mw, mh = min(w * 0.22, 55.0), min(h * 0.14, 140.0)
            mx0, my0 = cx + 0.04 * w - 0.5 * mw, cy - 0.08 * h - 0.5 * mh
            rect_pts = []
            for p_a, p_b in [
                ((mx0, my0), (mx0 + mw, my0)),
                ((mx0 + mw, my0), (mx0 + mw, my0 + mh)),
                ((mx0 + mw, my0 + mh), (mx0, my0 + mh)),
                ((mx0, my0 + mh), (mx0, my0)),
            ]:
                for s in np.linspace(0, 1, 14, endpoint=False):
                    rect_pts.append([p_a[0] + (p_b[0] - p_a[0]) * s, p_a[1] + (p_b[1] - p_a[1]) * s])
            holes.append(np.array(rect_pts, dtype=np.float64))
            th = np.linspace(0, 2 * math.pi, 44, endpoint=False)
            rd = min(w, h) * 0.065
            holes.append(np.column_stack([cx + 0.03 * w + rd * np.cos(th), cy + 0.26 * h + rd * np.sin(th)]))

        elif preset == "rect_plate":
            # Precision rounded-rectangle mechanical jig plate + 4 corner mounting bores
            rw, rh = 0.992 * w, 0.994 * h
            rc = min(rw, rh) * 0.10
            pts = []
            corners = [
                (cx + 0.5 * rw - rc, cy + 0.5 * rh - rc, 0.0),
                (cx - 0.5 * rw + rc, cy + 0.5 * rh - rc, 0.5 * math.pi),
                (cx - 0.5 * rw + rc, cy - 0.5 * rh + rc, math.pi),
                (cx + 0.5 * rw - rc, cy - 0.5 * rh + rc, 1.5 * math.pi),
            ]
            for idx_c, (ccx, ccy, a0) in enumerate(corners):
                for a in np.linspace(a0, a0 + 0.5 * math.pi, 22, endpoint=False):
                    pts.append([ccx + rc * math.cos(a), ccy + rc * math.sin(a)])
                ncx, ncy, na0 = corners[(idx_c + 1) % 4]
                p_end = (ccx + rc * math.cos(a0 + 0.5 * math.pi), ccy + rc * math.sin(a0 + 0.5 * math.pi))
                p_nxt = (ncx + rc * math.cos(na0), ncy + rc * math.sin(na0))
                for s in np.linspace(0.0, 1.0, 35, endpoint=False)[1:]:
                    pts.append([p_end[0] + (p_nxt[0] - p_end[0]) * s, p_end[1] + (p_nxt[1] - p_end[1]) * s])
            outer = np.array(pts, dtype=np.float64)
            th = np.linspace(0, 2 * math.pi, 36, endpoint=False)
            rh_b = min(w, h) * 0.048
            for sx in (-1.0, 1.0):
                for sy in (-1.0, 1.0):
                    holes.append(np.column_stack([
                        cx + sx * (0.34 * rw) + rh_b * np.cos(th),
                        cy + sy * (0.36 * rh) + rh_b * np.sin(th),
                    ]))

        else:
            # Default 'bodice_wood': contoured wooden cabinetry / garment template + central circular hole & key slot
            t = np.linspace(0, 2 * math.pi, n_outer, endpoint=False)
            xs = cx + (0.482 * w) * np.cos(t) + (0.028 * w) * np.cos(3 * t)
            ys = cy + (0.488 * h) * np.sin(t) + (0.016 * h) * np.sin(2 * t)
            outer = np.column_stack([xs, ys])
            th = np.linspace(0, 2 * math.pi, 52, endpoint=False)
            r1 = min(w, h) * 0.095
            r2 = min(w, h) * 0.065
            holes.append(np.column_stack([cx + r1 * np.cos(th), cy - 0.22 * h + r1 * np.sin(th)]))
            holes.append(np.column_stack([cx + r2 * np.cos(th), cy + 0.24 * h + r2 * np.sin(th)]))

        self._virtual_outer = outer
        self._virtual_holes = holes if self.setup.detect_inner_holes else []

    # --------------------------------------------------------------------------
    # LIVE COAXIAL 5MP CAMERA VIEWPORT DATA (WORKS AT ANY GANTRY POSITION!)
    # --------------------------------------------------------------------------
    def get_camera_viewport_snapshot(self) -> Dict[str, Any]:
        """
        Computes what the 5MP OV5647 downward camera currently sees inside its 112.6 x 84.5 mm FOV
        at the gantry's live `(mx, my)` position, so the UI renders a true-to-life live optical feed!
        """
        mx, my = self.gantry.mpos_mm
        hx = 0.5 * self.cfg.fov_x_mm
        hy = 0.5 * self.cfg.fov_y_mm

        def clip_loop_local(loop: np.ndarray) -> List[List[float]]:
            if len(loop) == 0:
                return []
            # Return local offsets (dx_mm, dy_mm) from camera center for rendering on camera canvas
            rel = loop - np.array([mx, my])
            # Keep all vertices of small/medium polygons so filled template polygon clips accurately on HTML5 Canvas
            step = max(1, len(rel) // 180)
            return [[round(float(p[0]), 2), round(float(p[1]), 2)] for p in rel[::step]]

        with self._lock:
            v_outer = self._virtual_outer.copy()
            v_holes = [h.copy() for h in self._virtual_holes]

        # Find nearest template edge point to camera optical axis (mx, my)
        best_dist = 9999.0
        nearest_dx, nearest_dy = 0.0, 0.0
        for loop in [v_outer] + v_holes:
            if len(loop) == 0:
                continue
            dvec = loop - np.array([mx, my])
            dists = np.hypot(dvec[:, 0], dvec[:, 1])
            idx = int(np.argmin(dists))
            if float(dists[idx]) < best_dist:
                best_dist = float(dists[idx])
                nearest_dx = float(dvec[idx, 0])
                nearest_dy = float(dvec[idx, 1])

        in_fov = (abs(nearest_dx) <= hx) and (abs(nearest_dy) <= hy)
        return {
            "cam_center_mm": [round(mx, 2), round(my, 2)],
            "fov_mm": [self.cfg.fov_x_mm, self.cfg.fov_y_mm],
            "ring_led_on": self.gantry.ring_led_on,
            "material": self.setup.material,
            "edge_locked": bool(in_fov and best_dist <= 38.0),
            "nearest_edge_offset_mm": [round(nearest_dx, 2), round(nearest_dy, 2)],
            "nearest_edge_dist_mm": round(best_dist, 2),
            "template_outer_local": clip_loop_local(v_outer),
            "template_holes_local": [clip_loop_local(h) for h in v_holes],
        }

    # --------------------------------------------------------------------------
    # REALTIME SCAN EXECUTION -> LIVE STREAM -> POST-SCAN CHECK-OK REVIEW
    # --------------------------------------------------------------------------
    def start_realtime_scan(self) -> None:
        if self.gantry.state == "ALARM":
            raise RuntimeError("Máy đang ở trạng thái ALARM! Hãy nhấn 'Reset Alarm' trước khi quét.")
        if self.gantry.is_busy():
            raise RuntimeError(f"Cổng trục đang bận ({self.gantry.state}). Hãy dừng lệnh hiện tại trước.")

        pred = self.setup.predict_envelope(self.cfg)
        if not pred["fits_machine_travel"]:
            raise RuntimeError("Khung bao khổ rập vượt quá giới hạn hành trình máy! Hãy kiểm tra lại Khổ Rập & Gốc Đặt.")

        with self._lock:
            self._rebuild_virtual_template()
            self._raw_outer_pts = []
            self._raw_holes = []
            self._raster_scanlines = []
            self.approved_ok = False
            self.progress_pct = 0.0
            self.scan_phase = "SCANNING"
            self.scan_substage = "Đang bật Vòng LED Ø66mm & di chuyển vào điểm bắt biên..."
            self._scan_started_ts = time.time()
            self._scan_duration_s = 0.0

        def _scan_worker():
            rng = np.random.default_rng(2026)
            self.gantry.set_ring_led(True)
            if self.camera_mgr is not None:
                self.camera_mgr.set_auto_machine_view(True)

            # Wait up to 7.0s for real hardware camera feed so we NEVER scan blind!
            use_real_camera = False
            if self.camera_mgr is not None and self.cfg.camera_source_mode != "sim":
                with self._lock:
                    self.scan_substage = "Đang kết nối & đồng bộ khung hình Camera thực (3MP)..."
                self._emit_event()
                t_w0 = time.perf_counter()
                while (time.perf_counter() - t_w0) < 7.0:
                    if self.gantry._abort_flag.is_set():
                        self._handle_scan_aborted()
                        return
                    if self.camera_mgr.is_real_hardware_feed and self.camera_mgr.get_latest_raw_bgr() is not None:
                        use_real_camera = True
                        break
                    if (not self.gantry.remote_connected) and self.gantry.simulate and self.cfg.connection_mode != "remote_board":
                        break
                    time.sleep(0.08)
                if self.camera_mgr.is_real_hardware_feed and self.camera_mgr.get_latest_raw_bgr() is not None:
                    use_real_camera = True

            on_real_machine = bool(use_real_camera or self.gantry.remote_connected or (not self.gantry.simulate))
            is_single_shot = bool(pred.get("single_frame_mode", False))

            self.gantry.log(
                f"[LAK SCAN] Bắt đầu {'CHỤP TĨNH FULL CAM ≤100mm (0mm chạy trục)' if is_single_shot else 'quét rập'} '{self.setup.pattern_code}' "
                f"({'CAMERA THỰC 3MP + KHỬ LÓA BÀN ĐEN' if on_real_machine else 'MÔ PHỎNG OFFLINE'} — "
                f"Khổ {self.setup.expected_width_x_mm:.0f}×{self.setup.expected_length_y_mm:.0f} mm)."
            )

            try:
                if is_single_shot:
                    # ==========================================================
                    # SINGLE-FRAME FULL-CAM INSTANT CAPTURE (SMALL PART <= 100mm)
                    # ZERO X/Y GANTRY MOTION! Captures 4-frame HD median in ~0.2s!
                    # ==========================================================
                    if on_real_machine and HAS_CV2 and self.camera_mgr is not None:
                        with self._lock:
                            self.scan_substage = "Vật nhỏ ≤100mm: Đang chụp tĩnh Full Cam HD (4 khung khử nhiễu & lọc ánh đèn bàn đen)..."
                            self.progress_pct = 35.0
                        self._emit_event()

                        W_hd = 1280
                        frames_hd = []
                        for _ in range(3):
                            frm_i = self.camera_mgr.get_latest_raw_bgr()
                            if frm_i is not None:
                                h_i, w_i = frm_i.shape[:2]
                                h_t = max(240, int(round(h_i * (float(W_hd) / float(w_i)))))
                                frames_hd.append(cv2.resize(frm_i, (W_hd, h_t), interpolation=cv2.INTER_AREA))
                            time.sleep(0.035)

                        if frames_hd:
                            if len(frames_hd) >= 2:
                                acc = np.zeros_like(frames_hd[0], dtype=np.uint16)
                                for f_item in frames_hd:
                                    acc += f_item.astype(np.uint16)
                                med_bgr = (acc // len(frames_hd)).astype(np.uint8)
                            else:
                                med_bgr = frames_hd[-1]
                            fg_hd, eb_hd, prev_rgb, _, edge_meta = self._segment_real_frame_foreground(med_bgr, None, work_w=W_hd)
                            mx_now, my_now = self.gantry.mpos_mm
                            with self._lock:
                                self._last_single_shot_bgr = med_bgr.copy()
                                self._last_single_shot_mpos = (mx_now, my_now)
                            s_outer, s_holes = self._extract_single_shot_contours(fg_hd, mx_now, my_now, float(pred["estimates"]["optical_depth_scale"]))

                            self.gantry.set_ring_led(False)
                            with self._lock:
                                self._last_scan_cam_rgb = prev_rgb
                                self._last_cam_edge = edge_meta
                                self._raw_outer_pts = s_outer
                                self._raw_holes = s_holes
                                self._scan_duration_s = round(time.time() - self._scan_started_ts, 2)
                                self.progress_pct = 100.0
                                if len(self._raw_outer_pts) >= 4:
                                    self.scan_phase = "REVIEW_READY"
                                    self.scan_substage = (
                                        f"Đã bắt biên tức thì từ Full Cam ({len(self._raw_outer_pts)} điểm, 0mm chạy máy, đã lọc ánh đèn)! "
                                        "Kiểm tra & bấm 'Xác Nhận Biên Dạng OKEI' để xuất DWG/DXF."
                                    )
                                else:
                                    self.scan_phase = "IDLE"
                                    self.scan_substage = (
                                        "Đã lọc sạch ánh đèn mặt bàn đen — Chưa thấy vật thể có cạnh sắc nét trong khung Cam! "
                                        "Hãy đặt phôi dưới tâm Camera rồi bấm chụp lại."
                                    )
                            self.gantry.log(
                                f"[FULL-CAM ≤100mm] Hoàn tất chụp tĩnh không chạy máy sau {self._scan_duration_s:.2f}s: "
                                f"{len(self._raw_outer_pts)} điểm biên ngoài, {len(self._raw_holes)} lỗ trong."
                            )
                            self._emit_event()
                            return
                    else:
                        # Offline simulated instant single-frame capture (0mm gantry motion!)
                        with self._lock:
                            v_o = self._virtual_outer.copy()
                            v_h = [h.copy() for h in self._virtual_holes]
                        noisy_o = v_o + rng.normal(0.0, 0.03, size=v_o.shape)
                        noisy_h = [h + rng.normal(0.0, 0.025, size=h.shape) for h in v_h]
                        time.sleep(0.18)
                        self.gantry.set_ring_led(False)
                        with self._lock:
                            self._raw_outer_pts = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in noisy_o]
                            self._raw_holes = [
                                {"id": idx_h + 1, "enabled": True, "points": [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in ha]}
                                for idx_h, ha in enumerate(noisy_h)
                            ]
                            self._scan_duration_s = round(time.time() - self._scan_started_ts, 2)
                            self.progress_pct = 100.0
                            self.scan_phase = "REVIEW_READY"
                            self.scan_substage = "Chụp tĩnh Full Cam ≤100mm hoàn tất (0mm chạy trục)! Bấm 'Xác Nhận Biên Dạng OKEI' để xuất file."
                        self._emit_event()
                        return

                if on_real_machine:
                    # ==========================================================
                    # REAL CAMERA STITCHED WORLD MOSAIC + LIVE CONTOUR EXTRACTION
                    # ==========================================================
                    env = pred["scan_envelope_mm"]
                    x0, y0 = env["clamped_x_min"], env["clamped_y_min"]
                    x1, y1 = env["clamped_x_max"], env["clamped_y_max"]
                    env_w = max(40.0, x1 - x0)
                    env_h = max(40.0, y1 - y0)

                    # Adaptive millimeter grid resolution (0.45..0.90 mm/px) so mosaic is fast & sharp
                    res_mm = max(0.45, min(1.0, max(env_w, env_h) / 1500.0))
                    gw = max(80, int(math.ceil(env_w / res_mm)))
                    gh = max(80, int(math.ceil(env_h / res_mm)))
                    world_votes = np.zeros((gh, gw), dtype=np.int16)
                    world_observed = np.zeros((gh, gw), dtype=np.uint8)
                    world_edge_hits = np.zeros((gh, gw), dtype=np.uint8)
                    stitch_lock = threading.Lock()
                    bg_bright_locked: Optional[bool] = None
                    active_prog_pct: float = 0.0

                    # Serpentine continuous rows across scan envelope (1 smooth linear move per row + concurrent 14 Hz capture!)
                    step_y = max(34.0, self.cfg.fov_y_mm * 0.72)
                    ys = list(np.arange(y0 + 0.45 * self.cfg.fov_y_mm, max(y0 + 0.45 * self.cfg.fov_y_mm + 0.1, y1 - 0.35 * self.cfg.fov_y_mm + step_y * 0.4), step_y))
                    if not ys:
                        ys = [0.5 * (y0 + y1)]
                    sx_min = x0 + min(0.42 * self.cfg.fov_x_mm, 0.35 * env_w)
                    sx_max = max(sx_min + 1.0, x1 - min(0.42 * self.cfg.fov_x_mm, 0.35 * env_w))

                    def _extract_contours_from_mask(mask_bin: np.ndarray, min_a_px: float) -> Tuple[List[List[float]], List[Dict[str, Any]]]:
                        cnts_w, hier_w = cv2.findContours(mask_bin, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
                        out_pts: List[List[float]] = []
                        out_holes: List[Dict[str, Any]] = []
                        if not cnts_w or hier_w is None:
                            return out_pts, out_holes
                        h_arr = hier_w[0]
                        obs_px = max(1.0, float(np.count_nonzero(world_observed)))
                        best_i = -1
                        best_area = 0.0
                        for ci, c_item in enumerate(cnts_w):
                            if h_arr[ci][3] == -1:
                                a_px = cv2.contourArea(c_item)
                                # Reject degenerately huge background block (>93% of observed mosaic when multi-tile)
                                if a_px >= min_a_px and a_px > best_area and (a_px <= 0.94 * obs_px or obs_px < 4000):
                                    best_area = a_px
                                    best_i = ci
                        if best_i >= 0:
                            c_main = cnts_w[best_i][:, 0, :]
                            step_pt = max(1, len(c_main) // 360)
                            out_pts = [
                                [round(float(x0 + p[0] * res_mm), 3), round(float(y0 + p[1] * res_mm), 3)]
                                for p in c_main[::step_pt]
                            ]
                            if self.setup.detect_inner_holes:
                                hid = 1
                                min_hole_px = max(14.0, 40.0 / (res_mm * res_mm))
                                for ci, c_item in enumerate(cnts_w):
                                    if h_arr[ci][3] == best_i and cv2.contourArea(c_item) >= min_hole_px:
                                        ch_pts = c_item[:, 0, :]
                                        st_h = max(1, len(ch_pts) // 90)
                                        out_holes.append({
                                            "id": hid,
                                            "enabled": True,
                                            "points": [
                                                [round(float(x0 + p[0] * res_mm), 3), round(float(y0 + p[1] * res_mm), 3)]
                                                for p in ch_pts[::st_h]
                                            ],
                                        })
                                        hid += 1
                        return out_pts, out_holes

                    def _sample_and_stitch_at_current_pos(prog_val: float, force_stitch: bool = False) -> None:
                        nonlocal bg_bright_locked
                        bgr = self.camera_mgr.get_latest_raw_bgr() if self.camera_mgr is not None else None
                        if bgr is None or not HAS_CV2:
                            with self._lock:
                                self.progress_pct = max(self.progress_pct, round(prog_val, 1))
                            self._emit_event()
                            return

                        mx_now, my_now = self.gantry.mpos_mm
                        fg, edge_band, prev_rgb, bg_is_b, edge_meta = self._segment_real_frame_foreground(bgr, bg_bright_locked)

                        in_env_now = (x0 - 15.0 <= mx_now <= x1 + 15.0) and (y0 - 15.0 <= my_now <= y1 + 15.0)
                        new_outer: List[List[float]] = []
                        new_holes: List[Dict[str, Any]] = []

                        if force_stitch or in_env_now:
                            if bg_bright_locked is None:
                                bg_bright_locked = bg_is_b

                            # Crop central 86% of camera FOV (avoids outer lens distortion) & flip Y so row 0 = y_min
                            fh_m, fw_m = fg.shape[:2]
                            cx_pad, cy_pad = int(fw_m * 0.07), int(fh_m * 0.07)
                            fg_core = fg[cy_pad : fh_m - cy_pad, cx_pad : fw_m - cx_pad][::-1, :]
                            eb_core = edge_band[cy_pad : fh_m - cy_pad, cx_pad : fw_m - cx_pad][::-1, :]

                            parallax_sc = float(pred["estimates"]["optical_depth_scale"]) * max(0.05, float(self.cfg.manual_scale_factor))
                            eff_fov_x = self.cfg.fov_x_mm * 0.86 * parallax_sc
                            eff_fov_y = self.cfg.fov_y_mm * 0.86 * parallax_sc
                            wx_a = mx_now - 0.5 * eff_fov_x
                            wy_a = my_now - 0.5 * eff_fov_y
                            gx0 = int(round((wx_a - x0) / res_mm))
                            gy0 = int(round((wy_a - y0) / res_mm))
                            pw_g = max(8, int(round(eff_fov_x / res_mm)))
                            ph_g = max(8, int(round(eff_fov_y / res_mm)))

                            patch_fg = cv2.resize(fg_core, (pw_g, ph_g), interpolation=cv2.INTER_NEAREST)
                            patch_eb = cv2.resize(eb_core, (pw_g, ph_g), interpolation=cv2.INTER_NEAREST)

                            sx0 = max(0, -gx0)
                            sy0 = max(0, -gy0)
                            dx0 = max(0, gx0)
                            dy0 = max(0, gy0)
                            cw_p = min(pw_g - sx0, gw - dx0)
                            ch_p = min(ph_g - sy0, gh - dy0)

                            with stitch_lock:
                                if cw_p > 2 and ch_p > 2:
                                    sub_fg = patch_fg[sy0 : sy0 + ch_p, sx0 : sx0 + cw_p]
                                    sub_eb = patch_eb[sy0 : sy0 + ch_p, sx0 : sx0 + cw_p]
                                    world_observed[dy0 : dy0 + ch_p, dx0 : dx0 + cw_p] = 1
                                    vote_delta = np.where(sub_fg > 127, np.int16(2), np.int16(-1))
                                    world_votes[dy0 : dy0 + ch_p, dx0 : dx0 + cw_p] = np.clip(
                                        world_votes[dy0 : dy0 + ch_p, dx0 : dx0 + cw_p] + vote_delta, -6, 12
                                    )
                                    eb_delta = np.where(sub_eb > 127, np.int16(2), np.int16(0))
                                    world_edge_hits[dy0 : dy0 + ch_p, dx0 : dx0 + cw_p] = np.clip(
                                        world_edge_hits[dy0 : dy0 + ch_p, dx0 : dx0 + cw_p].astype(np.int16) + eb_delta, 0, 12
                                    ).astype(np.uint8)

                                min_area_px = max(24.0, 95.0 / (res_mm * res_mm))
                                w_mask = ((world_votes > 0).astype(np.uint8)) * 255
                                w_mask = cv2.morphologyEx(w_mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
                                new_outer, new_holes = _extract_contours_from_mask(w_mask, min_area_px)

                                # Automatic Canny Edge Mosaic Fallback when Otsu fills whole FOV or low-contrast wood/plastic
                                if not new_outer and np.count_nonzero(world_edge_hits >= 2) > 35:
                                    e_mask = ((world_edge_hits >= 2).astype(np.uint8)) * 255
                                    e_mask = cv2.morphologyEx(e_mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
                                    new_outer, new_holes = _extract_contours_from_mask(e_mask, max(16.0, min_area_px * 0.35))

                        with self._lock:
                            self._last_scan_cam_rgb = prev_rgb
                            self._last_cam_edge = edge_meta
                            if not self._raster_scanlines or math.hypot(
                                mx_now - self._raster_scanlines[-1][0], my_now - self._raster_scanlines[-1][1]
                            ) >= 3.0:
                                self._raster_scanlines.append([round(mx_now, 2), round(my_now, 2)])
                            if new_outer:
                                self._raw_outer_pts = new_outer
                                self._raw_holes = new_holes
                            self.progress_pct = max(self.progress_pct, round(prog_val, 1))
                        self._emit_event()

                    # Concurrent 14 Hz live optical point sampler running smoothly DURING continuous gantry motion!
                    sampler_stop = threading.Event()
                    cur_row_meta = {"idx": 0, "ry": ys[0], "sx": sx_min, "ex": sx_max, "active": False}

                    def _live_sampler_loop() -> None:
                        while not sampler_stop.is_set() and not self.gantry._abort_flag.is_set():
                            rm = dict(cur_row_meta)
                            mx_c, my_c = self.gantry.mpos_mm
                            if rm["active"]:
                                span = max(1.0, abs(rm["ex"] - rm["sx"]))
                                frac = max(0.0, min(1.0, abs(mx_c - rm["sx"]) / span))
                                p_now = 100.0 * ((rm["idx"] + frac) / float(len(ys)))
                                _sample_and_stitch_at_current_pos(p_now, force_stitch=True)
                                with self._lock:
                                    self.scan_substage = (
                                        f"Hàng {rm['idx'] + 1}/{len(ys)} (X={mx_c:.0f}, Y={my_c:.0f}) — "
                                        f"Đã bắt {len(self._raw_outer_pts)} điểm biên ({len(self._raw_holes)} lỗ)..."
                                    )
                            else:
                                _sample_and_stitch_at_current_pos(active_prog_pct, force_stitch=False)
                            sampler_stop.wait(0.075)

                    # Capture an immediate t=0 frame before motion even begins!
                    _sample_and_stitch_at_current_pos(1.0, force_stitch=True)
                    sampler_thread = threading.Thread(target=_live_sampler_loop, daemon=True)
                    sampler_thread.start()
                    try:
                        for row_idx, ry in enumerate(ys):
                            start_x = sx_min if (row_idx % 2 == 0) else sx_max
                            end_x = sx_max if (row_idx % 2 == 0) else sx_min
                            active_prog_pct = 100.0 * (row_idx / float(len(ys)))
                            cur_row_meta.update({"idx": row_idx, "ry": ry, "sx": start_x, "ex": end_x, "active": False})
                            with self._lock:
                                self.scan_substage = (
                                    f"Di chuyển vào đầu hàng {row_idx + 1}/{len(ys)} (Y={ry:.0f} mm) — "
                                    f"Đã bắt {len(self._raw_outer_pts)} điểm biên..."
                                )
                            self._emit_event()

                            if not self.gantry.move_linear_blocking(float(start_x), float(ry), self.cfg.default_jog_mm_s * 1.35):
                                sampler_stop.set()
                                self._handle_scan_aborted()
                                return

                            cur_row_meta["active"] = True
                            _sample_and_stitch_at_current_pos(active_prog_pct, force_stitch=True)

                            # Smooth single continuous row sweep while _live_sampler_loop captures at ~14 Hz!
                            if not self.gantry.move_linear_blocking(float(end_x), float(ry), self.cfg.scan_feed_mm_s * 1.25):
                                sampler_stop.set()
                                self._handle_scan_aborted()
                                return

                            active_prog_pct = 100.0 * ((row_idx + 1.0) / float(len(ys)))
                            _sample_and_stitch_at_current_pos(active_prog_pct, force_stitch=True)
                    finally:
                        sampler_stop.set()
                        sampler_thread.join(timeout=0.8)

                    self.gantry.set_ring_led(False)
                    with self._lock:
                        self._scan_duration_s = round(time.time() - self._scan_started_ts, 2)
                        self.progress_pct = 100.0
                        if len(self._raw_outer_pts) >= 4:
                            self.scan_phase = "REVIEW_READY"
                            self.scan_substage = "Quét Camera thực hoàn tất 100%! Hãy kiểm tra biên dạng & bấm 'Xác Nhận Biên Dạng OKEI' để xuất DWG/DXF."
                        else:
                            self.scan_phase = "IDLE"
                            self.scan_substage = "Camera thực chưa thấy vật thể có độ tương phản trong vùng quét (kiểm tra vị trí phôi & ánh sáng LED)."
                    self.gantry.log(
                        f"[LAK SCAN] Quét Camera thực hoàn tất: {len(self._raw_outer_pts)} điểm biên ngoài, {len(self._raw_holes)} lỗ trong sau {self._scan_duration_s:.1f}s."
                    )
                    self._emit_event()
                    return

                # ==============================================================
                # OFFLINE DESKTOP SIMULATION MODE (ONLY WHEN NO REAL BOARD/CAM)
                # ==============================================================
                self._run_offline_simulated_scan(pred, rng)
            finally:
                if self.camera_mgr is not None:
                    self.camera_mgr.set_auto_machine_view(False)

        self.gantry._launch_background_motion(_scan_worker, "SCANNING")

    def _run_offline_simulated_scan(self, pred: Dict[str, Any], rng: Any) -> None:
        with self._lock:
            v_outer = self._virtual_outer.copy()
            v_holes = [h.copy() for h in self._virtual_holes]

        # Add realistic sub-pixel optical measurement jitter (+-0.04 mm)
        noisy_outer = v_outer + rng.normal(0.0, 0.045, size=v_outer.shape)
        noisy_holes = [h + rng.normal(0.0, 0.035, size=h.shape) for h in v_holes]

        total_pts = len(noisy_outer) + sum(len(h) for h in noisy_holes)
        done_pts = 0

        if self.setup.scan_mode == "raster_roi":
            env = pred["scan_envelope_mm"]
            x0, y0 = env["clamped_x_min"], env["clamped_y_min"]
            x1, y1 = env["clamped_x_max"], env["clamped_y_max"]
            step_y = max(38.0, self.cfg.fov_y_mm * 0.72)
            ys = list(np.arange(y0 + 0.5 * step_y, y1 + 0.1, step_y))
            if not ys:
                ys = [0.5 * (y0 + y1)]

            outer_captured = np.zeros(len(noisy_outer), dtype=bool)
            holes_captured = [np.zeros(len(h), dtype=bool) for h in noisy_holes]
            with self._lock:
                self._raw_holes = [
                    {"id": i + 1, "enabled": True, "points": []} for i in range(len(noisy_holes))
                ]

            for row_idx, ry in enumerate(ys):
                sx = x0 if (row_idx % 2 == 0) else x1
                ex = x1 if (row_idx % 2 == 0) else x0
                with self._lock:
                    self.scan_substage = f"Quét lưới ROI hàng {row_idx + 1}/{len(ys)} (Y = {ry:.1f} mm)..."
                if not self.gantry.move_linear_blocking(sx, float(ry), self.cfg.default_jog_mm_s * 1.4):
                    self._handle_scan_aborted()
                    return

                n_seg = 18
                for k in range(1, n_seg + 1):
                    tx = sx + (ex - sx) * (k / float(n_seg))
                    if not self.gantry.move_linear_blocking(tx, float(ry), self.cfg.scan_feed_mm_s * 1.55):
                        self._handle_scan_aborted()
                        return
                    hx, hy = 0.52 * self.cfg.fov_x_mm, 0.52 * self.cfg.fov_y_mm
                    in_o = (np.abs(noisy_outer[:, 0] - tx) <= hx) & (np.abs(noisy_outer[:, 1] - ry) <= hy)
                    outer_captured |= in_o
                    for hi, h_arr in enumerate(noisy_holes):
                        in_h = (np.abs(h_arr[:, 0] - tx) <= hx) & (np.abs(h_arr[:, 1] - ry) <= hy)
                        holes_captured[hi] |= in_h

                    with self._lock:
                        self._raster_scanlines.append([round(tx, 2), round(float(ry), 2)])
                        idx_o = np.where(outer_captured)[0]
                        self._raw_outer_pts = [[round(float(noisy_outer[i, 0]), 3), round(float(noisy_outer[i, 1]), 3)] for i in idx_o]
                        for hi, h_arr in enumerate(noisy_holes):
                            idx_h = np.where(holes_captured[hi])[0]
                            self._raw_holes[hi]["points"] = [
                                [round(float(h_arr[i, 0]), 3), round(float(h_arr[i, 1]), 3)] for i in idx_h
                            ]
                        self.progress_pct = round(100.0 * ((row_idx + k / float(n_seg)) / float(len(ys))), 1)
                    self._emit_event()

            with self._lock:
                self._raw_outer_pts = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in noisy_outer]
                for hi, h_arr in enumerate(noisy_holes):
                    self._raw_holes[hi]["points"] = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in h_arr]
        else:
            start_pt = noisy_outer[0]
            if not self.gantry.move_linear_blocking(float(start_pt[0]), float(start_pt[1]), self.cfg.default_jog_mm_s * 1.4):
                self._handle_scan_aborted()
                return

            with self._lock:
                self.scan_substage = "Đang bám biên ngoài 360° (Realtime Contour Tracking)..."
            self._emit_event()

            batch_sz = 4
            for idx in range(0, len(noisy_outer), batch_sz):
                chunk = noisy_outer[idx : idx + batch_sz]
                target_pt = chunk[-1]
                if not self.gantry.move_linear_blocking(
                    float(target_pt[0]), float(target_pt[1]), self.cfg.scan_feed_mm_s * 1.65
                ):
                    self._handle_scan_aborted()
                    return
                with self._lock:
                    for p in chunk:
                        self._raw_outer_pts.append([round(float(p[0]), 3), round(float(p[1]), 3)])
                    done_pts += len(chunk)
                    self.progress_pct = round(100.0 * done_pts / max(1, total_pts), 1)
                self._emit_event()

            self.gantry.move_linear_blocking(float(start_pt[0]), float(start_pt[1]), self.cfg.scan_feed_mm_s * 1.5)

            for hi, h_arr in enumerate(noisy_holes):
                with self._lock:
                    self.scan_substage = f"Đang quét lỗ khoét / dấu định vị bên trong ({hi + 1}/{len(noisy_holes)})..."
                    self._raw_holes.append({"id": hi + 1, "enabled": True, "points": []})
                self._emit_event()

                hp0 = h_arr[0]
                if not self.gantry.move_linear_blocking(float(hp0[0]), float(hp0[1]), self.cfg.default_jog_mm_s * 1.4):
                    self._handle_scan_aborted()
                    return

                h_batch = 3
                for idx in range(0, len(h_arr), h_batch):
                    chunk = h_arr[idx : idx + h_batch]
                    tpt = chunk[-1]
                    if not self.gantry.move_linear_blocking(
                        float(tpt[0]), float(tpt[1]), self.cfg.scan_feed_mm_s * 1.25
                    ):
                        self._handle_scan_aborted()
                        return
                    with self._lock:
                        for p in chunk:
                            self._raw_holes[hi]["points"].append([round(float(p[0]), 3), round(float(p[1]), 3)])
                        done_pts += len(chunk)
                        self.progress_pct = round(100.0 * done_pts / max(1, total_pts), 1)
                    self._emit_event()

        self.gantry.set_ring_led(False)
        with self._lock:
            self._scan_duration_s = round(time.time() - self._scan_started_ts, 2)
            self.progress_pct = 100.0
            self.scan_phase = "REVIEW_READY"
            self.scan_substage = "Quét hoàn tất 100%! Hãy kiểm tra biên dạng & bấm 'Xác Nhận Biên Dạng OKEI' để mở xuất DWG / DXF."
        self.gantry.log(
            f"[LAK SCAN] Đã thu xong biên dạng ({len(self._raw_outer_pts)} điểm biên ngoài, {len(self._raw_holes)} lỗ trong) sau {self._scan_duration_s:.1f}s -> Chờ duyệt Check-OK!"
        )
        self._emit_event()

    def _handle_scan_aborted(self) -> None:
        self.gantry.set_ring_led(False)
        if self.camera_mgr is not None:
            self.camera_mgr.set_auto_machine_view(False)
        with self._lock:
            self._last_scan_cam_rgb = None
            kept = len(self._raw_outer_pts)
            self.approved_ok = False
            if kept >= 4:
                self.scan_phase = "REVIEW_READY"
                self.scan_substage = f"Đã dừng quét sớm — Giữ lại {kept} điểm biên đã thu được để kiểm tra!"
            else:
                self.scan_phase = "IDLE"
                self.scan_substage = "Đã dừng lượt quét."
        self.gantry.log(f"[LAK SCAN] Đã dừng lượt quét (đã giữ {kept} điểm biên).", level="WARN")
        self._emit_event()

    # --------------------------------------------------------------------------
    # POST-SCAN INTERACTIVE QUALITY CHECK, SMOOTHING & APPROVAL GATE
    # --------------------------------------------------------------------------
    def _extract_single_shot_contours(
        self, mask_hd: np.ndarray, mx_now: float, my_now: float, parallax_sc: float
    ) -> Tuple[List[List[float]], List[Dict[str, Any]]]:
        H_hd, W_act = mask_hd.shape[:2]
        eff_sc = parallax_sc * max(0.05, float(self.cfg.manual_scale_factor))
        mm_px_x = (self.cfg.fov_x_mm / float(W_act)) * eff_sc
        mm_px_y = (self.cfg.fov_y_mm / float(H_hd)) * eff_sc
        cnts_s, hier_s = cv2.findContours(mask_hd, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        out_p: List[List[float]] = []
        out_h: List[Dict[str, Any]] = []
        if not cnts_s or hier_s is None:
            return out_p, out_h
        h_s = hier_s[0]
        min_px = max(40.0, 22.0 / max(1e-5, mm_px_x * mm_px_y))
        max_px = 0.92 * float(W_act * H_hd)
        best_idx = -1
        best_score = -1.0
        cx_f, cy_f = 0.5 * W_act, 0.5 * H_hd
        for ci, c_it in enumerate(cnts_s):
            if h_s[ci][3] != -1:
                continue
            a_px = cv2.contourArea(c_it)
            if a_px < min_px or a_px > max_px:
                continue
            M = cv2.moments(c_it)
            if M["m00"] > 0:
                mcx, mcy = M["m10"] / M["m00"], M["m01"] / M["m00"]
                dist_c = math.hypot((mcx - cx_f) / W_act, (mcy - cy_f) / H_hd)
            else:
                dist_c = 0.5
            score = a_px / (1.0 + 1.8 * dist_c)
            if score > best_score:
                best_score = score
                best_idx = ci

        if best_idx >= 0:
            cm = cnts_s[best_idx][:, 0, :]
            st_p = max(1, len(cm) // 420)
            out_p = [
                [
                    round(float(mx_now + (p[0] - cx_f) * mm_px_x), 3),
                    round(float(my_now - (p[1] - cy_f) * mm_px_y), 3),
                ]
                for p in cm[::st_p]
            ]
            if self.setup.detect_inner_holes:
                hid = 1
                min_h_px = max(20.0, 3.8 / max(1e-5, mm_px_x * mm_px_y))
                for ci, c_it in enumerate(cnts_s):
                    if h_s[ci][3] == best_idx and cv2.contourArea(c_it) >= min_h_px:
                        hp = c_it[:, 0, :]
                        st_h = max(1, len(hp) // 110)
                        out_h.append({
                            "id": hid,
                            "enabled": True,
                            "points": [
                                [
                                    round(float(mx_now + (p[0] - cx_f) * mm_px_x), 3),
                                    round(float(my_now - (p[1] - cy_f) * mm_px_y), 3),
                                ]
                                for p in hp[::st_h]
                            ],
                        })
                        hid += 1
        return out_p, out_h

    def set_top_face_ratio(self, pct: float) -> Dict[str, Any]:
        """Adjusts Top-Face Plateau & Table-Reflection Rejection level (`35%..92%`) live!"""
        val = max(0.35, min(0.92, float(pct) / 100.0 if float(pct) > 1.5 else float(pct)))
        with self._lock:
            self.top_face_ratio = val
            self._idle_preview_ts = 0.0
            saved_bgr = self._last_single_shot_bgr.copy() if self._last_single_shot_bgr is not None else None
            saved_mpos = self._last_single_shot_mpos
            cur_phase = self.scan_phase

        # Live re-compute captured <=100mm single-shot contour as user drags the slider!
        if saved_bgr is not None and HAS_CV2 and cur_phase in ("REVIEW_READY", "IDLE") and self.setup.predict_envelope(self.cfg).get("single_frame_mode"):
            fg_hd, _, prev_rgb, _, edge_meta = self._segment_real_frame_foreground(saved_bgr, None, work_w=saved_bgr.shape[1])
            psc = float(self.setup.predict_envelope(self.cfg)["estimates"]["optical_depth_scale"])
            s_outer, s_holes = self._extract_single_shot_contours(fg_hd, saved_mpos[0], saved_mpos[1], psc)
            with self._lock:
                self._last_scan_cam_rgb = prev_rgb
                self._last_cam_edge = edge_meta
                self._raw_outer_pts = s_outer
                self._raw_holes = s_holes
                self.approved_ok = False
                self.scan_phase = "REVIEW_READY" if len(s_outer) >= 4 else "IDLE"
        self._emit_event()
        return self.get_scan_snapshot()

    def set_grid_and_scale(
        self,
        grid_visible: Optional[bool] = None,
        grid_size_mm: Optional[float] = None,
        manual_scale_factor: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Updates customizable Grid cell size (`mm`) and manual Scale ratio (`manual_scale_factor`),
        persists to `lak_settings.json`, and immediately rescales any active scanned contour on screen!
        """
        with self._lock:
            old_scale = max(0.05, float(self.cfg.manual_scale_factor))
            if grid_visible is not None:
                self.cfg.grid_visible = bool(grid_visible)
            if grid_size_mm is not None:
                self.cfg.grid_size_mm = max(0.5, min(500.0, float(grid_size_mm)))
            new_scale = old_scale
            if manual_scale_factor is not None:
                new_scale = max(0.05, min(20.0, float(manual_scale_factor)))
                self.cfg.manual_scale_factor = round(new_scale, 6)
            self.cfg.save()

            ratio_delta = new_scale / old_scale
            if abs(ratio_delta - 1.0) > 1e-6 and self._raw_outer_pts:
                arr_o = np.array(self._raw_outer_pts, dtype=np.float64)
                cx_m = 0.5 * (float(arr_o[:, 0].min()) + float(arr_o[:, 0].max()))
                cy_m = 0.5 * (float(arr_o[:, 1].min()) + float(arr_o[:, 1].max()))
                arr_o[:, 0] = cx_m + (arr_o[:, 0] - cx_m) * ratio_delta
                arr_o[:, 1] = cy_m + (arr_o[:, 1] - cy_m) * ratio_delta
                self._raw_outer_pts = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in arr_o]
                for h_item in self._raw_holes:
                    if h_item.get("points"):
                        ah = np.array(h_item["points"], dtype=np.float64)
                        ah[:, 0] = cx_m + (ah[:, 0] - cx_m) * ratio_delta
                        ah[:, 1] = cy_m + (ah[:, 1] - cy_m) * ratio_delta
                        h_item["points"] = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in ah]
                self.approved_ok = False

        if manual_scale_factor is not None and abs(ratio_delta - 1.0) > 1e-6:
            self.gantry.log(
                f"[SCALE & LƯỚI] Đã áp dụng Tỷ lệ Scale = ×{self.cfg.manual_scale_factor:.4f} | Ô lưới = {self.cfg.grid_size_mm:g} mm."
            )
        self._emit_event()
        return self.get_scan_snapshot()

    def calibrate_scale_from_current_scan(
        self,
        known_size_mm: float,
        axis: str = "AVG",
        sample_thickness_mm: Optional[float] = None,
        lens_height_z_mm: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        1-Click 1:1 Caliper Scale Calibration:
        Uses a currently scanned reference part's true caliper dimension (`known_size_mm`) + thickness + camera height Z
        to calibrate `fov_x_mm`, `fov_y_mm` (locked to sensor aspect ratio for 100% square pixels!), and immediately
        rescales the active contour to exact 1:1 millimeter accuracy.
        """
        target_mm = float(known_size_mm)
        if target_mm <= 1.0:
            raise ValueError("Kích thước thực tế phải lớn hơn 1.0 mm!")

        cad = self.get_processed_cad_geometry()
        m = cad.get("metrics")
        if not m:
            raise ValueError("Hãy bấm Quét / Bắt Biên vật mẫu 1 lần trước khi bấm Hiệu Chuẩn 1:1!")

        mb = m["measured_bbox_mm"]
        cur_w = float(mb["width_x"])
        cur_h = float(mb["length_y"])
        ax_u = axis.upper()
        if ax_u == "X":
            cur_meas = cur_w
        elif ax_u == "Y":
            cur_meas = cur_h
        else:
            cur_meas = 0.5 * (cur_w + cur_h)

        if cur_meas <= 0.5:
            raise ValueError("Biên dạng hiện tại quá nhỏ để hiệu chuẩn!")

        with self._lock:
            old_psc = float(self.setup.predict_envelope(self.cfg)["estimates"]["optical_depth_scale"])
            if sample_thickness_mm is not None:
                self.setup.thickness_mm = max(0.0, float(sample_thickness_mm))
            if lens_height_z_mm is not None:
                self.cfg.lens_height_z_mm = max(45.0, float(lens_height_z_mm))
            new_psc = float(self.setup.predict_envelope(self.cfg)["estimates"]["optical_depth_scale"])

            # Net spatial scale factor needed on current coordinates:
            net_scale = target_mm / cur_meas
            # Factor out parallax change so base bed-plane FOV (at Z=0) is stored accurately in lak_settings.json!
            fov_factor = net_scale * (old_psc / max(0.2, new_psc))
            new_fov_x = max(15.0, min(800.0, self.cfg.fov_x_mm * fov_factor))
            aspect_yx = (9.0 / 16.0) if self.cfg.controller_chip == "luckfox_rv1106" else (float(self.cfg.cam_h) / max(1.0, float(self.cfg.cam_w)))
            new_fov_y = new_fov_x * aspect_yx

            self.cfg.fov_x_mm = round(new_fov_x, 3)
            self.cfg.fov_y_mm = round(new_fov_y, 3)
            self.cfg.mm_per_pixel_x = round(self.cfg.fov_x_mm / max(1.0, float(self.cfg.cam_w)), 5)
            self.cfg.mm_per_pixel_y = round(self.cfg.fov_y_mm / max(1.0, float(self.cfg.cam_h)), 5)
            self.cfg.save()

            # Rescale active contour around its center so on-screen measurement immediately matches caliper 1:1!
            if self._raw_outer_pts:
                arr_o = np.array(self._raw_outer_pts, dtype=np.float64)
                cx_m = 0.5 * (float(arr_o[:, 0].min()) + float(arr_o[:, 0].max()))
                cy_m = 0.5 * (float(arr_o[:, 1].min()) + float(arr_o[:, 1].max()))
                arr_o[:, 0] = cx_m + (arr_o[:, 0] - cx_m) * net_scale
                arr_o[:, 1] = cy_m + (arr_o[:, 1] - cy_m) * net_scale
                self._raw_outer_pts = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in arr_o]
                for h_item in self._raw_holes:
                    if h_item.get("points"):
                        ah = np.array(h_item["points"], dtype=np.float64)
                        ah[:, 0] = cx_m + (ah[:, 0] - cx_m) * net_scale
                        ah[:, 1] = cy_m + (ah[:, 1] - cy_m) * net_scale
                        h_item["points"] = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in ah]
            self.approved_ok = False

        self.gantry.log(
            f"[CALIB 1:1] Đã hiệu chuẩn tỉ lệ thực 1:1 (nhân x{net_scale:.4f} -> {target_mm:.2f} mm)! "
            f"FOV chuẩn mới: {self.cfg.fov_x_mm:.2f}×{self.cfg.fov_y_mm:.2f} mm @ Z={self.cfg.lens_height_z_mm:.1f} mm, Dày={self.setup.thickness_mm:.1f} mm."
        )
        self._emit_event()
        return self.get_scan_snapshot()

    def set_smoothing_epsilon(self, epsilon_mm: float) -> Dict[str, Any]:
        with self._lock:
            self.epsilon_mm = max(0.03, min(2.50, float(epsilon_mm)))
        self._emit_event()
        return self.get_scan_snapshot()

    def toggle_hole_enabled(self, hole_id: int, enabled: bool) -> Dict[str, Any]:
        with self._lock:
            for h in self._raw_holes:
                if int(h["id"]) == int(hole_id):
                    h["enabled"] = bool(enabled)
        self._emit_event()
        return self.get_scan_snapshot()

    def set_approval_status(self, approved: bool) -> Dict[str, Any]:
        with self._lock:
            if len(self._raw_outer_pts) < 3:
                raise RuntimeError("Chưa có dữ liệu biên dạng rập để duyệt! Hãy chạy Quét Rập trước.")
            self.approved_ok = bool(approved)
            self.scan_phase = "APPROVED" if self.approved_ok else "REVIEW_READY"
            self.scan_substage = (
                "ĐÃ DUYỆT BIÊN DẠNG (CHECK OKEI)! Sẵn sàng bấm Xuất DWG hoặc Xuất DXF tỉ lệ 1:1."
                if self.approved_ok
                else "Đang chờ kiểm tra & duyệt biên dạng."
            )
        self.gantry.log(
            f"[LAK QA] Người vận hành {'ĐÃ XÁC NHẬN BIÊN DẠNG ĐẠT (OKEI)' if approved else 'hủy xác nhận duyệt'}."
        )
        self._emit_event()
        return self.get_scan_snapshot()

    def clear_scan(self) -> Dict[str, Any]:
        with self._lock:
            self._raw_outer_pts = []
            self._raw_holes = []
            self._raster_scanlines = []
            self.progress_pct = 0.0
            self.approved_ok = False
            self.scan_phase = "IDLE"
            self.scan_substage = ""
        self._emit_event()
        return self.get_scan_snapshot()

    def get_processed_cad_geometry(self) -> Dict[str, Any]:
        """Returns skew-corrected, RDP-smoothed closed polylines ready for UI preview & 1:1 DWG/DXF export (cached when idle!)."""
        with self._lock:
            cache_sig = (
                len(self._raw_outer_pts),
                tuple(self._raw_outer_pts[0]) if self._raw_outer_pts else (),
                tuple(self._raw_outer_pts[-1]) if self._raw_outer_pts else (),
                tuple((h["id"], h["enabled"], len(h["points"]), tuple(h["points"][0]) if h["points"] else ()) for h in self._raw_holes),
                round(self.epsilon_mm, 4),
                round(self.cfg.skew_tan_xy, 5),
                round(self.setup.expected_width_x_mm, 2),
                round(self.setup.expected_length_y_mm, 2),
                round(self._scan_duration_s, 2),
            )
            if self._geom_cache_sig == cache_sig and self._geom_cache_val is not None:
                return self._geom_cache_val
            raw_o = np.array(self._raw_outer_pts, dtype=np.float64) if self._raw_outer_pts else np.zeros((0, 2))
            holes_copy = [
                {"id": h["id"], "enabled": h["enabled"], "pts": np.array(h["points"], dtype=np.float64)}
                for h in self._raw_holes
            ]
            eps = self.epsilon_mm

        if len(raw_o) < 3:
            return {"outer_smoothed": [], "holes_smoothed": [], "metrics": None}

        # Apply frame skew compensation
        corr_o = raw_o.copy()
        corr_o[:, 0] = corr_o[:, 0] - corr_o[:, 1] * self.cfg.skew_tan_xy
        # Close loop before RDP so start/end seam simplifies cleanly
        closed_in = np.vstack([corr_o, corr_o[0]])
        simp_o = lak_rdp_simplify(closed_in, epsilon=eps)
        if len(simp_o) > 2 and np.linalg.norm(simp_o[0] - simp_o[-1]) < 1e-6:
            simp_o = simp_o[:-1]

        x_min, y_min = float(simp_o[:, 0].min()), float(simp_o[:, 1].min())
        x_max, y_max = float(simp_o[:, 0].max()), float(simp_o[:, 1].max())
        meas_w = x_max - x_min
        meas_h = y_max - y_min
        outer_area_mm2 = lak_polygon_area_mm2(simp_o)
        outer_perim_mm = lak_polygon_perimeter_mm(simp_o)
        closure_err = float(np.linalg.norm(raw_o[0] - raw_o[-1])) if len(raw_o) > 3 else 0.0

        holes_out = []
        holes_area_mm2 = 0.0
        enabled_holes_count = 0
        for h in holes_copy:
            h_pts = h["pts"]
            if len(h_pts) < 3:
                continue
            hc = h_pts.copy()
            hc[:, 0] = hc[:, 0] - hc[:, 1] * self.cfg.skew_tan_xy
            hs = lak_rdp_simplify(np.vstack([hc, hc[0]]), epsilon=max(0.05, eps * 0.75))
            if len(hs) > 2 and np.linalg.norm(hs[0] - hs[-1]) < 1e-6:
                hs = hs[:-1]
            ha = lak_polygon_area_mm2(hs)
            if h["enabled"]:
                holes_area_mm2 += ha
                enabled_holes_count += 1
            holes_out.append({
                "id": h["id"],
                "enabled": h["enabled"],
                "raw_count": int(len(h_pts)),
                "vertex_count": int(len(hs)),
                "area_cm2": round(ha / 100.0, 2),
                "points": [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in hs],
            })

        net_area_cm2 = max(0.0, (outer_area_mm2 - holes_area_mm2) / 100.0)
        dw = meas_w - self.setup.expected_width_x_mm
        dh = meas_h - self.setup.expected_length_y_mm

        metrics = {
            "measured_bbox_mm": {
                "x_min": round(x_min, 2),
                "y_min": round(y_min, 2),
                "x_max": round(x_max, 2),
                "y_max": round(y_max, 2),
                "width_x": round(meas_w, 2),
                "length_y": round(meas_h, 2),
            },
            "delta_vs_expected_mm": {
                "dw_x": round(dw, 2),
                "dh_y": round(dh, 2),
            },
            "perimeter_mm": round(outer_perim_mm, 1),
            "outer_area_cm2": round(outer_area_mm2 / 100.0, 2),
            "net_area_cm2": round(net_area_cm2, 2),
            "raw_point_count": int(len(raw_o)),
            "cad_vertex_count": int(len(simp_o)),
            "holes_total": len(holes_out),
            "holes_enabled": enabled_holes_count,
            "closure_error_mm": round(closure_err, 3),
            "scan_duration_s": self._scan_duration_s,
            "epsilon_mm": round(eps, 3),
        }

        res_geom = {
            "outer_smoothed": [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in simp_o],
            "holes_smoothed": holes_out,
            "metrics": metrics,
        }
        with self._lock:
            self._geom_cache_sig = cache_sig
            self._geom_cache_val = res_geom
        return res_geom

    def get_scan_snapshot(self) -> Dict[str, Any]:
        cad_geom = self.get_processed_cad_geometry()
        with self._lock:
            return {
                "phase": self.scan_phase,
                "substage": self.scan_substage,
                "progress_pct": self.progress_pct,
                "approved_ok": self.approved_ok,
                "epsilon_mm": round(self.epsilon_mm, 3),
                "raw_outer_pts": self._raw_outer_pts,
                "raw_holes": self._raw_holes,
                "raster_scanlines": self._raster_scanlines,
                "outer_smoothed": cad_geom["outer_smoothed"],
                "holes_smoothed": cad_geom["holes_smoothed"],
                "metrics": cad_geom["metrics"],
                "envelope": self.setup.predict_envelope(self.cfg),
            }

    def _emit_event(self) -> None:
        if self.on_scan_event is not None:
            try:
                self.on_scan_event(self.get_scan_snapshot())
            except Exception:
                pass
