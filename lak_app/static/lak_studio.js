/* ==========================================================================
   LAK Pattern Scanner Studio — Frontend Realtime Controller & 2D CAD Canvas
   ========================================================================== */

let lakState = null;
let lakWs = null;
let currentJogStep = 10.0;
let setupDebounceTimer = null;

// Bed Canvas Viewport State (Machine coords X: 0..850, Y: 0..1850 inside 1000x2000 physical frame)
const view = {
  scale: 0.34,
  offsetX: 60,
  offsetY: 30,
  dragging: false,
  dragStartX: 0,
  dragStartY: 0,
  measureActive: false,
  measurePts: [],
  mouseMm: null,
};

let redrawPending = false;

// ============================================================================
// 1. INITIALIZATION & WEBSOCKET REALTIME STREAM
// ============================================================================
window.addEventListener("DOMContentLoaded", () => {
  initControls();
  initResizableSplitters();
  initBedCanvasInteractions();
  connectLakWebSocket();
  refreshExportsList();
  setTimeout(lakZoomFitBed, 180);
});

const webPaneState = { left: true, right: true };

function lakToggleWebPane(which) {
  const colL = document.getElementById("colLeftPane");
  const spL = document.getElementById("splitterLeft");
  const colR = document.getElementById("colRightPane");
  const spR = document.getElementById("splitterRight");

  if (which === "left") {
    webPaneState.left = !webPaneState.left;
  } else if (which === "right") {
    webPaneState.right = !webPaneState.right;
  } else if (which === "focus") {
    const anyOpen = webPaneState.left || webPaneState.right;
    webPaneState.left = !anyOpen;
    webPaneState.right = !anyOpen;
  }

  colL.style.display = webPaneState.left ? "flex" : "none";
  spL.style.display = webPaneState.left ? "flex" : "none";
  colR.style.display = webPaneState.right ? "flex" : "none";
  spR.style.display = webPaneState.right ? "flex" : "none";

  document.getElementById("btnPaneLeft")?.classList.toggle("active-toggle", webPaneState.left);
  document.getElementById("btnPaneRight")?.classList.toggle("active-toggle", webPaneState.right);
  const focusOn = !webPaneState.left && !webPaneState.right;
  const fBtn = document.getElementById("btnPaneFocus");
  if (fBtn) {
    fBtn.classList.toggle("active-toggle", focusOn);
    fBtn.textContent = focusOn ? "⛶ Hiện 2 Cột" : "⛶ Mở Rộng Bàn";
  }
  setTimeout(() => {
    resizeBedCanvas();
    lakZoomFitBed();
  }, 40);
}

function initResizableSplitters() {
  const spL = document.getElementById("splitterLeft");
  const spR = document.getElementById("splitterRight");
  const colL = document.getElementById("colLeftPane");
  const colR = document.getElementById("colRightPane");
  let activeSide = null;

  spL?.addEventListener("mousedown", (e) => { e.preventDefault(); activeSide = "left"; });
  spR?.addEventListener("mousedown", (e) => { e.preventDefault(); activeSide = "right"; });

  window.addEventListener("mousemove", (e) => {
    if (!activeSide) return;
    if (activeSide === "left") {
      const w = Math.max(220, Math.min(540, e.clientX - 6));
      colL.style.width = `${w}px`;
    } else if (activeSide === "right") {
      const w = Math.max(250, Math.min(600, window.innerWidth - e.clientX - 6));
      colR.style.width = `${w}px`;
    }
    resizeBedCanvas();
    lakRequestRedraw();
  });

  window.addEventListener("mouseup", () => { activeSide = null; });
}

function initControls() {
  document.querySelectorAll(".step-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".step-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentJogStep = parseFloat(btn.dataset.step);
    });
  });

  const rngJog = document.getElementById("rngJogSpeed");
  rngJog.addEventListener("input", () => {
    document.getElementById("lblJogSpeed").textContent = rngJog.value;
  });

  const rngOv = document.getElementById("rngFeedOverride");
  rngOv.addEventListener("input", () => {
    document.getElementById("lblFeedOverride").textContent = rngOv.value;
  });
  rngOv.addEventListener("change", () => {
    lakApiPost("/api/lak/gantry/override", { pct: parseFloat(rngOv.value) });
  });

  document.getElementById("btnToggleLed").addEventListener("click", () => {
    const cur = lakState?.gantry?.ring_led_on || false;
    lakApiPost("/api/lak/gantry/led", { enabled: !cur });
  });

  document.getElementById("btnToggleMotors").addEventListener("click", () => {
    const cur = lakState?.gantry?.motors_enabled ?? true;
    lakApiPost("/api/lak/gantry/motors", { enabled: !cur });
  });

  document.getElementById("btnEstop").addEventListener("click", () => {
    lakApiPost("/api/lak/gantry/estop", {});
    showToast("🛑 ĐÃ KÍCH HOẠT DỪNG KHẨN CẤP (E-STOP)!", true);
  });

  document.getElementById("btnResetAlarm").addEventListener("click", () => {
    lakApiPost("/api/lak/gantry/reset_alarm", {});
    showToast("✓ Đã xóa trạng thái ALARM — Cổng trục LAK sẵn sàng.");
  });

  document.getElementById("btnOpenSettings").addEventListener("click", lakOpenSettings);

  document.getElementById("inpMdiCmd").addEventListener("keydown", (e) => {
    if (e.key === "Enter") lakSendMdi();
  });

  // Optional Keyboard Arrow Jogging
  window.addEventListener("keydown", (e) => {
    if (!document.getElementById("chkKeyJog").checked) return;
    if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
    if (e.key === "ArrowUp") { e.preventDefault(); lakJog(0, 1); }
    else if (e.key === "ArrowDown") { e.preventDefault(); lakJog(0, -1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); lakJog(-1, 0); }
    else if (e.key === "ArrowRight") { e.preventDefault(); lakJog(1, 0); }
    else if (e.key === "Escape") { e.preventDefault(); lakStopMotion(); }
  });

  window.addEventListener("resize", () => {
    resizeBedCanvas();
    lakRequestRedraw();
  });
}

function connectLakWebSocket() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  lakWs = new WebSocket(`${proto}//${location.host}/ws/lak`);

  lakWs.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.type === "lak_state") {
        const firstLoad = lakState === null;
        lakState = msg;
        if (firstLoad) syncSetupInputsFromState(msg);
        renderUiFromState(msg);
        if (msg.live_camera) syncWebLiveCamUi(msg.live_camera);
        lakRequestRedraw();
      }
    } catch (err) {
      console.error("WS parse error:", err);
    }
  };

  lakWs.onclose = () => {
    setTimeout(connectLakWebSocket, 1500);
  };
}

async function lakApiPost(url, body) {
  try {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(`⚠ ${data.detail || "Lỗi thao tác"}`, true);
      return null;
    }
    return data;
  } catch (err) {
    showToast(`⚠ Mất kết nối máy chủ LAK: ${err.message}`, true);
    return null;
  }
}

function showToast(msg, isError = false) {
  const el = document.getElementById("lakToast");
  el.textContent = msg;
  el.style.borderColor = isError ? "#ef4444" : "#22d3ee";
  el.style.background = isError ? "#3b1219" : "#0f243c";
  el.style.display = "block";
  clearTimeout(el._timer);
  el._timer = setTimeout(() => { el.style.display = "none"; }, 4800);
}

// ============================================================================
// 2. GANTRY ACTIONS
// ============================================================================
function lakHome(axes) {
  lakApiPost("/api/lak/gantry/home", { axes });
}

function lakJog(sx, sy) {
  const spd = parseFloat(document.getElementById("rngJogSpeed").value) || 80;
  lakApiPost("/api/lak/gantry/jog", {
    dx_mm: sx * currentJogStep,
    dy_mm: sy * currentJogStep,
    speed_mm_s: spd,
  });
}

function lakStopMotion() {
  lakApiPost("/api/lak/gantry/stop", {});
}

function lakHold() {
  lakApiPost("/api/lak/gantry/hold", {});
}

function lakResume() {
  lakApiPost("/api/lak/gantry/resume", {});
}

function lakSetWorkZero(axes) {
  lakApiPost("/api/lak/gantry/work_zero", { axes });
}

function lakGotoCoord(x, y, useWork) {
  const spd = parseFloat(document.getElementById("rngJogSpeed").value) || 80;
  lakApiPost("/api/lak/gantry/goto", {
    x_mm: x,
    y_mm: y,
    use_work_coords: Boolean(useWork),
    speed_mm_s: spd,
  });
}

function lakGotoFromInputs() {
  const x = parseFloat(document.getElementById("inpGotoX").value) || 0;
  const y = parseFloat(document.getElementById("inpGotoY").value) || 0;
  const useWork = document.getElementById("selGotoRef").value === "wpos";
  lakGotoCoord(x, y, useWork);
}

async function lakSendMdi() {
  const inp = document.getElementById("inpMdiCmd");
  const cmd = inp.value.trim();
  if (!cmd) return;
  const res = await lakApiPost("/api/lak/gantry/mdi", { command: cmd });
  if (res) inp.value = "";
}

// ============================================================================
// 3. PATTERN ENVELOPE SETUP, REALTIME SCAN, CHECK-OK & DWG/DXF EXPORT
// ============================================================================
function syncSetupInputsFromState(st) {
  const env = st?.scan?.envelope;
  if (!env) return;
  document.getElementById("inpPatternCode").value = env.pattern_code || "LAK-RAP-2026-01";
  document.getElementById("selMaterial").value = env.material || "wood";
  document.getElementById("inpThickness").value = env.thickness_mm ?? 8.0;
  document.getElementById("inpOriginX").value = env.pattern_box_mm.x_min;
  document.getElementById("inpOriginY").value = env.pattern_box_mm.y_min;
  document.getElementById("inpExpectedW").value = env.pattern_box_mm.width_x;
  document.getElementById("inpExpectedH").value = env.pattern_box_mm.length_y;
  document.getElementById("inpMargin").value = env.scan_envelope_mm.margin_mm;
  document.getElementById("selScanMode").value = env.scan_mode || "contour_follow";
  document.getElementById("chkInnerHoles").checked = Boolean(env.detect_inner_holes);
  document.getElementById("selSimPreset").value = env.sim_shape_preset || "bodice_wood";
}

function lakPushSetupDebounced() {
  clearTimeout(setupDebounceTimer);
  setupDebounceTimer = setTimeout(lakPushSetup, 140);
}

async function lakPushSetup() {
  const payload = {
    pattern_code: document.getElementById("inpPatternCode").value.trim() || "LAK-RAP-01",
    material: document.getElementById("selMaterial").value,
    thickness_mm: parseFloat(document.getElementById("inpThickness").value) || 5.0,
    origin_x_mm: parseFloat(document.getElementById("inpOriginX").value) || 0.0,
    origin_y_mm: parseFloat(document.getElementById("inpOriginY").value) || 0.0,
    expected_width_x_mm: parseFloat(document.getElementById("inpExpectedW").value) || 100.0,
    expected_length_y_mm: parseFloat(document.getElementById("inpExpectedH").value) || 100.0,
    margin_mm: parseFloat(document.getElementById("inpMargin").value) || 20.0,
    scan_mode: document.getElementById("selScanMode").value,
    detect_inner_holes: document.getElementById("chkInnerHoles").checked,
    sim_shape_preset: document.getElementById("selSimPreset").value,
  };
  await lakApiPost("/api/lak/scan/setup", payload);
}

function lakApplyQuickSize(w, h) {
  document.getElementById("inpExpectedW").value = w;
  document.getElementById("inpExpectedH").value = h;
  lakPushSetup();
  setTimeout(lakZoomFitEnvelope, 160);
}

async function lakUseCurrentAsOrigin() {
  const res = await lakApiPost("/api/lak/scan/use_current_pos_as_origin", {});
  if (res?.envelope) {
    document.getElementById("inpOriginX").value = res.envelope.pattern_box_mm.x_min;
    document.getElementById("inpOriginY").value = res.envelope.pattern_box_mm.y_min;
    showToast("📍 Đã lấy tọa độ đầu quét hiện tại làm Gốc Đặt Rập (X0, Y0)!");
  }
}

function lakDryRunEnvelope() {
  lakApiPost("/api/lak/scan/dry_run", {});
}

async function lakStartRealtimeScan() {
  await lakPushSetup();
  const res = await lakApiPost("/api/lak/scan/start", {});
  if (res) {
    showToast("▶ Bắt đầu quét biên dạng rập realtime...");
  }
}

function lakAbortScan() {
  lakApiPost("/api/lak/scan/abort", {});
}

function lakClearScan() {
  lakApiPost("/api/lak/scan/clear", {});
}

function lakChangeSmoothing(val) {
  document.getElementById("lblEpsilon").textContent = parseFloat(val).toFixed(2);
  lakApiPost("/api/lak/scan/smoothing", { epsilon_mm: parseFloat(val) });
}

function lakToggleHole(holeId, enabled) {
  lakApiPost("/api/lak/scan/hole_toggle", { hole_id: holeId, enabled: Boolean(enabled) });
}

async function lakToggleApprove() {
  const curApproved = Boolean(lakState?.scan?.approved_ok);
  const res = await lakApiPost("/api/lak/scan/approve", { approved: !curApproved });
  if (res?.scan?.approved_ok) {
    showToast("✓ ĐÃ XÁC NHẬN BIÊN DẠNG OKEI! Bạn có thể bấm Xuất DXF hoặc Xuất DWG ngay.");
  }
}

async function lakExportCad(fmt) {
  const res = await lakApiPost("/api/lak/export", {
    format: fmt,
    normalize_origin: document.getElementById("chkNormOrigin").checked,
    include_bbox_dim: document.getElementById("chkIncludeBbox").checked,
    custom_filename: document.getElementById("inpPatternCode").value.trim(),
  });
  if (!res) return;

  await refreshExportsList();

  if (res.ok && res.download_url) {
    showToast(`✓ ${res.message}`);
    triggerBrowserDownload(res.download_url, res.filename);
  } else if (res.format === "DWG_CONVERTER_MISSING") {
    showToast(
      `ℹ Máy chưa cài ODA/LibreDWG nhị phân — Đã xuất sẵn bản AutoCAD R2010 1:1 '${res.fallback_dxf_filename}'!`,
      false
    );
    triggerBrowserDownload(res.fallback_download_url, res.fallback_dxf_filename);
  }
}

function triggerBrowserDownload(url, filename) {
  const a = document.createElement("a");
  a.href = url;
  a.download = filename || "";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

async function refreshExportsList() {
  try {
    const res = await fetch("/api/lak/exports");
    const data = await res.json();
    const box = document.getElementById("boxRecentExports");
    if (!data.files || data.files.length === 0) {
      box.innerHTML = `<div style="color:#64748b;">Chưa có file xuất nào trong phiên này (Thư mục: lak_exports/).</div>`;
      return;
    }
    box.innerHTML = data.files
      .slice(0, 8)
      .map(
        (f) => `<div class="exp-item">
          <a href="${f.url}" download="${f.filename}">⬇ ${f.filename}</a>
          <span style="color:#64748b;">${f.size_kb} KB</span>
        </div>`
      )
      .join("");
  } catch (_e) {}
}

// ============================================================================
// 4. UPDATE DOM TELEMETRY FROM WEBSOCKET STATE
// ============================================================================
let lastHoleSig = "";
let lastLogSig = "";

function renderUiFromState(st) {
  const g = st.gantry;
  const sc = st.scan;
  const cam = st.camera;

  // Topbar status
  const stBadge = document.getElementById("badgeMachineState");
  stBadge.textContent = g.state;
  stBadge.className = `lak-state-badge state-${g.state.toLowerCase()}`;

  document.getElementById("badgeHwMode").textContent = g.simulate
    ? `SIM (${g.chip_display_name || "Pi 3"})`
    : `${g.chip_display_name || "GPIO"}`;
  const selTop = document.getElementById("selTopChip");
  if (selTop && g.controller_chip && document.activeElement !== selTop) {
    selTop.value = g.controller_chip;
  }
  document.getElementById("btnResetAlarm").style.display = g.state === "ALARM" ? "inline-flex" : "none";

  // Limit switches
  const swMap = [
    ["swY1Home", g.switches.y1_home],
    ["swY2Home", g.switches.y2_home],
    ["swYMax", g.switches.y_max],
    ["swXHome", g.switches.x_home],
    ["swXMax", g.switches.x_max],
  ];
  for (const [id, val] of swMap) {
    document.getElementById(id).classList.toggle("triggered", Boolean(val));
  }

  // LED & Motors toggles
  document.getElementById("txtLedState").textContent = g.ring_led_on ? "BẬT" : "TẮT";
  document.getElementById("btnToggleLed").classList.toggle("active-toggle", g.ring_led_on);
  document.getElementById("txtMotorState").textContent = g.motors_enabled ? "KHÓA" : "NHẢ";
  document.getElementById("btnToggleMotors").classList.toggle("active-toggle", g.motors_enabled);

  // DRO
  document.getElementById("valWposX").textContent = g.wpos.x.toFixed(2);
  document.getElementById("valWposY").textContent = g.wpos.y.toFixed(2);
  document.getElementById("valMposX").textContent = g.mpos.x.toFixed(2);
  document.getElementById("valMposY").textContent = g.mpos.y.toFixed(2);
  document.getElementById("valLiveFeed").textContent = g.current_feed_mm_s.toFixed(1);
  document.getElementById("valOverrideLbl").textContent = `${g.feed_override_pct}%`;

  const hb = document.getElementById("badgeHomed");
  hb.textContent = g.is_homed ? "✓ Đã Home & Vuông Góc Dual-Y" : "Chưa Home";
  hb.className = `lak-mini-tag ${g.is_homed ? "tag-ok" : "tag-warn"}`;

  // Console logs
  const logs = g.logs || [];
  const logSig = logs.length ? `${logs.length}-${logs[logs.length - 1].time}-${logs[logs.length - 1].msg}` : "0";
  if (logSig !== lastLogSig) {
    lastLogSig = logSig;
    const cbox = document.getElementById("boxConsoleLog");
    cbox.innerHTML = logs
      .map((l) => `<div class="log-line ${l.level}"><span class="log-ts">[${l.time}]</span>${escapeHtml(l.msg)}</div>`)
      .join("");
    cbox.scrollTop = cbox.scrollHeight;
  }

  // Step 1: Envelope Prediction
  const env = sc.envelope;
  if (env) {
    const pb = env.pattern_box_mm;
    const eb = env.scan_envelope_mm;
    document.getElementById("txtPredPatSize").textContent =
      `${pb.width_x.toFixed(1)} × ${pb.length_y.toFixed(1)} mm (${pb.area_cm2} cm²)`;
    document.getElementById("txtPredEnvBox").textContent =
      `X[${eb.x_min.toFixed(0)}..${eb.x_max.toFixed(0)}] × Y[${eb.y_min.toFixed(0)}..${eb.y_max.toFixed(0)}] (${eb.width_x.toFixed(0)}×${eb.length_y.toFixed(0)} mm)`;
    document.getElementById("txtPredEta").textContent =
      `${env.camera_grid.tiles_x}×${env.camera_grid.tiles_y} khung FOV • Ước tính ~${env.estimates.eta_seconds.toFixed(0)}s`;

    const fitTag = document.getElementById("badgeEnvelopeFit");
    const warnBox = document.getElementById("boxPredWarnings");
    if (env.fits_machine_travel) {
      fitTag.textContent = "✓ Vừa Hành Trình";
      fitTag.className = "lak-mini-tag tag-ok";
      warnBox.style.display = "none";
    } else {
      fitTag.textContent = "⚠ Vượt Hành Trình!";
      fitTag.className = "lak-mini-tag tag-err";
      warnBox.style.display = "block";
      warnBox.innerHTML = env.warnings.map(escapeHtml).join("<br/>");
    }
  }

  const isScanning = sc.phase === "SCANNING";
  document.getElementById("btnStartScan").style.display = isScanning ? "none" : "inline-flex";
  document.getElementById("btnAbortScan").style.display = isScanning ? "inline-flex" : "none";

  // Step 2: Live 5MP Camera Panel
  if (cam) {
    document.getElementById("txtCamPos").textContent = `(${cam.cam_center_mm[0].toFixed(1)}, ${cam.cam_center_mm[1].toFixed(1)}) mm`;
    document.getElementById("txtCamEdgeDist").textContent = `${cam.nearest_edge_dist_mm.toFixed(2)} mm`;
    document.getElementById("txtCamEdgeOff").textContent =
      `(${cam.nearest_edge_offset_mm[0] >= 0 ? "+" : ""}${cam.nearest_edge_offset_mm[0].toFixed(1)}, ${cam.nearest_edge_offset_mm[1] >= 0 ? "+" : ""}${cam.nearest_edge_offset_mm[1].toFixed(1)}) mm`;
    document.getElementById("txtCamLed").textContent = cam.ring_led_on ? "ĐANG SÁNG (Relay ON)" : "TẮT";
    const lockBadge = document.getElementById("badgeCamLock");
    lockBadge.textContent = cam.edge_locked ? "● ĐÃ BẮT MÉP RẬP" : "FOV 112.6×84.5 mm";
    lockBadge.className = `lak-mini-tag ${cam.edge_locked ? "tag-ok" : ""}`;
    drawCoaxialCameraCanvas(cam);
  }

  document.getElementById("barScanProgress").style.width = `${sc.progress_pct}%`;
  document.getElementById("txtScanPct").textContent = `${sc.progress_pct.toFixed(1)}%`;
  document.getElementById("txtScanPhase").textContent = sc.substage || "Sẵn sàng quét";

  // Step 3: Post-Scan Inspection & Check-OK Gate
  const m = sc.metrics;
  const hasContour = (sc.raw_outer_pts && sc.raw_outer_pts.length >= 3 && m);
  const appBadge = document.getElementById("badgeApprovalState");
  if (!hasContour) {
    appBadge.textContent = "Chờ Dữ Liệu Quét";
    appBadge.className = "lak-mini-tag";
    document.getElementById("mMeasBbox").textContent = "-- × -- mm";
    document.getElementById("mDeltaExpected").textContent = "So với khổ nhập: --";
    document.getElementById("mPerimArea").textContent = "-- mm | -- cm²";
    document.getElementById("mVertexInfo").textContent = `Điểm thô: ${sc.raw_outer_pts?.length || 0}`;
  } else {
    const mb = m.measured_bbox_mm;
    const dl = m.delta_vs_expected_mm;
    const dwStr = `${dl.dw_x >= 0 ? "+" : ""}${dl.dw_x.toFixed(2)}`;
    const dhStr = `${dl.dh_y >= 0 ? "+" : ""}${dl.dh_y.toFixed(2)}`;
    document.getElementById("mMeasBbox").textContent = `${mb.width_x.toFixed(2)} × ${mb.length_y.toFixed(2)} mm`;
    document.getElementById("mDeltaExpected").textContent = `Lệch so khổ nhập: ΔW=${dwStr}, ΔH=${dhStr} mm`;
    document.getElementById("mPerimArea").textContent = `${m.perimeter_mm.toFixed(1)} mm | ${m.net_area_cm2.toFixed(1)} cm²`;
    document.getElementById("mVertexInfo").textContent =
      `Thô: ${m.raw_point_count} → CAD: ${m.cad_vertex_count} đỉnh (Khép vòng: ${m.closure_error_mm.toFixed(2)}mm)`;

    if (sc.approved_ok) {
      appBadge.textContent = "✓ ĐÃ CHECK OKEI";
      appBadge.className = "lak-mini-tag tag-ok";
    } else {
      appBadge.textContent = "⏳ CHỜ CHECK OKEI";
      appBadge.className = "lak-mini-tag tag-warn";
    }
  }

  // Render Hole Checkboxes when hole list changes
  const holes = sc.holes_smoothed || [];
  const holeSig = JSON.stringify(holes.map((h) => [h.id, h.enabled, h.vertex_count]));
  if (holeSig !== lastHoleSig) {
    lastHoleSig = holeSig;
    const hbox = document.getElementById("boxHoleToggles");
    if (holes.length === 0) {
      hbox.innerHTML = "";
    } else {
      hbox.innerHTML = holes
        .map(
          (h) => `<label class="hole-chip">
            <input type="checkbox" ${h.enabled ? "checked" : ""} onchange="lakToggleHole(${h.id}, this.checked)" />
            Lỗ #${h.id} (${h.area_cm2} cm²)
          </label>`
        )
        .join("");
    }
  }

  // Gate Approve & Export Buttons
  const btnApprove = document.getElementById("btnApproveOk");
  const canApprove = Boolean(hasContour && !isScanning);
  btnApprove.disabled = !canApprove;
  btnApprove.classList.toggle("approved", Boolean(sc.approved_ok));
  btnApprove.textContent = sc.approved_ok
    ? "✓ ĐÃ DUYỆT OKEI (Bấm để bỏ duyệt)"
    : "✓ XÁC NHẬN BIÊN DẠNG OKEI (DUYỆT)";

  const canExport = Boolean(hasContour && sc.approved_ok && !isScanning);
  document.getElementById("btnExportDxf").disabled = !canExport;
  document.getElementById("btnExportDwg").disabled = !canExport;
}

// ============================================================================
// 5. HIGH-DPI 2000x1000mm INTERACTIVE BED & REALTIME CONTOUR CANVAS
// ============================================================================
function initBedCanvasInteractions() {
  const canvas = document.getElementById("lakBedCanvas");
  resizeBedCanvas();

  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const worldBefore = screenToWorld(mx, my, canvas);

    const factor = e.deltaY < 0 ? 1.15 : 1 / 1.15;
    view.scale = Math.max(0.14, Math.min(4.5, view.scale * factor));

    const afterScreen = worldToScreen(worldBefore.x, worldBefore.y, canvas);
    view.offsetX += mx - afterScreen.x;
    view.offsetY += my - afterScreen.y;
    lakRequestRedraw();
  }, { passive: false });

  canvas.addEventListener("mousedown", (e) => {
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;

    if (view.measureActive && e.button === 0) {
      const wp = screenToWorld(sx, sy, canvas);
      if (view.measurePts.length >= 2) view.measurePts = [];
      view.measurePts.push(wp);
      updateMeasureReadout();
      lakRequestRedraw();
      return;
    }

    view.dragging = true;
    view.dragStartX = e.clientX - view.offsetX;
    view.dragStartY = e.clientY - view.offsetY;
  });

  window.addEventListener("mousemove", (e) => {
    const canvasEl = document.getElementById("lakBedCanvas");
    const rect = canvasEl.getBoundingClientRect();
    if (e.clientX >= rect.left && e.clientX <= rect.right && e.clientY >= rect.top && e.clientY <= rect.bottom) {
      view.mouseMm = screenToWorld(e.clientX - rect.left, e.clientY - rect.top, canvasEl);
      if (view.measureActive) lakRequestRedraw();
    }
    if (!view.dragging) return;
    view.offsetX = e.clientX - view.dragStartX;
    view.offsetY = e.clientY - view.dragStartY;
    lakRequestRedraw();
  });

  window.addEventListener("mouseup", () => {
    view.dragging = false;
  });

  // Double-click on bed to Rapid Move gantry to clicked (X, Y)
  canvas.addEventListener("dblclick", (e) => {
    if (view.measureActive) return;
    const rect = canvas.getBoundingClientRect();
    const wp = screenToWorld(e.clientX - rect.left, e.clientY - rect.top, canvas);
    const maxX = lakState?.gantry?.travel_max?.x || 850;
    const maxY = lakState?.gantry?.travel_max?.y || 1850;
    const cx = Math.max(0, Math.min(maxX, wp.x));
    const cy = Math.max(0, Math.min(maxY, wp.y));
    lakGotoCoord(cx, cy, false);
  });
}

function resizeBedCanvas() {
  const wrap = document.getElementById("bedCanvasWrap");
  const canvas = document.getElementById("lakBedCanvas");
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.max(300, Math.floor(wrap.clientWidth * dpr));
  canvas.height = Math.max(300, Math.floor(wrap.clientHeight * dpr));
}

function worldToScreen(xMm, yMm, canvas) {
  const dpr = window.devicePixelRatio || 1;
  const hCss = canvas.height / dpr;
  const maxY = lakState?.gantry?.travel_max?.y || 1850;
  return {
    x: view.offsetX + xMm * view.scale,
    y: hCss - view.offsetY - yMm * view.scale,
  };
}

function screenToWorld(sx, sy, canvas) {
  const dpr = window.devicePixelRatio || 1;
  const hCss = canvas.height / dpr;
  return {
    x: (sx - view.offsetX) / view.scale,
    y: (hCss - view.offsetY - sy) / view.scale,
  };
}

function lakZoomFitBed() {
  const canvas = document.getElementById("lakBedCanvas");
  const dpr = window.devicePixelRatio || 1;
  const wCss = canvas.width / dpr;
  const hCss = canvas.height / dpr;
  const maxX = lakState?.gantry?.travel_max?.x || 850;
  const maxY = lakState?.gantry?.travel_max?.y || 1850;
  const pad = 44;
  view.scale = Math.min((wCss - pad * 2) / maxX, (hCss - pad * 2) / maxY);
  view.offsetX = 0.5 * (wCss - maxX * view.scale);
  view.offsetY = 0.5 * (hCss - maxY * view.scale);
  lakRequestRedraw();
}

function lakZoomFitEnvelope() {
  const env = lakState?.scan?.envelope?.scan_envelope_mm;
  if (!env) return lakZoomFitBed();
  const canvas = document.getElementById("lakBedCanvas");
  const dpr = window.devicePixelRatio || 1;
  const wCss = canvas.width / dpr;
  const hCss = canvas.height / dpr;
  const pad = 54;
  const ew = Math.max(80, env.width_x);
  const eh = Math.max(80, env.length_y);
  view.scale = Math.min((wCss - pad * 2) / ew, (hCss - pad * 2) / eh);
  view.offsetX = 0.5 * (wCss - (env.x_min + env.x_max) * view.scale);
  view.offsetY = 0.5 * (hCss - (env.y_min + env.y_max) * view.scale);
  lakRequestRedraw();
}

function lakToggleMeasureTool() {
  view.measureActive = !view.measureActive;
  view.measurePts = [];
  document.getElementById("btnMeasureTool").classList.toggle("active-toggle", view.measureActive);
  updateMeasureReadout();
  lakRequestRedraw();
}

function updateMeasureReadout() {
  const el = document.getElementById("measureReadout");
  if (!view.measureActive) {
    el.style.display = "none";
    return;
  }
  el.style.display = "block";
  if (view.measurePts.length === 0) {
    el.textContent = "📏 Thước đo: Click điểm thứ 1 trên biên dạng...";
  } else if (view.measurePts.length === 1) {
    el.textContent = `📏 Điểm 1 (${view.measurePts[0].x.toFixed(1)}, ${view.measurePts[0].y.toFixed(1)}) → Click điểm thứ 2...`;
  } else {
    const [p1, p2] = view.measurePts;
    const dx = p2.x - p1.x;
    const dy = p2.y - p1.y;
    const d = Math.hypot(dx, dy);
    el.textContent = `📏 Khoảng cách = ${d.toFixed(2)} mm (|ΔX|=${Math.abs(dx).toFixed(2)}, |ΔY|=${Math.abs(dy).toFixed(2)} mm)`;
  }
}

function lakRequestRedraw() {
  if (redrawPending) return;
  redrawPending = true;
  requestAnimationFrame(() => {
    redrawPending = false;
    drawBedCanvas();
  });
}

function drawBedCanvas() {
  const canvas = document.getElementById("lakBedCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const wCss = canvas.width / dpr;
  const hCss = canvas.height / dpr;

  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.fillStyle = "#070c14";
  ctx.fillRect(0, 0, wCss, hCss);

  const maxX = lakState?.gantry?.travel_max?.x || 850;
  const maxY = lakState?.gantry?.travel_max?.y || 1850;

  // 1. Machine Worktable Surface (0..maxX, 0..maxY)
  const p00 = worldToScreen(0, 0, canvas);
  const p11 = worldToScreen(maxX, maxY, canvas);
  const bedX = p00.x;
  const bedY = p11.y;
  const bedW = p11.x - p00.x;
  const bedH = p00.y - p11.y;

  ctx.fillStyle = "#0d1a1b";
  ctx.fillRect(bedX, bedY, bedW, bedH);

  // 2020 Aluminum Extrusion Rails on Left & Right
  const railPx = Math.max(4, 20 * view.scale);
  ctx.fillStyle = "#334155";
  ctx.fillRect(bedX - railPx - 2, bedY - 6, railPx, bedH + 12);
  ctx.fillRect(bedX + bedW + 2, bedY - 6, railPx, bedH + 12);

  // Millimeter Grid & Axis Rulers
  const gridStep = view.scale > 0.7 ? 50 : 100;
  ctx.lineWidth = 1;
  for (let gx = 0; gx <= maxX; gx += gridStep) {
    const sp = worldToScreen(gx, 0, canvas);
    ctx.strokeStyle = gx % 200 === 0 ? "rgba(71, 108, 155, 0.36)" : "rgba(45, 70, 105, 0.20)";
    ctx.beginPath();
    ctx.moveTo(sp.x, bedY);
    ctx.lineTo(sp.x, bedY + bedH);
    ctx.stroke();
    if (gx % 200 === 0) {
      ctx.fillStyle = "#64748b";
      ctx.font = "10px Consolas, monospace";
      ctx.fillText(`${gx}`, sp.x - 10, bedY + bedH + 13);
    }
  }
  for (let gy = 0; gy <= maxY; gy += gridStep) {
    const sp = worldToScreen(0, gy, canvas);
    ctx.strokeStyle = gy % 200 === 0 ? "rgba(71, 108, 155, 0.36)" : "rgba(45, 70, 105, 0.20)";
    ctx.beginPath();
    ctx.moveTo(bedX, sp.y);
    ctx.lineTo(bedX + bedW, sp.y);
    ctx.stroke();
    if (gy % 200 === 0) {
      ctx.fillStyle = "#64748b";
      ctx.font = "10px Consolas, monospace";
      ctx.fillText(`${gy}`, bedX - railPx - 30, sp.y + 3);
    }
  }

  ctx.strokeStyle = "#2dd4bf";
  ctx.lineWidth = 1.4;
  ctx.strokeRect(bedX, bedY, bedW, bedH);

  if (!lakState) {
    ctx.restore();
    return;
  }

  const sc = lakState.scan;
  const g = lakState.gantry;
  const cam = lakState.camera;

  // 2. Virtual Physical Template Sitting on Table (subtle preview in sim mode)
  if (document.getElementById("chkShowVirtual").checked && cam?.template_outer_local?.length > 2) {
    const cx = cam.cam_center_mm[0];
    const cy = cam.cam_center_mm[1];
    const mat = sc.envelope?.material || "wood";
    ctx.save();
    ctx.beginPath();
    cam.template_outer_local.forEach((pt, i) => {
      const s = worldToScreen(cx + pt[0], cy + pt[1], canvas);
      if (i === 0) ctx.moveTo(s.x, s.y);
      else ctx.lineTo(s.x, s.y);
    });
    ctx.closePath();
    (cam.template_holes_local || []).forEach((hLoop) => {
      hLoop.forEach((pt, i) => {
        const s = worldToScreen(cx + pt[0], cy + pt[1], canvas);
        if (i === 0) ctx.moveTo(s.x, s.y);
        else ctx.lineTo(s.x, s.y);
      });
      ctx.closePath();
    });
    ctx.fillStyle = mat.includes("plastic") ? "rgba(186, 230, 253, 0.16)" : "rgba(217, 155, 82, 0.19)";
    ctx.fill("evenodd");
    ctx.restore();
  }

  // 3. Predicted Safe Scan Envelope (+Margin) & Expected Template Size Box
  const env = sc?.envelope;
  if (env && document.getElementById("chkShowEnvelope").checked) {
    const eb = env.scan_envelope_mm;
    const s0 = worldToScreen(eb.x_min, eb.y_max, canvas);
    const s1 = worldToScreen(eb.x_max, eb.y_min, canvas);
    ctx.save();
    ctx.strokeStyle = env.fits_machine_travel ? "rgba(34, 211, 238, 0.85)" : "#ef4444";
    ctx.fillStyle = env.fits_machine_travel ? "rgba(34, 211, 238, 0.05)" : "rgba(239, 68, 68, 0.10)";
    ctx.lineWidth = 1.5;
    ctx.setLineDash([7, 5]);
    ctx.fillRect(s0.x, s0.y, s1.x - s0.x, s1.y - s0.y);
    ctx.strokeRect(s0.x, s0.y, s1.x - s0.x, s1.y - s0.y);
    ctx.setLineDash([]);
    ctx.fillStyle = env.fits_machine_travel ? "#22d3ee" : "#fca5a5";
    ctx.font = "bold 11px Segoe UI, sans-serif";
    ctx.fillText(
      `KHUNG BAO QUÉT: ${eb.width_x.toFixed(0)} × ${eb.length_y.toFixed(0)} mm (Lề ${eb.margin_mm}mm)`,
      s0.x + 4,
      s0.y - 6
    );
    ctx.restore();
  }

  if (env && document.getElementById("chkShowExpected").checked) {
    const pb = env.pattern_box_mm;
    const p0 = worldToScreen(pb.x_min, pb.y_max, canvas);
    const p1 = worldToScreen(pb.x_max, pb.y_min, canvas);
    ctx.save();
    ctx.strokeStyle = "rgba(245, 158, 11, 0.85)";
    ctx.lineWidth = 1.3;
    ctx.setLineDash([4, 4]);
    ctx.strokeRect(p0.x, p0.y, p1.x - p0.x, p1.y - p0.y);
    ctx.setLineDash([]);
    ctx.fillStyle = "#fbbf24";
    ctx.font = "bold 10.5px Segoe UI, sans-serif";
    ctx.fillText(`Khổ rập nhập: ${pb.width_x.toFixed(0)} × ${pb.length_y.toFixed(0)} mm`, p0.x + 5, p0.y + 13);
    ctx.restore();
  }

  // 4. Raster ROI Scanlines (if in raster mode)
  if (sc?.raster_scanlines?.length > 1) {
    ctx.save();
    ctx.strokeStyle = "rgba(56, 189, 248, 0.25)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    sc.raster_scanlines.forEach((pt, idx) => {
      const s = worldToScreen(pt[0], pt[1], canvas);
      if (idx === 0) ctx.moveTo(s.x, s.y);
      else ctx.lineTo(s.x, s.y);
    });
    ctx.stroke();
    ctx.restore();
  }

  // 5. REALTIME RAW CAPTURED CONTOUR POINTS
  if (document.getElementById("chkShowRawPts").checked && sc?.raw_outer_pts?.length > 0) {
    ctx.save();
    // During active scanning, draw bright live growing trail!
    if (sc.phase === "SCANNING") {
      ctx.strokeStyle = "#34d399";
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      sc.raw_outer_pts.forEach((pt, idx) => {
        const s = worldToScreen(pt[0], pt[1], canvas);
        if (idx === 0) ctx.moveTo(s.x, s.y);
        else ctx.lineTo(s.x, s.y);
      });
      ctx.stroke();
    }
    ctx.fillStyle = "rgba(250, 204, 21, 0.78)";
    const stepDraw = sc.raw_outer_pts.length > 400 ? 2 : 1;
    for (let i = 0; i < sc.raw_outer_pts.length; i += stepDraw) {
      const s = worldToScreen(sc.raw_outer_pts[i][0], sc.raw_outer_pts[i][1], canvas);
      ctx.fillRect(s.x - 1.3, s.y - 1.3, 2.6, 2.6);
    }
    (sc.raw_holes || []).forEach((h) => {
      if (!h.enabled || !h.points?.length) return;
      ctx.strokeStyle = "#fb7185";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      h.points.forEach((pt, idx) => {
        const s = worldToScreen(pt[0], pt[1], canvas);
        if (idx === 0) ctx.moveTo(s.x, s.y);
        else ctx.lineTo(s.x, s.y);
      });
      ctx.stroke();
    });
    ctx.restore();
  }

  // 6. SMOOTHED 1:1 CAD VECTOR POLYLINES (OUTER + INNER HOLES + MEASURED BBOX)
  if (document.getElementById("chkShowCadPoly").checked && sc?.outer_smoothed?.length >= 3) {
    ctx.save();
    ctx.strokeStyle = sc.approved_ok ? "#10b981" : "#38bdf8";
    ctx.fillStyle = sc.approved_ok ? "rgba(16, 185, 129, 0.14)" : "rgba(56, 189, 248, 0.10)";
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    sc.outer_smoothed.forEach((pt, idx) => {
      const s = worldToScreen(pt[0], pt[1], canvas);
      if (idx === 0) ctx.moveTo(s.x, s.y);
      else ctx.lineTo(s.x, s.y);
    });
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

    // CAD vertices markers when zoomed in
    if (view.scale > 0.65) {
      ctx.fillStyle = "#f8fafc";
      sc.outer_smoothed.forEach((pt) => {
        const s = worldToScreen(pt[0], pt[1], canvas);
        ctx.fillRect(s.x - 2, s.y - 2, 4, 4);
      });
    }

    // Inner holes
    (sc.holes_smoothed || []).forEach((h) => {
      if (!h.enabled || h.points.length < 3) return;
      ctx.strokeStyle = "#f43f5e";
      ctx.fillStyle = "#0d1a1b";
      ctx.lineWidth = 2.0;
      ctx.beginPath();
      h.points.forEach((pt, idx) => {
        const s = worldToScreen(pt[0], pt[1], canvas);
        if (idx === 0) ctx.moveTo(s.x, s.y);
        else ctx.lineTo(s.x, s.y);
      });
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    });

    // Measured Bounding Box Callout when scan finished
    if (sc.metrics && sc.phase !== "SCANNING") {
      const mb = sc.metrics.measured_bbox_mm;
      const m0 = worldToScreen(mb.x_min, mb.y_max, canvas);
      const m1 = worldToScreen(mb.x_max, mb.y_min, canvas);
      ctx.strokeStyle = "rgba(52, 211, 153, 0.65)";
      ctx.lineWidth = 1.1;
      ctx.setLineDash([3, 3]);
      ctx.strokeRect(m0.x, m0.y, m1.x - m0.x, m1.y - m0.y);
      ctx.setLineDash([]);
      ctx.fillStyle = "#6ee7b7";
      ctx.font = "bold 11px Consolas, monospace";
      ctx.fillText(
        `Thực đo 1:1: ${mb.width_x.toFixed(2)} × ${mb.length_y.toFixed(2)} mm`,
        m0.x + 4,
        m1.y + 14
      );
    }
    ctx.restore();
  }

  // 7. Work Coordinate Origin Marker (WPos 0,0)
  const w0 = worldToScreen(g.wcs_offset.x, g.wcs_offset.y, canvas);
  ctx.save();
  ctx.strokeStyle = "#f59e0b";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(w0.x - 9, w0.y); ctx.lineTo(w0.x + 9, w0.y);
  ctx.moveTo(w0.x, w0.y - 9); ctx.lineTo(w0.x, w0.y + 9);
  ctx.stroke();
  ctx.fillStyle = "#fbbf24";
  ctx.font = "bold 10px Segoe UI";
  ctx.fillText("W(0,0)", w0.x + 6, w0.y - 5);
  ctx.restore();

  // 8. LIVE 2020 X-GANTRY BEAM + SCAN HEAD + 5MP CAMERA FOV BOX
  const headScreen = worldToScreen(g.mpos.x, g.mpos.y, canvas);
  const beamH = Math.max(5, 20 * view.scale);
  ctx.save();
  // Moving 2020 X-Beam
  ctx.fillStyle = "rgba(148, 163, 184, 0.36)";
  ctx.strokeStyle = "rgba(203, 213, 225, 0.65)";
  ctx.lineWidth = 1;
  ctx.fillRect(bedX - railPx, headScreen.y - beamH * 0.5, bedW + railPx * 2, beamH);
  ctx.strokeRect(bedX - railPx, headScreen.y - beamH * 0.5, bedW + railPx * 2, beamH);

  // Ring LED Ø66 Glow Halo when ON
  if (g.ring_led_on) {
    const rLed = Math.max(12, 42 * view.scale);
    const grad = ctx.createRadialGradient(headScreen.x, headScreen.y, 2, headScreen.x, headScreen.y, rLed);
    grad.addColorStop(0, "rgba(253, 224, 71, 0.45)");
    grad.addColorStop(1, "rgba(253, 224, 71, 0.0)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(headScreen.x, headScreen.y, rLed, 0, Math.PI * 2);
    ctx.fill();
  }

  // Camera 5MP FOV Box (112.6 x 84.5 mm)
  const fovW = (cam?.fov_mm?.[0] || 112.6) * view.scale;
  const fovH = (cam?.fov_mm?.[1] || 84.5) * view.scale;
  ctx.strokeStyle = "#ec4899";
  ctx.lineWidth = 1.4;
  ctx.strokeRect(headScreen.x - fovW * 0.5, headScreen.y - fovH * 0.5, fovW, fovH);

  // Optical Axis Crosshair
  ctx.strokeStyle = "#f43f5e";
  ctx.beginPath();
  ctx.moveTo(headScreen.x - 10, headScreen.y); ctx.lineTo(headScreen.x + 10, headScreen.y);
  ctx.moveTo(headScreen.x, headScreen.y - 10); ctx.lineTo(headScreen.x, headScreen.y + 10);
  ctx.stroke();
  ctx.restore();

  // 9. Interactive 2-Point Caliper Measurement Overlay
  if (view.measureActive && view.measurePts.length > 0) {
    ctx.save();
    const pA = worldToScreen(view.measurePts[0].x, view.measurePts[0].y, canvas);
    const targetMm = view.measurePts.length > 1 ? view.measurePts[1] : view.mouseMm;
    ctx.fillStyle = "#22d3ee";
    ctx.beginPath(); ctx.arc(pA.x, pA.y, 4.5, 0, Math.PI * 2); ctx.fill();
    if (targetMm) {
      const pB = worldToScreen(targetMm.x, targetMm.y, canvas);
      ctx.strokeStyle = "#22d3ee";
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 3]);
      ctx.beginPath(); ctx.moveTo(pA.x, pA.y); ctx.lineTo(pB.x, pB.y); ctx.stroke();
      ctx.setLineDash([]);
      ctx.beginPath(); ctx.arc(pB.x, pB.y, 4.5, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  ctx.restore();
}

// ============================================================================
// 6. SIMULATED LIVE 5MP COAXIAL CAMERA & EDGE DETECTOR CANVAS
// ============================================================================
function drawCoaxialCameraCanvas(cam) {
  const c = document.getElementById("lakCamCanvas");
  if (!c) return;
  const ctx = c.getContext("2d");
  const W = c.width;
  const H = c.height;
  const fovX = cam.fov_mm[0] || 112.6;
  const fovY = cam.fov_mm[1] || 84.5;
  const sx = W / fovX;
  const sy = H / fovY;

  // Contrast matte-green bed background (brighter when Coaxial Ring LED Relay is ON!)
  ctx.fillStyle = cam.ring_led_on ? "#122b26" : "#081212";
  ctx.fillRect(0, 0, W, H);

  // Render template polygon inside camera FOV
  if (cam.template_outer_local && cam.template_outer_local.length > 2) {
    ctx.save();
    ctx.beginPath();
    cam.template_outer_local.forEach((pt, idx) => {
      const px = W * 0.5 + pt[0] * sx;
      const py = H * 0.5 - pt[1] * sy;
      if (idx === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    });
    ctx.closePath();
    (cam.template_holes_local || []).forEach((h) => {
      h.forEach((pt, idx) => {
        const px = W * 0.5 + pt[0] * sx;
        const py = H * 0.5 - pt[1] * sy;
        if (idx === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.closePath();
    });

    const isPlas = (cam.material || "").includes("plastic");
    if (isPlas) {
      ctx.fillStyle = cam.ring_led_on ? "#d8eefc" : "#6b8294";
    } else {
      ctx.fillStyle = cam.ring_led_on ? "#c98b4b" : "#6e4b28";
    }
    ctx.fill("evenodd");

    // Highlight detected edge in bright vision-green!
    ctx.strokeStyle = "#22c55e";
    ctx.lineWidth = 2.0;
    ctx.stroke();
    ctx.restore();
  }

  // Coaxial Ring LED Vignette
  if (cam.ring_led_on) {
    const g = ctx.createRadialGradient(W * 0.5, H * 0.5, 18, W * 0.5, H * 0.5, W * 0.62);
    g.addColorStop(0, "rgba(255, 250, 210, 0.10)");
    g.addColorStop(1, "rgba(0, 0, 0, 0.30)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);
  }

  // Optical Center Crosshair
  ctx.strokeStyle = "rgba(248, 113, 113, 0.85)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(W * 0.5 - 14, H * 0.5); ctx.lineTo(W * 0.5 + 14, H * 0.5);
  ctx.moveTo(W * 0.5, H * 0.5 - 14); ctx.lineTo(W * 0.5, H * 0.5 + 14);
  ctx.stroke();

  // Nearest Sub-pixel Locked Edge Target Dot
  if (cam.edge_locked) {
    const ex = W * 0.5 + cam.nearest_edge_offset_mm[0] * sx;
    const ey = H * 0.5 - cam.nearest_edge_offset_mm[1] * sy;
    ctx.strokeStyle = "#fde047";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(ex, ey, 5.5, 0, Math.PI * 2);
    ctx.stroke();
  }
}

let webCamTimer = null;

async function lakToggleWebLiveCam(forceVal) {
  const cur = lakState?.live_camera?.enabled || false;
  const next = typeof forceVal === "boolean" ? forceVal : !cur;
  const res = await lakApiPost("/api/lak/camera/toggle", { enabled: next });
  if (res && res.live_camera) {
    syncWebLiveCamUi(res.live_camera);
  }
}

async function lakApplyWebCamOptions() {
  const payload = {
    source_mode: document.getElementById("selWebCamSrc")?.value || "auto",
    show_edge_overlay: !!document.getElementById("chkWebCamEdge")?.checked,
    show_reticle: !!document.getElementById("chkWebCamRet")?.checked,
  };
  await lakApiPost("/api/lak/camera/options", payload);
}

function syncWebLiveCamUi(lc) {
  if (!lc) return;
  const on = !!lc.enabled;
  const dock = document.getElementById("webLiveCamDock");
  const stTxt = document.getElementById("txtLiveCamState");
  const btn = document.getElementById("btnToggleLiveCam");
  const badge = document.getElementById("txtWebCamBackend");
  if (stTxt) stTxt.textContent = on ? "ĐANG MỞ" : "TẮT";
  if (btn) btn.classList.toggle("active-toggle", on);
  if (dock) dock.style.display = on ? "block" : "none";
  if (badge) badge.textContent = `${lc.active_backend || "CAM"} • ${lc.fps || 0} FPS`;

  if (on && !webCamTimer) {
    webCamTimer = setInterval(() => {
      const img = document.getElementById("imgWebLiveCam");
      if (img && dock && dock.style.display !== "none") {
        img.src = `/api/lak/camera/frame.jpg?t=${Date.now()}`;
      }
    }, 80);
    setTimeout(resizeBedCanvas, 60);
  } else if (!on && webCamTimer) {
    clearInterval(webCamTimer);
    webCamTimer = null;
    setTimeout(resizeBedCanvas, 60);
  }
}

async function lakSelectChip(chipId) {
  const res = await lakApiPost("/api/lak/chip", { controller_chip: chipId });
  if (res && res.active_chip) {
    showToast(`🖥 Đã chuyển sang chip: ${res.active_chip.display_name} (${res.active_chip.camera_model})`);
  }
}

function lakPreviewChipModal(chipId) {
  const prof = lakState?.chip_profiles?.[chipId];
  const el = document.getElementById("txtChipPinoutHint");
  if (el && prof) {
    el.textContent = `${prof.board_model} | ${prof.pinout_summary} | FreeCAD: ${prof.cad_group_name}`;
  }
}

// ============================================================================
// 7. SETTINGS MODAL
// ============================================================================
function lakOpenSettings() {
  if (lakState?.config) {
    const c = lakState.config;
    const chipSel = document.getElementById("cfgControllerChip");
    if (chipSel) {
      chipSel.value = c.controller_chip || "raspberry_pi_3";
      lakPreviewChipModal(chipSel.value);
    }
    document.getElementById("cfgMaxX").value = c.max_travel_x_mm;
    document.getElementById("cfgMaxY").value = c.max_travel_y_mm;
    document.getElementById("cfgStepsX").value = c.steps_per_mm_x;
    document.getElementById("cfgStepsY").value = c.steps_per_mm_y;
    document.getElementById("cfgScanSpeed").value = c.scan_feed_mm_s;
    document.getElementById("cfgSkewTan").value = c.skew_tan_xy;
    document.getElementById("cfgDwgPath").value = c.dwg_converter_path || "";
  }
  const b = lakState?.dwg_backends;
  const stEl = document.getElementById("txtDwgBackendStatus");
  if (b) {
    stEl.textContent = b.dwg_binary_ready
      ? `✓ Đã sẵn sàng xuất nhị phân DWG qua: ${b.active_dwg_backend}`
      : `ℹ DXF R2010 1:1 luôn sẵn sàng. Trên Raspberry Pi chạy '${b.install_hint_pi}' để bật xuất thẳng .DWG nhị phân.`;
  }
  document.getElementById("modalSettings").style.display = "flex";
}

function lakCloseSettings() {
  document.getElementById("modalSettings").style.display = "none";
}

async function lakSaveSettings() {
  const payload = {
    controller_chip: document.getElementById("cfgControllerChip")?.value || "raspberry_pi_3",
    max_travel_x_mm: parseFloat(document.getElementById("cfgMaxX").value) || 850,
    max_travel_y_mm: parseFloat(document.getElementById("cfgMaxY").value) || 1850,
    steps_per_mm_x: parseFloat(document.getElementById("cfgStepsX").value) || 80,
    steps_per_mm_y: parseFloat(document.getElementById("cfgStepsY").value) || 80,
    scan_feed_mm_s: parseFloat(document.getElementById("cfgScanSpeed").value) || 65,
    skew_tan_xy: parseFloat(document.getElementById("cfgSkewTan").value) || 0,
    dwg_converter_path: document.getElementById("cfgDwgPath").value.trim(),
  };
  const res = await lakApiPost("/api/lak/config", payload);
  if (res) {
    lakCloseSettings();
    showToast("💾 Đã lưu cấu hình máy LAK thành công!");
  }
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
