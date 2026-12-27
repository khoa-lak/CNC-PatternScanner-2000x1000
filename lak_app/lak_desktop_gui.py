# -*- coding: utf-8 -*-
"""
LAK Pattern Scanner Studio — Native Desktop GUI Application (Windows & Raspberry Pi OS)
Standalone high-DPI desktop window built with Tkinter/TTK + Custom Realtime Vector Canvas
(Zero browser, zero web server required!).
"""

import os
import sys
import math
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from dataclasses import asdict
from typing import Optional, List, Tuple, Dict, Any

from .lak_config import LAKMachineConfig, LAK_EXPORT_DIR
from .lak_gantry import LAKGantryController
from .lak_scanner import LAKRealtimeScannerEngine
from .lak_cad_exporter import LAKCadExporter


# Enable Windows High-DPI Crisp Rendering (prevents blurry text/canvas on 125%/150% displays)
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


# Industrial Dark Color Palette
C_BG_ROOT   = "#080d16"
C_BG_PANEL  = "#0f1726"
C_BG_CARD   = "#131e31"
C_BG_INPUT  = "#0a1220"
C_BORDER    = "#243857"
C_TXT_MAIN  = "#e6eefc"
C_TXT_MUTED = "#8ca2c4"
C_CYAN      = "#22d3ee"
C_CYAN_BTN  = "#0e7490"
C_EMERALD   = "#10b981"
C_EMER_BTN  = "#047857"
C_AMBER     = "#f59e0b"
C_CRIMSON   = "#ef4444"
C_BLUE_BTN  = "#1d4ed8"
C_PURPLE    = "#6d28d9"


class LAKDesktopStudioApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("LAK Pattern Scanner Studio v1.0 — Desktop CNC & Optical Digitizer (2000×1000 mm)")
        self.root.configure(bg=C_BG_ROOT)

        # Fit comfortably on screen
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w_win = min(max(1280, int(sw * 0.90)), 1760)
        h_win = min(max(780, int(sh * 0.88)), 1020)
        x_pos = max(10, (sw - w_win) // 2)
        y_pos = max(10, (sh - h_win) // 2 - 15)
        self.root.geometry(f"{w_win}x{h_win}+{x_pos}+{y_pos}")
        self.root.minsize(1180, 720)

        # Core LAK Engines (Direct in-process native coupling, 0 network overhead!)
        self.cfg = LAKMachineConfig.load()
        self.gantry = LAKGantryController(self.cfg)
        self.scanner = LAKRealtimeScannerEngine(self.cfg, self.gantry)
        self.exporter = LAKCadExporter(self.cfg)

        # UI State
        self.jog_step_mm = tk.DoubleVar(value=10.0)
        self.jog_speed_var = tk.DoubleVar(value=self.cfg.default_jog_mm_s)
        self.override_var = tk.DoubleVar(value=100.0)
        self.key_jog_var = tk.BooleanVar(value=True)

        # Canvas layer visibility
        self.show_expected_var = tk.BooleanVar(value=True)
        self.show_envelope_var = tk.BooleanVar(value=True)
        self.show_raw_var = tk.BooleanVar(value=True)
        self.show_cad_var = tk.BooleanVar(value=True)
        self.show_virtual_var = tk.BooleanVar(value=True)

        # Envelope setup variables
        self.var_code = tk.StringVar(value=self.scanner.setup.pattern_code)
        self.var_material = tk.StringVar(value="Dập Gỗ 2D (wood)")
        self.var_thickness = tk.StringVar(value=str(self.scanner.setup.thickness_mm))
        self.var_orig_x = tk.StringVar(value=str(self.scanner.setup.origin_x_mm))
        self.var_orig_y = tk.StringVar(value=str(self.scanner.setup.origin_y_mm))
        self.var_exp_w = tk.StringVar(value=str(self.scanner.setup.expected_width_x_mm))
        self.var_exp_h = tk.StringVar(value=str(self.scanner.setup.expected_length_y_mm))
        self.var_margin = tk.StringVar(value=str(self.scanner.setup.margin_mm))
        self.var_scan_mode = tk.StringVar(value="Bám Biên 360° (contour_follow)")
        self.var_sim_preset = tk.StringVar(value="Rập Thân Gỗ Cong + 2 Lỗ (bodice_wood)")
        self.var_inner_holes = tk.BooleanVar(value=True)

        # Post-scan smoothing & export options
        self.var_epsilon = tk.DoubleVar(value=self.scanner.epsilon_mm)
        self.var_norm_origin = tk.BooleanVar(value=True)
        self.var_inc_bbox = tk.BooleanVar(value=True)
        self._hole_vars: Dict[int, tk.BooleanVar] = {}
        self._last_hole_ids: Tuple[int, ...] = ()
        self._last_log_sig: str = ""

        # Bed Canvas Transform & Caliper Tool
        self.v_scale = 0.34
        self.v_off_x = 55.0
        self.v_off_y = 35.0
        self._drag_origin: Optional[Tuple[int, int]] = None
        self.measure_active = False
        self.measure_pts: List[Tuple[float, float]] = []
        self.mouse_world_mm: Optional[Tuple[float, float]] = None

        self._configure_ttk_styles()
        self._build_layout()
        self._bind_events()

        self.root.after(150, self.zoom_fit_bed)
        self._push_setup_to_engine()
        self._ui_refresh_loop()

    # ==========================================================================
    # 1. TTK STYLING & WIDGET HELPERS
    # ==========================================================================
    def _configure_ttk_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TCombobox", fieldbackground=C_BG_INPUT, background="#1c2d48", foreground=C_TXT_MAIN)
        style.map("TCombobox", fieldbackground=[("readonly", C_BG_INPUT)], foreground=[("readonly", C_TXT_MAIN)])
        style.configure("Lak.Horizontal.TProgressbar", troughcolor="#091220", background=C_EMERALD, bordercolor=C_BORDER)

    def _make_card(self, parent: tk.Widget, title: str, right_badge_text: str = "") -> Tuple[tk.Frame, Optional[tk.Label]]:
        card = tk.Frame(parent, bg=C_BG_CARD, highlightbackground=C_BORDER, highlightthickness=1, padx=9, pady=7)
        hdr = tk.Frame(card, bg=C_BG_CARD)
        hdr.pack(fill="x", pady=(0, 5))
        tk.Label(hdr, text=title, bg=C_BG_CARD, fg="#cfe0fc", font=("Segoe UI", 9, "bold")).pack(side="left")
        badge = None
        if right_badge_text:
            badge = tk.Label(
                hdr, text=right_badge_text, bg="#1b2c47", fg="#93c5fd",
                font=("Segoe UI", 8, "bold"), padx=7, pady=1
            )
            badge.pack(side="right")
        sep = tk.Frame(card, bg="#223554", height=1)
        sep.pack(fill="x", pady=(0, 6))
        return card, badge

    def _make_btn(
        self, parent: tk.Widget, text: str, cmd, bg: str = "#1a2a44", fg: str = C_TXT_MAIN,
        font_sz: int = 9, bold: bool = True, padx: int = 8, pady: int = 4
    ) -> tk.Button:
        w_font = ("Segoe UI", font_sz, "bold" if bold else "normal")
        btn = tk.Button(
            parent, text=text, command=cmd, bg=bg, fg=fg,
            activebackground=C_CYAN_BTN, activeforeground="#ffffff",
            disabledforeground="#526582",
            relief="flat", bd=0, font=w_font, padx=padx, pady=pady, cursor="hand2",
            highlightbackground="#314b73", highlightthickness=1
        )
        return btn

    def _make_entry(self, parent: tk.Widget, var: tk.StringVar, width: int = 8) -> tk.Entry:
        ent = tk.Entry(
            parent, textvariable=var, width=width, bg=C_BG_INPUT, fg=C_TXT_MAIN,
            insertbackground=C_CYAN, relief="flat", font=("Consolas", 10),
            highlightbackground=C_BORDER, highlightcolor=C_CYAN, highlightthickness=1
        )
        return ent

    # ==========================================================================
    # 2. MAIN 3-COLUMN NATIVE DESKTOP LAYOUT
    # ==========================================================================
    def _build_layout(self) -> None:
        # ---------------- TOP INDUSTRIAL HEADER ----------------
        top = tk.Frame(self.root, bg="#101b2d", height=54, highlightbackground=C_BORDER, highlightthickness=1)
        top.pack(fill="x", side="top")

        brand = tk.Frame(top, bg="#101b2d")
        brand.pack(side="left", padx=12, pady=6)
        tk.Label(
            brand, text="LAK", bg="#0891b2", fg="#ffffff",
            font=("Segoe UI", 13, "bold"), padx=10, pady=3
        ).pack(side="left", padx=(0, 9))

        b_txt = tk.Frame(brand, bg="#101b2d")
        b_txt.pack(side="left")
        tk.Label(
            b_txt, text="LAK PATTERN SCANNER STUDIO — DESKTOP APP v1.0",
            bg="#101b2d", fg="#f8fbff", font=("Segoe UI", 11, "bold")
        ).pack(anchor="w")
        tk.Label(
            b_txt, text="Hệ Khung Full Nhôm 2020 (2000×1000 mm) • Dual-Y Step42 • ULN2803A + 3×A4988 • Cam 5MP → DWG/DXF 1:1",
            bg="#101b2d", fg=C_TXT_MUTED, font=("Segoe UI", 8)
        ).pack(anchor="w")

        # Center status + 5x [KW11-3Z-2] LEDs
        st_frame = tk.Frame(top, bg="#101b2d")
        st_frame.pack(side="left", padx=14)

        self.lbl_machine_state = tk.Label(
            st_frame, text="IDLE", bg="#064e3b", fg="#34d399",
            font=("Consolas", 10, "bold"), padx=10, pady=3
        )
        self.lbl_machine_state.pack(side="left", padx=(0, 8))

        self.lbl_hw_mode = tk.Label(
            st_frame, text="DIGITAL TWIN", bg="#172554", fg="#93c5fd",
            font=("Segoe UI", 8, "bold"), padx=8, pady=3
        )
        self.lbl_hw_mode.pack(side="left", padx=(0, 10))

        sw_box = tk.Frame(st_frame, bg="#0a1220", padx=6, pady=3, highlightbackground=C_BORDER, highlightthickness=1)
        sw_box.pack(side="left")
        tk.Label(sw_box, text="KW11:", bg="#0a1220", fg=C_TXT_MUTED, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 4))
        self.sw_labels: Dict[str, tk.Label] = {}
        for key, title in [("y1_home", "Y1-0"), ("y2_home", "Y2-0"), ("y_max", "Y-MAX"), ("x_home", "X-0"), ("x_max", "X-MAX")]:
            lbl = tk.Label(sw_box, text=title, bg="#162338", fg="#64748b", font=("Consolas", 8, "bold"), padx=4, pady=1)
            lbl.pack(side="left", padx=2)
            self.sw_labels[key] = lbl

        # Top-right Quick Actuators & E-STOP
        act_frame = tk.Frame(top, bg="#101b2d")
        act_frame.pack(side="right", padx=10)

        self.btn_estop = self._make_btn(
            act_frame, "🛑 E-STOP", self.on_estop, bg="#dc2626", fg="#ffffff", font_sz=10, padx=12, pady=5
        )
        self.btn_estop.pack(side="right", padx=(6, 0))

        self.btn_reset_alarm = self._make_btn(
            act_frame, "↺ Reset Alarm", self.on_reset_alarm, bg="#b45309", fg="#ffffff", font_sz=9
        )

        self._make_btn(act_frame, "⚙ Cài Đặt", self.open_settings_dialog, bg="#17253d").pack(side="right", padx=3)
        self.btn_motors = self._make_btn(act_frame, "🔒 Step42: KHÓA", self.on_toggle_motors, bg="#17253d")
        self.btn_motors.pack(side="right", padx=3)
        self.btn_led = self._make_btn(act_frame, "💡 LED Ø66: TẮT", self.on_toggle_led, bg="#17253d")
        self.btn_led.pack(side="right", padx=3)

        # ---------------- 3-COLUMN WORKBENCH ----------------
        wb = tk.Frame(self.root, bg=C_BG_ROOT, padx=7, pady=7)
        wb.pack(fill="both", expand=True)
        wb.grid_columnconfigure(0, weight=0, minsize=345)
        wb.grid_columnconfigure(1, weight=1, minsize=440)
        wb.grid_columnconfigure(2, weight=0, minsize=415)
        wb.grid_rowconfigure(0, weight=1)

        self._build_left_gantry_column(wb)
        self._build_center_canvas_column(wb)
        self._build_right_workflow_column(wb)

    # --------------------------------------------------------------------------
    # LEFT COLUMN: FULL GANTRY CONTROLLER
    # --------------------------------------------------------------------------
    def _build_left_gantry_column(self, parent: tk.Frame) -> None:
        col = tk.Frame(parent, bg=C_BG_ROOT, width=345)
        col.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        col.grid_propagate(False)

        # Card 1: DRO
        c_dro, self.badge_homed = self._make_card(col, "🎛 TỌA ĐỘ CỔNG TRỤC (LAK DRO)", "Chưa Home")
        c_dro.pack(fill="x", pady=(0, 6))

        # X Row
        rx = tk.Frame(c_dro, bg="#09101c", padx=7, pady=4, highlightbackground="#1e314d", highlightthickness=1)
        rx.pack(fill="x", pady=2)
        tk.Label(rx, text="X", bg="#1e3a8a", fg="#60a5fa", font=("Consolas", 13, "bold"), width=2).pack(side="left", padx=(0, 8))
        vx_box = tk.Frame(rx, bg="#09101c")
        vx_box.pack(side="left", fill="x", expand=True)
        self.lbl_wpos_x = tk.Label(vx_box, text="WPos:    0.00 mm", bg="#09101c", fg="#f8fafc", font=("Consolas", 13, "bold"), anchor="w")
        self.lbl_wpos_x.pack(fill="x")
        self.lbl_mpos_x = tk.Label(vx_box, text="MPos:  110.00 mm", bg="#09101c", fg=C_TXT_MUTED, font=("Consolas", 9), anchor="w")
        self.lbl_mpos_x.pack(fill="x")
        self._make_btn(rx, "X=0", lambda: self.gantry.set_work_zero("X"), font_sz=8, padx=6, pady=3).pack(side="right")

        # Y Row
        ry = tk.Frame(c_dro, bg="#09101c", padx=7, pady=4, highlightbackground="#1e314d", highlightthickness=1)
        ry.pack(fill="x", pady=2)
        tk.Label(ry, text="Y", bg="#064e3b", fg="#34d399", font=("Consolas", 13, "bold"), width=2).pack(side="left", padx=(0, 8))
        vy_box = tk.Frame(ry, bg="#09101c")
        vy_box.pack(side="left", fill="x", expand=True)
        self.lbl_wpos_y = tk.Label(vy_box, text="WPos:    0.00 mm", bg="#09101c", fg="#f8fafc", font=("Consolas", 13, "bold"), anchor="w")
        self.lbl_wpos_y.pack(fill="x")
        self.lbl_mpos_y = tk.Label(vy_box, text="MPos:  140.00 mm", bg="#09101c", fg=C_TXT_MUTED, font=("Consolas", 9), anchor="w")
        self.lbl_mpos_y.pack(fill="x")
        self._make_btn(ry, "Y=0", lambda: self.gantry.set_work_zero("Y"), font_sz=8, padx=6, pady=3).pack(side="right")

        self.lbl_feed_info = tk.Label(
            c_dro, text="Tốc độ thực: 0.0 mm/s   |   Feed Override: 100%",
            bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Consolas", 9)
        )
        self.lbl_feed_info.pack(fill="x", pady=(4, 4))

        r_wcs = tk.Frame(c_dro, bg=C_BG_CARD)
        r_wcs.pack(fill="x", pady=2)
        self._make_btn(r_wcs, "📍 Đặt Gốc Rập (XY=0)", lambda: self.gantry.set_work_zero("XY"), bg=C_BLUE_BTN, fg="#fff", font_sz=8).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._make_btn(r_wcs, "🎯 Về Gốc Rập (W0,0)", lambda: self._safe_call(lambda: self.gantry.goto_async(0.0, 0.0, True)), font_sz=8).pack(side="left", fill="x", expand=True, padx=(3, 0))

        r_home = tk.Frame(c_dro, bg=C_BG_CARD)
        r_home.pack(fill="x", pady=(4, 0))
        self._make_btn(r_home, "🏠 Home All (Dual-Y Square)", lambda: self._safe_call(lambda: self.gantry.home_axes_async("ALL")), bg=C_CYAN_BTN, fg="#fff", font_sz=8).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._make_btn(r_home, "Home X", lambda: self._safe_call(lambda: self.gantry.home_axes_async("X")), font_sz=8).pack(side="left", padx=2)
        self._make_btn(r_home, "Home Y", lambda: self._safe_call(lambda: self.gantry.home_axes_async("Y")), font_sz=8).pack(side="left", padx=(2, 0))

        # Card 2: 8-Way Jogging
        c_jog, _ = self._make_card(col, "🕹 ĐIỀU KHIỂN JOG 8 HƯỚNG")
        c_jog.pack(fill="x", pady=(0, 6))

        step_row = tk.Frame(c_jog, bg=C_BG_CARD)
        step_row.pack(fill="x", pady=(0, 5))
        tk.Label(step_row, text="Bước (mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 4))
        self.step_btns: List[Tuple[float, tk.Button]] = []
        for st_val in (0.1, 1.0, 10.0, 50.0, 100.0, 250.0):
            lbl_s = str(int(st_val)) if st_val >= 1.0 else str(st_val)
            b = self._make_btn(
                step_row, lbl_s, lambda v=st_val: self._select_jog_step(v),
                bg=C_CYAN_BTN if st_val == 10.0 else "#0b1322", fg="#fff", font_sz=8, padx=5, pady=2
            )
            b.pack(side="left", fill="x", expand=True, padx=1)
            self.step_btns.append((st_val, b))

        pad = tk.Frame(c_jog, bg=C_BG_CARD)
        pad.pack(fill="x", pady=2)
        for c_i in range(3):
            pad.grid_columnconfigure(c_i, weight=1)
        jog_cells = [
            (0, 0, "↖", -1,  1, "#101b2d"),
            (0, 1, "▲ Y+", 0, 1, "#182842"),
            (0, 2, "↗",  1,  1, "#101b2d"),
            (1, 0, "◀ X-", -1, 0, "#182842"),
            (1, 1, "■ STOP", 0, 0, "#581c28"),
            (1, 2, "▶ X+",  1, 0, "#182842"),
            (2, 0, "↙", -1, -1, "#101b2d"),
            (2, 1, "▼ Y-", 0, -1, "#182842"),
            (2, 2, "↘",  1, -1, "#101b2d"),
        ]
        for r_i, c_i, txt, sx, sy, bg_c in jog_cells:
            cmd = self.gantry.stop_jog_or_motion if (sx == 0 and sy == 0) else (lambda dx=sx, dy=sy: self.on_jog(dx, dy))
            jb = self._make_btn(pad, txt, cmd, bg=bg_c, fg="#fca5a5" if (sx == 0 and sy == 0) else "#e2eeff", font_sz=9, pady=6)
            jb.grid(row=r_i, column=c_i, sticky="nsew", padx=2, pady=2)

        sl1 = tk.Frame(c_jog, bg=C_BG_CARD)
        sl1.pack(fill="x", pady=(4, 0))
        tk.Label(sl1, text="Tốc độ Jog (mm/s):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Scale(
            sl1, from_=5, to=150, orient="horizontal", variable=self.jog_speed_var,
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=150, showvalue=True
        ).pack(side="right")

        sl2 = tk.Frame(c_jog, bg=C_BG_CARD)
        sl2.pack(fill="x")
        tk.Label(sl2, text="Feed Override (%):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Scale(
            sl2, from_=25, to=200, resolution=5, orient="horizontal", variable=self.override_var,
            command=lambda v: self.gantry.set_feed_override(float(v)),
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=150, showvalue=True
        ).pack(side="right")

        r_hr = tk.Frame(c_jog, bg=C_BG_CARD)
        r_hr.pack(fill="x", pady=(4, 0))
        self._make_btn(r_hr, "⏸ Tạm Dừng (Hold)", self.gantry.feed_hold, bg="#92400e", fg="#fff", font_sz=8).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._make_btn(r_hr, "▶ Tiếp Tục (Resume)", self.on_resume, bg=C_EMER_BTN, fg="#fff", font_sz=8).pack(side="left", fill="x", expand=True, padx=(3, 0))

        # Card 3: Go-To, Parking & MDI Console
        c_mdi, _ = self._make_card(col, "⌨ DI CHUYỂN TỌA ĐỘ & MDI G-CODE")
        c_mdi.pack(fill="both", expand=True)

        gt_row = tk.Frame(c_mdi, bg=C_BG_CARD)
        gt_row.pack(fill="x", pady=(0, 4))
        self.var_goto_x = tk.StringVar(value="250")
        self.var_goto_y = tk.StringVar(value="600")
        tk.Label(gt_row, text="X:", bg=C_BG_CARD, fg=C_TXT_MUTED).pack(side="left")
        self._make_entry(gt_row, self.var_goto_x, width=6).pack(side="left", padx=(2, 6))
        tk.Label(gt_row, text="Y:", bg=C_BG_CARD, fg=C_TXT_MUTED).pack(side="left")
        self._make_entry(gt_row, self.var_goto_y, width=6).pack(side="left", padx=(2, 6))
        self._make_btn(gt_row, "Đi Tới MPos", lambda: self.on_goto(False), bg=C_CYAN_BTN, fg="#fff", font_sz=8).pack(side="right")

        pk_row = tk.Frame(c_mdi, bg=C_BG_CARD)
        pk_row.pack(fill="x", pady=(0, 5))
        self._make_btn(pk_row, "Gốc Máy (0,0)", lambda: self._safe_call(lambda: self.gantry.goto_async(0, 0, False)), font_sz=8).pack(side="left", fill="x", expand=True, padx=(0, 2))
        self._make_btn(pk_row, "Giữa Bàn", lambda: self._safe_call(lambda: self.gantry.goto_async(425, 925, False)), font_sz=8).pack(side="left", fill="x", expand=True, padx=2)
        self._make_btn(pk_row, "Park Gỡ Rập", lambda: self._safe_call(lambda: self.gantry.goto_async(30, 1800, False)), font_sz=8).pack(side="left", fill="x", expand=True, padx=(2, 0))

        mdi_row = tk.Frame(c_mdi, bg=C_BG_CARD)
        mdi_row.pack(fill="x", pady=(0, 4))
        self.var_mdi = tk.StringVar()
        ent_mdi = self._make_entry(mdi_row, self.var_mdi, width=24)
        ent_mdi.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ent_mdi.bind("<Return>", lambda _e: self.on_send_mdi())
        self._make_btn(mdi_row, "Gửi MDI", self.on_send_mdi, bg=C_BLUE_BTN, fg="#fff", font_sz=8).pack(side="right")

        self.txt_console = tk.Text(
            c_mdi, bg="#070c14", fg="#9fb4d4", font=("Consolas", 8),
            height=6, relief="flat", wrap="word", state="disabled",
            highlightbackground="#1a2942", highlightthickness=1
        )
        self.txt_console.pack(fill="both", expand=True)

    # --------------------------------------------------------------------------
    # CENTER COLUMN: INTERACTIVE 2000x1000mm REALTIME BED CANVAS
    # --------------------------------------------------------------------------
    def _build_center_canvas_column(self, parent: tk.Frame) -> None:
        col = tk.Frame(parent, bg=C_BG_PANEL, highlightbackground=C_BORDER, highlightthickness=1)
        col.grid(row=0, column=1, sticky="nsew")

        tb = tk.Frame(col, bg="#131f33", padx=8, pady=5)
        tb.pack(fill="x")
        tk.Label(tb, text="🗺 BÀN QUÉT LAK 2000×1000 mm (REALTIME 1:1)", bg="#131f33", fg="#e2eeff", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self._make_btn(tb, "Fit Toàn Bàn", self.zoom_fit_bed, font_sz=8, padx=6, pady=2).pack(side="left", padx=2)
        self._make_btn(tb, "Fit Khổ Rập", self.zoom_fit_envelope, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=6, pady=2).pack(side="left", padx=2)
        self.btn_measure = self._make_btn(tb, "📏 Thước Đo 2 Điểm", self.toggle_measure_tool, font_sz=8, padx=6, pady=2)
        self.btn_measure.pack(side="left", padx=2)

        ly_bar = tk.Frame(col, bg="#0d1626", padx=8, pady=3)
        ly_bar.pack(fill="x")
        for lbl_t, var_b in [
            ("Khổ Rập Nhập", self.show_expected_var),
            ("Khung Bao + Lề", self.show_envelope_var),
            ("Điểm Quét Thô", self.show_raw_var),
            ("Biên CAD Mượt", self.show_cad_var),
            ("Phôi Trên Bàn", self.show_virtual_var),
            ("Jog Phím Mũi Tên", self.key_jog_var),
        ]:
            tk.Checkbutton(
                ly_bar, text=lbl_t, variable=var_b, bg="#0d1626", fg=C_TXT_MUTED,
                selectcolor=C_BG_INPUT, activebackground="#0d1626", activeforeground=C_TXT_MAIN,
                font=("Segoe UI", 8)
            ).pack(side="left", padx=5)

        self.bed_canvas = tk.Canvas(col, bg="#070c14", highlightthickness=0, cursor="fleur")
        self.bed_canvas.pack(fill="both", expand=True)

        self.lbl_canvas_footer = tk.Label(
            col,
            text="Con lăn chuột: Thu/Phóng • Kéo chuột trái: Di chuyển bản đồ • Nhấp đúp: Di chuyển Gantry tới điểm chọn",
            bg="#0b1322", fg="#93abc9", font=("Segoe UI", 8), anchor="w", padx=8, pady=3
        )
        self.lbl_canvas_footer.pack(fill="x", side="bottom")

    # --------------------------------------------------------------------------
    # RIGHT COLUMN: 1. ENVELOPE SETUP -> 2. LIVE 5MP CAM -> 3. CHECK-OK & EXPORT
    # --------------------------------------------------------------------------
    def _build_right_workflow_column(self, parent: tk.Frame) -> None:
        col = tk.Frame(parent, bg=C_BG_ROOT, width=415)
        col.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        col.grid_propagate(False)

        # ---- STEP 1: SETUP KHỔ RẬP & DỰ ĐOÁN KHUNG BAO ----
        c1, self.badge_env_fit = self._make_card(col, "1️⃣ SETUP KHỔ RẬP & DỰ ĐOÁN KHUNG BAO", "✓ Vừa Hành Trình")
        c1.pack(fill="x", pady=(0, 6))

        fg = tk.Frame(c1, bg=C_BG_CARD)
        fg.pack(fill="x")
        fg.grid_columnconfigure(1, weight=1)
        fg.grid_columnconfigure(3, weight=1)

        tk.Label(fg, text="Mã Rập:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=0, column=0, sticky="w", pady=2)
        e_code = self._make_entry(fg, self.var_code, width=15)
        e_code.grid(row=0, column=1, sticky="ew", padx=(3, 6), pady=2)

        tk.Label(fg, text="Dày (mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=0, column=2, sticky="w", pady=2)
        e_th = self._make_entry(fg, self.var_thickness, width=7)
        e_th.grid(row=0, column=3, sticky="ew", padx=(3, 0), pady=2)

        tk.Label(fg, text="Vật liệu:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=1, column=0, sticky="w", pady=2)
        cb_mat = ttk.Combobox(
            fg, textvariable=self.var_material, state="readonly", width=16,
            values=["Dập Gỗ 2D (wood)", "Nhựa Trắng/Mica (plastic_light)", "Nhựa Tối Màu (plastic_dark)", "Tự Động (auto)"]
        )
        cb_mat.grid(row=1, column=1, columnspan=3, sticky="ew", padx=(3, 0), pady=2)
        cb_mat.bind("<<ComboboxSelected>>", lambda _e: self._push_setup_to_engine())

        tk.Label(fg, text="Mẫu thử:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=2, column=0, sticky="w", pady=2)
        cb_pre = ttk.Combobox(
            fg, textvariable=self.var_sim_preset, state="readonly", width=16,
            values=[
                "Rập Thân Gỗ Cong + 2 Lỗ (bodice_wood)",
                "Rập Chân Ghế MDF + Lỗ Mộng (chair_leg_mdf)",
                "Rập Nhựa PVC Bất Đối Xứng (shoe_sole_pvc)",
                "Tấm Chuẩn Bo Góc + 4 Lỗ (rect_plate)",
            ]
        )
        cb_pre.grid(row=2, column=1, columnspan=3, sticky="ew", padx=(3, 0), pady=2)
        cb_pre.bind("<<ComboboxSelected>>", lambda _e: self._push_setup_to_engine())

        # Origin X0, Y0 + Pick Current Pos
        orig_row = tk.Frame(c1, bg=C_BG_CARD)
        orig_row.pack(fill="x", pady=2)
        tk.Label(orig_row, text="Gốc đặt X0, Y0 (mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_btn(orig_row, "📍 Lấy Pos Hiện Tại", self.on_use_current_pos_origin, font_sz=8, padx=6, pady=2).pack(side="right")
        self._make_entry(orig_row, self.var_orig_y, width=6).pack(side="right", padx=2)
        self._make_entry(orig_row, self.var_orig_x, width=6).pack(side="right", padx=2)

        # Expected W x H & Margin
        wh_row = tk.Frame(c1, bg=C_BG_CARD)
        wh_row.pack(fill="x", pady=2)
        tk.Label(wh_row, text="Khổ Rập Rộng W × Dài H (mm):", bg=C_BG_CARD, fg="#fbbf24", font=("Segoe UI", 8, "bold")).pack(side="left")
        self._make_entry(wh_row, self.var_exp_h, width=7).pack(side="right", padx=2)
        tk.Label(wh_row, text="×", bg=C_BG_CARD, fg=C_TXT_MUTED).pack(side="right")
        self._make_entry(wh_row, self.var_exp_w, width=7).pack(side="right", padx=2)

        mg_row = tk.Frame(c1, bg=C_BG_CARD)
        mg_row.pack(fill="x", pady=2)
        tk.Label(mg_row, text="Lề bao (mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(mg_row, self.var_margin, width=5).pack(side="left", padx=(4, 8))
        cb_mode = ttk.Combobox(
            mg_row, textvariable=self.var_scan_mode, state="readonly", width=18,
            values=["Bám Biên 360° (contour_follow)", "Quét Lưới ROI (raster_roi)"]
        )
        cb_mode.pack(side="left", fill="x", expand=True)
        cb_mode.bind("<<ComboboxSelected>>", lambda _e: self._push_setup_to_engine())

        q_row = tk.Frame(c1, bg=C_BG_CARD)
        q_row.pack(fill="x", pady=(2, 4))
        tk.Label(q_row, text="Khổ nhanh:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        for qw, qh in [(250, 400), (360, 1150), (550, 1450), (680, 1620)]:
            self._make_btn(
                q_row, f"{qw}×{qh}", lambda w=qw, h=qh: self._apply_quick_size(w, h),
                font_sz=8, padx=4, pady=1
            ).pack(side="left", padx=2)
        tk.Checkbutton(
            q_row, text="Lỗ trong", variable=self.var_inner_holes, command=self._push_setup_to_engine,
            bg=C_BG_CARD, fg=C_TXT_MUTED, selectcolor=C_BG_INPUT, activebackground=C_BG_CARD, font=("Segoe UI", 8)
        ).pack(side="right")

        # Live Predicted Envelope Readout Box
        pred_box = tk.Frame(c1, bg="#09111e", padx=7, pady=5, highlightbackground="#203656", highlightthickness=1)
        pred_box.pack(fill="x", pady=2)
        self.lbl_pred_pat = tk.Label(pred_box, text="Khổ rập dự kiến: --", bg="#09111e", fg="#fbbf24", font=("Consolas", 8, "bold"), anchor="w")
        self.lbl_pred_pat.pack(fill="x")
        self.lbl_pred_env = tk.Label(pred_box, text="Khung bao quét (+Lề): --", bg="#09111e", fg="#38bdf8", font=("Consolas", 8, "bold"), anchor="w")
        self.lbl_pred_env.pack(fill="x")
        self.lbl_pred_eta = tk.Label(pred_box, text="Lưới Camera & Thời gian: --", bg="#09111e", fg=C_TXT_MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_pred_eta.pack(fill="x")

        act1 = tk.Frame(c1, bg=C_BG_CARD)
        act1.pack(fill="x", pady=(5, 0))
        self._make_btn(act1, "🔲 Chạy Dạo Khung Bao", self.on_dry_run_envelope, font_sz=8).pack(side="left", padx=(0, 4))
        self.btn_start_scan = self._make_btn(act1, "▶ BẮT ĐẦU QUÉT REALTIME", self.on_start_scan, bg=C_EMER_BTN, fg="#fff", font_sz=9)
        self.btn_start_scan.pack(side="left", fill="x", expand=True)
        self.btn_abort_scan = self._make_btn(act1, "⏹ Dừng Quét", self.on_abort_scan, bg="#dc2626", fg="#fff", font_sz=9)

        # ---- STEP 2: LIVE 5MP COAXIAL CAMERA & PROGRESS ----
        c2, self.badge_cam_lock = self._make_card(col, "2️⃣ CAMERA 5MP OV5647 & BẮT CẠNH REALTIME", "FOV 112.6×84.5")
        c2.pack(fill="x", pady=(0, 6))

        cam_row = tk.Frame(c2, bg=C_BG_CARD)
        cam_row.pack(fill="x")
        self.cam_canvas = tk.Canvas(cam_row, width=168, height=116, bg="#070d16", highlightbackground="#274066", highlightthickness=1)
        self.cam_canvas.pack(side="left", padx=(0, 8))

        cam_info = tk.Frame(cam_row, bg=C_BG_CARD)
        cam_info.pack(side="left", fill="both", expand=True)
        self.lbl_cam_pos = tk.Label(cam_info, text="Tâm Cam: (110.0, 140.0)", bg=C_BG_CARD, fg=C_TXT_MAIN, font=("Consolas", 8), anchor="w")
        self.lbl_cam_pos.pack(fill="x")
        self.lbl_cam_dist = tk.Label(cam_info, text="Cách mép: -- mm", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Consolas", 8), anchor="w")
        self.lbl_cam_dist.pack(fill="x")
        self.lbl_cam_led = tk.Label(cam_info, text="Vòng LED: TẮT", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_cam_led.pack(fill="x", pady=(0, 5))

        self.prog_bar = ttk.Progressbar(cam_info, orient="horizontal", mode="determinate", maximum=100.0, style="Lak.Horizontal.TProgressbar")
        self.prog_bar.pack(fill="x", pady=2)
        self.lbl_scan_status = tk.Label(cam_info, text="Sẵn sàng quét (0%)", bg=C_BG_CARD, fg="#67e8f9", font=("Segoe UI", 8, "bold"), anchor="w", wraplength=210, justify="left")
        self.lbl_scan_status.pack(fill="x")

        # ---- STEP 3: CHECK-OK GATE & EXPORT DWG / DXF 1:1 ----
        c3, self.badge_approval = self._make_card(col, "3️⃣ KIỂM TRA BIÊN DẠNG & XUẤT DWG / DXF 1:1", "Chờ Quét")
        c3.pack(fill="both", expand=True)

        m_box = tk.Frame(c3, bg="#09111e", padx=7, pady=5, highlightbackground="#1e3250", highlightthickness=1)
        m_box.pack(fill="x")
        self.lbl_meas_bbox = tk.Label(m_box, text="Bao thực đo: -- × -- mm", bg="#09111e", fg="#f8fafc", font=("Consolas", 9, "bold"), anchor="w")
        self.lbl_meas_bbox.pack(fill="x")
        self.lbl_meas_delta = tk.Label(m_box, text="Lệch so với khổ nhập: --", bg="#09111e", fg="#38bdf8", font=("Consolas", 8), anchor="w")
        self.lbl_meas_delta.pack(fill="x")
        self.lbl_meas_area = tk.Label(m_box, text="Chu vi & Diện tích: --", bg="#09111e", fg="#a7f3d0", font=("Consolas", 8), anchor="w")
        self.lbl_meas_area.pack(fill="x")
        self.lbl_meas_verts = tk.Label(m_box, text="Điểm thô: 0 → Đỉnh CAD: 0", bg="#09111e", fg=C_TXT_MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_meas_verts.pack(fill="x")

        eps_row = tk.Frame(c3, bg=C_BG_CARD)
        eps_row.pack(fill="x", pady=(4, 2))
        tk.Label(eps_row, text="Làm trơn biên CAD (RDP ε mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Scale(
            eps_row, from_=0.05, to=1.50, resolution=0.05, orient="horizontal", variable=self.var_epsilon,
            command=lambda v: self.scanner.set_smoothing_epsilon(float(v)),
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=155
        ).pack(side="right")

        self.holes_frame = tk.Frame(c3, bg=C_BG_CARD)
        self.holes_frame.pack(fill="x", pady=2)

        # CHECK-OK APPROVAL BUTTON
        ap_row = tk.Frame(c3, bg=C_BG_CARD)
        ap_row.pack(fill="x", pady=(4, 4))
        self.btn_approve = self._make_btn(
            ap_row, "✓ XÁC NHẬN BIÊN DẠNG OKEI (DUYỆT)", self.on_toggle_approve,
            bg="#1e293b", fg="#fde68a", font_sz=9, pady=6
        )
        self.btn_approve.configure(state="disabled")
        self.btn_approve.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._make_btn(ap_row, "↺ Quét Lại", self.scanner.clear_scan, font_sz=8, pady=6).pack(side="right")

        opt_row = tk.Frame(c3, bg=C_BG_CARD)
        opt_row.pack(fill="x", pady=2)
        tk.Checkbutton(
            opt_row, text="Đưa góc rập về (0,0)", variable=self.var_norm_origin,
            bg=C_BG_CARD, fg=C_TXT_MUTED, selectcolor=C_BG_INPUT, activebackground=C_BG_CARD, font=("Segoe UI", 8)
        ).pack(side="left")
        tk.Checkbutton(
            opt_row, text="Kèm khung kích thước", variable=self.var_inc_bbox,
            bg=C_BG_CARD, fg=C_TXT_MUTED, selectcolor=C_BG_INPUT, activebackground=C_BG_CARD, font=("Segoe UI", 8)
        ).pack(side="right")

        exp_row = tk.Frame(c3, bg=C_BG_CARD)
        exp_row.pack(fill="x", pady=(4, 4))
        self.btn_export_dxf = self._make_btn(
            exp_row, "📐 XUẤT FILE DXF (1:1)", lambda: self.on_export_cad("dxf"),
            bg="#0284c7", fg="#ffffff", font_sz=9, pady=7
        )
        self.btn_export_dxf.configure(state="disabled")
        self.btn_export_dxf.pack(side="left", fill="x", expand=True, padx=(0, 3))

        self.btn_export_dwg = self._make_btn(
            exp_row, "🏗 XUẤT FILE DWG (1:1)", lambda: self.on_export_cad("dwg"),
            bg=C_PURPLE, fg="#ffffff", font_sz=9, pady=7
        )
        self.btn_export_dwg.configure(state="disabled")
        self.btn_export_dwg.pack(side="left", fill="x", expand=True, padx=(3, 0))

        self._make_btn(
            c3, "📂 Mở Thư Mục Bản Vẽ Đã Xuất (lak_exports/)", self.open_exports_folder,
            bg="#101b2d", fg=C_CYAN, font_sz=8, pady=4
        ).pack(fill="x", side="bottom")

    # ==========================================================================
    # 3. EVENT BINDINGS & USER ACTIONS
    # ==========================================================================
    def _bind_events(self) -> None:
        for var_s in (self.var_code, self.var_thickness, self.var_orig_x, self.var_orig_y, self.var_exp_w, self.var_exp_h, self.var_margin):
            var_s.trace_add("write", lambda *_: self._push_setup_to_engine())

        # Bed Canvas Mouse Zoom / Pan / Measure / Double-Click GoTo
        self.bed_canvas.bind("<MouseWheel>", self._on_canvas_wheel)
        self.bed_canvas.bind("<Button-4>", lambda e: self._on_canvas_wheel_linux(e, 1.15))
        self.bed_canvas.bind("<Button-5>", lambda e: self._on_canvas_wheel_linux(e, 1.0 / 1.15))
        self.bed_canvas.bind("<ButtonPress-1>", self._on_canvas_down)
        self.bed_canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.bed_canvas.bind("<ButtonRelease-1>", lambda _e: setattr(self, "_drag_origin", None))
        self.bed_canvas.bind("<Motion>", self._on_canvas_hover)
        self.bed_canvas.bind("<Double-Button-1>", self._on_canvas_dblclick)

        # Keyboard Arrow Jogging
        self.root.bind("<Up>", lambda e: self._on_key_jog(e, 0, 1))
        self.root.bind("<Down>", lambda e: self._on_key_jog(e, 0, -1))
        self.root.bind("<Left>", lambda e: self._on_key_jog(e, -1, 0))
        self.root.bind("<Right>", lambda e: self._on_key_jog(e, 1, 0))
        self.root.bind("<Escape>", lambda _e: self.gantry.stop_jog_or_motion())

    def _on_key_jog(self, event, sx: int, sy: int) -> None:
        if not self.key_jog_var.get():
            return
        focused = self.root.focus_get()
        if isinstance(focused, (tk.Entry, tk.Text, ttk.Combobox)):
            return
        self.on_jog(sx, sy)

    def _safe_call(self, fn) -> None:
        try:
            fn()
        except Exception as exc:
            messagebox.showwarning("LAK Gantry", str(exc))

    def _select_jog_step(self, step_val: float) -> None:
        self.jog_step_mm.set(step_val)
        for v, b in self.step_btns:
            b.configure(bg=C_CYAN_BTN if abs(v - step_val) < 1e-6 else "#0b1322")

    def on_jog(self, sx: int, sy: int) -> None:
        st = self.jog_step_mm.get()
        spd = self.jog_speed_var.get()
        self._safe_call(lambda: self.gantry.jog_async(sx * st, sy * st, spd))

    def on_goto(self, use_work: bool) -> None:
        try:
            tx = float(self.var_goto_x.get())
            ty = float(self.var_goto_y.get())
            self.gantry.goto_async(tx, ty, use_work, self.jog_speed_var.get())
        except Exception as exc:
            messagebox.showwarning("LAK Go-To", str(exc))

    def on_send_mdi(self) -> None:
        cmd = self.var_mdi.get().strip()
        if not cmd:
            return
        try:
            self.gantry.execute_mdi(cmd)
            self.var_mdi.set("")
        except Exception as exc:
            messagebox.showwarning("LAK MDI", str(exc))

    def on_toggle_led(self) -> None:
        self.gantry.set_ring_led(not self.gantry.ring_led_on)

    def on_toggle_motors(self) -> None:
        self.gantry.set_motors_enabled(not self.gantry.motors_enabled)

    def on_estop(self) -> None:
        self.gantry.emergency_stop()
        if self.scanner.scan_phase == "SCANNING":
            self.scanner._handle_scan_aborted()

    def on_reset_alarm(self) -> None:
        self.gantry.reset_alarm()

    def on_resume(self) -> None:
        rs = "SCANNING" if self.scanner.scan_phase == "SCANNING" else "RUN"
        self.gantry.cycle_resume(resume_state=rs)

    @staticmethod
    def _extract_code_in_parens(val: str, default: str) -> str:
        if "(" in val and ")" in val:
            return val.split("(")[-1].split(")")[0].strip()
        return default

    def _push_setup_to_engine(self) -> None:
        try:
            payload = {
                "pattern_code": self.var_code.get().strip() or "LAK-RAP-01",
                "material": self._extract_code_in_parens(self.var_material.get(), "wood"),
                "thickness_mm": max(0.5, float(self.var_thickness.get() or 8.0)),
                "origin_x_mm": float(self.var_orig_x.get() or 0.0),
                "origin_y_mm": float(self.var_orig_y.get() or 0.0),
                "expected_width_x_mm": max(20.0, float(self.var_exp_w.get() or 100.0)),
                "expected_length_y_mm": max(20.0, float(self.var_exp_h.get() or 100.0)),
                "margin_mm": max(0.0, float(self.var_margin.get() or 20.0)),
                "scan_mode": self._extract_code_in_parens(self.var_scan_mode.get(), "contour_follow"),
                "detect_inner_holes": bool(self.var_inner_holes.get()),
                "sim_shape_preset": self._extract_code_in_parens(self.var_sim_preset.get(), "bodice_wood"),
            }
            self.scanner.update_setup(payload)
        except ValueError:
            pass

    def _apply_quick_size(self, w: float, h: float) -> None:
        self.var_exp_w.set(str(w))
        self.var_exp_h.set(str(h))
        self._push_setup_to_engine()
        self.zoom_fit_envelope()

    def on_use_current_pos_origin(self) -> None:
        mx, my = self.gantry.mpos_mm
        self.var_orig_x.set(f"{mx:.1f}")
        self.var_orig_y.set(f"{my:.1f}")
        self.gantry.set_work_zero("XY")
        self._push_setup_to_engine()

    def on_dry_run_envelope(self) -> None:
        self._push_setup_to_engine()
        env = self.scanner.setup.predict_envelope(self.cfg)["scan_envelope_mm"]
        self._safe_call(lambda: self.gantry.dry_run_envelope_async(
            env["clamped_x_min"], env["clamped_y_min"], env["clamped_x_max"], env["clamped_y_max"]
        ))

    def on_start_scan(self) -> None:
        self._push_setup_to_engine()
        self._safe_call(self.scanner.start_realtime_scan)

    def on_abort_scan(self) -> None:
        self.gantry.stop_jog_or_motion()
        self.scanner._handle_scan_aborted()

    def on_toggle_approve(self) -> None:
        self._safe_call(lambda: self.scanner.set_approval_status(not self.scanner.approved_ok))

    def on_export_cad(self, fmt: str) -> None:
        if not self.scanner.approved_ok:
            messagebox.showwarning(
                "Chưa Duyệt Check-OK",
                "Vui lòng kiểm tra biên dạng rập trên màn hình và bấm '✓ XÁC NHẬN BIÊN DẠNG OKEI' trước khi xuất DWG/DXF!"
            )
            return

        code_clean = "".join(c if (c.isalnum() or c in "-_") else "_" for c in self.scanner.setup.pattern_code)
        if not code_clean.upper().startswith("LAK"):
            code_clean = f"LAK_{code_clean}"
        default_name = f"{code_clean}_1to1.{fmt}"

        save_path = filedialog.asksaveasfilename(
            parent=self.root,
            title=f"Lưu Bản Vẽ LAK 1:1 ({fmt.upper()})",
            initialdir=LAK_EXPORT_DIR,
            initialfile=default_name,
            defaultextension=f".{fmt}",
            filetypes=[(f"AutoCAD 1:1 {fmt.upper()}", f"*.{fmt}"), ("Tất cả file", "*.*")],
        )
        if not save_path:
            return

        cad_geom = self.scanner.get_processed_cad_geometry()
        stem_custom = os.path.splitext(os.path.basename(save_path))[0]
        res = self.exporter.export_cad(
            fmt=fmt,
            cad_geom=cad_geom,
            setup=self.scanner.setup,
            normalize_origin=self.var_norm_origin.get(),
            include_bbox_dim=self.var_inc_bbox.get(),
            custom_filename=stem_custom,
        )

        # Copy to user's chosen path if different from LAK_EXPORT_DIR
        src_file = res.get("filepath") or res.get("fallback_dxf_filepath")
        if src_file and os.path.exists(src_file):
            target_final = save_path
            if res.get("format") == "DWG_CONVERTER_MISSING" and save_path.lower().endswith(".dwg"):
                target_final = os.path.splitext(save_path)[0] + ".dxf"
            if os.path.abspath(src_file) != os.path.abspath(target_final):
                import shutil
                shutil.copy2(src_file, target_final)
            self.gantry.log(f"[LAK EXPORT] Đã lưu file CAD 1:1 tại: {target_final}")

            if res.get("ok"):
                messagebox.showinfo("Xuất Bản Vẽ LAK 1:1 Thành Công", f"Đã lưu bản vẽ tỉ lệ 1:1:\n{target_final}")
            else:
                messagebox.showinfo(
                    "Đã Lưu AutoCAD R2010 DXF 1:1",
                    f"Máy Windows hiện chưa cài bộ chuyển nhị phân ODA/LibreDWG nên hệ thống đã lưu sẵn bản vẽ chuẩn AutoCAD R2010 tỉ lệ 1:1 (mở trực tiếp 100% trong AutoCAD):\n\n{target_final}\n\n"
                    f"(Gợi ý: Trên Raspberry Pi chạy 'sudo apt install -y libredwg-tools' hoặc cấu hình đường dẫn ODAFileConverter.exe trong mục ⚙ Cài Đặt để xuất thẳng .DWG nhị phân)."
                )

    def open_exports_folder(self) -> None:
        os.makedirs(LAK_EXPORT_DIR, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(LAK_EXPORT_DIR)

    # ==========================================================================
    # 4. CANVAS COORDINATE TRANSFORMS & INTERACTIVE TOOLS
    # ==========================================================================
    def world_to_screen(self, x_mm: float, y_mm: float) -> Tuple[float, float]:
        h_c = max(200, self.bed_canvas.winfo_height())
        return (
            self.v_off_x + x_mm * self.v_scale,
            h_c - self.v_off_y - y_mm * self.v_scale,
        )

    def screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        h_c = max(200, self.bed_canvas.winfo_height())
        return (
            (sx - self.v_off_x) / self.v_scale,
            (h_c - self.v_off_y - sy) / self.v_scale,
        )

    def zoom_fit_bed(self) -> None:
        w_c = max(300, self.bed_canvas.winfo_width())
        h_c = max(300, self.bed_canvas.winfo_height())
        pad = 46.0
        self.v_scale = min((w_c - 2 * pad) / self.cfg.max_travel_x_mm, (h_c - 2 * pad) / self.cfg.max_travel_y_mm)
        self.v_off_x = 0.5 * (w_c - self.cfg.max_travel_x_mm * self.v_scale)
        self.v_off_y = 0.5 * (h_c - self.cfg.max_travel_y_mm * self.v_scale)

    def zoom_fit_envelope(self) -> None:
        env = self.scanner.setup.predict_envelope(self.cfg)["scan_envelope_mm"]
        w_c = max(300, self.bed_canvas.winfo_width())
        h_c = max(300, self.bed_canvas.winfo_height())
        pad = 54.0
        ew = max(80.0, env["width_x"])
        eh = max(80.0, env["length_y"])
        self.v_scale = min((w_c - 2 * pad) / ew, (h_c - 2 * pad) / eh)
        self.v_off_x = 0.5 * (w_c - (env["x_min"] + env["x_max"]) * self.v_scale)
        self.v_off_y = 0.5 * (h_c - (env["y_min"] + env["y_max"]) * self.v_scale)

    def toggle_measure_tool(self) -> None:
        self.measure_active = not self.measure_active
        self.measure_pts = []
        self.btn_measure.configure(bg=C_CYAN_BTN if self.measure_active else "#1a2a44")

    def _on_canvas_wheel(self, event) -> None:
        factor = 1.15 if event.delta > 0 else (1.0 / 1.15)
        self._zoom_at(event.x, event.y, factor)

    def _on_canvas_wheel_linux(self, event, factor: float) -> None:
        self._zoom_at(event.x, event.y, factor)

    def _zoom_at(self, sx: float, sy: float, factor: float) -> None:
        wx, wy = self.screen_to_world(sx, sy)
        self.v_scale = max(0.14, min(4.5, self.v_scale * factor))
        nx, ny = self.world_to_screen(wx, wy)
        self.v_off_x += sx - nx
        self.v_off_y -= sy - ny

    def _on_canvas_down(self, event) -> None:
        if self.measure_active:
            wx, wy = self.screen_to_world(event.x, event.y)
            if len(self.measure_pts) >= 2:
                self.measure_pts = []
            self.measure_pts.append((wx, wy))
            return
        self._drag_origin = (event.x, event.y)

    def _on_canvas_drag(self, event) -> None:
        if self._drag_origin is None:
            return
        dx = event.x - self._drag_origin[0]
        dy = event.y - self._drag_origin[1]
        self.v_off_x += dx
        self.v_off_y -= dy
        self._drag_origin = (event.x, event.y)

    def _on_canvas_hover(self, event) -> None:
        self.mouse_world_mm = self.screen_to_world(event.x, event.y)

    def _on_canvas_dblclick(self, event) -> None:
        if self.measure_active:
            return
        wx, wy = self.screen_to_world(event.x, event.y)
        cx = max(0.0, min(self.cfg.max_travel_x_mm, wx))
        cy = max(0.0, min(self.cfg.max_travel_y_mm, wy))
        self._safe_call(lambda: self.gantry.goto_async(cx, cy, False, self.jog_speed_var.get()))

    # ==========================================================================
    # 5. REALTIME 25 FPS UI & CANVAS REFRESH LOOP
    # ==========================================================================
    def _ui_refresh_loop(self) -> None:
        try:
            self._update_telemetry_widgets()
            self._draw_bed_canvas()
            self._draw_camera_canvas()
        except Exception:
            pass
        self.root.after(40, self._ui_refresh_loop)

    def _update_telemetry_widgets(self) -> None:
        g = self.gantry.get_status()
        sc = self.scanner.get_scan_snapshot()
        cam = self.scanner.get_camera_viewport_snapshot()

        # State badge
        st = g["state"]
        st_colors = {
            "IDLE": ("#064e3b", "#34d399"),
            "HOLD": ("#78350f", "#fcd34d"),
            "ALARM": ("#7f1d1d", "#fca5a5"),
        }
        bg_s, fg_s = st_colors.get(st, ("#164e63", "#67e8f9"))
        self.lbl_machine_state.configure(text=st, bg=bg_s, fg=fg_s)
        self.lbl_hw_mode.configure(text="DIGITAL TWIN SIM" if g["simulate"] else "RASPBERRY PI GPIO")

        if st == "ALARM":
            self.btn_reset_alarm.pack(side="right", padx=4)
        else:
            self.btn_reset_alarm.pack_forget()

        for k, lbl in self.sw_labels.items():
            trig = g["switches"].get(k, False)
            lbl.configure(bg="#ef4444" if trig else "#162338", fg="#ffffff" if trig else "#64748b")

        self.btn_led.configure(
            text=f"💡 LED Ø66: {'BẬT' if g['ring_led_on'] else 'TẮT'}",
            bg=C_CYAN_BTN if g["ring_led_on"] else "#17253d"
        )
        self.btn_motors.configure(
            text=f"🔒 Step42: {'KHÓA' if g['motors_enabled'] else 'NHẢ'}",
            bg="#1e3a8a" if g["motors_enabled"] else "#17253d"
        )

        # DRO
        self.lbl_wpos_x.configure(text=f"WPos: {g['wpos']['x']:7.2f} mm")
        self.lbl_mpos_x.configure(text=f"MPos: {g['mpos']['x']:7.2f} mm")
        self.lbl_wpos_y.configure(text=f"WPos: {g['wpos']['y']:7.2f} mm")
        self.lbl_mpos_y.configure(text=f"MPos: {g['mpos']['y']:7.2f} mm")
        self.lbl_feed_info.configure(
            text=f"Tốc độ thực: {g['current_feed_mm_s']:.1f} mm/s  |  Override: {int(g['feed_override_pct'])}%"
        )
        if self.badge_homed:
            self.badge_homed.configure(
                text="✓ Đã Home Dual-Y" if g["is_homed"] else "Chưa Home",
                bg="#064e3b" if g["is_homed"] else "#78350f",
                fg="#34d399" if g["is_homed"] else "#fcd34d",
            )

        # Console logs
        logs = g["logs"]
        sig = f"{len(logs)}-{logs[-1]['time']}-{logs[-1]['msg']}" if logs else "0"
        if sig != self._last_log_sig:
            self._last_log_sig = sig
            self.txt_console.configure(state="normal")
            self.txt_console.delete("1.0", "end")
            for item in logs[-18:]:
                self.txt_console.insert("end", f"[{item['time']}] {item['msg']}\n")
            self.txt_console.see("end")
            self.txt_console.configure(state="disabled")

        # Step 1 Envelope prediction
        env = sc["envelope"]
        pb = env["pattern_box_mm"]
        eb = env["scan_envelope_mm"]
        self.lbl_pred_pat.configure(text=f"Khổ rập nhập: {pb['width_x']:.0f} × {pb['length_y']:.0f} mm ({pb['area_cm2']} cm²)")
        self.lbl_pred_env.configure(
            text=f"Khung bao (+Lề): X[{eb['x_min']:.0f}..{eb['x_max']:.0f}] × Y[{eb['y_min']:.0f}..{eb['y_max']:.0f}] ({eb['width_x']:.0f}×{eb['length_y']:.0f})"
        )
        if env["fits_machine_travel"]:
            self.lbl_pred_eta.configure(
                text=f"Camera: {env['camera_grid']['tiles_x']}×{env['camera_grid']['tiles_y']} khung FOV • Ước tính ~{env['estimates']['eta_seconds']:.0f}s",
                fg=C_TXT_MUTED
            )
            if self.badge_env_fit:
                self.badge_env_fit.configure(text="✓ Vừa Hành Trình", bg="#064e3b", fg="#34d399")
        else:
            self.lbl_pred_eta.configure(text=f"⚠ {env['warnings'][0]}", fg="#fca5a5")
            if self.badge_env_fit:
                self.badge_env_fit.configure(text="⚠ Vượt Hành Trình!", bg="#7f1d1d", fg="#fca5a5")

        is_scanning = sc["phase"] == "SCANNING"
        if is_scanning:
            self.btn_start_scan.pack_forget()
            self.btn_abort_scan.pack(side="left", fill="x", expand=True)
        else:
            self.btn_abort_scan.pack_forget()
            self.btn_start_scan.pack(side="left", fill="x", expand=True)

        # Step 2 Camera & Progress
        self.lbl_cam_pos.configure(text=f"Tâm Cam: ({cam['cam_center_mm'][0]:.1f}, {cam['cam_center_mm'][1]:.1f}) mm")
        self.lbl_cam_dist.configure(text=f"Cách mép: {cam['nearest_edge_dist_mm']:.2f} mm")
        self.lbl_cam_led.configure(
            text=f"Vòng LED: {'ĐANG SÁNG (Relay ON)' if cam['ring_led_on'] else 'TẮT'}",
            fg="#fde047" if cam["ring_led_on"] else C_TXT_MUTED
        )
        if self.badge_cam_lock:
            self.badge_cam_lock.configure(
                text="● ĐÃ BẮT MÉP RẬP" if cam["edge_locked"] else "FOV 112.6×84.5",
                bg="#064e3b" if cam["edge_locked"] else "#1b2c47",
                fg="#34d399" if cam["edge_locked"] else "#93c5fd",
            )
        self.prog_bar["value"] = sc["progress_pct"]
        self.lbl_scan_status.configure(text=f"{sc['progress_pct']:.1f}% — {sc['substage'] or 'Sẵn sàng quét'}")

        # Step 3 Metrics & Check-OK Gate
        m = sc["metrics"]
        has_contour = bool(sc["raw_outer_pts"] and len(sc["raw_outer_pts"]) >= 3 and m)
        if not has_contour:
            self.lbl_meas_bbox.configure(text="Bao thực đo: -- × -- mm")
            self.lbl_meas_delta.configure(text="Lệch so với khổ nhập: --")
            self.lbl_meas_area.configure(text="Chu vi & Diện tích: --")
            self.lbl_meas_verts.configure(text=f"Điểm đang thu: {len(sc['raw_outer_pts'])} pts")
            if self.badge_approval:
                self.badge_approval.configure(text="Chờ Quét", bg="#1b2c47", fg="#93c5fd")
        else:
            mb = m["measured_bbox_mm"]
            dl = m["delta_vs_expected_mm"]
            self.lbl_meas_bbox.configure(text=f"Bao thực đo: {mb['width_x']:.2f} × {mb['length_y']:.2f} mm")
            self.lbl_meas_delta.configure(text=f"Lệch so khổ nhập: ΔW={dl['dw_x']:+.2f} mm, ΔH={dl['dh_y']:+.2f} mm")
            self.lbl_meas_area.configure(text=f"Chu vi: {m['perimeter_mm']:.1f} mm  |  Diện tích: {m['net_area_cm2']:.1f} cm²")
            self.lbl_meas_verts.configure(
                text=f"Thô: {m['raw_point_count']} → CAD: {m['cad_vertex_count']} đỉnh (Khép vòng: {m['closure_error_mm']:.2f}mm)"
            )
            if self.badge_approval:
                self.badge_approval.configure(
                    text="✓ ĐÃ CHECK OKEI" if sc["approved_ok"] else "⏳ CHỜ CHECK OKEI",
                    bg="#064e3b" if sc["approved_ok"] else "#78350f",
                    fg="#34d399" if sc["approved_ok"] else "#fcd34d",
                )

        # Hole checkboxes
        holes = sc["holes_smoothed"]
        h_ids = tuple(h["id"] for h in holes)
        if h_ids != self._last_hole_ids:
            self._last_hole_ids = h_ids
            for w_ch in self.holes_frame.winfo_children():
                w_ch.destroy()
            self._hole_vars.clear()
            for h in holes:
                hid = h["id"]
                bv = tk.BooleanVar(value=h["enabled"])
                self._hole_vars[hid] = bv
                tk.Checkbutton(
                    self.holes_frame, text=f"Lỗ #{hid} ({h['area_cm2']}cm²)", variable=bv,
                    command=lambda i=hid, v=bv: self.scanner.toggle_hole_enabled(i, v.get()),
                    bg=C_BG_CARD, fg=C_TXT_MAIN, selectcolor=C_BG_INPUT, activebackground=C_BG_CARD, font=("Segoe UI", 8)
                ).pack(side="left", padx=4)

        can_approve = has_contour and (not is_scanning)
        self.btn_approve.configure(
            state="normal" if can_approve else "disabled",
            text="✓ ĐÃ DUYỆT OKEI (Bấm để hủy duyệt)" if sc["approved_ok"] else "✓ XÁC NHẬN BIÊN DẠNG OKEI (DUYỆT)",
            bg=C_EMER_BTN if sc["approved_ok"] else "#1e293b",
            fg="#ffffff" if sc["approved_ok"] else "#fde68a",
        )

        can_export = has_contour and sc["approved_ok"] and (not is_scanning)
        self.btn_export_dxf.configure(state="normal" if can_export else "disabled")
        self.btn_export_dwg.configure(state="normal" if can_export else "disabled")

    def _draw_bed_canvas(self) -> None:
        c = self.bed_canvas
        c.delete("all")
        max_x = self.cfg.max_travel_x_mm
        max_y = self.cfg.max_travel_y_mm

        x0_s, y0_s = self.world_to_screen(0.0, 0.0)
        x1_s, y1_s = self.world_to_screen(max_x, max_y)

        # Contrast green table bed
        c.create_rectangle(x0_s, y1_s, x1_s, y0_s, fill="#0d1a1b", outline="#2dd4bf", width=1.5)

        # 2020 Aluminum Extrusion Y-Rails
        rail_w = max(4.0, 20.0 * self.v_scale)
        c.create_rectangle(x0_s - rail_w - 2, y1_s - 5, x0_s - 2, y0_s + 5, fill="#334155", outline="#475569")
        c.create_rectangle(x1_s + 2, y1_s - 5, x1_s + rail_w + 2, y0_s + 5, fill="#334155", outline="#475569")

        # Grid & Rulers
        g_step = 50 if self.v_scale > 0.7 else 100
        for gx in range(0, int(max_x) + 1, g_step):
            sx, _ = self.world_to_screen(gx, 0)
            col_g = "#274060" if (gx % 200 == 0) else "#152538"
            c.create_line(sx, y1_s, sx, y0_s, fill=col_g)
            if gx % 200 == 0:
                c.create_text(sx, y0_s + 11, text=str(gx), fill="#64748b", font=("Consolas", 8))
        for gy in range(0, int(max_y) + 1, g_step):
            _, sy = self.world_to_screen(0, gy)
            col_g = "#274060" if (gy % 200 == 0) else "#152538"
            c.create_line(x0_s, sy, x1_s, sy, fill=col_g)
            if gy % 200 == 0:
                c.create_text(x0_s - rail_w - 18, sy, text=str(gy), fill="#64748b", font=("Consolas", 8))

        sc = self.scanner.get_scan_snapshot()
        cam = self.scanner.get_camera_viewport_snapshot()
        mx, my = self.gantry.mpos_mm

        # Virtual physical template preview
        if self.show_virtual_var.get() and len(cam["template_outer_local"]) >= 3:
            cx_c, cy_c = cam["cam_center_mm"]
            flat_o = []
            for dx, dy in cam["template_outer_local"]:
                sx, sy = self.world_to_screen(cx_c + dx, cy_c + dy)
                flat_o.extend([sx, sy])
            is_plas = "plastic" in sc["envelope"]["material"]
            c.create_polygon(*flat_o, fill="#1b3544" if is_plas else "#2b2116", outline="#334155")
            for h_loc in cam["template_holes_local"]:
                if len(h_loc) >= 3:
                    flat_h = []
                    for dx, dy in h_loc:
                        sx, sy = self.world_to_screen(cx_c + dx, cy_c + dy)
                        flat_h.extend([sx, sy])
                    c.create_polygon(*flat_h, fill="#0d1a1b", outline="#334155")

        # Predicted Safe Envelope (+Margin)
        env = sc["envelope"]
        if self.show_envelope_var.get():
            eb = env["scan_envelope_mm"]
            ex0, ey1 = self.world_to_screen(eb["x_min"], eb["y_max"])
            ex1, ey0 = self.world_to_screen(eb["x_max"], eb["y_min"])
            col_e = C_CYAN if env["fits_machine_travel"] else C_CRIMSON
            c.create_rectangle(ex0, ey1, ex1, ey0, outline=col_e, width=1.5, dash=(6, 4))
            c.create_text(
                ex0 + 4, ey1 - 9, anchor="w", fill=col_e, font=("Segoe UI", 8, "bold"),
                text=f"KHUNG BAO QUÉT: {eb['width_x']:.0f} × {eb['length_y']:.0f} mm (Lề {eb['margin_mm']:.0f}mm)"
            )

        # Expected Pattern Size Box
        if self.show_expected_var.get():
            pb = env["pattern_box_mm"]
            px0, py1 = self.world_to_screen(pb["x_min"], pb["y_max"])
            px1, py0 = self.world_to_screen(pb["x_max"], pb["y_min"])
            c.create_rectangle(px0, py1, px1, py0, outline=C_AMBER, width=1.2, dash=(3, 3))
            c.create_text(
                px0 + 5, py1 + 10, anchor="w", fill="#fbbf24", font=("Segoe UI", 8, "bold"),
                text=f"Khổ rập nhập: {pb['width_x']:.0f} × {pb['length_y']:.0f} mm"
            )

        # Raster ROI scanlines
        if len(sc["raster_scanlines"]) >= 2:
            flat_r = []
            for rx_p, ry_p in sc["raster_scanlines"]:
                flat_r.extend(self.world_to_screen(rx_p, ry_p))
            c.create_line(*flat_r, fill="#1e496b", width=1)

        # Realtime Raw Contour Trail during active scan
        if self.show_raw_var.get() and len(sc["raw_outer_pts"]) >= 2:
            if sc["phase"] == "SCANNING":
                flat_live = []
                for px, py in sc["raw_outer_pts"]:
                    flat_live.extend(self.world_to_screen(px, py))
                c.create_line(*flat_live, fill="#34d399", width=2.3)
            step_d = 2 if len(sc["raw_outer_pts"]) > 320 else 1
            for px, py in sc["raw_outer_pts"][::step_d]:
                sx, sy = self.world_to_screen(px, py)
                c.create_rectangle(sx - 1, sy - 1, sx + 1, sy + 1, fill="#facc15", outline="")
            for rh in sc["raw_holes"]:
                if rh.get("enabled", True) and len(rh["points"]) >= 2:
                    fh = []
                    for px, py in rh["points"]:
                        fh.extend(self.world_to_screen(px, py))
                    c.create_line(*fh, fill="#fb7185", width=1.8)

        # Smoothed 1:1 CAD Polylines
        if self.show_cad_var.get() and len(sc["outer_smoothed"]) >= 3:
            flat_cad = []
            for px, py in sc["outer_smoothed"]:
                flat_cad.extend(self.world_to_screen(px, py))
            cad_col = C_EMERALD if sc["approved_ok"] else "#38bdf8"
            c.create_polygon(*flat_cad, fill="", outline=cad_col, width=2.4)
            for hs in sc["holes_smoothed"]:
                if hs["enabled"] and len(hs["points"]) >= 3:
                    fh = []
                    for px, py in hs["points"]:
                        fh.extend(self.world_to_screen(px, py))
                    c.create_polygon(*fh, fill="#0d1a1b", outline="#f43f5e", width=2.0)

            if sc["metrics"] and sc["phase"] != "SCANNING":
                mb = sc["metrics"]["measured_bbox_mm"]
                mx0, my1 = self.world_to_screen(mb["x_min"], mb["y_max"])
                mx1, my0 = self.world_to_screen(mb["x_max"], mb["y_min"])
                c.create_rectangle(mx0, my1, mx1, my0, outline="#34d399", dash=(2, 2))
                c.create_text(
                    mx0 + 4, my0 + 11, anchor="w", fill="#6ee7b7", font=("Consolas", 8, "bold"),
                    text=f"Thực đo 1:1: {mb['width_x']:.2f} × {mb['length_y']:.2f} mm"
                )

        # Work Zero Marker W(0,0)
        wx0, wy0 = self.world_to_screen(self.gantry.wcs_offset_x_mm, self.gantry.wcs_offset_y_mm)
        c.create_line(wx0 - 8, wy0, wx0 + 8, wy0, fill=C_AMBER, width=1.5)
        c.create_line(wx0, wy0 - 8, wx0, wy0 + 8, fill=C_AMBER, width=1.5)
        c.create_text(wx0 + 6, wy0 - 7, anchor="w", text="W(0,0)", fill="#fbbf24", font=("Segoe UI", 8, "bold"))

        # Moving 2020 X-Gantry Beam + Scan Head + 5MP Camera FOV
        hx_s, hy_s = self.world_to_screen(mx, my)
        bh = max(5.0, 20.0 * self.v_scale)
        c.create_rectangle(x0_s - rail_w, hy_s - bh * 0.5, x1_s + rail_w, hy_s + bh * 0.5, fill="#475569", outline="#94a3b8")

        if self.gantry.ring_led_on:
            r_led = max(10.0, 34.0 * self.v_scale)
            c.create_oval(hx_s - r_led, hy_s - r_led, hx_s + r_led, hy_s + r_led, outline="#fde047", width=2)

        fw = self.cfg.fov_x_mm * self.v_scale
        fh = self.cfg.fov_y_mm * self.v_scale
        c.create_rectangle(hx_s - fw * 0.5, hy_s - fh * 0.5, hx_s + fw * 0.5, hy_s + fh * 0.5, outline="#ec4899", width=1.5)
        c.create_line(hx_s - 9, hy_s, hx_s + 9, hy_s, fill="#f43f5e", width=1.4)
        c.create_line(hx_s, hy_s - 9, hx_s, hy_s + 9, fill="#f43f5e", width=1.4)

        # Interactive 2-Point Caliper Overlay
        if self.measure_active:
            msg_m = "📏 Thước đo 2 điểm: Click điểm 1 trên biên dạng..."
            if len(self.measure_pts) >= 1:
                p1 = self.measure_pts[0]
                s1x, s1y = self.world_to_screen(*p1)
                c.create_oval(s1x - 4, s1y - 4, s1x + 4, s1y + 4, fill=C_CYAN, outline="#fff")
                p2 = self.measure_pts[1] if len(self.measure_pts) >= 2 else self.mouse_world_mm
                if p2:
                    s2x, s2y = self.world_to_screen(*p2)
                    c.create_line(s1x, s1y, s2x, s2y, fill=C_CYAN, width=2, dash=(5, 3))
                    c.create_oval(s2x - 4, s2y - 4, s2x + 4, s2y + 4, fill=C_CYAN, outline="#fff")
                    dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                    msg_m = f"📏 Khoảng cách đo = {dist:.2f} mm  (|ΔX|={abs(p2[0]-p1[0]):.2f}, |ΔY|={abs(p2[1]-p1[1]):.2f} mm)"
            c.create_rectangle(10, 10, 420, 34, fill="#0e7490", outline=C_CYAN)
            c.create_text(18, 22, anchor="w", text=msg_m, fill="#ffffff", font=("Consolas", 9, "bold"))

    def _draw_camera_canvas(self) -> None:
        cc = self.cam_canvas
        cc.delete("all")
        W, H = 168, 116
        cam = self.scanner.get_camera_viewport_snapshot()
        sx = W / max(1.0, cam["fov_mm"][0])
        sy = H / max(1.0, cam["fov_mm"][1])

        cc.configure(bg="#122b26" if cam["ring_led_on"] else "#081212")

        if len(cam["template_outer_local"]) >= 3:
            pts_o = []
            for dx, dy in cam["template_outer_local"]:
                pts_o.extend([W * 0.5 + dx * sx, H * 0.5 - dy * sy])
            is_plas = "plastic" in cam["material"]
            fill_c = ("#d8eefc" if cam["ring_led_on"] else "#6b8294") if is_plas else ("#c98b4b" if cam["ring_led_on"] else "#6e4b28")
            cc.create_polygon(*pts_o, fill=fill_c, outline="#22c55e", width=2)
            for hl in cam["template_holes_local"]:
                if len(hl) >= 3:
                    pts_h = []
                    for dx, dy in hl:
                        pts_h.extend([W * 0.5 + dx * sx, H * 0.5 - dy * sy])
                    cc.create_polygon(*pts_h, fill="#122b26" if cam["ring_led_on"] else "#081212", outline="#22c55e", width=1.8)

        # Center Optical Crosshair
        cc.create_line(W * 0.5 - 12, H * 0.5, W * 0.5 + 12, H * 0.5, fill="#f87171")
        cc.create_line(W * 0.5, H * 0.5 - 12, W * 0.5, H * 0.5 + 12, fill="#f87171")

        if cam["edge_locked"]:
            ex = W * 0.5 + cam["nearest_edge_offset_mm"][0] * sx
            ey = H * 0.5 - cam["nearest_edge_offset_mm"][1] * sy
            cc.create_oval(ex - 5, ey - 5, ex + 5, ey + 5, outline="#fde047", width=1.8)

    # ==========================================================================
    # 6. NATIVE SETTINGS DIALOG
    # ==========================================================================
    def open_settings_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("⚙ Cài Đặt Máy LAK-CNC-2010 & Bộ Chuyển Nhị Phân DWG")
        dlg.configure(bg=C_BG_CARD, padx=14, pady=12)
        dlg.geometry("540x330")
        dlg.transient(self.root)
        dlg.grab_set()

        v_mx = tk.StringVar(value=str(self.cfg.max_travel_x_mm))
        v_my = tk.StringVar(value=str(self.cfg.max_travel_y_mm))
        v_sx = tk.StringVar(value=str(self.cfg.steps_per_mm_x))
        v_sy = tk.StringVar(value=str(self.cfg.steps_per_mm_y))
        v_sp = tk.StringVar(value=str(self.cfg.scan_feed_mm_s))
        v_sk = tk.StringVar(value=str(self.cfg.skew_tan_xy))
        v_dwg = tk.StringVar(value=self.cfg.dwg_converter_path)

        grid = tk.Frame(dlg, bg=C_BG_CARD)
        grid.pack(fill="x")
        fields = [
            ("Hành trình tối đa X (mm):", v_mx, 0, 0),
            ("Hành trình tối đa Y (mm):", v_my, 0, 2),
            ("Steps/mm Trục X:", v_sx, 1, 0),
            ("Steps/mm Trục Y1/Y2:", v_sy, 1, 2),
            ("Tốc độ Quét Biên (mm/s):", v_sp, 2, 0),
            ("Bù độ lệch góc vuông (tan XY):", v_sk, 2, 2),
        ]
        for lbl_t, var_f, r_i, c_i in fields:
            tk.Label(grid, text=lbl_t, bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=r_i, column=c_i, sticky="w", pady=4, padx=(0, 4))
            self._make_entry(grid, var_f, width=10).grid(row=r_i, column=c_i + 1, sticky="ew", pady=4, padx=(0, 10))

        tk.Label(dlg, text="Đường dẫn bộ chuyển DWG (ODAFileConverter.exe hoặc dxf2dwg):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(10, 3))
        dwg_row = tk.Frame(dlg, bg=C_BG_CARD)
        dwg_row.pack(fill="x")
        self._make_entry(dwg_row, v_dwg, width=45).pack(side="left", fill="x", expand=True, padx=(0, 5))

        def _browse_conv():
            p = filedialog.askopenfilename(parent=dlg, title="Chọn ODAFileConverter.exe hoặc dxf2dwg")
            if p:
                v_dwg.set(p)

        self._make_btn(dwg_row, "Chọn File...", _browse_conv, font_sz=8).pack(side="right")

        bk = self.exporter.detect_dwg_backends()
        st_msg = (
            f"✓ Đã sẵn sàng xuất DWG nhị phân qua: {bk['active_dwg_backend']}"
            if bk["dwg_binary_ready"]
            else f"ℹ DXF R2010 1:1 luôn sẵn sàng. Trên Raspberry Pi: '{bk['install_hint_pi']}'"
        )
        tk.Label(dlg, text=st_msg, bg=C_BG_CARD, fg="#67e8f9", font=("Segoe UI", 8), wraplength=500, justify="left").pack(anchor="w", pady=8)

        def _save():
            try:
                self.cfg.max_travel_x_mm = float(v_mx.get())
                self.cfg.max_travel_y_mm = float(v_my.get())
                self.cfg.steps_per_mm_x = float(v_sx.get())
                self.cfg.steps_per_mm_y = float(v_sy.get())
                self.cfg.scan_feed_mm_s = float(v_sp.get())
                self.cfg.skew_tan_xy = float(v_sk.get())
                self.cfg.dwg_converter_path = v_dwg.get().strip()
                self.cfg.save()
                self.gantry.log("Đã lưu cấu hình máy LAK.")
                dlg.destroy()
            except ValueError as exc:
                messagebox.showwarning("Lỗi thông số", str(exc))

        btn_bar = tk.Frame(dlg, bg=C_BG_CARD)
        btn_bar.pack(fill="x", side="bottom", pady=(10, 0))
        self._make_btn(btn_bar, "💾 Lưu Cấu Hình LAK", _save, bg=C_CYAN_BTN, fg="#fff").pack(side="right")
        self._make_btn(btn_bar, "Hủy", dlg.destroy).pack(side="right", padx=6)


def launch_lak_desktop_app() -> None:
    root = tk.Tk()
    _app = LAKDesktopStudioApp(root)
    root.mainloop()


if __name__ == "__main__":
    launch_lak_desktop_app()
