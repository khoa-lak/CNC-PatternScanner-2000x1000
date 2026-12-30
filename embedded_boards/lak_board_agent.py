#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LAK Embedded Board Agent (Runs on BOTH Rockchip Luckfox RV1106 AND Raspberry Pi 3 / 4)
Zero external pip dependencies (100% Python 3 stdlib)!
Exposes HTTP+JSON on port 8090 (`http://0.0.0.0:8090`) so `LAK Studio` on PC can:
  - Drive real-time Dual-Y Step42 pulses (`ULN2803A -> 3x A4988`) directly on board CPU without LAN jitter
  - Run 2-stage Dual-Y Auto-Squaring Homing on `5x [KW11-3Z-2]` NC roller limit switches
  - Toggle `5V Relay` Coaxial Ring LED (`Ø66 mm`) & Step42 `ENA` holding torque
  - Serve `/snapshot.jpg` camera frames (via `rpicam-still` / `libcamera-still` / `ffmpeg` / `v4l2`)
    (Note: On Luckfox RV1106 Buildroot, `rkipc` ALSO streams 25-30 FPS hardware H.264 RTSP at `rtsp://172.32.0.93/live/0`!)

Usage on Luckfox RV1106 (Ubuntu / Buildroot+Python3):
  python3 lak_board_agent.py --board luckfox_rv1106 --port 8090

Usage on Raspberry Pi 3 / 4:
  python3 lak_board_agent.py --board raspberry_pi_3 --port 8090
"""

import os
import sys
import json
import time
import math
import shutil
import argparse
import threading
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    import RPi.GPIO as RPI_GPIO
    HAS_RPI_GPIO = True
except ImportError:
    HAS_RPI_GPIO = False


BOARD_PINOUTS = {
    "luckfox_rv1106": {
        "driver": "sysfs",
        "pin_ena": 55,           # GPIO1_C7
        "pin_y1_step": 54,       # GPIO1_C6
        "pin_y1_dir": 53,        # GPIO1_C5
        "pin_y2_step": 52,       # GPIO1_C4
        "pin_y2_dir": 57,        # GPIO1_D1
        "pin_x_step": 56,        # GPIO1_D0
        "pin_x_dir": 58,         # GPIO1_D2
        "pin_led_relay": 59,     # GPIO1_D3
        "pin_kw11_y1_home": 64,  # GPIO2_A0
        "pin_kw11_y2_home": 65,  # GPIO2_A1
        "pin_kw11_y_max": 66,    # GPIO2_A2
        "pin_kw11_x_home": 67,   # GPIO2_A3
        "pin_kw11_x_max": 68,    # GPIO2_A4
    },
    "raspberry_pi_3": {
        "driver": "rpi",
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
}


class SysfsGpio:
    """Fast cached file-descriptor Linux `/sys/class/gpio` driver for Rockchip RV1106."""

    def __init__(self):
        self._val_fds = {}

    def setup_out(self, pin: int, initial: int = 0) -> None:
        pdir = f"/sys/class/gpio/gpio{pin}"
        if not os.path.exists(pdir):
            try:
                with open("/sys/class/gpio/export", "w") as f:
                    f.write(str(pin))
            except OSError:
                pass
        try:
            with open(f"{pdir}/direction", "w") as f:
                f.write("out")
            fd = os.open(f"{pdir}/value", os.O_RDWR)
            self._val_fds[pin] = fd
            self.write(pin, initial)
        except OSError as exc:
            print(f"[WARN] Cannot export output GPIO {pin}: {exc}")

    def setup_in(self, pin: int) -> None:
        pdir = f"/sys/class/gpio/gpio{pin}"
        if not os.path.exists(pdir):
            try:
                with open("/sys/class/gpio/export", "w") as f:
                    f.write(str(pin))
            except OSError:
                pass
        try:
            with open(f"{pdir}/direction", "w") as f:
                f.write("in")
            fd = os.open(f"{pdir}/value", os.O_RDONLY)
            self._val_fds[pin] = fd
        except OSError as exc:
            print(f"[WARN] Cannot export input GPIO {pin}: {exc}")

    def write(self, pin: int, val: int) -> None:
        fd = self._val_fds.get(pin)
        if fd is not None:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                os.write(fd, b"1" if val else b"0")
            except OSError:
                pass

    def read(self, pin: int) -> int:
        fd = self._val_fds.get(pin)
        if fd is not None:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                return 1 if os.read(fd, 2).strip() == b"1" else 0
            except OSError:
                return 0
        return 0


class BoardController:
    def __init__(self, board_id: str):
        self.board_id = board_id if board_id in BOARD_PINOUTS else "luckfox_rv1106"
        self.pins = dict(BOARD_PINOUTS[self.board_id])
        self.steps_per_mm_x = 80.0
        self.steps_per_mm_y = 80.0
        self.max_x_mm = 850.0
        self.max_y_mm = 1850.0
        self.hard_limits_enabled = True
        self.invert_dir_x = False
        self.invert_dir_y1 = False
        self.invert_dir_y2 = False

        self._lock = threading.RLock()
        self._abort = threading.Event()
        self.state = "IDLE"
        self.alarm_reason = ""
        self.is_homed = False
        self.x_steps = 0
        self.y_steps = 0
        self.motors_enabled = True
        self.ring_led_on = False

        self.use_rpi = (self.pins["driver"] == "rpi") and HAS_RPI_GPIO
        self.sysfs = SysfsGpio() if (not self.use_rpi and os.path.isdir("/sys/class/gpio")) else None
        self.hw_ready = bool(self.use_rpi or self.sysfs is not None)
        self._init_gpio()

    def _init_gpio(self) -> None:
        outs = [
            "pin_ena", "pin_y1_step", "pin_y1_dir", "pin_y2_step",
            "pin_y2_dir", "pin_x_step", "pin_x_dir", "pin_led_relay",
        ]
        ins = [
            "pin_kw11_y1_home", "pin_kw11_y2_home", "pin_kw11_y_max",
            "pin_kw11_x_home", "pin_kw11_x_max",
        ]
        if self.use_rpi:
            RPI_GPIO.setmode(RPI_GPIO.BCM)
            RPI_GPIO.setwarnings(False)
            for k in outs:
                RPI_GPIO.setup(self.pins[k], RPI_GPIO.OUT, initial=RPI_GPIO.LOW)
            for k in ins:
                RPI_GPIO.setup(self.pins[k], RPI_GPIO.IN, pull_up_down=RPI_GPIO.PUD_UP)
        elif self.sysfs is not None:
            for k in outs:
                self.sysfs.setup_out(self.pins[k], 0)
            for k in ins:
                self.sysfs.setup_in(self.pins[k])
        self.set_motors(True)
        self.set_led(False)

    def _write_pin(self, pin: int, val: int) -> None:
        if self.use_rpi:
            RPI_GPIO.output(pin, RPI_GPIO.HIGH if val else RPI_GPIO.LOW)
        elif self.sysfs is not None:
            self.sysfs.write(pin, val)

    def _read_pin(self, pin: int) -> int:
        if self.use_rpi:
            return 1 if RPI_GPIO.input(pin) else 0
        if self.sysfs is not None:
            return self.sysfs.read(pin)
        return 0

    def set_motors(self, enabled: bool) -> None:
        self.motors_enabled = bool(enabled)
        # ULN2803A inverts Enable: HIGH on board -> LOW on A4988 EN = Motors Locked
        self._write_pin(self.pins["pin_ena"], 1 if enabled else 0)

    def set_led(self, enabled: bool) -> None:
        self.ring_led_on = bool(enabled)
        self._write_pin(self.pins["pin_led_relay"], 1 if enabled else 0)

    def read_switches(self) -> dict:
        return {
            "y1_home": bool(self._read_pin(self.pins["pin_kw11_y1_home"]) == 1),
            "y2_home": bool(self._read_pin(self.pins["pin_kw11_y2_home"]) == 1),
            "y_max": bool(self._read_pin(self.pins["pin_kw11_y_max"]) == 1),
            "x_home": bool(self._read_pin(self.pins["pin_kw11_x_home"]) == 1),
            "x_max": bool(self._read_pin(self.pins["pin_kw11_x_max"]) == 1),
        }

    def stop(self) -> None:
        self._abort.set()
        with self._lock:
            if self.state != "ALARM":
                self.state = "IDLE"

    def move_blocking(
        self,
        target_x_mm: float,
        target_y_mm: float,
        speed_mm_s: float,
        ignore_limits: bool = False,
        y_axis_mode: str = "both",
    ) -> bool:
        nx = int(round(target_x_mm * self.steps_per_mm_x)) - self.x_steps
        ny = int(round(target_y_mm * self.steps_per_mm_y)) - self.y_steps
        ymode = (y_axis_mode or "both").lower()
        drive_y1 = ymode in ("both", "y1")
        drive_y2 = ymode in ("both", "y2")
        total = max(abs(nx), abs(ny))
        if total == 0:
            return True

        dist = math.hypot(nx / self.steps_per_mm_x, ny / self.steps_per_mm_y)
        spd = max(2.0, min(150.0, float(speed_mm_s)))
        dt = (dist / spd) / total

        dir_x_val = (1 if nx >= 0 else 0) ^ (1 if self.invert_dir_x else 0)
        dir_y1_val = (1 if ny >= 0 else 0) ^ (1 if self.invert_dir_y1 else 0)
        dir_y2_val = (1 if ny >= 0 else 0) ^ (1 if self.invert_dir_y2 else 0)
        self._write_pin(self.pins["pin_x_dir"], dir_x_val)
        self._write_pin(self.pins["pin_y1_dir"], dir_y1_val)
        self._write_pin(self.pins["pin_y2_dir"], dir_y2_val)

        acc_x, acc_y = 0, 0
        ax, ay = abs(nx), abs(ny)
        sx = 1 if nx >= 0 else -1
        sy = 1 if ny >= 0 else -1
        t_start = time.perf_counter()
        chk_lim = (not ignore_limits) and self.hard_limits_enabled and self.hw_ready

        for i in range(total):
            if self._abort.is_set():
                return False
            if chk_lim and (i & 31 == 0):
                sw = self.read_switches()
                if (nx > 0 and sw["x_max"]) or (nx < 0 and sw["x_home"]) or \
                   (ny > 0 and sw["y_max"]) or (ny < 0 and ((drive_y1 and sw["y1_home"]) or (drive_y2 and sw["y2_home"]))):
                    self.state = "ALARM"
                    self.alarm_reason = "KW11-3Z-2 Limit Switch Triggered!"
                    return False

            acc_x += ax
            acc_y += ay
            do_x = acc_x >= total
            do_y = acc_y >= total
            if do_x:
                acc_x -= total
                self._write_pin(self.pins["pin_x_step"], 1)
                self.x_steps += sx
            if do_y:
                acc_y -= total
                if drive_y1:
                    self._write_pin(self.pins["pin_y1_step"], 1)
                if drive_y2:
                    self._write_pin(self.pins["pin_y2_step"], 1)
                self.y_steps += sy

            # Linux sysfs write syscall already provides ~10 us HIGH pulse (> 1.0 us A4988 spec) without timer slack!
            if do_x:
                self._write_pin(self.pins["pin_x_step"], 0)
            if do_y:
                if drive_y1:
                    self._write_pin(self.pins["pin_y1_step"], 0)
                if drive_y2:
                    self._write_pin(self.pins["pin_y2_step"], 0)

            target_t = t_start + (i + 1) * dt
            rem = target_t - time.perf_counter()
            if rem > 0.0012:
                time.sleep(rem - 0.0005)
            elif rem > 0.0:
                while time.perf_counter() < target_t:
                    pass
        return True

    def start_move_async(self, target_x_mm: float, target_y_mm: float, speed_mm_s: float, y_axis_mode: str = "both") -> None:
        self._abort.clear()
        self.set_motors(True)
        self.state = "RUN"

        def _run():
            try:
                self.move_blocking(target_x_mm, target_y_mm, speed_mm_s, False, y_axis_mode=y_axis_mode)
            finally:
                if self.state != "ALARM":
                    self.state = "IDLE"

        threading.Thread(target=_run, daemon=True).start()

    def start_home_async(self, axes: str = "ALL") -> None:
        self._abort.clear()
        self.set_motors(True)
        self.state = "HOMING"
        ax_u = (axes or "ALL").upper()

        def _home():
            try:
                do_y1 = ax_u in ("ALL", "XY", "Y", "Y1")
                do_y2 = ax_u in ("ALL", "XY", "Y", "Y2")
                do_x = ax_u in ("ALL", "XY", "X")
                if not self.hw_ready:
                    time.sleep(0.3)
                    if do_x:
                        self.x_steps = 0
                    if do_y1 or do_y2:
                        self.y_steps = 0
                    if do_x and (do_y1 or do_y2):
                        self.is_homed = True
                    return

                # Per-axis or Dual-Y independent auto-squaring onto KW11_Y1_HOME & KW11_Y2_HOME
                if do_y1 or do_y2:
                    ym_bo = "both" if (do_y1 and do_y2) else ("y1" if do_y1 else "y2")
                    for spd, backoff in [(40.0, 6.0), (6.0, 0.0)]:
                        self._write_pin(self.pins["pin_y1_dir"], 1 if self.invert_dir_y1 else 0)
                        self._write_pin(self.pins["pin_y2_dir"], 1 if self.invert_dir_y2 else 0)
                        dt = 1.0 / (spd * self.steps_per_mm_y)
                        y1_ok = not do_y1
                        y2_ok = not do_y2
                        t_h0 = time.perf_counter()
                        max_y_steps = int(self.max_y_mm * self.steps_per_mm_y * 1.1)
                        for si in range(max_y_steps):
                            if self._abort.is_set():
                                return
                            if not y1_ok and self._read_pin(self.pins["pin_kw11_y1_home"]) == 1:
                                y1_ok = True
                            if not y2_ok and self._read_pin(self.pins["pin_kw11_y2_home"]) == 1:
                                y2_ok = True
                            if y1_ok and y2_ok:
                                break
                            if not y1_ok:
                                self._write_pin(self.pins["pin_y1_step"], 1)
                            if not y2_ok:
                                self._write_pin(self.pins["pin_y2_step"], 1)
                            if not y1_ok:
                                self._write_pin(self.pins["pin_y1_step"], 0)
                            if not y2_ok:
                                self._write_pin(self.pins["pin_y2_step"], 0)
                            target_t = t_h0 + (si + 1) * dt
                            rem = target_t - time.perf_counter()
                            if rem > 0.0012:
                                time.sleep(rem - 0.0005)
                            elif rem > 0.0:
                                while time.perf_counter() < target_t:
                                    pass
                        self.y_steps = 0
                        if backoff > 0:
                            self.move_blocking(self.x_steps / self.steps_per_mm_x, backoff, 20.0, True, y_axis_mode=ym_bo)

                # X-axis homing onto KW11_X_HOME
                if do_x:
                    for spd, backoff in [(40.0, 6.0), (6.0, 0.0)]:
                        self._write_pin(self.pins["pin_x_dir"], 1 if self.invert_dir_x else 0)
                        dt = 1.0 / (spd * self.steps_per_mm_x)
                        t_hx = time.perf_counter()
                        max_x_steps = int(self.max_x_mm * self.steps_per_mm_x * 1.1)
                        for si in range(max_x_steps):
                            if self._abort.is_set():
                                return
                            if self._read_pin(self.pins["pin_kw11_x_home"]) == 1:
                                break
                            self._write_pin(self.pins["pin_x_step"], 1)
                            self._write_pin(self.pins["pin_x_step"], 0)
                            target_t = t_hx + (si + 1) * dt
                            rem = target_t - time.perf_counter()
                            if rem > 0.0012:
                                time.sleep(rem - 0.0005)
                            elif rem > 0.0:
                                while time.perf_counter() < target_t:
                                    pass
                        self.x_steps = 0
                        if backoff > 0:
                            cur_y_mm = self.y_steps / self.steps_per_mm_y
                            self.move_blocking(backoff, cur_y_mm, 20.0, True)

                if do_x and (do_y1 or do_y2):
                    self.is_homed = True
            finally:
                if self.state != "ALARM":
                    self.state = "IDLE"

        threading.Thread(target=_home, daemon=True).start()

    def capture_jpeg_snapshot(self) -> bytes:
        """Captures single JPEG frame on Raspberry Pi 3 (`rpicam-still`/`libcamera-still`/`fswebcam`) or Luckfox (`ffmpeg`)."""
        tmp_jpg = "/tmp/lak_snap.jpg"
        cmds = []
        if shutil.which("rpicam-still"):
            cmds.append(["rpicam-still", "-n", "-t", "1", "--width", "640", "--height", "480", "-q", "80", "-o", tmp_jpg])
        if shutil.which("libcamera-still"):
            cmds.append(["libcamera-still", "-n", "-t", "1", "--width", "640", "--height", "480", "-q", "80", "-o", tmp_jpg])
        if shutil.which("fswebcam"):
            cmds.append(["fswebcam", "-r", "640x480", "--no-banner", tmp_jpg])
        if shutil.which("ffmpeg"):
            cmds.append(["ffmpeg", "-y", "-rtsp_transport", "udp", "-i", "rtsp://127.0.0.1/live/0", "-frames:v", "1", tmp_jpg])
        for c in cmds:
            try:
                res = subprocess.run(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.8)
                if res.returncode == 0 and os.path.exists(tmp_jpg):
                    with open(tmp_jpg, "rb") as f:
                        return f.read()
            except Exception:
                continue
        return b""

    def status_dict(self) -> dict:
        return {
            "ok": True,
            "board_id": self.board_id,
            "hw_ready": self.hw_ready,
            "state": self.state,
            "alarm_reason": self.alarm_reason,
            "is_homed": self.is_homed,
            "mpos": {
                "x": round(self.x_steps / self.steps_per_mm_x, 2),
                "y": round(self.y_steps / self.steps_per_mm_y, 2),
            },
            "motors_enabled": self.motors_enabled,
            "ring_led_on": self.ring_led_on,
            "switches": self.read_switches(),
        }


CTRL: BoardController = None  # type: ignore


class LAKAgentHTTPHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send_json(self, obj: dict, code: int = 200) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path.startswith("/api/status") or self.path == "/":
            self._send_json(CTRL.status_dict())
            return
        if self.path.startswith("/snapshot.jpg"):
            jpg = CTRL.capture_jpeg_snapshot()
            if not jpg:
                self.send_error(503, "Camera snapshot tool unavailable (use RTSP rtsp://<ip>/live/0 on Luckfox)")
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpg)))
            self.end_headers()
            self.wfile.write(jpg)
            return
        self.send_error(404, "Not Found")

    def do_POST(self):
        ln = int(self.headers.get("Content-Length", "0") or 0)
        body = json.loads(self.rfile.read(ln).decode("utf-8") or "{}") if ln > 0 else {}

        if self.path == "/api/move":
            CTRL.start_move_async(
                float(body.get("x", 0.0)),
                float(body.get("y", 0.0)),
                float(body.get("speed", 75.0)),
                str(body.get("y_axis_mode", "both")),
            )
            self._send_json(CTRL.status_dict())
        elif self.path == "/api/home":
            CTRL.start_home_async(str(body.get("axes", "ALL")))
            self._send_json(CTRL.status_dict())
        elif self.path == "/api/stop":
            CTRL.stop()
            self._send_json(CTRL.status_dict())
        elif self.path == "/api/reset_alarm":
            CTRL._abort.clear()
            CTRL.state = "IDLE"
            CTRL.alarm_reason = ""
            self._send_json(CTRL.status_dict())
        elif self.path == "/api/led":
            CTRL.set_led(bool(body.get("enabled", False)))
            self._send_json(CTRL.status_dict())
        elif self.path == "/api/motors":
            CTRL.set_motors(bool(body.get("enabled", True)))
            self._send_json(CTRL.status_dict())
        elif self.path == "/api/config":
            with CTRL._lock:
                if "max_x_mm" in body:
                    CTRL.max_x_mm = max(50.0, float(body["max_x_mm"]))
                if "max_y_mm" in body:
                    CTRL.max_y_mm = max(50.0, float(body["max_y_mm"]))
                if "steps_per_mm_x" in body:
                    old_spx = CTRL.steps_per_mm_x
                    new_spx = max(1.0, float(body["steps_per_mm_x"]))
                    if abs(new_spx - old_spx) > 1e-6:
                        cur_x = CTRL.x_steps / old_spx
                        CTRL.steps_per_mm_x = new_spx
                        CTRL.x_steps = int(round(cur_x * new_spx))
                if "steps_per_mm_y" in body:
                    old_spy = CTRL.steps_per_mm_y
                    new_spy = max(1.0, float(body["steps_per_mm_y"]))
                    if abs(new_spy - old_spy) > 1e-6:
                        cur_y = CTRL.y_steps / old_spy
                        CTRL.steps_per_mm_y = new_spy
                        CTRL.y_steps = int(round(cur_y * new_spy))
                if "hard_limits_enabled" in body:
                    CTRL.hard_limits_enabled = bool(body["hard_limits_enabled"])
                if "invert_dir_x" in body:
                    CTRL.invert_dir_x = bool(body["invert_dir_x"])
                if "invert_dir_y1" in body:
                    CTRL.invert_dir_y1 = bool(body["invert_dir_y1"])
                if "invert_dir_y2" in body:
                    CTRL.invert_dir_y2 = bool(body["invert_dir_y2"])
            self._send_json(CTRL.status_dict())
        else:
            self.send_error(404, "Unknown endpoint")


def main():
    global CTRL
    ap = argparse.ArgumentParser(description="LAK Embedded CNC & Camera Agent (Luckfox RV1106 & Raspberry Pi 3)")
    ap.add_argument("--board", choices=["luckfox_rv1106", "raspberry_pi_3"], default="luckfox_rv1106")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8090)
    args = ap.parse_args()

    CTRL = BoardController(args.board)
    srv = ThreadingHTTPServer((args.host, args.port), LAKAgentHTTPHandler)
    print(f"[LAK-AGENT] Listening on http://{args.host}:{args.port} (board={CTRL.board_id}, hw_ready={CTRL.hw_ready})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
