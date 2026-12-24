/**
 * MTnet CCTV Studio — Frontend Consultivo e Ingeniería Automática (cctv.js)
 * - Paso 1: Cuestionario de requerimientos (Planta Nueva vs Ampliación, marcas, plataforma, retención) + Plano o Croquis
 * - Paso 2: Marcar Áreas a Cubrir -> Auto-Ingeniería IEC 62676-4 (DORI) + Muros + IDFs + Ajuste Fino
 * - Paso 3: Almacenamiento RAID, Listas de Precios Fijas + Descuentos y Motor Financiero SCJ2926-A01
 * - Paso 4: Plano Formal de Coberturas, Render 3D Hiperrealista y Triple Entregable MTnet
 */

const API_BASE = window.location.protocol.startsWith("http")
  ? ""
  : "http://127.0.0.1:8080";

const DEFAULT_MANUAL_CATS = () => ({
  "MT Service": 0.0,
  "Inst. Specialized": 0.0,
  "Inst. Conduit": 0.0,
  "Inst. SCS": 0.0,
  "Travel Expenses": 0.0,
  "Additional Expenses": 0.0,
});

const COST_TYPE_OPTIONS = [
  "Material",
  "MT Service",
  "Inst. Specialized",
  "Inst. Conduit",
  "Inst. SCS",
  "Travel Expenses",
  "Additional Expenses",
];

const LINK_LABELS = {
  utp: "UTP Cat6",
  fiber: "Fibra + SFP",
  powered_fiber: "Fibra Energizada + Gab.",
  radio: "Radio PtP",
  solar: "Celda Solar + Radio",
  existing_network: "Red Existente",
};

const ZONE_META = {
  access_id: { name: "Acceso ID", color: "rgba(16, 185, 129, 0.22)", border: "#10B981", icon: "🚪" },
  lpr: { name: "Placas LPR", color: "rgba(245, 158, 11, 0.22)", border: "#F59E0B", icon: "🚗" },
  corridor: { name: "Pasillo REC", color: "rgba(59, 130, 246, 0.22)", border: "#3B82F6", icon: "🏭" },
  open_area: { name: "Sala/Nave OBS", color: "rgba(139, 92, 246, 0.20)", border: "#8B5CF6", icon: "🏢" },
  perimeter: { name: "Perímetro", color: "rgba(239, 68, 68, 0.20)", border: "#EF4444", icon: "🛡️" },
  yard_ptz: { name: "Patio PTZ", color: "rgba(6, 182, 212, 0.20)", border: "#06B6D4", icon: "🅿️" },
};

const state = {
  projectId: null,
  projectMode: "new_plant",
  models: [],
  surveyMode: "plan",
  scaleCalibrated: false,
  scalePxPerMeter: 20.0,
  manualWidthM: 40,
  manualLengthM: 25,
  planImage: null,
  planBase64: null,
  planFilename: "",

  // Elementos en plano
  zones: [],   // { id, label, zone_type, x, y, w, h, has_power, has_duct }
  cameras: [], // { id, label, model, x, y, pan_deg, hfov_deg, height_m, link_type, rationale }
  idfs: [],    // { id, label, x, y }
  walls: [],   // { id, x1, y1, x2, y2 }
  routes: [],  // { id, route_type: 'tray'|'conduit', x1, y1, x2, y2 }
  blindSpots: [],
  selectedCamId: null,
  selectedItem: null, // { kind: 'camera'|'idf'|'wall'|'route'|'zone', id: string }

  // Herramienta activa y viewport
  tool: "zone", // zone | wall | idf | route | calibrate | select | aim | camera
  zoom: 1.0,
  panX: 0,
  panY: 0,

  // Interacción drag
  draggingCamId: null,
  rotatingCamId: null,
  draggingIdfId: null,
  draggingZoneId: null,
  draggingZoneOffset: null,
  isPanning: false,
  panStart: null,
  zoneDragStart: null,
  zoneDragEnd: null,
  wallStart: null,
  wallPreview: null,
  routeStart: null,
  routePreview: null,
  calibStart: null,
  calibPreview: null,
  aimDragStart: null,
  aimDragEnd: null,

  lastDesign: null,
  vmsResearch: null,
  researchedSources: [],
  blueprintSnapshotB64: null,
  hyperRenderB64: null,
};

const VMS_LABELS = {
  genetec: "Genetec Security Center",
  axis_acs: "Axis Camera Station Pro",
  avigilon_unity: "Avigilon Unity Video (ACC)",
  dahua_dss: "Dahua DSS Pro",
  hanwha_wave: "Hanwha Wisenet WAVE",
  milestone_xprotect: "Milestone XProtect",
};

const appState = {
  alias: "",
  metadata: {
    quote_id: "CCTV-A01",
    company: "",
    contact: "",
    email: "",
    project: "",
    scope: "Suministro, instalación, configuración VMS y puesta en marcha",
    created_by: "Tomas Orozco",
    author_email: "torozco@mtnet.com.mx",
    language: "Español",
    currency: "USD",
    delivery_weeks: "4 a 6 semanas",
    validity_days: 15,
    credit_days: 30,
    is_cctv: true,
  },
  currency_control: { dof_rate: 18.54, dof_source: "DOF Base", protection_days: 90, projected_months: 3.0 },
  gp_config: {
    Material: 0.20,
    "MT Service": 0.40,
    "Inst. Specialized": 0.25,
    "Inst. Conduit": 0.25,
    "Inst. SCS": 0.50,
    "Travel Expenses": 0.30,
    "Additional Expenses": 0.20,
    general_discount: 0.0,
  },
  rates: { mt_service_usd: 45.0, mt_cloud_usd: 60.0 },
  manual_category_costs: DEFAULT_MANUAL_CATS(),
  items: [],
  travel_table: { include_in_summary: false, rows: [] },
  annexes: {},
};

let openSubCostRows = {};
let lastCalcResult = null;

// ---------------------------------------------------------------------------
// Inicialización
// ---------------------------------------------------------------------------
document.addEventListener("DOMContentLoaded", async () => {
  if (window.MTnetProjects && (!appState.metadata.quote_id || /^CCTV-A01$/i.test(appState.metadata.quote_id))) {
    appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company || "");
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
  }
  initCctvCanvasEvents();
  await loadCameraModels();
  await refreshPriceListsUI();
  await refreshDiscountRulesUI();
  await checkCctvAiStatus();
  syncStoragePrefsFromStep1();
  populateFinancialUIFromAppState();
  renderZoneListSidebar();
  renderCameraListSidebar();
  renderRouteListSidebar();
  recalculate(false);
  drawCctvCanvas();
  fetchLiveDof(true);
  window.addEventListener("keydown", (ev) => {
    const tag = (ev.target && ev.target.tagName) || "";
    const inField = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
    if (ev.key === "Escape") {
      state.wallStart = null; state.wallPreview = null;
      state.routeStart = null; state.routePreview = null;
      state.calibStart = null; state.calibPreview = null;
      drawCctvCanvas();
    } else if ((ev.key === "Delete" || ev.key === "Backspace") && !inField) {
      if (state.selectedItem || state.selectedCamId) {
        ev.preventDefault();
        deleteSelectedCctvItem();
      }
    }
  });
});

function goToCctvStep(step) {
  for (let i = 1; i <= 4; i++) {
    const sec = document.getElementById(`cctv-step-${i}`);
    const btn = document.getElementById(`cctv-step-btn-${i}`);
    if (sec) sec.style.display = i === step ? "block" : "none";
    if (btn) btn.classList.toggle("active", i === step);
  }
  if (step === 2) {
    drawCctvCanvas();
  } else if (step === 3) {
    populateFinancialUIFromAppState();
    recalculate(false);
  } else if (step === 4) {
    captureCctvBlueprintSnapshot();
  }
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function _getModelSpec(modelName) {
  if (!state.models.length) return null;
  const up = String(modelName || "").toUpperCase();
  return state.models.find((m) => m.model.toUpperCase() === up) || state.models[0];
}

// ---------------------------------------------------------------------------
// Paso 1: Escenario, Preferencias de Ingeniería y Modelos Propios
// ---------------------------------------------------------------------------
function _getResolvedCameraBrand() {
  const sel = document.getElementById("pref-camera-brand")?.value || "Axis";
  if (sel === "Otro") {
    const custom = (document.getElementById("pref-camera-brand-custom")?.value || "").trim();
    return custom || "Personalizada";
  }
  return sel;
}

function _getResolvedVmsInfo() {
  const key = document.getElementById("pref-vms-platform")?.value || "genetec";
  const custom = (document.getElementById("pref-vms-custom")?.value || "").trim();
  const displayName = key === "otro" ? (custom || "VMS Personalizado") : (VMS_LABELS[key] || key);
  return { key, custom, displayName };
}

function onCameraBrandOrVmsChange() {
  const brandSel = document.getElementById("pref-camera-brand")?.value || "Axis";
  const vmsSel = document.getElementById("pref-vms-platform")?.value || "genetec";
  const brandCustomBox = document.getElementById("box-camera-brand-custom");
  const vmsCustomBox = document.getElementById("box-vms-custom");
  if (brandCustomBox) brandCustomBox.style.display = brandSel === "Otro" ? "block" : "none";
  if (vmsCustomBox) vmsCustomBox.style.display = vmsSel === "otro" ? "block" : "none";

  // Si elige "Otro" en marca o VMS, activar sugerencia de búsqueda web automática
  const webChk = document.getElementById("chk-research-web");
  if (webChk && (brandSel === "Otro" || vmsSel === "otro")) {
    webChk.checked = true;
  }
  state.vmsResearch = null;
  syncStoragePrefsFromStep1();
}

async function triggerWebBrandResearch() {
  const brand = _getResolvedCameraBrand();
  const vms = _getResolvedVmsInfo();
  const statusEl = document.getElementById("web-research-status");
  const btn = document.getElementById("btn-web-research");
  if (!brand || brand === "Personalizada") {
    alert("Escribe el nombre de la marca de cámaras personalizada en el cuadro de texto antes de buscar en web.");
    document.getElementById("pref-camera-brand-custom")?.focus();
    return;
  }
  if (vms.key === "otro" && !vms.custom) {
    alert("Escribe el nombre de la plataforma VMS personalizada en el cuadro de texto.");
    document.getElementById("pref-vms-custom")?.focus();
    return;
  }

  if (btn) { btn.disabled = true; btn.textContent = "⏳ Buscando hojas técnicas..."; }
  if (statusEl) {
    statusEl.style.display = "block";
    statusEl.innerHTML = `🌐 Consultando en web fichas técnicas oficiales de <strong>${escapeHtml(brand)}</strong> y arquitectura <strong>${escapeHtml(vms.displayName)}</strong>...`;
  }

  try {
    const resp = await fetch(`${API_BASE}/api/cctv/research-brand`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        camera_brand: brand,
        vms_name: vms.displayName,
        custom_notes: `Proyecto ${state.projectMode === "expansion" ? "Ampliación" : "Planta Nueva"}`,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo investigar en web");

    state.vmsResearch = (data.vms_info && Object.keys(data.vms_info).length) ? data.vms_info : null;
    state.researchedSources = data.sources || [];
    await loadCameraModels();

    const modsHtml = (data.models || [])
      .map((m) => `<span style="display:inline-block;background:#E0F2FE;color:#0369A1;padding:2px 6px;border-radius:4px;margin:2px;font-weight:700;">${escapeHtml(m.model)} (${m.resolution_mp}MP)</span>`)
      .join("");
    const srcHtml = (data.sources || []).slice(0, 4)
      .map((s) => `<a href="${escapeHtml(s.url)}" target="_blank" rel="noopener" style="color:#0284C7;margin-right:8px;">↗ ${escapeHtml(s.title || s.url)}</a>`)
      .join("");
    if (statusEl) {
      statusEl.innerHTML = `
        <div><strong>✅ Modelos cargados al catálogo (${escapeHtml(brand)}):</strong></div>
        <div style="margin:3px 0;">${modsHtml}</div>
        <div style="color:#334155;">${escapeHtml(data.engineering_summary || "")}</div>
        ${srcHtml ? `<div style="margin-top:4px;font-size:10.5px;">Fuentes: ${srcHtml}</div>` : ""}
      `;
    }
  } catch (err) {
    if (statusEl) statusEl.innerHTML = `<span style="color:#DC2626;">⚠️ ${escapeHtml(err.message)}</span>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "🔎 Investigar Fichas Técnicas en Web"; }
  }
}

function setProjectMode(mode) {
  state.projectMode = mode;
  document.getElementById("btn-mode-new-plant").classList.toggle("active", mode === "new_plant");
  document.getElementById("btn-mode-expansion").classList.toggle("active", mode === "expansion");
  const hint = document.getElementById("mode-hint-box");
  const vmsSel = document.getElementById("pref-vms-mode");
  const storSel = document.getElementById("pref-storage-platform");

  if (mode === "expansion") {
    hint.innerHTML = "🔄 <strong>Ampliación sobre CCTV Existente:</strong> Respeta la plataforma VMS y marca instalada, permitiendo crecer discos existentes o aprovechar red actual.";
    if (vmsSel) vmsSel.value = "existing";
    if (storSel) storSel.value = "expand_disks";
  } else {
    hint.innerHTML = "🏭 <strong>Planta Nueva:</strong> Proponemos solución integral con la marca de cámaras y plataforma VMS elegida, servidor Dell PowerEdge / Streamvault y red PoE+ / fibra según distancias.";
    if (vmsSel) vmsSel.value = "new";
    if (storSel && (storSel.value === "expand_disks" || storSel.value === "none_existing")) {
      storSel.value = "auto_new";
    }
  }
  syncStoragePrefsFromStep1();
}

function syncStoragePrefsFromStep1() {
  const days = parseInt(document.getElementById("pref-retention-days")?.value || "30", 10) || 30;
  const fps = document.getElementById("pref-fps")?.value || "15";
  const recPct = document.getElementById("pref-rec-pct")?.value || "100";
  const raid = document.getElementById("pref-raid")?.value || "RAID 6";
  const vmsMode = document.getElementById("pref-vms-mode")?.value || "new";
  const storPref = document.getElementById("pref-storage-platform")?.value || "auto_new";
  const vms = _getResolvedVmsInfo();

  if (document.getElementById("stor-days")) document.getElementById("stor-days").value = days;
  if (document.getElementById("stor-fps")) document.getElementById("stor-fps").value = fps;
  if (document.getElementById("stor-rec-pct")) document.getElementById("stor-rec-pct").value = recPct;
  if (document.getElementById("stor-raid")) document.getElementById("stor-raid").value = raid;
  if (document.getElementById("stor-existing-vms")) document.getElementById("stor-existing-vms").checked = vmsMode === "existing";

  const vmsTitleEl = document.getElementById("stor-vms-title");
  const smaLabelEl = document.getElementById("stor-sma-label");
  if (vmsTitleEl) vmsTitleEl.textContent = vms.displayName;
  if (smaLabelEl) smaLabelEl.textContent = `Soporte / SMA ${vms.displayName} 1 Año`;

  const storModeEl = document.getElementById("stor-mode");
  const storPlatEl = document.getElementById("stor-platform");
  if (storModeEl && storPlatEl) {
    if (storPref === "expand_disks") { storModeEl.value = "expand_storage"; }
    else if (storPref === "none_existing") { storModeEl.value = "none_existing"; }
    else {
      storModeEl.value = "new_server";
      storPlatEl.value = storPref === "genetec_new" ? "genetec" : storPref === "dell_new" ? "dell" : "auto";
    }
  }
}

function syncCctvMetaToAppState(changedField = "") {
  appState.metadata.company = document.getElementById("cctv-company")?.value || "";
  appState.metadata.project = document.getElementById("cctv-project")?.value || "";
  appState.metadata.currency = document.getElementById("cctv-currency")?.value || "USD";
  appState.metadata.language = document.getElementById("cctv-language")?.value || "Español";
  if (changedField === "company" && window.MTnetProjects && window.MTnetProjects.isAutoReplaceableFolio(appState.metadata.quote_id, Boolean(appState.metadata._manualFolio))) {
    const rev = window.MTnetProjects.parseFolioRevision(appState.metadata.quote_id);
    appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company, rev.major, rev.minor);
  }
  if (!appState._manualAlias && window.MTnetProjects) {
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
  }
  populateFinancialUIFromAppState();
  recalculate(false);
}

async function loadCameraModels() {
  try {
    const resp = await fetch(`${API_BASE}/api/cctv/models`);
    const data = await resp.json();
    state.models = data.models || [];
    populateModelSelectors();
    renderCustomModelsMiniList();
  } catch (err) {
    console.error("Error cargando modelos:", err);
  }
}

function populateModelSelectors() {
  const opts = state.models
    .map((m) => `<option value="${escapeHtml(m.model)}">[${escapeHtml(m.brand)}] ${escapeHtml(m.model)} (${m.resolution_mp}MP · ${m.hfov_max_deg}°)</option>`)
    .join("");
  const el = document.getElementById("insp-model");
  if (el) {
    const prev = el.value;
    el.innerHTML = opts;
    if (prev) el.value = prev;
  }
}

function renderCustomModelsMiniList() {
  const box = document.getElementById("custom-models-mini-list");
  if (!box) return;
  const customs = state.models.filter((m) => m.is_custom);
  if (!customs.length) { box.innerHTML = `<div style="color:#64748B;">Sin modelos personalizados guardados.</div>`; return; }
  box.innerHTML = customs.map((m) => `
    <div style="display:flex;justify-content:space-between;align-items:center;padding:4px 6px;border-bottom:1px solid #F1F5F9;">
      <span><strong>${escapeHtml(m.brand)}</strong> · <code>${escapeHtml(m.model)}</code> (${m.resolution_mp}MP · ${m.hfov_min_deg}°–${m.hfov_max_deg}°)</span>
      <button type="button" onclick="deleteCustomModel('${escapeHtml(m.model)}')" style="color:#DC2626;background:none;border:none;cursor:pointer;">🗑️</button>
    </div>`).join("");
}

function _fillModelModalForm(spec) {
  if (!spec) return;
  const setVal = (id, v) => { const el = document.getElementById(id); if (el && v !== undefined && v !== null) el.value = v; };
  setVal("new-cam-model", spec.model || "");
  setVal("new-cam-brand", spec.brand || "Axis");
  setVal("new-cam-form", spec.form_factor || "dome");
  setVal("new-cam-fmin", spec.focal_min_mm ?? 2.8);
  setVal("new-cam-fmax", spec.focal_max_mm ?? 12.0);
  setVal("new-cam-hmin", spec.hfov_min_deg ?? 32);
  setVal("new-cam-hmax", spec.hfov_max_deg ?? 102);
  setVal("new-cam-ir", spec.ir_range_m ?? 40);
  setVal("new-cam-price", spec.list_price_usd ?? 650);
  setVal("new-cam-poe", spec.poe_watts ?? 12.95);
  setVal("new-cam-height", spec.default_height_m ?? 3.2);
  const resSel = document.getElementById("new-cam-res");
  if (resSel && spec.width_px) {
    const targetMp = Number(spec.resolution_mp || 4);
    let bestOpt = resSel.options[0].value, bestDiff = Infinity;
    for (const opt of resSel.options) {
      const mpVal = parseFloat(opt.value.split("|")[0]);
      if (Math.abs(mpVal - targetMp) < bestDiff) { bestDiff = Math.abs(mpVal - targetMp); bestOpt = opt.value; }
    }
    resSel.value = bestOpt;
  }
}

function openCustomModelModal(prefillSpec = null) {
  const statusEl = document.getElementById("modal-model-web-status");
  if (statusEl) statusEl.style.display = "none";
  if (prefillSpec) {
    _fillModelModalForm(prefillSpec);
  } else {
    const brandSel = _getResolvedCameraBrand();
    const bEl = document.getElementById("new-cam-brand");
    if (bEl && brandSel && brandSel !== "Personalizada") bEl.value = brandSel;
  }
  document.getElementById("modal-add-model").style.display = "flex";
}

function openEditSelectedModelModal() {
  const cam = state.cameras.find((c) => c.id === state.selectedCamId);
  const spec = cam ? _getModelSpec(cam.model) : null;
  openCustomModelModal(spec);
}

function closeCustomModelModal() { document.getElementById("modal-add-model").style.display = "none"; }

async function researchSingleModelOnline() {
  const model = document.getElementById("new-cam-model")?.value?.trim();
  const brand = document.getElementById("new-cam-brand")?.value?.trim() || "";
  const statusEl = document.getElementById("modal-model-web-status");
  const btn = document.getElementById("btn-research-single-model");
  if (!model) {
    alert("Escribe primero el Modelo / SKU exacto a buscar (ej. AXIS P3268-LVE).");
    document.getElementById("new-cam-model")?.focus();
    return;
  }
  if (btn) { btn.disabled = true; btn.textContent = "⏳ Buscando ficha..."; }
  if (statusEl) {
    statusEl.style.display = "block";
    statusEl.innerHTML = `🌐 Consultando ficha técnica en web para <strong>${escapeHtml(model)}</strong>...`;
  }
  try {
    const resp = await fetch(`${API_BASE}/api/cctv/research-model`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model, brand }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo consultar el modelo");
    const spec = data.model_spec;
    if (spec) _fillModelModalForm(spec);
    const srcs = (data.sources || []).slice(0, 3)
      .map((s) => `<a href="${escapeHtml(s.url)}" target="_blank" rel="noopener" style="color:#0369A1;margin-right:6px;">↗ ${escapeHtml(s.title || "Ficha")}</a>`)
      .join("");
    if (statusEl) {
      statusEl.innerHTML = `<strong>✅ ${escapeHtml(data.message || "Especificaciones cargadas.")}</strong> Revisa los valores y pulsa <strong>Guardar / Actualizar</strong>.${srcs ? `<div style="margin-top:3px;">Fuentes: ${srcs}</div>` : ""}`;
    }
  } catch (err) {
    if (statusEl) statusEl.innerHTML = `<span style="color:#DC2626;">⚠️ ${escapeHtml(err.message)}</span>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "🔎 Buscar Ficha en Web (SKU)"; }
  }
}

async function saveNewCameraModel() {
  const model = document.getElementById("new-cam-model").value.trim();
  const brand = document.getElementById("new-cam-brand").value.trim() || "Custom";
  const form = document.getElementById("new-cam-form").value;
  const resParts = document.getElementById("new-cam-res").value.split("|");
  const fmin = parseFloat(document.getElementById("new-cam-fmin").value) || 2.8;
  const fmax = parseFloat(document.getElementById("new-cam-fmax").value) || fmin;
  const hmin = parseFloat(document.getElementById("new-cam-hmin")?.value || "0") || undefined;
  const hmax = parseFloat(document.getElementById("new-cam-hmax")?.value || "0") || undefined;
  const ir = parseFloat(document.getElementById("new-cam-ir").value) || 35;
  const price = parseFloat(document.getElementById("new-cam-price").value) || 0;
  const poe = parseFloat(document.getElementById("new-cam-poe")?.value || "12.95") || 12.95;
  const defH = parseFloat(document.getElementById("new-cam-height")?.value || "3.2") || 3.2;
  if (!model) { alert("Ingresa el modelo o SKU."); return; }

  const resp = await fetch(`${API_BASE}/api/cctv/models`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      model, brand, form_factor: form,
      resolution_mp: parseFloat(resParts[0]), width_px: parseInt(resParts[1], 10), height_px: parseInt(resParts[2], 10),
      focal_min_mm: fmin, focal_max_mm: fmax, hfov_min_deg: hmin, hfov_max_deg: hmax,
      ir_range_m: ir, poe_watts: poe, default_height_m: defH, list_price_usd: price,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.detail || "No se pudo guardar."); return; }
  await loadCameraModels();
  const updated = data.model;
  // Sincronizar cámaras en el plano que usen este SKU (o la seleccionada)
  for (const c of state.cameras) {
    if (c.model.toUpperCase() === updated.model.toUpperCase()) {
      if (updated.form_factor === "fisheye") c.hfov_deg = 360;
      else c.hfov_deg = Math.max(updated.hfov_min_deg, Math.min(updated.hfov_max_deg, c.hfov_deg));
    }
  }
  renderCctvInspector();
  renderCameraListSidebar();
  drawCctvCanvas();
  alert(`✅ Modelo ${updated.model} guardado/actualizado en catálogo y plano.`);
}

async function deleteCustomModel(modelName) {
  await fetch(`${API_BASE}/api/cctv/models/${encodeURIComponent(modelName)}`, { method: "DELETE" });
  await loadCameraModels();
}

// ---------------------------------------------------------------------------
// Plano / Croquis Escaneado y Escala
// ---------------------------------------------------------------------------
function setCctvSurveyMode(mode) {
  state.surveyMode = mode;
  document.getElementById("cctv-btn-plan").classList.toggle("active", mode === "plan");
  document.getElementById("cctv-btn-manual").classList.toggle("active", mode === "manual");
  document.getElementById("cctv-panel-plan").style.display = mode === "plan" ? "block" : "none";
  document.getElementById("cctv-panel-manual").style.display = mode === "manual" ? "block" : "none";
  updateCctvScaleBadge();
}

function applyCctvManualDims() {
  const w = parseFloat(document.getElementById("cctv-manual-w").value) || 40;
  const l = parseFloat(document.getElementById("cctv-manual-l").value) || 25;
  const canvas = document.getElementById("cctv-canvas");
  state.manualWidthM = w;
  state.manualLengthM = l;
  state.scalePxPerMeter = Math.min((canvas.width - 80) / Math.max(2, w), (canvas.height - 80) / Math.max(2, l));
  state.scaleCalibrated = true;
  state.planImage = null;
  state.planBase64 = null;
  updateCctvScaleBadge();
  drawCctvCanvas();
  alert(`✅ Escala manual fijada: ${w}m × ${l}m (${state.scalePxPerMeter.toFixed(1)} px/m).`);
}

async function handleCctvPlanUpload(event, pageIndex = 0) {
  const file = event?.target?.files?.[0] || window._cctvLastPlanFile;
  if (!file) return;
  window._cctvLastPlanFile = file;
  if (event && event.target) event.target.value = "";
  const statusEl = document.getElementById("cctv-plan-status");
  if (statusEl) {
    statusEl.textContent = `⏳ Procesando ${file.name}...`;
    statusEl.style.color = "#0369A1";
  }

  const fd = new FormData();
  fd.append("file", file);
  fd.append("page_index", String(pageIndex));

  try {
    const resp = await fetch(`${API_BASE}/api/scs/render-plan`, { method: "POST", body: fd });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || "No se pudo cargar el plano");
    const imgUrl = data.image_data_url || data.image_base64;
    if (!imgUrl) throw new Error("El servidor no devolvió la imagen renderizada del plano.");
    state.planFilename = file.name;
    state.planBase64 = imgUrl;
    const img = new Image();
    img.onload = () => {
      state.planImage = img;
      state.scaleCalibrated = false;
      updateCctvScaleBadge();
      drawCctvCanvas();
    };
    img.onerror = () => {
      if (statusEl) {
        statusEl.textContent = "❌ Error renderizando la imagen del plano en el lienzo.";
        statusEl.style.color = "#DC2626";
      }
    };
    img.src = imgUrl;

    const totalPages = data.page_count || data.total_pages || 1;
    const pageSel = document.getElementById("cctv-pdf-page");
    if (pageSel) {
      if (totalPages > 1) {
        pageSel.style.display = "inline-block";
        pageSel.innerHTML = "";
        for (let i = 0; i < totalPages; i++) {
          const opt = document.createElement("option");
          opt.value = i;
          opt.textContent = `Pág ${i + 1} de ${totalPages}`;
          if (i === (data.page_index ?? pageIndex)) opt.selected = true;
          pageSel.appendChild(opt);
        }
      } else {
        pageSel.style.display = "none";
      }
    }
    if (statusEl) {
      statusEl.textContent = `✅ Cargado: ${file.name}. Pasa al Paso 2 para calibrar 2 puntos y marcar las áreas.`;
      statusEl.style.color = "#059669";
    }
  } catch (err) {
    if (statusEl) {
      statusEl.textContent = `❌ Error: ${err.message}`;
      statusEl.style.color = "#DC2626";
    }
  }
}

function changeCctvPdfPage(val) { handleCctvPlanUpload(null, parseInt(val, 10) || 0); }

function updateCctvScaleBadge() {
  const b = document.getElementById("cctv-scale-badge");
  if (!b) return;
  if (state.scaleCalibrated) {
    b.className = "badge-ok";
    b.textContent = `Escala: ${state.scalePxPerMeter.toFixed(1)} px/m`;
  } else {
    b.className = "badge-warn";
    b.textContent = "Sin calibrar";
  }
}

// ---------------------------------------------------------------------------
// Auto-Ingeniería desde Zonas Marcadas
// ---------------------------------------------------------------------------
async function runAutoEngineering() {
  if (!state.zones.length) {
    alert("Primero marca al menos un área en el plano con la herramienta '📐 Marcar Área a Cubrir'.");
    setCctvTool("zone");
    return;
  }
  if (!state.scaleCalibrated && state.surveyMode !== "manual") {
    alert("Antes de calcular la ingeniería, calibra la escala del plano marcando 2 puntos con '📏 Calibrar Escala (2 pts)' (o fija medidas en Área Manual).");
    setCctvTool("calibrate");
    return;
  }

  syncStoragePrefsFromStep1();
  const resolvedBrand = _getResolvedCameraBrand();
  const vms = _getResolvedVmsInfo();
  const verifyFirst = Boolean(document.getElementById("cctv-verify-before-design")?.checked);
  const noteEl = document.getElementById("cctv-engineering-note");
  if (verifyFirst) {
    if (noteEl) {
      noteEl.style.display = "block";
      noteEl.innerHTML = `🔍 Verificando hojas técnicas vigentes de <strong>${escapeHtml(resolvedBrand)}</strong> antes de diseñar...`;
    }
    await runCctvDatasheetCheck(false, true);
  }
  const researchWeb = Boolean(document.getElementById("chk-research-web")?.checked);
  const payload = {
    project_mode: state.projectMode,
    camera_brand_pref: resolvedBrand,
    vms_platform: vms.key,
    vms_custom_name: vms.custom,
    research_web: researchWeb,
    scale_calibrated: state.scaleCalibrated,
    scale_px_per_meter: state.scalePxPerMeter,
    survey_mode: state.surveyMode,
    zones: state.zones,
    walls: state.walls,
    idfs: state.idfs,
    traced_routes: state.routes,
    storage_config: _collectStorageConfig(),
  };

  if (noteEl && (researchWeb || document.getElementById("pref-camera-brand")?.value === "Otro")) {
    noteEl.style.display = "block";
    noteEl.innerHTML = `⏳ Analizando zonas e investigando hojas técnicas de <strong>${escapeHtml(resolvedBrand)}</strong> / <strong>${escapeHtml(vms.displayName)}</strong>...`;
  }

  try {
    const resp = await fetch(`${API_BASE}/api/cctv/auto-design`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) {
      alert(data.detail || "No se pudo ejecutar la ingeniería automática.");
      return;
    }

    state.cameras = data.recommended_cameras || [];
    state.selectedCamId = state.cameras[0]?.id || null;
    state.lastDesign = data;
    if (data.vms_research && Object.keys(data.vms_research).length) {
      state.vmsResearch = data.vms_research;
    }
    if (Array.isArray(data.researched_sources) && data.researched_sources.length) {
      state.researchedSources = data.researched_sources;
    }

    // Recargar modelos por si se agregaron desde búsqueda web
    await loadCameraModels();

    if (noteEl && data.engineering_notes?.length) {
      const srcs = (data.researched_sources || []).slice(0, 3)
        .map((s) => `<a href="${escapeHtml(s.url)}" target="_blank" rel="noopener" style="color:#0369A1;margin-left:6px;">↗ ${escapeHtml(s.title || "Ficha")}</a>`)
        .join("");
      noteEl.style.display = "block";
      noteEl.innerHTML = `<strong>✅ Dictamen MTnet (${escapeHtml(vms.displayName)}):</strong> ${escapeHtml(data.engineering_notes.join(" "))}${srcs ? `<div style="margin-top:4px;">🌐 Fuentes web: ${srcs}</div>` : ""}`;
    }

    _syncBomToAppState(data);
    renderCameraListSidebar();
    renderCctvInspector();
    drawCctvCanvas();
    runCctvMultiAgentReview(false, true);
  } catch (err) {
    alert(`Error en auto-ingeniería: ${err.message}`);
  }
}

function _syncBomToAppState(data) {
  renderStorageKpis(data.summary || {});
  state.officialLinks = Array.isArray(data.official_links) ? data.official_links : [];
  renderCctvOfficialLinks(state.officialLinks);
  appState.items = (data.bom_items || []).map((it, idx) => ({
    section: 1,
    code: it.code || `1.${idx + 1}`,
    vendor: it.vendor || "Genetec",
    description: it.description || it.part_number,
    part_number: it.part_number || "",
    qty: Number(it.qty || 1),
    unit: it.unit || "pza",
    cost_type: it.cost_type || "Material",
    base_cost_usd: Number(it.base_cost_usd ?? (it.unit_currency === "MXN" ? 0 : it.unit_cost || 0)),
    base_cost_mxn: Number(it.base_cost_mxn ?? (it.unit_currency === "MXN" ? it.unit_cost || 0 : 0)),
    sub_costs_usd: it.sub_costs_usd || [],
    sub_costs_mxn: it.sub_costs_mxn || [],
    gp_var: Number(it.gp_var || 0),
    cost_var: Number(it.cost_var || 0),
    list_price: it.list_price,
    discount_pct: it.discount_pct,
    discount_status: it.discount_status,
    price_list_source: it.price_list_source,
    trace: it.trace || "",
  }));
  populateFinancialUIFromAppState();
  recalculate(false);
}

// ---------------------------------------------------------------------------
// Óptica DORI y Raycasting
// ---------------------------------------------------------------------------
function computeDoriMetersClient(spec, hfovDeg, mountHeightM) {
  if (!spec) return { id: 5, rec: 10, obs: 20, det: 40, ir: 30 };
  const effDeg = hfovDeg >= 350 ? 110 : Math.max(2, Math.min(175, hfovDeg));
  const tanHalf = Math.tan((effDeg * Math.PI) / 360);
  const dh = Math.max(0, (mountHeightM || 3.2) - 1.6);
  const distFor = (ppm) => {
    if (tanHalf <= 0) return 0;
    const slant = (spec.width_px || 1920) / (2 * ppm * tanHalf);
    if (slant <= dh) return 0;
    return Math.min(260, Math.sqrt(Math.max(0, slant * slant - dh * dh)));
  };
  return { id: distFor(250), rec: distFor(125), obs: distFor(62), det: distFor(25), ir: Number(spec.ir_range_m || 35) };
}

function _raySegmentIntersect(ox, oy, dx, dy, x1, y1, x2, y2) {
  const rx = x2 - x1, ry = y2 - y1;
  const denom = dx * ry - dy * rx;
  if (Math.abs(denom) < 1e-9) return null;
  const qpx = x1 - ox, qpy = y1 - oy;
  const t = (qpx * ry - qpy * rx) / denom;
  const u = (qpx * dy - qpy * dx) / denom;
  return t > 0.001 && u >= 0 && u <= 1 ? t : null;
}

function _castRayDist(ox, oy, angleRad, maxDistPx) {
  const dx = Math.cos(angleRad), dy = Math.sin(angleRad);
  let best = maxDistPx;
  for (const w of state.walls) {
    const t = _raySegmentIntersect(ox, oy, dx, dy, w.x1, w.y1, w.x2, w.y2);
    if (t !== null && t < best) best = t;
  }
  return best;
}

function _nearestIdfForCam(cam) {
  if (!state.idfs.length) return null;
  let best = state.idfs[0], bestD = Infinity;
  for (const idf of state.idfs) {
    const d = Math.hypot(cam.x - idf.x, cam.y - idf.y);
    if (d < bestD) { bestD = d; best = idf; }
  }
  const dxM = Math.abs(cam.x - best.x) / state.scalePxPerMeter;
  const dyM = Math.abs(cam.y - best.y) / state.scalePxPerMeter;
  return { idf: best, distM: Math.round(((dxM + dyM) * 1.15 + 6) * 10) / 10 };
}

// ---------------------------------------------------------------------------
// Canvas Interactivo
// ---------------------------------------------------------------------------
function _pickManualCameraSpec() {
  const brandPref = _getResolvedCameraBrand().toLowerCase();
  let roleChoice = document.getElementById("manual-cam-role")?.value || "follow_zone";
  if (roleChoice === "follow_zone") {
    const zt = document.getElementById("zone-type-select")?.value || "open_area";
    roleChoice = zt === "perimeter" ? "perimeter_bullet" : zt === "open_area" ? "open_dome" : zt;
  }
  const ffMap = {
    access_id: "dome",
    corridor: "dome",
    open_dome: "dome",
    lpr: "bullet",
    perimeter_bullet: "bullet",
    fisheye: "fisheye",
    yard_ptz: "ptz",
  };
  const desiredFf = ffMap[roleChoice] || "dome";
  const brandMods = state.models.filter((m) => String(m.brand || "").toLowerCase().includes(brandPref));
  const pool = brandMods.length ? brandMods : state.models;
  if (!pool.length) return { spec: null, role: roleChoice };

  const ffMatches = pool.filter((m) => String(m.form_factor || "").toLowerCase() === desiredFf);
  if (ffMatches.length) {
    if (roleChoice === "lpr") {
      return {
        spec: [...ffMatches].sort((a, b) => Number(b.resolution_mp || 0) - Number(a.resolution_mp || 0))[0],
        role: roleChoice,
      };
    }
    if (roleChoice === "perimeter_bullet") {
      return {
        spec: [...ffMatches].sort((a, b) => Number(b.ir_range_m || 0) - Number(a.ir_range_m || 0))[0],
        role: roleChoice,
      };
    }
    return { spec: ffMatches[0], role: roleChoice };
  }
  const globalMatch = state.models.find((m) => String(m.form_factor || "").toLowerCase() === desiredFf);
  return { spec: globalMatch || pool[0], role: roleChoice };
}

function _segmentsCrossClient(ax, ay, bx, by, cx, cy, dx, dy) {
  const ccw = (p1x, p1y, p2x, p2y, p3x, p3y) => (p3y - p1y) * (p2x - p1x) - (p2y - p1y) * (p3x - p1x);
  return ccw(ax, ay, cx, cy, dx, dy) * ccw(bx, by, cx, cy, dx, dy) < 0 &&
         ccw(ax, ay, bx, by, cx, cy) * ccw(ax, ay, bx, by, dx, dy) < 0;
}

function setCctvTool(tool) {
  state.tool = tool;
  state.wallStart = null; state.wallPreview = null;
  state.routeStart = null; state.routePreview = null;
  state.calibStart = null; state.calibPreview = null;
  state.aimDragStart = null;
  state.zoneDragStart = null;
  ["zone", "wall", "idf", "route", "calibrate", "select", "aim", "camera"].forEach((t) => {
    const btn = document.getElementById(`tool-${t}`);
    if (btn) btn.classList.toggle("active", t === tool);
  });
  const wrapRoute = document.getElementById("wrap-route-type");
  const wrapCam = document.getElementById("wrap-manual-cam-role");
  if (wrapRoute) wrapRoute.style.display = tool === "route" ? "inline-flex" : "none";
  if (wrapCam) wrapCam.style.display = tool === "route" ? "none" : "inline-flex";

  const hints = {
    zone: "📐 Arrastra un rectángulo sobre cada área que quieres vigilar y luego presiona <strong>🧠 Diseñar Ingeniería Automática</strong>.",
    wall: "🧱 Clic Punto 1 → Clic Punto 2 para trazar muros/obstáculos y detectar zonas ciegas detrás de pared.",
    idf: "🔌 Ubica tu MDF/IDF en el plano para calcular metros exactos de UTP o Fibra Óptica.",
    route: "🛤️ Trazado manual: clic Punto 1 → clic Punto 2 para cerrar cada tramo de <strong>Escalerilla</strong> o <strong>Tubería Conduit</strong> (<kbd>Esc</kbd> cancela).",
    calibrate: "📏 Haz clic en 2 puntos con distancia conocida en el plano e indica los metros reales.",
    select: "👆 Haz clic en cualquier cámara, IDF, muro, ruta o área para seleccionarlo, arrastrarlo o borrarlo (<kbd>Supr</kbd> o 🗑️). Rueda = Zoom, Shift+Arrastrar = Mover plano.",
    aim: "🎯 Selecciona una cámara y arrastra un cuadro para re-centrarla y ajustar su lente varifocal.",
    camera: "📷 Selecciona arriba en <strong>Tipo Manual</strong> (Domo / LPR / Fisheye 360° / PTZ) y haz clic en el plano para colocarla.",
  };
  const el = document.getElementById("cctv-hint-text");
  if (el) el.innerHTML = hints[tool] || "";
}

function zoomCctvCanvas(factor, screenX = null, screenY = null) {
  const canvas = document.getElementById("cctv-canvas");
  const cx = screenX !== null ? screenX : canvas.width / 2;
  const cy = screenY !== null ? screenY : canvas.height / 2;
  const wx = (cx - state.panX) / state.zoom;
  const wy = (cy - state.panY) / state.zoom;
  const nz = Math.max(0.35, Math.min(6.0, state.zoom * factor));
  state.zoom = nz;
  state.panX = cx - wx * nz;
  state.panY = cy - wy * nz;
  drawCctvCanvas();
}

function resetCctvZoom() { state.zoom = 1.0; state.panX = 0; state.panY = 0; drawCctvCanvas(); }

function _toScreen(e) {
  const canvas = document.getElementById("cctv-canvas");
  const rect = canvas.getBoundingClientRect();
  return { sx: ((e.clientX - rect.left) * canvas.width) / rect.width, sy: ((e.clientY - rect.top) * canvas.height) / rect.height };
}
function _toWorld(e) { const { sx, sy } = _toScreen(e); return { x: (sx - state.panX) / state.zoom, y: (sy - state.panY) / state.zoom, sx, sy }; }
function _hitCamera(wx, wy) {
  const r = 14 / state.zoom;
  for (let i = state.cameras.length - 1; i >= 0; i--) if (Math.hypot(wx - state.cameras[i].x, wy - state.cameras[i].y) <= r) return state.cameras[i];
  return null;
}
function _hitRotateHandle(wx, wy) {
  if (!state.selectedCamId) return null;
  const cam = state.cameras.find((c) => c.id === state.selectedCamId);
  if (!cam) return null;
  const spec = _getModelSpec(cam.model);
  if (spec?.form_factor === "fisheye" || cam.hfov_deg >= 350) return null;
  const dist = 34 / state.zoom;
  const rad = (cam.pan_deg * Math.PI) / 180;
  const hx = cam.x + Math.cos(rad) * dist;
  const hy = cam.y + Math.sin(rad) * dist;
  return Math.hypot(wx - hx, wy - hy) <= (12 / state.zoom) ? cam : null;
}
function _hitIdf(wx, wy) {
  const r = 16 / state.zoom;
  for (let i = state.idfs.length - 1; i >= 0; i--) if (Math.hypot(wx - state.idfs[i].x, wy - state.idfs[i].y) <= r) return state.idfs[i];
  return null;
}
function _distPtToSeg(px, py, x1, y1, x2, y2) {
  const l2 = (x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1);
  if (l2 === 0) return Math.hypot(px - x1, py - y1);
  const t = Math.max(0, Math.min(1, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / l2));
  return Math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1)));
}
function _hitWall(wx, wy) {
  const tol = 10 / state.zoom;
  for (let i = state.walls.length - 1; i >= 0; i--) {
    const w = state.walls[i];
    if (_distPtToSeg(wx, wy, w.x1, w.y1, w.x2, w.y2) <= tol) return w;
  }
  return null;
}
function _hitRoute(wx, wy) {
  const tol = 10 / state.zoom;
  for (let i = state.routes.length - 1; i >= 0; i--) {
    const rt = state.routes[i];
    if (_distPtToSeg(wx, wy, rt.x1, rt.y1, rt.x2, rt.y2) <= tol) return rt;
  }
  return null;
}
function _hitZone(wx, wy) {
  for (let i = state.zones.length - 1; i >= 0; i--) {
    const z = state.zones[i];
    if (wx >= z.x && wx <= z.x + z.w && wy >= z.y && wy <= z.y + z.h) return z;
  }
  return null;
}
function _setCctvSelected(kind, id) {
  state.selectedItem = kind && id ? { kind, id } : null;
  state.selectedCamId = kind === "camera" ? id : null;
}

function initCctvCanvasEvents() {
  const canvas = document.getElementById("cctv-canvas");
  if (!canvas) return;

  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    const { sx, sy } = _toScreen(e);
    zoomCctvCanvas(e.deltaY < 0 ? 1.12 : 1 / 1.12, sx, sy);
  }, { passive: false });

  canvas.addEventListener("mousedown", (e) => {
    const pt = _toWorld(e);
    if (e.button === 1 || (e.button === 0 && e.shiftKey)) {
      state.isPanning = true;
      state.panStart = { sx: pt.sx - state.panX, sy: pt.sy - state.panY };
      return;
    }

    if (state.tool === "zone") {
      state.zoneDragStart = { x: pt.x, y: pt.y };
      state.zoneDragEnd = { x: pt.x, y: pt.y };
    } else if (state.tool === "select") {
      const hitRot = _hitRotateHandle(pt.x, pt.y);
      if (hitRot) {
        state.rotatingCamId = hitRot.id;
      } else {
        const hitCam = _hitCamera(pt.x, pt.y);
        if (hitCam) {
          _setCctvSelected("camera", hitCam.id);
          state.draggingCamId = hitCam.id;
        } else {
          const hitIdf = _hitIdf(pt.x, pt.y);
          if (hitIdf) {
            _setCctvSelected("idf", hitIdf.id);
            state.draggingIdfId = hitIdf.id;
          } else {
            const hitWall = _hitWall(pt.x, pt.y);
            if (hitWall) {
              _setCctvSelected("wall", hitWall.id);
            } else {
              const hitRoute = _hitRoute(pt.x, pt.y);
              if (hitRoute) {
                _setCctvSelected("route", hitRoute.id);
              } else {
                const hitZone = _hitZone(pt.x, pt.y);
                if (hitZone) {
                  _setCctvSelected("zone", hitZone.id);
                  state.draggingZoneId = hitZone.id;
                  state.draggingZoneOffset = { dx: pt.x - hitZone.x, dy: pt.y - hitZone.y };
                } else {
                  _setCctvSelected(null, null);
                }
              }
            }
          }
        }
      }
      renderCctvInspector();
      renderCameraListSidebar();
      renderZoneListSidebar();
      renderRouteListSidebar();
      drawCctvCanvas();
    } else if (state.tool === "camera") {
      const picked = _pickManualCameraSpec();
      const spec = picked.spec;
      if (!spec) return;
      const nextNum = state.cameras.length + 1;
      const isFisheye = spec.form_factor === "fisheye";
      const initFov = isFisheye
        ? 360
        : (picked.role === "lpr" ? Number(spec.hfov_min_deg || 45) : Number(spec.hfov_max_deg || 95));
      const cam = {
        id: `CAM_${Date.now()}_${nextNum}`,
        label: `CAM-${String(nextNum).padStart(2, "0")}`,
        model: spec.model,
        x: pt.x, y: pt.y, pan_deg: 0,
        hfov_deg: initFov,
        height_m: Number(spec.default_height_m || (spec.form_factor === "ptz" ? 6.0 : 3.2)),
        link_type: state.projectMode === "expansion" ? "existing_network" : "utp",
        rationale: `Manual (${spec.form_factor.toUpperCase()} · ${picked.role})`,
      };
      state.cameras.push(cam);
      _setCctvSelected("camera", cam.id);
      renderCctvInspector();
      renderCameraListSidebar();
      drawCctvCanvas();
    } else if (state.tool === "route") {
      if (!state.routeStart) {
        state.routeStart = { x: pt.x, y: pt.y };
        state.routePreview = { x: pt.x, y: pt.y };
      } else {
        if (Math.hypot(pt.x - state.routeStart.x, pt.y - state.routeStart.y) > 4) {
          const rType = document.getElementById("route-type-select")?.value || "tray";
          const rtId = `RT_${Date.now()}_${state.routes.length + 1}`;
          state.routes.push({
            id: rtId,
            route_type: rType,
            x1: state.routeStart.x, y1: state.routeStart.y,
            x2: pt.x, y2: pt.y,
          });
          _setCctvSelected("route", rtId);
          renderRouteListSidebar();
          renderCctvInspector();
        }
        state.routeStart = null;
        state.routePreview = null;
        drawCctvCanvas();
      }
    } else if (state.tool === "idf") {
      const idx = state.idfs.length + 1;
      const idfId = `IDF_${Date.now()}_${idx}`;
      state.idfs.push({ id: idfId, label: idx === 1 ? "MDF-01" : `IDF-${String(idx - 1).padStart(2, "0")}`, x: pt.x, y: pt.y });
      _setCctvSelected("idf", idfId);
      renderCameraListSidebar();
      renderCctvInspector();
      drawCctvCanvas();
    } else if (state.tool === "aim") {
      if (!state.selectedCamId && state.cameras.length > 0) _setCctvSelected("camera", state.cameras[state.cameras.length - 1].id);
      if (!state.selectedCamId) { alert("Primero diseña o selecciona una cámara."); return; }
      state.aimDragStart = { x: pt.x, y: pt.y };
      state.aimDragEnd = { x: pt.x, y: pt.y };
    } else if (state.tool === "wall") {
      if (!state.wallStart) { state.wallStart = { x: pt.x, y: pt.y }; state.wallPreview = { x: pt.x, y: pt.y }; }
      else {
        if (Math.hypot(pt.x - state.wallStart.x, pt.y - state.wallStart.y) > 4) {
          const wId = `W_${Date.now()}`;
          state.walls.push({ id: wId, x1: state.wallStart.x, y1: state.wallStart.y, x2: pt.x, y2: pt.y });
          _setCctvSelected("wall", wId);
          renderCctvInspector();
        }
        state.wallStart = null; state.wallPreview = null; drawCctvCanvas();
      }
    } else if (state.tool === "calibrate") {
      if (!state.calibStart) { state.calibStart = { x: pt.x, y: pt.y }; state.calibPreview = { x: pt.x, y: pt.y }; }
      else {
        const pxDist = Math.hypot(pt.x - state.calibStart.x, pt.y - state.calibStart.y);
        state.calibStart = null; state.calibPreview = null;
        if (pxDist > 5) {
          const meters = parseFloat(prompt("Distancia real entre los 2 puntos marcados (en metros):", "10"));
          if (meters > 0) {
            state.scalePxPerMeter = pxDist / meters;
            state.scaleCalibrated = true;
            updateCctvScaleBadge();
            setCctvTool("zone");
            drawCctvCanvas();
          }
        }
      }
    }
  });

  canvas.addEventListener("mousemove", (e) => {
    const pt = _toWorld(e);
    if (state.isPanning && state.panStart) { state.panX = pt.sx - state.panStart.sx; state.panY = pt.sy - state.panStart.sy; drawCctvCanvas(); return; }
    if (state.rotatingCamId) {
      const cam = state.cameras.find((c) => c.id === state.rotatingCamId);
      if (cam) {
        let deg = (Math.atan2(pt.y - cam.y, pt.x - cam.x) * 180) / Math.PI;
        if (deg < 0) deg += 360;
        cam.pan_deg = Math.round(deg) % 360;
        renderCctvInspector();
        drawCctvCanvas();
      }
      return;
    }
    if (state.draggingCamId) {
      const cam = state.cameras.find((c) => c.id === state.draggingCamId);
      if (cam) { cam.x = pt.x; cam.y = pt.y; drawCctvCanvas(); }
      return;
    }
    if (state.draggingIdfId) {
      const idf = state.idfs.find((i) => i.id === state.draggingIdfId);
      if (idf) { idf.x = pt.x; idf.y = pt.y; drawCctvCanvas(); }
      return;
    }
    if (state.draggingZoneId && state.draggingZoneOffset) {
      const zn = state.zones.find((z) => z.id === state.draggingZoneId);
      if (zn) { zn.x = pt.x - state.draggingZoneOffset.dx; zn.y = pt.y - state.draggingZoneOffset.dy; drawCctvCanvas(); }
      return;
    }
    if (state.tool === "zone" && state.zoneDragStart) { state.zoneDragEnd = { x: pt.x, y: pt.y }; drawCctvCanvas(); }
    else if (state.tool === "aim" && state.aimDragStart) { state.aimDragEnd = { x: pt.x, y: pt.y }; drawCctvCanvas(); }
    else if (state.tool === "wall" && state.wallStart) { state.wallPreview = { x: pt.x, y: pt.y }; drawCctvCanvas(); }
    else if (state.tool === "route" && state.routeStart) { state.routePreview = { x: pt.x, y: pt.y }; drawCctvCanvas(); }
    else if (state.tool === "calibrate" && state.calibStart) { state.calibPreview = { x: pt.x, y: pt.y }; drawCctvCanvas(); }
  });

  window.addEventListener("mouseup", () => {
    state.isPanning = false;
    state.draggingCamId = null;
    state.rotatingCamId = null;
    state.draggingIdfId = null;
    state.draggingZoneId = null;
    state.draggingZoneOffset = null;

    if (state.tool === "zone" && state.zoneDragStart && state.zoneDragEnd) {
      const x = Math.min(state.zoneDragStart.x, state.zoneDragEnd.x);
      const y = Math.min(state.zoneDragStart.y, state.zoneDragEnd.y);
      const w = Math.abs(state.zoneDragEnd.x - state.zoneDragStart.x);
      const h = Math.abs(state.zoneDragEnd.y - state.zoneDragStart.y);
      state.zoneDragStart = null;
      state.zoneDragEnd = null;
      if (w > 18 && h > 18) {
        const zType = document.getElementById("zone-type-select")?.value || "open_area";
        const zMeta = ZONE_META[zType] || ZONE_META.open_area;
        const countType = state.zones.filter((z) => z.zone_type === zType).length + 1;
        const zId = `Z_${Date.now()}_${state.zones.length + 1}`;
        state.zones.push({
          id: zId,
          label: `${zMeta.name} ${countType}`,
          zone_type: zType,
          x, y, w, h,
          has_power: document.getElementById("zone-has-power")?.checked ?? true,
          has_duct: document.getElementById("zone-has-duct")?.checked ?? true,
        });
        _setCctvSelected("zone", zId);
        renderZoneListSidebar();
        renderCctvInspector();
        const hintEl = document.getElementById("cctv-hint-text");
        if (hintEl) {
          hintEl.innerHTML = `✅ Área <strong>${escapeHtml(zMeta.name)} ${countType}</strong> agregada. Marca otra área o presiona <strong>🧠 Diseñar Ingeniería Automática</strong> para sembrar las cámaras.`;
        }
      }
      drawCctvCanvas();
      return;
    }

    if (state.tool === "aim" && state.aimDragStart && state.aimDragEnd) {
      const cam = state.cameras.find((c) => c.id === state.selectedCamId);
      if (cam) {
        const x1 = Math.min(state.aimDragStart.x, state.aimDragEnd.x);
        const x2 = Math.max(state.aimDragStart.x, state.aimDragEnd.x);
        const y1 = Math.min(state.aimDragStart.y, state.aimDragEnd.y);
        const y2 = Math.max(state.aimDragStart.y, state.aimDragEnd.y);
        const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2;
        let deg = (Math.atan2(cy - cam.y, cx - cam.x) * 180) / Math.PI;
        if (deg < 0) deg += 360;
        cam.pan_deg = Math.round(deg);

        const spec = _getModelSpec(cam.model);
        if (spec && spec.hfov_min_deg < spec.hfov_max_deg && (x2 - x1 > 14 || y2 - y1 > 14)) {
          const corners = [{ x: x1, y: y1 }, { x: x2, y: y1 }, { x: x2, y: y2 }, { x: x1, y: y2 }];
          const centerRad = (cam.pan_deg * Math.PI) / 180;
          let maxRel = 0;
          for (const cr of corners) {
            let diff = Math.atan2(cr.y - cam.y, cr.x - cam.x) - centerRad;
            while (diff > Math.PI) diff -= 2 * Math.PI;
            while (diff < -Math.PI) diff += 2 * Math.PI;
            maxRel = Math.max(maxRel, absDiff(diff));
          }
          const desiredFov = (maxRel * 2 * 180) / Math.PI + 6;
          cam.hfov_deg = Math.round(Math.max(spec.hfov_min_deg, Math.min(spec.hfov_max_deg, desiredFov)) * 2) / 2;
        }
        renderCctvInspector();
      }
      state.aimDragStart = null; state.aimDragEnd = null; drawCctvCanvas();
    }
  });
}

function absDiff(v) { return Math.abs(v); }

function drawCctvCanvas() {
  const canvas = document.getElementById("cctv-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  ctx.save();
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#0F172A";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.translate(state.panX, state.panY);
  ctx.scale(state.zoom, state.zoom);

  if (state.planImage) {
    const sf = Math.min(canvas.width / state.planImage.width, canvas.height / state.planImage.height);
    const dw = state.planImage.width * sf, dh = state.planImage.height * sf;
    ctx.drawImage(state.planImage, (canvas.width - dw) / 2, (canvas.height - dh) / 2, dw, dh);
  } else {
    const step = state.scalePxPerMeter * 2;
    ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
    ctx.lineWidth = 1 / state.zoom;
    for (let x = 0; x <= canvas.width; x += step) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, canvas.height); ctx.stroke(); }
    for (let y = 0; y <= canvas.height; y += step) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke(); }
  }

  const showZones = document.getElementById("layer-zones")?.checked ?? true;
  const showDori = document.getElementById("layer-dori")?.checked ?? true;
  const showIr = document.getElementById("layer-ir")?.checked ?? true;
  const showLinks = document.getElementById("layer-links")?.checked ?? true;

  // Áreas marcadas a cubrir
  if (showZones) {
    for (const z of state.zones) {
      const zm = ZONE_META[z.zone_type] || ZONE_META.open_area;
      const isSelZ = state.selectedItem?.kind === "zone" && state.selectedItem?.id === z.id;
      ctx.save();
      ctx.fillStyle = zm.color;
      ctx.strokeStyle = isSelZ ? "#FACC15" : zm.border;
      ctx.lineWidth = (isSelZ ? 3.5 : 2) / state.zoom;
      if (!isSelZ) ctx.setLineDash([6 / state.zoom, 4 / state.zoom]);
      ctx.fillRect(z.x, z.y, z.w, z.h);
      ctx.strokeRect(z.x, z.y, z.w, z.h);
      ctx.setLineDash([]);
      ctx.fillStyle = "#FFFFFF";
      ctx.font = `bold ${Math.max(10, 11.5 / state.zoom)}px 'Inter Tight', sans-serif`;
      const wm = (z.w / state.scalePxPerMeter).toFixed(1), hm = (z.h / state.scalePxPerMeter).toFixed(1);
      ctx.fillText(`${zm.icon} ${z.label} (${wm}×${hm}m)`, z.x + 6 / state.zoom, z.y + 15 / state.zoom);
      ctx.restore();
    }
  }
  if (state.zoneDragStart && state.zoneDragEnd) {
    const rx = Math.min(state.zoneDragStart.x, state.zoneDragEnd.x);
    const ry = Math.min(state.zoneDragStart.y, state.zoneDragEnd.y);
    ctx.save();
    ctx.fillStyle = "rgba(16, 185, 129, 0.22)";
    ctx.strokeStyle = "#10B981";
    ctx.lineWidth = 2 / state.zoom;
    ctx.fillRect(rx, ry, Math.abs(state.zoneDragEnd.x - state.zoneDragStart.x), Math.abs(state.zoneDragEnd.y - state.zoneDragStart.y));
    ctx.strokeRect(rx, ry, Math.abs(state.zoneDragEnd.x - state.zoneDragStart.x), Math.abs(state.zoneDragEnd.y - state.zoneDragStart.y));
    ctx.restore();
  }

  // Enlaces a IDF
  if (showLinks && state.idfs.length > 0) {
    for (const cam of state.cameras) {
      if (["radio", "solar", "existing_network"].includes(cam.link_type)) continue;
      const nearest = _nearestIdfForCam(cam);
      if (!nearest) continue;
      ctx.save();
      ctx.setLineDash([4 / state.zoom, 4 / state.zoom]);
      ctx.strokeStyle = cam.link_type === "fiber" ? "#A855F7" : cam.link_type === "powered_fiber" ? "#F59E0B" : "#38BDF8";
      ctx.lineWidth = 1.6 / state.zoom;
      ctx.beginPath();
      ctx.moveTo(cam.x, cam.y);
      ctx.lineTo(nearest.idf.x, cam.y);
      ctx.lineTo(nearest.idf.x, nearest.idf.y);
      ctx.stroke();
      ctx.restore();
    }
  }

  // Conos DORI (incluyendo anillo 360° para PTZ, Ojo de Pescado 360° y Varifocal)
  for (const cam of state.cameras) {
    const spec = _getModelSpec(cam.model);
    const dori = computeDoriMetersClient(spec, cam.hfov_deg, cam.height_m);
    const pxM = state.scalePxPerMeter;
    const isFisheye = cam.hfov_deg >= 350 || spec?.form_factor === "fisheye";
    const isPtz = spec?.form_factor === "ptz";
    const halfRad = isFisheye ? Math.PI : ((cam.hfov_deg * Math.PI) / 180) / 2;
    const baseRad = (cam.pan_deg * Math.PI) / 180;
    const startRad = baseRad - halfRad, endRad = baseRad + halfRad;
    const steps = isFisheye ? 72 : Math.max(18, Math.round(cam.hfov_deg / 3));

    const drawRayFan = (maxMeters, fillColor, strokeColor) => {
      const maxPx = Math.min(maxMeters * pxM, 1400);
      if (maxPx <= 2) return;
      ctx.beginPath();
      if (!isFisheye) ctx.moveTo(cam.x, cam.y);
      for (let i = 0; i <= steps; i++) {
        const a = startRad + ((endRad - startRad) * i) / steps;
        const dist = _castRayDist(cam.x, cam.y, a, maxPx);
        const px = cam.x + Math.cos(a) * dist, py = cam.y + Math.sin(a) * dist;
        if (isFisheye && i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.fillStyle = fillColor;
      ctx.fill();
      if (strokeColor) { ctx.strokeStyle = strokeColor; ctx.lineWidth = 1.1 / state.zoom; ctx.stroke(); }
    };

    if (showDori) {
      drawRayFan(dori.det, "rgba(148, 163, 184, 0.14)", "rgba(148, 163, 184, 0.35)");
      drawRayFan(dori.obs, "rgba(59, 130, 246, 0.22)", "rgba(59, 130, 246, 0.55)");
      drawRayFan(dori.rec, "rgba(245, 158, 11, 0.26)", "rgba(245, 158, 11, 0.7)");
      drawRayFan(dori.id, "rgba(16, 185, 129, 0.34)", "rgba(16, 185, 129, 0.85)");
    } else {
      drawRayFan(dori.rec, "rgba(2, 132, 199, 0.28)", "rgba(56, 189, 248, 0.85)");
    }

    if (showIr && dori.ir > 0) {
      ctx.save();
      ctx.setLineDash([5 / state.zoom, 4 / state.zoom]);
      ctx.beginPath();
      if (isFisheye) ctx.arc(cam.x, cam.y, dori.ir * pxM, 0, Math.PI * 2);
      else ctx.arc(cam.x, cam.y, dori.ir * pxM, startRad, endRad);
      ctx.strokeStyle = "rgba(249, 115, 22, 0.8)";
      ctx.lineWidth = 1.4 / state.zoom;
      ctx.stroke();
      ctx.restore();
    }
  }

  // Detección visual de zonas ciegas detrás de muros
  const blindReport = _evaluateAndDrawBlindSpots(ctx);

  // Escalerilla / Tubería Conduit trazada manualmente
  const _drawRouteSeg = (rt, isPreview = false) => {
    const isTray = (rt.route_type || "tray") === "tray";
    const isSel = !isPreview && state.selectedItem?.kind === "route" && state.selectedItem?.id === rt.id;
    const dx = rt.x2 - rt.x1, dy = rt.y2 - rt.y1;
    const len = Math.hypot(dx, dy);
    if (len < 2) return;
    ctx.save();
    if (isSel) {
      ctx.strokeStyle = "#FACC15";
      ctx.lineWidth = 8.0 / state.zoom;
      ctx.beginPath(); ctx.moveTo(rt.x1, rt.y1); ctx.lineTo(rt.x2, rt.y2); ctx.stroke();
    }
    if (isPreview) ctx.setLineDash([6 / state.zoom, 4 / state.zoom]);
    ctx.strokeStyle = isTray ? "#F59E0B" : "#06B6D4";
    ctx.lineWidth = (isTray ? 4.0 : 3.0) / state.zoom;
    ctx.beginPath(); ctx.moveTo(rt.x1, rt.y1); ctx.lineTo(rt.x2, rt.y2); ctx.stroke();
    if (isTray && len > 8) {
      // Travesaños de escalerilla portacables
      const ux = dx / len, uy = dy / len, nx = -uy * (4.5 / state.zoom), ny = ux * (4.5 / state.zoom);
      const stepPx = 12 / state.zoom;
      ctx.lineWidth = 1.3 / state.zoom;
      for (let d = stepPx; d < len - 2; d += stepPx) {
        const px = rt.x1 + ux * d, py = rt.y1 + uy * d;
        ctx.beginPath(); ctx.moveTo(px - nx, py - ny); ctx.lineTo(px + nx, py + ny); ctx.stroke();
      }
    }
    const midX = (rt.x1 + rt.x2) / 2, midY = (rt.y1 + rt.y2) / 2;
    const mStr = `${(len / state.scalePxPerMeter).toFixed(1)}m ${isTray ? "Esc." : "Tub."}`;
    ctx.fillStyle = isTray ? "#FDE68A" : "#A5F3FC";
    ctx.font = `bold ${Math.max(9, 10 / state.zoom)}px 'Inter Tight', sans-serif`;
    ctx.fillText(mStr, midX + 5 / state.zoom, midY - 4 / state.zoom);
    ctx.restore();
  };
  for (const rt of state.routes) _drawRouteSeg(rt, false);
  if (state.routeStart && state.routePreview) {
    _drawRouteSeg({
      route_type: document.getElementById("route-type-select")?.value || "tray",
      x1: state.routeStart.x, y1: state.routeStart.y,
      x2: state.routePreview.x, y2: state.routePreview.y,
    }, true);
  }

  // Muros
  ctx.lineCap = "round";
  for (const w of state.walls) {
    const isSelW = state.selectedItem?.kind === "wall" && state.selectedItem?.id === w.id;
    if (isSelW) {
      ctx.strokeStyle = "#FACC15";
      ctx.lineWidth = 7.5 / state.zoom;
      ctx.beginPath(); ctx.moveTo(w.x1, w.y1); ctx.lineTo(w.x2, w.y2); ctx.stroke();
    }
    ctx.strokeStyle = "#F43F5E";
    ctx.lineWidth = 3.5 / state.zoom;
    ctx.beginPath(); ctx.moveTo(w.x1, w.y1); ctx.lineTo(w.x2, w.y2); ctx.stroke();
  }
  ctx.strokeStyle = "#F43F5E";
  ctx.lineWidth = 3.5 / state.zoom;
  if (state.wallStart && state.wallPreview) { ctx.beginPath(); ctx.moveTo(state.wallStart.x, state.wallStart.y); ctx.lineTo(state.wallPreview.x, state.wallPreview.y); ctx.stroke(); }

  _renderBlindSpotBanner(blindReport);

  // Calibración
  if (state.calibStart && state.calibPreview) {
    ctx.save();
    ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 2.5 / state.zoom; ctx.setLineDash([6 / state.zoom, 4 / state.zoom]);
    ctx.beginPath(); ctx.moveTo(state.calibStart.x, state.calibStart.y); ctx.lineTo(state.calibPreview.x, state.calibPreview.y); ctx.stroke();
    ctx.restore();
  }

  // Aim box
  if (state.aimDragStart && state.aimDragEnd) {
    const rx = Math.min(state.aimDragStart.x, state.aimDragEnd.x), ry = Math.min(state.aimDragStart.y, state.aimDragEnd.y);
    ctx.save();
    ctx.fillStyle = "rgba(56, 189, 248, 0.18)"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2 / state.zoom;
    ctx.fillRect(rx, ry, Math.abs(state.aimDragEnd.x - state.aimDragStart.x), Math.abs(state.aimDragEnd.y - state.aimDragStart.y));
    ctx.strokeRect(rx, ry, Math.abs(state.aimDragEnd.x - state.aimDragStart.x), Math.abs(state.aimDragEnd.y - state.aimDragStart.y));
    ctx.restore();
  }

  // IDFs
  for (const idf of state.idfs) {
    const isSelIdf = state.selectedItem?.kind === "idf" && state.selectedItem?.id === idf.id;
    const sz = 16 / state.zoom;
    ctx.save();
    ctx.fillStyle = "#10B981";
    ctx.strokeStyle = isSelIdf ? "#FACC15" : "#FFFFFF";
    ctx.lineWidth = (isSelIdf ? 3.5 : 2) / state.zoom;
    ctx.fillRect(idf.x - sz / 2, idf.y - sz / 2, sz, sz); ctx.strokeRect(idf.x - sz / 2, idf.y - sz / 2, sz, sz);
    ctx.fillStyle = "#A7F3D0"; ctx.font = `bold ${Math.max(9, 11 / state.zoom)}px 'Inter Tight', sans-serif`;
    ctx.fillText(idf.label, idf.x + sz * 0.7, idf.y + 4 / state.zoom);
    ctx.restore();
  }

  // Cámaras
  for (const cam of state.cameras) {
    const selected = cam.id === state.selectedCamId;
    const spec = _getModelSpec(cam.model);
    const isPtz = spec?.form_factor === "ptz";
    const isFisheye = cam.hfov_deg >= 350 || spec?.form_factor === "fisheye";
    const rad = (cam.pan_deg * Math.PI) / 180;
    const r = 9 / state.zoom;
    ctx.save();
    ctx.translate(cam.x, cam.y); ctx.rotate(rad);
    ctx.fillStyle = selected ? "#FACC15" : (isPtz ? "#06B6D4" : "#0284C7");
    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 2 / state.zoom;
    if (isPtz) {
      // Símbolo cuadrado/rombo distintivo para PTZ (no circular)
      ctx.beginPath();
      ctx.moveTo(0, -r * 1.15); ctx.lineTo(r * 1.15, 0); ctx.lineTo(0, r * 1.15); ctx.lineTo(-r * 1.15, 0);
      ctx.closePath();
      ctx.fill(); ctx.stroke();
    } else {
      ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    if (!isFisheye) {
      ctx.beginPath(); ctx.moveTo(r + 1 / state.zoom, -4 / state.zoom); ctx.lineTo(r + 8 / state.zoom, 0); ctx.lineTo(r + 1 / state.zoom, 4 / state.zoom); ctx.closePath();
      ctx.fillStyle = selected ? "#FACC15" : "#38BDF8"; ctx.fill();
    }
    ctx.restore();

    // Tirador de giro rápido directo sobre la cámara seleccionada
    if (selected && !isFisheye) {
      const hDist = 34 / state.zoom;
      const hx = cam.x + Math.cos(rad) * hDist;
      const hy = cam.y + Math.sin(rad) * hDist;
      ctx.save();
      ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 1.6 / state.zoom;
      ctx.setLineDash([3 / state.zoom, 2 / state.zoom]);
      ctx.beginPath(); ctx.moveTo(cam.x, cam.y); ctx.lineTo(hx, hy); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#0F172A"; ctx.lineWidth = 1.5 / state.zoom;
      ctx.beginPath(); ctx.arc(hx, hy, 5.5 / state.zoom, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.restore();
    }

    const ptzTag = isPtz ? " [PTZ]" : isFisheye ? " [360°]" : "";
    const badge = cam.link_type === "solar" ? " ☀️" : cam.link_type === "radio" ? " 📡" : "";
    ctx.fillStyle = "#FFFFFF"; ctx.font = `bold ${Math.max(9, 11 / state.zoom)}px 'Inter Tight', sans-serif`;
    ctx.fillText(`${cam.label}${ptzTag}${badge} (${cam.model})`, cam.x + 12 / state.zoom, cam.y - 8 / state.zoom);
  }

  ctx.restore();
}

function _evaluateAndDrawBlindSpots(ctx) {
  state.blindSpots = [];
  if (!state.zones.length || !state.cameras.length || !state.walls.length) return [];

  const gridN = 6;
  const reports = [];
  for (let zi = 0; zi < state.zones.length; zi++) {
    const z = state.zones[zi];
    const cw = z.w / gridN, ch = z.h / gridN;
    const blockedCells = [];

    for (let gx = 0; gx < gridN; gx++) {
      for (let gy = 0; gy < gridN; gy++) {
        const px = z.x + (gx + 0.5) * cw;
        const py = z.y + (gy + 0.5) * ch;
        let visibleByAny = false;
        let unobstructedExists = false;

        for (const cam of state.cameras) {
          const wallHit = state.walls.some((w) => _segmentsCrossClient(cam.x, cam.y, px, py, w.x1, w.y1, w.x2, w.y2));
          if (wallHit) continue;
          unobstructedExists = true;
          const spec = _getModelSpec(cam.model);
          const dori = computeDoriMetersClient(spec, cam.hfov_deg, cam.height_m);
          const distM = Math.hypot(px - cam.x, py - cam.y) / state.scalePxPerMeter;
          const maxReachM = Math.max(dori.det, dori.obs * 1.25);
          if (distM > maxReachM) continue;
          if (cam.hfov_deg < 350 && spec?.form_factor !== "fisheye") {
            const ang = (Math.atan2(py - cam.y, px - cam.x) * 180) / Math.PI;
            let diff = ((ang - cam.pan_deg + 180) % 360) - 180;
            if (diff < -180) diff += 360;
            if (Math.abs(diff) > cam.hfov_deg / 2 + 4) continue;
          }
          visibleByAny = true;
          break;
        }

        // Reportar celdas que quedarían tras un muro o totalmente sin línea de vista dentro del área
        if (!visibleByAny && !unobstructedExists) {
          blockedCells.push({ gx, gy, px, py });
        }
      }
    }

    if (blockedCells.length >= 3) {
      ctx.save();
      ctx.fillStyle = "rgba(239, 68, 68, 0.25)";
      ctx.strokeStyle = "rgba(248, 113, 113, 0.7)";
      ctx.lineWidth = 1 / state.zoom;
      for (const cell of blockedCells) {
        const rx = z.x + cell.gx * cw, ry = z.y + cell.gy * ch;
        ctx.fillRect(rx + 1, ry + 1, Math.max(2, cw - 2), Math.max(2, ch - 2));
        ctx.beginPath();
        ctx.moveTo(rx + 2, ry + 2);
        ctx.lineTo(rx + cw - 2, ry + ch - 2);
        ctx.stroke();
      }
      ctx.restore();

      const cx = blockedCells.reduce((s, p) => s + p.px, 0) / blockedCells.length;
      const cy = blockedCells.reduce((s, p) => s + p.py, 0) / blockedCells.length;
      const pct = Math.round((blockedCells.length / (gridN * gridN)) * 100);
      reports.push({ zoneIdx: zi, zoneId: z.id, zoneLabel: z.label, zoneType: z.zone_type, pct, targetX: cx, targetY: cy, z });
    }
  }
  state.blindSpots = reports;
  return reports;
}

function _renderBlindSpotBanner(reports) {
  const box = document.getElementById("cctv-blindspot-box");
  if (!box) return;
  if (!reports || !reports.length) { box.style.display = "none"; return; }
  box.style.display = "block";
  box.innerHTML = `<div style="font-weight:700;margin-bottom:4px;">🚧 Zonas ciegas bloqueadas por muro:</div>` +
    reports.map((r, idx) => `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-top:3px;">
        <span><strong>${escapeHtml(r.zoneLabel)}</strong> (~${r.pct}% sin vista tras muro)</span>
        <button type="button" onclick="addSuggestedBlindSpotCamera(${idx})" style="background:#DC2626;color:#FFFFFF;border:none;border-radius:5px;padding:3px 8px;font-size:10.5px;font-weight:700;cursor:pointer;white-space:nowrap;">➕ Poner cámara en ese lado</button>
      </div>`).join("");
}

function addSuggestedBlindSpotCamera(reportIdx) {
  const rep = state.blindSpots[reportIdx];
  if (!rep || !rep.z) return;
  const z = rep.z;
  const cands = [
    { x: z.x + 8, y: z.y + 8 }, { x: z.x + z.w - 8, y: z.y + 8 },
    { x: z.x + z.w - 8, y: z.y + z.h - 8 }, { x: z.x + 8, y: z.y + z.h - 8 },
    { x: rep.targetX, y: rep.targetY },
  ];
  let mount = cands.find((pt) => !state.walls.some((w) => _segmentsCrossClient(pt.x, pt.y, rep.targetX, rep.targetY, w.x1, w.y1, w.x2, w.y2)));
  if (!mount) mount = { x: rep.targetX, y: rep.targetY };

  const brandPref = _getResolvedCameraBrand().toLowerCase();
  const brandMods = state.models.filter((m) => String(m.brand || "").toLowerCase().includes(brandPref));
  const pool = brandMods.length ? brandMods : state.models;
  const spec = pool.find((m) => m.form_factor === "dome") || pool[0];
  if (!spec) return;

  let deg = (Math.atan2(rep.targetY - mount.y, rep.targetX - mount.x) * 180) / Math.PI;
  if (deg < 0) deg += 360;
  const nextNum = state.cameras.length + 1;
  const cam = {
    id: `CAM_${Date.now()}_${nextNum}`,
    label: `CAM-${String(nextNum).padStart(2, "0")}`,
    model: spec.model,
    x: mount.x, y: mount.y,
    pan_deg: Math.round(deg),
    hfov_deg: Number(spec.hfov_max_deg || 95),
    height_m: Number(spec.default_height_m || 3.2),
    link_type: state.projectMode === "expansion" ? "existing_network" : "utp",
    rationale: `Sugerida para cubrir zona ciega tras muro en ${rep.zoneLabel}`,
  };
  state.cameras.push(cam);
  state.selectedCamId = cam.id;
  renderCctvInspector();
  renderCameraListSidebar();
  drawCctvCanvas();
}

// ---------------------------------------------------------------------------
// Listas Laterales (Áreas, Cámaras Recomendadas, Escalerilla/Tubería, Inspector)
// ---------------------------------------------------------------------------
function renderZoneListSidebar() {
  document.getElementById("cctv-zone-count").textContent = state.zones.length;
  const box = document.getElementById("cctv-zone-list");
  const genBtn = document.getElementById("btn-generate-from-zones");
  if (genBtn) genBtn.style.display = state.zones.length > 0 ? "block" : "none";
  if (!box) return;
  if (!state.zones.length) {
    box.innerHTML = `<div style="color:#64748B;">Arrastra sobre el plano para marcar tus áreas (Accesos, Pasillos, Nave, Perímetro).</div>`;
    return;
  }
  box.innerHTML = state.zones.map((z, idx) => {
    const zm = ZONE_META[z.zone_type] || ZONE_META.open_area;
    const wm = (z.w / state.scalePxPerMeter).toFixed(1), hm = (z.h / state.scalePxPerMeter).toFixed(1);
    const flags = `${!z.has_power ? "⚡Sin luz " : ""}${!z.has_duct ? "🔌Sin ducto" : ""}`;
    return `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:5px 7px;background:#F8FAFC;border:1px solid #CBD5E1;border-left:3px solid ${zm.border};border-radius:6px;">
        <div><strong>${zm.icon} ${escapeHtml(z.label)}</strong> <span style="color:#64748B;">(${wm}×${hm}m)</span> ${flags ? `<span style="color:#B45309;font-size:10px;">${flags}</span>` : ""}</div>
        <button type="button" onclick="state.zones.splice(${idx},1);renderZoneListSidebar();drawCctvCanvas();" style="color:#DC2626;background:none;border:none;cursor:pointer;font-weight:700;">✕</button>
      </div>`;
  }).join("");
}

function clearCctvZones() {
  state.zones = [];
  renderZoneListSidebar();
  drawCctvCanvas();
}

function deleteCameraById(camId, ev) {
  if (ev) ev.stopPropagation();
  state.cameras = state.cameras.filter((c) => c.id !== camId);
  if (state.selectedCamId === camId) state.selectedCamId = null;
  renderCctvInspector();
  renderCameraListSidebar();
  drawCctvCanvas();
}

function renderRouteListSidebar() {
  const box = document.getElementById("cctv-route-list");
  const totalEl = document.getElementById("cctv-route-meters");
  let totalM = 0;
  const rows = state.routes.map((rt, idx) => {
    const lenM = Math.hypot(rt.x2 - rt.x1, rt.y2 - rt.y1) / state.scalePxPerMeter;
    totalM += lenM;
    const lbl = rt.route_type === "tray" ? "🪜 Escalerilla" : "🕳️ Tubería Conduit";
    return `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:4px 7px;background:#F8FAFC;border:1px solid #CBD5E1;border-left:3px solid ${rt.route_type === "tray" ? "#F59E0B" : "#06B6D4"};border-radius:6px;">
        <span><strong>${lbl} #${idx + 1}</strong> · ${lenM.toFixed(1)} m</span>
        <button type="button" onclick="state.routes.splice(${idx},1);renderRouteListSidebar();drawCctvCanvas();" style="color:#DC2626;background:none;border:none;cursor:pointer;font-weight:700;">✕</button>
      </div>`;
  });
  if (totalEl) totalEl.textContent = `${totalM.toFixed(1)} m`;
  if (box) {
    box.innerHTML = rows.length
      ? rows.join("")
      : `<div style="color:#64748B;">Usa <strong>🛤️ Escalerilla / Tubería</strong> (clic P1 → clic P2) para trazar canalización manual hacia el BOM.</div>`;
  }
}

function clearCctvRoutes() {
  state.routes = [];
  renderRouteListSidebar();
  drawCctvCanvas();
}

function renderCameraListSidebar() {
  document.getElementById("cctv-cam-count").textContent = state.cameras.length;
  document.getElementById("cctv-idf-count").textContent = state.idfs.length;
  const box = document.getElementById("cctv-cam-list");
  if (!box) return;
  if (!state.cameras.length) {
    box.innerHTML = `<div style="color:#64748B;">Marca tus áreas arriba y haz clic en <strong>🧠 Diseñar Ingeniería Automática</strong>, o coloca cámaras manuales.</div>`;
    return;
  }
  box.innerHTML = state.cameras.map((c) => {
    const sel = c.id === state.selectedCamId;
    return `
      <div onclick="_setCctvSelected('camera','${c.id}');renderCctvInspector();renderCameraListSidebar();drawCctvCanvas();"
           style="padding:6px 8px;border-radius:6px;cursor:pointer;border:1px solid ${sel ? "#0284C7" : "#E2E8F0"};background:${sel ? "#EFF6FF" : "#F8FAFC"};">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
          <div><strong>${escapeHtml(c.label)}</strong> · <span style="font-family:monospace;font-size:10.5px;">${escapeHtml(c.model)}</span></div>
          <div style="display:inline-flex;align-items:center;gap:6px;">
            <span style="font-size:10px;color:#0369A1;font-weight:700;">${LINK_LABELS[c.link_type] || "UTP"}</span>
            <button type="button" title="Quitar cámara" onclick="deleteCameraById('${c.id}', event)" style="color:#DC2626;background:none;border:none;cursor:pointer;font-weight:700;font-size:12px;padding:0 3px;">✕</button>
          </div>
        </div>
        ${c.rationale ? `<div style="font-size:10px;color:#475569;margin-top:2px;">${escapeHtml(c.rationale)}</div>` : ""}
      </div>`;
  }).join("");
}

function _updateCctvDeleteButton() {
  const delBtn = document.getElementById("btn-cctv-delete-sel");
  if (!delBtn) return;
  const hasSel = Boolean(state.selectedItem || state.selectedCamId);
  delBtn.disabled = !hasSel;
  delBtn.style.opacity = hasSel ? "1" : "0.45";
}

function renderCctvInspector() {
  const emptyEl = document.getElementById("cctv-inspector-empty");
  const bodyEl = document.getElementById("cctv-inspector-body");
  const genEl = document.getElementById("cctv-generic-inspector");
  _updateCctvDeleteButton();

  const sel = state.selectedItem || (state.selectedCamId ? { kind: "camera", id: state.selectedCamId } : null);
  const cam = sel?.kind === "camera" ? state.cameras.find((c) => c.id === sel.id) : null;
  if (cam) {
    if (genEl) genEl.style.display = "none";
    emptyEl.style.display = "none";
    bodyEl.style.display = "flex";
  } else if (sel && sel.kind !== "camera") {
    bodyEl.style.display = "none";
    if (!genEl) return;
    let html = "";
    if (sel.kind === "idf") {
      const idf = state.idfs.find((i) => i.id === sel.id);
      if (idf) {
        html = `
          <div><strong>🔌 IDF / MDF Seleccionado</strong></div>
          <div><label style="font-size:10.5px;font-weight:700;">Etiqueta:</label><input type="text" value="${escapeHtml(idf.label)}" oninput="const o=state.idfs.find(x=>x.id==='${idf.id}');if(o){o.label=this.value;drawCctvCanvas();}" style="width:100%;padding:5px;border:1px solid #CBD5E1;border-radius:5px;box-sizing:border-box;"></div>
          <button type="button" class="tool-btn" onclick="deleteSelectedCctvItem()" style="color:#DC2626;border-color:#FCA5A5;background:#FEF2F2;justify-content:center;">🗑️ Eliminar IDF</button>`;
      }
    } else if (sel.kind === "wall") {
      const w = state.walls.find((x) => x.id === sel.id);
      if (w) {
        const lenM = (Math.hypot(w.x2 - w.x1, w.y2 - w.y1) / state.scalePxPerMeter).toFixed(1);
        html = `
          <div><strong>🧱 Muro / Obstáculo Seleccionado</strong></div>
          <div style="color:#475569;">Longitud aproximada: <strong>${lenM} m</strong></div>
          <button type="button" class="tool-btn" onclick="deleteSelectedCctvItem()" style="color:#DC2626;border-color:#FCA5A5;background:#FEF2F2;justify-content:center;">🗑️ Eliminar Muro</button>`;
      }
    } else if (sel.kind === "route") {
      const rt = state.routes.find((x) => x.id === sel.id);
      if (rt) {
        const lenM = (Math.hypot(rt.x2 - rt.x1, rt.y2 - rt.y1) / state.scalePxPerMeter).toFixed(1);
        const lbl = rt.route_type === "tray" ? "Escalerilla Portacables" : "Tubería Conduit";
        html = `
          <div><strong>🛤️ ${lbl} Seleccionada</strong></div>
          <div style="color:#475569;">Longitud: <strong>${lenM} m</strong></div>
          <button type="button" class="tool-btn" onclick="deleteSelectedCctvItem()" style="color:#DC2626;border-color:#FCA5A5;background:#FEF2F2;justify-content:center;">🗑️ Eliminar Tramo</button>`;
      }
    } else if (sel.kind === "zone") {
      const z = state.zones.find((x) => x.id === sel.id);
      if (z) {
        const wm = (z.w / state.scalePxPerMeter).toFixed(1), hm = (z.h / state.scalePxPerMeter).toFixed(1);
        html = `
          <div><strong>📐 Área a Cubrir Seleccionada</strong></div>
          <div><label style="font-size:10.5px;font-weight:700;">Nombre:</label><input type="text" value="${escapeHtml(z.label)}" oninput="const o=state.zones.find(x=>x.id==='${z.id}');if(o){o.label=this.value;renderZoneListSidebar();drawCctvCanvas();}" style="width:100%;padding:5px;border:1px solid #CBD5E1;border-radius:5px;box-sizing:border-box;"></div>
          <div style="color:#475569;">Dimensiones: <strong>${wm} × ${hm} m</strong></div>
          <button type="button" class="tool-btn" onclick="deleteSelectedCctvItem()" style="color:#DC2626;border-color:#FCA5A5;background:#FEF2F2;justify-content:center;">🗑️ Eliminar Área</button>`;
      }
    }
    if (html) {
      emptyEl.style.display = "none";
      genEl.style.display = "flex";
      genEl.innerHTML = html;
      return;
    }
    _setCctvSelected(null, null);
    genEl.style.display = "none";
    emptyEl.style.display = "block";
    return;
  } else {
    if (genEl) genEl.style.display = "none";
    emptyEl.style.display = "block";
    bodyEl.style.display = "none";
    return;
  }

  const spec = _getModelSpec(cam.model);
  const isFisheye = spec?.form_factor === "fisheye" || cam.hfov_deg >= 350;
  const isPtz = spec?.form_factor === "ptz";

  document.getElementById("insp-label").value = cam.label;
  document.getElementById("insp-height").value = cam.height_m;
  document.getElementById("insp-model").value = cam.model;
  document.getElementById("insp-link-type").value = cam.link_type || "utp";
  const panEl = document.getElementById("insp-pan");
  panEl.value = cam.pan_deg;
  panEl.disabled = isFisheye;
  document.getElementById("insp-pan-val").textContent = isFisheye ? "360° (Cenital)" : `${cam.pan_deg}°`;

  const hfovSlider = document.getElementById("insp-hfov");
  const hfovLbl = document.getElementById("insp-hfov-label");
  if (spec) {
    hfovSlider.min = spec.hfov_min_deg;
    hfovSlider.max = spec.hfov_max_deg;
    hfovSlider.disabled = isFisheye || (spec.hfov_min_deg === spec.hfov_max_deg);
    if (hfovLbl) {
      hfovLbl.textContent = isFisheye ? "Ojo de Pescado 360°" : isPtz ? "Zoom Óptico PTZ" : (spec.hfov_min_deg < spec.hfov_max_deg ? "HFOV Varifocal" : "HFOV Lente Fijo");
    }
  }
  hfovSlider.value = cam.hfov_deg;
  let focalTxt = "";
  if (spec && !isFisheye) {
    const fMin = Number(spec.focal_min_mm || 2.8), fMax = Number(spec.focal_max_mm || fMin);
    if (spec.hfov_max_deg > spec.hfov_min_deg && fMax > fMin) {
      const frac = Math.max(0, Math.min(1, (spec.hfov_max_deg - cam.hfov_deg) / (spec.hfov_max_deg - spec.hfov_min_deg)));
      focalTxt = ` (~${(fMin + frac * (fMax - fMin)).toFixed(1)} mm)`;
    } else {
      focalTxt = ` (${fMin.toFixed(1)} mm)`;
    }
  }
  document.getElementById("insp-hfov-val").textContent = isFisheye ? "360°" : `${cam.hfov_deg}°${focalTxt}`;

  const dori = computeDoriMetersClient(spec, cam.hfov_deg, cam.height_m);
  const idfInfo = _nearestIdfForCam(cam);
  const distTxt = idfInfo ? ` · Dist. ${idfInfo.idf.label}: <strong>${idfInfo.distM}m</strong>` : "";
  const ptzTxt = isPtz ? `<div>🎯 Cámara PTZ (cono direccional + etiqueta [PTZ])</div>` : "";
  document.getElementById("insp-dori-box").innerHTML = `
    <div><strong>DORI (${spec?.resolution_mp || 2} MP)${distTxt}:</strong></div>
    ${ptzTxt}
    <div>🟢 ID: ${dori.id.toFixed(1)}m · 🟡 Rec: ${dori.rec.toFixed(1)}m · 🔵 Obs: ${dori.obs.toFixed(1)}m · 🟠 IR: ${dori.ir.toFixed(1)}m</div>
  `;
}

function updateSelectedCam(field, val) {
  const cam = state.cameras.find((c) => c.id === state.selectedCamId);
  if (!cam || (typeof val === "number" && Number.isNaN(val))) return;
  cam[field] = val;
  renderCctvInspector();
  renderCameraListSidebar();
  drawCctvCanvas();
}

function rotateSelectedCam(deltaDeg) {
  const cam = state.cameras.find((c) => c.id === state.selectedCamId);
  if (!cam) return;
  cam.pan_deg = ((Math.round((Number(cam.pan_deg) || 0) + deltaDeg) % 360) + 360) % 360;
  renderCctvInspector();
  drawCctvCanvas();
}

function changeSelectedCamModel(modelName) {
  const cam = state.cameras.find((c) => c.id === state.selectedCamId);
  const spec = _getModelSpec(modelName);
  if (!cam || !spec) return;
  cam.model = spec.model;
  cam.hfov_deg = spec.form_factor === "fisheye" ? 360 : Number(spec.hfov_max_deg || 90);
  cam.height_m = Number(spec.default_height_m || (spec.form_factor === "ptz" ? 6.0 : 3.2));
  renderCctvInspector();
  renderCameraListSidebar();
  drawCctvCanvas();
}

function deleteSelectedCctvItem() {
  const sel = state.selectedItem || (state.selectedCamId ? { kind: "camera", id: state.selectedCamId } : null);
  if (!sel) return;
  if (sel.kind === "camera") {
    state.cameras = state.cameras.filter((c) => c.id !== sel.id);
  } else if (sel.kind === "idf") {
    state.idfs = state.idfs.filter((i) => i.id !== sel.id);
  } else if (sel.kind === "wall") {
    state.walls = state.walls.filter((w) => w.id !== sel.id);
  } else if (sel.kind === "route") {
    state.routes = state.routes.filter((r) => r.id !== sel.id);
  } else if (sel.kind === "zone") {
    state.zones = state.zones.filter((z) => z.id !== sel.id);
  }
  _setCctvSelected(null, null);
  renderZoneListSidebar();
  renderRouteListSidebar();
  renderCctvInspector();
  renderCameraListSidebar();
  drawCctvCanvas();
}

function clearCctvCanvasItems() {
  if (!confirm("¿Limpiar áreas, cámaras, IDFs, rutas y muros del plano?")) return;
  state.zones = []; state.cameras = []; state.idfs = []; state.walls = []; state.routes = []; state.blindSpots = []; state.selectedCamId = null;
  document.getElementById("cctv-engineering-note").style.display = "none";
  renderZoneListSidebar(); renderRouteListSidebar(); renderCctvInspector(); renderCameraListSidebar(); drawCctvCanvas();
}

// ---------------------------------------------------------------------------
// Paso 3: Cálculo de Almacenamiento & Motor Financiero SCJ2926-A01
// ---------------------------------------------------------------------------
function _collectStorageConfig() {
  const vms = _getResolvedVmsInfo();
  return {
    retention_days: parseInt(document.getElementById("stor-days")?.value || "30", 10) || 30,
    fps: parseInt(document.getElementById("stor-fps")?.value || "15", 10) || 15,
    codec: document.getElementById("stor-codec")?.value || "H.265+ / Smart",
    recording_pct: parseFloat(document.getElementById("stor-rec-pct")?.value || "100") || 100,
    raid_level: document.getElementById("stor-raid")?.value || "RAID 6",
    storage_platform: document.getElementById("stor-platform")?.value || "auto",
    storage_mode: document.getElementById("stor-mode")?.value || "new_server",
    vms_platform: vms.key,
    vms_custom_name: vms.custom,
    vms_research: state.vmsResearch || undefined,
    existing_vms_base: Boolean(document.getElementById("stor-existing-vms")?.checked),
    include_sma: Boolean(document.getElementById("stor-sma")?.checked),
    include_failover: Boolean(document.getElementById("stor-failover")?.checked),
    include_conduit: Boolean(document.getElementById("stor-conduit")?.checked),
  };
}

async function runCctvCalculationAndGoStep3() {
  const ok = await runCctvCalculation();
  if (ok) goToCctvStep(3);
}

async function runCctvCalculation() {
  const payload = {
    project_mode: state.projectMode,
    scale_calibrated: state.scaleCalibrated,
    scale_px_per_meter: state.scalePxPerMeter,
    survey_mode: state.surveyMode,
    cameras: state.cameras,
    idfs: state.idfs,
    traced_routes: state.routes,
    storage_config: _collectStorageConfig(),
  };

  try {
    const resp = await fetch(`${API_BASE}/api/cctv/compute-design`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) {
      alert(data.detail || "Calibra la escala del plano antes de calcular el BOM.");
      goToCctvStep(2);
      return false;
    }
    state.lastDesign = data;
    _syncBomToAppState(data);
    runCctvMultiAgentReview(false, true);
    return true;
  } catch (err) {
    alert(`Error calculando diseño CCTV: ${err.message}`);
    return false;
  }
}

function renderStorageKpis(s) {
  document.getElementById("kpi-cams").textContent = s.total_cameras || 0;
  document.getElementById("kpi-mbps").textContent = `${s.total_bandwidth_mbps || 0} Mbps`;
  document.getElementById("kpi-net-tb").textContent = `${s.net_storage_tb || 0} / ${s.raw_storage_tb || 0} TB`;
  document.getElementById("kpi-poe").textContent = `${s.total_poe_watts || 0} W`;
  document.getElementById("kpi-server").textContent = s.recommended_server || "—";
}

function excelRound(num, dec = 2) { const f = Math.pow(10, dec); return Math.round((num + Number.EPSILON) * f) / f; }
function formatCurrency(val, currency = "USD") {
  const n = Number(val || 0);
  const str = n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return currency === "MXN" ? `$${str} MXN` : `$${str}`;
}
function evaluateTravelRow(r) {
  const qty = parseFloat(r.persons_or_qty || 0), days = parseFloat(r.days_or_hrs || 0), unit = parseFloat(r.unit_cost || 0);
  if (r.multiplier === "persons_x_days") return unit * qty * days;
  if (r.multiplier === "persons_only") return unit * qty;
  if (r.multiplier === "days_only") return unit * days;
  return unit;
}

function computeClientProposal(st) {
  const curCtrl = st.currency_control || {};
  const dofRate = parseFloat(curCtrl.dof_rate || 18.54), projMonths = parseFloat(curCtrl.projected_months || 3.0);
  const tcDllsMxn = excelRound(dofRate * Math.pow(1.01115, projMonths), 4);
  const tcMxnDlls = excelRound(dofRate * Math.pow(0.991, projMonths), 4);
  const currency = (st.metadata && st.metadata.currency) || "USD";
  const gpCfg = st.gp_config || {}, disc = parseFloat(gpCfg.general_discount || 0.0);
  const gpMap = {
    Material: parseFloat(gpCfg.Material ?? 0.20),
    "MT Service": parseFloat(gpCfg["MT Service"] ?? 0.40),
    "Inst. Specialized": parseFloat(gpCfg["Inst. Specialized"] ?? 0.25),
    "Inst. Conduit": parseFloat(gpCfg["Inst. Conduit"] ?? 0.25),
    "Inst. SCS": parseFloat(gpCfg["Inst. SCS"] ?? 0.50),
    "Travel Expenses": parseFloat(gpCfg["Travel Expenses"] ?? 0.30),
    "Additional Expenses": parseFloat(gpCfg["Additional Expenses"] ?? 0.20),
  };
  const itemCatCosts = DEFAULT_MANUAL_CATS(); itemCatCosts.Material = 0.0;
  let subtotalSale = 0.0;

  const calcItems = (st.items || []).map((it, i) => {
    const qty = parseFloat(it.qty || 0);
    const subMxn = Array.isArray(it.sub_costs_mxn) ? it.sub_costs_mxn : [];
    let baseMxn = parseFloat(it.base_cost_mxn || 0);
    if (subMxn.length > 1) baseMxn = subMxn.reduce((a, sc) => a + parseFloat(sc.amount || 0), 0);
    const subUsd = Array.isArray(it.sub_costs_usd) ? it.sub_costs_usd : [];
    let baseUsd = parseFloat(it.base_cost_usd || 0);
    if (subUsd.length > 1) baseUsd = subUsd.reduce((a, sc) => a + parseFloat(sc.amount || 0), 0);

    const gpVar = parseFloat(it.gp_var || 0), costVar = parseFloat(it.cost_var || 0);
    const cType = gpMap[it.cost_type] !== undefined ? it.cost_type : "Material";
    const unitCostUsd = (baseUsd + (tcMxnDlls ? baseMxn / tcMxnDlls : 0)) * (1 + costVar);
    const unitCostMxn = (baseUsd * tcDllsMxn + baseMxn) * (1 + costVar);
    const unitCost = currency === "USD" ? unitCostUsd : unitCostMxn;
    const totalCost = unitCost * qty;
    let denom = 1.0 - gpMap[cType] - gpVar; if (denom <= 0.0001) denom = 0.01;
    const unitPrice = excelRound(((1.0 - disc) * unitCost) / denom, 2);
    const amount = Math.round(qty * unitPrice * 100) / 100;
    const realGp = amount > 0 ? (amount - totalCost) / amount : 0;
    itemCatCosts[cType] = (itemCatCosts[cType] || 0) + totalCost;
    subtotalSale += amount;
    return { ...it, code: `1.${i + 1}`, qty, cost_type: cType, base_cost_usd: Math.round(baseUsd * 100) / 100, base_cost_mxn: Math.round(baseMxn * 100) / 100, unit_cost: unitCost, total_cost: totalCost, unit_price: unitPrice, amount, real_gp: realGp };
  });

  const trvRows = (st.travel_table && st.travel_table.rows) || [];
  const reflectTop = Boolean(st.travel_table && st.travel_table.include_in_summary);
  let totalViaticosMxn = 0, totalViaticosPropCost = 0, totalViaticosPropSale = 0;

  const calcTravelRows = trvRows.map((r) => {
    const rowOrig = evaluateTravelRow(r), rCurr = (r.currency || "MXN").toUpperCase();
    const cType = gpMap[r.cost_type] !== undefined ? r.cost_type : "Travel Expenses";
    const rowMxn = rCurr === "MXN" ? rowOrig : rowOrig * tcDllsMxn;
    const rowPropCost = currency === "USD" ? (rCurr === "USD" ? rowOrig : (tcMxnDlls ? rowOrig / tcMxnDlls : 0)) : (rCurr === "USD" ? rowOrig * tcDllsMxn : rowOrig);
    const rowPropSale = excelRound(((1.0 - disc) * rowPropCost) / Math.max(0.01, 1.0 - (gpMap[cType] ?? 0.30)), 2);
    totalViaticosMxn += rowMxn; totalViaticosPropCost += rowPropCost; totalViaticosPropSale += rowPropSale;
    if (reflectTop) itemCatCosts[cType] = (itemCatCosts[cType] || 0) + rowPropCost;
    return { ...r, row_total_orig: rowOrig, row_total_mxn: rowMxn, row_prop_cost: rowPropCost, row_prop_sale: rowPropSale };
  });

  const manCat = st.manual_category_costs || DEFAULT_MANUAL_CATS();
  const catCosts = { ...itemCatCosts };
  Object.keys(manCat).forEach((k) => { const mv = parseFloat(manCat[k] || 0); if (mv > 0) catCosts[k] = (catCosts[k] || 0) + mv; });

  subtotalSale = Math.round(subtotalSale * 100) / 100;
  const totalCost = Object.values(catCosts).reduce((a, b) => a + b, 0);
  const profit = subtotalSale - totalCost;
  const globalGp = subtotalSale > 0 ? profit / subtotalSale : 0;

  return { tcDllsMxn, tcMxnDlls, pctDllsMxn: (Math.pow(1.01115, projMonths) - 1) * 100, pctMxnDlls: (1 / Math.pow(0.991, projMonths) - 1) * 100, itemCatCosts, catCosts, totalCost, subtotalSale, profit, globalGp, iva: subtotalSale * 0.16, totalWithIva: subtotalSale * 1.16, calcItems, calcTravelRows, totalViaticosMxn, totalViaticosPropCost, totalViaticosPropSale };
}

function populateFinancialUIFromAppState() {
  const m = appState.metadata;
  if (document.getElementById("meta-quote-id")) document.getElementById("meta-quote-id").value = m.quote_id || "";
  if (document.getElementById("meta-company")) document.getElementById("meta-company").value = m.company || "";
  if (document.getElementById("cctv-company")) document.getElementById("cctv-company").value = m.company || "";
  if (document.getElementById("meta-project")) document.getElementById("meta-project").value = m.project || "";
  if (document.getElementById("cctv-project")) document.getElementById("cctv-project").value = m.project || "";
  if (!appState._manualAlias && window.MTnetProjects) {
    appState.alias = window.MTnetProjects.composeSaveName(m.quote_id, m.project);
  }
  if (document.getElementById("meta-alias")) {
    document.getElementById("meta-alias").value = appState.alias || (window.MTnetProjects ? window.MTnetProjects.composeSaveName(m.quote_id, m.project) : "");
  }
  if (document.getElementById("meta-scope")) document.getElementById("meta-scope").value = m.scope || "";
  if (document.getElementById("meta-delivery-weeks")) document.getElementById("meta-delivery-weeks").value = m.delivery_weeks || "4 a 6 semanas";
  if (document.getElementById("meta-validity")) document.getElementById("meta-validity").value = m.validity_days || 15;
  if (document.getElementById("meta-credit")) document.getElementById("meta-credit").value = m.credit_days || 30;
  if (document.getElementById("meta-author")) document.getElementById("meta-author").value = m.created_by || "Tomas Orozco";

  const gp = appState.gp_config;
  document.getElementById("gp-mat").value = Math.round((gp.Material ?? 0.20) * 100);
  document.getElementById("gp-serv").value = Math.round((gp["MT Service"] ?? 0.40) * 100);
  document.getElementById("gp-spec").value = Math.round((gp["Inst. Specialized"] ?? 0.25) * 100);
  document.getElementById("gp-cond").value = Math.round((gp["Inst. Conduit"] ?? 0.25) * 100);
  document.getElementById("gp-scs").value = Math.round((gp["Inst. SCS"] ?? 0.50) * 100);
  document.getElementById("gp-trav").value = Math.round((gp["Travel Expenses"] ?? 0.30) * 100);
  document.getElementById("gp-add").value = Math.round((gp["Additional Expenses"] ?? 0.20) * 100);
  document.getElementById("gp-disc").value = Math.round((gp.general_discount ?? 0) * 100);

  document.getElementById("rate-mt-serv").value = appState.rates.mt_service_usd || 45;
  document.getElementById("rate-mt-cloud").value = appState.rates.mt_cloud_usd || 60;
  document.getElementById("ctrl-dof-rate").value = appState.currency_control.dof_rate || 18.54;
  document.getElementById("ctrl-prot-days").value = appState.currency_control.protection_days || 90;
  document.getElementById("ctrl-proj-months").value = appState.currency_control.projected_months || 3;
  document.getElementById("chk-reflect-travel-top").checked = Boolean(appState.travel_table.include_in_summary);
}

function syncStateFromUI() {
  appState.metadata.quote_id = document.getElementById("meta-quote-id")?.value || "";
  appState.metadata.company = document.getElementById("meta-company")?.value || "";
  appState.metadata.project = document.getElementById("meta-project")?.value || "";
  if (document.getElementById("meta-alias")) appState.alias = document.getElementById("meta-alias").value;
  appState.metadata.scope = document.getElementById("meta-scope")?.value || "";
  appState.metadata.delivery_weeks = document.getElementById("meta-delivery-weeks")?.value || "4 a 6 semanas";
  appState.metadata.validity_days = parseInt(document.getElementById("meta-validity")?.value || "15", 10);
  appState.metadata.credit_days = parseInt(document.getElementById("meta-credit")?.value || "30", 10);
  appState.metadata.created_by = document.getElementById("meta-author")?.value || "Tomas Orozco";
  if (document.getElementById("cctv-company")) document.getElementById("cctv-company").value = appState.metadata.company;
  if (document.getElementById("cctv-project")) document.getElementById("cctv-project").value = appState.metadata.project;

  appState.gp_config.Material = (parseFloat(document.getElementById("gp-mat").value) || 0) / 100;
  appState.gp_config["MT Service"] = (parseFloat(document.getElementById("gp-serv").value) || 0) / 100;
  appState.gp_config["Inst. Specialized"] = (parseFloat(document.getElementById("gp-spec").value) || 0) / 100;
  appState.gp_config["Inst. Conduit"] = (parseFloat(document.getElementById("gp-cond").value) || 0) / 100;
  appState.gp_config["Inst. SCS"] = (parseFloat(document.getElementById("gp-scs").value) || 0) / 100;
  appState.gp_config["Travel Expenses"] = (parseFloat(document.getElementById("gp-trav").value) || 0) / 100;
  appState.gp_config["Additional Expenses"] = (parseFloat(document.getElementById("gp-add").value) || 0) / 100;
  appState.gp_config.general_discount = (parseFloat(document.getElementById("gp-disc").value) || 0) / 100;
  appState.rates.mt_service_usd = parseFloat(document.getElementById("rate-mt-serv").value) || 45;
  appState.rates.mt_cloud_usd = parseFloat(document.getElementById("rate-mt-cloud").value) || 60;
  recalculate(false);
}

function recalculate(syncFirst = false) {
  if (syncFirst) syncStateFromUI();
  const calc = computeClientProposal(appState);
  lastCalcResult = calc;
  const curr = appState.metadata.currency || "USD";
  document.getElementById("th-price-hdr").textContent = `P. Unit. (${curr})`;
  document.getElementById("th-amount-hdr").textContent = `Monto (${curr})`;
  document.getElementById("lbl-subtotal-bar-title").textContent = `Subtotal (${curr})`;
  document.getElementById("lbl-tc-dlls-mxn").textContent = `$${calc.tcDllsMxn.toFixed(4)}`;
  document.getElementById("lbl-tc-mxn-dlls").textContent = `$${calc.tcMxnDlls.toFixed(4)}`;
  document.getElementById("lbl-pct-dlls-mxn").textContent = `(+${calc.pctDllsMxn.toFixed(2)}%)`;
  document.getElementById("lbl-pct-mxn-dlls").textContent = `(+${calc.pctMxnDlls.toFixed(2)}%)`;
  renderItemsTable(calc); renderTravelTable(calc); renderSummary(calc); updateExtrasTargetDropdown();
}

function renderItemsTable(calc) {
  const tbody = document.getElementById("items-tbody");
  if (!tbody) return;
  const items = calc.calcItems || [];
  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="13" style="padding:18px;text-align:center;color:#64748B;">Sin partidas todavía. Marca áreas en Paso 2 y presiona "🧠 Diseñar Ingeniería Automática".</td></tr>`;
    return;
  }
  const curr = appState.metadata.currency || "USD";
  let html = "";
  items.forEach((it, idx) => {
    const discBadge = it.discount_status === "discounted" ? `<span class="badge-ok">✅ -${it.discount_pct}%</span>` : it.discount_status === "list_only" ? `<span class="badge-warn">Lista s/desc</span>` : "";
    const cTypeOpts = COST_TYPE_OPTIONS.map((ct) => `<option value="${ct}" ${it.cost_type === ct ? "selected" : ""}>${ct}</option>`).join("");
    const hasSubUsd = Array.isArray(it.sub_costs_usd) && it.sub_costs_usd.length > 1;
    const hasSubMxn = Array.isArray(it.sub_costs_mxn) && it.sub_costs_mxn.length > 1;
    html += `
      <tr>
        <td style="text-align:center;font-weight:700;color:#475569;">${it.code}</td>
        <td><input type="text" class="tbl-input" value="${escapeHtml(it.vendor)}" onchange="updateItemField(${idx}, 'vendor', this.value)"></td>
        <td><input type="text" class="tbl-input" value="${escapeHtml(it.description)}" onchange="updateItemField(${idx}, 'description', this.value)"><div style="font-size:10px;color:#64748B;margin-top:2px;">${escapeHtml(it.trace || "")} ${discBadge}</div></td>
        <td><input type="text" class="tbl-input" style="font-family:monospace;" value="${escapeHtml(it.part_number)}" onchange="updateItemField(${idx}, 'part_number', this.value)"></td>
        <td><input type="number" class="tbl-input" style="width:100%;min-width:80px;text-align:center;font-weight:700;" step="any" min="0" value="${it.qty}" onchange="updateItemField(${idx}, 'qty', this.value)" onkeydown="if(event.key==='Enter'){this.blur();}"></td>
        <td><input type="text" class="tbl-input" style="text-align:center;" value="${escapeHtml(it.unit)}" onchange="updateItemField(${idx}, 'unit', this.value)"></td>
        <td style="text-align:right;font-weight:700;">${formatCurrency(it.unit_price, curr)}</td>
        <td style="text-align:right;font-weight:700;color:#0F172A;">${formatCurrency(it.amount, curr)}</td>
        <td><select class="tbl-input" onchange="updateItemField(${idx}, 'cost_type', this.value)">${cTypeOpts}</select></td>
        <td><div style="display:flex;gap:3px;align-items:center;"><input type="number" class="tbl-input" style="text-align:right;" step="any" value="${it.base_cost_usd}" onchange="updateBaseCostUsdDirect(${idx}, parseFloat(this.value)||0)" ${hasSubUsd ? "readonly" : ""}><button type="button" class="btn btn-secondary btn-xs" onclick="toggleSubCostDrawer(${idx}, 'USD')">∑${hasSubUsd ? it.sub_costs_usd.length : ""}</button></div></td>
        <td><div style="display:flex;gap:3px;align-items:center;"><input type="number" class="tbl-input" style="text-align:right;" step="any" value="${it.base_cost_mxn}" onchange="updateBaseCostMxnDirect(${idx}, parseFloat(this.value)||0)" ${hasSubMxn ? "readonly" : ""}><button type="button" class="btn btn-secondary btn-xs" onclick="toggleSubCostDrawer(${idx}, 'MXN')">∑${hasSubMxn ? it.sub_costs_mxn.length : ""}</button></div></td>
        <td style="text-align:right;font-weight:700;color:#059669;">${(it.real_gp * 100).toFixed(1)}%</td>
        <td style="text-align:center;"><button type="button" onclick="removeItem(${idx})" style="color:#DC2626;background:none;border:none;cursor:pointer;font-weight:700;">✕</button></td>
      </tr>`;
    if (openSubCostRows[idx]) {
      const scCurr = openSubCostRows[idx], listField = scCurr === "USD" ? "sub_costs_usd" : "sub_costs_mxn", rows = appState.items[idx][listField] || [];
      html += `<tr style="background:#F0F9FF;"><td colspan="13" style="padding:8px 14px;"><div style="font-size:11.5px;font-weight:700;margin-bottom:6px;display:flex;justify-content:space-between;"><span>Desglose Sub-costos ${scCurr} (${it.code})</span><button type="button" class="btn btn-primary btn-xs" onclick="addSubCost(${idx}, '${scCurr}')">+ Agregar Sub-costo</button></div>${rows.map((sc, sIdx) => `<div style="display:flex;gap:8px;margin-bottom:4px;align-items:center;"><input type="text" class="form-control" style="flex:1;padding:4px 6px;font-size:11.5px;" value="${escapeHtml(sc.label)}" onchange="updateSubCost(${idx}, ${sIdx}, 'label', this.value, '${scCurr}')"><input type="number" class="form-control" style="width:110px;padding:4px 6px;font-size:11.5px;text-align:right;" step="any" value="${sc.amount}" onchange="updateSubCost(${idx}, ${sIdx}, 'amount', parseFloat(this.value)||0, '${scCurr}')"><button type="button" onclick="removeSubCost(${idx}, ${sIdx}, '${scCurr}')" style="color:#DC2626;background:none;border:none;cursor:pointer;">🗑️</button></div>`).join("")}</td></tr>`;
    }
  });
  tbody.innerHTML = html;
}

function updateItemField(idx, field, val) { if (!appState.items[idx]) return; appState.items[idx][field] = field === "qty" ? (parseFloat(val) || 0) : val; recalculate(false); }
function updateBaseCostUsdDirect(idx, val) { appState.items[idx].base_cost_usd = val; appState.items[idx].sub_costs_usd = [{ label: "Costo Base USD", amount: val }]; recalculate(false); }
function updateBaseCostMxnDirect(idx, val) { appState.items[idx].base_cost_mxn = val; appState.items[idx].sub_costs_mxn = [{ label: "Costo Base MXN", amount: val }]; recalculate(false); }
function toggleSubCostDrawer(idx, curr) {
  const lf = curr === "USD" ? "sub_costs_usd" : "sub_costs_mxn", bf = curr === "USD" ? "base_cost_usd" : "base_cost_mxn";
  if (!appState.items[idx][lf]?.length) appState.items[idx][lf] = [{ label: "Costo Base", amount: parseFloat(appState.items[idx][bf] || 0) }];
  openSubCostRows[idx] = openSubCostRows[idx] === curr ? null : curr; recalculate(false);
}
function addSubCost(idx, curr) {
  const lf = curr === "USD" ? "sub_costs_usd" : "sub_costs_mxn", bf = curr === "USD" ? "base_cost_usd" : "base_cost_mxn";
  appState.items[idx][lf].push({ label: "Accesorio / Extra", amount: curr === "USD" ? 50 : 500 });
  appState.items[idx][bf] = Math.round(appState.items[idx][lf].reduce((a, b) => a + parseFloat(b.amount || 0), 0) * 100) / 100; recalculate(false);
}
function updateSubCost(idx, sIdx, field, val, curr) {
  const lf = curr === "USD" ? "sub_costs_usd" : "sub_costs_mxn", bf = curr === "USD" ? "base_cost_usd" : "base_cost_mxn";
  appState.items[idx][lf][sIdx][field] = val;
  appState.items[idx][bf] = Math.round(appState.items[idx][lf].reduce((a, b) => a + parseFloat(b.amount || 0), 0) * 100) / 100; recalculate(false);
}
function removeSubCost(idx, sIdx, curr) {
  const lf = curr === "USD" ? "sub_costs_usd" : "sub_costs_mxn", bf = curr === "USD" ? "base_cost_usd" : "base_cost_mxn";
  appState.items[idx][lf].splice(sIdx, 1);
  appState.items[idx][bf] = Math.round(appState.items[idx][lf].reduce((a, b) => a + parseFloat(b.amount || 0), 0) * 100) / 100; recalculate(false);
}
function removeItem(idx) { if (!confirm("¿Eliminar partida?")) return; appState.items.splice(idx, 1); delete openSubCostRows[idx]; recalculate(false); }
function addNewCctvItem() {
  appState.items.push({ section: 1, code: `1.${appState.items.length + 1}`, vendor: "Axis / Genetec", description: "Partida adicional CCTV / Servicio", part_number: "", qty: 1, unit: "pza", cost_type: "Material", base_cost_usd: 0, base_cost_mxn: 0, sub_costs_usd: [], sub_costs_mxn: [], gp_var: 0, cost_var: 0 });
  recalculate(false);
}
function clearAllCctvItems() { if (!confirm("¿Limpiar todas las partidas?")) return; appState.items = []; openSubCostRows = {}; recalculate(false); }

function renderSummary(calc) {
  const curr = appState.metadata.currency || "USD", catCosts = calc.catCosts || {}, itemCosts = calc.itemCatCosts || {};
  document.getElementById("sum-mat").textContent = formatCurrency(catCosts["Material"] || 0, curr);
  document.getElementById("sub-lbl-serv").textContent = `Partidas: ${formatCurrency(itemCosts["MT Service"] || 0, curr)}`;
  document.getElementById("sub-lbl-spec").textContent = `Partidas: ${formatCurrency(itemCosts["Inst. Specialized"] || 0, curr)}`;
  document.getElementById("sub-lbl-cond").textContent = `Partidas: ${formatCurrency(itemCosts["Inst. Conduit"] || 0, curr)}`;
  document.getElementById("sub-lbl-scs").textContent = `Partidas: ${formatCurrency(itemCosts["Inst. SCS"] || 0, curr)}`;
  document.getElementById("sub-lbl-trav").textContent = `Partidas: ${formatCurrency(itemCosts["Travel Expenses"] || 0, curr)}`;
  document.getElementById("sub-lbl-add").textContent = `Partidas: ${formatCurrency(itemCosts["Additional Expenses"] || 0, curr)}`;

  const man = appState.manual_category_costs || DEFAULT_MANUAL_CATS();
  const mapIds = { "man-cat-serv": "MT Service", "man-cat-spec": "Inst. Specialized", "man-cat-cond": "Inst. Conduit", "man-cat-scs": "Inst. SCS", "man-cat-trav": "Travel Expenses", "man-cat-add": "Additional Expenses" };
  Object.entries(mapIds).forEach(([id, k]) => { const el = document.getElementById(id); if (el && document.activeElement !== el) el.value = formatCurrency(man[k] || 0, curr); });

  document.getElementById("sum-total-cost").textContent = formatCurrency(calc.totalCost, curr);
  document.getElementById("sum-sale").textContent = formatCurrency(calc.subtotalSale, curr);
  document.getElementById("sum-profit").textContent = formatCurrency(calc.profit, curr);
  document.getElementById("sum-iva").textContent = formatCurrency(calc.iva, curr);
  document.getElementById("sum-total-iva").textContent = formatCurrency(calc.totalWithIva, curr);
  document.getElementById("sum-gp-pct").textContent = `${(calc.globalGp * 100).toFixed(1)}%`;
  document.getElementById("lbl-subtotal-bar-amount").textContent = formatCurrency(calc.subtotalSale, curr);
  document.getElementById("badge-curr-summary").textContent = curr;
}
function unformatCatInput(input, catKey) { input.value = String((appState.manual_category_costs && appState.manual_category_costs[catKey]) || 0); input.select(); }
function commitCatInput(input, catKey) { appState.manual_category_costs[catKey] = Math.max(0, parseFloat(input.value.replace(/[^0-9.\-]/g, "")) || 0); recalculate(false); }
function onCurrencyOrDofChange(newCurr = null) {
  if (newCurr) appState.metadata.currency = newCurr;
  const dofEl = document.getElementById("ctrl-dof-rate");
  if (dofEl) appState.currency_control.dof_rate = parseFloat(dofEl.value) || 18.54;
  recalculate(false);
}
function onProtectionDaysChange() {
  const days = Math.max(0, parseFloat(document.getElementById("ctrl-prot-days").value) || 0);
  appState.currency_control.protection_days = days;
  appState.currency_control.projected_months = Math.round((days / 30) * 100) / 100;
  document.getElementById("ctrl-proj-months").value = appState.currency_control.projected_months;
  recalculate(false);
}
function onProjectedMonthsChange() {
  const months = Math.max(0, parseFloat(document.getElementById("ctrl-proj-months").value) || 0);
  appState.currency_control.projected_months = months;
  appState.currency_control.protection_days = Math.round(months * 30);
  document.getElementById("ctrl-prot-days").value = appState.currency_control.protection_days;
  recalculate(false);
}
async function fetchLiveDof(silent = false) {
  try {
    const resp = await fetch(`${API_BASE}/api/dof`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    const rate = parseFloat(data.rate ?? data.dof_rate);
    if (Number.isFinite(rate) && rate > 0) {
      appState.currency_control.dof_rate = rate;
      const inp = document.getElementById("ctrl-dof-rate");
      if (inp) inp.value = rate;
      const srcEl = document.getElementById("lbl-dof-source");
      if (srcEl) srcEl.textContent = `DOF en vivo: ${rate.toFixed(4)} (${data.source || "Banxico"})`;
      recalculate(false);
    }
  } catch (_) {
    if (!silent) alert("No se pudo consultar DOF.");
  }
}

function toggleReflectTravelInTop() { appState.travel_table.include_in_summary = document.getElementById("chk-reflect-travel-top").checked; recalculate(false); }
function applyGlobalPersonasDias() {
  const p = parseFloat(document.getElementById("trv-global-personas").value) || 0, d = parseFloat(document.getElementById("trv-global-dias").value) || 0;
  appState.travel_table.rows.forEach((r) => { if (r.multiplier === "persons_x_days") { r.persons_or_qty = p; r.days_or_hrs = d; } else if (r.multiplier === "persons_only") r.persons_or_qty = p; });
  recalculate(false);
}
function addTravelRow() {
  const p = parseFloat(document.getElementById("trv-global-personas").value) || 1, d = parseFloat(document.getElementById("trv-global-dias").value) || 1;
  appState.travel_table.rows.push({ concept: "Hospedaje / Hotel", detail: "Viáticos técnicos", cost_type: "Travel Expenses", unit_cost: 1600, currency: "MXN", persons_or_qty: p, days_or_hrs: d, multiplier: "persons_x_days" });
  recalculate(false);
}
function addQuickExtraRow(kind) {
  if (kind === "MT Service") appState.travel_table.rows.push({ concept: "Ingeniería MT en Sitio", detail: "Configuración Genetec / Enfoque", cost_type: "MT Service", unit_cost: appState.rates.mt_service_usd || 45, currency: "USD", persons_or_qty: 1, days_or_hrs: 8, multiplier: "persons_x_days" });
  else if (kind === "MT Cloud") appState.travel_table.rows.push({ concept: "Ingeniería Especializada Cloud/VMS", detail: "Arquitectura / Integración VMS", cost_type: "MT Service", unit_cost: appState.rates.mt_cloud_usd || 60, currency: "USD", persons_or_qty: 1, days_or_hrs: 8, multiplier: "persons_x_days" });
  else appState.travel_table.rows.push({ concept: "Renta Elevador / Flete / Extra", detail: "Plataforma articulada / Logística", cost_type: "Additional Expenses", unit_cost: 8500, currency: "MXN", persons_or_qty: 1, days_or_hrs: 1, multiplier: "unit_only" });
  recalculate(false);
}
function updateTravelRow(idx, field, val) { const r = appState.travel_table.rows[idx]; if (!r) return; r[field] = ["unit_cost", "persons_or_qty", "days_or_hrs"].includes(field) ? (parseFloat(val) || 0) : val; recalculate(false); }
function removeTravelRow(idx) { appState.travel_table.rows.splice(idx, 1); recalculate(false); }
function renderTravelTable(calc) {
  const tbody = document.getElementById("travel-rows-tbody"); if (!tbody) return;
  const rows = calc.calcTravelRows || [], curr = appState.metadata.currency || "USD";
  document.getElementById("lbl-total-viaticos").textContent = formatCurrency(calc.totalViaticosMxn, "MXN");
  document.getElementById("lbl-viaticos-prop-cost").textContent = formatCurrency(calc.totalViaticosPropCost, curr);
  document.getElementById("lbl-viaticos-prop-sale").textContent = formatCurrency(calc.totalViaticosPropSale, curr);
  if (!rows.length) { tbody.innerHTML = `<tr><td colspan="12" style="padding:10px;text-align:center;color:#64748B;">Sin renglones de viáticos o extras.</td></tr>`; return; }
  tbody.innerHTML = rows.map((r, idx) => {
    const cOpts = COST_TYPE_OPTIONS.map((ct) => `<option value="${ct}" ${r.cost_type === ct ? "selected" : ""}>${ct}</option>`).join("");
    return `<tr><td><input type="text" class="tbl-input" value="${escapeHtml(r.concept)}" onchange="updateTravelRow(${idx}, 'concept', this.value)"></td><td><input type="text" class="tbl-input" value="${escapeHtml(r.detail || "")}" onchange="updateTravelRow(${idx}, 'detail', this.value)"></td><td><select class="tbl-input" onchange="updateTravelRow(${idx}, 'cost_type', this.value)">${cOpts}</select></td><td><input type="number" class="tbl-input" style="text-align:right;" step="any" value="${r.unit_cost}" onchange="updateTravelRow(${idx}, 'unit_cost', this.value)"></td><td><select class="tbl-input" onchange="updateTravelRow(${idx}, 'currency', this.value)"><option value="MXN" ${r.currency === "MXN" ? "selected" : ""}>MXN</option><option value="USD" ${r.currency === "USD" ? "selected" : ""}>USD</option></select></td><td><input type="number" class="tbl-input" style="text-align:center;" step="any" value="${r.persons_or_qty}" onchange="updateTravelRow(${idx}, 'persons_or_qty', this.value)"></td><td><input type="number" class="tbl-input" style="text-align:center;" step="any" value="${r.days_or_hrs}" onchange="updateTravelRow(${idx}, 'days_or_hrs', this.value)"></td><td><select class="tbl-input" onchange="updateTravelRow(${idx}, 'multiplier', this.value)"><option value="persons_x_days" ${r.multiplier === "persons_x_days" ? "selected" : ""}>Pers × Días</option><option value="persons_only" ${r.multiplier === "persons_only" ? "selected" : ""}>Solo Pers/Cant</option><option value="days_only" ${r.multiplier === "days_only" ? "selected" : ""}>Solo Días</option><option value="unit_only" ${r.multiplier === "unit_only" ? "selected" : ""}>Monto Único</option></select></td><td style="text-align:right;">${formatCurrency(r.row_total_mxn, "MXN")}</td><td style="text-align:right;">${formatCurrency(r.row_prop_cost, curr)}</td><td style="text-align:right;font-weight:700;color:#0284C7;">${formatCurrency(r.row_prop_sale, curr)}</td><td><button type="button" onclick="removeTravelRow(${idx})" style="color:#DC2626;background:none;border:none;cursor:pointer;">✕</button></td></tr>`;
  }).join("");
}
function updateExtrasTargetDropdown() { const sel = document.getElementById("sel-target-item-for-extras"); if (sel) sel.innerHTML = (appState.items || []).map((it, idx) => `<option value="${idx}">${it.code} - ${escapeHtml(String(it.description || "").slice(0, 30))}</option>`).join(""); }
function sumExtrasIntoSelectedItem() {
  const idx = parseInt(document.getElementById("sel-target-item-for-extras")?.value || "-1", 10);
  if (idx < 0 || !appState.items[idx] || !lastCalcResult) return;
  const addUsd = appState.metadata.currency === "USD" ? lastCalcResult.totalViaticosPropCost : (lastCalcResult.totalViaticosPropCost / lastCalcResult.tcDllsMxn);
  appState.items[idx].base_cost_usd = Math.round((parseFloat(appState.items[idx].base_cost_usd || 0) + addUsd) * 100) / 100; recalculate(false);
}
function pushTravelRowsToMainItems() {
  if (!lastCalcResult || !lastCalcResult.calcTravelRows.length) return;
  lastCalcResult.calcTravelRows.forEach((r) => {
    appState.items.push({ section: 1, code: `1.${appState.items.length + 1}`, vendor: "MTnet Services", description: `${r.concept}${r.detail ? " — " + r.detail : ""}`, part_number: "MT-EXTRA", qty: 1, unit: "srv", cost_type: r.cost_type || "Travel Expenses", base_cost_usd: r.currency === "USD" ? r.row_total_orig : 0, base_cost_mxn: r.currency === "MXN" ? r.row_total_orig : 0, sub_costs_usd: [], sub_costs_mxn: [], gp_var: 0, cost_var: 0 });
  });
  appState.travel_table.rows = []; recalculate(false);
}

function autoComposeProjectSaveName(force = false) {
  const quoteVal = (document.getElementById("meta-quote-id")?.value ?? appState.metadata.quote_id ?? "").trim();
  const projVal = (document.getElementById("meta-project")?.value ?? appState.metadata.project ?? "").trim();
  const aliasEl = document.getElementById("meta-alias");
  if (!force && appState._manualAlias) return;
  const composed = window.MTnetProjects ? window.MTnetProjects.composeSaveName(quoteVal, projVal) : (quoteVal && projVal ? `${quoteVal} - ${projVal}` : quoteVal || projVal);
  if (force) appState._manualAlias = false;
  appState.alias = composed;
  if (aliasEl) aliasEl.value = composed;
}

function handleManualAliasChange() {
  const aliasEl = document.getElementById("meta-alias");
  const curVal = aliasEl ? aliasEl.value : "";
  const quoteVal = (document.getElementById("meta-quote-id")?.value ?? appState.metadata.quote_id ?? "").trim();
  const projVal = (document.getElementById("meta-project")?.value ?? appState.metadata.project ?? "").trim();
  appState.alias = curVal;
  appState._manualAlias = window.MTnetProjects ? !window.MTnetProjects.isAutoSaveName(curVal, quoteVal, projVal, false) : Boolean(curVal.trim());
}

function handleProjectDescChange() {
  syncStateFromUI();
  autoComposeProjectSaveName(false);
}

function handleManualQuoteIdChange() {
  if (appState && appState.metadata) appState.metadata._manualFolio = true;
  syncStateFromUI();
  autoComposeProjectSaveName(false);
}

function autoCalculateQuoteId(force = false) {
  const comp = (document.getElementById("meta-company")?.value ?? appState.metadata.company ?? "").trim();
  const el = document.getElementById("meta-quote-id");
  const cur = el ? el.value.trim() : (appState.metadata.quote_id || "");
  const rev = window.MTnetProjects ? window.MTnetProjects.parseFolioRevision(cur) : { major: "A", minor: 1 };
  const newFolio = window.MTnetProjects ? window.MTnetProjects.calculateFolio(comp, rev.major, rev.minor) : cur;
  if (force && appState.metadata) appState.metadata._manualFolio = false;
  appState.metadata.quote_id = newFolio;
  if (el) el.value = newFolio;
  autoComposeProjectSaveName(false);
}
function handleCompanyChange() {
  syncStateFromUI();
  const el = document.getElementById("meta-quote-id");
  const cur = el ? el.value.trim() : "";
  const canAuto = window.MTnetProjects
    ? window.MTnetProjects.isAutoReplaceableFolio(cur, Boolean(appState.metadata?._manualFolio))
    : (!cur || !appState.metadata._manualFolio);
  if (canAuto) {
    autoCalculateQuoteId(false);
  }
}
function bumpQuoteRevision(kind) {
  const el = document.getElementById("meta-quote-id");
  const cur = (el ? el.value : appState.metadata.quote_id || "").trim();
  const comp = (document.getElementById("meta-company")?.value || appState.metadata.company || "").trim();
  const q = window.MTnetProjects ? window.MTnetProjects.bumpFolio(cur, comp, kind).folio : cur;
  appState.metadata.quote_id = q;
  if (el) el.value = q;
  autoComposeProjectSaveName(false);
}

async function importPunctualQuoteFile() {
  const f = document.getElementById("supplier-quote-file")?.files?.[0];
  if (!f) { alert("Selecciona un archivo de cotización."); return; }
  const fd = new FormData(); fd.append("file", f); fd.append("default_currency", "AUTO");
  const resp = await fetch(`${API_BASE}/api/parse-quote`, { method: "POST", body: fd });
  const data = await resp.json();
  if (!resp.ok) { alert(data.detail || "No se pudo analizar."); return; }
  _appendParsedItems(data.items || [], data.detected_currency || "USD");
}
async function importPunctualQuoteText() {
  const txt = document.getElementById("supplier-quote-text")?.value?.trim();
  if (!txt) return;
  const fd = new FormData(); fd.append("raw_text", txt); fd.append("default_currency", "AUTO");
  const resp = await fetch(`${API_BASE}/api/parse-quote`, { method: "POST", body: fd });
  const data = await resp.json();
  if (!resp.ok) { alert(data.detail || "No se pudo analizar."); return; }
  _appendParsedItems(data.items || [], data.detected_currency || "USD");
}
function _appendParsedItems(items, curr) {
  if (!items.length) { alert("No se detectaron partidas."); return; }
  items.forEach((it) => {
    const uc = parseFloat(it.unit_cost || 0);
    appState.items.push({ section: 1, code: `1.${appState.items.length + 1}`, vendor: it.vendor || "Proveedor", description: it.description || it.part_number, part_number: it.part_number || "", qty: parseFloat(it.qty || 1), unit: it.unit || "pza", cost_type: it.cost_type || "Material", base_cost_usd: curr === "USD" ? uc : 0, base_cost_mxn: curr === "MXN" ? uc : 0, sub_costs_usd: [], sub_costs_mxn: [], gp_var: 0, cost_var: 0 });
  });
  recalculate(false);
  alert(`✅ Se agregaron ${items.length} partida(s).`);
}

// ---------------------------------------------------------------------------
// Listas de Precios & Descuentos
// ---------------------------------------------------------------------------
async function uploadPriceList() {
  const file = document.getElementById("pl-file")?.files?.[0];
  if (!file) { alert("Selecciona un archivo de lista de precios (.xlsx, .csv o .pdf)."); return; }
  const brand = document.getElementById("pl-brand").value.trim() || "General";
  const currency = document.getElementById("pl-currency").value || "USD";
  const fd = new FormData(); fd.append("file", file); fd.append("brand_or_supplier", brand); fd.append("name", `Lista ${brand} (${file.name})`); fd.append("currency", currency);
  const resEl = document.getElementById("pl-upload-result");
  resEl.innerHTML = `<span style="color:#0369A1;">⏳ Procesando...</span>`;
  try {
    const resp = await fetch(`${API_BASE}/api/cctv/pricelists/upload`, { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo procesar");
    const d = data.diff_summary || {};
    resEl.innerHTML = `<span style="color:#059669;font-weight:700;">✅ ${data.price_list.items_count} SKUs · Nuevos: ${d.new} · ↑: ${d.up} · ↓: ${d.down}</span>`;
    await refreshPriceListsUI();
    if (state.cameras.length) await runCctvCalculation();
  } catch (err) { resEl.innerHTML = `<span style="color:#DC2626;font-weight:700;">❌ ${escapeHtml(err.message)}</span>`; }
}
async function refreshPriceListsUI() {
  const box = document.getElementById("pl-list-container"); if (!box) return;
  try {
    const resp = await fetch(`${API_BASE}/api/cctv/pricelists`), data = await resp.json(), lists = data.price_lists || [];
    if (!lists.length) { box.innerHTML = `<div style="color:#64748B;">Sin listas subidas (precios de referencia).</div>`; return; }
    box.innerHTML = lists.map((pl) => `<div style="display:flex;justify-content:space-between;align-items:center;padding:3px 6px;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:4px;margin-bottom:3px;"><span><strong>${escapeHtml(pl.brand_or_supplier)}</strong> · ${escapeHtml(pl.filename)} (${pl.items_count})</span><button type="button" onclick="deletePriceList('${pl.id}')" style="color:#DC2626;background:none;border:none;cursor:pointer;">🗑️</button></div>`).join("");
  } catch (_) {}
}
async function deletePriceList(id) { await fetch(`${API_BASE}/api/cctv/pricelists/${id}`, { method: "DELETE" }); await refreshPriceListsUI(); if (state.cameras.length) await runCctvCalculation(); }

async function saveDiscountRule() {
  const rule_type = document.getElementById("disc-type").value, target = document.getElementById("disc-target").value.trim(), discount_pct = parseFloat(document.getElementById("disc-pct").value);
  if (!target || Number.isNaN(discount_pct)) { alert("Indica marca o SKU y % descuento."); return; }
  await fetch(`${API_BASE}/api/cctv/discounts`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ rule_type, brand: rule_type === "brand" ? target : "", sku: rule_type === "sku" ? target : "", discount_pct }) });
  document.getElementById("disc-target").value = ""; document.getElementById("disc-pct").value = "";
  await refreshDiscountRulesUI();
  if (state.cameras.length) await runCctvCalculation();
}
async function refreshDiscountRulesUI() {
  const box = document.getElementById("disc-rules-container"); if (!box) return;
  try {
    const resp = await fetch(`${API_BASE}/api/cctv/discounts`), data = await resp.json(), rules = data.discounts || [];
    if (!rules.length) { box.innerHTML = `<div style="color:#64748B;">Sin descuentos contractuales configurados.</div>`; return; }
    box.innerHTML = rules.map((r) => `<div style="display:flex;justify-content:space-between;align-items:center;padding:3px 6px;background:#F0FDF4;border:1px solid #BBF7D0;border-radius:4px;margin-bottom:3px;"><span><strong>${r.rule_type === "sku" ? `SKU: ${escapeHtml(r.sku)}` : `Marca: ${escapeHtml(r.brand)}`}</strong> → <strong style="color:#166534;">-${r.discount_pct}%</strong></span><button type="button" onclick="deleteDiscountRule('${encodeURIComponent(r.rule_key)}')" style="color:#DC2626;background:none;border:none;cursor:pointer;">🗑️</button></div>`).join("");
  } catch (_) {}
}
async function deleteDiscountRule(k) { await fetch(`${API_BASE}/api/cctv/discounts/${k}`, { method: "DELETE" }); await refreshDiscountRulesUI(); if (state.cameras.length) await runCctvCalculation(); }

// ---------------------------------------------------------------------------
// Captura 2D, Render 3D y Descarga
// ---------------------------------------------------------------------------
function captureCctvBlueprintSnapshot() {
  const canvas = document.getElementById("cctv-canvas"); if (!canvas) return;
  drawCctvCanvas(); state.blueprintSnapshotB64 = canvas.toDataURL("image/png");
  const img = document.getElementById("preview-2d-blueprint"); if (img) img.src = state.blueprintSnapshotB64;
}
async function checkCctvAiStatus() {
  try {
    const resp = await fetch(`${API_BASE}/api/ai-status`), data = await resp.json();
    const el = document.getElementById("cctv-ai-status-bar");
    if (el) el.textContent = data.configured ? `🟢 IA Gemini activa (${data.text_model || "Gemini"}) lista para render 3D.` : "🟡 Motor interno MTnet listo si no hay API key.";
  } catch (_) {}
}
async function generateCctvHyperrealisticRender() {
  if (!appState.items.length && state.cameras.length) await runCctvCalculation();
  const btn = document.getElementById("btn-gen-3d-cctv"), statusEl = document.getElementById("cctv-ai-status-bar");
  btn.disabled = true; btn.textContent = "⏳ Generando render 3D...";
  const sum = state.lastDesign?.summary || {}, camModels = [...new Set(state.cameras.map((c) => c.model))].join(", ") || "Axis IP";
  try {
    const resp = await fetch(`${API_BASE}/api/diagram-jobs`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: "hyperrealistic", metadata: appState.metadata, items: appState.items,
        diagram_description: `Arquitectura física hiperrealista 3D de sistema CCTV empresarial con ${sum.total_cameras || state.cameras.length} cámaras IP (${camModels}), switches PoE+, enlaces fibra/radio/solar, plataforma VMS Genetec Security Center, servidor ${sum.recommended_server || "Dell PowerEdge / Streamvault"} (${sum.raw_storage_tb || 32} TB brutos) y consola Security Desk.`,
        annexes: appState.annexes || {},
      }),
    });
    const job = await resp.json();
    if (!resp.ok) throw new Error(job.detail || "Error iniciando render 3D");
    const poll = setInterval(async () => {
      const r = await fetch(`${API_BASE}/api/diagram-jobs/${job.job_id}`), st = await r.json();
      statusEl.textContent = `⏳ ${st.progress || 10}% — ${st.message || "Renderizando..."}`;
      if (st.status === "completed") {
        clearInterval(poll); btn.disabled = false; btn.textContent = "✨ Regenerar Render 3D";
        state.hyperRenderB64 = st.image_base64;
        const imgEl = document.getElementById("preview-3d-render"); imgEl.src = st.image_base64; imgEl.style.display = "block";
        document.getElementById("preview-3d-placeholder").style.display = "none"; statusEl.textContent = "✅ Render 3D hiperrealista listo.";
      } else if (st.status === "failed") {
        clearInterval(poll); btn.disabled = false; btn.textContent = "✨ Generar Imagen Hiperrealista 3D"; statusEl.textContent = `❌ ${st.error || "Falló el render."}`;
      }
    }, 1500);
  } catch (err) { btn.disabled = false; btn.textContent = "✨ Generar Imagen Hiperrealista 3D"; statusEl.textContent = `❌ ${err.message}`; }
}

async function downloadCctvDeliverable(fmt) {
  syncStateFromUI(); captureCctvBlueprintSnapshot();
  const choice = document.querySelector('input[name="export-img-choice"]:checked')?.value || "blueprint";
  const chosenImg = choice === "render3d" && state.hyperRenderB64 ? state.hyperRenderB64 : state.blueprintSnapshotB64;
  const resp = await fetch(`${API_BASE}/api/cctv/generate/${fmt}`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      cctv_design: { summary: state.lastDesign?.summary || { total_cameras: state.cameras.length }, bom_items: appState.items, architecture_image: chosenImg, currency_control: appState.currency_control, gp_config: appState.gp_config, manual_category_costs: appState.manual_category_costs, travel_table: appState.travel_table },
      metadata: { ...appState.metadata, architecture_image: chosenImg, currency_control: appState.currency_control, gp_config: appState.gp_config, manual_category_costs: appState.manual_category_costs, travel_table: appState.travel_table },
    }),
  });
  if (!resp.ok) { const err = await resp.json().catch(() => ({})); alert(`Error generando entregable: ${err.detail || resp.status}`); return; }
  const blob = await resp.blob(), extMap = { excel: "xlsm", word: "docx", pptx: "pptx", all: "zip" };
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `${appState.metadata.quote_id || "CCTV-A01"}_CCTV.${extMap[fmt] || "zip"}`; document.body.appendChild(a); a.click(); a.remove();
}

// ---------------------------------------------------------------------------
// Guardar / Abrir Proyectos
// ---------------------------------------------------------------------------
function confirmNewCctvProject() {
  if (!confirm("¿Iniciar un proyecto CCTV nuevo?")) return;
  state.projectId = null; state.zones = []; state.cameras = []; state.idfs = []; state.walls = []; state.routes = []; state.blindSpots = []; state.selectedCamId = null; state.lastDesign = null; state.hyperRenderB64 = null;
  appState._manualAlias = false;
  appState.metadata.company = "";
  appState.metadata.project = "";
  appState.metadata._manualFolio = false;
  appState.metadata.quote_id = window.MTnetProjects ? window.MTnetProjects.calculateFolio("") : "CCTV-A01";
  appState.alias = window.MTnetProjects ? window.MTnetProjects.composeSaveName(appState.metadata.quote_id, "") : appState.metadata.quote_id;
  appState.items = []; appState.travel_table.rows = []; appState.manual_category_costs = DEFAULT_MANUAL_CATS();
  document.getElementById("cctv-engineering-note").style.display = "none";
  populateFinancialUIFromAppState();
  recalculate(false); renderZoneListSidebar(); renderRouteListSidebar(); renderCctvInspector(); renderCameraListSidebar(); drawCctvCanvas();
}
async function saveCurrentCctvProject() {
  syncStateFromUI();
  if (!String(appState.alias || "").trim() && window.MTnetProjects) {
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
    const aliasEl = document.getElementById("meta-alias");
    if (aliasEl) aliasEl.value = appState.alias;
  }
  const payload = {
    id: state.projectId, project_id: state.projectId, alias: appState.alias || "",
    metadata: { ...appState.metadata, module: "cctv" },
    currency_control: appState.currency_control, gp_config: appState.gp_config, manual_category_costs: appState.manual_category_costs,
    travel_table: appState.travel_table, items: appState.items, annexes: appState.annexes,
    cctv_state: {
      projectMode: state.projectMode,
      cameraBrand: document.getElementById("pref-camera-brand")?.value || "Axis",
      cameraBrandCustom: document.getElementById("pref-camera-brand-custom")?.value || "",
      vmsPlatform: document.getElementById("pref-vms-platform")?.value || "genetec",
      vmsCustomName: document.getElementById("pref-vms-custom")?.value || "",
      vmsMode: document.getElementById("pref-vms-mode")?.value || "new",
      vmsResearch: state.vmsResearch || null,
      surveyMode: state.surveyMode, scaleCalibrated: state.scaleCalibrated, scalePxPerMeter: state.scalePxPerMeter,
      zones: state.zones, cameras: state.cameras, idfs: state.idfs, walls: state.walls, routes: state.routes,
      planBase64: state.planBase64, planFilename: state.planFilename,
      storageConfig: _collectStorageConfig(), hyperRenderB64: state.hyperRenderB64,
    },
  };
  try {
    const resp = await fetch(`${API_BASE}/api/projects`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo guardar");
    state.projectId = data.id || data.project?.id || state.projectId;
    if (typeof data.alias === "string") appState.alias = data.alias;
    alert(`✅ Proyecto CCTV guardado. Folio: ${data.quote_id || appState.metadata.quote_id || ""}${appState.alias ? ` (${appState.alias})` : ""}`);
  } catch (err) { alert(`Error guardando: ${err.message}`); }
}

let cachedSavedCctvProjects = [];

function filterSavedCctvProjects(val) {
  const q = (val || "").toLowerCase().trim();
  const filtered = q
    ? cachedSavedCctvProjects.filter((p) =>
        window.MTnetProjects
          ? window.MTnetProjects.matchesSearch(p, q)
          : (p.alias || "").toLowerCase().includes(q) || (p.quote_id || "").toLowerCase().includes(q) || (p.company || "").toLowerCase().includes(q) || (p.project || "").toLowerCase().includes(q)
      )
    : cachedSavedCctvProjects;
  renderSavedCctvList(filtered);
}

window._onMtCctvProjectRenamed = function (pid, res) {
  cachedSavedCctvProjects = cachedSavedCctvProjects.map((item) =>
    item.id === pid ? { ...item, alias: res.alias ?? item.alias ?? "", project: res.project || item.project, updated_at: res.updated_at || item.updated_at } : item
  );
  if (state.projectId === pid) {
    appState.alias = res.alias || "";
    const aliasEl = document.getElementById("meta-alias");
    if (aliasEl) aliasEl.value = appState.alias;
    appState._manualAlias = window.MTnetProjects
      ? !window.MTnetProjects.isAutoSaveName(appState.alias, appState.metadata?.quote_id, res.project || appState.metadata?.project, false)
      : Boolean(appState.alias);
    if (res.project) {
      appState.metadata.project = res.project;
      const el = document.getElementById("meta-project");
      if (el) el.value = res.project;
      const el1 = document.getElementById("cctv-project");
      if (el1) el1.value = res.project;
    }
  }
  filterSavedCctvProjects(document.getElementById("input-search-cctv-projects")?.value || "");
};

function renderSavedCctvList(projects) {
  const listEl = document.getElementById("saved-cctv-list");
  if (!listEl) return;
  if (!projects.length) { listEl.innerHTML = `<div style="color:#64748B;">No hay proyectos guardados.</div>`; return; }
  listEl.innerHTML = projects.map((p) => {
    const aliasBadge = window.MTnetProjects ? window.MTnetProjects.buildAliasBadgeHtml(p) : "";
    const renameBtn = window.MTnetProjects ? window.MTnetProjects.buildRenameButtonHtml(p.id) : "";
    const renameEditor = window.MTnetProjects ? window.MTnetProjects.buildRenameEditorHtml(p, "_onMtCctvProjectRenamed") : "";
    return `<div style="padding:10px 12px;border:1px solid #CBD5E1;border-radius:8px;background:#FFFFFF;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
        <div style="flex:1;min-width:0;">${aliasBadge}<div><strong>${escapeHtml(p.quote_id)}</strong> — ${escapeHtml(p.company)}</div><div style="font-size:11.5px;color:#64748B;">${escapeHtml(p.project)} · ${p.items_count} partidas</div></div>
        <div style="display:flex;gap:6px;align-items:center;">${renameBtn}<button type="button" onclick="loadSavedCctvProject('${p.id}')" class="tool-btn active">Cargar</button><button type="button" onclick="deleteSavedCctvProject('${p.id}', event)" style="background:#FFFFFF;color:#DC2626;border:1px solid #FECACA;border-radius:6px;padding:5px 8px;cursor:pointer;" title="Eliminar proyecto">🗑️</button></div>
      </div>
      ${renameEditor}
    </div>`;
  }).join("");
}

async function openSavedCctvProjects() {
  const modal = document.getElementById("modal-saved-cctv"), listEl = document.getElementById("saved-cctv-list");
  modal.style.display = "flex"; listEl.innerHTML = "Cargando...";
  try {
    const resp = await fetch(`${API_BASE}/api/projects`), data = await resp.json(), projects = data.projects || [];
    cachedSavedCctvProjects = projects;
    filterSavedCctvProjects(document.getElementById("input-search-cctv-projects")?.value || "");
  } catch (err) { listEl.innerHTML = `Error: ${escapeHtml(err.message)}`; }
}

async function deleteSavedCctvProject(pid, event) {
  if (event) event.stopPropagation();
  if (!confirm("¿Seguro que deseas eliminar este proyecto guardado?")) return;
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${pid}`, { method: "DELETE" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    await openSavedCctvProjects();
  } catch (err) { alert(`Error eliminando: ${err.message}`); }
}

async function loadSavedCctvProject(pid) {
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${pid}`), data = await resp.json(), p = data.project || data;
    const src = (p && p.payload && typeof p.payload === "object") ? p.payload : p;
    state.projectId = p.id || pid;
    appState.alias = p.alias || src.alias || "";
    Object.assign(appState.metadata, src.metadata || {});
    appState._manualAlias = window.MTnetProjects
      ? !window.MTnetProjects.isAutoSaveName(appState.alias, appState.metadata?.quote_id, appState.metadata?.project, false)
      : Boolean(appState.alias);
    if (!appState.alias && window.MTnetProjects) {
      appState.alias = window.MTnetProjects.composeSaveName(appState.metadata?.quote_id, appState.metadata?.project);
    }
    if (src.currency_control) Object.assign(appState.currency_control, src.currency_control);
    if (src.gp_config) Object.assign(appState.gp_config, src.gp_config);
    if (src.manual_category_costs) appState.manual_category_costs = src.manual_category_costs;
    if (src.travel_table) appState.travel_table = src.travel_table;
    if (Array.isArray(src.items)) appState.items = src.items;
    const cs = src.cctv_state;
    if (cs) {
      setProjectMode(cs.projectMode || "new_plant");
      if (cs.cameraBrand && document.getElementById("pref-camera-brand")) document.getElementById("pref-camera-brand").value = cs.cameraBrand;
      if (cs.cameraBrandCustom && document.getElementById("pref-camera-brand-custom")) document.getElementById("pref-camera-brand-custom").value = cs.cameraBrandCustom;
      if (cs.vmsPlatform && document.getElementById("pref-vms-platform")) document.getElementById("pref-vms-platform").value = cs.vmsPlatform;
      if (cs.vmsCustomName && document.getElementById("pref-vms-custom")) document.getElementById("pref-vms-custom").value = cs.vmsCustomName;
      if (cs.vmsMode && document.getElementById("pref-vms-mode")) document.getElementById("pref-vms-mode").value = cs.vmsMode;
      state.vmsResearch = cs.vmsResearch || null;
      onCameraBrandOrVmsChange();
      state.surveyMode = cs.surveyMode || "plan"; state.scaleCalibrated = Boolean(cs.scaleCalibrated); state.scalePxPerMeter = Number(cs.scalePxPerMeter || 20);
      state.zones = cs.zones || []; state.cameras = cs.cameras || []; state.idfs = cs.idfs || []; state.walls = cs.walls || []; state.routes = cs.routes || [];
      state.planBase64 = cs.planBase64 || null; state.planFilename = cs.planFilename || ""; state.hyperRenderB64 = cs.hyperRenderB64 || null;
      if (state.planBase64) { const img = new Image(); img.onload = () => { state.planImage = img; drawCctvCanvas(); }; img.src = state.planBase64; }
    }
    document.getElementById("modal-saved-cctv").style.display = "none";
    populateFinancialUIFromAppState(); recalculate(false); updateCctvScaleBadge(); renderZoneListSidebar(); renderRouteListSidebar(); renderCameraListSidebar(); renderCctvInspector(); drawCctvCanvas();
  } catch (err) { alert(`Error cargando: ${err.message}`); }
}

// ---------------------------------------------------------------------------
// Consorcio Multiagente CCTV y Verificador de Fichas Técnicas
// ---------------------------------------------------------------------------
function openCctvAgentsModal(autoRun = false) {
  const modal = document.getElementById("modal-cctv-agents");
  if (modal) modal.style.display = "flex";
  refreshCctvVectorStats();
  if (autoRun) {
    runCctvMultiAgentReview(false);
  }
}

function _updateCctvVectorBadge(stats) {
  const badge = document.getElementById("cctv-vector-stats-badge");
  if (!badge || !stats) return;
  const mdl = Array.isArray(stats.embedding_models) && stats.embedding_models.length ? stats.embedding_models[0] : "local";
  badge.textContent = `🧠 BD Vectorial: ${Number(stats.total_vectors || 0)} vectores (${mdl})`;
}

async function refreshCctvVectorStats() {
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/stats?domain=cctv`);
    if (resp.ok) _updateCctvVectorBadge(await resp.json());
  } catch (_) {}
}

async function refreshCctvStandardsVectors() {
  _appendCctvAgentLog("📚 Consultando fuentes oficiales IEC / Genetec / Axis para actualizar BD Vectorial CCTV...", "#38BDF8");
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/refresh-standards`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ domain: "cctv", force_web: true }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudieron actualizar estándares CCTV");
    if (data.vector_stats) _updateCctvVectorBadge(data.vector_stats);
    _appendCctvAgentLog(`✅ ${data.message}`, "#34D399");
  } catch (err) {
    _appendCctvAgentLog(`⚠ Error actualizando estándares: ${err.message}`, "#F87171");
  }
}

async function uploadCctvVectorDoc() {
  const input = document.getElementById("cctv-vector-doc-file");
  const statusEl = document.getElementById("cctv-vector-upload-status");
  if (!input?.files?.length) {
    alert("Selecciona un PDF, TXT, MD o HTML técnico para indexar en CCTV.");
    return;
  }
  const fd = new FormData();
  fd.append("file", input.files[0]);
  fd.append("domain", "cctv");
  if (statusEl) {
    statusEl.style.color = "#1D4ED8";
    statusEl.textContent = "⏳ Indexando...";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/upload-doc`, { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Error indexando documento");
    if (data.vector_stats) _updateCctvVectorBadge(data.vector_stats);
    if (statusEl) {
      statusEl.style.color = "#065F46";
      statusEl.textContent = `✅ ${data.filename}: ${data.chunks_created || 0} chunks`;
    }
    _appendCctvAgentLog(`🧠 '${data.filename}' indexado en BD Vectorial CCTV (${data.chunks_created || 0} chunks).`, "#34D399");
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = "#DC2626";
      statusEl.textContent = `❌ ${err.message}`;
    }
  }
}

function closeCctvAgentsModal() {
  const modal = document.getElementById("modal-cctv-agents");
  if (modal) modal.style.display = "none";
}

function _appendCctvAgentLog(text, color = "#E2E8F0") {
  const term = document.getElementById("cctv-agent-terminal");
  if (!term) return;
  const line = document.createElement("div");
  line.style.color = color;
  line.textContent = `[${new Date().toLocaleTimeString()}] ${text}`;
  term.appendChild(line);
  term.scrollTop = term.scrollHeight;
}

function _renderCctvDatasheetTable(items) {
  const wrap = document.getElementById("cctv-datasheet-table-wrap");
  if (!wrap) return;
  if (!Array.isArray(items) || !items.length) {
    wrap.innerHTML = `<div style="padding:10px;color:#64748B;">No hay modelos verificados aún.</div>`;
    return;
  }
  const rows = items.map((it) => {
    const st = String(it.lifecycle_status || "unverified").toLowerCase();
    const badge = st === "active"
      ? `<span style="background:#DCFCE7;color:#166534;padding:2px 6px;border-radius:4px;font-weight:700;">✓ Vigente</span>`
      : (st === "eol"
          ? `<span style="background:#FEE2E2;color:#991B1B;padding:2px 6px;border-radius:4px;font-weight:700;">⚠ EOL${it.replacement_sku ? ` → ${escapeHtml(it.replacement_sku)}` : ""}</span>`
          : `<span style="background:#FEF3C7;color:#92400E;padding:2px 6px;border-radius:4px;font-weight:700;">Local</span>`);
    const sp = it.specs || {};
    const optTxt = `${sp.resolution_mp || "?"}MP · ${sp.hfov_min_deg || "?"}–${sp.hfov_max_deg || "?"}° · ${sp.poe_watts || "?"}W`;
    const safeUrl = /^https?:\/\//i.test(String(it.source_url || "")) ? escapeHtml(it.source_url) : "";
    const srcLink = safeUrl ? `<a href="${safeUrl}" target="_blank" rel="noopener" style="color:#0057FE;font-weight:700;">↗ Ficha</a>` : `<span style="color:#92400E;font-weight:700;">Sin validar</span>`;
    return `<tr style="border-bottom:1px solid #E2E8F0;">
      <td style="padding:6px 8px;font-weight:700;">${escapeHtml(it.sku || "")}</td>
      <td style="padding:6px 8px;">${escapeHtml(it.brand || "")}</td>
      <td style="padding:6px 8px;">${badge}</td>
      <td style="padding:6px 8px;">${escapeHtml(optTxt)}</td>
      <td style="padding:6px 8px;">${srcLink}</td>
    </tr>`;
  }).join("");
  wrap.innerHTML = `<table style="width:100%;border-collapse:collapse;">
    <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
      <th style="padding:6px 8px;">Modelo / SKU</th><th style="padding:6px 8px;">Marca</th><th style="padding:6px 8px;">Vigencia</th><th style="padding:6px 8px;">Óptica / PoE</th><th style="padding:6px 8px;">Fuente</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

async function runCctvDatasheetCheck(forceRefresh = false, silent = false) {
  const resolvedBrand = _getResolvedCameraBrand();
  const vms = _getResolvedVmsInfo();
  const camModels = Array.from(new Set((state.cameras || []).map((c) => c.model).filter(Boolean)));
  if (!silent) _appendCctvAgentLog(`🔍 Verificando fichas técnicas CCTV (${resolvedBrand}, ${camModels.length ? camModels.length + " modelo(s) en plano" : "catálogo marca"})...`, "#38BDF8");
  try {
    const resp = await fetch(`${API_BASE}/api/cctv/verify-datasheets`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        camera_brand: resolvedBrand,
        vms_platform: vms.key,
        camera_models: camModels.length ? camModels : null,
        force_refresh: forceRefresh,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudieron verificar fichas CCTV");
    _renderCctvDatasheetTable(data.items || []);
    const verifiedLinks = (data.items || []).filter((it) => it.source_url).map((it) => ({
      part_number: it.sku || "",
      brand: it.brand || "",
      category: it.category || "Cámara CCTV",
      doc_url: it.source_url || "",
      verified: it.lifecycle_status === "active" && !!it.is_fresh,
      lifecycle_status: it.lifecycle_status || "unverified",
      replacement_sku: it.replacement_sku || "",
      source_type: it.source_summary || "Verificado en Web (OEM)",
    }));
    if (verifiedLinks.length) {
      const merged = [...verifiedLinks];
      (state.officialLinks || []).forEach((old) => {
        if (!merged.some((m) => String(m.part_number).toUpperCase() === String(old.part_number).toUpperCase())) {
          merged.push(old);
        }
      });
      state.officialLinks = merged;
      renderCctvOfficialLinks(merged);
    }
    _appendCctvAgentLog(`✅ ${data.message}`, "#34D399");
    if (data.vector_stats) _updateCctvVectorBadge(data.vector_stats);
    await loadCameraModels();
    return data;
  } catch (err) {
    _appendCctvAgentLog(`⚠ Error verificando fichas: ${err.message}`, "#F87171");
    return null;
  }
}

function renderCctvOfficialLinks(linksOverride = null) {
  const pill = document.getElementById("cctv-links-summary-pill");
  const body = document.getElementById("cctv-official-links-body");
  if (!body) return;
  const links = Array.isArray(linksOverride) && linksOverride.length
    ? linksOverride
    : (state.officialLinks || state.lastDesign?.official_links || []);
  if (!links.length) {
    if (pill) pill.textContent = "Pendiente";
    body.innerHTML = `<div style="color:#64748B;">Calcula el BOM en el Paso 2 o presiona «Verificar Fichas» para ver los enlaces a hojas técnicas oficiales de los equipos cotizados.</div>`;
    return;
  }
  const verCount = links.filter((l) => l.verified).length;
  if (pill) pill.textContent = `${links.length} modelo(s) · ${verCount} verif. en Web`;
  const rows = links.map((l) => {
    const badge = l.verified
      ? `<span style="background:#DCFCE7;color:#166534;padding:2px 6px;border-radius:4px;font-weight:700;font-size:10.5px;">✓ Verificada Web</span>`
      : `<span style="background:#E0F2FE;color:#0369A1;padding:2px 6px;border-radius:4px;font-weight:700;font-size:10.5px;">🌐 Portal OEM</span>`;
    const linkBtn = l.doc_url
      ? `<a href="${escapeHtml(l.doc_url)}" target="_blank" rel="noopener" style="color:#1D4ED8;font-weight:700;text-decoration:none;white-space:nowrap;">↗ Ficha Oficial</a>`
      : "—";
    return `<tr style="border-bottom:1px solid #E2E8F0;">
      <td style="padding:6px 8px;font-family:monospace;font-weight:700;">${escapeHtml(l.part_number || "")}</td>
      <td style="padding:6px 8px;">${escapeHtml(l.brand || "")}</td>
      <td style="padding:6px 8px;">${escapeHtml(l.category || "")}</td>
      <td style="padding:6px 8px;">${badge}</td>
      <td style="padding:6px 8px;text-align:right;">${linkBtn}</td>
    </tr>`;
  }).join("");
  body.innerHTML = `<div class="table-responsive"><table class="mt-table" style="margin:0;">
    <thead><tr><th>Modelo / SKU</th><th>Marca</th><th>Categoría</th><th>Estado</th><th style="text-align:right;">Documento</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

function _applyCctvAgentCardStyle(elId, status, text) {
  const card = document.getElementById(elId);
  if (!card) return;
  const colors = {
    APPROVED: { bg: "#ECFDF5", border: "#6EE7B7", fg: "#065F46" },
    WARNING: { bg: "#FFFBEB", border: "#FCD34D", fg: "#92400E" },
    REJECTED: { bg: "#FEF2F2", border: "#FCA5A5", fg: "#991B1B" },
  };
  const c = colors[status] || { bg: "#F8FAFC", border: "#CBD5E1", fg: "#334155" };
  card.style.background = c.bg;
  card.style.borderColor = c.border;
  const msg = card.querySelector(".agent-msg");
  if (msg) {
    msg.style.color = c.fg;
    msg.textContent = text;
  }
}

async function runCctvMultiAgentReview(verifyFirst = false, silent = false) {
  const term = document.getElementById("cctv-agent-terminal");
  if (term && !silent) term.innerHTML = "";
  _appendCctvAgentLog("🚀 Ejecutando Consorcio Multiagente CCTV...", "#38BDF8");
  const resolvedBrand = _getResolvedCameraBrand();
  try {
    const designPayload = {
      project_mode: state.projectMode,
      camera_brand_pref: resolvedBrand,
      scale_calibrated: state.scaleCalibrated,
      scale_px_per_meter: state.scalePxPerMeter,
      survey_mode: state.surveyMode,
      zones: state.zones,
      cameras: state.cameras,
      walls: state.walls,
      idfs: state.idfs,
      traced_routes: state.routes,
      storage_config: _collectStorageConfig(),
    };
    const resp = await fetch(`${API_BASE}/api/cctv/agent-pipeline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        design_payload: designPayload,
        design_result: state.lastDesign || null,
        verify_datasheets_first: verifyFirst,
        use_ai: true,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Error en consorcio multiagente CCTV");
    const ag = data.agents || {};
    if (ag.datasheets) _applyCctvAgentCardStyle("cctv-card-datasheets", ag.datasheets.status, `${ag.datasheets.verdict}. ${ag.datasheets.details}`);
    if (ag.optics) _applyCctvAgentCardStyle("cctv-card-optics", ag.optics.status, `${ag.optics.verdict}. ${ag.optics.details}`);
    if (ag.infra) _applyCctvAgentCardStyle("cctv-card-infra", ag.infra.status, `${ag.infra.verdict}. ${ag.infra.details}`);
    if (ag.chief) {
      const st = ag.chief.finalVerdict === "APPROVED" ? "APPROVED" : (ag.chief.finalVerdict === "REJECTED" ? "REJECTED" : "WARNING");
      _applyCctvAgentCardStyle("cctv-card-chief", st, `${ag.chief.finalVerdict}: ${ag.chief.summary}`);
      const badge = document.getElementById("cctv-agent-verdict-badge");
      if (badge) {
        badge.textContent = ag.chief.finalVerdict;
        badge.style.background = st === "APPROVED" ? "#DCFCE7" : (st === "REJECTED" ? "#FEE2E2" : "#FEF3C7");
        badge.style.color = st === "APPROVED" ? "#166534" : (st === "REJECTED" ? "#991B1B" : "#92400E");
      }
    }
    (data.logs || []).forEach((l) => {
      const col = l.agent === "chief" ? "#34D399" : (l.agent === "system" ? "#94A3B8" : "#E2E8F0");
      _appendCctvAgentLog(l.text, col);
    });
    if (data.datasheet_report?.items) _renderCctvDatasheetTable(data.datasheet_report.items);
    if (data.vector_stats) _updateCctvVectorBadge(data.vector_stats);
    return data;
  } catch (err) {
    _appendCctvAgentLog(`⚠ Error: ${err.message}`, "#F87171");
    return null;
  }
}

let _pendingCctvRefinement = null;
const _cctvUndoStack = [];

async function proposeCctvRefinement() {
  const instr = (document.getElementById("cctv-refinement-input")?.value || "").trim();
  const box = document.getElementById("cctv-refinement-diff-box");
  if (!instr) {
    alert("Escribe primero qué cambio deseas previsualizar en CCTV.");
    return;
  }
  const designPayload = {
    project_mode: state.projectMode,
    scale_calibrated: state.scaleCalibrated,
    scale_px_per_meter: state.scalePxPerMeter,
    survey_mode: state.surveyMode,
    cameras: state.cameras || [],
    idfs: state.idfs || [],
    traced_routes: state.routes || [],
    storage_config: typeof _collectStorageConfig === "function" ? _collectStorageConfig() : {},
  };
  if (box) {
    box.style.display = "block";
    box.innerHTML = "⏳ Calculando impacto en TB RAID, ancho de banda y PoE...";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/cctv/refine-proposal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ design_payload: designPayload, instruction: instr }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo calcular vista previa");
    _pendingCctvRefinement = { ...data, prev_payload: designPayload };
    const ops = (data.operations || []).map((o) => `<li><strong>${escapeHtml(o.action)}</strong></li>`).join("");
    const diff = (data.bom_diff || []).length
      ? data.bom_diff.map((d) => `<li><code>${escapeHtml(d.sku)}</code>: <strong>${escapeHtml(d.detail)}</strong> [${escapeHtml(d.change_type)}]</li>`).join("")
      : "<li>Sin variaciones de cantidad en partidas.</li>";
    const md = data.metrics_delta || {};
    box.innerHTML = `
      <div style="font-weight:700;color:#92400E;margin-bottom:4px;">🔍 Vista previa de cambios CCTV (sin aplicar todavía):</div>
      <ul style="margin:0 0 6px 16px;padding:0;">${ops}</ul>
      <ul style="margin:0 0 6px 16px;padding:0;">${diff}</ul>
      <div style="font-size:11px;color:#475569;margin-bottom:7px;">Almacenamiento: ${md.raw_tb_before || 0} TB → <strong>${md.raw_tb_after || 0} TB</strong> · Ancho de banda: ${md.mbps_before || 0} Mbps → <strong>${md.mbps_after || 0} Mbps</strong> · PoE: ${md.poe_before || 0} W → <strong>${md.poe_after || 0} W</strong></div>
      <div style="display:flex;gap:8px;">
        <button type="button" onclick="approveCctvRefinement()" style="background:#059669;color:#FFFFFF;border:none;border-radius:6px;padding:5px 11px;font-weight:700;font-size:11.5px;cursor:pointer;">✓ Aprobar y Aplicar</button>
        <button type="button" onclick="discardCctvRefinement()" style="background:#FFFFFF;color:#475569;border:1px solid #CBD5E1;border-radius:6px;padding:5px 11px;font-weight:700;font-size:11.5px;cursor:pointer;">✕ Descartar</button>
      </div>
    `;
  } catch (err) {
    if (box) box.innerHTML = `<span style="color:#DC2626;">❌ ${escapeHtml(err.message)}</span>`;
  }
}

function _applyCctvStoragePayload(stor) {
  if (!stor) return;
  const setV = (id, v) => { const el = document.getElementById(id); if (el && v !== undefined && v !== null) el.value = v; };
  setV("stor-days", stor.retention_days);
  setV("stor-fps", stor.fps);
  setV("stor-raid", stor.raid_level);
  setV("stor-mode", stor.storage_mode);
  setV("stor-platform", stor.storage_platform);
}

async function approveCctvRefinement() {
  if (!_pendingCctvRefinement?.candidate_payload) return;
  _cctvUndoStack.push(JSON.parse(JSON.stringify(_pendingCctvRefinement.prev_payload)));
  const undoBtn = document.getElementById("btn-cctv-undo");
  if (undoBtn) undoBtn.disabled = false;
  const cand = _pendingCctvRefinement.candidate_payload;
  _pendingCctvRefinement = null;
  const box = document.getElementById("cctv-refinement-diff-box");
  if (box) box.style.display = "none";
  _applyCctvStoragePayload(cand.storage_config);
  if (Array.isArray(cand.cameras) && Array.isArray(state.cameras)) {
    cand.cameras.forEach((cc, i) => { if (state.cameras[i] && cc.fps) state.cameras[i].fps = cc.fps; });
  }
  if (typeof runCctvCalculation === "function") await runCctvCalculation();
  _appendCctvAgentLog("✅ Ajuste CCTV aprobado y BOM recalculado.", "#34D399");
}

function discardCctvRefinement() {
  _pendingCctvRefinement = null;
  const box = document.getElementById("cctv-refinement-diff-box");
  if (box) box.style.display = "none";
}

async function generateCctvTechnicalNarrative() {
  syncStateFromUI();
  const promptEl = document.getElementById("cctv-voice-prompt");
  const userPrompt = promptEl ? promptEl.value.trim() : "";
  const btn = document.getElementById("btn-cctv-deduce-4");
  const statusEl = document.getElementById("cctv-ai-deduce-status");
  if (btn) btn.disabled = true;
  if (statusEl) {
    statusEl.textContent = "⏳ Procesando...";
    statusEl.style.background = "#FEF3C7";
    statusEl.style.color = "#92400E";
    statusEl.style.borderColor = "#FCD34D";
    statusEl.style.display = "inline-block";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/deduce-annex`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        proposal: { ...appState, module: "cctv" },
        module: "cctv",
        user_prompt: userPrompt,
      }),
    });
    if (resp.ok) {
      const data = await resp.json();
      if (data.metadata) {
        if (data.metadata.company) appState.metadata.company = data.metadata.company;
        if (data.metadata.project) appState.metadata.project = data.metadata.project;
        if (data.metadata.scope) appState.metadata.scope = data.metadata.scope;
      }
      if (data.annexes) {
        appState.annexes = { ...(appState.annexes || {}), ...data.annexes };
      }
      applyStateToUI();
      if (statusEl) {
        statusEl.textContent = "✅ Finalizado (4 salidas)";
        statusEl.style.background = "#DCFCE7";
        statusEl.style.color = "#166534";
        statusEl.style.borderColor = "#86EFAC";
        statusEl.style.display = "inline-block";
      }
    } else if (statusEl) {
      statusEl.textContent = "⚠️ Error al procesar";
      statusEl.style.background = "#FEE2E2";
      statusEl.style.color = "#991B1B";
      statusEl.style.borderColor = "#FCA5A5";
      statusEl.style.display = "inline-block";
    }
  } catch (e) {
    if (statusEl) {
      statusEl.textContent = "⚠️ Error de conexión";
      statusEl.style.background = "#FEE2E2";
      statusEl.style.color = "#991B1B";
      statusEl.style.borderColor = "#FCA5A5";
      statusEl.style.display = "inline-block";
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function undoCctvRefinement() {
  if (!_cctvUndoStack.length) return;
  const prev = _cctvUndoStack.pop();
  const undoBtn = document.getElementById("btn-cctv-undo");
  if (undoBtn) undoBtn.disabled = _cctvUndoStack.length === 0;
  _applyCctvStoragePayload(prev.storage_config);
  if (Array.isArray(prev.cameras) && Array.isArray(state.cameras)) {
    prev.cameras.forEach((cc, i) => { if (state.cameras[i] && cc.fps) state.cameras[i].fps = cc.fps; });
  }
  if (typeof runCctvCalculation === "function") await runCctvCalculation();
  _appendCctvAgentLog("↩ Ajuste CCTV deshecho.", "#FBBF24");
}
