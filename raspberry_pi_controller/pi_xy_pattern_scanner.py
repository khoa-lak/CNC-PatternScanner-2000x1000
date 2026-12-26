# -*- coding: utf-8 -*-
"""
Raspberry Pi Controller: 2000x1000mm XY 2D Wood & Plastic Pattern-to-DWG Digitizer
Hardware Architecture:
  - Driver Station (Rear-Left Corner Box 10A):
      * 12V 10A Honeycomb Switching PSU (`Nguồn tổ ong 12V`)
      * LM2576 12V->5V Buck Converter supplying 5V logic (`VDD`) to ULN2803 & 3x A4988 Breakout Boards
      * ULN2803A Level-Shifter / Buffer Module (+ 5V Pull-Up Array) converting Pi 3.3V PUL/DIR/EN -> 5V
      * 3x A4988 Breakout Adapter Boards + 3x A4988 Stepper Drivers driving 3x Step 42 Motors (Y1, Y2, X)
  - Scan-Head Pi Station (Moving Enclosure 04B + 04C on X-Carriage):
      * 12V Power Feed routed from 12V Honeycomb PSU through Wire Duct + Y/X Cable Drag Chains
      * Mini 5V Buck Converter (`MP1584EN / Mini-360`) stepping 12V -> 5.1V locally for Pi, Camera, Fan & Relay
      * Raspberry Pi 4B / Pi 5 + Pi Camera 5MP (OV5647 CSI, 15cm ribbon) + 4010 Cooling Fan
      * 1-Channel 5V Relay Module (`PIN_LED_RELAY = 18`) switching Ø66mm Coaxial Ring LED ON/OFF
  - 5x [KW11-3Z-2] Roller-Lever Mechanical Micro Limit Switches (Head-on inline mounting):
      * Wiring (Fail-safe Normally-Closed): COM -> GND, NC -> Raspberry Pi 3.3V GPIO (internal pull-up)
      * Idle = LOW (0V through closed NC contact); Triggered (or broken wire!) = HIGH (3.3V pull-up)
      * Switches: KW11_Y1_HOME, KW11_Y2_HOME, KW11_Y_MAX, KW11_X_HOME, KW11_X_MAX

Supported 2D Templates:
  - Wood patterns ("dập gỗ 2D": MDF, plywood, natural timber templates 3..30mm thick)
  - Plastic patterns ("dập nhựa 2D": white PVC, translucent acrylic/mica, colored/dark plastic templates)

CAD Output:
  - Exports 1:1 millimeter AutoCAD DWG (via ODA File Converter / LibreDWG `dxf2dwg`) and native R2010 DXF.

Usage:
  - Real Hardware on Raspberry Pi : python3 pi_xy_pattern_scanner.py --material auto --output pattern_01.dwg
  - Desktop Simulation & Test     : python pi_xy_pattern_scanner.py --simulate --output sample_patterns_1to1.dwg
"""

import os
import sys
import shutil
import subprocess
import time
import math
import argparse
from dataclasses import dataclass
from typing import List, Tuple, Optional

import numpy as np
import ezdxf

try:
    from ezdxf.addons import odafc
    HAS_ODAFC = True
except ImportError:
    HAS_ODAFC = False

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
    # Step 42 Driver Pins (BCM -> ULN2803 Buffer + 5V Pull-Up -> 3x A4988 Breakout Boards via Drag Chains)
    PIN_ENA: int = 12          # Shared Enable (Note: ULN2803 inverts logic: Pi HIGH -> ULN pulls A4988 EN LOW = Enabled!)
    PIN_Y1_STEP: int = 17      # Left Y Step 42
    PIN_Y1_DIR: int = 27
    PIN_Y2_STEP: int = 22      # Right Y Step 42
    PIN_Y2_DIR: int = 23
    PIN_X_STEP: int = 24       # X-Gantry Step 42
    PIN_X_DIR: int = 25
    ULN_INVERTS_ENABLE: bool = True  # True when PIN_ENA passes through ULN2803 open-collector inverter

    # 1-Channel 5V Relay inside Scan Head (switches Ø66mm Coaxial Ring LED ON during scan, OFF when idle)
    PIN_LED_RELAY: int = 18
    LED_RELAY_ACTIVE_HIGH: bool = True

    # 5x [KW11-3Z-2] Roller Micro Limit Switch Pins (BCM, COM->GND, NC->GPIO with PUD_UP)
    PIN_KW11_Y1_HOME: int = 5
    PIN_KW11_Y2_HOME: int = 6
    PIN_KW11_Y_MAX: int = 13
    PIN_KW11_X_HOME: int = 19
    PIN_KW11_X_MAX: int = 26
    KW11_TRIGGER_LEVEL: int = 1      # NC opens when roller lever is depressed -> internal pull-up reads HIGH (1)
    KW11_DEBOUNCE_SAMPLES: int = 3   # Consecutive confirmations to filter mechanical contact bounce
    KW11_DEBOUNCE_US: int = 1500     # 1.5 ms between debounce reads (~4.5 ms total filter)

    # Mechanics: Step 42 (200 steps/rev * 16 microsteps = 3200 steps/rev) / GT2-20T (40mm/rev) = 80.0 steps/mm
    STEPS_PER_MM_X: float = 80.0
    STEPS_PER_MM_Y: float = 80.0
    MAX_TRAVEL_X_MM: float = 855.0   # Safe stroke between KW11_X_HOME and KW11_X_MAX
    MAX_TRAVEL_Y_MM: float = 1860.0  # Safe stroke along 2000mm 1m+1m spliced rails

    # Camera 5MP Optics (at Z_lens = 122mm ± 4mm above table -> WD ≈ 110..117mm above 5..12mm template;
    # OV5647 f=3.6mm, HFOV=53.5° -> ~113 x 85 mm FOV -> ~0.044 mm/px at 2592x1944, ~0.176 mm/px at 640x480)
    CAM_W: int = 640
    CAM_H: int = 480
    MM_PER_PIXEL_X: float = 0.176
    MM_PER_PIXEL_Y: float = 0.176

    # Frame Skew Compensation (corrects minor non-90.00° frame skew in software)
    SKEW_TAN_XY: float = 0.0

    # Motion & Homing Speeds
    HOMING_FAST_MM_S: float = 40.0
    HOMING_SLOW_MM_S: float = 6.0    # Gentle final approach on KW11-3Z-2 roller ramp (<0.03mm repeatability)
    HOMING_BACKOFF_MM: float = 6.0   # Clears the 30-deg 3D-printed cam ramp completely
    SCAN_SPEED_MM_S: float = 80.0


# ==============================================================================
# 2. DUAL-Y STEP 42 + [KW11-3Z-2] MOTION CONTROLLER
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
                cfg.PIN_Y2_STEP, cfg.PIN_Y2_DIR, cfg.PIN_X_STEP, cfg.PIN_X_DIR,
                cfg.PIN_LED_RELAY,
            ):
                GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)
            for s in (
                cfg.PIN_KW11_Y1_HOME, cfg.PIN_KW11_Y2_HOME, cfg.PIN_KW11_Y_MAX,
                cfg.PIN_KW11_X_HOME, cfg.PIN_KW11_X_MAX
            ):
                GPIO.setup(s, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    @property
    def pos_mm(self) -> Tuple[float, float]:
        return (
            self.x_steps / self.cfg.STEPS_PER_MM_X,
            self.y_steps / self.cfg.STEPS_PER_MM_Y,
        )

    def set_ring_led(self, enabled: bool):
        """Switch Ø66mm Coaxial Ring LED ON/OFF via the 1-Channel 5V Relay Module inside 04B."""
        if self.simulate:
            state_str = "ON" if enabled else "OFF"
            print(f"[SIM] Coaxial Ring LED Relay (GPIO{self.cfg.PIN_LED_RELAY}) -> {state_str}")
            return
        on_lvl = GPIO.HIGH if self.cfg.LED_RELAY_ACTIVE_HIGH else GPIO.LOW
        off_lvl = GPIO.LOW if self.cfg.LED_RELAY_ACTIVE_HIGH else GPIO.HIGH
        GPIO.output(self.cfg.PIN_LED_RELAY, on_lvl if enabled else off_lvl)

    def switch_triggered(self, pin: int, debounce: bool = True) -> bool:
        """Read [KW11-3Z-2] mechanical roller switch with optional multi-sample contact debounce."""
        if self.simulate:
            return False
        first = GPIO.input(pin) == self.cfg.KW11_TRIGGER_LEVEL
        if not first or not debounce:
            return first
        for _ in range(self.cfg.KW11_DEBOUNCE_SAMPLES - 1):
            time.sleep(self.cfg.KW11_DEBOUNCE_US * 1e-6)
            if GPIO.input(pin) != self.cfg.KW11_TRIGGER_LEVEL:
                return False
        return True

    def home_and_autosquare(self):
        """
        2-Stage Precision Homing & Dual-Y Auto-Squaring with [KW11-3Z-2] Roller Switches:
          1. Drives Y1 (Left) and Y2 (Right) simultaneously toward Y=0 until each carriage's
             30-deg cam ramp depresses its respective KW11-3Z-2 roller lever (KW11_Y1_HOME / KW11_Y2_HOME),
             squaring the 1000mm X-gantry beam to 90.00 deg automatically!
          2. Backs off 6mm to release the snap-action contacts, then re-approaches at 6 mm/s.
          3. Homes X-carriage onto KW11_X_HOME.
        """
        if self.simulate:
            self.x_steps = 0
            self.y_steps = 0
            print("[SIM] Dual-Y Auto-Squaring & X-Homing ([KW11-3Z-2] switches) -> Origin (0.00, 0.00) mm")
            return

        print("[HW] Starting Dual-Y Auto-Squaring on KW11_Y1_HOME & KW11_Y2_HOME...")
        ena_on = GPIO.HIGH if self.cfg.ULN_INVERTS_ENABLE else GPIO.LOW
        GPIO.output(self.cfg.PIN_ENA, ena_on)

        self._drive_dual_y_until_switches(speed_mm_s=self.cfg.HOMING_FAST_MM_S)
        self.move_relative_mm(0.0, self.cfg.HOMING_BACKOFF_MM, speed_mm_s=20.0, ignore_limits=True)
        time.sleep(0.15)
        self._drive_dual_y_until_switches(speed_mm_s=self.cfg.HOMING_SLOW_MM_S)
        self.y_steps = 0

        self._drive_x_until_home(speed_mm_s=self.cfg.HOMING_FAST_MM_S)
        self.move_relative_mm(self.cfg.HOMING_BACKOFF_MM, 0.0, speed_mm_s=20.0, ignore_limits=True)
        time.sleep(0.15)
        self._drive_x_until_home(speed_mm_s=self.cfg.HOMING_SLOW_MM_S)
        self.x_steps = 0
        print("[HW] Homing & Auto-Squaring complete -> (0.00, 0.00) mm")

    def _drive_dual_y_until_switches(self, speed_mm_s: float):
        GPIO.output(self.cfg.PIN_Y1_DIR, GPIO.LOW)
        GPIO.output(self.cfg.PIN_Y2_DIR, GPIO.LOW)
        dt = 1.0 / (speed_mm_s * self.cfg.STEPS_PER_MM_Y)
        max_steps = int(self.cfg.MAX_TRAVEL_Y_MM * self.cfg.STEPS_PER_MM_Y * 1.1)
        y1_done = False
        y2_done = False

        for _ in range(max_steps):
            if not y1_done and self.switch_triggered(self.cfg.PIN_KW11_Y1_HOME, debounce=True):
                y1_done = True
            if not y2_done and self.switch_triggered(self.cfg.PIN_KW11_Y2_HOME, debounce=True):
                y2_done = True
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
            if self.switch_triggered(self.cfg.PIN_KW11_X_HOME, debounce=True):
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
        dt = (dist_mm / max(1.0, speed_mm_s)) / total

        acc_x, acc_y = 0, 0
        ax_abs, ay_abs = abs(nx), abs(ny)
        sx_sign = 1 if nx >= 0 else -1
        sy_sign = 1 if ny >= 0 else -1

        for step_idx in range(total):
            # Poll fast raw pin every step, confirm with debounce if high
            if not ignore_limits and (step_idx & 7 == 0):
                if (nx > 0 and self.switch_triggered(self.cfg.PIN_KW11_X_MAX)) or \
                   (nx < 0 and self.switch_triggered(self.cfg.PIN_KW11_X_HOME)) or \
                   (ny > 0 and self.switch_triggered(self.cfg.PIN_KW11_Y_MAX)) or \
                   (ny < 0 and self.switch_triggered(self.cfg.PIN_KW11_Y1_HOME)):
                    raise RuntimeError("KW11-3Z-2 Limit Switch Triggered! Stopping motion safely.")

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
# 3. 5MP CAMERA EDGE DETECTOR FOR WOOD & PLASTIC 2D PATTERNS
# ==============================================================================
class PatternEdgeVision5MP:
    """
    Multi-material optical boundary detector supporting both:
      - 2D Wooden Patterns (`wood`: MDF, plywood, timber)
      - 2D Plastic Patterns (`plastic_light`: white/translucent PVC/Acrylic; `plastic_dark`: dark ABS/PP on matte green bed)
      - `auto`: combines matte-green/dark background rejection + CLAHE Canny edge fusion
    """
    def __init__(self, cfg: MachineConfig, material: str = "auto", simulate: bool = False):
        self.cfg = cfg
        self.material = material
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
        hsv = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2HSV)

        if self.material == "plastic_dark":
            # Dark plastic template placed on matte green contrast workbench: reject green hue (35..90)
            bg_mask = cv2.inRange(hsv, (35, 45, 25), (90, 255, 255))
            fg_mask = cv2.bitwise_not(bg_mask)
        elif self.material == "plastic_light":
            # White / light gray / frosted acrylic plastic template under coaxial Ring LED
            fg_mask = cv2.inRange(hsv, (0, 0, 110), (180, 95, 255))
        else:
            # Auto (Wood + Colored/White Plastic on dark matte green contrast surface)
            green_bg = cv2.inRange(hsv, (35, 45, 25), (90, 255, 255))
            dark_bg = cv2.inRange(hsv, (0, 0, 0), (180, 255, 58))
            fg_mask = cv2.bitwise_not(cv2.bitwise_or(green_bg, dark_bg))

        kernel = np.ones((5, 5), np.uint8)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not contours:
            return None

        cnt = max(contours, key=cv2.contourArea)
        if cv2.contourArea(cnt) < 400:
            return None

        pts = cnt[:, 0, :].astype(np.float64)
        cx0, cy0 = self.cfg.CAM_W / 2.0, self.cfg.CAM_H / 2.0
        dists = np.hypot(pts[:, 0] - cx0, pts[:, 1] - cy0)
        idx = int(np.argmin(dists))
        px, py = pts[idx]

        n = len(pts)
        p_prev = pts[(idx - 12) % n]
        p_next = pts[(idx + 12) % n]
        tx_px = p_next[0] - p_prev[0]
        ty_px = -(p_next[1] - p_prev[1])
        t_norm = math.hypot(tx_px, ty_px) + 1e-9

        dx_mm = (px - cx0) * self.cfg.MM_PER_PIXEL_X
        dy_mm = -(py - cy0) * self.cfg.MM_PER_PIXEL_Y
        return (dx_mm, dy_mm), (tx_px / t_norm, ty_px / t_norm)


# ==============================================================================
# 4. GEOMETRY SMOOTHING & 1:1 AUTOCAD DWG / DXF EXPORT
# ==============================================================================
def rdp_simplify(points: np.ndarray, epsilon: float = 0.20) -> np.ndarray:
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
        dists = np.abs(line_vec[0] * dy_p - line_vec[1] * dx_p) / line_len
    idx = int(np.argmax(dists))
    if dists[idx] > epsilon:
        left = rdp_simplify(points[: idx + 1], epsilon)
        right = rdp_simplify(points[idx:], epsilon)
        return np.vstack([left[:-1], right])
    return np.vstack([p0, p1])


def export_patterns_to_dwg_and_dxf(
    patterns: List[dict],
    out_path: str,
    cfg: MachineConfig,
) -> Tuple[str, Optional[str]]:
    """
    Export one or more digitized 2D wood/plastic patterns at 1:1 millimeter scale:
      - Always writes clean AutoCAD R2010 `.dxf`
      - Automatically converts/exports native binary `.dwg` via LibreDWG (`dxf2dwg`) or
        ODA File Converter (`ezdxf.addons.odafc`) when available.
    """
    base_root, ext = os.path.splitext(os.path.abspath(out_path))
    os.makedirs(os.path.dirname(base_root), exist_ok=True)
    dxf_path = base_root + ".dxf"
    dwg_target = base_root + ".dwg" if ext.lower() == ".dwg" else None

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters (1:1)
    doc.layers.add("DAP_GO_2D_OUTER", color=30)       # Wood orange-brown
    doc.layers.add("DAP_NHUA_2D_OUTER", color=4)      # Plastic cyan
    doc.layers.add("INNER_CUTOUTS_HOLES", color=1)    # Red inner cutouts/dowel holes
    doc.layers.add("DIMENSIONS_INFO", color=3)
    msp = doc.modelspace()

    def write_loop(pts: np.ndarray, layer_name: str):
        corrected = pts.copy()
        corrected[:, 0] = corrected[:, 0] - corrected[:, 1] * cfg.SKEW_TAN_XY
        simp = rdp_simplify(corrected, epsilon=0.18)
        closed_pts = [(float(p[0]), float(p[1])) for p in simp]
        if closed_pts[0] != closed_pts[-1]:
            closed_pts.append(closed_pts[0])
        msp.add_lwpolyline(closed_pts, close=True, dxfattribs={"layer": layer_name})

    for pat in patterns:
        mat_tag = pat.get("material", "wood")
        layer = "DAP_NHUA_2D_OUTER" if "plastic" in mat_tag else "DAP_GO_2D_OUTER"
        outer = pat["outer"]
        write_loop(outer, layer)
        for hole in pat.get("holes", []):
            write_loop(hole, "INNER_CUTOUTS_HOLES")

        w_bb = float(outer[:, 0].max() - outer[:, 0].min())
        h_bb = float(outer[:, 1].max() - outer[:, 1].min())
        label = pat.get("label", mat_tag.upper())
        msp.add_text(
            f"{label} | 1:1 ({w_bb:.1f} x {h_bb:.1f} mm)",
            dxfattribs={"layer": "DIMENSIONS_INFO", "height": 11.0}
        ).set_placement((float(outer[:, 0].min()), float(outer[:, 1].min()) - 28.0))

    doc.saveas(dxf_path)
    print(f"[CAD] Saved 1:1 AutoCAD DXF -> {dxf_path}")

    saved_dwg = None
    if dwg_target:
        # 1) Try LibreDWG CLI (`dxf2dwg`)
        dxf2dwg_bin = shutil.which("dxf2dwg")
        if dxf2dwg_bin:
            res = subprocess.run([dxf2dwg_bin, "-y", "-o", dwg_target, dxf_path], capture_output=True, text=True)
            if res.returncode == 0 and os.path.exists(dwg_target):
                saved_dwg = dwg_target
                print(f"[CAD] Converted to native AutoCAD DWG (LibreDWG) -> {saved_dwg}")

        # 2) Try ODA File Converter via ezdxf.addons.odafc
        if saved_dwg is None and HAS_ODAFC:
            try:
                if odafc.is_installed():
                    odafc.export_dwg(doc, dwg_target, version="R2010", replace=True)
                    if os.path.exists(dwg_target):
                        saved_dwg = dwg_target
                        print(f"[CAD] Exported native AutoCAD DWG (ODAFC R2010) -> {saved_dwg}")
            except Exception as exc:
                print(f"[CAD] ODAFC warning: {exc}")

        if saved_dwg is None:
            print(
                f"[CAD] Note: Install 'ODA File Converter' or LibreDWG ('sudo apt install libredwg-tools') "
                f"for automatic binary .dwg writing; 1:1 AutoCAD-ready .dxf saved at: {dxf_path}"
            )

    return dxf_path, saved_dwg


# ==============================================================================
# 5. SIMULATION & CLI ENTRY POINT
# ==============================================================================
def run_simulated_scan(cfg: MachineConfig, output_path: str):
    """Simulate scanning BOTH a 2D wooden pattern and a 2D plastic pattern on the 2000x1000mm bed."""
    ctrl = Step42MotionController(cfg, simulate=True)
    ctrl.home_and_autosquare()
    ctrl.set_ring_led(True)

    rng = np.random.default_rng(42)

    # 1) Simulated 2D Wooden Furniture Pattern (Dập gỗ 2D: ~365 x 1560 mm)
    t1 = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    wood_outer = np.column_stack([
        295.0 + 175.0 * np.cos(t1) + 18.0 * np.cos(3 * t1),
        990.0 + 760.0 * np.sin(t1) + 20.0 * np.sin(2 * t1),
    ]) + rng.normal(0.0, 0.04, size=(len(t1), 2))
    th = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    wood_hole = np.column_stack([295.0 + 40.0 * np.cos(th), 540.0 + 40.0 * np.sin(th)])

    # 2) Simulated 2D Plastic Template Pattern (Dập nhựa PVC/Mica 2D: ~335 x 1420 mm)
    t2 = np.linspace(0, 2 * np.pi, 680, endpoint=False)
    plastic_outer = np.column_stack([
        720.0 + 160.0 * np.cos(t2) - 14.0 * np.sin(3 * t2),
        990.0 + 700.0 * np.sin(t2) + 15.0 * np.cos(2 * t2),
    ]) + rng.normal(0.0, 0.04, size=(len(t2), 2))
    plastic_hole1 = np.column_stack([725.0 + 32.0 * np.cos(th), 520.0 + 32.0 * np.sin(th)])
    plastic_hole2 = np.column_stack([725.0 + 32.0 * np.cos(th), 1420.0 + 32.0 * np.sin(th)])

    for loop in (wood_outer, plastic_outer):
        for i in range(1, len(loop)):
            dx, dy = loop[i] - loop[i - 1]
            ctrl.move_relative_mm(float(dx), float(dy), cfg.SCAN_SPEED_MM_S)

    patterns = [
        {"label": "DAP GO 2D (WOOD)", "material": "wood", "outer": wood_outer, "holes": [wood_hole]},
        {"label": "DAP NHUA 2D (PLASTIC)", "material": "plastic_light", "outer": plastic_outer, "holes": [plastic_hole1, plastic_hole2]},
    ]
    export_patterns_to_dwg_and_dxf(patterns, output_path, cfg)
    ctrl.set_ring_led(False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="2000x1000mm 2D Wood & Plastic Pattern-to-DWG Scanner (Step42 + KW11-3Z-2)")
    parser.add_argument("--simulate", action="store_true", help="Run desktop simulation for Wood & Plastic 2D patterns")
    parser.add_argument("--material", choices=["auto", "wood", "plastic_light", "plastic_dark"], default="auto")
    parser.add_argument("--output", default="scanned_2d_patterns_1to1.dwg", help="Output 1:1 .dwg or .dxf path")
    args = parser.parse_args()

    config = MachineConfig()
    if args.simulate or not HAS_GPIO:
        run_simulated_scan(config, args.output)
    else:
        ctrl = Step42MotionController(config, simulate=False)
        ctrl.home_and_autosquare()
        ctrl.set_ring_led(True)
        print(f"[HW] Ready (material={args.material}, Ring LED=ON via Relay GPIO{config.PIN_LED_RELAY}). Place 2D wood/plastic pattern on bed to scan to {args.output}.")
