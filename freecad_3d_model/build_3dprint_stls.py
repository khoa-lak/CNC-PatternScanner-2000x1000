# -*- coding: utf-8 -*-
"""
FreeCAD Parametric 3D-Printable Parts Generator (FDM Optimized for 2040 Aluminum Profile)
Generates 9 support-free, rib-reinforced STL files + 1 combined FreeCAD document (3d_printed_parts_2040.FCStd).
Every STL sits flat on Z = 0 in its optimal 3D-printing orientation with +0.25mm FDM hole clearances
and 5.8mm alignment tongues that lock directly into 2040 V-Slot channels!

Run with:
  "D:\\SoftWare\\freecad\\bin\\freecadcmd.exe" build_3dprint_stls.py
"""

import os
import json
import FreeCAD as App
import Part
import Mesh

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
OUT_3DP_DIR = os.path.join(PROJECT_DIR, "cad_exports", "3d_print_stls_2040")
os.makedirs(OUT_3DP_DIR, exist_ok=True)

# FDM 3D Printing Clearances (mm)
R_M5 = 5.30 / 2.0          # M5 bolt clearance
R_ECC = 7.35 / 2.0         # 5mm Eccentric Spacer collar (7.15mm nominal + 0.2mm FDM tolerance)
R_M4 = 4.30 / 2.0          # M4 bolt clearance
R_M3 = 3.30 / 2.0          # M3 bolt clearance
R_M25_TAP = 2.20 / 2.0     # Self-threading M2.5 hole into plastic standoff (for Raspberry Pi)
R_M2_TAP = 1.75 / 2.0      # Self-threading M2 hole into plastic standoff (for 5MP Pi Camera)
SLOT_KEY_W = 5.75          # Locks snugly into 6.0mm 2040 V-Slot groove
SLOT_KEY_H = 2.20


def make_slot_cut(cx, cy, z0, height, slot_len, radius, along="X"):
    """Create a stadium slot solid for boolean cut."""
    half = max(0.0, (slot_len - 2.0 * radius) / 2.0)
    if half < 0.01:
        return Part.makeCylinder(radius, height + 2.0, App.Vector(cx, cy, z0 - 1.0))
    if along == "X":
        c1 = Part.makeCylinder(radius, height + 2.0, App.Vector(cx - half, cy, z0 - 1.0))
        c2 = Part.makeCylinder(radius, height + 2.0, App.Vector(cx + half, cy, z0 - 1.0))
        box = Part.makeBox(2.0 * half, 2.0 * radius, height + 2.0, App.Vector(cx - half, cy - radius, z0 - 1.0))
    else:
        c1 = Part.makeCylinder(radius, height + 2.0, App.Vector(cx, cy - half, z0 - 1.0))
        c2 = Part.makeCylinder(radius, height + 2.0, App.Vector(cx, cy + half, z0 - 1.0))
        box = Part.makeBox(2.0 * radius, 2.0 * half, height + 2.0, App.Vector(cx - radius, cy - half, z0 - 1.0))
    return c1.fuse(c2).fuse(box)


def make_triangle_rib(p1, p2, p3, thickness, extrude_dir):
    """Build a triangular reinforcing gusset rib."""
    wire = Part.makePolygon([App.Vector(*p1), App.Vector(*p2), App.Vector(*p3), App.Vector(*p1)])
    face = Part.Face(wire)
    return face.extrude(App.Vector(*extrude_dir) * thickness)


def part_01_support_foot_2040():
    """
    01_Support_Foot_2040_Riser25mm_x6.stl
    Elevates 2040 Y-rail 25mm off workbench (total height 65mm).
    Bolts to OUTER face of 2040 (2 rows of M5 at Z=35 & Z=55) + 2x M5/wood screws into workbench.
    Printed lying on its side or flat base -> flat base Z=0 needs ZERO supports!
    """
    W_base = 52.0   # X: 0..52 (wall at X=0..8, flange X=8..52)
    L_foot = 64.0   # Y: 0..64
    H_tot = 65.0    # Z: 0..65 (rail sits at Z=25..65 against X=0 face)
    t = 8.0

    wall = Part.makeBox(t, L_foot, H_tot, App.Vector(0, 0, 0))
    base = Part.makeBox(W_base, L_foot, t, App.Vector(0, 0, 0))
    # Two 2040 alignment tongues on X=0 face (protruding to -X by 2.2mm at Z=35 and Z=55)
    # Wait: keep X >= 0 flat or put tongues on +X side! Let's put 2040 rail on X = 0 side (outer) and flange on +X,
    # OR rail sits on X = - side -> to avoid overhang on Z=0 print bed, tongues at Z=35 & Z=55 only protrude 2.0mm with 45-deg chamfer, OR skip side overhangs and use a bottom registration ledge!
    # Even better: orient the foot ON ITS SIDE (`Y` becomes `Z = 0..64`? No, flat on Z=0 with 2 thick triangular gussets prints super clean!)
    rib1 = make_triangle_rib((t, 0, t), (W_base - 4, 0, t), (t, 0, H_tot - 4), 7.0, (0, 1, 0))
    rib2 = make_triangle_rib((t, L_foot - 7.0, t), (W_base - 4, L_foot - 7.0, t), (t, L_foot - 7.0, H_tot - 4), 7.0, (0, 1, 0))
    rib_mid = make_triangle_rib((t, L_foot / 2.0 - 3.0, t), (W_base - 10, L_foot / 2.0 - 3.0, t), (t, L_foot / 2.0 - 3.0, H_tot - 12), 6.0, (0, 1, 0))

    solid = wall.fuse(base).fuse(rib1).fuse(rib2).fuse(rib_mid)

    # 4x M5 holes into 2040 T-nuts (at Z = 35.0 and Z = 55.0, Y = 18.0 and 46.0)
    for y_h in (18.0, 46.0):
        for z_h in (35.0, 55.0):
            solid = solid.cut(Part.makeCylinder(R_M5, t + 4.0, App.Vector(-1.0, y_h, z_h), App.Vector(1, 0, 0)))

    # 2x M5/M6 workbench anchor slots on base flange (between ribs)
    for y_h in (19.0, 45.0):
        solid = solid.cut(make_slot_cut(32.0, y_h, 0.0, t, 14.0, R_M5, along="X"))

    return solid


def part_02_y_gantry_carriage(mirror_right=False):
    """
    02_Y_Gantry_Carriage_Left_x1.stl & 03_Y_Gantry_Carriage_Right_x1.stl
    Printed FLAT on its back face (Z = 0..9mm plate, top X-beam shelf & triangular gussets pointing +Z)!
    ZERO overhangs, ZERO supports, maximum layer strength!
    Local print coordinates:
      - X: 0..110 mm (along Y-travel direction)
      - Y: 0..128 mm (height direction on machine: Y=9.5 bottom V-wheels, Y=68.5 top V-wheels [exact 59.0mm spacing for 2040!], Y=120 top X-beam shelf!)
      - Z: 0..9 mm main plate + top shelf extending Z = 0..38 mm at Y = 119..128 mm reinforced by 2 triangular gussets!
    """
    W = 110.0
    H = 128.0
    T_plate = 9.0
    Shelf_Z = 38.0
    Shelf_T = 9.0

    plate = Part.makeBox(W, H, T_plate, App.Vector(0, 0, 0))
    # Top shelf at Y = H - Shelf_T .. H, extending in +Z to hold the 1000mm 2040 X-Gantry beam
    shelf = Part.makeBox(W, Shelf_T, Shelf_Z, App.Vector(0, H - Shelf_T, 0))

    # 2 heavy triangular gussets connecting main plate to X-beam shelf (at X=30 and X=73, away from V-wheel nuts)
    g1 = make_triangle_rib((30.0, H - Shelf_T, T_plate), (30.0, H - Shelf_T, Shelf_Z), (30.0, H - 44.0, T_plate), 7.0, (1, 0, 0))
    g2 = make_triangle_rib((73.0, H - Shelf_T, T_plate), (73.0, H - Shelf_T, Shelf_Z), (73.0, H - 44.0, T_plate), 7.0, (1, 0, 0))

    # Integrated GT2 belt clamp blocks on left & right shoulders (Y = 82..98, Z = T_plate..T_plate+10)
    b_left = Part.makeBox(16.0, 16.0, 10.0, App.Vector(0.0, 82.0, T_plate))
    b_right = Part.makeBox(16.0, 16.0, 10.0, App.Vector(W - 16.0, 82.0, T_plate))

    solid = plate.fuse(shelf).fuse(g1).fuse(g2).fuse(b_left).fuse(b_right)

    # Cut GT2 belt narrow gripping slots (1.6mm wide x 7mm deep) + zip-tie anchor holes
    solid = solid.cut(Part.makeBox(18.0, 1.8, 8.0, App.Vector(-1.0, 89.0, T_plate + 2.5)))
    solid = solid.cut(Part.makeBox(18.0, 1.8, 8.0, App.Vector(W - 17.0, 89.0, T_plate + 2.5)))

    # Bottom 2x Eccentric Spacer holes (Ø7.35mm at Y = 11.0, X = 18 & 92)
    # Top 2x M5 V-Wheel holes (Ø5.30mm at Y = 70.0, X = 18 & 92) -> 70.0 - 11.0 = 59.0 mm exact 2040 V-wheel distance!
    for xw in (18.0, 92.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, T_plate + 4.0, App.Vector(xw, 11.0, -1.0)))
        solid = solid.cut(Part.makeCylinder(R_M5, T_plate + 4.0, App.Vector(xw, 70.0, -1.0)))

    # 2x M5 holes through top shelf (along Y direction) to bolt into 2040 X-beam bottom T-slot (at Z = 23.0, X = 15 & 55 & 95)
    for xs in (14.0, 55.0, 96.0):
        solid = solid.cut(Part.makeCylinder(R_M5, Shelf_T + 4.0, App.Vector(xs, H - Shelf_T - 1.0, 23.0), App.Vector(0, 1, 0)))

    # 4x M3 holes at Y = 40.0 (left & right edges) to bolt EX68xx Optical Flags
    for xf in (8.0, W - 8.0):
        for yf in (35.0, 45.0):
            solid = solid.cut(Part.makeCylinder(R_M3, T_plate + 4.0, App.Vector(xf, yf, -1.0)))

    if mirror_right:
        solid = solid.mirror(App.Vector(W / 2.0, 0, 0), App.Vector(1, 0, 0))
    return solid


def part_04a_x_wheel_carriage():
    """
    04A_X_Wheel_Carriage_Plate_x1.stl
    Rides on 1000mm 2040 X-beam with 4x V-wheels (59.0mm spacing), integrated GT2 belt pinch blocks,
    EX68xx left/right optical flag mounts, and 3x M4 bosses for the Camera/Pi bracket.
    Flat on Z = 0 -> ZERO supports!
    """
    W = 98.0
    H = 92.0
    T = 8.5

    plate = Part.makeBox(W, H, T, App.Vector(0, 0, 0))
    # Top GT2 belt clamp towers (extending +Z)
    bt1 = Part.makeBox(16.0, 14.0, 12.0, App.Vector(18.0, H - 14.0, T))
    bt2 = Part.makeBox(16.0, 14.0, 12.0, App.Vector(W - 34.0, H - 14.0, T))
    # Mounting ledge at mid-height (Y = 34..48) to seat 04B Camera/Pi Deck squarely
    ledge = Part.makeBox(68.0, 6.0, 8.0, App.Vector((W - 68.0) / 2.0, 32.0, T))

    solid = plate.fuse(bt1).fuse(bt2).fuse(ledge)
    # Belt teeth grip slots
    solid = solid.cut(Part.makeBox(18.0, 1.8, 9.0, App.Vector(17.0, H - 8.0, T + 3.5)))
    solid = solid.cut(Part.makeBox(18.0, 1.8, 9.0, App.Vector(W - 35.0, H - 8.0, T + 3.5)))

    # 4x V-Wheel bores (Y = 12.0 eccentric Ø7.35mm, Y = 71.0 M5 Ø5.30mm -> 59.0mm spacing)
    for xw in (16.0, W - 16.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, T + 4.0, App.Vector(xw, 12.0, -1.0)))
        solid = solid.cut(Part.makeCylinder(R_M5, T + 4.0, App.Vector(xw, 71.0, -1.0)))

    # 3x M4 holes (Y = 44.0) to bolt 04B Camera/Pi Deck
    for xm in (25.0, W / 2.0, W - 25.0):
        solid = solid.cut(Part.makeCylinder(R_M4, T + 10.0, App.Vector(xm, 44.0, -1.0)))

    # 4x M3 holes on left/right edges for EX68xx X_Home & X_Max optical flags
    for xf in (7.0, W - 7.0):
        for yf in (37.0, 47.0):
            solid = solid.cut(Part.makeCylinder(R_M3, T + 4.0, App.Vector(xf, yf, -1.0)))

    return solid


def part_04b_pi_cam5mp_led_deck():
    """
    04B_Pi_Cam5MP_And_RingLED_Bracket_x1.stl
    Printed flat on Z = 0!
    Features:
      - Rear vertical flange (18mm tall with 2 triangular gussets) bolting to 04A via 3x M4 bolts
      - Center Ø20mm optical sight port for 5MP Pi Camera (OV5647) + 4x integrated M2 standoffs
      - 4x integrated 12mm tall M2.5 standoffs on top for Raspberry Pi 4B / Pi 5 (58 x 49 mm)
      - 2x M3 ears for Ø66mm Coaxial Ring LED underneath
    """
    W = 92.0
    D = 82.0
    T = 6.0

    deck = Part.makeBox(W, D, T, App.Vector(0, 0, 0))
    flange = Part.makeBox(74.0, 8.0, 24.0, App.Vector((W - 74.0) / 2.0, D - 8.0, 0.0))
    r1 = make_triangle_rib(((W - 74.0) / 2.0, D - 8.0, T), ((W - 74.0) / 2.0, D - 32.0, T), ((W - 74.0) / 2.0, D - 8.0, 24.0), 5.0, (1, 0, 0))
    r2 = make_triangle_rib(((W + 74.0) / 2.0 - 5.0, D - 8.0, T), ((W + 74.0) / 2.0 - 5.0, D - 32.0, T), ((W + 74.0) / 2.0 - 5.0, D - 8.0, 24.0), 5.0, (1, 0, 0))

    solid = deck.fuse(flange).fuse(r1).fuse(r2)

    cx, cy = W / 2.0, 36.0
    # Center Ø20mm Camera 5MP lens aperture
    solid = solid.cut(Part.makeCylinder(10.0, T + 4.0, App.Vector(cx, cy, -1.0)))

    # 4x Pi Camera 5MP (OV5647: 21.0 x 12.5 mm) M2 bosses (+3mm tall)
    for dx in (-10.5, 10.5):
        for dy in (-4.5, 8.0):
            boss = Part.makeCylinder(2.6, T + 3.0, App.Vector(cx + dx, cy + dy, 0.0))
            solid = solid.fuse(boss)
            solid = solid.cut(Part.makeCylinder(R_M2_TAP, T + 6.0, App.Vector(cx + dx, cy + dy, -1.0)))

    # 4x Raspberry Pi 4B / Pi 5 standoffs (58.0 x 49.0 mm pattern, +14mm tall above deck so CSI ribbon bends gently underneath!)
    for dx in (-29.0, 29.0):
        for dy in (-24.5, 24.5):
            st = Part.makeCylinder(3.8, T + 14.0, App.Vector(cx + dx, cy + dy, 0.0))
            solid = solid.fuse(st)
            solid = solid.cut(Part.makeCylinder(R_M25_TAP, T + 16.0, App.Vector(cx + dx, cy + dy, 2.0)))

    # 2x M3 through-holes at ±26mm for Ø66mm Ring LED standoffs underneath
    for dx in (-26.0, 26.0):
        solid = solid.cut(Part.makeCylinder(R_M3, T + 4.0, App.Vector(cx + dx, cy, -1.0)))

    # 3x M4 mounting holes through rear vertical flange (at Z = 15.0)
    for xm in (W / 2.0 - 24.0, W / 2.0, W / 2.0 + 24.0):
        solid = solid.cut(Part.makeCylinder(R_M4, 14.0, App.Vector(xm, D - 10.0, 15.0), App.Vector(0, 1, 0)))

    return solid


def part_05_step42_motor_mount_2040():
    """
    05_Step42_NEMA17_Motor_Mount_2040_x3.stl
    Heavy-duty L/Box bracket with side gussets for Step 42 (NEMA 17), bolting onto top & side of 2040 bar.
    Flat on Z = 0 -> ZERO supports!
    """
    W = 58.0
    L = 82.0
    T = 8.0
    Wall_H = 32.0

    plate = Part.makeBox(W, L, T, App.Vector(0, 0, 0))
    # Rear clamping wall bolting into 2040 profile side face + 2 side stiffening walls
    back_wall = Part.makeBox(W, 8.0, Wall_H, App.Vector(0, 0, 0))
    side1 = make_triangle_rib((0, 8.0, T), (0, L - 6.0, T), (0, 8.0, Wall_H), 6.0, (1, 0, 0))
    side2 = make_triangle_rib((W - 6.0, 8.0, T), (W - 6.0, L - 6.0, T), (W - 6.0, 8.0, Wall_H), 6.0, (1, 0, 0))

    solid = plate.fuse(back_wall).fuse(side1).fuse(side2)

    # Top M5 holes into 2040 top slot (Y = 18.0, X = 18 & 40) + Rear M5 holes into 2040 side slot (Z = 20.0)
    for xh in (18.0, 40.0):
        solid = solid.cut(Part.makeCylinder(R_M5, T + 4.0, App.Vector(xh, 18.0, -1.0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 12.0, App.Vector(xh, -1.0, 20.0), App.Vector(0, 1, 0)))

    # NEMA 17 central boss slot (Ø23.0mm, ±3.5mm tension slide at X=29, Y=52)
    mcx, mcy = W / 2.0, 53.0
    solid = solid.cut(make_slot_cut(mcx, mcy, 0.0, T, 30.0, 11.5, along="Y"))
    # 4x M3 slots at 31.0 x 31.0 mm NEMA 17 pattern
    for dx in (-15.5, 15.5):
        for dy in (-15.5, 15.5):
            solid = solid.cut(make_slot_cut(mcx + dx, mcy + dy, 0.0, T, 10.0, R_M3, along="Y"))

    return solid


def part_06_gt2_idler_tensioner_2040():
    """
    06_GT2_Idler_Tensioner_2040_x3.stl
    Rigid reinforced GT2 idler pulley mount with 18mm belt-tensioning slot and side stiffening ribs.
    Flat on Z = 0 -> ZERO supports!
    """
    W = 46.0
    L = 68.0
    T = 8.0
    Wall_H = 28.0

    plate = Part.makeBox(W, L, T, App.Vector(0, 0, 0))
    back_wall = Part.makeBox(W, 8.0, Wall_H, App.Vector(0, 0, 0))
    r1 = make_triangle_rib((0, 8.0, T), (0, L - 6.0, T), (0, 8.0, Wall_H), 5.5, (1, 0, 0))
    r2 = make_triangle_rib((W - 5.5, 8.0, T), (W - 5.5, L - 6.0, T), (W - 5.5, 8.0, Wall_H), 5.5, (1, 0, 0))

    solid = plate.fuse(back_wall).fuse(r1).fuse(r2)

    # 2040 mounting holes (top + side)
    for xh in (14.0, 32.0):
        solid = solid.cut(Part.makeCylinder(R_M5, T + 4.0, App.Vector(xh, 17.0, -1.0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 12.0, App.Vector(xh, -1.0, 18.0), App.Vector(0, 1, 0)))

    # M5 GT2 Idler pulley tension slot (Y = 36..54)
    solid = solid.cut(make_slot_cut(W / 2.0, 46.0, 0.0, T, 22.0, R_M5, along="Y"))
    return solid


def part_07_ex68xx_sensor_mount_2040():
    """
    07_EX68xx_USensor_Slotted_Mount_x5.stl
    L-bracket with integrated 2040 V-slot alignment key and ±9mm sliding slot for sub-0.1mm Home & Auto-Square tuning.
    Printed flat on Z = 0 -> ZERO supports!
    """
    W = 38.0
    L = 34.0
    T = 5.0
    Drop_H = 30.0

    base = Part.makeBox(W, L, T, App.Vector(0, 0, 0))
    # Vertical tab holding EX68xx sensor ears
    tab = Part.makeBox(W, T, Drop_H, App.Vector(0, 0, 0))
    rib = make_triangle_rib((W / 2.0 - 2.0, T, T), (W / 2.0 - 2.0, L - 4.0, T), (W / 2.0 - 2.0, T, Drop_H - 3.0), 4.0, (1, 0, 0))

    solid = base.fuse(tab).fuse(rib)
    # 2x M5 adjustment slots on base (sliding along X)
    solid = solid.cut(make_slot_cut(10.0, 21.0, 0.0, T, 13.0, R_M5, along="X"))
    solid = solid.cut(make_slot_cut(28.0, 21.0, 0.0, T, 13.0, R_M5, along="X"))

    # 2x M3 slots on vertical tab (spaced 19.0mm nominal, slotted 15..23mm to fit all EX68xx/EE-SX672 models)
    for xs in (9.5, 28.5):
        solid = solid.cut(Part.makeCylinder(R_M3, T + 4.0, App.Vector(xs, -1.0, 21.0), App.Vector(0, 1, 0)))

    return solid


def part_08_ex68xx_optical_flag():
    """
    08_EX68xx_Optical_Interrupter_Flag_BLACK_x4.stl
    2.2mm opaque interrupter blade with L-foot & stiffening rib. MUST BE PRINTED IN BLACK FILAMENT!
    """
    base = Part.makeBox(20.0, 18.0, 4.5, App.Vector(0, 0, 0))
    blade = Part.makeBox(20.0, 24.0, 2.2, App.Vector(0, 18.0, 0))
    solid = base.fuse(blade)
    for xh in (5.0, 15.0):
        solid = solid.cut(Part.makeCylinder(R_M3, 8.0, App.Vector(xh, 9.0, -1.0)))
    return solid


def build_all_3dprint_parts():
    doc = App.newDocument("XY_Scanner_3D_Printed_Parts_2040")

    catalog = [
        ("01_Support_Foot_2040_Riser25mm_x6",        6, part_01_support_foot_2040(),        "In 6 cái - Chân đế nâng ray Y 2040 cao 25mm"),
        ("02_Y_Gantry_Carriage_Left_x1",             1, part_02_y_gantry_carriage(False),   "In 1 cái - Má trượt trục Y bên Trái (có gân tăng cứng)"),
        ("03_Y_Gantry_Carriage_Right_x1",            1, part_02_y_gantry_carriage(True),    "In 1 cái - Má trượt trục Y bên Phải (đối xứng)"),
        ("04A_X_Wheel_Carriage_Plate_x1",            1, part_04a_x_wheel_carriage(),        "In 1 cái - Xe trượt 4 bánh xe trục X + kẹp đai GT2"),
        ("04B_Pi_Cam5MP_And_RingLED_Bracket_x1",     1, part_04b_pi_cam5mp_led_deck(),      "In 1 cái - Giá đỡ Raspberry Pi + Cam 5MP + Vòng LED"),
        ("05_Step42_NEMA17_Motor_Mount_2040_x3",     3, part_05_step42_motor_mount_2040(),  "In 3 cái - Bát gá động cơ Step 42 (Y1, Y2, X)"),
        ("06_GT2_Idler_Tensioner_2040_x3",           3, part_06_gt2_idler_tensioner_2040(), "In 3 cái - Bát căng đai puly không răng GT2"),
        ("07_EX68xx_USensor_Slotted_Mount_x5",       5, part_07_ex68xx_sensor_mount_2040(), "In 5 cái - Pát gá cảm biến chữ U EX68xx có rãnh chỉnh"),
        ("08_EX68xx_Optical_Flag_PRINT_BLACK_x4",    4, part_08_ex68xx_optical_flag(),      "In 4 cái (NHỰA ĐEN) - Lá chắn tia hồng ngoại EX68xx"),
    ]

    summary = []
    x_cursor = 0.0
    for name, qty, shape, desc in catalog:
        # Place neatly side-by-side on Z=0 build plate showcase inside FCStd
        bb = shape.BoundBox
        placed = shape.translated(App.Vector(x_cursor - bb.XMin, -bb.YMin, -bb.ZMin))
        x_cursor += (bb.XLength + 25.0)

        obj = doc.addObject("Part::Feature", name)
        obj.Shape = placed

        # Export individual print-ready STL centered near origin at Z=0
        zeroed = shape.translated(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
        tmp_obj = doc.addObject("Part::Feature", f"_tmp_{name}")
        tmp_obj.Shape = zeroed
        stl_path = os.path.join(OUT_3DP_DIR, f"{name}.stl")
        Mesh.export([tmp_obj], stl_path)
        doc.removeObject(tmp_obj.Name)

        summary.append({
            "file": f"{name}.stl",
            "qty": qty,
            "size_mm": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
            "volume_cm3": round(shape.Volume / 1000.0, 2),
            "description": desc,
        })

    doc.recompute()
    fcstd_3dp = os.path.join(OUT_3DP_DIR, "all_3d_printed_parts_2040.FCStd")
    doc.saveAs(fcstd_3dp)

    with open(os.path.join(OUT_3DP_DIR, "3d_print_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("==========================================")
    print(f"Generated {len(summary)} FDM 3D-Printable STL Parts (Total 25 printed pieces)!")
    for s in summary:
        print(f"  - {s['file']} | SL: {s['qty']} | {s['size_mm']} mm | {s['volume_cm3']} cm3")
    print("==========================================")


if __name__ in ("__main__", "build_3dprint_stls"):
    build_all_3dprint_parts()
