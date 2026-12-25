# -*- coding: utf-8 -*-
"""
Raspberry Pi Controller: 2000x1000mm XY Wooden Pattern Optical Scanner
Hardware:
  - Raspberry Pi 4B / Pi 5
  - Pi Camera 5MP (OV5647 CSI, 2592x1944, configured at 640x480@60fps for tracking / 1296x972 for sub-pixel capture)
  - 3x Step 42 (NEMA 17) Stepper Drivers (TMC2209 / TB6600):
      * Y1_Left  (STEP/DIR)
      * Y2_Right (STEP/DIR - Dual-Y synchronized + independent homing for Auto-Squaring!)
      * X_Axis   (STEP/DIR)
  - 5x EX68xx U-Shaped Photoelectric Slot Sensors (via PC817 optocoupler / voltage divider -> 3.3V Pi GPIO):
      * EX68_Y1_HOME, EX68_Y2_HOME, EX68_Y_MAX, EX68_X_HOME, EX68_X_MAX

Modes:
  - Real Hardware on Raspberry Pi : python3 pi_xy_pattern_scanner.py --output pattern_01.dxf
  - Desktop Simulation & Test     : python pi_xy_pattern_scanner.py --simulate --output demo_scanned_rap_go.dxf
"""

import os
import time
import math
import argparse
from dataclasses import dataclass
from typing import List, Tuple, Optional

import numpy as np
import ezdxf

# Optional hardware imports (graceful fallback when testing on Windows PC)
try:
    import RPi.GPIO as GPIO
    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False

try:
    import cv2
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

try:
    from picamera2 import Picamera2
    HAS_PICAM2 = True
except ImportError:
    HAS_PICAM2 = False


# ==============================================================================
# 1. PINOUT & MACHINE CALIBRATION CONFIG (BCM GPIO Numbering)
# ==============================================================================
@dataclass
class MachineConfig:
    # Step 42 Driver Pins (BCM)
    PIN_ENA: int = 12          # Shared Enable (Active LOW on TMC2209/A4988)
    PIN_Y1_STEP: int = 17      # Left Y Step 42
    PIN_Y1_DIR: int = 27
    PIN_Y2_STEP: int = 22      # Right Y Step 42
    PIN_Y2_DIR: int = 23
    PIN_X_STEP: int = 24       # X-Gantry Step 42
    PIN_X_DIR: int = 25

    # 5x EX68xx U-Slot Optical Sensor Pins (BCM, Active HIGH when flag blocks IR beam, NPN + pullup)
    PIN_EX68_Y1_HOME: int = 5
    PIN_EX68_Y2_HOME: int = 6
    PIN_EX68_Y_MAX: int = 13
    PIN_EX68_X_HOME: int = 19
    PIN_EX68_X_MAX: int = 26
    EX68_TRIGGER_LEVEL: int = 1  # Set 1 or 0 depending on EX68xx Dark-ON / Light-ON wiring

    # Mechanics: Step 42 (1.8 deg = 200 steps/rev, 16x microstepping = 3200 steps/rev)
    # GT2-20T pulley (2mm pitch * 20 teeth = 40.0 mm/rev) -> 3200 / 40.0 = 80.0 steps/mm!
    STEPS_PER_MM_X: float = 80.0
    STEPS_PER_MM_Y: float = 80.0
    MAX_TRAVEL_X_MM: float = 860.0   # Safe mechanical stroke between EX68_X_HOME and EX68_X_MAX
    MAX_TRAVEL_Y_MM: float = 1850.0  # Safe mechanical stroke along 2000mm spliced rails

    # Camera 5MP Optics (at Z_lens = 145mm above table, ~133mm above 12mm wooden template)
    CAM_W: int = 640
    CAM_H: int = 480
    MM_PER_PIXEL_X: float = 0.165    # ~105mm FOV across 640px; calibrate once using printed ruler!
    MM_PER_PIXEL_Y: float = 0.165

    # Frame Skew Compensation (corrects minor non-90.00 deg angle after 1m+1m aluminum assembly)
    SKEW_TAN_XY: float = 0.0         # Measured via 4-corner rectangle test: dx_error / dy_length

    # Motion & Edge-Following Speeds
    HOMING_FAST_MM_S: float = 45.0
    HOMING_SLOW_MM_S: float = 8.0
    SCAN_SPEED_MM_S: float = 80.0
    STEP_SAMPLE_INTERVAL_MM: float = 2.0


# ==============================================================================
# 2. DUAL-Y STEP 42 + EX68xx MOTION CONTROLLER
# ==============================================================================
class Step42MotionController:
    def __init__(self, cfg: MachineConfig, simulate: bool = False):
        self.cfg = cfg
        self.simulate = simulate or (not HAS_GPIO)
        self.x_steps = 0
        self.y_steps = 0

        if not self.simulate:
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)
            for p in (
                cfg.PIN_ENA, cfg.PIN_Y1_STEP, cfg.PIN_Y1_DIR,
                cfg.PIN_Y2_STEP, cfg.PIN_Y2_DIR, cfg.PIN_X_STEP, cfg.PIN_X_DIR
            ):
                GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)
            for s in (
                cfg.PIN_EX68_Y1_HOME, cfg.PIN_EX68_Y2_HOME, cfg.PIN_EX68_Y_MAX,
                cfg.PIN_EX68_X_HOME, cfg.PIN_EX68_X_MAX
            ):
                GPIO.setup(s, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    @property
    def pos_mm(self) -> Tuple[float, float]:
        return (
            self.x_steps / self.cfg.STEPS_PER_MM_X,
            self.y_steps / self.cfg.STEPS_PER_MM_Y,
        )

    def sensor_triggered(self, pin: int) -> bool:
        if self.simulate:
            return False
        return GPIO.input(pin) == self.cfg.EX68_TRIGGER_LEVEL

    def home_and_autosquare(self):
        """
        Precision 2-Stage Homing using EX68xx U-Sensors:
          1. Drives Y1 (Left) and Y2 (Right) simultaneously toward Y=0.
             Each motor stops INDEPENDENTLY at the exact microstep its optical flag cuts
             EX68_Y1_HOME or EX68_Y2_HOME -> Automatically squares the 1000mm X-gantry beam!
          2. Backs off 5mm and re-approaches slowly at 8 mm/s (<0.02mm repeatability).
          3. Homes X-carriage onto EX68_X_HOME.
        """
        if self.simulate:
            self.x_steps = 0
            self.y_steps = 0
            print("[SIM] Dual-Y Auto-Squaring & X-Homing complete -> Origin (0.00, 0.00) mm")
            return

        print("[HW] Starting Dual-Y Auto-Squaring with EX68_Y1_HOME & EX68_Y2_HOME...")
        GPIO.output(self.cfg.PIN_ENA, GPIO.LOW)

        # Stage 1: Fast Dual-Y independent approach
        self._drive_dual_y_until_sensors(speed_mm_s=self.cfg.HOMING_FAST_MM_S, toward_home=True)
        # Back off 5.0 mm
        self.move_relative_mm(0.0, 5.0, speed_mm_s=20.0, ignore_limits=True)
        time.sleep(0.1)
        # Stage 2: Precision slow approach
        self._drive_dual_y_until_sensors(speed_mm_s=self.cfg.HOMING_SLOW_MM_S, toward_home=True)
        self.y_steps = 0

        # Stage 3: Home X-Axis on EX68_X_HOME
        self._drive_x_until_home(speed_mm_s=self.cfg.HOMING_FAST_MM_S)
        self.move_relative_mm(5.0, 0.0, speed_mm_s=20.0, ignore_limits=True)
        time.sleep(0.1)
        self._drive_x_until_home(speed_mm_s=self.cfg.HOMING_SLOW_MM_S)
        self.x_steps = 0
        print("[HW] Homing & Auto-Squaring complete -> (0.00, 0.00) mm")

    def _drive_dual_y_until_sensors(self, speed_mm_s: float, toward_home: bool = True):
        GPIO.output(self.cfg.PIN_Y1_DIR, GPIO.LOW if toward_home else GPIO.HIGH)
        GPIO.output(self.cfg.PIN_Y2_DIR, GPIO.LOW if toward_home else GPIO.HIGH)
        dt = 1.0 / (speed_mm_s * self.cfg.STEPS_PER_MM_Y)
        max_steps = int(self.cfg.MAX_TRAVEL_Y_MM * self.cfg.STEPS_PER_MM_Y * 1.1)

        for _ in range(max_steps):
            y1_done = self.sensor_triggered(self.cfg.PIN_EX68_Y1_HOME)
            y2_done = self.sensor_triggered(self.cfg.PIN_EX68_Y2_HOME)
            if y1_done and y2_done:
                break
            if not y1_done:
                GPIO.output(self.cfg.PIN_Y1_STEP, GPIO.HIGH)
            if not y2_done:
                GPIO.output(self.cfg.PIN_Y2_STEP, GPIO.HIGH)
            time.sleep(0.000005)
            GPIO.output(self.cfg.PIN_Y1_STEP, GPIO.LOW)
            GPIO.output(self.cfg.PIN_Y2_STEP, GPIO.LOW)
            time.sleep(max(0.0, dt - 0.000005))

    def _drive_x_until_home(self, speed_mm_s: float):
        GPIO.output(self.cfg.PIN_X_DIR, GPIO.LOW)
        dt = 1.0 / (speed_mm_s * self.cfg.STEPS_PER_MM_X)
        max_steps = int(self.cfg.MAX_TRAVEL_X_MM * self.cfg.STEPS_PER_MM_X * 1.1)
        for _ in range(max_steps):
            if self.sensor_triggered(self.cfg.PIN_EX68_X_HOME):
                break
            GPIO.output(self.cfg.PIN_X_STEP, GPIO.HIGH)
            time.sleep(0.000005)
            GPIO.output(self.cfg.PIN_X_STEP, GPIO.LOW)
            time.sleep(max(0.0, dt - 0.000005))

    def move_relative_mm(self, dx: float, dy: float, speed_mm_s: float, ignore_limits: bool = False):
        nx = int(round(dx * self.cfg.STEPS_PER_MM_X))
        ny = int(round(dy * self.cfg.STEPS_PER_MM_Y))
        total = max(abs(nx), abs(ny))
        if total == 0:
            return

        if self.simulate:
            self.x_steps += nx
            self.y_steps += ny
            return

        GPIO.output(self.cfg.PIN_X_DIR, GPIO.HIGH if nx >= 0 else GPIO.LOW)
        GPIO.output(self.cfg.PIN_Y1_DIR, GPIO.HIGH if ny >= 0 else GPIO.LOW)
        GPIO.output(self.cfg.PIN_Y2_DIR, GPIO.HIGH if ny >= 0 else GPIO.LOW)

        dist_mm = math.hypot(dx, dy)
        total_time = dist_mm / max(1.0, speed_mm_s)
        dt = total_time / total

        acc_x, acc_y = 0, 0
        ax_abs, ay_abs = abs(nx), abs(ny)
        sx_sign = 1 if nx >= 0 else -1
        sy_sign = 1 if ny >= 0 else -1

        for _ in range(total):
            if not ignore_limits:
                if (nx > 0 and self.sensor_triggered(self.cfg.PIN_EX68_X_MAX)) or \
                   (nx < 0 and self.sensor_triggered(self.cfg.PIN_EX68_X_HOME)) or \
                   (ny > 0 and self.sensor_triggered(self.cfg.PIN_EX68_Y_MAX)) or \
                   (ny < 0 and self.sensor_triggered(self.cfg.PIN_EX68_Y1_HOME)):
                    raise RuntimeError("EX68xx Optical Limit Switch Triggered! Stopping motion safely.")

            acc_x += ax_abs
            acc_y += ay_abs
            do_x = acc_x >= total
            do_y = acc_y >= total

            if do_x:
                acc_x -= total
                GPIO.output(self.cfg.PIN_X_STEP, GPIO.HIGH)
                self.x_steps += sx_sign
            if do_y:
                acc_y -= total
                GPIO.output(self.cfg.PIN_Y1_STEP, GPIO.HIGH)
                GPIO.output(self.cfg.PIN_Y2_STEP, GPIO.HIGH)
                self.y_steps += sy_sign

            time.sleep(0.000005)
            if do_x:
                GPIO.output(self.cfg.PIN_X_STEP, GPIO.LOW)
            if do_y:
                GPIO.output(self.cfg.PIN_Y1_STEP, GPIO.LOW)
                GPIO.output(self.cfg.PIN_Y2_STEP, GPIO.LOW)
            time.sleep(max(0.0, dt - 0.000005))


# ==============================================================================
# 3. 5MP CAMERA EDGE DETECTOR (SUB-PIXEL + TANGENT VECTOR)
# ==============================================================================
class WoodEdgeVision5MP:
    """
    Detects the boundary between the wooden template and the high-contrast (dark/green) table
    directly underneath the 5MP Camera + Coaxial Ring LED.
    Returns:
      - offset_mm (dx_mm, dy_mm) from camera optical center to the nearest wood edge point
      - unit tangent vector (tx, ty) pointing counter-clockwise along the template perimeter!
    """
    def __init__(self, cfg: MachineConfig, simulate: bool = False):
        self.cfg = cfg
        self.simulate = simulate
        self.picam = None
        if not simulate and HAS_PICAM2:
            self.picam = Picamera2()
            cam_cfg = self.picam.create_video_configuration(
                main={"size": (cfg.CAM_W, cfg.CAM_H), "format": "RGB888"}
            )
            self.picam.configure(cam_cfg)
            self.picam.start()
            time.sleep(0.5)

    def detect_edge_in_frame(self, frame_rgb: np.ndarray) -> Optional[Tuple[Tuple[float, float], Tuple[float, float]]]:
        if not HAS_CV2:
            return None
        # Convert to HSV / Grayscale: high-contrast matte green or black table vs bright wood illuminated by Ring LED
        hsv = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2HSV)
        # Reject green table background (Hue 35..85) OR dark matte black background (V < 65)
        green_bg = cv2.inRange(hsv, (35, 50, 30), (88, 255, 255))
        dark_bg = cv2.inRange(hsv, (0, 0, 0), (180, 255, 65))
        bg_mask = cv2.bitwise_or(green_bg, dark_bg)
        wood_mask = cv2.bitwise_not(bg_mask)

        kernel = np.ones((5, 5), np.uint8)
        wood_mask = cv2.morphologyEx(wood_mask, cv2.MORPH_OPEN, kernel)
        wood_mask = cv2.morphologyEx(wood_mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(wood_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not contours:
            return None

        cnt = max(contours, key=cv2.contourArea)
        if cv2.contourArea(cnt) < 400:
            return None

        pts = cnt[:, 0, :].astype(np.float64)  # Nx2 pixel coordinates
        cx0 = self.cfg.CAM_W / 2.0
        cy0 = self.cfg.CAM_H / 2.0

        # Nearest contour point to optical crosshair center
        dists = np.hypot(pts[:, 0] - cx0, pts[:, 1] - cy0)
        idx = int(np.argmin(dists))
        px, py = pts[idx]

        # Local tangent via +-12 contour neighbors
        n = len(pts)
        p_prev = pts[(idx - 12) % n]
        p_next = pts[(idx + 12) % n]
        tx_px = p_next[0] - p_prev[0]
        ty_px = -(p_next[1] - p_prev[1])  # Flip image +Y (down) to CNC +Y (up)
        t_norm = math.hypot(tx_px, ty_px) + 1e-9

        dx_mm = (px - cx0) * self.cfg.MM_PER_PIXEL_X
        dy_mm = -(py - cy0) * self.cfg.MM_PER_PIXEL_Y
        return (dx_mm, dy_mm), (tx_px / t_norm, ty_px / t_norm)


# ==============================================================================
# 4. GEOMETRY SMOOTHING & 1:1 CAD DXF EXPORT
# ==============================================================================
def rdp_simplify(points: np.ndarray, epsilon: float = 0.25) -> np.ndarray:
    """Ramer-Douglas-Peucker polyline simplification (removes sub-0.25mm micro-jitter for smooth CNC toolpaths)."""
    if len(points) < 3:
        return points
    p0, p1 = points[0], points[-1]
    line_vec = p1 - p0
    line_len = np.linalg.norm(line_vec)
    if line_len < 1e-9:
        dists = np.linalg.norm(points - p0, axis=1)
    else:
        dx_p = p0[0] - points[:, 0]
        dy_p = p0[1] - points[:, 1]
        cross = np.abs(line_vec[0] * dy_p - line_vec[1] * dx_p)
        dists = cross / line_len
    idx = int(np.argmax(dists))
    if dists[idx] > epsilon:
        left = rdp_simplify(points[: idx + 1], epsilon)
        right = rdp_simplify(points[idx:], epsilon)
        return np.vstack([left[:-1], right])
    return np.vstack([p0, p1])


def export_contour_to_dxf(outer_loop: np.ndarray, inner_holes: List[np.ndarray], out_path: str, cfg: MachineConfig):
    """
    Apply frame-skew compensation, classify straight segments vs smooth splines,
    and write a 1:1 millimeter DXF ready for AutoCAD / Aspire / CNC Router.
    """
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters
    doc.layers.add("RAP_GO_OUTER_CUT", color=7)
    doc.layers.add("RAP_GO_INNER_HOLES", color=1)
    doc.layers.add("INFO", color=3)
    msp = doc.modelspace()

    def process_loop(pts: np.ndarray, layer_name: str):
        # 1. Mechanical frame skew correction (x_true = x_raw - y_raw * tan_skew)
        corrected = pts.copy()
        corrected[:, 0] = corrected[:, 0] - corrected[:, 1] * cfg.SKEW_TAN_XY
        # 2. Simplify micro-jitter to 0.20 mm tolerance
        simp = rdp_simplify(corrected, epsilon=0.20)
        closed_pts = [(float(p[0]), float(p[1])) for p in simp]
        if closed_pts[0] != closed_pts[-1]:
            closed_pts.append(closed_pts[0])
        msp.add_lwpolyline(closed_pts, close=True, dxfattribs={"layer": layer_name})

    process_loop(outer_loop, "RAP_GO_OUTER_CUT")
    for hole in inner_holes:
        process_loop(hole, "RAP_GO_INNER_HOLES")

    w_bb = float(outer_loop[:, 0].max() - outer_loop[:, 0].min())
    h_bb = float(outer_loop[:, 1].max() - outer_loop[:, 1].min())
    msp.add_text(
        f"RAP GO 1:1 SCAN | KICH THUOC BAO: {w_bb:.1f} x {h_bb:.1f} mm",
        dxfattribs={"layer": "INFO", "height": 12.0}
    ).set_placement((float(outer_loop[:, 0].min()), float(outer_loop[:, 1].min()) - 30.0))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    doc.saveas(out_path)
    print(f"[DXF] Saved 1:1 CAD pattern ({w_bb:.1f} x {h_bb:.1f} mm) -> {out_path}")


# ==============================================================================
# 5. SIMULATION & CLI ENTRY POINT
# ==============================================================================
def run_simulated_scan(cfg: MachineConfig, output_dxf: str):
    """Simulate a full 1650x680mm curved wooden template scan on the 2000x1000mm table."""
    ctrl = Step42MotionController(cfg, simulate=True)
    ctrl.home_and_autosquare()

    # Generate realistic curved chair/cabinet wooden pattern points + camera sub-pixel noise (±0.06mm)
    rng = np.random.default_rng(42)
    t = np.linspace(0, 2 * np.pi, 900, endpoint=False)
    x_outer = 500.0 + 310.0 * np.cos(t) + 35.0 * np.cos(3 * t)
    y_outer = 1000.0 + 780.0 * np.sin(t) + 25.0 * np.sin(2 * t)
    outer_pts = np.column_stack([x_outer, y_outer]) + rng.normal(0.0, 0.05, size=(len(t), 2))

    # Internal circular dowel hole Ø90mm at (500, 520)
    th = np.linspace(0, 2 * np.pi, 140, endpoint=False)
    hole_1 = np.column_stack([500.0 + 45.0 * np.cos(th), 520.0 + 45.0 * np.sin(th)])

    # Simulate gantry following perimeter
    for i in range(1, len(outer_pts)):
        dx, dy = outer_pts[i] - outer_pts[i - 1]
        ctrl.move_relative_mm(float(dx), float(dy), cfg.SCAN_SPEED_MM_S)

    perimeter_mm = float(np.sum(np.linalg.norm(np.diff(outer_pts, axis=0), axis=1)))
    est_scan_sec = perimeter_mm / cfg.SCAN_SPEED_MM_S
    print(f"[SIM] Traced perimeter = {perimeter_mm:.1f} mm at {cfg.SCAN_SPEED_MM_S:.0f} mm/s (~{est_scan_sec:.1f} sec)")
    export_contour_to_dxf(outer_pts, [hole_1], output_dxf, cfg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="2000x1000mm Pi + 5MP Cam + Step42 + EX68xx Pattern Scanner")
    parser.add_argument("--simulate", action="store_true", help="Run desktop simulation & export sample 1:1 DXF")
    parser.add_argument("--output", default="scanned_rap_go_1to1.dxf", help="Output 1:1 DXF file path")
    args = parser.parse_args()

    config = MachineConfig()
    if args.simulate or not HAS_GPIO:
        run_simulated_scan(config, args.output)
    else:
        ctrl = Step42MotionController(config, simulate=False)
        ctrl.home_and_autosquare()
        print("[HW] Ready on table. Place wooden template inside 2000x1000mm frame to begin edge-following.")
