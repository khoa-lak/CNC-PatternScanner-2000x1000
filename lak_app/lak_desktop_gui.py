# -*- coding: utf-8 -*-
"""
LAK Pattern Scanner Studio v2.0 — Simplified, Drag-Resizable & Collapsible Native Desktop GUI
Key UX Improvements:
  1. Drag-Resizable 3-Column Splitters (`tk.PanedWindow`) — drag divider bars freely to resize Gantry, 2D Bed View, or Scan Panel!
  2. 1-Click Quick Collapse / Focus View Toggles (`◧ Cổng Trục`, `⛶ Toàn Màn Bàn Quét`, `◨ Quét & Xuất CAD`) to shrink/hide side panels!
  3. Mouse-Wheel Scrollable Side Panels + Collapsible Accordion Drawers (`▸ Nâng cao`, `▸ Tùy chọn quét`, `▸ Camera 5MP`, `▸ Tinh chỉnh`)
     so the interface stays clean, simple, and works smoothly at any window size (from 7" Pi touchscreens up to Full HD / 4K monitors).
"""

import os
import sys
import math
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional, List, Tuple, Dict

from .lak_config import LAKMachineConfig, LAK_CHIP_PROFILES, LAK_EXPORT_DIR
from .lak_gantry import LAKGantryController
from .lak_scanner import LAKRealtimeScannerEngine
from .lak_cad_exporter import LAKCadExporter
from .lak_camera import LAKLiveCameraManager

try:
    from PIL import Image, ImageTk
    HAS_PIL_TK = True
except ImportError:
    HAS_PIL_TK = False

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

# Clean High-Contrast Industrial Palette
C_BG_ROOT   = "#090e17"
C_BG_PANEL  = "#0f1726"
C_BG_CARD   = "#141f33"
C_BG_INPUT  = "#0a1220"
C_SASH      = "#1e3252"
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


class CollapsibleSection(tk.Frame):
    """Clean accordion drawer (`▸ Title` / `▾ Title`) to hide secondary/advanced controls until needed."""
    def __init__(self, parent: tk.Widget, title: str, initially_open: bool = False):
        super().__init__(parent, bg=C_BG_CARD)
        self._title = title
        self._is_open = initially_open

        self.btn_toggle = tk.Button(
            self,
            text=self._fmt_title(),
            command=self.toggle,
            bg="#0e1829",
            fg="#93c5fd",
            activebackground="#172844",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            anchor="w",
            padx=8,
            pady=4,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
            highlightbackground="#213554",
            highlightthickness=1,
        )
        self.btn_toggle.pack(fill="x")

        self.body = tk.Frame(self, bg=C_BG_CARD, pady=5)
        if initially_open:
            self.body.pack(fill="x")

    def _fmt_title(self) -> str:
        return f"{'▾' if self._is_open else '▸'}  {self._title}"

    def toggle(self) -> None:
        self._is_open = not self._is_open
        self.btn_toggle.configure(text=self._fmt_title())
        if self._is_open:
            self.body.pack(fill="x")
        else:
            self.body.pack_forget()


class ScrollableSidePanel(tk.Frame):
    """Smooth vertically scrollable side container so resizing/shrinking the window never clips controls."""
    def __init__(self, parent: tk.Widget, bg: str = C_BG_PANEL):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview, width=10)
        self.inner = tk.Frame(self.canvas, bg=bg, padx=6, pady=6)

        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _ev) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, ev) -> None:
        self.canvas.itemconfigure(self._win_id, width=ev.width)

    def _bind_wheel(self, _ev) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_wheel(self, _ev) -> None:
        self.canvas.unbind_all("<MouseWheel>")

    def _on_mousewheel(self, ev) -> None:
        self.canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")


class LAKDesktopStudioApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("LAK Studio v2.0 — Phần Mềm Quét Rập 2D Xuất DWG / DXF (2000×1000 mm)")
        self.root.configure(bg=C_BG_ROOT)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w_win = min(max(1150, int(sw * 0.86)), 1680)
        h_win = min(max(700, int(sh * 0.85)), 980)
        x_pos = max(12, (sw - w_win) // 2)
        y_pos = max(12, (sh - h_win) // 2 - 15)
        self.root.geometry(f"{w_win}x{h_win}+{x_pos}+{y_pos}")
        # Flexible minimum window size so users can shrink the app comfortably!
        self.root.minsize(780, 520)

        # Core LAK Hardware/Simulation Engines
        self.cfg = LAKMachineConfig.load()
        self.gantry = LAKGantryController(self.cfg)
        self.scanner = LAKRealtimeScannerEngine(self.cfg, self.gantry)
        self.exporter = LAKCadExporter(self.cfg)
        self.camera_mgr = LAKLiveCameraManager(self.cfg, self.gantry, self.scanner)

        # Live Camera Dock UI State (ON/OFF Toggle + Fullscreen Cam Focus)
        self.cam_fullscreen_only = False
        self._live_cam_photo = None
        self._thumb_cam_photo = None
        self._cam_src_label_to_code = {
            "Tự động theo Chip (auto)": "auto",
            "Stream Bo RTSP/HTTP (rtsp_or_http)": "rtsp_or_http",
            "USB Webcam / OTG #0 (usb_uvc)": "usb_uvc",
            "Mô phỏng Quang học (sim)": "sim",
        }
        self._cam_src_code_to_label = {v: k for k, v in self._cam_src_label_to_code.items()}
        self.var_cam_source = tk.StringVar(
            value=self._cam_src_code_to_label.get(self.cfg.camera_source_mode, "Tự động theo Chip (auto)")
        )
        self.var_cam_url = tk.StringVar(value=self.cfg.get_effective_camera_url())
        self.var_cam_edge = tk.BooleanVar(value=self.cfg.camera_edge_overlay)
        self.var_cam_reticle = tk.BooleanVar(value=self.cfg.camera_reticle)
        self.var_cam_fliph = tk.BooleanVar(value=self.cfg.camera_flip_h)
        self.var_cam_flipv = tk.BooleanVar(value=self.cfg.camera_flip_v)

        # Chip Selector Mapping (`Raspberry Pi 3` vs `Rockchip Luckfox RV1106` vs `Raspberry Pi 4B`)
        self._chip_label_to_id: Dict[str, str] = {
            prof["display_name"]: cid for cid, prof in LAK_CHIP_PROFILES.items()
        }
        self._chip_id_to_label: Dict[str, str] = {
            cid: prof["display_name"] for cid, prof in LAK_CHIP_PROFILES.items()
        }
        self.var_chip = tk.StringVar(
            value=self._chip_id_to_label.get(self.cfg.controller_chip, "Raspberry Pi 3 (BCM2837)")
        )

        # Pane Visibility State (for 1-click collapse / focus mode)
        self.left_pane_visible = True
        self.right_pane_visible = True
        self._saved_left_width = 310
        self._saved_right_width = 370

        # Gantry Controls State
        self.jog_step_mm = tk.DoubleVar(value=10.0)
        self.jog_speed_var = tk.DoubleVar(value=self.cfg.default_jog_mm_s)
        self.override_var = tk.DoubleVar(value=100.0)
        self.key_jog_var = tk.BooleanVar(value=True)

        # Canvas Layer Toggles
        self.show_expected_var = tk.BooleanVar(value=True)
        self.show_envelope_var = tk.BooleanVar(value=True)
        self.show_raw_var = tk.BooleanVar(value=True)
        self.show_cad_var = tk.BooleanVar(value=True)
        self.show_virtual_var = tk.BooleanVar(value=True)

        # Envelope Setup Variables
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

        # 2D Bed Viewport Transform & Caliper Ruler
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

        self.root.after(180, self.zoom_fit_bed)
        self._push_setup_to_engine()
        self._ui_refresh_loop()

    # ==========================================================================
    # 1. STYLING & COMPACT WIDGET HELPERS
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

    def _make_card(self, parent: tk.Widget, title: str, badge_text: str = "") -> Tuple[tk.Frame, Optional[tk.Label]]:
        card = tk.Frame(parent, bg=C_BG_CARD, highlightbackground=C_BORDER, highlightthickness=1, padx=9, pady=7)
        hdr = tk.Frame(card, bg=C_BG_CARD)
        hdr.pack(fill="x", pady=(0, 5))
        tk.Label(hdr, text=title, bg=C_BG_CARD, fg="#d8e7ff", font=("Segoe UI", 9, "bold")).pack(side="left")
        badge = None
        if badge_text:
            badge = tk.Label(
                hdr, text=badge_text, bg="#1b2c47", fg="#93c5fd",
                font=("Segoe UI", 8, "bold"), padx=7, pady=1
            )
            badge.pack(side="right")
        tk.Frame(card, bg="#213554", height=1).pack(fill="x", pady=(0, 6))
        return card, badge

    def _make_btn(
        self, parent: tk.Widget, text: str, cmd, bg: str = "#1a2a44", fg: str = C_TXT_MAIN,
        font_sz: int = 9, bold: bool = True, padx: int = 8, pady: int = 4
    ) -> tk.Button:
        return tk.Button(
            parent, text=text, command=cmd, bg=bg, fg=fg,
            activebackground=C_CYAN_BTN, activeforeground="#ffffff",
            disabledforeground="#526582", relief="flat", bd=0,
            font=("Segoe UI", font_sz, "bold" if bold else "normal"),
            padx=padx, pady=pady, cursor="hand2",
            highlightbackground="#314b73", highlightthickness=1,
        )

    def _make_entry(self, parent: tk.Widget, var: tk.StringVar, width: int = 8) -> tk.Entry:
        return tk.Entry(
            parent, textvariable=var, width=width, bg=C_BG_INPUT, fg=C_TXT_MAIN,
            insertbackground=C_CYAN, relief="flat", font=("Consolas", 10),
            highlightbackground=C_BORDER, highlightcolor=C_CYAN, highlightthickness=1,
        )

    # ==========================================================================
    # 2. RESIZABLE & COLLAPSIBLE WORKBENCH LAYOUT
    # ==========================================================================
    def _build_layout(self) -> None:
        # ---------------- CLEAN SIMPLIFIED TOP BAR ----------------
        top = tk.Frame(self.root, bg="#101b2d", height=48, highlightbackground=C_BORDER, highlightthickness=1)
        top.pack(fill="x", side="top")

        brand = tk.Frame(top, bg="#101b2d")
        brand.pack(side="left", padx=10, pady=6)
        tk.Label(brand, text="LAK", bg="#0891b2", fg="#fff", font=("Segoe UI", 12, "bold"), padx=9, pady=2).pack(side="left", padx=(0, 8))
        tk.Label(brand, text="LAK STUDIO", bg="#101b2d", fg="#f8fbff", font=("Segoe UI", 11, "bold")).pack(side="left")

        self.lbl_machine_state = tk.Label(
            top, text="SẴN SÀNG", bg="#064e3b", fg="#34d399",
            font=("Segoe UI", 9, "bold"), padx=9, pady=2
        )
        self.lbl_machine_state.pack(side="left", padx=(8, 6))

        self.lbl_kw11_summary = tk.Label(
            top, text="KW11: OK", bg="#162338", fg="#93c5fd",
            font=("Consolas", 8, "bold"), padx=7, pady=3
        )
        self.lbl_kw11_summary.pack(side="left", padx=(0, 8))

        # Controller Chip Quick Selector (`Raspberry Pi 3` vs `Rockchip Luckfox RV1106`)
        chip_bar = tk.Frame(top, bg="#0a1220", padx=5, pady=2, highlightbackground=C_BORDER, highlightthickness=1)
        chip_bar.pack(side="left", padx=(0, 6))
        tk.Label(chip_bar, text="🖥 Chip:", bg="#0a1220", fg="#67e8f9", font=("Segoe UI", 8, "bold")).pack(side="left", padx=(2, 4))
        self.cb_top_chip = ttk.Combobox(
            chip_bar,
            textvariable=self.var_chip,
            state="readonly",
            width=24,
            values=list(self._chip_label_to_id.keys()),
        )
        self.cb_top_chip.pack(side="left", padx=2)
        self.cb_top_chip.bind("<<ComboboxSelected>>", self.on_select_chip)

        # Quick View Collapse / Expand Bar (Lets user shrink/expand panels with 1 click!)
        view_bar = tk.Frame(top, bg="#0a1220", padx=4, pady=2, highlightbackground=C_BORDER, highlightthickness=1)
        view_bar.pack(side="left", padx=6)
        tk.Label(view_bar, text="Bố cục:", bg="#0a1220", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(2, 4))

        self.btn_toggle_left = self._make_btn(view_bar, "◧ Cổng Trục", self.toggle_left_pane, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=7, pady=2)
        self.btn_toggle_left.pack(side="left", padx=2)

        self.btn_focus_canvas = self._make_btn(view_bar, "⛶ Mở Rộng Bàn Quét", self.toggle_focus_canvas, bg="#17253d", font_sz=8, padx=7, pady=2)
        self.btn_focus_canvas.pack(side="left", padx=2)

        self.btn_toggle_right = self._make_btn(view_bar, "◨ Quét & Xuất CAD", self.toggle_right_pane, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=7, pady=2)
        self.btn_toggle_right.pack(side="left", padx=2)

        # Right Quick Actions & E-STOP
        act = tk.Frame(top, bg="#101b2d")
        act.pack(side="right", padx=10)

        self.btn_estop = self._make_btn(act, "🛑 E-STOP", self.on_estop, bg="#dc2626", fg="#fff", font_sz=9, padx=11, pady=4)
        self.btn_estop.pack(side="right", padx=(6, 0))

        self.btn_reset_alarm = self._make_btn(act, "↺ Xóa Lỗi", self.on_reset_alarm, bg="#b45309", fg="#fff", font_sz=8)

        self._make_btn(act, "⚙ Cài Đặt", self.open_settings_dialog, bg="#17253d", font_sz=8).pack(side="right", padx=3)
        self.btn_led = self._make_btn(act, "💡 LED: TẮT", self.on_toggle_led, bg="#17253d", font_sz=8)
        self.btn_led.pack(side="right", padx=3)
        self.btn_live_cam = self._make_btn(
            act, "📷 Xem Cam: TẮT", self.on_toggle_live_camera,
            bg="#17253d", fg="#67e8f9", font_sz=9, padx=10, pady=4
        )
        self.btn_live_cam.pack(side="right", padx=4)

        # ---------------- DRAG-RESIZABLE 3-PANE WORKBENCH ----------------
        # Users can grab the vertical splitter bars (`sashwidth=7`) to stretch or shrink ANY pane freely!
        self.main_paned = tk.PanedWindow(
            self.root,
            orient="horizontal",
            bg=C_SASH,
            sashwidth=7,
            sashrelief="raised",
            sashpad=1,
            opaqueresize=True,
            bd=0,
        )
        self.main_paned.pack(fill="both", expand=True, padx=4, pady=4)

        self.left_scroll_pane = ScrollableSidePanel(self.main_paned, bg=C_BG_PANEL)
        self.center_pane = tk.Frame(self.main_paned, bg=C_BG_PANEL, highlightbackground=C_BORDER, highlightthickness=1)
        self.right_scroll_pane = ScrollableSidePanel(self.main_paned, bg=C_BG_PANEL)

        self.main_paned.add(self.left_scroll_pane, minsize=220, width=310, stretch="never")
        self.main_paned.add(self.center_pane, minsize=300, stretch="always")
        self.main_paned.add(self.right_scroll_pane, minsize=250, width=375, stretch="never")

        self._build_left_gantry_panel(self.left_scroll_pane.inner)
        self._build_center_bed_panel(self.center_pane)
        self._build_right_scan_panel(self.right_scroll_pane.inner)

    # --------------------------------------------------------------------------
    # PANE COLLAPSE / EXPAND / FOCUS HANDLERS
    # --------------------------------------------------------------------------
    def toggle_left_pane(self) -> None:
        if self.left_pane_visible:
            self._saved_left_width = max(240, self.left_scroll_pane.winfo_width())
            self.main_paned.forget(self.left_scroll_pane)
            self.left_pane_visible = False
        else:
            self.main_paned.add(
                self.left_scroll_pane, before=self.center_pane,
                minsize=220, width=self._saved_left_width, stretch="never"
            )
            self.left_pane_visible = True
        self._refresh_view_toggle_buttons()
        self.root.after(80, self.zoom_fit_bed)

    def toggle_right_pane(self) -> None:
        if self.right_pane_visible:
            self._saved_right_width = max(270, self.right_scroll_pane.winfo_width())
            self.main_paned.forget(self.right_scroll_pane)
            self.right_pane_visible = False
        else:
            self.main_paned.add(
                self.right_scroll_pane,
                minsize=250, width=self._saved_right_width, stretch="never"
            )
            self.right_pane_visible = True
        self._refresh_view_toggle_buttons()
        self.root.after(80, self.zoom_fit_bed)

    def toggle_focus_canvas(self) -> None:
        # If either side pane is open, collapse both to maximize 2D bed view; otherwise restore both!
        if self.left_pane_visible or self.right_pane_visible:
            if self.left_pane_visible:
                self._saved_left_width = max(240, self.left_scroll_pane.winfo_width())
                self.main_paned.forget(self.left_scroll_pane)
                self.left_pane_visible = False
            if self.right_pane_visible:
                self._saved_right_width = max(270, self.right_scroll_pane.winfo_width())
                self.main_paned.forget(self.right_scroll_pane)
                self.right_pane_visible = False
        else:
            self.main_paned.add(
                self.left_scroll_pane, before=self.center_pane,
                minsize=220, width=self._saved_left_width, stretch="never"
            )
            self.main_paned.add(
                self.right_scroll_pane,
                minsize=250, width=self._saved_right_width, stretch="never"
            )
            self.left_pane_visible = True
            self.right_pane_visible = True
        self._refresh_view_toggle_buttons()
        self.root.after(80, self.zoom_fit_bed)

    def _refresh_view_toggle_buttons(self) -> None:
        self.btn_toggle_left.configure(bg=C_CYAN_BTN if self.left_pane_visible else "#17253d")
        self.btn_toggle_right.configure(bg=C_CYAN_BTN if self.right_pane_visible else "#17253d")
        focus_on = (not self.left_pane_visible) and (not self.right_pane_visible)
        self.btn_focus_canvas.configure(
            text="⛶ Hiện Lại 2 Cột" if focus_on else "⛶ Mở Rộng Bàn Quét",
            bg=C_EMER_BTN if focus_on else "#17253d",
            fg="#ffffff" if focus_on else C_TXT_MAIN,
        )

    # --------------------------------------------------------------------------
    # LEFT PANEL: SIMPLIFIED GANTRY CONTROLLER + COLLAPSIBLE ADVANCED DRAWER
    # --------------------------------------------------------------------------
    def _build_left_gantry_panel(self, parent: tk.Frame) -> None:
        # 1. Clean DRO & Homing Card
        c_dro, self.badge_homed = self._make_card(parent, "🎛 TỌA ĐỘ CỔNG TRỤC", "Chưa Home")
        c_dro.pack(fill="x", pady=(0, 6))

        for axis_lbl, bg_tag, fg_tag, attr_w, attr_m in [
            ("X", "#1e3a8a", "#60a5fa", "lbl_wpos_x", "lbl_mpos_x"),
            ("Y", "#064e3b", "#34d399", "lbl_wpos_y", "lbl_mpos_y"),
        ]:
            row = tk.Frame(c_dro, bg="#09101c", padx=6, pady=4, highlightbackground="#1e314d", highlightthickness=1)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=axis_lbl, bg=bg_tag, fg=fg_tag, font=("Consolas", 12, "bold"), width=2).pack(side="left", padx=(0, 7))
            vbox = tk.Frame(row, bg="#09101c")
            vbox.pack(side="left", fill="x", expand=True)
            lw = tk.Label(vbox, text="   0.00 mm", bg="#09101c", fg="#f8fafc", font=("Consolas", 13, "bold"), anchor="w")
            lw.pack(fill="x")
            lm = tk.Label(vbox, text="Máy: 110.0 mm", bg="#09101c", fg=C_TXT_MUTED, font=("Consolas", 8), anchor="w")
            lm.pack(fill="x")
            setattr(self, attr_w, lw)
            setattr(self, attr_m, lm)
            self._make_btn(row, f"{axis_lbl}=0", lambda a=axis_lbl: self.gantry.set_work_zero(a), font_sz=8, padx=6, pady=2).pack(side="right")

        r1 = tk.Frame(c_dro, bg=C_BG_CARD)
        r1.pack(fill="x", pady=(5, 2))
        self._make_btn(r1, "📍 Đặt Gốc Rập (0,0)", lambda: self.gantry.set_work_zero("XY"), bg=C_BLUE_BTN, fg="#fff", font_sz=8).pack(side="left", fill="x", expand=True, padx=(0, 2))
        self._make_btn(r1, "🎯 Về Gốc (0,0)", lambda: self._safe_call(lambda: self.gantry.goto_async(0, 0, True)), font_sz=8).pack(side="left", fill="x", expand=True, padx=(2, 0))

        self._make_btn(
            c_dro, "🏠 HOME TOÀN MÁY (Tự Căn Vuông Góc Dual-Y)",
            lambda: self._safe_call(lambda: self.gantry.home_axes_async("ALL")),
            bg=C_CYAN_BTN, fg="#fff", font_sz=8, pady=5
        ).pack(fill="x", pady=(3, 0))

        # 2. Clean 8-Way Manual Jog Card
        c_jog, _ = self._make_card(parent, "🕹 DI CHUYỂN THỦ CÔNG (JOG)")
        c_jog.pack(fill="x", pady=(0, 6))

        s_row = tk.Frame(c_jog, bg=C_BG_CARD)
        s_row.pack(fill="x", pady=(0, 5))
        self.step_btns: List[Tuple[float, tk.Button]] = []
        for sv in (0.1, 1.0, 10.0, 50.0, 100.0):
            txt_s = f"{int(sv)}" if sv >= 1.0 else f"{sv}"
            b = self._make_btn(
                s_row, txt_s, lambda v=sv: self._select_jog_step(v),
                bg=C_CYAN_BTN if sv == 10.0 else "#0b1322", fg="#fff", font_sz=8, padx=4, pady=2
            )
            b.pack(side="left", fill="x", expand=True, padx=1)
            self.step_btns.append((sv, b))
        tk.Label(s_row, text="mm", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(3, 0))

        pad = tk.Frame(c_jog, bg=C_BG_CARD)
        pad.pack(fill="x")
        for ci in range(3):
            pad.grid_columnconfigure(ci, weight=1)
        for ri, ci, txt, sx, sy, bg_c in [
            (0, 0, "↖", -1,  1, "#101b2d"), (0, 1, "▲ Y+", 0, 1, "#182842"), (0, 2, "↗",  1,  1, "#101b2d"),
            (1, 0, "◀ X-", -1, 0, "#182842"), (1, 1, "■ DỪNG", 0, 0, "#581c28"), (1, 2, "▶ X+",  1, 0, "#182842"),
            (2, 0, "↙", -1, -1, "#101b2d"), (2, 1, "▼ Y-", 0, -1, "#182842"), (2, 2, "↘",  1, -1, "#101b2d"),
        ]:
            cmd = self.gantry.stop_jog_or_motion if (sx == 0 and sy == 0) else (lambda dx=sx, dy=sy: self.on_jog(dx, dy))
            self._make_btn(
                pad, txt, cmd, bg=bg_c, fg="#fca5a5" if (sx == 0 and sy == 0) else "#e2eeff", font_sz=9, pady=5
            ).grid(row=ri, column=ci, sticky="nsew", padx=2, pady=2)

        sp_row = tk.Frame(c_jog, bg=C_BG_CARD)
        sp_row.pack(fill="x", pady=(4, 2))
        tk.Label(sp_row, text="Tốc độ (mm/s):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Scale(
            sp_row, from_=10, to=150, orient="horizontal", variable=self.jog_speed_var,
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=145
        ).pack(side="right")

        hr_row = tk.Frame(c_jog, bg=C_BG_CARD)
        hr_row.pack(fill="x", pady=(3, 0))
        self._make_btn(hr_row, "⏸ Tạm Dừng", self.gantry.feed_hold, bg="#92400e", fg="#fff", font_sz=8).pack(side="left", fill="x", expand=True, padx=(0, 2))
        self._make_btn(hr_row, "▶ Tiếp Tục", self.on_resume, bg=C_EMER_BTN, fg="#fff", font_sz=8).pack(side="left", fill="x", expand=True, padx=(2, 0))

        # 3. Collapsible Advanced Gantry Drawer (Keeps main screen clean & simple!)
        adv = CollapsibleSection(parent, "Nâng cao (Đi tới X,Y • Khóa Step42 • MDI • Nhật ký)", initially_open=False)
        adv.pack(fill="x", pady=(0, 4))

        gt = tk.Frame(adv.body, bg=C_BG_CARD)
        gt.pack(fill="x", pady=2)
        self.var_goto_x = tk.StringVar(value="250")
        self.var_goto_y = tk.StringVar(value="600")
        tk.Label(gt, text="X:", bg=C_BG_CARD, fg=C_TXT_MUTED).pack(side="left")
        self._make_entry(gt, self.var_goto_x, width=5).pack(side="left", padx=2)
        tk.Label(gt, text="Y:", bg=C_BG_CARD, fg=C_TXT_MUTED).pack(side="left")
        self._make_entry(gt, self.var_goto_y, width=5).pack(side="left", padx=2)
        self._make_btn(gt, "Đi Tới", lambda: self.on_goto(False), bg=C_CYAN_BTN, fg="#fff", font_sz=8).pack(side="right")

        pk = tk.Frame(adv.body, bg=C_BG_CARD)
        pk.pack(fill="x", pady=3)
        self._make_btn(pk, "Giữa Bàn", lambda: self._safe_call(lambda: self.gantry.goto_async(425, 925, False)), font_sz=8).pack(side="left", fill="x", expand=True, padx=(0, 2))
        self._make_btn(pk, "Park Gỡ Rập", lambda: self._safe_call(lambda: self.gantry.goto_async(30, 1800, False)), font_sz=8).pack(side="left", fill="x", expand=True, padx=2)
        self.btn_motors = self._make_btn(pk, "🔒 Step42", self.on_toggle_motors, font_sz=8)
        self.btn_motors.pack(side="left", fill="x", expand=True, padx=(2, 0))

        ov_r = tk.Frame(adv.body, bg=C_BG_CARD)
        ov_r.pack(fill="x", pady=2)
        tk.Label(ov_r, text="Override (%):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Scale(
            ov_r, from_=25, to=200, resolution=5, orient="horizontal", variable=self.override_var,
            command=lambda v: self.gantry.set_feed_override(float(v)),
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=140
        ).pack(side="right")

        mdi_r = tk.Frame(adv.body, bg=C_BG_CARD)
        mdi_r.pack(fill="x", pady=3)
        self.var_mdi = tk.StringVar()
        e_mdi = self._make_entry(mdi_r, self.var_mdi, width=18)
        e_mdi.pack(side="left", fill="x", expand=True, padx=(0, 4))
        e_mdi.bind("<Return>", lambda _e: self.on_send_mdi())
        self._make_btn(mdi_r, "Gửi G-Code", self.on_send_mdi, bg=C_BLUE_BTN, fg="#fff", font_sz=8).pack(side="right")

        self.txt_console = tk.Text(
            adv.body, bg="#070c14", fg="#9fb4d4", font=("Consolas", 8),
            height=5, relief="flat", wrap="word", state="disabled",
            highlightbackground="#1a2942", highlightthickness=1
        )
        self.txt_console.pack(fill="x", pady=(2, 0))

    # --------------------------------------------------------------------------
    # CENTER PANEL: VERTICAL SPLIT -> [TOGGLEABLE LIVE CAMERA] + [2D BED VIEW]
    # --------------------------------------------------------------------------
    def _build_center_bed_panel(self, parent: tk.Frame) -> None:
        self.center_vpaned = tk.PanedWindow(
            parent,
            orient="vertical",
            bg=C_SASH,
            sashwidth=7,
            sashrelief="raised",
            opaqueresize=True,
            bd=0,
        )
        self.center_vpaned.pack(fill="both", expand=True)

        # ---- A. TOGGLEABLE LIVE CAMERA DOCK (Hidden when Xem Cam = OFF) ----
        self.live_cam_dock = tk.Frame(self.center_vpaned, bg="#0b1320", highlightbackground=C_CYAN, highlightthickness=1)

        cam_tb1 = tk.Frame(self.live_cam_dock, bg="#122138", padx=8, pady=4)
        cam_tb1.pack(fill="x")
        tk.Label(cam_tb1, text="📷 XEM CAMERA ĐẦU QUÉT", bg="#122138", fg="#67e8f9", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        self.lbl_live_cam_badge = tk.Label(
            cam_tb1, text="ĐANG KẾT NỐI...", bg="#064e3b", fg="#34d399",
            font=("Consolas", 8, "bold"), padx=7, pady=1
        )
        self.lbl_live_cam_badge.pack(side="left", padx=(0, 6))

        self._make_btn(cam_tb1, "✕ Tắt Cam", lambda: self.set_live_camera_view(False), bg="#7f1d1d", fg="#fca5a5", font_sz=8, padx=8, pady=2).pack(side="right", padx=(4, 0))
        self.btn_cam_full = self._make_btn(cam_tb1, "⛶ Toàn Khung Cam", self.toggle_cam_fullscreen_only, bg="#1e3a8a", fg="#fff", font_sz=8, padx=8, pady=2)
        self.btn_cam_full.pack(side="right", padx=3)
        self._make_btn(cam_tb1, "📸 Chụp Ảnh", self.on_capture_cam_snapshot, bg=C_EMER_BTN, fg="#fff", font_sz=8, padx=8, pady=2).pack(side="right", padx=3)

        cam_tb2 = tk.Frame(self.live_cam_dock, bg="#0e192b", padx=8, pady=3)
        cam_tb2.pack(fill="x")
        tk.Label(cam_tb2, text="Nguồn:", bg="#0e192b", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        cb_csrc = ttk.Combobox(
            cam_tb2, textvariable=self.var_cam_source, state="readonly", width=25,
            values=list(self._cam_src_label_to_code.keys())
        )
        cb_csrc.pack(side="left", padx=(3, 6))
        cb_csrc.bind("<<ComboboxSelected>>", self.on_apply_cam_options)

        tk.Label(cam_tb2, text="Stream/IP:", bg="#0e192b", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        e_curl = self._make_entry(cam_tb2, self.var_cam_url, width=26)
        e_curl.pack(side="left", padx=3)
        e_curl.bind("<Return>", self.on_apply_cam_options)
        self._make_btn(cam_tb2, "↻ Kết Nối", self.on_reconnect_cam, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=7, pady=1).pack(side="left", padx=(2, 8))

        for txt_ck, var_ck in [
            ("Viền Dò Biên", self.var_cam_edge),
            ("Thước Tâm mm", self.var_cam_reticle),
            ("Lật Ngang", self.var_cam_fliph),
            ("Lật Dọc", self.var_cam_flipv),
        ]:
            tk.Checkbutton(
                cam_tb2, text=txt_ck, variable=var_ck, command=self.on_apply_cam_options,
                bg="#0e192b", fg=C_TXT_MUTED, selectcolor=C_BG_INPUT, activebackground="#0e192b", font=("Segoe UI", 8)
            ).pack(side="left", padx=3)

        self.live_cam_canvas = tk.Canvas(self.live_cam_dock, bg="#05080f", highlightthickness=0, height=270)
        self.live_cam_canvas.pack(fill="both", expand=True)

        # ---- B. 2D BED WORKSPACE PANEL ----
        self.bed_panel_frame = tk.Frame(self.center_vpaned, bg=C_BG_PANEL)
        self.center_vpaned.add(self.bed_panel_frame, minsize=200, stretch="always")

        tb = tk.Frame(self.bed_panel_frame, bg="#131f33", padx=8, pady=5)
        tb.pack(fill="x")

        tk.Label(tb, text="🗺 BÀN QUÉT 2000×1000 mm", bg="#131f33", fg="#e2eeff", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self._make_btn(tb, "Fit Bàn", self.zoom_fit_bed, font_sz=8, padx=7, pady=2).pack(side="left", padx=2)
        self._make_btn(tb, "Fit Rập", self.zoom_fit_envelope, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=7, pady=2).pack(side="left", padx=2)
        self._make_btn(tb, "🔍+", lambda: self._zoom_center(1.25), font_sz=8, padx=6, pady=2).pack(side="left", padx=2)
        self._make_btn(tb, "🔍−", lambda: self._zoom_center(0.80), font_sz=8, padx=6, pady=2).pack(side="left", padx=2)
        self.btn_measure = self._make_btn(tb, "📏 Thước Đo", self.toggle_measure_tool, font_sz=8, padx=7, pady=2)
        self.btn_measure.pack(side="left", padx=4)

        # Compact Layer Checkboxes on right of toolbar
        for txt_l, var_l in [("Khung Bao", self.show_envelope_var), ("Điểm Quét", self.show_raw_var), ("Biên CAD", self.show_cad_var)]:
            tk.Checkbutton(
                tb, text=txt_l, variable=var_l, bg="#131f33", fg=C_TXT_MUTED,
                selectcolor=C_BG_INPUT, activebackground="#131f33", font=("Segoe UI", 8)
            ).pack(side="right", padx=3)

        self.bed_canvas = tk.Canvas(self.bed_panel_frame, bg="#070c14", highlightthickness=0, cursor="fleur")
        self.bed_canvas.pack(fill="both", expand=True)

        self.lbl_canvas_footer = tk.Label(
            self.bed_panel_frame,
            text="Bấm '📷 Xem Cam' trên thanh đầu trang để Bật/Tắt hình camera trực tiếp • Lăn chuột: Thu/Phóng • Nhấp đúp: Chạy Gantry tới điểm chọn",
            bg="#0b1322", fg="#8aa4c7", font=("Segoe UI", 8), anchor="w", padx=8, pady=3
        )
        self.lbl_canvas_footer.pack(fill="x", side="bottom")

    # --------------------------------------------------------------------------
    # RIGHT PANEL: SIMPLE 3-STEP FLOW (1. KHỔ RẬP -> 2. QUÉT & DUYỆT -> 3. XUẤT CAD)
    # --------------------------------------------------------------------------
    def _build_right_scan_panel(self, parent: tk.Frame) -> None:
        # ---- BƯỚC 1: NHẬP KHỔ RẬP & BẮT ĐẦU QUÉT ----
        c1, self.badge_env_fit = self._make_card(parent, "1️⃣ NHẬP KHỔ RẬP & QUÉT", "✓ Hợp Lệ")
        c1.pack(fill="x", pady=(0, 6))

        r_code = tk.Frame(c1, bg=C_BG_CARD)
        r_code.pack(fill="x", pady=2)
        tk.Label(r_code, text="Mã Rập:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(r_code, self.var_code, width=14).pack(side="left", padx=(4, 8))
        cb_mat = ttk.Combobox(
            r_code, textvariable=self.var_material, state="readonly", width=16,
            values=["Dập Gỗ 2D (wood)", "Nhựa Trắng/Mica (plastic_light)", "Nhựa Tối Màu (plastic_dark)", "Tự Động (auto)"]
        )
        cb_mat.pack(side="left", fill="x", expand=True)
        cb_mat.bind("<<ComboboxSelected>>", lambda _e: self._push_setup_to_engine())

        # Primary input: Expected Width W x Length H
        r_wh = tk.Frame(c1, bg=C_BG_CARD)
        r_wh.pack(fill="x", pady=3)
        tk.Label(r_wh, text="Khổ Rập (Rộng × Dài mm):", bg=C_BG_CARD, fg="#fbbf24", font=("Segoe UI", 8, "bold")).pack(side="left")
        self._make_entry(r_wh, self.var_exp_h, width=7).pack(side="right", padx=2)
        tk.Label(r_wh, text="×", bg=C_BG_CARD, fg=C_TXT_MUTED).pack(side="right")
        self._make_entry(r_wh, self.var_exp_w, width=7).pack(side="right", padx=2)

        q_row = tk.Frame(c1, bg=C_BG_CARD)
        q_row.pack(fill="x", pady=(0, 4))
        tk.Label(q_row, text="Chọn nhanh:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        for qw, qh in [(250, 400), (360, 1150), (550, 1450), (680, 1620)]:
            self._make_btn(q_row, f"{qw}×{qh}", lambda w=qw, h=qh: self._apply_quick_size(w, h), font_sz=8, padx=5, pady=1).pack(side="left", padx=2)

        # Clean 2-Line Envelope Prediction Summary
        pred_box = tk.Frame(c1, bg="#09111e", padx=7, pady=5, highlightbackground="#203656", highlightthickness=1)
        pred_box.pack(fill="x", pady=2)
        self.lbl_pred_env = tk.Label(pred_box, text="Bao dự đoán: --", bg="#09111e", fg="#38bdf8", font=("Consolas", 8, "bold"), anchor="w")
        self.lbl_pred_env.pack(fill="x")
        self.lbl_pred_eta = tk.Label(pred_box, text="Thời gian ước tính: --", bg="#09111e", fg=C_TXT_MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_pred_eta.pack(fill="x")

        # Collapsible Secondary Scan Setup Options (Origin X0/Y0, Margin, Mode, Preset)
        opt_sec = CollapsibleSection(c1, "Tùy chọn vị trí đặt rập, lề bao & chế độ quét", initially_open=False)
        opt_sec.pack(fill="x", pady=(4, 4))

        or_r = tk.Frame(opt_sec.body, bg=C_BG_CARD)
        or_r.pack(fill="x", pady=2)
        tk.Label(or_r, text="Gốc đặt X0, Y0:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(or_r, self.var_orig_x, width=5).pack(side="left", padx=2)
        self._make_entry(or_r, self.var_orig_y, width=5).pack(side="left", padx=2)
        self._make_btn(or_r, "📍 Lấy Pos", self.on_use_current_pos_origin, font_sz=8, padx=5, pady=1).pack(side="right")

        mg_r = tk.Frame(opt_sec.body, bg=C_BG_CARD)
        mg_r.pack(fill="x", pady=2)
        tk.Label(mg_r, text="Lề (mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(mg_r, self.var_margin, width=4).pack(side="left", padx=(3, 8))
        tk.Label(mg_r, text="Dày:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(mg_r, self.var_thickness, width=4).pack(side="left", padx=3)
        tk.Checkbutton(
            mg_r, text="Quét lỗ trong", variable=self.var_inner_holes, command=self._push_setup_to_engine,
            bg=C_BG_CARD, fg=C_TXT_MUTED, selectcolor=C_BG_INPUT, activebackground=C_BG_CARD, font=("Segoe UI", 8)
        ).pack(side="right")

        md_r = tk.Frame(opt_sec.body, bg=C_BG_CARD)
        md_r.pack(fill="x", pady=2)
        cb_m = ttk.Combobox(
            md_r, textvariable=self.var_scan_mode, state="readonly", width=15,
            values=["Bám Biên 360° (contour_follow)", "Quét Lưới ROI (raster_roi)"]
        )
        cb_m.pack(side="left", fill="x", expand=True, padx=(0, 4))
        cb_m.bind("<<ComboboxSelected>>", lambda _e: self._push_setup_to_engine())

        cb_p = ttk.Combobox(
            md_r, textvariable=self.var_sim_preset, state="readonly", width=17,
            values=[
                "Rập Thân Gỗ Cong + 2 Lỗ (bodice_wood)",
                "Rập Chân Ghế MDF + Lỗ Mộng (chair_leg_mdf)",
                "Rập Nhựa PVC Bất Đối Xứng (shoe_sole_pvc)",
                "Tấm Chuẩn Bo Góc + 4 Lỗ (rect_plate)",
            ]
        )
        cb_p.pack(side="left", fill="x", expand=True)
        cb_p.bind("<<ComboboxSelected>>", lambda _e: self._push_setup_to_engine())

        # Primary Scan Action Buttons
        act1 = tk.Frame(c1, bg=C_BG_CARD)
        act1.pack(fill="x", pady=(4, 0))
        self._make_btn(act1, "🔲 Dạo Khung", self.on_dry_run_envelope, font_sz=8).pack(side="left", padx=(0, 4))
        self.btn_start_scan = self._make_btn(act1, "▶ BẮT ĐẦU QUÉT REALTIME", self.on_start_scan, bg=C_EMER_BTN, fg="#fff", font_sz=9, pady=6)
        self.btn_start_scan.pack(side="left", fill="x", expand=True)
        self.btn_abort_scan = self._make_btn(act1, "⏹ Dừng Quét", self.on_abort_scan, bg="#dc2626", fg="#fff", font_sz=9, pady=6)

        # ---- BƯỚC 2: KIỂM TRA REALTIME & DUYỆT CHECK OKEI ----
        c2, self.badge_approval = self._make_card(parent, "2️⃣ KIỂM TRA BIÊN DẠNG & CHECK OKEI", "Chờ Quét")
        c2.pack(fill="x", pady=(0, 6))

        self.prog_bar = ttk.Progressbar(c2, orient="horizontal", mode="determinate", maximum=100.0, style="Lak.Horizontal.TProgressbar")
        self.prog_bar.pack(fill="x", pady=(0, 3))
        self.lbl_scan_status = tk.Label(c2, text="Sẵn sàng quét (0%)", bg=C_BG_CARD, fg="#67e8f9", font=("Segoe UI", 8, "bold"), anchor="w", wraplength=330, justify="left")
        self.lbl_scan_status.pack(fill="x", pady=(0, 5))

        m_box = tk.Frame(c2, bg="#09111e", padx=7, pady=5, highlightbackground="#1e3250", highlightthickness=1)
        m_box.pack(fill="x")
        self.lbl_meas_bbox = tk.Label(m_box, text="Thực đo: -- × -- mm", bg="#09111e", fg="#f8fafc", font=("Consolas", 9, "bold"), anchor="w")
        self.lbl_meas_bbox.pack(fill="x")
        self.lbl_meas_delta = tk.Label(m_box, text="So với khổ nhập: --", bg="#09111e", fg="#38bdf8", font=("Consolas", 8), anchor="w")
        self.lbl_meas_delta.pack(fill="x")
        self.lbl_meas_area = tk.Label(m_box, text="Chu vi & Diện tích: --", bg="#09111e", fg="#a7f3d0", font=("Consolas", 8), anchor="w")
        self.lbl_meas_area.pack(fill="x")

        # Collapsible Live Camera & Smoothing Drawer (can be hidden/expanded freely!)
        self.cam_sec = CollapsibleSection(c2, f"Khung nhìn {self.cfg.camera_model} & Làm trơn biên", initially_open=True)
        self.cam_sec.pack(fill="x", pady=(5, 4))

        cam_r = tk.Frame(self.cam_sec.body, bg=C_BG_CARD)
        cam_r.pack(fill="x")
        self.cam_canvas = tk.Canvas(
            cam_r, width=148, height=102, bg="#070d16",
            highlightbackground="#274066", highlightthickness=1, cursor="hand2"
        )
        self.cam_canvas.pack(side="left", padx=(0, 7))
        self.cam_canvas.bind("<Button-1>", lambda _e: self.on_toggle_live_camera())
        c_inf = tk.Frame(cam_r, bg=C_BG_CARD)
        c_inf.pack(side="left", fill="both", expand=True)
        self.btn_side_cam_toggle = self._make_btn(
            c_inf, "📷 Mở Xem Cam", self.on_toggle_live_camera,
            bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=6, pady=2
        )
        self.btn_side_cam_toggle.pack(fill="x", pady=(0, 3))
        self.lbl_cam_info = tk.Label(c_inf, text="Cam đang TẮT\nCách mép: -- mm", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Consolas", 8), justify="left", anchor="w")
        self.lbl_cam_info.pack(fill="x")
        tk.Label(c_inf, text="Làm trơn biên (RDP mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(4, 0))
        tk.Scale(
            c_inf, from_=0.05, to=1.50, resolution=0.05, orient="horizontal", variable=self.var_epsilon,
            command=lambda v: self.scanner.set_smoothing_epsilon(float(v)),
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=140
        ).pack(anchor="w")

        self.holes_frame = tk.Frame(self.cam_sec.body, bg=C_BG_CARD)
        self.holes_frame.pack(fill="x", pady=(3, 0))

        # Big Check-OK Approval Button
        ap_row = tk.Frame(c2, bg=C_BG_CARD)
        ap_row.pack(fill="x", pady=(4, 0))
        self.btn_approve = self._make_btn(
            ap_row, "✓ XÁC NHẬN BIÊN DẠNG OKEI", self.on_toggle_approve,
            bg="#1e293b", fg="#fde68a", font_sz=9, pady=7
        )
        self.btn_approve.configure(state="disabled")
        self.btn_approve.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._make_btn(ap_row, "↺ Quét Lại", self.scanner.clear_scan, font_sz=8, pady=7).pack(side="right")

        # ---- BƯỚC 3: XUẤT BẢN VẼ DWG / DXF TỈ LỆ 1:1 ----
        c3, _ = self._make_card(parent, "3️⃣ XUẤT FILE BẢN VẼ 1:1 (SAU KHI CHECK OKEI)")
        c3.pack(fill="x")

        opt_e = tk.Frame(c3, bg=C_BG_CARD)
        opt_e.pack(fill="x", pady=(0, 4))
        tk.Checkbutton(
            opt_e, text="Đưa góc rập về (0,0)", variable=self.var_norm_origin,
            bg=C_BG_CARD, fg=C_TXT_MUTED, selectcolor=C_BG_INPUT, activebackground=C_BG_CARD, font=("Segoe UI", 8)
        ).pack(side="left")
        tk.Checkbutton(
            opt_e, text="Kèm khung kích thước", variable=self.var_inc_bbox,
            bg=C_BG_CARD, fg=C_TXT_MUTED, selectcolor=C_BG_INPUT, activebackground=C_BG_CARD, font=("Segoe UI", 8)
        ).pack(side="right")

        exp_r = tk.Frame(c3, bg=C_BG_CARD)
        exp_r.pack(fill="x", pady=(0, 4))
        self.btn_export_dxf = self._make_btn(
            exp_r, "📐 XUẤT DXF (1:1)", lambda: self.on_export_cad("dxf"),
            bg="#0284c7", fg="#fff", font_sz=9, pady=7
        )
        self.btn_export_dxf.configure(state="disabled")
        self.btn_export_dxf.pack(side="left", fill="x", expand=True, padx=(0, 3))

        self.btn_export_dwg = self._make_btn(
            exp_r, "🏗 XUẤT DWG (1:1)", lambda: self.on_export_cad("dwg"),
            bg=C_PURPLE, fg="#fff", font_sz=9, pady=7
        )
        self.btn_export_dwg.configure(state="disabled")
        self.btn_export_dwg.pack(side="left", fill="x", expand=True, padx=(3, 0))

        self._make_btn(
            c3, "📂 Mở Thư Mục Chứa File (lak_exports/)", self.open_exports_folder,
            bg="#101b2d", fg=C_CYAN, font_sz=8, pady=4
        ).pack(fill="x")

    # ==========================================================================
    # 3. EVENTS & ACTIONS
    # ==========================================================================
    def _bind_events(self) -> None:
        for vs in (self.var_code, self.var_thickness, self.var_orig_x, self.var_orig_y, self.var_exp_w, self.var_exp_h, self.var_margin):
            vs.trace_add("write", lambda *_: self._push_setup_to_engine())

        self.bed_canvas.bind("<MouseWheel>", self._on_canvas_wheel)
        self.bed_canvas.bind("<Button-4>", lambda e: self._zoom_at(e.x, e.y, 1.15))
        self.bed_canvas.bind("<Button-5>", lambda e: self._zoom_at(e.x, e.y, 1.0 / 1.15))
        self.bed_canvas.bind("<ButtonPress-1>", self._on_canvas_down)
        self.bed_canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.bed_canvas.bind("<ButtonRelease-1>", lambda _e: setattr(self, "_drag_origin", None))
        self.bed_canvas.bind("<Motion>", self._on_canvas_hover)
        self.bed_canvas.bind("<Double-Button-1>", self._on_canvas_dblclick)

        self.root.bind("<Up>", lambda e: self._on_key_jog(e, 0, 1))
        self.root.bind("<Down>", lambda e: self._on_key_jog(e, 0, -1))
        self.root.bind("<Left>", lambda e: self._on_key_jog(e, -1, 0))
        self.root.bind("<Right>", lambda e: self._on_key_jog(e, 1, 0))
        self.root.bind("<Escape>", lambda _e: self.gantry.stop_jog_or_motion())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_window)

    def _on_close_window(self) -> None:
        try:
            self.camera_mgr.set_enabled(False)
        except Exception:
            pass
        self.root.destroy()

    # --------------------------------------------------------------------------
    # LIVE CAMERA ON / OFF & FULLSCREEN HANDLERS
    # --------------------------------------------------------------------------
    def on_toggle_live_camera(self) -> None:
        self.set_live_camera_view(not self.camera_mgr.enabled)

    def set_live_camera_view(self, turn_on: bool) -> None:
        if turn_on:
            self.var_cam_url.set(self.cfg.get_effective_camera_url())
            self.camera_mgr.set_enabled(True)
            panes = list(self.center_vpaned.panes())
            if str(self.live_cam_dock) not in panes:
                total_h = max(460, self.center_pane.winfo_height())
                cam_h = max(250, int(total_h * 0.50))
                if str(self.bed_panel_frame) in panes:
                    self.center_vpaned.add(self.live_cam_dock, before=self.bed_panel_frame, minsize=180, height=cam_h, stretch="always")
                else:
                    self.center_vpaned.add(self.live_cam_dock, minsize=180, height=cam_h, stretch="always")
            self.root.after(90, self.zoom_fit_bed)
        else:
            self.camera_mgr.set_enabled(False)
            self.cam_fullscreen_only = False
            panes = list(self.center_vpaned.panes())
            if str(self.live_cam_dock) in panes:
                self.center_vpaned.forget(self.live_cam_dock)
            if str(self.bed_panel_frame) not in list(self.center_vpaned.panes()):
                self.center_vpaned.add(self.bed_panel_frame, minsize=200, stretch="always")
            self.btn_cam_full.configure(text="⛶ Toàn Khung Cam", bg="#1e3a8a")
            self.root.after(90, self.zoom_fit_bed)
        self._refresh_cam_toggle_buttons()

    def toggle_cam_fullscreen_only(self) -> None:
        if not self.camera_mgr.enabled:
            self.set_live_camera_view(True)
        self.cam_fullscreen_only = not self.cam_fullscreen_only
        panes = list(self.center_vpaned.panes())
        if self.cam_fullscreen_only:
            if str(self.bed_panel_frame) in panes:
                self.center_vpaned.forget(self.bed_panel_frame)
            self.btn_cam_full.configure(text="🗺 Hiện Kèm Bàn Máy", bg=C_EMER_BTN)
        else:
            if str(self.bed_panel_frame) not in panes:
                self.center_vpaned.add(self.bed_panel_frame, minsize=180, stretch="always")
            self.btn_cam_full.configure(text="⛶ Toàn Khung Cam", bg="#1e3a8a")
            self.root.after(90, self.zoom_fit_bed)

    def _refresh_cam_toggle_buttons(self) -> None:
        is_on = self.camera_mgr.enabled
        self.btn_live_cam.configure(
            text="📷 Xem Cam: ĐANG MỞ" if is_on else "📷 Xem Cam: TẮT",
            bg=C_EMER_BTN if is_on else "#17253d",
            fg="#ffffff" if is_on else "#67e8f9",
        )
        self.btn_side_cam_toggle.configure(
            text="✕ Tắt Xem Cam" if is_on else "📷 Mở Xem Cam",
            bg="#7f1d1d" if is_on else C_CYAN_BTN,
            fg="#fca5a5" if is_on else "#ffffff",
        )

    def on_apply_cam_options(self, _ev=None) -> None:
        src_code = self._cam_src_label_to_code.get(self.var_cam_source.get(), "auto")
        raw_url = self.var_cam_url.get().strip()
        default_auto = (
            f"rtsp://{self.cfg.board_ip}/live/0"
            if self.cfg.controller_chip == "luckfox_rv1106"
            else f"http://{self.cfg.board_ip}:{self.cfg.board_port}/snapshot.jpg"
        )
        custom_url = "" if raw_url == default_auto else raw_url
        self.camera_mgr.update_camera_options(
            source_mode=src_code,
            camera_url=custom_url,
            show_edge_overlay=self.var_cam_edge.get(),
            show_reticle=self.var_cam_reticle.get(),
            flip_h=self.var_cam_fliph.get(),
            flip_v=self.var_cam_flipv.get(),
        )

    def on_reconnect_cam(self) -> None:
        self.on_apply_cam_options()
        self.camera_mgr.reconnect()

    def on_capture_cam_snapshot(self) -> None:
        try:
            saved = self.camera_mgr.save_snapshot_png()
            messagebox.showinfo("Đã Chụp Ảnh Camera", f"Đã lưu ảnh kiểm tra camera tại:\n{saved}")
        except Exception as exc:
            messagebox.showwarning("Chụp Ảnh Camera", str(exc))

    def _on_key_jog(self, _ev, sx: int, sy: int) -> None:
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
            messagebox.showwarning("LAK Studio", str(exc))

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
            self.gantry.goto_async(float(self.var_goto_x.get()), float(self.var_goto_y.get()), use_work, self.jog_speed_var.get())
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

    def on_select_chip(self, _ev=None) -> None:
        chip_id = self._chip_label_to_id.get(self.var_chip.get(), "raspberry_pi_3")
        try:
            prof = self.gantry.switch_controller_chip(chip_id)
            self.cam_sec._title = f"Khung nhìn {prof['camera_model']} & Làm trơn biên"
            self.cam_sec.btn_toggle.configure(text=self.cam_sec._fmt_title())
            self.var_cam_url.set(self.cfg.get_effective_camera_url())
            if self.camera_mgr.enabled:
                self.camera_mgr.reconnect()
            self._push_setup_to_engine()
        except Exception as exc:
            self.var_chip.set(self._chip_id_to_label.get(self.cfg.controller_chip, "Raspberry Pi 3 (BCM2837)"))
            messagebox.showwarning("Chọn Chip Điều Khiển", str(exc))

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
    def _extract_code(val: str, default: str) -> str:
        if "(" in val and ")" in val:
            return val.split("(")[-1].split(")")[0].strip()
        return default

    def _push_setup_to_engine(self) -> None:
        try:
            self.scanner.update_setup({
                "pattern_code": self.var_code.get().strip() or "LAK-RAP-01",
                "material": self._extract_code(self.var_material.get(), "wood"),
                "thickness_mm": max(0.5, float(self.var_thickness.get() or 8.0)),
                "origin_x_mm": float(self.var_orig_x.get() or 0.0),
                "origin_y_mm": float(self.var_orig_y.get() or 0.0),
                "expected_width_x_mm": max(20.0, float(self.var_exp_w.get() or 100.0)),
                "expected_length_y_mm": max(20.0, float(self.var_exp_h.get() or 100.0)),
                "margin_mm": max(0.0, float(self.var_margin.get() or 20.0)),
                "scan_mode": self._extract_code(self.var_scan_mode.get(), "contour_follow"),
                "detect_inner_holes": bool(self.var_inner_holes.get()),
                "sim_shape_preset": self._extract_code(self.var_sim_preset.get(), "bodice_wood"),
            })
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
        eb = self.scanner.setup.predict_envelope(self.cfg)["scan_envelope_mm"]
        self._safe_call(lambda: self.gantry.dry_run_envelope_async(
            eb["clamped_x_min"], eb["clamped_y_min"], eb["clamped_x_max"], eb["clamped_y_max"]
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
            messagebox.showwarning("Chưa Duyệt Check-OK", "Hãy kiểm tra biên dạng và bấm '✓ XÁC NHẬN BIÊN DẠNG OKEI' trước khi xuất file!")
            return
        code_clean = "".join(c if (c.isalnum() or c in "-_") else "_" for c in self.scanner.setup.pattern_code)
        if not code_clean.upper().startswith("LAK"):
            code_clean = f"LAK_{code_clean}"

        save_path = filedialog.asksaveasfilename(
            parent=self.root,
            title=f"Lưu Bản Vẽ LAK 1:1 ({fmt.upper()})",
            initialdir=LAK_EXPORT_DIR,
            initialfile=f"{code_clean}_1to1.{fmt}",
            defaultextension=f".{fmt}",
            filetypes=[(f"AutoCAD 1:1 {fmt.upper()}", f"*.{fmt}"), ("Tất cả file", "*.*")],
        )
        if not save_path:
            return

        res = self.exporter.export_cad(
            fmt=fmt,
            cad_geom=self.scanner.get_processed_cad_geometry(),
            setup=self.scanner.setup,
            normalize_origin=self.var_norm_origin.get(),
            include_bbox_dim=self.var_inc_bbox.get(),
            custom_filename=os.path.splitext(os.path.basename(save_path))[0],
        )
        src_file = res.get("filepath") or res.get("fallback_dxf_filepath")
        if src_file and os.path.exists(src_file):
            target_final = save_path
            if res.get("format") == "DWG_CONVERTER_MISSING" and save_path.lower().endswith(".dwg"):
                target_final = os.path.splitext(save_path)[0] + ".dxf"
            if os.path.abspath(src_file) != os.path.abspath(target_final):
                shutil.copy2(src_file, target_final)
            if res.get("ok"):
                messagebox.showinfo("Xuất Bản Vẽ LAK 1:1", f"Đã lưu thành công:\n{target_final}")
            else:
                messagebox.showinfo(
                    "Đã Lưu AutoCAD R2010 DXF 1:1",
                    f"Máy chưa cài bộ chuyển nhị phân ODA/LibreDWG nên đã lưu bản AutoCAD R2010 1:1 (mở trực tiếp trong AutoCAD):\n{target_final}"
                )

    def open_exports_folder(self) -> None:
        os.makedirs(LAK_EXPORT_DIR, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(LAK_EXPORT_DIR)

    # ==========================================================================
    # 4. 2D CANVAS ZOOM / PAN / MEASURE
    # ==========================================================================
    def world_to_screen(self, x_mm: float, y_mm: float) -> Tuple[float, float]:
        h_c = max(180, self.bed_canvas.winfo_height())
        return (self.v_off_x + x_mm * self.v_scale, h_c - self.v_off_y - y_mm * self.v_scale)

    def screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        h_c = max(180, self.bed_canvas.winfo_height())
        return ((sx - self.v_off_x) / self.v_scale, (h_c - self.v_off_y - sy) / self.v_scale)

    def zoom_fit_bed(self) -> None:
        w_c = max(240, self.bed_canvas.winfo_width())
        h_c = max(240, self.bed_canvas.winfo_height())
        pad = 38.0
        self.v_scale = min((w_c - 2 * pad) / self.cfg.max_travel_x_mm, (h_c - 2 * pad) / self.cfg.max_travel_y_mm)
        self.v_off_x = 0.5 * (w_c - self.cfg.max_travel_x_mm * self.v_scale)
        self.v_off_y = 0.5 * (h_c - self.cfg.max_travel_y_mm * self.v_scale)

    def zoom_fit_envelope(self) -> None:
        eb = self.scanner.setup.predict_envelope(self.cfg)["scan_envelope_mm"]
        w_c = max(240, self.bed_canvas.winfo_width())
        h_c = max(240, self.bed_canvas.winfo_height())
        pad = 44.0
        ew = max(80.0, eb["width_x"])
        eh = max(80.0, eb["length_y"])
        self.v_scale = min((w_c - 2 * pad) / ew, (h_c - 2 * pad) / eh)
        self.v_off_x = 0.5 * (w_c - (eb["x_min"] + eb["x_max"]) * self.v_scale)
        self.v_off_y = 0.5 * (h_c - (eb["y_min"] + eb["y_max"]) * self.v_scale)

    def _zoom_center(self, factor: float) -> None:
        cx = 0.5 * max(240, self.bed_canvas.winfo_width())
        cy = 0.5 * max(240, self.bed_canvas.winfo_height())
        self._zoom_at(cx, cy, factor)

    def toggle_measure_tool(self) -> None:
        self.measure_active = not self.measure_active
        self.measure_pts = []
        self.btn_measure.configure(bg=C_CYAN_BTN if self.measure_active else "#1a2a44")

    def _on_canvas_wheel(self, event) -> None:
        self._zoom_at(event.x, event.y, 1.15 if event.delta > 0 else (1.0 / 1.15))

    def _zoom_at(self, sx: float, sy: float, factor: float) -> None:
        wx, wy = self.screen_to_world(sx, sy)
        self.v_scale = max(0.12, min(5.0, self.v_scale * factor))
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
        self.v_off_x += event.x - self._drag_origin[0]
        self.v_off_y -= event.y - self._drag_origin[1]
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
    # 5. REALTIME 25 FPS REFRESH LOOP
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

        st = g["state"]
        st_map = {
            "IDLE": ("SẴN SÀNG", "#064e3b", "#34d399"),
            "SCANNING": ("ĐANG QUÉT", "#164e63", "#67e8f9"),
            "HOMING": ("ĐANG HOME", "#164e63", "#67e8f9"),
            "JOG": ("ĐANG JOG", "#164e63", "#67e8f9"),
            "RUN": ("ĐANG CHẠY", "#164e63", "#67e8f9"),
            "HOLD": ("TẠM DỪNG", "#78350f", "#fcd34d"),
            "ALARM": ("BÁO ĐỘNG", "#7f1d1d", "#fca5a5"),
        }
        txt_s, bg_s, fg_s = st_map.get(st, (st, "#164e63", "#67e8f9"))
        self.lbl_machine_state.configure(text=txt_s, bg=bg_s, fg=fg_s)

        if st == "ALARM":
            self.btn_reset_alarm.pack(side="right", padx=4)
        else:
            self.btn_reset_alarm.pack_forget()

        active_sw = [k.upper().replace("_", "-") for k, v in g["switches"].items() if v]
        if active_sw:
            self.lbl_kw11_summary.configure(text=f"KW11: {','.join(active_sw)}", bg="#dc2626", fg="#fff")
        else:
            self.lbl_kw11_summary.configure(text="5×KW11: OK", bg="#162338", fg="#93c5fd")

        self.btn_led.configure(
            text=f"💡 LED: {'BẬT' if g['ring_led_on'] else 'TẮT'}",
            bg=C_CYAN_BTN if g["ring_led_on"] else "#17253d"
        )
        self.btn_motors.configure(
            text=f"🔒 Step42: {'KHÓA' if g['motors_enabled'] else 'NHẢ'}",
            bg="#1e3a8a" if g["motors_enabled"] else "#17253d"
        )

        # DRO
        self.lbl_wpos_x.configure(text=f"{g['wpos']['x']:8.2f} mm")
        self.lbl_mpos_x.configure(text=f"Gốc máy: {g['mpos']['x']:.1f} mm")
        self.lbl_wpos_y.configure(text=f"{g['wpos']['y']:8.2f} mm")
        self.lbl_mpos_y.configure(text=f"Gốc máy: {g['mpos']['y']:.1f} mm  |  {g['current_feed_mm_s']:.0f} mm/s")
        if self.badge_homed:
            self.badge_homed.configure(
                text="✓ Đã Home" if g["is_homed"] else "Chưa Home",
                bg="#064e3b" if g["is_homed"] else "#78350f",
                fg="#34d399" if g["is_homed"] else "#fcd34d",
            )

        logs = g["logs"]
        sig = f"{len(logs)}-{logs[-1]['time']}-{logs[-1]['msg']}" if logs else "0"
        if sig != self._last_log_sig:
            self._last_log_sig = sig
            self.txt_console.configure(state="normal")
            self.txt_console.delete("1.0", "end")
            for item in logs[-15:]:
                self.txt_console.insert("end", f"[{item['time']}] {item['msg']}\n")
            self.txt_console.see("end")
            self.txt_console.configure(state="disabled")

        # Step 1 Envelope Prediction
        env = sc["envelope"]
        eb = env["scan_envelope_mm"]
        self.lbl_pred_env.configure(
            text=f"Bao quét (+Lề): {eb['width_x']:.0f} × {eb['length_y']:.0f} mm  (X:{eb['x_min']:.0f}..{eb['x_max']:.0f}, Y:{eb['y_min']:.0f}..{eb['y_max']:.0f})"
        )
        if env["fits_machine_travel"]:
            self.lbl_pred_eta.configure(
                text=f"Diện tích bao: {eb['area_cm2']} cm²  •  Thời gian quét ~{env['estimates']['eta_seconds']:.0f} giây",
                fg=C_TXT_MUTED
            )
            if self.badge_env_fit:
                self.badge_env_fit.configure(text="✓ Vừa Bàn Máy", bg="#064e3b", fg="#34d399")
        else:
            self.lbl_pred_eta.configure(text=f"⚠ {env['warnings'][0]}", fg="#fca5a5")
            if self.badge_env_fit:
                self.badge_env_fit.configure(text="⚠ Vượt Khổ!", bg="#7f1d1d", fg="#fca5a5")

        is_scanning = sc["phase"] == "SCANNING"
        if is_scanning:
            self.btn_start_scan.pack_forget()
            self.btn_abort_scan.pack(side="left", fill="x", expand=True)
        else:
            self.btn_abort_scan.pack_forget()
            self.btn_start_scan.pack(side="left", fill="x", expand=True)

        # Step 2 Progress & Metrics
        self.prog_bar["value"] = sc["progress_pct"]
        self.lbl_scan_status.configure(text=f"{sc['progress_pct']:.1f}% — {sc['substage'] or 'Sẵn sàng quét'}")
        short_chip = "RV1106" if self.cfg.controller_chip == "luckfox_rv1106" else ("Pi 4B" if self.cfg.controller_chip == "raspberry_pi_4" else "Pi 3")
        cst = self.camera_mgr.get_status()
        self._refresh_cam_toggle_buttons()
        if cst["enabled"]:
            ei = cst["edge_info"]
            d_txt = f"{ei['nearest_dist_mm']:.1f}mm" if ei["nearest_dist_mm"] < 900 else "--"
            self.lbl_cam_info.configure(
                text=f"{short_chip} ({cst['fps']:.0f} FPS)\nMép: {d_txt} ({'BẮT MÉP' if ei['edge_locked'] else 'Đang dò'})",
                fg="#34d399" if cst["is_real_hardware"] else "#67e8f9",
            )
            self.lbl_live_cam_badge.configure(
                text=f"{cst['active_backend']}  •  {cst['fps']:.1f} FPS  •  Mép: {d_txt}",
                bg="#064e3b" if cst["is_real_hardware"] else "#164e63",
                fg="#34d399" if cst["is_real_hardware"] else "#67e8f9",
            )
        else:
            self.lbl_cam_info.configure(
                text=f"{short_chip} (Cam đang TẮT)\nMép lý thuyết: {cam['nearest_edge_dist_mm']:.1f} mm",
                fg=C_TXT_MUTED,
            )

        m = sc["metrics"]
        has_contour = bool(sc["raw_outer_pts"] and len(sc["raw_outer_pts"]) >= 3 and m)
        if not has_contour:
            self.lbl_meas_bbox.configure(text=f"Thực đo: Đang thu {len(sc['raw_outer_pts'])} điểm...")
            self.lbl_meas_delta.configure(text="So với khổ nhập: --")
            self.lbl_meas_area.configure(text="Chu vi & Diện tích: --")
            if self.badge_approval:
                self.badge_approval.configure(text="Chờ Quét", bg="#1b2c47", fg="#93c5fd")
        else:
            mb = m["measured_bbox_mm"]
            dl = m["delta_vs_expected_mm"]
            self.lbl_meas_bbox.configure(text=f"Thực đo: {mb['width_x']:.2f} × {mb['length_y']:.2f} mm ({m['cad_vertex_count']} đỉnh)")
            self.lbl_meas_delta.configure(text=f"So với khổ nhập: ΔW={dl['dw_x']:+.2f} mm, ΔH={dl['dh_y']:+.2f} mm")
            self.lbl_meas_area.configure(text=f"Chu vi: {m['perimeter_mm']:.1f} mm  |  Diện tích: {m['net_area_cm2']:.1f} cm²")
            if self.badge_approval:
                self.badge_approval.configure(
                    text="✓ ĐÃ CHECK OKEI" if sc["approved_ok"] else "⏳ CHỜ DUYỆT",
                    bg="#064e3b" if sc["approved_ok"] else "#78350f",
                    fg="#34d399" if sc["approved_ok"] else "#fcd34d",
                )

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
                ).pack(side="left", padx=3)

        can_approve = has_contour and (not is_scanning)
        self.btn_approve.configure(
            state="normal" if can_approve else "disabled",
            text="✓ ĐÃ DUYỆT OKEI (Bấm để hủy)" if sc["approved_ok"] else "✓ XÁC NHẬN BIÊN DẠNG OKEI",
            bg=C_EMER_BTN if sc["approved_ok"] else "#1e293b",
            fg="#ffffff" if sc["approved_ok"] else "#fde68a",
        )
        can_export = has_contour and sc["approved_ok"] and (not is_scanning)
        self.btn_export_dxf.configure(state="normal" if can_export else "disabled")
        self.btn_export_dwg.configure(state="normal" if can_export else "disabled")

    def _draw_bed_canvas(self) -> None:
        c = self.bed_canvas
        c.delete("all")
        max_x, max_y = self.cfg.max_travel_x_mm, self.cfg.max_travel_y_mm
        x0_s, y0_s = self.world_to_screen(0.0, 0.0)
        x1_s, y1_s = self.world_to_screen(max_x, max_y)

        c.create_rectangle(x0_s, y1_s, x1_s, y0_s, fill="#0d1a1b", outline="#2dd4bf", width=1.5)
        rail_w = max(4.0, 20.0 * self.v_scale)
        c.create_rectangle(x0_s - rail_w - 2, y1_s - 4, x0_s - 2, y0_s + 4, fill="#334155", outline="#475569")
        c.create_rectangle(x1_s + 2, y1_s - 4, x1_s + rail_w + 2, y0_s + 4, fill="#334155", outline="#475569")

        g_step = 50 if self.v_scale > 0.7 else 100
        for gx in range(0, int(max_x) + 1, g_step):
            sx, _ = self.world_to_screen(gx, 0)
            c.create_line(sx, y1_s, sx, y0_s, fill="#274060" if gx % 200 == 0 else "#152538")
            if gx % 200 == 0:
                c.create_text(sx, y0_s + 11, text=str(gx), fill="#64748b", font=("Consolas", 8))
        for gy in range(0, int(max_y) + 1, g_step):
            _, sy = self.world_to_screen(0, gy)
            c.create_line(x0_s, sy, x1_s, sy, fill="#274060" if gy % 200 == 0 else "#152538")
            if gy % 200 == 0:
                c.create_text(x0_s - rail_w - 18, sy, text=str(gy), fill="#64748b", font=("Consolas", 8))

        sc = self.scanner.get_scan_snapshot()
        cam = self.scanner.get_camera_viewport_snapshot()
        mx, my = self.gantry.mpos_mm

        if self.show_virtual_var.get() and len(cam["template_outer_local"]) >= 3:
            cx_c, cy_c = cam["cam_center_mm"]
            fo = []
            for dx, dy in cam["template_outer_local"]:
                fo.extend(self.world_to_screen(cx_c + dx, cy_c + dy))
            is_plas = "plastic" in sc["envelope"]["material"]
            c.create_polygon(*fo, fill="#1b3544" if is_plas else "#2b2116", outline="#334155")
            for hl in cam["template_holes_local"]:
                if len(hl) >= 3:
                    fh = []
                    for dx, dy in hl:
                        fh.extend(self.world_to_screen(cx_c + dx, cy_c + dy))
                    c.create_polygon(*fh, fill="#0d1a1b", outline="#334155")

        env = sc["envelope"]
        if self.show_envelope_var.get():
            eb = env["scan_envelope_mm"]
            ex0, ey1 = self.world_to_screen(eb["x_min"], eb["y_max"])
            ex1, ey0 = self.world_to_screen(eb["x_max"], eb["y_min"])
            col_e = C_CYAN if env["fits_machine_travel"] else C_CRIMSON
            c.create_rectangle(ex0, ey1, ex1, ey0, outline=col_e, width=1.5, dash=(6, 4))
            c.create_text(
                ex0 + 4, ey1 - 9, anchor="w", fill=col_e, font=("Segoe UI", 8, "bold"),
                text=f"Bao quét: {eb['width_x']:.0f}×{eb['length_y']:.0f} mm"
            )
            pb = env["pattern_box_mm"]
            px0, py1 = self.world_to_screen(pb["x_min"], pb["y_max"])
            px1, py0 = self.world_to_screen(pb["x_max"], pb["y_min"])
            c.create_rectangle(px0, py1, px1, py0, outline=C_AMBER, width=1.1, dash=(3, 3))

        if self.show_raw_var.get() and len(sc["raw_outer_pts"]) >= 2:
            if sc["phase"] == "SCANNING":
                fl = []
                for px, py in sc["raw_outer_pts"]:
                    fl.extend(self.world_to_screen(px, py))
                c.create_line(*fl, fill="#34d399", width=2.3)
            for px, py in sc["raw_outer_pts"][::2]:
                sx, sy = self.world_to_screen(px, py)
                c.create_rectangle(sx - 1, sy - 1, sx + 1, sy + 1, fill="#facc15", outline="")
            for rh in sc["raw_holes"]:
                if rh.get("enabled", True) and len(rh["points"]) >= 2:
                    fh = []
                    for px, py in rh["points"]:
                        fh.extend(self.world_to_screen(px, py))
                    c.create_line(*fh, fill="#fb7185", width=1.8)

        if self.show_cad_var.get() and len(sc["outer_smoothed"]) >= 3:
            fc = []
            for px, py in sc["outer_smoothed"]:
                fc.extend(self.world_to_screen(px, py))
            c.create_polygon(*fc, fill="", outline=C_EMERALD if sc["approved_ok"] else "#38bdf8", width=2.4)
            for hs in sc["holes_smoothed"]:
                if hs["enabled"] and len(hs["points"]) >= 3:
                    fh = []
                    for px, py in hs["points"]:
                        fh.extend(self.world_to_screen(px, py))
                    c.create_polygon(*fh, fill="#0d1a1b", outline="#f43f5e", width=2.0)

        wx0, wy0 = self.world_to_screen(self.gantry.wcs_offset_x_mm, self.gantry.wcs_offset_y_mm)
        c.create_line(wx0 - 7, wy0, wx0 + 7, wy0, fill=C_AMBER, width=1.5)
        c.create_line(wx0, wy0 - 7, wx0, wy0 + 7, fill=C_AMBER, width=1.5)

        hx_s, hy_s = self.world_to_screen(mx, my)
        bh = max(5.0, 20.0 * self.v_scale)
        c.create_rectangle(x0_s - rail_w, hy_s - bh * 0.5, x1_s + rail_w, hy_s + bh * 0.5, fill="#475569", outline="#94a3b8")
        if self.gantry.ring_led_on:
            rl = max(10.0, 34.0 * self.v_scale)
            c.create_oval(hx_s - rl, hy_s - rl, hx_s + rl, hy_s + rl, outline="#fde047", width=2)
        fw, fh_c = self.cfg.fov_x_mm * self.v_scale, self.cfg.fov_y_mm * self.v_scale
        c.create_rectangle(hx_s - fw * 0.5, hy_s - fh_c * 0.5, hx_s + fw * 0.5, hy_s + fh_c * 0.5, outline="#ec4899", width=1.4)
        c.create_line(hx_s - 8, hy_s, hx_s + 8, hy_s, fill="#f43f5e")
        c.create_line(hx_s, hy_s - 8, hx_s, hy_s + 8, fill="#f43f5e")

        if self.measure_active:
            msg_m = "📏 Thước đo: Click điểm 1..."
            if len(self.measure_pts) >= 1:
                p1 = self.measure_pts[0]
                s1x, s1y = self.world_to_screen(*p1)
                c.create_oval(s1x - 4, s1y - 4, s1x + 4, s1y + 4, fill=C_CYAN, outline="#fff")
                p2 = self.measure_pts[1] if len(self.measure_pts) >= 2 else self.mouse_world_mm
                if p2:
                    s2x, s2y = self.world_to_screen(*p2)
                    c.create_line(s1x, s1y, s2x, s2y, fill=C_CYAN, width=2, dash=(5, 3))
                    c.create_oval(s2x - 4, s2y - 4, s2x + 4, s2y + 4, fill=C_CYAN, outline="#fff")
                    msg_m = f"📏 D = {math.hypot(p2[0]-p1[0], p2[1]-p1[1]):.2f} mm (ΔX={abs(p2[0]-p1[0]):.1f}, ΔY={abs(p2[1]-p1[1]):.1f})"
            c.create_rectangle(8, 8, 360, 30, fill="#0e7490", outline=C_CYAN)
            c.create_text(14, 19, anchor="w", text=msg_m, fill="#fff", font=("Consolas", 8, "bold"))

    def _draw_camera_canvas(self) -> None:
        # 1) Draw large Live Camera Dock when Xem Cam = ON
        if self.camera_mgr.enabled and self.live_cam_canvas.winfo_ismapped():
            lc = self.live_cam_canvas
            cw = max(160, lc.winfo_width())
            ch = max(120, lc.winfo_height())
            frame = self.camera_mgr.get_latest_rgb_frame()
            lc.delete("all")
            if frame is not None and HAS_PIL_TK:
                fh, fw = frame.shape[:2]
                scale = min(cw / float(fw), ch / float(fh))
                nw = max(64, int(fw * scale))
                nh = max(48, int(fh * scale))
                pil_img = Image.fromarray(frame).resize((nw, nh), Image.Resampling.BILINEAR)
                self._live_cam_photo = ImageTk.PhotoImage(pil_img)
                lc.create_image(cw // 2, ch // 2, image=self._live_cam_photo, anchor="center")
            else:
                lc.create_text(
                    cw // 2, ch // 2,
                    text="Đang khởi tạo luồng hình ảnh Camera...",
                    fill="#67e8f9", font=("Segoe UI", 10, "bold")
                )

        # 2) Draw compact side thumbnail in Step 2 (mirrors live frame when ON, or Standby notice when OFF)
        cc = self.cam_canvas
        if not cc.winfo_ismapped():
            return
        cc.delete("all")
        W, H = 148, 102
        if not self.camera_mgr.enabled:
            cc.configure(bg="#070d16")
            cc.create_rectangle(3, 3, W - 3, H - 3, outline="#1e3250", dash=(3, 3))
            cc.create_text(
                W // 2, H // 2,
                text="📷 CAM ĐANG TẮT\n(Click để Mở Xem Cam)",
                fill="#64748b", font=("Segoe UI", 8, "bold"), justify="center"
            )
            return

        frame = self.camera_mgr.get_latest_rgb_frame()
        if frame is not None and HAS_PIL_TK:
            fh, fw = frame.shape[:2]
            scale = min(W / float(fw), H / float(fh))
            nw, nh = max(32, int(fw * scale)), max(24, int(fh * scale))
            pil_t = Image.fromarray(frame).resize((nw, nh), Image.Resampling.BILINEAR)
            self._thumb_cam_photo = ImageTk.PhotoImage(pil_t)
            cc.configure(bg="#05080f")
            cc.create_image(W // 2, H // 2, image=self._thumb_cam_photo, anchor="center")
            return

        cam = self.scanner.get_camera_viewport_snapshot()
        sx = W / max(1.0, cam["fov_mm"][0])
        sy = H / max(1.0, cam["fov_mm"][1])
        cc.configure(bg="#122b26" if cam["ring_led_on"] else "#081212")
        cc.create_line(W * 0.5 - 10, H * 0.5, W * 0.5 + 10, H * 0.5, fill="#f87171")
        cc.create_line(W * 0.5, H * 0.5 - 10, W * 0.5, H * 0.5 + 10, fill="#f87171")

    # ==========================================================================
    # 6. SETTINGS DIALOG
    # ==========================================================================
    def open_settings_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("⚙ Cài Đặt Chip (Pi 3 / Luckfox RV1106), Kết Nối Bo Thực, Camera & DWG")
        dlg.configure(bg=C_BG_CARD, padx=14, pady=12)
        dlg.geometry("610x560")
        dlg.transient(self.root)
        dlg.grab_set()

        v_chip = tk.StringVar(value=self._chip_id_to_label.get(self.cfg.controller_chip, "Raspberry Pi 3 (BCM2837)"))
        conn_map = {
            "Tự động (GPIO nội bộ / Mô phỏng)": "auto",
            "Kết nối Bo Thực qua USB-RNDIS / LAN (remote_board)": "remote_board",
            "Luôn chạy Mô Phỏng Digital Twin (simulate)": "simulate",
        }
        conn_rev = {v: k for k, v in conn_map.items()}
        v_conn = tk.StringVar(value=conn_rev.get(self.cfg.connection_mode, "Tự động (GPIO nội bộ / Mô phỏng)"))
        v_bip = tk.StringVar(value=self.cfg.board_ip)
        v_bport = tk.StringVar(value=str(self.cfg.board_port))
        v_curl = tk.StringVar(value=self.cfg.camera_url)
        v_mx = tk.StringVar(value=str(self.cfg.max_travel_x_mm))
        v_my = tk.StringVar(value=str(self.cfg.max_travel_y_mm))
        v_sx = tk.StringVar(value=str(self.cfg.steps_per_mm_x))
        v_sy = tk.StringVar(value=str(self.cfg.steps_per_mm_y))
        v_sp = tk.StringVar(value=str(self.cfg.scan_feed_mm_s))
        v_sk = tk.StringVar(value=str(self.cfg.skew_tan_xy))
        v_dwg = tk.StringVar(value=self.cfg.dwg_converter_path)

        # Controller SoC & Pinout Summary Box
        chip_box = tk.Frame(dlg, bg="#09111e", padx=10, pady=8, highlightbackground="#203656", highlightthickness=1)
        chip_box.pack(fill="x", pady=(0, 8))
        cr = tk.Frame(chip_box, bg="#09111e")
        cr.pack(fill="x", pady=(0, 5))
        tk.Label(cr, text="🖥 Bo Mạch & Chip Xử Lý Đầu Quét:", bg="#09111e", fg="#67e8f9", font=("Segoe UI", 9, "bold")).pack(side="left")
        cb_dlg_chip = ttk.Combobox(cr, textvariable=v_chip, state="readonly", width=28, values=list(self._chip_label_to_id.keys()))
        cb_dlg_chip.pack(side="right")

        lbl_chip_detail = tk.Label(chip_box, text="", bg="#09111e", fg="#cbd5e1", font=("Consolas", 8), justify="left", anchor="w", wraplength=560)
        lbl_chip_detail.pack(fill="x")

        def _refresh_chip_preview(*_):
            cid = self._chip_label_to_id.get(v_chip.get(), "raspberry_pi_3")
            pf = LAK_CHIP_PROFILES[cid]
            if v_bip.get().strip() in ("172.32.0.93", "raspberrypi.local", ""):
                v_bip.set(pf.get("default_board_ip", "172.32.0.93"))
            lbl_chip_detail.configure(
                text=f"• Bo mạch: {pf['board_model']}  |  Camera: {pf['camera_model']}\n"
                     f"• IP mặc định: {pf.get('default_board_ip')}  |  Stream Cam: {pf.get('default_camera_url')}\n"
                     f"• Sơ đồ chân: {pf['pinout_summary']}\n"
                     f"• Cụm 3D FreeCAD (Hide/Show): {pf['cad_group_name']}"
            )

        cb_dlg_chip.bind("<<ComboboxSelected>>", _refresh_chip_preview)
        _refresh_chip_preview()

        # Remote Embedded Board Connection & Camera URL Box
        net_box = tk.Frame(dlg, bg="#0c1626", padx=10, pady=7, highlightbackground="#203656", highlightthickness=1)
        net_box.pack(fill="x", pady=(0, 8))
        nr1 = tk.Frame(net_box, bg="#0c1626")
        nr1.pack(fill="x", pady=2)
        tk.Label(nr1, text="🔌 Chế độ điều khiển:", bg="#0c1626", fg="#93c5fd", font=("Segoe UI", 8, "bold")).pack(side="left")
        ttk.Combobox(nr1, textvariable=v_conn, state="readonly", width=44, values=list(conn_map.keys())).pack(side="right")

        nr2 = tk.Frame(net_box, bg="#0c1626")
        nr2.pack(fill="x", pady=2)
        tk.Label(nr2, text="IP Bo (Luckfox=172.32.0.93 / Pi3):", bg="#0c1626", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(nr2, v_bip, width=18).pack(side="left", padx=4)
        tk.Label(nr2, text="Port:", bg="#0c1626", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(nr2, v_bport, width=6).pack(side="left", padx=3)

        def _test_probe():
            self.cfg.board_ip = v_bip.get().strip() or "172.32.0.93"
            self.cfg.board_port = int(v_bport.get() or 8090)
            res = self.gantry.probe_remote_board(quiet=False)
            if res.get("ok"):
                messagebox.showinfo("Kết Nối Bo Thành Công", f"Đã kết nối bo thực tại {res['url']}!\nTrạng thái: {res['remote']}")
            else:
                messagebox.showwarning("Chưa Thấy Phản Hồi Từ Bo", f"Không kết nối được tới {res['url']}:\n{res.get('error')}\n\n(Hãy chắc chắn đã cắm cáp USB-C/LAN và chạy lak_board_agent / lak_rv1106_daemon trên bo)")

        self._make_btn(nr2, "🔌 Test Kết Nối Bo", _test_probe, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=7, pady=2).pack(side="right")

        nr3 = tk.Frame(net_box, bg="#0c1626")
        nr3.pack(fill="x", pady=2)
        tk.Label(nr3, text="URL Camera tùy chỉnh (để trống = tự động):", bg="#0c1626", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        self._make_entry(nr3, v_curl, width=32).pack(side="right")

        grid = tk.Frame(dlg, bg=C_BG_CARD)
        grid.pack(fill="x")
        for lbl_t, vf, ri, ci in [
            ("Hành trình X (mm):", v_mx, 0, 0), ("Hành trình Y (mm):", v_my, 0, 2),
            ("Steps/mm X:", v_sx, 1, 0), ("Steps/mm Y:", v_sy, 1, 2),
            ("Tốc độ quét (mm/s):", v_sp, 2, 0), ("Bù lệch vuông (tan XY):", v_sk, 2, 2),
        ]:
            tk.Label(grid, text=lbl_t, bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=ri, column=ci, sticky="w", pady=4)
            self._make_entry(grid, vf, width=9).grid(row=ri, column=ci + 1, sticky="ew", pady=4, padx=(3, 10))

        tk.Label(dlg, text="Đường dẫn ODAFileConverter.exe / dxf2dwg (xuất nhị phân .DWG):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(10, 3))
        dr = tk.Frame(dlg, bg=C_BG_CARD)
        dr.pack(fill="x")
        self._make_entry(dr, v_dwg, width=42).pack(side="left", fill="x", expand=True, padx=(0, 5))
        self._make_btn(
            dr, "Chọn...",
            lambda: v_dwg.set(filedialog.askopenfilename(parent=dlg) or v_dwg.get()),
            font_sz=8
        ).pack(side="right")

        def _save():
            try:
                self.cfg.connection_mode = conn_map.get(v_conn.get(), "auto")
                self.cfg.board_ip = v_bip.get().strip() or "172.32.0.93"
                self.cfg.board_port = int(v_bport.get() or 8090)
                self.cfg.camera_url = v_curl.get().strip()
                sel_cid = self._chip_label_to_id.get(v_chip.get(), "raspberry_pi_3")
                if sel_cid != self.cfg.controller_chip:
                    self.var_chip.set(v_chip.get())
                    self.on_select_chip()
                elif self.cfg.connection_mode == "remote_board":
                    self.gantry.probe_remote_board(quiet=False)
                elif self.cfg.connection_mode == "simulate":
                    self.gantry.remote_connected = False
                    self.gantry.simulate = True
                self.cfg.max_travel_x_mm = float(v_mx.get())
                self.cfg.max_travel_y_mm = float(v_my.get())
                self.cfg.steps_per_mm_x = float(v_sx.get())
                self.cfg.steps_per_mm_y = float(v_sy.get())
                self.cfg.scan_feed_mm_s = float(v_sp.get())
                self.cfg.skew_tan_xy = float(v_sk.get())
                self.cfg.dwg_converter_path = v_dwg.get().strip()
                self.cfg.save()
                self.var_cam_url.set(self.cfg.get_effective_camera_url())
                if self.camera_mgr.enabled:
                    self.camera_mgr.reconnect()
                dlg.destroy()
            except Exception as exc:
                messagebox.showwarning("Lỗi thông số", str(exc))

        bb = tk.Frame(dlg, bg=C_BG_CARD)
        bb.pack(fill="x", side="bottom", pady=(10, 0))
        self._make_btn(bb, "💾 Lưu Cấu Hình", _save, bg=C_CYAN_BTN, fg="#fff").pack(side="right")
        self._make_btn(bb, "Đóng", dlg.destroy).pack(side="right", padx=6)


def launch_lak_desktop_app() -> None:
    root = tk.Tk()
    _app = LAKDesktopStudioApp(root)
    root.mainloop()


if __name__ == "__main__":
    launch_lak_desktop_app()
