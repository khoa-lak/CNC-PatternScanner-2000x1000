# -*- coding: utf-8 -*-
"""
LAK Pattern Scanner Studio — FastAPI + WebSocket Realtime CNC & Optical Digitizer Server
Endpoints prefixed with `/api/lak/...` and WebSocket at `/ws/lak`.
"""

import os
import time
import asyncio
from typing import Dict, Any, Set, Optional
from dataclasses import asdict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .lak_config import LAKMachineConfig, LAK_CHIP_PROFILES, LAK_APP_DIR, LAK_EXPORT_DIR
from .lak_gantry import LAKGantryController
from .lak_scanner import LAKRealtimeScannerEngine
from .lak_cad_exporter import LAKCadExporter
from .lak_camera import LAKLiveCameraManager

STATIC_DIR = os.path.join(LAK_APP_DIR, "static")
os.makedirs(STATIC_DIR, exist_ok=True)


# ==============================================================================
# REQUEST MODELS (LAK API)
# ==============================================================================
class LAKJogRequest(BaseModel):
    dx_mm: float = 0.0
    dy_mm: float = 0.0
    speed_mm_s: Optional[float] = None


class LAKGotoRequest(BaseModel):
    x_mm: float
    y_mm: float
    use_work_coords: bool = False
    speed_mm_s: Optional[float] = None


class LAKHomeRequest(BaseModel):
    axes: str = "ALL"


class LAKWorkZeroRequest(BaseModel):
    axes: str = "XY"


class LAKToggleRequest(BaseModel):
    enabled: bool


class LAKOverrideRequest(BaseModel):
    pct: float


class LAKMdiRequest(BaseModel):
    command: str


class LAKEnvelopeUpdateRequest(BaseModel):
    pattern_code: Optional[str] = None
    material: Optional[str] = None
    thickness_mm: Optional[float] = None
    origin_x_mm: Optional[float] = None
    origin_y_mm: Optional[float] = None
    expected_width_x_mm: Optional[float] = None
    expected_length_y_mm: Optional[float] = None
    margin_mm: Optional[float] = None
    scan_mode: Optional[str] = None
    detect_inner_holes: Optional[bool] = None
    sim_shape_preset: Optional[str] = None


class LAKSmoothingRequest(BaseModel):
    epsilon_mm: float


class LAKHoleToggleRequest(BaseModel):
    hole_id: int
    enabled: bool


class LAKApproveRequest(BaseModel):
    approved: bool


class LAKChipSelectRequest(BaseModel):
    controller_chip: str


class LAKCameraOptionsRequest(BaseModel):
    source_mode: Optional[str] = None
    camera_url: Optional[str] = None
    usb_index: Optional[int] = None
    show_edge_overlay: Optional[bool] = None
    show_reticle: Optional[bool] = None
    flip_h: Optional[bool] = None
    flip_v: Optional[bool] = None


class LAKExportRequest(BaseModel):
    format: str = "dxf"  # 'dxf' or 'dwg'
    normalize_origin: bool = True
    include_bbox_dim: bool = True
    custom_filename: Optional[str] = None


# ==============================================================================
# REALTIME WEBSOCKET BROADCAST HUB & SINGLETON ENGINE
# ==============================================================================
class LAKStudioHub:
    def __init__(self):
        self.cfg = LAKMachineConfig.load()
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.clients: Set[WebSocket] = set()
        self._last_ws_push: float = 0.0
        self._dirty_flag: bool = False

        self.gantry = LAKGantryController(self.cfg, on_telemetry=self._on_engine_update)
        self.scanner = LAKRealtimeScannerEngine(self.cfg, self.gantry, on_scan_event=self._on_engine_update)
        self.exporter = LAKCadExporter(self.cfg)
        self.camera_mgr = LAKLiveCameraManager(self.cfg, self.gantry, self.scanner)
        self.scanner.attach_camera_manager(self.camera_mgr)

    def _on_engine_update(self, _payload: Dict[str, Any]) -> None:
        self._dirty_flag = True

    def build_full_state(self) -> Dict[str, Any]:
        return {
            "type": "lak_state",
            "timestamp": round(time.time(), 3),
            "gantry": self.gantry.get_status(),
            "camera": self.scanner.get_camera_viewport_snapshot(),
            "live_camera": self.camera_mgr.get_status(),
            "scan": self.scanner.get_scan_snapshot(),
            "dwg_backends": self.exporter.detect_dwg_backends(),
            "chip_profiles": LAK_CHIP_PROFILES,
            "active_chip": self.cfg.get_chip_profile(),
            "config": asdict(self.cfg),
        }

    async def broadcast_loop(self) -> None:
        """Pushes coalesced 25Hz WebSocket updates whenever gantry or scanner state changes."""
        while True:
            await asyncio.sleep(0.04)
            if not self.clients:
                continue
            now = time.perf_counter()
            if self._dirty_flag or (now - self._last_ws_push >= 0.45):
                self._dirty_flag = False
                self._last_ws_push = now
                msg = self.build_full_state()
                stale = []
                for ws in list(self.clients):
                    try:
                        await ws.send_json(msg)
                    except Exception:
                        stale.append(ws)
                for ws in stale:
                    self.clients.discard(ws)


hub = LAKStudioHub()
app = FastAPI(title="LAK Pattern Scanner Studio API", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.on_event("startup")
async def _on_startup() -> None:
    hub.loop = asyncio.get_running_loop()
    asyncio.create_task(hub.broadcast_loop())


@app.get("/")
async def index_page():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.websocket("/ws/lak")
async def lak_websocket(ws: WebSocket):
    await ws.accept()
    hub.clients.add(ws)
    try:
        await ws.send_json(hub.build_full_state())
        while True:
            data = await ws.receive_json()
            act = data.get("action", "")
            if act == "ping":
                await ws.send_json({"type": "pong", "t": time.time()})
    except WebSocketDisconnect:
        hub.clients.discard(ws)
    except Exception:
        hub.clients.discard(ws)


# ==============================================================================
# 1. GANTRY REST ENDPOINTS (`/api/lak/gantry/...`)
# ==============================================================================
@app.get("/api/lak/state")
async def get_lak_state():
    return hub.build_full_state()


@app.post("/api/lak/gantry/home")
async def gantry_home(req: LAKHomeRequest):
    try:
        hub.gantry.home_axes_async(req.axes)
        return {"ok": True, "gantry": hub.gantry.get_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/lak/gantry/jog")
async def gantry_jog(req: LAKJogRequest):
    try:
        hub.gantry.jog_async(req.dx_mm, req.dy_mm, req.speed_mm_s)
        return {"ok": True, "gantry": hub.gantry.get_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/lak/gantry/goto")
async def gantry_goto(req: LAKGotoRequest):
    try:
        hub.gantry.goto_async(req.x_mm, req.y_mm, req.use_work_coords, req.speed_mm_s)
        return {"ok": True, "gantry": hub.gantry.get_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/lak/gantry/stop")
async def gantry_stop():
    hub.gantry.stop_jog_or_motion()
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/hold")
async def gantry_hold():
    hub.gantry.feed_hold()
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/resume")
async def gantry_resume():
    resume_st = "SCANNING" if hub.scanner.scan_phase == "SCANNING" else "RUN"
    hub.gantry.cycle_resume(resume_state=resume_st)
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/estop")
async def gantry_estop():
    hub.gantry.emergency_stop()
    if hub.scanner.scan_phase == "SCANNING":
        hub.scanner._handle_scan_aborted()
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/reset_alarm")
async def gantry_reset_alarm():
    hub.gantry.reset_alarm()
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/work_zero")
async def gantry_work_zero(req: LAKWorkZeroRequest):
    hub.gantry.set_work_zero(req.axes)
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/motors")
async def gantry_motors(req: LAKToggleRequest):
    hub.gantry.set_motors_enabled(req.enabled)
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/led")
async def gantry_led(req: LAKToggleRequest):
    hub.gantry.set_ring_led(req.enabled)
    hub._dirty_flag = True
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/override")
async def gantry_override(req: LAKOverrideRequest):
    hub.gantry.set_feed_override(req.pct)
    return {"ok": True, "gantry": hub.gantry.get_status()}


@app.post("/api/lak/gantry/mdi")
async def gantry_mdi(req: LAKMdiRequest):
    try:
        reply = hub.gantry.execute_mdi(req.command)
        return {"ok": True, "reply": reply, "gantry": hub.gantry.get_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ==============================================================================
# 2. PATTERN ENVELOPE SETUP, DRY-RUN & REALTIME SCAN ENDPOINTS (`/api/lak/scan/...`)
# ==============================================================================
@app.post("/api/lak/scan/setup")
async def update_scan_setup(req: LAKEnvelopeUpdateRequest):
    payload = {k: v for k, v in req.model_dump().items() if v is not None}
    pred = hub.scanner.update_setup(payload)
    hub._dirty_flag = True
    return {"ok": True, "envelope": pred, "scan": hub.scanner.get_scan_snapshot()}


@app.post("/api/lak/scan/use_current_pos_as_origin")
async def use_current_pos_as_origin():
    mx, my = hub.gantry.mpos_mm
    pred = hub.scanner.update_setup({"origin_x_mm": round(mx, 2), "origin_y_mm": round(my, 2)})
    hub.gantry.set_work_zero("XY")
    hub._dirty_flag = True
    return {"ok": True, "envelope": pred}


@app.post("/api/lak/scan/dry_run")
async def dry_run_scan_envelope():
    try:
        env = hub.scanner.setup.predict_envelope(hub.cfg)["scan_envelope_mm"]
        hub.gantry.dry_run_envelope_async(
            env["clamped_x_min"], env["clamped_y_min"], env["clamped_x_max"], env["clamped_y_max"]
        )
        return {"ok": True, "envelope": env}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/lak/scan/start")
async def start_scan():
    try:
        hub.scanner.start_realtime_scan()
        return {"ok": True, "scan": hub.scanner.get_scan_snapshot()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/lak/scan/abort")
async def abort_scan():
    hub.gantry.stop_jog_or_motion()
    hub.scanner._handle_scan_aborted()
    return {"ok": True, "scan": hub.scanner.get_scan_snapshot()}


@app.post("/api/lak/scan/clear")
async def clear_scan():
    snap = hub.scanner.clear_scan()
    return {"ok": True, "scan": snap}


@app.post("/api/lak/scan/smoothing")
async def set_scan_smoothing(req: LAKSmoothingRequest):
    snap = hub.scanner.set_smoothing_epsilon(req.epsilon_mm)
    return {"ok": True, "scan": snap}


@app.post("/api/lak/scan/hole_toggle")
async def toggle_scan_hole(req: LAKHoleToggleRequest):
    snap = hub.scanner.toggle_hole_enabled(req.hole_id, req.enabled)
    return {"ok": True, "scan": snap}


@app.post("/api/lak/scan/approve")
async def approve_scan(req: LAKApproveRequest):
    try:
        snap = hub.scanner.set_approval_status(req.approved)
        return {"ok": True, "scan": snap}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ==============================================================================
# 3. GATED DWG / DXF 1:1 EXPORT & MACHINE CONFIG ENDPOINTS
# ==============================================================================
@app.post("/api/lak/export")
async def export_approved_pattern(req: LAKExportRequest):
    if not hub.scanner.approved_ok:
        raise HTTPException(
            status_code=400,
            detail="Biên dạng chưa được duyệt! Vui lòng kiểm tra biên dạng và bấm 'Xác Nhận Biên Dạng OKEI' trước khi xuất DWG/DXF.",
        )
    try:
        cad_geom = hub.scanner.get_processed_cad_geometry()
        res = hub.exporter.export_cad(
            fmt=req.format,
            cad_geom=cad_geom,
            setup=hub.scanner.setup,
            normalize_origin=req.normalize_origin,
            include_bbox_dim=req.include_bbox_dim,
            custom_filename=req.custom_filename,
        )
        hub.gantry.log(f"[LAK CAD] {res['message']}")
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/lak/exports")
async def list_exported_files():
    items = []
    if os.path.exists(LAK_EXPORT_DIR):
        for fname in sorted(os.listdir(LAK_EXPORT_DIR), reverse=True):
            if fname.lower().endswith((".dxf", ".dwg")):
                fpath = os.path.join(LAK_EXPORT_DIR, fname)
                items.append({
                    "filename": fname,
                    "size_kb": round(os.path.getsize(fpath) / 1024.0, 1),
                    "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(fpath))),
                    "url": f"/api/lak/exports/{fname}",
                })
    return {"files": items[:30]}


@app.get("/api/lak/exports/{filename}")
async def download_exported_file(filename: str):
    safe_name = os.path.basename(filename)
    fpath = os.path.join(LAK_EXPORT_DIR, safe_name)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="Không tìm thấy file đã xuất.")
    media = "application/acad" if safe_name.lower().endswith(".dwg") else "application/dxf"
    return FileResponse(fpath, media_type=media, filename=safe_name)


@app.post("/api/lak/chip")
async def select_controller_chip(req: LAKChipSelectRequest):
    try:
        prof = hub.gantry.switch_controller_chip(req.controller_chip)
        if hub.camera_mgr.enabled:
            hub.camera_mgr.reconnect()
        hub._dirty_flag = True
        return {"ok": True, "active_chip": prof, "config": asdict(hub.cfg), "live_camera": hub.camera_mgr.get_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/lak/camera/toggle")
async def toggle_live_camera(req: LAKToggleRequest):
    st = hub.camera_mgr.set_enabled(req.enabled)
    hub._dirty_flag = True
    return {"ok": True, "live_camera": st}


@app.post("/api/lak/camera/options")
async def update_live_camera_options(req: LAKCameraOptionsRequest):
    st = hub.camera_mgr.update_camera_options(
        source_mode=req.source_mode,
        camera_url=req.camera_url,
        usb_index=req.usb_index,
        show_edge_overlay=req.show_edge_overlay,
        show_reticle=req.show_reticle,
        flip_h=req.flip_h,
        flip_v=req.flip_v,
    )
    hub._dirty_flag = True
    return {"ok": True, "live_camera": st}


@app.get("/api/lak/camera/frame.jpg")
async def get_live_camera_frame():
    if not hub.camera_mgr.enabled:
        raise HTTPException(status_code=400, detail="Live camera is OFF")
    jpg = hub.camera_mgr.get_latest_jpeg_bytes(quality=80)
    if not jpg:
        raise HTTPException(status_code=503, detail="Frame warming up")
    return Response(content=jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/lak/board/probe")
async def probe_remote_board():
    res = hub.gantry.probe_remote_board(quiet=False)
    hub._dirty_flag = True
    return res


@app.post("/api/lak/config")
async def update_machine_config(data: Dict[str, Any]):
    if "controller_chip" in data and data["controller_chip"] != hub.cfg.controller_chip:
        hub.gantry.switch_controller_chip(str(data["controller_chip"]))
    for k, v in data.items():
        if k == "controller_chip":
            continue
        if hasattr(hub.cfg, k):
            ft = type(getattr(hub.cfg, k))
            if ft is bool:
                setattr(hub.cfg, k, bool(v))
            elif ft is int:
                setattr(hub.cfg, k, int(v))
            elif ft is float:
                setattr(hub.cfg, k, float(v))
            else:
                setattr(hub.cfg, k, str(v))
    hub.cfg.save()
    hub._dirty_flag = True
    hub.gantry.log("Đã lưu thông số cấu hình máy LAK.")
    return {"ok": True, "config": asdict(hub.cfg), "dwg_backends": hub.exporter.detect_dwg_backends()}
