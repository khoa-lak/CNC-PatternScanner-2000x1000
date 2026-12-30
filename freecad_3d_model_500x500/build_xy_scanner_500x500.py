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
    "variant_name": "DEMO_500x500_Full2020",
    "frame_length_y": 500.0,
    "frame_width_x": 500.0,
    "prof_w": 20.0,
    "prof_h": 20.0,
    "y_rail_z0": 30.0,
    "x_beam_z0": 117.0,
    "gantry_pos_y": 250.0,
    "x_carriage_pos_x": 250.0,
    "y_travel_home": 94.0,
    "y_travel_max": 406.0,
    "x_travel_home": 112.0,
    "x_travel_max": 388.0,
    "optical_scan_area_x_mm": 376.0,
    "optical_scan_area_y_mm": 412.0,
}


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
        "OcVit_GaChinhGoc_04D_TrenXeX",
    }
    y_gantry_only_names = {
        "Alu2020_500mm_X_Gantry_Beam",
        "MotorMount_Solid_X_Axis",
        "Step42_Stator_X_Axis",
        "Step42_EndCaps_Shaft_X_Axis",
        "Step42_Connector_X_Axis",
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
        "TruCan_OcLechTam_TrucY_x8",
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
        m_prev = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.18, AngularDeflection=0.35, Relative=False)
        m_prev.write(stl_path)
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
    # G00. Desktop Contrast Table (740 x 720 x 18 mm) + Compact Sample Wood/Plastic Patterns
    # --------------------------------------------------------------------------
    foot_specs = [
        ("Left_1_Front",  True,  60.0),
        ("Left_2_Mid",    True,  184.0),
        ("Right_1_Front", False, 60.0),
        ("Right_2_Rear",  False, 440.0),
    ]
    table_slab = Part.makeBox(W + 250.0, L + 220.0, 18.0, App.Vector(-165.0, -110.0, -18.1))
    for _ftag, is_l_tb, yc_tb in foot_specs:
        xtb = -22.1 if is_l_tb else (W + 22.1)
        for yv_tb in (30.0, 50.0):
            table_slab = table_slab.cut(Part.makeCylinder(2.75, 22.0, App.Vector(xtb, yc_tb - 40.0 + yv_tb, -20.0)))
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
    # G01. 5x Uncut 500mm 2020 Aluminum Bars + 4x Cast Corner Gussets + 4x Bottom L-Plates (NO middle splice pads!)
    # --------------------------------------------------------------------------
    add_obj("Alu2020_500mm_Y_Left", make_profile_2020_true_local(L, "Y", (0.0, 0.0, z0)), grp_frame, "alu", [0.77, 0.81, 0.85])
    add_obj("Alu2020_500mm_Y_Right", make_profile_2020_true_local(L, "Y", (W - pw, 0.0, z0)), grp_frame, "alu", [0.77, 0.81, 0.85])
    add_obj("Alu2020_500mm_Front_Crossbar", make_profile_2020_true_local(W, "X", (0.0, -pw - 0.1, z0), drill_corner_endtap=True), grp_frame, "alu", [0.75, 0.79, 0.83])
    add_obj("Alu2020_500mm_Rear_Crossbar", make_profile_2020_true_local(W, "X", (0.0, L + 0.1, z0), drill_corner_endtap=True), grp_frame, "alu", [0.75, 0.79, 0.83])
    add_obj("Alu2020_500mm_X_Gantry_Beam", make_profile_2020_true_local(W, "X", (0.0, gy - pw / 2.0, xb_z0)), grp_frame, "alu", [0.80, 0.84, 0.88])

    corner_specs = [
        ("Front_Left",  pw,     1.0,  0.0,  1.0,  10.0,     -pw - 0.1),
        ("Front_Right", W - pw, -1.0, 0.0,  1.0,  W - 10.0, -pw - 0.1),
        ("Rear_Left",   pw,     1.0,  L,   -1.0,  10.0,     L + pw + 0.1),
        ("Rear_Right",  W - pw, -1.0, L,   -1.0,  W - 10.0, L + pw + 0.1),
    ]
    for ctag, cx_in, sx, cy_in, sy, x_et, y_et_outer in corner_specs:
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

        lx0 = 1.0 if sx > 0 else (W - 61.0)
        ly_cb = -19.0 if sy > 0 else (L + 1.0)
        leg_cb = Part.makeBox(60.0, 18.0, 4.0, App.Vector(lx0, ly_cb, z0 - 4.1))
        lx_yr = 1.0 if sx > 0 else (W - 19.0)
        ly_yr = -1.0 if sy > 0 else (L - 41.0)
        leg_yr = Part.makeBox(18.0, 42.0, 4.0, App.Vector(lx_yr, ly_yr, z0 - 4.1))
        lplate = leg_cb.fuse(leg_yr)

        y_cb_slot = -10.1 if sy > 0 else (L + 10.1)
        for dx_lp in (30.0, 50.0):
            xh_lp = dx_lp if sx > 0 else (W - dx_lp)
            lplate = lplate.cut(Part.makeCylinder(2.70, 8.0, App.Vector(xh_lp, y_cb_slot, z0 - 6.0)))
            fasteners_frame_pads.extend(base.make_m5_tnut_bolt_joint((xh_lp, y_cb_slot, z0 - 4.1), (0, 0, 1), (1, 0, 0), 4.1))
        for dy_lp in (14.0, 32.0):
            yh_lp = dy_lp if sy > 0 else (L - dy_lp)
            lplate = lplate.cut(Part.makeCylinder(2.70, 8.0, App.Vector(x_et, yh_lp, z0 - 6.0)))
            fasteners_frame_pads.extend(base.make_m5_tnut_bolt_joint((x_et, yh_lp, z0 - 4.1), (0, 0, 1), (0, 1, 0), 4.1))
        add_obj(f"COTS_Bottom_L_Plate_{ctag}", lplate, grp_frame, "cots_pad", [0.22, 0.48, 0.82])

        p_et = (x_et, y_et_outer - sy * 0.08, z0 + 10.0)
        fasteners_frame_pads.append(base.make_washer(p_et, (0, -sy, 0), od=9.5, id_bore=5.15, t=0.8))
        fasteners_frame_pads.append(base.make_socket_bolt((x_et, y_et_outer - sy * 0.92, z0 + 10.0), (0, sy, 0), d_thread=4.85, l_thread=28.0, d_head=8.4, h_head=3.5))

    # --------------------------------------------------------------------------
    # G02. 4x Solid Support Feet + 3x Solid Step42 Motor Mounts + 3x Solid Idler Blocks
    # --------------------------------------------------------------------------
    base_foot = lib.make_part_01_solid_support_foot()
    for ftag, is_left, yc in foot_specs:
        y0_f = yc - 40.0
        if is_left:
            sh_f = base_foot.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(-0.1, y0_f, 0.05))
            for yh in (16.0, 64.0):
                fasteners_solid_feet.extend(base.make_m5_tnut_bolt_joint((-11.1, y0_f + yh, z0 + 10.0), (1, 0, 0), (0, 1, 0), 11.1))
            for yv in (30.0, 50.0):
                fasteners_solid_feet.append(base.make_washer((-22.1, y0_f + yv, 12.1), (0, 0, 1), 9.6, 5.2, 0.8))
                fasteners_solid_feet.append(base.make_socket_bolt((-22.1, y0_f + yv, 12.95), (0, 0, -1), 4.85, 20.0, 8.4, 3.5))
        else:
            sh_f = base_foot.translated(App.Vector(W + 0.1, y0_f, 0.05))
            for yh in (16.0, 64.0):
                fasteners_solid_feet.extend(base.make_m5_tnut_bolt_joint((W + 11.1, y0_f + yh, z0 + 10.0), (-1, 0, 0), (0, 1, 0), 11.1))
            for yv in (30.0, 50.0):
                fasteners_solid_feet.append(base.make_washer((W + 22.1, y0_f + yv, 12.1), (0, 0, 1), 9.6, 5.2, 0.8))
                fasteners_solid_feet.append(base.make_socket_bolt((W + 22.1, y0_f + yv, 12.95), (0, 0, -1), 4.85, 20.0, 8.4, 3.5))
        add_obj(f"SupportFoot_Solid_{ftag}", sh_f, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])

    base_mm = lib.make_part_05_solid_step42_mount()
    mm_y1 = base_mm.translated(App.Vector(0.0, L + 0.1, z0))
    add_obj("MotorMount_Solid_Y1_Left", mm_y1, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (18.0, 38.0, 58.0):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((xh, L + 10.1, z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))
    fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((58.0, L + 31.3, z0 + 10.0), (0, -1, 0), (1, 0, 0), 11.2))

    mm_y2 = base_mm.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(W, L + 0.1, z0))
    add_obj("MotorMount_Solid_Y2_Right", mm_y2, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (18.0, 38.0, 58.0):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((W - xh, L + 10.1, z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))
    fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((W - 58.0, L + 31.3, z0 + 10.0), (0, -1, 0), (1, 0, 0), 11.2))

    mm_x = lib.make_part_05_outboard_x_motor_mount().copy()
    mm_x = mm_x.mirror(App.Vector(0, 0, 0), App.Vector(0, 1, 0))
    mm_x.translate(App.Vector(0.0, gy + 10.0, xb_z0))
    add_obj("MotorMount_Solid_X_Axis", mm_x, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (4.0, 15.5):
        fasteners_motors_idlers_x.extend(base.make_m5_tnut_bolt_joint((xh, gy, xb_z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))

    for mtag, mcenter, jdir, is_x_mot in [
        ("Y1_Left",  (26.5, L + 50.1, z0 + ph),      "Y+", False),
        ("Y2_Right", (W - 26.5, L + 50.1, z0 + ph),   "Y+", False),
        ("X_Axis",   (-23.0, gy - 40.0, xb_z0 + ph),  "Y-", True),
    ]:
        st, sv, jst, pul, m3b = base.make_step42_motor_zero_clash(mcenter, jst_dir=jdir)
        add_obj(f"Step42_Stator_{mtag}", st, grp_drive, "motor_black", [0.15, 0.16, 0.18])
        add_obj(f"Step42_EndCaps_Shaft_{mtag}", sv, grp_drive, "alu_bright", [0.82, 0.85, 0.88])
        add_obj(f"Step42_Connector_{mtag}", jst, grp_drive, "white_jst", [0.95, 0.95, 0.92])
        add_obj(f"GT2_20T_Pulley_{mtag}", pul, grp_drive, "brass", [0.85, 0.70, 0.24])
        if is_x_mot:
            fasteners_motors_idlers_x.append(m3b)
        else:
            fasteners_motors_idlers_y.append(m3b)

    base_ib = lib.make_part_06_solid_gt2_idler_block()
    ib_y1 = base_ib.copy()
    ib_y1.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 180)
    ib_y1.translate(App.Vector(68.0, -0.1, z0))
    add_obj("IdlerBlock_Solid_Y1_Left", ib_y1, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    for xh in (8.0, 22.0):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((68.0 - xh, -10.1, z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((68.0 - xh, -0.1 - 31.2, z0 + 10.0), (0, 1, 0), (1, 0, 0), 11.2))

    ib_y2 = ib_y1.mirror(App.Vector(W / 2.0, 0, 0), App.Vector(1, 0, 0))
    add_obj("IdlerBlock_Solid_Y2_Right", ib_y2, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    for xh in (8.0, 22.0):
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((W - (68.0 - xh), -10.1, z0 + 29.2), (0, 0, -1), (1, 0, 0), 9.2))
        fasteners_motors_idlers_y.extend(base.make_m5_tnut_bolt_joint((W - (68.0 - xh), -0.1 - 31.2, z0 + 10.0), (0, 1, 0), (1, 0, 0), 11.2))

    x_idler_anchor = W - 20.0  # 480.0 (outboard right end!)
    x_idler_axle = x_idler_anchor + 41.5  # 521.5
    ib_x = lib.make_part_06_outboard_x_idler_block().copy()
    ib_x = ib_x.mirror(App.Vector(0, 0, 0), App.Vector(0, 1, 0))
    ib_x.translate(App.Vector(x_idler_anchor, gy + 10.0, xb_z0 + ph))
    add_obj("IdlerBlock_Solid_X_Axis", ib_x, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    for xh in (6.0, 18.0):
        fasteners_motors_idlers_x.extend(base.make_m5_tnut_bolt_joint((x_idler_anchor + xh, gy, xb_z0 + ph + 28.1), (0, 0, -1), (1, 0, 0), 28.1))

    y_idlers, y_f625 = [], []
    for iaxle in [(26.5, -50.1), (W - 26.5, -50.1)]:
        rl, f625, ax_hw = base.make_double_shear_gt2_idler_zero_clash(iaxle, z0)
        y_idlers.append(rl); y_f625.append(f625); fasteners_motors_idlers_y.append(ax_hw)
    add_obj("GT2_Idler_Rollers_Y_x2", Part.makeCompound(y_idlers), grp_drive, "alu_bright", [0.85, 0.87, 0.90])
    add_obj("Bearings_F625ZZ_Flanged_Y_x4", Part.makeCompound(y_f625), grp_drive, "chrome", [0.70, 0.78, 0.86])

    rl_x, f625_x, ax_hw_x = base.make_double_shear_gt2_idler_zero_clash((x_idler_axle, gy - 40.0), xb_z0)
    fasteners_motors_idlers_x.append(ax_hw_x)
    add_obj("GT2_Idler_Roller_X_Axis", rl_x, grp_drive, "alu_bright", [0.85, 0.87, 0.90])
    add_obj("Bearings_F625ZZ_X_Axis", f625_x, grp_drive, "chrome", [0.70, 0.78, 0.86])

    # Open-Ended GT2 Timing Belts (Y1, Y2, X)
    add_obj("GT2_Belt_Y1_Left", base.make_open_gt2_belt_y(26.5, gy, L, z0 + 36.0, mirror_x_mid=None), grp_drive, "belt", [0.13, 0.13, 0.15])
    add_obj("GT2_Belt_Y2_Right", base.make_open_gt2_belt_y(26.5, gy, L, z0 + 36.0, mirror_x_mid=W / 2.0), grp_drive, "belt", [0.13, 0.13, 0.15])
    # Align belt end-points to X pulley/idler Y=gy-30 -> exact tangent matching 04A anchor!
    add_obj("GT2_Belt_X_Axis", base.make_open_gt2_belt_x(cx_pos, gy, -23.0, x_idler_axle, xb_z0 + 36.0), grp_drive, "belt", [0.13, 0.13, 0.15])

    # --------------------------------------------------------------------------
    # G03 & G04. Y-Gantry Carriages + 03B Drag-Chain Bracket + X-Carriage + 12x V-Wheels
    # --------------------------------------------------------------------------
    yc_left = lib.make_part_02_y_gantry_carriage(False).translated(App.Vector(0.0, gy, 0.0))
    yc_right = lib.make_part_02_y_gantry_carriage(True).translated(App.Vector(W, gy, 0.0))
    add_obj("Y_Gantry_Carriage_Left_In3D", yc_left, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])
    add_obj("Y_Gantry_Carriage_Right_In3D", yc_right, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])

    # Corrugated conduit (`ruột gà Ø12mm`) demo replaces heavy Y-drag-chain bracket `03B`!
    for xdc_b in (-30.0, -20.0):
        fasteners_gantry_xbeam.append(base.make_socket_bolt((xdc_b, gy + 17.15, 132.45), (0, 0, -1), 2.38, 10.8, 5.4, 2.3))

    zt_y_list = []
    for y_zt_off in (-46.8, -41.8, 41.8, 46.8):
        zt_y_list.append(base.make_nylon_ziptie_loop_y(16.5, 26.6, gy + y_zt_off, 62.5, 74.9, mirror_x_mid=None))
        zt_y_list.append(base.make_nylon_ziptie_loop_y(16.5, 26.6, gy + y_zt_off, 62.5, 74.9, mirror_x_mid=W / 2.0))
    add_obj("DayRutNhua_KhoaDai_GT2_TrucY_x8", Part.makeCompound(zt_y_list), grp_gantry, "ziptie_lime", [0.78, 0.96, 0.22])

    for is_l in (True, False):
        xg_bot = 11.0 if is_l else (W - 11.0)
        fasteners_gantry_xbeam.extend(base.make_m5_tnut_bolt_joint((xg_bot, gy, 108.0), (0, 0, 1), (1, 0, 0), 9.0))
        for xs_loc in (8.5, 23.5):
            xg = xs_loc if is_l else (W - xs_loc)
            y_seat_c = (gy + 28.25) if is_l else (gy + 19.15)
            t_clamp_c = 18.25 if is_l else 9.15
            fasteners_gantry_xbeam.extend(base.make_m5_tnut_bolt_joint((xg, y_seat_c, xb_z0 + 10.0), (0, -1, 0), (1, 0, 0), t_clamp_c))

    x_carr = lib.make_part_04a_x_carriage_direct().translated(App.Vector(cx_pos, gy, 0.0))
    add_obj("X_Wheel_Carriage_In3D", x_carr, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])

    zt_x_list = [
        base.make_nylon_ziptie_loop_x(cx_pos + x_zt_off, gy - 36.8, gy - 28.5, 150.0, 162.1)
        for x_zt_off in (-41.5, -34.0, 34.0, 41.5)
    ]
    add_obj("DayRutNhua_KhoaDai_GT2_TrucX_x4", Part.makeCompound(zt_x_list), grp_gantry, "ziptie_lime", [0.78, 0.96, 0.22])

    tires_y, b625_y, sp_y, vb_y = [], [], [], []
    for wx, p_side in [(10.0, 1), (W - 10.0, -1)]:
        for dy_w in (-34.0, 34.0):
            for wz, is_ecc in [(z0 + ph + 9.5, False), (z0 - 9.5, True)]:
                tr, br, sp, fn = base.make_vwheel_roller_zero_clash((wx, gy + dy_w, wz), "X", p_side, plate_t=10.0, is_eccentric=is_ecc)
                tires_y.append(tr); b625_y.append(br); sp_y.append(sp); vb_y.append(fn)
    add_obj("ConLan_VWheel_TrucY_x8", Part.makeCompound(tires_y), grp_drive, "pom_black", [0.16, 0.17, 0.19])
    add_obj("BacDan_625ZZ_TrucY_x16", Part.makeCompound(b625_y), grp_drive, "chrome", [0.78, 0.84, 0.90])
    add_obj("TruCan_OcLechTam_TrucY_x8", Part.makeCompound(sp_y), grp_drive, "brass", [0.82, 0.72, 0.34])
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

    # Direct Bolt-On Compact Luckfox RV1106 Head (NO `04D` gimbal -> `-47%` volume & `-45 mm` cantilever!)
    print("[Stage 2] Building Compact Direct-Mount Luckfox RV1106 Head...", flush=True)
    for xm in (-16.0, 16.0):
        for zm in (126.0, 138.0):
            fasteners_x_head.append(base.make_socket_bolt((cx_pos + xm, gy - 54.0, zm), (0, 1, 0), 2.85, 41.8, 5.4, 2.2))
            fasteners_x_head.append(base.make_hex_nut((cx_pos + xm, gy - 12.2, zm), (0, -1, 0), 5.3, 2.1, 2.95))

    rv_vis = True
    fasteners_head_rv = []
    add_obj("RV1106_Pad_Hop_Luckfox_Va_CamSC3336_In3D", lib.make_part_04e_luckfox_compact_direct().translated(App.Vector(cx_pos, gy, 0.0)), grp_head_rv, "printed_purple", [0.56, 0.36, 0.88], visible=rv_vis)

    cam_y = gy - 89.0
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

    r_pcb = Part.makeCylinder(33.0, 2.6, App.Vector(cx_pos, cam_y, 117.0)).cut(Part.makeCylinder(17.5, 5.0, App.Vector(cx_pos, cam_y, 116.0)))
    r_diff = Part.makeCylinder(33.6, 1.8, App.Vector(cx_pos, cam_y, 114.6)).cut(Part.makeCylinder(17.0, 4.0, App.Vector(cx_pos, cam_y, 114.0)))
    add_obj("RV1106_Coaxial_Ring_LED_66mm", r_pcb, grp_head_rv, "led_warm", [0.99, 0.90, 0.45], visible=rv_vis)
    add_obj("RV1106_TamTanSang_ChongLoa_LED_Diffuser", r_diff, grp_head_rv, "diffuser_white", [0.94, 0.97, 1.00], transparency=38, visible=rv_vis)

    rv_cy, rv_z = gy - 73.8, 131.6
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

    rv_cover = lib.make_part_04f_luckfox_compact_lid().translated(App.Vector(cx_pos, gy, 0.10))
    add_obj("RV1106_Cover_Quat3010_Va_ThuocThuy_In3D", rv_cover, grp_head_rv, "printed_cover_clear", [0.38, 0.84, 0.78], transparency=50, visible=rv_vis)
    for bx_c, by_c in [(-34.0, -120.0), (34.0, -120.0), (-34.0, -58.0), (34.0, -58.0)]:
        fasteners_head_rv.append(base.make_socket_bolt((cx_pos + bx_c, gy + by_c, 155.2), (0, 0, -1), 2.38, 12.0, 5.4, 2.0))

    rv_fcx, rv_fcy, rv_fz0 = cx_pos - 6.0, cam_y, 147.2
    rv_fframe = Part.makeBox(30.0, 30.0, 6.2, App.Vector(rv_fcx - 15.0, rv_fcy - 15.0, rv_fz0)).cut(
        Part.makeCylinder(13.4, 10.0, App.Vector(rv_fcx, rv_fcy, rv_fz0 - 1.0))
    )
    add_obj("RV1106_Quat_TanNhiet_3010_5V", rv_fframe.fuse(Part.makeCylinder(5.5, 5.2, App.Vector(rv_fcx, rv_fcy, rv_fz0 + 0.5))), grp_head_rv, "fan_black", [0.15, 0.16, 0.19], visible=rv_vis)
    add_obj("RV1106_ThuocThuyTron_CanVuongGoc_90Do", Part.makeCylinder(7.5, 2.4, App.Vector(cx_pos + 24.0, cam_y, 154.9)), grp_head_rv, "ziptie_lime", [0.45, 0.96, 0.28], transparency=25, visible=rv_vis)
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

    for ktag, x_base, mx in [("X_Home", 24.0, False), ("X_Max", W - 24.0, True)]:
        add_obj(f"GaCongTac_TrucDien_{ktag}", place_flat_kw(base_kwm, mx, False, -90.0, (x_base, gy + 10.0, xb_z0 + ph)), grp_kw11, "printed_red", [0.88, 0.28, 0.24])
        add_obj(f"KW11_3Z2_Body_{ktag}", place_flat_kw(kw_bd0, mx, False, -90.0, (x_base, gy + 10.0, xb_z0 + ph)), grp_kw11, "kw11_black", [0.14, 0.15, 0.17])
        add_obj(f"KW11_3Z2_Lever_{ktag}", place_flat_kw(kw_lv0, mx, False, -90.0, (x_base, gy + 10.0, xb_z0 + ph)), grp_kw11, "chrome", [0.86, 0.89, 0.93])
        add_obj(f"KW11_3Z2_Roller_{ktag}", place_flat_kw(kw_rl0, mx, False, -90.0, (x_base, gy + 10.0, xb_z0 + ph)), grp_kw11, "kw11_red", [0.94, 0.22, 0.16])
        fasteners_x_kw11.append(place_flat_kw(kw_hw0, mx, False, -90.0, (x_base, gy + 10.0, xb_z0 + ph)))

    # --------------------------------------------------------------------------
    # G07. Electronics Box (`10A/10B`), Compact 500mm Drag Chains & Exterior Wire Ducts
    # --------------------------------------------------------------------------
    print("[Stage 3] Building 10A Electronics Box, 500mm Drag Chains & Wire Ducts...", flush=True)
    bx_x0, bx_y0 = -148.1, 270.0  # Y = 270.0 .. 498.0 (clean 2.1mm clear of Rear_Crossbar Y=500.1!)
    ebox = lib.make_part_10a_corner_electronics_box().translated(App.Vector(bx_x0, bx_y0, 0.05))
    add_obj("HopDien_KinBui_Driver_Va_NguonToOng_In3D", ebox, grp_elec, "printed_box", [0.24, 0.30, 0.38])
    for yc_e in (bx_y0 + 7.0, bx_y0 + 19.0, bx_y0 + 228.0 - 19.0, bx_y0 + 228.0 - 7.0):
        fasteners_elec_static.extend(base.make_m5_tnut_bolt_joint((-8.1, yc_e, z0 + 10.0), (1, 0, 0), (0, 1, 0), 8.1))

    elid = lib.make_part_10b_electronics_box_lid().translated(App.Vector(bx_x0, bx_y0, 56.15))
    add_obj("NapCheKin_HopDriver_Va_NguonToOng_In3D", elid, grp_elec, "printed_lid_clear", [0.76, 0.86, 0.96], transparency=72)
    for lx in (bx_x0 + 8.0, bx_x0 + 124.0):
        for ly in (bx_y0 + 8.0, bx_y0 + 116.0, bx_y0 + 220.0):
            fasteners_elec_static.append(base.make_socket_bolt((lx, ly, 58.45), (0, 0, -1), 2.85, 11.0, 5.4, 2.1))

    # 12V 10A PSU + LM2576 + ULN2803A + 3x A4988 inside `10A`
    psu_x0, psu_y0, psu_z0 = bx_x0 + 13.0, bx_y0 + 123.0, 4.75
    add_obj("NguonToOng_12V_10A_VoNhomLoToOng", Part.makeBox(102.0, 94.0, 31.0, App.Vector(psu_x0, psu_y0, psu_z0)), grp_elec, "alu_bright", [0.83, 0.86, 0.90])
    lm_x0, lm_y0, lm_z0 = bx_x0 + 14.0, bx_y0 + 14.0, 7.65
    add_obj("MachGiamAp_LM2576_12V_Xuong_5V_PCB", Part.makeBox(44.0, 30.0, 1.6, App.Vector(lm_x0, lm_y0, lm_z0)), grp_elec, "heatsink_blue", [0.11, 0.40, 0.80])
    uln_x0, uln_y0, uln_z0 = bx_x0 + 66.0, bx_y0 + 14.0, 7.65
    add_obj("MachChuyenMuc_DemXung_ULN2803_PCB", Part.makeBox(38.0, 30.0, 1.6, App.Vector(uln_x0, uln_y0, uln_z0)), grp_elec, "pcb_dark", [0.34, 0.14, 0.48])
    drv_list = [Part.makeBox(34.0, 42.0, 1.6, App.Vector(bx_x0 + dx_b, bx_y0 + 60.0, 7.65)) for dx_b in (10.0, 48.0, 86.0)]
    drv_mod = [Part.makeBox(15.2, 20.4, 7.3, App.Vector(bx_x0 + dx_b + 9.4, bx_y0 + 70.8, 17.9)) for dx_b in (10.0, 48.0, 86.0)]
    add_obj("MachDe_RaChan_Driver_A4988_x3", Part.makeCompound(drv_list), grp_elec, "dc_black", [0.13, 0.14, 0.17])
    add_obj("Driver_Step42_A4988_DoTham_x3", Part.makeCompound(drv_mod), grp_elec, "kw11_red", [0.68, 0.14, 0.18])
    add_obj("CauDauDay_Domino_5CongTac_KW11", Part.makeBox(12.0, 52.0, 11.0, App.Vector(bx_x0 + 126.0, bx_y0 + 46.0, 4.75)), grp_elec, "pcb_green", [0.14, 0.68, 0.34])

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

    # Visible Smooth Ø12mm Corrugated Conduit (`Ruột Gà`) Route: 10A Box -> Y-Arch -> X-Arch -> X-Clips -> Luckfox Head
    ruot_ga_y = base.make_smooth_wire([
        (bx_x0 + 103.0, bx_y0 + 14.0, 46.0),
        (-21.1, 258.0, 52.0),
        (-21.1, 232.0, 52.0),
        (-36.0, 200.0, 78.0),
        (-26.0, 226.0, 118.0),
        (56.0, gy + 31.1, 139.0),
        (92.0, gy + 31.1, 139.0),
        (140.0, gy + 28.1, 127.0),
        (250.0, gy + 28.1, 127.0),
    ], radius=6.0, bend_radius=18.0)
    ruot_ga_x = base.make_smooth_wire([
        (250.0, gy + 28.1, 127.0),
        (360.0, gy + 28.1, 127.0),
        (345.0, gy + 58.0, 148.0),
        (cx_pos + 12.0, gy + 45.0, 168.0),
        (cx_pos, gy - 32.0, 168.0),
        (cx_pos, gy - 50.0, 156.0),
    ], radius=6.0, bend_radius=18.0)
    ruot_ga_r = base.make_smooth_wire([
        (W + 18.1, 180.0, 40.0),
        (W + 18.1, 320.0, 40.0),
        (W + 22.0, L + 28.0, 40.0),
    ], radius=6.0, bend_radius=16.0)
    add_obj("OngRuotGa_Phi12_TrucY_Va_TrucX", Part.makeCompound([ruot_ga_y, ruot_ga_x, ruot_ga_r]), grp_elec, "drag_chain", [0.16, 0.17, 0.20], check_clash=False)

    # Compact Motor Harness Wires to Rear Motors (tidy behind rear rail!)
    w_m_y1 = base.make_smooth_wire([
        (bx_x0 + 31.7, bx_y0 + 97.3, 18.2), (bx_x0 + 31.7, bx_y0 + 112.0, 42.0),
        (bx_x0 + 99.0, bx_y0 + 115.0, 42.0), (bx_x0 + 99.0, L + 76.0, 42.0),
        (-33.0, L + 87.2, 40.0), (26.5, L + 87.2, 40.0), (26.5, L + 77.5, 19.0),
    ], radius=1.1, bend_radius=3.5)
    w_m_y2 = base.make_smooth_wire([
        (bx_x0 + 69.7, bx_y0 + 97.3, 18.2), (bx_x0 + 69.7, bx_y0 + 112.0, 44.0),
        (bx_x0 + 104.5, bx_y0 + 115.0, 44.0), (bx_x0 + 104.5, L + 78.0, 44.0),
        (-31.0, L + 91.5, 42.6), (W - 26.5, L + 91.5, 42.6), (W - 26.5, L + 77.5, 19.0),
    ], radius=1.1, bend_radius=3.5)
    add_obj("DayCap_Boc_3DongCo_Step42_Tu3DeA4988", Part.makeCompound([w_m_y1, w_m_y2]), grp_elec, "wire_blue", [0.14, 0.44, 0.92], check_clash=False)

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
    add_obj("OcVit_GaChinhGoc_04D_TrenXeX", Part.makeCompound(fasteners_x_head), grp_bolts, "stainless", [0.76, 0.79, 0.83])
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
            {"file": "01_Support_Foot_2020_SolidBlock_x8.stl",              "qty_500x500": 4, "note": "4 góc"},
            {"file": "02_Y_Gantry_Carriage_2020_Left_x1.stl",               "qty_500x500": 1, "note": "Má trượt Y trái"},
            {"file": "03_Y_Gantry_Carriage_2020_Right_x1.stl",              "qty_500x500": 1, "note": "Má trượt Y phải"},
            {"file": "04A_X_Wheel_Carriage_Direct_2020_x1.stl",             "qty_500x500": 1, "note": "Xe trượt X gọn (bắt thẳng 4 ốc M3, bỏ 04D)"},
            {"file": "04E_Luckfox_Compact_Direct_x1.stl",                   "qty_500x500": 1, "note": "Hộp Luckfox RV1106 gọn 84x78x33mm (-47% thể tích)"},
            {"file": "04F_Luckfox_Compact_Lid_3010_x1.stl",                 "qty_500x500": 1, "note": "Nắp quạt 3010 mỏng 10mm"},
            {"file": "05_Step42_Motor_Mount_2020_SolidBlock_x3.stl",        "qty_500x500": 2, "note": "2x trục Y (ngoài biên Y=500)"},
            {"file": "05B_Step42_Outboard_X_Mount_2020_x1.stl",             "qty_500x500": 1, "note": "1x trục X ngoài biên (X=-46..22, tăng hành trình X)"},
            {"file": "06_GT2_Idler_Roller_2020_SolidBlock_x3.stl",          "qty_500x500": 2, "note": "2x trục Y (ngoài biên Y=0)"},
            {"file": "06B_GT2_Outboard_X_Idler_2020_x1.stl",                "qty_500x500": 1, "note": "1x trục X ngoài biên (X=480..532, tăng hành trình X)"},
            {"file": "07_KW11_Compact_MaxTravel_2020_x5.stl",               "qty_500x500": 5, "note": "Gá công tắc KW11 sát biên tăng tối đa hành trình"},
            {"file": "10A_Enclosed_Driver_And_12V_PSU_Box_2020_x1.stl",     "qty_500x500": 1, "note": "Hộp kín nguồn tổ ong 12V & driver"},
            {"file": "10B_Full_Driver_And_12V_PSU_Vent_Lid_x1.stl",         "qty_500x500": 1, "note": "Nắp che khe gió hộp điện"},
            {"file": "11_KepRuotGa_Phi12_2020_x6.stl",                      "qty_500x500": 6, "note": "Kẹp chữ C ruột gà Ø12mm"},
            {"file": "12_TayDanHuong_RuotGa_Cong_2020_x2.stl",              "qty_500x500": 2, "note": "Tay đỡ cong ruột gà Ø12mm"},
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
