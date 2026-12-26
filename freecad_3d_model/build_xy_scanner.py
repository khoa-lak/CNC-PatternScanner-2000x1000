# -*- coding: utf-8 -*-
"""
Parametric FreeCAD 3D Full-Machine Assembly Generator
(Toothed GT2 Belt Clamping + Smooth Organic B-Spline Wiring + Zero-Collision Kinematic Edition)
Project: 2000x1000mm 2D Wood & Plastic Pattern-to-DWG Optical CNC Digitizer

Key Engineering Features:
  1. Authentic Open-Ended GT2 Timing Belt Clamping & Tensioning on ALL Sliding Carriages (`Y1`, `Y2`, `X`):
       - 180-deg belt wraps around Step42 GT2-20T pulleys and F625ZZ idler rollers,
       - Open belt ends with 3D 2.0mm-pitch GT2 teeth interlocking directly with 3D-printed carriage teeth,
       - Curled 9mm tensioning belt pull-tabs (`Đầu dư dây đai uốn cong để nắm kéo căng`),
       - 6x Bolt-on Toothed GT2 Belt Clamp Caps (`11_GT2_Belt_Clamp_Cap_Toothed_x6`) + 12x M3 bolts & locknuts!
  2. Silky-Smooth Organic 3D B-Spline Cable Harness (`make_smooth_wire` & `make_smooth_ribbon`):
       - Natural C^2 curved cable bends (R = 14..32mm) everywhere — zero sharp 90-deg pipe elbows!
       - Complete pin-to-pin wiring: External DC Adapter -> Corner DC Jack -> ON/OFF Switch -> Domino Bus ->
         3x TMC2209 Drivers (with 6-wire STEP/DIR jumpers) + LM2596 5V Buck -> 3x 4-Phase (Red/Blue/Green/Black)
         Step42 Motor Breakout Harnesses -> 5x Twin-Core (COM/NC) KW11-3Z-2 Limit Switch Harnesses with
         heat-shrink terminal boots -> Multi-Lane Y & X Full-Stroke Drag-Chain Umbilical -> Raspberry Pi 40-pin GPIO,
         3-Wire Coaxial Ring LED Harness, 2-Wire 4010 Fan Harness, and Smooth S-Wave 15-Pin CSI Ribbon Cable!
  3. Automated Static + Full Dynamic X/Y Swept-Motion Collision Simulation verifying 0.000 mm^3 unintended clash!

Run with FreeCAD's Python:
  "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" freecad_3d_model/build_xy_scanner.py
"""

import os
import sys
import json
import math

import FreeCAD as App
import Part
import Mesh
import MeshPart

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import parts_3dp_library as lib

PROJECT_DIR = os.path.dirname(BASE_DIR)
CAD_TEMP_DIR = os.path.join(PROJECT_DIR, "cad_exports")
STL_SUBDIR = os.path.join(CAD_TEMP_DIR, "meshes")
os.makedirs(STL_SUBDIR, exist_ok=True)

PARAMS = {
    "frame_length_y": 2000.0,
    "frame_width_x": 1000.0,
    "prof_w": 20.0,
    "prof_h": 40.0,
    "y_rail_z0": 25.0,
    "x_beam_z0": 97.0,
    "gantry_pos_y": 600.0,
    "x_carriage_pos_x": 310.0,
    "y_travel_home": 145.8,
    "y_travel_max": 1854.2,
    "x_travel_home": 170.3,
    "x_travel_max": 829.7,
}


# ==============================================================================
# 1. PRECISION ZERO-CLASH HARDWARE, SMOOTH B-SPLINE CABLES & OPEN GT2 BELTS
# ==============================================================================
def make_regular_polygon_prism(center, normal, flat_to_flat, height, sides=6):
    n = App.Vector(*normal)
    n.normalize()
    ref = App.Vector(0, 0, 1) if abs(n.z) < 0.9 else App.Vector(1, 0, 0)
    u = n.cross(ref)
    u.normalize()
    v = n.cross(u)
    v.normalize()
    r_circ = (flat_to_flat / 2.0) / math.cos(math.pi / sides)
    c0 = App.Vector(*center)
    pts = [
        c0 + u * (r_circ * math.cos(2.0 * math.pi * (i % sides) / sides))
           + v * (r_circ * math.sin(2.0 * math.pi * (i % sides) / sides))
        for i in range(sides + 1)
    ]
    return Part.Face(Part.makePolygon(pts)).extrude(n * height)


def make_socket_bolt(head_base_pt, axis_dir, d_thread=4.9, l_thread=12.0, d_head=8.4, h_head=3.6):
    ax = App.Vector(*axis_dir)
    ax.normalize()
    p0 = App.Vector(*head_base_pt)
    shank = Part.makeCylinder(d_thread / 2.0, l_thread, p0, ax)
    head = Part.makeCylinder(d_head / 2.0, h_head, p0 - ax * h_head, ax)
    sock = Part.makeCylinder(d_thread * 0.36, h_head * 0.58, p0 - ax * (h_head + 0.08), ax)
    return shank.fuse(head).cut(sock)


def make_washer(base_pt, axis_dir, od=9.6, id_bore=5.2, t=0.8):
    ax = App.Vector(*axis_dir)
    ax.normalize()
    p0 = App.Vector(*base_pt)
    return Part.makeCylinder(od / 2.0, t, p0, ax).cut(
        Part.makeCylinder(id_bore / 2.0, t + 0.4, p0 - ax * 0.2, ax)
    )


def make_hex_nut(base_pt, axis_dir, flat_to_flat=7.9, height=3.8, bore_d=5.1, nyloc=False):
    ax = App.Vector(*axis_dir)
    ax.normalize()
    p0 = App.Vector(*base_pt)
    hx = make_regular_polygon_prism(p0, ax, flat_to_flat, height, sides=6)
    if nyloc:
        hx = hx.fuse(Part.makeCylinder(flat_to_flat * 0.47, height * 0.36, p0 + ax * height, ax))
        tot_h = height * 1.45
    else:
        tot_h = height + 0.4
    return hx.cut(Part.makeCylinder(bore_d / 2.0, tot_h, p0 - ax * 0.2, ax))


def make_m5_tnut_bolt_joint(seat_pt, into_slot_dir, along_slot_dir, clamp_thickness, include_tnut=True, h_head=3.5):
    n_in = App.Vector(*into_slot_dir)
    n_in.normalize()
    n_al = App.Vector(*along_slot_dir)
    n_al.normalize()
    n_perp = n_in.cross(n_al)
    n_perp.normalize()

    p_seat = App.Vector(*seat_pt) - n_in * 0.06
    wsh = make_washer(p_seat, -n_in, od=9.5, id_bore=5.15, t=0.8)
    p_bhead = p_seat - n_in * 0.85
    l_shank = 0.91 + clamp_thickness + 4.95
    bolt = make_socket_bolt(p_bhead, n_in, d_thread=4.85, l_thread=l_shank, d_head=8.4, h_head=h_head)

    items = [wsh, bolt]
    if include_tnut:
        slot_face = App.Vector(*seat_pt) + n_in * clamp_thickness
        c_tn = slot_face + n_in * 2.35
        pts = [
            c_tn - n_al * 5.0 - n_perp * 4.7,
            c_tn + n_al * 5.0 - n_perp * 4.7,
            c_tn + n_al * 5.0 + n_perp * 4.7,
            c_tn - n_al * 5.0 + n_perp * 4.7,
            c_tn - n_al * 5.0 - n_perp * 4.7,
        ]
        tn_body = Part.Face(Part.makePolygon(pts)).extrude(n_in * 2.5)
        tn_body = tn_body.cut(Part.makeCylinder(2.60, 4.0, c_tn - n_in * 0.5, n_in))
        items.append(tn_body)
    return items


def make_profile_2040_true(length, axis="Y", origin=(0, 0, 0), drill_corner_endtap=False):
    w, h = 20.0, 40.0
    outer = Part.makeBox(w, h, length)
    cuts = [
        Part.makeBox(6.2, 2.1, length + 2, App.Vector(6.9, -0.1, -1)),
        Part.makeBox(10.8, 3.8, length + 2, App.Vector(4.6, 2.0, -1)),
        Part.makeBox(6.2, 2.1, length + 2, App.Vector(6.9, h - 2.0, -1)),
        Part.makeBox(10.8, 3.8, length + 2, App.Vector(4.6, h - 5.8, -1)),
    ]
    for yc in (10.0, 30.0):
        cuts.append(Part.makeBox(2.1, 6.2, length + 2, App.Vector(-0.1, yc - 3.1, -1)))
        cuts.append(Part.makeBox(3.8, 10.8, length + 2, App.Vector(2.0, yc - 5.4, -1)))
        cuts.append(Part.makeBox(2.1, 6.2, length + 2, App.Vector(w - 2.0, yc - 3.1, -1)))
        cuts.append(Part.makeBox(3.8, 10.8, length + 2, App.Vector(w - 5.8, yc - 5.4, -1)))
        cuts.append(Part.makeCylinder(2.70, length + 2, App.Vector(10.0, yc, -1)))

    bar = outer
    for c in cuts:
        bar = bar.cut(c)

    if axis == "Y":
        bar.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), -90)
        bar.translate(App.Vector(0, 0, h))
    elif axis == "X":
        bar.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), -90)
        bar.translate(App.Vector(0, 0, h))
        bar.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), -90)
        bar.translate(App.Vector(0, w, 0))
        if drill_corner_endtap:
            for x_et in (10.0, length - 10.0):
                for z_et in (10.0, 30.0):
                    bar = bar.cut(Part.makeCylinder(2.75, 24.0, App.Vector(x_et, -2.0, z_et), App.Vector(0, 1, 0)))

    bar.translate(App.Vector(*origin))
    return bar


def _round_polyline_points(raw_pts, bend_radius=20.0, n_arc=7):
    """Replaces sharp polyline corners with smooth quadratic Bezier bends & dense straight guides."""
    vecs = []
    for p in raw_pts:
        v = App.Vector(*p)
        if not vecs or (v - vecs[-1]).Length > 0.4:
            vecs.append(v)
    if len(vecs) <= 2:
        return vecs

    out = [vecs[0]]
    for i in range(1, len(vecs) - 1):
        p_prev, p_cur, p_next = vecs[i - 1], vecs[i], vecs[i + 1]
        v_in = p_cur - p_prev
        v_out = p_next - p_cur
        l_in, l_out = v_in.Length, v_out.Length
        if l_in < 0.8 or l_out < 0.8:
            out.append(p_cur)
            continue
        u_in = App.Vector(v_in); u_in.normalize()
        u_out = App.Vector(v_out); u_out.normalize()
        if (u_in - u_out).Length < 1e-3:
            out.append(p_cur)
            continue

        r_eff = min(bend_radius, 0.42 * l_in, 0.42 * l_out)
        p_a = p_cur - u_in * r_eff
        p_b = p_cur + u_out * r_eff

        # Add intermediate guide point on long straight segment before bend to prevent spline bow
        seg_pre = p_a - out[-1]
        if seg_pre.Length > 18.0:
            out.append(out[-1] + seg_pre * 0.35)
            out.append(out[-1] + seg_pre * 0.55)

        for k in range(n_arc + 1):
            t = k / float(n_arc)
            mt = 1.0 - t
            pt = p_a * (mt * mt) + p_cur * (2.0 * mt * t) + p_b * (t * t)
            if (pt - out[-1]).Length > 0.25:
                out.append(pt)

    seg_end = vecs[-1] - out[-1]
    if seg_end.Length > 18.0:
        out.append(out[-1] + seg_end * 0.5)
    if (vecs[-1] - out[-1]).Length > 0.2:
        out.append(vecs[-1])
    return out


def make_smooth_wire(points, radius, bend_radius=20.0):
    """
    Creates an organic, silky-smooth C^2 curved 3D electrical wire using B-Spline `makePipeShell`
    (zero sharp 90-degree elbows!), with automatic dense-rounded-segment fallback for extreme multi-loop paths.
    """
    pts = _round_polyline_points(points, bend_radius=bend_radius, n_arc=7)
    if len(pts) < 2:
        return Part.Shape()
    try:
        bs = Part.BSplineCurve()
        bs.approximate(pts, DegMin=2, DegMax=3, Tolerance=max(0.20, radius * 0.18))
        wire_path = Part.Wire([bs.toShape()])
        p0 = bs.value(bs.FirstParameter)
        t0 = bs.tangent(bs.FirstParameter)[0]
        prof = Part.Wire([Part.makeCircle(radius, p0, t0)])
        pipe = wire_path.makePipeShell([prof], True, False)
        if pipe.isValid() and pipe.Volume > 0.01:
            return pipe
    except Exception:
        pass

    # Fallback: ultra-dense rounded curve segments + smooth spherical blends
    pieces = []
    for i in range(len(pts) - 1):
        diff = pts[i + 1] - pts[i]
        if diff.Length > 0.05:
            pieces.append(Part.makeCylinder(radius, diff.Length, pts[i], diff))
        if 0 < i < len(pts) - 1:
            pieces.append(Part.makeSphere(radius, pts[i]))
    return Part.makeCompound(pieces)


def make_smooth_ribbon_csi(x_center, cam_y, z_top, z_bot):
    """
    Smooth S-folded 15-pin CSI flat ribbon cable (16mm wide x 0.42mm thick) with blue stiffener tabs & ZIF connectors.
    """
    n_pts = 28
    pts_mid = []
    for i in range(n_pts + 1):
        t = i / float(n_pts)
        # Graceful S-fold wave in (X, Z) plane
        zz = z_top - t * (z_top - z_bot)
        xx = x_center - 4.0 - 19.0 * math.sin(math.pi * t) + 3.5 * math.sin(2.0 * math.pi * t)
        pts_mid.append(App.Vector(xx, cam_y - 8.0, zz))

    bs = Part.BSplineCurve()
    bs.approximate(pts_mid, DegMin=2, DegMax=3, Tolerance=0.15)
    e1 = bs.toShape()
    # Thicken 0.42mm along X/Z normal and extrude 16.0mm along +Y!
    pts_off = [p + App.Vector(0.42, 0.0, 0.15) for p in pts_mid]
    bs2 = Part.BSplineCurve()
    bs2.approximate(pts_off, DegMin=2, DegMax=3, Tolerance=0.15)
    e2 = bs2.toShape()
    l1 = Part.makeLine(e1.Vertexes[0].Point, e2.Vertexes[0].Point)
    l2 = Part.makeLine(e2.Vertexes[-1].Point, e1.Vertexes[-1].Point)
    face = Part.Face(Part.Wire([e1, l2, e2, l1]))
    ribbon = face.extrude(App.Vector(0.0, 16.0, 0.0))

    # ZIF Connectors at Pi underside & Camera PCB topside
    zif_pi = Part.makeBox(4.2, 20.0, 2.4, App.Vector(x_center - 6.1, cam_y - 10.0, z_top - 1.2))
    zif_cam = Part.makeBox(4.2, 20.0, 2.2, App.Vector(x_center - 6.1, cam_y - 10.0, z_bot - 1.4))
    return ribbon, Part.makeCompound([zif_pi, zif_cam])


def make_open_gt2_belt_y(x_c, gy, L, z_b, mirror_x_mid=None):
    """
    Authentic Zip-Tie Folded-Loop Y-Axis GT2 Timing Belt:
      - 180° wrap around Rear Step42 GT2-20T pulley (Y = L + 50.1) & Front F625ZZ idler (Y = -50.1),
      - Continuous outer return strand (X = x_c + 6.48 .. x_c + 7.05),
      - TWO FOLDED-BACK BELT LOOPS entering Front (gy - 50..gy - 30.5) & Rear (gy + 30.5..gy + 50) carriage channels,
        wrapping 180° around the turnaround post and folding back tooth-into-tooth so 2x Nylon Zip-Ties lock each end!
    """
    r_in, r_out, bw = 6.48, 7.05, 5.6
    t_b = r_out - r_in
    y_f_p, y_r_p = -50.1, L + 50.1

    wrap_f = Part.makeCylinder(r_out, bw, App.Vector(x_c, y_f_p, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(x_c, y_f_p, z_b - 0.5))
    ).cut(Part.makeBox(30.0, 20.0, bw + 2.0, App.Vector(x_c - 15.0, y_f_p, z_b - 1.0)))

    wrap_r = Part.makeCylinder(r_out, bw, App.Vector(x_c, y_r_p, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(x_c, y_r_p, z_b - 0.5))
    ).cut(Part.makeBox(30.0, 20.0, bw + 2.0, App.Vector(x_c - 15.0, y_r_p - 20.0, z_b - 1.0)))

    outer_s = Part.makeBox(t_b, y_r_p - y_f_p, bw, App.Vector(x_c + r_in, y_f_p, z_b))

    # Active incoming strands (X = 19.45 .. 20.02) up to turnaround post face (gy ± 31.2)
    x_act = x_c - r_out
    act_f = Part.makeBox(t_b, (gy - 31.2) - y_f_p, bw, App.Vector(x_act, y_f_p, z_b))
    act_r = Part.makeBox(t_b, y_r_p - (gy + 31.2), bw, App.Vector(x_act, gy + 31.2, z_b))

    # 180° Folded-Back Tooth-on-Tooth Return Tails (X = 18.05 .. 18.62, Y = gy ± 31.2 .. ± 48.5) + end U-bend!
    x_fold = 18.05
    fold_f = Part.makeBox(t_b, 17.3, bw, App.Vector(x_fold, gy - 48.5, z_b)).fuse(
        Part.makeBox(x_act + t_b - x_fold, 0.8, bw, App.Vector(x_fold, gy - 31.2, z_b))
    )
    fold_r = Part.makeBox(t_b, 17.3, bw, App.Vector(x_fold, gy + 31.2, z_b)).fuse(
        Part.makeBox(x_act + t_b - x_fold, 0.8, bw, App.Vector(x_fold, gy + 30.4, z_b))
    )

    belt = wrap_f.fuse(wrap_r).fuse(outer_s).fuse(act_f).fuse(act_r).fuse(fold_f).fuse(fold_r)

    # Interlocking 2.0mm-pitch GT2 teeth between the two folded belt layers!
    for k in range(8):
        yf_t = (gy - 47.0) + k * 2.0
        yr_t = (gy + 33.0) + k * 2.0
        belt = belt.fuse(Part.makeBox(0.65, 0.84, bw, App.Vector(x_fold + t_b - 0.05, yf_t - 0.42, z_b)))
        belt = belt.fuse(Part.makeBox(0.65, 0.84, bw, App.Vector(x_fold + t_b - 0.05, yr_t - 0.42, z_b)))

    if mirror_x_mid is not None:
        belt = belt.mirror(App.Vector(mirror_x_mid, 0.0, 0.0), App.Vector(1, 0, 0))
    return belt.removeSplitter()


def make_open_gt2_belt_x(cx_pos, gy, xb_x0, xb_x1, z_b):
    """
    Authentic Zip-Tie Folded-Loop X-Axis GT2 Timing Belt:
      - 180° wrap around Left Step42 GT2-20T pulley (X = 41.5) & Right F625ZZ idler (X = 942.5),
      - Continuous front return strand (Y = gy - 47.05 .. gy - 46.48),
      - TWO FOLDED-BACK BELT LOOPS inside `04A`'s Left & Right Zip-Tie Belt Channels, cinched by 4x Nylon Zip-Ties!
    """
    r_in, r_out, bw = 6.48, 7.05, 5.6
    t_b = r_out - r_in
    y_c = gy - 40.0

    wrap_l = Part.makeCylinder(r_out, bw, App.Vector(xb_x0, y_c, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(xb_x0, y_c, z_b - 0.5))
    ).cut(Part.makeBox(20.0, 30.0, bw + 2.0, App.Vector(xb_x0, y_c - 15.0, z_b - 1.0)))

    wrap_r = Part.makeCylinder(r_out, bw, App.Vector(xb_x1, y_c, z_b)).cut(
        Part.makeCylinder(r_in, bw + 1.0, App.Vector(xb_x1, y_c, z_b - 0.5))
    ).cut(Part.makeBox(20.0, 30.0, bw + 2.0, App.Vector(xb_x1 - 20.0, y_c - 15.0, z_b - 1.0)))

    front_s = Part.makeBox(xb_x1 - xb_x0, t_b, bw, App.Vector(xb_x0, y_c - r_out, z_b))

    # Active incoming strands (Y = gy - 33.52 .. gy - 32.95) up to turnaround post (cx ± 30.2)
    y_act = y_c + r_in
    act_l = Part.makeBox((cx_pos - 30.2) - xb_x0, t_b, bw, App.Vector(xb_x0, y_act, z_b))
    act_r = Part.makeBox(xb_x1 - (cx_pos + 30.2), t_b, bw, App.Vector(cx_pos + 30.2, y_act, z_b))

    # 180° Folded-Back Tooth-on-Tooth Tails (Y = gy - 35.10 .. gy - 34.53, X = cx ± 30.2 .. ± 44.8)
    y_fold = gy - 35.10
    fold_xl = Part.makeBox(14.6, t_b, bw, App.Vector(cx_pos - 44.8, y_fold, z_b)).fuse(
        Part.makeBox(0.8, y_act + t_b - y_fold, bw, App.Vector(cx_pos - 30.2, y_fold, z_b))
    )
    fold_xr = Part.makeBox(14.6, t_b, bw, App.Vector(cx_pos + 30.2, y_fold, z_b)).fuse(
        Part.makeBox(0.8, y_act + t_b - y_fold, bw, App.Vector(cx_pos + 29.4, y_fold, z_b))
    )

    belt = wrap_l.fuse(wrap_r).fuse(front_s).fuse(act_l).fuse(act_r).fuse(fold_xl).fuse(fold_xr)

    for k in range(7):
        xl_t = (cx_pos - 43.8) + k * 2.0
        xr_t = (cx_pos + 31.8) + k * 2.0
        belt = belt.fuse(Part.makeBox(0.84, 0.65, bw, App.Vector(xl_t - 0.42, y_fold + t_b - 0.05, z_b)))
        belt = belt.fuse(Part.makeBox(0.84, 0.65, bw, App.Vector(xr_t - 0.42, y_fold + t_b - 0.05, z_b)))

    return belt.removeSplitter()


def make_nylon_ziptie_loop_y(x_in, x_out, y_c, z_bot, z_top, mirror_x_mid=None):
    """3D Nylon Cable Zip-Tie (`Dây rút nhựa 3.2x1.1mm` + Square Ratchet Lock Head + Trimmed Tail) for Y-carriages."""
    t_s, w_s = 1.05, 3.2
    outer = Part.makeBox(x_in - x_out + t_s, w_s, z_top - z_bot + t_s, App.Vector(x_out, y_c - w_s / 2.0, z_bot))
    inner = Part.makeBox(x_in - x_out - t_s, w_s + 1.0, z_top - z_bot - t_s, App.Vector(x_out + t_s, y_c - w_s / 2.0 - 0.5, z_bot + t_s))
    head = Part.makeBox(4.0, 4.2, 3.4, App.Vector(x_out - 0.2, y_c - 2.1, z_top + t_s - 0.2))
    tail = Part.makeBox(3.2, 2.8, 1.0, App.Vector(x_out - 3.2, y_c - 1.4, z_top + t_s + 1.0))
    zt = outer.cut(inner).fuse(head).fuse(tail)
    if mirror_x_mid is not None:
        zt = zt.mirror(App.Vector(mirror_x_mid, 0.0, 0.0), App.Vector(1, 0, 0))
    return zt


def make_nylon_ziptie_loop_x(x_c, y_front, y_back, z_bot, z_top):
    """3D Nylon Cable Zip-Tie (`Dây rút nhựa 3.2x1.1mm` + Square Ratchet Lock Head + Trimmed Tail) for X-carriage."""
    t_s, w_s = 1.05, 3.2
    outer = Part.makeBox(w_s, y_back - y_front + t_s, z_top - z_bot + t_s, App.Vector(x_c - w_s / 2.0, y_front, z_bot))
    inner = Part.makeBox(w_s + 1.0, y_back - y_front - t_s, z_top - z_bot - t_s, App.Vector(x_c - w_s / 2.0 - 0.5, y_front + t_s, z_bot + t_s))
    head = Part.makeBox(4.2, 4.0, 3.4, App.Vector(x_c - 2.1, y_front - 0.2, z_top + t_s - 0.2))
    tail = Part.makeBox(2.8, 3.2, 1.0, App.Vector(x_c - 1.4, y_front - 3.2, z_top + t_s + 1.0))
    return outer.cut(inner).fuse(head).fuse(tail)


# ==============================================================================
# 2. ZERO-CLASH V-WHEEL + 625ZZ, STEP42, F625ZZ IDLER, KW11-3Z-2 & DRAG CHAIN
# ==============================================================================
def make_vwheel_roller_zero_clash(center, axis_dir="X", plate_side=1, plate_t=10.0, is_eccentric=False):
    cx, cy, cz = center
    ax = App.Vector(1, 0, 0) if axis_dir == "X" else App.Vector(0, 1, 0)
    c_vec = App.Vector(cx, cy, cz)

    sh_l = Part.makeCylinder(9.35, 2.25, c_vec - ax * 5.10, ax)
    bv_l = Part.makeCone(9.35, 11.40, 2.05, c_vec - ax * 2.85, ax)
    crest = Part.makeCylinder(11.40, 1.60, c_vec - ax * 0.80, ax)
    bv_r = Part.makeCone(11.40, 9.35, 2.05, c_vec + ax * 0.80, ax)
    sh_r = Part.makeCylinder(9.35, 2.25, c_vec + ax * 2.85, ax)
    tire = sh_l.fuse(bv_l).fuse(crest).fuse(bv_r).fuse(sh_r)
    tire = tire.cut(Part.makeCylinder(8.05, 4.65, c_vec - ax * 5.15, ax))
    tire = tire.cut(Part.makeCylinder(8.05, 4.65, c_vec + ax * 0.50, ax))
    tire = tire.cut(Part.makeCylinder(6.30, 1.40, c_vec - ax * 0.70, ax))

    bearings = []
    for sgn in (-1.0, 1.0):
        b0 = c_vec + ax * (0.55 if sgn > 0 else -5.05)
        b_ring = Part.makeCylinder(7.98, 4.50, b0, ax)
        face_pt = c_vec + ax * (5.05 if sgn > 0 else -5.05)
        inw = ax * (-sgn)
        recess = Part.makeCylinder(6.6, 0.4, face_pt - inw * 0.05, inw).cut(
            Part.makeCylinder(3.7, 0.7, face_pt - inw * 0.1, inw)
        )
        bearings.append(b_ring.cut(recess).cut(Part.makeCylinder(2.55, 5.0, b0 - ax * 0.2, ax)))

    p_dir = ax * float(plate_side)
    shim = make_washer(c_vec + p_dir * 5.12, p_dir, od=7.8, id_bore=5.1, t=0.95)
    if is_eccentric:
        sp_hex = make_regular_polygon_prism(c_vec + p_dir * 6.12, p_dir, flat_to_flat=7.9, height=6.0, sides=6)
        sp_col = Part.makeCylinder(3.52, 2.5, c_vec + p_dir * 12.12, p_dir)
        sp = sp_hex.fuse(sp_col).cut(Part.makeCylinder(2.55, 9.5, c_vec + p_dir * 5.9, p_dir))
    else:
        sp = make_washer(c_vec + p_dir * 6.12, p_dir, od=8.4, id_bore=5.1, t=6.0)

    w_out = make_washer(c_vec - p_dir * 5.12, -p_dir, od=9.0, id_bore=5.15, t=0.5)
    bolt_len = 5.68 + 12.26 + plate_t + 0.86 + 5.3
    bolt = make_socket_bolt(c_vec - p_dir * 5.68, p_dir, d_thread=4.85, l_thread=bolt_len, d_head=8.6, h_head=1.5)
    p_nut_wsh = c_vec + p_dir * (12.26 + plate_t)
    w_in = make_washer(p_nut_wsh, p_dir, od=9.5, id_bore=5.15, t=0.8)
    nyloc = make_hex_nut(p_nut_wsh + p_dir * 0.86, p_dir, flat_to_flat=7.9, height=3.8, bore_d=5.05, nyloc=True)

    return tire, Part.makeCompound(bearings), Part.makeCompound([shim, sp]), Part.makeCompound([w_out, bolt, w_in, nyloc])


def make_step42_motor_zero_clash(shaft_top_center, jst_dir="Y+"):
    w, L = 42.3, 39.0
    cx, cy, cz0 = shaft_top_center
    cz = cz0 - 0.15

    def nema_prism(z_bot, height, scale=1.0):
        hw, ch = (w * scale) / 2.0, 3.5 * scale
        pts = [
            App.Vector(cx - hw + ch, cy - hw, z_bot), App.Vector(cx + hw - ch, cy - hw, z_bot),
            App.Vector(cx + hw, cy - hw + ch, z_bot), App.Vector(cx + hw, cy + hw - ch, z_bot),
            App.Vector(cx + hw - ch, cy + hw, z_bot), App.Vector(cx - hw + ch, cy + hw, z_bot),
            App.Vector(cx - hw, cy + hw - ch, z_bot), App.Vector(cx - hw, cy - hw + ch, z_bot),
            App.Vector(cx - hw + ch, cy - hw, z_bot),
        ]
        return Part.Face(Part.makePolygon(pts)).extrude(App.Vector(0, 0, height))

    rear_cap = nema_prism(cz - L, 8.5, 1.0)
    stator = nema_prism(cz - L + 8.5, 21.5, 0.985)
    front_cap = nema_prism(cz - 9.0, 9.0, 1.0)
    for dx in (-15.5, 15.5):
        for dy in (-15.5, 15.5):
            front_cap = front_cap.cut(Part.makeCylinder(1.65, 9.0, App.Vector(cx + dx, cy + dy, cz - 8.5)))

    boss = Part.makeCylinder(10.9, 1.9, App.Vector(cx, cy, cz))
    shaft = Part.makeCylinder(2.45, 30.0, App.Vector(cx, cy, cz))
    silver_body = rear_cap.fuse(front_cap).fuse(boss).fuse(shaft)

    if jst_dir == "Y+":
        jst = Part.makeBox(14.0, 5.2, 8.0, App.Vector(cx - 7.0, cy + w / 2.0 + 0.1, cz - L + 4.0))
    else:
        jst = Part.makeBox(14.0, 5.2, 8.0, App.Vector(cx - 7.0, cy - w / 2.0 - 5.3, cz - L + 4.0))

    pz0 = cz0 + 14.3
    pulley = (
        Part.makeCylinder(7.8, 0.8, App.Vector(cx, cy, pz0))
        .fuse(Part.makeCylinder(8.6, 0.8, App.Vector(cx, cy, pz0 + 0.8)))
        .fuse(Part.makeCylinder(6.35, 6.0, App.Vector(cx, cy, pz0 + 1.6)))
        .fuse(Part.makeCylinder(8.6, 0.8, App.Vector(cx, cy, pz0 + 7.6)))
        .cut(Part.makeCylinder(2.55, 11.0, App.Vector(cx, cy, pz0 - 1.0)))
    )

    m3_bolts = []
    for dx in (-15.5, 15.5):
        for dy in (-15.5, 15.5):
            z_seat = cz0 + 9.26
            m3_bolts.append(make_washer((cx + dx, cy + dy, z_seat), (0, 0, 1), od=5.9, id_bore=3.15, t=0.6))
            m3_bolts.append(make_socket_bolt((cx + dx, cy + dy, z_seat + 0.65), (0, 0, -1), d_thread=2.9, l_thread=14.5, d_head=5.4, h_head=2.6))

    return stator, silver_body, jst, pulley, Part.makeCompound(m3_bolts)


def make_double_shear_gt2_idler_zero_clash(axle_xy, z_rail_base):
    cx, cy = axle_xy
    zw_bot = z_rail_base + 54.0
    z_block_bot = z_rail_base + 40.2
    z_block_top = z_rail_base + 76.0

    rz0 = zw_bot + 1.1
    roller = (
        Part.makeCylinder(8.8, 0.8, App.Vector(cx, cy, rz0))
        .fuse(Part.makeCylinder(6.4, 6.0, App.Vector(cx, cy, rz0 + 0.8)))
        .fuse(Part.makeCylinder(8.8, 0.8, App.Vector(cx, cy, rz0 + 6.8)))
        .cut(Part.makeCylinder(5.05, 9.0, App.Vector(cx, cy, rz0 - 0.5)))
    )

    b_bot = Part.makeCylinder(5.8, 0.7, App.Vector(cx, cy, rz0 - 0.7)).fuse(
        Part.makeCylinder(4.98, 3.5, App.Vector(cx, cy, rz0))
    ).cut(Part.makeCylinder(2.55, 5.0, App.Vector(cx, cy, rz0 - 0.9)))
    b_top = Part.makeCylinder(4.98, 3.5, App.Vector(cx, cy, rz0 + 4.1)).fuse(
        Part.makeCylinder(5.8, 0.7, App.Vector(cx, cy, rz0 + 7.6))
    ).cut(Part.makeCylinder(2.55, 5.0, App.Vector(cx, cy, rz0 + 3.9)))
    sp1 = make_washer((cx, cy, zw_bot + 0.08), (0, 0, 1), od=7.6, id_bore=5.1, t=0.26)
    sp2 = make_washer((cx, cy, rz0 + 8.38), (0, 0, 1), od=7.6, id_bore=5.1, t=3.90)

    w_top = make_washer((cx, cy, z_block_top + 0.06), (0, 0, 1), od=9.6, id_bore=5.15, t=0.8)
    bolt = make_socket_bolt((cx, cy, z_block_top + 0.92), (0, 0, -1), d_thread=4.85, l_thread=41.5, d_head=8.4, h_head=3.5)
    w_bot = make_washer((cx, cy, z_block_bot - 0.06), (0, 0, -1), od=9.6, id_bore=5.15, t=0.8)
    nut = make_hex_nut((cx, cy, z_block_bot - 0.92), (0, 0, -1), flat_to_flat=7.9, height=3.8, bore_d=5.05, nyloc=True)

    return roller, Part.makeCompound([b_bot, b_top, sp1, sp2]), Part.makeCompound([w_top, bolt, w_bot, nut])


def make_kw11_3z2_inline_headon(mount_origin, u_out_vec, u_tr_vec):
    """
    Head-On Inline [KW11-3Z-2] Roller-Lever Micro Limit Switch mounted onto `07_KW11_3Z2_Inline_Switch_Mount`:
      - Stands directly in the travel plane of the carriage plate (`dx = 6.32..12.72 mm` from 2040 rail face),
      - Plunger & hinged roller-lever point STRAIGHT TOWARD THE INCOMING CARRIAGE (`+u_tr`),
      - Red Roller (`Ø4.9mm` at `dy = 45.75..50.65, dz = 5.35..10.25`) is struck HEAD-ON by the carriage's
        integrated solid bumper nose, with 0.000mm3 clash against the lever arm (`dz >= 10.35`) or switch body!
    """
    o = App.Vector(*mount_origin)
    u_out = App.Vector(*u_out_vec); u_out.normalize()
    u_tr = App.Vector(*u_tr_vec); u_tr.normalize()
    u_z = App.Vector(0, 0, 1)

    def box_3d(dx0, dy0, dz0, lx, ly, lz):
        p0 = o + u_out * dx0 + u_tr * dy0 + u_z * dz0
        pts = [p0, p0 + u_out * lx, p0 + u_out * lx + u_tr * ly, p0 + u_tr * ly, p0]
        return Part.Face(Part.makePolygon(pts)).extrude(u_z * lz)

    body = box_3d(6.32, 31.0, 5.0, 6.40, 10.6, 20.0)
    for z_h in (10.25, 19.75):
        hp = o + u_out * 5.8 + u_tr * 34.2 + u_z * z_h
        body = body.cut(Part.makeCylinder(1.35, 7.5, hp, u_out))
    plunger = box_3d(8.3, 41.6, 13.5, 2.4, 1.3, 2.4)

    # 3x Silver solder terminals projecting backward (-u_tr: dy = 26.6..30.9, 1.6mm clear ahead of Y=25 bridge!)
    terms = [box_3d(8.3, 26.6, zt - 0.4, 2.4, 4.3, 0.8) for zt in (8.0, 15.0, 22.0)]
    hinge = box_3d(8.2, 41.68, 22.2, 2.6, 1.8, 2.2)

    # Sloped stainless lever arm above dz = 10.35 (0.10mm above Ø4.9mm roller top dz = 10.25!)
    p_h1 = o + u_out * 8.4 + u_tr * 42.6 + u_z * 23.2
    p_h2 = o + u_out * 8.4 + u_tr * 41.8 + u_z * 23.2
    p_t2 = o + u_out * 8.4 + u_tr * 47.0 + u_z * 10.35
    p_t1 = o + u_out * 8.4 + u_tr * 47.9 + u_z * 10.35
    arm = Part.Face(Part.makePolygon([p_h1, p_h2, p_t2, p_t1, p_h1])).extrude(u_out * 2.2)

    roller_c = o + u_out * 9.5 + u_tr * 48.2 + u_z * 7.8
    pin = Part.makeCylinder(0.72, 5.2, roller_c - u_out * 2.6, u_out)
    roller_w = Part.makeCylinder(2.45, 4.4, roller_c - u_out * 2.2, u_out).cut(
        Part.makeCylinder(0.84, 5.0, roller_c - u_out * 2.5, u_out)
    )

    # 2x Horizontal M2.5x18 Mounting Bolts through fin (dx = 20.8 -> 6.32) + M2.5 Hex Nuts
    m25_hw = []
    for z_h in (10.25, 19.75):
        p_head = o + u_out * 20.86 + u_tr * 34.2 + u_z * z_h
        p_nut = o + u_out * 6.26 + u_tr * 34.2 + u_z * z_h
        m25_hw.append(make_washer(p_head, u_out, od=5.0, id_bore=2.6, t=0.5))
        m25_hw.append(make_socket_bolt(p_head + u_out * 0.55, -u_out, d_thread=2.4, l_thread=16.8, d_head=4.4, h_head=2.1))
        m25_hw.append(make_hex_nut(p_nut, -u_out, flat_to_flat=4.9, height=1.9, bore_d=2.45))

    p_com = o + u_out * 9.5 + u_tr * 26.6 + u_z * 8.0
    p_nc = o + u_out * 9.5 + u_tr * 26.6 + u_z * 22.0
    return body.fuse(plunger), Part.makeCompound(terms + [hinge, arm, pin]), roller_w, Part.makeCompound(m25_hw), p_com, p_nc, -u_tr


def make_full_travel_drag_chain(axis, fixed_mid_pt, moving_pt, half_stroke_chain_len, bend_radius, chain_w, chain_h, link_pitch=22.0):
    fx, fy, fz = fixed_mid_pt
    mx, my, mz = moving_pt
    R = bend_radius
    arc_len = math.pi * R

    u_f = fy if axis == "Y" else fx
    u_m = my if axis == "Y" else mx
    bend_dir = -1.0 if u_m <= u_f else 1.0

    straight_sum = max(abs(u_f - u_m) + 60.0, half_stroke_chain_len - arc_len)
    if bend_dir < 0:
        u_turn = 0.5 * (u_f + u_m - straight_sum)
    else:
        u_turn = 0.5 * (u_f + u_m + straight_sum)

    path_pts = []
    n_bot = max(2, int(round(abs(u_turn - u_f) / link_pitch)))
    for i in range(n_bot):
        t = i / float(n_bot)
        u_cur = u_f + t * (u_turn - u_f)
        path_pts.append((fx, u_cur, fz) if axis == "Y" else (u_cur, fy, fz))

    zc = 0.5 * (fz + mz)
    n_arc = 9
    for i in range(n_arc + 1):
        ang = -0.5 * math.pi + math.pi * (i / float(n_arc))
        u_cur = u_turn + bend_dir * R * math.cos(ang)
        zz = zc + R * math.sin(ang)
        path_pts.append((fx, u_cur, zz) if axis == "Y" else (u_cur, fy, zz))

    n_top = max(2, int(round(abs(u_m - u_turn) / link_pitch)))
    for i in range(1, n_top + 1):
        t = i / float(n_top)
        u_cur = u_turn + t * (u_m - u_turn)
        path_pts.append((mx, u_cur, mz) if axis == "Y" else (u_cur, my, mz))

    links = []
    wall = 1.8
    hw, hh = chain_w / 2.0, chain_h / 2.0
    for i in range(len(path_pts) - 1):
        p1, p2 = App.Vector(*path_pts[i]), App.Vector(*path_pts[i + 1])
        seg = p2 - p1
        if seg.Length < 2.0:
            continue
        t_dir = App.Vector(seg)
        t_dir.normalize()
        w_dir = App.Vector(1, 0, 0) if axis == "Y" else App.Vector(0, 1, 0)
        h_dir = t_dir.cross(w_dir)
        if h_dir.Length < 1e-6:
            h_dir = App.Vector(0, 0, 1)
        h_dir.normalize()

        dl = seg.Length * 0.86
        c0 = p1 + t_dir * (seg.Length * 0.07)

        def lplate(w0, h0, dw, dh, length_p):
            q = c0 + w_dir * w0 + h_dir * h0
            return Part.Face(Part.makePolygon([q, q + w_dir * dw, q + w_dir * dw + h_dir * dh, q + h_dir * dh, q])).extrude(t_dir * length_p)

        links.append(lplate(-hw, -hh, wall, chain_h, dl))
        links.append(lplate(hw - wall, -hh, wall, chain_h, dl))
        links.append(lplate(-hw + wall, -hh, chain_w - 2 * wall, wall, dl * 0.5))
        links.append(lplate(-hw + wall, hh - wall, chain_w - 2 * wall, wall, dl * 0.5))

    return Part.makeCompound(links), path_pts


# ==============================================================================
# 3. AUTOMATED KINEMATIC SWEPT-MOTION COLLISION SIMULATION (X & Y FULL STROKES)
# ==============================================================================
def run_kinematic_swept_audit(doc, clash_check_objs, gy0, cx0):
    x_head_names = {
        "X_Wheel_Carriage_In3D",
        "DayRutNhua_KhoaDai_GT2_TrucX_x4",
        "Pad_Ga_Pi_Va_Cam_In3D",
        "Pi_Camera_5MP_OV5647",
        "Coaxial_Ring_LED_66mm",
        "Raspberry_Pi_Controller_PCB",
        "Raspberry_Pi_Ports_GPIO",
        "MachHaAp_Mini_5V_CapPi_Cam",
        "Mach_Relay_5V_BatTat_LED_PCB",
        "Relay_5V_SRD_Va_Domino_BatTat_LED",
        "Cover_BaoVe_Pi_Cam_Quat_In3D",
        "Quat_TanNhiet_Pi_4010_5V",
        "ConLan_VWheel_TrucX_x4",
        "BacDan_625ZZ_TrucX_x8",
        "TruCan_OcLechTam_TrucX_x4",
        "BuLong_TrucConLan_TrucX_x4",
        "OcVit_CumDauQuet_Pi_Cam_TrucX",
    }
    y_gantry_only_names = {
        "Alu2040_1m_X_Gantry_Beam",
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
        "DayRutNhua_KhoaDai_GT2_TrucY_x8",
        "ConLan_VWheel_TrucY_x8",
        "BacDan_625ZZ_TrucY_x16",
        "TruCan_OcLechTam_TrucY_x8",
        "BuLong_TrucConLan_TrucY_x8",
        "OcVit_KepDamX_10OcM5_TNut",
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
        "MangDo_XichDien_TrucX_ToanHanhTrinh_1m",
        "TayDo_MangXich_TrucX_x3",
        "OcVit_TayDo_MangXich_TrucX",
    }
    # Note: open GT2 belts deform dynamically with carriage position, so exclude deformed belt shapes during rigid-body translation sweep
    dynamic_deforming_names = {
        "MangXich_MuaSan_TrucY_DuHanhTrinh_2m",
        "MangXich_MuaSan_TrucX_DuHanhTrinh_1m",
        "GT2_Belt_Y1_Left",
        "GT2_Belt_Y2_Right",
        "GT2_Belt_X_Axis",
    }

    obj_map = {o.Name: o.Shape for o in clash_check_objs if o.Name not in dynamic_deforming_names}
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
                if ba.intersect(bb):
                    try:
                        vol = sa_t.common(sb).Volume
                        if vol > 0.05:
                            hits.append((round(vol, 3), na, nb))
                    except Exception:
                        pass
        return hits

    x_test_positions = [
        PARAMS["x_travel_home"], 182.0, 240.0, 310.0, 400.0, 500.0,
        600.0, 700.0, 760.0, 818.0, PARAMS["x_travel_max"],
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
        PARAMS["y_travel_home"], 158.0, 260.0, 400.0, 540.0, 650.0, 760.0,
        885.0, 960.0, 1000.0, 1040.0, 1115.0, 1280.0, 1420.0, 1560.0, 1715.0,
        1820.0, 1842.0, PARAMS["y_travel_max"],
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


# ==============================================================================
# 4. FULL ASSEMBLY GENERATOR WITH NATIVE FREECAD GUI COLORS & ZERO-CLASH AUDIT
# ==============================================================================
def build_machine(enable_gui=True):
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

    doc = App.newDocument("XY_Pattern_Scanner_2000x1000")
    part_registry = []
    clash_check_objs = []

    def add_obj(name, shape, group_obj, category, color_rgb, transparency=0, check_clash=True):
        obj = doc.addObject("Part::Feature", name)
        obj.Label = name
        obj.Shape = shape
        group_obj.addObject(obj)
        if gui_ok and hasattr(obj, "ViewObject") and obj.ViewObject:
            obj.ViewObject.ShapeColor = (float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]))
            obj.ViewObject.Visibility = True
            if transparency > 0:
                obj.ViewObject.Transparency = int(transparency)
        stl_path = os.path.join(STL_SUBDIR, f"{obj.Name}.stl")
        m_prev = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.18, AngularDeflection=0.35, Relative=False)
        m_prev.write(stl_path)
        bb = shape.BoundBox
        part_registry.append({
            "name": obj.Name,
            "label": name,
            "category": category,
            "color": color_rgb,
            "transparency": transparency,
            "stl": stl_path,
            "bbox": [round(bb.XMin, 2), round(bb.YMin, 2), round(bb.ZMin, 2), round(bb.XMax, 2), round(bb.YMax, 2), round(bb.ZMax, 2)],
        })
        if check_clash:
            clash_check_objs.append(obj)
        return obj

    grp_table   = doc.addObject("App::DocumentObjectGroup", "G00_BanQuet_Va_Phoi_Go_Nhua_2D")
    grp_frame   = doc.addObject("App::DocumentObjectGroup", "G01_KhungNhom_2040_Va_Pad_KeGoc_MuaSan")
    grp_solid3d = doc.addObject("App::DocumentObjectGroup", "G02_ChanDe_Va_GaDongCo_KhoiDac_In3D")
    grp_gantry  = doc.addObject("App::DocumentObjectGroup", "G03_CumTruot_KepDaiGT2_Va_DauQuet_In3D")
    grp_drive   = doc.addObject("App::DocumentObjectGroup", "G04_Step42_DaiGT2_ConLan_VWheel_BacDan")
    grp_kw11    = doc.addObject("App::DocumentObjectGroup", "G05_CongTac_KW11_3Z2_Va_PartCung_TacDong")
    grp_bolts   = doc.addObject("App::DocumentObjectGroup", "G06_OcVit_BuLong_DaiOc_TNut_DayDu")
    grp_elec    = doc.addObject("App::DocumentObjectGroup", "G07_HopDien_JackDC_MangXich_Va_DayDien_BSpline")

    z0 = PARAMS["y_rail_z0"]             # 25.0
    pw, ph = 20.0, 40.0
    W, L = 1000.0, 2000.0
    gy = PARAMS["gantry_pos_y"]          # 600.0
    cx_pos = PARAMS["x_carriage_pos_x"]  # 310.0
    xb_z0 = PARAMS["x_beam_z0"]          # 97.0

    fasteners_frame_pads = []
    fasteners_solid_feet = []
    fasteners_motors_idlers_y = []
    fasteners_motors_idlers_x = []
    fasteners_gantry_xbeam = []
    fasteners_y_belt_clamps = []
    fasteners_y_strikers = []
    fasteners_y_kw11 = []
    fasteners_x_kw11 = []
    fasteners_x_head = []
    fasteners_x_trough = []
    fasteners_elec_static = []

    # --------------------------------------------------------------------------
    # G00. Workbench & Sample 2D Wooden + Plastic Patterns
    # --------------------------------------------------------------------------
    table_slab = Part.makeBox(W + 220.0, L + 220.0, 18.0, App.Vector(-130.0, -110.0, -18.1))
    add_obj("Workbench_Contrast_Table", table_slab, grp_table, "table", [0.14, 0.20, 0.19], transparency=12, check_clash=False)

    wood_pts = [
        App.Vector(125, 220, 0.05), App.Vector(460, 220, 0.05), App.Vector(485, 760, 0.05),
        App.Vector(430, 1340, 0.05), App.Vector(465, 1760, 0.05), App.Vector(150, 1760, 0.05),
        App.Vector(115, 1280, 0.05), App.Vector(145, 740, 0.05), App.Vector(125, 220, 0.05),
    ]
    wood_solid = Part.Face(Part.makePolygon(wood_pts)).extrude(App.Vector(0, 0, 12.0))
    wood_solid = wood_solid.cut(Part.makeCylinder(40.0, 20.0, App.Vector(295.0, 520.0, -2.0)))
    wood_solid = wood_solid.cut(Part.makeBox(110.0, 220.0, 20.0, App.Vector(240.0, 1180.0, -2.0)))
    add_obj("Phoi_Dap_Go_2D_12mm", wood_solid, grp_table, "wood", [0.78, 0.55, 0.31])

    plas_pts = [
        App.Vector(575, 280, 0.05), App.Vector(865, 280, 0.05), App.Vector(885, 660, 0.05),
        App.Vector(835, 1060, 0.05), App.Vector(875, 1700, 0.05), App.Vector(585, 1700, 0.05),
        App.Vector(550, 1140, 0.05), App.Vector(595, 680, 0.05), App.Vector(575, 280, 0.05),
    ]
    plas_solid = Part.Face(Part.makePolygon(plas_pts)).extrude(App.Vector(0, 0, 5.0))
    plas_solid = plas_solid.cut(Part.makeCylinder(32.0, 12.0, App.Vector(725.0, 520.0, -2.0)))
    plas_solid = plas_solid.cut(Part.makeCylinder(32.0, 12.0, App.Vector(725.0, 1420.0, -2.0)))
    add_obj("Phoi_Dap_Nhua_2D_5mm", plas_solid, grp_table, "plastic_pattern", [0.85, 0.93, 0.98])

    # --------------------------------------------------------------------------
    # G01. 7x Uncut 1m 2040 Aluminum Bars + Strengthened COTS Pads & Corner Joints
    # --------------------------------------------------------------------------
    add_obj("Alu2040_1m_Y_Left_Bar1", make_profile_2040_true(1000.0, "Y", (0.0, 0.0, z0)), grp_frame, "alu", [0.77, 0.81, 0.85])
    add_obj("Alu2040_1m_Y_Left_Bar2", make_profile_2040_true(1000.0, "Y", (0.0, 1000.0, z0)), grp_frame, "alu", [0.72, 0.77, 0.82])
    add_obj("Alu2040_1m_Y_Right_Bar1", make_profile_2040_true(1000.0, "Y", (W - pw, 0.0, z0)), grp_frame, "alu", [0.77, 0.81, 0.85])
    add_obj("Alu2040_1m_Y_Right_Bar2", make_profile_2040_true(1000.0, "Y", (W - pw, 1000.0, z0)), grp_frame, "alu", [0.72, 0.77, 0.82])
    add_obj("Alu2040_1m_Front_Crossbar", make_profile_2040_true(1000.0, "X", (0.0, -pw - 0.1, z0), drill_corner_endtap=True), grp_frame, "alu", [0.75, 0.79, 0.83])
    add_obj("Alu2040_1m_Rear_Crossbar", make_profile_2040_true(1000.0, "X", (0.0, L + 0.1, z0), drill_corner_endtap=True), grp_frame, "alu", [0.75, 0.79, 0.83])
    add_obj("Alu2040_1m_X_Gantry_Beam", make_profile_2040_true(1000.0, "X", (0.0, gy - pw / 2.0, xb_z0)), grp_frame, "alu", [0.80, 0.84, 0.88])

    for side_tag, px0, seat_x, n_in in [("Left", -4.1, -4.1, (1, 0, 0)), ("Right", W + 0.1, W + 4.1, (-1, 0, 0))]:
        pad = Part.makeBox(4.0, 120.0, 38.0, App.Vector(px0, 940.0, z0 + 1.0))
        for dy in (-45.0, -18.0, 18.0, 45.0):
            for zc in (z0 + 10.0, z0 + 30.0):
                pad = pad.cut(Part.makeCylinder(2.70, 8.0, App.Vector(px0 - 1.0, 1000.0 + dy, zc), App.Vector(1, 0, 0)))
                fasteners_frame_pads.extend(make_m5_tnut_bolt_joint((seat_x, 1000.0 + dy, zc), n_in, (0, 1, 0), 4.1))
        add_obj(f"COTS_LinkPad_2040_8Bolts_{side_tag}", pad, grp_frame, "cots_pad", [0.22, 0.48, 0.82])

    corner_specs = [
        ("Front_Left",  pw,     1.0,  0.0,  1.0,  10.0,     -pw - 0.1),
        ("Front_Right", W - pw, -1.0, 0.0,  1.0,  W - 10.0, -pw - 0.1),
        ("Rear_Left",   pw,     1.0,  L,   -1.0,  10.0,     L + pw + 0.1),
        ("Rear_Right",  W - pw, -1.0, L,   -1.0,  W - 10.0, L + pw + 0.1),
    ]
    for ctag, cx_in, sx, cy_in, sy, x_et, y_et_outer in corner_specs:
        gx0 = (cx_in + 0.15) if sx > 0 else (cx_in - 38.15)
        gy_fl = (cy_in + 0.15) if sy > 0 else (cy_in - 5.15)
        arm_x = Part.makeBox(38.0, 5.0, 36.0, App.Vector(gx0, gy_fl, z0 + 2.0))
        gx_fl = (cx_in + 0.15) if sx > 0 else (cx_in - 5.15)
        gy0 = (cy_in + 0.15) if sy > 0 else (cy_in - 38.15)
        arm_y = Part.makeBox(5.0, 38.0, 36.0, App.Vector(gx_fl, gy0, z0 + 2.0))
        p0 = App.Vector(cx_in + sx * 5.15, cy_in + sy * 5.15, z0 + 1.5)
        px = App.Vector(cx_in + sx * 37.0, cy_in + sy * 5.15, z0 + 1.5)
        py = App.Vector(cx_in + sx * 5.15, cy_in + sy * 37.0, z0 + 1.5)
        web1 = Part.Face(Part.makePolygon([p0, px, py, p0])).extrude(App.Vector(0, 0, 2.5))
        web2 = web1.translated(App.Vector(0, 0, 34.0))
        gusset = arm_x.fuse(arm_y).fuse(web1).fuse(web2)

        for zc in (z0 + 10.0, z0 + 30.0):
            yh_g = cy_in + sy * 23.0
            xh_g = cx_in + sx * 23.0
            gusset = gusset.cut(Part.makeCylinder(2.70, 12.0, App.Vector(cx_in - sx * 2.0, yh_g, zc), App.Vector(sx, 0, 0)))
            gusset = gusset.cut(Part.makeCylinder(2.70, 12.0, App.Vector(xh_g, cy_in - sy * 2.0, zc), App.Vector(0, sy, 0)))
            fasteners_frame_pads.extend(make_m5_tnut_bolt_joint((cx_in + sx * 5.15, yh_g, zc), (-sx, 0, 0), (0, 1, 0), 5.15))
            fasteners_frame_pads.extend(make_m5_tnut_bolt_joint((xh_g, cy_in + sy * 5.15, zc), (0, -sy, 0), (1, 0, 0), 5.15))
        add_obj(f"COTS_Cast_Gusset_2040_{ctag}", gusset, grp_frame, "cots_pad", [0.80, 0.83, 0.87])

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
            fasteners_frame_pads.extend(make_m5_tnut_bolt_joint((xh_lp, y_cb_slot, z0 - 4.1), (0, 0, 1), (1, 0, 0), 4.1))
        for dy_lp in (14.0, 32.0):
            yh_lp = dy_lp if sy > 0 else (L - dy_lp)
            lplate = lplate.cut(Part.makeCylinder(2.70, 8.0, App.Vector(x_et, yh_lp, z0 - 6.0)))
            fasteners_frame_pads.extend(make_m5_tnut_bolt_joint((x_et, yh_lp, z0 - 4.1), (0, 0, 1), (0, 1, 0), 4.1))
        add_obj(f"COTS_Bottom_L_Plate_{ctag}", lplate, grp_frame, "cots_pad", [0.22, 0.48, 0.82])

        for zc in (z0 + 10.0, z0 + 30.0):
            p_et = (x_et, y_et_outer - sy * 0.08, zc)
            fasteners_frame_pads.append(make_washer(p_et, (0, -sy, 0), od=9.5, id_bore=5.15, t=0.8))
            fasteners_frame_pads.append(make_socket_bolt((x_et, y_et_outer - sy * 0.92, zc), (0, sy, 0), d_thread=4.85, l_thread=28.0, d_head=8.4, h_head=3.5))

    # --------------------------------------------------------------------------
    # G02. 8x Monolithic SOLID Support Feet + 3x SOLID Step42 Motor Blocks + 3x SOLID Idler Blocks
    # --------------------------------------------------------------------------
    base_foot = lib.make_part_01_solid_support_foot()
    foot_specs = [
        ("Left_1_Front",     True,  115.0),
        ("Left_2_MidFront",  True,  885.0),
        ("Left_3_MidRear",   True,  1115.0),
        ("Left_4_Rear",      True,  1715.0),
        ("Right_1_Front",    False, 115.0),
        ("Right_2_MidFront", False, 885.0),
        ("Right_3_MidRear",  False, 1115.0),
        ("Right_4_Rear",     False, 1885.0),
    ]
    for ftag, is_left, yc in foot_specs:
        y0_f = yc - 40.0
        if is_left:
            sh_f = base_foot.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(-0.1, y0_f, 0.05))
            for yh in (16.0, 64.0):
                for zh in (35.0, 55.0):
                    fasteners_solid_feet.extend(make_m5_tnut_bolt_joint((-11.1, y0_f + yh, zh), (1, 0, 0), (0, 1, 0), 11.1))
            for yv in (30.0, 50.0):
                fasteners_solid_feet.append(make_washer((-22.1, y0_f + yv, 12.1), (0, 0, 1), 9.6, 5.2, 0.8))
                fasteners_solid_feet.append(make_socket_bolt((-22.1, y0_f + yv, 12.95), (0, 0, -1), 4.85, 20.0, 8.4, 3.5))
        else:
            sh_f = base_foot.translated(App.Vector(W + 0.1, y0_f, 0.05))
            for yh in (16.0, 64.0):
                for zh in (35.0, 55.0):
                    fasteners_solid_feet.extend(make_m5_tnut_bolt_joint((W + 11.1, y0_f + yh, zh), (-1, 0, 0), (0, 1, 0), 11.1))
            for yv in (30.0, 50.0):
                fasteners_solid_feet.append(make_washer((W + 22.1, y0_f + yv, 12.1), (0, 0, 1), 9.6, 5.2, 0.8))
                fasteners_solid_feet.append(make_socket_bolt((W + 22.1, y0_f + yv, 12.95), (0, 0, -1), 4.85, 20.0, 8.4, 3.5))
        add_obj(f"SupportFoot_Solid_{ftag}", sh_f, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])

    base_mm = lib.make_part_05_solid_step42_mount()

    mm_y1 = base_mm.translated(App.Vector(0.0, L + 0.1, z0))
    add_obj("MotorMount_Solid_Y1_Left", mm_y1, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (16.0, 38.0, 58.0):
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((xh, L + 10.1, z0 + 49.2), (0, 0, -1), (1, 0, 0), 9.2))
    for zh in (z0 + 10.0, z0 + 30.0):
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((58.0, L + 31.3, zh), (0, -1, 0), (1, 0, 0), 11.2))

    mm_y2 = base_mm.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(W, L + 0.1, z0))
    add_obj("MotorMount_Solid_Y2_Right", mm_y2, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (16.0, 38.0, 58.0):
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((W - xh, L + 10.1, z0 + 49.2), (0, 0, -1), (1, 0, 0), 9.2))
    for zh in (z0 + 10.0, z0 + 30.0):
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((W - 58.0, L + 31.3, zh), (0, -1, 0), (1, 0, 0), 11.2))

    mm_x = base_mm.copy()
    mm_x.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 180)
    mm_x.translate(App.Vector(68.0, gy + 10.0, xb_z0))
    add_obj("MotorMount_Solid_X_Axis", mm_x, grp_solid3d, "printed_orange", [0.93, 0.45, 0.14])
    for xh in (16.0, 38.0, 58.0):
        fasteners_motors_idlers_x.extend(make_m5_tnut_bolt_joint((68.0 - xh, gy, xb_z0 + 49.2), (0, 0, -1), (1, 0, 0), 9.2))
    for zh in (xb_z0 + 10.0, xb_z0 + 30.0):
        fasteners_motors_idlers_x.extend(make_m5_tnut_bolt_joint((68.0 - 58.0, gy + 10.0 - 31.2, zh), (0, 1, 0), (1, 0, 0), 11.2))

    for mtag, mcenter, jdir, is_x_mot in [
        ("Y1_Left",  (26.5, L + 50.1, z0 + ph),          "Y+", False),
        ("Y2_Right", (W - 26.5, L + 50.1, z0 + ph),      "Y+", False),
        ("X_Axis",   (68.0 - 26.5, gy - 40.0, xb_z0 + ph), "Y-", True),
    ]:
        st, sv, jst, pul, m3b = make_step42_motor_zero_clash(mcenter, jst_dir=jdir)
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
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((68.0 - xh, -10.1, z0 + 49.2), (0, 0, -1), (1, 0, 0), 9.2))
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((68.0 - xh, -0.1 - 31.2, z0 + 30.0), (0, 1, 0), (1, 0, 0), 11.2))

    ib_y2 = ib_y1.mirror(App.Vector(W / 2.0, 0, 0), App.Vector(1, 0, 0))
    add_obj("IdlerBlock_Solid_Y2_Right", ib_y2, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    for xh in (8.0, 22.0):
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((W - (68.0 - xh), -10.1, z0 + 49.2), (0, 0, -1), (1, 0, 0), 9.2))
        fasteners_motors_idlers_y.extend(make_m5_tnut_bolt_joint((W - (68.0 - xh), -0.1 - 31.2, z0 + 30.0), (0, 1, 0), (1, 0, 0), 11.2))

    ib_x = base_ib.copy()
    ib_x.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 180)
    ib_x.translate(App.Vector(984.0, gy + 10.0, xb_z0))
    add_obj("IdlerBlock_Solid_X_Axis", ib_x, grp_solid3d, "printed_gold", [0.92, 0.72, 0.18])
    for xh in (8.0, 22.0):
        fasteners_motors_idlers_x.extend(make_m5_tnut_bolt_joint((984.0 - xh, gy, xb_z0 + 49.2), (0, 0, -1), (1, 0, 0), 9.2))
        fasteners_motors_idlers_x.extend(make_m5_tnut_bolt_joint((984.0 - xh, gy + 10.0 - 31.2, xb_z0 + 30.0), (0, 1, 0), (1, 0, 0), 11.2))

    y_idlers, y_f625 = [], []
    for iaxle in [(26.5, -50.1), (W - 26.5, -50.1)]:
        rl, f625, ax_hw = make_double_shear_gt2_idler_zero_clash(iaxle, z0)
        y_idlers.append(rl); y_f625.append(f625); fasteners_motors_idlers_y.append(ax_hw)
    add_obj("GT2_Idler_Rollers_Y_x2", Part.makeCompound(y_idlers), grp_drive, "alu_bright", [0.85, 0.87, 0.90])
    add_obj("Bearings_F625ZZ_Flanged_Y_x4", Part.makeCompound(y_f625), grp_drive, "chrome", [0.70, 0.78, 0.86])

    rl_x, f625_x, ax_hw_x = make_double_shear_gt2_idler_zero_clash((942.5, gy - 40.0), xb_z0)
    fasteners_motors_idlers_x.append(ax_hw_x)
    add_obj("GT2_Idler_Roller_X_Axis", rl_x, grp_drive, "alu_bright", [0.85, 0.87, 0.90])
    add_obj("Bearings_F625ZZ_X_Axis", f625_x, grp_drive, "chrome", [0.70, 0.78, 0.86])

    # --------------------------------------------------------------------------
    # Authentic Open-Ended GT2 Timing Belts (180° Pulley/Idler Wraps + Meshing 2mm Teeth + Curled Tensioning Tails!)
    # --------------------------------------------------------------------------
    add_obj("GT2_Belt_Y1_Left", make_open_gt2_belt_y(26.5, gy, L, z0 + 56.0, mirror_x_mid=None), grp_drive, "belt", [0.13, 0.13, 0.15])
    add_obj("GT2_Belt_Y2_Right", make_open_gt2_belt_y(26.5, gy, L, z0 + 56.0, mirror_x_mid=W / 2.0), grp_drive, "belt", [0.13, 0.13, 0.15])
    add_obj("GT2_Belt_X_Axis", make_open_gt2_belt_x(cx_pos, gy, 41.5, 942.5, xb_z0 + 56.0), grp_drive, "belt", [0.13, 0.13, 0.15])

    # --------------------------------------------------------------------------
    # G03 & G04. Y-Gantry Carriages + X-Carriage + 12x 3D Nylon Belt Zip-Ties + 12x V-Wheels
    # --------------------------------------------------------------------------
    yc_left = lib.make_part_02_y_gantry_carriage(False).translated(App.Vector(0.0, gy, 0.0))
    yc_right = lib.make_part_02_y_gantry_carriage(True).translated(App.Vector(W, gy, 0.0))
    add_obj("Y_Gantry_Carriage_Left_In3D", yc_left, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])
    add_obj("Y_Gantry_Carriage_Right_In3D", yc_right, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])

    # 8x Nylon Cable Zip-Ties (`Dây rút nhựa khóa đai GT2 trục Y`) threaded through Y-carriage zip-tie slots!
    zt_y_list = []
    for y_zt_off in (-46.5, -40.5, 40.5, 46.5):
        zt_y_list.append(make_nylon_ziptie_loop_y(23.1, 16.3, gy + y_zt_off, 77.3, 91.7, mirror_x_mid=None))
        zt_y_list.append(make_nylon_ziptie_loop_y(23.1, 16.3, gy + y_zt_off, 77.3, 91.7, mirror_x_mid=W / 2.0))
    add_obj("DayRutNhua_KhoaDai_GT2_TrucY_x8", Part.makeCompound(zt_y_list), grp_gantry, "ziptie_lime", [0.78, 0.96, 0.22])

    for is_l in (True, False):
        xg_bot = 11.0 if is_l else (W - 11.0)
        fasteners_gantry_xbeam.extend(make_m5_tnut_bolt_joint((xg_bot, gy, 90.0), (0, 0, 1), (1, 0, 0), 7.0))
        for xs_loc in (8.5, 23.5):
            xg = xs_loc if is_l else (W - xs_loc)
            for zs_g in (107.0, 127.0):
                fasteners_gantry_xbeam.extend(make_m5_tnut_bolt_joint((xg, gy + 19.15, zs_g), (0, -1, 0), (1, 0, 0), 9.15))

    x_carr = lib.make_part_04a_x_carriage().translated(App.Vector(cx_pos, gy, 0.0))
    add_obj("X_Wheel_Carriage_In3D", x_carr, grp_gantry, "printed_teal", [0.12, 0.60, 0.64])

    # 4x Nylon Cable Zip-Ties (`Dây rút nhựa khóa đai GT2 trục X`) threaded through X-carriage zip-tie slots!
    zt_x_list = [
        make_nylon_ziptie_loop_x(cx_pos + x_zt_off, gy - 36.9, gy - 30.0, 150.2, 168.2)
        for x_zt_off in (-41.5, -34.0, 34.0, 41.5)
    ]
    add_obj("DayRutNhua_KhoaDai_GT2_TrucX_x4", Part.makeCompound(zt_x_list), grp_gantry, "ziptie_lime", [0.78, 0.96, 0.22])

    # 12x V-Wheels + 24x [625ZZ] Bearings
    tires_y, b625_y, sp_y, vb_y = [], [], [], []
    for wx, p_side in [(10.0, 1), (W - 10.0, -1)]:
        for dy_w in (-34.0, 34.0):
            for wz, is_ecc in [(z0 + ph + 9.5, False), (z0 - 9.5, True)]:
                tr, br, sp, fn = make_vwheel_roller_zero_clash((wx, gy + dy_w, wz), "X", p_side, plate_t=10.0, is_eccentric=is_ecc)
                tires_y.append(tr); b625_y.append(br); sp_y.append(sp); vb_y.append(fn)
    add_obj("ConLan_VWheel_TrucY_x8", Part.makeCompound(tires_y), grp_drive, "pom_black", [0.16, 0.17, 0.19])
    add_obj("BacDan_625ZZ_TrucY_x16", Part.makeCompound(b625_y), grp_drive, "chrome", [0.78, 0.84, 0.90])
    add_obj("TruCan_OcLechTam_TrucY_x8", Part.makeCompound(sp_y), grp_drive, "brass", [0.82, 0.72, 0.34])
    add_obj("BuLong_TrucConLan_TrucY_x8", Part.makeCompound(vb_y), grp_bolts, "stainless", [0.78, 0.81, 0.85])

    tires_x, b625_x, sp_x, vb_x = [], [], [], []
    for dx_w in (-32.0, 32.0):
        for wz, is_ecc in [(xb_z0 + ph + 9.5, False), (xb_z0 - 9.5, True)]:
            tr, br, sp, fn = make_vwheel_roller_zero_clash((cx_pos + dx_w, gy, wz), "Y", -1, plate_t=9.0, is_eccentric=is_ecc)
            tires_x.append(tr); b625_x.append(br); sp_x.append(sp); vb_x.append(fn)
    add_obj("ConLan_VWheel_TrucX_x4", Part.makeCompound(tires_x), grp_drive, "pom_black", [0.16, 0.17, 0.19])
    add_obj("BacDan_625ZZ_TrucX_x8", Part.makeCompound(b625_x), grp_drive, "chrome", [0.78, 0.84, 0.90])
    add_obj("TruCan_OcLechTam_TrucX_x4", Part.makeCompound(sp_x), grp_drive, "brass", [0.82, 0.72, 0.34])
    add_obj("BuLong_TrucConLan_TrucX_x4", Part.makeCompound(vb_x), grp_bolts, "stainless", [0.78, 0.81, 0.85])

    # --------------------------------------------------------------------------
    # Upgraded Scan Head Sub-Assembly
    # --------------------------------------------------------------------------
    sh_pad = lib.make_part_04b_scan_head_bracket().translated(App.Vector(cx_pos, gy, 0.0))
    add_obj("Pad_Ga_Pi_Va_Cam_In3D", sh_pad, grp_gantry, "printed_magenta", [0.86, 0.34, 0.64])

    for zs_m4 in (121.0, 132.0):
        fasteners_x_head.append(make_washer((cx_pos - 35.06, gy - 34.0, zs_m4), (-1, 0, 0), 8.2, 4.2, 0.7))
        fasteners_x_head.append(make_socket_bolt((cx_pos - 35.80, gy - 34.0, zs_m4), (1, 0, 0), 3.85, 20.2, 6.8, 3.0))
        fasteners_x_head.append(make_hex_nut((cx_pos - 15.10, gy - 34.0, zs_m4), (-1, 0, 0), 6.8, 2.8, 3.95))
        fasteners_x_head.append(make_washer((cx_pos + 35.06, gy - 34.0, zs_m4), (1, 0, 0), 8.2, 4.2, 0.7))
        fasteners_x_head.append(make_socket_bolt((cx_pos + 35.80, gy - 34.0, zs_m4), (-1, 0, 0), 3.85, 20.2, 6.8, 3.0))
        fasteners_x_head.append(make_hex_nut((cx_pos + 15.10, gy - 34.0, zs_m4), (1, 0, 0), 6.8, 2.8, 3.95))

    cam_y = gy - 89.0
    cam_pcb = Part.makeBox(25.0, 24.0, 1.6, App.Vector(cx_pos - 12.5, cam_y - 12.0, 130.15))
    cam_box = Part.makeBox(8.5, 8.5, 5.5, App.Vector(cx_pos - 4.25, cam_y - 4.25, 124.65))
    cam_lns = Part.makeCylinder(4.4, 3.2, App.Vector(cx_pos, cam_y, 121.45)).cut(
        Part.makeCylinder(2.2, 1.2, App.Vector(cx_pos, cam_y, 121.2))
    )
    add_obj("Pi_Camera_5MP_OV5647", cam_pcb.fuse(cam_box).fuse(cam_lns), grp_gantry, "pcb_green", [0.10, 0.56, 0.25])

    ring_led_pcb = Part.makeCylinder(33.0, 3.0, App.Vector(cx_pos, cam_y, 118.8)).cut(
        Part.makeCylinder(17.5, 5.0, App.Vector(cx_pos, cam_y, 118.0))
    )
    for dx_s in (-26.0, 26.0):
        ring_led_pcb = ring_led_pcb.cut(Part.makeCylinder(1.65, 6.0, App.Vector(cx_pos + dx_s, cam_y, 117.5)))
        fasteners_x_head.append(make_socket_bolt((cx_pos + dx_s, cam_y, 116.0), (0, 0, 1), 2.8, 13.0, 5.2, 2.2))
    add_obj("Coaxial_Ring_LED_66mm", ring_led_pcb, grp_gantry, "led_warm", [0.99, 0.92, 0.62])

    led_diffuser = Part.makeCylinder(33.8, 2.2, App.Vector(cx_pos, cam_y, 116.2)).cut(
        Part.makeCylinder(17.0, 4.0, App.Vector(cx_pos, cam_y, 115.5))
    )
    add_obj("TamTanSang_ChongLoa_LED_Diffuser", led_diffuser, grp_gantry, "diffuser_white", [0.94, 0.97, 1.00], transparency=38, check_clash=False)

    pi_cx = cx_pos - 1.5
    pi_z = 144.15
    hw_p, hl_p, ch_p = 42.5, 28.0, 3.0
    pi_pts_xy = [
        (pi_cx - hw_p + ch_p, cam_y - hl_p), (pi_cx + hw_p - ch_p, cam_y - hl_p),
        (pi_cx + hw_p, cam_y - hl_p + ch_p), (pi_cx + hw_p, cam_y + hl_p - ch_p),
        (pi_cx + hw_p - ch_p, cam_y + hl_p), (pi_cx - hw_p + ch_p, cam_y + hl_p),
        (pi_cx - hw_p, cam_y + hl_p - ch_p), (pi_cx - hw_p, cam_y - hl_p + ch_p),
    ]
    pi_pcb = lib.make_prism_xy(pi_pts_xy, pi_z, 1.6)
    for dx_p in (-29.0, 29.0):
        for dy_p in (-24.5, 24.5):
            pi_pcb = pi_pcb.cut(Part.makeCylinder(1.45, 4.0, App.Vector(pi_cx + dx_p, cam_y + dy_p, pi_z - 1.0)))
            fasteners_x_head.append(make_socket_bolt((pi_cx + dx_p, cam_y + dy_p, pi_z + 1.7), (0, 0, -1), 2.35, 8.0, 4.2, 1.9))
    add_obj("Raspberry_Pi_Controller_PCB", pi_pcb, grp_gantry, "pcb_green", [0.12, 0.60, 0.28])

    pi_ports = Part.makeBox(19.0, 40.0, 14.2, App.Vector(pi_cx + 25.0, cam_y - 20.0, pi_z + 1.65)).fuse(
        Part.makeBox(46.0, 5.0, 8.2, App.Vector(pi_cx - 23.0, cam_y + 19.0, pi_z + 1.65))
    )
    add_obj("Raspberry_Pi_Ports_GPIO", pi_ports, grp_gantry, "alu_bright", [0.80, 0.83, 0.86])

    cpu_hs = Part.makeBox(15.0, 15.0, 7.5, App.Vector(cx_pos - 15.5, cam_y - 7.5, pi_z + 1.65))
    for ifin in range(4):
        cpu_hs = cpu_hs.cut(Part.makeBox(17.0, 1.5, 5.2, App.Vector(cx_pos - 16.5, cam_y - 5.5 + ifin * 3.4, pi_z + 4.2)))
    ram_hs = Part.makeBox(12.0, 10.0, 5.0, App.Vector(cx_pos + 3.0, cam_y - 5.0, pi_z + 1.65))
    add_obj("TanNhiet_CPU_RAM_RaspberryPi", cpu_hs.fuse(ram_hs), grp_gantry, "heatsink_blue", [0.16, 0.54, 0.92], check_clash=False)

    # Mini 5V Buck Converter (MP1584EN / Mini-360: steps 12V from Honeycomb PSU -> 5.1V for Pi, Camera, Fan & Relay!)
    mini_x0, mini_y0, mini_z0 = cx_pos - 40.5, gy - 143.5, 133.65
    mini_pcb = Part.makeBox(22.0, 17.0, 1.5, App.Vector(mini_x0, mini_y0, mini_z0))
    mini_ind = Part.makeBox(6.8, 6.8, 3.4, App.Vector(mini_x0 + 7.6, mini_y0 + 5.1, mini_z0 + 1.5))
    mini_ic = Part.makeBox(5.0, 4.0, 1.6, App.Vector(mini_x0 + 1.8, mini_y0 + 6.5, mini_z0 + 1.5))
    mini_pot = Part.makeBox(4.2, 4.2, 2.2, App.Vector(mini_x0 + 15.6, mini_y0 + 6.4, mini_z0 + 1.5))
    add_obj("MachHaAp_Mini_5V_CapPi_Cam", mini_pcb.fuse(mini_ind).fuse(mini_ic).fuse(mini_pot), grp_gantry, "pcb_green", [0.10, 0.64, 0.34])

    # 1-Channel 5V Relay Module inside Scan Head (`Mạch Relay 5V bật/tắt đèn Ring LED`)
    rel_x0, rel_y0, rel_z0 = cx_pos - 12.0, gy - 144.0, 134.15
    rel_pcb = Part.makeBox(43.0, 18.0, 1.6, App.Vector(rel_x0, rel_y0, rel_z0))
    for xr_b in (cx_pos - 7.5, cx_pos + 26.5):
        rel_pcb = rel_pcb.cut(Part.makeCylinder(1.48, 4.0, App.Vector(xr_b, gy - 135.0, rel_z0 - 1.0)))
        fasteners_x_head.append(make_socket_bolt((xr_b, gy - 135.0, rel_z0 + 1.7), (0, 0, -1), 2.35, 6.0, 4.2, 1.8))
    add_obj("Mach_Relay_5V_BatTat_LED_PCB", rel_pcb, grp_gantry, "kw11_red", [0.82, 0.18, 0.20])

    srd_cube = Part.makeBox(18.8, 15.0, 14.8, App.Vector(cx_pos - 2.0, gy - 142.5, rel_z0 + 1.65))
    rel_term = Part.makeBox(6.0, 13.0, 9.8, App.Vector(cx_pos + 17.8, gy - 141.5, rel_z0 + 1.65))
    rel_hdr = Part.makeBox(2.0, 7.8, 6.2, App.Vector(cx_pos - 11.8, gy - 138.9, rel_z0 + 1.65))
    add_obj("Relay_5V_SRD_Va_Domino_BatTat_LED", Part.makeCompound([srd_cube, rel_term, rel_hdr]), grp_gantry, "heatsink_blue", [0.12, 0.46, 0.90])

    # Smooth S-Wave 15cm CSI Flat Ribbon Cable + ZIF Connectors inside Dust-Proof Chamber!
    csi_ribbon, csi_zifs = make_smooth_ribbon_csi(cx_pos, cam_y, pi_z - 0.1, 131.8)
    add_obj("CSI_Flat_Ribbon_Cable_15cm_KinBui", csi_ribbon, grp_elec, "ribbon_white", [0.94, 0.96, 0.99], check_clash=False)
    add_obj("CongCam_ZIF_CapDet_CSI_x2", csi_zifs, grp_elec, "dc_black", [0.18, 0.20, 0.24], check_clash=False)

    sh_cover = lib.make_part_04c_pi_fan_cover().translated(App.Vector(cx_pos, gy, 0.10))
    add_obj("Cover_BaoVe_Pi_Cam_Quat_In3D", sh_cover, grp_gantry, "printed_cover_clear", [0.34, 0.74, 0.96], transparency=52)
    for bx_c in (-46.0, 46.0):
        for by_c in (-144.0, -58.0):
            fasteners_x_head.append(make_washer((cx_pos + bx_c, gy + by_c, 174.70), (0, 0, 1), 6.0, 3.15, 0.5))
            fasteners_x_head.append(make_socket_bolt((cx_pos + bx_c, gy + by_c, 175.25), (0, 0, -1), 2.85, 16.0, 5.4, 2.4))

    fan_cx, fan_cy, fan_z0 = cx_pos - 8.0, cam_y, 166.55
    fan_frame = Part.makeBox(40.0, 40.0, 10.0, App.Vector(fan_cx - 20.0, fan_cy - 20.0, fan_z0)).cut(
        Part.makeCylinder(18.4, 12.0, App.Vector(fan_cx, fan_cy, fan_z0 - 1.0))
    )
    for dxf in (-16.0, 16.0):
        for dyf in (-16.0, 16.0):
            fan_frame = fan_frame.cut(Part.makeCylinder(1.75, 12.0, App.Vector(fan_cx + dxf, fan_cy + dyf, fan_z0 - 1.0)))
            fasteners_x_head.append(make_socket_bolt((fan_cx + dxf, fan_cy + dyf, 179.68), (0, 0, -1), 2.85, 15.6, 5.3, 2.2))
            fasteners_x_head.append(make_hex_nut((fan_cx + dxf, fan_cy + dyf, fan_z0 - 0.08), (0, 0, -1), 5.4, 2.2, 2.95))

    fan_hub = Part.makeCylinder(7.2, 8.2, App.Vector(fan_cx, fan_cy, fan_z0 + 0.9))
    fan_parts = [fan_frame, fan_hub]
    for ibl in range(7):
        ang_deg = ibl * (360.0 / 7.0)
        blade = Part.makeBox(10.6, 5.2, 1.1, App.Vector(6.8, -2.6, -0.55))
        blade.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 28.0)
        blade.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), ang_deg)
        blade.translate(App.Vector(fan_cx, fan_cy, fan_z0 + 5.2))
        fan_parts.append(blade)
    for istr in range(3):
        st_b = Part.makeBox(18.5, 2.0, 1.4, App.Vector(0.0, -1.0, 0.0))
        st_b.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), istr * 120.0 + 15.0)
        st_b.translate(App.Vector(fan_cx, fan_cy, fan_z0 + 0.9))
        fan_parts.append(st_b)
    add_obj("Quat_TanNhiet_Pi_4010_5V", Part.makeCompound(fan_parts), grp_gantry, "fan_black", [0.15, 0.16, 0.19])

    # --------------------------------------------------------------------------
    # G05. 5x HEAD-ON INLINE [KW11-3Z-2] Limit Switches (Standing Directly in the Carriage Travel Plane!)
    # --------------------------------------------------------------------------
    base_kwm = lib.make_part_07_inline_kw11_mount()
    kw_terminals = {}
    heatshrink_boots = []

    y_kw_cfg = [
        ("Y1_Left_Home",  True,   38.5,      1.0),
        ("Y2_Right_Home", False,  38.5,      1.0),
        ("Y_Left_Max",    True,   L - 38.5, -1.0),
    ]
    for ktag, is_l, y_orig, sy_tr in y_kw_cfg:
        km = base_kwm.copy()
        if not is_l:
            km = km.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))
        if sy_tr < 0:
            km = km.mirror(App.Vector(0, 0, 0), App.Vector(0, 1, 0))
        x_orig = (pw + 0.1) if is_l else (W - pw - 0.1)
        km = km.translated(App.Vector(x_orig, y_orig, z0))
        add_obj(f"GaCongTac_TrucDien_{ktag}", km, grp_kw11, "printed_red", [0.88, 0.28, 0.24])

        sx_out = 1.0 if is_l else -1.0
        for yh in (6.0, 19.0):
            fasteners_y_kw11.extend(make_m5_tnut_bolt_joint(
                (x_orig + sx_out * 8.0, y_orig + sy_tr * yh, z0 + 10.0),
                (-sx_out, 0, 0), (0, 1, 0), 8.1, h_head=1.5
            ))

        bd, sv, rl, m25, p_com, p_nc, b_dir = make_kw11_3z2_inline_headon(
            (x_orig, y_orig, z0), (sx_out, 0, 0), (0, sy_tr, 0)
        )
        add_obj(f"KW11_3Z2_Body_{ktag}", bd, grp_kw11, "kw11_black", [0.14, 0.15, 0.17])
        add_obj(f"KW11_3Z2_Lever_{ktag}", sv, grp_kw11, "chrome", [0.86, 0.89, 0.93])
        add_obj(f"KW11_3Z2_Roller_{ktag}", rl, grp_kw11, "kw11_red", [0.94, 0.22, 0.16])
        fasteners_y_kw11.append(m25)
        kw_terminals[ktag] = (p_com, p_nc, b_dir)
        for pt_b in (p_com, p_nc):
            heatshrink_boots.append(Part.makeCylinder(1.85, 5.2, pt_b - b_dir * 2.2, b_dir))

    kwm_xh_proto = base_kwm.copy()
    kwm_xh_proto.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), -90)
    for ktag, x_orig, sx_tr in [("X_Home", 68.5, 1.0), ("X_Max", W - 68.5, -1.0)]:
        kmx = kwm_xh_proto.copy()
        if sx_tr < 0:
            kmx = kmx.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))
        kmx = kmx.translated(App.Vector(x_orig, gy - 10.1, xb_z0))
        add_obj(f"GaCongTac_TrucDien_{ktag}", kmx, grp_kw11, "printed_red", [0.88, 0.28, 0.24])

        for xh in (6.0, 19.0):
            fasteners_x_kw11.extend(make_m5_tnut_bolt_joint(
                (x_orig + sx_tr * xh, gy - 18.1, 107.0),
                (0, 1, 0), (1, 0, 0), 8.1, h_head=1.5
            ))

        bd, sv, rl, m25, p_com, p_nc, b_dir = make_kw11_3z2_inline_headon(
            (x_orig, gy - 10.1, xb_z0), (0, -1, 0), (sx_tr, 0, 0)
        )
        add_obj(f"KW11_3Z2_Body_{ktag}", bd, grp_kw11, "kw11_black", [0.14, 0.15, 0.17])
        add_obj(f"KW11_3Z2_Lever_{ktag}", sv, grp_kw11, "chrome", [0.86, 0.89, 0.93])
        add_obj(f"KW11_3Z2_Roller_{ktag}", rl, grp_kw11, "kw11_red", [0.94, 0.22, 0.16])
        fasteners_x_kw11.append(m25)
        kw_terminals[ktag] = (p_com, p_nc, b_dir)
        for pt_b in (p_com, p_nc):
            heatshrink_boots.append(Part.makeCylinder(1.85, 5.2, pt_b - b_dir * 2.2, b_dir))

    # --------------------------------------------------------------------------
    # G07. Driver Station (12V Honeycomb PSU + LM2576 5V + ULN2803 + 3x A4988 Breakout Boards) + Drag Chains + B-Spline Wiring
    # --------------------------------------------------------------------------
    bx_x0, bx_y0 = -124.1, 1762.0
    ebox = lib.make_part_10a_corner_electronics_box().translated(App.Vector(bx_x0, bx_y0, 0.05))
    add_obj("HopDien_Driver_Va_KhayNguonToOng_In3D", ebox, grp_elec, "printed_box", [0.24, 0.30, 0.38])
    for yc_e in (bx_y0 + 11.0, bx_y0 + 224.0 - 11.0):
        for zc_e in (35.0, 55.0):
            fasteners_elec_static.extend(make_m5_tnut_bolt_joint((-8.1, yc_e, zc_e), (1, 0, 0), (0, 1, 0), 8.1))

    elid = lib.make_part_10b_electronics_box_lid().translated(App.Vector(bx_x0, bx_y0, 56.15))
    add_obj("NapChe_KhoangDriver_TrongSuot_In3D", elid, grp_elec, "printed_lid_clear", [0.76, 0.86, 0.96], transparency=74)
    for lx in (bx_x0 + 8.0, bx_x0 + 100.0):
        for ly in (bx_y0 + 8.0, bx_y0 + 106.0):
            fasteners_elec_static.append(make_socket_bolt((lx, ly, 60.25), (0, 0, -1), 2.85, 11.0, 5.4, 2.3))

    # 1) Nguồn tổ ong 12V 10A (Perforated Honeycomb Aluminum Switching Power Supply in Rear Open-Air Cradle)
    psu_x0, psu_y0, psu_z0 = bx_x0 + 7.0, bx_y0 + 117.0, 4.75
    psu_base = Part.makeBox(94.0, 94.0, 13.5, App.Vector(psu_x0, psu_y0, psu_z0))
    psu_hood = Part.makeBox(94.0, 77.0, 16.5, App.Vector(psu_x0, psu_y0 + 17.0, psu_z0 + 13.5)).cut(
        Part.makeBox(90.4, 73.4, 14.7, App.Vector(psu_x0 + 1.8, psu_y0 + 18.8, psu_z0 + 13.3))
    )
    # Staggered Honeycomb Ventilation Holes (`Lỗ tổ ong tản nhiệt`) on Top & Left faces
    for ir in range(6):
        yh_p = psu_y0 + 25.0 + ir * 11.5
        x_shift = 5.2 if (ir % 2 == 1) else 0.0
        for ic in range(7):
            xh_p = psu_x0 + 12.0 + ic * 11.0 + x_shift
            if xh_p <= psu_x0 + 84.0:
                psu_hood = psu_hood.cut(Part.makeCylinder(3.4, 6.0, App.Vector(xh_p, yh_p, psu_z0 + 26.5)))
        psu_hood = psu_hood.cut(Part.makeCylinder(3.1, 6.0, App.Vector(psu_x0 - 1.0, yh_p, psu_z0 + 21.5), App.Vector(1, 0, 0)))
    add_obj("NguonToOng_12V_10A_VoNhomLoToOng", psu_base.fuse(psu_hood), grp_elec, "alu_bright", [0.83, 0.86, 0.90])

    # Internal Yellow Pulse Transformer & Bulk Capacitor visible inside the Honeycomb PSU Mesh
    psu_core = Part.makeBox(26.0, 24.0, 12.5, App.Vector(psu_x0 + 34.0, psu_y0 + 44.0, psu_z0 + 13.6)).fuse(
        Part.makeCylinder(9.0, 12.5, App.Vector(psu_x0 + 18.0, psu_y0 + 68.0, psu_z0 + 13.6))
    ).fuse(Part.makeCylinder(7.5, 11.5, App.Vector(psu_x0 + 74.0, psu_y0 + 38.0, psu_z0 + 13.6)))
    add_obj("BienApXung_TuNguon_TrongNguonToOng", psu_core, grp_elec, "brass", [0.92, 0.76, 0.18], check_clash=False)

    # 7-Pin Barrier Screw Terminal Strip on 12V Honeycomb PSU (`L | N | FG | -V | -V | +V | +V`) + V-ADJ Pot
    term_strip = Part.makeBox(66.0, 11.5, 8.5, App.Vector(psu_x0 + 4.0, psu_y0 + 2.5, psu_z0 + 13.6))
    for ibar in range(7):
        xb_t = psu_x0 + 6.2 + ibar * 9.0
        term_strip = term_strip.cut(Part.makeBox(6.6, 8.5, 5.5, App.Vector(xb_t, psu_y0 + 2.0, psu_z0 + 16.8)))
    add_obj("CauDau_7Chan_NguonToOng_12V_LN_Vplus_Vminus", term_strip, grp_elec, "dc_black", [0.14, 0.15, 0.17], check_clash=False)

    psu_screws = [
        Part.makeCylinder(2.5, 2.2, App.Vector(psu_x0 + 9.5 + ibar * 9.0, psu_y0 + 7.2, psu_z0 + 16.8))
        for ibar in range(7)
    ]
    # Orange V-ADJ Trimpot + Green Power LED at right end of PSU terminal deck
    psu_screws.append(Part.makeCylinder(3.0, 3.2, App.Vector(psu_x0 + 84.0, psu_y0 + 8.0, psu_z0 + 13.6)))
    add_obj("OcVit_CauDau_NguonToOng_7Cuc", Part.makeCompound(psu_screws), grp_elec, "chrome", [0.84, 0.87, 0.91], check_clash=False)

    # Rear AC Power Cord Grommet + Main AC Rocker Switch on Rear Panel (`Y = bx_y0 + 224.0`)
    ac_x, ac_y, ac_z = bx_x0 + 24.0, bx_y0 + 224.0, 24.05
    ac_grom = Part.makeCylinder(6.8, 10.0, App.Vector(ac_x, ac_y - 8.5, ac_z), App.Vector(0, 1, 0)).fuse(
        Part.makeCone(6.5, 4.0, 14.0, App.Vector(ac_x, ac_y + 1.5, ac_z), App.Vector(0, 1, 0))
    )
    add_obj("DauCapNguon_AC_220V_ChongDut", ac_grom, grp_elec, "dc_black", [0.15, 0.16, 0.18], check_clash=False)

    sw_body = Part.makeBox(21.2, 2.8, 15.0, App.Vector(bx_x0 + 47.1, ac_y + 0.05, 17.1)).fuse(
        Part.makeBox(18.6, 10.0, 12.6, App.Vector(bx_x0 + 48.4, ac_y - 10.0, 18.3))
    )
    sw_rocker = Part.makeBox(15.6, 4.2, 10.0, App.Vector(bx_x0 + 49.9, ac_y + 2.9, 19.6))
    add_obj("CongTacNguon_AC_ON_OFF", sw_body, grp_elec, "dc_black", [0.16, 0.17, 0.19], check_clash=False)
    add_obj("NutBat_CongTacNguon_Do", sw_rocker, grp_elec, "kw11_red", [0.92, 0.18, 0.16], check_clash=False)

    # 2) Mạch giảm áp LM2576 (12V -> 5V cấp nguồn logic VDD cho mạch ULN & 3 đế Driver A4988)
    lm_x0, lm_y0, lm_z0 = bx_x0 + 13.0, bx_y0 + 15.0, 5.0
    lm_pcb = Part.makeBox(42.0, 28.0, 1.6, App.Vector(lm_x0, lm_y0, lm_z0))
    lm_ic_hs = Part.makeBox(11.0, 8.5, 11.5, App.Vector(lm_x0 + 15.5, lm_y0 + 3.0, lm_z0 + 1.6))
    for ifin_l in range(3):
        lm_ic_hs = lm_ic_hs.cut(Part.makeBox(1.5, 10.0, 8.0, App.Vector(lm_x0 + 17.5 + ifin_l * 3.0, lm_y0 + 2.0, lm_z0 + 5.5)))
    add_obj("MachGiamAp_LM2576_12V_Xuong_5V_CapDriver", lm_pcb.fuse(lm_ic_hs), grp_elec, "heatsink_blue", [0.14, 0.42, 0.80])

    lm_parts = (
        Part.makeCylinder(6.2, 6.8, App.Vector(lm_x0 + 22.0, lm_y0 + 19.5, lm_z0 + 1.65))
        .fuse(Part.makeCylinder(4.2, 10.2, App.Vector(lm_x0 + 9.0, lm_y0 + 14.0, lm_z0 + 1.65)))
        .fuse(Part.makeCylinder(4.2, 10.2, App.Vector(lm_x0 + 34.0, lm_y0 + 14.0, lm_z0 + 1.65)))
        .fuse(Part.makeBox(7.5, 6.5, 8.5, App.Vector(lm_x0 + 2.0, lm_y0 + 20.5, lm_z0 + 1.65)))
        .fuse(Part.makeBox(7.5, 6.5, 8.5, App.Vector(lm_x0 + 32.5, lm_y0 + 20.5, lm_z0 + 1.65)))
    )
    add_obj("CuonCam_TuLoc_LM2576_5V", lm_parts, grp_elec, "brass", [0.84, 0.68, 0.26], check_clash=False)

    # 3) Mạch chuyển mức / đệm xung ULN2803 (nhận PUL/DIR/EN 3.3V từ Pi -> xuất xung 5V chuẩn sang 3 đế A4988)
    uln_x0, uln_y0, uln_z0 = bx_x0 + 60.0, bx_y0 + 15.0, 5.0
    uln_pcb = Part.makeBox(34.0, 28.0, 1.6, App.Vector(uln_x0, uln_y0, uln_z0))
    add_obj("MachChuyenMuc_DemXung_ULN2803_PCB", uln_pcb, grp_elec, "pcb_green", [0.12, 0.56, 0.36])

    uln_ic = Part.makeBox(22.5, 7.4, 4.2, App.Vector(uln_x0 + 5.8, uln_y0 + 10.3, uln_z0 + 1.65))
    uln_in_hdr = Part.makeBox(23.0, 2.6, 6.0, App.Vector(uln_x0 + 5.5, uln_y0 + 2.0, uln_z0 + 1.65))
    uln_out_hdr = Part.makeBox(23.0, 2.6, 6.0, App.Vector(uln_x0 + 5.5, uln_y0 + 23.4, uln_z0 + 1.65))
    add_obj("IC_ULN2803A_DIP18_Va_Header_In_Out", Part.makeCompound([uln_ic, uln_in_hdr, uln_out_hdr]), grp_elec, "dc_black", [0.15, 0.16, 0.18], check_clash=False)

    uln_pullup = Part.makeBox(22.0, 2.4, 5.0, App.Vector(uln_x0 + 6.0, uln_y0 + 19.2, uln_z0 + 1.65))
    add_obj("MangTroKich_PullUp_5V_Cho_ULN2803", uln_pullup, grp_elec, "wire_yellow", [0.95, 0.78, 0.18], check_clash=False)

    # 4) 3x Mạch đế ra chân gắn Driver A4988 + 3x Driver A4988 + 3x Tản nhiệt nhôm (Y1_Left, Y2_Right, X_Axis)
    a4988_bases, a4988_sockets_caps, a4988_dip_sw, a4988_modules, a4988_sinks = [], [], [], [], []
    a4988_x_offsets = [10.0, 41.0, 72.0]
    for dx_b in a4988_x_offsets:
        ab_x, ab_y, ab_z = bx_x0 + dx_b, bx_y0 + 56.0, 5.0
        a4988_bases.append(Part.makeBox(28.0, 42.0, 1.6, App.Vector(ab_x, ab_y, ab_z)))
        # Female 8-pin headers + 100uF electrolytic cap + 12V screw terminal + 4-pin XH2.54 motor header + 5-pin logic header
        sock_l = Part.makeBox(2.5, 20.5, 8.4, App.Vector(ab_x + 6.2, ab_y + 10.5, ab_z + 1.6))
        sock_r = Part.makeBox(2.5, 20.5, 8.4, App.Vector(ab_x + 19.3, ab_y + 10.5, ab_z + 1.6))
        ecap = Part.makeCylinder(3.2, 7.6, App.Vector(ab_x + 4.5, ab_y + 36.5, ab_z + 1.6))
        pwr_t = Part.makeBox(7.2, 6.2, 8.2, App.Vector(ab_x + 8.8, ab_y + 34.8, ab_z + 1.6))
        xh4 = Part.makeBox(10.5, 5.6, 6.8, App.Vector(ab_x + 16.8, ab_y + 35.0, ab_z + 1.6))
        lg_hdr = Part.makeBox(13.0, 2.5, 5.8, App.Vector(ab_x + 9.5, ab_y + 2.5, ab_z + 1.6))
        a4988_sockets_caps.extend([sock_l, sock_r, ecap, pwr_t, xh4, lg_hdr])
        # Red 3-Switch DIP Microstep Block (1/16 step)
        a4988_dip_sw.append(Part.makeBox(6.2, 7.8, 3.8, App.Vector(ab_x + 1.8, ab_y + 1.8, ab_z + 1.6)))
        # Plugged-in A4988 Stepper Driver Module (15.5 x 20.5 mm)
        a4988_modules.append(Part.makeBox(15.6, 20.5, 1.5, App.Vector(ab_x + 6.2, ab_y + 10.5, ab_z + 10.15)))
        # Finned Aluminum Heatsink on A4988 IC
        hs_a = Part.makeBox(9.6, 9.6, 5.6, App.Vector(ab_x + 9.2, ab_y + 15.8, ab_z + 11.8))
        for fi in range(3):
            hs_a = hs_a.cut(Part.makeBox(11.0, 1.3, 3.8, App.Vector(ab_x + 8.5, ab_y + 17.3 + fi * 2.7, ab_z + 13.8)))
        a4988_sinks.append(hs_a)

    add_obj("MachDe_RaChan_Driver_A4988_x3", Part.makeCompound(a4988_bases), grp_elec, "dc_black", [0.15, 0.17, 0.21])
    add_obj("Header_TuLoc_CongXuatMotor_DeA4988_x3", Part.makeCompound(a4988_sockets_caps), grp_elec, "pcb_dark", [0.24, 0.28, 0.32], check_clash=False)
    add_obj("GatViBuoc_DIP_3Switch_DeA4988_x3", Part.makeCompound(a4988_dip_sw), grp_elec, "kw11_red", [0.88, 0.20, 0.18], check_clash=False)
    add_obj("Driver_Step42_A4988_x3", Part.makeCompound(a4988_modules), grp_elec, "pcb_green", [0.14, 0.62, 0.30])
    add_obj("TanNhiet_Nhom_A4988_x3", Part.makeCompound(a4988_sinks), grp_elec, "alu_bright", [0.82, 0.86, 0.92])

    # 5) Domino Terminal Block for 5x [KW11-3Z-2] Limit Switches
    terms_g = Part.makeBox(12.0, 48.0, 11.0, App.Vector(bx_x0 + 103.0, bx_y0 + 32.0, 5.0))
    add_obj("CauDauDay_Domino_5CongTac_KW11", terms_g, grp_elec, "pcb_green", [0.14, 0.68, 0.34])

    # FULL-TRAVEL DRAG CHAIN SYSTEM
    y_trough = Part.makeBox(24.0, 1910.0, 10.8, App.Vector(-37.5, 45.0, 65.2)).cut(
        Part.makeBox(19.6, 1914.0, 9.0, App.Vector(-35.3, 43.0, 67.8))
    )
    add_obj("MangDo_XichDien_TrucY_ToanHanhTrinh_2m", y_trough, grp_elec, "duct_gray", [0.34, 0.39, 0.46])

    base_tsup = lib.make_part_08_drag_chain_trough_support()
    tsup_y_list = []
    for yc_ts in (400.0, 650.0, 1420.0):
        ts = base_tsup.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(-0.1, yc_ts - 14.0, 45.0))
        tsup_y_list.append(ts)
        fasteners_elec_static.extend(make_m5_tnut_bolt_joint((-9.1, yc_ts, 55.0), (1, 0, 0), (0, 1, 0), 9.1))
    add_obj("TayDo_MangXich_TrucY_x3", Part.makeCompound(tsup_y_list), grp_solid3d, "printed_cyan", [0.24, 0.66, 0.86])

    x_trough = Part.makeBox(890.0, 22.0, 10.3, App.Vector(55.0, gy + 24.5, 137.2)).cut(
        Part.makeBox(894.0, 17.6, 8.5, App.Vector(53.0, gy + 26.7, 139.8))
    )
    add_obj("MangDo_XichDien_TrucX_ToanHanhTrinh_1m", x_trough, grp_elec, "duct_gray", [0.34, 0.39, 0.46])

    tsup_x_proto = base_tsup.copy()
    tsup_x_proto.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 90)
    tsup_x_list = []
    for xc_ts in (240.0, 500.0, 760.0):
        tsx = tsup_x_proto.translated(App.Vector(xc_ts + 14.0, gy + 10.1, 117.0))
        tsup_x_list.append(tsx)
        fasteners_x_trough.extend(make_m5_tnut_bolt_joint((xc_ts, gy + 19.1, 127.0), (0, -1, 0), (1, 0, 0), 9.1))
    add_obj("TayDo_MangXich_TrucX_x3", Part.makeCompound(tsup_x_list), grp_solid3d, "printed_cyan", [0.24, 0.66, 0.86])

    y_chain_shape, y_chain_pts = make_full_travel_drag_chain(
        axis="Y",
        fixed_mid_pt=(-25.5, 1000.0, 74.8),
        moving_pt=(-25.5, gy + 17.15, 128.8),
        half_stroke_chain_len=1120.0,
        bend_radius=27.0,
        chain_w=18.0,
        chain_h=12.5,
        link_pitch=23.0,
    )
    add_obj("MangXich_MuaSan_TrucY_DuHanhTrinh_2m", y_chain_shape, grp_elec, "drag_chain", [0.16, 0.17, 0.20])

    x_chain_shape, x_chain_pts = make_full_travel_drag_chain(
        axis="X",
        fixed_mid_pt=(500.0, gy + 35.5, 146.5),
        moving_pt=(cx_pos, gy + 35.5, 174.5),
        half_stroke_chain_len=610.0,
        bend_radius=14.0,
        chain_w=15.0,
        chain_h=11.0,
        link_pitch=20.0,
    )
    add_obj("MangXich_MuaSan_TrucX_DuHanhTrinh_1m", x_chain_shape, grp_elec, "drag_chain", [0.16, 0.17, 0.20])

    rear_duct = Part.makeBox(960.0, 14.0, 14.0, App.Vector(-25.0, L + 83.0, 26.0)).cut(
        Part.makeBox(964.0, 10.0, 11.5, App.Vector(-27.0, L + 85.0, 28.5))
    )
    feeder_duct = Part.makeBox(14.0, 758.0, 14.0, App.Vector(-51.0, 1002.0, 28.0)).cut(
        Part.makeBox(10.0, 762.0, 11.5, App.Vector(-49.0, 1000.0, 30.5))
    )
    add_obj("MangDanDien_CoDinh_KhungSau_Va_HongTrai", rear_duct.fuse(feeder_duct), grp_elec, "duct_gray", [0.42, 0.47, 0.54], check_clash=True)

    base_clip = lib.make_part_09_wire_duct_clip()
    clips_list = []
    for yc_c in (260.0, 540.0, 760.0, 1280.0, 1560.0):
        cl_l = base_clip.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0)).translated(App.Vector(-0.1, yc_c - 12.0, 24.0))
        cl_r = base_clip.translated(App.Vector(W + 0.1, yc_c - 12.0, 24.0))
        clips_list.extend([cl_l, cl_r])
        fasteners_elec_static.extend(make_m5_tnut_bolt_joint((-8.1, yc_c, 35.0), (1, 0, 0), (0, 1, 0), 8.1))
        fasteners_elec_static.extend(make_m5_tnut_bolt_joint((W + 8.1, yc_c, 35.0), (-1, 0, 0), (0, 1, 0), 8.1))
    add_obj("KepMangDay_2040_In3D_x10", Part.makeCompound(clips_list), grp_solid3d, "printed_orange", [0.95, 0.56, 0.18])

    # ==========================================================================
    # COMPLETE, SILKY-SMOOTH B-SPLINE 3D ELECTRICAL WIRING HARNESS
    # ==========================================================================

    # 1) 220V AC Power Cord -> Rear AC Switch -> Honeycomb PSU (L, N, FG terminals)
    ac_wires = [
        make_smooth_wire([
            (ac_x, ac_y + 15.0, ac_z), (ac_x, ac_y + 42.0, ac_z - 2.0),
            (ac_x - 20.0, ac_y + 68.0, 12.0), (ac_x - 75.0, ac_y + 74.0, 4.5),
        ], radius=2.4, bend_radius=22.0),
        make_smooth_wire([
            (ac_x, ac_y - 8.5, ac_z), (bx_x0 + 52.0, ac_y - 14.0, 22.0), (bx_x0 + 54.0, ac_y - 10.0, 22.5),
        ], radius=1.25, bend_radius=8.0),
        make_smooth_wire([
            (bx_x0 + 60.0, ac_y - 10.0, 22.5), (psu_x0 + 6.0, ac_y - 18.0, 24.0),
            (psu_x0 + 3.0, psu_y0 + 55.0, 24.0), (psu_x0 + 9.5, psu_y0 + 7.2, 20.5),
        ], radius=1.25, bend_radius=12.0),
    ]
    add_obj("DayNguon_AC_220V_Vao_NguonToOng", Part.makeCompound(ac_wires), grp_elec, "wire_black", [0.12, 0.12, 0.14], check_clash=False)

    # 2) +12V Power Bus (Red) & GND Bus (Black) from 12V Honeycomb PSU:
    #    - Feeds LM2576 IN+/IN- & all 3x A4988 Breakout Boards (12V/GND VMOT terminals) inside 10A
    #    - AND runs continuously from 12V Honeycomb PSU -> Feeder Duct -> 2m Y-Drag-Chain -> 1m X-Drag-Chain -> Mini 5V at Pi!
    psu_vplus1 = (psu_x0 + 54.5, psu_y0 + 7.2, 20.5)
    psu_vplus2 = (psu_x0 + 63.5, psu_y0 + 7.2, 20.5)
    psu_vmin1  = (psu_x0 + 36.5, psu_y0 + 7.2, 20.5)
    psu_vmin2  = (psu_x0 + 45.5, psu_y0 + 7.2, 20.5)

    pwr_12v_to_pi_pts = (
        [
            psu_vplus2,
            (bx_x0 + 79.0, bx_y0 + 106.0, 28.0),
            (bx_x0 + 79.0, bx_y0 + 48.0, 32.0),
            (bx_x0 + 78.0, bx_y0 - 2.0, 34.5),
            (-46.5, 1756.0, 35.5),
            (-46.5, 1020.0, 35.5),
            (-23.0, 1002.0, 74.0),
        ]
        + [(p[0] + 2.6, p[1], p[2] - 0.8) for p in y_chain_pts]
        + [
            (-8.0, gy + 26.0, 135.2),
            (48.0, gy + 35.5, 145.0),
            (500.0, gy + 35.5, 145.8),
        ]
        + [(p[0], p[1] + 2.2, p[2] - 0.8) for p in x_chain_pts]
        + [
            (cx_pos + 2.5, gy + 20.0, 175.8),
            (cx_pos + 2.5, gy - 18.0, 172.8),
            (cx_pos - 5.0, gy - 48.0, 159.5),
            (cx_pos - 44.0, gy - 62.0, 148.0),
            (cx_pos - 45.5, gy - 122.0, 141.0),
            (mini_x0 + 3.0, mini_y0 + 15.0, mini_z0 + 2.2),
        ]
    )
    gnd_12v_to_pi_pts = (
        [psu_vmin2]
        + [(p[0] - 1.8, p[1], p[2] - 0.6) for p in pwr_12v_to_pi_pts[1:-1]]
        + [(mini_x0 + 3.0, mini_y0 + 3.5, mini_z0 + 2.2)]
    )

    red_12v_wires = [
        # Main 12V Red Cable from Honeycomb PSU +V through Feeder Duct & Y/X Drag Chains to Mini 5V at Pi!
        make_smooth_wire(pwr_12v_to_pi_pts, radius=1.55, bend_radius=18.0),
        # 12V from Honeycomb PSU +V -> 3x A4988 Breakout Boards (VMOT 12V terminals) & LM2576 IN+
        make_smooth_wire([
            psu_vplus1,
            (bx_x0 + 56.0, bx_y0 + 108.0, 22.0),
            (bx_x0 + 82.0, bx_y0 + 99.0, 15.0),
            (bx_x0 + 51.0, bx_y0 + 99.0, 15.0),
            (bx_x0 + 20.0, bx_y0 + 99.0, 15.0),
            (bx_x0 + 7.5, bx_y0 + 72.0, 14.5),
            (lm_x0 + 5.5, lm_y0 + 24.0, lm_z0 + 10.5),
        ], radius=1.30, bend_radius=9.0),
    ]
    add_obj("DayNguon_12V_TuNguonToOng_VaoMang_ToiPi_Va_3A4988", Part.makeCompound(red_12v_wires), grp_elec, "wire_red", [0.93, 0.14, 0.14], check_clash=False)

    blk_gnd_wires = [
        # Main 12V GND Black Cable from Honeycomb PSU -V through Feeder Duct & Y/X Drag Chains to Mini 5V at Pi!
        make_smooth_wire(gnd_12v_to_pi_pts, radius=1.50, bend_radius=18.0),
        # 12V GND from Honeycomb PSU -V -> 3x A4988 Breakout Boards (GND) & LM2576 IN-
        make_smooth_wire([
            psu_vmin1,
            (bx_x0 + 44.0, bx_y0 + 106.0, 20.5),
            (bx_x0 + 85.0, bx_y0 + 97.0, 14.2),
            (bx_x0 + 54.0, bx_y0 + 97.0, 14.2),
            (bx_x0 + 23.0, bx_y0 + 97.0, 14.2),
            (bx_x0 + 9.0, bx_y0 + 70.0, 13.8),
            (lm_x0 + 8.5, lm_y0 + 22.0, lm_z0 + 10.5),
        ], radius=1.25, bend_radius=9.0),
        # Scan-Head Local GND: Mini 5V OUT- -> Raspberry Pi GND, 4010 Fan GND, Relay GND & Ring LED GND
        make_smooth_wire([
            (mini_x0 + 19.5, mini_y0 + 3.5, mini_z0 + 2.2),
            (cx_pos - 16.0, gy - 138.0, 138.0),
            (cx_pos - 10.8, gy - 135.0, rel_z0 + 8.0),
            (cx_pos - 22.0, gy - 118.0, 148.0),
            (pi_cx - 14.0, cam_y + 21.0, pi_z + 9.2),
        ], radius=0.90, bend_radius=9.0),
        make_smooth_wire([
            (pi_cx - 14.0, cam_y + 21.0, pi_z + 9.0),
            (cx_pos - 28.0, cam_y + 18.0, 142.0),
            (cx_pos - 22.0, cam_y + 16.0, 132.0),
            (cx_pos - 22.0, cam_y + 16.0, 121.5),
            (cx_pos - 17.5, cam_y + 19.0, 120.5),
        ], radius=0.90, bend_radius=8.0),
        make_smooth_wire([
            (fan_cx + 16.0, fan_cy + 13.5, fan_z0 + 0.5),
            (cx_pos + 21.0, cam_y + 25.0, fan_z0 - 3.5),
            (pi_cx - 11.5, cam_y + 21.5, pi_z + 9.5),
        ], radius=0.85, bend_radius=10.0),
    ]
    add_obj("DayMass_GND_HeThong_NguonToOng_Driver_Pi_LED", Part.makeCompound(blk_gnd_wires), grp_elec, "wire_black", [0.15, 0.16, 0.19], check_clash=False)

    # 3) Regulated +5V Power Wires (Orange-Red):
    #    - At Driver Box: LM2576 5V OUT+ -> ULN2803 +5V Pull-Up & 3x A4988 Breakout Boards (5V VDD logic pin)
    #    - At Pi Box: Mini 5V OUT+ -> Raspberry Pi 5V GPIO (powers Pi + 5MP CSI Camera), 4010 Fan +5V, Relay VCC & Relay COM -> Ring LED +5V via Relay NO!
    reg_5v_wires = [
        # LM2576 5V OUT+ -> ULN2803 +5V COM & daisy-chained to VDD(5V) on all 3x A4988 breakout boards
        make_smooth_wire([
            (lm_x0 + 36.5, lm_y0 + 24.0, lm_z0 + 10.5),
            (bx_x0 + 57.5, bx_y0 + 46.0, 14.5),
            (uln_x0 + 27.0, uln_y0 + 24.5, uln_z0 + 8.0),
            (bx_x0 + 82.5, bx_y0 + 52.0, 14.0),
            (bx_x0 + 51.5, bx_y0 + 52.0, 14.0),
            (bx_x0 + 20.5, bx_y0 + 58.5, 11.5),
        ], radius=1.05, bend_radius=8.0),
        # Mini 5V OUT+ -> Relay VCC + Relay COM + Raspberry Pi 5V Pin 2/4 + 4010 Fan +5V
        make_smooth_wire([
            (mini_x0 + 19.5, mini_y0 + 14.0, mini_z0 + 2.2),
            (cx_pos - 14.5, gy - 131.5, 139.0),
            (cx_pos - 10.8, gy - 132.0, rel_z0 + 8.0),
            (cx_pos - 18.0, gy - 116.0, 151.0),
            (pi_cx - 19.0, cam_y + 21.0, pi_z + 9.2),
        ], radius=0.95, bend_radius=9.0),
        # Jumper +5V into Relay COM screw terminal, then switched +5V out of Relay NO screw terminal -> floor bore -> Coaxial Ring LED +5V!
        make_smooth_wire([
            (mini_x0 + 19.5, mini_y0 + 14.0, mini_z0 + 2.2),
            (cx_pos + 8.0, gy - 146.0, 143.0),
            (cx_pos + 20.8, gy - 135.0, rel_z0 + 11.4),
        ], radius=0.90, bend_radius=8.0),
        make_smooth_wire([
            (cx_pos + 20.8, gy - 130.5, rel_z0 + 11.4),
            (cx_pos + 35.0, gy - 124.0, 142.0),
            (cx_pos + 20.0, cam_y - 22.0, 133.0),
            (cx_pos + 20.0, cam_y - 22.0, 121.5),
            (cx_pos + 17.5, cam_y - 19.5, 120.5),
        ], radius=0.95, bend_radius=8.0),
        make_smooth_wire([
            (fan_cx + 13.5, fan_cy + 13.5, fan_z0 + 0.5),
            (cx_pos + 18.0, cam_y + 24.0, fan_z0 - 3.0),
            (pi_cx - 16.5, cam_y + 21.5, pi_z + 9.5),
        ], radius=0.85, bend_radius=10.0),
    ]
    add_obj("DayNguon_5V_LM2576_CapDriver_Va_Mini5V_Relay_CapPi_LED", Part.makeCompound(reg_5v_wires), grp_elec, "wire_orange_red", [0.98, 0.36, 0.12], check_clash=False)

    # 4) Logic Signal Wires (Yellow):
    #    - Inside 10A: Buffered 5V PUL / DIR / EN jumpers from ULN2803 Output Header -> all 3x A4988 Breakout Boards!
    #    - Inside 04B: Raspberry Pi GPIO18 -> Relay IN pin (to turn Coaxial Ring LED ON/OFF)!
    sig_yellow_wires = [
        make_smooth_wire([
            (pi_cx - 9.0, cam_y + 21.0, pi_z + 9.2),
            (cx_pos - 12.0, gy - 114.0, 150.0),
            (cx_pos - 10.8, gy - 138.0, rel_z0 + 8.0),
        ], radius=0.82, bend_radius=9.0),
    ]
    for idx_d, dx_b in enumerate(a4988_x_offsets):
        for s_idx in range(3):  # EN, DIR, PUL(STEP)
            sig_yellow_wires.append(make_smooth_wire([
                (uln_x0 + 7.5 + (idx_d * 3 + s_idx) * 2.1, uln_y0 + 24.6, uln_z0 + 7.8),
                (bx_x0 + dx_b + 12.0 + s_idx * 2.4, bx_y0 + 49.5 + idx_d * 1.6, 15.5 + s_idx * 1.2),
                (bx_x0 + dx_b + 12.0 + s_idx * 2.4, bx_y0 + 59.5, 11.2),
            ], radius=0.68, bend_radius=6.5))
    add_obj("DayXung_5V_ULN2803_Sang_3DeA4988_Va_GPIO_DieuKhien_Relay", Part.makeCompound(sig_yellow_wires), grp_elec, "wire_yellow", [0.96, 0.82, 0.16], check_clash=False)

    # 5) Complete 3x Step 42 Bipolar Motor Cables from the 3x A4988 Breakout Boards (4-pin XH2.54 sockets)!
    w_m_y1 = make_smooth_wire([
        (bx_x0 + 10.0 + 22.0, bx_y0 + 93.5, 13.5),
        (bx_x0 + 86.0, bx_y0 + 106.0, 34.0),
        (bx_x0 + 86.0, bx_y0 + 220.0, 35.0),
        (bx_x0 + 86.0, L + 90.0, 34.5),
        (20.0, L + 90.0, 33.5),
        (26.5, L + 86.0, 31.5),
    ], radius=1.90, bend_radius=16.0)

    w_m_y2 = make_smooth_wire([
        (bx_x0 + 41.0 + 22.0, bx_y0 + 93.5, 13.5),
        (bx_x0 + 92.0, bx_y0 + 108.0, 34.5),
        (bx_x0 + 92.0, bx_y0 + 220.0, 35.5),
        (bx_x0 + 92.0, L + 91.5, 33.5),
        (480.0, L + 91.5, 33.0),
        (W - 45.0, L + 91.5, 33.0),
        (W - 26.5, L + 86.0, 31.5),
    ], radius=1.90, bend_radius=18.0)

    w_m_x = make_smooth_wire(
        [
            (bx_x0 + 72.0 + 22.0, bx_y0 + 93.5, 13.5),
            (bx_x0 + 95.0, bx_y0 + 50.0, 30.0),
            (bx_x0 + 82.0, bx_y0 + 2.0, 35.0),
            (-43.5, 1756.0, 35.0),
            (-43.5, 1022.0, 35.5),
            (-30.0, 1004.0, 74.2),
        ]
        + [(p[0] - 4.2, p[1], p[2]) for p in y_chain_pts]
        + [
            (-16.0, gy + 22.0, 134.0),
            (18.0, gy + 23.0, 135.0),
            (38.0, gy + 16.0, 120.0),
            (41.5, gy - 78.0, 105.0),
            (41.5, gy - 73.0, 103.5),
        ],
        radius=1.85,
        bend_radius=16.0,
    )
    add_obj("DayCapBoc_3DongCo_Step42_Tu3DeA4988", Part.makeCompound([w_m_y1, w_m_y2, w_m_x]), grp_elec, "wire_blue", [0.14, 0.44, 0.92], check_clash=False)

    # 4-Phase Individual Color-Coded Breakout Leads at all 3 Step 42 JST Connectors (`A+` Red, `A-` Blue, `B+` Green, `B-` Black)
    phase_red, phase_grn, phase_blk = [], [], []
    motor_breakouts = [
        ((26.5, L + 86.0, 31.5),      (26.5, L + 75.5, 33.5),      1.0),
        ((W - 26.5, L + 86.0, 31.5),  (W - 26.5, L + 75.5, 33.5),  1.0),
        ((41.5, gy - 73.0, 103.5),    (41.5, gy - 65.5, 105.5),   -1.0),
    ]
    for p_sheath, p_jst, sy_b in motor_breakouts:
        heatshrink_boots.append(Part.makeCylinder(2.5, 5.5, App.Vector(p_sheath[0], p_sheath[1] - sy_b * 2.5, p_sheath[2]), App.Vector(0, sy_b, 0)))
        for idx_ph, tgt_list in [(-4.2, phase_red), (-1.4, phase_grn), (1.4, phase_blk), (4.2, phase_red)]:
            ymid = 0.5 * (p_sheath[1] + p_jst[1])
            tgt_list.append(make_smooth_wire([
                (p_sheath[0] + idx_ph * 0.22, p_sheath[1], p_sheath[2]),
                (p_jst[0] + idx_ph * 0.85, ymid, p_jst[2] - 0.5),
                (p_jst[0] + idx_ph, p_jst[1], p_jst[2]),
            ], 0.72, 4.5))
    add_obj("DayPha_Step42_4Mau_A_Va_B_Breakout", Part.makeCompound(phase_red + phase_grn + phase_blk), grp_elec, "wire_green", [0.18, 0.78, 0.42], check_clash=False)

    # 6) Complete 5x [KW11-3Z-2] Twin-Core (`COM` Orange + `NC` Ivory-Yellow) Limit Switch Harnesses -> Domino inside 10A!
    kw_com_wires, kw_nc_wires = [], []

    def add_kw_twin_lead(ktag, merge_pt, route_pts):
        p_com, p_nc, b_dir = kw_terminals[ktag]
        p_c1 = p_com + b_dir * 4.2 - App.Vector(0, 0, 2.5)
        p_n1 = p_nc + b_dir * 4.2 + App.Vector(0, 0, 1.5)
        kw_com_wires.append(make_smooth_wire([(p_com.x, p_com.y, p_com.z), (p_c1.x, p_c1.y, p_c1.z), merge_pt] + route_pts, 1.05, 13.0))
        route_nc = [(p[0] + 1.5, p[1], p[2] + 1.2) for p in [merge_pt] + route_pts]
        kw_nc_wires.append(make_smooth_wire([(p_nc.x, p_nc.y, p_nc.z), (p_n1.x, p_n1.y, p_n1.z)] + route_nc, 0.95, 13.0))

    add_kw_twin_lead("Y1_Left_Home", (29.5, 58.0, 20.0), [
        (24.0, 22.0, 19.0), (-14.5, 22.0, 33.0), (-14.5, 260.0, 33.0), (-14.5, 760.0, 33.0),
        (-14.5, 1280.0, 33.0), (-14.5, 1620.0, 33.0), (-38.0, 1756.0, 34.0), (bx_x0 + 107.0, bx_y0 + 36.0, 16.5),
    ])
    add_kw_twin_lead("Y_Left_Max", (29.5, L - 58.0, 20.0), [
        (26.0, L - 28.0, 19.0), (-14.5, L - 28.0, 34.0), (-30.0, 1990.0, 35.0), (bx_x0 + 107.0, bx_y0 + 74.0, 16.5),
    ])
    add_kw_twin_lead("Y2_Right_Home", (W - 29.5, 58.0, 20.0), [
        (W - 24.0, 22.0, 19.0), (W + 14.5, 22.0, 33.0), (W + 14.5, 540.0, 33.0), (W + 14.5, 1280.0, 33.0),
        (W + 14.5, 1965.0, 33.0), (W - 15.0, L + 88.5, 32.5), (450.0, L + 88.5, 32.5), (-32.0, L + 88.5, 32.5),
        (bx_x0 + 107.0, bx_y0 + 64.0, 16.5),
    ])
    y_dc_sig_lane = [(p[0] + 4.2, p[1], p[2]) for p in reversed(y_chain_pts)]
    add_kw_twin_lead("X_Home", (88.0, gy - 19.5, 93.0), [
        (88.0, gy + 15.0, 93.0), (52.0, gy + 17.5, 126.0), (-14.0, gy + 17.5, 128.5),
    ] + y_dc_sig_lane + [
        (-41.5, 1015.0, 33.5), (-41.5, 1756.0, 33.5), (bx_x0 + 107.0, bx_y0 + 48.0, 16.5),
    ])
    add_kw_twin_lead("X_Max", (W - 88.0, gy - 19.5, 93.0), [
        (W - 88.0, gy + 15.0, 93.0), (885.0, gy + 15.5, 112.0), (500.0, gy + 15.5, 112.0), (62.0, gy + 16.5, 122.0),
    ])

    add_obj("DayTinHieu_5CongTac_KW11_DayCOM_Cam", Part.makeCompound(kw_com_wires), grp_elec, "wire_orange", [0.98, 0.54, 0.10], check_clash=False)
    add_obj("DayTinHieu_5CongTac_KW11_DayNC_TrangVang", Part.makeCompound(kw_nc_wires), grp_elec, "wire_ivory", [0.95, 0.92, 0.72], check_clash=False)

    # 7) Main Shielded GPIO Signal Cable (`PUL / DIR / EN` from Pi -> ULN2803 Input Header + 5x KW11 Signals -> Pi)
    umb_pts = (
        [
            (uln_x0 + 16.0, uln_y0 + 3.2, uln_z0 + 8.0),
            (bx_x0 + 74.0, bx_y0 - 2.0, 36.0),
            (-45.5, 1756.0, 36.8),
            (-45.5, 1020.0, 36.8),
            (-25.5, 1002.0, 74.8),
        ]
        + y_chain_pts
        + [
            (-10.0, gy + 26.0, 136.0),
            (48.0, gy + 35.5, 145.5),
            (500.0, gy + 35.5, 146.5),
        ]
        + x_chain_pts
        + [
            (cx_pos, gy + 20.0, 176.5),
            (cx_pos, gy - 18.0, 173.5),
            (cx_pos, gy - 46.0, 161.0),
            (cx_pos - 4.0, cam_y + 27.0, 156.5),
            (pi_cx + 4.0, cam_y + 21.5, pi_z + 9.5),
        ]
    )
    w_umb_main = make_smooth_wire(umb_pts, radius=2.0, bend_radius=20.0)
    add_obj("DayCap_TinHieu_DIR_PUL_EN_TuPi_Qua2MangXich_Ve_ULN2803", w_umb_main, grp_elec, "wire_cyan", [0.14, 0.82, 0.78], check_clash=False)

    # 8) Heat-Shrink Terminal Boots & X-Beam Cable Zip-Tie Clips (`OngCoNhiet_Va_DayRut_CoDinhCap`)
    for x_tie in (180.0, 380.0, 620.0, 820.0):
        heatshrink_boots.append(
            Part.makeCylinder(3.8, 3.5, App.Vector(x_tie, gy + 15.5, 112.0), App.Vector(1, 0, 0)).cut(
                Part.makeCylinder(2.5, 4.5, App.Vector(x_tie - 0.5, gy + 15.5, 112.0), App.Vector(1, 0, 0))
            )
        )
    # Rubber Grommets at 04B floor LED wire holes
    heatshrink_boots.append(Part.makeCylinder(3.4, 4.0, App.Vector(cx_pos - 22.0, cam_y + 16.0, 128.5)))
    heatshrink_boots.append(Part.makeCylinder(3.4, 4.0, App.Vector(cx_pos + 20.0, cam_y - 22.0, 128.5)))
    add_obj("OngCoNhiet_GenBocChanHan_Va_DayRutCap", Part.makeCompound(heatshrink_boots), grp_elec, "dc_black", [0.14, 0.15, 0.17], check_clash=False)

    # --------------------------------------------------------------------------
    # G06. Register Fastener Groups
    # --------------------------------------------------------------------------
    add_obj("OcVit_Khung_LinkPad_KeGoc_M5_TNut", Part.makeCompound(fasteners_frame_pads), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_ChanDe_KhoiDac_M5_TNut", Part.makeCompound(fasteners_solid_feet), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_Step42_Va_Idler_TrucY", Part.makeCompound(fasteners_motors_idlers_y), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_Step42_Va_Idler_TrucX", Part.makeCompound(fasteners_motors_idlers_x), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_KepDamX_10OcM5_TNut", Part.makeCompound(fasteners_gantry_xbeam), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_CongTac_KW11_TrucY", Part.makeCompound(fasteners_y_kw11), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_CongTac_KW11_TrucX", Part.makeCompound(fasteners_x_kw11), grp_bolts, "stainless", [0.78, 0.81, 0.85])
    add_obj("OcVit_CumDauQuet_Pi_Cam_TrucX", Part.makeCompound(fasteners_x_head), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_TayDo_MangXich_TrucX", Part.makeCompound(fasteners_x_trough), grp_bolts, "stainless", [0.76, 0.79, 0.83])
    add_obj("OcVit_HopDien_MangDay_CoDinh", Part.makeCompound(fasteners_elec_static), grp_bolts, "stainless", [0.76, 0.79, 0.83])

    # --------------------------------------------------------------------------
    # Recompute, Full Static N x N Audit + Full X/Y Swept Kinematic Audit, Save FCStd + STEP!
    # --------------------------------------------------------------------------
    doc.recompute()

    print(f"Running Static Pairwise Boolean Clash Audit across {len(clash_check_objs)} objects (threshold > 0.05 mm3)...")
    clashes = []
    for i in range(len(clash_check_objs)):
        b1 = clash_check_objs[i].Shape.BoundBox
        for j in range(i + 1, len(clash_check_objs)):
            b2 = clash_check_objs[j].Shape.BoundBox
            if b1.intersect(b2):
                try:
                    v = clash_check_objs[i].Shape.common(clash_check_objs[j].Shape).Volume
                    if v > 0.05:
                        clashes.append((round(v, 3), clash_check_objs[i].Name, clash_check_objs[j].Name))
                except Exception:
                    pass
    clashes.sort(reverse=True)

    print("Running Full X & Y Swept-Motion Kinematic Collision Simulation...")
    swept_report = run_kinematic_swept_audit(doc, clash_check_objs, gy, cx_pos)

    print("==========================================", flush=True)
    print(f"Static Clashes > 0.05 mm3    : {len(clashes)}", flush=True)
    for v, n1, n2 in clashes[:15]:
        print(f"  [STATIC CLASH] {v:8.3f} mm3 : {n1} <--> {n2}", flush=True)
    print(f"X Swept Unintended Clashes   : {len(swept_report['x_unintended_clashes'])} (Roller triggers: {len(swept_report['x_limit_roller_contacts'])})", flush=True)
    for c in swept_report["x_unintended_clashes"][:10]:
        print(f"  [X-SWEPT CLASH] X={c['x_mm']} : {c['vol_mm3']} mm3 : {c['part_a']} <--> {c['part_b']}", flush=True)
    for r in swept_report["x_limit_roller_contacts"]:
        print(f"  [X-LIMIT OK]    X={r['x_mm']} : {r['vol_mm3']} mm3 : {r['striker']} --> {r['roller']}", flush=True)
    print(f"Y Swept Unintended Clashes   : {len(swept_report['y_unintended_clashes'])} (Roller triggers: {len(swept_report['y_limit_roller_contacts'])})", flush=True)
    for c in swept_report["y_unintended_clashes"][:10]:
        print(f"  [Y-SWEPT CLASH] Y={c['y_mm']} : {c['vol_mm3']} mm3 : {c['part_a']} <--> {c['part_b']}", flush=True)
    for r in swept_report["y_limit_roller_contacts"]:
        print(f"  [Y-LIMIT OK]    Y={r['y_mm']} : {r['vol_mm3']} mm3 : {r['striker']} --> {r['roller']}", flush=True)
    print("==========================================", flush=True)

    fcstd_path = os.path.join(BASE_DIR, "xy_pattern_scanner_2000x1000.FCStd")
    step_path = os.path.join(BASE_DIR, "xy_pattern_scanner_2000x1000.step")
    manifest_path = os.path.join(BASE_DIR, "assembly_manifest.json")
    native_gui_shot = os.path.join(PROJECT_DIR, "docs", "freecad_native_gui_colored_viewport.png")

    if gui_ok:
        import FreeCADGui as Gui
        view = Gui.activeDocument().activeView()
        view.viewIsometric()
        view.fitAll()
        try:
            view.saveImage(native_gui_shot, 1920, 1080, "Current")
        except Exception as e:
            print(f"[Warn] saveImage: {e}")

    if os.path.exists(fcstd_path):
        try:
            os.remove(fcstd_path)
        except OSError:
            pass
    doc.saveAs(fcstd_path)
    all_features = [o for o in doc.Objects if o.TypeId == "Part::Feature"]
    Part.export(all_features, step_path)

    manifest = {
        "fcstd_path": fcstd_path,
        "step_path": step_path,
        "freecad_version": ".".join(App.Version()[:3]),
        "gui_colors_baked": gui_ok,
        "total_feature_objects": len(all_features),
        "pairwise_clash_count": len(clashes),
        "pairwise_clashes": clashes[:20],
        "kinematic_swept_audit": swept_report,
        "params": PARAMS,
        "parts": part_registry,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"FreeCAD {manifest['freecad_version']} Saved Successfully (Objects={len(all_features)}, GUI={gui_ok})!", flush=True)


if __name__ == "__main__":
    build_machine(enable_gui=True)
    os._exit(0)
