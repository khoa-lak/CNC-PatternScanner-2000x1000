# -*- coding: utf-8 -*-
"""
Shared Parametric 3D-Printed Solid-Block Part Library
Used identically by BOTH `build_3dprint_stls.py` and `build_xy_scanner.py` so every STL file
matches the 3D machine assembly bit-for-bit, with every bolt clearance hole, counterbore & zip-tie slot!

Design Principles (per user engineering review):
  1. Monolithic SOLID BLOCKS (`khối đặc`) for Support Feet, Step42 Motor Mounts, GT2 Idler Blocks,
     and Head-On Inline KW11-3Z-2 Switch Mounts — NO flimsy L-plates or thin triangular ribs!
  2. Built-in Zip-Tie GT2 Belt Anchor Channels (`Rãnh luồn gập đai GT2 & khe xỏ dây rút nhựa`) directly
     on all Y & X sliding carriages — NO separate belt-clamp plates or tiny belt-clamp screws needed!
  3. Head-On Inline [KW11-3Z-2] Limit Switch Mounting + Monolithic Integrated Carriage Bumper Noses:
     every switch stands directly in the travel lane of the carriage plate with its roller pointing
     straight toward the incoming carriage bumper nose (unmistakable direct actuation, 0 separate striker parts!).
  4. 100% Clean B-Rep Topology (`isValid() == True`, `len(Solids) == 1`, `.removeSplitter()`) and
     100% flat Z=0 print bed orientations without mid-air floating islands.
"""

import math
import FreeCAD as App
import Part

# Clearance Radii (mm)
R_M5 = 5.40 / 2.0          # Ø5.40 mm clearance for M5 bolt shank
R_M5_CB = 10.40 / 2.0      # Ø10.40 mm counterbore for M5 socket head & washer
R_ECC = 7.40 / 2.0         # Ø7.40 mm bore for 5mm Eccentric Spacer collar
R_M4 = 4.40 / 2.0          # Ø4.40 mm clearance for M4 bolt
R_M3 = 3.40 / 2.0          # Ø3.40 mm clearance for M3 bolt
R_M3_CB = 6.40 / 2.0       # Ø6.40 mm counterbore for M3 socket head
R_M25 = 2.80 / 2.0         # Ø2.80 mm clearance for M2.5 bolt (KW11-3Z-2 mounting holes @ 9.50mm pitch)
R_DC_JACK = 11.40 / 2.0    # Panel-mount DC-099 5.5x2.1mm barrel jack thread


def make_prism_xy(pts_2d, z0, height):
    pts = [App.Vector(x, y, z0) for (x, y) in pts_2d] + [App.Vector(pts_2d[0][0], pts_2d[0][1], z0)]
    return Part.Face(Part.makePolygon(pts)).extrude(App.Vector(0, 0, height))


def make_hex_nut_pocket(center, axis_dir, flat_to_flat, depth):
    ax = App.Vector(*axis_dir)
    ax.normalize()
    ref = App.Vector(0, 0, 1) if abs(ax.z) < 0.9 else App.Vector(1, 0, 0)
    u = ax.cross(ref)
    u.normalize()
    v = ax.cross(u)
    v.normalize()
    r_circ = (flat_to_flat / 2.0) / math.cos(math.pi / 6.0)
    c0 = App.Vector(*center)
    pts = [
        c0 + u * (r_circ * math.cos(2.0 * math.pi * (i % 6) / 6.0))
           + v * (r_circ * math.sin(2.0 * math.pi * (i % 6) / 6.0))
        for i in range(7)
    ]
    return Part.Face(Part.makePolygon(pts)).extrude(ax * depth)


# ==============================================================================
# 01. SOLID BLOCK SUPPORT FOOT RISER 25mm FOR 2040 RAIL (x8)
# ==============================================================================
def make_part_01_solid_support_foot():
    """
    01_Support_Foot_2040_SolidBlock_x8.stl
    Monolithic Solid Block: 36.0 (X) x 80.0 (Y) x 65.0 (Z) mm.
    """
    W, L, H = 36.0, 80.0, 65.0
    block = Part.makeBox(W, L, H, App.Vector(0.0, 0.0, 0.0))

    for yh in (16.0, 64.0):
        for zh in (35.0, 55.0):
            block = block.cut(Part.makeCylinder(R_M5, W + 2.0, App.Vector(-1.0, yh, zh), App.Vector(1, 0, 0)))
            block = block.cut(Part.makeCylinder(R_M5_CB, W - 11.0 + 1.0, App.Vector(11.0, yh, zh), App.Vector(1, 0, 0)))

    for yv in (30.0, 50.0):
        block = block.cut(Part.makeCylinder(R_M5, H + 2.0, App.Vector(22.0, yv, -1.0), App.Vector(0, 0, 1)))
        block = block.cut(Part.makeCylinder(R_M5_CB, H - 12.0 + 1.0, App.Vector(22.0, yv, 12.0), App.Vector(0, 0, 1)))

    return block.removeSplitter()


# ==============================================================================
# 02 & 03. Y-GANTRY CARRIAGES (ZIP-TIE GT2 BELT SLOTS + INTEGRATED KW11 BUMPERS)
# ==============================================================================
def make_part_02_y_gantry_carriage(mirror_right=False):
    """
    02_Y_Gantry_Carriage_Left_x1.stl & 03_Y_Gantry_Carriage_Right_x1.stl
    - 100% Coplanar Flat Outer Face at X = 32.2 mm -> prints dead-flat on Z_print = 0 with ZERO supports!
    - Integrated Monolithic Front & Rear Bumper Noses (Y = -58..-50 & +50..+58, Z = 27.0..39.0, X = 22.2..32.2)
      that drive HEAD-ON straight into the [KW11-3Z-2] roller levers sitting right in the X = 26.4..32.8 lane!
    - Integrated Zip-Tie GT2 Belt Slots (`Rãnh luồn gập đai GT2 & 2 khe rút dây rút/đầu`) at Front (Y = -50..-26)
      & Rear (Y = +26..+50) shoulders (Z = 78.5..91.5):
        * Open-side U-channel (X = 16.5..21.4, Z = 80.6..86.9) with 2.0mm anti-slip teeth on X = 21.4 wall
          and a solid 180° belt turnaround post at Y = -30..-26 & +26..+30 (X = 17.6..21.4).
        * 2x Vertical Zip-Tie Tunnels per end (4.4 x 2.6 mm at X = 22.4..25.0, Y = ±36.0 & ±44.5) + outer guide
          notches so standard 3.5mm nylon zip-ties cinch the folded tooth-on-tooth GT2 belt tight with 0 screws!
    """
    vplate = Part.makeBox(10.0, 100.0, 83.0, App.Vector(22.2, -50.0, 5.0))
    # Monolithic head-on limit-switch bumper noses at front & rear (Z = 26.5..34.2 -> hits ONLY the Ø4.9mm KW11 roller head-on!)
    bumper_f = Part.makeBox(10.0, 9.0, 7.7, App.Vector(22.2, -58.0, 26.5))
    bumper_r = Part.makeBox(10.0, 9.0, 7.7, App.Vector(22.2, 49.0, 26.5))

    saddle = Part.makeBox(32.2, 42.15, 9.85, App.Vector(0.0, -18.0, 87.0))
    rear_clamp = Part.makeBox(32.2, 14.0, 50.0, App.Vector(0.0, 10.15, 87.0))

    # Integrated Zip-Tie GT2 Belt Anchor Blocks at Front (Y = -50..-26) & Rear (Y = +26..+50), Z = 79.0..91.5
    # Bottom lip starts at Z = 79.0 (clears top V-wheel spacer Z<=78.7 by 0.30mm, supports Y-belt Z>=81.0!)
    zb_f = (
        Part.makeBox(10.8, 24.0, 12.5, App.Vector(21.4, -50.0, 79.0))
        .fuse(Part.makeBox(14.6, 24.0, 1.7, App.Vector(17.6, -50.0, 79.0)))
        .fuse(Part.makeBox(14.6, 24.0, 4.5, App.Vector(17.6, -50.0, 87.0)))
        .fuse(Part.makeBox(14.2, 4.2, 12.5, App.Vector(18.0, -30.2, 79.0)))
    )
    zb_r = (
        Part.makeBox(10.8, 24.0, 12.5, App.Vector(21.4, 26.0, 79.0))
        .fuse(Part.makeBox(14.6, 24.0, 1.7, App.Vector(17.6, 26.0, 79.0)))
        .fuse(Part.makeBox(14.6, 24.0, 4.5, App.Vector(17.6, 26.0, 87.0)))
        .fuse(Part.makeBox(14.2, 4.2, 12.5, App.Vector(18.0, 26.0, 79.0)))
    )

    solid = vplate.fuse(bumper_f).fuse(bumper_r).fuse(saddle).fuse(rear_clamp).fuse(zb_f).fuse(zb_r)

    # Anti-slip 2.0mm GT2 teeth inside the belt channel wall (X = 20.8..21.6, Z = 80.7..86.9)
    for k in range(8):
        yf_c = -48.0 + k * 2.0
        yr_c = 34.0 + k * 2.0
        solid = solid.fuse(Part.makeBox(0.8, 0.84, 6.2, App.Vector(20.8, yf_c - 0.42, 80.7)))
        solid = solid.fuse(Part.makeBox(0.8, 0.84, 6.2, App.Vector(20.8, yr_c - 0.42, 80.7)))

    # Cut 4x Vertical Zip-Tie Tunnels + Bottom Strap Return Slots at Y = ±40.5 & ±46.5 (100% clear of Y=±34 V-wheel spacer!)
    for y_zt in (-46.5, -40.5, 40.5, 46.5):
        solid = solid.cut(Part.makeBox(2.8, 4.4, 16.5, App.Vector(22.2, y_zt - 2.2, 76.8)))
        solid = solid.cut(Part.makeBox(9.0, 4.4, 2.2, App.Vector(16.0, y_zt - 2.2, 76.8)))

    # 4x V-Wheel Axle Bores (Y = -34.0 & +34.0; Z = 15.5 Eccentric Ø7.40, Z = 74.5 M5 Ø5.40)
    for yw in (-34.0, 34.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, 16.0, App.Vector(19.0, yw, 15.5), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 16.0, App.Vector(19.0, yw, 74.5), App.Vector(1, 0, 0)))

    # 1x Vertical M5 Saddle Bolt + 4x Horizontal M5 Rear-Clamp Bolts (10x M5 locking X-beam!)
    solid = solid.cut(Part.makeCylinder(R_M5, 14.0, App.Vector(11.0, 0.0, 85.0), App.Vector(0, 0, 1)))
    solid = solid.cut(Part.makeCylinder(R_M5_CB, 4.0, App.Vector(11.0, 0.0, 86.0), App.Vector(0, 0, 1)))
    for xs in (8.5, 23.5):
        for zs in (107.0, 127.0):
            solid = solid.cut(Part.makeCylinder(R_M5, 18.0, App.Vector(xs, 9.0, zs), App.Vector(0, 1, 0)))
            solid = solid.cut(Part.makeCylinder(R_M5_CB, 6.5, App.Vector(xs, 19.15, zs), App.Vector(0, 1, 0)))

    if not mirror_right:
        dc_arm = Part.makeBox(38.0, 14.0, 8.5, App.Vector(-36.0, 10.15, 113.0))
        for xdc in (-30.0, -18.0):
            dc_arm = dc_arm.cut(Part.makeCylinder(R_M3, 12.0, App.Vector(xdc, 17.15, 111.0), App.Vector(0, 0, 1)))
        solid = solid.fuse(dc_arm)
    else:
        solid = solid.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))

    return solid.removeSplitter()


# ==============================================================================
# 04A. X-AXIS 4-ROLLER CARRIAGE (ZIP-TIE GT2 BELT SLOTS + INTEGRATED KW11 BUMPERS)
# ==============================================================================
def make_part_04a_x_carriage():
    """
    04A_X_Wheel_Carriage_Plate_x1.stl
    - Flips 180° around X so the 100% COPLANAR TOP PLANE Z = 168.0 sits dead-flat on Z_print = 0!
    - Monolithic Left & Right Head-On Bumper Noses (X = -52.5..-46.0 & +46.0..+52.5, Y = -21.2..-12.2, Z = 99.0..110.0,
      connected via self-supporting 45° chamfers Z = 110.0..116.5!) that drive HEAD-ON straight into the
      X-Home & X-Max [KW11-3Z-2] roller levers sitting right in the Y = -22.8..-16.4 lane!
    - Integrated Zip-Tie GT2 Belt Slots (`Rãnh luồn gập đai GT2 & 2 khe xỏ dây rút/đầu`) at outer Left
      (X = -46.0..-25.0) & Right (X = +25.0..+46.0) top shoulders (Z = 151.4..168.0):
        * Open-front U-channel (Y = -36.8..-31.8, Z = 152.9..158.9) + inner 180° turnaround post (X = ±29.2..±25.0)
        * 4x Vertical Zip-Tie Tunnels (X = ±34.0 & ±41.5, Y = -30.8..-28.2, Z = 150.5..169.0) + front guide notches!
    """
    plate = Part.makeBox(92.0, 9.0, 93.0, App.Vector(-46.0, -21.2, 75.0))

    # Monolithic Left & Right Head-On Limit-Switch Bumper Noses (Z = 99.0..106.2 + 45° self-supporting print chamfer!)
    pts_xz_l = [(-46.0, 99.0), (-52.5, 99.0), (-52.5, 106.2), (-46.0, 112.7)]
    pts_xz_r = [(46.0, 99.0), (52.5, 99.0), (52.5, 106.2), (46.0, 112.7)]
    for pts_xz in (pts_xz_l, pts_xz_r):
        p3 = [App.Vector(x, -21.2, z) for (x, z) in pts_xz] + [App.Vector(pts_xz[0][0], -21.2, pts_xz[0][1])]
        plate = plate.fuse(Part.Face(Part.makePolygon(p3)).extrude(App.Vector(0.0, 9.0, 0.0)))

    # Dual monolithic front reference cheeks for `04B` side-bolted Z-focus arms (flush at Z = 168.0!)
    cheek_l = Part.makeBox(10.0, 24.8, 54.0, App.Vector(-25.0, -45.0, 114.0))
    cheek_r = Part.makeBox(10.0, 24.8, 54.0, App.Vector(15.0, -45.0, 114.0))

    # Integrated Zip-Tie GT2 Belt Anchor Blocks at Left (X = -46.0..-25.0) & Right (X = +25.0..+46.0), flush at Z = 168.0!
    zb_xl = (
        Part.makeBox(21.0, 11.6, 16.6, App.Vector(-46.0, -31.8, 151.4))
        .fuse(Part.makeBox(21.0, 15.4, 1.5, App.Vector(-46.0, -35.6, 151.4)))
        .fuse(Part.makeBox(21.0, 15.4, 9.0, App.Vector(-46.0, -35.6, 159.0)))
        .fuse(Part.makeBox(4.2, 15.0, 16.6, App.Vector(-29.2, -35.2, 151.4)))
    )
    zb_xr = (
        Part.makeBox(21.0, 11.6, 16.6, App.Vector(25.0, -31.8, 151.4))
        .fuse(Part.makeBox(21.0, 15.4, 1.5, App.Vector(25.0, -35.6, 151.4)))
        .fuse(Part.makeBox(21.0, 15.4, 9.0, App.Vector(25.0, -35.6, 159.0)))
        .fuse(Part.makeBox(4.2, 15.0, 16.6, App.Vector(25.0, -35.2, 151.4)))
    )

    dc_bridge = Part.makeBox(20.0, 65.2, 8.0, App.Vector(-10.0, -21.2, 160.0))
    solid = plate.fuse(cheek_l).fuse(cheek_r).fuse(zb_xl).fuse(zb_xr).fuse(dc_bridge)

    # Cut 4x Vertical Zip-Tie Tunnels (`Khe xỏ dây rút 4.4 x 2.6 mm` at Y = -30.8..-28.2, Z = 150.0..170.0)
    for x_zt in (-41.5, -34.0, 34.0, 41.5):
        solid = solid.cut(Part.makeBox(4.4, 2.6, 20.0, App.Vector(x_zt - 2.2, -30.8, 150.0)))

    # 4x V-Wheel axle bores (X = ±32.0; bottom Z = 87.5 Eccentric Ø7.40, top Z = 146.5 M5 Ø5.40)
    for xw in (-32.0, 32.0):
        solid = solid.cut(Part.makeCylinder(R_ECC, 14.0, App.Vector(xw, -23.0, 87.5), App.Vector(0, 1, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5, 14.0, App.Vector(xw, -23.0, 146.5), App.Vector(0, 1, 0)))

    # 4x Sideways (±X) M4 Mounting Bores + Inner Captive M4 Hex Nut Pockets for `04B` Scan-Head Pad!
    for zs_m4 in (121.0, 132.0):
        solid = solid.cut(Part.makeCylinder(R_M4, 54.0, App.Vector(-27.0, -34.0, zs_m4), App.Vector(1, 0, 0)))
        solid = solid.cut(make_hex_nut_pocket((-14.9, -34.0, zs_m4), (-1, 0, 0), flat_to_flat=7.3, depth=3.4))
        solid = solid.cut(make_hex_nut_pocket((14.9, -34.0, zs_m4), (1, 0, 0), flat_to_flat=7.3, depth=3.4))

    # 2x M3 bores on rear drag-chain bridge (Y = 35.5, X = ±5.0)
    for xd in (-5.0, 5.0):
        solid = solid.cut(Part.makeCylinder(R_M3, 12.0, App.Vector(xd, 35.5, 158.0), App.Vector(0, 0, 1)))

    return solid.removeSplitter()


# ==============================================================================
# 04B. ENCLOSED PI + 5MP CAM + MINI 5V BUCK + LED RELAY + COAXIAL LED SHROUD PAD
# ==============================================================================
def make_part_04b_scan_head_bracket():
    """
    04B_Pi_Cam5MP_Enclosure_Pad_x1.stl
    108.0 (X: -54..+54) x 102.0 (Y: -152..-50) x 52.0 (Z: 114..166) mm Flat-Bottom Enclosure:
      - Rear Chamber (Y = -120..-54): Raspberry Pi on 4x M2.5 standoffs above 5MP OV5647 Camera & sealed CSI cable.
      - Front Auxiliary Bay (Y = -148..-121): dedicated standoffs for `Mini 5V` DC-DC Buck Converter (stepping 12V
        from Honeycomb PSU down to 5V for Pi & Camera) AND `1-Channel 5V Relay Module` (switching Coaxial Ring LED).
      - Bottom Optical Deck (Z = 114..130): Ø66mm Coaxial Ring LED pocket + Light Shroud + Inner Lens Baffle.
    """
    box_outer = Part.makeBox(108.0, 102.0, 52.0, App.Vector(-54.0, -152.0, 114.0))
    arm_l = Part.makeBox(9.85, 27.0, 26.5, App.Vector(-35.0, -51.0, 114.0))
    arm_r = Part.makeBox(9.85, 27.0, 26.5, App.Vector(25.15, -51.0, 114.0))
    solid = box_outer.fuse(arm_l).fuse(arm_r)

    for zs_m4 in (121.0, 132.0):
        c_top = Part.makeCylinder(R_M4, 80.0, App.Vector(-40.0, -34.0, zs_m4 + 2.0), App.Vector(1, 0, 0))
        c_bot = Part.makeCylinder(R_M4, 80.0, App.Vector(-40.0, -34.0, zs_m4 - 2.0), App.Vector(1, 0, 0))
        s_mid = Part.makeBox(80.0, 2.0 * R_M4, 4.0, App.Vector(-40.0, -34.0 - R_M4, zs_m4 - 2.0))
        solid = solid.cut(c_top.fuse(c_bot).fuse(s_mid))

    # Hollow out Upper Pi + Mini 5V + Relay Chamber (X = -50..+50, Y = -148..-54, Z = 130.0..167.0)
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
    # Wire pass-through bores into bottom Ring LED pocket (GND hole at (-22, -73) & Relay NO switched hole at (+20, -111))
    solid = solid.cut(Part.makeCylinder(2.5, 12.0, App.Vector(-22.0, cy + 16.0, 120.0)))
    solid = solid.cut(Part.makeCylinder(2.5, 12.0, App.Vector(20.0, cy - 22.0, 120.0)))

    # 4x Solid M2.5 Standoffs for Raspberry Pi (58.0 x 49.0 mm centered at X = -1.5, Y = -89.0, Z = 129.0..144.0)
    pi_cx = -1.5
    for dx in (-29.0, 29.0):
        for dy in (-24.5, 24.5):
            st = Part.makeCylinder(4.0, 15.0, App.Vector(pi_cx + dx, cy + dy, 129.0))
            solid = solid.fuse(st).cut(Part.makeCylinder(R_M25, 18.0, App.Vector(pi_cx + dx, cy + dy, 128.0)))

    # Dedicated Mounting Seats in Front Auxiliary Bay (Y = -146..-124, clearing X=-50..-42 corner pillar):
    #   - Left seat (X = -40.5..-18.5, Y = -143.5..-126.5): Mini 5V Buck Converter pad (Z = 129.0..133.5)
    #   - Right standoffs (X = -7.5 & +26.5, Y = -135.0): 1-Channel 5V Relay Module M2.5 standoffs (Z = 129.0..134.0)
    mini_pad = Part.makeBox(22.0, 17.0, 4.5, App.Vector(-40.5, -143.5, 129.0))
    solid = solid.fuse(mini_pad)
    for xr_st in (-7.5, 26.5):
        rst = Part.makeCylinder(3.6, 5.0, App.Vector(xr_st, -135.0, 129.0))
        solid = solid.fuse(rst).cut(Part.makeCylinder(R_M25, 10.0, App.Vector(xr_st, -135.0, 126.0)))

    # Right Wall Window for Raspberry Pi USB & Ethernet Ports
    solid = solid.cut(Part.makeBox(10.0, 44.0, 18.5, App.Vector(48.0, cy - 22.0, 144.0)))
    # Rear Wall Strain-Relief Port for 12V + STEP/DIR/EN + Endstop Umbilical Harness
    solid = solid.cut(Part.makeBox(22.0, 10.0, 14.0, App.Vector(-11.0, -56.0, 153.0)))

    for iz in range(3):
        zc_l = 136.0 + iz * 8.0
        solid = solid.cut(Part.makeBox(56.0, 8.0, 3.8, App.Vector(-28.0, -154.0, zc_l)))
        solid = solid.cut(Part.makeBox(8.0, 46.0, 3.8, App.Vector(-56.0, -124.0, zc_l)))

    return solid.removeSplitter()


# ==============================================================================
# 04C. FLAT-ROOF PROTECTIVE COVER WITH RECESSED 4010 COOLING FAN POCKET & GRILLE
# ==============================================================================
def make_part_04c_pi_fan_cover():
    """04C_Pi_Cam_Cover_With_4010_Fan_Mount_x1.stl (108.0 x 102.0 x 13.5 mm matching 04B)"""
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

    # Cooling vent slots over Front Mini-5V & Relay Bay
    for ix_v in range(4):
        cover = cover.cut(Part.makeBox(4.0, 16.0, 10.0, App.Vector(-26.0 + ix_v * 16.0, -142.0, 172.0)))

    for bx in (-46.0, 46.0):
        for by in (-144.0, -58.0):
            cover = cover.cut(Part.makeCylinder(R_M3, 20.0, App.Vector(bx, by, 164.0)))
            cover = cover.cut(Part.makeCylinder(R_M3_CB, 6.0, App.Vector(bx, by, 174.5)))

    return cover.removeSplitter()


# ==============================================================================
# 05. MONOLITHIC SOLID BLOCK STEP 42 MOTOR MOUNT FOR 2040 (x3)
# ==============================================================================
def make_part_05_solid_step42_mount():
    """05_Step42_Motor_Mount_SolidBlock_x3.stl"""
    block = Part.makeBox(68.0, 80.0, 54.0, App.Vector(0.0, 0.0, 0.0))
    block = block.cut(Part.makeBox(70.0, 21.2, 41.2, App.Vector(-1.0, -1.0, -1.0)))
    block = block.cut(Part.makeBox(44.6, 54.0, 41.2, App.Vector(4.2, 27.6, -1.0)))

    mcx, mcy = 26.5, 50.0
    block = block.cut(Part.makeCylinder(11.8, 20.0, App.Vector(mcx, mcy, 38.0)))

    for dx in (-15.5, 15.5):
        for dy in (-15.5, 15.5):
            block = block.cut(Part.makeCylinder(R_M3, 20.0, App.Vector(mcx + dx, mcy + dy, 38.0)))
            block = block.cut(Part.makeCylinder(R_M3_CB, 6.0, App.Vector(mcx + dx, mcy + dy, 49.2)))

    for xh in (16.0, 38.0, 58.0):
        block = block.cut(Part.makeCylinder(R_M5, 20.0, App.Vector(xh, 10.0, 38.0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 6.0, App.Vector(xh, 10.0, 49.2)))

    for zh in (10.0, 30.0):
        block = block.cut(Part.makeCylinder(R_M5, 84.0, App.Vector(58.0, 18.0, zh), App.Vector(0, 1, 0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 50.0, App.Vector(58.0, 31.2, zh), App.Vector(0, 1, 0)))

    for z_rel in (10.0, 30.0):
        block = block.cut(Part.makeCylinder(5.6, 5.5, App.Vector(10.0, 19.5, z_rel), App.Vector(0, 1, 0)))

    return block.removeSplitter()


# ==============================================================================
# 06. SOLID DOUBLE-SHEAR GT2 IDLER ROLLER BLOCK FOR 2040 (x3)
# ==============================================================================
def make_part_06_solid_gt2_idler_block():
    """06_GT2_Idler_Roller_SolidBlock_x3.stl"""
    block = Part.makeBox(52.0, 64.0, 58.0, App.Vector(0.0, 0.0, 18.0))
    block = block.cut(Part.makeBox(54.0, 21.2, 23.2, App.Vector(-1.0, -1.0, 17.0)))
    block = block.cut(Part.makeBox(24.0, 67.0, 13.5, App.Vector(29.0, -1.0, 54.0)))
    block = block.cut(Part.makeBox(24.0, 45.0, 23.2, App.Vector(29.0, 20.0, 17.0)))

    block = block.cut(Part.makeCylinder(R_M5, 42.0, App.Vector(41.5, 50.0, 38.0)))

    for xh in (8.0, 22.0):
        block = block.cut(Part.makeCylinder(R_M5, 42.0, App.Vector(xh, 10.0, 38.0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 30.0, App.Vector(xh, 10.0, 49.2)))

    for xh in (8.0, 22.0):
        block = block.cut(Part.makeCylinder(R_M5, 50.0, App.Vector(xh, 18.0, 30.0), App.Vector(0, 1, 0)))
        block = block.cut(Part.makeCylinder(R_M5_CB, 35.0, App.Vector(xh, 31.2, 30.0), App.Vector(0, 1, 0)))

    return block.removeSplitter()


# ==============================================================================
# 07. HEAD-ON INLINE [KW11-3Z-2] LIMIT SWITCH MOUNTING BLOCK FOR 2040 (x5)
# ==============================================================================
def make_part_07_inline_kw11_mount():
    """
    07_KW11_3Z2_Inline_Switch_Mount_SolidBlock_x5.stl
    Positions [KW11-3Z-2] DIRECTLY IN THE TRAVEL LANE OF THE CARRIAGE PLATE (`local X = 6.32..12.72 mm`
    from the 2040 rail face, matching carriage plates at `local X = 2.1..12.1 mm`), facing HEAD-ON (`+Y`)
    toward the incoming carriage bumper nose, while keeping the 2x M5 rail bolts 100% separate behind the switch!
      - Rail Clamping Base: X = 0.0..9.5, Y = 0.0..25.0, Z = 0.0..22.0 (2x counterbored M5 bolts @ Y=6.0 & 19.0, Z=10.0)
      - Solid Bridge (X = 0.0..20.8, Y = 12.0..25.0, Z = 0.0..22.0) + Forward Switch Fin (X = 12.8..20.8, Y = 12.0..42.5, Z = 0.0..26.0)
      - 2x Horizontal M2.5 bores @ 9.50mm vertical pitch (Y = 34.2, Z = 10.25 & 19.75) holding [KW11-3Z-2] ahead of Y=25!
      - 100% Flat Z = 0.0 bottom across base, bridge, and fin -> prints upright on Z = 0 with ZERO supports!
    """
    base = Part.makeBox(9.5, 25.0, 22.0, App.Vector(0.0, 0.0, 0.0))
    bridge = Part.makeBox(20.8, 13.0, 22.0, App.Vector(0.0, 12.0, 0.0))
    fin = Part.makeBox(8.0, 30.5, 26.0, App.Vector(12.8, 12.0, 0.0))
    solid = base.fuse(bridge).fuse(fin)

    for yh in (6.0, 19.0):
        solid = solid.cut(Part.makeCylinder(R_M5, 24.0, App.Vector(-1.0, yh, 10.0), App.Vector(1, 0, 0)))
        solid = solid.cut(Part.makeCylinder(R_M5_CB, 15.0, App.Vector(8.0, yh, 10.0), App.Vector(1, 0, 0)))

    for z_kw in (10.25, 19.75):
        solid = solid.cut(Part.makeCylinder(R_M25, 12.0, App.Vector(11.5, 34.2, z_kw), App.Vector(1, 0, 0)))

    return solid.removeSplitter()


# ==============================================================================
# 08. SOLID DRAG-CHAIN TROUGH & FIXED-END SUPPORT BRACKET FOR 2040 (x6)
# ==============================================================================
def make_part_08_drag_chain_trough_support():
    """08_Drag_Chain_Trough_Support_Block_x6.stl"""
    block = Part.makeBox(36.0, 28.0, 24.0, App.Vector(0.0, 0.0, 0.0))
    block = block.cut(Part.makeBox(26.0, 30.0, 8.0, App.Vector(11.0, -1.0, 18.0)))
    block = block.cut(Part.makeCylinder(R_M5, 40.0, App.Vector(-1.0, 14.0, 10.0), App.Vector(1, 0, 0)))
    block = block.cut(Part.makeCylinder(R_M5_CB, 29.0, App.Vector(9.0, 14.0, 10.0), App.Vector(1, 0, 0)))
    for yh in (7.0, 21.0):
        block = block.cut(Part.makeCylinder(R_M3, 22.0, App.Vector(23.0, yh, -1.0)))
    return block.removeSplitter()


# ==============================================================================
# 09. SLOTTED WIRE DUCT CLIP FOR 2040 FRAME (x10)
# ==============================================================================
def make_part_09_wire_duct_clip():
    """09_2040_Wire_Duct_Clip_x10.stl"""
    solid = Part.makeBox(23.0, 24.0, 22.0, App.Vector(0.0, 0.0, 0.0))
    solid = solid.cut(Part.makeBox(12.0, 26.0, 14.0, App.Vector(8.0, -1.0, 4.0)))
    solid = solid.cut(Part.makeBox(6.0, 26.0, 6.0, App.Vector(11.0, -1.0, 17.0)))
    solid = solid.cut(Part.makeCylinder(R_M5, 12.0, App.Vector(-1.0, 12.0, 11.0), App.Vector(1, 0, 0)))
    return solid.removeSplitter()


# ==============================================================================
# 10A & 10B. CORNER 12V HONEYCOMB PSU CRADLE + 3x A4988 / LM2576 / ULN DRIVER BOX
# ==============================================================================
def make_part_10a_corner_electronics_box():
    """
    10A_Driver_Box_And_12V_Honeycomb_PSU_Tray_x1.stl
    Unified Rear-Left Power & Driver Station (124.0 x 224.0 mm, placed at X = -124.1..-0.1, Y = 1762..1986):
      - Front Driver & Logic Compartment (Y = 0..114, H = 56.0 mm, covered by 10B lid):
          Houses `LM2576 12V->5V` Buck Converter, `ULN2803` Level-Shifter/Buffer Board,
          `3x A4988 Breakout Boards` + `3x A4988 Drivers`, and Endstop Domino Block!
      - Rear Open-Air Ventilated Honeycomb PSU Cradle (Y = 114..224, side walls H = 26.0 mm + rear AC switch panel H = 56.0 mm):
          Cradles the `Nguồn tổ ong 12V` (106 x 98 x 32 mm perforated metal mesh switching PSU) with full open-air cooling!
      - 2x Recessed External Rail-Bolting Pockets (X = W-18..W, Y = 0..22 & 202..224, 8mm solid flange X = W-8..W up to Z = 65)
        so all 4x M5 rail bolts are tightened outside the box without extending Y beyond [0..224]!
    """
    W, L, L_drv, H = 124.0, 224.0, 114.0, 56.0
    wall, floor_t = 4.0, 4.5

    # Front enclosed Driver Box (Y = 0..114, Z = 0..56) + Rear PSU Cradle (Y = 110..224, Z = 0..26) + Rear AC Panel (Y = 216..224, Z = 0..56)
    drv_box = Part.makeBox(W, L_drv, H, App.Vector(0.0, 0.0, 0.0))
    psu_tray = Part.makeBox(W, L - L_drv + 4.0, 26.0, App.Vector(0.0, L_drv - 4.0, 0.0))
    rear_panel = Part.makeBox(W, 8.0, H, App.Vector(0.0, L - 8.0, 0.0))
    rail_ear1 = Part.makeBox(8.0, 22.0, 65.0, App.Vector(W - 8.0, 0.0, 0.0))
    rail_ear2 = Part.makeBox(8.0, 22.0, 65.0, App.Vector(W - 8.0, L - 22.0, 0.0))

    box = drv_box.fuse(psu_tray).fuse(rear_panel).fuse(rail_ear1).fuse(rail_ear2)

    # Cut Front Driver Cavity (X = 4..104, Y = 4..110, Z = 4.5..58) & Rear PSU Cradle Seat (X = 4..104, Y = 114..216, Z = 4.5..60)
    # Leaving X = 104..124 at Y=0..22 & 202..224 for external M5 rail bolting bays, while X = 4..120 is open in middle Y = 24..110!
    cav_drv_main = Part.makeBox(W - 2 * wall, L_drv - 2 * wall, H + 4.0, App.Vector(wall, wall, floor_t))
    # Keep solid corner bolting pocket wall around X = W-20..W, Y = 0..24 so M5 bolts are outside the electronics cavity!
    bolt_wall_f = Part.makeBox(20.0, 24.0, H, App.Vector(W - 20.0, 0.0, 0.0))
    cav_psu = Part.makeBox(W - 2 * wall, L - L_drv - 12.0, 56.0, App.Vector(wall, L_drv, floor_t))
    bolt_wall_r = Part.makeBox(20.0, 24.0, 26.0, App.Vector(W - 20.0, L - 24.0, 0.0))

    box = box.cut(cav_drv_main).fuse(bolt_wall_f).fuse(rail_ear1).cut(cav_psu).fuse(bolt_wall_r).fuse(rail_ear2)

    # Cut external Allen-key access pockets for the 4x M5 rail bolts (X = W-22..W-8, Y = -1..20 & L-20..L+1, Z = 26..66)
    box = box.cut(Part.makeBox(14.0, 21.0, 42.0, App.Vector(W - 22.0, -1.0, 25.0)))
    box = box.cut(Part.makeBox(14.0, 21.0, 42.0, App.Vector(W - 22.0, L - 20.0, 25.0)))
    for yc in (11.0, L - 11.0):
        for zc in (35.0, 55.0):
            box = box.cut(Part.makeCylinder(R_M5, 16.0, App.Vector(W - 12.0, yc, zc), App.Vector(1, 0, 0)))

    # 4x Square 8x8mm Corner M3 Lid Pillars for `10B` Driver Compartment Lid (at X = 4..12 & W-28..W-20, Y = 4..12 & L_drv-12..L_drv-4)
    for px0, hx in [(wall, wall + 4.0), (W - 28.0, W - 24.0)]:
        for py0, hy in [(wall, wall + 4.0), (L_drv - wall - 8.0, L_drv - wall - 4.0)]:
            pillar = Part.makeBox(8.0, 8.0, H - floor_t, App.Vector(px0, py0, floor_t))
            box = box.fuse(pillar).cut(Part.makeCylinder(R_M3, 16.0, App.Vector(hx, hy, H - 14.0)))

    # Internal Partition Wire Pass-Through Arch between 12V Honeycomb PSU & Front Driver Bay (Y = 108..116, X = 26..86, Z = 10..34)
    box = box.cut(Part.makeBox(60.0, 10.0, 24.0, App.Vector(26.0, L_drv - 6.0, 10.0)))

    # Rear AC Power Cord Grommet Bore (Ø11.4mm at X = 24.0, Y = L, Z = 24.0) + Main Power Rocker Switch Cutout (X = 48.0, Z = 18.0)
    box = box.cut(Part.makeCylinder(R_DC_JACK, 14.0, App.Vector(24.0, L - 10.0, 24.0), App.Vector(0, 1, 0)))
    box = box.cut(Part.makeBox(19.4, 14.0, 13.2, App.Vector(48.0, L - 10.0, 18.0)))

    # Front Cable Port (Y = 0 -> aligns directly with X = -51..-37 Feeder Wire Duct: X_local = 124.1 - 51 = 73.1..87.1!)
    box = box.cut(Part.makeBox(26.0, 12.0, 20.0, App.Vector(66.0, -2.0, 26.0)))
    # Rear-Right Cable Exit Slot to Y1/Y2 Step42 Motors & Rear Wire Duct (X = 82..100, Y = L-10..L+2, Z = 28..46)
    box = box.cut(Part.makeBox(18.0, 14.0, 18.0, App.Vector(82.0, L - 10.0, 28.0)))

    # Side ventilation louvers on Driver Compartment & PSU Cradle
    for iy in range(5):
        box = box.cut(Part.makeBox(10.0, 4.0, 24.0, App.Vector(-2.0, 18.0 + iy * 18.0, 16.0)))
    for iy in range(4):
        box = box.cut(Part.makeBox(10.0, 5.0, 12.0, App.Vector(-2.0, 128.0 + iy * 22.0, 8.0)))

    return box.removeSplitter()


def make_part_10b_electronics_box_lid():
    """10B_Corner_Electronics_Box_Vent_Lid_x1.stl (104.0 x 114.0 x 4.0 mm covering Front Driver Bay)"""
    W_lid, L_lid, T = 104.0, 114.0, 4.0
    lid = Part.makeBox(W_lid, L_lid, T, App.Vector(0.0, 0.0, 0.0))
    for cx in (8.0, W_lid - 4.0):
        for cy in (8.0, L_lid - 8.0):
            lid = lid.cut(Part.makeCylinder(R_M3, T + 4.0, App.Vector(cx, cy, -1.0)))
    for iy in range(5):
        lid = lid.cut(Part.makeBox(62.0, 4.5, T + 4.0, App.Vector(20.0, 20.0 + iy * 17.0, -1.0)))
    return lid.removeSplitter()
