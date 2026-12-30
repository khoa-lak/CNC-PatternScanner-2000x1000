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
from typing import Optional, List, Tuple, Dict, Any

import numpy as np

from .lak_config import LAKMachineConfig, LAK_CHIP_PROFILES, DEFAULT_LAK_MACHINE_PROFILES, LAK_EXPORT_DIR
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
            justify="left",
            padx=8,
            pady=4,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
            highlightbackground="#213554",
            highlightthickness=1,
        )
        self.btn_toggle.pack(fill="x")
        self.btn_toggle.bind("<Configure>", lambda ev: ev.widget.configure(wraplength=max(80, ev.width - 18)))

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
        # Only scroll this side panel if mouse cursor is actually inside this side panel (never steal 2D canvas zoom!)
        w_under = self.winfo_containing(ev.x_root, ev.y_root)
        if w_under is not None and str(w_under).startswith(str(self)):
            self.canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")


class LAKDesktopStudioApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("LAK Studio v2.0 — Phần Mềm Quét Rập 2D Xuất DWG / DXF (2000×1000 mm)")
        self.root.configure(bg=C_BG_ROOT)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        try:
            self.dpi_scale = max(1.0, min(1.65, float(self.root.winfo_fpixels("1i")) / 96.0))
        except Exception:
            self.dpi_scale = 1.0
        w_win = min(max(1180, int(sw * 0.88)), sw - 24)
        h_win = min(max(720, int(sh * 0.86)), sh - 48)
        x_pos = max(8, (sw - w_win) // 2)
        y_pos = max(8, (sh - h_win) // 2 - 12)
        self.root.geometry(f"{w_win}x{h_win}+{x_pos}+{y_pos}")
        self.root.minsize(820, 540)

        # Core LAK Hardware/Simulation Engines
        self.cfg = LAKMachineConfig.load()
        self.gantry = LAKGantryController(self.cfg)
        self.scanner = LAKRealtimeScannerEngine(self.cfg, self.gantry)
        self.exporter = LAKCadExporter(self.cfg)
        self.camera_mgr = LAKLiveCameraManager(self.cfg, self.gantry, self.scanner)
        self.scanner.attach_camera_manager(self.camera_mgr)

        # Live Camera Dock UI State (ON/OFF Toggle + Automatic 50% Half-CAD Scan View!)
        self.cam_fullscreen_only = False
        self._auto_cam_dismissed = False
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

        # Multi-Machine Size Profile Selector Mapping
        self._machine_label_to_id: Dict[str, str] = {}
        self._machine_id_to_label: Dict[str, str] = {}
        self.var_machine_profile = tk.StringVar(value="")
        self._rebuild_machine_profile_maps()

        # Pane Visibility State (DPI-aware widths so every button fits its text cleanly at 100%, 125% & 150% Windows scaling!)
        self.left_pane_visible = True
        self.right_pane_visible = True
        self._saved_left_width = min(int(w_win * 0.25), max(315, int(315 * self.dpi_scale)))
        self._saved_right_width = min(int(w_win * 0.31), max(385, int(385 * self.dpi_scale)))

        # Gantry Controls State + Independent Single-Axis Control (`all` | `x_only` | `y_both` | `y1_only` | `y2_only`)
        self.jog_step_mm = tk.DoubleVar(value=10.0)
        self.jog_speed_var = tk.DoubleVar(value=self.cfg.default_jog_mm_s)
        self.override_var = tk.DoubleVar(value=100.0)
        self.key_jog_var = tk.BooleanVar(value=True)
        self._axis_mode_label_to_code = {
            "Cả X & Y (Đủ 8 hướng)": "all",
            "Chỉ Trục X (Khóa Y)": "x_only",
            "Chỉ Trục Y (Đôi Y1+Y2, Khóa X)": "y_both",
            "Chỉ Motor Y1 (Trái lẻ)": "y1_only",
            "Chỉ Motor Y2 (Phải lẻ)": "y2_only",
        }
        self.var_axis_mode = tk.StringVar(value="Cả X & Y (Đủ 8 hướng)")
        self.var_inv_x = tk.BooleanVar(value=bool(self.cfg.invert_dir_x))
        self.var_inv_y1 = tk.BooleanVar(value=bool(self.cfg.invert_dir_y1))
        self.var_inv_y2 = tk.BooleanVar(value=bool(self.cfg.invert_dir_y2))
        self.var_hard_lim = tk.BooleanVar(value=bool(self.cfg.hard_limits_enabled))

        # Canvas Layer Toggles + Adjustable Millimeter Grid & Scale Multiplier
        self.show_expected_var = tk.BooleanVar(value=True)
        self.show_envelope_var = tk.BooleanVar(value=True)
        self.show_raw_var = tk.BooleanVar(value=True)
        self.show_cad_var = tk.BooleanVar(value=True)
        self.show_virtual_var = tk.BooleanVar(value=True)
        self.show_gantry_var = tk.BooleanVar(value=True)
        self.var_grid_on = tk.BooleanVar(value=bool(self.cfg.grid_visible))
        self.var_grid_mm = tk.StringVar(value=f"{self.cfg.grid_size_mm:g}")
        self.var_scale_ratio = tk.StringVar(value=f"{self.cfg.manual_scale_factor:.4f}".rstrip("0").rstrip(".") if self.cfg.manual_scale_factor != 1.0 else "1.0")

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

        # Post-scan smoothing, top-face / anti-reflection level & export options
        self.var_epsilon = tk.DoubleVar(value=self.scanner.epsilon_mm)
        self.var_top_face_pct = tk.DoubleVar(value=round(self.scanner.top_face_ratio * 100.0))
        self.var_norm_origin = tk.BooleanVar(value=True)
        self.var_inc_bbox = tk.BooleanVar(value=True)
        self._hole_vars: Dict[int, tk.BooleanVar] = {}
        self._last_hole_ids: Tuple[int, ...] = ()
        self._last_log_sig: str = ""

        # 2D Bed Viewport Transform & Caliper Ruler + Dirty-Frame Render Caches (Eliminates 25Hz Tkinter redraw lag!)
        self.v_scale = 0.34
        self.v_off_x = 55.0
        self.v_off_y = 35.0
        self._drag_origin: Optional[Tuple[int, int]] = None
        self.measure_active = False
        self.measure_pts: List[Tuple[float, float]] = []
        self.mouse_world_mm: Optional[Tuple[float, float]] = None
        self._last_bed_draw_sig: Optional[Tuple[Any, ...]] = None
        self._last_cam_draw_sig: Optional[Tuple[Any, ...]] = None

        self._configure_ttk_styles()
        self._build_layout()
        self._bind_events()
        self._refresh_machine_size_ui(clamp_pattern=True, fit_bed=False)

        self.root.after(180, self.zoom_fit_bed)
        self.root.after(250, self.camera_mgr.start_background_prewarm)
        if self.cfg.auto_open_camera:
            self.root.after(400, lambda: self.set_live_camera_view(True))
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
        btn = tk.Button(
            parent, text=text, command=cmd, bg=bg, fg=fg,
            activebackground=C_CYAN_BTN, activeforeground="#ffffff",
            disabledforeground="#526582", relief="flat", bd=0,
            justify="center",
            font=("Segoe UI", font_sz, "bold" if bold else "normal"),
            padx=padx, pady=pady, cursor="hand2",
            highlightbackground="#314b73", highlightthickness=1,
        )

        def _fit_btn_text(ev) -> None:
            avail = max(36, ev.width - 2 * padx - 4)
            # Only wrap if button is actually squeezed narrower than its natural single-line width
            cur_wl = int(btn.cget("wraplength") or 0)
            if cur_wl == 0 and ev.width < btn.winfo_reqwidth() - 2:
                btn.configure(wraplength=avail)
            elif cur_wl > 0 and avail != cur_wl:
                btn.configure(wraplength=avail)

        btn.bind("<Configure>", _fit_btn_text)
        return btn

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

        # Quick View Collapse / Expand Bar (Compact crisp labels so Top Bar never clips on any screen!)
        view_bar = tk.Frame(top, bg="#0a1220", padx=4, pady=2, highlightbackground=C_BORDER, highlightthickness=1)
        view_bar.pack(side="left", padx=4)
        tk.Label(view_bar, text="Khung:", bg="#0a1220", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(2, 3))

        self.btn_toggle_left = self._make_btn(view_bar, "◧ Trục", self.toggle_left_pane, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=6, pady=2)
        self.btn_toggle_left.pack(side="left", padx=2)

        self.btn_focus_canvas = self._make_btn(view_bar, "⛶ Rộng Bàn", self.toggle_focus_canvas, bg="#17253d", font_sz=8, padx=6, pady=2)
        self.btn_focus_canvas.pack(side="left", padx=2)

        self.btn_toggle_right = self._make_btn(view_bar, "◨ Quét CAD", self.toggle_right_pane, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=6, pady=2)
        self.btn_toggle_right.pack(side="left", padx=2)

        # Right Quick Actions & E-STOP
        act = tk.Frame(top, bg="#101b2d")
        act.pack(side="right", padx=8)

        self.btn_estop = self._make_btn(act, "🛑 E-STOP", self.on_estop, bg="#dc2626", fg="#fff", font_sz=9, padx=10, pady=4)
        self.btn_estop.pack(side="right", padx=(5, 0))

        self.btn_reset_alarm = self._make_btn(act, "↺ Xóa Lỗi", self.on_reset_alarm, bg="#b45309", fg="#fff", font_sz=8, padx=6, pady=3)

        self._make_btn(act, "⚙ Cài Đặt", self.open_settings_dialog, bg="#17253d", font_sz=8, padx=7, pady=3).pack(side="right", padx=2)
        self.btn_led = self._make_btn(act, "💡 LED: TẮT", self.on_toggle_led, bg="#17253d", font_sz=8, padx=7, pady=3)
        self.btn_led.pack(side="right", padx=2)
        self.btn_live_cam = self._make_btn(
            act, "📷 Xem Cam: TẮT", self.on_toggle_live_camera,
            bg="#17253d", fg="#67e8f9", font_sz=8, padx=8, pady=4
        )
        self.btn_live_cam.pack(side="right", padx=3)

        # ---------------- DRAG-RESIZABLE 3-PANE WORKBENCH ----------------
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

        self.main_paned.add(self.left_scroll_pane, minsize=240, width=self._saved_left_width, stretch="never")
        self.main_paned.add(self.center_pane, minsize=300, stretch="always")
        self.main_paned.add(self.right_scroll_pane, minsize=285, width=self._saved_right_width, stretch="never")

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
            text="⛶ Hiện 2 Cột" if focus_on else "⛶ Rộng Bàn",
            bg=C_EMER_BTN if focus_on else "#17253d",
            fg="#ffffff" if focus_on else C_TXT_MAIN,
        )

    # --------------------------------------------------------------------------
    # LEFT PANEL: SIMPLIFIED GANTRY CONTROLLER + COLLAPSIBLE ADVANCED DRAWER
    # --------------------------------------------------------------------------
    def _build_left_gantry_panel(self, parent: tk.Frame) -> None:
        # 0. Multi-Machine Bed Size Selector & Declaration Card
        c_mach, self.badge_machine_travel = self._make_card(
            parent,
            "📐 KHỔ MÁY CNC",
            f"HT {self.cfg.max_travel_x_mm:g}×{self.cfg.max_travel_y_mm:g}",
        )
        c_mach.pack(fill="x", pady=(0, 6))

        self.cb_machine_profile = ttk.Combobox(
            c_mach,
            textvariable=self.var_machine_profile,
            state="readonly",
            values=list(self._machine_label_to_id.keys()),
        )
        self.cb_machine_profile.pack(fill="x", pady=(0, 4))
        self.cb_machine_profile.bind("<<ComboboxSelected>>", self.on_select_machine_profile)

        self.lbl_machine_dim_summary = tk.Label(
            c_mach,
            text=f"Khổ bàn: {self.cfg.bed_width_x_mm:g}×{self.cfg.bed_length_y_mm:g} mm • HT: {self.cfg.max_travel_x_mm:g}×{self.cfg.max_travel_y_mm:g} mm",
            bg=C_BG_CARD,
            fg="#93c5fd",
            font=("Consolas", 8),
            anchor="w",
        )
        self.lbl_machine_dim_summary.pack(fill="x", pady=(0, 4))

        self._make_btn(
            c_mach,
            "📐 Khai Báo / Thêm Khổ Máy...",
            self.open_machine_size_dialog,
            bg="#172a46",
            fg="#67e8f9",
            font_sz=8,
            pady=4,
        ).pack(fill="x")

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
            self._make_btn(row, f"{axis_lbl}=0", lambda a=axis_lbl: self.gantry.set_work_zero(a), font_sz=8, padx=5, pady=2).pack(side="right", padx=(2, 0))
            self._make_btn(
                row, f"🏠{axis_lbl}",
                lambda a=axis_lbl: self._safe_call(lambda: self.gantry.home_axes_async(a)),
                bg="#16324f", fg="#67e8f9", font_sz=8, padx=5, pady=2
            ).pack(side="right", padx=(2, 2))

        r1 = tk.Frame(c_dro, bg=C_BG_CARD)
        r1.pack(fill="x", pady=(5, 2))
        r1.grid_columnconfigure(0, weight=1, uniform="dro0")
        r1.grid_columnconfigure(1, weight=1, uniform="dro0")
        self._make_btn(r1, "📍 Đặt Gốc (0,0)", lambda: self.gantry.set_work_zero("XY"), bg=C_BLUE_BTN, fg="#fff", font_sz=8, padx=5, pady=4).grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self._make_btn(r1, "🎯 Về Gốc (0,0)", lambda: self._safe_call(lambda: self.gantry.goto_async(0, 0, True)), font_sz=8, padx=5, pady=4).grid(row=0, column=1, sticky="ew", padx=(2, 0))

        rh = tk.Frame(c_dro, bg=C_BG_CARD)
        rh.pack(fill="x", pady=(3, 0))
        rh.grid_columnconfigure(0, weight=1, uniform="hm0")
        rh.grid_columnconfigure(1, weight=1, uniform="hm0")
        rh.grid_columnconfigure(2, weight=1, uniform="hm0")
        self._make_btn(
            rh, "🏠 Home X", lambda: self._safe_call(lambda: self.gantry.home_axes_async("X")),
            bg="#16324f", fg="#93c5fd", font_sz=8, padx=4, pady=4
        ).grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self._make_btn(
            rh, "🏠 Home Y", lambda: self._safe_call(lambda: self.gantry.home_axes_async("Y")),
            bg="#0f3d33", fg="#6ee7b7", font_sz=8, padx=4, pady=4
        ).grid(row=0, column=1, sticky="ew", padx=2)
        self._make_btn(
            rh, "🏠 Home X+Y", lambda: self._safe_call(lambda: self.gantry.home_axes_async("ALL")),
            bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=4, pady=4
        ).grid(row=0, column=2, sticky="ew", padx=(2, 0))

        # 2. Clean 8-Way & Single-Axis Manual Jog Card
        c_jog, _ = self._make_card(parent, "🕹 DI CHUYỂN THỦ CÔNG (JOG)")
        c_jog.pack(fill="x", pady=(0, 6))

        ax_row = tk.Frame(c_jog, bg=C_BG_CARD)
        ax_row.pack(fill="x", pady=(0, 5))
        tk.Label(ax_row, text="Trục chạy:", bg=C_BG_CARD, fg="#fbbf24", font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 4))
        cb_axm = ttk.Combobox(
            ax_row,
            textvariable=self.var_axis_mode,
            state="readonly",
            values=list(self._axis_mode_label_to_code.keys()),
        )
        cb_axm.pack(side="left", fill="x", expand=True)
        cb_axm.bind("<<ComboboxSelected>>", self._on_axis_mode_changed)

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
        self._jog_pad_btns: List[Tuple[int, int, tk.Button]] = []
        for ri, ci, txt, sx, sy, bg_c in [
            (0, 0, "↖", -1,  1, "#101b2d"), (0, 1, "▲ Y+", 0, 1, "#182842"), (0, 2, "↗",  1,  1, "#101b2d"),
            (1, 0, "◀ X-", -1, 0, "#182842"), (1, 1, "■ DỪNG", 0, 0, "#581c28"), (1, 2, "▶ X+",  1, 0, "#182842"),
            (2, 0, "↙", -1, -1, "#101b2d"), (2, 1, "▼ Y-", 0, -1, "#182842"), (2, 2, "↘",  1, -1, "#101b2d"),
        ]:
            cmd = self.gantry.stop_jog_or_motion if (sx == 0 and sy == 0) else (lambda dx=sx, dy=sy: self.on_jog(dx, dy))
            jb = self._make_btn(
                pad, txt, cmd, bg=bg_c, fg="#fca5a5" if (sx == 0 and sy == 0) else "#e2eeff", font_sz=9, pady=5
            )
            jb.grid(row=ri, column=ci, sticky="nsew", padx=2, pady=2)
            if not (sx == 0 and sy == 0):
                self._jog_pad_btns.append((sx, sy, jb))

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
        tk.Label(gt, text="X:", bg=C_BG_CARD, fg="#60a5fa", font=("Segoe UI", 8, "bold")).pack(side="left")
        self._make_entry(gt, self.var_goto_x, width=5).pack(side="left", padx=2)
        self._make_btn(gt, "Đi X", lambda: self.on_goto_single_axis("X"), bg="#1e3a8a", fg="#fff", font_sz=8, padx=5, pady=2).pack(side="left", padx=(0, 4))
        tk.Label(gt, text="Y:", bg=C_BG_CARD, fg="#34d399", font=("Segoe UI", 8, "bold")).pack(side="left")
        self._make_entry(gt, self.var_goto_y, width=5).pack(side="left", padx=2)
        self._make_btn(gt, "Đi Y", lambda: self.on_goto_single_axis("Y"), bg="#065f46", fg="#fff", font_sz=8, padx=5, pady=2).pack(side="left", padx=(0, 4))
        self._make_btn(gt, "Đi X,Y", lambda: self.on_goto(False), bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=5, pady=2).pack(side="right")

        dir_r = tk.Frame(adv.body, bg="#09111e", padx=5, pady=3, highlightbackground="#1e314d", highlightthickness=1)
        dir_r.pack(fill="x", pady=2)
        for txt_d, var_d in [
            ("Đảo X", self.var_inv_x),
            ("Đảo Y1", self.var_inv_y1),
            ("Đảo Y2", self.var_inv_y2),
            ("KW11", self.var_hard_lim),
        ]:
            tk.Checkbutton(
                dir_r, text=txt_d, variable=var_d, command=self.on_apply_axis_dir_and_limits,
                bg="#09111e", fg="#cbd5e1", selectcolor=C_BG_INPUT, activebackground="#09111e", font=("Segoe UI", 8)
            ).pack(side="left", padx=2)

        pk = tk.Frame(adv.body, bg=C_BG_CARD)
        pk.pack(fill="x", pady=3)
        for ci_p in range(3):
            pk.grid_columnconfigure(ci_p, weight=1, uniform="pk0")
        self._make_btn(pk, "Giữa Bàn", self.on_goto_bed_center, font_sz=8, padx=4).grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self._make_btn(pk, "Gỡ Rập", self.on_goto_park_unload, font_sz=8, padx=4).grid(row=0, column=1, sticky="ew", padx=2)
        self.btn_motors = self._make_btn(pk, "🔒 Step42", self.on_toggle_motors, font_sz=8, padx=4)
        self.btn_motors.grid(row=0, column=2, sticky="ew", padx=(2, 0))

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
        # Pack right-hand buttons FIRST so dynamic title/FPS labels on the left can NEVER squeeze button widths!
        self._make_btn(cam_tb1, "✕ Ẩn Cam", self.on_close_cam_dock, bg="#7f1d1d", fg="#fca5a5", font_sz=8, padx=7, pady=2).pack(side="right", padx=(3, 0))
        self.btn_cam_full = self._make_btn(cam_tb1, "⛶ Toàn Khung", self.toggle_cam_fullscreen_only, bg="#1e3a8a", fg="#fff", font_sz=8, padx=7, pady=2)
        self.btn_cam_full.pack(side="right", padx=2)
        self._make_btn(cam_tb1, "🔄 180°", self.on_rotate_cam_180, bg="#0e7490", fg="#fff", font_sz=8, padx=7, pady=2).pack(side="right", padx=2)
        self._make_btn(cam_tb1, "📸 Chụp", self.on_capture_cam_snapshot, bg=C_EMER_BTN, fg="#fff", font_sz=8, padx=7, pady=2).pack(side="right", padx=2)

        self.lbl_cam_dock_title = tk.Label(cam_tb1, text="📷 CAMERA QUÉT (1/2 CAD)", bg="#122138", fg="#67e8f9", font=("Segoe UI", 9, "bold"))
        self.lbl_cam_dock_title.pack(side="left", padx=(0, 6))
        self.lbl_live_cam_badge = tk.Label(
            cam_tb1, text="ĐANG KẾT NỐI...", bg="#064e3b", fg="#34d399",
            font=("Consolas", 8, "bold"), padx=6, pady=1
        )
        self.lbl_live_cam_badge.pack(side="left")

        cam_tb2 = tk.Frame(self.live_cam_dock, bg="#0e192b", padx=8, pady=3)
        cam_tb2.pack(fill="x")
        tk.Label(cam_tb2, text="Nguồn:", bg="#0e192b", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        cb_csrc = ttk.Combobox(
            cam_tb2, textvariable=self.var_cam_source, state="readonly", width=20,
            values=list(self._cam_src_label_to_code.keys())
        )
        cb_csrc.pack(side="left", padx=(3, 5))
        cb_csrc.bind("<<ComboboxSelected>>", self.on_apply_cam_options)

        tk.Label(cam_tb2, text="IP:", bg="#0e192b", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        e_curl = self._make_entry(cam_tb2, self.var_cam_url, width=21)
        self._ent_cam_url = e_curl
        e_curl.pack(side="left", padx=3)
        e_curl.bind("<Return>", self.on_apply_cam_options)
        self._make_btn(cam_tb2, "↻ Kết Nối", self.on_reconnect_cam, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=6, pady=1).pack(side="left", padx=(2, 6))

        tk.Checkbutton(
            cam_tb2, text="Viền Biên", variable=self.var_cam_edge, command=self.on_apply_cam_options,
            bg="#0e192b", fg="#34d399", selectcolor=C_BG_INPUT, activebackground="#0e192b", font=("Segoe UI", 8, "bold")
        ).pack(side="left", padx=3)
        tk.Checkbutton(
            cam_tb2, text="▦ Lưới", variable=self.var_grid_on, command=self.on_apply_grid_and_scale,
            bg="#0e192b", fg="#67e8f9", selectcolor=C_BG_INPUT, activebackground="#0e192b", font=("Segoe UI", 8, "bold")
        ).pack(side="left", padx=3)

        for txt_ck, var_ck in [
            ("Tâm (+)", self.var_cam_reticle),
            ("Lật X", self.var_cam_fliph),
            ("Lật Y", self.var_cam_flipv),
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

        self.btn_bed_size_hdr = self._make_btn(
            tb,
            f"📐 Bàn {self.cfg.bed_width_x_mm:g}×{self.cfg.bed_length_y_mm:g}",
            self.open_machine_size_dialog,
            bg="#172a46",
            fg="#67e8f9",
            font_sz=8,
            padx=7,
            pady=2,
        )
        self.btn_bed_size_hdr.pack(side="left", padx=(0, 5))
        self._make_btn(tb, "Fit Bàn", self.zoom_fit_bed, font_sz=8, padx=7, pady=2).pack(side="left", padx=2)
        self._make_btn(tb, "Fit Rập", self.on_zoom_fit_pattern_or_envelope, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=7, pady=2).pack(side="left", padx=2)
        self._make_btn(tb, "🔍+", lambda: self._zoom_center(1.45), font_sz=8, padx=6, pady=2).pack(side="left", padx=2)
        self._make_btn(tb, "🔍−", lambda: self._zoom_center(1.0 / 1.45), font_sz=8, padx=6, pady=2).pack(side="left", padx=2)
        self.btn_measure = self._make_btn(tb, "📏 Thước Đo", self.toggle_measure_tool, font_sz=8, padx=7, pady=2)
        self.btn_measure.pack(side="left", padx=4)

        # Compact Layer Checkboxes on right of toolbar (including Grid & Gantry Axis toggles!)
        for txt_l, var_l in [
            ("Thanh Trục", self.show_gantry_var),
            ("Khung Bao", self.show_envelope_var),
            ("Điểm Quét", self.show_raw_var),
            ("Biên CAD", self.show_cad_var),
        ]:
            tk.Checkbutton(
                tb, text=txt_l, variable=var_l, bg="#131f33", fg=C_TXT_MUTED,
                selectcolor=C_BG_INPUT, activebackground="#131f33", font=("Segoe UI", 8)
            ).pack(side="right", padx=2)
        tk.Checkbutton(
            tb, text="▦ Lưới", variable=self.var_grid_on, command=self.on_apply_grid_and_scale,
            bg="#131f33", fg="#67e8f9", selectcolor=C_BG_INPUT, activebackground="#131f33", font=("Segoe UI", 8, "bold")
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
        c1, self.badge_env_fit = self._make_card(parent, "BƯỚC 1 • NHẬP KHỔ RẬP & QUÉT", "✓ Hợp Lệ")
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

        # Primary input: Expected Width W x Length H + Visible Thickness (mm) for optical parallax compensation!
        r_wh = tk.Frame(c1, bg=C_BG_CARD)
        r_wh.pack(fill="x", pady=2)
        tk.Label(r_wh, text="Khổ Rập (W×L mm):", bg=C_BG_CARD, fg="#fbbf24", font=("Segoe UI", 8, "bold")).pack(side="left")
        ent_th = self._make_entry(r_wh, self.var_thickness, width=4)
        ent_th.pack(side="right", padx=(2, 0))
        tk.Label(r_wh, text="Dày:", bg=C_BG_CARD, fg="#93c5fd", font=("Segoe UI", 8, "bold")).pack(side="right", padx=(4, 1))
        ent_h = self._make_entry(r_wh, self.var_exp_h, width=6)
        ent_h.pack(side="right", padx=1)
        tk.Label(r_wh, text="×", bg=C_BG_CARD, fg=C_TXT_MUTED).pack(side="right")
        ent_w = self._make_entry(r_wh, self.var_exp_w, width=6)
        ent_w.pack(side="right", padx=1)
        for _ew in (ent_w, ent_h, ent_th):
            _ew.bind("<KeyRelease>", lambda _e: self._push_setup_to_engine())
            _ew.bind("<FocusOut>", lambda _e: self._push_setup_to_engine())

        q_row = tk.Frame(c1, bg=C_BG_CARD)
        q_row.pack(fill="x", pady=(1, 4))
        for q_ci in range(4):
            q_row.grid_columnconfigure(q_ci, weight=1, uniform="qs0")
        self._make_btn(
            q_row, "📸 ≤100mm", lambda: self._apply_quick_size(80, 60),
            bg="#0e7490", fg="#fff", font_sz=8, padx=4, pady=2
        ).grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self.quick_size_btns: List[tk.Button] = []
        for idx_q, (qw, qh) in enumerate(self._compute_machine_quick_sizes(), start=1):
            bq = self._make_btn(
                q_row, f"{qw}×{qh}", lambda w=qw, h=qh: self._apply_quick_size(w, h),
                font_sz=8, padx=4, pady=2
            )
            bq.grid(row=0, column=idx_q, sticky="ew", padx=2 if idx_q < 3 else (2, 0))
            self.quick_size_btns.append(bq)

        # Clean 2-Line Envelope Prediction Summary (with auto-wrap so text never clips on the right!)
        pred_box = tk.Frame(c1, bg="#09111e", padx=7, pady=5, highlightbackground="#203656", highlightthickness=1)
        pred_box.pack(fill="x", pady=2)
        self.lbl_pred_env = tk.Label(pred_box, text="Bao dự đoán: --", bg="#09111e", fg="#38bdf8", font=("Consolas", 8, "bold"), anchor="w", justify="left")
        self.lbl_pred_env.pack(fill="x")
        self.lbl_pred_eta = tk.Label(pred_box, text="Thời gian ước tính: --", bg="#09111e", fg=C_TXT_MUTED, font=("Segoe UI", 8), anchor="w", justify="left")
        self.lbl_pred_eta.pack(fill="x")
        pred_box.bind(
            "<Configure>",
            lambda ev: (
                self.lbl_pred_env.configure(wraplength=max(160, ev.width - 18)),
                self.lbl_pred_eta.configure(wraplength=max(160, ev.width - 18)),
            ),
        )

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

        # Primary Scan Action Buttons (Clean balanced widths that never clip text!)
        act1 = tk.Frame(c1, bg=C_BG_CARD)
        act1.pack(fill="x", pady=(4, 0))
        self.btn_dry_run = self._make_btn(act1, "🔲 Dạo Khung", self.on_dry_run_envelope, font_sz=8, padx=7, pady=6)
        self.btn_dry_run.pack(side="left", padx=(0, 4))
        self.btn_start_scan = self._make_btn(act1, "▶ QUÉT REALTIME", self.on_start_scan, bg=C_EMER_BTN, fg="#fff", font_sz=9, padx=8, pady=6)
        self.btn_start_scan.pack(side="left", fill="x", expand=True)
        self.btn_abort_scan = self._make_btn(act1, "⏹ Dừng Quét", self.on_abort_scan, bg="#dc2626", fg="#fff", font_sz=9, padx=8, pady=6)

        # ---- BƯỚC 2: KIỂM TRA REALTIME & DUYỆT CHECK OKEI ----
        c2, self.badge_approval = self._make_card(parent, "BƯỚC 2 • KIỂM TRA BIÊN DẠNG & DUYỆT", "Chờ Quét")
        c2.pack(fill="x", pady=(0, 6))

        self.prog_bar = ttk.Progressbar(c2, orient="horizontal", mode="determinate", maximum=100.0, style="Lak.Horizontal.TProgressbar")
        self.prog_bar.pack(fill="x", pady=(0, 3))
        self.lbl_scan_status = tk.Label(c2, text="Sẵn sàng quét (0%)", bg=C_BG_CARD, fg="#67e8f9", font=("Segoe UI", 8, "bold"), anchor="w", wraplength=330, justify="left")
        self.lbl_scan_status.pack(fill="x", pady=(0, 5))

        m_box = tk.Frame(c2, bg="#09111e", padx=7, pady=5, highlightbackground="#1e3250", highlightthickness=1)
        m_box.pack(fill="x")
        m_top_r = tk.Frame(m_box, bg="#09111e")
        m_top_r.pack(fill="x")
        self.btn_calib_1to1 = self._make_btn(
            m_top_r, "📏 Chuẩn 1:1", self.open_scale_calibration_dialog,
            bg="#0e7490", fg="#ffffff", font_sz=8, padx=6, pady=1
        )
        self.btn_calib_1to1.pack(side="right", padx=(4, 0))
        self.lbl_meas_bbox = tk.Label(m_top_r, text="Thực đo: -- × -- mm", bg="#09111e", fg="#f8fafc", font=("Consolas", 9, "bold"), anchor="w")
        self.lbl_meas_bbox.pack(side="left", fill="x", expand=True)
        self.lbl_meas_delta = tk.Label(m_box, text="So với khổ nhập: --", bg="#09111e", fg="#38bdf8", font=("Consolas", 8), anchor="w")
        self.lbl_meas_delta.pack(fill="x")
        self.lbl_meas_area = tk.Label(m_box, text="Chu vi & Diện tích: --", bg="#09111e", fg="#a7f3d0", font=("Consolas", 8), anchor="w")
        self.lbl_meas_area.pack(fill="x")

        # Direct Millimeter Grid Cell Size & Scale Multiplier Bar (Supports '10/9,8' or '9,8/10' or '0,98'!)
        gs_box = tk.Frame(c2, bg="#0b1526", padx=6, pady=5, highlightbackground="#233b5e", highlightthickness=1)
        gs_box.pack(fill="x", pady=(5, 0))
        gs_r1 = tk.Frame(gs_box, bg="#0b1526")
        gs_r1.pack(fill="x")
        self._make_btn(
            gs_r1, "✓ Đặt", self.on_apply_grid_and_scale,
            bg=C_CYAN_BTN, fg="#ffffff", font_sz=8, padx=6, pady=2
        ).pack(side="right", padx=(4, 0))

        tk.Checkbutton(
            gs_r1, text="▦ Lưới", variable=self.var_grid_on, command=self.on_apply_grid_and_scale,
            bg="#0b1526", fg="#67e8f9", selectcolor=C_BG_INPUT, activebackground="#0b1526", font=("Segoe UI", 8, "bold")
        ).pack(side="left")
        tk.Label(gs_r1, text="Ô(mm):", bg="#0b1526", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(2, 1))
        ent_gmm = self._make_entry(gs_r1, self.var_grid_mm, width=4)
        ent_gmm.pack(side="left", padx=(0, 6))
        ent_gmm.bind("<Return>", self.on_apply_grid_and_scale)
        ent_gmm.bind("<FocusOut>", self.on_apply_grid_and_scale)

        tk.Label(gs_r1, text="Scale:", bg="#0b1526", fg="#fbbf24", font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 2))
        ent_scl = self._make_entry(gs_r1, self.var_scale_ratio, width=7)
        ent_scl.pack(side="left")
        ent_scl.bind("<Return>", self.on_apply_grid_and_scale)

        self.lbl_scale_hint = tk.Label(
            gs_box,
            text=f"Đang áp dụng: Ô lưới = {self.cfg.grid_size_mm:g} mm • Tỷ lệ Scale = ×{self.cfg.manual_scale_factor:.4f} (Nhập VD: 9,8/10 hoặc 10/9,8)",
            bg="#0b1526", fg="#94a3b8", font=("Segoe UI", 7), anchor="w", justify="left",
        )
        self.lbl_scale_hint.pack(fill="x", pady=(2, 0))
        gs_box.bind("<Configure>", lambda ev: self.lbl_scale_hint.configure(wraplength=max(160, ev.width - 16)))

        # Collapsible Optical Tuning & Anti-Reflection Controls (Live Camera itself displays at 1/2 height of Center CAD Pane!)
        self.cam_sec = CollapsibleSection(c2, f"Tinh chỉnh Bắt Biên {self.cfg.camera_model}", initially_open=True)
        self.cam_sec.pack(fill="x", pady=(5, 4))

        self.lbl_cam_info = tk.Label(self.cam_sec.body, text="Cam sẵn sàng • Tự mở 1/2 khung CAD khi Quét", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Consolas", 8), justify="left", anchor="w")
        self.lbl_cam_info.pack(fill="x", pady=(0, 4))

        cam_r = tk.Frame(self.cam_sec.body, bg=C_BG_CARD)
        cam_r.pack(fill="x")
        cam_r.grid_columnconfigure(0, weight=1, uniform="cr0")
        cam_r.grid_columnconfigure(1, weight=1, uniform="cr0")
        self._make_btn(
            cam_r, "🔄 Xoay Cam 180°", self.on_rotate_cam_180,
            bg="#0e7490", fg="#fff", font_sz=8, padx=6, pady=4
        ).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.btn_glare_ref = self._make_btn(
            cam_r, "✨ Khử Bóng: CHUẨN", self.on_toggle_glare_reference,
            bg="#17253d", fg="#fde68a", font_sz=8, padx=6, pady=4
        )
        self.btn_glare_ref.grid(row=0, column=1, sticky="ew", padx=(3, 0))

        # Full-width Sliders below Camera Box: (1) Top-Face / Anti-Reflection (%) & (2) RDP Smoothing (mm)
        tf_row = tk.Frame(self.cam_sec.body, bg=C_BG_CARD)
        tf_row.pack(fill="x", pady=(5, 0))
        tk.Label(tf_row, text="Bắt Mặt Trên / Lọc Phản Sáng (%):", bg=C_BG_CARD, fg="#fde68a", font=("Segoe UI", 8, "bold")).pack(side="left")
        tk.Scale(
            tf_row, from_=40, to=92, resolution=2, orient="horizontal", variable=self.var_top_face_pct,
            command=lambda v: self.scanner.set_top_face_ratio(float(v)),
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=135
        ).pack(side="right", fill="x", expand=True, padx=(6, 0))

        sm_row = tk.Frame(self.cam_sec.body, bg=C_BG_CARD)
        sm_row.pack(fill="x", pady=(2, 0))
        tk.Label(sm_row, text="Làm Trơn Biên CAD (RDP mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Scale(
            sm_row, from_=0.05, to=1.50, resolution=0.05, orient="horizontal", variable=self.var_epsilon,
            command=lambda v: self.scanner.set_smoothing_epsilon(float(v)),
            bg=C_BG_CARD, fg=C_TXT_MAIN, highlightthickness=0, troughcolor="#091220", length=135
        ).pack(side="right", fill="x", expand=True, padx=(6, 0))

        self.holes_frame = tk.Frame(self.cam_sec.body, bg=C_BG_CARD)
        self.holes_frame.pack(fill="x", pady=(3, 0))

        # Big Check-OK Approval Button
        ap_row = tk.Frame(c2, bg=C_BG_CARD)
        ap_row.pack(fill="x", pady=(5, 0))
        self.btn_approve = self._make_btn(
            ap_row, "✓ DUYỆT BIÊN OKEI", self.on_toggle_approve,
            bg="#1e293b", fg="#fde68a", font_sz=9, padx=8, pady=7
        )
        self.btn_approve.configure(state="disabled")
        self.btn_approve.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._make_btn(ap_row, "↺ Quét Lại", self.scanner.clear_scan, font_sz=8, padx=8, pady=7).pack(side="right")

        # ---- BƯỚC 3: XUẤT BẢN VẼ DWG / DXF TỈ LỆ 1:1 ----
        c3, _ = self._make_card(parent, "BƯỚC 3 • XUẤT FILE BẢN VẼ 1:1")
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
        exp_r.grid_columnconfigure(0, weight=1, uniform="ex0")
        exp_r.grid_columnconfigure(1, weight=1, uniform="ex0")
        self.btn_export_dxf = self._make_btn(
            exp_r, "📐 XUẤT DXF (1:1)", lambda: self.on_export_cad("dxf"),
            bg="#0284c7", fg="#fff", font_sz=9, padx=6, pady=7
        )
        self.btn_export_dxf.configure(state="disabled")
        self.btn_export_dxf.grid(row=0, column=0, sticky="ew", padx=(0, 3))

        self.btn_export_dwg = self._make_btn(
            exp_r, "🏗 XUẤT DWG (1:1)", lambda: self.on_export_cad("dwg"),
            bg=C_PURPLE, fg="#fff", font_sz=9, padx=6, pady=7
        )
        self.btn_export_dwg.configure(state="disabled")
        self.btn_export_dwg.grid(row=0, column=1, sticky="ew", padx=(3, 0))

        self._make_btn(
            c3, "📂 Mở Thư Mục Xuất (lak_exports)", self.open_exports_folder,
            bg="#101b2d", fg=C_CYAN, font_sz=8, pady=5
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
            self.camera_mgr.shutdown_all()
        except Exception:
            pass
        self.root.destroy()

    @staticmethod
    def _paned_names(pw: tk.PanedWindow) -> List[str]:
        """Tkinter PanedWindow.panes() returns Tcl_Obj items in Python 3.12+; always normalize to str!"""
        return [str(p) for p in pw.panes()]

    def _is_real_machine_mode(self) -> bool:
        return bool(
            (not self.gantry.simulate)
            or self.gantry.remote_connected
            or self.cfg.connection_mode == "remote_board"
            or self.camera_mgr.is_real_hardware_feed
        )

    # --------------------------------------------------------------------------
    # LIVE CAMERA ON / OFF & FULLSCREEN HANDLERS
    # --------------------------------------------------------------------------
    def on_toggle_live_camera(self) -> None:
        self.set_live_camera_view(not self.camera_mgr.manual_view_on)

    def on_close_cam_dock(self) -> None:
        """Closes the 50% center camera dock immediately (both manual raw mode and auto <=100mm preview)."""
        self._auto_cam_dismissed = True
        self.set_live_camera_view(False)

    def on_rotate_cam_180(self) -> None:
        """Flips camera 180° (toggles both horizontal & vertical flip together) so inverted camera matches motion!"""
        currently_180 = bool(self.var_cam_fliph.get() and self.var_cam_flipv.get())
        new_state = not currently_180
        self.var_cam_fliph.set(new_state)
        self.var_cam_flipv.set(new_state)
        self.on_apply_cam_options()
        with self.scanner._lock:
            self.scanner._idle_preview_ts = 0.0
        self.gantry.log(f"[CAMERA] Đã {'BẬT Xoay 180° (khớp chiều cam úp ngược)' if new_state else 'TẮT Xoay 180° (chiều gốc)'}.")

    def _sync_center_cam_dock_visibility(self, want_dock_open: bool) -> None:
        panes = self._paned_names(self.center_vpaned)
        is_open = str(self.live_cam_dock) in panes
        if want_dock_open and not is_open:
            total_h = max(460, self.center_pane.winfo_height())
            cam_h = max(230, int(total_h * 0.50))  # Exact 1/2 (50%) of the CAD scanning workspace!
            if str(self.bed_panel_frame) in panes:
                self.center_vpaned.add(self.live_cam_dock, before=self.bed_panel_frame, minsize=180, height=cam_h, stretch="always")
            else:
                self.center_vpaned.add(self.live_cam_dock, minsize=180, height=cam_h, stretch="always")
            self.root.after(70, self.zoom_fit_bed)
        elif (not want_dock_open) and is_open:
            self.cam_fullscreen_only = False
            try:
                self.center_vpaned.forget(self.live_cam_dock)
            except Exception:
                pass
            try:
                self.live_cam_dock.pack_forget()
            except Exception:
                pass
            if str(self.bed_panel_frame) not in self._paned_names(self.center_vpaned):
                self.center_vpaned.add(self.bed_panel_frame, minsize=200, stretch="always")
            self.btn_cam_full.configure(text="⛶ Toàn Khung", bg="#1e3a8a")
            self.root.after(70, self.zoom_fit_bed)

    def set_live_camera_view(self, turn_on: bool) -> None:
        if turn_on:
            self._auto_cam_dismissed = False
            self.var_cam_url.set(self.cfg.get_effective_camera_url())
            self.camera_mgr.set_manual_view(True)
            self._sync_center_cam_dock_visibility(True)
        else:
            self.camera_mgr.set_manual_view(False)
            self._sync_center_cam_dock_visibility(False)
        self._refresh_cam_toggle_buttons()

    def toggle_cam_fullscreen_only(self) -> None:
        if str(self.live_cam_dock) not in self._paned_names(self.center_vpaned):
            self.set_live_camera_view(True)
        self.cam_fullscreen_only = not self.cam_fullscreen_only
        panes = self._paned_names(self.center_vpaned)
        if self.cam_fullscreen_only:
            if str(self.bed_panel_frame) in panes:
                self.center_vpaned.forget(self.bed_panel_frame)
            self.btn_cam_full.configure(text="🗺 Hiện Kèm Bàn Máy", bg=C_EMER_BTN)
        else:
            if str(self.bed_panel_frame) not in panes:
                self.center_vpaned.add(self.bed_panel_frame, minsize=180, stretch="always")
            self.btn_cam_full.configure(text="⛶ Toàn Khung", bg="#1e3a8a")
            self.root.after(90, self.zoom_fit_bed)

    def _refresh_cam_toggle_buttons(self) -> None:
        is_on = self.camera_mgr.manual_view_on
        self.btn_live_cam.configure(
            text="📷 Xem Cam: MỞ" if is_on else "📷 Xem Cam: TẮT",
            bg=C_EMER_BTN if is_on else "#17253d",
            fg="#ffffff" if is_on else "#67e8f9",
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

    def _get_active_axis_mode(self) -> str:
        return self._axis_mode_label_to_code.get(self.var_axis_mode.get(), "all")

    def _on_axis_mode_changed(self, _ev=None) -> None:
        m = self._get_active_axis_mode()
        for sx, sy, jb in getattr(self, "_jog_pad_btns", []):
            if m == "x_only":
                allowed = (sx != 0 and sy == 0)
            elif m in ("y_both", "y1_only", "y2_only"):
                allowed = (sy != 0 and sx == 0)
            else:
                allowed = True
            jb.configure(state="normal" if allowed else "disabled")

    def on_apply_axis_dir_and_limits(self) -> None:
        self.cfg.invert_dir_x = bool(self.var_inv_x.get())
        self.cfg.invert_dir_y1 = bool(self.var_inv_y1.get())
        self.cfg.invert_dir_y2 = bool(self.var_inv_y2.get())
        self.cfg.hard_limits_enabled = bool(self.var_hard_lim.get())
        self.cfg.save()
        self.gantry.sync_remote_machine_config(quiet=True)
        self.gantry.log(
            f"[TRỤC] Đảo chiều DIR: X={self.cfg.invert_dir_x}, Y1={self.cfg.invert_dir_y1}, Y2={self.cfg.invert_dir_y2} | Bảo vệ KW11={self.cfg.hard_limits_enabled}"
        )

    def on_jog(self, sx: int, sy: int) -> None:
        st = self.jog_step_mm.get()
        spd = self.jog_speed_var.get()
        m = self._get_active_axis_mode()
        ymode = "both"
        if m == "x_only":
            sy = 0
        elif m == "y_both":
            sx = 0
            ymode = "both"
        elif m == "y1_only":
            sx = 0
            ymode = "y1"
        elif m == "y2_only":
            sx = 0
            ymode = "y2"
        if sx == 0 and sy == 0:
            return
        self._safe_call(lambda: self.gantry.jog_async(sx * st, sy * st, spd, y_axis_mode=ymode))

    def on_goto(self, use_work: bool) -> None:
        try:
            self.gantry.goto_async(float(self.var_goto_x.get()), float(self.var_goto_y.get()), use_work, self.jog_speed_var.get())
        except Exception as exc:
            messagebox.showwarning("LAK Go-To", str(exc))

    def on_goto_single_axis(self, axis: str) -> None:
        try:
            m = self._get_active_axis_mode()
            ymode = "y1" if m == "y1_only" else ("y2" if m == "y2_only" else "both")
            target_v = float(self.var_goto_x.get() if axis.upper() == "X" else self.var_goto_y.get())
            self.gantry.goto_axis_async(axis, target_v, False, self.jog_speed_var.get(), y_axis_mode=ymode)
        except Exception as exc:
            messagebox.showwarning(f"LAK Đi Tới Trục {axis}", str(exc))

    def on_goto_bed_center(self) -> None:
        cx = round(self.cfg.max_travel_x_mm * 0.5, 1)
        cy = round(self.cfg.max_travel_y_mm * 0.5, 1)
        self._safe_call(lambda: self.gantry.goto_async(cx, cy, False, self.jog_speed_var.get()))

    def on_goto_park_unload(self) -> None:
        px = min(30.0, round(self.cfg.max_travel_x_mm * 0.1, 1))
        py = max(0.0, round(self.cfg.max_travel_y_mm - min(40.0, self.cfg.max_travel_y_mm * 0.08), 1))
        self._safe_call(lambda: self.gantry.goto_async(px, py, False, self.jog_speed_var.get()))

    def _rebuild_machine_profile_maps(self) -> None:
        profiles = self.cfg.get_all_machine_profiles()
        active_p = self.cfg.get_active_machine_profile_dict()
        if active_p["profile_id"] == "custom_active":
            profiles = profiles + [active_p]
        self._machine_label_to_id = {p["name"]: p["profile_id"] for p in profiles}
        self._machine_id_to_label = {p["profile_id"]: p["name"] for p in profiles}
        self.var_machine_profile.set(active_p["name"])

    def _compute_machine_quick_sizes(self) -> List[Tuple[int, int]]:
        mx = max(120.0, float(self.cfg.max_travel_x_mm))
        my = max(120.0, float(self.cfg.max_travel_y_mm))
        def _rnd(val: float, max_v: float) -> int:
            clamped = max(60.0, min(max_v - 30.0, val))
            step = 50 if clamped >= 350 else 10
            return max(60, int(round(clamped / step) * step))
        return [
            (_rnd(mx * 0.32, mx), _rnd(my * 0.25, my)),
            (_rnd(mx * 0.50, mx), _rnd(my * 0.58, my)),
            (_rnd(mx * 0.72, mx), _rnd(my * 0.80, my)),
        ]

    def _refresh_machine_size_ui(self, clamp_pattern: bool = True, fit_bed: bool = True) -> None:
        self._rebuild_machine_profile_maps()
        bw, bl = self.cfg.bed_width_x_mm, self.cfg.bed_length_y_mm
        tx, ty = self.cfg.max_travel_x_mm, self.cfg.max_travel_y_mm
        self.root.title(
            f"LAK Studio v2.0 — {self.cfg.machine_name} (Khổ Bàn {bw:g}×{bl:g} mm • Hành Trình {tx:g}×{ty:g} mm)"
        )
        if hasattr(self, "cb_machine_profile"):
            self.cb_machine_profile.configure(values=list(self._machine_label_to_id.keys()))
        if hasattr(self, "badge_machine_travel") and self.badge_machine_travel:
            self.badge_machine_travel.configure(text=f"HT {tx:g}×{ty:g}")
        if hasattr(self, "lbl_machine_dim_summary"):
            self.lbl_machine_dim_summary.configure(
                text=f"Khổ bàn: {bw:g}×{bl:g} mm • HT: {tx:g}×{ty:g} mm"
            )
        if hasattr(self, "btn_bed_size_hdr"):
            self.btn_bed_size_hdr.configure(text=f"📐 Bàn {bw:g}×{bl:g}")
        if hasattr(self, "quick_size_btns") and len(self.quick_size_btns) == 3:
            for bq, (qw, qh) in zip(self.quick_size_btns, self._compute_machine_quick_sizes()):
                bq.configure(text=f"{qw}×{qh}", command=lambda w=qw, h=qh: self._apply_quick_size(w, h))
        if hasattr(self, "var_goto_x") and hasattr(self, "var_goto_y"):
            self.var_goto_x.set(f"{round(tx * 0.5):g}")
            self.var_goto_y.set(f"{round(ty * 0.5):g}")

        if clamp_pattern:
            try:
                cur_w = float(self.var_exp_w.get() or 100.0)
                cur_h = float(self.var_exp_h.get() or 100.0)
                cur_ox = float(self.var_orig_x.get() or 0.0)
                cur_oy = float(self.var_orig_y.get() or 0.0)
                cur_m = max(0.0, float(self.var_margin.get() or 20.0))
                if not (cur_w <= 100.0 and cur_h <= 100.0):
                    max_pat_w = max(40.0, tx - 2.0 * cur_m - 10.0)
                    max_pat_h = max(40.0, ty - 2.0 * cur_m - 10.0)
                    if cur_w > max_pat_w:
                        cur_w = round(max_pat_w, 0)
                        self.var_exp_w.set(f"{cur_w:g}")
                    if cur_h > max_pat_h:
                        cur_h = round(max_pat_h, 0)
                        self.var_exp_h.set(f"{cur_h:g}")
                    if cur_ox + cur_w + cur_m > tx or cur_ox - cur_m < 0.0:
                        cur_ox = max(cur_m, round(0.5 * (tx - cur_w), 1))
                        self.var_orig_x.set(f"{cur_ox:g}")
                    if cur_oy + cur_h + cur_m > ty or cur_oy - cur_m < 0.0:
                        cur_oy = max(cur_m, round(0.5 * (ty - cur_h), 1))
                        self.var_orig_y.set(f"{cur_oy:g}")
            except ValueError:
                pass
            self._push_setup_to_engine()

        if fit_bed:
            self.zoom_fit_bed()
            self._draw_bed_canvas()

    def on_select_machine_profile(self, _ev=None) -> None:
        if self.gantry.is_busy() or self.scanner.scan_phase == "SCANNING":
            self._rebuild_machine_profile_maps()
            messagebox.showwarning("Đổi Khổ Máy", "Không thể đổi khổ máy khi máy đang chạy hoặc đang quét! Hãy dừng máy trước.")
            return
        sel_lbl = self.var_machine_profile.get()
        pid = self._machine_label_to_id.get(sel_lbl, "")
        if not pid or pid == "custom_active":
            return
        try:
            old_ip = self.cfg.board_ip
            self.cfg.apply_machine_profile(pid)
            self.cfg.save()
            if self.cfg.board_ip != old_ip and self.cfg.connection_mode == "remote_board":
                self.gantry.probe_remote_board(quiet=True)
                self.var_cam_url.set(self.cfg.get_effective_camera_url())
                if self.camera_mgr.enabled:
                    self.camera_mgr.reconnect()
            self.gantry.on_machine_dimensions_changed()
            self._refresh_machine_size_ui(clamp_pattern=True, fit_bed=True)
        except Exception as exc:
            self._rebuild_machine_profile_maps()
            messagebox.showwarning("Chọn Khổ Máy", str(exc))

    def open_machine_size_dialog(self) -> None:
        """Dedicated Multi-Machine Bed Size Declaration & Workshop Profile Manager."""
        if self.gantry.is_busy() or self.scanner.scan_phase == "SCANNING":
            messagebox.showwarning("Khai Báo Khổ Máy", "Vui lòng chờ máy dừng hẳn trước khi khai báo hoặc đổi khổ máy!")
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("📐 Khai Báo & Quản Lý Nhiều Khổ Máy CNC")
        dlg.configure(bg=C_BG_CARD, padx=14, pady=12)
        dlg.geometry("560x485")
        dlg.transient(self.root)
        dlg.grab_set()

        tk.Label(
            dlg,
            text="📐 KHAI BÁO & QUẢN LÝ HỒ SƠ KHỔ MÁY CNC",
            bg=C_BG_CARD, fg="#67e8f9", font=("Segoe UI", 10, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 3))
        tk.Label(
            dlg,
            text="Lưu sẵn nhiều khổ máy trong xưởng (VD: 500×500, 600×900, 1000×1000, 1000×2000, 1300×2500...)\nđể chuyển đổi 1 chạm — tự đồng bộ bàn quét 2D, giới hạn hành trình & thông số bo điều khiển.",
            bg="#09111e", fg="#cbd5e1", font=("Segoe UI", 8), justify="left", anchor="w", padx=8, pady=6,
        ).pack(fill="x", pady=(0, 8))

        # Top Profile Picker + New / Delete buttons
        sel_box = tk.Frame(dlg, bg="#0c1626", padx=8, pady=7, highlightbackground="#203656", highlightthickness=1)
        sel_box.pack(fill="x", pady=(0, 8))
        tk.Label(sel_box, text="Hồ sơ máy đã lưu:", bg="#0c1626", fg="#93c5fd", font=("Segoe UI", 8, "bold")).pack(anchor="w")

        r_sel = tk.Frame(sel_box, bg="#0c1626")
        r_sel.pack(fill="x", pady=(3, 0))

        v_prof_choice = tk.StringVar(value="")
        cb_prof = ttk.Combobox(r_sel, textvariable=v_prof_choice, state="readonly", width=38)
        cb_prof.pack(side="left", fill="x", expand=True, padx=(0, 6))

        # Form Variables
        cur_p = self.cfg.get_active_machine_profile_dict()
        state_pid = {"id": cur_p["profile_id"]}
        v_mname = tk.StringVar(value=str(cur_p.get("machine_name") or self.cfg.machine_name))
        v_bw = tk.StringVar(value=f"{self.cfg.bed_width_x_mm:g}")
        v_bl = tk.StringVar(value=f"{self.cfg.bed_length_y_mm:g}")
        v_tx = tk.StringVar(value=f"{self.cfg.max_travel_x_mm:g}")
        v_ty = tk.StringVar(value=f"{self.cfg.max_travel_y_mm:g}")
        v_clear = tk.StringVar(value=f"{max(0.0, self.cfg.bed_width_x_mm - self.cfg.max_travel_x_mm):g}")
        v_spx = tk.StringVar(value=f"{self.cfg.steps_per_mm_x:g}")
        v_spy = tk.StringVar(value=f"{self.cfg.steps_per_mm_y:g}")
        v_ip = tk.StringVar(value=str(cur_p.get("board_ip") or ""))

        prof_map: Dict[str, Dict[str, Any]] = {}
        builtin_ids = {p["profile_id"] for p in DEFAULT_LAK_MACHINE_PROFILES}

        def _reload_combo_list(select_pid: Optional[str] = None) -> None:
            prof_map.clear()
            for p in self.cfg.get_all_machine_profiles():
                prof_map[p["name"]] = p
            cb_prof.configure(values=list(prof_map.keys()))
            target_id = select_pid or state_pid["id"]
            for nm, p in prof_map.items():
                if p["profile_id"] == target_id:
                    v_prof_choice.set(nm)
                    break

        def _load_profile_into_form(p: Dict[str, Any]) -> None:
            state_pid["id"] = p["profile_id"]
            v_mname.set(str(p.get("machine_name") or p["name"].split("•")[0].strip()))
            bw_v = float(p["bed_width_x_mm"])
            bl_v = float(p["bed_length_y_mm"])
            tx_v = float(p["max_travel_x_mm"])
            ty_v = float(p["max_travel_y_mm"])
            v_bw.set(f"{bw_v:g}")
            v_bl.set(f"{bl_v:g}")
            v_tx.set(f"{tx_v:g}")
            v_ty.set(f"{ty_v:g}")
            v_clear.set(f"{max(0.0, bw_v - tx_v):g}")
            v_spx.set(f"{float(p.get('steps_per_mm_x', self.cfg.steps_per_mm_x)):g}")
            v_spy.set(f"{float(p.get('steps_per_mm_y', self.cfg.steps_per_mm_y)):g}")
            v_ip.set(str(p.get("board_ip") or ""))
            btn_del.configure(state="normal" if p["profile_id"] not in builtin_ids else "disabled")

        def _on_pick_prof(_ev=None) -> None:
            p = prof_map.get(v_prof_choice.get())
            if p:
                _load_profile_into_form(p)

        def _on_new_machine() -> None:
            state_pid["id"] = ""  # Empty = create new custom profile ID on save!
            v_prof_choice.set("➕ [Đang khai báo hồ sơ khổ máy mới...]")
            v_mname.set("LAK-MÁY-MỚI")
            v_bw.set("800")
            v_bl.set("1200")
            v_clear.set("150")
            v_tx.set("650")
            v_ty.set("1050")
            btn_del.configure(state="disabled")
            ent_name.focus_set()
            ent_name.selection_range(0, "end")

        def _on_delete_machine() -> None:
            pid = state_pid["id"]
            if not pid or pid in builtin_ids:
                return
            if not messagebox.askyesno("Xóa Hồ Sơ Máy", f"Bạn có chắc muốn xóa hồ sơ '{v_mname.get()}'?", parent=dlg):
                return
            self.cfg.delete_custom_machine_profile(pid)
            self.gantry.on_machine_dimensions_changed()
            self._refresh_machine_size_ui(clamp_pattern=True, fit_bed=True)
            new_cur = self.cfg.get_active_machine_profile_dict()
            _reload_combo_list(new_cur["profile_id"])
            _load_profile_into_form(new_cur)

        self._make_btn(r_sel, "➕ Máy Mới", _on_new_machine, bg=C_EMER_BTN, fg="#fff", font_sz=8, padx=8, pady=2).pack(side="left", padx=2)
        btn_del = self._make_btn(r_sel, "🗑 Xóa", _on_delete_machine, bg="#7f1d1d", fg="#fca5a5", font_sz=8, padx=7, pady=2)
        btn_del.pack(side="left", padx=(2, 0))
        cb_prof.bind("<<ComboboxSelected>>", _on_pick_prof)

        # Form Grid
        frm = tk.Frame(dlg, bg=C_BG_CARD)
        frm.pack(fill="x")
        frm.grid_columnconfigure(1, weight=1)
        frm.grid_columnconfigure(3, weight=1)

        tk.Label(frm, text="Tên / Mã Máy:", bg=C_BG_CARD, fg="#fbbf24", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        ent_name = self._make_entry(frm, v_mname, width=28)
        ent_name.grid(row=0, column=1, columnspan=3, sticky="ew", pady=4, padx=(6, 0))

        tk.Label(frm, text="Khổ Bàn / Khung X (mm):", bg=C_BG_CARD, fg=C_TXT_MAIN, font=("Segoe UI", 8, "bold")).grid(row=1, column=0, sticky="w", pady=4)
        self._make_entry(frm, v_bw, width=10).grid(row=1, column=1, sticky="ew", pady=4, padx=(6, 12))
        tk.Label(frm, text="Khổ Bàn / Khung Y (mm):", bg=C_BG_CARD, fg=C_TXT_MAIN, font=("Segoe UI", 8, "bold")).grid(row=1, column=2, sticky="w", pady=4)
        self._make_entry(frm, v_bl, width=10).grid(row=1, column=3, sticky="ew", pady=4, padx=(6, 0))

        # Helper Row: Quick compute Working Travel from Bed Size
        calc_row = tk.Frame(dlg, bg="#09111e", padx=8, pady=5, highlightbackground="#1e314d", highlightthickness=1)
        calc_row.pack(fill="x", pady=5)
        tk.Label(calc_row, text="Tính nhanh Hành trình:", bg="#09111e", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left")

        def _calc_travel_minus_clear() -> None:
            try:
                bw_f = float(v_bw.get().replace(",", "."))
                bl_f = float(v_bl.get().replace(",", "."))
                cl_f = max(0.0, float(v_clear.get().replace(",", ".") or 0.0))
                v_tx.set(f"{max(50.0, bw_f - cl_f):g}")
                v_ty.set(f"{max(50.0, bl_f - cl_f):g}")
            except ValueError:
                pass

        def _calc_travel_equal_bed() -> None:
            try:
                bw_f = float(v_bw.get().replace(",", "."))
                bl_f = float(v_bl.get().replace(",", "."))
                v_clear.set("0")
                v_tx.set(f"{max(50.0, bw_f):g}")
                v_ty.set(f"{max(50.0, bl_f):g}")
            except ValueError:
                pass

        self._make_btn(calc_row, "= Bằng Khổ Bàn", _calc_travel_equal_bed, bg="#17253d", fg="#67e8f9", font_sz=8, padx=6, pady=2).pack(side="right", padx=(4, 0))
        self._make_btn(calc_row, "⬇ Trừ Bì Cơ Khí:", _calc_travel_minus_clear, bg=C_CYAN_BTN, fg="#fff", font_sz=8, padx=6, pady=2).pack(side="left", padx=(6, 4))
        self._make_entry(calc_row, v_clear, width=5).pack(side="left")
        tk.Label(calc_row, text="mm", bg="#09111e", fg=C_TXT_MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(3, 0))

        frm2 = tk.Frame(dlg, bg=C_BG_CARD)
        frm2.pack(fill="x")
        frm2.grid_columnconfigure(1, weight=1)
        frm2.grid_columnconfigure(3, weight=1)

        tk.Label(frm2, text="Hành trình thực X (mm):", bg=C_BG_CARD, fg="#34d399", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        self._make_entry(frm2, v_tx, width=10).grid(row=0, column=1, sticky="ew", pady=4, padx=(6, 12))
        tk.Label(frm2, text="Hành trình thực Y (mm):", bg=C_BG_CARD, fg="#34d399", font=("Segoe UI", 8, "bold")).grid(row=0, column=2, sticky="w", pady=4)
        self._make_entry(frm2, v_ty, width=10).grid(row=0, column=3, sticky="ew", pady=4, padx=(6, 0))

        tk.Label(frm2, text="Steps/mm Trục X:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=1, column=0, sticky="w", pady=4)
        self._make_entry(frm2, v_spx, width=10).grid(row=1, column=1, sticky="ew", pady=4, padx=(6, 12))
        tk.Label(frm2, text="Steps/mm Trục Y:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=1, column=2, sticky="w", pady=4)
        self._make_entry(frm2, v_spy, width=10).grid(row=1, column=3, sticky="ew", pady=4, padx=(6, 0))

        tk.Label(frm2, text="IP Bo riêng (để trống = giữ IP hiện tại):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=2, column=0, columnspan=2, sticky="w", pady=4)
        self._make_entry(frm2, v_ip, width=18).grid(row=2, column=2, columnspan=2, sticky="ew", pady=4, padx=(6, 0))

        _reload_combo_list(cur_p["profile_id"])
        _load_profile_into_form(cur_p)

        def _save_and_apply() -> None:
            try:
                bw_val = float(v_bw.get().replace(",", "."))
                bl_val = float(v_bl.get().replace(",", "."))
                tx_val = float(v_tx.get().replace(",", "."))
                ty_val = float(v_ty.get().replace(",", "."))
                spx_val = float(v_spx.get().replace(",", "."))
                spy_val = float(v_spy.get().replace(",", "."))
                old_ip = self.cfg.board_ip
                saved_entry = self.cfg.upsert_machine_profile(
                    profile_id=state_pid["id"] or None,
                    machine_label=v_mname.get(),
                    bed_width_x_mm=bw_val,
                    bed_length_y_mm=bl_val,
                    max_travel_x_mm=tx_val,
                    max_travel_y_mm=ty_val,
                    steps_per_mm_x=spx_val,
                    steps_per_mm_y=spy_val,
                    board_ip=v_ip.get(),
                )
                if self.cfg.board_ip != old_ip and self.cfg.connection_mode == "remote_board":
                    self.gantry.probe_remote_board(quiet=True)
                    self.var_cam_url.set(self.cfg.get_effective_camera_url())
                    if self.camera_mgr.enabled:
                        self.camera_mgr.reconnect()
                self.gantry.on_machine_dimensions_changed()
                self._refresh_machine_size_ui(clamp_pattern=True, fit_bed=True)
                dlg.destroy()
            except Exception as exc:
                messagebox.showwarning("Lỗi Khai Báo Khổ Máy", str(exc), parent=dlg)

        bb = tk.Frame(dlg, bg=C_BG_CARD)
        bb.pack(fill="x", side="bottom", pady=(10, 0))
        self._make_btn(bb, "💾 Lưu & Áp Dụng Khổ Máy Này", _save_and_apply, bg=C_EMER_BTN, fg="#fff", font_sz=9, padx=10, pady=5).pack(side="right")
        self._make_btn(bb, "Đóng", dlg.destroy, font_sz=8, padx=8, pady=5).pack(side="right", padx=6)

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
        if w <= 100.0 and h <= 100.0:
            self._auto_cam_dismissed = False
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
        self._auto_cam_dismissed = False
        self._push_setup_to_engine()
        eb = self.scanner.setup.predict_envelope(self.cfg)["scan_envelope_mm"]
        self._safe_call(lambda: self.gantry.dry_run_envelope_async(
            eb["clamped_x_min"], eb["clamped_y_min"], eb["clamped_x_max"], eb["clamped_y_max"]
        ))

    def on_start_scan(self) -> None:
        self._auto_cam_dismissed = False
        self._push_setup_to_engine()
        is_single = bool(self.scanner.setup.predict_envelope(self.cfg).get("single_frame_mode", False))
        self._pending_zoom_single_shot = is_single
        self._safe_call(self.scanner.start_realtime_scan)

    def on_toggle_glare_reference(self) -> None:
        self.scanner.toggle_strong_antishadow_mode()

    def on_apply_grid_and_scale(self, _ev=None) -> None:
        """Applies customizable Grid Size (mm) and Scale multiplier (supports '9,8/10', '10/9,8', '0,98', '1.02') live!"""
        try:
            g_str = (self.var_grid_mm.get() or "10").strip().replace(",", ".")
            cell_mm = max(0.5, min(500.0, float(g_str)))
            scale_val = LAKMachineConfig.parse_scale_input(self.var_scale_ratio.get(), fallback=self.cfg.manual_scale_factor)
            self.var_grid_mm.set(f"{cell_mm:g}")
            self.var_scale_ratio.set(f"{scale_val:.4f}".rstrip("0").rstrip(".") if scale_val != 1.0 else "1.0")
            self.scanner.set_grid_and_scale(
                grid_visible=bool(self.var_grid_on.get()),
                grid_size_mm=cell_mm,
                manual_scale_factor=scale_val,
            )
            self.lbl_scale_hint.configure(
                text=f"Đang áp dụng: Ô lưới = {self.cfg.grid_size_mm:g} mm • Tỷ lệ Scale = ×{self.cfg.manual_scale_factor:.4f} (Nhập VD: 9,8/10 hoặc 10/9,8)",
                fg="#34d399" if abs(scale_val - 1.0) > 1e-5 else "#94a3b8",
            )
            self._draw_bed_canvas()
            self._draw_camera_canvas()
        except Exception as exc:
            messagebox.showwarning("Thông Số Lưới & Tỷ Lệ Scale", f"Giá trị nhập chưa hợp lệ:\n{exc}\n\nVí dụ hợp lệ: Ô lưới = 10 | Scale = 9,8/10 hoặc 10/9,8 hoặc 0,98")

    def open_scale_calibration_dialog(self) -> None:
        """1-Click 1:1 Caliper Scale Calibration Dialog for exact real-world millimeter output."""
        sc = self.scanner.get_scan_snapshot()
        m = sc.get("metrics")
        if not m:
            messagebox.showinfo(
                "Hiệu Chuẩn Kích Thước 1:1",
                "Hãy đặt 1 vật mẫu đã biết kích thước (ví dụ bánh răng, thước hoặc khối chuẩn) dưới Camera,\n"
                "bấm '📸 BẮT BIÊN' (hoặc Quét) 1 lần để có số 'Thực đo', sau đó bấm '📏 Chuẩn 1:1' để khóa tỉ lệ chính xác!",
            )
            return

        mb = m["measured_bbox_mm"]
        cw, ch = float(mb["width_x"]), float(mb["length_y"])
        cavg = 0.5 * (cw + ch)

        dlg = tk.Toplevel(self.root)
        dlg.title("📏 Hiệu Chuẩn Kích Thước Thực 1:1 Theo Thước Cặp")
        dlg.configure(bg=C_BG_CARD, padx=14, pady=12)
        dlg.geometry("470x340")
        dlg.transient(self.root)
        dlg.grab_set()

        tk.Label(
            dlg,
            text="HIỆU CHUẨN TỈ LỆ QUANG HỌC CAMERA 1:1",
            bg=C_BG_CARD, fg="#67e8f9", font=("Segoe UI", 10, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 4))
        tk.Label(
            dlg,
            text=f"App đang đo mẫu hiện tại:  Rộng X = {cw:.2f} mm  |  Dài Y = {ch:.2f} mm  (TB = {cavg:.2f} mm)\n"
                 f"FOV đang lưu: {self.cfg.fov_x_mm:.2f} × {self.cfg.fov_y_mm:.2f} mm  @  Độ cao Cam Z = {self.cfg.lens_height_z_mm:.1f} mm",
            bg="#09111e", fg="#cbd5e1", font=("Consolas", 8), justify="left", anchor="w", padx=8, pady=6,
        ).pack(fill="x", pady=(0, 10))

        axis_map = {
            f"Đường kính / Trung bình X-Y (đang đo {cavg:.2f} mm)": "AVG",
            f"Theo chiều Rộng X (đang đo {cw:.2f} mm)": "X",
            f"Theo chiều Dài Y (đang đo {ch:.2f} mm)": "Y",
        }
        v_ax = tk.StringVar(value=list(axis_map.keys())[0])
        v_real = tk.StringVar(value=f"{round(cavg, 1)}")
        v_thk = tk.StringVar(value=self.var_thickness.get() or str(self.scanner.setup.thickness_mm))
        v_zcam = tk.StringVar(value=str(self.cfg.lens_height_z_mm))

        f_grid = tk.Frame(dlg, bg=C_BG_CARD)
        f_grid.pack(fill="x")
        f_grid.grid_columnconfigure(1, weight=1)

        tk.Label(f_grid, text="Chiều đối chiếu:", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=0, column=0, sticky="w", pady=4)
        ttk.Combobox(f_grid, textvariable=v_ax, state="readonly", values=list(axis_map.keys()), width=36).grid(row=0, column=1, sticky="ew", pady=4, padx=(6, 0))

        tk.Label(f_grid, text="Kích thước THỰC TẾ (thước cặp mm):", bg=C_BG_CARD, fg="#fbbf24", font=("Segoe UI", 8, "bold")).grid(row=1, column=0, sticky="w", pady=4)
        self._make_entry(f_grid, v_real, width=14).grid(row=1, column=1, sticky="w", pady=4, padx=(6, 0))

        tk.Label(f_grid, text="Bề dày thực của mẫu này (mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=2, column=0, sticky="w", pady=4)
        self._make_entry(f_grid, v_thk, width=14).grid(row=2, column=1, sticky="w", pady=4, padx=(6, 0))

        tk.Label(f_grid, text="Độ cao ống kính Cam tới bàn Z (mm):", bg=C_BG_CARD, fg=C_TXT_MUTED, font=("Segoe UI", 8)).grid(row=3, column=0, sticky="w", pady=4)
        self._make_entry(f_grid, v_zcam, width=14).grid(row=3, column=1, sticky="w", pady=4, padx=(6, 0))

        def _apply_cal():
            try:
                real_val = float(v_real.get())
                thk_val = max(0.0, float(v_thk.get()))
                z_val = max(45.0, float(v_zcam.get()))
                ax_code = axis_map.get(v_ax.get(), "AVG")
                self.var_thickness.set(str(thk_val))
                snap = self.scanner.calibrate_scale_from_current_scan(
                    known_size_mm=real_val,
                    axis=ax_code,
                    sample_thickness_mm=thk_val,
                    lens_height_z_mm=z_val,
                )
                self.zoom_fit_captured_contour()
                nm = snap["metrics"]["measured_bbox_mm"]
                dlg.destroy()
                messagebox.showinfo(
                    "Đã Khóa Chuẩn Kích Thước 1:1",
                    f"Hiệu chuẩn thành công và đã lưu vào cấu hình máy!\n\n"
                    f"• Kích thước mẫu sau hiệu chuẩn: {nm['width_x']:.2f} × {nm['length_y']:.2f} mm\n"
                    f"• Khung nhìn FOV chuẩn mới: {self.cfg.fov_x_mm:.2f} × {self.cfg.fov_y_mm:.2f} mm\n\n"
                    f"(Lưu ý: Hãy giữ cố định độ cao lắp Camera Z = {z_val:.1f} mm để mọi lần quét sau luôn chuẩn 1:1!)",
                )
            except Exception as exc:
                messagebox.showwarning("Lỗi Hiệu Chuẩn 1:1", str(exc), parent=dlg)

        b_row = tk.Frame(dlg, bg=C_BG_CARD)
        b_row.pack(fill="x", side="bottom", pady=(10, 0))
        self._make_btn(b_row, "✓ Áp Dụng & Lưu Chuẩn 1:1", _apply_cal, bg=C_EMER_BTN, fg="#fff", font_sz=9, padx=10, pady=6).pack(side="right")
        self._make_btn(b_row, "Đóng", dlg.destroy, font_sz=8, padx=8, pady=6).pack(side="right", padx=6)

    def zoom_fit_captured_contour(self) -> None:
        sc = self.scanner.get_scan_snapshot()
        pts = sc.get("outer_smoothed") or sc.get("raw_outer_pts") or []
        if len(pts) < 3:
            return
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        w_c = max(240, self.bed_canvas.winfo_width())
        h_c = max(200, self.bed_canvas.winfo_height())
        pad = 36.0
        ew = max(4.0, (x_max - x_min) * 1.18)
        eh = max(4.0, (y_max - y_min) * 1.18)
        self.v_scale = max(0.02, min(120.0, min((w_c - 2 * pad) / ew, (h_c - 2 * pad) / eh)))
        self.v_off_x = 0.5 * (w_c - (x_min + x_max) * self.v_scale)
        self.v_off_y = 0.5 * (h_c - (y_min + y_max) * self.v_scale)
        self._last_bed_draw_sig = None

    def on_zoom_fit_pattern_or_envelope(self) -> None:
        """Smart Fit: zooms tightly to actual scanned 2D contour if present; otherwise fits predicted pattern envelope!"""
        sc = self.scanner.get_scan_snapshot()
        pts = sc.get("outer_smoothed") or sc.get("raw_outer_pts") or []
        if len(pts) >= 3:
            self.zoom_fit_captured_contour()
        else:
            self.zoom_fit_envelope()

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
        h_c = max(200, self.bed_canvas.winfo_height())
        pad = 34.0
        self.v_scale = max(0.02, min(180.0, min((w_c - 2 * pad) / self.cfg.max_travel_x_mm, (h_c - 2 * pad) / self.cfg.max_travel_y_mm)))
        self.v_off_x = 0.5 * (w_c - self.cfg.max_travel_x_mm * self.v_scale)
        self.v_off_y = 0.5 * (h_c - self.cfg.max_travel_y_mm * self.v_scale)
        self._last_bed_draw_sig = None

    def zoom_fit_envelope(self) -> None:
        eb = self.scanner.setup.predict_envelope(self.cfg)["scan_envelope_mm"]
        w_c = max(240, self.bed_canvas.winfo_width())
        h_c = max(200, self.bed_canvas.winfo_height())
        pad = 38.0
        ew = max(20.0, eb["width_x"])
        eh = max(20.0, eb["length_y"])
        self.v_scale = max(0.02, min(180.0, min((w_c - 2 * pad) / ew, (h_c - 2 * pad) / eh)))
        self.v_off_x = 0.5 * (w_c - (eb["x_min"] + eb["x_max"]) * self.v_scale)
        self.v_off_y = 0.5 * (h_c - (eb["y_min"] + eb["y_max"]) * self.v_scale)
        self._last_bed_draw_sig = None

    def _zoom_center(self, factor: float) -> None:
        cx = 0.5 * max(240, self.bed_canvas.winfo_width())
        cy = 0.5 * max(200, self.bed_canvas.winfo_height())
        self._zoom_at(cx, cy, factor)

    def toggle_measure_tool(self) -> None:
        self.measure_active = not self.measure_active
        self.measure_pts = []
        self.btn_measure.configure(bg=C_CYAN_BTN if self.measure_active else "#1a2a44")
        self._last_bed_draw_sig = None

    def _on_canvas_wheel(self, event) -> str:
        steps = max(1, abs(int(event.delta)) // 120) if getattr(event, "delta", 0) else 1
        step_f = (1.26 ** steps) if event.delta > 0 else (1.0 / (1.26 ** steps))
        self._zoom_at(event.x, event.y, step_f)
        return "break"

    def _zoom_at(self, sx: float, sy: float, factor: float) -> None:
        wx, wy = self.screen_to_world(sx, sy)
        # Wide AutoCAD-grade 9,000x zoom range: 0.02 px/mm (large bed overview) up to 180.0 px/mm (sub-0.1mm detail!)
        self.v_scale = max(0.02, min(180.0, self.v_scale * factor))
        nx, ny = self.world_to_screen(wx, wy)
        self.v_off_x += sx - nx
        self.v_off_y -= sy - ny
        self._last_bed_draw_sig = None
        self._draw_bed_canvas()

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
        eff_cam_u = self.cfg.get_effective_camera_url()
        if not self.cfg.camera_url and self.var_cam_url.get() != eff_cam_u and self.root.focus_get() is not getattr(self, "_ent_cam_url", None):
            self.var_cam_url.set(eff_cam_u)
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
            text=f"{'🔒' if g['motors_enabled'] else '🔓'} Step42",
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

        # Step 1 Envelope Prediction (+ Small Object <= 100mm Full-Cam No-Scan Mode!)
        env = sc["envelope"]
        eb = env["scan_envelope_mm"]
        is_single_shot = bool(env.get("single_frame_mode", False))
        if is_single_shot:
            pb = env["pattern_box_mm"]
            self.lbl_pred_env.configure(
                text=f"Vật nhỏ {pb['width_x']:.0f}×{pb['length_y']:.0f} mm (≤100mm): Hiện trọn Full Cam — Không cần quét trục!"
            )
            self.lbl_pred_eta.configure(
                text="Chụp tĩnh HD 1 khung (~0.3 giây, 0 mm chạy máy) • Đã bật lọc ánh đèn bàn đen",
                fg="#34d399",
            )
            if self.badge_env_fit:
                self.badge_env_fit.configure(text="📸 Full Cam ≤100mm", bg="#0e7490", fg="#ffffff")
            self.btn_dry_run.configure(state="disabled")
            self.btn_start_scan.configure(text="📸 BẮT BIÊN (≤100mm)", bg="#0891b2")
        else:
            self.btn_dry_run.configure(state="normal")
            self.btn_start_scan.configure(text="▶ QUÉT REALTIME", bg=C_EMER_BTN)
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

        if self.scanner.has_glare_reference:
            self.btn_glare_ref.configure(text="🔥 Khử Bóng: MẠNH", bg="#065f46", fg="#a7f3d0")
        else:
            self.btn_glare_ref.configure(text="✨ Khử Bóng: CHUẨN", bg="#17253d", fg="#fde68a")

        is_scanning = sc["phase"] == "SCANNING"
        if is_scanning:
            self.btn_start_scan.pack_forget()
            self.btn_abort_scan.pack(side="left", fill="x", expand=True)
        else:
            self.btn_abort_scan.pack_forget()
            self.btn_start_scan.pack(side="left", fill="x", expand=True)
            if getattr(self, "_pending_zoom_single_shot", False) and sc["phase"] == "REVIEW_READY":
                self._pending_zoom_single_shot = False
                self.zoom_fit_captured_contour()

        # Automatically open 1/2-screen Center Camera Dock during Scan / Dry-Run / <=100mm Full-Cam mode (unless dismissed)!
        auto_scan_cam = (st in ("RUN", "SCANNING")) or (is_single_shot and not self._auto_cam_dismissed)
        machine_active = auto_scan_cam or (st == "JOG")
        self.camera_mgr.set_auto_machine_view(machine_active)
        want_dock = bool(self.camera_mgr.manual_view_on or auto_scan_cam)
        self._sync_center_cam_dock_visibility(want_dock)

        # Step 2 Progress & Metrics
        self.prog_bar["value"] = sc["progress_pct"]
        self.lbl_scan_status.configure(text=f"{sc['progress_pct']:.1f}% — {sc['substage'] or ('Sẵn sàng bắt biên Full Cam ≤100mm' if is_single_shot else 'Sẵn sàng quét')}")
        short_chip = "RV1106" if self.cfg.controller_chip == "luckfox_rv1106" else ("Pi 4B" if self.cfg.controller_chip == "raspberry_pi_4" else "Pi 3")
        cst = self.camera_mgr.get_status()
        self._refresh_cam_toggle_buttons()

        rot_tag = "180°" if (self.cfg.camera_flip_h and self.cfg.camera_flip_v) else "0°"
        if cst["enabled"] and (machine_active or cst["manual_view_on"]):
            res_txt = cst.get("resolution") or f"{self.cfg.cam_w}×{self.cfg.cam_h}"
            edge_l = self.scanner._last_cam_edge
            if (is_scanning or is_single_shot) and edge_l:
                d_str = f"{edge_l['nearest_dist_mm']:.1f}mm" if edge_l["nearest_dist_mm"] < 900 else "--"
                self.lbl_cam_info.configure(
                    text=f"{short_chip} ({rot_tag}) • {res_txt} • Mép: {d_str} ({'BẮT MÉP' if edge_l['edge_locked'] else 'Đã lọc nền'})",
                    fg="#34d399" if edge_l["edge_locked"] else "#67e8f9",
                )
            else:
                self.lbl_cam_info.configure(
                    text=f"{short_chip} ({rot_tag}) • {res_txt} • LIVE {cst['fps']:.0f} FPS",
                    fg="#34d399" if cst["is_real_hardware"] else "#67e8f9",
                )
        elif self._is_real_machine_mode():
            self.lbl_cam_info.configure(
                text=f"{short_chip} ({rot_tag}) • Tự mở 1/2 khung CAD khi Quét",
                fg=C_TXT_MUTED,
            )
        else:
            self.lbl_cam_info.configure(
                text=f"{short_chip} (Mô phỏng) • Mép: {cam['nearest_edge_dist_mm']:.1f} mm",
                fg="#34d399" if cam["edge_locked"] else C_TXT_MUTED,
            )

        if want_dock:
            if cst["manual_view_on"] and not is_scanning:
                self.lbl_cam_dock_title.configure(text="📷 CAM THÔ (KHÔNG DETECT)")
            else:
                self.lbl_cam_dock_title.configure(text="📷 CAM QUÉT (1/2 KHUNG CAD)")
            self.lbl_live_cam_badge.configure(
                text=f"{rot_tag} • {cst['fps']:.0f} FPS",
                bg="#064e3b" if cst["is_real_hardware"] else "#164e63",
                fg="#34d399" if cst["is_real_hardware"] else "#67e8f9",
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
            text="✓ ĐÃ DUYỆT (Hủy)" if sc["approved_ok"] else "✓ DUYỆT BIÊN OKEI",
            bg=C_EMER_BTN if sc["approved_ok"] else "#1e293b",
            fg="#ffffff" if sc["approved_ok"] else "#fde68a",
        )
        can_export = has_contour and sc["approved_ok"] and (not is_scanning)
        self.btn_export_dxf.configure(state="normal" if can_export else "disabled")
        self.btn_export_dwg.configure(state="normal" if can_export else "disabled")

    def _draw_bed_canvas(self, force: bool = False) -> None:
        c = self.bed_canvas
        w_can = max(200, c.winfo_width())
        h_can = max(180, c.winfo_height())
        max_x, max_y = self.cfg.max_travel_x_mm, self.cfg.max_travel_y_mm
        sc = self.scanner.get_scan_snapshot()
        mx, my = self.gantry.mpos_mm
        env = sc["envelope"]
        eb = env["scan_envelope_mm"]

        # Fast dirty-signature check: skips recreating 150+ Tkinter canvas items 25 times/sec when idle!
        bed_sig = (
            w_can, h_can,
            round(self.v_scale, 5), round(self.v_off_x, 1), round(self.v_off_y, 1),
            round(max_x, 1), round(max_y, 1), round(self.cfg.bed_width_x_mm, 1), round(self.cfg.bed_length_y_mm, 1),
            round(mx, 2), round(my, 2),
            round(self.gantry.wcs_offset_x_mm, 2), round(self.gantry.wcs_offset_y_mm, 2),
            bool(self.gantry.ring_led_on),
            sc["phase"], sc["approved_ok"],
            len(sc["raw_outer_pts"]),
            tuple(sc["raw_outer_pts"][-1]) if sc["raw_outer_pts"] else (),
            len(sc["outer_smoothed"]),
            tuple((h["id"], h["enabled"], len(h["points"])) for h in sc["holes_smoothed"]),
            round(eb["x_min"], 1), round(eb["y_min"], 1), round(eb["x_max"], 1), round(eb["y_max"], 1),
            bool(self.var_grid_on.get()), round(self.cfg.grid_size_mm, 3), round(self.cfg.manual_scale_factor, 5),
            bool(self.show_gantry_var.get()), bool(self.show_envelope_var.get()),
            bool(self.show_raw_var.get()), bool(self.show_cad_var.get()),
            self.measure_active, tuple(self.measure_pts),
            (round(self.mouse_world_mm[0], 2), round(self.mouse_world_mm[1], 2)) if (self.measure_active and self.mouse_world_mm) else None,
        )
        if (not force) and (bed_sig == self._last_bed_draw_sig):
            return
        self._last_bed_draw_sig = bed_sig

        c.delete("all")
        x0_s, y0_s = self.world_to_screen(0.0, 0.0)
        x1_s, y1_s = self.world_to_screen(max_x, max_y)

        # Draw outer physical machine bed frame if larger than active working travel
        over_x = max(0.0, self.cfg.bed_width_x_mm - max_x) * 0.5
        over_y = max(0.0, self.cfg.bed_length_y_mm - max_y) * 0.5
        if over_x > 1.0 or over_y > 1.0:
            fx0, fy0 = self.world_to_screen(-over_x, -over_y)
            fx1, fy1 = self.world_to_screen(max_x + over_x, max_y + over_y)
            c.create_rectangle(fx0, fy1, fx1, fy0, fill="#091119", outline="#283d5c", width=1.0, dash=(4, 4))

        c.create_rectangle(x0_s, y1_s, x1_s, y0_s, fill="#0d1a1b", outline="#2dd4bf", width=1.5)
        rail_w = max(4.0, min(36.0, 20.0 * self.v_scale))
        c.create_rectangle(x0_s - rail_w - 2, y1_s - 4, x0_s - 2, y0_s + 4, fill="#334155", outline="#475569")
        c.create_rectangle(x1_s + 2, y1_s - 4, x1_s + rail_w + 2, y0_s + 4, fill="#334155", outline="#475569")

        if self.var_grid_on.get():
            base_cell = max(0.5, float(self.cfg.grid_size_mm))
            # AutoCAD-like adaptive grid across 0.02..180 px/mm (subdivides smoothly when zooming deep in, coarsens when zoomed out!)
            eff_step = base_cell
            if base_cell * self.v_scale >= 120.0:
                for sub_m in (0.1, 0.2, 0.5, 1.0):
                    if (base_cell * sub_m) * self.v_scale >= 22.0:
                        eff_step = base_cell * sub_m
                        break
            else:
                for mult in (1, 2, 5, 10, 20, 50, 100, 200):
                    if (base_cell * mult) * self.v_scale >= 10.0:
                        eff_step = base_cell * mult
                        break
                else:
                    eff_step = base_cell * 200.0

            wx_min_v, wy_max_v = self.screen_to_world(0, 0)
            wx_max_v, wy_min_v = self.screen_to_world(w_can, h_can)
            gx_start = max(0, int(math.floor(min(wx_min_v, wx_max_v) / eff_step)))
            gx_end = min(int(math.ceil(max_x / eff_step)), int(math.ceil(max(wx_min_v, wx_max_v) / eff_step)))
            gy_start = max(0, int(math.floor(min(wy_min_v, wy_max_v) / eff_step)))
            gy_end = min(int(math.ceil(max_y / eff_step)), int(math.ceil(max(wy_min_v, wy_max_v) / eff_step)))

            # Clip line drawing to visible screen rectangle so 180x deep zoom never sends huge off-screen coords to Tk!
            vis_y_top = max(-10.0, y1_s)
            vis_y_bot = min(float(h_can + 10), y0_s)
            vis_x_left = max(-10.0, x0_s)
            vis_x_right = min(float(w_can + 10), x1_s)

            major_every = 5
            lbl_every = max(1, int(math.ceil(48.0 / max(1.0, eff_step * self.v_scale))))
            for ki in range(gx_start, gx_end + 1):
                gx = ki * eff_step
                if gx > max_x + 1e-6:
                    break
                sx, _ = self.world_to_screen(gx, 0)
                is_maj = (ki % major_every == 0)
                c.create_line(sx, vis_y_top, sx, vis_y_bot, fill="#243f61" if is_maj else "#132234", width=1.0)
                if ki % lbl_every == 0:
                    c.create_text(sx, min(h_can - 10, max(12.0, y0_s + 11)), text=f"{gx:g}", fill="#7c93b6", font=("Consolas", 8))
            for kj in range(gy_start, gy_end + 1):
                gy = kj * eff_step
                if gy > max_y + 1e-6:
                    break
                _, sy = self.world_to_screen(0, gy)
                is_maj = (kj % major_every == 0)
                c.create_line(vis_x_left, sy, vis_x_right, sy, fill="#243f61" if is_maj else "#132234", width=1.0)
                if kj % lbl_every == 0:
                    c.create_text(max(22.0, min(w_can - 30.0, x0_s - rail_w - 18)), sy, text=f"{gy:g}", fill="#7c93b6", font=("Consolas", 8))

            hud_txt = (
                f"▦ Ô: {base_cell:g}mm"
                + (f" (chia {eff_step:g}mm)" if abs(eff_step - base_cell) > 1e-4 else "")
                + f" • Zoom: {self.v_scale:.2f} px/mm • Scale: ×{self.cfg.manual_scale_factor:.4f}"
            )
            c.create_text(w_can - 10, 12, anchor="ne", text=hud_txt, fill="#67e8f9", font=("Consolas", 8, "bold"))

        cam = self.scanner.get_camera_viewport_snapshot()

        # Only draw fake virtual sample template on 2D bed in offline pure-simulation mode!
        if (not self._is_real_machine_mode()) and self.show_virtual_var.get() and len(cam["template_outer_local"]) >= 3:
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

        # Draw Gantry X-Axis indicator UNDERNEATH scanned geometry, and auto-hide solid beam when viewing a scanned file!
        has_scanned_file = len(sc["raw_outer_pts"]) >= 3 or len(sc["outer_smoothed"]) >= 3
        hx_s, hy_s = self.world_to_screen(mx, my)
        bh = max(5.0, min(22.0, 20.0 * self.v_scale))
        # Subtle rail end-blocks ONLY on the outer Y rails (never blocking the bed interior!)
        c.create_rectangle(x0_s - rail_w - 2, hy_s - bh * 0.5, x0_s - 2, hy_s + bh * 0.5, fill="#475569", outline="#94a3b8")
        c.create_rectangle(x1_s + 2, hy_s - bh * 0.5, x1_s + rail_w + 2, hy_s + bh * 0.5, fill="#475569", outline="#94a3b8")

        if self.show_gantry_var.get() and (sc["phase"] == "SCANNING" or not has_scanned_file):
            # Subtle dashed wireframe X-guide (NO opaque bar covering the bed!)
            c.create_line(x0_s, hy_s, x1_s, hy_s, fill="#3b5275", width=1.2, dash=(6, 5))
            if self.gantry.ring_led_on:
                rl = max(10.0, 34.0 * self.v_scale)
                c.create_oval(hx_s - rl, hy_s - rl, hx_s + rl, hy_s + rl, outline="#fde047", width=1.5, dash=(4, 3))
            fw, fh_c = self.cfg.fov_x_mm * self.v_scale, self.cfg.fov_y_mm * self.v_scale
            c.create_rectangle(hx_s - fw * 0.5, hy_s - fh_c * 0.5, hx_s + fw * 0.5, hy_s + fh_c * 0.5, outline="#be185d", width=1.2, dash=(4, 4))
            c.create_line(hx_s - 7, hy_s, hx_s + 7, hy_s, fill="#f43f5e")
            c.create_line(hx_s, hy_s - 7, hx_s, hy_s + 7, fill="#f43f5e")

        if len(sc["raster_scanlines"]) >= 2 and sc["phase"] == "SCANNING":
            f_tr = []
            for px, py in sc["raster_scanlines"]:
                f_tr.extend(self.world_to_screen(px, py))
            c.create_line(*f_tr, fill="#1e3a5f", width=1.2, dash=(3, 3))

        # Scanned Raw Points & Smoothed 1:1 CAD Contour ALWAYS drawn ON TOP with zero obstruction!
        if self.show_raw_var.get() and len(sc["raw_outer_pts"]) >= 2:
            if sc["phase"] == "SCANNING":
                fl = []
                for px, py in sc["raw_outer_pts"]:
                    fl.extend(self.world_to_screen(px, py))
                c.create_polygon(*fl, fill="#0c2d27", outline="#34d399", width=2.4)
            step_dot = max(1, len(sc["raw_outer_pts"]) // 180)
            for px, py in sc["raw_outer_pts"][::step_dot]:
                sx, sy = self.world_to_screen(px, py)
                c.create_oval(sx - 2.2, sy - 2.2, sx + 2.2, sy + 2.2, fill="#facc15", outline="#090e17")
            for rh in sc["raw_holes"]:
                if rh.get("enabled", True) and len(rh["points"]) >= 3:
                    fh = []
                    for px, py in rh["points"]:
                        fh.extend(self.world_to_screen(px, py))
                    c.create_polygon(*fh, fill="#0d1a1b", outline="#fb7185", width=1.8)

        if self.show_cad_var.get() and sc["phase"] != "SCANNING" and len(sc["outer_smoothed"]) >= 3:
            fc = []
            for px, py in sc["outer_smoothed"]:
                fc.extend(self.world_to_screen(px, py))
            c.create_polygon(*fc, fill="", outline=C_EMERALD if sc["approved_ok"] else "#38bdf8", width=2.6)
            for hs in sc["holes_smoothed"]:
                if hs["enabled"] and len(hs["points"]) >= 3:
                    fh = []
                    for px, py in hs["points"]:
                        fh.extend(self.world_to_screen(px, py))
                    c.create_polygon(*fh, fill="#0d1a1b", outline="#f43f5e", width=2.0)

        wx0, wy0 = self.world_to_screen(self.gantry.wcs_offset_x_mm, self.gantry.wcs_offset_y_mm)
        c.create_line(wx0 - 7, wy0, wx0 + 7, wy0, fill=C_AMBER, width=1.5)
        c.create_line(wx0, wy0 - 7, wx0, wy0 + 7, fill=C_AMBER, width=1.5)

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

    @staticmethod
    def _blend_translucent_grid_rgb(
        rgb: np.ndarray,
        eff_fov_x: float,
        eff_fov_y: float,
        base_cell: float,
    ) -> Tuple[np.ndarray, float]:
        """
        Blends a whisper-thin, genuinely translucent (11% minor / 22% major alpha) millimeter grid
        directly in NumPy (< 0.12 ms, ZERO Tkinter vector line objects = ZERO camera lag!).
        """
        ih, iw = rgb.shape[:2]
        out = rgb if rgb.flags.writeable else rgb.copy()
        px_per_mm_x = float(iw) / max(5.0, eff_fov_x)
        px_per_mm_y = float(ih) / max(5.0, eff_fov_y)

        eff_cell = max(0.5, base_cell)
        for mult in (1, 2, 5, 10, 20):
            if (eff_cell * mult) * min(px_per_mm_x, px_per_mm_y) >= 4.0:
                eff_cell = eff_cell * mult
                break

        step_x = eff_cell * px_per_mm_x
        step_y = eff_cell * px_per_mm_y
        cx_p, cy_p = iw * 0.5, ih * 0.5
        nx_max = int(math.floor(cx_p / max(1.0, step_x)))
        ny_max = int(math.floor(cy_p / max(1.0, step_y)))

        minor_xs, major_xs = [], []
        for kx in range(-nx_max, nx_max + 1):
            px = int(round(cx_p + kx * step_x))
            if 0 <= px < iw:
                if kx == 0 or (kx % 5 == 0):
                    major_xs.append(px)
                else:
                    minor_xs.append(px)

        minor_ys, major_ys = [], []
        for ky in range(-ny_max, ny_max + 1):
            py = int(round(cy_p - ky * step_y))
            if 0 <= py < ih:
                if ky == 0 or (ky % 5 == 0):
                    major_ys.append(py)
                else:
                    minor_ys.append(py)

        # Delicate 10% alpha dotted/dashed minor lines (barely-there optical viewfinder hairlines!)
        c_min = np.array([175, 225, 245], dtype=np.uint16)
        if minor_xs:
            ym = (np.arange(ih) & 3) < 2  # light 2px-on / 2px-off micro-dash
            sub = out[np.ix_(ym, minor_xs)].astype(np.uint16)
            out[np.ix_(ym, minor_xs)] = ((sub * 230 + c_min * 26) >> 8).astype(np.uint8)
        if minor_ys:
            xm = (np.arange(iw) & 3) < 2
            sub = out[np.ix_(minor_ys, xm)].astype(np.uint16)
            out[np.ix_(minor_ys, xm)] = ((sub * 230 + c_min * 26) >> 8).astype(np.uint8)

        # Soft 21% alpha major (5x) & center (0) lines
        c_maj = np.array([105, 220, 250], dtype=np.uint16)
        if major_xs:
            sub = out[:, major_xs].astype(np.uint16)
            out[:, major_xs] = ((sub * 202 + c_maj * 54) >> 8).astype(np.uint8)
        if major_ys:
            sub = out[major_ys, :].astype(np.uint16)
            out[major_ys, :] = ((sub * 202 + c_maj * 54) >> 8).astype(np.uint8)

        return out, eff_cell

    def _draw_camera_canvas(self, force: bool = False) -> None:
        """
        Zero-Lag 25 FPS Camera Renderer:
          - Skips redraw completely if `frame_seq` & UI settings haven't changed since last tick!
          - Blends translucent 10%/21% hairline grid directly in NumPy (<0.12 ms, 0 Tkinter grid line objects!).
        """
        if not self.live_cam_canvas.winfo_ismapped():
            return
        lc = self.live_cam_canvas
        cw = max(160, lc.winfo_width())
        ch = max(120, lc.winfo_height())

        is_scanning = self.scanner.scan_phase == "SCANNING"
        pred = self.scanner.setup.predict_envelope(self.cfg)
        want_edge = bool(self.var_cam_edge.get())
        grid_on = bool(self.var_grid_on.get())
        base_cell = max(0.5, float(self.cfg.grid_size_mm))
        sc_fac = max(0.05, float(self.cfg.manual_scale_factor))

        cam_sig = (
            cw, ch,
            int(self.camera_mgr.frame_seq),
            round(self.scanner._idle_preview_ts, 3) if want_edge else 0.0,
            is_scanning,
            len(self.scanner._raw_outer_pts) if is_scanning else 0,
            want_edge,
            bool(self.camera_mgr.manual_view_on),
            bool(self.camera_mgr.is_real_hardware_feed),
            grid_on, round(base_cell, 3), round(sc_fac, 5),
            round(float(pred["estimates"]["optical_depth_scale"]), 5),
            bool(self.cfg.camera_flip_h), bool(self.cfg.camera_flip_v), bool(self.cfg.camera_reticle),
        )
        if (not force) and (cam_sig == self._last_cam_draw_sig):
            return
        self._last_cam_draw_sig = cam_sig

        disp_rgb = None
        if is_scanning:
            disp_rgb = self.scanner.get_last_scan_cam_rgb(cw, ch)
        elif want_edge:
            disp_rgb = self.scanner.get_live_antiglare_preview_rgb(cw, ch)
        if disp_rgb is None:
            disp_rgb = self.camera_mgr.get_latest_resized_rgb(cw, ch)

        lc.delete("all")
        cx_s, cy_s = cw * 0.5, ch * 0.5
        psc = float(pred["estimates"]["optical_depth_scale"]) * sc_fac
        eff_fov_x = max(5.0, self.cfg.fov_x_mm * psc)
        eff_fov_y = max(5.0, self.cfg.fov_y_mm * psc)

        if disp_rgb is not None and HAS_PIL_TK:
            render_rgb = disp_rgb.copy() if grid_on else disp_rgb
            eff_cell = base_cell
            if grid_on:
                render_rgb, eff_cell = self._blend_translucent_grid_rgb(render_rgb, eff_fov_x, eff_fov_y, base_cell)
            ih, iw = render_rgb.shape[:2]
            self._live_cam_photo = ImageTk.PhotoImage(Image.fromarray(render_rgb))
            lc.create_image(int(cx_s), int(cy_s), image=self._live_cam_photo, anchor="center")

            if grid_on:
                # Minimal, upright positive millimeter ruler marks along bottom & left edges only (never clutters center!)
                x_L, x_R = cx_s - iw * 0.5, cx_s + iw * 0.5
                y_T, y_B = cy_s - ih * 0.5, cy_s + ih * 0.5
                maj_step_mm = eff_cell * 5.0
                px_mm_x = float(iw) / eff_fov_x
                px_mm_y = float(ih) / eff_fov_y
                if maj_step_mm * px_mm_x >= 32.0:
                    n_mx = int(math.floor((eff_fov_x * 0.5) / maj_step_mm))
                    for km in range(-n_mx, n_mx + 1):
                        gx_p = cx_s + km * maj_step_mm * px_mm_x
                        if x_L + 16 <= gx_p <= x_R - 16:
                            lbl_v = "0" if km == 0 else f"{abs(km * maj_step_mm):g}"
                            lc.create_text(gx_p, y_B - 8, text=lbl_v, fill="#7dd3fc", font=("Consolas", 7))
                if maj_step_mm * px_mm_y >= 28.0:
                    n_my = int(math.floor((eff_fov_y * 0.5) / maj_step_mm))
                    for km in range(-n_my, n_my + 1):
                        if km == 0:
                            continue
                        gy_p = cy_s - km * maj_step_mm * px_mm_y
                        if y_T + 26 <= gy_p <= y_B - 16:
                            lc.create_text(x_L + 14, gy_p, text=f"{abs(km * maj_step_mm):g}", fill="#7dd3fc", font=("Consolas", 7))

                badge_t = f"▦ {eff_cell:g}mm/ô • Scale ×{sc_fac:.4f} • Khung {eff_fov_x:.1f}×{eff_fov_y:.1f}mm"
                lc.create_text(x_L + 10, y_T + 11, anchor="w", text=badge_t, fill="#7dd3fc", font=("Consolas", 8))
        else:
            lc.create_text(
                cw // 2, ch // 2,
                text=f"⚠ Đang chờ luồng Camera từ bo ({self.cfg.get_effective_camera_url()})...\nHãy bấm nút RESET trên bo Luckfox (hoặc rút/cắm lại nguồn USB-C 1 giây) — App sẽ tự hiện hình ngay!",
                fill="#67e8f9", font=("Segoe UI", 9, "bold"), justify="center"
            )

    # ==========================================================================
    # 6. SETTINGS DIALOG
    # ==========================================================================
    def open_settings_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("⚙ Cài Đặt Chip (Pi 3 / Luckfox RV1106), Kết Nối Bo Thực, Camera & DWG")
        dlg.configure(bg=C_BG_CARD, padx=14, pady=12)
        dlg.geometry("610x630")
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
        v_bx = tk.StringVar(value=str(self.cfg.bed_width_x_mm))
        v_by = tk.StringVar(value=str(self.cfg.bed_length_y_mm))
        v_mx = tk.StringVar(value=str(self.cfg.max_travel_x_mm))
        v_my = tk.StringVar(value=str(self.cfg.max_travel_y_mm))
        v_sx = tk.StringVar(value=str(self.cfg.steps_per_mm_x))
        v_sy = tk.StringVar(value=str(self.cfg.steps_per_mm_y))
        v_sp = tk.StringVar(value=str(self.cfg.scan_feed_mm_s))
        v_sk = tk.StringVar(value=str(self.cfg.skew_tan_xy))
        v_fovx = tk.StringVar(value=str(self.cfg.fov_x_mm))
        v_fovy = tk.StringVar(value=str(self.cfg.fov_y_mm))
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
            ("Khổ Bàn X (mm):", v_bx, 0, 0), ("Khổ Bàn Y (mm):", v_by, 0, 2),
            ("Hành trình X (mm):", v_mx, 1, 0), ("Hành trình Y (mm):", v_my, 1, 2),
            ("Steps/mm X:", v_sx, 2, 0), ("Steps/mm Y:", v_sy, 2, 2),
            ("Tốc độ quét (mm/s):", v_sp, 3, 0), ("Bù lệch vuông (tan XY):", v_sk, 3, 2),
            ("FOV Cam Ngang X (mm):", v_fovx, 4, 0), ("FOV Cam Dọc Y (mm):", v_fovy, 4, 2),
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
                self.cfg.bed_width_x_mm = max(100.0, float(v_bx.get()))
                self.cfg.bed_length_y_mm = max(100.0, float(v_by.get()))
                self.cfg.max_travel_x_mm = max(50.0, float(v_mx.get()))
                self.cfg.max_travel_y_mm = max(50.0, float(v_my.get()))
                self.cfg.steps_per_mm_x = float(v_sx.get())
                self.cfg.steps_per_mm_y = float(v_sy.get())
                self.cfg.scan_feed_mm_s = float(v_sp.get())
                self.cfg.skew_tan_xy = float(v_sk.get())
                self.cfg.fov_x_mm = max(20.0, float(v_fovx.get()))
                self.cfg.fov_y_mm = max(20.0, float(v_fovy.get()))
                self.cfg.dwg_converter_path = v_dwg.get().strip()
                self.cfg.save()
                self.gantry.on_machine_dimensions_changed()
                self._refresh_machine_size_ui(clamp_pattern=True, fit_bed=True)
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
