/**
 * MTnet Cabling Studio — Frontend Application Logic (cabling.js)
 * Combina:
 * 1. Lienzo 2D con sembrado de IDF, nodos de red y columnas/obstáculos a 90°.
 * 2. Tres Agentes de Ingeniería Especializada:
 *    - Agente 1: Cobre TIA-568 (Panduit, Siemon, CommScope).
 *    - Agente 2: Canalizaciones TIA-569 (Charofil, Cablofil).
 *    - Agente 3: Fibra Óptica & Data Center TIA-942 (MPO CommScope Propel / Panduit PanMPO).
 * 3. Matriz Financiera y Panel de Control IDÉNTICO a Infraestructura TI & Datacenter:
 *    - Celdas editables directas con fórmulas y desglose de sub-costos (P30:P32).
 *    - Constructor desplegable de viáticos, fletes y horas de ingeniería ($45/$60 USD).
 *    - Resumen financiero K1:K11 con captura manual de costos directos.
 *    - Ajuste en vivo de márgenes GP por producto (Materials, Conduit, SCS, Viáticos...).
 *    - Parámetros DOF en tiempo real (T.C. N9, protección en días, meses proyectados, N11/N12).
 *    - Subida de MÚLTIPLES cotizaciones de proveedores (Syscom, Anixter, Luger...) para cruzar SKUs y actualizar costos.
 *    - Generación 1-click de los tres entregables oficiales MTnet (Excel .xlsm con macros vivas, Word y PPTX).
 */

const API_BASE = window.location.protocol.startsWith("http")
  ? ""
  : "http://127.0.0.1:8080";

let currentStep = 1;
let currentTool = "select";

let openSubCostRows = {};

function defaultManualCategoryCosts() {
  return {
    "MT Service": 0.0,
    "Inst. Specialized": 0.0,
    "Inst. Conduit": 0.0,
    "Inst. SCS": 0.0,
    "Travel Expenses": 0.0,
    "Additional Expenses": 0.0,
  };
}

function generateProjectUid() {
  return "SCS-" + Date.now().toString(36).toUpperCase() + "-" + Math.random().toString(36).slice(2, 7).toUpperCase();
}

const DEFAULT_COMMERCIAL_TERMS_ES = [
  "• Términos de pago y facturación (Crédito {CREDITO} días): {HITOS_PAGO}",
  "• Impuestos y vigencia: Los precios están expresados en {MONEDA} y no incluyen el 16% de IVA. Los precios podrán cambiar después de la fecha de caducidad ({CADUCIDAD}) o si las partidas son adquiridas por separado.",
  "• Algunos productos son vendidos sin posibilidad de cancelación o devolución. En caso de que MTnet acepte una cancelación o devolución de un pedido de productos, se hará un cargo del 15% sobre el monto total de los productos cancelados o devueltos. Cualquier recomendación de producto ofrecida por MTnet es brindada como cortesía, sin ninguna garantía con respecto a su precisión o a la idoneidad para su propósito.",
  "• MTnet transfiere y adjudica todas las garantías transferibles obtenidas de los fabricantes de los productos, así como cualquier indemnidad de propiedad intelectual del fabricante de dichos productos. MTnet no confiere ninguna garantía más allá de la proporcionada por dicha transferencia y adjudicación.",
  "• El tiempo de entrega que se indica es estimado, el plazo de entrega se confirmará una vez que MTnet acepte por escrito su orden de compra. A menos que se indique lo contrario, todos los servicios se realizarán en el horario de 8:00 a.m. - 5:00 p.m. hora local, de lunes a viernes, excluyendo los días festivos oficiales.",
  "• Al ordenar los productos o servicios incluidos en esta cotización, está aceptando que las condiciones anteriores aplican a su compra, y que ningún otro término o condición (incluyendo cualquier término o condición incluido en su orden de compra) aplicará a los mismos.",
  "• Todos los pedidos están sujetos a la aprobación y aceptación de MTnet.",
].join("\n");

const DEFAULT_COMMERCIAL_TERMS_EN = [
  "• Payment & billing terms (Net {CREDITO} days): {HITOS_PAGO}",
  "• Taxes & validity: All prices are expressed in {MONEDA} and exclude 16% VAT (IVA). Prices are subject to change after the expiration date ({CADUCIDAD}) or if items are purchased separately.",
  "• Certain products are sold on a non-cancelable, non-returnable basis. Should MTnet accept a cancellation or return of a product order, a 15% restocking fee will apply to the total amount of the canceled or returned products. Any product recommendation offered by MTnet is provided as a courtesy, without any warranty regarding accuracy or fitness for a particular purpose.",
  "• MTnet transfers and assigns all transferable warranties obtained from the product manufacturers, as well as any manufacturer intellectual property indemnities. MTnet grants no warranties beyond those provided by such transfer and assignment.",
  "• Indicated delivery lead times are estimates; exact delivery dates will be confirmed once MTnet accepts your purchase order in writing. Unless otherwise stated, all services will be performed Monday through Friday, 8:00 a.m. - 5:00 p.m. local time, excluding official holidays.",
  "• By ordering the products or services included in this quotation, you agree that the foregoing terms and conditions apply to your purchase, and that no other terms or conditions (including any terms or conditions on your purchase order) shall apply.",
  "• All orders are subject to approval and acceptance by MTnet.",
].join("\n");

const CLEAN_CABLING_STATE = {
  project_uid: "",
  project_version: 1,
  alias: "",
  module: "cabling",
  metadata: {
    quote_id: "SCJ2926-A01",
    company: "",
    project: "",
    scope: "Suministro, canalización, conectorización y certificación",
    created_by: "Tomas Orozco",
    author_email: "torozco@mtnet.com.mx",
    language: "Español",
    currency: "USD",
    validity_days: 15,
    credit_days: 30,
    delivery_weeks: "Por definir",
  },
  currency_control: {
    dof_rate: 18.54,
    protection_days: 90,
    projected_months: 3.0,
  },
  gp_config: {
    Material: 0.20,
    "MT Service": 0.40,
    "Inst. Specialized": 0.25,
    "Inst. Conduit": 0.25,
    "Inst. SCS": 0.50,
    "Travel Expenses": 0.30,
    "Additional Expenses": 0.20,
    general_discount: 0.0,
    mt_service_rate_usd: 45.0,
    mt_cloud_rate_usd: 60.0,
  },
  manual_category_costs: defaultManualCategoryCosts(),
  travel_table: {
    include_in_summary: false,
    personas: 2,
    dias: 5,
    rows: [],
  },
  items: [],
  supplier_quotes: [],
  annexes: {
    excel_notes: {
      delivery_time: "Por definir",
      technical_assumptions: "",
      payment_terms_1: "",
      payment_terms_2: "",
      payment_terms_3: "",
    },
    word_details: {
      section_title: "",
      subtitle: "",
      antecedentes: "",
      justificacion_tecnica: "",
      alcance_tecnico: "",
      entregables: "",
    },
    commercial_terms: DEFAULT_COMMERCIAL_TERMS_ES,
    pptx_details: {},
  },
};

let appState = JSON.parse(JSON.stringify(CLEAN_CABLING_STATE));
appState.project_uid = generateProjectUid();
let lastValidationResult = null;
let validatedVersion = null;
let isSuppressingTouch = false;

function ensureProjectIdentity() {
  if (!appState.project_uid) appState.project_uid = generateProjectUid();
  if (!appState.project_version || appState.project_version < 1) appState.project_version = 1;
}

function renderVersionStatusBadge() {
  ensureProjectIdentity();
  const ver = appState.project_version || 1;
  const folio = (appState.metadata && appState.metadata.quote_id) || "S/N";
  const badge = document.getElementById("scs-version-status");
  if (!badge) return;
  const outdated = validatedVersion !== null && validatedVersion !== ver;
  if (outdated) {
    badge.textContent = `Folio ${folio} · Versión v${ver} · Cambios pendientes de re-validar`;
    badge.style.background = "#FEF3C7";
    badge.style.color = "#92400E";
    badge.style.borderColor = "#FCD34D";
  } else if (lastValidationResult && validatedVersion === ver) {
    if (lastValidationResult.ready_for_client) {
      badge.textContent = `Folio ${folio} · Versión v${ver} · Validado (${(lastValidationResult.warnings || []).length} advertencia(s))`;
      badge.style.background = "#ECFDF5";
      badge.style.color = "#065F46";
      badge.style.borderColor = "#A7F3D0";
    } else {
      badge.textContent = `Folio ${folio} · Versión v${ver} · Bloqueado para cliente (${(lastValidationResult.blocking_errors || []).length} error(es))`;
      badge.style.background = "#FEF2F2";
      badge.style.color = "#991B1B";
      badge.style.borderColor = "#FECACA";
    }
  } else {
    badge.textContent = `Folio ${folio} · Versión v${ver} · Sin validar`;
    badge.style.background = "#F1F5F9";
    badge.style.color = "#334155";
    badge.style.borderColor = "#CBD5E1";
  }
}

function touchProjectVersion() {
  if (isSuppressingTouch) return;
  ensureProjectIdentity();
  appState.project_version = Number(appState.project_version || 1) + 1;
  renderVersionStatusBadge();
}

function clearTransientInputs() {
  ["scs-voice-prompt", "annex-raw-input", "annex-file-input", "supplier-file-input"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "";
  });
  lastValidationResult = null;
  validatedVersion = null;
  const panel = document.getElementById("scs-validation-panel");
  if (panel) {
    panel.style.display = "none";
    panel.innerHTML = "";
  }
}

let scsDesignState = {
  params: {
    ceiling_height_m: 3.80,
    tray_height_m: 3.20,
    outlet_height_m: 0.45,
    support_spacing_m: 1.50,
    cable_category: "Cat 6 UTP",
    preferred_brand: "Panduit",
    tray_brand: "Charofil",
    include_fiber: false,
    fiber_links_count: 2,
    scale_px_per_meter: 25.0,
    scale_verified: false,
    design_mode: "plan", // "plan" | "manual"
    manual_width_m: 0,
    manual_length_m: 0,
  },
  idf: { id: "IDF-01", x: 120, y: 150, name: "IDF Principal", role: "IDF", existing: true },
  cabinets: [
    { id: "IDF-01", x: 120, y: 150, name: "IDF Principal", role: "IDF", existing: true },
  ],
  nodes: [],
  obstacles: [],
  tray_trunks: [], // Escalerilla troncal manual [[x,y], ...] trazada sobre pasillos
  rawDesignResult: null,
  previousTraceNodes: {},
  backgroundImageUrl: "",
  backgroundMeta: null, // { filename, format, page_count, page_index, width, height }
  calibrationBar: null, // { p1, p2, meters }
  manualBox: null, // { x, y, w, h, width_m, length_m }
  customArchUpload: false,
};

let backgroundImageObj = null;
let defaultNodePorts = 2;
let selectedElement = null; // { kind: "node"|"cabinet"|"obstacle"|"tray_trunk", index: number }
let calibrationClicks = [];
let calibrationPreview = null;
let draggedWaypoint = null; // { nodeIndex, vertexIndex }
let draggedTrunkVertex = null; // { trunkIndex, vertexIndex }
let activeTrayPoints = []; // Polilínea en progreso con tool='tray'
let hoverWorldPt = null;
let canvasViewport = { scale: 1.0, offsetX: 0, offsetY: 0 };
let isPanning = false;
let panStart = null;
let isSpacePressed = false;
let _scsKeysBound = false;
let pendingReviewRows = [];
let pendingQuotesSummary = [];

// Canvas
let canvas = null;
let ctx = null;
let isDragging = false;
let draggedItem = null;

document.addEventListener("DOMContentLoaded", () => {
  canvas = document.getElementById("plan-canvas");
  if (canvas) {
    ctx = canvas.getContext("2d");
    initCanvasEvents();
    drawPlan();
  }
  updateScaleUI();
  setDefaultNodePorts(2);

  // Inicializar estado del cotizador financiero (con folio automático vigente)
  isSuppressingTouch = true;
  try {
    if (window.MTnetProjects && (!appState.metadata.quote_id || /^SCJ/i.test(appState.metadata.quote_id))) {
      appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company || "");
    }
    populateUIFromState();
    recalculate(false);
    renderVersionStatusBadge();
  } finally {
    isSuppressingTouch = false;
  }
  fetchLiveDof(true);
});

function goToStep(step) {
  currentStep = step;
  for (let i = 1; i <= 4; i++) {
    const content = document.getElementById(`step-content-${i}`);
    const btn = document.getElementById(`step-btn-${i}`);
    if (content) content.style.display = i === step ? "block" : "none";
    if (btn) {
      if (i === step) btn.classList.add("active");
      else btn.classList.remove("active");
    }
  }

  if (step === 2 && canvas) {
    setTimeout(() => {
      drawPlan();
      renderCanvasInspector();
      renderCabinetRecommendations();
    }, 50);
  } else if (step === 3) {
    if (appState.items.length === 0) {
      calculateRoutingAndBOM(true);
    } else {
      recalculate();
      renderTraceabilityAuditPanel();
    }
  } else if (step === 4) {
    drawPlan();
    if (!scsDesignState.customArchUpload) {
      captureRoutedPlanToState(false);
    } else {
      refreshDeliverablesArchPreview();
    }
    renderDeliverablesLiveSummary();
  }
}

function _updateZoomUI() {
  const lbl = document.getElementById("canvas-zoom-label");
  if (lbl) lbl.textContent = `${Math.round(canvasViewport.scale * 100)}%`;
  if (canvas) {
    if (isPanning) canvas.style.cursor = "grabbing";
    else if (currentTool === "pan" || isSpacePressed) canvas.style.cursor = "grab";
    else if (currentTool === "select") canvas.style.cursor = "default";
    else canvas.style.cursor = "crosshair";
  }
}

function zoomCanvasBy(factor, screenAnchorX = null, screenAnchorY = null) {
  if (!canvas) return;
  const oldScale = canvasViewport.scale || 1.0;
  const newScale = Math.max(0.4, Math.min(6.0, oldScale * factor));
  const ax = screenAnchorX !== null ? screenAnchorX : canvas.width / 2;
  const ay = screenAnchorY !== null ? screenAnchorY : canvas.height / 2;
  const worldX = (ax - canvasViewport.offsetX) / oldScale;
  const worldY = (ay - canvasViewport.offsetY) / oldScale;
  canvasViewport.scale = newScale;
  canvasViewport.offsetX = ax - worldX * newScale;
  canvasViewport.offsetY = ay - worldY * newScale;
  _updateZoomUI();
  drawPlan();
}

function resetCanvasViewport() {
  canvasViewport = { scale: 1.0, offsetX: 0, offsetY: 0 };
  _updateZoomUI();
  drawPlan();
}

function _snapOrthoPoint(lastPt, targetPt) {
  if (!lastPt) return [Math.round(targetPt[0]), Math.round(targetPt[1])];
  const dx = Math.abs(targetPt[0] - lastPt[0]);
  const dy = Math.abs(targetPt[1] - lastPt[1]);
  return dx >= dy
    ? [Math.round(targetPt[0]), Math.round(lastPt[1])]
    : [Math.round(lastPt[0]), Math.round(targetPt[1])];
}

function finishActiveTray() {
  if (activeTrayPoints.length >= 2) {
    if (!Array.isArray(scsDesignState.tray_trunks)) scsDesignState.tray_trunks = [];
    scsDesignState.tray_trunks.push(activeTrayPoints.map((p) => [p[0], p[1]]));
    selectedElement = { kind: "tray_trunk", index: scsDesignState.tray_trunks.length - 1 };
    activeTrayPoints = [];
    hoverWorldPt = null;
    renderCanvasInspector();
    refreshLiveCanvasPreview();
    showToast("✅ Tramo de escalerilla troncal agregado. Los nodos se derivarán a 90°.");
  } else {
    activeTrayPoints = [];
    hoverWorldPt = null;
    drawPlan();
  }
}

function clearManualTrays() {
  scsDesignState.tray_trunks = [];
  activeTrayPoints = [];
  hoverWorldPt = null;
  refreshLiveCanvasPreview();
  showToast("🔄 Escalerilla manual borrada; activada ruta troncal automática por pasillos.");
}

function setTool(tool) {
  if (currentTool === "tray" && tool !== "tray" && activeTrayPoints.length >= 2) {
    finishActiveTray();
  } else if (tool !== "tray") {
    activeTrayPoints = [];
    hoverWorldPt = null;
  }
  currentTool = tool;
  if (tool !== "calibrate") {
    calibrationClicks = [];
    calibrationPreview = null;
  } else {
    calibrationClicks = [];
    calibrationPreview = null;
    showToast("Haz clic en 2 puntos con distancia conocida en el plano e indica los metros reales.");
  }
  const hints = {
    select: "👆 Haz clic en cualquier <strong>nodo</strong>, <strong>gabinete</strong>, <strong>columna</strong> o <strong>escalerilla</strong> para moverlo, editarlo o borrarlo (<kbd>Supr</kbd> o 🗑️).",
    pan: "✋ Arrastra el plano para moverte. Rueda = Zoom, <kbd>Espacio</kbd> + arrastrar = Mover vista.",
    calibrate: "📏 Haz clic en 2 puntos con distancia conocida en el plano e indica los metros reales.",
    cabinet: "🗄️ Haz clic en el plano para colocar un cuarto o gabinete (MDF / IDF / TE).",
    node: "📍 Haz clic en las estaciones de trabajo para sembrar concentraciones de puertos.",
    obstacle: "🧱 Haz clic en el plano para colocar columnas o muros que la ruta evitará a 90°.",
    tray: "🛤️ Clic Punto 1 → Clic Punto 2 para trazar un tramo de escalerilla troncal a 90° (<kbd>Esc</kbd> cancela).",
    edit_tray: "✂️ Arrastra rombos azules/amarillos o haz clic en un tramo para seleccionarlo y ajustar o borrar.",
  };
  const hintEl = document.getElementById("scs-tool-hint");
  if (hintEl) hintEl.innerHTML = hints[tool] || "";
  if (tool === "tray") {
    showToast("Haz clic en Punto 1 y Punto 2 para trazar cada tramo de escalerilla a 90° (Esc para cancelar).");
  } else if (tool === "pan") {
    showToast("Arrastra el plano para moverte. Usa la rueda del mouse o + / - para hacer zoom.");
  }
  const tools = ["select", "pan", "calibrate", "cabinet", "node", "obstacle", "tray", "edit_tray"];
  tools.forEach((t) => {
    const el = document.getElementById(`tool-${t}`);
    if (el) {
      if (t === tool) el.classList.add("active");
      else el.classList.remove("active");
    }
  });
  _updateZoomUI();
  drawPlan();
}

// ---------------------------------------------------------------------------
// Canvas 2D: Ruteo Ortogonal a 90° con Evasión de Columnas
// ---------------------------------------------------------------------------
function setSurveyMode(mode) {
  scsDesignState.params.design_mode = mode === "manual" ? "manual" : "plan";
  const btnPlan = document.getElementById("btn-mode-plan");
  const btnMan = document.getElementById("btn-mode-manual");
  const panelPlan = document.getElementById("panel-mode-plan");
  const panelMan = document.getElementById("panel-mode-manual");
  if (btnPlan) btnPlan.classList.toggle("active", mode !== "manual");
  if (btnMan) btnMan.classList.toggle("active", mode === "manual");
  if (panelPlan) panelPlan.style.display = mode !== "manual" ? "block" : "none";
  if (panelMan) panelMan.style.display = mode === "manual" ? "block" : "none";
  updateScaleUI();
}

function applyManualDimensions() {
  const wM = parseFloat(document.getElementById("scs-manual-width")?.value || 0);
  const lM = parseFloat(document.getElementById("scs-manual-length")?.value || 0);
  if (!wM || wM <= 0 || !lM || lM <= 0) {
    showToast("⚠️ Captura Ancho y Largo válidos en metros (mayores a 0).");
    return;
  }
  const cw = canvas ? canvas.width : 1200;
  const ch = canvas ? canvas.height : 590;
  const padX = 100;
  const padY = 80;
  const pxPerM = Math.min((cw - padX) / wM, (ch - padY) / lM);
  const boxW = Math.round(wM * pxPerM);
  const boxH = Math.round(lM * pxPerM);
  const boxX = Math.round((cw - boxW) / 2);
  const boxY = Math.round((ch - boxH) / 2);

  scsDesignState.params.design_mode = "manual";
  scsDesignState.params.manual_width_m = wM;
  scsDesignState.params.manual_length_m = lM;
  scsDesignState.params.scale_px_per_meter = Math.round(pxPerM * 100) / 100;
  scsDesignState.params.scale_verified = true;
  scsDesignState.manualBox = { x: boxX, y: boxY, w: boxW, h: boxH, width_m: wM, length_m: lM };
  scsDesignState.backgroundImageUrl = "";
  scsDesignState.backgroundMeta = null;
  backgroundImageObj = null;

  // Ubicar gabinete principal dentro del perímetro si quedó fuera
  if (scsDesignState.cabinets.length > 0) {
    const c0 = scsDesignState.cabinets[0];
    if (c0.x < boxX || c0.x > boxX + boxW || c0.y < boxY || c0.y > boxY + boxH) {
      c0.x = boxX + 35;
      c0.y = boxY + 45;
      scsDesignState.idf = c0;
    }
  }

  const manLbl = document.getElementById("scs-manual-scale-status");
  if (manLbl) {
    manLbl.textContent = `✓ Área verificada: ${wM}m × ${lM}m (${scsDesignState.params.scale_px_per_meter} px/m)`;
    manLbl.style.color = "#059669";
  }
  updateScaleUI();
  drawPlan();
  refreshLiveCanvasPreview();
  showToast(`✅ Escala manual fijada: ${wM} m × ${lM} m (${scsDesignState.params.scale_px_per_meter} px/m).`);
}

function updateScaleUI() {
  const verified = !!scsDesignState.params.scale_verified;
  const pxM = parseFloat(scsDesignState.params.scale_px_per_meter || 25);
  const badge = document.getElementById("scs-scale-badge");
  if (badge) {
    if (verified) {
      badge.textContent = `Escala: ${pxM.toFixed(1)} px/m`;
      badge.style.background = "#DCFCE7";
      badge.style.color = "#166534";
    } else {
      badge.textContent = "Sin calibrar";
      badge.style.background = "#FEF3C7";
      badge.style.color = "#92400E";
    }
  }
  const step1Pill = document.getElementById("step1-scale-pill");
  if (step1Pill) {
    if (verified) {
      step1Pill.textContent = scsDesignState.params.design_mode === "manual"
        ? `✅ Levantamiento manual verificado (${scsDesignState.params.manual_width_m}×${scsDesignState.params.manual_length_m} m · ${pxM.toFixed(1)} px/m)`
        : `✅ Escala calibrada (${pxM.toFixed(1)} px/m)`;
      step1Pill.style.color = "#059669";
    } else {
      step1Pill.textContent = "⚠️ Escala: Pendiente de verificar";
      step1Pill.style.color = "#B45309";
    }
  }

  const banner = document.getElementById("canvas-scale-banner");
  if (banner) {
    if (verified) {
      banner.style.background = "#ECFDF5";
      banner.style.borderColor = "#A7F3D0";
      banner.style.borderLeftColor = "#059669";
      banner.style.color = "#065F46";
      banner.innerHTML = `
        <div>
          <strong>✅ Escala verificada (${pxM.toFixed(2)} px/m):</strong> ${scsDesignState.params.design_mode === "manual" ? `Levantamiento manual ${scsDesignState.params.manual_width_m} m × ${scsDesignState.params.manual_length_m} m` : "Plano calibrado con medida real"}. Todas las longitudes y el BOM se calculan con precisión métrica.
        </div>
        <button type="button" class="btn btn-secondary btn-xs" onclick="setTool('calibrate')" style="background:#FFFFFF;border-color:#10B981;color:#065F46;">
          📏 Recalibrar
        </button>
      `;
    } else {
      banner.style.background = "#FFFBEB";
      banner.style.borderColor = "#FDE68A";
      banner.style.borderLeftColor = "#D97706";
      banner.style.color = "#92400E";
      banner.innerHTML = `
        <div>
          <strong>⚠️ Escala aún no verificada:</strong> Puedes dibujar nodos, gabinetes y obstáculos en el lienzo, pero debes usar <strong>📏 Calibrar Escala (2 pts)</strong> o definir dimensiones en <em>Levantamiento Manual</em> antes de cerrar cantidades del BOM.
        </div>
        <button type="button" class="btn btn-secondary btn-xs" onclick="setTool('calibrate')" style="background:#FFFFFF;border-color:#F59E0B;color:#92400E;font-weight:700;">
          📏 Calibrar Escala Ahora
        </button>
      `;
    }
  }
}

function setDefaultNodePorts(val, fromCustomInput = false) {
  const n = Math.max(1, Math.min(96, parseInt(val || 2, 10) || 2));
  defaultNodePorts = n;
  [1, 2, 3, 4].forEach((k) => {
    const el = document.getElementById(`port-preset-${k}`);
    if (el) el.classList.toggle("active", !fromCustomInput && n === k);
  });
  const inp = document.getElementById("default-node-ports-n");
  if (inp && !fromCustomInput) inp.value = n;
}

function _getScreenCoords(e) {
  const rect = canvas.getBoundingClientRect();
  const scaleX = canvas.width / Math.max(1, rect.width);
  const scaleY = canvas.height / Math.max(1, rect.height);
  return {
    sx: (e.clientX - rect.left) * scaleX,
    sy: (e.clientY - rect.top) * scaleY,
  };
}

function _getCanvasCoords(e) {
  const { sx, sy } = _getScreenCoords(e);
  const s = canvasViewport.scale || 1.0;
  return {
    x: (sx - canvasViewport.offsetX) / s,
    y: (sy - canvasViewport.offsetY) / s,
  };
}

function _distToSegment(px, py, x1, y1, x2, y2) {
  const l2 = (x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1);
  if (l2 === 0) return Math.hypot(px - x1, py - y1);
  let t = ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / l2;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1)));
}

function initCanvasEvents() {
  // Zoom con rueda del mouse centrado en el puntero
  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    const { sx, sy } = _getScreenCoords(e);
    const factor = e.deltaY < 0 ? 1.12 : 0.89;
    zoomCanvasBy(factor, sx, sy);
  }, { passive: false });

  // Evitar menú contextual en clic medio y activar teclas Espacio / Enter / Esc
  canvas.addEventListener("auxclick", (e) => {
    if (e.button === 1) e.preventDefault();
  });

  if (!_scsKeysBound) {
    _scsKeysBound = true;
    window.addEventListener("keydown", (e) => {
      const tag = (e.target && e.target.tagName) || "";
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.code === "Space" && canvas && canvas.offsetParent !== null) {
        isSpacePressed = true;
        _updateZoomUI();
      } else if (e.key === "Enter" && currentTool === "tray" && activeTrayPoints.length >= 2) {
        e.preventDefault();
        finishActiveTray();
      } else if (e.key === "Escape") {
        if (activeTrayPoints.length > 0) {
          activeTrayPoints = [];
          hoverWorldPt = null;
          drawPlan();
        } else if (calibrationClicks.length > 0) {
          calibrationClicks = [];
          calibrationPreview = null;
          drawPlan();
        }
      } else if (e.key === "Delete" || e.key === "Backspace") {
        if (selectedElement && canvas && canvas.offsetParent !== null) {
          e.preventDefault();
          deleteSelectedCanvasItem();
        }
      }
    });
    window.addEventListener("keyup", (e) => {
      if (e.code === "Space") {
        isSpacePressed = false;
        _updateZoomUI();
      }
    });
  }

  canvas.addEventListener("dblclick", () => {
    if (currentTool === "tray" && activeTrayPoints.length >= 2) {
      finishActiveTray();
    }
  });

  canvas.addEventListener("mousedown", (e) => {
    // Manita (tool='pan'), botón central del mouse o Espacio + arrastre
    if (currentTool === "pan" || e.button === 1 || isSpacePressed) {
      e.preventDefault();
      isPanning = true;
      panStart = _getScreenCoords(e);
      canvas.style.cursor = "grabbing";
      return;
    }

    const { x, y } = _getCanvasCoords(e);
    const hitTol = Math.max(4, 13 / Math.max(0.4, canvasViewport.scale || 1));

    // Herramienta trazar escalerilla troncal (2 clics por tramo a 90°: Punto 1 -> Punto 2 cierra y corre al instante)
    if (currentTool === "tray") {
      const lastPt = activeTrayPoints.length ? activeTrayPoints[activeTrayPoints.length - 1] : null;
      const pt = _snapOrthoPoint(lastPt, [x, y]);
      if (!lastPt) {
        activeTrayPoints.push(pt);
        drawPlan();
      } else if (Math.hypot(pt[0] - lastPt[0], pt[1] - lastPt[1]) >= 3) {
        activeTrayPoints.push(pt);
        finishActiveTray();
      }
      return;
    }

    // Herramienta de calibración de 2 puntos (estilo idéntico a CCTV)
    if (currentTool === "calibrate") {
      if (calibrationClicks.length === 0) {
        calibrationClicks = [[x, y]];
        calibrationPreview = [x, y];
        drawPlan();
      } else {
        const p1 = calibrationClicks[0];
        const p2 = [x, y];
        const pxDist = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
        calibrationClicks = [];
        calibrationPreview = null;
        if (pxDist > 5) {
          const rawMeters = prompt("Distancia real entre los 2 puntos marcados (en metros):", "10");
          const realM = parseFloat(rawMeters || "0");
          if (realM > 0) {
            scsDesignState.params.scale_px_per_meter = Math.round((pxDist / realM) * 100) / 100;
            scsDesignState.params.scale_verified = true;
            scsDesignState.params.design_mode = "plan";
            scsDesignState.calibrationBar = { p1, p2, meters: realM };
            updateScaleUI();
            drawPlan();
            refreshLiveCanvasPreview();
            showToast(`✅ Escala calibrada: ${scsDesignState.params.scale_px_per_meter} px/m (${realM} m verificados).`);
            setTool("select");
          } else {
            drawPlan();
          }
        } else {
          showToast("⚠️ Selecciona dos puntos separados para calibrar la escala.");
          drawPlan();
        }
      }
      return;
    }

    // Herramienta poner gabinete MDF / IDF / TE
    if (currentTool === "cabinet") {
      const role = document.getElementById("new-cabinet-role")?.value || "IDF";
      const existingRoleCount = scsDesignState.cabinets.filter((c) => c.role === role).length + 1;
      const cabId = `${role}-${existingRoleCount < 10 ? "0" + existingRoleCount : existingRoleCount}`;
      const newCab = {
        id: cabId,
        name: role === "TE" ? `TE Gabinete ${existingRoleCount}` : `${role} ${existingRoleCount}`,
        role,
        x: Math.round(x),
        y: Math.round(y),
        existing: role === "MDF",
      };
      scsDesignState.cabinets.push(newCab);
      scsDesignState.idf = scsDesignState.cabinets[0];
      selectedElement = { kind: "cabinet", index: scsDesignState.cabinets.length - 1 };
      drawPlan();
      renderCanvasInspector();
      refreshLiveCanvasPreview();
      return;
    }

    // Herramienta sembrar nodo (1p, 2p, 3p, 4p, N)
    if (currentTool === "node") {
      const nextNum = scsDesignState.nodes.length + 1;
      const nodeId = `W-${nextNum < 10 ? "0" + nextNum : nextNum}`;
      const nearestCab = _findNearestCabinet(x, y);
      scsDesignState.nodes.push({
        id: nodeId,
        port_prefix: nodeId,
        cabinet_id: nearestCab ? nearestCab.id : "IDF-01",
        x: Math.round(x),
        y: Math.round(y),
        ports: defaultNodePorts,
        type: "Datos + Voz",
        area: "Área de Trabajo",
      });
      selectedElement = { kind: "node", index: scsDesignState.nodes.length - 1 };
      drawPlan();
      renderCanvasInspector();
      refreshLiveCanvasPreview();
      return;
    }

    // Herramienta columna / muro obstáculo
    if (currentTool === "obstacle") {
      const nextC = scsDesignState.obstacles.length + 1;
      scsDesignState.obstacles.push({
        x: Math.round(x - 18),
        y: Math.round(y - 18),
        w: 36,
        h: 36,
        name: `Columna C${nextC}`,
      });
      selectedElement = { kind: "obstacle", index: scsDesignState.obstacles.length - 1 };
      drawPlan();
      renderCanvasInspector();
      refreshLiveCanvasPreview();
      return;
    }

    // Herramienta editar trayectoria de escalerilla (mover codos de charola manual o nodos)
    if (currentTool === "edit_tray") {
      // 0) Vértices de escalerilla troncal manual
      const trunks = scsDesignState.tray_trunks || [];
      for (let ti = 0; ti < trunks.length; ti++) {
        for (let vi = 0; vi < trunks[ti].length; vi++) {
          if (Math.hypot(trunks[ti][vi][0] - x, trunks[ti][vi][1] - y) <= hitTol) {
            draggedTrunkVertex = { trunkIndex: ti, vertexIndex: vi };
            isDragging = true;
            return;
          }
        }
      }
      const rnList = (scsDesignState.rawDesignResult && scsDesignState.rawDesignResult.routed_nodes) || [];
      for (let rn of rnList) {
        const nodeIdx = scsDesignState.nodes.findIndex((n) => n.id === rn.id);
        if (nodeIdx < 0 || !rn.path || rn.path.length < 2) continue;
        // 1) Verificar si tocó un vértice intermedio existente (codo)
        for (let vi = 1; vi < rn.path.length - 1; vi++) {
          if (Math.hypot(rn.path[vi][0] - x, rn.path[vi][1] - y) <= hitTol) {
            if (!scsDesignState.nodes[nodeIdx].custom_path) {
              scsDesignState.nodes[nodeIdx].custom_path = rn.path.map((p) => [p[0], p[1]]);
            }
            draggedWaypoint = { nodeIndex: nodeIdx, vertexIndex: vi };
            selectedElement = { kind: "node", index: nodeIdx };
            isDragging = true;
            renderCanvasInspector();
            return;
          }
        }
      }
      // 2) Si tocó sobre un segmento de charola, insertar codo editable ahí
      for (let rn of rnList) {
        const nodeIdx = scsDesignState.nodes.findIndex((n) => n.id === rn.id);
        if (nodeIdx < 0 || !rn.path || rn.path.length < 2) continue;
        for (let si = 0; si < rn.path.length - 1; si++) {
          const d = _distToSegment(x, y, rn.path[si][0], rn.path[si][1], rn.path[si + 1][0], rn.path[si + 1][1]);
          if (d <= Math.max(4, 9 / Math.max(0.4, canvasViewport.scale || 1))) {
            const pts = rn.path.map((p) => [p[0], p[1]]);
            pts.splice(si + 1, 0, [Math.round(x), Math.round(y)]);
            scsDesignState.nodes[nodeIdx].custom_path = pts;
            draggedWaypoint = { nodeIndex: nodeIdx, vertexIndex: si + 1 };
            selectedElement = { kind: "node", index: nodeIdx };
            isDragging = true;
            drawPlan();
            renderCanvasInspector();
            refreshLiveCanvasPreview();
            return;
          }
        }
      }
    }

    // Herramienta select: mover gabinetes, nodos, obstáculos, vértices de escalerilla o codos
    if (currentTool === "select") {
      const trunks = scsDesignState.tray_trunks || [];
      for (let ti = 0; ti < trunks.length; ti++) {
        for (let vi = 0; vi < trunks[ti].length; vi++) {
          if (Math.hypot(trunks[ti][vi][0] - x, trunks[ti][vi][1] - y) <= hitTol) {
            draggedTrunkVertex = { trunkIndex: ti, vertexIndex: vi };
            isDragging = true;
            return;
          }
        }
      }
      // Codos de rutas custom existentes
      const rnList = (scsDesignState.rawDesignResult && scsDesignState.rawDesignResult.routed_nodes) || [];
      for (let rn of rnList) {
        const nodeIdx = scsDesignState.nodes.findIndex((n) => n.id === rn.id);
        if (nodeIdx < 0 || !rn.path) continue;
        for (let vi = 1; vi < rn.path.length - 1; vi++) {
          if (Math.hypot(rn.path[vi][0] - x, rn.path[vi][1] - y) <= hitTol) {
            if (!scsDesignState.nodes[nodeIdx].custom_path) {
              scsDesignState.nodes[nodeIdx].custom_path = rn.path.map((p) => [p[0], p[1]]);
            }
            draggedWaypoint = { nodeIndex: nodeIdx, vertexIndex: vi };
            selectedElement = { kind: "node", index: nodeIdx };
            isDragging = true;
            renderCanvasInspector();
            return;
          }
        }
      }

      for (let ci = 0; ci < scsDesignState.cabinets.length; ci++) {
        const c = scsDesignState.cabinets[ci];
        if (Math.hypot(c.x - x, c.y - y) < Math.max(10, 20 / Math.max(0.5, canvasViewport.scale || 1))) {
          isDragging = true;
          draggedItem = c;
          selectedElement = { kind: "cabinet", index: ci };
          drawPlan();
          renderCanvasInspector();
          return;
        }
      }
      for (let ni = 0; ni < scsDesignState.nodes.length; ni++) {
        const n = scsDesignState.nodes[ni];
        if (Math.hypot(n.x - x, n.y - y) < Math.max(8, 16 / Math.max(0.5, canvasViewport.scale || 1))) {
          isDragging = true;
          draggedItem = n;
          selectedElement = { kind: "node", index: ni };
          drawPlan();
          renderCanvasInspector();
          return;
        }
      }
      for (let oi = 0; oi < scsDesignState.obstacles.length; oi++) {
        const obs = scsDesignState.obstacles[oi];
        if (x >= obs.x && x <= obs.x + obs.w && y >= obs.y && y <= obs.y + obs.h) {
          isDragging = true;
          draggedItem = obs;
          draggedItem._dragOffsetX = x - obs.x;
          draggedItem._dragOffsetY = y - obs.y;
          selectedElement = { kind: "obstacle", index: oi };
          drawPlan();
          renderCanvasInspector();
          return;
        }
      }
      // Permitir seleccionar tramos de escalerilla troncal manual haciendo clic en el segmento
      for (let ti = 0; ti < trunks.length; ti++) {
        const tr = trunks[ti];
        for (let si = 0; si < tr.length - 1; si++) {
          if (_distToSegment(x, y, tr[si][0], tr[si][1], tr[si + 1][0], tr[si + 1][1]) <= hitTol) {
            selectedElement = { kind: "tray_trunk", index: ti };
            drawPlan();
            renderCanvasInspector();
            return;
          }
        }
      }
      selectedElement = null;
      drawPlan();
      renderCanvasInspector();
    }
  });

  canvas.addEventListener("mousemove", (e) => {
    if (isPanning && panStart) {
      const sc = _getScreenCoords(e);
      canvasViewport.offsetX += sc.sx - panStart.sx;
      canvasViewport.offsetY += sc.sy - panStart.sy;
      panStart = sc;
      drawPlan();
      return;
    }

    const { x, y } = _getCanvasCoords(e);
    if (currentTool === "calibrate" && calibrationClicks.length === 1) {
      calibrationPreview = [x, y];
      drawPlan();
      return;
    }
    if (currentTool === "tray" && activeTrayPoints.length > 0) {
      hoverWorldPt = _snapOrthoPoint(activeTrayPoints[activeTrayPoints.length - 1], [x, y]);
      drawPlan();
      return;
    }

    if (!isDragging) return;
    if (draggedTrunkVertex) {
      const tr = scsDesignState.tray_trunks && scsDesignState.tray_trunks[draggedTrunkVertex.trunkIndex];
      if (tr && tr[draggedTrunkVertex.vertexIndex]) {
        tr[draggedTrunkVertex.vertexIndex] = [Math.round(x), Math.round(y)];
        drawPlan();
      }
      return;
    }
    if (draggedWaypoint) {
      const node = scsDesignState.nodes[draggedWaypoint.nodeIndex];
      if (node && node.custom_path && node.custom_path[draggedWaypoint.vertexIndex]) {
        node.custom_path[draggedWaypoint.vertexIndex] = [Math.round(x), Math.round(y)];
        drawPlan();
      }
      return;
    }
    if (draggedItem) {
      if (draggedItem._dragOffsetX !== undefined) {
        draggedItem.x = Math.round(x - draggedItem._dragOffsetX);
        draggedItem.y = Math.round(y - draggedItem._dragOffsetY);
      } else {
        draggedItem.x = Math.round(x);
        draggedItem.y = Math.round(y);
      }
      drawPlan();
    }
  });

  const _endPointer = () => {
    if (isPanning) {
      isPanning = false;
      panStart = null;
      _updateZoomUI();
      return;
    }
    const moved = isDragging && (draggedItem || draggedWaypoint || draggedTrunkVertex);
    if (draggedItem) {
      delete draggedItem._dragOffsetX;
      delete draggedItem._dragOffsetY;
    }
    isDragging = false;
    draggedItem = null;
    draggedWaypoint = null;
    draggedTrunkVertex = null;
    if (moved) {
      scsDesignState.idf = scsDesignState.cabinets[0] || scsDesignState.idf;
      refreshLiveCanvasPreview();
    }
  };
  canvas.addEventListener("mouseup", _endPointer);
  canvas.addEventListener("mouseleave", _endPointer);
}

function _findNearestCabinet(x, y) {
  const cabs = scsDesignState.cabinets || [];
  if (!cabs.length) return null;
  let best = cabs[0];
  let bestD = Infinity;
  for (let c of cabs) {
    const d = Math.abs(c.x - x) + Math.abs(c.y - y);
    if (d < bestD) {
      bestD = d;
      best = c;
    }
  }
  return best;
}

function _drawLadderRackSegment(p1, p2, isPreview = false) {
  const dx = p2[0] - p1[0];
  const dy = p2[1] - p1[1];
  const len = Math.hypot(dx, dy);
  if (len < 1) return;
  const ux = dx / len;
  const uy = dy / len;
  const nx = -uy;
  const ny = ux;
  const halfW = 3.8;

  ctx.save();
  ctx.lineCap = "round";
  if (isPreview) ctx.setLineDash([6, 4]);

  // Sombra / cuerpo de charola tipo escalerilla
  ctx.strokeStyle = isPreview ? "rgba(56, 189, 248, 0.25)" : "rgba(0, 87, 254, 0.24)";
  ctx.lineWidth = halfW * 2 + 2;
  ctx.beginPath();
  ctx.moveTo(p1[0], p1[1]);
  ctx.lineTo(p2[0], p2[1]);
  ctx.stroke();

  // Largueros paralelos laterales
  ctx.strokeStyle = isPreview ? "#38BDF8" : "#0057FE";
  ctx.lineWidth = 2.0;
  for (const sgn of [-1, 1]) {
    ctx.beginPath();
    ctx.moveTo(p1[0] + nx * halfW * sgn, p1[1] + ny * halfW * sgn);
    ctx.lineTo(p2[0] + nx * halfW * sgn, p2[1] + ny * halfW * sgn);
    ctx.stroke();
  }

  // Peldaños transversales cada ~14 px (TIA-569 Ladder Rack)
  ctx.setLineDash([]);
  ctx.strokeStyle = isPreview ? "#7DD3FC" : "#60A5FA";
  ctx.lineWidth = 1.4;
  const step = 14;
  for (let d = step * 0.5; d < len - 2; d += step) {
    const cx = p1[0] + ux * d;
    const cy = p1[1] + uy * d;
    ctx.beginPath();
    ctx.moveTo(cx - nx * halfW, cy - ny * halfW);
    ctx.lineTo(cx + nx * halfW, cy + ny * halfW);
    ctx.stroke();
  }
  ctx.restore();
}

function drawPlan() {
  if (!ctx || !canvas) return;
  const w = canvas.width;
  const h = canvas.height;

  ctx.fillStyle = "#0F172A";
  ctx.fillRect(0, 0, w, h);

  ctx.save();
  ctx.translate(canvasViewport.offsetX || 0, canvasViewport.offsetY || 0);
  ctx.scale(canvasViewport.scale || 1.0, canvasViewport.scale || 1.0);

  // 1) Plano real cargado (PDF / DXF / Imagen) o área manual con medidas reales
  if (backgroundImageObj && backgroundImageObj.complete && backgroundImageObj.naturalWidth > 0) {
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, w, h);
    const scale = Math.min(w / backgroundImageObj.naturalWidth, h / backgroundImageObj.naturalHeight);
    const dw = backgroundImageObj.naturalWidth * scale;
    const dh = backgroundImageObj.naturalHeight * scale;
    const dx = (w - dw) / 2;
    const dy = (h - dh) / 2;
    ctx.drawImage(backgroundImageObj, dx, dy, dw, dh);
    ctx.fillStyle = "rgba(15, 23, 42, 0.08)";
    ctx.fillRect(0, 0, w, h);
  } else {
    // Grilla métrica limpia
    ctx.strokeStyle = "rgba(255, 255, 255, 0.06)";
    ctx.lineWidth = 1;
    const gridStep = Math.max(12, Math.min(80, scsDesignState.params.scale_px_per_meter || 25));
    for (let x = 0; x < w; x += gridStep) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y < h; y += gridStep) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    if (scsDesignState.manualBox) {
      const mb = scsDesignState.manualBox;
      ctx.strokeStyle = "#38BDF8";
      ctx.lineWidth = 3;
      ctx.strokeRect(mb.x, mb.y, mb.w, mb.h);
      ctx.fillStyle = "rgba(56, 189, 248, 0.06)";
      ctx.fillRect(mb.x, mb.y, mb.w, mb.h);
      ctx.fillStyle = "#38BDF8";
      ctx.font = "bold 12px 'Space Grotesk', sans-serif";
      ctx.fillText(`Área Levantamiento Manual: ${mb.width_m} m × ${mb.length_m} m`, mb.x + 8, mb.y - 8);
    }
  }

  // Barra de calibración de escala (confirmada o en vivo estilo CCTV)
  if (scsDesignState.calibrationBar && calibrationClicks.length === 0) {
    const { p1, p2, meters } = scsDesignState.calibrationBar;
    ctx.save();
    ctx.strokeStyle = "#F59E0B";
    ctx.lineWidth = 2.5 / (canvasViewport.scale || 1);
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(p1[0], p1[1]);
    ctx.lineTo(p2[0], p2[1]);
    ctx.stroke();
    ctx.setLineDash([]);
    const mx = (p1[0] + p2[0]) / 2;
    const my = (p1[1] + p2[1]) / 2;
    ctx.fillStyle = "#FEF3C7";
    ctx.fillRect(mx - 36, my - 11, 72, 18);
    ctx.fillStyle = "#92400E";
    ctx.font = "bold 10.5px 'Space Grotesk', sans-serif";
    ctx.fillText(`📏 ${meters} m`, mx - 28, my + 2);
    ctx.restore();
  }
  if (calibrationClicks.length === 1 && calibrationPreview) {
    const p1 = calibrationClicks[0];
    const p2 = calibrationPreview;
    const invS = 1 / Math.max(0.4, canvasViewport.scale || 1);
    ctx.save();
    ctx.strokeStyle = "#FACC15";
    ctx.lineWidth = 2.5 * invS;
    ctx.setLineDash([6 * invS, 4 * invS]);
    ctx.beginPath();
    ctx.moveTo(p1[0], p1[1]);
    ctx.lineTo(p2[0], p2[1]);
    ctx.stroke();
    ctx.setLineDash([]);
    [p1, p2].forEach((pt) => {
      ctx.fillStyle = "#FACC15";
      ctx.beginPath();
      ctx.arc(pt[0], pt[1], 5 * invS, 0, Math.PI * 2);
      ctx.fill();
    });
    const pxDist = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
    const mx = (p1[0] + p2[0]) / 2;
    const my = (p1[1] + p2[1]) / 2;
    ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
    ctx.fillRect(mx - 34 * invS, my - 18 * invS, 68 * invS, 16 * invS);
    ctx.fillStyle = "#FACC15";
    ctx.font = `bold ${10.5 * invS}px 'Space Grotesk', sans-serif`;
    ctx.fillText(`${Math.round(pxDist)} px`, mx - 22 * invS, my - 6 * invS);
    ctx.restore();
  } else {
    for (let pt of calibrationClicks) {
      ctx.fillStyle = "#FACC15";
      ctx.beginPath();
      ctx.arc(pt[0], pt[1], 6, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // Columnas / obstáculos
  scsDesignState.obstacles.forEach((obs, oi) => {
    const isSel = selectedElement && selectedElement.kind === "obstacle" && selectedElement.index === oi;
    ctx.fillStyle = "rgba(239, 68, 68, 0.42)";
    ctx.strokeStyle = isSel ? "#FACC15" : "#EF4444";
    ctx.lineWidth = isSel ? 3 : 2;
    ctx.fillRect(obs.x, obs.y, obs.w, obs.h);
    ctx.strokeRect(obs.x, obs.y, obs.w, obs.h);

    ctx.beginPath();
    ctx.moveTo(obs.x, obs.y);
    ctx.lineTo(obs.x + obs.w, obs.y + obs.h);
    ctx.moveTo(obs.x + obs.w, obs.y);
    ctx.lineTo(obs.x, obs.y + obs.h);
    ctx.stroke();

    ctx.fillStyle = "#EF4444";
    ctx.font = "bold 10.5px 'Space Grotesk', sans-serif";
    ctx.fillText(obs.name || "Columna", obs.x + 2, obs.y - 5);
  });

  // Escalerilla Troncal TIA-569 (largueros + peldaños) y Ramales Laterales 90° en verde punteado
  const manualTrunks = scsDesignState.tray_trunks || [];
  if (scsDesignState.rawDesignResult && scsDesignState.rawDesignResult.routed_nodes) {
    const uSegs = scsDesignState.rawDesignResult.unique_tray_segments || [];
    for (let seg of uSegs) {
      _drawLadderRackSegment(seg.p1, seg.p2, false);
    }

    for (let rn of scsDesignState.rawDesignResult.routed_nodes) {
      const nodeObj = scsDesignState.nodes.find((n) => n.id === rn.id);
      const customPath = nodeObj?.custom_path;
      if (customPath && customPath.length > 1) {
        ctx.strokeStyle = rn.obstacle_warning ? "#F97316" : (rn.exceeds_90m ? "#EC4899" : "#10B981");
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        ctx.moveTo(customPath[0][0], customPath[0][1]);
        for (let i = 1; i < customPath.length; i++) {
          ctx.lineTo(customPath[i][0], customPath[i][1]);
        }
        ctx.stroke();
        for (let vi = 1; vi < customPath.length - 1; vi++) {
          const vx = customPath[vi][0];
          const vy = customPath[vi][1];
          ctx.fillStyle = "#FBBF24";
          ctx.strokeStyle = "#0F172A";
          ctx.lineWidth = 1.5;
          ctx.beginPath();
          ctx.moveTo(vx, vy - 5.5);
          ctx.lineTo(vx + 5.5, vy);
          ctx.lineTo(vx, vy + 5.5);
          ctx.lineTo(vx - 5.5, vy);
          ctx.closePath();
          ctx.fill();
          ctx.stroke();
        }
      } else {
        const branchPath = rn.branch_path || rn.path;
        if (branchPath && branchPath.length > 1) {
          ctx.save();
          ctx.strokeStyle = rn.obstacle_warning ? "#F97316" : (rn.exceeds_90m ? "#EC4899" : "#10B981");
          ctx.lineWidth = 2.0;
          ctx.setLineDash([5, 4]);
          ctx.beginPath();
          ctx.moveTo(branchPath[0][0], branchPath[0][1]);
          for (let i = 1; i < branchPath.length; i++) {
            ctx.lineTo(branchPath[i][0], branchPath[i][1]);
          }
          ctx.stroke();
          ctx.restore();
        }
        // Punto T de derivación sobre la escalerilla troncal
        if (rn.tap_point) {
          ctx.fillStyle = "#38BDF8";
          ctx.strokeStyle = "#0F172A";
          ctx.lineWidth = 1.4;
          ctx.beginPath();
          ctx.arc(rn.tap_point[0], rn.tap_point[1], 4.2, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
        }
      }
    }
  } else if (manualTrunks.length > 0) {
    // Si aún no hay nodos, mostrar la escalerilla troncal manual recién trazada
    for (let tr of manualTrunks) {
      for (let i = 0; i < tr.length - 1; i++) {
        _drawLadderRackSegment(tr[i], tr[i + 1], false);
      }
    }
  }

  // Vértices editables y resaltado de tramos de escalerilla troncal manual
  manualTrunks.forEach((tr, ti) => {
    const isSelTr = selectedElement && selectedElement.kind === "tray_trunk" && selectedElement.index === ti;
    if (isSelTr && tr.length >= 2) {
      ctx.save();
      ctx.strokeStyle = "#FACC15";
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(tr[0][0], tr[0][1]);
      for (let i = 1; i < tr.length; i++) ctx.lineTo(tr[i][0], tr[i][1]);
      ctx.stroke();
      ctx.restore();
    }
    for (let pt of tr) {
      ctx.fillStyle = isSelTr ? "#FACC15" : "#38BDF8";
      ctx.strokeStyle = "#0F172A";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(pt[0], pt[1] - 5.5);
      ctx.lineTo(pt[0] + 5.5, pt[1]);
      ctx.lineTo(pt[0], pt[1] + 5.5);
      ctx.lineTo(pt[0] - 5.5, pt[1]);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  });

  // Tramo de escalerilla troncal en progreso (con herramienta 'tray')
  if (activeTrayPoints.length > 0) {
    for (let i = 0; i < activeTrayPoints.length - 1; i++) {
      _drawLadderRackSegment(activeTrayPoints[i], activeTrayPoints[i + 1], true);
    }
    if (hoverWorldPt) {
      _drawLadderRackSegment(activeTrayPoints[activeTrayPoints.length - 1], hoverWorldPt, true);
    }
    for (let pt of activeTrayPoints) {
      ctx.fillStyle = "#38BDF8";
      ctx.beginPath();
      ctx.arc(pt[0], pt[1], 4.5, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // Interconexión Backbone MDF ↔ IDF / TE (fibra óptica entre gabinetes)
  const calcBackbone = scsDesignState.rawDesignResult?.backbone_links || [];
  if (scsDesignState.cabinets.length >= 2) {
    const pxM = Math.max(1, scsDesignState.params.scale_px_per_meter || 25);
    const primaryMdf = scsDesignState.cabinets.find((c) => String(c.role || "").toUpperCase() === "MDF") || scsDesignState.cabinets[0];
    const linksToDraw = calcBackbone.length
      ? calcBackbone
      : scsDesignState.cabinets
          .filter((c) => c.id !== primaryMdf.id)
          .map((c) => {
            const up = scsDesignState.cabinets.find((m) => m.id === c.uplink_cabinet_id && m.id !== c.id) || primaryMdf;
            const midX = up.x;
            const path = [[up.x, up.y], [midX, c.y], [c.x, c.y]];
            const distM = Math.round(((Math.abs(c.x - up.x) + Math.abs(c.y - up.y)) / pxM) * 10) / 10;
            return { from_id: up.id, to_id: c.id, medium: c.backbone_medium || "Fibra OM4", horizontal_m: distM, path };
          });

    for (const bl of linksToDraw) {
      const pts = bl.path || [];
      if (pts.length < 2) continue;
      ctx.save();
      ctx.strokeStyle = "#EC4899";
      ctx.lineWidth = 3.2;
      ctx.setLineDash([9, 5]);
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
      ctx.stroke();
      ctx.setLineDash([]);
      const midIdx = Math.floor(pts.length / 2);
      const lx = (pts[midIdx - 1][0] + pts[midIdx][0]) / 2;
      const ly = (pts[midIdx - 1][1] + pts[midIdx][1]) / 2;
      const lbl = `⚡ ${bl.from_id}↔${bl.to_id} (${bl.horizontal_m}m FO)`;
      ctx.font = "bold 10px 'Inter Tight', sans-serif";
      const tw = ctx.measureText(lbl).width;
      ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
      ctx.fillRect(lx - tw / 2 - 5, ly - 15, tw + 10, 15);
      ctx.fillStyle = "#F472B6";
      ctx.fillText(lbl, lx - tw / 2, ly - 4);
      ctx.restore();
    }
  }

  // Gabinetes (MDF / IDF / TE)
  scsDesignState.cabinets.forEach((cab, ci) => {
    const isSel = selectedElement && selectedElement.kind === "cabinet" && selectedElement.index === ci;
    const cx = cab.x;
    const cy = cab.y;
    ctx.fillStyle = cab.role === "TE" ? "rgba(168, 85, 247, 0.25)" : "rgba(14, 165, 233, 0.28)";
    ctx.strokeStyle = isSel ? "#FACC15" : (cab.role === "TE" ? "#C084FC" : "#38BDF8");
    ctx.lineWidth = isSel ? 3.5 : 2.5;
    ctx.beginPath();
    ctx.arc(cx, cy, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = cab.role === "TE" ? "#A855F7" : "#0284C7";
    ctx.fillRect(cx - 8, cy - 8, 16, 16);
    ctx.fillStyle = "#0F172A";
    ctx.fillRect(cx - 5, cy - 5, 10, 10);

    ctx.fillStyle = backgroundImageObj ? "#0F172A" : "#FFFFFF";
    ctx.font = "bold 11px 'Space Grotesk', sans-serif";
    ctx.fillText(`${cab.name || cab.id}${cab.existing ? " (Exist.)" : ""}`, cx + 19, cy + 4);
  });

  // Concentraciones / Nodos (con bolitas de cantidad de puertos)
  scsDesignState.nodes.forEach((n, ni) => {
    const isSel = selectedElement && selectedElement.kind === "node" && selectedElement.index === ni;
    const ports = parseInt(n.ports || 1, 10);
    const radius = Math.min(14, 7 + Math.floor(ports / 2));
    ctx.fillStyle = n.custom_path ? "#0EA5E9" : "#10B981";
    ctx.strokeStyle = isSel ? "#FACC15" : "#FFFFFF";
    ctx.lineWidth = isSel ? 3 : 2;
    ctx.beginPath();
    ctx.arc(n.x, n.y, radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#FFFFFF";
    ctx.font = "bold 9.5px 'Space Grotesk', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(`${ports}`, n.x, n.y + 3);
    ctx.textAlign = "left";

    ctx.fillStyle = backgroundImageObj ? "#0F172A" : "#E2E8F0";
    ctx.font = "bold 10.5px 'Inter Tight', sans-serif";
    ctx.fillText(`${n.id} (${ports}p → ${n.cabinet_id || "IDF"})`, n.x + radius + 5, n.y + 4);
  });
  ctx.restore();
}

function _updateScsDeleteButton() {
  const btn = document.getElementById("btn-scs-delete-sel");
  if (!btn) return;
  const hasSel = Boolean(selectedElement);
  btn.disabled = !hasSel;
  btn.style.opacity = hasSel ? "1" : "0.45";
}

function renderCanvasInspector() {
  _updateScsDeleteButton();
  const el = document.getElementById("canvas-inspector-body");
  if (!el) return;
  if (!selectedElement) {
    el.innerHTML = `<div style="color:#64748B;">Haz clic sobre cualquier <strong>nodo</strong>, <strong>gabinete (MDF/IDF/TE)</strong>, <strong>columna</strong> o <strong>escalerilla</strong> para editarlo o eliminarlo (también con <kbd>Supr</kbd>).</div>`;
    return;
  }

  if (selectedElement.kind === "node") {
    const n = scsDesignState.nodes[selectedElement.index];
    if (!n) return;
    const rn = (scsDesignState.rawDesignResult?.routed_nodes || []).find((r) => r.id === n.id);
    const cabOpts = (scsDesignState.cabinets || []).map((c) =>
      `<option value="${escapeHtml(c.id)}" ${n.cabinet_id === c.id ? "selected" : ""}>${escapeHtml(c.name)} (${escapeHtml(c.role)})</option>`
    ).join("");
    const portTags = rn && rn.port_ids ? rn.port_ids.slice(0, 8).join(", ") + (rn.port_ids.length > 8 ? "..." : "") : `${n.id}-A..`;

    el.innerHTML = `
      <div style="display:flex;flex-direction:column;gap:7px;">
        <div><strong>📍 Concentración seleccionada:</strong> <code>${escapeHtml(n.id)}</code></div>
        <div>
          <label style="font-size:11px;font-weight:700;">ID / Prefijo de puertos:</label>
          <input type="text" class="form-control" value="${escapeHtml(n.port_prefix || n.id)}" onchange="updateSelectedNode('port_prefix', this.value)" style="width:100%;padding:4px 7px;font-size:11.5px;box-sizing:border-box;" />
          <div style="font-size:10px;color:#64748B;margin-top:2px;">Puertos: <code>${escapeHtml(portTags)}</code></div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
          <div>
            <label style="font-size:11px;font-weight:700;">Puertos (1..96):</label>
            <input type="number" min="1" max="96" class="form-control" value="${n.ports || 2}" onchange="updateSelectedNode('ports', parseInt(this.value||1, 10))" style="width:100%;padding:4px 7px;font-size:11.5px;box-sizing:border-box;" />
          </div>
          <div>
            <label style="font-size:11px;font-weight:700;">Gabinete destino:</label>
            <select class="form-control" onchange="updateSelectedNode('cabinet_id', this.value)" style="width:100%;padding:4px 6px;font-size:11px;">${cabOpts}</select>
          </div>
        </div>
        <div>
          <label style="font-size:11px;font-weight:700;">Área / Tipo de salida:</label>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
            <input type="text" class="form-control" value="${escapeHtml(n.area || '')}" onchange="updateSelectedNode('area', this.value)" style="width:100%;padding:4px 7px;font-size:11px;box-sizing:border-box;" />
            <input type="text" class="form-control" value="${escapeHtml(n.type || '')}" onchange="updateSelectedNode('type', this.value)" style="width:100%;padding:4px 7px;font-size:11px;box-sizing:border-box;" />
          </div>
        </div>
        ${rn ? `<div style="background:#EFF6FF;padding:5px 7px;border-radius:5px;font-size:10.8px;color:#1E3A8A;">Ruta horiz.: <strong>${rn.horizontal_distance_m} m</strong> · Enlace total: <strong>${rn.cable_run_per_port_m} m</strong>${rn.exceeds_90m ? ' <span style="color:#DC2626;font-weight:700;">⚠️ &gt;90m</span>' : ''}</div>` : ''}
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:2px;">
          ${n.custom_path ? `<button type="button" class="btn btn-secondary btn-xs" onclick="resetSelectedNodePath()">🔄 Ruta Automática</button>` : ''}
          <button type="button" class="btn btn-danger-ghost btn-xs" onclick="deleteSelectedCanvasItem()">🗑️ Eliminar Nodo</button>
        </div>
      </div>
    `;
  } else if (selectedElement.kind === "cabinet") {
    const c = scsDesignState.cabinets[selectedElement.index];
    if (!c) return;
    const otherCabs = scsDesignState.cabinets.filter((oc) => oc.id !== c.id);
    const uplinkOpts = otherCabs.map((oc) => `<option value="${escapeHtml(oc.id)}" ${(c.uplink_cabinet_id || "") === oc.id ? "selected" : ""}>${escapeHtml(oc.name || oc.id)} (${escapeHtml(oc.role)})</option>`).join("");
    const showUplink = c.role !== "MDF" && otherCabs.length > 0;
    el.innerHTML = `
      <div style="display:flex;flex-direction:column;gap:7px;">
        <div><strong>🗄️ Gabinete:</strong> <code>${escapeHtml(c.id)}</code></div>
        <div>
          <label style="font-size:11px;font-weight:700;">Nombre en plano:</label>
          <input type="text" class="form-control" value="${escapeHtml(c.name)}" onchange="updateSelectedCabinet('name', this.value)" style="width:100%;padding:4px 7px;font-size:11.5px;box-sizing:border-box;" />
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
          <div>
            <label style="font-size:11px;font-weight:700;">Función:</label>
            <select class="form-control" onchange="updateSelectedCabinet('role', this.value)" style="width:100%;padding:4px 6px;font-size:11.5px;">
              <option value="MDF" ${c.role === "MDF" ? "selected" : ""}>MDF</option>
              <option value="IDF" ${c.role === "IDF" ? "selected" : ""}>IDF</option>
              <option value="TE" ${c.role === "TE" ? "selected" : ""}>TE (Enclosure)</option>
            </select>
          </div>
          <label style="display:flex;align-items:center;gap:5px;font-size:11px;padding-top:16px;cursor:pointer;">
            <input type="checkbox" ${c.existing ? "checked" : ""} onchange="updateSelectedCabinet('existing', this.checked)" /> Existente en sitio
          </label>
        </div>
        ${showUplink ? `
        <div style="background:#FDF2F8;border:1px solid #FBCFE8;border-radius:6px;padding:7px;display:flex;flex-direction:column;gap:5px;">
          <div>
            <label style="font-size:10.5px;font-weight:700;color:#9D174D;">🔗 Conectar Backbone hacia (MDF / Uplink):</label>
            <select class="form-control" onchange="updateSelectedCabinet('uplink_cabinet_id', this.value)" style="width:100%;padding:4px 6px;font-size:11px;">
              <option value="">Automático (MDF Principal)</option>
              ${uplinkOpts}
            </select>
          </div>
          <div>
            <label style="font-size:10.5px;font-weight:700;color:#9D174D;">Medio de interconexión:</label>
            <select class="form-control" onchange="updateSelectedCabinet('backbone_medium', this.value)" style="width:100%;padding:4px 6px;font-size:11px;">
              <option value="Fibra OM4 MPO-12" ${(c.backbone_medium || "Fibra OM4 MPO-12") === "Fibra OM4 MPO-12" ? "selected" : ""}>Fibra OM4 MPO-12 (Alta Densidad)</option>
              <option value="Fibra Monomodo OS2" ${c.backbone_medium === "Fibra Monomodo OS2" ? "selected" : ""}>Fibra Monomodo OS2 (Larga Dist.)</option>
              <option value="Cobre Cat6A Redundante" ${c.backbone_medium === "Cobre Cat6A Redundante" ? "selected" : ""}>Cobre Cat6A (≤90m)</option>
            </select>
          </div>
        </div>` : ''}
        ${scsDesignState.cabinets.length > 1 ? `<button type="button" class="btn btn-danger-ghost btn-xs" onclick="deleteSelectedCanvasItem()">🗑️ Eliminar Gabinete</button>` : ''}
      </div>
    `;
  } else if (selectedElement.kind === "obstacle") {
    const o = scsDesignState.obstacles[selectedElement.index];
    if (!o) return;
    el.innerHTML = `
      <div style="display:flex;flex-direction:column;gap:7px;">
        <div><strong>🧱 Columna / Obstáculo:</strong></div>
        <input type="text" class="form-control" value="${escapeHtml(o.name || '')}" onchange="scsDesignState.obstacles[${selectedElement.index}].name = this.value; drawPlan();" style="width:100%;padding:4px 7px;font-size:11.5px;box-sizing:border-box;" />
        <button type="button" class="btn btn-danger-ghost btn-xs" onclick="deleteSelectedCanvasItem()">🗑️ Quitar Obstáculo</button>
      </div>
    `;
  } else if (selectedElement.kind === "tray_trunk") {
    const tr = (scsDesignState.tray_trunks || [])[selectedElement.index];
    if (!tr) return;
    let pxLen = 0;
    for (let i = 0; i < tr.length - 1; i++) pxLen += Math.hypot(tr[i + 1][0] - tr[i][0], tr[i + 1][1] - tr[i][1]);
    const mLen = (pxLen / Math.max(1, scsDesignState.params.scale_px_per_meter || 25)).toFixed(1);
    el.innerHTML = `
      <div style="display:flex;flex-direction:column;gap:7px;">
        <div><strong>🛤️ Escalerilla Troncal #${selectedElement.index + 1}</strong></div>
        <div style="font-size:11px;color:#475569;">Longitud aprox.: <strong>${mLen} m</strong> (${tr.length} vértices)</div>
        <button type="button" class="btn btn-danger-ghost btn-xs" onclick="deleteSelectedCanvasItem()">🗑️ Eliminar Tramo de Escalerilla</button>
      </div>
    `;
  }
}

function updateSelectedNode(field, val) {
  if (!selectedElement || selectedElement.kind !== "node") return;
  const n = scsDesignState.nodes[selectedElement.index];
  if (!n) return;
  n[field] = val;
  if (field === "port_prefix") {
    n.id = String(val || n.id).trim() || n.id;
  }
  drawPlan();
  refreshLiveCanvasPreview();
}

function updateSelectedCabinet(field, val) {
  if (!selectedElement || selectedElement.kind !== "cabinet") return;
  const c = scsDesignState.cabinets[selectedElement.index];
  if (!c) return;
  c[field] = val;
  scsDesignState.idf = scsDesignState.cabinets[0];
  drawPlan();
  refreshLiveCanvasPreview();
}

function resetSelectedNodePath() {
  if (!selectedElement || selectedElement.kind !== "node") return;
  const n = scsDesignState.nodes[selectedElement.index];
  if (n) {
    delete n.custom_path;
    drawPlan();
    refreshLiveCanvasPreview();
  }
}

function deleteSelectedCanvasItem() {
  if (!selectedElement) return;
  if (selectedElement.kind === "node") {
    scsDesignState.nodes.splice(selectedElement.index, 1);
  } else if (selectedElement.kind === "cabinet") {
    if (scsDesignState.cabinets.length > 1) {
      scsDesignState.cabinets.splice(selectedElement.index, 1);
      scsDesignState.idf = scsDesignState.cabinets[0];
    } else {
      showToast("⚠️ Debe quedar al menos 1 gabinete MDF/IDF principal en el plano.");
      return;
    }
  } else if (selectedElement.kind === "obstacle") {
    scsDesignState.obstacles.splice(selectedElement.index, 1);
  } else if (selectedElement.kind === "tray_trunk") {
    if (Array.isArray(scsDesignState.tray_trunks)) {
      scsDesignState.tray_trunks.splice(selectedElement.index, 1);
    }
  }
  selectedElement = null;
  drawPlan();
  renderCanvasInspector();
  refreshLiveCanvasPreview();
}

function renderCabinetRecommendations() {
  const el = document.getElementById("cabinet-recommendations-body");
  if (!el) return;
  const recs = scsDesignState.rawDesignResult?.cabinet_recommendations || [];
  if (!recs.length) {
    el.innerHTML = `<div style="color:#64748B;">Siembra nodos para calcular la recomendación preliminar en Unidades de Rack (U).</div>`;
    return;
  }
  el.innerHTML = recs.map((r) => `
    <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:6px;padding:7px 9px;margin-bottom:6px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong style="color:var(--mt-deep-blue);">${escapeHtml(r.cabinet_name)} (${escapeHtml(r.role)})</strong>
        <span style="background:#DBEAFE;color:#1E40AF;font-weight:700;padding:1px 6px;border-radius:4px;font-size:10.5px;">Sugerido: ${r.recommended_u}U</span>
      </div>
      <div style="font-size:10.8px;color:#475569;margin-top:3px;">
        ${r.assigned_nodes} concentraciones · <strong>${r.assigned_ports} puertos</strong> · Ocupación est.: ${r.estimated_used_u}U (${escapeHtml(r.enclosure_type)})
      </div>
      <div style="font-size:10px;color:#B45309;margin-top:2px;">ℹ️ ${escapeHtml(r.status)} (no agregado al BOM)</div>
    </div>
  `).join("");
}

function clearPlanItems() {
  if (confirm("¿Deseas limpiar los nodos sembrados y trayectorias personalizadas del plano?")) {
    scsDesignState.nodes = [];
    scsDesignState.rawDesignResult = null;
    selectedElement = null;
    drawPlan();
    renderCanvasInspector();
    renderCabinetRecommendations();
    const metricsEl = document.getElementById("live-canvas-metrics");
    if (metricsEl) metricsEl.textContent = "0 nodos · 0 puertos · Charola: 0.0 m";
  }
}

function _syncScsParamsFromUI() {
  scsDesignState.params.ceiling_height_m = parseFloat(document.getElementById("scs-ceiling-height")?.value || 3.8);
  scsDesignState.params.tray_height_m = parseFloat(document.getElementById("scs-tray-height")?.value || 3.2);
  scsDesignState.params.outlet_height_m = parseFloat(document.getElementById("scs-outlet-height")?.value || 0.45);
  scsDesignState.params.support_spacing_m = parseFloat(document.getElementById("scs-support-spacing")?.value || 1.5);
  scsDesignState.params.cable_category = document.getElementById("scs-cable-category")?.value || "Cat 6 UTP";
  scsDesignState.params.preferred_brand = document.getElementById("scs-brand")?.value || "Panduit";
  scsDesignState.params.tray_brand = document.getElementById("scs-tray-brand")?.value || "Charofil";
  scsDesignState.params.include_fiber = document.getElementById("scs-fiber-toggle") ? (document.getElementById("scs-fiber-toggle").value === "true") : false;
}

async function refreshLiveCanvasPreview() {
  if (!scsDesignState.nodes.length) {
    scsDesignState.rawDesignResult = null;
    drawPlan();
    renderCabinetRecommendations();
    const metricsEl = document.getElementById("live-canvas-metrics");
    if (metricsEl) metricsEl.textContent = "0 nodos · 0 puertos · Charola: 0.0 m";
    return;
  }
  _syncScsParamsFromUI();
  try {
    const resp = await fetch(`${API_BASE}/api/scs/compute-design`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        params: { ...scsDesignState.params, require_verified_design: false },
        idf: scsDesignState.cabinets[0] || scsDesignState.idf,
        cabinets: scsDesignState.cabinets,
        nodes: scsDesignState.nodes,
        obstacles: scsDesignState.obstacles,
        tray_trunks: scsDesignState.tray_trunks || [],
      }),
    });
    if (resp.ok) {
      const data = await resp.json();
      scsDesignState.rawDesignResult = data;
      drawPlan();
      renderCanvasInspector();
      renderCabinetRecommendations();
      const s = data.summary || {};
      const metricsEl = document.getElementById("live-canvas-metrics");
      if (metricsEl) {
        const warn90 = (s.exceeds_90m_nodes || []).length ? ` · ⚠️ ${s.exceeds_90m_nodes.length} >90m` : "";
        const latM = s.lateral_branch_meters ? ` · Ramales 90°: ${s.lateral_branch_meters} m` : "";
        metricsEl.textContent = `${s.total_nodes || 0} nodos · ${s.total_ports || 0} puertos · Escalerilla: ${s.tray_meters || 0} m${latM}${warn90}`;
      }
    }
  } catch (err) {
    console.warn("Preview route error:", err);
  }
}

// ---------------------------------------------------------------------------
// Cálculo Multi-Agente (Cobre TIA-568, Escalerilla TIA-569 y Fibra MPO TIA-942)
// Compuerta estricta: no cierra BOM si no hay escala verificada ni nodos
// ---------------------------------------------------------------------------
async function calculateRoutingAndBOM(silentIfEmpty = false) {
  const scsComp = document.getElementById("scs-company")?.value.trim() || "";
  const scsProj = document.getElementById("scs-project")?.value.trim() || "";
  const comp = scsComp || appState.metadata.company || "Cliente";
  const proj = scsProj || appState.metadata.project || "Cableado";
  const deliv = document.getElementById("scs-delivery-weeks") ? document.getElementById("scs-delivery-weeks").value.trim() : "Por definir";
  const curr = document.getElementById("scs-currency") ? document.getElementById("scs-currency").value : "USD";

  appState.metadata.company = comp;
  appState.metadata.project = proj;
  appState.metadata.delivery_weeks = deliv;
  appState.metadata.currency = curr;
  if (window.MTnetProjects && comp && comp !== "Cliente" && window.MTnetProjects.isAutoReplaceableFolio(appState.metadata.quote_id, Boolean(appState.metadata._manualFolio))) {
    const rev = window.MTnetProjects.parseFolioRevision(appState.metadata.quote_id);
    appState.metadata.quote_id = window.MTnetProjects.calculateFolio(comp, rev.major, rev.minor);
  }

  _syncScsParamsFromUI();

  const verifyFirst = Boolean(document.getElementById("scs-verify-before-design")?.checked);
  if (verifyFirst) {
    showToast("🔍 Verificando hojas técnicas SCS antes de calcular diseño...");
    await runScsDatasheetCheck(false, true);
  }

  // Guardar foto previa de enlaces para mostrar diferencias (Δ) en trazabilidad
  if (scsDesignState.rawDesignResult && Array.isArray(scsDesignState.rawDesignResult.routed_nodes)) {
    const snap = {};
    scsDesignState.rawDesignResult.routed_nodes.forEach((rn) => {
      snap[rn.id] = { horizontal_distance_m: rn.horizontal_distance_m, total_cable_m: rn.total_cable_m };
    });
    scsDesignState.previousTraceNodes = snap;
  }

  try {
    const payload = {
      params: { ...scsDesignState.params, require_verified_design: true },
      idf: scsDesignState.cabinets[0] || scsDesignState.idf,
      cabinets: scsDesignState.cabinets,
      nodes: scsDesignState.nodes,
      obstacles: scsDesignState.obstacles,
      tray_trunks: scsDesignState.tray_trunks || [],
    };

    const resp = await fetch(`${API_BASE}/api/scs/compute-design`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const data = await resp.json().catch(() => ({}));

    if (resp.status === 400 && data.status === "blocked_uncalibrated") {
      if (!silentIfEmpty) {
        showToast(`⛔ ${data.detail}`);
        goToStep(2);
      }
      return;
    }

    if (resp.ok) {
      scsDesignState.rawDesignResult = data;
      drawPlan();
      renderCabinetRecommendations();

      const bomItems = data.bom_items || [];
      appState.items = bomItems.map((b, idx) => ({
        section: 1,
        code: `1.${idx + 1}`,
        vendor: b.vendor || "Panduit",
        description: b.description || "",
        part_number: b.part_number || "",
        qty: parseFloat(b.qty || 1),
        unit: b.unit || "pza",
        cost_type: b.cost_type || "Material",
        base_cost_usd: parseFloat(b.base_cost_usd || 0),
        base_cost_mxn: 0.0,
        cost_source: b.cost_source || "catalog_estimate",
        calc_basis: b.calc_basis || "",
        sub_costs_mxn: [],
        gp_var: 0.0,
        cost_var: 0.0,
      }));

      populateUIFromState();
      recalculate();
      renderTraceabilityAuditPanel();
      updateBrandButtonsUI();
      goToStep(3);
      runScsMultiAgentReview(false, true);
      showToast(`¡Agentes de ingeniería ejecutados! ${data.summary.total_ports} enlaces · ${data.summary.tray_meters} m de charola única.`);
    } else {
      showToast(data.detail || "Error al ejecutar cálculo de cableado estructurado.");
    }
  } catch (err) {
    showToast("Error de conexión con el motor de cableado.");
  }
}

// Conmutadores de Marca en Paso 3
function switchBOMConnectivityBrand(brand) {
  scsDesignState.params.preferred_brand = brand;
  const sel = document.getElementById("scs-brand");
  if (sel) sel.value = brand;
  calculateRoutingAndBOM();
  showToast(`Conectividad cambiada a ${brand}. Se regeneraron SKUs de cobre y fibra.`);
}

function switchBOMTrayBrand(trayBrand) {
  scsDesignState.params.tray_brand = trayBrand;
  const sel = document.getElementById("scs-tray-brand");
  if (sel) sel.value = trayBrand;
  calculateRoutingAndBOM();
  showToast(`Canalización cambiada a ${trayBrand}. Se regeneraron tramos de charola y bajantes.`);
}

function updateBrandButtonsUI() {
  const brands = ["panduit", "siemon", "commscope"];
  brands.forEach((b) => {
    const el = document.getElementById(`btn-brand-${b}`);
    if (el) {
      if (b.toLowerCase() === scsDesignState.params.preferred_brand.toLowerCase()) el.classList.add("active");
      else el.classList.remove("active");
    }
  });

  const trays = ["charofil", "cablofil"];
  trays.forEach((t) => {
    const el = document.getElementById(`btn-tray-${t}`);
    if (el) {
      if (t.toLowerCase() === scsDesignState.params.tray_brand.toLowerCase()) el.classList.add("active");
      else el.classList.remove("active");
    }
  });
}

// ---------------------------------------------------------------------------
// MOTOR FINANCIERO OFICIAL (IDÉNTICO A DATACENTER APP)
// ---------------------------------------------------------------------------
function excelRound(num, dec = 2) {
  const factor = Math.pow(10, dec);
  return Math.round((num + Number.EPSILON) * factor) / factor;
}

function computeClientProposal(state) {
  const curCtrl = state.currency_control || {};
  const dofRate = parseFloat(curCtrl.dof_rate || 18.54);
  const protDays = parseFloat(curCtrl.protection_days || 90);
  const projMonths = parseFloat(curCtrl.projected_months || 3.0);

  const tcDllsMxn = excelRound(dofRate * Math.pow(1.01115, projMonths), 4);
  const tcMxnDlls = excelRound(dofRate * Math.pow(0.991, projMonths), 4);

  const currency = (state.metadata && state.metadata.currency) || "USD";
  const gpCfg = state.gp_config || {};
  const disc = parseFloat(gpCfg.general_discount || 0.0);

  const gpMap = {
    Material: parseFloat(gpCfg.Material ?? 0.20),
    "MT Service": parseFloat(gpCfg["MT Service"] ?? 0.40),
    "Inst. Specialized": parseFloat(gpCfg["Inst. Specialized"] ?? 0.25),
    "Inst. Conduit": parseFloat(gpCfg["Inst. Conduit"] ?? 0.25),
    "Inst. SCS": parseFloat(gpCfg["Inst. SCS"] ?? 0.50),
    "Travel Expenses": parseFloat(gpCfg["Travel Expenses"] ?? 0.30),
    "Additional Expenses": parseFloat(gpCfg["Additional Expenses"] ?? 0.20),
  };

  const itemCatCosts = {
    Material: 0.0,
    "MT Service": 0.0,
    "Inst. Specialized": 0.0,
    "Inst. Conduit": 0.0,
    "Inst. SCS": 0.0,
    "Travel Expenses": 0.0,
    "Additional Expenses": 0.0,
  };

  let subtotalSale = 0.0;

  const calcItems = (state.items || []).map((it, i) => {
    const qty = parseFloat(it.qty || 0);
    const subMxn = Array.isArray(it.sub_costs_mxn) ? it.sub_costs_mxn : [];
    let baseMxn = parseFloat(it.base_cost_mxn || 0);
    let mxnFormula = it.base_cost_mxn_formula || null;

    if (subMxn.length > 1) {
      baseMxn = subMxn.reduce((acc, sc) => acc + parseFloat(sc.amount || 0), 0);
      const nonZero = subMxn.filter((sc) => parseFloat(sc.amount || 0) !== 0).map((sc) => parseFloat(sc.amount).toFixed(2));
      mxnFormula = nonZero.length > 1 ? "=" + nonZero.join("+") : null;
    }

    const subUsd = Array.isArray(it.sub_costs_usd) ? it.sub_costs_usd : [];
    let baseUsd = parseFloat(it.base_cost_usd || 0);
    let usdFormula = it.base_cost_usd_formula || null;

    if (subUsd.length > 1) {
      baseUsd = subUsd.reduce((acc, sc) => acc + parseFloat(sc.amount || 0), 0);
      const nonZeroU = subUsd.filter((sc) => parseFloat(sc.amount || 0) !== 0).map((sc) => parseFloat(sc.amount).toFixed(2));
      usdFormula = nonZeroU.length > 1 ? "=" + nonZeroU.join("+") : null;
    }

    const gpVar = parseFloat(it.gp_var || 0);
    const costVar = parseFloat(it.cost_var || 0);
    const cType = gpMap[it.cost_type] !== undefined ? it.cost_type : "Material";

    const unitCostUsd = (baseUsd + (tcMxnDlls ? baseMxn / tcMxnDlls : 0)) * (1 + costVar);
    const unitCostMxn = (baseUsd * tcDllsMxn + baseMxn) * (1 + costVar);
    const unitCost = currency === "USD" ? unitCostUsd : unitCostMxn;

    const totalCost = unitCost * qty;
    let denom = 1.0 - gpMap[cType] - gpVar;
    if (denom <= 0.0001) denom = 0.01;

    const unitPrice = excelRound(((1.0 - disc) * unitCost) / denom, 2);
    const amount = Math.round(qty * unitPrice * 100) / 100;
    const realGp = amount > 0 ? (amount - totalCost) / amount : 0;

    itemCatCosts[cType] = (itemCatCosts[cType] || 0) + totalCost;
    subtotalSale += amount;

    return {
      ...it,
      code: `1.${i + 1}`,
      qty,
      cost_type: cType,
      base_cost_usd: Math.round(baseUsd * 100) / 100,
      base_cost_usd_formula: usdFormula,
      base_cost_mxn: Math.round(baseMxn * 100) / 100,
      base_cost_mxn_formula: mxnFormula,
      gp_var: gpVar,
      cost_var: costVar,
      base_total_cost_usd: Math.round(baseUsd * (1 + costVar) * qty * 100) / 100,
      base_total_cost_mxn: Math.round(baseMxn * (1 + costVar) * qty * 100) / 100,
      unit_cost: unitCost,
      total_unit_cost_usd: Math.round(unitCostUsd * 100) / 100,
      total_unit_cost_mxn: Math.round(unitCostMxn * 100) / 100,
      total_cost_usd: Math.round(unitCostUsd * qty * 100) / 100,
      total_cost_mxn: Math.round(unitCostMxn * qty * 100) / 100,
      total_cost: Math.round(totalCost * 100) / 100,
      unit_price: unitPrice,
      amount,
      real_gp: realGp,
    };
  });

  // Renglones de Viáticos y Gastos Adicionales
  const trvRows = (state.travel_table && state.travel_table.rows) || [];
  const reflectTop = Boolean(state.travel_table && state.travel_table.include_in_summary);

  let totalViaticosMxn = 0;
  let totalViaticosPropCost = 0;
  let totalViaticosPropSale = 0;

  const calcTravelRows = trvRows.map((r) => {
    const rowOrig = evaluateTravelRow(r);
    const rCurr = (r.currency || "MXN").toUpperCase();
    const cType = gpMap[r.cost_type] !== undefined ? r.cost_type : "Travel Expenses";

    const rowMxn = rCurr === "MXN" ? rowOrig : rowOrig * tcDllsMxn;
    const rowPropCost =
      currency === "USD"
        ? rCurr === "USD"
          ? rowOrig
          : tcMxnDlls
          ? rowOrig / tcMxnDlls
          : 0
        : rCurr === "USD"
        ? rowOrig * tcDllsMxn
        : rowOrig;

    const cGp = gpMap[cType] ?? 0.30;
    const denom = Math.max(0.01, 1.0 - cGp);
    const rowPropSale = excelRound(((1.0 - disc) * rowPropCost) / denom, 2);

    totalViaticosMxn += rowMxn;
    totalViaticosPropCost += rowPropCost;
    totalViaticosPropSale += rowPropSale;

    if (reflectTop) {
      itemCatCosts[cType] = (itemCatCosts[cType] || 0) + rowPropCost;
    }

    return {
      ...r,
      row_total_orig: rowOrig,
      row_total_mxn: rowMxn,
      row_prop_cost: rowPropCost,
      row_prop_sale: rowPropSale,
    };
  });

  // Costos manuales directos en Resumen Financiero
  const manualCat = state.manual_category_costs || defaultManualCategoryCosts();
  const catCosts = { ...itemCatCosts };

  Object.keys(manualCat).forEach((k) => {
    const mVal = parseFloat(manualCat[k] || 0);
    if (mVal > 0) {
      catCosts[k] = (catCosts[k] || 0) + mVal;
    }
  });

  subtotalSale = Math.round(subtotalSale * 100) / 100;
  const totalCost = Object.values(catCosts).reduce((a, b) => a + b, 0);
  const profit = subtotalSale - totalCost;
  const globalGp = subtotalSale > 0 ? profit / subtotalSale : 0;

  return {
    tcDllsMxn,
    tcMxnDlls,
    pctDllsMxn: (Math.pow(1.01115, projMonths) - 1) * 100,
    pctMxnDlls: (1 / Math.pow(0.991, projMonths) - 1) * 100,
    itemCatCosts,
    catCosts,
    totalCost,
    subtotalSale,
    profit,
    globalGp,
    iva: subtotalSale * 0.16,
    totalWithIva: subtotalSale * 1.16,
    totalViaticosMxn,
    totalViaticosPropCost,
    totalViaticosPropSale,
    travelRows: calcTravelRows,
    items: calcItems,
  };
}

function evaluateTravelRow(r) {
  const cu = parseFloat(r.unit_cost || 0);
  const p = parseFloat(r.personas || 1);
  const d = parseFloat(r.dias || 1);
  const mult = r.multiplier || "cu*p*d";

  if (mult === "cu*p*d") return cu * p * d;
  if (mult === "cu*p") return cu * p;
  if (mult === "cu*d") return cu * d;
  if (mult === "cu") return cu;
  return cu * p * d;
}

let lastCalculated = null;

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function parseFormattedMoney(str) {
  if (typeof str === "number") return str;
  const cleaned = String(str || "").replace(/[^0-9.\-]/g, "");
  const v = parseFloat(cleaned);
  return isNaN(v) ? 0.0 : v;
}

function unformatMoneyInput(el, rawVal) {
  const num = parseFloat(rawVal || 0);
  el.value = num !== 0 ? String(num) : "";
  el.select();
}

function recalculate(syncFromUi = true) {
  if (syncFromUi) {
    syncStateFromUI(false);
  }
  if (!isSuppressingTouch) {
    touchProjectVersion();
  } else {
    renderVersionStatusBadge();
  }
  const calc = computeClientProposal(appState);
  lastCalculated = calc;
  renderSummary(calc);
  renderItemsTable(calc.items);
  renderTravelTable(calc.travelRows, calc);
  renderDofUI(calc);
}

function syncStateFromUI(triggerRecalc = true) {
  if (!appState.manual_category_costs) {
    appState.manual_category_costs = defaultManualCategoryCosts();
  }
  const m = appState.metadata;
  if (document.getElementById("meta-quote-id")) m.quote_id = document.getElementById("meta-quote-id").value;
  
  // Cliente / Empresa (priorizar campo activo de Datos Generales; mantener sincronizado Paso 1)
  if (document.getElementById("meta-company")) {
    m.company = document.getElementById("meta-company").value;
    if (document.getElementById("scs-company")) document.getElementById("scs-company").value = m.company;
  } else if (document.getElementById("scs-company")) {
    m.company = document.getElementById("scs-company").value;
  }

  // Descripción del Proyecto
  if (document.getElementById("meta-project")) {
    m.project = document.getElementById("meta-project").value;
    if (document.getElementById("scs-project")) document.getElementById("scs-project").value = m.project;
  } else if (document.getElementById("scs-project")) {
    m.project = document.getElementById("scs-project").value;
  }

  if (document.getElementById("meta-alias")) {
    appState.alias = document.getElementById("meta-alias").value;
  }

  // Alcance
  if (document.getElementById("meta-scope")) m.scope = document.getElementById("meta-scope").value;

  // Tiempo de Entrega
  if (document.getElementById("scs-delivery-weeks")) {
    m.delivery_weeks = document.getElementById("scs-delivery-weeks").value;
    if (document.getElementById("meta-delivery-weeks")) document.getElementById("meta-delivery-weeks").value = m.delivery_weeks;
  } else if (document.getElementById("meta-delivery-weeks")) {
    m.delivery_weeks = document.getElementById("meta-delivery-weeks").value;
  }
  if (m.delivery_weeks) {
    if (!appState.annexes) appState.annexes = {};
    if (!appState.annexes.excel_notes) appState.annexes.excel_notes = {};
    appState.annexes.excel_notes.delivery_time = m.delivery_weeks;
    if (document.getElementById("narrative-delivery")) document.getElementById("narrative-delivery").value = m.delivery_weeks;
  }

  // Moneda
  if (document.getElementById("scs-currency")) {
    m.currency = document.getElementById("scs-currency").value;
  }

  // Idioma
  const prevLang = m.language || "Español";
  const langVal = document.getElementById("meta-lang")?.value || document.getElementById("scs-language")?.value || "Español";
  m.language = langVal;
  if (prevLang !== langVal) {
    const isNewEn = String(langVal || "").toLowerCase().startsWith("ingl") || String(langVal || "").toLowerCase().startsWith("en");
    const curTerms = String((appState.annexes && appState.annexes.commercial_terms) || "").trim();
    if (!curTerms || curTerms === DEFAULT_COMMERCIAL_TERMS_ES || curTerms === DEFAULT_COMMERCIAL_TERMS_EN) {
      if (!appState.annexes) appState.annexes = {};
      appState.annexes.commercial_terms = isNewEn ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
      const termsEditorEl = document.getElementById("commercial-terms-editor");
      if (termsEditorEl) termsEditorEl.value = appState.annexes.commercial_terms;
    }
  }
  const termsEl = document.getElementById("commercial-terms-editor");
  if (termsEl) {
    if (!appState.annexes) appState.annexes = {};
    appState.annexes.commercial_terms = termsEl.value;
  }

  if (document.getElementById("meta-validity")) m.validity_days = parseInt(document.getElementById("meta-validity").value || 15, 10);
  if (document.getElementById("meta-credit")) m.credit_days = parseInt(document.getElementById("meta-credit").value || 30, 10);
  if (document.getElementById("meta-author")) m.created_by = document.getElementById("meta-author").value;
  if (document.getElementById("meta-email")) m.author_email = document.getElementById("meta-email").value;

  const curCtrl = appState.currency_control;
  if (document.getElementById("ctrl-dof-rate")) curCtrl.dof_rate = parseFloat(document.getElementById("ctrl-dof-rate").value || 18.54);
  if (document.getElementById("ctrl-prot-days")) curCtrl.protection_days = parseInt(document.getElementById("ctrl-prot-days").value || 90);
  if (document.getElementById("ctrl-proj-months")) curCtrl.projected_months = parseFloat(document.getElementById("ctrl-proj-months").value || 3);

  const gpCfg = appState.gp_config;
  if (document.getElementById("gp-mat")) gpCfg.Material = parseFloat(document.getElementById("gp-mat").value || 20) / 100;
  if (document.getElementById("gp-serv")) gpCfg["MT Service"] = parseFloat(document.getElementById("gp-serv").value || 40) / 100;
  if (document.getElementById("gp-spec")) gpCfg["Inst. Specialized"] = parseFloat(document.getElementById("gp-spec").value || 25) / 100;
  if (document.getElementById("gp-cond")) gpCfg["Inst. Conduit"] = parseFloat(document.getElementById("gp-cond").value || 25) / 100;
  if (document.getElementById("gp-scs")) gpCfg["Inst. SCS"] = parseFloat(document.getElementById("gp-scs").value || 50) / 100;
  if (document.getElementById("gp-trav")) gpCfg["Travel Expenses"] = parseFloat(document.getElementById("gp-trav").value || 30) / 100;
  if (document.getElementById("gp-add")) gpCfg["Additional Expenses"] = parseFloat(document.getElementById("gp-add").value || 20) / 100;
  if (document.getElementById("gp-disc")) gpCfg.general_discount = parseFloat(document.getElementById("gp-disc").value || 0) / 100;

  if (document.getElementById("rate-mt-serv")) gpCfg.mt_service_rate_usd = parseFloat(document.getElementById("rate-mt-serv").value || 45);
  if (document.getElementById("rate-mt-cloud")) gpCfg.mt_cloud_rate_usd = parseFloat(document.getElementById("rate-mt-cloud").value || 60);

  if (triggerRecalc) {
    recalculate(false);
  }
}

function populateUIFromState() {
  isSuppressingTouch = true;
  try {
    ensureProjectIdentity();
    const m = appState.metadata;
    const isEn = String(m.language || "Español").toLowerCase().startsWith("ingl") || String(m.language || "").toLowerCase().startsWith("en");
    const tbdStr = isEn ? "To be confirmed" : "Por definir";
    const delivVal = m.delivery_weeks || tbdStr;
    if (document.getElementById("meta-quote-id")) document.getElementById("meta-quote-id").value = m.quote_id || "";
    if (document.getElementById("meta-company")) document.getElementById("meta-company").value = m.company || "";
    if (document.getElementById("scs-company")) document.getElementById("scs-company").value = m.company || "";
    if (document.getElementById("meta-project")) document.getElementById("meta-project").value = m.project || "";
    if (document.getElementById("scs-project")) document.getElementById("scs-project").value = m.project || "";
    if (!appState._manualAlias && window.MTnetProjects) {
      appState.alias = window.MTnetProjects.composeSaveName(m.quote_id, m.project);
    }
    if (document.getElementById("meta-alias")) {
      document.getElementById("meta-alias").value = appState.alias || (window.MTnetProjects ? window.MTnetProjects.composeSaveName(m.quote_id, m.project) : "");
    }
    if (document.getElementById("meta-scope")) document.getElementById("meta-scope").value = m.scope || "";
    if (document.getElementById("meta-delivery-weeks")) document.getElementById("meta-delivery-weeks").value = delivVal;
    if (document.getElementById("scs-delivery-weeks")) document.getElementById("scs-delivery-weeks").value = delivVal;
    if (document.getElementById("scs-currency")) document.getElementById("scs-currency").value = m.currency || "USD";
    if (document.getElementById("meta-lang")) document.getElementById("meta-lang").value = m.language || "Español";
    if (document.getElementById("scs-language")) document.getElementById("scs-language").value = m.language || "Español";
    if (document.getElementById("meta-validity")) document.getElementById("meta-validity").value = m.validity_days || 15;
    if (document.getElementById("meta-credit")) document.getElementById("meta-credit").value = m.credit_days || 30;
    if (document.getElementById("meta-author")) document.getElementById("meta-author").value = m.created_by || "Tomas Orozco";
    if (document.getElementById("meta-email")) document.getElementById("meta-email").value = m.author_email || "torozco@mtnet.com.mx";

    const curCtrl = appState.currency_control;
    if (document.getElementById("ctrl-dof-rate")) document.getElementById("ctrl-dof-rate").value = curCtrl.dof_rate || 18.54;
    if (document.getElementById("ctrl-prot-days")) document.getElementById("ctrl-prot-days").value = curCtrl.protection_days || 90;
    if (document.getElementById("ctrl-proj-months")) document.getElementById("ctrl-proj-months").value = curCtrl.projected_months || 3;

    const gpCfg = appState.gp_config;
    if (document.getElementById("gp-mat")) document.getElementById("gp-mat").value = Math.round((gpCfg.Material ?? 0.20) * 100);
    if (document.getElementById("gp-serv")) document.getElementById("gp-serv").value = Math.round((gpCfg["MT Service"] ?? 0.40) * 100);
    if (document.getElementById("gp-spec")) document.getElementById("gp-spec").value = Math.round((gpCfg["Inst. Specialized"] ?? 0.25) * 100);
    if (document.getElementById("gp-cond")) document.getElementById("gp-cond").value = Math.round((gpCfg["Inst. Conduit"] ?? 0.25) * 100);
    if (document.getElementById("gp-scs")) document.getElementById("gp-scs").value = Math.round((gpCfg["Inst. SCS"] ?? 0.50) * 100);
    if (document.getElementById("gp-trav")) document.getElementById("gp-trav").value = Math.round((gpCfg["Travel Expenses"] ?? 0.30) * 100);
    if (document.getElementById("gp-add")) document.getElementById("gp-add").value = Math.round((gpCfg["Additional Expenses"] ?? 0.20) * 100);
    if (document.getElementById("gp-disc")) document.getElementById("gp-disc").value = Math.round((gpCfg.general_discount ?? 0.0) * 100);

    if (document.getElementById("rate-mt-serv")) document.getElementById("rate-mt-serv").value = gpCfg.mt_service_rate_usd || 45;
    if (document.getElementById("rate-mt-cloud")) document.getElementById("rate-mt-cloud").value = gpCfg.mt_cloud_rate_usd || 60;

    populateNarrativeUI();
    renderVersionStatusBadge();
  } finally {
    isSuppressingTouch = false;
  }
}

// ---------------------------------------------------------------------------
// Renderizado de la Tabla 1 (Partidas de la Cotización con Celdas Editables)
// ---------------------------------------------------------------------------
function renderItemsTable(calculatedItems) {
  const items = calculatedItems || (lastCalculated && lastCalculated.items) || appState.items || [];
  const tbody = document.getElementById("items-tbody");
  if (!tbody) return;
  tbody.innerHTML = "";

  const hideZero = document.getElementById("chk-hide-zero")?.checked;
  const currency = appState.metadata.currency || "USD";

  const costTypes = [
    "Material",
    "MT Service",
    "Inst. Specialized",
    "Inst. Conduit",
    "Inst. SCS",
    "Travel Expenses",
    "Additional Expenses",
  ];

  items.forEach((it, idx) => {
    if (hideZero && parseFloat(it.qty || 0) === 0) return;

    const tr = document.createElement("tr");
    tr.id = `item-tr-${idx}`;
    if (parseFloat(it.qty || 0) <= 0) tr.className = "zero-qty-row";

    const optsHtml = costTypes
      .map((ct) => `<option value="${ct}" ${it.cost_type === ct ? "selected" : ""}>${ct}</option>`)
      .join("");

    const subMxnCount = (it.sub_costs_mxn || []).length;
    const subMxnBadgeText =
      subMxnCount > 1
        ? `∑ ${subMxnCount} costos (${it.base_cost_mxn_formula || ''})`
        : `+ Sub-costo / Adic.`;

    const subUsdCount = (it.sub_costs_usd || []).length;
    const subUsdBadgeText =
      subUsdCount > 1
        ? `∑ ${subUsdCount} costos (${it.base_cost_usd_formula || ''})`
        : `+ Sub-costo / Adic.`;

    const gpPctVal = ((it.real_gp !== undefined ? it.real_gp : 0.20) * 100).toFixed(1);
    const traceHtml = it.calc_basis
      ? `<div class="trace-pill" title="Origen de ingeniería calculado">📐 ${escapeHtml(it.calc_basis)}</div>`
      : "";

    tr.innerHTML = `
      <td style="font-weight:700;text-align:center;color:var(--mt-navy);">${it.code || `1.${idx + 1}`}</td>
      <td><input type="text" value="${escapeHtml(it.vendor || '')}" onchange="updateItemField(${idx}, 'vendor', this.value)" /></td>
      <td>
        <textarea rows="1" onchange="updateItemField(${idx}, 'description', this.value)">${escapeHtml(it.description || '')}</textarea>
        ${traceHtml}
      </td>
      <td><input type="text" value="${escapeHtml(it.part_number || '')}" style="font-family:monospace;font-weight:700;color:#0369A1;" onchange="updateItemField(${idx}, 'part_number', this.value)" /></td>
      <td><input type="number" min="0" step="any" style="width:100%;min-width:80px;text-align:center;font-weight:700;" value="${it.qty}" onchange="updateItemField(${idx}, 'qty', parseFloat(this.value || 0))" onkeydown="if(event.key==='Enter'){this.blur();}" /></td>
      <td><input type="text" style="text-align:center;" value="${escapeHtml(it.unit || 'pza')}" onchange="updateItemField(${idx}, 'unit', this.value)" /></td>
      <td class="cell-computed cell-price">${formatCurrency(it.unit_price || 0, currency)}</td>
      <td class="cell-computed cell-amount">${formatCurrency(it.amount || 0, currency)}</td>
      <td style="background:#F8FAFC;">
        <select onchange="updateItemField(${idx}, 'cost_type', this.value)">${optsHtml}</select>
      </td>
      <td style="background:#F8FAFC;">
        <input type="text" class="money-input" value="${formatCurrency(it.base_cost_usd || 0, 'USD')}"
          onfocus="unformatMoneyInput(this, ${it.base_cost_usd || 0})"
          onblur="updateBaseCostUsdDirect(${idx}, parseFormattedMoney(this.value))" />
        <div style="text-align:right;">
          <span class="subcost-pill" onclick="toggleSubCostDrawer(${idx}, 'USD')" title="Sumar costos adicionales o componentes en USD (Columna O del Excel)">
            ${escapeHtml(subUsdBadgeText)}
          </span>
        </div>
      </td>
      <td class="cell-computed cell-cost" style="background:#F8FAFC;" title="Costo Total USD = Costo Unit. USD × Cant.">${formatCurrency(it.base_total_cost_usd ?? ((it.base_cost_usd || 0) * (it.qty || 0)), 'USD')}</td>
      <td style="background:#F8FAFC;">
        <input type="text" class="money-input" value="${formatCurrency(it.base_cost_mxn || 0, 'MXN')}"
          onfocus="unformatMoneyInput(this, ${it.base_cost_mxn || 0})"
          onblur="updateBaseCostMxnDirect(${idx}, parseFormattedMoney(this.value))" />
        <div style="text-align:right;">
          <span class="subcost-pill" onclick="toggleSubCostDrawer(${idx}, 'MXN')" title="Sumar costos adicionales o componentes en MXN (Columna P del Excel)">
            ${escapeHtml(subMxnBadgeText)}
          </span>
        </div>
      </td>
      <td class="cell-computed cell-cost" style="background:#F8FAFC;" title="Costo Total MXN = Costo Unit. MXN × Cant.">${formatCurrency(it.base_total_cost_mxn ?? ((it.base_cost_mxn || 0) * (it.qty || 0)), 'MXN')}</td>
      <td class="cell-computed cell-cost" style="background:#EFF6FF;font-weight:700;" title="Costo Total Combinado en ${currency} = suma de Costo Total USD y Costo Total MXN convertidos (Unitario: ${formatCurrency(it.unit_cost || 0, currency)})">${formatCurrency(it.total_cost || 0, currency)}</td>
      <td class="cell-computed" style="background:#F8FAFC;text-align:right;">
        <div style="display:inline-flex;align-items:center;gap:1px;justify-content:flex-end;">
          <input type="number" step="0.5" class="cell-input" style="width:48px;padding:2px 3px;text-align:right;font-weight:700;color:#002781;font-size:11.5px;border:1px solid #CBD5E1;border-radius:4px;background:#FFFFFF;" 
                 value="${gpPctVal}" 
                 oninput="updateItemGpDirect(${idx}, this.value)" 
                 title="Modificar margen GP directo de esta partida" />
          <span style="font-weight:700;color:#002781;font-size:11px;">%</span>
        </div>
      </td>
      <td style="text-align:center;background:#F8FAFC;">
        <button class="btn btn-danger-ghost" onclick="removeItem(${idx})" title="Eliminar partida">✕</button>
      </td>
    `;
    tbody.appendChild(tr);

    // Sub-cost drawer desplegable
    const activeDrawerCurr = openSubCostRows[idx];
    if (activeDrawerCurr) {
      const isUsdDrawer = activeDrawerCurr === "USD";
      const listField = isUsdDrawer ? "sub_costs_usd" : "sub_costs_mxn";
      const baseVal = isUsdDrawer ? it.base_cost_usd : it.base_cost_mxn;
      const formulaVal = isUsdDrawer ? it.base_cost_usd_formula : it.base_cost_mxn_formula;
      const colLetter = isUsdDrawer ? "O" : "P";

      const subTr = document.createElement("tr");
      const subList = appState.items[idx][listField] || [{ label: "Costo Principal", amount: baseVal }];
      const subRowsHtml = subList
        .map(
          (sc, scIdx) => `
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:5px;">
            <span style="font-size:11.5px;font-weight:700;color:var(--mt-blue);">#${scIdx + 1}</span>
            <input type="text" class="form-control" style="max-width:260px;padding:3px 7px;font-size:11.5px;" value="${escapeHtml(sc.label)}" placeholder="Concepto (ej. Conector, Flete, Accesorio)" onchange="updateSubCost(${idx}, ${scIdx}, 'label', this.value, '${activeDrawerCurr}')" />
            <input type="text" class="form-control money-input" style="max-width:135px;padding:3px 7px;font-size:11.5px;" value="${formatCurrency(sc.amount, activeDrawerCurr)}"
              onfocus="unformatMoneyInput(this, ${sc.amount})"
              onblur="updateSubCost(${idx}, ${scIdx}, 'amount', parseFormattedMoney(this.value), '${activeDrawerCurr}')" />
            <span style="font-size:11px;font-weight:700;color:var(--mt-deep-blue);">${activeDrawerCurr}</span>
            <button class="btn btn-danger-ghost btn-xs" onclick="removeSubCost(${idx}, ${scIdx}, '${activeDrawerCurr}')">Eliminar</button>
          </div>
        `
        )
        .join("");

      subTr.innerHTML = `
        <td colspan="16" style="background:#F0F6FF;padding:8px 14px;">
          <div class="subcost-drawer">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <strong style="font-size:12px;color:var(--mt-deep-blue);">
                ∑ Desglose de Sumatoria de Costos en ${activeDrawerCurr} para Partida ${it.code || `1.${idx+1}`} (Total: ${formatCurrency(baseVal, activeDrawerCurr)} · Celda ${colLetter} Excel: <code>${formulaVal || "=" + baseVal}</code>)
              </strong>
              <div>
                <button class="btn btn-secondary btn-xs" onclick="addSubCost(${idx}, '${activeDrawerCurr}')">+ Agregar Componente / Accesorio</button>
                <button class="btn btn-secondary btn-xs" onclick="toggleSubCostDrawer(${idx}, '${activeDrawerCurr}')">Cerrar ✕</button>
              </div>
            </div>
            ${subRowsHtml}
          </div>
        </td>
      `;
      tbody.appendChild(subTr);
    }
  });

  // Actualizar selector de partidas destino para extras
  updateExtraTargetDropdown();
}

function updateItemGpDirect(idx, val) {
  const it = appState.items[idx];
  if (!it) return;
  const num = parseFloat(val);
  if (isNaN(num)) return;
  const targetGp = num / 100.0;
  const cType = it.cost_type || "Material";
  const catGp = (appState.gp_config && appState.gp_config[cType] !== undefined)
    ? appState.gp_config[cType]
    : 0.20;
  it.gp_var = targetGp - catGp;
  recalculate(false);
}

function toggleSubCostDrawer(idx, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[idx][listField] || !appState.items[idx][listField].length) {
    appState.items[idx][listField] = [
      { label: "Costo Base", amount: parseFloat(appState.items[idx][baseField] || 0) },
    ];
  }
  openSubCostRows[idx] = openSubCostRows[idx] === c ? null : c;
  recalculate(false);
}

function addSubCost(idx, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[idx][listField]) {
    appState.items[idx][listField] = [
      { label: "Costo Base", amount: parseFloat(appState.items[idx][baseField] || 0) },
    ];
  }
  appState.items[idx][listField].push({
    label: "Accesorio / Costo adicional",
    amount: c === "USD" ? 50.0 : 500.0,
  });
  const total = appState.items[idx][listField].reduce((a, b) => a + parseFloat(b.amount || 0), 0);
  appState.items[idx][baseField] = Math.round(total * 100) / 100;
  recalculate(false);
}

function updateSubCost(itemIdx, scIdx, field, val, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[itemIdx] || !appState.items[itemIdx][listField] || !appState.items[itemIdx][listField][scIdx]) return;
  appState.items[itemIdx][listField][scIdx][field] = val;
  const total = appState.items[itemIdx][listField].reduce((a, b) => a + parseFloat(b.amount || 0), 0);
  appState.items[itemIdx][baseField] = Math.round(total * 100) / 100;
  recalculate(false);
}

function removeSubCost(itemIdx, scIdx, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[itemIdx] || !appState.items[itemIdx][listField]) return;
  appState.items[itemIdx][listField].splice(scIdx, 1);
  const total = appState.items[itemIdx][listField].reduce((a, b) => a + parseFloat(b.amount || 0), 0);
  appState.items[itemIdx][baseField] = Math.round(total * 100) / 100;
  recalculate(false);
}

function updateBaseCostUsdDirect(idx, val) {
  appState.items[idx].base_cost_usd = val;
  appState.items[idx].sub_costs_usd = [{ label: "Costo Base USD", amount: val }];
  appState.items[idx].base_cost_usd_formula = null;
  recalculate(false);
}

function updateBaseCostMxnDirect(idx, val) {
  appState.items[idx].base_cost_mxn = val;
  appState.items[idx].sub_costs_mxn = [{ label: "Costo Base MXN", amount: val }];
  appState.items[idx].base_cost_mxn_formula = null;
  recalculate(false);
}

function updateItemField(idx, field, val) {
  if (appState.items[idx]) {
    if (field === "qty" || field === "base_cost_usd" || field === "base_cost_mxn") {
      appState.items[idx][field] = parseFloat(val) || 0;
    } else {
      appState.items[idx][field] = val;
    }
    recalculate(false);
  }
}

function removeItem(idx) {
  if (confirm("¿Deseas eliminar esta partida de la cotización?")) {
    appState.items.splice(idx, 1);
    delete openSubCostRows[idx];
    recalculate();
  }
}

function deleteItemRow(idx) {
  removeItem(idx);
}

function addNewItem() {
  const nextNum = appState.items.length + 1;
  appState.items.push({
    section: 1,
    code: `1.${nextNum}`,
    vendor: scsDesignState.params.preferred_brand || "Panduit",
    description: "Partida adicional de cableado / servicio",
    part_number: "",
    qty: 1,
    unit: "pza",
    cost_type: "Material",
    base_cost_usd: 0.0,
    base_cost_mxn: 0.0,
    sub_costs_mxn: [],
    sub_costs_usd: [],
    gp_var: 0.0,
    cost_var: 0.0,
  });
  recalculate();
  showToast("Partida agregada a la cotización.");
}

function clearAllItems() {
  if (confirm("¿Deseas limpiar todas las partidas de la cotización?")) {
    appState.items = [];
    openSubCostRows = {};
    recalculate();
  }
}

// ---------------------------------------------------------------------------
// Renderizado del Resumen Financiero Derecho (K1:K11 con Entradas Manuales)
// ---------------------------------------------------------------------------
function renderSummary(calc) {
  const currency = appState.metadata.currency || "USD";
  const catCosts = calc.catCosts || {};
  const itemCosts = calc.itemCatCosts || {};

  document.getElementById("sum-mat").textContent = formatCurrency(catCosts["Material"] || 0, currency);
  document.getElementById("sub-lbl-serv").textContent = `Partidas: ${formatCurrency(itemCosts["MT Service"] || 0, currency)}`;
  document.getElementById("sub-lbl-spec").textContent = `Partidas: ${formatCurrency(itemCosts["Inst. Specialized"] || 0, currency)}`;
  document.getElementById("sub-lbl-cond").textContent = `Partidas: ${formatCurrency(itemCosts["Inst. Conduit"] || 0, currency)}`;
  document.getElementById("sub-lbl-scs").textContent = `Partidas: ${formatCurrency(itemCosts["Inst. SCS"] || 0, currency)}`;
  document.getElementById("sub-lbl-trav").textContent = `Partidas: ${formatCurrency(itemCosts["Travel Expenses"] || 0, currency)}`;
  document.getElementById("sub-lbl-add").textContent = `Partidas: ${formatCurrency(itemCosts["Additional Expenses"] || 0, currency)}`;

  const man = appState.manual_category_costs || defaultManualCategoryCosts();
  if (document.activeElement !== document.getElementById("man-cat-serv")) document.getElementById("man-cat-serv").value = formatCurrency(man["MT Service"] || 0, currency);
  if (document.activeElement !== document.getElementById("man-cat-spec")) document.getElementById("man-cat-spec").value = formatCurrency(man["Inst. Specialized"] || 0, currency);
  if (document.activeElement !== document.getElementById("man-cat-cond")) document.getElementById("man-cat-cond").value = formatCurrency(man["Inst. Conduit"] || 0, currency);
  if (document.activeElement !== document.getElementById("man-cat-scs")) document.getElementById("man-cat-scs").value = formatCurrency(man["Inst. SCS"] || 0, currency);
  if (document.activeElement !== document.getElementById("man-cat-trav")) document.getElementById("man-cat-trav").value = formatCurrency(man["Travel Expenses"] || 0, currency);
  if (document.activeElement !== document.getElementById("man-cat-add")) document.getElementById("man-cat-add").value = formatCurrency(man["Additional Expenses"] || 0, currency);

  document.getElementById("sum-total-cost").textContent = formatCurrency(calc.totalCost || 0, currency);
  document.getElementById("sum-sale").textContent = formatCurrency(calc.subtotalSale || 0, currency);
  document.getElementById("sum-profit").textContent = formatCurrency(calc.profit || 0, currency);
  document.getElementById("sum-iva").textContent = formatCurrency(calc.iva || 0, currency);
  document.getElementById("sum-total-iva").textContent = formatCurrency(calc.totalWithIva || 0, currency);

  const gpPct = ((calc.globalGp || 0) * 100).toFixed(1) + "%";
  document.getElementById("sum-gp-pct").textContent = gpPct;
  document.getElementById("lbl-subtotal-bar-amount").textContent = formatCurrency(calc.subtotalSale || 0, currency);
  document.getElementById("badge-curr-summary").textContent = currency;
  const thTotProp = document.getElementById("th-col-tot-prop");
  if (thTotProp) thTotProp.textContent = `Costo Total (${currency})`;
}

function unformatCatInput(input, catKey) {
  const man = appState.manual_category_costs || {};
  input.value = (man[catKey] || 0).toString();
  input.select();
}

function commitCatInput(input, catKey) {
  if (!appState.manual_category_costs) appState.manual_category_costs = defaultManualCategoryCosts();
  const raw = input.value.replace(/[^0-9.\-]/g, "");
  const num = parseFloat(raw) || 0;
  appState.manual_category_costs[catKey] = Math.max(0, num);
  recalculate();
}

// ---------------------------------------------------------------------------
// Renderizado de la Tabla 2: Constructor de Viáticos y Horas de Ingeniería
// ---------------------------------------------------------------------------
function renderTravelTable(calcRows, calc) {
  const tbody = document.getElementById("travel-rows-tbody");
  if (!tbody) return;
  tbody.innerHTML = "";

  (calcRows || []).forEach((r, idx) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>
        <input type="text" class="cell-input" value="${r.concept || ''}" onchange="updateTravelField(${idx}, 'concept', this.value)" style="width:125px;" />
      </td>
      <td>
        <input type="text" class="cell-input" value="${r.notes || ''}" onchange="updateTravelField(${idx}, 'notes', this.value)" style="width:140px;" />
      </td>
      <td>
        <select class="cell-input" onchange="updateTravelField(${idx}, 'cost_type', this.value)" style="width:95px;font-size:11px;">
          <option value="Travel Expenses" ${r.cost_type === 'Travel Expenses' ? 'selected' : ''}>Travel Exp.</option>
          <option value="MT Service" ${r.cost_type === 'MT Service' ? 'selected' : ''}>MT Service</option>
          <option value="Inst. Specialized" ${r.cost_type === 'Inst. Specialized' ? 'selected' : ''}>Inst. Specialized</option>
          <option value="Additional Expenses" ${r.cost_type === 'Additional Expenses' ? 'selected' : ''}>Gastos Adic.</option>
        </select>
      </td>
      <td style="text-align:right;">
        <input type="number" step="0.01" min="0" class="cell-input" value="${r.unit_cost || 0}" onchange="updateTravelField(${idx}, 'unit_cost', this.value)" style="width:75px;text-align:right;font-family:monospace;" />
      </td>
      <td style="text-align:center;">
        <select class="cell-input" onchange="updateTravelField(${idx}, 'currency', this.value)" style="width:48px;font-size:10.5px;">
          <option value="MXN" ${(r.currency || 'MXN') === 'MXN' ? 'selected' : ''}>MXN</option>
          <option value="USD" ${(r.currency || 'MXN') === 'USD' ? 'selected' : ''}>USD</option>
        </select>
      </td>
      <td style="text-align:center;">
        <input type="number" min="0" step="1" class="cell-input" value="${r.personas || 1}" onchange="updateTravelField(${idx}, 'personas', this.value)" style="width:42px;text-align:center;" />
      </td>
      <td style="text-align:center;">
        <input type="number" min="0" step="1" class="cell-input" value="${r.dias || 1}" onchange="updateTravelField(${idx}, 'dias', this.value)" style="width:42px;text-align:center;" />
      </td>
      <td>
        <select class="cell-input" onchange="updateTravelField(${idx}, 'multiplier', this.value)" style="width:105px;font-size:10.5px;">
          <option value="cu*p*d" ${r.multiplier === 'cu*p*d' ? 'selected' : ''}>cu × pers × días</option>
          <option value="cu*p" ${r.multiplier === 'cu*p' ? 'selected' : ''}>cu × pers</option>
          <option value="cu*d" ${r.multiplier === 'cu*d' ? 'selected' : ''}>cu × días</option>
          <option value="cu" ${r.multiplier === 'cu' ? 'selected' : ''}>cu fijo</option>
        </select>
      </td>
      <td style="text-align:right;font-family:monospace;font-size:11.5px;">${formatCurrency(r.row_total_mxn || 0, 'MXN')}</td>
      <td style="text-align:right;font-family:monospace;font-size:11.5px;color:var(--mt-corp-blue);">${formatCurrency(r.row_prop_cost || 0, appState.metadata.currency || 'USD')}</td>
      <td style="text-align:right;font-family:monospace;font-size:11.5px;color:var(--mt-blue);font-weight:700;">${formatCurrency(r.row_prop_sale || 0, appState.metadata.currency || 'USD')}</td>
      <td style="text-align:center;">
        <button onclick="deleteTravelRow(${idx})" title="Eliminar renglón" style="background:none;border:none;cursor:pointer;color:#94A3B8;padding:0;">🗑️</button>
      </td>
    `;
    tbody.appendChild(tr);
  });

  const curr = appState.metadata.currency || "USD";
  document.getElementById("lbl-total-viaticos").textContent = formatCurrency(calc.totalViaticosMxn || 0, "MXN");
  document.getElementById("lbl-viaticos-prop-cost").textContent = formatCurrency(calc.totalViaticosPropCost || 0, curr);
  document.getElementById("lbl-viaticos-prop-sale").textContent = formatCurrency(calc.totalViaticosPropSale || 0, curr);
}

function updateTravelField(idx, field, val) {
  const rows = appState.travel_table.rows;
  if (rows[idx]) {
    if (field === "unit_cost" || field === "personas" || field === "dias") {
      rows[idx][field] = parseFloat(val) || 0;
    } else {
      rows[idx][field] = val;
    }
    recalculate();
  }
}

function addTravelRow() {
  if (!appState.travel_table) appState.travel_table = { rows: [] };
  appState.travel_table.rows.push({
    concept: "Hospedaje en sitio",
    notes: "Hotel sede cuadrilla",
    cost_type: "Travel Expenses",
    unit_cost: 1200,
    currency: "MXN",
    personas: appState.travel_table.personas || 2,
    dias: appState.travel_table.dias || 5,
    multiplier: "cu*p*d",
  });
  recalculate();
}

function deleteTravelRow(idx) {
  appState.travel_table.rows.splice(idx, 1);
  recalculate();
}

function addQuickExtraRow(type) {
  if (!appState.travel_table) appState.travel_table = { rows: [] };
  const rateMt = appState.gp_config.mt_service_rate_usd || 45;
  const rateCloud = appState.gp_config.mt_cloud_rate_usd || 60;

  if (type === "MT Service") {
    appState.travel_table.rows.push({
      concept: "Horas Ing. MTnet",
      notes: "Ingeniería en sitio",
      cost_type: "MT Service",
      unit_cost: rateMt,
      currency: "USD",
      personas: 1,
      dias: 8,
      multiplier: "cu*d",
    });
  } else if (type === "MT Cloud") {
    appState.travel_table.rows.push({
      concept: "Horas Ing. Cloud / Lead",
      notes: "Consultoría de red y switch",
      cost_type: "MT Service",
      unit_cost: rateCloud,
      currency: "USD",
      personas: 1,
      dias: 8,
      multiplier: "cu*d",
    });
  } else {
    appState.travel_table.rows.push({
      concept: "Flete Asegurado",
      notes: "Transportación terrestre de materiales",
      cost_type: "Additional Expenses",
      unit_cost: 4500,
      currency: "MXN",
      personas: 1,
      dias: 1,
      multiplier: "cu",
    });
  }
  recalculate();
}

function toggleReflectTravelInTop() {
  const chk = document.getElementById("chk-reflect-travel-top")?.checked;
  if (!appState.travel_table) appState.travel_table = { rows: [] };
  appState.travel_table.include_in_summary = chk;
  recalculate();
}

function applyGlobalPersonasDias() {
  const p = parseInt(document.getElementById("trv-global-personas")?.value || 0);
  const d = parseInt(document.getElementById("trv-global-dias")?.value || 0);
  appState.travel_table.personas = p;
  appState.travel_table.dias = d;
  if (p > 0 || d > 0) {
    appState.travel_table.rows.forEach((r) => {
      if (p > 0) r.personas = p;
      if (d > 0) r.dias = d;
    });
  }
  recalculate();
}

function updateExtraTargetDropdown() {
  const sel = document.getElementById("sel-target-item-for-extras");
  if (!sel) return;
  sel.innerHTML = "";
  appState.items.forEach((it, idx) => {
    const opt = document.createElement("option");
    opt.value = idx;
    opt.textContent = `${it.code || `1.${idx+1}`} - ${it.vendor || ''} ${it.part_number || (it.description || '').slice(0, 20)}`;
    sel.appendChild(opt);
  });
}

function sumExtrasIntoSelectedItem() {
  const sel = document.getElementById("sel-target-item-for-extras");
  const idx = parseInt(sel?.value || 0);
  const target = appState.items[idx];
  if (!target) return;

  const calc = computeClientProposal(appState);
  const extraCostProp = calc.totalViaticosPropCost || 0;
  if (extraCostProp <= 0) {
    showToast("No hay viáticos o extras para sumar.");
    return;
  }

  const curr = appState.metadata.currency || "USD";
  if (curr === "USD") {
    target.base_cost_usd = Math.round((target.base_cost_usd + extraCostProp) * 100) / 100;
  } else {
    target.base_cost_mxn = Math.round((target.base_cost_mxn + calc.totalViaticosMxn) * 100) / 100;
  }
  appState.travel_table.rows = [];
  recalculate();
  showToast(`Viáticos sumados a la partida ${target.code}.`);
}

function pushTravelRowsToMainItems() {
  const calc = computeClientProposal(appState);
  const extraCostProp = calc.totalViaticosPropCost || 0;
  if (extraCostProp <= 0) {
    showToast("No hay viáticos para crear partida.");
    return;
  }

  const curr = appState.metadata.currency || "USD";
  const nextNum = appState.items.length + 1;
  appState.items.push({
    section: 1,
    code: `1.${nextNum}`,
    vendor: "MTnet Services",
    description: "Servicios adicionales de viáticos, fletes y horas de ingeniería técnica",
    part_number: "SERV-VIAT-01",
    qty: 1,
    unit: "serv",
    cost_type: "Travel Expenses",
    base_cost_usd: curr === "USD" ? extraCostProp : 0.0,
    base_cost_mxn: curr === "MXN" ? calc.totalViaticosMxn : 0.0,
    sub_costs_mxn: [],
    gp_var: 0.0,
    cost_var: 0.0,
  });
  appState.travel_table.rows = [];
  recalculate();
  showToast("Viáticos agregados como renglón oficial a la tabla de partidas.");
}

// ---------------------------------------------------------------------------
// Parámetros Tipo de Cambio DOF
// ---------------------------------------------------------------------------
function renderDofUI(calc) {
  document.getElementById("lbl-tc-dlls-mxn").textContent = `$${calc.tcDllsMxn.toFixed(4)}`;
  document.getElementById("lbl-tc-mxn-dlls").textContent = `$${calc.tcMxnDlls.toFixed(4)}`;
  document.getElementById("lbl-pct-dlls-mxn").textContent = `(+${calc.pctDllsMxn.toFixed(2)}%)`;
  document.getElementById("lbl-pct-mxn-dlls").textContent = `(+${calc.pctMxnDlls.toFixed(2)}%)`;
  document.getElementById("lbl-dof-source").textContent = `Actualizado: ${appState.currency_control.dof_rate.toFixed(4)} FIX · Activa N12`;
}

function onCurrencyOrDofChange() {
  recalculate();
}

function onProtectionDaysChange() {
  const days = parseInt(document.getElementById("ctrl-prot-days")?.value || 90);
  const months = Math.max(1, Math.round(days / 30));
  document.getElementById("ctrl-proj-months").value = months;
  recalculate();
}

function onProjectedMonthsChange() {
  const months = parseFloat(document.getElementById("ctrl-proj-months")?.value || 3);
  document.getElementById("ctrl-prot-days").value = Math.round(months * 30);
  recalculate();
}

async function fetchLiveDof(silent = false) {
  if (!silent) showToast("Consultando tipo de cambio DOF oficial...");
  try {
    const resp = await fetch(`${API_BASE}/api/dof`);
    if (resp.ok) {
      const data = await resp.json();
      const rate = parseFloat(data.rate ?? data.dof_rate ?? data.currency_control?.dof_rate);
      if (Number.isFinite(rate) && rate > 0) {
        appState.currency_control.dof_rate = rate;
        const inp = document.getElementById("ctrl-dof-rate");
        if (inp) inp.value = rate;
        const srcEl = document.getElementById("lbl-dof-source");
        if (srcEl) srcEl.textContent = `${data.source || "DOF"} (${data.updated_at || "hoy"})`;
        recalculate(false);
        if (!silent) showToast(`Tipo de cambio DOF actualizado: $${rate.toFixed(4)} MXN.`);
        return;
      }
    }
  } catch (err) {
    if (!silent) showToast("Error al consultar DOF en línea.");
  }
}

// ---------------------------------------------------------------------------
// Auditoría de Trazabilidad BOM y Desglose por Enlace / Tramo
// ---------------------------------------------------------------------------
function renderTraceabilityAuditPanel() {
  const pill = document.getElementById("traceability-summary-pill");
  const body = document.getElementById("bom-traceability-body");
  if (!body) return;

  const res = scsDesignState.rawDesignResult;
  renderScsOfficialLinks(res?.official_links || []);
  if (!res || !Array.isArray(res.routed_nodes) || res.routed_nodes.length === 0) {
    if (pill) pill.textContent = "Sin diseño calculado";
    body.innerHTML = "Ejecuta el diseño en el Paso 2 para inspeccionar el desglose por enlace y tramo.";
    return;
  }

  const s = res.summary || {};
  const rNodes = res.routed_nodes || [];
  const uSegs = res.unique_tray_segments || [];
  const prev = scsDesignState.previousTraceNodes || {};

  if (pill) {
    pill.textContent = `${s.total_nodes || 0} concentraciones · ${s.total_ports || 0} enlaces · ${s.tray_meters || 0} m charola única (${uSegs.length} tramos)`;
  }

  const nodeRowsHtml = rNodes.map((rn) => {
    const oldInfo = prev[rn.id];
    let deltaHtml = `<span style="color:#94A3B8;">—</span>`;
    if (oldInfo) {
      const diffM = Math.round((rn.total_cable_m - oldInfo.total_cable_m) * 10) / 10;
      if (Math.abs(diffM) >= 0.1) {
        deltaHtml = `<span style="font-weight:700;color:${diffM > 0 ? "#B45309" : "#059669"};">${diffM > 0 ? "+" : ""}${diffM} m</span>`;
      }
    }
    const statusFlags = [];
    if (rn.exceeds_90m) statusFlags.push(`<span style="color:#DC2626;font-weight:700;">⚠️ &gt;90m</span>`);
    if (rn.obstacle_warning) statusFlags.push(`<span style="color:#D97706;font-weight:700;">⚠️ Toca obstáculo</span>`);
    if (rn.is_custom_path) statusFlags.push(`<span style="color:#0284C7;font-weight:700;">✂️ Editada</span>`);
    const flagStr = statusFlags.length ? statusFlags.join(" · ") : `<span style="color:#059669;font-weight:700;">✓ OK TIA-568</span>`;

    return `
      <tr>
        <td><strong>${escapeHtml(rn.id)}</strong> <small style="color:#64748B;">(${escapeHtml(rn.area || "")})</small></td>
        <td><strong>${rn.ports}</strong> <small style="color:#475569;font-family:monospace;">${escapeHtml((rn.port_ids || []).slice(0, 4).join(", "))}${(rn.port_ids || []).length > 4 ? "…" : ""}</small></td>
        <td>${escapeHtml(rn.cabinet_name || rn.cabinet_id || "IDF")}</td>
        <td style="text-align:right;">${rn.horizontal_distance_m} m</td>
        <td style="text-align:right;">${rn.vertical_per_link_m} + ${rn.slack_per_link_m} m</td>
        <td style="text-align:right;"><strong>${rn.cable_run_per_port_m} m</strong></td>
        <td style="text-align:right;"><strong>${rn.total_cable_m} m</strong></td>
        <td style="text-align:center;">${deltaHtml}</td>
        <td>${flagStr}</td>
      </tr>
    `;
  }).join("");

  const segRowsHtml = uSegs.map((seg, i) => `
    <tr>
      <td style="text-align:center;"><strong>T-${i + 1}</strong></td>
      <td style="text-align:center;">${seg.axis === "H" ? "Horizontal" : (seg.axis === "V" ? "Vertical" : "Ajuste")}</td>
      <td style="font-family:monospace;">(${seg.p1[0]}, ${seg.p1[1]}) → (${seg.p2[0]}, ${seg.p2[1]})</td>
      <td style="text-align:right;"><strong>${seg.length_m} m</strong></td>
    </tr>
  `).join("");

  const bbLinks = res.backbone_links || [];
  const bbHtml = bbLinks.length
    ? `<div style="margin-top:12px;">
        <div style="font-weight:700;color:#9D174D;margin-bottom:5px;">3. Enlaces Backbone entre Gabinetes (MDF ↔ IDF / TE)</div>
        <div class="table-responsive"><table class="mt-table" style="font-size:11px;">
          <thead><tr><th>Origen (MDF)</th><th>Destino (IDF/TE)</th><th>Medio</th><th style="text-align:right;">Horiz.</th><th style="text-align:right;">Vert+Reserva</th><th style="text-align:right;">Total</th><th style="text-align:center;">Tramos 30m</th></tr></thead>
          <tbody>${bbLinks.map((bl) => `<tr>
            <td><strong>${escapeHtml(bl.from_name || bl.from_id)}</strong></td>
            <td><strong>${escapeHtml(bl.to_name || bl.to_id)}</strong></td>
            <td>${escapeHtml(bl.medium || "Fibra OM4")}</td>
            <td style="text-align:right;">${bl.horizontal_m} m</td>
            <td style="text-align:right;">${bl.vertical_slack_m} m</td>
            <td style="text-align:right;"><strong>${bl.total_m} m</strong></td>
            <td style="text-align:center;"><strong>${bl.trunks_30m}</strong></td>
          </tr>`).join("")}</tbody>
        </table></div>
      </div>`
    : "";

  body.innerHTML = `
    <div style="display:grid;grid-template-columns:1.5fr 1fr;gap:12px;align-items:start;">
      <div class="table-responsive">
        <div style="font-weight:700;color:var(--mt-navy);margin-bottom:5px;">1. Desglose de Cable por Enlace Individual (sumado por puerto)</div>
        <table class="mt-table" style="font-size:11px;">
          <thead>
            <tr>
              <th>Nodo</th>
              <th>Puertos / IDs</th>
              <th>Gabinete</th>
              <th style="text-align:right;">Horiz.</th>
              <th style="text-align:right;">Vert+Res</th>
              <th style="text-align:right;">Por Enlace</th>
              <th style="text-align:right;">Total Cable</th>
              <th style="text-align:center;">Cambio Δ</th>
              <th>Validación</th>
            </tr>
          </thead>
          <tbody>${nodeRowsHtml}</tbody>
        </table>
      </div>
      <div class="table-responsive">
        <div style="font-weight:700;color:var(--mt-navy);margin-bottom:5px;">2. Tramos Únicos de Escalerilla (contados UNA sola vez)</div>
        <table class="mt-table" style="font-size:11px;">
          <thead>
            <tr>
              <th style="text-align:center;">Tramo</th>
              <th style="text-align:center;">Eje</th>
              <th>Coordenadas</th>
              <th style="text-align:right;">Long. Única</th>
            </tr>
          </thead>
          <tbody>
            ${segRowsHtml}
            <tr style="background:#EFF6FF;font-weight:700;">
              <td colspan="3" style="text-align:right;">Total Charola Única (${s.tray_tramos_3m || 0} tramos de 3m):</td>
              <td style="text-align:right;color:var(--mt-blue);">${s.tray_meters || 0} m</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    ${bbHtml}
  `;
}

// ---------------------------------------------------------------------------
// Subida o Pegado de Cotizaciones de Distribuidores con Vista de Revisión Previa
// (Nunca modifica costos históricos automáticamente ni sobrescribe sin confirmar)
// ---------------------------------------------------------------------------
function toggleImporterPanel() {
  const p = document.getElementById("importer-panel");
  if (!p) return;
  p.style.display = p.style.display === "none" ? "block" : "none";
}

function _detectSupplierNameFromFilename(filename) {
  const fnLower = String(filename || "").toLowerCase();
  if (fnLower.includes("syscom")) return "Syscom";
  if (fnLower.includes("anixter")) return "Anixter";
  if (fnLower.includes("luger")) return "Luger";
  if (fnLower.includes("ingram")) return "Ingram";
  if (fnLower.includes("compusol")) return "CompuSoluciones";
  return (filename || "Distribuidor").split(".")[0];
}

async function importSupplierFile(replace = false) {
  const input = document.getElementById("supplier-file-input");
  const files = input?.files;
  if (!files || files.length === 0) {
    showToast("Selecciona al menos un archivo (.pdf, .xlsx, .csv, .docx).");
    return;
  }

  showToast(`Analizando ${files.length} cotización(es) para revisión...`);
  const quotesParsed = [];

  for (let i = 0; i < files.length; i++) {
    const file = files[i];
    const formData = new FormData();
    formData.append("file", file);
    formData.append("default_currency", "USD");

    try {
      const resp = await fetch(`${API_BASE}/api/parse-quote`, {
        method: "POST",
        body: formData,
      });

      if (resp.ok) {
        const data = await resp.json();
        quotesParsed.push({
          supplier_name: _detectSupplierNameFromFilename(file.name),
          filename: file.name,
          validity: (data.metadata && data.metadata.validity_days) ? `${data.metadata.validity_days} días` : "No especificada",
          items: data.items || [],
        });
      }
    } catch (err) {
      console.warn("Error leyendo archivo:", file.name, err);
    }
  }

  if (quotesParsed.length === 0) {
    showToast("No se encontraron partidas válidas en los archivos.");
    return;
  }
  await _previewSupplierQuotesDiff(quotesParsed);
}

async function importSupplierPastedText() {
  const txtEl = document.getElementById("supplier-raw-text");
  const currEl = document.getElementById("supplier-raw-currency");
  const rawText = (txtEl?.value || "").trim();
  if (!rawText) {
    showToast("Pega primero el texto o tabla de la cotización del distribuidor.");
    return;
  }

  showToast("Analizando texto pegado de cotización...");
  const formData = new FormData();
  formData.append("raw_text", rawText);
  formData.append("default_currency", currEl?.value || "USD");

  try {
    const resp = await fetch(`${API_BASE}/api/parse-quote`, {
      method: "POST",
      body: formData,
    });
    if (!resp.ok) {
      showToast("No se pudo interpretar el texto pegado.");
      return;
    }
    const data = await resp.json();
    const items = data.items || [];
    if (!items.length) {
      showToast("No se detectaron SKUs ni precios válidos en el texto pegado.");
      return;
    }
    await _previewSupplierQuotesDiff([{
      supplier_name: "Texto Pegado",
      filename: "texto_pegado.txt",
      validity: (data.metadata && data.metadata.validity_days) ? `${data.metadata.validity_days} días` : "No especificada",
      items,
    }]);
  } catch (err) {
    showToast("Error de conexión al analizar el texto pegado.");
  }
}

async function _previewSupplierQuotesDiff(quotesParsed) {
  appState.supplier_quotes.push(...quotesParsed);

  try {
    const matchResp = await fetch(`${API_BASE}/api/scs/match-quotes`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        bom_items: appState.items,
        supplier_quotes: appState.supplier_quotes,
        preview_only: true,
      }),
    });

    if (matchResp.ok) {
      const matchData = await matchResp.json();
      pendingReviewRows = matchData.review_rows || [];
      pendingQuotesSummary = matchData.quotes_summary || [];
      renderQuotesBadges(pendingQuotesSummary);
      openQuoteReviewModal(pendingReviewRows);
    } else {
      showToast("Error al comparar cotizaciones contra el BOM.");
    }
  } catch (err) {
    showToast("Error al cruzar cotizaciones con el BOM.");
  }
}

function openQuoteReviewModal(rows) {
  const modal = document.getElementById("modal-quote-review");
  const tbody = document.getElementById("quote-review-tbody");
  const sumEl = document.getElementById("quote-review-summary");
  if (!modal || !tbody) return;

  if (!rows || !rows.length) {
    if (sumEl) {
      sumEl.innerHTML = `<div style="background:#FFFBEB;border:1px solid #FDE68A;padding:10px;border-radius:6px;color:#92400E;">⚠️ Los archivos/textos analizados no coincidieron con ningún SKU o descripción del BOM actual. Revisa que los números de parte coincidan o edita manualmente.</div>`;
    }
    tbody.innerHTML = "";
    modal.style.display = "flex";
    return;
  }

  if (sumEl) {
    sumEl.innerHTML = `Se detectaron <strong>${rows.length}</strong> coincidencia(s) comparadas contra tu BOM. Marca las que deseas aplicar:`;
  }

  tbody.innerHTML = rows.map((r, i) => {
    const curNew = r.quoted_currency === "MXN" && r.new_cost_usd === 0
      ? `$${Number(r.new_cost_mxn || 0).toFixed(2)} MXN`
      : `$${Number(r.new_cost_usd || 0).toFixed(2)} USD`;
    const diffUsd = (r.new_cost_usd || 0) - (r.old_cost_usd || 0);
    const diffStr = r.new_cost_usd > 0
      ? `<span style="font-weight:700;color:${diffUsd <= 0 ? "#059669" : "#DC2626"};">${diffUsd > 0 ? "+" : ""}$${diffUsd.toFixed(2)}</span>`
      : `<span style="color:#475569;">MXN directo</span>`;

    return `
      <tr>
        <td style="text-align:center;">
          <input type="checkbox" id="chk-qrev-${i}" ${r.apply ? "checked" : ""} onchange="pendingReviewRows[${i}].apply = this.checked" />
        </td>
        <td>
          <strong>${escapeHtml(r.bom_code)}</strong> · <code>${escapeHtml(r.bom_sku)}</code><br/>
          <small style="color:#64748B;">${escapeHtml((r.bom_description || "").slice(0, 65))}</small>
        </td>
        <td>
          <code>${escapeHtml(r.quoted_sku)}</code><br/>
          <small style="color:#0284C7;">${escapeHtml(r.supplier)} (${escapeHtml(r.match_reason)})</small>
        </td>
        <td>${escapeHtml(r.quoted_unit || "pza")}</td>
        <td><strong>${escapeHtml(r.quoted_currency || "USD")}</strong></td>
        <td>${escapeHtml(r.validity || "No especificada")}</td>
        <td style="text-align:right;">$${Number(r.old_cost_usd || 0).toFixed(2)} USD</td>
        <td style="text-align:right;font-weight:700;">${curNew}</td>
        <td style="text-align:right;">${diffStr}</td>
      </tr>
    `;
  }).join("");

  modal.style.display = "flex";
}

function closeQuoteReviewModal() {
  const modal = document.getElementById("modal-quote-review");
  if (modal) modal.style.display = "none";
}

function applySelectedQuoteReview() {
  let appliedCount = 0;
  (pendingReviewRows || []).forEach((r) => {
    if (!r.apply) return;
    const item = appState.items.find((it) => it.code === r.bom_code && it.part_number === r.bom_sku)
      || appState.items.find((it) => it.part_number === r.bom_sku);
    if (!item) return;

    if (r.quoted_currency === "MXN" && r.new_cost_mxn > 0 && r.new_cost_usd === 0) {
      item.base_cost_mxn = r.new_cost_mxn;
      item.base_cost_usd = 0.0;
    } else if (r.new_cost_usd > 0) {
      item.base_cost_usd = r.new_cost_usd;
      item.base_cost_mxn = 0.0;
    }
    item.status = "COTIZADO";
    item.cost_source = "supplier_quote";
    item.quote_source = `${r.supplier} (${r.quoted_currency} · Vigencia: ${r.validity})`;
    appliedCount += 1;
  });

  closeQuoteReviewModal();
  recalculate();
  showToast(`✅ Se aplicaron ${appliedCount} costo(s) aprobados al BOM actual (sin sobrescribir BD histórica).`);
}

function renderQuotesBadges(summaryList) {
  const container = document.getElementById("quotes-badge-list");
  if (!container) return;
  container.innerHTML = "";

  let totalOmitted = 0;
  let omittedDetails = [];

  (summaryList || []).forEach((s) => {
    const chip = document.createElement("span");
    chip.className = "agent-pill";
    chip.style.background = "#DCFCE7";
    chip.style.color = "#15803D";
    chip.style.borderColor = "#86EFAC";
    chip.textContent = `✓ ${s.supplier}: ${s.matched_in_bom} partidas actualizadas (${s.filename})`;
    container.appendChild(chip);

    if (s.omitted_count && s.omitted_count > 0) {
      totalOmitted += s.omitted_count;
      if (s.omitted_items && s.omitted_items.length > 0) {
        const partsStr = s.omitted_items.map(it => it.sku || it.raw_line || 'Sin SKU').slice(0, 5).join(', ');
        omittedDetails.push(`${s.filename} (${s.omitted_count}): ${partsStr}`);
      }
    }
  });

  const alertEl = document.getElementById("quotes-omitted-alert");
  if (alertEl) {
    if (totalOmitted > 0) {
      alertEl.style.display = "block";
      alertEl.innerHTML = `⚠️ <strong>Partidas no procesadas:</strong> Se omitieron <strong>${totalOmitted}</strong> partidas por no contener número de parte (SKU) válido o tener costo nulo:<br/><span style="font-family:monospace;font-size:11px;opacity:0.9;">${escapeHtml(omittedDetails.join(' | '))}</span>`;
    } else {
      alertEl.style.display = "none";
      alertEl.innerHTML = "";
    }
  }
}

function clearSupplierQuotes() {
  appState.supplier_quotes = [];
  const container = document.getElementById("quotes-badge-list");
  if (container) container.innerHTML = "";
  const alertEl = document.getElementById("quotes-omitted-alert");
  if (alertEl) {
    alertEl.style.display = "none";
    alertEl.innerHTML = "";
  }
  showToast("Cotizaciones de proveedores removidas del buffer.");
}

// ---------------------------------------------------------------------------
// Asistente de IA y Dictado por Voz (Generador de Narrativa Técnica Oficial)
// ---------------------------------------------------------------------------
let isRecordingVoice = false;
let speechRec = null;

function startVoiceDictation() {
  const btn = document.getElementById("btn-voice-dictation");
  const icon = document.getElementById("voice-icon");
  const txt = document.getElementById("voice-btn-text");
  const promptEl = document.getElementById("scs-voice-prompt");

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    alert("El navegador no soporta la API de reconocimiento de voz. Puedes escribir los requerimientos directamente en el recuadro.");
    return;
  }

  if (isRecordingVoice) {
    if (speechRec) speechRec.stop();
    isRecordingVoice = false;
    if (btn) btn.classList.remove("recording");
    if (icon) icon.textContent = "🎙️";
    if (txt) txt.textContent = "Hablar / Dictar Requerimientos";
    return;
  }

  speechRec = new SpeechRecognition();
  speechRec.lang = (appState.metadata.language === "English") ? "en-US" : "es-MX";
  speechRec.continuous = true;
  speechRec.interimResults = true;

  isRecordingVoice = true;
  if (btn) btn.classList.add("recording");
  if (icon) icon.textContent = "⏹️";
  if (txt) txt.textContent = "Detener Dictado (Grabando...)";

  speechRec.onresult = (evt) => {
    let finalTranscript = "";
    for (let i = evt.resultIndex; i < evt.results.length; ++i) {
      if (evt.results[i].isFinal) {
        finalTranscript += evt.results[i][0].transcript + " ";
      }
    }
    if (finalTranscript && promptEl) {
      promptEl.value = (promptEl.value ? promptEl.value + " " : "") + finalTranscript.trim();
    }
  };

  speechRec.onerror = (err) => {
    console.warn("Speech recognition error:", err);
    isRecordingVoice = false;
    if (btn) btn.classList.remove("recording");
    if (icon) icon.textContent = "🎙️";
    if (txt) txt.textContent = "Hablar / Dictar Requerimientos";
  };

  speechRec.onend = () => {
    isRecordingVoice = false;
    if (btn) btn.classList.remove("recording");
    if (icon) icon.textContent = "🎙️";
    if (txt) txt.textContent = "Hablar / Dictar Requerimientos";
    if (promptEl && promptEl.value.trim().length > 15) {
      generateTechnicalNarrative();
    }
  };

  speechRec.start();
}

function applyVoicePreset(type) {
  const promptEl = document.getElementById("scs-voice-prompt");
  if (!promptEl) return;
  const isEn = appState.metadata.language === "English";
  if (type === "corp") {
    promptEl.value = isEn
      ? "Corporate Office Structured Cabling Project. Requires 160 Category 6 UTP Panduit TX6 PLUS drops with Charofil 300mm mesh cable tray routing at 3.20m ceiling height, Panduit 24-port modular patch panels, horizontal wire management, Fluke Networks DSX-8000 permanent link certification, ANSI/TIA-606 labeling, and a 25-year manufacturer system warranty."
      : "Proyecto de Cableado Estructurado para Oficinas Corporativas. Se requieren 160 nodos Categoría 6 UTP Panduit TX6 PLUS con canalización de escalerilla tipo malla Charofil de 300mm a 3.20m de altura, patch panels modulares de 24 puertos Panduit, ordenadores horizontales, certificación de enlaces permanentes al 100% con Fluke Networks DSX-8000, etiquetado normativo ANSI/TIA-606 y entrega de garantía de fabricante de 25 años.";
  } else if (type === "mpo") {
    promptEl.value = isEn
      ? "Data Center High-Density Fiber Backbone Infrastructure. Deployment of CommScope Propel MPO-24 OM4 pre-terminated multi-fiber trunks between Main Data Center (MDF) and Secondary Distribution Room (IDF), 1U ultra-high density fiber enclosures with MPO-to-LC modules, Tier 1 and Tier 2 optical certification with Fluke DSX-8000 CertiFiber Pro, and ANSI/TIA-942 compliance."
      : "Infraestructura de Backbone de Fibra Óptica de Alta Densidad para Data Center. Despliegue de troncales pre-conectorizadas CommScope Propel MPO-24 OM4 entre centro de cómputo principal (MDF) y sala de distribución (IDF), charolas de distribución de fibra 1U de ultra alta densidad con módulos MPO a LC dúplex, certificación óptica Tier 1 y Tier 2 con Fluke DSX-8000 CertiFiber Pro y cumplimiento normativo ANSI/TIA-942.";
  } else if (type === "industrial") {
    promptEl.value = isEn
      ? "Industrial Plant Heavy-Duty Shielded Cabling. Installation of 90 Category 6A F/UTP shielded links using Siemon Z-MAX for high-EMI environment, Cablofil CF54 electro-galvanized mesh tray, grounding busbars per ANSI/TIA-607, Fluke Networks DSX-8000 10GbE Alien Crosstalk (AXT) certification, and heavy-duty industrial faceplates."
      : "Planta Industrial y Entornos de Alta Interferencia Electromagnética. Instalación de 90 enlaces Categoría 6A F/UTP blindados Siemon Z-MAX, escalerilla electrogalvanizada Cablofil CF54, sistema de tierras y blindaje bajo norma ANSI/TIA-607, certificación de canal a 10GbE con Fluke Networks DSX-8000 y placas de servicio industriales de alta resistencia.";
  }
  generateTechnicalNarrative();
}

async function generateTechnicalNarrative() {
  syncStateFromUI();
  const promptEl = document.getElementById("scs-voice-prompt");
  const userPrompt = promptEl ? promptEl.value.trim() : "";
  const btn = document.getElementById("btn-generate-narrative");
  const pill = document.getElementById("narrative-status-pill");
  if (btn) btn.disabled = true;
  if (pill) {
    pill.textContent = "⏳ Procesando...";
    pill.style.background = "#FEF3C7";
    pill.style.color = "#92400E";
    pill.style.borderColor = "#FCD34D";
    pill.style.display = "inline-block";
  }
  showToast("⏳ Procesando con IA (4 salidas de Cableado)...");

  try {
    const resp = await fetch(`${API_BASE}/api/deduce-annex`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        proposal: { ...appState, module: "cabling" },
        module: "cabling",
        user_prompt: userPrompt,
      }),
    });

    if (resp.ok) {
      const data = await resp.json();
      if (data.metadata) {
        if (data.metadata.company) appState.metadata.company = data.metadata.company;
        if (data.metadata.project) appState.metadata.project = data.metadata.project;
        if (data.metadata.scope) appState.metadata.scope = data.metadata.scope;
        if (data.metadata.company && !appState.metadata._manualFolio && window.MTnetProjects) {
          const rev = window.MTnetProjects.parseFolioRevision(appState.metadata.quote_id);
          appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company, rev.major, rev.minor);
        }
      }

      if (data.annexes) {
        const prevAx = appState.annexes || {};
        appState.annexes = {
          ...prevAx,
          ...data.annexes,
          excel_notes: { ...(prevAx.excel_notes || {}), ...(data.annexes.excel_notes || {}) },
          word_details: { ...(prevAx.word_details || {}), ...(data.annexes.word_details || {}) },
          pptx_details: { ...(prevAx.pptx_details || {}), ...(data.annexes.pptx_details || {}) },
        };
      }
      if (Array.isArray(data.item_delivery_times)) {
        applyItemDeliveryTimes(data.item_delivery_times, true);
      }
      populateUIFromState();
      touchProjectVersion();

      if (pill) {
        pill.textContent = "✅ Finalizado (4 salidas)";
        pill.style.background = "#DCFCE7";
        pill.style.color = "#166534";
        pill.style.borderColor = "#86EFAC";
        pill.style.display = "inline-block";
      }
      showToast("✅ Finalizado: se redactaron las 4 salidas de Cableado.");
    } else {
      let msg = "Error al generar la narrativa técnica.";
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      if (pill) {
        pill.textContent = "⚠️ Error al procesar";
        pill.style.background = "#FEE2E2";
        pill.style.color = "#991B1B";
        pill.style.borderColor = "#FCA5A5";
        pill.style.display = "inline-block";
      }
      showToast(msg);
    }
  } catch (err) {
    console.error("Error generating technical narrative:", err);
    if (pill) {
      pill.textContent = "⚠️ Error de conexión";
      pill.style.background = "#FEE2E2";
      pill.style.color = "#991B1B";
      pill.style.borderColor = "#FCA5A5";
      pill.style.display = "inline-block";
    }
    showToast("Error de conexión al generar narrativa.");
  } finally {
    if (btn) btn.disabled = false;
  }
}

function buildCompactAnnexItemsJson() {
  return JSON.stringify(
    (appState.items || []).slice(0, 30).map((it) => ({
      code: it.code || "",
      vendor: it.vendor || "",
      part_number: it.part_number || "",
      description: String(it.description || "").slice(0, 180),
      qty: it.qty || 0,
      unit: it.unit || "pza",
      cost_type: it.cost_type || "Material",
    }))
  );
}

function applyItemDeliveryTimes(itemDeliveryTimes, allowClear) {
  if (!Array.isArray(appState.items)) return;
  if (!Array.isArray(itemDeliveryTimes) || itemDeliveryTimes.length === 0) {
    if (allowClear) {
      appState.items.forEach((it) => {
        if (it && "delivery_time" in it) delete it.delivery_time;
      });
    }
    return;
  }
  const normalizedEntries = itemDeliveryTimes.map((entry) => ({
    code: String((entry && entry.code) || "").trim().toLowerCase(),
    pn: String((entry && entry.part_number) || "").trim().toLowerCase(),
    dt: String((entry && entry.delivery_time) || "").trim(),
  }));
  const usedEntries = new Set();

  appState.items.forEach((it, idx) => {
    const itCode = String(it.code || "").trim().toLowerCase();
    const itShort = String(idx + 1);
    const itPn = String(it.part_number || "").trim().toLowerCase();

    let matchIdx = -1;
    if (itCode) {
      matchIdx = normalizedEntries.findIndex((e, i) => !usedEntries.has(i) && e.code && e.code === itCode && e.dt && !isTbdLabelValue(e.dt));
    }
    if (matchIdx < 0) {
      matchIdx = normalizedEntries.findIndex((e, i) => !usedEntries.has(i) && e.code && e.code === itShort && e.dt && !isTbdLabelValue(e.dt));
    }
    if (matchIdx < 0 && itPn) {
      matchIdx = normalizedEntries.findIndex((e, i) => !usedEntries.has(i) && e.pn && e.pn === itPn && e.dt && !isTbdLabelValue(e.dt));
    }
    if (matchIdx < 0 && normalizedEntries[idx] && !usedEntries.has(idx) && normalizedEntries[idx].dt && !isTbdLabelValue(normalizedEntries[idx].dt)) {
      matchIdx = idx;
    }

    if (matchIdx >= 0) {
      usedEntries.add(matchIdx);
      it.delivery_time = normalizedEntries[matchIdx].dt;
    } else if (allowClear && "delivery_time" in it) {
      delete it.delivery_time;
    }
  });
}

function isTbdLabelValue(val) {
  const s = String(val || "").trim().toLowerCase();
  return !s || s === "por definir" || s === "to be confirmed" || s === "tbd" || s === "n/a";
}

async function uploadAnnexFile() {
  const fileEl = document.getElementById("annex-file-input");
  const scope = (document.getElementById("annex-target-scope") || {}).value || "all";
  if (!fileEl || !fileEl.files || !fileEl.files[0]) {
    showToast("Selecciona un archivo de anexo (.pdf, .docx, .pptx, .xlsx, .txt).");
    return;
  }
  showToast("Procesando documento de anexo técnico con IA...");
  const fd = new FormData();
  fd.append("file", fileEl.files[0]);
  fd.append("target_scope", scope);
  fd.append("language", appState.metadata.language || "Español");
  fd.append("items_json", buildCompactAnnexItemsJson());
  try {
    const resp = await fetch(`${API_BASE}/api/parse-annex`, { method: "POST", body: fd });
    if (resp.ok) {
      const data = await resp.json();
      applyParsedAnnex(data, scope);
      showToast("Anexo procesado y clasificado en las secciones seleccionadas.");
    } else {
      let msg = `Error HTTP ${resp.status} procesando anexo.`;
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      showToast(msg);
    }
  } catch (err) {
    showToast("Error procesando anexo en backend.");
  }
}

async function processAnnexText() {
  const rawEl = document.getElementById("annex-raw-input");
  const raw = rawEl ? rawEl.value.trim() : "";
  const scope = (document.getElementById("annex-target-scope") || {}).value || "all";
  if (!raw) {
    showToast("Pega primero el texto del anexo técnico.");
    return;
  }
  showToast("Clasificando fragmento de anexo con IA...");
  try {
    const fd = new FormData();
    fd.append("raw_text", raw);
    fd.append("target_scope", scope);
    fd.append("language", appState.metadata.language || "Español");
    fd.append("items_json", buildCompactAnnexItemsJson());
    const resp = await fetch(`${API_BASE}/api/parse-annex`, { method: "POST", body: fd });
    if (resp.ok) {
      const data = await resp.json();
      applyParsedAnnex(data, scope);
      showToast("Texto del anexo distribuido en las salidas.");
    } else {
      let msg = `Error HTTP ${resp.status} procesando fragmento.`;
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      showToast(msg);
    }
  } catch (err) {
    showToast("Error de conexión al procesar fragmento.");
  }
}

function applyParsedAnnex(data, scope) {
  if (!appState.annexes) appState.annexes = {};
  if (data.raw_text) {
    appState.annexes.raw_text = data.raw_text;
  }
  if ((scope === "all" || scope === "excel") && data.excel_notes) {
    const prevXl = appState.annexes.excel_notes || {};
    const nextXl = { ...prevXl };
    Object.entries(data.excel_notes).forEach(([k, v]) => {
      const vStr = String(v || "").trim();
      if (!vStr) return;
      if (["delivery_time", "payment_terms_1", "payment_terms_2", "payment_terms_3"].includes(k)) {
        if (!isTbdLabelValue(prevXl[k]) && isTbdLabelValue(vStr)) return;
      }
      nextXl[k] = vStr;
    });
    appState.annexes.excel_notes = nextXl;
    if (nextXl.delivery_time && !isTbdLabelValue(nextXl.delivery_time)) {
      appState.metadata.delivery_weeks = nextXl.delivery_time;
    }
  }
  if ((scope === "all" || scope === "word") && data.word_details) {
    appState.annexes.word_details = { ...(appState.annexes.word_details || {}), ...data.word_details };
  }
  if ((scope === "all" || scope === "pptx") && data.pptx_details) {
    appState.annexes.pptx_details = { ...(appState.annexes.pptx_details || {}), ...data.pptx_details };
  }
  if (Array.isArray(data.item_delivery_times)) {
    applyItemDeliveryTimes(data.item_delivery_times, scope === "all");
  }
  populateUIFromState();
  touchProjectVersion();
}

function populateNarrativeUI() {
  if (!appState.annexes) return;
  const wd = appState.annexes.word_details || {};
  const xn = appState.annexes.excel_notes || {};
  const pd = appState.annexes.pptx_details || {};

  const voiceEl = document.getElementById("scs-voice-prompt");
  if (voiceEl && typeof appState.annexes.user_prompt === "string" && appState.annexes.user_prompt.trim()) {
    voiceEl.value = appState.annexes.user_prompt;
  }

  if (document.getElementById("narrative-antecedentes")) {
    document.getElementById("narrative-antecedentes").value = wd.antecedentes || "";
  }
  if (document.getElementById("narrative-alcance")) {
    document.getElementById("narrative-alcance").value = wd.alcance_tecnico || "";
  }
  if (document.getElementById("narrative-justificacion")) {
    document.getElementById("narrative-justificacion").value = wd.justificacion_tecnica || wd.justificacion || "";
  }
  if (document.getElementById("narrative-entregables")) {
    document.getElementById("narrative-entregables").value = wd.entregables || "";
  }
  if (document.getElementById("narrative-assumptions")) {
    document.getElementById("narrative-assumptions").value = xn.technical_assumptions || "";
  }
  if (document.getElementById("narrative-delivery")) {
    document.getElementById("narrative-delivery").value = xn.delivery_time || (appState.metadata && appState.metadata.delivery_weeks) || "";
  }
  if (document.getElementById("narrative-pay1")) {
    document.getElementById("narrative-pay1").value = xn.payment_terms_1 || "";
  }
  if (document.getElementById("narrative-pay2")) {
    document.getElementById("narrative-pay2").value = xn.payment_terms_2 || "";
  }
  if (document.getElementById("narrative-pay3")) {
    document.getElementById("narrative-pay3").value = xn.payment_terms_3 || "";
  }
  if (document.getElementById("narrative-steps")) {
    document.getElementById("narrative-steps").value = (pd.steps || [])
      .map((st) => (Array.isArray(st) ? `${st[0] || ""} | ${st[1] || ""}` : `${st.title || ""} | ${st.desc || ""}`))
      .filter((s) => s.replace("|", "").trim())
      .join("\n");
  }
  if (document.getElementById("narrative-p-cover-title")) document.getElementById("narrative-p-cover-title").value = pd.cover_title || "";
  if (document.getElementById("narrative-p-cover-sub")) document.getElementById("narrative-p-cover-sub").value = pd.cover_subtitle || "";
  if (document.getElementById("narrative-p-headline")) document.getElementById("narrative-p-headline").value = pd.summary_headline || "";
  if (document.getElementById("narrative-p-p1-title")) document.getElementById("narrative-p-p1-title").value = pd.pillar_1_title || "";
  if (document.getElementById("narrative-p-p1-desc")) document.getElementById("narrative-p-p1-desc").value = pd.pillar_1_desc || "";
  if (document.getElementById("narrative-p-p2-title")) document.getElementById("narrative-p-p2-title").value = pd.pillar_2_title || "";
  if (document.getElementById("narrative-p-p2-desc")) document.getElementById("narrative-p-p2-desc").value = pd.pillar_2_desc || "";
  if (document.getElementById("narrative-p-current")) document.getElementById("narrative-p-current").value = (pd.current_situation || []).join("\n");
  if (document.getElementById("narrative-p-proposed")) document.getElementById("narrative-p-proposed").value = (pd.proposed_solution || []).join("\n");
  if (document.getElementById("narrative-p-seq-title")) document.getElementById("narrative-p-seq-title").value = pd.sequence_title || "";
  if (document.getElementById("narrative-p-seq-footer")) document.getElementById("narrative-p-seq-footer").value = pd.sequence_footer || "";

  const isEnLang = String((appState.metadata && appState.metadata.language) || "Español").toLowerCase().startsWith("ingl") || String((appState.metadata && appState.metadata.language) || "").toLowerCase().startsWith("en");
  const defaultTerms = isEnLang ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
  if (!String(appState.annexes.commercial_terms || "").trim()) {
    appState.annexes.commercial_terms = defaultTerms;
  }
  const termsEditorEl = document.getElementById("commercial-terms-editor");
  if (termsEditorEl) termsEditorEl.value = appState.annexes.commercial_terms || defaultTerms;
}

function syncCommercialTermsFromUI() {
  if (!appState.annexes) appState.annexes = {};
  const el = document.getElementById("commercial-terms-editor");
  if (el) {
    appState.annexes.commercial_terms = el.value;
    touchProjectVersion();
  }
}

function resetDefaultCommercialTerms() {
  const isEnLang = String((appState.metadata && appState.metadata.language) || "Español").toLowerCase().startsWith("ingl") || String((appState.metadata && appState.metadata.language) || "").toLowerCase().startsWith("en");
  const defTerms = isEnLang ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
  if (!appState.annexes) appState.annexes = {};
  appState.annexes.commercial_terms = defTerms;
  const el = document.getElementById("commercial-terms-editor");
  if (el) el.value = defTerms;
  touchProjectVersion();
  showToast("↺ Términos y condiciones comerciales restablecidos por defecto.");
}

function syncNarrativeToState(sourceTag) {
  if (!appState.annexes) appState.annexes = {};
  if (!appState.annexes.word_details) appState.annexes.word_details = {};
  if (!appState.annexes.excel_notes) appState.annexes.excel_notes = {};
  if (!appState.annexes.pptx_details) appState.annexes.pptx_details = {};

  const wd = appState.annexes.word_details;
  const xn = appState.annexes.excel_notes;
  const pd = appState.annexes.pptx_details;

  if (document.getElementById("narrative-antecedentes")) wd.antecedentes = document.getElementById("narrative-antecedentes").value;
  if (document.getElementById("narrative-alcance")) wd.alcance_tecnico = document.getElementById("narrative-alcance").value;
  if (document.getElementById("narrative-justificacion")) {
    const justVal = document.getElementById("narrative-justificacion").value;
    wd.justificacion_tecnica = justVal;
    wd.justificacion = justVal;
  }
  if (document.getElementById("narrative-entregables")) wd.entregables = document.getElementById("narrative-entregables").value;
  if (document.getElementById("narrative-assumptions")) xn.technical_assumptions = document.getElementById("narrative-assumptions").value;
  if (document.getElementById("narrative-delivery")) {
    const delVal = document.getElementById("narrative-delivery").value;
    xn.delivery_time = delVal;
    if (String(delVal || "").trim()) {
      appState.metadata.delivery_weeks = delVal.trim();
      if (document.getElementById("scs-delivery-weeks")) document.getElementById("scs-delivery-weeks").value = delVal.trim();
      if (document.getElementById("meta-delivery-weeks")) document.getElementById("meta-delivery-weeks").value = delVal.trim();
    }
  }
  if (document.getElementById("narrative-pay1")) xn.payment_terms_1 = document.getElementById("narrative-pay1").value;
  if (document.getElementById("narrative-pay2")) xn.payment_terms_2 = document.getElementById("narrative-pay2").value;
  if (document.getElementById("narrative-pay3")) xn.payment_terms_3 = document.getElementById("narrative-pay3").value;
  if (document.getElementById("narrative-steps")) {
    pd.steps = document.getElementById("narrative-steps").value
      .split("\n")
      .map((ln) => ln.trim())
      .filter(Boolean)
      .map((ln) => {
        const pipeIdx = ln.indexOf("|");
        return pipeIdx >= 0
          ? [ln.slice(0, pipeIdx).trim(), ln.slice(pipeIdx + 1).trim()]
          : [ln, ""];
      });
  }
  if (document.getElementById("narrative-p-cover-title")) pd.cover_title = document.getElementById("narrative-p-cover-title").value;
  if (document.getElementById("narrative-p-cover-sub")) pd.cover_subtitle = document.getElementById("narrative-p-cover-sub").value;
  if (document.getElementById("narrative-p-headline")) pd.summary_headline = document.getElementById("narrative-p-headline").value;
  if (document.getElementById("narrative-p-p1-title")) pd.pillar_1_title = document.getElementById("narrative-p-p1-title").value;
  if (document.getElementById("narrative-p-p1-desc")) pd.pillar_1_desc = document.getElementById("narrative-p-p1-desc").value;
  if (document.getElementById("narrative-p-p2-title")) pd.pillar_2_title = document.getElementById("narrative-p-p2-title").value;
  if (document.getElementById("narrative-p-p2-desc")) pd.pillar_2_desc = document.getElementById("narrative-p-p2-desc").value;
  if (document.getElementById("narrative-p-current")) {
    pd.current_situation = document.getElementById("narrative-p-current").value.split("\n").filter((x) => x.trim());
  }
  if (document.getElementById("narrative-p-proposed")) {
    pd.proposed_solution = document.getElementById("narrative-p-proposed").value.split("\n").filter((x) => x.trim());
  }
  if (document.getElementById("narrative-p-seq-title")) pd.sequence_title = document.getElementById("narrative-p-seq-title").value.trim();
  if (document.getElementById("narrative-p-seq-footer")) pd.sequence_footer = document.getElementById("narrative-p-seq-footer").value.trim();
  if (document.getElementById("commercial-terms-editor")) appState.annexes.commercial_terms = document.getElementById("commercial-terms-editor").value;
  if (sourceTag === "justification") {
    pd.justification_bullets = [];
    pd.justification_footer = "";
    delete pd.justification_desc;
  }
  touchProjectVersion();
}

function onLanguageChange(lang) {
  appState.metadata.language = lang;
  if (document.getElementById("meta-lang")) document.getElementById("meta-lang").value = lang;
  if (document.getElementById("scs-language")) document.getElementById("scs-language").value = lang;
  const isNewEn = String(lang || "").toLowerCase().startsWith("ingl") || String(lang || "").toLowerCase().startsWith("en");
  const curTerms = String((appState.annexes && appState.annexes.commercial_terms) || "").trim();
  if (!curTerms || curTerms === DEFAULT_COMMERCIAL_TERMS_ES || curTerms === DEFAULT_COMMERCIAL_TERMS_EN) {
    if (!appState.annexes) appState.annexes = {};
    appState.annexes.commercial_terms = isNewEn ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
    const termsEditorEl = document.getElementById("commercial-terms-editor");
    if (termsEditorEl) termsEditorEl.value = appState.annexes.commercial_terms;
  }
  showToast(`Idioma cambiado a ${lang}. Regenerando narrativa técnica...`);
  generateTechnicalNarrative();
}

function renderCablingValidationPanel(result) {
  const panel = document.getElementById("scs-validation-panel");
  if (!panel) return;
  if (!result) {
    panel.style.display = "none";
    panel.innerHTML = "";
    return;
  }
  const errors = result.blocking_errors || [];
  const warnings = result.warnings || [];
  const status = result.status || "ready";
  const borderCol = status === "blocked" ? "#EF4444" : (status === "warning" ? "#F59E0B" : "#10B981");
  const bgCol = status === "blocked" ? "#FEF2F2" : (status === "warning" ? "#FFFBEB" : "#ECFDF5");
  const titleCol = status === "blocked" ? "#991B1B" : (status === "warning" ? "#92400E" : "#065F46");
  const icon = status === "blocked" ? "⛔" : (status === "warning" ? "⚠️" : "✅");
  const headline = status === "blocked"
    ? `Exportación "Listo para cliente" bloqueada (${errors.length} error(es) bloqueante(s), ${warnings.length} advertencia(s))`
    : (status === "warning"
      ? `Listo para cliente con ${warnings.length} advertencia(s) por revisar`
      : `Validación exitosa · Versión v${appState.project_version || 1} lista para cliente`);

  const renderList = (items, badgeBg, badgeFg, label) => {
    if (!items.length) return "";
    return items.map((it) => `
      <li style="margin-bottom:5px;">
        <span style="display:inline-block;padding:1px 6px;border-radius:4px;font-size:10px;font-weight:700;background:${badgeBg};color:${badgeFg};margin-right:6px;">${escapeHtml(label)} · ${escapeHtml(it.document || "Proyecto")} / ${escapeHtml(it.section || "General")}</span>
        <span style="color:#0F172A;">${escapeHtml(it.message || "")}</span>
        ${it.claim ? `<div style="font-size:11px;color:#475569;">Detalle: <code>${escapeHtml(it.claim)}</code></div>` : ""}
      </li>
    `).join("");
  };

  panel.style.display = "block";
  panel.style.border = `1px solid ${borderCol}`;
  panel.style.borderLeft = `5px solid ${borderCol}`;
  panel.style.background = bgCol;
  panel.innerHTML = `
    <div style="font-weight:700;color:${titleCol};font-size:12.5px;">${icon} ${escapeHtml(headline)}</div>
    ${(errors.length || warnings.length) ? `
      <ul style="margin:6px 0 0;padding-left:18px;font-size:11.5px;">
        ${renderList(errors, "#FEE2E2", "#991B1B", "BLOQUEANTE")}
        ${renderList(warnings, "#FEF3C7", "#92400E", "ADVERTENCIA")}
      </ul>
    ` : `<div style="font-size:11.5px;color:#065F46;margin-top:4px;">Sin contradicciones detectadas entre partidas, alcance y anexos.</div>`}
  `;
}

async function runCablingValidation(silent = false) {
  syncStateFromUI(false);
  syncNarrativeToState();
  ensureProjectIdentity();
  if (!silent) showToast("Validando consistencia del proyecto de cableado...");
  try {
    const resp = await fetch(`${API_BASE}/api/validate-proposal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(appState),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    lastValidationResult = data;
    validatedVersion = appState.project_version || 1;
    renderCablingValidationPanel(data);
    renderVersionStatusBadge();
    if (!silent) {
      if (!data.ready_for_client) {
        showToast(`⚠️ Validación detectó ${(data.blocking_errors || []).length} error(es) bloqueante(s).`);
      } else {
        showToast("✅ Validación completada.");
      }
    }
    return data;
  } catch (err) {
    showToast(`Error al validar: ${err.message}`);
    return null;
  }
}

// ---------------------------------------------------------------------------
// Exportación 1-Click con Reutilización 100% de Skills (Excel, Word, PPTX)
// ---------------------------------------------------------------------------
async function exportSCSProposal(fmt, exportMode = "draft") {
  syncStateFromUI(false);
  syncNarrativeToState();
  if (appState.items.length === 0) {
    await calculateRoutingAndBOM();
    if (appState.items.length === 0) return;
  }
  if ((!appState.annexes || !appState.annexes.architecture_image) && canvas && scsDesignState.nodes.length > 0 && !scsDesignState.customArchUpload) {
    captureRoutedPlanToState(false);
  }
  const val = await runCablingValidation(true);
  if (exportMode === "client" && (!val || !val.ready_for_client)) {
    showToast(
      !val
        ? "⛔ No se pudo completar la validación previa; verifica tu conexión o descarga Borrador para revisión."
        : "⛔ Exportación bloqueada: corrige los errores críticos o descarga Borrador para revisión."
    );
    return;
  }

  showToast(`Generando ${fmt.toUpperCase()} (v${appState.project_version || 1})...`);

  try {
    const resp = await fetch(`${API_BASE}/api/scs/generate/${fmt}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...appState, _export_mode: exportMode }),
    });

    if (resp.status === 422) {
      const errData = await resp.json().catch(() => ({}));
      const serverVal = errData && errData.detail && errData.detail.validation;
      if (serverVal) {
        lastValidationResult = serverVal;
        validatedVersion = appState.project_version || 1;
        renderCablingValidationPanel(serverVal);
        renderVersionStatusBadge();
      }
      showToast("⛔ El servidor bloqueó la descarga Listo para cliente por inconsistencias.");
      return;
    }

    if (resp.ok) {
      const blob = await resp.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const compSafe = (appState.metadata.company || "Cliente").replace(/[^a-zA-Z0-9_-]/g, "_");
      const draftPrefix = (exportMode === "draft" && val && !val.ready_for_client) ? "BORRADOR_" : "";
      const ext = fmt === "bundle" ? "zip" : fmt === "excel" ? "xlsm" : fmt === "word" ? "docx" : "pptx";
      a.download = `${draftPrefix}MTnet_Propuesta_${compSafe}.${ext}`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
      showToast(`¡Descarga completada (v${appState.project_version || 1})!`);
    } else {
      showToast("Error al generar documento en el servidor.");
    }
  } catch (err) {
    showToast("Error de conexión al exportar.");
  }
}

// Utilidades
function formatCurrency(val, curr = "USD") {
  const num = parseFloat(val) || 0;
  return num.toLocaleString("en-US", {
    style: "currency",
    currency: curr === "MXN" ? "MXN" : "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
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
  if (force) showToast(`⚡ Nombre del proyecto: ${composed}`);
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

function syncScsStep1Inputs(field) {
  if (field === "company") {
    const val = document.getElementById("scs-company")?.value ?? "";
    if (document.getElementById("meta-company")) document.getElementById("meta-company").value = val;
    handleCompanyChange();
  } else if (field === "project") {
    const val = document.getElementById("scs-project")?.value ?? "";
    if (document.getElementById("meta-project")) document.getElementById("meta-project").value = val;
    handleProjectDescChange();
  }
}

function autoCalculateQuoteId(force = false) {
  const comp = (document.getElementById("meta-company")?.value ?? appState.metadata.company ?? "").trim();
  const el = document.getElementById("meta-quote-id");
  const cur = el ? el.value.trim() : (appState.metadata.quote_id || "");
  const rev = window.MTnetProjects ? window.MTnetProjects.parseFolioRevision(cur) : { major: "A", minor: 1 };
  const newId = window.MTnetProjects ? window.MTnetProjects.calculateFolio(comp, rev.major, rev.minor) : cur;
  if (force && appState.metadata) appState.metadata._manualFolio = false;
  if (el) el.value = newId;
  appState.metadata.quote_id = newId;
  syncStateFromUI();
  autoComposeProjectSaveName(false);
  if (force) showToast(`⚡ Folio calculado: ${newId}`);
}

function bumpQuoteRevision(type) {
  const el = document.getElementById("meta-quote-id");
  if (!el) return;
  const cur = el.value.trim();
  const comp = (document.getElementById("meta-company")?.value || appState.metadata.company || "").trim();
  const bumped = window.MTnetProjects ? window.MTnetProjects.bumpFolio(cur, comp, type) : { folio: cur };
  el.value = bumped.folio;
  appState.metadata.quote_id = bumped.folio;
  syncStateFromUI();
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

function handleManualQuoteIdChange() {
  if (appState && appState.metadata) appState.metadata._manualFolio = true;
  syncStateFromUI();
  autoComposeProjectSaveName(false);
}

function handleDeliveryWeeksChange(val) {
  if (document.getElementById("trv-delivery-weeks")) document.getElementById("trv-delivery-weeks").value = val;
  if (document.getElementById("meta-delivery-weeks")) document.getElementById("meta-delivery-weeks").value = val;
  syncStateFromUI();
}

async function handlePlanUpload(event) {
  const f = event?.target?.files?.[0];
  if (!f) return;
  window._lastPlanFile = f;
  if (event && event.target) event.target.value = "";
  await _renderUploadedPlanFile(f, 0);
}

async function changePlanPdfPage(pageIndex) {
  if (!window._lastPlanFile) return;
  await _renderUploadedPlanFile(window._lastPlanFile, parseInt(pageIndex || 0, 10));
}

async function _renderUploadedPlanFile(file, pageIndex = 0) {
  const statusEl = document.getElementById("scs-file-status");
  if (statusEl) {
    statusEl.textContent = `⏳ Procesando plano ${file.name}...`;
    statusEl.style.color = "#0284C7";
  }

  const formData = new FormData();
  formData.append("file", file);
  formData.append("page_index", String(pageIndex));

  try {
    const resp = await fetch(`${API_BASE}/api/scs/render-plan`, {
      method: "POST",
      body: formData,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      if (statusEl) {
        statusEl.textContent = `⛔ ${data.detail || "Error al leer plano."}`;
        statusEl.style.color = "#DC2626";
      }
      showToast(data.detail || "No se pudo abrir el archivo de plano.");
      return;
    }

    scsDesignState.backgroundImageUrl = data.image_data_url;
    scsDesignState.backgroundMeta = {
      filename: data.filename,
      format: data.format,
      page_count: data.page_count || 1,
      page_index: data.page_index || 0,
      width: data.width,
      height: data.height,
    };
    scsDesignState.params.design_mode = "plan";
    scsDesignState.params.scale_verified = false;
    scsDesignState.calibrationBar = null;
    scsDesignState.manualBox = null;

    backgroundImageObj = new Image();
    backgroundImageObj.onload = () => {
      drawPlan();
    };
    backgroundImageObj.src = data.image_data_url;

    const pageControls = document.getElementById("pdf-page-controls");
    const pageSelect = document.getElementById("scs-plan-page-select");
    if (pageControls && pageSelect) {
      if ((data.page_count || 1) > 1) {
        pageSelect.innerHTML = Array.from({ length: data.page_count }, (_, idx) =>
          `<option value="${idx}" ${idx === (data.page_index || 0) ? "selected" : ""}>Pág. ${idx + 1} de ${data.page_count}</option>`
        ).join("");
        pageControls.style.display = "inline-flex";
      } else {
        pageControls.style.display = "none";
      }
    }

    if (statusEl) {
      statusEl.textContent = `✓ Plano cargado: ${file.name} (${String(data.format || "").toUpperCase()}, ${data.width}×${data.height}px) — Calibra 2 puntos en Paso 2`;
      statusEl.style.color = "#059669";
    }
    updateScaleUI();
    showToast(`Plano ${file.name} cargado en el lienzo. Pasa al Paso 2 para calibrar escala.`);
  } catch (err) {
    if (statusEl) {
      statusEl.textContent = "⛔ Error de conexión al cargar plano.";
      statusEl.style.color = "#DC2626";
    }
    showToast("Error de conexión al procesar el plano.");
  }
}

function captureRoutedPlanToState(notify = true) {
  if (!canvas) return;
  const savedViewport = { ...canvasViewport };
  try {
    canvasViewport = { scale: 1.0, offsetX: 0, offsetY: 0 };
    drawPlan();
    const dataUrl = canvas.toDataURL("image/png");
    if (!appState.annexes) appState.annexes = {};
    appState.annexes.architecture_image = dataUrl;
    scsDesignState.customArchUpload = false;
    refreshDeliverablesArchPreview();
    if (notify) showToast("📸 Captura del plano 2D ruteado actualizada para Word y PPTX.");
  } catch (err) {
    console.warn("Canvas snapshot error:", err);
  } finally {
    canvasViewport = savedViewport;
    drawPlan();
  }
}

function uploadCustomPlanImageForDeliverables(event) {
  const f = event.target.files?.[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => {
    if (!appState.annexes) appState.annexes = {};
    appState.annexes.architecture_image = reader.result;
    scsDesignState.customArchUpload = true;
    refreshDeliverablesArchPreview();
    showToast(`🖼️ Imagen ${f.name} cargada para Word y PPTX.`);
  };
  reader.readAsDataURL(f);
}

function refreshDeliverablesArchPreview() {
  const imgEl = document.getElementById("scs-arch-preview-img");
  const emptyEl = document.getElementById("scs-arch-preview-empty");
  const src = appState.annexes && appState.annexes.architecture_image;
  if (imgEl && src) {
    imgEl.src = src;
    imgEl.style.display = "inline-block";
    if (emptyEl) emptyEl.style.display = "none";
  } else {
    if (imgEl) imgEl.style.display = "none";
    if (emptyEl) emptyEl.style.display = "block";
  }
}

function renderDeliverablesLiveSummary() {
  const el = document.getElementById("scs-deliverables-live-summary");
  if (!el) return;
  const m = appState.metadata || {};
  const calc = lastCalculated || {};
  const curr = m.currency || "USD";
  const scsSum = scsDesignState.rawDesignResult?.summary || {};
  const itemsCount = (appState.items || []).filter((it) => parseFloat(it.qty || 0) > 0).length;
  el.innerHTML = `
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(220px, 1fr));gap:10px;">
      <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:10px;">
        <div style="font-size:11px;color:#64748B;">Portada &amp; Folio Oficial</div>
        <strong>${escapeHtml(m.company || "Sin cliente")}</strong><br/>
        <span>${escapeHtml(m.project || "Sin proyecto")}</span><br/>
        <code>${escapeHtml(m.quote_id || "S/N")}</code>
      </div>
      <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:10px;">
        <div style="font-size:11px;color:#64748B;">Ingeniería TIA-568 / TIA-569</div>
        <strong>${scsSum.total_nodes || 0} concentraciones · ${scsSum.total_ports || 0} puertos</strong><br/>
        <span>Charola única: ${scsSum.tray_meters || 0} m (${scsSum.tray_tramos_3m || 0} tramos)</span><br/>
        <span>Cable total c/merma: ${scsSum.cable_with_waste_meters || 0} m (${scsSum.cable_boxes_305m || 0} cajas)</span>
      </div>
      <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:10px;">
        <div style="font-size:11px;color:#64748B;">Totales Económicos (${itemsCount} partidas activas)</div>
        <div>Subtotal Venta: <strong>${formatCurrency(calc.subtotalSale || 0, curr)}</strong></div>
        <div>Total c/IVA: <strong>${formatCurrency(calc.totalWithIva || 0, curr)}</strong></div>
        <div>GP Global: <strong>${((calc.globalGp || 0) * 100).toFixed(1)}%</strong></div>
      </div>
    </div>
  `;
}

function showToast(msg) {
  let toast = document.getElementById("scs-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "scs-toast";
    toast.style.position = "fixed";
    toast.style.bottom = "24px";
    toast.style.right = "24px";
    toast.style.background = "#0F172A";
    toast.style.color = "#FFFFFF";
    toast.style.padding = "12px 20px";
    toast.style.borderRadius = "8px";
    toast.style.fontSize = "13px";
    toast.style.boxShadow = "0 10px 25px rgba(0,0,0,0.3)";
    toast.style.zIndex = "99999";
    toast.style.transition = "opacity 0.3s ease";
    document.body.appendChild(toast);
  }
  toast.textContent = msg;
  toast.style.opacity = "1";
  setTimeout(() => {
    toast.style.opacity = "0";
  }, 3500);
}

// ---------------------------------------------------------------------------
// Persistencia de Proyectos de Cableado (Cloud Storage / SQLite)
// ---------------------------------------------------------------------------
function confirmNewProject() {
  if (appState.items.length > 0 || (appState.metadata && appState.metadata.company)) {
    if (!confirm("¿Deseas iniciar un proyecto nuevo y limpiar todos los datos actuales?")) {
      return;
    }
  }
  createNewProjectClean();
}

function createNewProjectClean() {
  appState = JSON.parse(JSON.stringify(CLEAN_CABLING_STATE));
  appState.project_uid = generateProjectUid();
  appState.project_version = 1;
  appState._manualAlias = false;
  appState.metadata._manualFolio = false;
  if (window.MTnetProjects) {
    appState.metadata.quote_id = window.MTnetProjects.calculateFolio("");
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
  }
  openSubCostRows = {};
  delete appState._id;
  scsDesignState.nodes = [];
  scsDesignState.obstacles = [];
  scsDesignState.tray_trunks = [];
  activeTrayPoints = [];
  hoverWorldPt = null;
  canvasViewport = { scale: 1.0, offsetX: 0, offsetY: 0 };
  _updateZoomUI();
  scsDesignState.rawDesignResult = null;
  scsDesignState.previousTraceNodes = {};
  scsDesignState.params.scale_verified = false;
  scsDesignState.params.design_mode = "plan";
  scsDesignState.params.manual_width_m = 0;
  scsDesignState.params.manual_length_m = 0;
  scsDesignState.backgroundImageUrl = "";
  scsDesignState.backgroundMeta = null;
  scsDesignState.calibrationBar = null;
  scsDesignState.manualBox = null;
  scsDesignState.customArchUpload = false;
  backgroundImageObj = null;
  selectedElement = null;
  clearTransientInputs();
  isSuppressingTouch = true;
  try {
    populateUIFromState();
    recalculate(false);
    renderVersionStatusBadge();
    updateScaleUI();
    drawPlan();
    renderCanvasInspector();
    renderCabinetRecommendations();
    renderTraceabilityAuditPanel();
  } finally {
    isSuppressingTouch = false;
  }
  showToast(`✨ Proyecto nuevo de cableado iniciado. Folio: ${appState.metadata.quote_id}`);
}

async function saveCurrentProject() {
  syncStateFromUI(false);
  syncNarrativeToState();
  ensureProjectIdentity();
  if (!String(appState.alias || "").trim() && window.MTnetProjects) {
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
    const aliasEl = document.getElementById("meta-alias");
    if (aliasEl) aliasEl.value = appState.alias;
  }
  showToast("💾 Guardando proyecto en la base de datos...");
  try {
    const resp = await fetch(`${API_BASE}/api/projects`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ payload: appState, id: appState._id }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    appState._id = data.id;
    if (typeof data.alias === "string") appState.alias = data.alias;
    const aliasTag = appState.alias ? ` · "${appState.alias}"` : "";
    showToast(`✅ Proyecto guardado con éxito. Folio: ${data.quote_id}${aliasTag} (${data.company})`);
  } catch (err) {
    showToast(`Error al guardar proyecto: ${err.message}`);
  }
}

let cachedSavedProjects = [];

async function openSavedProjectsModal() {
  const modal = document.getElementById("modal-projects");
  if (modal) {
    modal.style.display = "flex";
    await fetchAndRenderSavedProjects();
  }
}

function closeSavedProjectsModal() {
  const modal = document.getElementById("modal-projects");
  if (modal) modal.style.display = "none";
}

async function fetchAndRenderSavedProjects(search = "") {
  const listEl = document.getElementById("list-saved-projects");
  const countEl = document.getElementById("lbl-projects-count");
  if (listEl) listEl.innerHTML = '<div style="text-align:center;padding:20px;color:#64748B;">Cargando proyectos...</div>';
  try {
    const q = search ? `?q=${encodeURIComponent(search)}` : "";
    const resp = await fetch(`${API_BASE}/api/projects${q}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    cachedSavedProjects = data.projects || [];
    renderSavedProjectsList(cachedSavedProjects);
    if (countEl) countEl.textContent = `${cachedSavedProjects.length} proyecto(s) guardado(s)`;
  } catch (err) {
    if (listEl) listEl.innerHTML = `<div style="text-align:center;padding:20px;color:#EF4444;">No se pudieron cargar los proyectos: ${escapeHtml(err.message)}</div>`;
  }
}

function filterSavedProjects(val) {
  const q = (val || "").toLowerCase().trim();
  if (!q) {
    renderSavedProjectsList(cachedSavedProjects);
    return;
  }
  const filtered = cachedSavedProjects.filter((p) =>
    window.MTnetProjects
      ? window.MTnetProjects.matchesSearch(p, q)
      : (p.alias || "").toLowerCase().includes(q) ||
        (p.quote_id || "").toLowerCase().includes(q) ||
        (p.company || "").toLowerCase().includes(q) ||
        (p.project || "").toLowerCase().includes(q)
  );
  renderSavedProjectsList(filtered);
}

window._onMtProjectRenamed = function (pid, res) {
  cachedSavedProjects = cachedSavedProjects.map((item) =>
    item.id === pid
      ? {
          ...item,
          alias: res.alias ?? item.alias ?? "",
          project: res.project || item.project,
          updated_at: res.updated_at || item.updated_at,
        }
      : item
  );
  if (appState._id === pid) {
    appState.alias = res.alias || "";
    const aliasEl = document.getElementById("meta-alias");
    if (aliasEl) aliasEl.value = appState.alias;
    appState._manualAlias = window.MTnetProjects
      ? !window.MTnetProjects.isAutoSaveName(appState.alias, appState.metadata?.quote_id, res.project || appState.metadata?.project, false)
      : Boolean(appState.alias);
    if (res.project && appState.metadata) {
      appState.metadata.project = res.project;
      const metaProjEl = document.getElementById("meta-project");
      if (metaProjEl) metaProjEl.value = res.project;
      if (typeof renderSummary === "function") renderSummary();
    }
  }
  const q = document.getElementById("input-search-projects")?.value || "";
  filterSavedProjects(q);
  showToast(`✏️ Referencia actualizada${res.alias ? `: "${res.alias}"` : "."}`);
};

function renderSavedProjectsList(projects) {
  const listEl = document.getElementById("list-saved-projects");
  if (!listEl) return;
  if (!projects.length) {
    listEl.innerHTML = '<div style="text-align:center;padding:32px;color:#94A3B8;">No hay proyectos guardados aún. Guarda el proyecto actual con el botón 💾 Guardar.</div>';
    return;
  }
  listEl.innerHTML = projects
    .map((p) => {
      const dateStr = p.updated_at ? new Date(p.updated_at).toLocaleString("es-MX", { dateStyle: "short", timeStyle: "short" }) : "";
      const amtStr = formatCurrency(p.subtotal_sale || 0, p.currency || "USD");
      const aliasBadge = window.MTnetProjects ? window.MTnetProjects.buildAliasBadgeHtml(p) : "";
      const renameBtn = window.MTnetProjects ? window.MTnetProjects.buildRenameButtonHtml(p.id) : "";
      const renameEditor = window.MTnetProjects ? window.MTnetProjects.buildRenameEditorHtml(p, "_onMtProjectRenamed") : "";
      return `
      <div style="background:#FFFFFF;border:1px solid #E2E8F0;border-radius:8px;padding:12px 16px;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;">
          <div style="flex:1;min-width:0;">
            ${aliasBadge}
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:3px;flex-wrap:wrap;">
              <span style="font-weight:700;color:var(--mt-deep-blue);font-size:13px;">${escapeHtml(p.quote_id || "S/F")}</span>
              <span style="background:#EEF2F6;color:#334155;font-size:11px;font-weight:600;padding:2px 8px;border-radius:4px;">${escapeHtml(p.company || "Sin cliente")}</span>
              <span style="color:#94A3B8;font-size:11px;margin-left:auto;">${dateStr}</span>
            </div>
            <div style="font-size:12px;color:#475569;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
              ${escapeHtml(p.project || "Sin título")} · <strong>${amtStr}</strong> · ${p.items_count || 0} partidas
            </div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            ${renameBtn}
            <button class="btn btn-primary btn-xs" style="padding:6px 14px;font-weight:600;" onclick="loadSavedProject('${p.id}')">📂 Cargar</button>
            <button class="btn btn-secondary btn-xs" style="padding:6px 10px;color:#DC2626;" onclick="deleteSavedProject('${p.id}', event)" title="Eliminar proyecto">🗑️</button>
          </div>
        </div>
        ${renameEditor}
      </div>`;
    })
    .join("");
}

async function loadSavedProject(id) {
  showToast("Cargando proyecto...");
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${id}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    if (data.project && data.project.payload) {
      clearTransientInputs();
      appState = data.project.payload;
      appState._id = data.project.id;
      appState.alias = data.project.alias || appState.alias || "";
      appState._manualAlias = window.MTnetProjects
        ? !window.MTnetProjects.isAutoSaveName(appState.alias, appState.metadata?.quote_id, appState.metadata?.project, false)
        : Boolean(appState.alias);
      if (!appState.alias && window.MTnetProjects) {
        appState.alias = window.MTnetProjects.composeSaveName(appState.metadata?.quote_id, appState.metadata?.project);
      }
      ensureProjectIdentity();
      openSubCostRows = {};
      isSuppressingTouch = true;
      try {
        populateUIFromState();
        recalculate(false);
        renderVersionStatusBadge();
      } finally {
        isSuppressingTouch = false;
      }
      closeSavedProjectsModal();
      showToast(`¡Proyecto ${escapeHtml((appState.metadata && appState.metadata.quote_id) || "")} cargado con éxito!`);
    }
  } catch (err) {
    showToast(`Error al cargar proyecto: ${err.message}`);
  }
}

async function deleteSavedProject(id, event) {
  if (event) event.stopPropagation();
  if (!confirm("¿Eliminar este proyecto guardado?")) return;
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${id}`, { method: "DELETE" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    await fetchAndRenderSavedProjects(document.getElementById("input-search-projects")?.value || "");
    showToast("Proyecto eliminado.");
  } catch (err) {
    showToast(`Error al eliminar: ${err.message}`);
  }
}

function openReadmeModal() {
  const modal = document.getElementById("modal-readme");
  if (modal) modal.style.display = "flex";
}

function closeReadmeModal() {
  const modal = document.getElementById("modal-readme");
  if (modal) modal.style.display = "none";
}

document.addEventListener("DOMContentLoaded", () => {
  const readmeModal = document.getElementById("modal-readme");
  if (readmeModal) {
    readmeModal.addEventListener("click", (ev) => {
      if (ev.target === readmeModal) closeReadmeModal();
    });
  }
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      closeReadmeModal();
      closeScsAgentsModal();
    }
  });
});

// ---------------------------------------------------------------------------
// Consorcio Multiagente SCS y Verificador de Fichas Técnicas
// ---------------------------------------------------------------------------
function openScsAgentsModal(autoRun = false) {
  const modal = document.getElementById("modal-scs-agents");
  if (modal) modal.style.display = "flex";
  refreshScsVectorStats();
  if (autoRun) {
    runScsMultiAgentReview(false);
  }
}

function _updateScsVectorBadge(stats) {
  const badge = document.getElementById("scs-vector-stats-badge");
  if (!badge || !stats) return;
  const mdl = Array.isArray(stats.embedding_models) && stats.embedding_models.length ? stats.embedding_models[0] : "local";
  badge.textContent = `🧠 BD Vectorial: ${Number(stats.total_vectors || 0)} vectores (${mdl})`;
}

async function refreshScsVectorStats() {
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/stats?domain=scs`);
    if (resp.ok) _updateScsVectorBadge(await resp.json());
  } catch (_) {}
}

async function refreshScsStandardsVectors() {
  _appendScsAgentLog("📚 Consultando fuentes oficiales TIA / BICSI / OEM para actualizar BD Vectorial SCS...", "#38BDF8");
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/refresh-standards`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ domain: "scs", force_web: true }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudieron actualizar estándares");
    if (data.vector_stats) _updateScsVectorBadge(data.vector_stats);
    _appendScsAgentLog(`✅ ${data.message}`, "#34D399");
    showToast(data.message);
  } catch (err) {
    _appendScsAgentLog(`⚠ Error actualizando estándares: ${err.message}`, "#F87171");
  }
}

async function uploadScsVectorDoc() {
  const input = document.getElementById("scs-vector-doc-file");
  const statusEl = document.getElementById("scs-vector-upload-status");
  if (!input?.files?.length) {
    alert("Selecciona un PDF, TXT, MD o HTML técnico para indexar en SCS.");
    return;
  }
  const fd = new FormData();
  fd.append("file", input.files[0]);
  fd.append("domain", "scs");
  if (statusEl) {
    statusEl.style.color = "#1D4ED8";
    statusEl.textContent = "⏳ Indexando...";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/upload-doc`, { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Error indexando documento");
    if (data.vector_stats) _updateScsVectorBadge(data.vector_stats);
    if (statusEl) {
      statusEl.style.color = "#065F46";
      statusEl.textContent = `✅ ${data.filename}: ${data.chunks_created || 0} chunks`;
    }
    _appendScsAgentLog(`🧠 '${data.filename}' indexado en BD Vectorial SCS (${data.chunks_created || 0} chunks).`, "#34D399");
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = "#DC2626";
      statusEl.textContent = `❌ ${err.message}`;
    }
  }
}

function closeScsAgentsModal() {
  const modal = document.getElementById("modal-scs-agents");
  if (modal) modal.style.display = "none";
}

function _appendScsAgentLog(text, color = "#E2E8F0") {
  const term = document.getElementById("scs-agent-terminal");
  if (!term) return;
  const line = document.createElement("div");
  line.style.color = color;
  line.textContent = `[${new Date().toLocaleTimeString()}] ${text}`;
  term.appendChild(line);
  term.scrollTop = term.scrollHeight;
}

function _renderScsDatasheetTable(items) {
  const wrap = document.getElementById("scs-datasheet-table-wrap");
  if (!wrap) return;
  if (!Array.isArray(items) || !items.length) {
    wrap.innerHTML = `<div style="padding:10px;color:#64748B;">No se encontraron SKUs verificados todavía.</div>`;
    return;
  }
  const rows = items.map((it) => {
    const st = String(it.lifecycle_status || "unverified").toLowerCase();
    const badge = st === "active"
      ? `<span style="background:#DCFCE7;color:#166534;padding:2px 6px;border-radius:4px;font-weight:700;">✓ Vigente</span>`
      : (st === "eol"
          ? `<span style="background:#FEE2E2;color:#991B1B;padding:2px 6px;border-radius:4px;font-weight:700;">⚠ EOL${it.replacement_sku ? ` → ${escapeHtml(it.replacement_sku)}` : ""}</span>`
          : `<span style="background:#FEF3C7;color:#92400E;padding:2px 6px;border-radius:4px;font-weight:700;">Local</span>`);
    const specs = it.specs || {};
    const extraSpec = specs.cable_od_mm ? `OD: ${specs.cable_od_mm} mm` : (specs.standard || "—");
    const srcLink = it.source_url ? `<a href="${escapeHtml(it.source_url)}" target="_blank" rel="noopener" style="color:#0057FE;font-weight:700;">↗ Ficha</a>` : "—";
    return `<tr style="border-bottom:1px solid #E2E8F0;">
      <td style="padding:6px 8px;font-weight:700;">${escapeHtml(it.sku || "")}</td>
      <td style="padding:6px 8px;">${escapeHtml(it.brand || "")}</td>
      <td style="padding:6px 8px;">${badge}</td>
      <td style="padding:6px 8px;">${escapeHtml(String(extraSpec))}</td>
      <td style="padding:6px 8px;">${srcLink}</td>
    </tr>`;
  }).join("");
  wrap.innerHTML = `<table style="width:100%;border-collapse:collapse;">
    <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
      <th style="padding:6px 8px;">SKU</th><th style="padding:6px 8px;">Marca</th><th style="padding:6px 8px;">Vigencia</th><th style="padding:6px 8px;">Dato Técnico</th><th style="padding:6px 8px;">Fuente</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

async function runScsDatasheetCheck(forceRefresh = false, silent = false) {
  _syncScsParamsFromUI();
  const term = document.getElementById("scs-agent-terminal");
  if (term && !silent) _appendScsAgentLog(`🔍 Verificando fichas técnicas SCS (${scsDesignState.params.preferred_brand} / ${scsDesignState.params.tray_brand})...`, "#38BDF8");
  try {
    const resp = await fetch(`${API_BASE}/api/scs/verify-datasheets`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        preferred_brand: scsDesignState.params.preferred_brand,
        tray_brand: scsDesignState.params.tray_brand,
        cable_category: scsDesignState.params.cable_category,
        include_fiber: scsDesignState.params.include_fiber,
        extra_skus: appState.items || [],
        force_refresh: forceRefresh,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudieron verificar fichas");
    _renderScsDatasheetTable(data.items || []);
    const verifiedLinks = (data.items || []).filter((it) => it.source_url).map((it) => ({
      part_number: it.sku || "",
      brand: it.brand || "",
      category: it.category || "",
      doc_url: it.source_url || "",
      verified: it.lifecycle_status === "active" && !!it.is_fresh,
      lifecycle_status: it.lifecycle_status || "unverified",
      replacement_sku: it.replacement_sku || "",
      source_type: it.source_summary || "Verificado en Web (OEM)",
    }));
    if (verifiedLinks.length) renderScsOfficialLinks(verifiedLinks);
    _appendScsAgentLog(`✅ ${data.message}`, "#34D399");
    if (data.vector_stats) _updateScsVectorBadge(data.vector_stats);
    if (!silent) showToast(data.message);
    return data;
  } catch (err) {
    _appendScsAgentLog(`⚠ Error verificando fichas: ${err.message}`, "#F87171");
    if (!silent) showToast(`Error verificando fichas: ${err.message}`);
    return null;
  }
}

function renderScsOfficialLinks(linksOverride = null) {
  const pill = document.getElementById("scs-links-summary-pill");
  const body = document.getElementById("scs-official-links-body");
  if (!body) return;
  const links = Array.isArray(linksOverride) && linksOverride.length
    ? linksOverride
    : (scsDesignState.rawDesignResult?.official_links || []);
  if (!links.length) {
    if (pill) pill.textContent = "Pendiente";
    body.innerHTML = `<div style="color:#64748B;">Ejecuta el cálculo en el Paso 2 o presiona «Verificar Fichas» para visualizar los enlaces oficiales de los SKUs cotizados.</div>`;
    return;
  }
  const verCount = links.filter((l) => l.verified).length;
  if (pill) pill.textContent = `${links.length} SKU(s) · ${verCount} verif. en Web`;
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
    <thead><tr><th>SKU / Modelo</th><th>Marca</th><th>Categoría</th><th>Estado</th><th style="text-align:right;">Documento</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

function _applyScsAgentCardStyle(elId, status, text) {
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

async function runScsMultiAgentReview(verifyFirst = false, silent = false) {
  _syncScsParamsFromUI();
  const term = document.getElementById("scs-agent-terminal");
  if (term && !silent) term.innerHTML = "";
  _appendScsAgentLog("🚀 Ejecutando Consorcio Multiagente SCS...", "#38BDF8");
  try {
    const designPayload = {
      params: { ...scsDesignState.params, require_verified_design: false },
      idf: scsDesignState.cabinets[0] || scsDesignState.idf,
      cabinets: scsDesignState.cabinets,
      nodes: scsDesignState.nodes,
      obstacles: scsDesignState.obstacles,
      tray_trunks: scsDesignState.tray_trunks || [],
    };
    const resp = await fetch(`${API_BASE}/api/scs/agent-pipeline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        design_payload: designPayload,
        design_result: scsDesignState.rawDesignResult || null,
        verify_datasheets_first: verifyFirst,
        use_ai: true,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Error en consorcio multiagente SCS");
    const ag = data.agents || {};
    if (ag.catalog) _applyScsAgentCardStyle("scs-card-catalog", ag.catalog.status, `${ag.catalog.verdict}. ${ag.catalog.details}`);
    if (ag.standards) _applyScsAgentCardStyle("scs-card-standards", ag.standards.status, `${ag.standards.verdict}. ${ag.standards.details}`);
    if (ag.commercial) _applyScsAgentCardStyle("scs-card-commercial", ag.commercial.status, `${ag.commercial.verdict}. ${ag.commercial.details}`);
    if (ag.chief) {
      const st = ag.chief.finalVerdict === "APPROVED" ? "APPROVED" : (ag.chief.finalVerdict === "REJECTED" ? "REJECTED" : "WARNING");
      _applyScsAgentCardStyle("scs-card-chief", st, `${ag.chief.finalVerdict}: ${ag.chief.summary}`);
      const badge = document.getElementById("scs-agent-verdict-badge");
      if (badge) {
        badge.textContent = ag.chief.finalVerdict;
        badge.style.background = st === "APPROVED" ? "#DCFCE7" : (st === "REJECTED" ? "#FEE2E2" : "#FEF3C7");
        badge.style.color = st === "APPROVED" ? "#166534" : (st === "REJECTED" ? "#991B1B" : "#92400E");
      }
    }
    (data.logs || []).forEach((l) => {
      const col = l.agent === "chief" ? "#34D399" : (l.agent === "system" ? "#94A3B8" : "#E2E8F0");
      _appendScsAgentLog(l.text, col);
    });
    if (data.datasheet_report?.items) _renderScsDatasheetTable(data.datasheet_report.items);
    if (data.vector_stats) _updateScsVectorBadge(data.vector_stats);
    return data;
  } catch (err) {
    _appendScsAgentLog(`⚠ Error: ${err.message}`, "#F87171");
    if (!silent) showToast(`Error en consorcio multiagente: ${err.message}`);
    return null;
  }
}

let _pendingScsRefinement = null;
const _scsUndoStack = [];

async function proposeScsRefinement() {
  const instr = (document.getElementById("scs-refinement-input")?.value || "").trim();
  const box = document.getElementById("scs-refinement-diff-box");
  if (!instr) {
    showToast("Escribe primero qué ajuste quieres previsualizar en Cableado.");
    return;
  }
  if (typeof _syncScsParamsFromUI === "function") _syncScsParamsFromUI();
  const projectData = {
    params: { ...(scsDesignState.params || {}), require_verified_design: false },
    idf: (scsDesignState.cabinets || [])[0] || scsDesignState.idf,
    cabinets: scsDesignState.cabinets || [],
    nodes: scsDesignState.nodes || [],
    obstacles: scsDesignState.obstacles || [],
    tray_trunks: scsDesignState.tray_trunks || [],
  };
  if (box) {
    box.style.display = "block";
    box.innerHTML = "⏳ Calculando diferencia de metraje, charola y BOM...";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/scs/refine-proposal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project_data: projectData, instruction: instr }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo calcular vista previa");
    _pendingScsRefinement = { ...data, prev_payload: projectData };
    const ops = (data.operations || []).map((o) => `<li><strong>${escapeHtml(o.action)}</strong></li>`).join("");
    const diff = (data.bom_diff || []).length
      ? data.bom_diff.map((d) => `<li><code>${escapeHtml(d.sku)}</code>: <strong>${escapeHtml(d.detail)}</strong> [${escapeHtml(d.change_type)}]</li>`).join("")
      : "<li>Sin variaciones de cantidad en BOM.</li>";
    const md = data.metrics_delta || {};
    box.innerHTML = `
      <div style="font-weight:700;color:#92400E;margin-bottom:4px;">🔍 Vista previa de cambios (sin aplicar todavía):</div>
      <ul style="margin:0 0 6px 16px;padding:0;">${ops}</ul>
      <ul style="margin:0 0 6px 16px;padding:0;">${diff}</ul>
      <div style="font-size:11px;color:#475569;margin-bottom:7px;">Charola: ${md.tray_m_before || 0}m → <strong>${md.tray_m_after || 0}m</strong> · Bobinas: ${md.boxes_before || 0} → <strong>${md.boxes_after || 0}</strong> · Backbone: ${md.backbone_before || 0} → <strong>${md.backbone_after || 0}</strong></div>
      <div style="display:flex;gap:8px;">
        <button type="button" onclick="approveScsRefinement()" class="btn btn-primary btn-xs" style="background:#059669;border-color:#059669;font-weight:700;">✓ Aprobar y Aplicar</button>
        <button type="button" onclick="discardScsRefinement()" class="btn btn-secondary btn-xs">✕ Descartar</button>
      </div>
    `;
  } catch (err) {
    if (box) box.innerHTML = `<span style="color:#DC2626;">❌ ${escapeHtml(err.message)}</span>`;
  }
}

async function approveScsRefinement() {
  if (!_pendingScsRefinement?.candidate_project_data) return;
  _scsUndoStack.push(JSON.parse(JSON.stringify(_pendingScsRefinement.prev_payload)));
  const undoBtn = document.getElementById("btn-scs-undo");
  if (undoBtn) undoBtn.disabled = false;
  const cand = _pendingScsRefinement.candidate_project_data;
  _pendingScsRefinement = null;
  const box = document.getElementById("scs-refinement-diff-box");
  if (box) box.style.display = "none";
  if (typeof _applyScsCandidateParams === "function") {
    _applyScsCandidateParams(cand);
  }
  scsDesignState.lastPayload = cand;
  _appendScsAgentLog("✅ Ajuste SCS aprobado y recalculado.", "#34D399");
}

function discardScsRefinement() {
  _pendingScsRefinement = null;
  const box = document.getElementById("scs-refinement-diff-box");
  if (box) box.style.display = "none";
}

function undoScsRefinement() {
  if (!_scsUndoStack.length) return;
  const prev = _scsUndoStack.pop();
  const undoBtn = document.getElementById("btn-scs-undo");
  if (undoBtn) undoBtn.disabled = _scsUndoStack.length === 0;
  scsDesignState.lastPayload = prev;
  if (typeof _applyScsCandidateParams === "function") _applyScsCandidateParams(prev);
  _appendScsAgentLog("↩ Cambio SCS deshecho.", "#FBBF24");
}
