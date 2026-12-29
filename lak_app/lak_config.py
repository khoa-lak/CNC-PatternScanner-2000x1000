# -*- coding: utf-8 -*-
"""
LAK Configuration, Multi-Chip Profiles (Raspberry Pi 3 & Rockchip Luckfox RV1106) & Pattern Envelope Prediction
Hardware: Full-2020 2000x1000mm Dual-Y Step42 + ULN2803A + 3x A4988 + 5x [KW11-3Z-2] + Pi 3 / Luckfox RV1106 + Relay LED
"""

import os
import json
import math
from dataclasses import dataclass, asdict, field
from typing import Dict, Any

LAK_APP_DIR = os.path.dirname(os.path.abspath(__file__))
LAK_PROJECT_DIR = os.path.dirname(LAK_APP_DIR)
LAK_EXPORT_DIR = os.path.join(LAK_PROJECT_DIR, "lak_exports")
LAK_SETTINGS_PATH = os.path.join(LAK_APP_DIR, "lak_settings.json")
os.makedirs(LAK_EXPORT_DIR, exist_ok=True)

# Supported Embedded Controller Chip Profiles (Pi 3 BCM2837 & Rockchip Luckfox RV1106 + Pi 4B)
LAK_CHIP_PROFILES: Dict[str, Dict[str, Any]] = {
    "raspberry_pi_3": {
        "chip_id": "raspberry_pi_3",
        "display_name": "Raspberry Pi 3 (BCM2837)",
        "board_model": "Raspberry Pi 3 Model B / B+ (85×56 mm)",
        "soc_arch": "Broadcom BCM2837 Quad-Core Cortex-A53 1.2GHz",
        "gpio_driver": "rpi_gpio",
        "camera_model": "OV5647 5MP CSI (2592×1944)",
        "cam_w": 640,
        "cam_h": 480,
        "fov_x_mm": 112.6,
        "fov_y_mm": 84.5,
        "mm_per_pixel_x": 0.176,
        "mm_per_pixel_y": 0.176,
        "pins": {
            "pin_ena": 12,
            "pin_y1_step": 17,
            "pin_y1_dir": 27,
            "pin_y2_step": 22,
            "pin_y2_dir": 23,
            "pin_x_step": 24,
            "pin_x_dir": 25,
            "pin_led_relay": 18,
            "pin_kw11_y1_home": 5,
            "pin_kw11_y2_home": 6,
            "pin_kw11_y_max": 13,
            "pin_kw11_x_home": 19,
            "pin_kw11_x_max": 26,
        },
        "pinout_summary": (
            "BCM GPIO (40-Pin): ENA=12 | Y1(17,27) | Y2(22,23) | X(24,25) | LED=18 | KW11(5,6,13,19,26)"
        ),
        "default_board_ip": "raspberrypi.local",
        "default_camera_url": "http://raspberrypi.local:8090/snapshot.jpg",
        "cad_group_name": "HIDE_SHOW_01_HopDauQuet_Raspberry_Pi3",
    },
    "luckfox_rv1106": {
        "chip_id": "luckfox_rv1106",
        "display_name": "Rockchip Luckfox RV1106",
        "board_model": "Luckfox Pico Pro / Max RV1106G3 (72×21 mm)",
        "soc_arch": "Rockchip RV1106 Cortex-A7 1.2GHz + 1.0 TOPS NPU + Hardware ISP",
        "gpio_driver": "linux_sysfs",
        "camera_model": "SC3336 3MP MIPI CSI-2 ISP (2304×1296)",
        "cam_w": 640,
        "cam_h": 360,
        "fov_x_mm": 118.0,
        "fov_y_mm": 66.4,
        "mm_per_pixel_x": 0.184,
        "mm_per_pixel_y": 0.184,
        "pins": {
            "pin_ena": 55,           # GPIO1_C7
            "pin_y1_step": 54,       # GPIO1_C6
            "pin_y1_dir": 53,        # GPIO1_C5
            "pin_y2_step": 52,       # GPIO1_C4
            "pin_y2_dir": 57,        # GPIO1_D1
            "pin_x_step": 56,         # GPIO1_D0
            "pin_x_dir": 58,         # GPIO1_D2
            "pin_led_relay": 59,     # GPIO1_D3
            "pin_kw11_y1_home": 64,  # GPIO2_A0
            "pin_kw11_y2_home": 65,  # GPIO2_A1
            "pin_kw11_y_max": 66,    # GPIO2_A2
            "pin_kw11_x_home": 67,   # GPIO2_A3
            "pin_kw11_x_max": 68,    # GPIO2_A4
        },
        "pinout_summary": (
            "RV1106 (26-Pin): ENA=GPIO1_C7(55) | Y1=C6/C5(54,53) | Y2=C4/D1(52,57) | X=D0/D2(56,58) | LED=D3(59) | KW11=GPIO2_A0..A4(64..68)"
        ),
        "default_board_ip": "172.32.0.93",
        "default_camera_url": "rtsp://172.32.0.93/live/0",
        "cad_group_name": "HIDE_SHOW_02_HopDauQuet_Luckfox_RV1106",
    },
    "raspberry_pi_4": {
        "chip_id": "raspberry_pi_4",
        "display_name": "Raspberry Pi 4B (BCM2711)",
        "board_model": "Raspberry Pi 4 Model B (85×56 mm)",
        "soc_arch": "Broadcom BCM2711 Quad-Core Cortex-A72 1.5GHz",
        "gpio_driver": "rpi_gpio",
        "camera_model": "OV5647 5MP CSI (2592×1944)",
        "cam_w": 640,
        "cam_h": 480,
        "fov_x_mm": 112.6,
        "fov_y_mm": 84.5,
        "mm_per_pixel_x": 0.176,
        "mm_per_pixel_y": 0.176,
        "pins": {
            "pin_ena": 12,
            "pin_y1_step": 17,
            "pin_y1_dir": 27,
            "pin_y2_step": 22,
            "pin_y2_dir": 23,
            "pin_x_step": 24,
            "pin_x_dir": 25,
            "pin_led_relay": 18,
            "pin_kw11_y1_home": 5,
            "pin_kw11_y2_home": 6,
            "pin_kw11_y_max": 13,
            "pin_kw11_x_home": 19,
            "pin_kw11_x_max": 26,
        },
        "pinout_summary": (
            "BCM GPIO (40-Pin): ENA=12 | Y1(17,27) | Y2(22,23) | X(24,25) | LED=18 | KW11(5,6,13,19,26)"
        ),
        "default_board_ip": "raspberrypi.local",
        "default_camera_url": "http://raspberrypi.local:8090/snapshot.jpg",
        "cad_group_name": "HIDE_SHOW_01_HopDauQuet_Raspberry_Pi3",
    },
}


@dataclass
class LAKMachineConfig:
    machine_name: str = "LAK-2010 Full-2020 Optical CNC Digitizer"
    controller_chip: str = "raspberry_pi_3"  # 'raspberry_pi_3' | 'luckfox_rv1106' | 'raspberry_pi_4'
    camera_model: str = "OV5647 5MP CSI (2592×1944)"
    # GPIO Pinout -> ULN2803A Buffer -> 3x A4988 Breakout Boards
    pin_ena: int = 12
    pin_y1_step: int = 17
    pin_y1_dir: int = 27
    pin_y2_step: int = 22
    pin_y2_dir: int = 23
    pin_x_step: int = 24
    pin_x_dir: int = 25
    uln_inverts_enable: bool = True

    # Scan-Head 5V Relay (Coaxial Ring LED Ø66mm)
    pin_led_relay: int = 18
    led_relay_active_high: bool = True

    # 5x [KW11-3Z-2] Fail-Safe NC Limit Switches
    pin_kw11_y1_home: int = 5
    pin_kw11_y2_home: int = 6
    pin_kw11_y_max: int = 13
    pin_kw11_x_home: int = 19
    pin_kw11_x_max: int = 26
    kw11_trigger_level: int = 1
    kw11_debounce_samples: int = 3
    kw11_debounce_us: int = 1500

    # Full-2020 Gantry Kinematics & Work Envelope
    bed_width_x_mm: float = 1000.0
    bed_length_y_mm: float = 2000.0
    max_travel_x_mm: float = 850.0
    max_travel_y_mm: float = 1850.0
    steps_per_mm_x: float = 80.0
    steps_per_mm_y: float = 80.0
    soft_limits_enabled: bool = True

    # Speeds & Acceleration
    max_feed_mm_s: float = 150.0
    default_jog_mm_s: float = 75.0
    scan_feed_mm_s: float = 65.0
    homing_fast_mm_s: float = 40.0
    homing_slow_mm_s: float = 6.0
    homing_backoff_mm: float = 6.0

    # 5MP OV5647 Optical Calibration (Z_lens = 121.8mm above bed, FOV ~ 113 x 85 mm)
    cam_w: int = 640
    cam_h: int = 480
    fov_x_mm: float = 112.6
    fov_y_mm: float = 84.5
    mm_per_pixel_x: float = 0.176
    mm_per_pixel_y: float = 0.176
    lens_height_z_mm: float = 121.8
    skew_tan_xy: float = 0.0

    # Optional external DWG binary converter path (ODAFileConverter.exe or dxf2dwg)
    dwg_converter_path: str = ""

    # Embedded Board Connection (Local GPIO on board, Remote HTTP Agent over USB-RNDIS / LAN, or Digital-Twin Sim)
    connection_mode: str = "auto"        # 'auto' | 'remote_board' | 'simulate'
    board_ip: str = "172.32.0.93"        # 172.32.0.93 (Luckfox USB-C RNDIS) or raspberrypi.local / LAN IP
    board_port: int = 8090

    # Live Camera Viewer Settings (Toggleable ON / OFF directly in LAK Studio)
    camera_source_mode: str = "auto"     # 'auto' | 'rtsp_or_http' | 'usb_uvc' | 'sim'
    camera_url: str = ""                 # Blank = auto-derive from chip & board_ip (`rtsp://<ip>/live/0` on RV1106)
    camera_usb_index: int = 0
    camera_edge_overlay: bool = True
    camera_reticle: bool = True
    camera_flip_h: bool = False
    camera_flip_v: bool = False

    def get_effective_camera_url(self) -> str:
        custom = self.camera_url.strip()
        if custom:
            return custom
        host = (self.board_ip or "").strip() or self.get_chip_profile().get("default_board_ip", "172.32.0.93")
        if self.controller_chip == "luckfox_rv1106":
            return f"rtsp://{host}/live/0"
        return f"http://{host}:{self.board_port}/snapshot.jpg"

    def get_chip_profile(self) -> Dict[str, Any]:
        return LAK_CHIP_PROFILES.get(self.controller_chip, LAK_CHIP_PROFILES["raspberry_pi_3"])

    def apply_chip_profile(self, chip_id: str) -> Dict[str, Any]:
        if chip_id not in LAK_CHIP_PROFILES:
            raise ValueError(f"Chip không hợp lệ: {chip_id}")
        old_prof = self.get_chip_profile()
        prof = LAK_CHIP_PROFILES[chip_id]
        self.controller_chip = chip_id
        self.camera_model = prof["camera_model"]
        self.cam_w = int(prof["cam_w"])
        self.cam_h = int(prof["cam_h"])
        self.fov_x_mm = float(prof["fov_x_mm"])
        self.fov_y_mm = float(prof["fov_y_mm"])
        self.mm_per_pixel_x = float(prof["mm_per_pixel_x"])
        self.mm_per_pixel_y = float(prof["mm_per_pixel_y"])
        for pk, pv in prof["pins"].items():
            if hasattr(self, pk):
                setattr(self, pk, int(pv))
        known_defaults = {"172.32.0.93", "raspberrypi.local", "", old_prof.get("default_board_ip", "")}
        if self.board_ip.strip() in known_defaults:
            self.board_ip = prof.get("default_board_ip", "172.32.0.93")
        known_cam_urls = {
            "", "rtsp://172.32.0.93/live/0", "http://raspberrypi.local:8090/snapshot.jpg",
            old_prof.get("default_camera_url", ""),
        }
        if self.camera_url.strip() in known_cam_urls:
            self.camera_url = ""
        return prof

    def save(self, path: str = LAK_SETTINGS_PATH) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, path: str = LAK_SETTINGS_PATH) -> "LAKMachineConfig":
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                valid_keys = {k for k in cls.__dataclass_fields__.keys()}
                filtered = {k: v for k, v in data.items() if k in valid_keys}
                return cls(**filtered)
            except Exception:
                pass
        cfg = cls()
        cfg.save(path)
        return cfg


@dataclass
class LAKPatternEnvelopeSetup:
    """
    Operator input for expected template size ('Nhập khổ rập để dự đoán trước kích thước bao').
    Computes predicted pattern box, safe scan bounding box, travel validation, camera grid tiles, and ETA.
    """
    pattern_code: str = "LAK-RAP-2026-01"
    material: str = "wood"                 # 'wood', 'plastic_light', 'plastic_dark', 'auto'
    thickness_mm: float = 8.0              # Template thickness (3..25 mm) for parallax compensation
    origin_x_mm: float = 110.0             # Expected lower-left X placement on machine coordinate system
    origin_y_mm: float = 140.0             # Expected lower-left Y placement on machine coordinate system
    expected_width_x_mm: float = 360.0     # Expected template width along X (mm)
    expected_length_y_mm: float = 1150.0   # Expected template length along Y (mm)
    margin_mm: float = 30.0                # Safety scan margin around expected template (mm)
    scan_mode: str = "contour_follow"      # 'contour_follow' | 'raster_roi'
    detect_inner_holes: bool = True
    sim_shape_preset: str = "bodice_wood"  # 'bodice_wood', 'shoe_sole_pvc', 'chair_leg_mdf', 'rect_plate', 'dual_demo'

    def predict_envelope(self, cfg: LAKMachineConfig) -> Dict[str, Any]:
        pat_x0 = float(self.origin_x_mm)
        pat_y0 = float(self.origin_y_mm)
        pat_x1 = pat_x0 + max(10.0, float(self.expected_width_x_mm))
        pat_y1 = pat_y0 + max(10.0, float(self.expected_length_y_mm))

        m = max(0.0, float(self.margin_mm))
        env_x0 = pat_x0 - m
        env_y0 = pat_y0 - m
        env_x1 = pat_x1 + m
        env_y1 = pat_y1 + m

        clamped_x0 = max(0.0, min(cfg.max_travel_x_mm, env_x0))
        clamped_y0 = max(0.0, min(cfg.max_travel_y_mm, env_y0))
        clamped_x1 = max(0.0, min(cfg.max_travel_x_mm, env_x1))
        clamped_y1 = max(0.0, min(cfg.max_travel_y_mm, env_y1))

        warnings = []
        if env_x0 < 0.0:
            warnings.append(f"Biên trái khung bao (X={env_x0:.1f} mm) vượt quá gốc X=0 mm!")
        if env_y0 < 0.0:
            warnings.append(f"Biên trước khung bao (Y={env_y0:.1f} mm) vượt quá gốc Y=0 mm!")
        if env_x1 > cfg.max_travel_x_mm:
            warnings.append(
                f"Biên phải khung bao (X={env_x1:.1f} mm) vượt hành trình X tối đa ({cfg.max_travel_x_mm:.1f} mm)!"
            )
        if env_y1 > cfg.max_travel_y_mm:
            warnings.append(
                f"Biên sau khung bao (Y={env_y1:.1f} mm) vượt hành trình Y tối đa ({cfg.max_travel_y_mm:.1f} mm)!"
            )

        env_w = env_x1 - env_x0
        env_h = env_y1 - env_y0
        pat_w = pat_x1 - pat_x0
        pat_h = pat_y1 - pat_y0

        # Camera overlap tiles (75% step of FOV)
        step_x = max(25.0, cfg.fov_x_mm * 0.75)
        step_y = max(25.0, cfg.fov_y_mm * 0.75)
        tiles_x = max(1, int(math.ceil(env_w / step_x)))
        tiles_y = max(1, int(math.ceil(env_h / step_y)))
        total_tiles = tiles_x * tiles_y

        est_perimeter_mm = 2.0 * (pat_w + pat_h) * 0.92
        spd = max(10.0, cfg.scan_feed_mm_s)
        if self.scan_mode == "raster_roi":
            path_len_mm = tiles_y * env_w + max(0, tiles_y - 1) * step_y
            eta_sec = path_len_mm / spd + total_tiles * 0.08
        else:
            hole_factor = 1.35 if self.detect_inner_holes else 1.0
            path_len_mm = est_perimeter_mm * hole_factor + math.hypot(pat_x0, pat_y0) * 0.5
            eta_sec = path_len_mm / spd + 3.5

        # Optical parallax scale factor from template top face Z = thickness_mm vs bed Z = 0
        eff_wd = max(40.0, cfg.lens_height_z_mm - max(0.0, self.thickness_mm))
        parallax_scale = eff_wd / cfg.lens_height_z_mm

        return {
            "pattern_code": self.pattern_code,
            "material": self.material,
            "thickness_mm": round(self.thickness_mm, 2),
            "scan_mode": self.scan_mode,
            "detect_inner_holes": self.detect_inner_holes,
            "sim_shape_preset": self.sim_shape_preset,
            "pattern_box_mm": {
                "x_min": round(pat_x0, 2),
                "y_min": round(pat_y0, 2),
                "x_max": round(pat_x1, 2),
                "y_max": round(pat_y1, 2),
                "width_x": round(pat_w, 2),
                "length_y": round(pat_h, 2),
                "area_cm2": round((pat_w * pat_h) / 100.0, 1),
            },
            "scan_envelope_mm": {
                "x_min": round(env_x0, 2),
                "y_min": round(env_y0, 2),
                "x_max": round(env_x1, 2),
                "y_max": round(env_y1, 2),
                "clamped_x_min": round(clamped_x0, 2),
                "clamped_y_min": round(clamped_y0, 2),
                "clamped_x_max": round(clamped_x1, 2),
                "clamped_y_max": round(clamped_y1, 2),
                "width_x": round(env_w, 2),
                "length_y": round(env_h, 2),
                "margin_mm": round(m, 2),
                "area_cm2": round((env_w * env_h) / 100.0, 1),
            },
            "camera_grid": {
                "fov_x_mm": cfg.fov_x_mm,
                "fov_y_mm": cfg.fov_y_mm,
                "tiles_x": tiles_x,
                "tiles_y": tiles_y,
                "total_tiles": total_tiles,
            },
            "estimates": {
                "perimeter_mm": round(est_perimeter_mm, 1),
                "travel_path_mm": round(path_len_mm, 1),
                "eta_seconds": round(eta_sec, 1),
                "optical_depth_scale": round(parallax_scale, 5),
            },
            "fits_machine_travel": len(warnings) == 0,
            "warnings": warnings,
        }
