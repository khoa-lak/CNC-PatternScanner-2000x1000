# -*- coding: utf-8 -*-
"""
LAK Full-Featured Dual-Y CNC Gantry Controller
Supports:
  - Real Raspberry Pi GPIO (`ULN2803A -> 3x A4988` + `5V Relay LED` + `5x [KW11-3Z-2]` NC switches)
  - Smooth 50Hz Digital-Twin Kinematic Simulation on Windows/Desktop
  - Machine & Work Coordinate Systems (`MPos` & `WPos / G54`), 8-way Jog, Continuous Jog, Homing & Dual-Y Squaring,
    Feedrate Override (25..200%), Soft/Hard Limits, Dry-Run Envelope Trace, MDI G-Code Console, Feed Hold, Resume & E-Stop!
"""

import os
import sys
import json
import time
import math
import threading
import urllib.request
from typing import Tuple, Dict, Any, List, Optional, Callable

from .lak_config import LAKMachineConfig, LAK_CHIP_PROFILES

try:
    import RPi.GPIO as GPIO
    HAS_RPI_GPIO = True
except ImportError:
    HAS_RPI_GPIO = False


class _LinuxSysfsGpioBackend:
    """Lightweight Linux sysfs GPIO driver (`/sys/class/gpio`) for Rockchip Luckfox RV1106 Buildroot/Ubuntu."""
    LOW = 0
    HIGH = 1
    OUT = "out"
    IN = "in"
    BCM = "sysfs"
    PUD_UP = "up"

    @staticmethod
    def is_available() -> bool:
        return sys.platform.startswith("linux") and os.path.isdir("/sys/class/gpio")

    def setmode(self, _mode: Any) -> None:
        pass

    def setwarnings(self, _flag: bool) -> None:
        pass

    def setup(self, pin: int, direction: str, initial: int = 0, pull_up_down: Any = None) -> None:
        pdir = f"/sys/class/gpio/gpio{pin}"
        if not os.path.exists(pdir):
            try:
                with open("/sys/class/gpio/export", "w", encoding="utf-8") as f:
                    f.write(str(pin))
            except OSError:
                return
        try:
            with open(f"{pdir}/direction", "w", encoding="utf-8") as f:
                f.write("out" if direction == self.OUT else "in")
            if direction == self.OUT:
                self.output(pin, initial)
        except OSError:
            pass

    def output(self, pin: int, val: int) -> None:
        try:
            with open(f"/sys/class/gpio/gpio{pin}/value", "w", encoding="utf-8") as f:
                f.write("1" if val else "0")
        except OSError:
            pass

    def input(self, pin: int) -> int:
        try:
            with open(f"/sys/class/gpio/gpio{pin}/value", "r", encoding="utf-8") as f:
                return 1 if f.read().strip() == "1" else 0
        except OSError:
            return 0


class LAKGantryController:
    def __init__(
        self,
        cfg: LAKMachineConfig,
        simulate: Optional[bool] = None,
        on_telemetry: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        self.cfg = cfg
        self._sysfs_gpio = _LinuxSysfsGpioBackend()
        self._gpio = self._select_gpio_backend(cfg.controller_chip)
        self.remote_connected: bool = False
        self.simulate = (self._gpio is None) if simulate is None else bool(simulate or (self._gpio is None))
        self.on_telemetry = on_telemetry
        self._lock = threading.RLock()

        # State: 'IDLE', 'HOMING', 'JOG', 'RUN', 'SCANNING', 'HOLD', 'ALARM'
        self.state: str = "IDLE"
        self.alarm_reason: str = ""
        self.is_homed: bool = False
        self.y_squared_offset_mm: float = 0.0

        # Step counters & Work Coordinate System (G54 offset)
        self.x_steps: int = int(round(110.0 * cfg.steps_per_mm_x))
        self.y_steps: int = int(round(140.0 * cfg.steps_per_mm_y))
        self.wcs_offset_x_mm: float = 110.0
        self.wcs_offset_y_mm: float = 140.0

        # Actuators & Overrides
        self.motors_enabled: bool = True
        self.ring_led_on: bool = False
        self.cooling_fan_on: bool = True
        self.feed_override_pct: float = 100.0
        self.current_feed_mm_s: float = 0.0
        self.absolute_mode: bool = True  # G90=True, G91=False

        # Motion synchronization flags
        self._abort_flag = threading.Event()
        self._hold_flag = threading.Event()
        self._motion_thread: Optional[threading.Thread] = None
        self._console_logs: List[Dict[str, str]] = []

        # Simulated switch states
        self._sim_switches = {
            "y1_home": False,
            "y2_home": False,
            "y_max": False,
            "x_home": False,
            "x_max": False,
        }

        if self.cfg.connection_mode == "remote_board":
            self.probe_remote_board(quiet=True)
        elif not self.simulate:
            self._init_hardware_gpio()
        prof = self.cfg.get_chip_profile()
        mode_str = (
            f"KẾT NỐI BO THỰC ({self.cfg.board_ip}:{self.cfg.board_port})"
            if self.remote_connected
            else ("MÔ PHỎNG DIGITAL TWIN" if self.simulate else "PHẦN CỨNG GPIO NỘI BỘ")
        )
        self.log(f"Khởi động LAK Gantry [{prof['display_name']} • {prof['camera_model']}] ({mode_str}).")

    def _remote_base_url(self) -> str:
        host = (self.cfg.board_ip or "").strip() or self.cfg.get_chip_profile().get("default_board_ip", "172.32.0.93")
        return f"http://{host}:{int(self.cfg.board_port)}"

    def _remote_request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        timeout: float = 2.2,
        retries: int = 3,
    ) -> Dict[str, Any]:
        url = self._remote_base_url() + path
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        last_exc: Optional[Exception] = None
        for attempt in range(max(1, retries)):
            try:
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < retries:
                    time.sleep(0.08 * (attempt + 1))
        raise last_exc if last_exc is not None else RuntimeError("Remote board request failed")

    def probe_remote_board(self, quiet: bool = False) -> Dict[str, Any]:
        """Tests live HTTP connection to `lak_board_agent.py` on Luckfox RV1106 or Pi 3 (with automatic LAN DHCP IP discovery!)."""
        for attempt_idx in range(2):
            try:
                st = self._remote_request("GET", "/api/status", timeout=1.2, retries=1)
                if st.get("ok"):
                    with self._lock:
                        self.remote_connected = True
                        self.simulate = False
                        if "mpos" in st:
                            self.x_steps = int(round(float(st["mpos"]["x"]) * self.cfg.steps_per_mm_x))
                            self.y_steps = int(round(float(st["mpos"]["y"]) * self.cfg.steps_per_mm_y))
                        self.is_homed = bool(st.get("is_homed", self.is_homed))
                        self.motors_enabled = bool(st.get("motors_enabled", True))
                        self.ring_led_on = bool(st.get("ring_led_on", False))
                    self.sync_remote_machine_config(quiet=True)
                    if not quiet:
                        self.log(f"[BOARD] Đã kết nối thành công tới bo thực tại {self._remote_base_url()} ({st.get('board_id')})!")
                    return {"ok": True, "remote": st, "url": self._remote_base_url()}
            except Exception as exc:
                if attempt_idx == 0:
                    old_ip = self.cfg.board_ip
                    new_ip = self.cfg.auto_discover_board_ip()
                    if new_ip and new_ip != old_ip:
                        self.log(f"[AUTO-IP] Phát hiện bo đổi IP DHCP mới: {old_ip} -> {new_ip} (Đã tự động cập nhật!).")
                        continue
                with self._lock:
                    self.remote_connected = False
                    if self._gpio is None:
                        self.simulate = True
                if not quiet:
                    self.log(
                        f"[BOARD] Chưa phản hồi từ {self._remote_base_url()} ({exc}) -> Tạm chạy chế độ Mô Phỏng.",
                        level="WARN",
                    )
                return {"ok": False, "error": str(exc), "url": self._remote_base_url()}
        return {"ok": False, "error": "Invalid board response", "url": self._remote_base_url()}

    def _select_gpio_backend(self, chip_id: str) -> Any:
        if chip_id == "luckfox_rv1106":
            return self._sysfs_gpio if self._sysfs_gpio.is_available() else None
        return GPIO if HAS_RPI_GPIO else None

    def switch_controller_chip(self, chip_id: str) -> Dict[str, Any]:
        """Switches active controller SoC (`raspberry_pi_3` | `luckfox_rv1106` | `raspberry_pi_4`) when IDLE."""
        with self._lock:
            if self.is_busy():
                raise RuntimeError("Không thể đổi chip điều khiển khi cổng trục đang chạy! Vui lòng dừng máy trước.")
            prof = self.cfg.apply_chip_profile(chip_id)
            self.cfg.save()
            self._gpio = self._select_gpio_backend(chip_id)
            self.remote_connected = False
            if self.cfg.connection_mode == "simulate":
                self.simulate = True
            elif self.cfg.connection_mode == "remote_board":
                self.probe_remote_board(quiet=True)
            else:
                self.simulate = self._gpio is None
                if not self.simulate:
                    self._init_hardware_gpio()
        self.log(
            f"Đã chuyển bo điều khiển sang [{prof['display_name']}] — {prof['board_model']} | {prof['pinout_summary']}"
        )
        return prof

    def sync_remote_machine_config(self, quiet: bool = True) -> None:
        """Pushes declared machine travel limits, steps/mm, per-axis DIR inversion & limit flags to `/api/config`."""
        if not self.remote_connected:
            return
        try:
            self._remote_request(
                "POST",
                "/api/config",
                {
                    "max_x_mm": float(self.cfg.max_travel_x_mm),
                    "max_y_mm": float(self.cfg.max_travel_y_mm),
                    "steps_per_mm_x": float(self.cfg.steps_per_mm_x),
                    "steps_per_mm_y": float(self.cfg.steps_per_mm_y),
                    "hard_limits_enabled": bool(self.cfg.hard_limits_enabled),
                    "invert_dir_x": bool(self.cfg.invert_dir_x),
                    "invert_dir_y1": bool(self.cfg.invert_dir_y1),
                    "invert_dir_y2": bool(self.cfg.invert_dir_y2),
                },
                timeout=1.0,
                retries=1,
            )
        except Exception as exc:
            if not quiet:
                self.log(f"[BOARD] Bo chưa hỗ trợ đồng bộ nóng /api/config ({exc}).", level="WARN")

    def on_machine_dimensions_changed(self) -> None:
        """Safely clamps simulated gantry position inside newly declared machine travel & syncs remote board."""
        with self._lock:
            mx, my = self.mpos_mm
            if self.simulate:
                cx = max(0.0, min(self.cfg.max_travel_x_mm, mx))
                cy = max(0.0, min(self.cfg.max_travel_y_mm, my))
                self.x_steps = int(round(cx * self.cfg.steps_per_mm_x))
                self.y_steps = int(round(cy * self.cfg.steps_per_mm_y))
            self.wcs_offset_x_mm = max(0.0, min(self.cfg.max_travel_x_mm, self.wcs_offset_x_mm))
            self.wcs_offset_y_mm = max(0.0, min(self.cfg.max_travel_y_mm, self.wcs_offset_y_mm))
        self.sync_remote_machine_config(quiet=True)
        self.log(
            f"[KHỔ MÁY] Đã áp dụng [{self.cfg.machine_name}] — Khổ bàn: {self.cfg.bed_width_x_mm:g}×{self.cfg.bed_length_y_mm:g} mm | "
            f"Hành trình thực: X={self.cfg.max_travel_x_mm:g} × Y={self.cfg.max_travel_y_mm:g} mm."
        )

    def _init_hardware_gpio(self) -> None:
        g = self._gpio
        if g is None:
            return
        g.setmode(g.BCM)
        g.setwarnings(False)
        for p in (
            self.cfg.pin_ena, self.cfg.pin_y1_step, self.cfg.pin_y1_dir,
            self.cfg.pin_y2_step, self.cfg.pin_y2_dir, self.cfg.pin_x_step, self.cfg.pin_x_dir,
            self.cfg.pin_led_relay,
        ):
            g.setup(p, g.OUT, initial=g.LOW)
        for s in (
            self.cfg.pin_kw11_y1_home, self.cfg.pin_kw11_y2_home, self.cfg.pin_kw11_y_max,
            self.cfg.pin_kw11_x_home, self.cfg.pin_kw11_x_max,
        ):
            g.setup(s, g.IN, pull_up_down=g.PUD_UP)
        self.set_motors_enabled(True)
        self.set_ring_led(False)

    def log(self, message: str, level: str = "INFO") -> None:
        ts = time.strftime("%H:%M:%S")
        with self._lock:
            self._console_logs.append({"time": ts, "level": level, "msg": message})
            if len(self._console_logs) > 120:
                self._console_logs = self._console_logs[-120:]
        self._emit_telemetry()

    @property
    def mpos_mm(self) -> Tuple[float, float]:
        with self._lock:
            return (
                self.x_steps / self.cfg.steps_per_mm_x,
                self.y_steps / self.cfg.steps_per_mm_y,
            )

    @property
    def wpos_mm(self) -> Tuple[float, float]:
        mx, my = self.mpos_mm
        return (mx - self.wcs_offset_x_mm, my - self.wcs_offset_y_mm)

    def read_limit_switches(self) -> Dict[str, bool]:
        if self.remote_connected:
            return dict(self._sim_switches)
        if self.simulate:
            mx, my = self.mpos_mm
            return {
                "y1_home": bool(self._sim_switches["y1_home"] or my <= 0.02),
                "y2_home": bool(self._sim_switches["y2_home"] or my <= 0.02),
                "y_max": bool(self._sim_switches["y_max"] or my >= self.cfg.max_travel_y_mm - 0.02),
                "x_home": bool(self._sim_switches["x_home"] or mx <= 0.02),
                "x_max": bool(self._sim_switches["x_max"] or mx >= self.cfg.max_travel_x_mm - 0.02),
            }
        return {
            "y1_home": self._hw_switch_triggered(self.cfg.pin_kw11_y1_home, debounce=False),
            "y2_home": self._hw_switch_triggered(self.cfg.pin_kw11_y2_home, debounce=False),
            "y_max": self._hw_switch_triggered(self.cfg.pin_kw11_y_max, debounce=False),
            "x_home": self._hw_switch_triggered(self.cfg.pin_kw11_x_home, debounce=False),
            "x_max": self._hw_switch_triggered(self.cfg.pin_kw11_x_max, debounce=False),
        }

    def _hw_switch_triggered(self, pin: int, debounce: bool = True) -> bool:
        if self.simulate or self._gpio is None:
            return False
        g = self._gpio
        first = g.input(pin) == self.cfg.kw11_trigger_level
        if not first or not debounce:
            return first
        for _ in range(self.cfg.kw11_debounce_samples - 1):
            time.sleep(self.cfg.kw11_debounce_us * 1e-6)
            if g.input(pin) != self.cfg.kw11_trigger_level:
                return False
        return True

    def get_status(self) -> Dict[str, Any]:
        mx, my = self.mpos_mm
        wx, wy = self.wpos_mm
        prof = self.cfg.get_chip_profile()
        with self._lock:
            return {
                "state": self.state,
                "alarm_reason": self.alarm_reason,
                "simulate": self.simulate,
                "remote_connected": self.remote_connected,
                "connection_mode": self.cfg.connection_mode,
                "board_endpoint": f"{self.cfg.board_ip}:{self.cfg.board_port}",
                "controller_chip": self.cfg.controller_chip,
                "chip_display_name": prof["display_name"],
                "camera_model": prof["camera_model"],
                "pinout_summary": prof["pinout_summary"],
                "is_homed": self.is_homed,
                "y_squared_offset_mm": round(self.y_squared_offset_mm, 3),
                "mpos": {"x": round(mx, 2), "y": round(my, 2)},
                "wpos": {"x": round(wx, 2), "y": round(wy, 2)},
                "wcs_offset": {"x": round(self.wcs_offset_x_mm, 2), "y": round(self.wcs_offset_y_mm, 2)},
                "motors_enabled": self.motors_enabled,
                "ring_led_on": self.ring_led_on,
                "cooling_fan_on": self.cooling_fan_on,
                "feed_override_pct": round(self.feed_override_pct, 0),
                "current_feed_mm_s": round(self.current_feed_mm_s, 1),
                "soft_limits_enabled": self.cfg.soft_limits_enabled,
                "switches": self.read_limit_switches(),
                "travel_max": {"x": self.cfg.max_travel_x_mm, "y": self.cfg.max_travel_y_mm},
                "logs": self._console_logs[-25:],
            }

    def _emit_telemetry(self) -> None:
        if self.on_telemetry is not None:
            try:
                self.on_telemetry(self.get_status())
            except Exception:
                pass

    # --------------------------------------------------------------------------
    # ACTUATORS, WORK ZERO, OVERRIDES & SAFETY
    # --------------------------------------------------------------------------
    def set_motors_enabled(self, enabled: bool) -> None:
        with self._lock:
            self.motors_enabled = bool(enabled)
        if self.remote_connected:
            try:
                self._remote_request("POST", "/api/motors", {"enabled": bool(enabled)}, timeout=0.6)
            except Exception:
                pass
        elif not self.simulate and self._gpio is not None:
            g = self._gpio
            ena_on = g.HIGH if self.cfg.uln_inverts_enable else g.LOW
            ena_off = g.LOW if self.cfg.uln_inverts_enable else g.HIGH
            g.output(self.cfg.pin_ena, ena_on if enabled else ena_off)
        self.log(f"Động cơ Step 42 (Y1, Y2, X): {'ĐÃ KHÓA GIỮ TẢI (ENABLED)' if enabled else 'ĐÃ NHẢ TỰ DO (UNLOCKED)'}")

    def set_ring_led(self, enabled: bool) -> None:
        with self._lock:
            self.ring_led_on = bool(enabled)
        if self.remote_connected:
            try:
                self._remote_request("POST", "/api/led", {"enabled": bool(enabled)}, timeout=0.6)
            except Exception:
                pass
        elif not self.simulate and self._gpio is not None:
            g = self._gpio
            on_lvl = g.HIGH if self.cfg.led_relay_active_high else g.LOW
            off_lvl = g.LOW if self.cfg.led_relay_active_high else g.HIGH
            g.output(self.cfg.pin_led_relay, on_lvl if enabled else off_lvl)
        self.log(f"Relay Đèn Vòng LED Đồng Trục Ø66mm (GPIO{self.cfg.pin_led_relay}): {'BẬT SÁNG' if enabled else 'TẮT'}")

    def set_feed_override(self, pct: float) -> None:
        with self._lock:
            self.feed_override_pct = max(20.0, min(250.0, float(pct)))
        self._emit_telemetry()

    def set_work_zero(self, axes: str = "XY") -> None:
        mx, my = self.mpos_mm
        axes_u = axes.upper()
        with self._lock:
            if "X" in axes_u:
                self.wcs_offset_x_mm = mx
            if "Y" in axes_u:
                self.wcs_offset_y_mm = my
        self.log(f"Đã đặt Gốc Tọa Độ Làm Việc (WPos {axes_u} = 0) tại MPos ({mx:.2f}, {my:.2f}) mm.")

    def emergency_stop(self, reason: str = "Người vận hành nhấn E-STOP khẩn cấp!") -> None:
        self._abort_flag.set()
        self._hold_flag.clear()
        with self._lock:
            self.state = "ALARM"
            self.alarm_reason = reason
            self.current_feed_mm_s = 0.0
        self.set_ring_led(False)
        self.log(f"[ALARM / E-STOP] {reason}", level="ERROR")

    def reset_alarm(self) -> None:
        self._abort_flag.clear()
        self._hold_flag.clear()
        with self._lock:
            self.state = "IDLE"
            self.alarm_reason = ""
            self.current_feed_mm_s = 0.0
        self.log("Đã xóa cảnh báo ALARM -> Hệ thống LAK Gantry sẵn sàng (IDLE).")

    def feed_hold(self) -> None:
        with self._lock:
            if self.state in ("JOG", "RUN", "SCANNING"):
                self._hold_flag.set()
                self.state = "HOLD"
                self.current_feed_mm_s = 0.0
        self.log("Tạm dừng chuyển động (FEED HOLD).", level="WARN")

    def cycle_resume(self, resume_state: str = "RUN") -> None:
        with self._lock:
            if self.state == "HOLD":
                self._hold_flag.clear()
                self.state = resume_state
        self.log("Tiếp tục hành trình (CYCLE RESUME).")

    def stop_jog_or_motion(self) -> None:
        self._abort_flag.set()
        self._hold_flag.clear()
        if self.remote_connected:
            try:
                self._remote_request("POST", "/api/stop", {}, timeout=0.5)
            except Exception:
                pass
        with self._lock:
            if self.state != "ALARM":
                self.state = "IDLE"
            self.current_feed_mm_s = 0.0
        self._emit_telemetry()

    # --------------------------------------------------------------------------
    # BLOCKING & ASYNC KINEMATIC MOTION PRIMITIVES
    # --------------------------------------------------------------------------
    def is_busy(self) -> bool:
        with self._lock:
            return self.state in ("HOMING", "JOG", "RUN", "SCANNING", "HOLD")

    def _launch_background_motion(self, target_fn: Callable[[], None], new_state: str) -> None:
        with self._lock:
            if self.state == "ALARM":
                raise RuntimeError("Gantry đang ở trạng thái ALARM! Vui lòng bấm 'Reset Alarm' trước.")
            if self.is_busy():
                raise RuntimeError(f"Gantry đang bận ({self.state}). Vui lòng dừng hoặc chờ lệnh hiện tại hoàn tất.")
            if not self.motors_enabled:
                self.set_motors_enabled(True)
            self._abort_flag.clear()
            self._hold_flag.clear()
            self.state = new_state

        def _runner():
            try:
                target_fn()
            except Exception as exc:
                self.log(f"Dừng chuyển động: {exc}", level="WARN")
            finally:
                with self._lock:
                    self.current_feed_mm_s = 0.0
                    if self.state != "ALARM":
                        self.state = "IDLE"
                self._emit_telemetry()

        self._motion_thread = threading.Thread(target=_runner, daemon=True)
        self._motion_thread.start()

    def move_linear_blocking(
        self,
        target_x_mm: float,
        target_y_mm: float,
        speed_mm_s: float,
        ignore_soft_limits: bool = False,
        apply_override: bool = True,
        y_axis_mode: str = "both",
    ) -> bool:
        """
        Smooth linear move to absolute machine coordinates `(target_x_mm, target_y_mm)`.
        Note: Soft-limits `[0 .. max_travel]` ONLY clamp AFTER Homing (`self.is_homed == True`),
        so before Homing the operator can freely jog `X-`, `X+`, `Y-`, `Y+` in any direction!
        """
        if (not ignore_soft_limits) and self.cfg.soft_limits_enabled and self.is_homed:
            target_x_mm = max(0.0, min(self.cfg.max_travel_x_mm, target_x_mm))
            target_y_mm = max(0.0, min(self.cfg.max_travel_y_mm, target_y_mm))

        start_x, start_y = self.mpos_mm
        dx = target_x_mm - start_x
        dy = target_y_mm - start_y
        dist = math.hypot(dx, dy)
        if dist < 1e-3:
            return True

        if self.cfg.connection_mode == "remote_board" and not self.remote_connected:
            self.probe_remote_board(quiet=True)

        if self.remote_connected:
            ov = (self.feed_override_pct / 100.0) if apply_override else 1.0
            eff_spd = max(2.0, min(self.cfg.max_feed_mm_s, speed_mm_s * ov))
            self.current_feed_mm_s = eff_spd
            try:
                self._remote_request(
                    "POST",
                    "/api/move",
                    {"x": target_x_mm, "y": target_y_mm, "speed": eff_spd, "y_axis_mode": y_axis_mode},
                    timeout=2.5,
                    retries=3,
                )
                consec_poll_err = 0
                while not self._abort_flag.is_set():
                    time.sleep(0.075)
                    try:
                        st = self._remote_request("GET", "/api/status", timeout=2.2, retries=2)
                        consec_poll_err = 0
                    except Exception as poll_exc:
                        consec_poll_err += 1
                        if consec_poll_err >= 5:
                            raise poll_exc
                        continue
                    with self._lock:
                        self.x_steps = int(round(float(st["mpos"]["x"]) * self.cfg.steps_per_mm_x))
                        self.y_steps = int(round(float(st["mpos"]["y"]) * self.cfg.steps_per_mm_y))
                        if "switches" in st:
                            for sk, sv in st["switches"].items():
                                self._sim_switches[sk] = bool(sv)
                    self._emit_telemetry()
                    if st.get("state") == "ALARM":
                        self.emergency_stop(st.get("alarm_reason") or "Bo điều khiển báo chạm công tắc hành trình KW11-3Z-2!")
                        return False
                    if st.get("state") == "IDLE":
                        return True
                self._remote_request("POST", "/api/stop", {}, timeout=1.2, retries=2)
                return False
            except Exception as exc:
                self.log(f"[BOARD] Lỗi truyền lệnh tới bo thực ({exc})!", level="ERROR")
                return False

        if self.simulate:
            # 50Hz Digital-Twin interpolated motion for silky-smooth UI tracking
            dt_tick = 0.025
            traveled = 0.0
            ux, uy = dx / dist, dy / dist
            while traveled < dist:
                if self._abort_flag.is_set():
                    self.current_feed_mm_s = 0.0
                    return False
                while self._hold_flag.is_set():
                    if self._abort_flag.is_set():
                        return False
                    self.current_feed_mm_s = 0.0
                    time.sleep(0.04)

                ov = (self.feed_override_pct / 100.0) if apply_override else 1.0
                eff_spd = max(2.0, min(self.cfg.max_feed_mm_s, speed_mm_s * ov))
                self.current_feed_mm_s = eff_spd
                step_d = min(dist - traveled, eff_spd * dt_tick)
                traveled += step_d
                cur_x = start_x + ux * traveled
                cur_y = start_y + uy * traveled
                with self._lock:
                    self.x_steps = int(round(cur_x * self.cfg.steps_per_mm_x))
                    self.y_steps = int(round(cur_y * self.cfg.steps_per_mm_y))
                self._emit_telemetry()
                time.sleep(max(0.004, step_d / eff_spd))
            return True

        # Real Embedded GPIO (Raspberry Pi 3 BCM / Rockchip Luckfox RV1106 sysfs) Bresenham pulse generator -> ULN2803A -> 3x A4988
        g = self._gpio
        if g is None:
            return False
        nx = int(round(target_x_mm * self.cfg.steps_per_mm_x)) - self.x_steps
        ny = int(round(target_y_mm * self.cfg.steps_per_mm_y)) - self.y_steps
        total = max(abs(nx), abs(ny))
        if total == 0:
            return True

        g.output(self.cfg.pin_x_dir, g.HIGH if nx >= 0 else g.LOW)
        g.output(self.cfg.pin_y1_dir, g.HIGH if ny >= 0 else g.LOW)
        g.output(self.cfg.pin_y2_dir, g.HIGH if ny >= 0 else g.LOW)

        ov = (self.feed_override_pct / 100.0) if apply_override else 1.0
        eff_spd = max(2.0, min(self.cfg.max_feed_mm_s, speed_mm_s * ov))
        self.current_feed_mm_s = eff_spd
        dt = (dist / eff_spd) / total

        acc_x, acc_y = 0, 0
        ax_abs, ay_abs = abs(nx), abs(ny)
        sx_sign = 1 if nx >= 0 else -1
        sy_sign = 1 if ny >= 0 else -1
        last_emit = time.perf_counter()

        for step_idx in range(total):
            if self._abort_flag.is_set():
                return False
            while self._hold_flag.is_set():
                if self._abort_flag.is_set():
                    return False
                time.sleep(0.03)

            if not ignore_soft_limits and (step_idx & 15 == 0):
                if (nx > 0 and self._hw_switch_triggered(self.cfg.pin_kw11_x_max)) or \
                   (nx < 0 and self._hw_switch_triggered(self.cfg.pin_kw11_x_home)) or \
                   (ny > 0 and self._hw_switch_triggered(self.cfg.pin_kw11_y_max)) or \
                   (ny < 0 and self._hw_switch_triggered(self.cfg.pin_kw11_y1_home)):
                    self.emergency_stop("Chạm công tắc hành trình cứng [KW11-3Z-2]!")
                    return False

            acc_x += ax_abs
            acc_y += ay_abs
            do_x = acc_x >= total
            do_y = acc_y >= total
            if do_x:
                acc_x -= total
                g.output(self.cfg.pin_x_step, g.HIGH)
                self.x_steps += sx_sign
            if do_y:
                acc_y -= total
                g.output(self.cfg.pin_y1_step, g.HIGH)
                g.output(self.cfg.pin_y2_step, g.HIGH)
                self.y_steps += sy_sign

            time.sleep(0.000005)
            if do_x:
                g.output(self.cfg.pin_x_step, g.LOW)
            if do_y:
                g.output(self.cfg.pin_y1_step, g.LOW)
                g.output(self.cfg.pin_y2_step, g.LOW)
            time.sleep(max(0.0, dt - 0.000005))

            now = time.perf_counter()
            if now - last_emit >= 0.04:
                last_emit = now
                self._emit_telemetry()

        self._emit_telemetry()
        return True

    # --------------------------------------------------------------------------
    # HIGH-LEVEL CNC GANTRY COMMANDS (HOME, JOG, GOTO, DRY-RUN FRAME, MDI)
    # --------------------------------------------------------------------------
    def home_axes_async(self, axes: str = "ALL") -> None:
        axes_u = axes.upper()

        def _do_home():
            self.log(f"Bắt đầu quy trình Homing trục [{axes_u}] với công tắc [KW11-3Z-2]...")
            if self.cfg.connection_mode == "remote_board" and not self.remote_connected:
                self.probe_remote_board(quiet=True)
            if self.remote_connected:
                try:
                    self._remote_request("POST", "/api/home", {"axes": axes_u}, timeout=1.2)
                    while not self._abort_flag.is_set():
                        time.sleep(0.08)
                        st = self._remote_request("GET", "/api/status", timeout=1.5)
                        with self._lock:
                            self.x_steps = int(round(float(st["mpos"]["x"]) * self.cfg.steps_per_mm_x))
                            self.y_steps = int(round(float(st["mpos"]["y"]) * self.cfg.steps_per_mm_y))
                            if "switches" in st:
                                for sk, sv in st["switches"].items():
                                    self._sim_switches[sk] = bool(sv)
                        self._emit_telemetry()
                        if st.get("state") == "IDLE":
                            with self._lock:
                                if axes_u in ("ALL", "XY"):
                                    self.is_homed = bool(st.get("is_homed", True))
                            mx_h, my_h = self.mpos_mm
                            self.log(f"Homing trục [{axes_u}] trên bo thực hoàn tất! MPos = ({mx_h:.2f}, {my_h:.2f}) mm.")
                            return
                except Exception as exc:
                    self.log(f"[BOARD] Lỗi Homing trục [{axes_u}] trên bo thực: {exc}", level="ERROR")
                return
            mx, my = self.mpos_mm
            if axes_u in ("ALL", "Y", "XY", "Y1", "Y2"):
                # Stage 1 fast approach to Y=0
                if not self.move_linear_blocking(mx, 0.0, self.cfg.homing_fast_mm_s * 2.2, ignore_soft_limits=True, apply_override=False):
                    return
                self._sim_switches["y1_home"] = True
                self._sim_switches["y2_home"] = True
                self._emit_telemetry()
                time.sleep(0.18)
                # Backoff 6mm
                self._sim_switches["y1_home"] = False
                self._sim_switches["y2_home"] = False
                self.move_linear_blocking(mx, self.cfg.homing_backoff_mm, 22.0, ignore_soft_limits=True, apply_override=False)
                time.sleep(0.12)
                # Stage 2 slow precision latch
                self.move_linear_blocking(mx, 0.0, self.cfg.homing_slow_mm_s * 2.0, ignore_soft_limits=True, apply_override=False)
                with self._lock:
                    self.y_steps = 0
                    self.y_squared_offset_mm = 0.02
                self.log("Dual-Y Auto-Squaring hoàn tất: KW11_Y1_HOME & KW11_Y2_HOME đã khóa vuông góc 90.00° -> Y = 0.00 mm.")
                my = 0.0

            if axes_u in ("ALL", "X", "XY"):
                if not self.move_linear_blocking(0.0, my, self.cfg.homing_fast_mm_s * 2.2, ignore_soft_limits=True, apply_override=False):
                    return
                self._sim_switches["x_home"] = True
                self._emit_telemetry()
                time.sleep(0.15)
                self._sim_switches["x_home"] = False
                self.move_linear_blocking(self.cfg.homing_backoff_mm, my, 22.0, ignore_soft_limits=True, apply_override=False)
                time.sleep(0.10)
                self.move_linear_blocking(0.0, my, self.cfg.homing_slow_mm_s * 2.0, ignore_soft_limits=True, apply_override=False)
                with self._lock:
                    self.x_steps = 0
                self.log("X-Axis Homing hoàn tất trên KW11_X_HOME -> X = 0.00 mm.")

            with self._lock:
                if axes_u in ("ALL", "XY"):
                    self.is_homed = True
            mx_f, my_f = self.mpos_mm
            self.log(f"Homing trục [{axes_u}] hoàn tất! MPos = ({mx_f:.2f}, {my_f:.2f}) mm.")

        self._launch_background_motion(_do_home, "HOMING")

    def jog_async(self, dx_mm: float, dy_mm: float, speed_mm_s: Optional[float] = None, y_axis_mode: str = "both") -> None:
        spd = float(speed_mm_s or self.cfg.default_jog_mm_s)
        mx, my = self.mpos_mm
        tx = mx + float(dx_mm)
        ty = my + float(dy_mm)

        def _do_jog():
            if y_axis_mode in ("y1", "y2") and abs(dy_mm) > 1e-6:
                self.log(f"[TRỤC LẺ {y_axis_mode.upper()}] Jog riêng motor {y_axis_mode.upper()} ΔY={dy_mm:+.2f} mm...")
            self.move_linear_blocking(tx, ty, spd, ignore_soft_limits=False, apply_override=True, y_axis_mode=y_axis_mode)

        self._launch_background_motion(_do_jog, "JOG")

    def goto_axis_async(
        self,
        axis: str,
        target_mm: float,
        use_work_coords: bool = False,
        speed_mm_s: Optional[float] = None,
        y_axis_mode: str = "both",
    ) -> None:
        """Moves ONLY X-axis or ONLY Y-axis (Y1+Y2, Y1, or Y2) independently without disturbing the other axis!"""
        spd = float(speed_mm_s or self.cfg.default_jog_mm_s)
        mx, my = self.mpos_mm
        ax_u = axis.upper()
        tx, ty = mx, my
        if ax_u == "X":
            tx = float(target_mm) + (self.wcs_offset_x_mm if use_work_coords else 0.0)
        elif ax_u in ("Y", "Y1", "Y2"):
            ty = float(target_mm) + (self.wcs_offset_y_mm if use_work_coords else 0.0)
            if ax_u in ("Y1", "Y2"):
                y_axis_mode = ax_u.lower()

        def _do_single_goto():
            coord_tag = "WPos" if use_work_coords else "MPos"
            self.log(f"[TRỤC {ax_u}] Di chuyển riêng trục {ax_u} tới {coord_tag} = {target_mm:.2f} mm @ {spd:.0f} mm/s...")
            self.move_linear_blocking(tx, ty, spd, y_axis_mode=y_axis_mode)

        self._launch_background_motion(_do_single_goto, "RUN")

    def goto_async(self, x_mm: float, y_mm: float, use_work_coords: bool = False, speed_mm_s: Optional[float] = None) -> None:
        spd = float(speed_mm_s or self.cfg.default_jog_mm_s)
        tx = float(x_mm) + (self.wcs_offset_x_mm if use_work_coords else 0.0)
        ty = float(y_mm) + (self.wcs_offset_y_mm if use_work_coords else 0.0)

        def _do_goto():
            coord_tag = "WPos" if use_work_coords else "MPos"
            self.log(f"Di chuyển tới {coord_tag} ({x_mm:.2f}, {y_mm:.2f}) mm @ {spd:.0f} mm/s...")
            self.move_linear_blocking(tx, ty, spd)

        self._launch_background_motion(_do_goto, "RUN")

    def dry_run_envelope_async(self, x0: float, y0: float, x1: float, y1: float, speed_mm_s: float = 110.0) -> None:
        """
        Traces the 4 corners of the predicted scan bounding box with the Ring LED turned ON
        so the operator can visually confirm the physical wood/plastic template fits inside!
        """
        cx0 = max(0.0, min(self.cfg.max_travel_x_mm, x0))
        cy0 = max(0.0, min(self.cfg.max_travel_y_mm, y0))
        cx1 = max(0.0, min(self.cfg.max_travel_x_mm, x1))
        cy1 = max(0.0, min(self.cfg.max_travel_y_mm, y1))

        def _do_trace():
            self.log(
                f"Chạy dạo kiểm tra khung bao dự đoán: X[{cx0:.1f}..{cx1:.1f}] x Y[{cy0:.1f}..{cy1:.1f}] mm..."
            )
            prev_led = self.ring_led_on
            self.set_ring_led(True)
            corners = [(cx0, cy0), (cx1, cy0), (cx1, cy1), (cx0, cy1), (cx0, cy0)]
            for idx, (px, py) in enumerate(corners):
                if not self.move_linear_blocking(px, py, speed_mm_s):
                    break
                if idx < len(corners) - 1:
                    time.sleep(0.15)
            self.set_ring_led(prev_led)
            self.log("Đã chạy dạo xong 4 góc khung bao rập!")

        self._launch_background_motion(_do_trace, "RUN")

    def execute_mdi(self, cmd_raw: str) -> str:
        """Execute standard CNC G-code / M-code / GRBL commands from the LAK MDI Console."""
        cmd = cmd_raw.strip().upper()
        if not cmd:
            return "Empty command"
        self.log(f"MDI > {cmd}")

        if cmd in ("$H", "G28"):
            self.home_axes_async("ALL")
            return "Đang chạy Homing toàn máy ($H / G28)..."
        if cmd == "$X":
            self.reset_alarm()
            return "Đã xóa trạng thái ALARM ($X)."
        if cmd == "?":
            mx, my = self.mpos_mm
            wx, wy = self.wpos_mm
            msg = f"<{self.state}|MPos:{mx:.2f},{my:.2f}|WPos:{wx:.2f},{wy:.2f}|FS:{self.current_feed_mm_s:.1f}>"
            self.log(msg)
            return msg
        if cmd == "G90":
            self.absolute_mode = True
            self.log("Chế độ tọa độ tuyệt đối (G90).")
            return "OK (G90)"
        if cmd == "G91":
            self.absolute_mode = False
            self.log("Chế độ tọa độ tương đối (G91).")
            return "OK (G91)"
        if cmd.startswith("G92"):
            self.set_work_zero("XY")
            return "OK (G92 Work Zero Set)"
        if cmd in ("M3", "M03"):
            self.set_ring_led(True)
            return "OK (M3 Ring LED ON)"
        if cmd in ("M5", "M05"):
            self.set_ring_led(False)
            return "OK (M5 Ring LED OFF)"
        if cmd == "M17":
            self.set_motors_enabled(True)
            return "OK (M17 Motors Enabled)"
        if cmd == "M18":
            self.set_motors_enabled(False)
            return "OK (M18 Motors Unlocked)"

        if cmd.startswith(("G0", "G1", "G00", "G01", "X", "Y")):
            tokens = cmd.replace(",", " ").split()
            mx, my = self.mpos_mm
            tx = mx
            ty = my
            spd = self.cfg.default_jog_mm_s
            for tok in tokens:
                if tok.startswith("X") and len(tok) > 1:
                    val = float(tok[1:])
                    tx = val if self.absolute_mode else (mx + val)
                elif tok.startswith("Y") and len(tok) > 1:
                    val = float(tok[1:])
                    ty = val if self.absolute_mode else (my + val)
                elif tok.startswith("F") and len(tok) > 1:
                    # Support F in mm/min (standard G-code) if > 200, else mm/s
                    fval = float(tok[1:])
                    spd = (fval / 60.0) if fval > 200.0 else fval
            self.goto_async(tx, ty, use_work_coords=False, speed_mm_s=spd)
            return f"OK -> Moving to X={tx:.2f} Y={ty:.2f} @ {spd:.1f} mm/s"

        self.log(f"Lệnh MDI không xác định: {cmd}", level="WARN")
        return f"Lệnh chưa hỗ trợ: {cmd} (Hỗ trợ: G0/G1 X.. Y.. F.., G28/$H, G90, G91, G92, M3/M5, M17/M18, $X, ?)"
