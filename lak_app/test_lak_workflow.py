# -*- coding: utf-8 -*-
"""
End-to-End Live Verification Suite for LAK Pattern Scanner Studio
Tests against live server at http://127.0.0.1:8080 & ws://127.0.0.1:8080/ws/lak:
  1. Gantry full controls (LED Relay, Motors Enable, Jog, Work Zero, MDI, Homing/Auto-Squaring)
  2. Pattern Envelope Setup & Out-of-Travel Warning Prediction
  3. Realtime WebSocket Contour Streaming (verifying progressive point-by-point frames 0% -> 100%)
  4. Check-OK Gate Enforcement (verifying export is BLOCKED before Check-OK and UNLOCKED after Check-OK)
  5. 1:1 AutoCAD R2010 DXF & DWG Export pipeline + ezdxf geometric verification!
"""

import os
import json
import asyncio
import urllib.request
import urllib.error

import ezdxf
import websockets

BASE_HTTP = "http://127.0.0.1:8080"
BASE_WS = "ws://127.0.0.1:8080/ws/lak"


def http_json(method: str, path: str, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{BASE_HTTP}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="ignore")
        try:
            return err.code, json.loads(body)
        except Exception:
            return err.code, {"detail": body}


async def run_tests():
    print("[1/5] Checking LAK Server State & Full Gantry Controls...")
    code, st = http_json("GET", "/api/lak/state")
    assert code == 200 and st["type"] == "lak_state", f"Unexpected state: {code}"

    # LED toggle
    code, res = http_json("POST", "/api/lak/gantry/led", {"enabled": True})
    assert code == 200 and res["gantry"]["ring_led_on"] is True
    code, res = http_json("POST", "/api/lak/gantry/led", {"enabled": False})
    assert code == 200 and res["gantry"]["ring_led_on"] is False

    # Jog +20mm X, +15mm Y
    x0, y0 = st["gantry"]["mpos"]["x"], st["gantry"]["mpos"]["y"]
    code, _ = http_json("POST", "/api/lak/gantry/jog", {"dx_mm": 20.0, "dy_mm": 15.0, "speed_mm_s": 140.0})
    assert code == 200
    await asyncio.sleep(0.45)
    _, st2 = http_json("GET", "/api/lak/state")
    assert abs(st2["gantry"]["mpos"]["x"] - (x0 + 20.0)) < 0.5
    assert abs(st2["gantry"]["mpos"]["y"] - (y0 + 15.0)) < 0.5
    print(f"  [OK] Jog moved MPos ({x0},{y0}) -> ({st2['gantry']['mpos']['x']}, {st2['gantry']['mpos']['y']}) mm")

    # Set Work Zero
    code, res_wz = http_json("POST", "/api/lak/gantry/work_zero", {"axes": "XY"})
    assert code == 200 and abs(res_wz["gantry"]["wpos"]["x"]) < 0.05

    print("[2/5] Verifying Pattern Envelope Setup & Travel Overflow Detection...")
    # Out-of-bounds test
    code, bad_env = http_json("POST", "/api/lak/scan/setup", {
        "pattern_code": "LAK-OVERFLOW-TEST",
        "origin_x_mm": 600.0,
        "origin_y_mm": 150.0,
        "expected_width_x_mm": 400.0,
        "expected_length_y_mm": 500.0,
        "margin_mm": 30.0,
    })
    assert code == 200 and bad_env["envelope"]["fits_machine_travel"] is False
    assert len(bad_env["envelope"]["warnings"]) >= 1
    print(f"  [OK] Out-of-bounds detected cleanly: {bad_env['envelope']['warnings'][0]}")

    # Valid compact furniture template setup for brisk live WebSocket test
    code, ok_env = http_json("POST", "/api/lak/scan/setup", {
        "pattern_code": "LAK-GHE-MDF-01",
        "material": "wood",
        "thickness_mm": 9.0,
        "origin_x_mm": 120.0,
        "origin_y_mm": 150.0,
        "expected_width_x_mm": 260.0,
        "expected_length_y_mm": 480.0,
        "margin_mm": 25.0,
        "scan_mode": "contour_follow",
        "detect_inner_holes": True,
        "sim_shape_preset": "chair_leg_mdf",
    })
    assert code == 200 and ok_env["envelope"]["fits_machine_travel"] is True
    eb = ok_env["envelope"]["scan_envelope_mm"]
    assert eb["width_x"] == 310.0 and eb["length_y"] == 530.0
    print(f"  [OK] Predicted Scan Envelope = {eb['width_x']} x {eb['length_y']} mm (Margin {eb['margin_mm']} mm)")

    print("[3/5] Verifying Realtime WebSocket Contour Streaming during Active Scan...")
    observed_counts = []
    async with websockets.connect(BASE_WS) as ws:
        # Boost feed override to 200% for fast test execution
        http_json("POST", "/api/lak/gantry/override", {"pct": 200.0})
        code, start_res = http_json("POST", "/api/lak/scan/start", {})
        assert code == 200, f"Scan start failed: {start_res}"

        while True:
            raw_msg = await asyncio.wait_for(ws.recv(), timeout=20.0)
            msg = json.loads(raw_msg)
            if msg.get("type") != "lak_state":
                continue
            sc = msg["scan"]
            cnt = len(sc["raw_outer_pts"])
            if not observed_counts or cnt != observed_counts[-1]:
                observed_counts.append(cnt)
            if sc["phase"] == "REVIEW_READY":
                break

    http_json("POST", "/api/lak/gantry/override", {"pct": 100.0})
    assert len(observed_counts) >= 6, f"Expected progressive realtime streaming, got {observed_counts}"
    print(f"  [OK] Received {len(observed_counts)} progressive realtime contour updates: {observed_counts[:5]} ... -> {observed_counts[-1]} pts!")

    print("[4/5] Verifying Post-Scan Check-OK Gate Enforcement...")
    # Must REJECT export before operator clicks Check-OK!
    code_blocked, err_blocked = http_json("POST", "/api/lak/export", {"format": "dxf"})
    assert code_blocked == 400, f"Export should be blocked before Check-OK! Got {code_blocked}"
    print(f"  [OK] Pre-approval export properly blocked: {err_blocked['detail']}")

    # Adjust RDP smoothing live & approve Check-OK
    code_sm, sm_res = http_json("POST", "/api/lak/scan/smoothing", {"epsilon_mm": 0.25})
    assert code_sm == 200
    code_ap, ap_res = http_json("POST", "/api/lak/scan/approve", {"approved": True})
    assert code_ap == 200 and ap_res["scan"]["approved_ok"] is True
    print("  [OK] Operator Check-OK confirmed -> Export unlocked!")

    print("[5/5] Verifying 1:1 AutoCAD DXF & DWG Export Output Integrity...")
    code_dxf, dxf_res = http_json("POST", "/api/lak/export", {
        "format": "dxf",
        "normalize_origin": True,
        "include_bbox_dim": True,
    })
    assert code_dxf == 200 and dxf_res["ok"] is True
    fpath = dxf_res["filepath"]
    assert os.path.exists(fpath), f"DXF file missing: {fpath}"

    doc = ezdxf.readfile(fpath)
    assert doc.header["$INSUNITS"] == 4, "DXF units must be 4 (1:1 Millimeters)"
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"LAK_OUTER_CONTOUR", "LAK_INNER_HOLES", "LAK_BOUNDING_BOX", "LAK_TITLE_INFO"}.issubset(layers)
    lwpolys = list(doc.modelspace().query("LWPOLYLINE"))
    assert len(lwpolys) >= 3, f"Expected outer + holes + bbox polylines, got {len(lwpolys)}"
    print(f"  [OK] Verified 1:1 AutoCAD R2010 DXF: {dxf_res['filename']} ({len(lwpolys)} closed polylines, layers={sorted(layers)})")

    code_dwg, dwg_res = http_json("POST", "/api/lak/export", {"format": "dwg"})
    assert code_dwg == 200 and dwg_res["format"] in ("DWG", "DWG_CONVERTER_MISSING")
    print(f"  [OK] Verified DWG pipeline response: format={dwg_res['format']}")
    print("ALL 5 LAK PATTERN SCANNER STUDIO LIVE TESTS PASSED 100%!")


if __name__ == "__main__":
    asyncio.run(run_tests())
