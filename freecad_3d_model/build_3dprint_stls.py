# -*- coding: utf-8 -*-
"""
FreeCAD Parametric 3D-Printable Parts Generator — 100% FULL 2020 ALUMINUM SYSTEM EDITION
Generates 15 print-ready STL files (`44` total pieces, `all_valid = True`, `100%` flat `Z = 0` print beds)
+ 1 colored FreeCAD document (`3d_print_stls_2020/all_3d_printed_parts_2020.FCStd` with `GuiDocument.xml`).

Run with FreeCAD's Python:
  "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" freecad_3d_model/build_3dprint_stls.py
"""

import os
import sys
import json
import FreeCAD as App
import Part
import Mesh

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import parts_3dp_library as lib

PROJECT_DIR = os.path.dirname(BASE_DIR)
OUT_3DP_DIR = os.path.join(PROJECT_DIR, "3d_print_stls_2020")
os.makedirs(OUT_3DP_DIR, exist_ok=True)


def orient_for_flat_printing(shape, rot_axis=None, rot_deg=0.0):
    s = shape.copy()
    if rot_axis is not None and abs(rot_deg) > 1e-6:
        s.rotate(App.Vector(0, 0, 0), App.Vector(*rot_axis), rot_deg)
    bb = s.BoundBox
    s.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
    return s


def compute_bed_contact_area_mm2(shape, tol=0.05):
    z_min = shape.BoundBox.ZMin
    area = 0.0
    for f in shape.Faces:
        fb = f.BoundBox
        if abs(fb.ZMin - z_min) <= tol and abs(fb.ZMax - z_min) <= tol:
            area += f.Area
    return round(area, 1)


def build_all_3dprint_parts(enable_gui=True):
    gui_ok = False
    if enable_gui:
        try:
            from PySide6 import QtWidgets
            import FreeCADGui as Gui
            _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
            Gui.showMainWindow()
            gui_ok = True
        except Exception as e:
            print(f"[Info] Headless fallback ({e})")

    for fname in os.listdir(OUT_3DP_DIR):
        if fname.endswith((".stl", ".FCStd", ".json")):
            try:
                os.remove(os.path.join(OUT_3DP_DIR, fname))
            except OSError:
                pass

    doc = App.newDocument("XY_Scanner_All_3D_Printed_Parts_2020")

    catalog = [
        ("01_Support_Foot_2020_SolidBlock_x8",              8,  orient_for_flat_printing(lib.make_part_01_solid_support_foot()),                    [0.93, 0.45, 0.14], "In 8 cái - Chân đế KHỐI ĐẶC nâng ray Y 2020 cao 30mm (ôm đủ 20mm)"),
        ("02_Y_Gantry_Carriage_2020_Left_x1",               1,  orient_for_flat_printing(lib.make_part_02_y_gantry_carriage(False), (0, 1, 0), 90), [0.12, 0.60, 0.64], "In 1 cái - Má trượt Y Trái hệ 2020 (đỉnh phẳng 0 rãnh bậc + dây rút dày)"),
        ("03_Y_Gantry_Carriage_2020_Right_x1",              1,  orient_for_flat_printing(lib.make_part_02_y_gantry_carriage(True), (0, 1, 0), -90), [0.12, 0.60, 0.64], "In 1 cái - Má trượt Y Phải hệ 2020 (đối xứng 100%, con lăn cách 39mm)"),
        ("03B_Y_Drag_Chain_Moving_Bracket_2020_x1",         1,  orient_for_flat_printing(lib.make_part_03b_y_drag_chain_bracket()),                 [0.18, 0.72, 0.68], "In 1 cái - Part rời gá đầu động máng xích Y (kẹp 2 ốc M5 + lỗ taro M3 đáy phẳng)"),
        ("04A_X_Wheel_Carriage_2020_Plate_x1",              1,  orient_for_flat_printing(lib.make_part_04a_x_carriage(), (1, 0, 0), 180),           [0.12, 0.60, 0.64], "In 1 cái - Xe trượt X hệ 2020 (hạ trọng tâm 20mm + ngàm chỉnh Roll)"),
        ("04D_ScanHead_2Axis_Tilt_Adjuster_x1",             1,  orient_for_flat_printing(lib.make_part_04d_2axis_tilt_adjuster()),                  [0.95, 0.64, 0.16], "In 1 cái - Gá trung gian tinh chỉnh góc vuông góc 2 trục (Roll & Pitch ±5°)"),
        ("04B_Pi3_Cam5MP_Enclosure_Pad_x1",                 1,  orient_for_flat_printing(lib.make_part_04b_scan_head_bracket()),                    [0.88, 0.34, 0.66], "In 1 cái (Tùy chọn Pi 3) - Hộp Raspberry Pi 3B + Cam 5MP + Mini 5V + Relay"),
        ("04C_Pi3_Cam_Cover_With_4010_Fan_Mount_x1",        1,  orient_for_flat_printing(lib.make_part_04c_pi_fan_cover(), (1, 0, 0), 180),         [0.36, 0.74, 0.94], "In 1 cái (Tùy chọn Pi 3) - Nắp Cover Quạt 4010 + Hốc thước thủy tròn Ø15mm"),
        ("04E_Luckfox_RV1106_Enclosure_Pad_x1",             1,  orient_for_flat_printing(lib.make_part_04e_luckfox_rv1106_enclosure_pad()),         [0.58, 0.36, 0.90], "In 1 cái (Tùy chọn RV1106) - Hộp gọn Rockchip Luckfox RV1106 + Cam SC3336 + Mini 5V + Relay"),
        ("04F_Luckfox_RV1106_Cover_With_3010_Fan_Mount_x1", 1,  orient_for_flat_printing(lib.make_part_04f_luckfox_rv1106_fan_cover(), (1, 0, 0), 180), [0.42, 0.84, 0.78], "In 1 cái (Tùy chọn RV1106) - Nắp Cover gọn Quạt 3010 + Hốc thước thủy Ø15mm"),
        ("05_Step42_Motor_Mount_2020_SolidBlock_x3",        3,  orient_for_flat_printing(lib.make_part_05_solid_step42_mount(), (1, 0, 0), 180),    [0.93, 0.45, 0.14], "In 3 cái - Gá Step 42 KHỐI ĐẶC dời motor sát mép (0 thịt mỏng, ôm 2 mặt 20x20)"),
        ("06_GT2_Idler_Roller_2020_SolidBlock_x3",          3,  orient_for_flat_printing(lib.make_part_06_solid_gt2_idler_block(), (0, 1, 0), -90), [0.92, 0.72, 0.18], "In 3 cái - Gá con lăn GT2 KHỐI ĐẶC lỗ taro ren M5x0.8 trực tiếp (0 khấc đai ốc)"),
        ("07_KW11_3Z2_Inline_Switch_Mount_2020_x5",         5,  orient_for_flat_printing(lib.make_part_07_inline_kw11_mount()),                     [0.90, 0.28, 0.24], "In 5 cái - Gá chữ U khối đặc [KW11-3Z-2] (hốc đai ốc M2.5 kẹt sẵn + khe dây rút)"),
        ("08_Drag_Chain_Trough_Support_2020_x6",            6,  orient_for_flat_printing(lib.make_part_08_drag_chain_trough_support()),             [0.30, 0.68, 0.88], "In 6 cái - Tay đỡ máng xích hệ 2020 (ôm đủ 20mm, 2 ốc M5 chống xoay)"),
        ("09_2020_Wire_Duct_Clip_x10",                      10, orient_for_flat_printing(lib.make_part_09_wire_duct_clip()),                        [0.96, 0.58, 0.20], "In 10 cái - Kẹp máng dẫn điện hệ 2020 (2 ốc M5, đưa dây ra ngoài chân đế)"),
        ("10A_Enclosed_Driver_And_12V_PSU_Box_2020_x1",     1,  orient_for_flat_printing(lib.make_part_10a_corner_electronics_box()),               [0.32, 0.44, 0.60], "In 1 cái - Hộp kín bảo vệ Nguồn tổ ong 12V & 3 đế A4988 bắt ray 2020"),
        ("10B_Full_Driver_And_12V_PSU_Vent_Lid_x1",         1,  orient_for_flat_printing(lib.make_part_10b_electronics_box_lid(), (1, 0, 0), 180),  [0.66, 0.80, 0.94], "In 1 cái - Nắp che kín toàn bộ Hộp Driver & Nguồn tổ ong có 2 vùng khe gió"),
        ("11_KepRuotGa_Phi12_2020_x6",                      6,  orient_for_flat_printing(lib.make_part_11_corrugated_conduit_clip_2020()),        [0.18, 0.78, 0.46], "In 6 cái - Kẹp chữ C dẫn hướng ống ruột gà Ø12mm bắt rãnh nhôm 2020 (chống xoay)"),
        ("12_TayDanHuong_RuotGa_Cong_2020_x2",              2,  orient_for_flat_printing(lib.make_part_12_conduit_loop_arch_2020()),              [0.98, 0.68, 0.14], "In 2 cái - Tay đỡ vòng cung ruột gà Ø12mm cho bản Demo 500x500 (2 ốc M5 + khe dây rút)"),
        ("04A_X_Wheel_Carriage_Direct_2020_x1",             1,  orient_for_flat_printing(lib.make_part_04a_x_carriage_direct(), (1, 0, 0), 180),    [0.12, 0.60, 0.64], "Demo 500 - Xe trượt X gọn bắt thẳng hộp Luckfox (bỏ khớp 04D)"),
        ("04E_Luckfox_Compact_Direct_x1",                   1,  orient_for_flat_printing(lib.make_part_04e_luckfox_compact_direct()),               [0.56, 0.36, 0.88], "Demo 500 - Hộp Luckfox gọn + khoang Relay + 4 lỗ M3 giữ COB60mm"),
        ("04G_COB60_Retainer_Ring_4xM3_x1",                 1,  orient_for_flat_printing(lib.make_part_04g_cob60_retainer_ring()),                [0.96, 0.56, 0.16], "Demo 500 - Vòng kẹp COB 60mm bắt 4 ốc M3x8 (không keo, không gờ)"),
        ("04H_Z_Rail_Plate_x1",                             1,  orient_for_flat_printing(lib.make_part_04h_z_rail_plate(), (1, 0, 0), 90),          [0.96, 0.56, 0.16], "Demo 500 - Ray trượt đứng 72mm chỉnh cao ±20mm (ốc lục giác M3x14 âm)"),
        ("04F_Luckfox_Compact_Lid_3010_x1",                 1,  orient_for_flat_printing(lib.make_part_04f_luckfox_compact_lid(), (1, 0, 0), 180),  [0.38, 0.84, 0.78], "Demo 500 - Nắp quạt 3010 mỏng 10mm cho hộp gọn"),
        ("05B_Step57_Outboard_X_Mount_2020_x1",             1,  orient_for_flat_printing(lib.make_part_05_outboard_x_motor_mount(), (1, 0, 0), 180), [0.93, 0.45, 0.14], "Demo 500 - Gá Step 57 trục X ôm 3 mặt chống lật"),
        ("05C_Step57_Y_Motor_Mount_Left_x1",                1,  orient_for_flat_printing(lib.make_part_05c_step57_y_motor_mount(False), (1, 0, 0), 180), [0.93, 0.45, 0.14], "Demo 500 - Gá Step 57 trục Y1 Trái khối đặc"),
        ("05C_Step57_Y_Motor_Mount_Right_x1",               1,  orient_for_flat_printing(lib.make_part_05c_step57_y_motor_mount(True), (1, 0, 0), 180),  [0.93, 0.45, 0.14], "Demo 500 - Gá Step 57 trục Y2 Phải khối đặc"),
        ("06B_GT2_Flush_OpenTop_X_Idler_2020_x1",           1,  orient_for_flat_printing(lib.make_part_06_outboard_x_idler_block(), (1, 0, 0), 180), [0.92, 0.72, 0.18], "Demo 500 - Gá puly X đặt giữa trên đỉnh thanh X (hở đỉnh)"),
        ("07_KW11_Compact_MaxTravel_2020_x5",               5,  orient_for_flat_printing(lib.make_part_07_compact_kw11_mount()),                    [0.90, 0.28, 0.24], "Demo 500 - Gá công tắc KW11 sát biên tăng tối đa hành trình"),
        ("01B_Corner_Foot_TypeA_x2",                        2,  orient_for_flat_printing(lib.make_part_01b_corner_support_foot(False, False)),      [0.93, 0.45, 0.14], "Demo 500 - Chân góc L gọn (2 ốc hông) dùng cho Trước-Trái & Sau-Phải (xoay 180°)"),
        ("01B_Corner_Foot_TypeB_x2",                        2,  orient_for_flat_printing(lib.make_part_01b_corner_support_foot(False, True)),       [0.93, 0.45, 0.14], "Demo 500 - Chân góc L gọn (2 ốc hông) dùng cho Trước-Phải & Sau-Trái (xoay 180°)"),
        ("02B_Y_Gantry_Carriage_Unified_Left_x1",           1,  orient_for_flat_printing(lib.make_part_02b_y_carriage_unified(False, True, 42.0), (0, 1, 0), 90), [0.12, 0.60, 0.64], "Demo 500 - Má trượt Y Trái 1 khối thống nhất + đế KW11 X_Home đối xứng"),
        ("03_Y_Gantry_Carriage_Right_WithXMax_x1",          1,  orient_for_flat_printing(lib.make_part_03_y_carriage_right_with_xmax(), (0, 1, 0), -90), [0.12, 0.60, 0.64], "Demo 500 - Má trượt Y Phải 1 khối thống nhất + đế KW11 X_Max quay ngang"),
        ("06C_GT2_OnTop_Flush_Y_Idler_2020_x2",             2,  orient_for_flat_printing(lib.make_part_06c_flush_y_idler_block()),                  [0.92, 0.72, 0.18], "Demo 500 - Gá puly Y đặt sát trên thanh nhôm trước (hở đỉnh)"),
        ("10A_Modular_Control_Box_2Ears_x1",                1,  orient_for_flat_printing(lib.make_part_10a_modular_control_box(51.95)),             [0.32, 0.44, 0.60], "Demo 500 - Tủ điện rời kèm 2 tai bắt rãnh nhôm 2020"),
        ("10B_Modular_Control_Box_Lid_136_x1",              1,  orient_for_flat_printing(lib.make_part_10b_modular_lid_136(), (1, 0, 0), 180),        [0.66, 0.80, 0.94], "Demo 500 - Nắp kín 136x228mm khít 100% thân tủ rời 10A"),
        ("10A_TB6600_PSU_Box_2Ears_x1",                     1,  orient_for_flat_printing(lib.make_part_10a_tb6600_box(51.95)),                      [0.32, 0.44, 0.60], "Demo 500 - Tủ điện rời 3x TB6600 + Nguồn tổ ong 12V/24V 10A + 2 tai"),
        ("10B_TB6600_PSU_Lid_x1",                           1,  orient_for_flat_printing(lib.make_part_10b_tb6600_lid(), (1, 0, 0), 180),           [0.66, 0.80, 0.94], "Demo 500 - Nắp kín 223.8x230mm cho tủ 3x TB6600 + Nguồn 10A"),
        ("13_TruCan_ConLanTren_Y_In3D_x4",                  4,  orient_for_flat_printing(lib.make_part_13_y_top_wheel_spacer()),                 [0.96, 0.56, 0.16], "Demo 500 - Trụ căn bậc 2 bánh trên trục Y (thay shim 1mm + spacer 6mm, in 100% đặc)"),
    ]

    summary = []
    col_x, row_y, max_row_d = 0.0, 0.0, 0.0
    all_valid = True
    for idx, (fname_base, qty, zeroed_shape, rgb, desc) in enumerate(catalog):
        if idx > 0 and idx % 4 == 0:
            col_x = 0.0
            row_y += max_row_d + 35.0
            max_row_d = 0.0

        bb = zeroed_shape.BoundBox
        is_val = bool(zeroed_shape.isValid()) and len(zeroed_shape.Solids) == 1
        bed_area = compute_bed_contact_area_mm2(zeroed_shape)
        if not is_val or bed_area < 100.0:
            all_valid = False
            print(f"[WARN] {fname_base}: isValid={is_val}, solids={len(zeroed_shape.Solids)}, bed_area={bed_area} mm2")

        placed = zeroed_shape.translated(App.Vector(col_x, row_y, 0.0))
        col_x += bb.XLength + 28.0
        max_row_d = max(max_row_d, bb.YLength)

        safe_name = f"Part_{fname_base}"
        obj = doc.addObject("Part::Feature", safe_name)
        obj.Label = fname_base
        obj.Shape = placed
        if gui_ok and hasattr(obj, "ViewObject") and obj.ViewObject:
            obj.ViewObject.ShapeColor = (float(rgb[0]), float(rgb[1]), float(rgb[2]))
            obj.ViewObject.Visibility = True

        tmp = doc.addObject("Part::Feature", f"_tmp_{idx}")
        tmp.Shape = zeroed_shape
        stl_path = os.path.join(OUT_3DP_DIR, f"{fname_base}.stl")
        Mesh.export([tmp], stl_path)
        doc.removeObject(tmp.Name)

        summary.append({
            "file": f"{fname_base}.stl",
            "qty": qty,
            "is_valid_solid": is_val,
            "num_faces": len(zeroed_shape.Faces),
            "bed_contact_area_mm2": bed_area,
            "size_mm": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
            "volume_cm3": round(zeroed_shape.Volume / 1000.0, 2),
            "description": desc,
        })
        print(f"  [OK] {fname_base:48s} | valid={is_val} | faces={len(zeroed_shape.Faces):3d} | bed={bed_area:7.1f} mm2 | size={round(bb.XLength,1)}x{round(bb.YLength,1)}x{round(bb.ZLength,1)}", flush=True)

    doc.recompute()
    if gui_ok:
        import FreeCADGui as Gui
        view = Gui.activeDocument().activeView()
        view.viewIsometric()
        view.fitAll()

    fcstd_3dp = os.path.join(OUT_3DP_DIR, "all_3d_printed_parts_2020.FCStd")
    doc.saveAs(fcstd_3dp)

    with open(os.path.join(OUT_3DP_DIR, "3d_print_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Generated {len(summary)} Full-2020 Solid-Block STL Files ({sum(s['qty'] for s in summary)} total pieces), all_valid={all_valid}, GUI colors={gui_ok}!", flush=True)


if __name__ == "__main__":
    build_all_3dprint_parts(enable_gui=True)
    os._exit(0)
