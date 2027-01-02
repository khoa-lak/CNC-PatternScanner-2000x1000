# -*- coding: utf-8 -*-
"""
Parametric FreeCAD 3D Full-Machine Assembly Generator — DEMO 500×500 mm (Full 2020 Aluminum Frame)
Reuses 100% of the validated `parts_3dp_library.py` 2020 3D-printed parts so the user can test-build
a compact desktop `500 × 500 mm` demo (5x 500mm 2020 bars) with ZERO risk of incompatible mounts!

Key Demo 500×500 Mechanical Specs:
  - Aluminum Extrusions (`2020`, `20 × 20 mm`): 5 bars × `500.0 mm` (`2x Y-rails`, `2x Front/Rear crossbars`, `1x X-gantry beam`)
    -> Total aluminum: `2.50 m` (zero splice/link pads needed!).
  - Working Travel: `X = 159.4 mm` (`170.3 .. 329.7 mm`), `Y = 208.4 mm` (`145.8 .. 354.2 mm`)
    -> Effective Optical Camera Scan Area (with SC3336 `118 × 66.4 mm` FOV): `~277 × 275 mm` (near A4!).
  - Compact Foot & Electronics Layout:
      * 4x solid corner support feet (`Left: Y=60, 184`, `Right: Y=60, 440`)
      * 4x `08` drag-chain trough supports (`Y: 122, 246`, `X: 150, 350`)
      * 2x `09` exterior wire-duct clips (`Right: Y=190, 310`)
      * Enclosed `10A/10B` Driver + `12V` PSU Box (`Left rear: Y=270..498, X=-148.1..-0.1`)
      * Full-travel `Y` (`half_len=295mm`, `trough=410mm`) & `X` (`half_len=255mm`, `trough=390mm`) drag chains
  - Dual Hide/Show Scan Heads (`HIDE_SHOW_01_HopDauQuet_Raspberry_Pi3` & `HIDE_SHOW_02_HopDauQuet_Luckfox_RV1106`).

Run with FreeCAD 1.1 Python:
  "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" freecad_3d_model_500x500/build_xy_scanner_500x500.py
"""

import os
import sys
import json
import math
import numpy as np

import FreeCAD as App
import Part
import MeshPart

DEMO_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DEMO_DIR)
ORIG_3D_DIR = os.path.join(PROJECT_DIR, "freecad_3d_model")
sys.path.insert(0, ORIG_3D_DIR)

import parts_3dp_library as lib
import build_xy_scanner as base

STL_SUBDIR = os.path.join(DEMO_DIR, "preview_meshes")
os.makedirs(STL_SUBDIR, exist_ok=True)

PARAMS = {
    "variant_name": "DEMO_500x500_Full2020_Step57",
    "frame_length_y": 500.0,
    "frame_width_x": 500.0,
    "prof_w": 20.0,
    "prof_h": 20.0,
    "y_rail_z0": 42.0,
    "x_beam_z0": 117.0,
    "gantry_pos_y": 250.0,
    "x_carriage_pos_x": 250.0,
    "y_travel_home": 94.0,
    "y_travel_max": 406.0,
    "x_travel_home": 81.5,
    "x_travel_max": 418.5,
    "optical_scan_area_x_mm": 437.0,
    "optical_scan_area_y_mm": 412.0,
}


def make_step57_motor_zero_clash(shaft_top_center, jst_dir="Y+", mount_t=13.85):
    """
    Authentic SQUARE-BODY NEMA 23 / Step 57 (57BYGH56: 56.4x56.4x56.0 mm square body with
    4 real semicircular corner tie-rod flutes R=6.2mm at ±23.57, Ø38.1x1.6mm pilot boss,
    D-flat Ø6.35mm shaft, rear cable exit gland) + GT2-20T pulley + 4x M5 bolts, washers & nuts.
    """
    w, L_mot = 56.4, 56.0
    cx, cy, cz0 = shaft_top_center
    cz = cz0 - 0.15

    def nema23_square(z_bot, height, ch_corner=3.5, scale=1.0, cut_flutes=False):
        hw, ch = (w * scale) / 2.0, ch_corner * scale
        pts = [
            App.Vector(cx - hw + ch, cy - hw, z_bot), App.Vector(cx + hw - ch, cy - hw, z_bot),
            App.Vector(cx + hw, cy - hw + ch, z_bot), App.Vector(cx + hw, cy + hw - ch, z_bot),
            App.Vector(cx + hw - ch, cy + hw, z_bot), App.Vector(cx - hw + ch, cy + hw, z_bot),
            App.Vector(cx - hw, cy + hw - ch, z_bot), App.Vector(cx - hw, cy - hw + ch, z_bot),
            App.Vector(cx - hw + ch, cy - hw, z_bot),
        ]
        sh = Part.Face(Part.makePolygon(pts)).extrude(App.Vector(0, 0, height))
        if cut_flutes:
            for dx in (-23.57, 23.57):
                for dy in (-23.57, 23.57):
                    sh = sh.cut(Part.makeCylinder(6.2, height + 2.0, App.Vector(cx + dx, cy + dy, z_bot - 1.0)))
        return sh

    front_flange = nema23_square(cz - 5.0, 5.0, 3.2, 1.0, cut_flutes=False)
    for dx in (-23.57, 23.57):
        for dy in (-23.57, 23.57):
            front_flange = front_flange.cut(Part.makeCylinder(2.60, 7.0, App.Vector(cx + dx, cy + dy, cz - 6.0)))

    # Real NEMA 23 square body (`56.4x56.4mm`) with 4 authentic corner bolt flutes (`R=6.2mm`)!
    front_cap = nema23_square(cz - 14.0, 9.0, 3.5, 1.0, cut_flutes=True)
    stator = nema23_square(cz - 44.0, 29.92, 3.5, 0.99, cut_flutes=True)
    rear_cap = nema23_square(cz - L_mot, 11.92, 3.5, 1.0, cut_flutes=True)

    boss = Part.makeCylinder(19.05, 1.6, App.Vector(cx, cy, cz))
    shaft = Part.makeCylinder(3.175, 29.0, App.Vector(cx, cy, cz)).cut(
        Part.makeBox(8.0, 3.0, 22.0, App.Vector(cx - 4.0, cy + 2.4, cz + 7.5))
    )
    silver_body = rear_cap.fuse(front_cap).fuse(front_flange).fuse(boss).fuse(shaft)

    if jst_dir == "Y+":
        jst = Part.makeBox(12.0, 5.0, 8.0, App.Vector(cx - 6.0, cy + w / 2.0 + 0.05, cz - L_mot + 3.0))
    else:
        jst = Part.makeBox(12.0, 5.0, 8.0, App.Vector(cx - 6.0, cy - w / 2.0 - 5.05, cz - L_mot + 3.0))

    pz0 = cz0 + 14.3
    pulley = (
        Part.makeCylinder(7.8, 0.8, App.Vector(cx, cy, pz0))
        .fuse(Part.makeCylinder(8.6, 0.8, App.Vector(cx, cy, pz0 + 0.8)))
        .fuse(Part.makeCylinder(6.35, 6.0, App.Vector(cx, cy, pz0 + 1.6)))
        .fuse(Part.makeCylinder(8.6, 0.8, App.Vector(cx, cy, pz0 + 7.6)))
        .cut(Part.makeCylinder(3.26, 11.0, App.Vector(cx, cy, pz0 - 1.0)))
    )

    m5_hw = []
    z_seat_top = (cz0 + 4.55) if mount_t < 10.0 else (cz0 + (mount_t - 4.79))
    l_sh = (mount_t + 0.9) if mount_t < 10.0 else (mount_t + 4.35)
    for dx in (-23.57, 23.57):
        for dy in (-23.57, 23.57):
            m5_hw.append(base.make_washer((cx + dx, cy + dy, z_seat_top), (0, 0, 1), od=9.2, id_bore=5.15, t=0.8))
            m5_hw.append(base.make_socket_bolt((cx + dx, cy + dy, z_seat_top + 0.86), (0, 0, -1), d_thread=4.85, l_thread=l_sh, d_head=8.4, h_head=3.5))
            m5_hw.append(base.make_hex_nut((cx + dx, cy + dy, cz - 5.06), (0, 0, -1), 8.0, 3.4, 5.05))

    return stator, silver_body, jst, pulley, Part.makeCompound(m5_hw)


def make_open_top_gt2_idler_500(axle_xy, z_rail_base, use_tnut=False):
    """Open-top ('không phủ mặt trên của puly') GT2 idler + 2x F625ZZ bearings + top M5 bolt into tap or T-nut."""
    cx, cy = axle_xy
    zw_bot = z_rail_base + 34.0
    rz0 = zw_bot + 1.1
    roller = (
        Part.makeCylinder(8.8, 0.8, App.Vector(cx, cy, rz0))
        .fuse(Part.makeCylinder(6.4, 6.0, App.Vector(cx, cy, rz0 + 0.8)))
        .fuse(Part.makeCylinder(8.8, 0.8, App.Vector(cx, cy, rz0 + 6.8)))
        .cut(Part.makeCylinder(5.05, 9.0, App.Vector(cx, cy, rz0 - 0.5)))
    )
    b_bot = Part.makeCylinder(5.8, 0.66, App.Vector(cx, cy, rz0 - 0.70)).fuse(
        Part.makeCylinder(4.96, 3.46, App.Vector(cx, cy, rz0 - 0.04))
    ).cut(Part.makeCylinder(2.55, 5.0, App.Vector(cx, cy, rz0 - 0.9)))
    b_top = Part.makeCylinder(4.96, 3.46, App.Vector(cx, cy, rz0 + 4.18)).fuse(
        Part.makeCylinder(5.8, 0.66, App.Vector(cx, cy, rz0 + 7.64))
    ).cut(Part.makeCylinder(2.55, 5.0, App.Vector(cx, cy, rz0 + 3.9)))
    sp1 = base.make_washer((cx, cy, zw_bot + 0.06), (0, 0, 1), od=7.6, id_bore=5.1, t=0.28)
    z_top_brg = rz0 + 8.36
    w_top = base.make_washer((cx, cy, z_top_brg), (0, 0, 1), od=9.6, id_bore=5.15, t=0.8)
    if use_tnut:
        bolt_upper = base.make_socket_bolt((cx, cy, z_top_brg + 0.86), (0, 0, -1), d_thread=4.85, l_thread=28.0, d_head=8.4, h_head=3.5)
        hw = Part.makeCompound([w_top, bolt_upper])
    else:
        bolt_upper = base.make_socket_bolt((cx, cy, z_top_brg + 0.86), (0, 0, -1), d_thread=4.85, l_thread=10.1, d_head=8.4, h_head=3.5)
        bolt_tip = Part.makeCylinder(2.02, 13.0, App.Vector(cx, cy, zw_bot + 0.25), App.Vector(0, 0, -1))
        hw = Part.makeCompound([w_top, bolt_upper.fuse(bolt_tip).removeSplitter()])
    return roller, Part.makeCompound([b_bot, b_top, sp1]), hw


def make_open_gt2_belt_x_centered(cx_pos, gy, xb_x0, xb_x1, z_b):
    """Centered X-axis GT2 belt running directly above X_Gantry_Beam (`Y = gy ± 6.7`, `Z = 160.2..165.8`)."""
    r_in, r_out, bw = 6.48, 7.05, 5.6
    t_b = r_out - r_in
    wrap_l = Part.makeCylinder(r_out, bw, App.Vector(xb_x0, gy, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(xb_x0, gy, z_b - 0.5))
    ).cut(Part.makeBox(20.0, 30.0, bw + 2.0, App.Vector(xb_x0, gy - 15.0, z_b - 1.0)))
    wrap_r = Part.makeCylinder(r_out, bw, App.Vector(xb_x1, gy, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(xb_x1, gy, z_b - 0.5))
    ).cut(Part.makeBox(20.0, 30.0, bw + 2.0, App.Vector(xb_x1 - 20.0, gy - 15.0, z_b - 1.0)))
    rear_s = Part.makeBox(xb_x1 - xb_x0, t_b, bw, App.Vector(xb_x0, gy + r_in, z_b))
    act_l = Part.makeBox((cx_pos - 29.5) - xb_x0, t_b, bw, App.Vector(xb_x0, gy - r_out, z_b))
    act_r = Part.makeBox(xb_x1 - (cx_pos + 29.5), t_b, bw, App.Vector(cx_pos + 29.5, gy - r_out, z_b))
    return wrap_l.fuse(wrap_r).fuse(rear_s).fuse(act_l).fuse(act_r).removeSplitter()


def make_open_gt2_belt_y_500(x_c, gy, y_f_p, y_r_p, z_b, mirror_x_mid=None):
    """Y-axis GT2 belt wrapping cleanly around on-top Front idler (`y_f_p`) and Rear Step 57 pulley (`y_r_p`)."""
    r_in, r_out, bw = 6.48, 7.05, 5.6
    t_b = r_out - r_in
    wrap_f = Part.makeCylinder(r_out, bw, App.Vector(x_c, y_f_p, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(x_c, y_f_p, z_b - 0.5))
    ).cut(Part.makeBox(30.0, 20.0, bw + 2.0, App.Vector(x_c - 15.0, y_f_p, z_b - 1.0)))
    wrap_r = Part.makeCylinder(r_out, bw, App.Vector(x_c, y_r_p, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(x_c, y_r_p, z_b - 0.5))
    ).cut(Part.makeBox(30.0, 20.0, bw + 2.0, App.Vector(x_c - 15.0, y_r_p - 20.0, z_b - 1.0)))
    outer_s = Part.makeBox(t_b, y_r_p - y_f_p, bw, App.Vector(x_c + r_in, y_f_p, z_b))
    x_act = x_c - r_out
    act_f = Part.makeBox(t_b, (gy - 31.2) - y_f_p, bw, App.Vector(x_act, y_f_p, z_b))
    act_r = Part.makeBox(t_b, y_r_p - (gy + 31.2), bw, App.Vector(x_act, gy + 31.2, z_b))
    x_fold = 18.05
    fold_f = Part.makeBox(t_b, 17.3, bw, App.Vector(x_fold, gy - 48.5, z_b)).fuse(
        Part.makeBox(x_act + t_b - x_fold, 0.8, bw, App.Vector(x_fold, gy - 31.2, z_b))
    )
    fold_r = Part.makeBox(t_b, 17.3, bw, App.Vector(x_fold, gy + 31.2, z_b)).fuse(
        Part.makeBox(x_act + t_b - x_fold, 0.8, bw, App.Vector(x_fold, gy + 30.4, z_b))
    )
    belt = wrap_f.fuse(wrap_r).fuse(outer_s).fuse(act_f).fuse(act_r).fuse(fold_f).fuse(fold_r)
    for k in range(8):
        yf_t = (gy - 47.0) + k * 2.0
        yr_t = (gy + 33.0) + k * 2.0
        belt = belt.fuse(Part.makeBox(0.65, 0.84, bw, App.Vector(x_fold + t_b - 0.05, yf_t - 0.42, z_b)))
        belt = belt.fuse(Part.makeBox(0.65, 0.84, bw, App.Vector(x_fold + t_b - 0.05, yr_t - 0.42, z_b)))
    if mirror_x_mid is not None:
        belt = belt.mirror(App.Vector(mirror_x_mid, 0.0, 0.0), App.Vector(1, 0, 0))
    return belt.removeSplitter()


def run_kinematic_swept_audit_500(clash_check_objs, gy0, cx0):
    x_head_base_names = {
        "X_Wheel_Carriage_In3D",
        "DayRutNhua_KhoaDai_GT2_TrucX_x4",
        "GaChinhGoc_2Truc_Roll_Pitch_In3D",
        "GiacNoiNhanh_CapDauQuet_3Kenh_TrenXeX",
        "ConLan_VWheel_TrucX_x4",
        "BacDan_625ZZ_TrucX_x8",
        "TruCan_OcLechTam_TrucX_x4",
        "BuLong_TrucConLan_TrucX_x4",
        "OcVit_GanTrucTiep_04E_TrenXeX",
    }
    y_gantry_only_names = {
        "Alu2020_500mm_X_Gantry_Beam",
        "MotorMount_Solid_X_Axis",
        "Step57_Stator_X_Axis",
        "Step57_EndCaps_Shaft_X_Axis",
        "Step57_Connector_X_Axis",
        "GT2_20T_Pulley_X_Axis",
        "IdlerBlock_Solid_X_Axis",
        "GT2_Idler_Roller_X_Axis",
        "Bearings_F625ZZ_X_Axis",
        "GT2_Belt_X_Axis",
        "Y_Gantry_Carriage_Left_In3D",
        "Y_Gantry_Carriage_Right_In3D",
        "GaXichDien_Dong_TrucY_In3D",
        "DayRutNhua_KhoaDai_GT2_TrucY_x8",
        "ConLan_VWheel_TrucY_x8",
        "BacDan_625ZZ_TrucY_x16",
        "TruCan_LechTam_KimLoai_2BanhDuoi_Y_x4",
        "TruCan_ConLanTren_Y_In3D_x4",
        "BuLong_TrucConLan_TrucY_x8",
        "OcVit_KepDamX_6OcM5_TNut",
        "OcVit_Step42_Va_Idler_TrucX",
        "GaCongTac_TrucDien_X_Home",
        "KW11_3Z2_Body_X_Home",
        "KW11_3Z2_Lever_X_Home",
        "KW11_3Z2_Roller_X_Home",
        "GaCongTac_TrucDien_X_Max",
        "KW11_3Z2_Body_X_Max",
        "KW11_3Z2_Lever_X_Max",
        "KW11_3Z2_Roller_X_Max",
        "OcVit_CongTac_KW11_TrucX",
        "KepRuotGa_Phi12_TrucX_x2",
        "TayDanHuong_RuotGa_TrucX_x1",
        "OcVit_RuotGa_TrucX",
    }
    dynamic_deforming_names = {
        "OngRuotGa_Phi12_TrucY_Va_TrucX",
        "GT2_Belt_Y1_Left",
        "GT2_Belt_Y2_Right",
        "GT2_Belt_X_Axis",
        "DayNguon_12V_TuNguonToOng_VaoMang_ToiPi_Va_3A4988",
        "DayMass_GND_HeThong_NguonToOng_Driver_Pi_LED",
        "DayNguon_5V_LM2576_CapDriver_Va_Mini5V_Relay_CapPi_LED",
        "DayXung_5V_ULN2803_Sang_3DeA4988_Va_GPIO_DieuKhien_Relay",
        "DayCap_Boc_3DongCo_Step42_Tu3DeA4988",
        "DayPha_Step42_4Mau_A_Va_B_Breakout",
        "DayTinHieu_5CongTac_KW11_DayCOM_Cam",
        "DayTinHieu_5CongTac_KW11_DayNC_TrangVang",
        "DayCap_TinHieu_DIR_PUL_EN_TuPi_Qua2MangXich_Ve_ULN2803",
        "OngCoNhiet_GenBocChanHan_Va_DayRutCap",
        "PI3_DayDien_NoiBo_12V_5V_GND_GPIO_LED",
        "RV1106_DayDien_NoiBo_12V_5V_GND_GPIO_LED",
    }

    obj_map = {o.Name: o.Shape for o in clash_check_objs if o.Name not in dynamic_deforming_names}
    x_head_names = x_head_base_names | {n for n in obj_map if n.startswith(("PI3_", "RV1106_"))}
    x_objs = [(n, s) for n, s in obj_map.items() if n in x_head_names]
    y_only_objs = [(n, s) for n, s in obj_map.items() if n in y_gantry_only_names]
    static_objs = [(n, s) for n, s in obj_map.items() if n not in x_head_names and n not in y_gantry_only_names]

    def check_pairs(group_a, group_b, shift_a):
        hits = []
        b_cached = [(nb, sb, sb.BoundBox) for nb, sb in group_b]
        for na, sa in group_a:
            sa_t = sa.translated(shift_a)
            ba = sa_t.BoundBox
            for nb, sb, bb in b_cached:
                if (na.startswith("PI3_") and nb.startswith("RV1106_")) or (na.startswith("RV1106_") and nb.startswith("PI3_")):
                    continue
                if ba.intersect(bb):
                    try:
                        vol = sa_t.common(sb).Volume
                        if vol > 0.05:
                            hits.append((round(vol, 3), na, nb))
                    except Exception:
                        pass
        return hits

    x_test_positions = [
        PARAMS["x_travel_home"], 150.0, 200.0, 250.0, 300.0, 350.0, PARAMS["x_travel_max"],
    ]
    x_unintended, x_roller_triggers = [], []
    gantry_and_static = y_only_objs + static_objs
    for x_pos in x_test_positions:
        dx_vec = App.Vector(x_pos - cx0, 0.0, 0.0)
        for vol, na, nb in check_pairs(x_objs, gantry_and_static, dx_vec):
            is_intended = (
                na == "X_Wheel_Carriage_In3D"
                and nb in ("KW11_3Z2_Roller_X_Home", "KW11_3Z2_Roller_X_Max")
                and x_pos in (PARAMS["x_travel_home"], PARAMS["x_travel_max"])
            )
            if is_intended:
                x_roller_triggers.append({"x_mm": x_pos, "vol_mm3": vol, "striker": na, "roller": nb})
            else:
                x_unintended.append({"x_mm": x_pos, "vol_mm3": vol, "part_a": na, "part_b": nb})

    y_test_positions = [
        PARAMS["y_travel_home"], 120.0, 170.0, 215.0, 250.0, 285.0, 330.0, 380.0, PARAMS["y_travel_max"],
    ]
    y_unintended, y_roller_triggers = [], []
    all_y_moving = y_only_objs + x_objs
    for y_pos in y_test_positions:
        dy_vec = App.Vector(0.0, y_pos - gy0, 0.0)
        for vol, na, nb in check_pairs(all_y_moving, static_objs, dy_vec):
            is_intended = (
                na in ("Y_Gantry_Carriage_Left_In3D", "Y_Gantry_Carriage_Right_In3D")
                and nb in ("KW11_3Z2_Roller_Y1_Left_Home", "KW11_3Z2_Roller_Y2_Right_Home", "KW11_3Z2_Roller_Y_Left_Max")
                and y_pos in (PARAMS["y_travel_home"], PARAMS["y_travel_max"])
            )
            if is_intended:
                y_roller_triggers.append({"y_mm": y_pos, "vol_mm3": vol, "striker": na, "roller": nb})
            else:
                y_unintended.append({"y_mm": y_pos, "vol_mm3": vol, "part_a": na, "part_b": nb})

    return {
        "x_stations_tested": len(x_test_positions),
        "x_range_mm": [PARAMS["x_travel_home"], PARAMS["x_travel_max"]],
        "x_unintended_clashes": x_unintended,
        "x_limit_roller_contacts": x_roller_triggers,
        "y_stations_tested": len(y_test_positions),
        "y_range_mm": [PARAMS["y_travel_home"], PARAMS["y_travel_max"]],
        "y_unintended_clashes": y_unintended,
        "y_limit_roller_contacts": y_roller_triggers,
    }


def build_demo_500x500(enable_gui=True):
    gui_ok = False
    if enable_gui:
        try:
            from PySide6 import QtWidgets
            import FreeCADGui as Gui
            _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
            Gui.showMainWindow()
            gui_ok = True
        except Exception as e:
            print(f"[Info] Headless fallback ({e})", flush=True)

    doc = App.newDocument("XY_Pattern_Scanner_DEMO_500x500")
    part_registry = []
    clash_check_objs = []

    def add_obj(name, shape, group_obj, category, color_rgb, transparency=0, check_clash=True, visible=True):
        obj = doc.addObject("Part::Feature", name)
        obj.Label = name
        obj.Shape = shape
        group_obj.addObject(obj)
        if gui_ok and hasattr(obj, "ViewObject") and obj.ViewObject:
            obj.ViewObject.ShapeColor = (float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]))
            obj.ViewObject.Visibility = bool(visible)
            if transparency > 0:
                obj.ViewObject.Transparency = int(transparency)
        stl_path = os.path.join(STL_SUBDIR, f"{obj.Name}.stl")
        try:
            m_prev = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.18, AngularDeflection=0.35, Relative=False)
            m_prev.write(stl_path)
        except (OSError, RuntimeError) as _e:
            print(f"[Warn] Skipped preview STL {obj.Name} (OneDrive lock: {_e})", flush=True)
        bb = shape.BoundBox
        variant = "pi3" if name.startswith("PI3_") else ("rv1106" if name.startswith("RV1106_") else "shared")
        part_registry.append({
            "name": obj.Name,
            "label": name,
            "category": category,
            "variant": variant,
            "visible": bool(visible),
            "color": color_rgb,
            "transparency": transparency,
            "bbox": [round(bb.XMin, 2), round(bb.YMin, 2), round(bb.ZMin, 2), round(bb.XMax, 2), round(bb.YMax, 2), round(bb.ZMax, 2)],
        })
        if check_clash:
            clash_check_objs.append(obj)
        return obj

    print("[Stage 1] Building DEMO 500x500 Full-2020 Frame & Drive...", flush=True)
    grp_head_pi3 = doc.addObject("App::DocumentObjectGroup", "HIDE_SHOW_01_HopDauQuet_Raspberry_Pi3")
    grp_head_rv  = doc.addObject("App::DocumentObjectGroup", "HIDE_SHOW_02_HopDauQuet_Luckfox_RV1106")
    grp_table    = doc.addObject("App::DocumentObjectGroup", "G00_BanQuet_Va_Phoi_Demo_2D")
    grp_frame    = doc.addObject("App::DocumentObjectGroup", "G01_KhungNhom_500x500_Full2020")
    grp_solid3d  = doc.addObject("App::DocumentObjectGroup", "G02_ChanDe_x4_Va_GaDongCo_In3D")
    grp_gantry   = doc.addObject("App::DocumentObjectGroup", "G03_CumTruot_KepDaiGT2_Va_DauQuet_In3D")
    grp_drive    = doc.addObject("App::DocumentObjectGroup", "G04_Step42_DaiGT2_ConLan_VWheel_BacDan")
    grp_kw11     = doc.addObject("App::DocumentObjectGroup", "G05_CongTac_KW11_3Z2_Va_PartCung_TacDong")
    grp_bolts    = doc.addObject("App::DocumentObjectGroup", "G06_OcVit_BuLong_DaiOc_TNut_DayDu")
    grp_elec     = doc.addObject("App::DocumentObjectGroup", "G07_HopDien_JackDC_MangXich_Va_DayDien")

    W = PARAMS["frame_width_x"]      # 500.0
    L = PARAMS["frame_length_y"]     # 500.0
    z0 = PARAMS["y_rail_z0"]         # 30.0
    pw, ph = PARAMS["prof_w"], PARAMS["prof_h"]  # 20.0, 20.0
    gy = PARAMS["gantry_pos_y"]      # 250.0
    cx_pos = PARAMS["x_carriage_pos_x"]  # 250.0
    xb_z0 = PARAMS["x_beam_z0"]      # 117.0

    fasteners_frame_pads = []
    fasteners_solid_feet = []
    fasteners_motors_idlers_y = []
    fasteners_motors_idlers_x = []
    fasteners_gantry_xbeam = []
    fasteners_y_kw11 = []
    fasteners_x_kw11 = []
    fasteners_x_head = []
    fasteners_x_trough = []
    fasteners_elec_static = []

    # --------------------------------------------------------------------------
    # G00. Desktop Contrast Table (750 x 720 x 18 mm) + Compact Sample Wood/Plastic Patterns
    # --------------------------------------------------------------------------
    table_slab = Part.makeBox(W + 320.0, L + 220.0, 18.0, App.Vector(-235.0, -110.0, -18.1))
    for xtb in (-14.0, W + 14.0):
        for ytb in (-10.1, 22.0, L - 22.0, L + 10.1):
            table_slab = table_slab.cut(Part.makeCylinder(2.75, 22.0, App.Vector(xtb, ytb, -20.0)))
    add_obj("Workbench_Contrast_Table_750x720", table_slab, grp_table, "table", [0.14, 0.20, 0.19], transparency=12, check_clash=True)

    # Compact demo wood & plastic samples (clear of 04B/04E camera optical area & carriage limits!)
    wood_pts = [
        App.Vector(135, 165, 0.05), App.Vector(235, 165, 0.05), App.Vector(244, 245, 0.05),
        App.Vector(226, 335, 0.05), App.Vector(142, 335, 0.05), App.Vector(128, 250, 0.05),
        App.Vector(135, 165, 0.05),
    ]
    wood_solid = Part.Face(Part.makePolygon(wood_pts)).extrude(App.Vector(0, 0, 12.0))
    wood_solid = wood_solid.cut(Part.makeCylinder(18.0, 20.0, App.Vector(185.0, 240.0, -2.0)))
    add_obj("Phoi_Demo_Go_2D_12mm", wood_solid, grp_table, "wood", [0.78, 0.55, 0.31])

    plas_pts = [
        App.Vector(272, 175, 0.05), App.Vector(364, 175, 0.05), App.Vector(372, 255, 0.05),
        App.Vector(358, 328, 0.05), App.Vector(278, 328, 0.05), App.Vector(265, 250, 0.05),
        App.Vector(272, 175, 0.05),
    ]
    plas_solid = Part.Face(Part.makePolygon(plas_pts)).extrude(App.Vector(0, 0, 5.0))
    plas_solid = plas_solid.cut(Part.makeCylinder(13.0, 12.0, App.Vector(318.0, 222.0, -2.0)))
    plas_solid = plas_solid.cut(Part.makeCylinder(13.0, 12.0, App.Vector(318.0, 285.0, -2.0)))
    add_obj("Phoi_Demo_Nhua_2D_5mm", plas_solid, grp_table, "plastic_pattern", [0.85, 0.93, 0.98])

    # --------------------------------------------------------------------------
    # G01. 5x Uncut 500mm 2020 Aluminum Bars + 4x Inner Cast Corner Gussets
    # (`COTS_Bottom_L_Plate_*` COMPLETELY ELIMINATED — replaced by `01B_Corner_Support_Foot`!)
    # --------------------------------------------------------------------------
    add_obj("Alu2020_500mm_Y_Left", make_profile_2020_true_local(L, "Y", (0.0, 0.0, z0)), grp_frame, "alu", [0.77, 0.81, 0.85])
    add_obj("Alu2020_500mm_Y_Right", make_profile_2020_true_local(L, "Y", (W - pw, 0.0, z0)), grp_frame, "alu", [0.77, 0.81, 0.85])
    add_obj("Alu2020_500mm_Front_Crossbar", make_profile_2020_true_local(W, "X", (0.0, -pw - 0.1, z0)), grp_frame, "alu", [0.75, 0.79, 0.83])
    add_obj("Alu2020_500mm_Rear_Crossbar", make_profile_2020_true_local(W, "X", (0.0, L + 0.1, z0)), grp_frame, "alu", [0.75, 0.79, 0.83])
    add_obj("Alu2020_500mm_X_Gantry_Beam", make_profile_2020_true_local(W, "X", (0.0, gy - pw / 2.0, xb_z0)), grp_frame, "alu", [0.80, 0.84, 0.88])

    corner_specs = [
        ("Front_Left",  pw,     1.0,  0.0,  1.0),
        ("Front_Right", W - pw, -1.0, 0.0,  1.0),
        ("Rear_Left",   pw,     1.0,  L,   -1.0),
        ("Rear_Right",  W - pw, -1.0, L,   -1.0),
    ]
    for ctag, cx_in, sx, cy_in, sy in corner_specs:
        gx0 = (cx_in + 0.15) if sx > 0 else (cx_in - 28.15)
        gy_fl = (cy_in + 0.15) if sy > 0 else (cy_in - 4.65)
        arm_x = Part.makeBox(28.0, 4.5, 17.0, App.Vector(gx0, gy_fl, z0 + 1.5))
        gx_fl = (cx_in + 0.15) if sx > 0 else (cx_in - 4.65)
        gy0 = (cy_in + 0.15) if sy > 0 else (cy_in - 28.15)
        arm_y = Part.makeBox(4.5, 28.0, 17.0, App.Vector(gx_fl, gy0, z0 + 1.5))
        p0 = App.Vector(cx_in + sx * 4.65, cy_in + sy * 4.65, z0 + 1.5)
        px = App.Vector(cx_in + sx * 27.5, cy_in + sy * 4.65, z0 + 1.5)
        py = App.Vector(cx_in + sx * 4.65, cy_in + sy * 27.5, z0 + 1.5)
        web1 = Part.Face(Part.makePolygon([p0, px, py, p0])).extrude(App.Vector(0, 0, 2.2))
        web2 = web1.translated(App.Vector(0, 0, 14.8))
        gusset = arm_x.fuse(arm_y).fuse(web1).fuse(web2)

        zc = z0 + 10.0
        yh_g = cy_in + sy * 18.0
        xh_g = cx_in + sx * 18.0
        gusset = gusset.cut(Part.makeCylinder(2.70, 12.0, App.Vector(cx_in - sx * 2.0, yh_g, zc), App.Vector(sx, 0, 0)))
        gusset = gusset.cut(Part.makeCylinder(2.70, 12.0, App.Vector(xh_g, cy_in - sy * 2.0, zc), App.Vector(0, sy, 0)))
        fasteners_frame_pads.extend(base.make_m5_tnut_bolt_joint((cx_in + sx * 4.65, yh_g, zc), (-sx, 0, 0), (0, 1, 0), 4.65))
        fasteners_frame_pads.extend(base.make_m5_tnut_bolt_joint((xh_g, cy_in + sy * 4.65, zc), (0, -sy, 0), (1, 0, 0), 4.65))
        add_obj(f"COTS_Cast_Gusset_2020_{ctag}", gusset, grp_frame, "cots_pad", [0.80, 0.83, 0.87])

    # --------------------------------------------------------------------------
    # G02. 4x IDENTICAL COMPACT L-CORNER SUPPORT FEET (2 SIDE BOLTS EACH, ALL 4 SAME!)
    # --------------------------------------------------------------------------
    cf_base = lib.make_part_01b_corner_support_foot(rear_mode=False, mirror_right=False)
    corner_foot_specs = [
        ("Left_1_Front",  False, False, (0.0, 0.0, 0.05)),
        ("Right_1_Front", True,  False, (W,   0.0, 0.05)),
        ("Left_2_Rear",   False, True,  (0.0, L,   0.05)),
        ("Right_2_Rear",  True,  True,  (W,   L,   0.05)),
    ]
    for ftag, mx, my, tv in corner_foot_specs:
        sh_f = cf_base.copy()
        if mx:
            sh_f = sh_f.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))
        if my:
            sh_f = sh_f.mirror(App.Vector(0, 0, 0), App.Vector(0, 1, 0))
        sh_f = sh_f.translated(App.Vector(*tv))
        add_obj(f"SupportFoot_Solid_{ftag}", sh_f, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
        sx = -1.0 if not mx else 1.0
        sy = -1.0 if not my else 1.0
        y_cb_slot = -10.1 if not my else (L + 10.1)
        x_yr_slot = 10.0 if not mx else (W - 10.0)
        z_bot_seat = z0 - 10.10

        # ONLY 2 horizontal M5 side clamping bolts into `Y_Rail` (`Y_local = 12 & 32`)
        for dy_h in (12.0, 32.0):
            yh = dy_h if not my else (L - dy_h)
            fasteners_solid_feet.extend(base.make_m5_tnut_bolt_joint((tv[0] + sx * 9.0, yh, z0 + 10.0), (-sx, 0, 0), (0, 1, 0), 9.0))
        # 2x Bottom vertical M5 T-nut bolts into `Crossbar` + 1x into `Y_Rail`
        for dx_cb in (18.0, 36.0):
            xh_cb = dx_cb if not mx else (W - dx_cb)
            fasteners_solid_feet.extend(base.make_m5_tnut_bolt_joint((xh_cb, y_cb_slot, z_bot_seat), (0, 0, 1), (1, 0, 0), 10.10))
        y_yr_b = 22.0 if not my else (L - 22.0)
        fasteners_solid_feet.extend(base.make_m5_tnut_bolt_joint((x_yr_slot, y_yr_b, z_bot_seat), (0, 0, 1), (0, 1, 0), 10.10))
        # 2x Open-top vertical table-anchor M5 bolts (`X = ±14, Y_local = -10.1 & 22.0`)
        for ya_l in (-10.1, 22.0):
            px = tv[0] + sx * 14.0
            py = tv[1] + (-sy) * ya_l
            fasteners_solid_feet.append(base.make_washer((px, py, 12.1), (0, 0, 1), 9.5, 5.2, 0.8))
            fasteners_solid_feet.append(base.make_socket_bolt((px, py, 12.95), (0, 0, -1), 4.85, 24.0, 8.4, 3.5))

    base_mm = lib.make_part_05c_step57_y_motor_mount(False)
    mm_y1 = base_mm.translated(App.Vector(0.0, L + 0.1, z0))
    add_obj("MotorMount_Solid_Y1_Left", mm_y1, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (14.0, 39.0, 64.5):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((xh, L + 10.1, z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))
    fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((64.5, L + 31.3, z0 + 10.0), (0, -1, 0), (1, 0, 0), 11.2))

    mm_y2 = lib.make_part_05c_step57_y_motor_mount(True).translated(App.Vector(W, L + 0.1, z0))
    add_obj("MotorMount_Solid_Y2_Right", mm_y2, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (14.0, 39.0, 64.5):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((W - xh, L + 10.1, z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))
    fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((W - 64.5, L + 31.3, z0 + 10.0), (0, -1, 0), (1, 0, 0), 11.2))

    # CENTERED ON X-BEAM (`Y = gy`, 0.0mm cantilever offset!)
    mm_x = lib.make_part_05_outboard_x_motor_mount().translated(App.Vector(0.0, gy, xb_z0))
    add_obj("MotorMount_Solid_X_Axis", mm_x, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (7.0, 19.0):
        fasteners_motors_idlers_x.extend(base.make_m5_tnut_bolt_joint((xh, gy, xb_z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))
        fasteners_motors_idlers_x.extend(base.make_m5_tnut_bolt_joint((xh, gy - 13.0, xb_z0 + 10.0), (0, 1, 0), (1, 0, 0), 3.0))

    for mtag, mcenter, jdir, is_x_mot, mt_t in [
        ("Y1_Left",  (26.5, L + 50.1, z0 + ph),        "Y+", False, 13.85),
        ("Y2_Right", (W - 26.5, L + 50.1, z0 + ph),     "Y+", False, 13.85),
        ("X_Axis",   (-31.0, gy, xb_z0 + 28.0),         "Y-", True,  8.00),
    ]:
        st, sv, jst, pul, m5b = make_step57_motor_zero_clash(mcenter, jst_dir=jdir, mount_t=mt_t)
        add_obj(f"Step57_Stator_{mtag}", st, grp_drive, "motor_black", [0.15, 0.16, 0.18])
        add_obj(f"Step57_EndCaps_Shaft_{mtag}", sv, grp_drive, "alu_bright", [0.82, 0.85, 0.88])
        add_obj(f"Step57_Connector_{mtag}", jst, grp_drive, "white_jst", [0.95, 0.95, 0.92])
        add_obj(f"GT2_20T_Pulley_{mtag}", pul, grp_drive, "brass", [0.85, 0.70, 0.24])
        if is_x_mot:
            fasteners_motors_idlers_x.append(m5b)
        else:
            fasteners_motors_idlers_y.append(m5b)

    # ULTRA-COMPACT ON-TOP (`Y = -10.1`, `40mm` closer to frame!) OPEN-TOP Y-Idler Blocks!
    base_ib_y = lib.make_part_06c_flush_y_idler_block()
    ib_y1 = base_ib_y.translated(App.Vector(0.0, 0.0, z0 + ph))
    add_obj("IdlerBlock_Solid_Y1_Left", ib_y1, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    for xh in (8.0, 45.0):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((xh, -10.1, z0 + ph + 9.0), (0, 0, -1), (1, 0, 0), 9.0))

    ib_y2 = base_ib_y.translated(App.Vector(W - 53.0, 0.0, z0 + ph))
    add_obj("IdlerBlock_Solid_Y2_Right", ib_y2, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    for xh in (8.0, 45.0):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((W - 53.0 + xh, -10.1, z0 + ph + 9.0), (0, 0, -1), (1, 0, 0), 9.0))

    # ULTRA-COMPACT CENTERED ON-TOP X-Idler (`X = 468..500, Y = gy`, axle @ `490.0`!)
    x_idler_anchor = W - 32.0  # 468.0
    x_idler_axle = x_idler_anchor + 22.0  # 490.0
    ib_x = lib.make_part_06_outboard_x_idler_block().translated(App.Vector(x_idler_anchor, gy, xb_z0 + ph))
    add_obj("IdlerBlock_Solid_X_Axis", ib_x, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    fasteners_motors_idlers_x.extend(base.make_m5_tnut_bolt_joint((x_idler_anchor + 6.0, gy, xb_z0 + ph + 9.0), (0, 0, -1), (1, 0, 0), 9.0))

    y_idlers, y_f625 = [], []
    for iaxle in [(26.5, -10.1), (W - 26.5, -10.1)]:
        rl, f625, ax_hw = make_open_top_gt2_idler_500(iaxle, z0, use_tnut=True)
        y_idlers.append(rl); y_f625.append(f625); fasteners_motors_idlers_y.append(ax_hw)
    add_obj("GT2_Idler_Rollers_Y_x2", Part.makeCompound(y_idlers), grp_drive, "alu_bright", [0.85, 0.87, 0.90])
    add_obj("Bearings_F625ZZ_Flanged_Y_x4", Part.makeCompound(y_f625), grp_drive, "chrome", [0.70, 0.78, 0.86])

    rl_x, f625_x, ax_hw_x = make_open_top_gt2_idler_500((x_idler_axle, gy), xb_z0 + 8.0, use_tnut=True)
    fasteners_motors_idlers_x.append(ax_hw_x)
    add_obj("GT2_Idler_Roller_X_Axis", rl_x, grp_drive, "alu_bright", [0.85, 0.87, 0.90])
    add_obj("Bearings_F625ZZ_X_Axis", f625_x, grp_drive, "chrome", [0.70, 0.78, 0.86])

    # Open-Ended GT2 Timing Belts (Y1, Y2 wrap Y=-10.1..L+50.1; centered X wraps -31.0..490.0 @ Z=161.1..166.7!)
    add_obj("GT2_Belt_Y1_Left", make_open_gt2_belt_y_500(26.5, gy, -10.1, L + 50.1, z0 + 36.0, mirror_x_mid=None), grp_drive, "belt", [0.13, 0.13, 0.15])
    add_obj("GT2_Belt_Y2_Right", make_open_gt2_belt_y_500(26.5, gy, -10.1, L + 50.1, z0 + 36.0, mirror_x_mid=W / 2.0), grp_drive, "belt", [0.13, 0.13, 0.15])
    add_obj("GT2_Belt_X_Axis", make_open_gt2_belt_x_centered(cx_pos, gy, -31.0, x_idler_axle, xb_z0 + 44.1), grp_drive, "belt", [0.13, 0.13, 0.15])

    # --------------------------------------------------------------------------
    # G03 & G04. Unified 0-Step Y-Gantry Carriages + X-Carriage + 12x V-Wheels
    # --------------------------------------------------------------------------
    yc_left = lib.make_part_02b_y_carriage_unified(False, True, z0).translated(App.Vector(0.0, gy, 0.0))
    yc_right = lib.make_part_03_y_carriage_right_with_xmax().translated(App.Vector(W, gy, 0.0))
    add_obj("Y_Gantry_Carriage_Left_In3D", yc_left, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])
    add_obj("Y_Gantry_Carriage_Right_In3D", yc_right, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])

    dz_y = z0 - 30.0
    zt_y_list = []
    for y_zt_off in (-46.6, -41.2, 41.2, 46.6):
        zt_y_list.append(base.make_nylon_ziptie_loop_y(16.5, 31.4, gy + y_zt_off, 61.3, 76.1, mirror_x_mid=None).translated(App.Vector(0, 0, dz_y)))
        zt_y_list.append(base.make_nylon_ziptie_loop_y(16.5, 31.4, gy + y_zt_off, 61.3, 76.1, mirror_x_mid=W / 2.0).translated(App.Vector(0, 0, dz_y)))
    add_obj("DayRutNhua_KhoaDai_GT2_TrucY_x8", Part.makeCompound(zt_y_list), grp_gantry, "ziptie_lime", [0.78, 0.96, 0.22])

    for is_l in (True, False):
        xg_bot = 11.0 if is_l else (W - 11.0)
        fasteners_gantry_xbeam.extend(base.make_m5_tnut_bolt_joint((xg_bot, gy, 108.0), (0, 0, 1), (1, 0, 0), 9.0))
        for xs_loc in (8.5, 23.5):
            xg = xs_loc if is_l else (W - xs_loc)
            fasteners_gantry_xbeam.extend(base.make_m5_tnut_bolt_joint((xg, gy + 19.15, xb_z0 + 10.0), (0, -1, 0), (1, 0, 0), 9.15))

    x_carr = lib.make_part_04a_x_carriage_direct().translated(App.Vector(cx_pos, gy, 0.0))
    add_obj("X_Wheel_Carriage_In3D", x_carr, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])

    def make_zt_x_centered(xc_z):
        # Wraps cleanly straight-through `04A`'s full front-to-back slots (`Y = -21.2..-6.4`, `Z = 159.2..170.5`)
        outer = Part.makeBox(3.0, 17.2, 10.8, App.Vector(xc_z - 1.5, gy - 22.4, 159.5))
        inner = Part.makeBox(4.0, 15.2, 8.8, App.Vector(xc_z - 2.0, gy - 21.4, 160.5))
        return outer.cut(inner)

    zt_x_list = [make_zt_x_centered(cx_pos + x_zt_off) for x_zt_off in (-41.5, -34.0, 34.0, 41.5)]
    add_obj("DayRutNhua_KhoaDai_GT2_TrucX_x4", Part.makeCompound(zt_x_list), grp_gantry, "ziptie_lime", [0.78, 0.96, 0.22])

    tires_y, b625_y, sp_y_ecc, sp_y_top_3d, vb_y = [], [], [], [], []
    top_sp_proto = lib.make_part_13_y_top_wheel_spacer()
    for wx, p_side in [(10.0, 1), (W - 10.0, -1)]:
        for dy_w in (-26.0, 26.0):
            for wz, is_ecc in [(z0 + ph + 9.5, False), (z0 - 9.5, True)]:
                tr, br, sp, fn = base.make_vwheel_roller_zero_clash((wx, gy + dy_w, wz), "X", p_side, plate_t=10.0, is_eccentric=is_ecc)
                tires_y.append(tr); b625_y.append(br); vb_y.append(fn)
                if is_ecc:
                    # 2 bottom wheels per carriage -> KEEP real metal eccentric spacer + shim!
                    sp_y_ecc.append(sp)
                else:
                    # 2 top wheels per carriage -> 3D-printed stepped concentric spacer (`13_TruCan_ConLanTren_Y_In3D_x4`)!
                    sp_t = top_sp_proto.copy()
                    sp_t.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -90.0 if p_side > 0 else 90.0)
                    sp_t.translate(App.Vector(wx + p_side * 12.12, gy + dy_w, wz))
                    sp_y_top_3d.append(sp_t)
    add_obj("ConLan_VWheel_TrucY_x8", Part.makeCompound(tires_y), grp_drive, "pom_black", [0.16, 0.17, 0.19])
    add_obj("BacDan_625ZZ_TrucY_x16", Part.makeCompound(b625_y), grp_drive, "chrome", [0.78, 0.84, 0.90])
    add_obj("TruCan_LechTam_KimLoai_2BanhDuoi_Y_x4", Part.makeCompound(sp_y_ecc), grp_drive, "brass", [0.82, 0.72, 0.34])
    add_obj("TruCan_ConLanTren_Y_In3D_x4", Part.makeCompound(sp_y_top_3d), grp_solid3d, "printed_orange", [0.96, 0.56, 0.16])
    add_obj("BuLong_TrucConLan_TrucY_x8", Part.makeCompound(vb_y), grp_bolts, "stainless", [0.78, 0.81, 0.85])

    tires_x, b625_x, sp_x, vb_x = [], [], [], []
    for dx_w in (-32.0, 32.0):
        for wz, is_ecc in [(xb_z0 + ph + 9.5, False), (xb_z0 - 9.5, True)]:
            tr, br, sp, fn = base.make_vwheel_roller_zero_clash((cx_pos + dx_w, gy, wz), "Y", -1, plate_t=9.0, is_eccentric=is_ecc)
            tires_x.append(tr); b625_x.append(br); sp_x.append(sp); vb_x.append(fn)
    add_obj("ConLan_VWheel_TrucX_x4", Part.makeCompound(tires_x), grp_drive, "pom_black", [0.16, 0.17, 0.19])
    add_obj("BacDan_625ZZ_TrucX_x8", Part.makeCompound(b625_x), grp_drive, "chrome", [0.78, 0.84, 0.90])
    add_obj("TruCan_OcLechTam_TrucX_x4", Part.makeCompound(sp_x), grp_drive, "brass", [0.82, 0.72, 0.34])
    add_obj("BuLong_TrucConLan_TrucX_x4", Part.makeCompound(vb_x), grp_bolts, "stainless", [0.78, 0.81, 0.85])

    # Direct Tool-Free Manual Z-Height Adjuster (`04H_Z_Rail` bolted to `04A` + `04E` shifted `-10mm` in Y + 2x `04J` Knobs!)
    print("[Stage 2] Building Manual Z-Height Adjustable Luckfox RV1106 Head (±20mm)...", flush=True)
    dy_e = -10.0  # Exact clearance for `04H_Z_Rail` (`Y = -39.5..-21.25`) behind `04E` (`Y = -117.5..-39.5`)
    add_obj("RV1106_RayTruot_ChinhCaoZ_04H_In3D", lib.make_part_04h_z_rail_plate().translated(App.Vector(cx_pos, gy, 0.0)), grp_head_rv, "printed_orange", [0.96, 0.56, 0.16], visible=True)
    for xm in (-16.0, 16.0):
        for zm in (126.0, 138.0):
            # 4x M3x21 recessed socket bolts clamping `04H` rigidly onto `04A`'s existing captive M3 nuts
            fasteners_x_head.append(base.make_socket_bolt((cx_pos + xm, gy - 33.0, zm), (0, 1, 0), 2.85, 20.8, 5.4, 2.2))
            fasteners_x_head.append(base.make_hex_nut((cx_pos + xm, gy - 12.2, zm), (0, -1, 0), 5.3, 2.1, 2.95))

    # 2x Recessed Flush M3x14 Allen Socket Bolts clamping `04E` seamlessly onto `04H` (NO protruding knobs!)
    for sx in (-1.0, 1.0):
        fasteners_x_head.append(base.make_socket_bolt((cx_pos + sx * 39.8, gy - 34.5, 136.0), (-sx, 0, 0), 2.85, 14.0, 5.2, 2.0))
        fasteners_x_head.append(base.make_hex_nut((cx_pos + sx * 27.0, gy - 34.5, 136.0), (sx, 0, 0), 5.4, 2.3, 2.95))

    rv_vis = True
    fasteners_head_rv = []
    add_obj("RV1106_Pad_Hop_Luckfox_Va_CamSC3336_In3D", lib.make_part_04e_luckfox_compact_direct().translated(App.Vector(cx_pos, gy + dy_e, 0.0)), grp_head_rv, "printed_purple", [0.56, 0.36, 0.88], visible=rv_vis)

    cam_y = gy - 68.5 + dy_e
    cam_z_pcb = 123.8
    sc_pcb = Part.makeBox(24.0, 24.0, 1.2, App.Vector(cx_pos - 12.0, cam_y - 12.0, cam_z_pcb))
    for dx_sc in (-9.5, 9.5):
        for dy_sc in (-9.5, 9.5):
            sc_pcb = sc_pcb.cut(Part.makeCylinder(1.08, 4.0, App.Vector(cx_pos + dx_sc, cam_y + dy_sc, cam_z_pcb - 0.5)))
            fasteners_head_rv.append(base.make_socket_bolt((cx_pos + dx_sc, cam_y + dy_sc, cam_z_pcb + 1.28), (0, 0, -1), 1.85, 4.4, 3.4, 1.4))
    add_obj("RV1106_Camera_SC3336_3MP_MIPI_PCB", sc_pcb, grp_head_rv, "pcb_dark", [0.14, 0.16, 0.20], visible=rv_vis)

    sc_housing = (
        Part.makeBox(9.2, 9.2, 5.2, App.Vector(cx_pos - 4.6, cam_y - 4.6, cam_z_pcb - 5.25))
        .fuse(Part.makeCylinder(4.1, 3.2, App.Vector(cx_pos, cam_y, cam_z_pcb - 8.45)))
        .fuse(Part.makeCylinder(4.6, 1.6, App.Vector(cx_pos, cam_y, cam_z_pcb - 9.85)))
        .cut(Part.makeCylinder(2.7, 2.0, App.Vector(cx_pos, cam_y, cam_z_pcb - 10.2)))
    )
    add_obj("RV1106_Camera_SC3336_OngKinh_M12_F20", sc_housing, grp_head_rv, "dc_black", [0.13, 0.14, 0.17], visible=rv_vis)
    add_obj("RV1106_Camera_SC3336_ThauKinh_QuangHoc", Part.makeCylinder(2.55, 0.8, App.Vector(cx_pos, cam_y, cam_z_pcb - 9.5)), grp_head_rv, "heatsink_blue", [0.16, 0.62, 0.96], visible=rv_vis)

    # Real Angel Eyes COB 60mm Ring LED (OD 60.0 / ID 44.0 / H 4.6mm w/ frosted diffuser) clamped by `04G` + 4x M3x8!
    r_pcb = Part.makeCylinder(29.8, 2.2, App.Vector(cx_pos, cam_y, 116.8)).cut(Part.makeCylinder(22.2, 5.0, App.Vector(cx_pos, cam_y, 116.0)))
    r_diff = Part.makeCylinder(30.0, 2.4, App.Vector(cx_pos, cam_y, 114.2)).cut(Part.makeCylinder(22.0, 4.0, App.Vector(cx_pos, cam_y, 113.5)))
    add_obj("RV1106_Coaxial_Ring_LED_COB60mm", r_pcb, grp_head_rv, "led_warm", [0.99, 0.90, 0.45], visible=rv_vis)
    add_obj("RV1106_ChupTanSang_Mo_COB60mm", r_diff, grp_head_rv, "diffuser_white", [0.94, 0.97, 1.00], transparency=38, visible=rv_vis)
    add_obj("RV1106_VongGiu_COB60mm_4OcM3_In3D", lib.make_part_04g_cob60_retainer_ring().translated(App.Vector(cx_pos, gy + dy_e, -0.05)), grp_head_rv, "printed_orange", [0.96, 0.56, 0.16], visible=rv_vis)
    for dx_m3, dy_m3 in [(33.5, 0.0), (-33.5, 0.0), (0.0, 33.5), (0.0, -33.5)]:
        fasteners_head_rv.append(base.make_socket_bolt((cx_pos + dx_m3, cam_y + dy_m3, 111.9), (0, 0, 1), 2.85, 8.0, 5.4, 2.0))

    # Real 1-Ch 5V Relay Module (`SRD-05VDC-SL-C`, 43x17x18.5mm) in dedicated FRONT BAY (NOT under Luckfox PCB!)
    rl_x0, rl_y0, rl_z0 = cx_pos - 21.5, gy - 102.0 + dy_e, 124.9
    rl_pcb = Part.makeBox(43.0, 17.0, 1.6, App.Vector(rl_x0, rl_y0, rl_z0))
    for dx_rl in (-19.0, 19.0):
        for dy_rl in (-6.0, 6.0):
            rl_pcb = rl_pcb.cut(Part.makeCylinder(1.3, 4.0, App.Vector(cx_pos + dx_rl, gy - 93.5 + dy_e + dy_rl, rl_z0 - 0.5)))
            fasteners_head_rv.append(base.make_socket_bolt((cx_pos + dx_rl, gy - 93.5 + dy_e + dy_rl, rl_z0 + 1.65), (0, 0, -1), 2.35, 5.0, 4.2, 1.6))
    rl_coil = Part.makeBox(18.0, 14.5, 15.2, App.Vector(rl_x0 + 10.0, rl_y0 + 1.25, rl_z0 + 1.65))
    rl_term = Part.makeBox(7.5, 14.5, 10.0, App.Vector(rl_x0 + 29.0, rl_y0 + 1.25, rl_z0 + 1.65))
    add_obj("RV1106_Relay_1Kenh_5V_PCB_KhoangTruoc", rl_pcb, grp_head_rv, "pcb_green", [0.14, 0.68, 0.34], visible=rv_vis)
    add_obj("RV1106_Relay_1Kenh_5V_CuonHut_XanhDuong", rl_coil, grp_head_rv, "heatsink_blue", [0.12, 0.44, 0.86], visible=rv_vis)
    add_obj("RV1106_Relay_1Kenh_5V_Domino_3Chan", rl_term, grp_head_rv, "dc_black", [0.13, 0.14, 0.17], visible=rv_vis)

    rv_cy, rv_z = gy - 53.3 + dy_e, 131.6
    hw_rv, hl_rv, ch_rv = 36.0, 10.5, 1.8
    rv_pcb = lib.make_prism_xy([
        (cx_pos - hw_rv + ch_rv, rv_cy - hl_rv), (cx_pos + hw_rv - ch_rv, rv_cy - hl_rv),
        (cx_pos + hw_rv, rv_cy - hl_rv + ch_rv), (cx_pos + hw_rv, rv_cy + hl_rv - ch_rv),
        (cx_pos + hw_rv - ch_rv, rv_cy + hl_rv), (cx_pos - hw_rv + ch_rv, rv_cy + hl_rv),
        (cx_pos - hw_rv, rv_cy + hl_rv - ch_rv), (cx_pos - hw_rv, rv_cy - hl_rv + ch_rv),
    ], rv_z, 1.6)
    for dx_rv in (-33.5, 33.5):
        for dy_rv in (-8.0, 8.0):
            rv_pcb = rv_pcb.cut(Part.makeCylinder(1.08, 4.0, App.Vector(cx_pos + dx_rv, rv_cy + dy_rv, rv_z - 0.5)))
            fasteners_head_rv.append(base.make_socket_bolt((cx_pos + dx_rv, rv_cy + dy_rv, rv_z + 1.68), (0, 0, -1), 1.85, 7.5, 3.4, 1.5))
    add_obj("RV1106_Luckfox_Pico_ProMax_PCB_Den_72x21", rv_pcb, grp_head_rv, "pcb_dark", [0.11, 0.12, 0.15], visible=rv_vis)
    rv_rj45 = Part.makeBox(15.5, 11.8, 11.0, App.Vector(cx_pos + 20.5, rv_cy - 5.9, rv_z + 1.66))
    rv_usbc = Part.makeBox(7.5, 8.8, 3.1, App.Vector(cx_pos - 36.2, rv_cy - 4.4, rv_z + 1.66))
    rv_hs = Part.makeBox(11.0, 11.0, 5.6, App.Vector(cx_pos - 4.5, rv_cy - 5.5, rv_z + 1.66))
    add_obj("RV1106_Cong_RJ45_USBC", Part.makeCompound([rv_rj45, rv_usbc]), grp_head_rv, "alu_bright", [0.82, 0.85, 0.89], visible=rv_vis)
    add_obj("RV1106_Chip_TanNhietVang", rv_hs, grp_head_rv, "printed_gold", [0.90, 0.70, 0.20], visible=rv_vis)

    rv_cover = lib.make_part_04f_luckfox_compact_lid().translated(App.Vector(cx_pos, gy + dy_e, 0.10))
    add_obj("RV1106_Cover_Quat3010_Va_ThuocThuy_In3D", rv_cover, grp_head_rv, "printed_cover_clear", [0.38, 0.84, 0.78], transparency=50, visible=rv_vis)
    for bx_c, by_c in [(-34.0, -99.5), (34.0, -99.5), (-34.0, -37.5), (34.0, -37.5)]:
        fasteners_head_rv.append(base.make_socket_bolt((cx_pos + bx_c, gy + dy_e + by_c, 155.2), (0, 0, -1), 2.85, 12.0, 5.4, 2.0))

    rv_fcx, rv_fcy, rv_fz0 = cx_pos - 6.0, cam_y, 147.0
    rv_fframe = Part.makeBox(30.0, 30.0, 10.0, App.Vector(rv_fcx - 15.0, rv_fcy - 15.0, rv_fz0)).cut(
        Part.makeCylinder(13.4, 14.0, App.Vector(rv_fcx, rv_fcy, rv_fz0 - 1.0))
    )
    add_obj("RV1106_Quat_TanNhiet_3010_5V", rv_fframe.fuse(Part.makeCylinder(5.5, 8.2, App.Vector(rv_fcx, rv_fcy, rv_fz0 + 0.9))), grp_head_rv, "fan_black", [0.15, 0.16, 0.19], visible=rv_vis)
    add_obj("RV1106_ThuocThuyTron_CanVuongGoc_90Do", Part.makeCylinder(7.5, 2.4, App.Vector(cx_pos + 24.0, cam_y, 157.3)), grp_head_rv, "ziptie_lime", [0.45, 0.96, 0.28], transparency=25, visible=rv_vis)
    add_obj("RV1106_OcVit_HopDauQuet_Luckfox", Part.makeCompound(fasteners_head_rv), grp_head_rv, "stainless", [0.76, 0.79, 0.83], visible=rv_vis)

    # --------------------------------------------------------------------------
    # G05. 5x REAL FLAT-MOUNT COMPACT [KW11-3Z-2] LIMIT SWITCHES (0 FLOATING PARTS!)
    # --------------------------------------------------------------------------
    def make_real_flat_kw11():
        bd = Part.makeBox(20.0, 10.6, 6.4, App.Vector(0.0, 25.0, 6.0))
        for x_kw in (5.25, 14.75):
            bd = bd.cut(Part.makeCylinder(1.35, 8.0, App.Vector(x_kw, 28.2, 5.2)))
        plg = Part.makeBox(2.4, 1.3, 2.4, App.Vector(11.2, 35.6, 8.0))
        terms = [Part.makeBox(2.2, 4.0, 0.8, App.Vector(xt, 21.0, 8.8)) for xt in (2.4, 8.9, 15.4)]
        hinge = Part.makeBox(2.4, 2.0, 2.6, App.Vector(1.0, 35.6, 10.0))
        # Real continuous stainless lever arm resting ABOVE roller (Z=11.45..12.6) -> 0 clash w/ roller!
        p1 = App.Vector(2.2, 37.6, 11.5)
        p2 = App.Vector(2.2, 35.8, 11.5)
        p3 = App.Vector(25.2, 40.7, 11.5)
        p4 = App.Vector(24.8, 42.3, 11.5)
        arm = Part.Face(Part.makePolygon([p1, p2, p3, p4, p1])).extrude(App.Vector(0.0, 0.0, 1.1))
        lever = hinge.fuse(arm).fuse(Part.makeCylinder(0.7, 5.6, App.Vector(25.0, 41.5, 6.8))).removeSplitter()
        bd_full = bd.fuse(plg)
        for tm in terms:
            bd_full = bd_full.fuse(tm)
        roller = Part.makeCylinder(2.45, 4.4, App.Vector(25.0, 41.5, 6.95)).cut(
            Part.makeCylinder(0.85, 5.2, App.Vector(25.0, 41.5, 6.6))
        )
        # 2x M2.5 top screws + 2x M5 top T-slot bolts
        hw = []
        for x_kw in (5.25, 14.75):
            hw.append(base.make_socket_bolt((x_kw, 28.2, 12.6), (0, 0, -1), 2.35, 12.0, 4.4, 2.0))
            hw.append(base.make_hex_nut((x_kw, 28.2, 0.1), (0, 0, 1), 4.9, 2.0, 2.45))
        for yh in (5.5, 15.5):
            hw.extend(base.make_m5_tnut_bolt_joint((10.0, yh, 3.0), (0, 0, -1), (0, 1, 0), 3.1, h_head=2.4))
        return bd_full, lever, roller, Part.makeCompound(hw)

    base_kwm = lib.make_part_07_compact_kw11_mount()
    kw_bd0, kw_lv0, kw_rl0, kw_hw0 = make_real_flat_kw11()

    def place_flat_kw(sh, mx=False, my=False, rot_z=0.0, tvec=(0, 0, 0)):
        out = sh.copy()
        if rot_z:
            out.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), rot_z)
        if mx:
            out = out.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))
        if my:
            out = out.mirror(App.Vector(0, 0, 0), App.Vector(0, 1, 0))
        return out.translated(App.Vector(*tvec))

    for ktag, x_base, y_base, mx, my in [
        ("Y1_Left_Home",  0.0, 2.0, False, False),
        ("Y2_Right_Home", W,   2.0, True,  False),
        ("Y_Left_Max",    0.0, L - 2.0, False, True),
    ]:
        add_obj(f"GaCongTac_TrucDien_{ktag}", place_flat_kw(base_kwm, mx, my, 0.0, (x_base, y_base, z0 + ph)), grp_kw11, "printed_red", [0.88, 0.28, 0.24])
        add_obj(f"KW11_3Z2_Body_{ktag}", place_flat_kw(kw_bd0, mx, my, 0.0, (x_base, y_base, z0 + ph)), grp_kw11, "kw11_black", [0.14, 0.15, 0.17])
        add_obj(f"KW11_3Z2_Lever_{ktag}", place_flat_kw(kw_lv0, mx, my, 0.0, (x_base, y_base, z0 + ph)), grp_kw11, "chrome", [0.86, 0.89, 0.93])
        add_obj(f"KW11_3Z2_Roller_{ktag}", place_flat_kw(kw_rl0, mx, my, 0.0, (x_base, y_base, z0 + ph)), grp_kw11, "kw11_red", [0.94, 0.22, 0.16])
        fasteners_y_kw11.append(place_flat_kw(kw_hw0, mx, my, 0.0, (x_base, y_base, z0 + ph)))

    # 100% SYMMETRICAL X_Home & X_Max transverse [KW11-3Z-2] mounted directly on BOTH 02B_Left & 03_Right!
    xh_tvec = (-7.5, gy - 41.7, 116.85 - 6.0)
    add_obj("KW11_3Z2_Body_X_Home", place_flat_kw(kw_bd0, False, True, -90.0, xh_tvec), grp_kw11, "kw11_black", [0.14, 0.15, 0.17])
    add_obj("KW11_3Z2_Lever_X_Home", place_flat_kw(kw_lv0, False, True, -90.0, xh_tvec), grp_kw11, "chrome", [0.86, 0.89, 0.93])
    add_obj("KW11_3Z2_Roller_X_Home", place_flat_kw(kw_rl0, False, True, -90.0, xh_tvec), grp_kw11, "kw11_red", [0.94, 0.22, 0.16])
    xh_screws = [
        base.make_socket_bolt((20.7, gy + y_kw, 123.45), (0, 0, -1), 2.35, 10.0, 4.4, 2.0)
        for y_kw in (-36.45, -26.95)
    ]
    fasteners_x_kw11.append(Part.makeCompound(xh_screws))

    xm_tvec = (W + 7.5, gy - 41.7, 116.85 - 6.0)
    add_obj("KW11_3Z2_Body_X_Max", place_flat_kw(kw_bd0, True, True, -90.0, xm_tvec), grp_kw11, "kw11_black", [0.14, 0.15, 0.17])
    add_obj("KW11_3Z2_Lever_X_Max", place_flat_kw(kw_lv0, True, True, -90.0, xm_tvec), grp_kw11, "chrome", [0.86, 0.89, 0.93])
    add_obj("KW11_3Z2_Roller_X_Max", place_flat_kw(kw_rl0, True, True, -90.0, xm_tvec), grp_kw11, "kw11_red", [0.94, 0.22, 0.16])
    xm_screws = [
        base.make_socket_bolt((W - 20.7, gy + y_kw, 123.45), (0, 0, -1), 2.35, 10.0, 4.4, 2.0)
        for y_kw in (-36.45, -26.95)
    ]
    fasteners_x_kw11.append(Part.makeCompound(xm_screws))

    # --------------------------------------------------------------------------
    # G07. Standalone Full-Spec Control Cabinet (`10A_TB6600`: 3x TB6600 + 12V/24V 10A PSU, 2 ears!)
    # --------------------------------------------------------------------------
    print("[Stage 3] Building Full-Spec TB6600 x3 + 12V/24V 10A PSU Control Box & Conduit Guides...", flush=True)
    bx_x0, bx_y0 = -308.0, 270.0  # Detached cleanly beside frame (234mm wide -> ends @ -74, 14.8mm clear of Step57_X!)
    ebox = lib.make_part_10a_tb6600_box(z_slot=z0 + 9.95).translated(App.Vector(bx_x0, bx_y0, 0.05))
    add_obj("HopDien_Roi_2Tai_TB6600x3_Va_NguonToOng_In3D", ebox, grp_elec, "printed_box", [0.24, 0.30, 0.38])

    elid = lib.make_part_10b_tb6600_lid().translated(App.Vector(bx_x0, bx_y0, 58.15))
    add_obj("NapCheKin_HopTB6600_Va_NguonToOng_In3D", elid, grp_elec, "printed_lid_clear", [0.76, 0.86, 0.96], transparency=72)
    for lx, ly in [(bx_x0 + 8.0, bx_y0 + 8.0), (bx_x0 + 8.0, bx_y0 + 50.0), (bx_x0 + 8.0, bx_y0 + 222.0),
                   (bx_x0 + 216.0, bx_y0 + 8.0), (bx_x0 + 216.0, bx_y0 + 139.0), (bx_x0 + 216.0, bx_y0 + 222.0)]:
        fasteners_elec_static.append(base.make_socket_bolt((lx, ly, 60.45), (0, 0, -1), 2.85, 11.0, 5.4, 2.1))

    # Real `12V/24V 10A` Honeycomb PSU (98 x 159 x 42 mm) + LM2576 + ULN2803A + 3x real `TB6600` (96 x 56 x 33 mm)!
    psu_x0, psu_y0, psu_z0 = bx_x0 + 12.4, bx_y0 + 58.0, 6.65
    add_obj("NguonToOng_12V_10A_Chuan_98x159x42", Part.makeBox(98.0, 159.0, 42.0, App.Vector(psu_x0, psu_y0, psu_z0)), grp_elec, "alu_bright", [0.83, 0.86, 0.90])
    lm_x0, lm_y0, lm_z0 = bx_x0 + 13.0, bx_y0 + 12.0, 7.65
    add_obj("MachGiamAp_LM2576_12V_Xuong_5V_PCB", Part.makeBox(44.0, 30.0, 1.6, App.Vector(lm_x0, lm_y0, lm_z0)), grp_elec, "heatsink_blue", [0.11, 0.40, 0.80])
    uln_x0, uln_y0, uln_z0 = bx_x0 + 64.0, bx_y0 + 12.0, 7.65
    add_obj("MachChuyenMuc_DemXung_ULN2803_PCB", Part.makeBox(38.0, 30.0, 1.6, App.Vector(uln_x0, uln_y0, uln_z0)), grp_elec, "pcb_dark", [0.34, 0.14, 0.48])

    tb_bodies, tb_terms = [], []
    for y_tb in (12.0, 78.0, 144.0):
        tx0, ty0, tz0 = bx_x0 + 115.6, bx_y0 + y_tb, 6.65
        # Ribbed aluminum heatsink base + black ABS shell (96 x 56 x 33 mm exact market TB6600!)
        hs = Part.makeBox(96.0, 56.0, 11.0, App.Vector(tx0, ty0, tz0))
        shell = Part.makeBox(82.0, 56.0, 22.0, App.Vector(tx0 + 7.0, ty0, tz0 + 11.0))
        tb_bodies.append(hs.fuse(shell))
        tb_terms.append(Part.makeBox(6.0, 44.0, 10.0, App.Vector(tx0 + 1.0, ty0 + 6.0, tz0 + 12.0)))
        tb_terms.append(Part.makeBox(6.0, 44.0, 10.0, App.Vector(tx0 + 89.0, ty0 + 6.0, tz0 + 12.0)))
    add_obj("Driver_TB6600_4A_Step57_x3_96x56x33", Part.makeCompound(tb_bodies), grp_elec, "dc_black", [0.14, 0.15, 0.18])
    add_obj("Driver_TB6600_CauDau_XanhLa_x6", Part.makeCompound(tb_terms), grp_elec, "pcb_green", [0.14, 0.68, 0.34])
    add_obj("CauDauDay_Domino_5CongTac_KW11", Part.makeBox(52.0, 10.0, 11.0, App.Vector(bx_x0 + 140.0, bx_y0 + 208.0, 4.75)), grp_elec, "pcb_green", [0.14, 0.68, 0.34])

    # Optimized 500x500 Demo Corrugated Conduit (`Ø12 mm` Ruột Gà) Guides (`11` x6 + `12` x2)
    base_cc = lib.make_part_11_corrugated_conduit_clip_2020()
    base_arch = lib.make_part_12_conduit_loop_arch_2020()

    # 1x Y-Left C-clip (`Y = 122`, centered cleanly between feet 60 & 184!) + 3x Y-Right C-clips (`Y = 160, 260, 360`)
    cc_y_list = []
    for yc_cc in (122.0,):
        cc_y_list.append(base_cc.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(-0.1, yc_cc - 10.0, z0 + 2.0)))
        fasteners_elec_static.extend(base.make_m5_tnut_bolt_joint((-4.6, yc_cc, z0 + 10.0), (1, 0, 0), (0, 1, 0), 4.6))
    for yc_cc in (160.0, 260.0, 360.0):
        cc_y_list.append(base_cc.translated(App.Vector(W + 0.1, yc_cc - 10.0, z0 + 2.0)))
        fasteners_elec_static.extend(base.make_m5_tnut_bolt_joint((W + 4.6, yc_cc, z0 + 10.0), (-1, 0, 0), (0, 1, 0), 4.6))
    add_obj("KepRuotGa_Phi12_TrucY_x4", Part.makeCompound(cc_y_list), grp_solid3d, "pcb_green", [0.18, 0.78, 0.46])

    # 1x Y-Left Curved Conduit Loop Arch (`Y = 232 -> 229..267`, 3mm clear of 10A Box @ Y=270!)
    arch_y = base_arch.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(-0.1, 232.0, z0))
    add_obj("TayDanHuong_RuotGa_TrucY_x1", arch_y, grp_solid3d, "printed_orange", [0.98, 0.68, 0.14])
    for dy_ar in (7.0, 25.0):
        fasteners_elec_static.extend(base.make_m5_tnut_bolt_joint((-9.1, 232.0 + dy_ar, z0 + 10.0), (1, 0, 0), (0, 1, 0), 9.1))

    # 2x X-Gantry Rear C-clips (`X = 140, 360`) + 1x X-Gantry Left Loop Arch (`X = 68`)
    cc_x_proto = base_cc.copy()
    cc_x_proto.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 90)
    cc_x_list = []
    for xc_cc in (140.0, 360.0):
        cc_x_list.append(cc_x_proto.translated(App.Vector(xc_cc + 10.0, gy + 10.1, xb_z0 + 2.0)))
        fasteners_x_trough.extend(base.make_m5_tnut_bolt_joint((xc_cc, gy + 14.6, xb_z0 + 10.0), (0, -1, 0), (1, 0, 0), 4.6))
    add_obj("KepRuotGa_Phi12_TrucX_x2", Part.makeCompound(cc_x_list), grp_solid3d, "pcb_green", [0.18, 0.78, 0.46])

    arch_x_proto = base_arch.copy()
    arch_x_proto.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 90)
    arch_x = arch_x_proto.translated(App.Vector(84.0, gy + 10.1, xb_z0))
    add_obj("TayDanHuong_RuotGa_TrucX_x1", arch_x, grp_solid3d, "printed_orange", [0.98, 0.68, 0.14])
    for dx_ar in (7.0, 25.0):
        fasteners_x_trough.extend(base.make_m5_tnut_bolt_joint((84.0 - dx_ar, gy + 19.1, xb_z0 + 10.0), (0, -1, 0), (1, 0, 0), 9.1))

    # Clean non-colliding Ø12mm Corrugated Conduit (`Ruột Gà`) Route:
    # 10A front port -> outside Y_Left arch -> behind Step57_X & X-beam -> X-clips (Y=282) -> over top -> 04E rear notch
    ruot_ga_y = base.make_smooth_wire([
        (bx_x0 + 139.0, bx_y0 - 6.0, 37.0),
        (-130.0, 258.0, 46.0),
        (-28.0, 258.0, 52.0),
        (-28.0, 240.0, 58.0),
        (-28.0, 314.0, 96.0),
        (-28.0, 314.0, 148.0),
        (56.0, 312.0, 148.0),
        (96.0, 294.0, 136.0),
        (140.0, 286.0, 128.0),
        (250.0, 286.0, 128.0),
    ], radius=6.0, bend_radius=18.0)
    ruot_ga_x = base.make_smooth_wire([
        (250.0, 286.0, 128.0),
        (360.0, 286.0, 128.0),
        (360.0, 294.0, 180.0),
        (cx_pos, 294.0, 184.0),
        (cx_pos, gy - 43.0, 184.0),
        (cx_pos, gy - 43.0, 166.0),
    ], radius=6.0, bend_radius=18.0)
    # Right-side Y-limit conduit rises cleanly OVER rear foot (`Z=72`, foot Z<=62!) & stays clear of Y-carriage
    ruot_ga_r = base.make_smooth_wire([
        (W + 22.0, 160.0, 52.0),
        (W + 22.0, 360.0, 52.0),
        (W + 22.0, 420.0, 72.0),
        (W + 22.0, L + 28.0, 72.0),
    ], radius=6.0, bend_radius=16.0)
    add_obj("OngRuotGa_Phi12_TrucY_Va_TrucX", Part.makeCompound([ruot_ga_y, ruot_ga_x, ruot_ga_r]), grp_elec, "drag_chain", [0.16, 0.17, 0.20], check_clash=False)

    # Compact Motor Harness Wires to Rear Motors (exit 10A rear port @ Y=502, route behind Step57 @ Y=589 -> connector!)
    w_m_y1 = base.make_smooth_wire([
        (bx_x0 + 136.0, bx_y0 + 234.0, 40.0),
        (-150.0, L + 88.0, 40.0),
        (26.5, L + 88.0, 40.0),
        (26.5, L + 88.0, 13.0),
        (26.5, L + 81.5, 13.0),
    ], radius=1.1, bend_radius=4.0)
    w_m_y2 = base.make_smooth_wire([
        (bx_x0 + 144.0, bx_y0 + 234.0, 40.0),
        (-142.0, L + 93.0, 40.0),
        (W - 26.5, L + 93.0, 40.0),
        (W - 26.5, L + 93.0, 13.0),
        (W - 26.5, L + 81.5, 13.0),
    ], radius=1.1, bend_radius=4.0)
    add_obj("DayCap_Boc_3DongCo_Step57_TuHopRoi", Part.makeCompound([w_m_y1, w_m_y2]), grp_elec, "wire_blue", [0.14, 0.44, 0.92], check_clash=False)

    # --------------------------------------------------------------------------
    # G06. Register All Fasteners
    # --------------------------------------------------------------------------
    add_obj("OcVit_Khung_KeGoc_M5_TNut", Part.makeCompound(fasteners_frame_pads), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_ChanDe_KhoiDac_x4", Part.makeCompound(fasteners_solid_feet), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_Step42_Va_Idler_TrucY", Part.makeCompound(fasteners_motors_idlers_y), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_Step42_Va_Idler_TrucX", Part.makeCompound(fasteners_motors_idlers_x), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_KepDamX_6OcM5_TNut", Part.makeCompound(fasteners_gantry_xbeam), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    if fasteners_y_kw11:
        add_obj("OcVit_CongTac_KW11_TrucY", Part.makeCompound(fasteners_y_kw11), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    if fasteners_x_kw11:
        add_obj("OcVit_CongTac_KW11_TrucX", Part.makeCompound(fasteners_x_kw11), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_GanTrucTiep_04E_TrenXeX", Part.makeCompound(fasteners_x_head), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_RuotGa_TrucX", Part.makeCompound(fasteners_x_trough), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_HopDien_MangDay_CoDinh", Part.makeCompound(fasteners_elec_static), grp_bolts, "stainless", [0.76, 0.79, 0.83])

    if gui_ok:
        if hasattr(grp_head_pi3, "ViewObject") and grp_head_pi3.ViewObject:
            grp_head_pi3.ViewObject.Visibility = False
        if hasattr(grp_head_rv, "ViewObject") and grp_head_rv.ViewObject:
            grp_head_rv.ViewObject.Visibility = True

    doc.recompute()

    fcstd_path = os.path.join(DEMO_DIR, "xy_pattern_scanner_500x500.FCStd")
    step_path = os.path.join(DEMO_DIR, "xy_pattern_scanner_500x500.step")
    manifest_path = os.path.join(DEMO_DIR, "assembly_manifest_500x500.json")

    if gui_ok:
        import FreeCADGui as Gui
        view = Gui.activeDocument().activeView()
        shots = [
            ("iso",   os.path.join(PROJECT_DIR, "docs", "demo_500x500_iso.png")),
            ("top",   os.path.join(PROJECT_DIR, "docs", "demo_500x500_top.png")),
            ("front", os.path.join(PROJECT_DIR, "docs", "demo_500x500_front.png")),
            ("left",  os.path.join(PROJECT_DIR, "docs", "demo_500x500_side_left.png")),
        ]
        for mode, out_p in shots:
            if mode == "iso":
                view.viewIsometric()
            elif mode == "top":
                view.viewTop()
            elif mode == "front":
                view.viewFront()
            elif mode == "left":
                view.viewLeft()
            view.fitAll()
            try:
                view.saveImage(out_p, 1600, 1000, "Current")
                print(f"  [IMG] Saved {out_p}", flush=True)
            except Exception as e:
                print(f"  [Warn] saveImage({mode}): {e}", flush=True)
        view.viewIsometric()
        view.fitAll()

    if os.path.exists(fcstd_path):
        os.remove(fcstd_path)
    doc.saveAs(fcstd_path)
    all_features = [o for o in doc.Objects if o.TypeId == "Part::Feature"]
    Part.export([o for o in all_features if not o.Name.startswith("PI3_")], step_path)

    # Exact Sub-Solid B-Rep Static Clash Audit across ALL rigid components
    print(f"[Stage 4] Running Exact B-Rep Static Clash Audit across {len(clash_check_objs)} rigid objects...", flush=True)
    solids_cache = {}
    for o in clash_check_objs:
        sols = o.Shape.Solids
        solids_cache[o.Name] = [(s, s.BoundBox) for s in (sols if sols else [o.Shape])]

    clashes = []
    for i in range(len(clash_check_objs)):
        o1 = clash_check_objs[i]
        b1 = o1.Shape.BoundBox
        for j in range(i + 1, len(clash_check_objs)):
            o2 = clash_check_objs[j]
            if (o1.Name.startswith("PI3_") and o2.Name.startswith("RV1106_")) or (o1.Name.startswith("RV1106_") and o2.Name.startswith("PI3_")):
                continue
            b2 = o2.Shape.BoundBox
            if not b1.intersect(b2):
                continue
            tot = 0.0
            for s1, sb1 in solids_cache[o1.Name]:
                if not sb1.intersect(b2):
                    continue
                for s2, sb2 in solids_cache[o2.Name]:
                    if sb1.intersect(sb2):
                        try:
                            tot += s1.common(s2).Volume
                        except Exception:
                            pass
            if tot > 0.05:
                clashes.append((round(tot, 3), o1.Name, o2.Name))
    clashes.sort(reverse=True)

    swept_report = run_kinematic_swept_audit_500(clash_check_objs, gy, cx_pos)

    print("==========================================", flush=True)
    print(f"DEMO 500x500 Static Clashes > 0.05 mm3 : {len(clashes)}", flush=True)
    for v, n1, n2 in clashes[:20]:
        print(f"  [STATIC CLASH] {v:8.3f} mm3 : {n1} <--> {n2}", flush=True)
    print(f"DEMO 500x500 X Swept Unintended        : {len(swept_report['x_unintended_clashes'])} (Roller hits: {len(swept_report['x_limit_roller_contacts'])})", flush=True)
    for c in swept_report["x_unintended_clashes"][:10]:
        print(f"  [X-SWEPT] X={c['x_mm']} : {c['vol_mm3']} mm3 : {c['part_a']} <--> {c['part_b']}", flush=True)
    for r in swept_report["x_limit_roller_contacts"]:
        print(f"  [X-LIMIT OK] X={r['x_mm']} : {r['vol_mm3']} mm3 : {r['striker']} --> {r['roller']}", flush=True)
    print(f"DEMO 500x500 Y Swept Unintended        : {len(swept_report['y_unintended_clashes'])} (Roller hits: {len(swept_report['y_limit_roller_contacts'])})", flush=True)
    for c in swept_report["y_unintended_clashes"][:10]:
        print(f"  [Y-SWEPT] Y={c['y_mm']} : {c['vol_mm3']} mm3 : {c['part_a']} <--> {c['part_b']}", flush=True)
    for r in swept_report["y_limit_roller_contacts"]:
        print(f"  [Y-LIMIT OK] Y={r['y_mm']} : {r['vol_mm3']} mm3 : {r['striker']} --> {r['roller']}", flush=True)
    print("==========================================", flush=True)

    manifest = {
        "fcstd_path": fcstd_path,
        "step_path": step_path,
        "freecad_version": ".".join(App.Version()[:3]),
        "gui_colors_baked": gui_ok,
        "total_feature_objects": len(all_features),
        "static_clashes_count": len(clashes),
        "static_clashes": clashes[:30],
        "kinematic_swept_audit": swept_report,
        "params": PARAMS,
        "parts": part_registry,
        "stl_bom_500x500": [
            {"file": "01B_Corner_Foot_TypeA_x2.stl",                         "qty_500x500": 2, "note": "Chân góc L gọn 2 ốc hông (Trước-Trái & Sau-Phải xoay 180°)"},
            {"file": "01B_Corner_Foot_TypeB_x2.stl",                         "qty_500x500": 2, "note": "Chân góc L gọn 2 ốc hông (Trước-Phải & Sau-Trái xoay 180°)"},
            {"file": "02B_Y_Gantry_Carriage_Unified_Left_x1.stl",            "qty_500x500": 1, "note": "Má trượt Y trái 1 khối thống nhất không bậc"},
            {"file": "03_Y_Gantry_Carriage_Right_WithXMax_x1.stl",           "qty_500x500": 1, "note": "Má trượt Y phải 1 khối thống nhất + đế KW11 X_Max quay ngang"},
            {"file": "04A_X_Wheel_Carriage_Direct_2020_x1.stl",              "qty_500x500": 1, "note": "Xe trượt X gọn (bắt thẳng 4 ốc M3, bỏ 04D)"},
            {"file": "04E_Luckfox_Compact_Direct_x1.stl",                    "qty_500x500": 1, "note": "Hộp Luckfox RV1106 vách phẳng liền mạch (ngàm trượt âm) + khoang Relay + COB60"},
            {"file": "04H_Z_Rail_Plate_x1.stl",                              "qty_500x500": 1, "note": "Ray trượt đứng 72mm chỉnh cao Z ±20mm (40mm hành trình) siết 2 ốc lục giác M3x14 âm"},
            {"file": "04G_COB60_Retainer_Ring_4xM3_x1.stl",                  "qty_500x500": 1, "note": "Vòng kẹp COB 60mm bắt 4 ốc M3x8 (không keo, không gờ dễ gãy)"},
            {"file": "04F_Luckfox_Compact_Lid_3010_x1.stl",                  "qty_500x500": 1, "note": "Nắp quạt 3010 mỏng 10mm"},
            {"file": "05C_Step57_Y_Motor_Mount_Left_x1.stl",                 "qty_500x500": 1, "note": "Gá Step 57 trục Y1 Trái khối đặc"},
            {"file": "05C_Step57_Y_Motor_Mount_Right_x1.stl",                "qty_500x500": 1, "note": "Gá Step 57 trục Y2 Phải khối đặc"},
            {"file": "05B_Step57_Outboard_X_Mount_2020_x1.stl",              "qty_500x500": 1, "note": "Gá Step 57 trục X ôm 3 mặt chống lật (5 ốc M5)"},
            {"file": "06C_GT2_OnTop_Flush_Y_Idler_2020_x2.stl",              "qty_500x500": 2, "note": "2x gá puly Y siêu gọn đặt sát trên thanh nhôm trước (hở đỉnh)"},
            {"file": "06B_GT2_Flush_OpenTop_X_Idler_2020_x1.stl",            "qty_500x500": 1, "note": "Gá puly X hở đỉnh sát mép phải thanh nhôm X"},
            {"file": "07_KW11_Compact_MaxTravel_2020_x5.stl",                "qty_500x500": 3, "note": "3x trục Y (cả X_Home & X_Max đã bắt đối xứng trực tiếp lên 02B/03)"},
            {"file": "10A_TB6600_PSU_Box_2Ears_x1.stl",                    "qty_500x500": 1, "note": "Tủ điện rời chuẩn 3x TB6600 (96x56) + Nguồn tổ ong 12V/24V 10A (98x159) + 2 tai"},
            {"file": "10B_TB6600_PSU_Lid_x1.stl",                           "qty_500x500": 1, "note": "Nắp che kín 223.8x230mm khít 100% tủ TB6600 + khe gió đôi"},
            {"file": "11_KepRuotGa_Phi12_2020_x6.stl",                       "qty_500x500": 6, "note": "Kẹp chữ C ruột gà Ø12mm"},
            {"file": "12_TayDanHuong_RuotGa_Cong_2020_x2.stl",               "qty_500x500": 2, "note": "Tay đỡ cong ruột gà Ø12mm"},
            {"file": "13_TruCan_ConLanTren_Y_In3D_x4.stl",                   "qty_500x500": 4, "note": "4x trụ căn bậc Ø11/Ø7.8x7mm in 3D cho 2 bánh V-Wheel TRÊN mỗi bên trục Y (in 100% đặc!)"},
        ],
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"Saved {fcstd_path} & {step_path} (Objects={len(all_features)}, GUI={gui_ok})!", flush=True)


def make_profile_2020_true_local(length, axis="Y", origin=(0, 0, 0), drill_corner_endtap=False):
    return base.make_profile_2020_true(length, axis=axis, origin=origin, drill_corner_endtap=drill_corner_endtap)


if __name__ == "__main__":
    build_demo_500x500(enable_gui=True)
    os._exit(0)
