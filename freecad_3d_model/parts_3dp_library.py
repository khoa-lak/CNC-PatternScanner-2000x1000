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
# 01B. COMPACT IDENTICAL L-CORNER SUPPORT FOOT (ALL 4 CORNERS, 2 SIDE BOLTS!)
# ==============================================================================
def make_part_01b_corner_support_foot(rear_mode=False, mirror_right=False):
    """
    01B_Corner_Foot_TypeA_x2.stl (Front_Left & Rear_Right) &
    01B_Corner_Foot_TypeB_x2.stl (Front_Right & Rear_Left)
    ONE compact, symmetrical `90°` L-Corner Foot design used IDENTICALLY on ALL 4 CORNERS
    (`Z = 0..62 mm`, raising `2020` rails `42 mm` for NEMA 23 / Step 57):
      - Strictly stays at `Y_local >= -20.1` -> 100% clears Rear NEMA 23 motors (`Y_local <= -21.6`)
        so Front & Rear corners are IDENTICAL!
      - ONLY 2 horizontal M5 side bolts into `Y_Rail` (`Y = 12.0 & 32.0, Z = 51.95`) — NO 3rd side bolt!
      - 2 bottom vertical M5 T-nut bolts into `Crossbar` (`X = 18 & 36, Y = -10.1`) +
        1 bottom vertical M5 T-nut bolt into `Y_Rail` (`X = 10.0, Y = 22.0`).
      - 2 open-top vertical M5 table-anchor bolts (`X = -14.0, Y = -10.1 & 22.0`).
    """
    r_cb = 4.95
    y_outer = Part.makeBox(25.9, 62.1, 62.0, App.Vector(-26.0, -20.1, 0.0))
    y_under = Part.makeBox(46.0, 62.1, 41.85, App.Vector(-26.0, -20.1, 0.0))
    x_under = Part.makeBox(72.0, 20.0, 41.85, App.Vector(-26.0, -20.1, 0.0))
    block = y_outer.fuse(y_under).fuse(x_under)

    # ONLY 2 horizontal M5 side clamping bolts into `Y_Rail` (`Y = 12.0 & 32.0, Z = 51.95`)
    for yh in (12.0, 32.0):
        block = block.cut(Part.makeCylinder(R_M5, 30.0, App.Vector(-27.0, yh, 51.95), App.Vector(1, 0, 0)))
        block = block.cut(Part.makeCylinder(r_cb, 18.0, App.Vector(-27.0, yh, 51.95), App.Vector(1, 0, 0)))

    # 2x M5 vertical bottom T-nut bolts into `Crossbar` (`X = 18 & 36, Y = -10.1`) + 45° print cone
    for xh in (18.0, 36.0):
        block = block.cut(Part.makeCylinder(R_M5, 44.0, App.Vector(xh, -10.1, -1.0)))
        block = block.cut(Part.makeCylinder(r_cb, 32.85, App.Vector(xh, -10.1, -1.0)))
        block = block.cut(Part.makeCone(r_cb, R_M5, 2.6, App.Vector(xh, -10.1, 31.85)))

    # 1x M5 vertical bottom T-nut bolt into `Y_Rail` (`X = 10.0, Y = 22.0`) + 45° print cone
    block = block.cut(Part.makeCylinder(R_M5, 44.0, App.Vector(10.0, 22.0, -1.0)))
    block = block.cut(Part.makeCylinder(r_cb, 32.85, App.Vector(10.0, 22.0, -1.0)))
    block = block.cut(Part.makeCone(r_cb, R_M5, 2.6, App.Vector(10.0, 22.0, 31.85)))

    # 2x M5 open-top vertical table-anchor bolts (`X = -14.0, Y = -10.1 & 22.0`)
    for ya in (-10.1, 22.0):
        block = block.cut(Part.makeCylinder(R_M5, 64.0, App.Vector(-14.0, ya, -1.0)))
        block = block.cut(Part.makeCylinder(r_cb, 52.0, App.Vector(-14.0, ya, 12.0)))

    if mirror_right:
        block = block.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))
    if rear_mode:
        block = block.mirror(App.Vector(0, 0, 0), App.Vector(0, 1, 0))

    return block.removeSplitter()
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
# 07. EASY-ASSEMBLY U-CRADLE SOLID [KW11-3Z-2] SWITCH MOUNT FOR 2020 (x5)
# ==============================================================================
def make_part_07_inline_kw11_mount():
    """
    07_KW11_3Z2_Inline_Switch_Mount_2020_x5.stl
    EASY-ASSEMBLY MONOLITHIC U-CRADLE (`24.8 x 42.5 x 26.0 mm`):
      - Drop-in U-slot (`X = 6.3..12.8`) fits the [KW11-3Z-2] body from open top (`+Z`),
        with `inner_lip` (`X = 2.3..6.3, Y = 31.0..39.0, Z = 0..26.0`) carrying 2 press-fit
        CAPTIVE `M2.5` hex nut pockets (`5.05 mm` AF x `2.4 mm` deep facing `-X` rail)!
        -> Install or replace any [KW11-3Z-2] with ONE screwdriver straight from outside (`+X`),
           without ever removing the `2020` rail M5 bolts or fishing nuts in a narrow gap!
      - Massive `12.0 mm` solid backing block (`X = 12.8..24.8, Y = 26.0..42.5, Z = 0..26.0`) fused
        full-height to `clamp_block` (`X = 0..24.8, Y = 0..26.0, Z = 0..26.0`).
      - 2x M5 rail bolts (`Y = 6.5 & 19.5, Z = 10.0`) with `Ø10.1 mm` DIN 125 washer bores.
      - Integrated `3.8 x 2.2 mm` zip-tie wire strain-relief tunnel (`Y = 27.2..31.0, Z = 13.0..17.0`)
        behind the [KW11-3Z-2] solder terminals to prevent tugging fragile tabs!
      - 100% Flat `Z = 0` bottom -> prints upright with ZERO supports!
    """
    clamp_block = Part.makeBox(24.8, 26.0, 26.0, App.Vector(0.0, 0.0, 0.0))
    backing_block = Part.makeBox(12.0, 16.5, 26.0, App.Vector(12.8, 26.0, 0.0))
    # Inner lip sits at Y = 31.0..39.0, Z = 0..26.0 (11.3mm clear of carriage bumper at limit hit!)
    inner_lip = Part.makeBox(4.0, 8.0, 26.0, App.Vector(2.3, 31.0, 0.0))
    # 4.8mm solid cradle floor (Z = 0..4.8, 0.2mm below KW11 body Z=5.0) fuses U-cradle into 1 solid piece
    # AND acts as an exact drop-in height stop aligning both M2.5 holes automatically!
    cradle_floor = Part.makeBox(10.5, 13.0, 4.8, App.Vector(2.3, 26.0, 0.0))
    solid = clamp_block.fuse(backing_block).fuse(inner_lip).fuse(cradle_floor)

    # 2x M5 T-slot bolts along `2020` rail (`Y = 6.5 & 19.5, Z = 10.0`) with Ø10.1mm tool/DIN125-washer bore
    r_m5_din912_cb = 5.05
    for yh in (6.5, 19.5):
        solid = solid.cut(Part.makeCylinder(R_M5, 26.0, App.Vector(-1.0, yh, 10.0), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(r_m5_din912_cb, 18.0, App.Vector(8.0, yh, 10.0), App.Vector(1, 0, 0)))

    # 2x M2.5 mounting bores (`Y = 34.2, Z = 10.25 & 19.75`):
    # - Outer Ø5.2 x 4.0mm socket-head CBore on +X face (8.0mm wall -> fits M2.5x20 cleanly)
    # - Inner press-fit captive M2.5 hex nut pocket (5.05mm AF x 2.4mm deep facing -X rail!)
    for z_kw in (10.25, 19.75):
        solid = solid.cut(Part.makeCylinder(R_M25, 24.0, App.Vector(1.8, 34.2, z_kw), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(2.60, 5.0, App.Vector(20.8, 34.2, z_kw), App.Vector(1, 0, 0)))
        solid = solid.cut(make_hex_nut_pocket((2.2, 34.2, z_kw), (1.0, 0.0, 0.0), flat_to_flat=5.05, depth=2.5))

    # Integrated vertical zip-tie strain-relief slot behind KW11 terminals (for 2.5–3.6mm zip tie)
    solid = solid.cut(Part.makeBox(2.4, 4.0, 5.5, App.Vector(19.0, 27.0, 12.2)))
    solid = solid.cut(Part.makeBox(4.5, 4.0, 2.2, App.Vector(19.0, 27.0, 15.5)))
    solid = solid.cut(Part.makeBox(4.5, 4.0, 2.2, App.Vector(19.0, 27.0, 12.2)))

    return solid.removeSplitter()


# ==============================================================================
# 08. 2-BOLT ANTI-TWIST DRAG-CHAIN TROUGH SUPPORT BLOCK FOR 2020 (x6)
# ==============================================================================
def make_part_08_drag_chain_trough_support():
    """
    08_Drag_Chain_Trough_Support_2020_Block_x6.stl
    Clamps the FULL `20.0 mm` vertical face of the `2020` Y-rail (`Z = 30..50`) and `2020` X-beam (`Z = 97..117`)
    with 2x M5 horizontal bolts (`Y = 7.0 & 25.0, Z = 10.0` -> zero rotation!) inside a widened `38.0 mm` body
    (`Y = -3..35`, giving `4.8 mm` solid side walls around the Ø10.4mm M5 counterbores!).
    """
    block = Part.makeBox(36.0, 38.0, 39.0, App.Vector(0.0, -3.0, 0.0))
    block = block.cut(Part.makeBox(26.0, 40.0, 8.0, App.Vector(11.0, -4.0, 35.0)))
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
    Clamps the FULL `20.0 mm` vertical face (`Z = 0..20`) of the `2020` Y-rail with 2x M5 bolts (`Y = 6.5 & 21.5, Z = 10.0`)
    inside a widened `34.0 mm` body (`Y = -3..31`, giving `4.3 mm` solid side walls around the Ø10.4mm M5 counterbores!),
    holding the 14x14mm exterior wire duct outside the 36mm Support Feet (`X = 37.0..51.4`) -> 0 wire-in-foot penetration!
    """
    solid = Part.makeBox(55.0, 34.0, 20.0, App.Vector(0.0, -3.0, 0.0))
    solid = solid.cut(Part.makeBox(14.6, 36.0, 15.0, App.Vector(36.9, -4.0, 3.6)))
    solid = solid.cut(Part.makeBox(10.6, 36.0, 6.0, App.Vector(38.9, -4.0, 16.5)))
    for yh in (6.5, 21.5):
        solid = solid.cut(Part.makeCylinder(R_M5, 38.0, App.Vector(-1.0, yh, 10.0), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 29.0, App.Vector(9.0, yh, 10.0), App.Vector(1, 0, 0)))
    return solid.removeSplitter()


# ==============================================================================
# 10A & 10B. FULLY ENCLOSED DUST-SAFE DRIVER + 12V HONEYCOMB PSU BOX FOR 2020
# ==============================================================================
def make_part_10a_corner_electronics_box(z_slot=40.0):
    """
    10A_Enclosed_Driver_And_12V_PSU_Box_2020_x1.stl
    Standalone / Modular Dust-Safe Driver & 12V PSU Box (legacy helper kept for 2000x1000).
    """
    W, L, L_drv, H = 148.0, 228.0, 116.0, 56.0
    wall, floor_t = 4.0, 4.5
    ear_h = max(50.0, z_slot + 10.0)
    bw_h = max(H, ear_h)

    main_box = Part.makeBox(W, L, H, App.Vector(0.0, 0.0, 0.0))
    rail_ear1 = Part.makeBox(8.0, 26.0, ear_h, App.Vector(W - 8.0, 0.0, 0.0))
    rail_ear2 = Part.makeBox(8.0, 26.0, ear_h, App.Vector(W - 8.0, L - 26.0, 0.0))
    box = main_box.fuse(rail_ear1).fuse(rail_ear2)

    cav_drv = Part.makeBox(W - 2 * wall, L_drv - 6.0, H + 4.0, App.Vector(wall, wall, floor_t))
    cav_psu = Part.makeBox(W - 24.0 - wall, L - L_drv - 6.0, H + 4.0, App.Vector(wall, L_drv + 2.0, floor_t))
    bolt_wall_f = Part.makeBox(22.0, 28.0, H, App.Vector(W - 22.0, 0.0, 0.0)).fuse(
        Part.makeBox(19.8, 28.0, bw_h, App.Vector(W - 19.8, 0.0, 0.0))
    )
    bolt_wall_r = Part.makeBox(22.0, 28.0, H, App.Vector(W - 22.0, L - 28.0, 0.0)).fuse(
        Part.makeBox(19.8, 28.0, bw_h, App.Vector(W - 19.8, L - 28.0, 0.0))
    )
    right_strip = Part.makeBox(20.0, L, 6.0, App.Vector(W - 20.0, 0.0, H - 6.0))

    box = (
        box.cut(cav_drv).cut(cav_psu)
        .fuse(bolt_wall_f).fuse(bolt_wall_r).fuse(right_strip)
        .fuse(rail_ear1).fuse(rail_ear2)
    )

    # External Allen-key access pockets for the 4x M5 `2020`-rail bolts (`Y = 7, 19` & `L-19, L-7` at `Z = z_slot`)
    box = box.cut(Part.makeBox(14.0, 25.0, 38.0, App.Vector(W - 22.0, -1.0, z_slot - 15.0)))
    box = box.cut(Part.makeBox(14.0, 25.0, 38.0, App.Vector(W - 22.0, L - 24.0, z_slot - 15.0)))
    for yc in (7.0, 19.0, L - 19.0, L - 7.0):
        box = box.cut(Part.makeCylinder(R_M5, 16.0, App.Vector(W - 12.0, yc, z_slot), App.Vector(1, 0, 0)))

    for px0, hx in [(wall, wall + 4.0), (120.0, 124.0)]:
        for py0, hy in [(wall, wall + 4.0), (112.0, 116.0), (L - 12.0, L - 8.0)]:
            pillar = Part.makeBox(8.0, 8.0, H - floor_t, App.Vector(px0, py0, floor_t))
            box = box.fuse(pillar).cut(Part.makeCylinder(R_M3_TAP, 16.0, App.Vector(hx, hy, H - 14.0)))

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


# ==============================================================================
# 11. SNAP-IN CORRUGATED CONDUIT (RUOT GA Ø12mm) GUIDE CLIP FOR 2020 (DEMO 500x500)
# ==============================================================================
def make_part_11_corrugated_conduit_clip_2020():
    """
    11_KepRuotGa_Phi12_2020_x6.stl
    Lightweight, zero-support snap-in C-clip guiding standard `Ø12 mm` corrugated conduit (`ruột gà`)
    along any `2020` T-slot face:
      - Inner bore `Ø13.0 mm` (snug grip on `Ø12-12.8 mm` corrugated ribs) with `9.2 mm` chamfered snap mouth.
      - Twin anti-twist T-slot alignment lugs (`5.8 mm` tall x `1.7 mm` deep) hugging the `2020` `6.2 mm` slot
        so 1x counterbored `M5` bolt locks cleanly without rotating!
      - 100% Flat bottom `Z = 0.0` -> prints upright with ZERO supports (~8 min/clip!).
    """
    # Base mounting block hugging X = 0 (2020 face), Y = 0..20, Z = 0..16
    base = Part.makeBox(10.0, 20.0, 16.0, App.Vector(0.0, 0.0, 0.0))
    # Anti-twist T-slot keys protruding into the 2020 slot (6.2mm wide x 2.0mm deep -> 5.8 x 1.6mm keys)
    lug_l = Part.makeBox(1.6, 3.0, 5.6, App.Vector(-1.6, 0.0, 5.2))
    lug_r = Part.makeBox(1.6, 3.0, 5.6, App.Vector(-1.6, 17.0, 5.2))

    # C-clip cylindrical saddle centered at (18.0, 10.0, 8.0) running along Y (0..20)
    ring_outer = Part.makeCylinder(9.5, 20.0, App.Vector(18.0, 0.0, 8.0), App.Vector(0, 1, 0))
    neck = Part.makeBox(10.0, 20.0, 16.0, App.Vector(8.5, 0.0, 0.0))
    solid = base.fuse(lug_l).fuse(lug_r).fuse(neck).fuse(ring_outer)

    # Cut inner Ø13.0mm conduit channel + 9.2mm snap-in mouth opening outward (+X)
    solid = solid.cut(Part.makeCylinder(6.5, 22.0, App.Vector(18.0, -1.0, 8.0), App.Vector(0, 1, 0)))
    solid = solid.cut(Part.makeBox(12.0, 22.0, 9.2, App.Vector(18.5, -1.0, 3.4)))

    # 1x Center M5 bolt bore (Y = 10.0, Z = 8.0) with Ø9.8mm tool-access hole through back?
    # Better: accessible straight from +X through the snap mouth (zero extra holes, 100% open!)
    solid = solid.cut(Part.makeCylinder(R_M5, 16.0, App.Vector(-2.5, 10.0, 8.0), App.Vector(1, 0, 0)))
    solid = solid.cut(Part.makeCylinder(4.90, 9.0, App.Vector(4.5, 10.0, 8.0), App.Vector(1, 0, 0)))

    # Flatten bottom at Z = 0.0 so 100% coplanar print bed (clips minor bottom round of outer R=9.5)
    solid = solid.cut(Part.makeBox(40.0, 30.0, 5.0, App.Vector(-5.0, -5.0, -5.0)))
    return solid.removeSplitter()


# ==============================================================================
# 12. MOVING CORRUGATED CONDUIT (RUOT GA Ø12mm) LOOP ARCH GUIDE (DEMO 500x500)
# ==============================================================================
def make_part_12_conduit_loop_arch_2020():
    """
    12_TayDanHuong_RuotGa_Cong_2020_x2.stl
    Smooth twin-bolt strain-relief guide arm lifting the moving `Ø12 mm` corrugated conduit (`ruột gà`)
    loop `+24 mm` clear of the `2020` Y-rail, V-wheels, and `GT2` belt on the `500x500` Demo:
      - Bolts solidly to any `2020` face with 2x M5 bolts (`Y = 7 & 25, Z = 10`, `4.8 mm` solid walls!).
      - Smooth curved `Ø13.2 mm` U-saddle + 2 built-in zip-tie (`dây rút`) slots lock the corrugated
        conduit firmly so bending fatigue stays in the smooth arch — NEVER at the connector pins!
      - 100% Flat bottom `Z = 0.0` -> prints upright with ZERO supports!
    """
    block = Part.makeBox(30.0, 38.0, 26.0, App.Vector(0.0, -3.0, 0.0))
    # Raised arch neck holding the conduit saddle at X = 21.0, Z = 26.0
    arch_body = Part.makeCylinder(9.5, 38.0, App.Vector(21.0, -3.0, 22.0), App.Vector(0, 1, 0))
    solid = block.fuse(arch_body)

    # Cut smooth Ø13.2mm curved conduit cradle (top-open C-channel for drop-in wiring!)
    solid = solid.cut(Part.makeCylinder(6.6, 40.0, App.Vector(21.0, -4.0, 22.0), App.Vector(0, 1, 0)))
    solid = solid.cut(Part.makeBox(10.0, 40.0, 12.0, App.Vector(16.0, -4.0, 24.0)))

    # 2x Zip-tie slots under the cradle (Y = 14.0 & 19.0 — centered between M5 bolts at Y=7 & 25 -> 0 overlap!)
    for y_zt in (13.0, 19.0):
        solid = solid.cut(Part.makeBox(17.0, 3.8, 2.4, App.Vector(12.5, y_zt - 1.9, 12.2)))

    # 2x M5 horizontal rail bolts (`Y = 7.0 & 25.0, Z = 10.0`) with Ø10.4mm counterbore (4.8mm side walls!)
    for yh in (7.0, 25.0):
        solid = solid.cut(Part.makeCylinder(R_M5, 36.0, App.Vector(-1.0, yh, 10.0), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 23.0, App.Vector(9.0, yh, 10.0), App.Vector(1, 0, 0)))

    return solid.removeSplitter()


# ==============================================================================
# DEMO 500x500 COMPACT DIRECT-MOUNT & MAX-TRAVEL PART SUITE
# ==============================================================================
def make_part_04a_x_carriage_direct():
    """
    04A_X_Wheel_Carriage_Direct_2020_x1.stl
    Streamlined `92.0 x 9.0 x 77.0 mm` X-carriage for direct bolt-on Luckfox enclosure (`04E_Compact`):
      - Upper GT2 belt zip-tie anchors aligned to the **CENTERED X-belt plane (`Y = gy, Z = 160.2..165.8`)**,
        cleanly ABOVE the top X V-wheels (`Z <= 158.5`)!
      - 4x direct M3 bolt holes (`X = ±16.0, Z = 126.0 & 138.0`) with rear captive M3 hex nut pockets.
    """
    plate = Part.makeBox(92.0, 9.0, 77.0, App.Vector(-46.0, -21.2, 95.0))
    # Centered upper GT2 belt zip-tie blocks (`Y = -12.3..-3.2, Z = 159.4..172.0`) — 0.9mm clear above top V-wheels!
    zb_xl = Part.makeBox(21.0, 9.1, 12.6, App.Vector(-46.0, -12.3, 159.4))
    zb_xr = Part.makeBox(21.0, 9.1, 12.6, App.Vector(25.0, -12.3, 159.4))
    solid = plate.fuse(zb_xl).fuse(zb_xr)

    # GT2 belt slots centered on active strand `Y = -7.05..-6.48` (`Z = 161.1..166.7`, clear above pulley/idler lower flanges!)
    solid = solid.cut(Part.makeBox(18.0, 3.0, 6.2, App.Vector(-47.0, -7.8, 160.9)))
    solid = solid.cut(Part.makeBox(18.0, 3.0, 6.2, App.Vector(29.0, -7.8, 160.9)))
    # 4x Straight-Through Easy-Thread X Zip-Tie Slots (`X = ±41.5 & ±34.0`, 4.0mm wide):
    # - Cut ALL THE WAY front-to-back through `plate` + `zb` (`Y = -22.0..-2.5`, 19.5mm straight line, 0 blind walls!)
    # - Top horizontal slot (`Z = 167.5..170.5`) & bottom slot (`Z = 159.2..161.0`, clears top V-wheel `Z <= 158.5`)
    # - Belt-side clamping notch (`Y = -6.4..-2.5, Z = 159.2..170.5`) presses strap directly onto GT2 belt!
    for x_zt in (-41.5, -34.0, 34.0, 41.5):
        solid = solid.cut(Part.makeBox(4.0, 19.5, 3.0, App.Vector(x_zt - 2.0, -22.0, 167.5)))
        solid = solid.cut(Part.makeBox(4.0, 19.5, 1.8, App.Vector(x_zt - 2.0, -22.0, 159.2)))
        solid = solid.cut(Part.makeBox(4.0, 3.9, 11.3, App.Vector(x_zt - 2.0, -6.4, 159.2)))

    # 4x V-wheel axle bores
    for xw in (-32.0, 32.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, 14.0, App.Vector(xw, -23.0, 107.5), App.Vector(0, 1, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 14.0, App.Vector(xw, -23.0, 146.5), App.Vector(0, 1, 0)))

    # 4x Direct-Mount M3 bores + rear captive M3 hex nut pockets (fits `04E_Luckfox_Compact_Direct`)
    for xm in (-16.0, 16.0):
        for zm in (126.0, 138.0):
            solid = solid.cut(Part.makeCylinder(R_M3, 14.0, App.Vector(xm, -23.0, zm), App.Vector(0, 1, 0)))
            solid = solid.cut(make_hex_nut_pocket((xm, -12.1, zm), (0, -1, 0), flat_to_flat=5.8, depth=2.8))

    return solid.removeSplitter()


def make_part_04e_luckfox_compact_direct():
    """
    04E_Luckfox_Compact_Direct_x1.stl
    Ultra-compact direct-mount enclosure (`84.0 x 78.0 x 33.0 mm`, `Y = -107.5..-29.5`, `Z = 114..147`)
    with **TOOL-FREE MANUAL Z-HEIGHT ADJUSTMENT (`±20 mm = 40 mm` travel via `04H_Z_Rail` + 2x `04J` Thumb-Knobs!)**:
      - 2 sleek full-height side guide flanges (`X = ±38.3..±44.0, Y = -39.6..-29.5, Z = 114..147` in local frame
        shifted `-10mm` in Y during assembly!) wrap snugly around `04H`'s vertical rail cheeks (`0.3mm` sliding fit!).
      - ZERO hidden internal mount bolts -> assemble Luckfox/SC3336/Relay on your bench FIRST, then slide onto `04H`
        and lock both side `M3` thumb-knobs by hand in 2 seconds!
      - Dedicated FRONT `1-Ch 5V Relay` bay + `COB 60mm` pocket w/ `4x M3` screw-down retainer ring `04G`.
    """
    box = Part.makeBox(84.0, 78.0, 33.0, App.Vector(-42.0, -107.5, 114.0))
    # 2x **100% FLUSH** rear Z-guide flanges (coplanar with outer walls X = ±42.0 -> ZERO stepped bumps!).
    # Inner face sits at X = ±36.3 (0.30mm smooth slip fit over narrowed 72.0mm `04H_Z_Rail`!).
    flange_l = Part.makeBox(5.7, 10.1, 33.0, App.Vector(-42.0, -29.6, 114.0))
    flange_r = Part.makeBox(5.7, 10.1, 33.0, App.Vector(36.3, -29.6, 114.0))
    box = box.fuse(flange_l).fuse(flange_r)
    # Inner cavity: X = -38..+38 (76mm), Y = -103.5..-33.5 (70mm), Z = 122.0..149.0
    box = box.cut(Part.makeBox(76.0, 70.0, 28.0, App.Vector(-38.0, -103.5, 122.0)))

    # 4x Corner M3 Lid Pillars (tapped M3)
    for px0, hx in [(-38.0, -34.0), (30.0, 34.0)]:
        for py0, hy in [(-103.5, -99.5), (-41.5, -37.5)]:
            pillar = Part.makeBox(8.0, 8.0, 25.0, App.Vector(px0, py0, 122.0))
            box = box.fuse(pillar).cut(Part.makeCylinder(R_M3_TAP, 14.0, App.Vector(hx, hy, 134.0)))

    # Underside Screw-Retained Coaxial **COB 60mm** Ring-LED Pocket centered at (0, -68.5):
    # - Outer wall OD 62.0mm (R=31.0, snug fit for Angel Eyes COB 60-61mm) + inner centering wall ID 42.0mm (R=21.0)
    # - Pocket depth 5.5mm (Z = 114.0..119.5) fits real COB 60mm w/ frosted halo diffuser flush!
    # - ZERO fragile snap tabs! Instead, **4x symmetrical M3 self-tapping blind holes** (`Ø2.50 mm`, 6.5mm deep)
    #   at `0°, 90°, 180°, 270°` (`R = 33.5 mm`) clamp `04G_COB60_Retainer_Ring_4xM3_x1.stl` evenly with 4x M3x8!
    # - Connected wire channel feeds COB 12V leads straight from rim into the `6x6mm` hole up to the front Relay bay!
    cy = -68.5
    led_pocket = Part.makeCylinder(31.0, 5.6, App.Vector(0.0, cy, 113.9)).cut(
        Part.makeCylinder(21.0, 7.0, App.Vector(0.0, cy, 113.5))
    )
    box = box.cut(led_pocket)
    # 4x M3 self-tapping blind holes (`R = 33.5 mm` @ `0/90/180/270 deg`, 6.5mm deep into 8.0mm solid floor!)
    for dx_m3, dy_m3 in [(33.5, 0.0), (-33.5, 0.0), (0.0, 33.5), (0.0, -33.5)]:
        box = box.cut(Part.makeCylinder(R_M3_TAP, 7.0, App.Vector(dx_m3, cy + dy_m3, 113.5)))
    # Central optical camera baffle hole (Ø17mm)
    box = box.cut(Part.makeCylinder(8.5, 16.0, App.Vector(0.0, cy, 113.0)))
    # Wire exit groove connecting COB60 outer rim directly to the 6x6mm pass-through hole up into front Relay bay!
    box = box.cut(Part.makeBox(6.0, 14.0, 5.8, App.Vector(13.0, -100.0, 113.9)))
    box = box.cut(Part.makeBox(6.0, 6.0, 12.0, App.Vector(13.0, -95.0, 117.0)))

    # Dedicated FRONT 1-Ch 5V Relay Module Bay (`43x17x18.5mm` @ `X = -21.5..+21.5, Y = -102.0..-85.0`)
    # Completely CLEAR of `Luckfox` PCB (`Y = -63.8..-42.8`) and `SC3336` PCB (`Y = -80.5..-56.5`)!
    # 4x raised M2.5 mounting standoffs (`±19.0, -93.5 ± 6.0`) + low perimeter guide ribs (`2.0mm` tall)
    ry_mid = -93.5
    for dx_rl in (-19.0, 19.0):
        for dy_rl in (-6.0, 6.0):
            rl_st = Part.makeCylinder(2.5, 3.0, App.Vector(dx_rl, ry_mid + dy_rl, 121.8))
            box = box.fuse(rl_st).cut(Part.makeCylinder(R_M25, 6.0, App.Vector(dx_rl, ry_mid + dy_rl, 120.5)))
    # Side anti-shift keeper rails cradling the relay PCB cleanly
    box = box.fuse(Part.makeBox(2.0, 15.0, 4.0, App.Vector(-23.8, ry_mid - 7.5, 121.8)))
    box = box.fuse(Part.makeBox(2.0, 15.0, 4.0, App.Vector(21.8, ry_mid - 7.5, 121.8)))

    # 4x M2 Standoffs for SC3336 3MP Camera (`±9.5, cy ± 9.5`)
    for dx_cam in (-9.5, 9.5):
        for dy_cam in (-9.5, 9.5):
            st = Part.makeCylinder(2.2, 2.2, App.Vector(dx_cam, cy + dy_cam, 121.5))
            box = box.fuse(st).cut(Part.makeCylinder(R_M2, 6.0, App.Vector(dx_cam, cy + dy_cam, 120.5)))

    # 4x M2 Standoffs for Luckfox Pico Max RV1106 (`72x21` @ `Y = -53.3`, clear of rear pillars!)
    rv_cy = -53.3
    for dx_rv in (-33.5, 33.5):
        for dy_rv in (-8.0, 8.0):
            rst = Part.makeCylinder(2.8, 10.0, App.Vector(dx_rv, rv_cy + dy_rv, 121.5))
            box = box.fuse(rst).cut(Part.makeCylinder(R_M2, 13.0, App.Vector(dx_rv, rv_cy + dy_rv, 120.5)))

    # 2x Recessed Flush M3 Allen Socket Locking Bores through side Z-guide flanges (`Y = -24.5, Z = 136.0`)
    # Counterbored 2.2mm deep so `M3x14` socket heads sit **100% FLUSH** inside `X = ±42.0` (0 protruding knobs,
    # 0 clash with `02B`/`03`/`KW11` even at full Z = -20mm down-travel!).
    box = box.cut(Part.makeCylinder(R_M3, 10.0, App.Vector(-44.0, -24.5, 136.0), App.Vector(1, 0, 0)))
    box = box.cut(Part.makeCylinder(R_M3_CB, 2.3, App.Vector(-42.1, -24.5, 136.0), App.Vector(1, 0, 0)))
    box = box.cut(Part.makeCylinder(R_M3, 10.0, App.Vector(34.0, -24.5, 136.0), App.Vector(1, 0, 0)))
    box = box.cut(Part.makeCylinder(R_M3_CB, 2.3, App.Vector(39.8, -24.5, 136.0), App.Vector(1, 0, 0)))

    # Side Windows: +X RJ45, -X USB-C, +Y Top Conduit Cable Notch
    box = box.cut(Part.makeBox(8.0, 16.0, 13.0, App.Vector(36.0, rv_cy - 8.0, 132.5)))
    box = box.cut(Part.makeBox(8.0, 11.0, 6.5, App.Vector(-44.0, rv_cy - 5.5, 132.5)))
    box = box.cut(Part.makeBox(16.0, 8.0, 10.0, App.Vector(-8.0, -35.5, 139.0)))

    # Front & Left Cooling Louvers
    for iz in range(2):
        zc_l = 127.0 + iz * 7.5
        box = box.cut(Part.makeBox(42.0, 8.0, 3.2, App.Vector(-21.0, -109.5, zc_l)))
        box = box.cut(Part.makeBox(8.0, 26.0, 3.2, App.Vector(-44.0, -91.5, zc_l)))

    return box.removeSplitter()


def make_part_04h_z_rail_plate():
    """
    04H_Z_Rail_Plate_x1.stl
    Slimmer Flush-Fit Manual Z-Height Rail (`72.0 x 18.25 x 70.0 mm`, `Z = 98.0..168.0`, **`±20 mm = 40.0 mm` travel**):
      - Narrowed to **`72.0 mm` (`X = -36..+36`)** so `04E`'s side clamping walls stay **100% FLUSH** at `X = ±42.0`
        (zero stepped bumps, zero protruding knobs -> `0.000 mm3` clash at Z = -20 / 0 / +20 mm across full X travel!).
      - Bolts directly onto `04A_Direct`'s 4 existing `M3` holes (`X = ±16.0, Z = 126.0 & 138.0`) with
        4x recessed `M3x20` socket bolts (flush behind `04E`'s flat rear wall `Y = -39.5`!).
      - Left & Right `46 mm` vertical `M3` slots (`Z = 112..158`) with drop-in non-rotating **`M3` hex-nut tracks**.
      - Prints 100% flat on `Y = -39.5` face with ZERO supports!
    """
    spacer = Part.makeBox(50.0, 8.25, 34.0, App.Vector(-25.0, -29.5, 115.0))
    rail = Part.makeBox(72.0, 10.0, 70.0, App.Vector(-36.0, -39.5, 98.0))
    solid = spacer.fuse(rail)

    # 4x Flush Counterbored M3 mounting bolts aligned to `04A` (`X = ±16.0, Z = 126.0 & 138.0`)
    for xm in (-16.0, 16.0):
        for zm in (126.0, 138.0):
            solid = solid.cut(Part.makeCylinder(R_M3, 22.0, App.Vector(xm, -41.0, zm), App.Vector(0, 1, 0)))
            solid = solid.cut(Part.makeCylinder(R_M3_CB, 7.5, App.Vector(xm, -40.5, zm), App.Vector(0, 1, 0)))

    # Left & Right 46mm Vertical M3 Clamp Slots (`Z = 112..158`, `Y = -36.2..-32.8`) + captive M3 hex-nut tracks!
    for sx in (-1.0, 1.0):
        x_slot0 = 26.0 if sx > 0 else -37.0
        solid = solid.cut(Part.makeBox(11.0, 3.4, 46.0, App.Vector(x_slot0, -36.2, 112.0)))
        x_nut0 = 25.6 if sx > 0 else -28.4
        solid = solid.cut(Part.makeBox(2.8, 5.8, 58.0, App.Vector(x_nut0, -37.4, 111.0)))

    return solid.removeSplitter()


def make_part_04j_thumb_knob_m3():
    """
    04J_Thumb_Knob_M3_x2.stl
    Ergonomic knurled hand-tightening thumb knob (`Ø18.0 x 7.5 mm`, 12 grip flutes!) press-fitting over
    a standard `M3` socket/hex head (`M3x18` bolt) for tool-free camera height locking!
    """
    knob = Part.makeCylinder(9.0, 7.5, App.Vector(0.0, 0.0, 0.0))
    for k in range(12):
        ang = math.radians(k * 30.0)
        fl = Part.makeCylinder(1.15, 8.5, App.Vector(9.2 * math.cos(ang), 9.2 * math.sin(ang), -0.5))
        knob = knob.cut(fl)
    knob = knob.cut(Part.makeCylinder(R_M3, 10.0, App.Vector(0.0, 0.0, -1.0)))
    # Hex-head / socket-head pocket (`5.8 mm` A/F, `3.6 mm` deep) on outer face
    knob = knob.cut(make_hex_nut_pocket((0.0, 0.0, 7.6), (0, 0, -1), flat_to_flat=5.8, depth=3.6))
    return knob.removeSplitter()


def make_part_04g_cob60_retainer_ring():
    """
    04G_COB60_Retainer_Ring_4xM3_x1.stl
    Flat 1-piece screw-down retainer ring (`2.0 mm` thick, prints in ~4 min, ZERO supports!)
    clamping an Angel Eyes **`COB 60mm`** ring evenly onto `04E_Luckfox_Compact_Direct` with **4x M3x8 bolts**:
      - Main ring `OD 65.0 mm / ID 54.0 mm` grips the outer `3.0 mm` bezel edge while leaving the glowing
        diffuser surface (`Ø44..54 mm`) open & unblocked!
      - 4x rounded M3 screw ears at `0°, 90°, 180°, 270°` (`R = 33.5 mm`, `Ø3.4 mm` clearance bores).
      - Bottom wire notch clears COB 12V leads smoothly into `04E`'s wire exit groove!
    """
    cy = -68.5
    ring = Part.makeCylinder(32.5, 2.0, App.Vector(0.0, cy, 112.0)).cut(
        Part.makeCylinder(27.0, 4.0, App.Vector(0.0, cy, 111.0))
    )
    for dx_m3, dy_m3 in [(33.5, 0.0), (-33.5, 0.0), (0.0, 33.5), (0.0, -33.5)]:
        ear = Part.makeCylinder(4.6, 2.0, App.Vector(dx_m3, cy + dy_m3, 112.0))
        ring = ring.fuse(ear)
    for dx_m3, dy_m3 in [(33.5, 0.0), (-33.5, 0.0), (0.0, 33.5), (0.0, -33.5)]:
        ring = ring.cut(Part.makeCylinder(R_M3, 4.0, App.Vector(dx_m3, cy + dy_m3, 111.0)))
    # Wire exit pass-through notch aligned with `04E` groove (`X = 13..19, Y = -101..-94`)
    ring = ring.cut(Part.makeBox(5.5, 10.0, 4.0, App.Vector(13.25, -101.0, 111.0)))
    return ring.removeSplitter()


def make_part_04f_luckfox_compact_lid():
    """
    04F_Luckfox_Compact_Lid_3010_x1.stl
    Dust cover (`84.0 x 78.0 x 12.4 mm`, `Y = -107.5..-29.5`, `Z = 147.0..159.4`) for `04E_Compact_Direct`:
      - True full-depth **`10.0 mm` pocket** (`Z = 147.0..157.0`) fits standard off-the-shelf **`3010` (`30x30x10 mm`) 5V fan**
        with ZERO protrusion into `04E`'s PCB cavity!
      - Integrated `2.4 mm` protective finger grille (`Z = 157.0..159.4`).
      - Deepened M3 corner counterbores (`Z = 153.2..160.0`) keep standard `M3x12` lid bolts unchanged!
    """
    lid = Part.makeBox(84.0, 78.0, 12.4, App.Vector(-42.0, -107.5, 147.0))

    fx, fy = -6.0, -68.5
    lid = lid.cut(Part.makeBox(31.2, 31.2, 10.0, App.Vector(fx - 15.6, fy - 15.6, 146.9)))
    lid = lid.cut(Part.makeCylinder(13.5, 6.0, App.Vector(fx, fy, 156.0)))
    lid = lid.fuse(Part.makeBox(30.0, 2.5, 2.4, App.Vector(fx - 15.0, fy - 1.25, 157.0)))
    lid = lid.fuse(Part.makeBox(2.5, 30.0, 2.4, App.Vector(fx - 1.25, fy - 15.0, 157.0)))
    lid = lid.fuse(Part.makeCylinder(5.5, 2.4, App.Vector(fx, fy, 157.0)))
    for dx_f in (-12.0, 12.0):
        for dy_f in (-12.0, 12.0):
            lid = lid.cut(Part.makeCylinder(R_M3, 16.0, App.Vector(fx + dx_f, fy + dy_f, 145.0)))

    # Ø15mm spirit level recess at front-right (`X = 24, Y = -68.5`)
    lid = lid.cut(Part.makeCylinder(7.8, 2.4, App.Vector(24.0, fy, 157.2)))
    # Front exhaust vents
    for ix_v in range(3):
        lid = lid.cut(Part.makeBox(3.5, 12.0, 14.5, App.Vector(-18.0 + ix_v * 14.0, -97.5, 145.5)))

    # 4 corner M3 bolts (`±34, -99.5` & `±34, -37.5`) — deepened CBore keeps M3x12 bolt seat @ Z=153.2!
    for bx, by in [(-34.0, -99.5), (34.0, -99.5), (-34.0, -37.5), (34.0, -37.5)]:
        lid = lid.cut(Part.makeCylinder(R_M3, 16.0, App.Vector(bx, by, 145.0)))
        lid = lid.cut(Part.makeCylinder(R_M3_CB, 7.0, App.Vector(bx, by, 153.2)))

    return lid.removeSplitter()


def make_part_07_compact_kw11_mount():
    """
    07_KW11_Compact_MaxTravel_2020_x5.stl
    REAL flat-mount compact [KW11-3Z-2] bracket (`22.0 x 36.0 x 6.0 mm` base + raised seat):
      - Bolts straight down into the `2020` top T-slot (`X = 10.0, Y = 5.5 & 15.5`) with 2x open M5 bolts!
      - [KW11-3Z-2] body (`20.0 x 10.6 x 6.4 mm`) lays FLAT on top (`X = 0..20, Y = 25.0..35.6, Z = 6.0..12.4`)
        — completely BELOW the `Y`-belt plane (`Z = 65.7 mm`) with `3.3 mm` clearance!
      - Both `M2.5` screws drop STRAIGHT DOWN from `+Z` (top!) into 2 press-fit CAPTIVE `M2.5` hex nut pockets
        on the underside (`Z = 0.0..2.4`, trapped against the aluminum extrusion!) -> easiest possible assembly!
      - Hinged stainless roller lever faces `+Y` -> roller sits at `(X = 25.0, Y = 41.5, Z = 9.2)`.
      - 100% Flat bottom `Z = 0.0` -> prints in ~8 min with ZERO supports!
    """
    base = Part.makeBox(22.0, 36.0, 6.0, App.Vector(0.0, 0.0, 0.0))
    # Rear terminal-protection wall kept low (`Z = 0..6.0` flat) so 3 terminals are 100% open at Y=21..25!
    solid = base
    # 2x M5 vertical bolts into 2020 top T-slot (`X = 10.0, Y = 5.5 & 15.5`) — Ø10.1mm fits DIN 125 washer!
    for yh in (5.5, 15.5):
        solid = solid.cut(Part.makeCylinder(R_M5, 10.0, App.Vector(10.0, yh, -1.0)))
        solid = solid.cut(Part.makeCylinder(5.05, 4.0, App.Vector(10.0, yh, 3.0)))
    # 2x M2.5 vertical bores (`X = 5.25 & 14.75, Y = 28.2`) + underside captive hex nut pockets (5.05mm AF)
    for x_kw in (5.25, 14.75):
        solid = solid.cut(Part.makeCylinder(R_M25, 10.0, App.Vector(x_kw, 28.2, -1.0)))
        solid = solid.cut(make_hex_nut_pocket((x_kw, 28.2, -0.1), (0, 0, 1), flat_to_flat=5.05, depth=2.5))
    return solid.removeSplitter()


# ==============================================================================
# 02B & 03C. MONOLITHIC UNIFIED Y-GANTRY CARRIAGES (0 STEPS + TRANSVERSE X_MAX SWITCH)
# ==============================================================================
def make_part_02b_y_carriage_unified(mirror_right=False, with_xmax=False, z0=42.0):
    """
    02B_Y_Gantry_Carriage_Unified_Left_x1.stl & 03_Y_Gantry_Carriage_Right_WithXMax_x1.stl
    SINGLE UNIFIED MONOLITHIC CARRIAGE BLOCK (`32.2 x 100.0 x 116.9 mm` at `z0 = 42.0` for Step 56,
    keeping `xb_z0 = 117.0` camera height unchanged, ZERO multi-step ledges!):
      - Continuous flat front (`Y = -50.0`), continuous flat back (`Y = +50.0`), continuous flat
        top deck (`Z = 116.85`), continuous flat inner wall (`X = 0.0`), and 100% coplanar flat
        outer back (`X = ±32.2`) printing dead-flat on `Z_print = 0` with ZERO supports!
      - On Right (`with_xmax=True`), the transverse (`90°` Y-oriented) [KW11-3Z-2] `X_Max` switch
        bolts directly onto the flat `Z = 116.85` top deck (`X = -20.7, Y = -36.45 & -26.95`).
    """
    dz = z0 - 30.0  # +12.0 mm shift for Step 56 Y-rail clearance while keeping X-beam @ Z=117.0!
    outer_plate = Part.makeBox(10.0, 100.0, 108.85 - dz, App.Vector(22.2, -50.0, 8.0 + dz))
    upper_block = Part.makeBox(32.2, 100.0, 43.85 - dz, App.Vector(0.0, -50.0, 73.0 + dz))
    belt_under = Part.makeBox(16.4, 100.0, 11.5, App.Vector(15.8, -50.0, 61.5 + dz))
    # Thick lower zip-tie floor outside V-wheels (|Y| = 38.5..50.0, Z = 69.5..73.6 -> 3.3mm floor below lower slot!)
    belt_floor_f = Part.makeBox(16.4, 11.5, 4.1, App.Vector(15.8, -50.0, 57.5 + dz))
    belt_floor_r = Part.makeBox(16.4, 11.5, 4.1, App.Vector(15.8, 38.5, 57.5 + dz))
    rear_clamp = Part.makeBox(32.2, 14.0, 20.05, App.Vector(0.0, 10.15, 116.85))
    solid = outer_plate.fuse(upper_block).fuse(belt_under).fuse(belt_floor_f).fuse(belt_floor_r).fuse(rear_clamp)

    # Smooth cylindrical clearance arches over top V-wheel brass spacers (Y = ±26.0, Z = 59.5+dz, X <= 22.2)
    for yw in (-26.0, 26.0):
        solid = solid.cut(Part.makeCylinder(6.0, 8.2, App.Vector(14.0, yw, 59.5 + dz), App.Vector(1, 0, 0)))

    # Cut Enclosed GT2 Belt Loop Channels + anti-slip GT2 teeth (at Y-belt plane Z = z0 + 36)
    solid = solid.cut(Part.makeBox(2.9, 20.8, 6.3, App.Vector(17.8, -51.0, 65.7 + dz)))
    solid = solid.cut(Part.makeBox(2.9, 20.8, 6.3, App.Vector(17.8, 30.2, 65.7 + dz)))
    solid = solid.cut(Part.makeBox(5.7, 9.2, 8.2, App.Vector(15.0, -39.4, 63.8 + dz)))
    solid = solid.cut(Part.makeBox(5.7, 9.2, 8.2, App.Vector(15.0, 30.2, 63.8 + dz)))
    solid = solid.cut(Part.makeBox(3.0, 9.6, 6.3, App.Vector(15.0, -49.0, 65.7 + dz)))
    solid = solid.cut(Part.makeBox(3.0, 9.6, 6.3, App.Vector(15.0, 39.4, 65.7 + dz)))
    for k in range(8):
        yf_c = -48.0 + k * 2.0
        yr_c = 34.0 + k * 2.0
        solid = solid.fuse(Part.makeBox(0.55, 0.84, 6.1, App.Vector(20.20, yf_c - 0.42, 65.8 + dz)))
        solid = solid.fuse(Part.makeBox(0.55, 0.84, 6.1, App.Vector(20.20, yr_c - 0.42, 65.8 + dz)))

    # 4x Straight-Through Easy-Thread Zip-Tie Slots (`Y = ±46.6 & ±41.2`, 3.6 x 3.2 mm):
    # - Straight horizontal top slot (`X = 15..33, Z = 85.4..88.6`) & bottom slot (`X = 15..33, Z = 72.8..76.0`)
    #   pass straight out the inner flat face `X = 32.2` (ZERO blind 90° corners!).
    # - Flush 2.0mm-deep vertical strap groove on `X = 32.2` (`X = 30.2..33.0, Z = 72.8..88.6`) keeps the
    #   nylon strap 1.0mm BELOW `X = 32.2` -> 1.6+ mm clear of the return GT2 belt (`X = 32.98..33.55`).
    # - Front vertical clamping notch (`X = 15.0..18.0, Z = 72.8..88.6`) lets the strap press directly onto GT2 belt!
    # - Thick 3.3mm bottom floor (`Z = 69.5..72.8`), 1.7mm lower web, 1.4mm upper web, 9.45mm backing block.
    for y_zt in (-46.6, -41.2, 41.2, 46.6):
        solid = solid.cut(Part.makeBox(18.0, 3.6, 3.2, App.Vector(15.0, y_zt - 1.8, 73.4 + dz)))
        solid = solid.cut(Part.makeBox(18.0, 3.6, 3.2, App.Vector(15.0, y_zt - 1.8, 60.8 + dz)))
        solid = solid.cut(Part.makeBox(2.8, 3.6, 15.8, App.Vector(30.2, y_zt - 1.8, 60.8 + dz)))
        solid = solid.cut(Part.makeBox(3.0, 3.6, 15.8, App.Vector(15.0, y_zt - 1.8, 60.8 + dz)))

    # 4x V-Wheel Axle Bores shifted to Y = ±26.0 -> opens WIDE clear zip-tie space at ±41.8 & ±46.8!
    for yw in (-26.0, 26.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, 18.0, App.Vector(17.0, yw, 20.5 + dz), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 18.0, App.Vector(17.0, yw, 59.5 + dz), App.Vector(1, 0, 0)))

    # 1x Vertical M5 X-beam bottom bolt (`X = 11.0, Y = 0.0, Z_seat = 108.0`) + 2x Horizontal M5 rear bolts (`Z = 127.0`)
    solid = solid.cut(Part.makeCylinder(R_M5, 48.0 - dz, App.Vector(11.0, 0.0, 71.0 + dz), App.Vector(0, 0, 1)))
    solid = solid.cut(Part.makeCylinder(R_M5_CB, 37.0 - dz, App.Vector(11.0, 0.0, 71.0 + dz), App.Vector(0, 0, 1)))
    for xs in (8.5, 23.5):
        solid = solid.cut(Part.makeCylinder(R_M5, 18.0, App.Vector(xs, 9.0, 127.0), App.Vector(0, 1, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 6.5, App.Vector(xs, 19.15, 127.0), App.Vector(0, 1, 0)))

    if mirror_right:
        solid = solid.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))

    if with_xmax:
        sx = -1.0 if mirror_right else 1.0
        for y_kw in (-36.45, -26.95):
            solid = solid.cut(Part.makeCylinder(R_M25, 12.0, App.Vector(sx * 20.7, y_kw, 105.5)))

    return solid.removeSplitter()


def make_part_03_y_carriage_right_with_xmax():
    """03_Y_Gantry_Carriage_Right_WithXMax_x1.stl — Unified 0-step Right Carriage with transverse X_Max switch."""
    return make_part_02b_y_carriage_unified(mirror_right=True, with_xmax=True, z0=42.0)


def make_part_10a_modular_control_box(z_slot=51.95):
    """
    10A_Modular_Control_Box_2Ears_x1.stl
    DETACHABLE Standalone Control & 12V PSU Cabinet (`136.0 x 228.0 x 56.0 mm`) with:
      - Clean standalone flat bottom (`Z = 0.0`) so it sits neatly on the desk/table OFF the frame!
      - 2 integrated clip-on/bolt-on **2020 frame-mounting ears (`2 tai bắt rãnh nhôm`)** on the `+X` face
        (`X = 136.0..144.0`, `Y = 14..42` & `186..214`, `Z = 0..62.0`, 1x horizontal M5 T-nut bolt per ear
        at `Z = z_slot = 51.95`!) so you can attach or detach the entire cabinet with just 2 screws!
      - Compatible with `10B_Full_Driver_And_12V_PSU_Vent_Lid_x1` (identical `128x228` lid holes!).
    """
    W_b, L, L_drv, H = 136.0, 228.0, 116.0, 56.0
    wall, floor_t = 4.0, 4.5
    ear_h = max(H, z_slot + 10.0)

    box = Part.makeBox(W_b, L, H, App.Vector(0.0, 0.0, 0.0))
    box = box.cut(Part.makeBox(W_b - 2 * wall, L_drv - 6.0, H + 4.0, App.Vector(wall, wall, floor_t)))
    box = box.cut(Part.makeBox(W_b - 2 * wall, L - L_drv - 6.0, H + 4.0, App.Vector(wall, L_drv + 2.0, floor_t)))

    # Add 2 clean standalone-friendly side mounting ears (X = 136..146, Y = 14..42 & 186..214, Z = 0..62)
    # Plus 2 solid internal corner screw bosses matching 10B lid (`X = 8 & 124, Y = 8, 116, 220`)
    for py_e in (14.0, 186.0):
        box = box.fuse(Part.makeBox(10.0, 28.0, ear_h, App.Vector(W_b - 0.1, py_e, 0.0)))
        # Open top-side wrench & M5 socket-head recess (`X = 130..136, Z = 44.5..63`) so bolt head & washer seat cleanly!
        box = box.cut(Part.makeBox(6.0, 13.0, ear_h, App.Vector(W_b - 6.0, py_e + 7.5, 44.5)))
        box = box.cut(Part.makeCylinder(R_M5, 16.0, App.Vector(W_b - 2.0, py_e + 14.0, z_slot), App.Vector(1, 0, 0)))

    for px0, hx in [(wall, wall + 4.0), (120.0, 124.0)]:
        for py0, hy in [(wall, wall + 4.0), (112.0, 116.0), (L - 12.0, L - 8.0)]:
            pillar = Part.makeBox(8.0, 8.0, H - floor_t, App.Vector(px0, py0, floor_t))
            box = box.fuse(pillar).cut(Part.makeCylinder(R_M3_TAP, 16.0, App.Vector(hx, hy, H - 14.0)))

    # Internal PSU & Driver PCB standoffs (12V 10A PSU + LM2576 + ULN2803 + 3x Step57 driver breakouts)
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

    # Internal wire pass-through, AC cord hole, power switch cutout, front/rear cable ports, cooling louvers
    box = box.cut(Part.makeBox(92.0, 10.0, 36.0, App.Vector(20.0, L_drv - 5.0, 10.0)))
    box = box.cut(Part.makeCylinder(R_AC_CORD, 14.0, App.Vector(26.0, L - 10.0, 24.0), App.Vector(0, 1, 0)))
    box = box.cut(Part.makeBox(19.4, 14.0, 13.2, App.Vector(52.0, L - 10.0, 18.0)))
    box = box.cut(Part.makeBox(28.0, 12.0, 22.0, App.Vector(84.0, -2.0, 28.0)))
    box = box.cut(Part.makeBox(20.0, 14.0, 16.0, App.Vector(90.0, L - 10.0, 36.0)))
    for iy in range(5):
        box = box.cut(Part.makeBox(10.0, 4.0, 26.0, App.Vector(-2.0, 18.0 + iy * 19.0, 16.0)))
        box = box.cut(Part.makeBox(10.0, 4.5, 28.0, App.Vector(-2.0, 128.0 + iy * 19.0, 14.0)))
    return box.removeSplitter()


def make_part_10a_tb6600_box(z_slot=51.95):
    """
    10A_TB6600_PSU_Box_2Ears_x1.stl
    FULL-SPEC Standalone Control & Power Cabinet (`224.0 x 230.0 x 58.0 mm`, +10mm mounting ears = `234.0 x 230.0 mm`,
    fits flat on 1 single Bambu Lab A1 `256x256` build plate!):
      - Left zone: real standard **`12V/24V 10A` Honeycomb PSU (`98 x 159 x 42 mm`)** + **`LM2576` (`44x30`)**
        + **`ULN2803` (`38x30`)** with dedicated `14 mm` central wiring alley!
      - Right zone: **3x real `TB6600` (`4A`) Step 57 / NEMA 23 Drivers (`96 x 56 x 33 mm` each)** with **`10 mm`
        cooling air gaps** between drivers + **5-Ch `KW11` Domino terminal strip** (`52x10 mm`)!
      - 2 integrated `2020` mounting ears (`X = 224..234, Y = 14..42 & 188..216, Z = 0..62`) for optional attach/detach.
      - 6 blind `R_M3_TAP` (`Ø2.50 mm`) lid pillars matching `10B_TB6600_PSU_Lid_x1.stl`.
    """
    W_b, L, H = 224.0, 230.0, 58.0
    wall, floor_t = 4.0, 4.5
    ear_h = max(H, z_slot + 10.0)

    box = Part.makeBox(W_b, L, H, App.Vector(0.0, 0.0, 0.0))
    box = box.cut(Part.makeBox(W_b - 2 * wall, L - 2 * wall, H + 4.0, App.Vector(wall, wall, floor_t)))

    # 2x detachable 2020 mounting ears on +X face (X = 224..234 -> 234.0mm total, fits Bambu A1!)
    for py_e in (14.0, 188.0):
        box = box.fuse(Part.makeBox(10.0, 28.0, ear_h, App.Vector(W_b - 0.1, py_e, 0.0)))
        box = box.cut(Part.makeBox(6.0, 13.0, ear_h, App.Vector(W_b - 6.0, py_e + 7.5, 44.5)))
        box = box.cut(Part.makeCylinder(R_M5, 16.0, App.Vector(W_b - 2.0, py_e + 14.0, z_slot), App.Vector(1, 0, 0)))

    # Low heat-isolation divider wall between PSU left zone (X=4..111) & TB6600 right zone (X=114.5..220) w/ wire cutouts
    box = box.fuse(Part.makeBox(3.0, L - 16.0, 26.0, App.Vector(111.5, 8.0, floor_t)))
    for wy_cut in (30.0, 110.0, 180.0):
        box = box.cut(Part.makeBox(8.0, 28.0, 20.0, App.Vector(109.0, wy_cut, 12.0)))

    # 6x M3 self-tapping lid pillars (Ø2.50mm tap bore, flush top Z = 58.0) placed in OPEN alleys (0 clash w/ PSU & TB6600!)
    lid_pillars = [
        (4.0, 4.0), (4.0, 46.0), (4.0, L - 12.0),
        (W_b - 12.0, 4.0), (W_b - 12.0, 135.0), (W_b - 12.0, L - 12.0),
    ]
    for px0, py0 in lid_pillars:
        pillar = Part.makeBox(8.0, 8.0, H - floor_t, App.Vector(px0, py0, floor_t))
        box = box.fuse(pillar).cut(Part.makeCylinder(R_M3_TAP, 16.0, App.Vector(px0 + 4.0, py0 + 4.0, H - 14.0)))

    # Stand-offs for LM2576 (X=13..57, Y=12..42) & ULN2803 (X=64..102, Y=12..42)
    pcb_m25 = []
    for x_lm in (16.5, 53.5):
        for y_lm in (15.5, 38.5):
            pcb_m25.append((x_lm, y_lm))
    for x_ul in (67.5, 98.5):
        for y_ul in (15.5, 38.5):
            pcb_m25.append((x_ul, y_ul))
    for sx, sy in pcb_m25:
        st = Part.makeCylinder(2.8, 3.0, App.Vector(sx, sy, floor_t))
        box = box.fuse(st).cut(Part.makeCylinder(R_M25, 5.5, App.Vector(sx, sy, floor_t - 1.0)))

    # 4x M3-tap raised standoffs for standard `12V 10A` PSU (`98 x 159 x 42` @ `X=12.4..110.4, Y=58..217`)
    for px_p in (22.4, 100.4):
        for py_p in (82.0, 182.0):
            st_p = Part.makeCylinder(3.6, 2.0, App.Vector(px_p, py_p, floor_t))
            box = box.fuse(st_p).cut(Part.makeCylinder(R_M3_TAP, 6.0, App.Vector(px_p, py_p, floor_t - 1.0)))

    # 3x TB6600 (`96 x 56 x 33`) raised standoff pads @ `X=115.6..211.6`, `Y = 12..68, 78..134, 144..200`
    for y_tb in (12.0, 78.0, 144.0):
        for dx_tb in (6.0, 90.0):
            for dy_tb in (7.0, 49.0):
                st_tb = Part.makeCylinder(3.6, 2.0, App.Vector(115.6 + dx_tb, y_tb + dy_tb, floor_t))
                box = box.fuse(st_tb).cut(Part.makeCylinder(R_M3_TAP, 6.0, App.Vector(115.6 + dx_tb, y_tb + dy_tb, floor_t - 1.0)))

    # Cable Ports & AC Cord/Switch Cutouts + Cooling Louvers on BOTH Left (-X) & Right (+X) walls!
    box = box.cut(Part.makeCylinder(R_AC_CORD, 14.0, App.Vector(34.0, L - 10.0, 26.0), App.Vector(0, 1, 0)))
    box = box.cut(Part.makeBox(19.4, 14.0, 13.2, App.Vector(64.0, L - 10.0, 20.0)))
    # Front conduit exit port (`X=124..154, Z=26..48`) + Rear motor harness port (`X=124..158, Z=30..50`)
    box = box.cut(Part.makeBox(30.0, 12.0, 22.0, App.Vector(124.0, -2.0, 26.0)))
    box = box.cut(Part.makeBox(34.0, 12.0, 20.0, App.Vector(124.0, L - 10.0, 30.0)))
    for iy in range(6):
        box = box.cut(Part.makeBox(10.0, 4.5, 28.0, App.Vector(-2.0, 62.0 + iy * 26.0, 16.0)))
    for iy in range(5):
        box = box.cut(Part.makeBox(10.0, 4.5, 26.0, App.Vector(W_b - 6.0, 52.0 + iy * 26.0, 16.0)))

    return box.removeSplitter()


def make_part_10b_tb6600_lid():
    """
    10B_TB6600_PSU_Lid_x1.stl
    Full-width `223.8 x 230.0 x 4.0 mm` vented top cover matching `10A_TB6600_PSU_Box_2Ears_x1`
    (0.1mm ear clearance, 6x M3 counterbored screws, dual cooling louver zones over PSU & 3x TB6600!).
    """
    W_lid, L_lid, T = 223.8, 230.0, 4.0
    lid = Part.makeBox(W_lid, L_lid, T, App.Vector(0.0, 0.0, 0.0))
    for cx, cy in [(8.0, 8.0), (8.0, 50.0), (8.0, L_lid - 8.0), (216.0, 8.0), (216.0, 139.0), (216.0, L_lid - 8.0)]:
        lid = lid.cut(Part.makeCylinder(R_M3, T + 4.0, App.Vector(cx, cy, -1.0)))
        lid = lid.cut(Part.makeCylinder(R_M3_CB, 2.0, App.Vector(cx, cy, 2.2)))

    # Left vent louvers over 12V 10A PSU + LM2576/ULN2803
    for iy in range(7):
        lid = lid.cut(Part.makeBox(76.0, 5.0, T + 4.0, App.Vector(20.0, 56.0 + iy * 22.0, -1.0)))
    # Right vent louvers over 3x TB6600 heatsinks
    for iy in range(8):
        lid = lid.cut(Part.makeBox(74.0, 5.0, T + 4.0, App.Vector(128.0, 24.0 + iy * 22.0, -1.0)))

    return lid.removeSplitter()


def make_part_13_y_top_wheel_spacer():
    """
    13_TruCan_ConLanTren_Y_In3D_x4.stl
    3D-Printed Stepped Concentric Spacer for the **2 TOP Y-axis V-Wheels per carriage** (4 pcs total across Y1+Y2):
      - Replaces BOTH the `1.0 mm` precision shim AND the `6.0 mm` fixed spacer in 1 solid printed part (`7.0 mm` tall!).
      - `Ø7.8 mm x 1.0 mm` tip contacts ONLY the inner rotating race of the `625ZZ` bearing (never rubs the dust shield!).
      - `Ø11.0 mm x 6.0 mm` rigid barrel spreads M5 clamping load over 2x area against `02B`/`03` (fits cleanly inside
        the `Ø12.0 mm` top V-wheel clearance arch with `0.5 mm` radial gap!).
      - `Ø5.30 mm` bore slips cleanly over the M5 V-wheel axle bolt.
      - Prints flat on its wide `Ø11.0 mm` base (`Z_print = 0`), ZERO supports (use 100% infill / 4 walls PETG!).
    """
    barrel = Part.makeCylinder(5.50, 6.00, App.Vector(0.0, 0.0, 0.0))
    tip = Part.makeCylinder(3.90, 1.00, App.Vector(0.0, 0.0, 6.00))
    spacer = barrel.fuse(tip).cut(Part.makeCylinder(2.65, 8.00, App.Vector(0.0, 0.0, -0.50)))
    return spacer.removeSplitter()


def make_part_10b_modular_lid_136():
    """
    10B_Modular_Control_Box_Lid_136_x1.stl
    Full-width `136.0 x 228.0 x 4.0 mm` vented lid covering `10A_Modular_Control_Box_2Ears_x1`
    completely flush on all 4 edges (fixes old 8.0mm right-edge overhang gap!).
    """
    W_lid, L_lid, T = 135.8, 228.0, 4.0
    lid = Part.makeBox(W_lid, L_lid, T, App.Vector(0.0, 0.0, 0.0))
    for cx in (8.0, 124.0):
        for cy in (8.0, 116.0, L_lid - 8.0):
            lid = lid.cut(Part.makeCylinder(R_M3, T + 4.0, App.Vector(cx, cy, -1.0)))
            lid = lid.cut(Part.makeCylinder(R_M3_CB, 2.0, App.Vector(cx, cy, 2.2)))

    for iy in range(5):
        lid = lid.cut(Part.makeBox(88.0, 4.5, T + 4.0, App.Vector(22.0, 20.0 + iy * 18.0, -1.0)))
    for iy in range(5):
        lid = lid.cut(Part.makeBox(88.0, 5.0, T + 4.0, App.Vector(22.0, 132.0 + iy * 18.0, -1.0)))

    return lid.removeSplitter()


def make_part_05c_step57_y_motor_mount(mirror_right=False):
    """
    05C_Step57_Y_Motor_Mount_Left_x1.stl & Right_x1.stl
    Heavy-duty solid-block **Step 57 (NEMA 23 / 57BYGH, 57.0x57.0 mm flange, 47.14x47.14 mm holes, Ø38.1 mm boss)**
    Y-axis motor mount clamping BOTH perpendicular faces of `Rear_Crossbar`:
      - Shaft center `(mcx = 26.5, mcy = 50.0)` sits as close to the `2020` bar as physically possible (`1.4 mm` clearance!).
      - 4x counterbored M5 flange holes (`±23.57 mm`, Ø5.2 mm thru / Ø9.6 mm CBore) + `Ø39.6 mm` pilot boss bore.
      - 3x Top vertical M5 + 1x Rear horizontal M5 bolts locking `Rear_Crossbar`.
      - 100% Flat top `Z = 34.0` prints upside-down on `Z_print = 0` with ZERO supports!
    """
    top_deck = Part.makeBox(77.5, 80.5, 13.85, App.Vector(-3.5, 0.0, 20.15))
    side_pillar = Part.makeBox(18.8, 52.0, 34.0, App.Vector(55.2, 20.15, 0.0))
    block = top_deck.fuse(side_pillar)

    mcx, mcy = 26.5, 50.0
    block = block.cut(Part.makeCylinder(19.8, 20.0, App.Vector(mcx, mcy, 18.0)))
    for dx in (-23.57, 23.57):
        for dy in (-23.57, 23.57):
            block = block.cut(Part.makeCylinder(2.60, 20.0, App.Vector(mcx + dx, mcy + dy, 18.0)))
            block = block.cut(Part.makeCylinder(4.80, 6.0, App.Vector(mcx + dx, mcy + dy, 29.0)))

    for xh in (14.0, 39.0, 64.5):
        block = block.cut(Part.makeCylinder(R_M5, 20.0, App.Vector(xh, 10.0, 18.0)))
        block = block.cut(Part.makeCylinder(4.95, 6.0, App.Vector(xh, 10.0, 29.2)))
    block = block.cut(Part.makeCylinder(R_M5, 60.0, App.Vector(64.5, 18.0, 10.0), App.Vector(0, 1, 0)))
    block = block.cut(Part.makeCylinder(4.95, 44.0, App.Vector(64.5, 31.2, 10.0), App.Vector(0, 1, 0)))

    if mirror_right:
        block = block.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))

    return block.removeSplitter()


def make_part_06c_flush_y_idler_block():
    """
    06C_GT2_OnTop_Flush_Y_Idler_2020_x2.stl
    ULTRA-COMPACT OPEN-TOP Y-Idler sitting **DIRECTLY ON TOP OF `Front_Crossbar`** (`53.0 x 20.0 x 14.0 mm`!):
      - Zero forward overhang past `Y = -20.1` (`40.0 mm` closer to the frame than old `64 mm` cantilever block!).
      - Zero roof covering the pulley -> drop-in `GT2` idler & belt!
      - 100% Left-Right Symmetrical (`X = 0..53.0`, axle centered at `(26.5, -10.1)` straight into the `2020` top T-nut!).
      - 2x open vertical M5 clamping bolts (`X = 8.0 & 45.0, Y = -10.1`) + 1x central M5 axle bolt straight into aluminum T-nut!
    """
    block = Part.makeBox(53.0, 20.0, 14.0, App.Vector(0.0, -20.1, 0.0))
    # Central M5 clearance bore passing straight down into a metal `2020` T-nut inside `Front_Crossbar`!
    block = block.cut(Part.makeCylinder(R_M5, 18.0, App.Vector(26.5, -10.1, -1.0)))
    for xh in (8.0, 45.0):
        block = block.cut(Part.makeCylinder(R_M5, 18.0, App.Vector(xh, -10.1, -1.0)))
        block = block.cut(Part.makeCylinder(4.95, 6.0, App.Vector(xh, -10.1, 9.0)))
    return block.removeSplitter()


def make_part_05_outboard_x_motor_mount():
    """
    05B_Step57_Centered_X_Mount_2020_x1.stl
    **CENTERED ON THE X-BEAM AXIS (`Y = 0.0`, `0.0 mm` cantilever offset!)**
    Heavy-duty NEMA 23 / Step 57 X-axis motor mount (`X = -61..26`, `Y = -30..+30`, `Z = 0..36.0`):
      - Shaft center `(-31.0, 0.0)` sits **DEAD-ON the `X_Gantry_Beam` centerline** -> zero twist!
      - Solid `27 mm` top riser (`Z = 20.1..28.1`) + full-height front vertical clamping cheek
        (`Y = -18.0..-10.1, Z = 0.0..28.1`, 100% clear of `02B`!).
      - 4x M5 bolts (2x vertical top + 2x horizontal front @ `X = 7.0 & 19.0`).
      - 4x counterbored M5 NEMA 23 flange holes (`±23.57 mm`, Ø5.2 mm thru / Ø9.6 mm CBore) + `Ø39.6 mm` boss.
    """
    top_deck = Part.makeBox(87.0, 60.0, 8.0, App.Vector(-61.0, -30.0, 28.0))
    riser = Part.makeBox(27.0, 20.0, 8.0, App.Vector(-1.0, -10.0, 20.1))
    front_cheek = Part.makeBox(27.0, 8.0, 28.1, App.Vector(-1.0, -18.1, 0.0))
    solid = top_deck.fuse(riser).fuse(front_cheek)

    mcx, mcy = -31.0, 0.0
    solid = solid.cut(Part.makeCylinder(19.8, 14.0, App.Vector(mcx, mcy, 24.0)))
    for dx in (-23.57, 23.57):
        for dy in (-23.57, 23.57):
            solid = solid.cut(Part.makeCylinder(2.60, 14.0, App.Vector(mcx + dx, mcy + dy, 24.0)))
            solid = solid.cut(Part.makeCylinder(4.80, 4.0, App.Vector(mcx + dx, mcy + dy, 32.5)))

    # 2x Top VERTICAL M5 bolts + 2x Front HORIZONTAL M5 bolts (`X = 7.0 & 19.0`)
    for xh in (7.0, 19.0):
        solid = solid.cut(Part.makeCylinder(R_M5, 20.0, App.Vector(xh, 0.0, 18.0)))
        solid = solid.cut(Part.makeCylinder(4.95, 7.5, App.Vector(xh, 0.0, 29.2)))
        solid = solid.cut(Part.makeCylinder(R_M5, 22.0, App.Vector(xh, -20.0, 10.0), App.Vector(0, 1, 0)))
        solid = solid.cut(Part.makeCylinder(4.95, 6.0, App.Vector(xh, -19.0, 10.0), App.Vector(0, 1, 0)))
    return solid.removeSplitter()


def make_part_06_outboard_x_idler_block():
    """
    06B_GT2_OnTop_Flush_X_Idler_2020_x1.stl
    ULTRA-COMPACT **CENTERED ON TOP OF `X_Gantry_Beam`** (`32.0 x 20.0 x 22.0 mm`!):
      - Zero overhang in X (flush with `X = 500`), zero overhang in Y (centered at `Y = gy`!).
      - Open-top pulley seat (`Z = 159.0` -> belt `160.2..165.8` dead aligned with centered Step 57!).
      - 1x M5 vertical top T-slot bolt (`X = 6.0`) + 1x M5 center idler axle bolt (`X = 22.0`) straight into `2020` T-nuts!
      - Anti-twist T-slot bottom alignment key (`5.8 x 1.6 mm`).
    """
    block = Part.makeBox(32.0, 20.0, 22.0, App.Vector(0.0, -10.0, 0.0))
    lug = Part.makeBox(32.0, 5.8, 1.6, App.Vector(0.0, -2.9, -1.6))
    block = block.fuse(lug)
    block = block.cut(Part.makeCylinder(R_M5, 26.0, App.Vector(22.0, 0.0, -2.5)))
    block = block.cut(Part.makeCylinder(R_M5, 26.0, App.Vector(6.0, 0.0, -2.5)))
    block = block.cut(Part.makeCylinder(4.95, 14.0, App.Vector(6.0, 0.0, 9.0)))
    return block.removeSplitter()
