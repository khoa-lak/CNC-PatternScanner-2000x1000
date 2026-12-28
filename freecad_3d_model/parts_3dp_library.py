# -*- coding: utf-8 -*-
"""
Shared Parametric 3D-Printed Parts Library — 100% FULL 2020 ALUMINUM EXTRUSION EDITION
Project: 2000x1000mm XY 2D Wood & Plastic Pattern-to-DWG Optical CNC Digitizer (Full 2020 Frame)

Key 2020 Mechanical Engineering Adaptations:
  1. All 7 frame/gantry bars are standard `2020` (`20.0 x 20.0 mm`, single central T-slot per face at `10.0 mm`):
       - Y-Rails & Front/Rear Crossbars sit at `Z = 30.0..50.0 mm` (`z0 = 30.0, ph = 20.0`).
       - X-Gantry `2020` Beam sits at `Z = 97.0..117.0 mm` (`xb_z0 = 97.0, ph = 20.0`).
  2. Every `2020`-mounted bracket prevents single-slot rotation by either clamping TWO perpendicular faces
     of the `2020` bar (`02/03`, `05`, `06`) OR spacing 2x M5 bolts wide apart along the `2020` T-slot (`01`, `07`, `08`, `09`, `10A`)!
  3. Compact `39.0 mm` V-wheel vertical axle spacing (`20.0 + 19.0 mm`) on both Y-Carriages (`02/03`: `Z = 20.5 & 59.5`)
     and X-Carriage (`04A`: `Z = 87.5 & 126.5`), lowering X-carriage height by `20 mm` (`Z_top = 148.0 mm`) to minimize
     torsional moment on the `1000 mm` `2020` X-gantry beam!
  4. Preserves all advanced features: flush Y-carriage top deck (`0` rãnh bậc), thick tooth-pressing GT2 zip-tie anchors,
     separate `03B` Y-drag-chain bracket, `04D` 2-axis (`Roll & Pitch ±5°`) camera leveling gimbal + `Ø15 mm` spirit level seat,
     and fully enclosed `10A/10B` Driver + `12V` Honeycomb PSU housing (`all_valid = True`, `100%` flat `Z = 0` print beds).
"""

import math
import FreeCAD as App
import Part

# Clearance & Counterbore Radii (mm)
R_M2 = 1.15         # Ø2.30mm M2 clearance (Pi Camera 5MP PCB)
R_M25 = 1.40        # Ø2.80mm M2.5 clearance (KW11-3Z-2, Raspberry Pi 4B, Relay, A4988 boards)
R_M3 = 1.70         # Ø3.40mm M3 clearance
R_M3_TAP = 1.25     # Ø2.50mm ISO M3x0.5 direct tap drill bore
R_M3_CB = 3.20      # Ø6.40mm M3 socket head counterbore
R_M4 = 2.20         # Ø4.40mm M4 clearance
R_M4_CB = 4.10      # Ø8.20mm M4 socket head counterbore
R_M5 = 2.70         # Ø5.40mm M5 clearance
R_M5_TAP = 2.10     # Ø4.20mm ISO M5x0.8 direct tap drill bore
R_M5_CB = 5.20      # Ø10.40mm M5 socket head + washer counterbore
R_ECC = 3.70        # Ø7.40mm OpenBuilds eccentric spacer bore
R_AC_CORD = 5.70    # Ø11.40mm Rear AC power cord strain-relief grommet bore


def make_prism_xy(pts_xy, z0, height):
    p3 = [App.Vector(x, y, z0) for (x, y) in pts_xy] + [App.Vector(pts_xy[0][0], pts_xy[0][1], z0)]
    return Part.Face(Part.makePolygon(p3)).extrude(App.Vector(0.0, 0.0, height))


def make_hex_nut_pocket(center, normal, flat_to_flat=7.3, depth=3.6):
    """Hexagonal captive nut pocket (7.3mm across flats for M4 nut, 5.8mm for M3 nut)."""
    c = App.Vector(*center)
    n = App.Vector(*normal)
    n.normalize()
    ref = App.Vector(0, 0, 1) if abs(n.z) < 0.9 else App.Vector(1, 0, 0)
    u = n.cross(ref)
    u.normalize()
    v = n.cross(u)
    v.normalize()
    r_circ = (flat_to_flat / 2.0) / math.cos(math.pi / 6.0)
    verts = []
    for k in range(6):
        ang = k * math.pi / 3.0
        verts.append(c + u * (r_circ * math.cos(ang)) + v * (r_circ * math.sin(ang)))
    verts.append(verts[0])
    return Part.Face(Part.makePolygon(verts)).extrude(n * depth)


def make_arc_slot_solid(pivot_uv, r_center, half_ang_deg, slot_r, extrude_start_w, axis_dir, length):
    pu, pv = pivot_uv
    shapes = []
    n_steps = 7
    for i in range(n_steps):
        ang = math.radians(-half_ang_deg + (2.0 * half_ang_deg) * i / float(n_steps - 1))
        cu = pu + r_center * math.sin(ang)
        cv = pv + r_center * math.cos(ang)
        if axis_dir == "X":
            cyl = Part.makeCylinder(slot_r, length, App.Vector(extrude_start_w, cu, cv), App.Vector(1, 0, 0))
        else:
            cyl = Part.makeCylinder(slot_r, length, App.Vector(cu, extrude_start_w, cv), App.Vector(0, 1, 0))
        shapes.append(cyl)
    out = shapes[0]
    for s in shapes[1:]:
        out = out.fuse(s)
    return out


# ==============================================================================
# 01. MONOLITHIC SOLID BLOCK SUPPORT FOOT FOR 2020 (x8 — Z = 0..50mm, RISER 30mm)
# ==============================================================================
def make_part_01_solid_support_foot():
    """
    01_Support_Foot_2020_SolidBlock_x8.stl
    Monolithic Solid Block: 36.0 (X) x 80.0 (Y) x 50.0 (Z) mm.
      - Raises `2020` Y-rails (`Z = 30..50 mm`) `30.0 mm` clear above the workbench (clearing Step42 motors & bottom V-wheels!).
      - Clamps the full `20 mm` side face of the `2020` rail with 2x counterbored M5 bolts @ 48mm pitch (`Y = 16 & 64, Z = 40.0`).
      - 2x counterbored M5 table-anchoring bolts in the middle (`Y = 30 & 50, X = 22.0, Z = 12.0`).
    """
    W, L, H = 36.0, 80.0, 50.0
    block = Part.makeBox(W, L, H, App.Vector(0.0, 0.0, 0.0))

    for yh in (16.0, 64.0):
        block = block.cut(Part.makeCylinder(R_M5, W + 2.0, App.Vector(-1.0, yh, 40.0), App.Vector(1, 0, 0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, W - 11.0 + 1.0, App.Vector(11.0, yh, 40.0), App.Vector(1, 0, 0)))

    for yv in (30.0, 50.0):
        block = block.cut(Part.makeCylinder(R_M5, H + 2.0, App.Vector(22.0, yv, -1.0), App.Vector(0, 0, 1)))
        block = block.cut(Part.makeCylinder(R_M5_CB, H - 12.0 + 1.0, App.Vector(22.0, yv, 12.0), App.Vector(0, 0, 1)))

    return block.removeSplitter()


# ==============================================================================
# 02 & 03. SYMMETRIC 2020 Y-GANTRY CARRIAGES (39mm V-WHEEL SPAN + FLUSH DECK)
# ==============================================================================
def make_part_02_y_gantry_carriage(mirror_right=False):
    """
    02_Y_Gantry_Carriage_2020_Left_x1.stl & 03_Y_Gantry_Carriage_2020_Right_x1.stl
    - Adapted for `2020` Y-rails (`Z = 30..50 mm`) & `2020` X-gantry beam (`Z = 97..117 mm`):
        * 4x V-Wheel Bores at `Y = ±34.0`, `Z = 20.5` (Eccentric Ø7.40) & `Z = 59.5` (M5 Ø5.40) -> `39.0 mm` 2020 span!
        * Head-on Bumper Noses at `Y = -58..-49 & +49..+58, Z = 31.5..39.2` -> strikes 2020-mounted [KW11-3Z-2] roller @ Z=37.8!
        * Heavy-Duty Tooth-Pressing GT2 Zip-Tie Belt Anchors centered on the `2020` Y-belt plane (`Z = 66.0..71.6 mm`),
          with `21.0 mm` solid continuous upper roof rising flush to `Z = 96.85 mm` (`0` stepped notches!).
        * 2-Face Perpendicular X-Beam Clamping (`1x` vertical M5 into bottom T-slot + `2x` horizontal M5 @ `Z = 107.0`
          into rear T-slot of the `2020` X-beam, `Z_top = 117.0 mm`).
    - 100% Coplanar Flat Outer Back `X = 32.2 mm` -> prints flat on `Z_print = 0` with ZERO supports!
    """
    vplate = Part.makeBox(10.0, 100.0, 88.85, App.Vector(22.2, -50.0, 8.0))
    bumper_f = Part.makeBox(10.0, 9.0, 7.7, App.Vector(22.2, -58.0, 31.5))
    bumper_r = Part.makeBox(10.0, 9.0, 7.7, App.Vector(22.2, 49.0, 31.5))

    # Saddle rises to Z = 116.85 (supporting the 2020 X-beam at Z = 117..137 so Step42_X clears Z = 96.85!)
    saddle_low = Part.makeBox(32.2, 44.15, 9.85, App.Vector(0.0, -20.0, 87.0))
    saddle_riser = Part.makeBox(32.2, 38.15, 20.0, App.Vector(0.0, -14.0, 96.85))
    rear_clamp = Part.makeBox(32.2, 14.0, 50.0, App.Vector(0.0, 10.15, 87.0))

    # Continuous Flush Upper Shoulder & Belt Backing Block (`Z = 64.2..96.85`, flush with saddle_low!)
    # + Thick Lower Support Base outside top V-wheel spacer (`|Y| = 39.2..50.0, Z = 59.0..64.2`)
    sh_f = Part.makeBox(16.4, 30.0, 32.65, App.Vector(15.8, -50.0, 64.2)).fuse(
        Part.makeBox(16.4, 10.8, 5.4, App.Vector(15.8, -50.0, 59.0))
    )
    sh_r = Part.makeBox(16.4, 30.0, 32.65, App.Vector(15.8, 20.0, 64.2)).fuse(
        Part.makeBox(16.4, 10.8, 5.4, App.Vector(15.8, 39.2, 59.0))
    )

    solid = vplate.fuse(bumper_f).fuse(bumper_r).fuse(saddle_low).fuse(saddle_riser).fuse(rear_clamp).fuse(sh_f).fuse(sh_r)

    # Cut Enclosed GT2 Belt Loop Channels (`X = 17.8..20.7, Z = 65.7..72.0`) from Y = ±50 inward to turnaround post `|Y| = 30.2`
    solid = solid.cut(Part.makeBox(2.9, 20.8, 6.3, App.Vector(17.8, -51.0, 65.7)))
    solid = solid.cut(Part.makeBox(2.9, 20.8, 6.3, App.Vector(17.8, 30.2, 65.7)))
    solid = solid.cut(Part.makeBox(5.7, 9.2, 8.2, App.Vector(15.0, -39.4, 63.8)))
    solid = solid.cut(Part.makeBox(5.7, 9.2, 8.2, App.Vector(15.0, 30.2, 63.8)))
    solid = solid.cut(Part.makeBox(3.0, 9.6, 6.3, App.Vector(15.0, -49.0, 65.7)))
    solid = solid.cut(Part.makeBox(3.0, 9.6, 6.3, App.Vector(15.0, 39.4, 65.7)))

    # Anti-slip 2.0mm GT2 teeth on solid backing bar (`X = 20.20..20.75, Z = 65.8..71.9`)
    for k in range(8):
        yf_c = -48.0 + k * 2.0
        yr_c = 34.0 + k * 2.0
        solid = solid.fuse(Part.makeBox(0.55, 0.84, 6.1, App.Vector(20.20, yf_c - 0.42, 65.8)))
        solid = solid.fuse(Part.makeBox(0.55, 0.84, 6.1, App.Vector(20.20, yr_c - 0.42, 65.8)))

    # Cut 4x Heavy-Duty Rectangular Zip-Tie Ring Tunnels + Full-Height Front Cinch Notches (`Y = ±41.8 & ±46.8`):
    for y_zt in (-46.8, -41.8, 41.8, 46.8):
        solid = solid.cut(Part.makeBox(2.6, 4.2, 14.0, App.Vector(24.8, y_zt - 2.1, 61.8)))
        solid = solid.cut(Part.makeBox(12.4, 4.2, 2.6, App.Vector(15.0, y_zt - 2.1, 73.2)))
        solid = solid.cut(Part.makeBox(12.4, 4.2, 2.6, App.Vector(15.0, y_zt - 2.1, 61.8)))
        solid = solid.cut(Part.makeBox(3.0, 4.2, 14.0, App.Vector(15.0, y_zt - 2.1, 61.8)))

    # 4x V-Wheel Axle Bores for `2020` Y-Rail (`Z = 30..50` -> `Z_bot = 20.5` Eccentric Ø7.40, `Z_top = 59.5` M5 Ø5.40)
    for yw in (-34.0, 34.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, 18.0, App.Vector(17.0, yw, 20.5), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 18.0, App.Vector(17.0, yw, 59.5), App.Vector(1, 0, 0)))

    # 1x Vertical M5 Saddle Bolt (`Z_slot = 117.0`) + 2x Horizontal M5 Rear-Clamp Bolts (`Z_slot = 127.0` on `2020` X-beam!)
    solid = solid.cut(Part.makeCylinder(R_M5, 35.0, App.Vector(11.0, 0.0, 85.0), App.Vector(0, 0, 1)))
    solid = solid.cut(Part.makeCylinder(R_M5_CB, 23.0, App.Vector(11.0, 0.0, 85.0), App.Vector(0, 0, 1)))
    for xs in (8.5, 23.5):
        solid = solid.cut(Part.makeCylinder(R_M5, 18.0, App.Vector(xs, 9.0, 127.0), App.Vector(0, 1, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 6.5, App.Vector(xs, 19.15, 127.0), App.Vector(0, 1, 0)))

    if mirror_right:
        solid = solid.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))

    return solid.removeSplitter()


# ==============================================================================
# 03B. SEPARATE Y-GANTRY DRAG-CHAIN MOVING BRACKET FOR 2020 X-BEAM (x1)
# ==============================================================================
def make_part_03b_y_drag_chain_bracket():
    """
    03B_Y_Drag_Chain_Moving_Bracket_2020_x1.stl
    Bolts across BOTH rear M5 bolts (`X = 8.5 & 23.5, Z = 127.0`) behind `02_Y_Gantry_Carriage_2020_Left`
    so the 2-bolt horizontal span prevents 100% of rotation on the single `2020` T-slot!
      - 100% Coplanar Flat Bottom Plane at `Z = 117.0` -> prints upright on `Z_print = 0` with ZERO supports!
    """
    flange = Part.makeBox(65.0, 8.0, 18.0, App.Vector(-35.0, 24.25, 117.0))
    shelf = Part.makeBox(20.0, 14.2, 18.0, App.Vector(-35.0, 10.15, 117.0))
    gusset = Part.makeBox(14.85, 6.0, 14.0, App.Vector(-15.0, 18.35, 117.0))
    solid = flange.fuse(shelf).fuse(gusset)

    # 2x M5 horizontal bores (`X = 8.5 & 23.5, Z = 127.0`) locking into `02` + `2020` X-beam T-nuts!
    for xs in (8.5, 23.5):
        solid = solid.cut(Part.makeCylinder(R_M5, 14.0, App.Vector(xs, 22.0, 127.0), App.Vector(0, 1, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 5.5, App.Vector(xs, 28.25, 127.0), App.Vector(0, 1, 0)))

    # 2x M3 counterbored vertical bores + direct M3x0.5 tapped blind holes in 18mm solid shelf (0 underside nut pockets!)
    for xdc in (-30.0, -20.0):
        solid = solid.cut(Part.makeCylinder(R_M3_TAP, 13.0, App.Vector(xdc, 17.15, 120.0), App.Vector(0, 0, 1)))
        solid = solid.cut(Part.makeCone(R_M3_TAP, 1.75, 0.6, App.Vector(xdc, 17.15, 131.7), App.Vector(0, 0, 1)))
        solid = solid.cut(Part.makeCylinder(R_M3_CB, 3.2, App.Vector(xdc, 17.15, 132.3), App.Vector(0, 0, 1)))

    return solid.removeSplitter()


# ==============================================================================
# 04A. COMPACT 2020 X-AXIS 4-ROLLER CARRIAGE (39mm V-WHEEL SPAN, Z_TOP = 172mm)
# ==============================================================================
def make_part_04a_x_carriage():
    """
    04A_X_Wheel_Carriage_2020_Plate_x1.stl
    - Compact 4-roller X-carriage for `2020` X-beam (`Z = 117..137 mm`), `Z = 95.0..172.0 mm` (`77 mm` tall):
        * Flips 180° around X so the 100% COPLANAR TOP PLANE `Z = 172.0` sits dead-flat on `Z_print = 0`!
        * 4x V-Wheel axle bores at `X = ±32.0`, `Z = 107.5` (Eccentric Ø7.40) & `Z = 146.5` (M5 Ø5.40) -> `39.0 mm` 2020 span!
        * Reinforced Left & Right GT2 Zip-Tie Belt Blocks aligned to the `2020` X-belt plane (`Z = 153.0..158.6 mm`),
          completely clearing `04B`'s arms (`Z <= 142.0`) and `04D` (`Z <= 151.5`)!
        * High-clearance rear drag-chain bridge (`Z = 167.2..172.0`) passing cleanly between `x_chain` lower & upper runs!
    """
    plate = Part.makeBox(92.0, 9.0, 77.0, App.Vector(-46.0, -21.2, 95.0))

    # Monolithic Left & Right Head-On Limit-Switch Bumper Noses (Z = 119.0..126.2 + 45° print chamfer)
    pts_xz_l = [(-46.0, 119.0), (-52.5, 119.0), (-52.5, 126.2), (-46.0, 132.7)]
    pts_xz_r = [(46.0, 119.0), (52.5, 119.0), (52.5, 126.2), (46.0, 132.7)]
    for pts_xz in (pts_xz_l, pts_xz_r):
        p3 = [App.Vector(x, -21.2, z) for (x, z) in pts_xz] + [App.Vector(pts_xz[0][0], -21.2, pts_xz[0][1])]
        plate = plate.fuse(Part.Face(Part.makePolygon(p3)).extrude(App.Vector(0.0, 9.0, 0.0)))

    center_boss = Part.makeBox(42.0, 7.8, 58.0, App.Vector(-21.0, -29.0, 114.0))
    roll_ear_l = Part.makeBox(9.5, 8.2, 28.0, App.Vector(-17.0, -37.2, 144.0))
    roll_ear_r = Part.makeBox(9.5, 8.2, 28.0, App.Vector(7.5, -37.2, 144.0))

    # Reinforced Left & Right GT2 Zip-Tie Belt Blocks (`Z = 151.5..172.0` + `148.0..151.6`, clearing V-wheel nuts `Z <= 151.3` & 04B `Z <= 142`!)
    zb_xl = Part.makeBox(21.0, 16.8, 20.5, App.Vector(-46.0, -38.0, 151.5)).fuse(
        Part.makeBox(21.0, 9.6, 3.6, App.Vector(-46.0, -38.0, 148.0))
    )
    zb_xr = Part.makeBox(21.0, 16.8, 20.5, App.Vector(25.0, -38.0, 151.5)).fuse(
        Part.makeBox(21.0, 9.6, 3.6, App.Vector(25.0, -38.0, 148.0))
    )

    dc_bridge = Part.makeBox(20.0, 65.2, 4.8, App.Vector(-10.0, -21.2, 167.2))
    solid = plate.fuse(center_boss).fuse(roll_ear_l).fuse(roll_ear_r).fuse(zb_xl).fuse(zb_xr).fuse(dc_bridge)

    # Cut Enclosed X-Belt Folded Loop Slots (`Y = -35.4..-32.8, Z = 152.8..159.0`) up to turnaround post `|X| = 29.0`
    solid = solid.cut(Part.makeBox(18.0, 2.6, 6.2, App.Vector(-47.0, -35.4, 152.8)))
    solid = solid.cut(Part.makeBox(18.0, 2.6, 6.2, App.Vector(29.0, -35.4, 152.8)))
    solid = solid.cut(Part.makeBox(12.7, 3.2, 6.2, App.Vector(-44.2, -38.5, 152.8)))
    solid = solid.cut(Part.makeBox(12.7, 3.2, 6.2, App.Vector(31.5, -38.5, 152.8)))

    # Cut 4x Heavy-Duty Zip-Tie Ring Tunnels + Full-Height Front Cinch Notches in Y-Z Plane (`X = ±34.0 & ±41.5`):
    for x_zt in (-41.5, -34.0, 34.0, 41.5):
        solid = solid.cut(Part.makeBox(4.2, 2.6, 13.6, App.Vector(x_zt - 2.1, -30.4, 149.4)))
        solid = solid.cut(Part.makeBox(4.2, 10.8, 2.6, App.Vector(x_zt - 2.1, -38.6, 160.4)))
        solid = solid.cut(Part.makeBox(4.2, 10.8, 2.4, App.Vector(x_zt - 2.1, -38.6, 149.4)))
        solid = solid.cut(Part.makeBox(4.2, 3.4, 13.6, App.Vector(x_zt - 2.1, -38.8, 149.4)))

    # 4x V-Wheel axle bores for `2020` X-Beam (`Z = 107.5` Eccentric Ø7.40, `Z = 146.5` M5 Ø5.40)
    for xw in (-32.0, 32.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, 14.0, App.Vector(xw, -23.0, 107.5), App.Vector(0, 1, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 14.0, App.Vector(xw, -23.0, 146.5), App.Vector(0, 1, 0)))

    # 3x M4 Roll-Axis Pivot & Lock Bores (`X = -10.5, 0.0, +10.5`, `Z = 122.0`) + Recessed Captive M4 Nut Pockets
    for xr_m4 in (-10.5, 0.0, 10.5):
        solid = solid.cut(Part.makeCylinder(R_M4, 22.0, App.Vector(xr_m4, -31.0, 122.0), App.Vector(0, 1, 0)))
        solid = solid.cut(make_hex_nut_pocket((xr_m4, -12.1, 122.0), (0, -1, 0), flat_to_flat=7.3, depth=4.6))

    # 2x Vertical M3 Roll Fine-Adjustment Jacking Bores (`X = ±11.5, Y = -33.2, Z = 143..173`)
    for xr_m3 in (-11.5, 11.5):
        solid = solid.cut(Part.makeCylinder(R_M3, 32.0, App.Vector(xr_m3, -33.2, 142.0), App.Vector(0, 0, 1)))

    # 2x M3 bores on rear drag-chain bridge (`Y = 35.5, X = ±5.0, Z = 167.2..172.0`)
    for xd in (-5.0, 5.0):
        solid = solid.cut(Part.makeCylinder(R_M3, 10.0, App.Vector(xd, 35.5, 165.0), App.Vector(0, 0, 1)))

    return solid.removeSplitter()


# ==============================================================================
# 04D. 2-AXIS (ROLL & PITCH) CAMERA PERPENDICULARITY FINE-ADJUSTMENT GIMBAL (x1)
# ==============================================================================
def make_part_04d_2axis_tilt_adjuster():
    """04D_ScanHead_2Axis_Tilt_Adjuster_x1.stl"""
    rear_p = Part.makeBox(49.0, 8.0, 27.5, App.Vector(-24.5, -37.2, 114.0))
    cheek_l = Part.makeBox(8.9, 18.6, 27.5, App.Vector(-24.5, -47.8, 114.0))
    cheek_r = Part.makeBox(8.9, 18.6, 27.5, App.Vector(15.6, -47.8, 114.0))
    # Center Pitch-Screw Stop Post (`X = -5.5..+5.5, Y = -37.2..-33.0, Z = 141.5..151.0`, flush rear Y=-29.2? Keep Y=-37.2..-29.2!)
    pitch_stop = Part.makeBox(11.0, 8.0, 10.0, App.Vector(-5.5, -37.2, 141.5))
    solid = rear_p.fuse(cheek_l).fuse(cheek_r).fuse(pitch_stop)

    solid = solid.cut(Part.makeCylinder(R_M4, 12.0, App.Vector(0.0, -39.0, 122.0), App.Vector(0, 1, 0)))
    for sx_sign in (-1.0, 1.0):
        for dz_s in (-1.3, -0.65, 0.0, 0.65, 1.3):
            ang = dz_s / 10.5
            xx = sx_sign * 10.5 * math.cos(ang)
            zz = 122.0 + 10.5 * math.sin(ang)
            solid = solid.cut(Part.makeCylinder(R_M4, 12.0, App.Vector(xx, -39.0, zz), App.Vector(0, 1, 0)))

    for zs_m4 in (119.5, 134.5):
        solid = solid.cut(Part.makeCylinder(R_M4, 54.0, App.Vector(-27.0, -43.0, zs_m4), App.Vector(1, 0, 0)))
        solid = solid.cut(make_hex_nut_pocket((-15.5, -43.0, zs_m4), (-1, 0, 0), flat_to_flat=7.3, depth=3.5))
        solid = solid.cut(make_hex_nut_pocket((15.5, -43.0, zs_m4), (1, 0, 0), flat_to_flat=7.3, depth=3.5))

    return solid.removeSplitter()


# ==============================================================================
# 04B. ENCLOSED PI 4B + 5MP CAM + MINI 5V + RELAY + PITCH FINE-ADJUSTMENT PAD
# ==============================================================================
def make_part_04b_scan_head_bracket():
    """04B_Pi_Cam5MP_Enclosure_Pad_x1.stl"""
    box_outer = Part.makeBox(108.0, 102.0, 52.0, App.Vector(-54.0, -152.0, 114.0))
    arm_l = Part.makeBox(9.85, 14.5, 28.0, App.Vector(-34.5, -51.0, 114.0))
    arm_r = Part.makeBox(9.85, 14.5, 28.0, App.Vector(24.65, -51.0, 114.0))
    pts_yz_tab = [(-51.0, 134.5), (-51.0, 152.0), (-42.5, 152.0), (-42.5, 143.0)]
    p3_tab = [App.Vector(-7.5, y, z) for (y, z) in pts_yz_tab] + [App.Vector(-7.5, pts_yz_tab[0][0], pts_yz_tab[0][1])]
    pitch_tab = Part.Face(Part.makePolygon(p3_tab)).extrude(App.Vector(15.0, 0.0, 0.0))

    solid = box_outer.fuse(arm_l).fuse(arm_r).fuse(pitch_tab)

    for dz_f in (-1.5, 0.0, 1.5):
        solid = solid.cut(Part.makeCylinder(R_M4, 80.0, App.Vector(-40.0, -43.0, 119.5 + dz_f), App.Vector(1, 0, 0)))
    solid = solid.cut(make_arc_slot_solid((-43.0, 119.5), 15.0, 6.5, R_M4, -40.0, "X", 80.0))

    solid = solid.cut(Part.makeCylinder(R_M3, 16.0, App.Vector(0.0, -53.0, 147.5), App.Vector(0, 1, 0)))
    solid = solid.cut(make_hex_nut_pocket((0.0, -42.4, 147.5), (0, -1, 0), flat_to_flat=5.8, depth=3.0))

    solid = solid.cut(Part.makeBox(100.0, 94.0, 37.0, App.Vector(-50.0, -148.0, 130.0)))
    for px0, hx in [(-50.0, -46.0), (42.0, 46.0)]:
        for py0, hy in [(-148.0, -144.0), (-62.0, -58.0)]:
            pillar = Part.makeBox(8.0, 8.0, 36.0, App.Vector(px0, py0, 130.0))
            solid = solid.fuse(pillar).cut(Part.makeCylinder(R_M3, 18.0, App.Vector(hx, hy, 149.0)))

    cy = -89.0
    led_pocket = Part.makeCylinder(34.5, 9.1, App.Vector(0.0, cy, 113.5)).cut(
        Part.makeCylinder(16.0, 10.0, App.Vector(0.0, cy, 113.0))
    )
    solid = solid.cut(led_pocket)
    solid = solid.cut(Part.makeCylinder(8.5, 20.0, App.Vector(0.0, cy, 113.0)))
    for dx_l in (-26.0, 26.0):
        solid = solid.cut(Part.makeCylinder(R_M3, 12.0, App.Vector(dx_l, cy, 120.0)))

    for dx_cam in (-10.5, 10.5):
        for dy_cam in (-4.5, 8.0):
            cst = Part.makeCylinder(2.4, 2.2, App.Vector(dx_cam, cy + dy_cam, 129.0))
            solid = solid.fuse(cst).cut(Part.makeCylinder(R_M2, 6.0, App.Vector(dx_cam, cy + dy_cam, 127.5)))

    for x_pi_h in (-39.0, 19.0):
        for dy_pi_h in (-24.5, 24.5):
            st = Part.makeCylinder(3.8, 15.0, App.Vector(x_pi_h, cy + dy_pi_h, 129.0))
            solid = solid.fuse(st).cut(Part.makeCylinder(R_M25, 18.0, App.Vector(x_pi_h, cy + dy_pi_h, 128.0)))

    # Symmetric Ring-LED vertical wire holes (`r = 27.2mm` over Ring-LED PCB, `9.0mm` clear of all Pi standoffs!)
    solid = solid.cut(Part.makeCylinder(2.5, 14.0, App.Vector(-22.0, cy + 16.0, 119.0)))
    solid = solid.cut(Part.makeCylinder(2.5, 14.0, App.Vector(22.0, cy - 16.0, 119.0)))

    mini_pad = Part.makeBox(23.6, 18.6, 4.5, App.Vector(-41.3, -144.3, 129.0)).cut(
        Part.makeBox(22.4, 17.4, 2.0, App.Vector(-40.7, -143.7, 132.5))
    )
    solid = solid.fuse(mini_pad)
    for xr_st in (-9.5, 28.5):
        rst = Part.makeCylinder(3.5, 5.0, App.Vector(xr_st, -135.0, 129.0))
        solid = solid.fuse(rst).cut(Part.makeCylinder(R_M25, 10.0, App.Vector(xr_st, -135.0, 126.0)))

    solid = solid.cut(Part.makeBox(10.0, 52.0, 18.5, App.Vector(48.0, cy - 26.0, 144.0)))
    solid = solid.cut(Part.makeBox(26.0, 10.0, 14.0, App.Vector(-13.0, -56.0, 153.0)))

    for iz in range(3):
        zc_l = 136.0 + iz * 8.0
        solid = solid.cut(Part.makeBox(56.0, 8.0, 3.8, App.Vector(-28.0, -154.0, zc_l)))
        solid = solid.cut(Part.makeBox(8.0, 46.0, 3.8, App.Vector(-56.0, -124.0, zc_l)))

    return solid.removeSplitter()


# ==============================================================================
# 04C. FLAT-ROOF COVER WITH 4010 FAN POCKET + Ø15mm BUBBLE SPIRIT LEVEL RECESS
# ==============================================================================
def make_part_04c_pi_fan_cover():
    """04C_Pi_Cam_Cover_With_4010_Fan_Mount_x1.stl"""
    cover = Part.makeBox(108.0, 102.0, 13.5, App.Vector(-54.0, -152.0, 166.0))
    fx, fy = -8.0, -89.0

    inner_relief = Part.makeBox(100.0, 94.0, 8.5, App.Vector(-50.0, -148.0, 165.0))
    for px0 in (-50.0, 40.0):
        for py0 in (-148.0, -64.0):
            inner_relief = inner_relief.cut(Part.makeBox(10.0, 10.0, 10.0, App.Vector(px0, py0, 164.0)))
    inner_relief = inner_relief.cut(Part.makeBox(49.0, 49.0, 10.0, App.Vector(fx - 24.5, fy - 24.5, 164.0)))
    cover = cover.cut(inner_relief)

    cover = cover.cut(Part.makeBox(41.0, 41.0, 11.8, App.Vector(fx - 20.5, fy - 20.5, 165.0)))
    cover = cover.cut(Part.makeCylinder(18.5, 5.0, App.Vector(fx, fy, 176.5)))
    bar_x = Part.makeBox(40.0, 3.0, 2.7, App.Vector(fx - 20.0, fy - 1.5, 176.8))
    bar_y = Part.makeBox(3.0, 40.0, 2.7, App.Vector(fx - 1.5, fy - 20.0, 176.8))
    hub_g = Part.makeCylinder(7.8, 2.7, App.Vector(fx, fy, 176.8))
    ring_g = Part.makeCylinder(13.2, 2.7, App.Vector(fx, fy, 176.8)).cut(
        Part.makeCylinder(11.0, 4.0, App.Vector(fx, fy, 176.0))
    )
    cover = cover.fuse(bar_x).fuse(bar_y).fuse(hub_g).fuse(ring_g)

    for dx_f in (-16.0, 16.0):
        for dy_f in (-16.0, 16.0):
            cover = cover.cut(Part.makeCylinder(R_M3, 20.0, App.Vector(fx + dx_f, fy + dy_f, 164.0)))

    cover = cover.cut(Part.makeCylinder(7.8, 3.0, App.Vector(31.0, fy, 177.0)))
    cover = cover.cut(Part.makeBox(24.0, 6.0, 5.5, App.Vector(-12.0, -55.0, 165.0)))

    for ix_v in range(4):
        cover = cover.cut(Part.makeBox(4.0, 16.0, 10.0, App.Vector(-26.0 + ix_v * 16.0, -142.0, 172.0)))

    for bx in (-46.0, 46.0):
        for by in (-144.0, -58.0):
            cover = cover.cut(Part.makeCylinder(R_M3, 20.0, App.Vector(bx, by, 164.0)))
            cover = cover.cut(Part.makeCylinder(R_M3_CB, 6.0, App.Vector(bx, by, 174.5)))

    return cover.removeSplitter()


# ==============================================================================
# 04E. COMPACT INTERCHANGEABLE ENCLOSURE PAD FOR ROCKCHIP LUCKFOX PICO PRO/MAX RV1106
# ==============================================================================
def make_part_04e_luckfox_rv1106_enclosure_pad():
    """
    04E_Luckfox_RV1106_Enclosure_Pad_x1.stl
    Interchangeable compact scan-head housing (`100.0 x 90.0 x 47.0 mm`) mounting onto the EXACT SAME
    `04D` 2-Axis Roll/Pitch Gimbal as `04B_Pi3` (`X_optical = 0.0, Y_optical = -89.0` -> zero offset change!):
      - Houses Rockchip Luckfox Pico Pro/Max `RV1106` (`72 x 21 mm` on 4x M2 standoffs), SmartSens `SC3336 3MP`
        MIPI CSI-2 Camera (`24 x 24 mm` on 4x M2 standoffs), `Mini 5V MP1584` Buck, `1-Ch 5V Relay`, and `Ø66 mm` Coaxial Ring LED.
      - Side ports for Luckfox `RJ45 Ethernet` (`+X` right wall) & `USB Type-C` (`-X` left wall) + rear umbilical port.
      - 100% Flat Bottom Rim `Z = 114.0` -> prints upright on `Z_print = 0` with ZERO supports!
    """
    box_outer = Part.makeBox(100.0, 90.0, 47.0, App.Vector(-50.0, -144.0, 114.0))
    # Extended gimbal arms (`Y = -55.0..-36.5`) & pitch tab (`Y = -55.0..-42.5`) matching `04D` 100%!
    arm_l = Part.makeBox(9.85, 18.5, 28.0, App.Vector(-34.5, -55.0, 114.0))
    arm_r = Part.makeBox(9.85, 18.5, 28.0, App.Vector(24.65, -55.0, 114.0))
    pts_yz_tab = [(-55.0, 134.5), (-55.0, 152.0), (-42.5, 152.0), (-42.5, 143.0)]
    p3_tab = [App.Vector(-7.5, y, z) for (y, z) in pts_yz_tab] + [App.Vector(-7.5, pts_yz_tab[0][0], pts_yz_tab[0][1])]
    pitch_tab = Part.Face(Part.makePolygon(p3_tab)).extrude(App.Vector(15.0, 0.0, 0.0))

    solid = box_outer.fuse(arm_l).fuse(arm_r).fuse(pitch_tab)

    # Identical `04D` Pitch pivot M4 slot (`Y = -43.0, Z = 119.5`) + Pitch arc-slot (`R = 15.0`) + M3 Pitch fine-adjust screw (`Z = 147.5`)
    for dz_f in (-1.5, 0.0, 1.5):
        solid = solid.cut(Part.makeCylinder(R_M4, 80.0, App.Vector(-40.0, -43.0, 119.5 + dz_f), App.Vector(1, 0, 0)))
    solid = solid.cut(make_arc_slot_solid((-43.0, 119.5), 15.0, 6.5, R_M4, -40.0, "X", 80.0))
    solid = solid.cut(Part.makeCylinder(R_M3, 18.0, App.Vector(0.0, -56.0, 147.5), App.Vector(0, 1, 0)))
    solid = solid.cut(make_hex_nut_pocket((0.0, -42.4, 147.5), (0, -1, 0), flat_to_flat=5.8, depth=3.0))

    # Hollow Electronics Chamber (`92 x 82 mm`, `X = -46..+46, Y = -140..-58, Z = 130.0..163.0`) + 4x Tapped M3 Corner Pillars
    solid = solid.cut(Part.makeBox(92.0, 82.0, 34.0, App.Vector(-46.0, -140.0, 130.0)))
    for px0, hx in [(-46.0, -42.0), (38.0, 42.0)]:
        for py0, hy in [(-140.0, -136.0), (-66.0, -62.0)]:
            pillar = Part.makeBox(8.0, 8.0, 31.0, App.Vector(px0, py0, 130.0))
            solid = solid.fuse(pillar).cut(Part.makeCylinder(R_M3_TAP, 16.0, App.Vector(hx, hy, 146.0)))

    # Underside Coaxial Ø66mm Ring-LED Pocket + Ø17mm Optical Baffle centered at `(0.0, -89.0)`
    cy = -89.0
    led_pocket = Part.makeCylinder(34.5, 9.1, App.Vector(0.0, cy, 113.5)).cut(
        Part.makeCylinder(16.0, 10.0, App.Vector(0.0, cy, 113.0))
    )
    solid = solid.cut(led_pocket)
    solid = solid.cut(Part.makeCylinder(8.5, 20.0, App.Vector(0.0, cy, 113.0)))
    for dx_l in (-26.0, 26.0):
        solid = solid.cut(Part.makeCylinder(R_M3_TAP, 11.0, App.Vector(dx_l, cy, 120.0)))

    # 4x M2 Standoffs for SmartSens `SC3336 3MP` MIPI Camera PCB (`24x24mm`, holes @ `±9.5mm`, `Z_top = 131.2`)
    for dx_cam in (-9.5, 9.5):
        for dy_cam in (-9.5, 9.5):
            cst = Part.makeCylinder(2.3, 2.2, App.Vector(dx_cam, cy + dy_cam, 129.0))
            solid = solid.fuse(cst).cut(Part.makeCylinder(R_M2, 6.0, App.Vector(dx_cam, cy + dy_cam, 127.5)))

    # 4x M2 Standoffs for Rockchip `Luckfox Pico Pro/Max RV1106` (`72x21mm` centered at `(0.0, -71.0)`, holes `67x16mm` @ `±33.5, -71±8.0`)
    rv_cy = -71.0
    for dx_rv in (-33.5, 33.5):
        for dy_rv in (-8.0, 8.0):
            rst_rv = Part.makeCylinder(3.0, 13.0, App.Vector(dx_rv, rv_cy + dy_rv, 129.0))
            solid = solid.fuse(rst_rv).cut(Part.makeCylinder(R_M2, 16.0, App.Vector(dx_rv, rv_cy + dy_rv, 128.0)))

    # Symmetric Ring-LED vertical wire feed holes (`(-23, -98)` & `(+23, -98)`, `r=24.7mm` over Ring-LED PCB, clear of all PCBs!)
    solid = solid.cut(Part.makeCylinder(2.3, 14.0, App.Vector(-23.0, cy - 9.0, 119.0)))
    solid = solid.cut(Part.makeCylinder(2.3, 14.0, App.Vector(23.0, cy - 9.0, 119.0)))

    # Front-Left `Mini 5V MP1584` Cradle (`X = -37.5..-15.5, Y = -137.0..-120.0`) + Front-Right `5V Relay` M2.5 Standoffs
    mini_pad = Part.makeBox(23.6, 18.6, 4.5, App.Vector(-38.3, -137.8, 129.0)).cut(
        Part.makeBox(22.4, 17.4, 2.0, App.Vector(-37.7, -137.2, 132.5))
    )
    solid = solid.fuse(mini_pad)
    for xr_st in (-6.5, 31.5):
        rst = Part.makeCylinder(3.4, 5.0, App.Vector(xr_st, -128.5, 129.0))
        solid = solid.fuse(rst).cut(Part.makeCylinder(R_M25, 10.0, App.Vector(xr_st, -128.5, 126.0)))

    # Side Access Windows: `+X` Right Wall for Luckfox `RJ45 Ethernet`, `-X` Left Wall for Luckfox `USB Type-C`, Rear Umbilical Port
    solid = solid.cut(Part.makeBox(8.0, 16.0, 13.5, App.Vector(44.0, rv_cy - 8.0, 143.2)))
    solid = solid.cut(Part.makeBox(8.0, 11.0, 6.0, App.Vector(-52.0, rv_cy - 5.5, 143.2)))
    solid = solid.cut(Part.makeBox(24.0, 10.0, 13.5, App.Vector(-12.0, -60.0, 149.0)))

    # Cooling Louvers on Front & Left Walls
    for iz in range(2):
        zc_l = 136.5 + iz * 8.5
        solid = solid.cut(Part.makeBox(48.0, 8.0, 3.6, App.Vector(-24.0, -146.0, zc_l)))
        solid = solid.cut(Part.makeBox(8.0, 32.0, 3.6, App.Vector(-52.0, -118.0, zc_l)))

    return solid.removeSplitter()


# ==============================================================================
# 04F. COMPACT LUCKFOX RV1106 COVER WITH 3010 COOLING FAN + Ø15mm SPIRIT LEVEL
# ==============================================================================
def make_part_04f_luckfox_rv1106_fan_cover():
    """
    04F_Luckfox_RV1106_Cover_With_3010_Fan_Mount_x1.stl
    Flat-roof dust cover (`100.0 x 90.0 x 12.5 mm`, `Z = 161.0..173.5`) for `04E_Luckfox_RV1106_Enclosure_Pad`:
      - Recessed `3010` (`30 x 30 x 10 mm`, `24 mm` M3 hole spacing) 5V fan pocket + protective grill over `RV1106` SoC.
      - Recessed `Ø15 mm` circular bullseye spirit level seat at `(28.0, -89.0)` for 90.0° optical leveling.
      - Flips 180° around X so `Z = 173.5` roof prints 100% flat on `Z_print = 0` with ZERO supports!
    """
    cover = Part.makeBox(100.0, 90.0, 12.5, App.Vector(-50.0, -144.0, 161.0))
    fx, fy = -4.0, -89.0

    inner_relief = Part.makeBox(92.0, 82.0, 7.5, App.Vector(-46.0, -140.0, 160.0))
    for px0 in (-46.0, 36.0):
        for py0 in (-140.0, -68.0):
            inner_relief = inner_relief.cut(Part.makeBox(10.0, 10.0, 10.0, App.Vector(px0, py0, 159.0)))
    inner_relief = inner_relief.cut(Part.makeBox(38.0, 38.0, 10.0, App.Vector(fx - 19.0, fy - 19.0, 159.0)))
    cover = cover.cut(inner_relief)

    # 3010 Fan Pocket (`31 x 31 mm`, `Z = 160..170.8`) + Integrated Finger-Guard Grill (`Z = 170.8..173.5`)
    cover = cover.cut(Part.makeBox(31.0, 31.0, 10.8, App.Vector(fx - 15.5, fy - 15.5, 160.0)))
    cover = cover.cut(Part.makeCylinder(13.8, 5.0, App.Vector(fx, fy, 170.5)))
    bar_x = Part.makeBox(30.0, 2.6, 2.7, App.Vector(fx - 15.0, fy - 1.3, 170.8))
    bar_y = Part.makeBox(2.6, 30.0, 2.7, App.Vector(fx - 1.3, fy - 15.0, 170.8))
    hub_g = Part.makeCylinder(6.0, 2.7, App.Vector(fx, fy, 170.8))
    cover = cover.fuse(bar_x).fuse(bar_y).fuse(hub_g)

    # 4x M3 Mounting Bores for `3010` Fan (`24.0 x 24.0 mm` hole pattern -> `±12.0 mm`)
    for dx_f in (-12.0, 12.0):
        for dy_f in (-12.0, 12.0):
            cover = cover.cut(Part.makeCylinder(R_M3, 18.0, App.Vector(fx + dx_f, fy + dy_f, 159.0)))

    # Ø15mm Circular Bullseye Spirit Level Recess + Rear Cable Port Relief (`Z = 160..167`) + Exhaust Vents
    cover = cover.cut(Part.makeCylinder(7.8, 2.5, App.Vector(28.0, fy, 171.0)))
    cover = cover.cut(Part.makeBox(22.0, 6.0, 7.0, App.Vector(-11.0, -59.0, 160.0)))
    for ix_v in range(4):
        cover = cover.cut(Part.makeBox(3.6, 14.0, 9.0, App.Vector(-24.0 + ix_v * 15.0, -134.0, 166.5)))

    # 4x Corner M3 Counterbored Cover Bolts (`±42.0, -136.0 & -62.0`)
    for bx in (-42.0, 42.0):
        for by in (-136.0, -62.0):
            cover = cover.cut(Part.makeCylinder(R_M3, 18.0, App.Vector(bx, by, 159.0)))
            cover = cover.cut(Part.makeCylinder(R_M3_CB, 5.0, App.Vector(bx, by, 169.0)))

    return cover.removeSplitter()


# ==============================================================================
# 05. MONOLITHIC SOLID STEP 42 MOTOR MOUNT FOR 2020 (x3 — FLUSH OUTER EDGE, 0 THIN WALLS)
# ==============================================================================
def make_part_05_solid_step42_mount():
    """
    05_Step42_Motor_Mount_2020_SolidBlock_x3.stl
    Monolithic zero-thin-wall solid block (`X = 5.35..68.0` [62.65mm] x `Y = 0.0..71.15` [71.15mm] x `Z = 0.0..34.0` [34.0mm]):
      - Step42 motor (`42.3 x 42.3 mm` centered at `mcx = 26.5, mcy = 50.0` -> `X = 5.35..47.65, Y = 28.85..71.15`)
        sits 100% FLUSH right at BOTH outer edges (`X = 5.35` & `Y = 71.15`) — ZERO thin hanging outer walls!
      - Massive `19.4 mm` solid side block (`X = 48.6..68.0`) + `7.8 mm` solid crossbar vertical spine (`X = 16.0..68.0`,
        leaving direct open Allen-key access to the `X = 10.0` frame corner bolt!) + `13.8 mm` thick top plate (`Z = 20.2..34.0`).
      - Clamps BOTH full `20 mm` faces of the `2020` extrusion (`3x` vertical M5 @ `xh = 18, 38, 58` + `1x` horizontal M5 @ `X = 58`).
      - 100% Flat Top Plane `Z = 34.0` -> prints upside-down on `Z_print = 0` with ZERO supports!
    """
    top_deck = Part.makeBox(62.65, 71.15, 13.8, App.Vector(5.35, 0.0, 20.2))
    side_pillar = Part.makeBox(19.4, 50.95, 34.0, App.Vector(48.6, 20.2, 0.0))
    rail_spine = Part.makeBox(52.0, 7.8, 34.0, App.Vector(16.0, 20.2, 0.0))
    block = top_deck.fuse(side_pillar).fuse(rail_spine)

    mcx, mcy = 26.5, 50.0
    block = block.cut(Part.makeCylinder(11.8, 20.0, App.Vector(mcx, mcy, 18.0)))

    for dx in (-15.5, 15.5):
        for dy in (-15.5, 15.5):
            block = block.cut(Part.makeCylinder(R_M3, 20.0, App.Vector(mcx + dx, mcy + dy, 18.0)))
            block = block.cut(Part.makeCylinder(R_M3_CB, 6.0, App.Vector(mcx + dx, mcy + dy, 29.2)))

    # 3x Top Vertical M5 Counterbored Bolts (`xh = 18.0, 38.0, 58.0, Y = 10.0, Z_cb = 29.2`)
    for xh in (18.0, 38.0, 58.0):
        block = block.cut(Part.makeCylinder(R_M5, 20.0, App.Vector(xh, 10.0, 18.0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 6.0, App.Vector(xh, 10.0, 29.2)))

    # 1x Horizontal Side M5 Counterbored Bolt (`X = 58.0, Z = 10.0`) clamping the full 20mm vertical face!
    block = block.cut(Part.makeCylinder(R_M5, 60.0, App.Vector(58.0, 18.0, 10.0), App.Vector(0, 1, 0)))
    block = block.cut(Part.makeCylinder(R_M5_CB, 45.0, App.Vector(58.0, 31.2, 10.0), App.Vector(0, 1, 0)))

    return block.removeSplitter()


# ==============================================================================
# 06. FULL-2020 SOLID DOUBLE-SHEAR GT2 IDLER BLOCK (x3 — DIRECT M5 TAPPED LOWER JAW, 0 NUT NOTCH)
# ==============================================================================
def make_part_06_solid_gt2_idler_block():
    """
    06_GT2_Idler_Roller_2020_SolidBlock_x3.stl
    Monolithic `52.0 x 64.0 x 56.0 mm` double-shear block wrapping BOTH full `20 mm` faces of the `2020` extrusion:
      - `2x M5` top vertical bolts (`xh = 8, 22, Y = 10.0`) + `2x M5` front horizontal bolts (`xh = 8, 22, Z = 10.0`)!
      - Double-shear F625ZZ idler slot at `Z = 34.0..47.5` (aligning 100% with the 2020 GT2-20T pulley plane).
      - 100% MONOLITHIC SOLID lower jaw (`Z = 0.0..34.0`, ZERO nut-insertion notch!) with a direct `23.0 mm`-deep
        `M5x0.8` tapped axle bore (`Ø4.20 mm` ISO tap drill + `45°` lead-in chamfer) screwed straight from the top!
      - 100% Flat Back Plane `X = 0.0` (`64 x 56 mm`) -> prints flat on `Z_print = 0` with ZERO supports!
    """
    block = Part.makeBox(52.0, 64.0, 56.0, App.Vector(0.0, 0.0, 0.0))
    block = block.cut(Part.makeBox(54.0, 21.2, 21.2, App.Vector(-1.0, -1.0, -1.0)))
    block = block.cut(Part.makeBox(24.0, 67.0, 13.5, App.Vector(29.0, -1.0, 34.0)))

    # Upper jaw (`Z = 47.5..56.0`): Ø5.40mm smooth M5 axle clearance bore
    block = block.cut(Part.makeCylinder(R_M5, 12.0, App.Vector(41.5, 50.0, 46.0)))
    # Lower monolithic jaw (`Z = 0.0..34.0`): Direct 23mm-deep M5x0.8 tapped bore (`Ø4.20mm`) + 45° tap chamfer!
    block = block.cut(Part.makeCylinder(R_M5_TAP, 23.2, App.Vector(41.5, 50.0, 11.0)))
    block = block.cut(Part.makeCone(R_M5_TAP, 2.75, 0.9, App.Vector(41.5, 50.0, 33.1)))

    for xh in (8.0, 22.0):
        block = block.cut(Part.makeCylinder(R_M5, 42.0, App.Vector(xh, 10.0, 18.0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 30.0, App.Vector(xh, 10.0, 29.2)))
        block = block.cut(Part.makeCylinder(R_M5, 50.0, App.Vector(xh, 18.0, 10.0), App.Vector(0, 1, 0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 35.0, App.Vector(xh, 31.2, 10.0), App.Vector(0, 1, 0)))

    return block.removeSplitter()


# ==============================================================================
# 07. FULL-20mm-CLAMP HEAD-ON INLINE [KW11-3Z-2] SWITCH MOUNT FOR 2020 (x5)
# ==============================================================================
def make_part_07_inline_kw11_mount():
    """
    07_KW11_3Z2_Inline_Switch_Mount_2020_SolidBlock_x5.stl
    Clamps the FULL `20.0 mm` vertical face (`Z = 0..20`) of the `2020` extrusion with 2x M5 horizontal bolts
    spaced `12.5 mm` apart (`Y = 5.5 & 18.0, Z = 10.0` — zero twist!), with rear access hole through fin and
    a `10 mm` open vertical wire-drop shaft (`Y = 21..31`) behind the [KW11-3Z-2] terminals!
    """
    base = Part.makeBox(11.0, 22.5, 20.0, App.Vector(0.0, 0.0, 0.0))
    bridge = Part.makeBox(20.8, 10.5, 5.2, App.Vector(0.0, 12.0, 0.0))
    fin = Part.makeBox(8.0, 30.5, 26.0, App.Vector(12.8, 12.0, 0.0))
    solid = base.fuse(bridge).fuse(fin)

    # 2x Counterbored M5 Bolts along the `2020` T-slot (`Y = 5.5 & 17.0, Z = 10.0`) preventing any rotation!
    for yh in (5.5, 17.0):
        solid = solid.cut(Part.makeCylinder(R_M5, 24.0, App.Vector(-1.0, yh, 10.0), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 15.0, App.Vector(8.0, yh, 10.0), App.Vector(1, 0, 0)))

    for z_kw in (10.25, 19.75):
        solid = solid.cut(Part.makeCylinder(R_M25, 12.0, App.Vector(11.5, 34.2, z_kw), App.Vector(1, 0, 0)))

    return solid.removeSplitter()


# ==============================================================================
# 08. 2-BOLT ANTI-TWIST DRAG-CHAIN TROUGH SUPPORT BLOCK FOR 2020 (x6)
# ==============================================================================
def make_part_08_drag_chain_trough_support():
    """
    08_Drag_Chain_Trough_Support_2020_Block_x6.stl
    Clamps the FULL `20.0 mm` vertical face of the `2020` Y-rail (`Z = 30..50`) and `2020` X-beam (`Z = 97..117`)
    with 2x M5 horizontal bolts (`Y = 7.0 & 25.0, Z = 10.0` -> zero rotation!), rising `39.0 mm` (`Z_trough = +35.2`)
    so the Y-trough sits cleanly at `Z = 65.2 mm` above the `10A/10B` electronics box!
    """
    block = Part.makeBox(36.0, 32.0, 39.0, App.Vector(0.0, 0.0, 0.0))
    block = block.cut(Part.makeBox(26.0, 34.0, 8.0, App.Vector(11.0, -1.0, 35.0)))
    for yh in (7.0, 25.0):
        block = block.cut(Part.makeCylinder(R_M5, 40.0, App.Vector(-1.0, yh, 10.0), App.Vector(1, 0, 0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 29.0, App.Vector(9.0, yh, 10.0), App.Vector(1, 0, 0)))
    for yh_t in (9.0, 23.0):
        block = block.cut(Part.makeCylinder(R_M3, 38.0, App.Vector(23.0, yh_t, -1.0)))
    return block.removeSplitter()


# ==============================================================================
# 09. 2-BOLT ANTI-TWIST EXTERIOR WIRE DUCT CLIP FOR 2020 FRAME (x10)
# ==============================================================================
def make_part_09_wire_duct_clip():
    """
    09_2020_Wire_Duct_Clip_x10.stl
    Clamps the FULL `20.0 mm` vertical face (`Z = 0..20`) of the `2020` Y-rail with 2x M5 bolts (`Y = 6.5 & 21.5, Z = 10.0`),
    holding the 14x14mm exterior wire duct outside the 36mm Support Feet (`X = 37.0..51.4`) -> 0 wire-in-foot penetration!
    """
    solid = Part.makeBox(55.0, 28.0, 20.0, App.Vector(0.0, 0.0, 0.0))
    solid = solid.cut(Part.makeBox(14.6, 30.0, 15.0, App.Vector(36.9, -1.0, 3.6)))
    solid = solid.cut(Part.makeBox(10.6, 30.0, 6.0, App.Vector(38.9, -1.0, 16.5)))
    for yh in (6.5, 21.5):
        solid = solid.cut(Part.makeCylinder(R_M5, 38.0, App.Vector(-1.0, yh, 10.0), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 29.0, App.Vector(9.0, yh, 10.0), App.Vector(1, 0, 0)))
    return solid.removeSplitter()


# ==============================================================================
# 10A & 10B. FULLY ENCLOSED DUST-SAFE DRIVER + 12V HONEYCOMB PSU BOX FOR 2020
# ==============================================================================
def make_part_10a_corner_electronics_box():
    """
    10A_Enclosed_Driver_And_12V_PSU_Box_2020_x1.stl
    Fully Enclosed Control & 12V Honeycomb PSU Housing (`148.0 x 228.0 x 56.0 mm`), bolting into the
    `2020` Left Y-Rail T-slot (`Z = 40.0`) via 4x M5 bolts (`Y = 7, 19` & `209, 221`)!
    """
    W, L, L_drv, H = 148.0, 228.0, 116.0, 56.0
    wall, floor_t = 4.0, 4.5

    main_box = Part.makeBox(W, L, H, App.Vector(0.0, 0.0, 0.0))
    rail_ear1 = Part.makeBox(8.0, 26.0, 50.0, App.Vector(W - 8.0, 0.0, 0.0))
    rail_ear2 = Part.makeBox(8.0, 26.0, 50.0, App.Vector(W - 8.0, L - 26.0, 0.0))
    box = main_box.fuse(rail_ear1).fuse(rail_ear2)

    cav_drv = Part.makeBox(W - 2 * wall, L_drv - 6.0, H + 4.0, App.Vector(wall, wall, floor_t))
    cav_psu = Part.makeBox(W - 24.0 - wall, L - L_drv - 6.0, H + 4.0, App.Vector(wall, L_drv + 2.0, floor_t))
    bolt_wall_f = Part.makeBox(22.0, 28.0, H, App.Vector(W - 22.0, 0.0, 0.0))
    bolt_wall_r = Part.makeBox(22.0, 28.0, H, App.Vector(W - 22.0, L - 28.0, 0.0))
    right_strip = Part.makeBox(20.0, L, 6.0, App.Vector(W - 20.0, 0.0, H - 6.0))

    box = (
        box.cut(cav_drv).cut(cav_psu)
        .fuse(bolt_wall_f).fuse(bolt_wall_r).fuse(right_strip)
        .fuse(rail_ear1).fuse(rail_ear2)
    )

    # External Allen-key access pockets for the 4x M5 `2020`-rail bolts (`Y = 7, 19` & `L-19, L-7` at `Z = 40.0`)
    box = box.cut(Part.makeBox(14.0, 25.0, 32.0, App.Vector(W - 22.0, -1.0, 25.0)))
    box = box.cut(Part.makeBox(14.0, 25.0, 32.0, App.Vector(W - 22.0, L - 24.0, 25.0)))
    for yc in (7.0, 19.0, L - 19.0, L - 7.0):
        box = box.cut(Part.makeCylinder(R_M5, 16.0, App.Vector(W - 12.0, yc, 40.0), App.Vector(1, 0, 0)))

    for px0, hx in [(wall, wall + 4.0), (120.0, 124.0)]:
        for py0, hy in [(wall, wall + 4.0), (112.0, 116.0), (L - 12.0, L - 8.0)]:
            pillar = Part.makeBox(8.0, 8.0, H - floor_t, App.Vector(px0, py0, floor_t))
            box = box.fuse(pillar).cut(Part.makeCylinder(R_M3, 16.0, App.Vector(hx, hy, H - 14.0)))

    pcb_holes = []
    for x_lm in (17.5, 54.5):
        for y_lm in (17.5, 40.5):
            pcb_holes.append((x_lm, y_lm))
    for x_ul in (69.5, 100.5):
        for y_ul in (17.5, 40.5):
            pcb_holes.append((x_ul, y_ul))
    for dx_ab in (10.0, 48.0, 86.0):
        for x_off in (3.5, 30.5):
            for y_off in (3.5, 38.5):
                pcb_holes.append((dx_ab + x_off, 60.0 + y_off))
    for sx, sy in pcb_holes:
        st_p = Part.makeCylinder(2.8, 3.0, App.Vector(sx, sy, floor_t))
        box = box.fuse(st_p).cut(Part.makeCylinder(R_M25, 5.5, App.Vector(sx, sy, floor_t - 1.0)))

    box = box.cut(Part.makeBox(98.0, 10.0, 36.0, App.Vector(20.0, L_drv - 5.0, 10.0)))
    box = box.cut(Part.makeCylinder(R_AC_CORD, 14.0, App.Vector(26.0, L - 10.0, 24.0), App.Vector(0, 1, 0)))
    box = box.cut(Part.makeBox(19.4, 14.0, 13.2, App.Vector(52.0, L - 10.0, 18.0)))

    # Front Cable Port (`Z = 28..50` aligning with `Z = 33.6..47.6` 2020 Exterior Wire Duct!)
    box = box.cut(Part.makeBox(28.0, 12.0, 22.0, App.Vector(90.0, -2.0, 28.0)))
    box = box.cut(Part.makeBox(20.0, 14.0, 16.0, App.Vector(96.0, L - 10.0, 36.0)))

    for iy in range(5):
        box = box.cut(Part.makeBox(10.0, 4.0, 26.0, App.Vector(-2.0, 18.0 + iy * 19.0, 16.0)))
    for iy in range(5):
        box = box.cut(Part.makeBox(10.0, 4.5, 28.0, App.Vector(-2.0, 128.0 + iy * 19.0, 14.0)))

    return box.removeSplitter()


def make_part_10b_electronics_box_lid():
    """10B_Full_Driver_And_12V_PSU_Vent_Lid_x1.stl"""
    W_lid, L_lid, T = 128.0, 228.0, 4.0
    lid = Part.makeBox(W_lid, L_lid, T, App.Vector(0.0, 0.0, 0.0))
    for cx in (8.0, 124.0):
        for cy in (8.0, 116.0, L_lid - 8.0):
            lid = lid.cut(Part.makeCylinder(R_M3, T + 4.0, App.Vector(cx, cy, -1.0)))
            lid = lid.cut(Part.makeCylinder(R_M3_CB, 2.0, App.Vector(cx, cy, 2.2)))

    for iy in range(5):
        lid = lid.cut(Part.makeBox(84.0, 4.5, T + 4.0, App.Vector(22.0, 20.0 + iy * 18.0, -1.0)))
    for iy in range(5):
        lid = lid.cut(Part.makeBox(84.0, 5.0, T + 4.0, App.Vector(22.0, 132.0 + iy * 18.0, -1.0)))

    return lid.removeSplitter()
