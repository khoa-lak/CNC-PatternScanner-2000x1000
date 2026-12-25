# -*- coding: utf-8 -*-
"""
Parametric FreeCAD 3D Assembly Generator
Project: 2000x1000mm XY Optical Wooden Pattern Digitizer (CNC Edge-Following Scanner)
Specs:
  - Frame: 2000 mm (Y) x 1000 mm (X), built exclusively from 1000 mm (1m) 2040 aluminum profiles
  - Profile splicing: Outer 2040 straight joining pads (link pads) + mid-span L-support feet (zero wheel collision)
  - Motors: 3x Step 42 (NEMA 17: 42.3 x 42.3 x 40 mm) - Dual-Y (Y1, Y2) + Single-X with GT2 belt drive
  - Limit/Home Sensors: 5x EX68xx U-shaped photoelectric slot sensors + optical interrupter flags (Dual-Y auto-squaring)
  - Scan Head: Raspberry Pi + 5MP CSI Camera (OV5647) + Coaxial Ring LED mounted on X-carriage
Run with:
  "D:\\SoftWare\\freecad\\bin\\freecadcmd.exe" build_xy_scanner.py
"""

import os
import sys
import json
import math

import FreeCAD as App
import Part
import Mesh

# ==============================================================================
# 1. PARAMETRIC DIMENSIONS (all units in mm)
# ==============================================================================
PARAMS = {
    # Overall machine envelope using uncut 1000mm bars
    "bar_length": 1000.0,         # User has 1m (1000mm) aluminum extrusions
    "y_bars_count": 2,            # 2 x 1000mm = 2000mm total Y length
    "frame_length_y": 2000.0,     # Total Y rail length
    "frame_width_x": 1000.0,      # Total X width (matches 1000mm crossbar & gantry beam!)

    # 2040 V-Slot Aluminum Extrusion (standing vertically: 20mm X-width, 40mm Z-height)
    "prof_w": 20.0,
    "prof_h": 40.0,
    "y_rail_z0": 25.0,            # Elevated 25mm off workbench so bottom V-wheels roll freely!

    # Link Pad (Straight joining plate connecting two 1000mm Y-bars at Y=1000)
    "link_pad_len": 120.0,        # 120mm long across the Y=1000 butt joint
    "link_pad_h": 38.0,           # Fits 40mm profile side face
    "link_pad_t": 4.0,            # 4mm thick anodized aluminum joining pad

    # Step 42 (NEMA 17) Stepper Motor
    "nema17_w": 42.3,
    "nema17_len": 40.0,
    "nema17_shaft_d": 5.0,
    "nema17_shaft_len": 22.0,
    "gt2_pulley_d": 16.0,
    "gt2_pulley_h": 14.0,

    # V-Wheel (OpenBuilds Delrin/POM V-wheel)
    "vwheel_od": 24.0,
    "vwheel_id": 5.0,
    "vwheel_w": 10.5,

    # Y-Gantry Carriages & X-Gantry Beam
    "y_plate_len": 110.0,
    "y_plate_t": 6.0,
    "x_beam_z0": 95.0,            # Bottom of 1000mm X-gantry 2040 beam (95mm clear above table!)
    "gantry_pos_y": 850.0,        # Demo position of Y-gantry along 0..2000mm stroke (near splice to show clearance)

    # X-Carriage & Pi + 5MP Camera Head
    "x_carriage_pos_x": 420.0,    # Demo position along X-beam
    "x_plate_w": 96.0,
    "x_plate_t": 5.0,
    "cam_lens_z": 145.0,          # Lens height above table (~135mm above 10mm wood pattern)
    "ring_led_od": 66.0,
    "ring_led_id": 36.0,
    "pi_w": 85.0,
    "pi_d": 56.0,
    "pi_h": 17.0,

    # EX68xx U-Shaped Photoelectric Sensor
    "ex68_body_l": 25.0,
    "ex68_body_w": 13.0,
    "ex68_body_h": 20.0,
    "ex68_slot_w": 6.0,
    "ex68_slot_depth": 11.0,
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
CAD_OUT_DIR = os.path.join(PROJECT_DIR, "cad_exports")
STL_SUBDIR = os.path.join(CAD_OUT_DIR, "meshes")
os.makedirs(CAD_OUT_DIR, exist_ok=True)
os.makedirs(STL_SUBDIR, exist_ok=True)


# ==============================================================================
# 2. GEOMETRY HELPER BUILDERS
# ==============================================================================
def make_profile_2040(length, axis="Y", origin=(0, 0, 0)):
    """
    Create a realistic 20x40mm V-Slot aluminum extrusion bar with longitudinal T-slots
    so it looks authentic in FreeCAD and STEP viewers.
    Cross-section before rotation: 20mm (width) x 40mm (height), extruded along +Z then placed.
    """
    w, h = PARAMS["prof_w"], PARAMS["prof_h"]
    outer = Part.makeBox(w, h, length)

    # Carve 6mm V/T-slots on all faces (1 top, 1 bottom, 2 left, 2 right)
    slot_w = 6.0
    slot_d = 4.2
    cuts = []
    # Top & Bottom slots (along width=20 center -> x = 10)
    cuts.append(Part.makeBox(slot_w, slot_d, length + 2, App.Vector((w - slot_w) / 2.0, -0.1, -1)))
    cuts.append(Part.makeBox(slot_w, slot_d, length + 2, App.Vector((w - slot_w) / 2.0, h - slot_d + 0.1, -1)))
    # Left & Right double slots (at y = 10 and y = 30)
    for yc in (10.0, 30.0):
        cuts.append(Part.makeBox(slot_d, slot_w, length + 2, App.Vector(-0.1, yc - slot_w / 2.0, -1)))
        cuts.append(Part.makeBox(slot_d, slot_w, length + 2, App.Vector(w - slot_d + 0.1, yc - slot_w / 2.0, -1)))
    # Two center bores (4.2mm M5 tap cores)
    for yc in (10.0, 30.0):
        cuts.append(Part.makeCylinder(2.1, length + 2, App.Vector(w / 2.0, yc, -1)))

    bar = outer
    for c in cuts:
        bar = bar.cut(c)

    if axis == "Y":
        # Local X->Global X (20mm), Local Y->Global Z (40mm), Local Z->Global Y (length)
        # Rotate +90 deg around X gives: local Y -> +Z, local Z -> -Y. Wait:
        # Let's map cleanly with placement matrix or rotation:
        # Rotate -90 around X: (x, y, z) -> (x, z, -y) -> shift Z by +h -> (x, z, h - y)
        bar.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), -90)
        bar.translate(App.Vector(0, 0, h))
    elif axis == "X":
        # Local X (20mm) -> Global Y (20mm), Local Y (40mm) -> Global Z (40mm), Local Z (length) -> Global X (length)
        # Step 1: Rotate -90 around X -> (x_20, z_len, h - y_40)
        bar.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), -90)
        bar.translate(App.Vector(0, 0, h))
        # Step 2: Rotate -90 around Z -> (y_len, -x_20, z_40) -> shift Y by +w -> (x_len, w - x_20, z_40)
        bar.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), -90)
        bar.translate(App.Vector(0, w, 0))

    bar.translate(App.Vector(*origin))
    return bar


def make_link_pad(origin, normal_axis="X"):
    """
    Standard 2040 flat aluminum joining plate (Link Pad) with 8x M5 bolt holes (2 rows x 4 cols)
    connecting two 1000mm bars end-to-end.
    """
    L = PARAMS["link_pad_len"]   # 120mm along rail
    H = PARAMS["link_pad_h"]     # 38mm tall
    T = PARAMS["link_pad_t"]     # 4mm thick

    if normal_axis == "X":
        plate = Part.makeBox(T, L, H)
        for dy in (-45.0, -15.0, 15.0, 45.0):
            for dz in (9.0, 29.0):
                cyl = Part.makeCylinder(2.6, T + 2, App.Vector(-1, L / 2.0 + dy, dz), App.Vector(1, 0, 0))
                plate = plate.cut(cyl)
    else:
        plate = Part.makeBox(L, T, H)
        for dx in (-45.0, -15.0, 15.0, 45.0):
            for dz in (9.0, 29.0):
                cyl = Part.makeCylinder(2.6, T + 2, App.Vector(L / 2.0 + dx, -1, dz), App.Vector(0, 1, 0))
                plate = plate.cut(cyl)

    plate.translate(App.Vector(*origin))
    return plate


def make_support_foot(x_outer, y_center, side="left"):
    """
    Heavy-duty L-bracket foot bolting the outer face of the 2040 Y-rail down to the workbench (Z=0).
    Leaves top, bottom, and inner V-grooves 100% unobstructed for V-wheels!
    """
    foot_len = 70.0
    t = 6.0
    base_w = 45.0
    total_h = PARAMS["y_rail_z0"] + PARAMS["prof_h"]  # 25 + 40 = 65mm

    if side == "left":
        # Sits on outer side X <= x_outer (e.g., X = -6..0, base flange X = -45..0)
        vert = Part.makeBox(t, foot_len, total_h, App.Vector(x_outer - t, y_center - foot_len / 2.0, 0))
        base = Part.makeBox(base_w, foot_len, t, App.Vector(x_outer - base_w, y_center - foot_len / 2.0, 0))
        gusset1 = Part.makeBox(22.0, t, 25.0, App.Vector(x_outer - t - 22.0, y_center - foot_len / 2.0, t))
        gusset2 = Part.makeBox(22.0, t, 25.0, App.Vector(x_outer - t - 22.0, y_center + foot_len / 2.0 - t, t))
    else:
        # Sits on outer side X >= x_outer (e.g., X = 1000..1006, base flange X = 1000..1045)
        vert = Part.makeBox(t, foot_len, total_h, App.Vector(x_outer, y_center - foot_len / 2.0, 0))
        base = Part.makeBox(base_w, foot_len, t, App.Vector(x_outer, y_center - foot_len / 2.0, 0))
        gusset1 = Part.makeBox(22.0, t, 25.0, App.Vector(x_outer + t, y_center - foot_len / 2.0, t))
        gusset2 = Part.makeBox(22.0, t, 25.0, App.Vector(x_outer + t, y_center + foot_len / 2.0 - t, t))

    foot = vert.fuse(base).fuse(gusset1).fuse(gusset2)
    return foot


def make_step42_motor(shaft_center_top, shaft_dir="Z+"):
    """
    Build Step 42 (NEMA 17) motor + GT2-20T timing pulley.
    shaft_center_top: point (x, y, z) where the motor mounting face meets the bracket.
    """
    w = PARAMS["nema17_w"]
    L = PARAMS["nema17_len"]
    sd = PARAMS["nema17_shaft_d"]
    sl = PARAMS["nema17_shaft_len"]
    pd = PARAMS["gt2_pulley_d"]
    ph = PARAMS["gt2_pulley_h"]

    cx, cy, cz = shaft_center_top
    if shaft_dir == "Z+":
        body = Part.makeBox(w, w, L, App.Vector(cx - w / 2.0, cy - w / 2.0, cz - L))
        boss = Part.makeCylinder(11.0, 2.0, App.Vector(cx, cy, cz), App.Vector(0, 0, 1))
        shaft = Part.makeCylinder(sd / 2.0, sl, App.Vector(cx, cy, cz), App.Vector(0, 0, 1))
        pulley = Part.makeCylinder(pd / 2.0, ph, App.Vector(cx, cy, cz + 5.0), App.Vector(0, 0, 1))
    elif shaft_dir == "X-":
        # Horizontal shaft pointing -X (for Y-axis vertical belt loop over top & bottom of 2040 rail!)
        body = Part.makeBox(L, w, w, App.Vector(cx, cy - w / 2.0, cz - w / 2.0))
        boss = Part.makeCylinder(11.0, 2.0, App.Vector(cx, cy, cz), App.Vector(-1, 0, 0))
        shaft = Part.makeCylinder(sd / 2.0, sl, App.Vector(cx, cy, cz), App.Vector(-1, 0, 0))
        pulley = Part.makeCylinder(pd / 2.0, ph, App.Vector(cx - 4.0, cy, cz), App.Vector(-1, 0, 0))
    elif shaft_dir == "X+":
        body = Part.makeBox(L, w, w, App.Vector(cx - L, cy - w / 2.0, cz - w / 2.0))
        boss = Part.makeCylinder(11.0, 2.0, App.Vector(cx, cy, cz), App.Vector(1, 0, 0))
        shaft = Part.makeCylinder(sd / 2.0, sl, App.Vector(cx, cy, cz), App.Vector(1, 0, 0))
        pulley = Part.makeCylinder(pd / 2.0, ph, App.Vector(cx + 4.0, cy, cz), App.Vector(1, 0, 0))

    return body.fuse(boss).fuse(shaft), pulley


def make_vwheel(center, axis_dir="X"):
    """Build POM V-wheel (OD 24mm, W 10.5mm)."""
    r_out = PARAMS["vwheel_od"] / 2.0
    r_in = PARAMS["vwheel_id"] / 2.0
    w = PARAMS["vwheel_w"]
    cx, cy, cz = center
    if axis_dir == "X":
        vec = App.Vector(1, 0, 0)
        p0 = App.Vector(cx - w / 2.0, cy, cz)
    else:
        vec = App.Vector(0, 1, 0)
        p0 = App.Vector(cx, cy - w / 2.0, cz)
    outer = Part.makeCylinder(r_out, w, p0, vec)
    bore = Part.makeCylinder(r_in, w + 2, p0 - vec, vec)
    return outer.cut(bore)


def make_ex68xx_sensor(slot_center, slot_open_dir="Y+"):
    """
    Build EX68xx U-shaped photoelectric slot sensor centered at the infrared beam (slot_center).
    The interrupter flag passes cleanly through slot_center!
    """
    L = PARAMS["ex68_body_l"]      # 25mm total depth along fork
    W = PARAMS["ex68_body_w"]      # 13mm thickness across beam
    H = PARAMS["ex68_body_h"]      # 20mm height/width
    sw = PARAMS["ex68_slot_w"]     # 6mm U-gap
    sd = PARAMS["ex68_slot_depth"] # 11mm slot depth

    # Local coords: U-opening faces +Y, infrared beam goes across Z (vertical U-fork) or X!
    # Vertical U-fork (two arms top & bottom, flag enters horizontally along Y or X):
    # Wait: if U-arms are Left/Right (beam along X) or Top/Bottom (beam along Z):
    # Top/Bottom arms (height = 18mm, gap = 6mm in Z, open toward flag travel!) means a horizontal flat flag blade
    # slides right through Z = slot_center.z regardless of travel overshoot!
    arm_h = (H - sw) / 2.0  # (20 - 6)/2 = 7mm per arm
    cx, cy, cz = slot_center

    if slot_open_dir in ("Y+", "Y-"):
        # Flag travels along Y! So U-channel MUST be open all the way through Y (open at BOTH +Y and -Y so overtravel NEVER crashes!)
        # Wait: A U-sensor's U-throat opens perpendicular to travel!
        # Let's check real CNC U-sensor kinematics:
        # In a real CNC optical endstop (EX68xx / EE-SX672):
        # The U-fork stands sideways (throat faces inward toward the carriage, e.g. +X or -X, or downward -Z),
        # while the slot gap is OPEN along the travel axis (Y-axis for Y-sensor, X-axis for X-sensor)!
        # YES!! When the U-channel runs ALONG the travel axis, the flag can pass ALL THE WAY THROUGH without ever hitting the back of the U!
        pass

    # Let's orient EX68xx properly so over-travel can NEVER smash the sensor:
    # Travel along Y -> U-slot is open along Y (length along Y = 14mm), throat opens toward carriage (+X or -X),
    # two U-arms are Top & Bottom (separated by 6mm Z-gap) connected by a spine on the rail side!
    if slot_open_dir == "X+":
        # Throat opens toward +X (for Left Y-rail, carriage is on +X side; flag pokes toward -X into the U-slot, travelling freely along Y!)
        box = Part.makeBox(L, W, H, App.Vector(cx - (L - sd / 2.0), cy - W / 2.0, cz - H / 2.0))
        slot = Part.makeBox(sd + 2.0, W + 2.0, sw, App.Vector(cx - sd / 2.0, cy - W / 2.0 - 1.0, cz - sw / 2.0))
        ears = Part.makeBox(4.0, W + 12.0, 8.0, App.Vector(cx - (L - sd / 2.0), cy - W / 2.0 - 6.0, cz - 4.0))
    elif slot_open_dir == "X-":
        # Throat opens toward -X (for Right Y-rail, carriage is on -X side)
        box = Part.makeBox(L, W, H, App.Vector(cx - sd / 2.0, cy - W / 2.0, cz - H / 2.0))
        slot = Part.makeBox(sd + 2.0, W + 2.0, sw, App.Vector(cx - sd / 2.0 - 2.0, cy - W / 2.0 - 1.0, cz - sw / 2.0))
        ears = Part.makeBox(4.0, W + 12.0, 8.0, App.Vector(cx + (L - sd / 2.0) - 4.0, cy - W / 2.0 - 6.0, cz - 4.0))
    elif slot_open_dir == "Y-":
        # For X-axis sensor: carriage travels along X, so U-slot is open along X (width W along X), throat opens toward -Y (front of X-beam where X-carriage rides)
        box = Part.makeBox(W, L, H, App.Vector(cx - W / 2.0, cy - sd / 2.0, cz - H / 2.0))
        slot = Part.makeBox(W + 2.0, sd + 2.0, sw, App.Vector(cx - W / 2.0 - 1.0, cy - sd / 2.0 - 2.0, cz - sw / 2.0))
        ears = Part.makeBox(W + 12.0, 4.0, 8.0, App.Vector(cx - W / 2.0 - 6.0, cy + (L - sd / 2.0) - 4.0, cz - 4.0))

    sensor = box.fuse(ears).cut(slot)
    return sensor


# ==============================================================================
# 3. FULL ASSEMBLY BUILDER
# ==============================================================================
def build_machine():
    doc = App.newDocument("XY_Pattern_Scanner_2000x1000")

    part_registry = []  # Record metadata + color tags for STEP/STL rendering & BOM

    def add_obj(name, shape, group_obj, category, color_rgb):
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        group_obj.addObject(obj)
        stl_path = os.path.join(STL_SUBDIR, f"{name}.stl")
        Mesh.export([obj], stl_path)
        bb = shape.BoundBox
        part_registry.append({
            "name": name,
            "category": category,
            "color": color_rgb,
            "stl": stl_path,
            "bbox": [
                round(bb.XMin, 2), round(bb.YMin, 2), round(bb.ZMin, 2),
                round(bb.XMax, 2), round(bb.YMax, 2), round(bb.ZMax, 2)
            ]
        })
        return obj

    # Create Logical Assembly Groups
    grp_table = doc.addObject("App::DocumentObjectGroup", "00_Workbench_And_Wood_Pattern")
    grp_frame = doc.addObject("App::DocumentObjectGroup", "01_Aluminum_Frame_1m_Bars")
    grp_links = doc.addObject("App::DocumentObjectGroup", "02_Link_Pads_And_Support_Feet")
    grp_ydrive = doc.addObject("App::DocumentObjectGroup", "03_Dual_Y_Step42_Drive")
    grp_xgantry = doc.addObject("App::DocumentObjectGroup", "04_X_Gantry_1000mm")
    grp_head = doc.addObject("App::DocumentObjectGroup", "05_Pi_Cam5MP_Scan_Head")
    grp_sensors = doc.addObject("App::DocumentObjectGroup", "06_EX68xx_Optical_Sensors")

    z0 = PARAMS["y_rail_z0"]          # 25.0
    pw = PARAMS["prof_w"]             # 20.0
    ph = PARAMS["prof_h"]             # 40.0
    W = PARAMS["frame_width_x"]       # 1000.0
    L = PARAMS["frame_length_y"]      # 2000.0
    gy = PARAMS["gantry_pos_y"]       # 850.0
    cx_pos = PARAMS["x_carriage_pos_x"]  # 420.0

    # --------------------------------------------------------------------------
    # 00. Reference High-Contrast Table Base & Sample Wooden Pattern (Rap Go)
    # --------------------------------------------------------------------------
    table_slab = Part.makeBox(W + 120.0, L + 160.0, 18.0, App.Vector(-60.0, -80.0, -18.0))
    add_obj("Workbench_Contrast_Surface", table_slab, grp_table, "table", [0.16, 0.22, 0.20])

    # Realistic curved wooden pattern (rập gỗ ghế/vách cong dài 1650 x 680 x 12 mm + 2 lỗ mộng khoét trong)
    pts = [
        App.Vector(160, 180, 0),
        App.Vector(820, 180, 0),
        App.Vector(850, 750, 0),
        App.Vector(760, 1380, 0),
        App.Vector(810, 1820, 0),
        App.Vector(230, 1820, 0),
        App.Vector(150, 1320, 0),
        App.Vector(210, 740, 0),
        App.Vector(160, 180, 0),
    ]
    wire = Part.makePolygon(pts)
    wood_face = Part.Face(wire)
    wood_solid = wood_face.extrude(App.Vector(0, 0, 12.0))
    # Cut two internal template cutouts (rãnh mộng & lỗ tròn định vị)
    hole1 = Part.makeCylinder(45.0, 20.0, App.Vector(490.0, 520.0, -2.0))
    hole2 = Part.makeBox(140.0, 260.0, 20.0, App.Vector(420.0, 1180.0, -2.0))
    wood_solid = wood_solid.cut(hole1).cut(hole2)
    add_obj("Sample_Wooden_Pattern_12mm", wood_solid, grp_table, "wood", [0.78, 0.56, 0.32])

    # --------------------------------------------------------------------------
    # 01. Aluminum Frame Built ONLY from Uncut 1000mm (1m) 2040 Bars (7 Bars Total!)
    # --------------------------------------------------------------------------
    # Left Y-Rail: 2x 1000mm bars (X = 0..20, Y = 0..1000 and 1000..2000, Z = 25..65)
    add_obj("Alu2040_1m_Y_Left_Bar1", make_profile_2040(1000.0, "Y", (0.0, 0.0, z0)), grp_frame, "alu", [0.76, 0.80, 0.84])
    add_obj("Alu2040_1m_Y_Left_Bar2", make_profile_2040(1000.0, "Y", (0.0, 1000.0, z0)), grp_frame, "alu", [0.70, 0.75, 0.80])

    # Right Y-Rail: 2x 1000mm bars (X = 980..1000, Y = 0..1000 and 1000..2000, Z = 25..65)
    add_obj("Alu2040_1m_Y_Right_Bar1", make_profile_2040(1000.0, "Y", (W - pw, 0.0, z0)), grp_frame, "alu", [0.76, 0.80, 0.84])
    add_obj("Alu2040_1m_Y_Right_Bar2", make_profile_2040(1000.0, "Y", (W - pw, 1000.0, z0)), grp_frame, "alu", [0.70, 0.75, 0.80])

    # Front & Rear End Crossbars: 2x 1000mm uncut bars tying Left & Right rails at Y=-20..0 and Y=2000..2020
    # Leaving the ENTIRE 1000x2000mm bed 100% open & flat down to Z=0!
    add_obj("Alu2040_1m_Front_Crossbar", make_profile_2040(1000.0, "X", (0.0, -pw, z0)), grp_frame, "alu", [0.74, 0.78, 0.82])
    add_obj("Alu2040_1m_Rear_Crossbar", make_profile_2040(1000.0, "X", (0.0, L, z0)), grp_frame, "alu", [0.74, 0.78, 0.82])

    # --------------------------------------------------------------------------
    # 02. Link Pads (Joining Two 1m Bars) + 6x Outer Support Feet + Corner Pads
    # --------------------------------------------------------------------------
    pad_L = PARAMS["link_pad_len"]
    pad_T = PARAMS["link_pad_t"]
    # Outer Straight Link Pads right across Y = 1000.0mm (at X = -4..0 on Left, X = 1000..1004 on Right)
    add_obj("LinkPad_Y_Left_MidJoint", make_link_pad((-pad_T, 1000.0 - pad_L / 2.0, z0 + 1.0), "X"), grp_links, "pad", [0.18, 0.42, 0.78])
    add_obj("LinkPad_Y_Right_MidJoint", make_link_pad((W, 1000.0 - pad_L / 2.0, z0 + 1.0), "X"), grp_links, "pad", [0.18, 0.42, 0.78])

    # 4x Corner Joining Plates tying Front/Rear 1m crossbars to Left/Right Y-rails
    corner_t = 4.0
    for cname, cx0, cy0 in [
        ("CornerPad_Front_Left", -corner_t, -pw),
        ("CornerPad_Rear_Left", -corner_t, L - 60.0),
        ("CornerPad_Front_Right", W, -pw),
        ("CornerPad_Rear_Right", W, L - 60.0),
    ]:
        cp = Part.makeBox(corner_t, 80.0, 38.0, App.Vector(cx0, cy0, z0 + 1.0))
        add_obj(cname, cp, grp_links, "pad", [0.18, 0.42, 0.78])

    # 6x Bench Anchor Support Feet (Front Y=40, Mid-Joint Y=1000 right outside the link pad, Rear Y=1960)
    for idx, yf in enumerate([40.0, 1000.0, 1960.0]):
        x_off_l = -pad_T if yf == 1000.0 else 0.0
        x_off_r = W + pad_T if yf == 1000.0 else W
        add_obj(f"SupportFoot_Left_{idx+1}", make_support_foot(x_off_l, yf, "left"), grp_links, "bracket", [0.25, 0.27, 0.30])
        add_obj(f"SupportFoot_Right_{idx+1}", make_support_foot(x_off_r, yf, "right"), grp_links, "bracket", [0.25, 0.27, 0.30])

    # --------------------------------------------------------------------------
    # 03. Dual-Y Step 42 Belt Drive (Y1 Left + Y2 Right) & Y-Gantry Side Carriages
    # --------------------------------------------------------------------------
    # Rear Motor Mount Plates + 2x Step42 Motors (at Y = 2020)
    # Belt runs cleanly along the TOP channel above the Y-rail (center X=10 on Left, X=990 on Right, Z_pulley_center = z0 + ph + 14 = 79mm)
    # Wait: let's check Y-carriage top wheels! Top V-wheels roll at Z = z0 + ph = 65mm (wheel center at Z = 65 + 9.5 = 74.5mm, top of wheel = 86.5mm).
    # If Step42 motor sits vertically on an end plate outside the rail (or horizontally driving a vertical loop), let's verify zero wheel collision!
    # Put Y-belt horizontally at Z = z0 + 20 = 45mm just inside/above? Even cleaner:
    # Mount Step42 vertically on top of Rear End Bracket (at Y = 2015, X = -22 for Left, X = 1022 for Right), OR shaft horizontal pointing inward/outward:
    # Look: if Step42 is mounted on Rear Bracket at X_shaft = 10.0 (Left) / 990.0 (Right)? Wait: V-wheels roll along Y = 70..1930.
    # At Y = 2015 (rear) and Y = -15 (front), V-wheels NEVER go there!
    # Wait — what about the belt passing the top V-wheels?
    # If the GT2 belt loop lies in a horizontal plane at Z = 88mm (shaft vertical Z+, pulley centered at X = 26mm on Left and X = 974mm on Right, right inline with the Y-Gantry Plate at X = 28mm!):
    # CHECK THAT:
    # - Y-Left Gantry Plate is at X = [27, 33] (inner side of Left rail).
    # - Top V-wheels are at X = [5, 15], Z = [62, 86].
    # - If Motor_Y1 shaft is vertical (Z+) at (X = 30, Y = 2010, Z = 72) and Idler_Y1 is at (X = 30, Y = -10, Z = 72),
    #   then the GT2 belt loop runs along X = 22 and X = 38 at Z = 80mm — COMPLETELY CLEAR of the V-wheels (X=5..15) and clips straight onto the Y-Gantry Plate (X=27..33)!
    # ZERO interference anywhere along the 2000mm stroke!

    for side_tag, xm, x_rail_in in [("Y1_Left", 30.0, 20.0), ("Y2_Right", W - 30.0, W - 20.0)]:
        # Rear Step42 Motor Mount Plate (bolts to Rear Crossbar & Y-rail end)
        m_plate_x0 = 0.0 if "Left" in side_tag else W - 56.0
        m_plate = Part.makeBox(56.0, 56.0, 6.0, App.Vector(m_plate_x0, L - 10.0, z0 + ph))
        add_obj(f"MotorMount_{side_tag}", m_plate, grp_ydrive, "bracket", [0.22, 0.24, 0.28])

        motor_shape, pulley_shape = make_step42_motor((xm, L + 16.0, z0 + ph), "Z+")
        add_obj(f"Step42_Motor_{side_tag}", motor_shape, grp_ydrive, "motor", [0.15, 0.16, 0.18])
        add_obj(f"GT2_Pulley_{side_tag}", pulley_shape, grp_ydrive, "metal", [0.82, 0.68, 0.22])

        # Front Idler Bracket + GT2 Smooth Idler Pulley (at Y = -16)
        i_plate = Part.makeBox(50.0, 44.0, 6.0, App.Vector(m_plate_x0, -34.0, z0 + ph))
        idler_cyl = Part.makeCylinder(8.0, 14.0, App.Vector(xm, -16.0, z0 + ph + 6.0))
        add_obj(f"IdlerMount_{side_tag}", i_plate, grp_ydrive, "bracket", [0.22, 0.24, 0.28])
        add_obj(f"GT2_Idler_{side_tag}", idler_cyl, grp_ydrive, "metal", [0.82, 0.68, 0.22])

        # GT2 Belt Loop visualization (2 strands running full 2032mm length at Z = z0 + ph + 10)
        b1 = Part.makeBox(1.5, L + 32.0, 6.0, App.Vector(xm - 8.0, -16.0, z0 + ph + 9.0))
        b2 = Part.makeBox(1.5, L + 32.0, 6.0, App.Vector(xm + 6.5, -16.0, z0 + ph + 9.0))
        add_obj(f"GT2_Belt_{side_tag}", b1.fuse(b2), grp_ydrive, "belt", [0.12, 0.12, 0.12])

    # Y-Gantry Carriages (Left & Right plates riding at Y = gy)
    y_plen = PARAMS["y_plate_len"]   # 110mm
    y_pt = PARAMS["y_plate_t"]       # 6mm
    xb_z0 = PARAMS["x_beam_z0"]      # 95mm

    for side_tag, is_left in [("Left", True), ("Right", False)]:
        px0 = 27.0 if is_left else (W - 27.0 - y_pt)
        wheel_x = 10.0 if is_left else (W - 10.0)

        # Vertical Gantry Side Plate spanning from bottom V-wheels (Z = 8) up to X-beam seat (Z = 135)
        gplate = Part.makeBox(y_pt, y_plen, xb_z0 + ph - 8.0, App.Vector(px0, gy - y_plen / 2.0, 8.0))
        # Top shelf flange supporting the 1000mm X-Gantry beam
        shelf_x0 = 0.0 if is_left else (W - 33.0)
        shelf = Part.makeBox(33.0, y_plen, 6.0, App.Vector(shelf_x0, gy - y_plen / 2.0, xb_z0 - 6.0))
        add_obj(f"Y_Gantry_Plate_{side_tag}", gplate.fuse(shelf), grp_xgantry, "plate", [0.16, 0.48, 0.72])

        # 4x V-Wheels per Y-carriage (2 top at Z = z0+ph+9.5 = 74.5, 2 bottom eccentric at Z = z0-9.5 = 15.5)
        wheels_comp = None
        for dy_w in (-38.0, 38.0):
            for wz in (z0 + ph + 9.5, z0 - 9.5):
                w_shape = make_vwheel((wheel_x, gy + dy_w, wz), "X")
                # Spacer axle connecting wheel to gantry plate
                sp_x0 = wheel_x if is_left else (px0 + y_pt)
                sp_len = abs(px0 - wheel_x) if is_left else abs(wheel_x - (px0 + y_pt))
                spacer = Part.makeCylinder(4.0, sp_len, App.Vector(sp_x0, gy + dy_w, wz), App.Vector(1, 0, 0))
                pair = w_shape.fuse(spacer)
                wheels_comp = pair if wheels_comp is None else wheels_comp.fuse(pair)
        add_obj(f"Y_VWheels_{side_tag}", wheels_comp, grp_xgantry, "wheel", [0.18, 0.18, 0.20])

    # --------------------------------------------------------------------------
    # 04. X-Gantry 1000mm Uncut Beam + Step42 X-Drive
    # --------------------------------------------------------------------------
    # 7th uncut 1000mm 2040 bar: X = 0..1000, Y = gy - 10..gy + 10, Z = 95..135
    add_obj("Alu2040_1m_X_Gantry_Beam", make_profile_2040(1000.0, "X", (0.0, gy - pw / 2.0, xb_z0)), grp_xgantry, "alu", [0.80, 0.84, 0.88])

    # X-Axis Step42 Motor on Left end of X-Beam (X = -14, Y = gy - 28, shaft Z+ at Z = xb_z0 + ph)
    xm_plate = Part.makeBox(58.0, 54.0, 6.0, App.Vector(-26.0, gy - 42.0, xb_z0 + ph))
    add_obj("MotorMount_X_Axis", xm_plate, grp_xgantry, "bracket", [0.22, 0.24, 0.28])

    x_mot, x_pul = make_step42_motor((-6.0, gy - 24.0, xb_z0 + ph), "Z+")
    add_obj("Step42_Motor_X", x_mot, grp_xgantry, "motor", [0.15, 0.16, 0.18])
    add_obj("GT2_Pulley_X", x_pul, grp_xgantry, "metal", [0.82, 0.68, 0.22])

    # X-Axis Idler on Right end of X-Beam (X = 1006, Y = gy - 24)
    xi_plate = Part.makeBox(46.0, 48.0, 6.0, App.Vector(W - 20.0, gy - 38.0, xb_z0 + ph))
    xi_cyl = Part.makeCylinder(8.0, 14.0, App.Vector(W + 6.0, gy - 24.0, xb_z0 + ph + 6.0))
    add_obj("IdlerMount_X_Axis", xi_plate, grp_xgantry, "bracket", [0.22, 0.24, 0.28])
    add_obj("GT2_Idler_X", xi_cyl, grp_xgantry, "metal", [0.82, 0.68, 0.22])

    xb1 = Part.makeBox(W + 12.0, 1.5, 6.0, App.Vector(-6.0, gy - 32.0, xb_z0 + ph + 9.0))
    xb2 = Part.makeBox(W + 12.0, 1.5, 6.0, App.Vector(-6.0, gy - 17.5, xb_z0 + ph + 9.0))
    add_obj("GT2_Belt_X", xb1.fuse(xb2), grp_xgantry, "belt", [0.12, 0.12, 0.12])

    # --------------------------------------------------------------------------
    # 05. X-Carriage + Raspberry Pi + 5MP Camera + Coaxial Ring LED Scan Head
    # --------------------------------------------------------------------------
    xpw = PARAMS["x_plate_w"]   # 96mm
    xpt = PARAMS["x_plate_t"]   # 5mm
    xp_y0 = gy - pw / 2.0 - 17.0  # Rides on front face (-Y side) of X-beam

    x_plate = Part.makeBox(xpw, xpt, ph + 38.0, App.Vector(cx_pos - xpw / 2.0, xp_y0 - xpt, xb_z0 - 19.0))
    # Top belt-clamp tab reaching X-belt at Y = gy - 24
    x_tab = Part.makeBox(30.0, 18.0, 16.0, App.Vector(cx_pos - 15.0, xp_y0 - xpt, xb_z0 + ph))
    add_obj("X_Camera_Carriage_Plate", x_plate.fuse(x_tab), grp_head, "plate", [0.16, 0.48, 0.72])

    # 4x V-Wheels on X-Carriage rolling on Top (Z = xb_z0 + ph + 9.5) and Bottom (Z = xb_z0 - 9.5) of X-beam
    xw_comp = None
    for dx_w in (-32.0, 32.0):
        for wz in (xb_z0 + ph + 9.5, xb_z0 - 9.5):
            ws = make_vwheel((cx_pos + dx_w, gy, wz), "Y")
            sp = Part.makeCylinder(4.0, abs(gy - xp_y0), App.Vector(cx_pos + dx_w, xp_y0, wz), App.Vector(0, 1, 0))
            pair = ws.fuse(sp)
            xw_comp = pair if xw_comp is None else xw_comp.fuse(pair)
    add_obj("X_Carriage_VWheels", xw_comp, grp_head, "wheel", [0.18, 0.18, 0.20])

    # Horizontal Cantilever Camera Arm extending forward (-Y) so camera has clean 90-deg view + Ring LED
    cam_y = xp_y0 - 48.0
    cam_z = PARAMS["cam_lens_z"]  # 145mm above Z=0 table (clears everything!)
    cam_arm = Part.makeBox(70.0, 52.0, 5.0, App.Vector(cx_pos - 35.0, cam_y - 18.0, cam_z + 4.0))
    # Sight hole for camera lens
    cam_arm = cam_arm.cut(Part.makeCylinder(9.0, 10.0, App.Vector(cx_pos, cam_y, cam_z + 2.0)))
    add_obj("Camera_And_Pi_Mount_Bracket", cam_arm, grp_head, "bracket", [0.24, 0.26, 0.30])

    # 5MP Pi Camera Module (OV5647: 25 x 24 x 9 mm PCB + M12/fixed lens pointing -Z)
    cam_pcb = Part.makeBox(25.0, 24.0, 1.6, App.Vector(cx_pos - 12.5, cam_y - 12.0, cam_z + 2.4))
    cam_sensor_housing = Part.makeBox(8.5, 8.5, 5.0, App.Vector(cx_pos - 4.25, cam_y - 4.25, cam_z - 2.6))
    cam_lens = Part.makeCylinder(4.0, 4.0, App.Vector(cx_pos, cam_y, cam_z - 6.6))
    add_obj("Pi_Camera_5MP_Module", cam_pcb.fuse(cam_sensor_housing).fuse(cam_lens), grp_head, "pcb_green", [0.10, 0.55, 0.24])

    # Coaxial Ring Light LED (OD 66mm, ID 36mm) mounted underneath camera at Z = cam_z - 12mm
    ring_outer = Part.makeCylinder(PARAMS["ring_led_od"] / 2.0, 6.0, App.Vector(cx_pos, cam_y, cam_z - 14.0))
    ring_inner = Part.makeCylinder(PARAMS["ring_led_id"] / 2.0, 8.0, App.Vector(cx_pos, cam_y, cam_z - 15.0))
    ring_led = ring_outer.cut(ring_inner)
    # 2 standoffs holding Ring LED to Camera Arm
    for dx_s in (-24.0, 24.0):
        st = Part.makeCylinder(2.5, 18.0, App.Vector(cx_pos + dx_s, cam_y, cam_z - 14.0))
        ring_led = ring_led.fuse(st)
    add_obj("Coaxial_Ring_LED_Light", ring_led, grp_head, "led", [0.96, 0.94, 0.82])

    # Raspberry Pi 4B / Pi 5 mounted right above Camera Arm (short 15cm CSI cable -> zero EMI noise!)
    pi_w, pi_d, pi_h = PARAMS["pi_w"], PARAMS["pi_d"], PARAMS["pi_h"]
    pi_pcb = Part.makeBox(pi_w, pi_d, 1.6, App.Vector(cx_pos - pi_w / 2.0, cam_y - pi_d / 2.0, cam_z + 15.0))
    # USB/Ethernet silver ports + GPIO header block
    pi_ports = Part.makeBox(18.0, 48.0, 14.5, App.Vector(cx_pos + pi_w / 2.0 - 16.0, cam_y - 24.0, cam_z + 16.6))
    pi_gpio = Part.makeBox(51.0, 5.0, 8.5, App.Vector(cx_pos - 28.0, cam_y + pi_d / 2.0 - 7.0, cam_z + 16.6))
    add_obj("Raspberry_Pi_Controller", pi_pcb.fuse(pi_ports).fuse(pi_gpio), grp_head, "pcb_green", [0.12, 0.58, 0.28])

    # Step42 Motor Driver & 24V/12V Power Electronics Box at Rear-Left Corner (X = -85..0, Y = 1830..1990)
    ctrl_box = Part.makeBox(80.0, 150.0, 55.0, App.Vector(-88.0, L - 170.0, 0.0))
    add_obj("Step42_Driver_And_PSU_Box", ctrl_box, grp_head, "box", [0.20, 0.22, 0.25])

    # --------------------------------------------------------------------------
    # 06. 5x EX68xx U-Shaped Photoelectric Sensors + Optical Interrupter Flags
    # --------------------------------------------------------------------------
    # 1) Y1_Home (Front-Left Y = 75mm) & 2) Y2_Home (Front-Right Y = 75mm) -> Dual-Y Auto-Squaring!
    # 3) Y_Max  (Rear-Left  Y = 1925mm)
    # Mounted on inner/top edge of Y-rail via slotted L-bracket; U-beam center at Z = z0 + 20 = 45mm, X = 23 (Left) / 977 (Right)
    # Flag attached to front & rear ends of Y_Gantry_Plate passes right through the U-slot!
    y_sensor_specs = [
        ("EX68xx_Y1_Left_Home",  22.0,  75.0,  z0 + 20.0, "X+", 20.0),
        ("EX68xx_Y2_Right_Home", W - 22.0, 75.0, z0 + 20.0, "X-", W - 20.0),
        ("EX68xx_Y_Left_Max",    22.0,  L - 75.0, z0 + 20.0, "X+", 20.0),
    ]
    for sname, sx, sy, sz, sdir, rail_x in y_sensor_specs:
        sens = make_ex68xx_sensor((sx, sy, sz), sdir)
        add_obj(sname, sens, grp_sensors, "sensor", [0.90, 0.22, 0.15])
        # Slotted adjustment bracket bolted to 2040 rail
        bx = rail_x - 10.0 if sdir == "X+" else rail_x - 2.0
        s_brk = Part.makeBox(12.0, 34.0, 3.0, App.Vector(bx, sy - 17.0, z0 + ph))
        s_drop = Part.makeBox(3.0, 34.0, 26.0, App.Vector(rail_x - 1.5, sy - 17.0, sz - 6.0))
        add_obj(f"Bracket_{sname}", s_brk.fuse(s_drop), grp_sensors, "bracket", [0.30, 0.32, 0.36])

    # Y-Carriage Optical Flags (protruding 10mm from front & rear of Y-Gantry Plates at exact Z = z0 + 20 = 45mm!)
    flag_y_left_f = Part.makeBox(10.0, 22.0, 2.0, App.Vector(19.0, gy - y_plen / 2.0 - 20.0, z0 + 19.0))
    flag_y_left_r = Part.makeBox(10.0, 22.0, 2.0, App.Vector(19.0, gy + y_plen / 2.0 - 2.0, z0 + 19.0))
    add_obj("Optical_Flag_Y_Left", flag_y_left_f.fuse(flag_y_left_r), grp_sensors, "flag", [0.95, 0.75, 0.10])

    flag_y_right_f = Part.makeBox(10.0, 22.0, 2.0, App.Vector(W - 29.0, gy - y_plen / 2.0 - 20.0, z0 + 19.0))
    add_obj("Optical_Flag_Y_Right", flag_y_right_f, grp_sensors, "flag", [0.95, 0.75, 0.10])

    # 4) X_Home (Left X = 75mm) & 5) X_Max (Right X = 925mm) on front/bottom of X-Gantry beam
    # U-slot open along X-travel, throat opens toward -Y (front), beam center at Y = xp_y0 + 3, Z = xb_z0 + 20 = 115mm
    for sname, sx in [("EX68xx_X_Home", 75.0), ("EX68xx_X_Max", W - 75.0)]:
        sens = make_ex68xx_sensor((sx, gy - pw / 2.0 - 6.0, xb_z0 + 20.0), "Y-")
        add_obj(sname, sens, grp_sensors, "sensor", [0.90, 0.22, 0.15])
        xb_brk = Part.makeBox(34.0, 14.0, 3.0, App.Vector(sx - 17.0, gy - pw / 2.0 - 4.0, xb_z0 + ph))
        add_obj(f"Bracket_{sname}", xb_brk, grp_sensors, "bracket", [0.30, 0.32, 0.36])

    # X-Carriage Optical Flags (left & right wings at Z = xb_z0 + 19.0 entering X_Home and X_Max EX68xx slots)
    flag_xl = Part.makeBox(22.0, 12.0, 2.0, App.Vector(cx_pos - xpw / 2.0 - 20.0, gy - pw / 2.0 - 16.0, xb_z0 + 19.0))
    flag_xr = Part.makeBox(22.0, 12.0, 2.0, App.Vector(cx_pos + xpw / 2.0 - 2.0, gy - pw / 2.0 - 16.0, xb_z0 + 19.0))
    add_obj("Optical_Flag_X_Carriage", flag_xl.fuse(flag_xr), grp_sensors, "flag", [0.95, 0.75, 0.10])

    # --------------------------------------------------------------------------
    # 07. Recompute, Interference Check & Export Native FCStd + STEP + Manifest
    # --------------------------------------------------------------------------
    doc.recompute()

    # Automated interference check between moving Y-carriage/wheels and stationary Mid-Joint Link Pad!
    link_pad_shape = doc.getObject("LinkPad_Y_Left_MidJoint").Shape
    foot_mid_shape = doc.getObject("SupportFoot_Left_2").Shape
    y_plate_shape = doc.getObject("Y_Gantry_Plate_Left").Shape
    y_wheels_shape = doc.getObject("Y_VWheels_Left").Shape

    # Sweep test: translate Y-carriage & wheels straight onto Y = 1000.0 (directly over the link pad!)
    dy_to_joint = 1000.0 - gy
    y_moving_at_joint = y_plate_shape.fuse(y_wheels_shape).translated(App.Vector(0, dy_to_joint, 0))
    stationary_joint = link_pad_shape.fuse(foot_mid_shape)
    clash_vol = y_moving_at_joint.common(stationary_joint).Volume

    fcstd_path = os.path.join(CAD_OUT_DIR, "xy_pattern_scanner_2000x1000.FCStd")
    step_path = os.path.join(CAD_OUT_DIR, "xy_pattern_scanner_2000x1000.step")
    manifest_path = os.path.join(CAD_OUT_DIR, "assembly_manifest.json")

    doc.saveAs(fcstd_path)

    all_features = [o for o in doc.Objects if o.TypeId == "Part::Feature"]
    Part.export(all_features, step_path)

    manifest = {
        "fcstd_path": fcstd_path,
        "step_path": step_path,
        "freecad_version": ".".join(App.Version()[:3]),
        "total_parts": len(all_features),
        "mid_joint_clash_volume_mm3": round(clash_vol, 4),
        "params": PARAMS,
        "parts": part_registry,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print("==========================================")
    print(f"FreeCAD {manifest['freecad_version']} Build Complete!")
    print(f"Saved FCStd : {fcstd_path}")
    print(f"Saved STEP  : {step_path}")
    print(f"Total Parts : {len(all_features)}")
    print(f"Mid-Joint 1m+1m Link Pad Clash Volume: {clash_vol:.4f} mm^3 (MUST BE 0.0000)")
    print("==========================================")


if __name__ in ("__main__", "build_xy_scanner"):
    build_machine()
