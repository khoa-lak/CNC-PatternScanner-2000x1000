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
        self._lock = threading.RLock()

        self.setup = LAKPatternEnvelopeSetup()
        # Scan workflow state: 'IDLE' | 'SCANNING' | 'REVIEW_READY' | 'APPROVED'
        self.scan_phase: str = "IDLE"
        self.scan_substage: str = ""
        self.progress_pct: float = 0.0
        self.epsilon_mm: float = 0.22
        self.approved_ok: bool = False

        # Live & Completed Contours (list of pattern dicts so multi-part or single-part with holes works cleanly)
        self._raw_outer_pts: List[List[float]] = []
        self._raw_holes: List[Dict[str, Any]] = []
        self._raster_scanlines: List[List[float]] = []
        self._last_cam_edge: Optional[Dict[str, Any]] = None
        self._scan_started_ts: float = 0.0
        self._scan_duration_s: float = 0.0

        # Virtual physical template placed on the table in simulation mode (always updated from setup!)
        self._virtual_outer: np.ndarray = np.zeros((0, 2), dtype=np.float64)
        self._virtual_holes: List[np.ndarray] = []
        self._rebuild_virtual_template()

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
            self.gantry.log(
                f"[LAK SCAN] Bắt đầu quét rập '{self.setup.pattern_code}' "
                f"(Khổ dự kiến {self.setup.expected_width_x_mm:.0f}x{self.setup.expected_length_y_mm:.0f} mm, chế độ {self.setup.scan_mode})."
            )

            with self._lock:
                v_outer = self._virtual_outer.copy()
                v_holes = [h.copy() for h in self._virtual_holes]

            # Add realistic sub-pixel optical measurement jitter (+-0.04 mm)
            noisy_outer = v_outer + rng.normal(0.0, 0.045, size=v_outer.shape)
            noisy_holes = [h + rng.normal(0.0, 0.035, size=h.shape) for h in v_holes]

            total_pts = len(noisy_outer) + sum(len(h) for h in noisy_holes)
            done_pts = 0

            if self.setup.scan_mode == "raster_roi":
                # Raster ROI sweep across predicted scan envelope, revealing contour points inside camera FOV as it sweeps!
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
                        # Capture any outer/hole vertices falling inside current camera FOV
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

                # Ensure 100% ordered loop closure at end of ROI stitch
                with self._lock:
                    self._raw_outer_pts = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in noisy_outer]
                    for hi, h_arr in enumerate(noisy_holes):
                        self._raw_holes[hi]["points"] = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in h_arr]
            else:
                # Contour Edge Following Mode: approach start point, trace 360° outer boundary, then trace each inner hole!
                start_pt = noisy_outer[0]
                if not self.gantry.move_linear_blocking(float(start_pt[0]), float(start_pt[1]), self.cfg.default_jog_mm_s * 1.4):
                    self._handle_scan_aborted()
                    return

                with self._lock:
                    self.scan_substage = "Đang bám biên ngoài 360° (Realtime Contour Tracking)..."
                self._emit_event()

                # Group vertices into smooth batches of 4 so scan finishes briskly (~6-10s) while streaming 65+ live frames!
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

                # Close back to first vertex
                self.gantry.move_linear_blocking(float(start_pt[0]), float(start_pt[1]), self.cfg.scan_feed_mm_s * 1.5)

                # Scan inner holes / cutouts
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

        self.gantry._launch_background_motion(_scan_worker, "SCANNING")

    def _handle_scan_aborted(self) -> None:
        self.gantry.set_ring_led(False)
        with self._lock:
            self.scan_phase = "IDLE"
            self.scan_substage = "Đã hủy lượt quét."
            self.approved_ok = False
        self.gantry.log("[LAK SCAN] Đã dừng lượt quét theo yêu cầu.", level="WARN")
        self._emit_event()

    # --------------------------------------------------------------------------
    # POST-SCAN INTERACTIVE QUALITY CHECK, SMOOTHING & APPROVAL GATE
    # --------------------------------------------------------------------------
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
        """Returns skew-corrected, RDP-smoothed closed polylines ready for UI preview & 1:1 DWG/DXF export."""
        with self._lock:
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

        return {
            "outer_smoothed": [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in simp_o],
            "holes_smoothed": holes_out,
            "metrics": metrics,
        }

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
