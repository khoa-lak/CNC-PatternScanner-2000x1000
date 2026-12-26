# -*- coding: utf-8 -*-
"""
FreeCAD Parametric 3D-Printable Parts Generator (Zip-Tie Belt Slot & Head-On KW11 Edition)
Generates 13 print-ready STL files (100% flat Z=0 bed orientation, valid B-Rep solids, zero separate belt/striker clamps)
+ 1 colored FreeCAD document (`all_3d_printed_parts_2040.FCStd` with `GuiDocument.xml`).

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
OUT_3DP_DIR = os.path.join(PROJECT_DIR, "3d_print_stls_2040")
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

    doc = App.newDocument("XY_Scanner_All_3D_Printed_Parts_2040")

    catalog = [
        ("01_Support_Foot_2040_SolidBlock_x8",              8,  orient_for_flat_printing(lib.make_part_01_solid_support_foot()),                    [0.93, 0.45, 0.14], "In 8 cái - Chân đế KHỐI ĐẶC nâng ray Y 2040 cao 25mm"),
        ("02_Y_Gantry_Carriage_Left_x1",                    1,  orient_for_flat_printing(lib.make_part_02_y_gantry_carriage(False), (0, 1, 0), 90), [0.12, 0.60, 0.64], "In 1 cái - Má trượt Y Trái (tích hợp rãnh đai rút dây rút & mũi chạm KW11)"),
        ("03_Y_Gantry_Carriage_Right_x1",                   1,  orient_for_flat_printing(lib.make_part_02_y_gantry_carriage(True), (0, 1, 0), -90), [0.12, 0.60, 0.64], "In 1 cái - Má trượt Y Phải (tích hợp rãnh đai rút dây rút & mũi chạm KW11)"),
        ("04A_X_Wheel_Carriage_Plate_x1",                   1,  orient_for_flat_printing(lib.make_part_04a_x_carriage(), (1, 0, 0), 180),           [0.12, 0.60, 0.64], "In 1 cái - Xe trượt X (rãnh đai rút dây rút + mũi chạm trực diện KW11)"),
        ("04B_Pi_Cam5MP_Enclosure_Pad_x1",                  1,  orient_for_flat_printing(lib.make_part_04b_scan_head_bracket()),                    [0.88, 0.34, 0.66], "In 1 cái - Pad hộp gá Pi + Cam 5MP + Mini 5V + Relay bật tắt LED Ø66"),
        ("04C_Pi_Cam_Cover_With_4010_Fan_Mount_x1",         1,  orient_for_flat_printing(lib.make_part_04c_pi_fan_cover(), (1, 0, 0), 180),         [0.36, 0.74, 0.94], "In 1 cái - Nắp Cover phẳng đậy Pi/Relay + Hốc & lưới Quạt 4010"),
        ("05_Step42_Motor_Mount_SolidBlock_x3",             3,  orient_for_flat_printing(lib.make_part_05_solid_step42_mount(), (1, 0, 0), 180),    [0.93, 0.45, 0.14], "In 3 cái - Gá động cơ Step 42 KHỐI ĐẶC (5 ốc M5 + 4 ốc M3)"),
        ("06_GT2_Idler_Roller_SolidBlock_x3",               3,  orient_for_flat_printing(lib.make_part_06_solid_gt2_idler_block(), (0, 1, 0), -90), [0.92, 0.72, 0.18], "In 3 cái - Gá con lăn tì đai GT2 KHỐI ĐẶC (đặt lưng C phẳng Z=0)"),
        ("07_KW11_3Z2_Inline_Switch_Mount_SolidBlock_x5",   5,  orient_for_flat_printing(lib.make_part_07_inline_kw11_mount()),                     [0.90, 0.28, 0.24], "In 5 cái - Gá công tắc [KW11-3Z-2] đặt trực diện thẳng hàng mũi xe trượt"),
        ("08_Drag_Chain_Trough_Support_Block_x6",           6,  orient_for_flat_printing(lib.make_part_08_drag_chain_trough_support()),             [0.30, 0.68, 0.88], "In 6 cái - Tay đỡ khối đặc cho máng xích điện toàn hành trình"),
        ("09_2040_Wire_Duct_Clip_x10",                      10, orient_for_flat_printing(lib.make_part_09_wire_duct_clip()),                        [0.96, 0.58, 0.20], "In 10 cái - Kẹp giữ máng dẫn điện dọc khung nhôm 2040"),
        ("10A_Driver_Box_And_12V_PSU_Tray_x1",              1,  orient_for_flat_printing(lib.make_part_10a_corner_electronics_box()),               [0.32, 0.44, 0.60], "In 1 cái - Đế Hộp 3 mạch A4988 + ULN + LM2576 & Khay Nguồn tổ ong 12V"),
        ("10B_Driver_Compartment_Vent_Lid_x1",              1,  orient_for_flat_printing(lib.make_part_10b_electronics_box_lid()),                  [0.66, 0.80, 0.94], "In 1 cái - Nắp che khoang 3 mạch A4988 + ULN + LM2576 có khe tản nhiệt"),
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

    fcstd_3dp = os.path.join(OUT_3DP_DIR, "all_3d_printed_parts_2040.FCStd")
    doc.saveAs(fcstd_3dp)

    with open(os.path.join(OUT_3DP_DIR, "3d_print_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Generated {len(summary)} Solid-Block STL Files ({sum(s['qty'] for s in summary)} total pieces), all_valid={all_valid}, GUI colors={gui_ok}!", flush=True)


if __name__ == "__main__":
    build_all_3dprint_parts(enable_gui=True)
    os._exit(0)
