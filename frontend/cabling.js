/**
 * MTnet Cabling Studio — Frontend Application Logic (cabling.js)
 * Manejo interactivo de Canvas 2D, sembrado de nodos, ruteo ortogonal TIA-569,
 * catálogo multi-marca (Panduit, Siemon, CommScope, Charofil, Cablofil),
 * carga de MÚLTIPLES cotizaciones de proveedores (Syscom, Anixter, Luger),
 * BOM 100% editable y panel financiero en vivo con fórmula oficial de márgenes GP MTnet.
 */

const API_BASE = window.location.protocol.startsWith("http")
  ? ""
  : "http://127.0.0.1:8080";

let currentStep = 1;
let currentTool = "select";

let scsState = {
  params: {
    ceiling_height_m: 3.80,
    tray_height_m: 3.20,
    outlet_height_m: 0.45,
    support_spacing_m: 1.50,
    cable_category: "Cat 6 UTP",
    preferred_brand: "Panduit",
    tray_brand: "Charofil",
    scale_px_per_meter: 25.0,
  },
  metadata: {
    company: "Poder Judicial del Estado",
    project: "Cableado Estructurado y Escalerilla de Pasillos",
    delivery_weeks: "4-6 semanas",
    currency: "USD",
  },
  idf: { x: 120, y: 140, name: "IDF Cuarto de Telecomunicaciones" },
  nodes: [
    { id: "N-01", x: 260, y: 140, ports: 2, type: "Datos + Voz", area: "Operaciones" },
    { id: "N-02", x: 440, y: 140, ports: 2, type: "Datos + Voz", area: "Operaciones" },
    { id: "N-03", x: 620, y: 220, ports: 4, type: "Estación Ejecutiva", area: "Dirección" },
    { id: "N-04", x: 380, y: 340, ports: 1, type: "AP WiFi Techo", area: "Pasillo Central" },
    { id: "N-05", x: 580, y: 440, ports: 2, type: "Datos", area: "Sala de Juntas" },
    { id: "N-06", x: 800, y: 440, ports: 1, type: "CCTV IP", area: "Acceso Lateral" },
  ],
  obstacles: [
    { x: 340, y: 210, w: 40, h: 40, name: "Columna C1" },
    { x: 520, y: 210, w: 40, h: 40, name: "Columna C2" },
    { x: 700, y: 210, w: 40, h: 40, name: "Columna C3" },
    { x: 340, y: 390, w: 40, h: 40, name: "Columna C4" },
    { x: 520, y: 390, w: 40, h: 40, name: "Columna C5" },
  ],
  designResult: null,
  currentBOM: [],
  supplierQuotes: [],
  activeQuotesBadges: [],
};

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
    }, 50);
  } else if (step === 3) {
    if (!scsState.designResult || scsState.currentBOM.length === 0) {
      calculateRoutingAndBOM();
    } else {
      recalculateSCSFinancials();
    }
  }
}

function setTool(tool) {
  currentTool = tool;
  const tools = ["select", "idf", "node", "obstacle"];
  tools.forEach(t => {
    const el = document.getElementById(`tool-${t}`);
    if (el) {
      if (t === tool) el.classList.add("active");
      else el.classList.remove("active");
    }
  });
}

// ---------------------------------------------------------------------------
// Canvas 2D: Dibujo y Sembrado de Nodos, IDF, Columnas y Escalerilla
// ---------------------------------------------------------------------------
function initCanvasEvents() {
  canvas.addEventListener("mousedown", (e) => {
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    if (currentTool === "idf") {
      scsState.idf = { x: Math.round(x), y: Math.round(y), name: "IDF Principal" };
      drawPlan();
      setTool("select");
      return;
    }

    if (currentTool === "node") {
      const nextNum = scsState.nodes.length + 1;
      scsState.nodes.push({
        id: `N-${nextNum < 10 ? '0' + nextNum : nextNum}`,
        x: Math.round(x),
        y: Math.round(y),
        ports: 2,
        type: "Datos + Voz",
        area: "Área de Trabajo"
      });
      drawPlan();
      return;
    }

    if (currentTool === "obstacle") {
      const nextC = scsState.obstacles.length + 1;
      scsState.obstacles.push({
        x: Math.round(x - 20),
        y: Math.round(y - 20),
        w: 40,
        h: 40,
        name: `Columna C${nextC}`
      });
      drawPlan();
      return;
    }

    if (currentTool === "select") {
      // Checar si clicó en IDF
      const dIdf = Math.hypot(scsState.idf.x - x, scsState.idf.y - y);
      if (dIdf < 18) {
        isDragging = true;
        draggedItem = scsState.idf;
        return;
      }

      // Checar si clicó en algún nodo
      for (let n of scsState.nodes) {
        if (Math.hypot(n.x - x, n.y - y) < 14) {
          isDragging = true;
          draggedItem = n;
          return;
        }
      }
    }
  });

  canvas.addEventListener("mousemove", (e) => {
    if (isDragging && draggedItem) {
      const rect = canvas.getBoundingClientRect();
      draggedItem.x = Math.round(e.clientX - rect.left);
      draggedItem.y = Math.round(e.clientY - rect.top);
      drawPlan();
    }
  });

  canvas.addEventListener("mouseup", () => {
    isDragging = false;
    draggedItem = null;
  });
}

function drawPlan() {
  if (!ctx || !canvas) return;
  const w = canvas.width;
  const h = canvas.height;

  ctx.fillStyle = "#0F172A";
  ctx.fillRect(0, 0, w, h);

  // Grilla de ingeniería
  ctx.strokeStyle = "rgba(255, 255, 255, 0.05)";
  ctx.lineWidth = 1;
  const gridStep = scsState.params.scale_px_per_meter || 25;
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

  // Muros perimetrales del plano base
  ctx.strokeStyle = "rgba(148, 163, 184, 0.4)";
  ctx.lineWidth = 4;
  ctx.strokeRect(60, 60, w - 120, h - 120);

  // Pasillo central
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(60, 270);
  ctx.lineTo(w - 60, 270);
  ctx.moveTo(60, 310);
  ctx.lineTo(w - 60, 310);
  ctx.stroke();

  // 1. Dibujar Obstáculos (Columnas y Muros de Carga prohibidos en Rojo)
  for (let obs of scsState.obstacles) {
    ctx.fillStyle = "rgba(239, 68, 68, 0.35)";
    ctx.strokeStyle = "#EF4444";
    ctx.lineWidth = 2;
    ctx.fillRect(obs.x, obs.y, obs.w, obs.h);
    ctx.strokeRect(obs.x, obs.y, obs.w, obs.h);

    ctx.beginPath();
    ctx.moveTo(obs.x, obs.y);
    ctx.lineTo(obs.x + obs.w, obs.y + obs.h);
    ctx.moveTo(obs.x + obs.w, obs.y);
    ctx.lineTo(obs.x, obs.y + obs.h);
    ctx.stroke();

    ctx.fillStyle = "#F87171";
    ctx.font = "10px 'Space Grotesk', sans-serif";
    ctx.fillText(obs.name || "Columna", obs.x + 2, obs.y - 4);
  }

  // 2. Escalerilla Troncal a 90° en Azul Eléctrico y Cables en Verde Neón
  if (scsState.designResult && scsState.designResult.routed_nodes) {
    ctx.strokeStyle = "#0057FE";
    ctx.lineWidth = 6;
    ctx.lineCap = "round";
    ctx.lineJoin = "miter";

    for (let rn of scsState.designResult.routed_nodes) {
      const path = rn.path;
      if (path && path.length > 1) {
        ctx.beginPath();
        ctx.moveTo(path[0][0], path[0][1]);
        for (let i = 1; i < path.length; i++) {
          ctx.lineTo(path[i][0], path[i][1]);
        }
        ctx.stroke();
      }
    }

    ctx.strokeStyle = "rgba(16, 185, 129, 0.75)";
    ctx.lineWidth = 2;
    for (let rn of scsState.designResult.routed_nodes) {
      const path = rn.path;
      if (path && path.length > 1) {
        ctx.beginPath();
        ctx.moveTo(path[0][0], path[0][1]);
        for (let i = 1; i < path.length; i++) {
          ctx.lineTo(path[i][0], path[i][1]);
        }
        ctx.stroke();
      }
    }
  }

  // 3. IDF / MDF
  if (scsState.idf) {
    const ix = scsState.idf.x;
    const iy = scsState.idf.y;
    ctx.fillStyle = "rgba(14, 165, 233, 0.3)";
    ctx.strokeStyle = "#38BDF8";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(ix, iy, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#38BDF8";
    ctx.fillRect(ix - 8, iy - 8, 16, 16);
    ctx.fillStyle = "#0F172A";
    ctx.fillRect(ix - 6, iy - 6, 12, 12);

    ctx.fillStyle = "#FFFFFF";
    ctx.font = "bold 11.5px 'Space Grotesk', sans-serif";
    ctx.fillText(scsState.idf.name || "IDF", ix + 20, iy + 4);
  }

  // 4. Nodos Sembrados
  for (let n of scsState.nodes) {
    ctx.fillStyle = "#10B981";
    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(n.x, n.y, 8, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#CBD5E1";
    ctx.font = "11px 'Inter Tight', sans-serif";
    ctx.fillText(`${n.id} (${n.ports}p)`, n.x + 12, n.y + 4);
  }
}

function clearPlanItems() {
  if (confirm("¿Deseas reiniciar los nodos sembrados al valor inicial de demostración?")) {
    scsState.nodes = [];
    scsState.designResult = null;
    drawPlan();
  }
}

// ---------------------------------------------------------------------------
// Cálculo de Trayectorias y Generación Inicial de BOM
// ---------------------------------------------------------------------------
async function calculateRoutingAndBOM() {
  const comp = document.getElementById("scs-company") ? document.getElementById("scs-company").value.trim() : "Cliente";
  const proj = document.getElementById("scs-project") ? document.getElementById("scs-project").value.trim() : "Cableado";
  const deliv = document.getElementById("scs-delivery-weeks") ? document.getElementById("scs-delivery-weeks").value.trim() : "4-6 semanas";
  const curr = document.getElementById("scs-currency") ? document.getElementById("scs-currency").value : "USD";

  scsState.metadata.company = comp;
  scsState.metadata.project = proj;
  scsState.metadata.delivery_weeks = deliv;
  scsState.metadata.currency = curr;

  scsState.params.ceiling_height_m = parseFloat(document.getElementById("scs-ceiling-height")?.value || 3.8);
  scsState.params.tray_height_m = parseFloat(document.getElementById("scs-tray-height")?.value || 3.2);
  scsState.params.outlet_height_m = parseFloat(document.getElementById("scs-outlet-height")?.value || 0.45);
  scsState.params.support_spacing_m = parseFloat(document.getElementById("scs-support-spacing")?.value || 1.5);
  scsState.params.cable_category = document.getElementById("scs-cable-category")?.value || "Cat 6 UTP";
  scsState.params.preferred_brand = document.getElementById("scs-brand")?.value || "Panduit";
  scsState.params.tray_brand = document.getElementById("scs-tray-brand")?.value || "Charofil";

  try {
    const payload = {
      params: scsState.params,
      idf: scsState.idf,
      nodes: scsState.nodes,
      obstacles: scsState.obstacles,
    };

    const resp = await fetch(`${API_BASE}/api/scs/compute-design`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (resp.ok) {
      const data = await resp.json();
      scsState.designResult = data;
      scsState.currentBOM = data.bom_items || [];
      drawPlan();
      renderKPICards(data.summary);
      renderBOMTable(scsState.currentBOM);
      recalculateSCSFinancials();
      updateBrandButtonsUI();
      showToast(`¡Diseño TIA-568/569 calculado! ${data.summary.total_ports} puertos y ${data.summary.tray_meters}m de escalerilla.`);
    } else {
      showToast("Error al calcular diseño de cableado.");
    }
  } catch (err) {
    showToast("Error de conexión con el motor de cableado.");
  }
}

function renderKPICards(sum) {
  if (!sum) return;
  document.getElementById("kpi-nodes").textContent = sum.total_nodes || 0;
  document.getElementById("kpi-ports").textContent = sum.total_ports || 0;
  document.getElementById("kpi-tray-m").textContent = `${sum.tray_meters || 0} m`;
  document.getElementById("kpi-supports").textContent = sum.supports_count || 0;
  document.getElementById("kpi-boxes").textContent = `${sum.cable_boxes_305m || 0} cajas`;
  document.getElementById("kpi-fill").textContent = `${sum.fill_ratio_percent || 0}%`;

  const pendingBadge = document.getElementById("badge-pending-counter");
  if (pendingBadge) {
    const pCount = (scsState.currentBOM || []).filter(it => it.status && it.status.includes("PENDIENTE")).length;
    pendingBadge.textContent = `${pCount} Pendientes`;
    pendingBadge.style.background = pCount > 0 ? "#FEF3C7" : "#DCFCE7";
    pendingBadge.style.color = pCount > 0 ? "#B45309" : "#15803D";
  }
}

// ---------------------------------------------------------------------------
// Renderizado y Edición Dinámica del BOM (Paso 3)
// ---------------------------------------------------------------------------
function renderBOMTable(items) {
  const tbody = document.getElementById("bom-table-body");
  if (!tbody) return;
  tbody.innerHTML = "";

  (items || []).forEach((it, idx) => {
    const tr = document.createElement("tr");
    tr.style.borderBottom = "1px solid #E2E8F0";

    const totalCost = (it.qty * it.base_cost_usd).toFixed(2);
    const isPending = it.status && it.status.includes("PENDIENTE");
    const isQuoted = it.quote_source && it.quote_source.length > 0;

    let statusTag = `<span class="tag-defined">✓ Catálogo</span>`;
    if (isQuoted) {
      statusTag = `<span class="tag-quoted" title="${it.notes || ''}">🏷️ ${it.quote_source}</span>`;
    } else if (isPending) {
      statusTag = `<span class="tag-pending">⚠️ PENDIENTE</span>`;
    }

    tr.innerHTML = `
      <td style="padding:6px 8px;font-family:monospace;font-weight:700;color:var(--mt-blue);">${it.code || 'SCS.' + (idx+1)}</td>
      <td style="padding:4px 6px;">
        <select class="bom-input-cell" onchange="updateRowBrand(${idx}, this.value)" style="font-weight:600;">
          <option value="Panduit" ${it.vendor === 'Panduit' ? 'selected' : ''}>Panduit</option>
          <option value="Siemon" ${it.vendor === 'Siemon' ? 'selected' : ''}>Siemon</option>
          <option value="CommScope" ${it.vendor === 'CommScope' ? 'selected' : ''}>CommScope</option>
          <option value="Charofil" ${it.vendor === 'Charofil' ? 'selected' : ''}>Charofil</option>
          <option value="Cablofil" ${it.vendor === 'Cablofil' ? 'selected' : ''}>Cablofil</option>
          <option value="B-Line" ${it.vendor === 'B-Line' ? 'selected' : ''}>B-Line</option>
          <option value="MTnet Services" ${it.vendor === 'MTnet Services' ? 'selected' : ''}>MTnet Services</option>
        </select>
      </td>
      <td style="padding:4px 6px;">
        <input type="text" class="bom-input-cell" value="${it.part_number || ''}" onchange="updateRowSKU(${idx}, this.value)" style="font-family:monospace;font-weight:700;color:#0369A1;">
      </td>
      <td style="padding:4px 6px;">
        <input type="text" class="bom-input-cell" value="${it.description || ''}" onchange="updateRowDesc(${idx}, this.value)" style="color:#334155;">
      </td>
      <td style="padding:4px 6px;text-align:center;">
        <input type="number" step="0.5" min="0" class="bom-input-cell" value="${it.qty}" onchange="updateRowQty(${idx}, this.value)" style="text-align:center;font-weight:700;width:60px;">
      </td>
      <td style="padding:6px 8px;text-align:center;color:#64748B;">${it.unit || 'pza'}</td>
      <td style="padding:4px 6px;">
        <select class="bom-input-cell" onchange="updateRowCostType(${idx}, this.value)" style="font-size:11px;">
          <option value="Material" ${it.cost_type === 'Material' ? 'selected' : ''}>Material (20% GP)</option>
          <option value="Inst. Conduit" ${it.cost_type === 'Inst. Conduit' ? 'selected' : ''}>Inst. Conduit (25% GP)</option>
          <option value="Inst. SCS" ${it.cost_type === 'Inst. SCS' ? 'selected' : ''}>Inst. SCS (50% GP)</option>
          <option value="Inst. Specialized" ${it.cost_type === 'Inst. Specialized' ? 'selected' : ''}>Inst. Specialized (25% GP)</option>
        </select>
      </td>
      <td style="padding:4px 6px;text-align:right;">
        <input type="number" step="0.01" min="0" class="bom-input-cell" value="${it.base_cost_usd}" onchange="updateRowCost(${idx}, this.value)" style="text-align:right;font-family:monospace;font-weight:600;width:80px;">
      </td>
      <td style="padding:6px 8px;text-align:right;font-family:monospace;font-weight:700;color:#0F172A;" id="row-total-${idx}">$${parseFloat(totalCost).toLocaleString("en-US", {minimumFractionDigits: 2})}</td>
      <td style="padding:6px 8px;text-align:center;">${statusTag}</td>
      <td style="padding:4px;text-align:center;">
        <button onclick="deleteBOMRow(${idx})" title="Eliminar Partida" style="background:none;border:none;cursor:pointer;color:#94A3B8;font-size:13px;padding:2px 4px;">🗑️</button>
      </td>
    `;
    tbody.appendChild(tr);
  });
}

// ---------------------------------------------------------------------------
// Handlers de Edición de Fila del BOM
// ---------------------------------------------------------------------------
function updateRowQty(idx, val) {
  const num = parseFloat(val) || 0;
  if (scsState.currentBOM[idx]) {
    scsState.currentBOM[idx].qty = num;
    updateRowTotalCell(idx);
    recalculateSCSFinancials();
  }
}

function updateRowCost(idx, val) {
  const num = parseFloat(val) || 0;
  if (scsState.currentBOM[idx]) {
    scsState.currentBOM[idx].base_cost_usd = num;
    if (scsState.currentBOM[idx].status && scsState.currentBOM[idx].status.includes("PENDIENTE") && num > 0) {
      scsState.currentBOM[idx].status = "DEFINIDO";
    }
    updateRowTotalCell(idx);
    recalculateSCSFinancials();
  }
}

function updateRowBrand(idx, val) {
  if (scsState.currentBOM[idx]) {
    scsState.currentBOM[idx].vendor = val;
    recalculateSCSFinancials();
  }
}

function updateRowSKU(idx, val) {
  if (scsState.currentBOM[idx]) {
    scsState.currentBOM[idx].part_number = val.trim();
    if (val.trim()) scsState.currentBOM[idx].status = "DEFINIDO";
    recalculateSCSFinancials();
  }
}

function updateRowDesc(idx, val) {
  if (scsState.currentBOM[idx]) {
    scsState.currentBOM[idx].description = val.trim();
  }
}

function updateRowCostType(idx, val) {
  if (scsState.currentBOM[idx]) {
    scsState.currentBOM[idx].cost_type = val;
    recalculateSCSFinancials();
  }
}

function updateRowTotalCell(idx) {
  const it = scsState.currentBOM[idx];
  const el = document.getElementById(`row-total-${idx}`);
  if (it && el) {
    const tot = (it.qty * it.base_cost_usd);
    el.textContent = `$${tot.toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
  }
}

function deleteBOMRow(idx) {
  if (confirm("¿Deseas eliminar esta partida del BOM?")) {
    scsState.currentBOM.splice(idx, 1);
    renderBOMTable(scsState.currentBOM);
    recalculateSCSFinancials();
  }
}

function addNewManualBOMRow() {
  const nextNum = scsState.currentBOM.length + 1;
  const newRow = {
    section: 1,
    code: `SCS.${nextNum < 10 ? '0' + nextNum : nextNum}`,
    category: "Adicional",
    vendor: scsState.params.preferred_brand || "Panduit",
    part_number: "",
    description: "Partida especial de cableado / accesorio",
    qty: 1.0,
    unit: "pza",
    base_cost_usd: 0.0,
    base_cost_mxn: 0.0,
    cost_type: "Material",
    status: "PENDIENTE POR DEFINIR / COTIZAR",
    notes: "Partida manual agregada por el usuario",
  };
  scsState.currentBOM.push(newRow);
  renderBOMTable(scsState.currentBOM);
  recalculateSCSFinancials();
  showToast("Nueva partida agregada al BOM.");
}

// ---------------------------------------------------------------------------
// Conmutadores Globales de Marca (Panduit / Siemon / CommScope / Charofil / Cablofil)
// ---------------------------------------------------------------------------
function switchBOMConnectivityBrand(brand) {
  scsState.params.preferred_brand = brand;
  updateBrandButtonsUI();
  
  // Re-calcular el diseño con la nueva marca preferida
  calculateRoutingAndBOM();
  showToast(`Conectividad cambiada a ${brand}. Se actualizaron SKUs de cables, jacks, faceplates y patch panels.`);
}

function switchBOMTrayBrand(trayBrand) {
  scsState.params.tray_brand = trayBrand;
  updateBrandButtonsUI();
  
  // Re-calcular el diseño con la nueva charola
  calculateRoutingAndBOM();
  showToast(`Canalización cambiada a ${trayBrand}. Se actualizaron tramos rectos, uniones mecánicas y waterfalls.`);
}

function updateBrandButtonsUI() {
  const brands = ["panduit", "siemon", "commscope"];
  brands.forEach(b => {
    const el = document.getElementById(`btn-brand-${b}`);
    if (el) {
      if (b.toLowerCase() === scsState.params.preferred_brand.toLowerCase()) el.classList.add("active");
      else el.classList.remove("active");
    }
  });

  const trays = ["charofil", "cablofil"];
  trays.forEach(t => {
    const el = document.getElementById(`btn-tray-${t}`);
    if (el) {
      if (t.toLowerCase() === scsState.params.tray_brand.toLowerCase()) el.classList.add("active");
      else el.classList.remove("active");
    }
  });
}

// ---------------------------------------------------------------------------
// Carga y Cruce de MÚLTIPLES Cotizaciones de Proveedores (Syscom, Anixter, Luger...)
// ---------------------------------------------------------------------------
async function handleMultipleSupplierQuotesUpload(event) {
  const files = event.target.files;
  if (!files || files.length === 0) return;

  showToast(`Procesando ${files.length} cotización(es) de proveedor...`);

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
        // Determinar distribuidor a partir del nombre de archivo o texto
        let supplierName = "Distribuidor";
        const fnLower = file.name.toLowerCase();
        if (fnLower.includes("syscom")) supplierName = "Syscom";
        else if (fnLower.includes("anixter")) supplierName = "Anixter";
        else if (fnLower.includes("luger")) supplierName = "Luger";
        else if (fnLower.includes("ingram")) supplierName = "Ingram";
        else if (fnLower.includes("compusol")) supplierName = "CompuSoluciones";
        else supplierName = file.name.split(".")[0];

        quotesParsed.push({
          supplier_name: supplierName,
          filename: file.name,
          items: data.items || [],
        });
      }
    } catch (err) {
      console.warn("Error leyendo archivo de cotización:", file.name, err);
    }
  }

  if (quotesParsed.length === 0) {
    showToast("No se pudieron extraer partidas de los archivos cargados.");
    return;
  }

  // Guardar en estado global
  scsState.supplierQuotes.push(...quotesParsed);

  // Enviar al backend para cruzar y sustituir en el BOM
  try {
    const matchResp = await fetch(`${API_BASE}/api/scs/match-quotes`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        bom_items: scsState.currentBOM,
        supplier_quotes: scsState.supplierQuotes,
      }),
    });

    if (matchResp.ok) {
      const matchData = await matchResp.json();
      scsState.currentBOM = matchData.bom_items || scsState.currentBOM;
      renderBOMTable(scsState.currentBOM);
      recalculateSCSFinancials();
      renderQuotesBadges(matchData.quotes_summary || []);
      showToast(`¡Costos cruzados exitosamente! Se actualizaron precios del BOM.`);
    }
  } catch (err) {
    showToast("Error al cruzar cotizaciones con el BOM.");
  }
}

function renderQuotesBadges(summaryList) {
  const container = document.getElementById("supplier-quotes-chips");
  if (!container) return;
  container.innerHTML = "";

  // Badge base
  const baseSpan = document.createElement("span");
  baseSpan.className = "quote-badge-chip";
  baseSpan.innerHTML = `<span>🏷️ Catálogo Base MTnet</span>`;
  container.appendChild(baseSpan);

  summaryList.forEach((s, idx) => {
    const chip = document.createElement("span");
    chip.className = "quote-badge-chip";
    chip.innerHTML = `
      <span>🏷️ ${s.supplier}: ${s.matched_in_bom} partidas aplicadas (${s.filename})</span>
      <button class="btn-del" onclick="removeSupplierQuote(${idx})" title="Quitar cotización">×</button>
    `;
    container.appendChild(chip);
  });
}

function removeSupplierQuote(idx) {
  scsState.supplierQuotes.splice(idx, 1);
  calculateRoutingAndBOM();
  showToast("Cotización removida. Se restablecieron costos de catálogo.");
}

// ---------------------------------------------------------------------------
// Recalculo Financiero en Tiempo Real (Clon del Motor de Datacenter MTnet)
// Fórmulas oficiales de márgenes GP y coberturas cambiarias
// ---------------------------------------------------------------------------
function recalculateSCSFinancials() {
  const items = scsState.currentBOM || [];

  // Categorías y márgenes base oficiales MTnet:
  // Material: 20% GP (Sale = Cost / 0.80)
  // Inst. Conduit: 25% GP (Sale = Cost / 0.75)
  // Inst. SCS: 50% GP (Sale = Cost / 0.50)
  // Inst. Specialized: 25% GP (Sale = Cost / 0.75)
  // Viáticos: 30% GP (Sale = Cost / 0.70)

  let costMaterial = 0.0;
  let saleMaterial = 0.0;

  let costConduit = 0.0;
  let saleConduit = 0.0;

  let costSCS = 0.0;
  let saleSCS = 0.0;

  let costViaticos = 0.0;
  let saleViaticos = 0.0;

  for (let it of items) {
    const c = (it.qty || 0) * (it.base_cost_usd || 0);
    const ctype = it.cost_type || "Material";

    if (ctype === "Material") {
      costMaterial += c;
      saleMaterial += (c / 0.80);
    } else if (ctype === "Inst. Conduit") {
      costConduit += c;
      saleConduit += (c / 0.75);
    } else if (ctype === "Inst. SCS") {
      costSCS += c;
      saleSCS += (c / 0.50);
    } else if (ctype === "Inst. Specialized") {
      costConduit += c;
      saleConduit += (c / 0.75);
    } else {
      costMaterial += c;
      saleMaterial += (c / 0.80);
    }
  }

  // Viáticos e ingeniería adicional
  const hrsMtnet = parseFloat(document.getElementById("scs-hrs-mtnet")?.value || 0);
  const hrsCloud = parseFloat(document.getElementById("scs-hrs-cloud")?.value || 0);
  const fletes = parseFloat(document.getElementById("scs-fletes")?.value || 0);
  const viaticosSitio = parseFloat(document.getElementById("scs-viaticos")?.value || 0);

  const costIngAdic = (hrsMtnet * 52.0) + (hrsCloud * 78.0);
  const saleIngAdic = (hrsMtnet * 52.0 / 0.75) + (hrsCloud * 78.0 / 0.70); // Margen servicios

  const costLogistica = fletes + viaticosSitio;
  const saleLogistica = costLogistica > 0 ? (costLogistica / 0.70) : 0; // Margen 30% viáticos

  costViaticos += (costIngAdic + costLogistica);
  saleViaticos += (saleIngAdic + saleLogistica);

  // Totales generales
  const totalCost = costMaterial + costConduit + costSCS + costViaticos;
  const subtotalSale = saleMaterial + saleConduit + saleSCS + saleViaticos;
  const profit = subtotalSale - totalCost;
  const globalGP = subtotalSale > 0 ? (profit / subtotalSale) * 100 : 0.0;
  const iva = subtotalSale * 0.16;
  const totalWithIva = subtotalSale + iva;

  // Actualizar UI
  const gpEl = document.getElementById("scs-live-gp");
  if (gpEl) gpEl.textContent = `${globalGP.toFixed(1)}%`;

  const statusEl = document.getElementById("scs-gp-status");
  if (statusEl) {
    if (globalGP >= 25.0) {
      statusEl.innerHTML = `<span style="color:#DCFCE7;">✓ Margen Óptimo MTnet (&gt;25%)</span>`;
    } else {
      statusEl.innerHTML = `<span style="color:#FEF3C7;">⚠️ Margen por debajo de la meta</span>`;
    }
  }

  const fmt = (n) => `$${n.toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;

  if (document.getElementById("sum-cat-material")) {
    document.getElementById("sum-cat-material").textContent = `${fmt(costMaterial)} (Vta: ${fmt(saleMaterial)})`;
  }
  if (document.getElementById("sum-cat-conduit")) {
    document.getElementById("sum-cat-conduit").textContent = `${fmt(costConduit)} (Vta: ${fmt(saleConduit)})`;
  }
  if (document.getElementById("sum-cat-scs")) {
    document.getElementById("sum-cat-scs").textContent = `${fmt(costSCS)} (Vta: ${fmt(saleSCS)})`;
  }
  if (document.getElementById("sum-cat-viaticos")) {
    document.getElementById("sum-cat-viaticos").textContent = `${fmt(costViaticos)} (Vta: ${fmt(saleViaticos)})`;
  }

  if (document.getElementById("scs-total-cost")) document.getElementById("scs-total-cost").textContent = fmt(totalCost);
  if (document.getElementById("scs-subtotal-sale")) document.getElementById("scs-subtotal-sale").textContent = fmt(subtotalSale);
  if (document.getElementById("scs-profit")) document.getElementById("scs-profit").textContent = fmt(profit);
  if (document.getElementById("scs-iva")) document.getElementById("scs-iva").textContent = fmt(iva);
  if (document.getElementById("scs-total-with-iva")) document.getElementById("scs-total-with-iva").textContent = fmt(totalWithIva);
}

function toggleViaticosCard() {
  const body = document.getElementById("viaticos-body");
  const icon = document.getElementById("viaticos-toggle-icon");
  if (!body) return;
  if (body.style.display === "none") {
    body.style.display = "grid";
    if (icon) icon.textContent = "▼";
  } else {
    body.style.display = "none";
    if (icon) icon.textContent = "▶";
  }
}

// ---------------------------------------------------------------------------
// Exportación de Entregables Oficiales (Skills de Excel, Word y PPTX)
// ---------------------------------------------------------------------------
async function exportSCSProposal(fmt) {
  if (!scsState.designResult || scsState.currentBOM.length === 0) {
    await calculateRoutingAndBOM();
  }

  showToast(`Generando ${fmt.toUpperCase()} con plantilla oficial y macros MTnet...`);

  // Partidas adicionales de viáticos
  const hrsMtnet = parseFloat(document.getElementById("scs-hrs-mtnet")?.value || 0);
  const hrsCloud = parseFloat(document.getElementById("scs-hrs-cloud")?.value || 0);
  const fletes = parseFloat(document.getElementById("scs-fletes")?.value || 0);
  const viaticosSitio = parseFloat(document.getElementById("scs-viaticos")?.value || 0);

  const additionalItems = [];
  if (hrsMtnet > 0) {
    additionalItems.push({
      code: "MO-MT-01",
      vendor: "MTnet Services",
      description: `Horas de ingeniería e instalación certificada MTnet (${hrsMtnet} hrs)`,
      part_number: "SERV-ING-MT",
      qty: hrsMtnet,
      unit: "hora",
      cost_type: "Inst. Specialized",
      base_cost_usd: 52.0,
    });
  }
  if (hrsCloud > 0) {
    additionalItems.push({
      code: "MO-CL-01",
      vendor: "MTnet Services",
      description: `Horas de consultoría y project lead (${hrsCloud} hrs)`,
      part_number: "SERV-ING-LEAD",
      qty: hrsCloud,
      unit: "hora",
      cost_type: "Inst. Specialized",
      base_cost_usd: 78.0,
    });
  }
  if (fletes > 0) {
    additionalItems.push({
      code: "LOG-01",
      vendor: "MTnet Logistics",
      description: "Fletes terrestres, maniobras y traslado asegurado de materiales en sitio",
      part_number: "FLET-SCS",
      qty: 1,
      unit: "serv",
      cost_type: "Viáticos",
      base_cost_usd: fletes,
    });
  }
  if (viaticosSitio > 0) {
    additionalItems.push({
      code: "VIAT-01",
      vendor: "MTnet Logistics",
      description: "Gastos de viaje y viáticos de cuadrilla técnica (hospedaje, alimentos y traslados)",
      part_number: "VIAT-SCS",
      qty: 1,
      unit: "serv",
      cost_type: "Viáticos",
      base_cost_usd: viaticosSitio,
    });
  }

  scsState.metadata.additional_items = additionalItems;

  try {
    const payload = {
      scs_design: {
        ...scsState.designResult,
        bom_items: scsState.currentBOM,
      },
      metadata: scsState.metadata,
      supplier_quotes: scsState.supplierQuotes,
    };

    const resp = await fetch(`${API_BASE}/api/scs/generate/${fmt}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (resp.ok) {
      const blob = await resp.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const compSafe = (scsState.metadata.company || "Cliente").replace(/\s+/g, "_");
      a.download = `MTnet_Cableado_${compSafe}.${fmt === "bundle" ? "zip" : fmt === "excel" ? "xlsm" : fmt === "word" ? "docx" : "pptx"}`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
      showToast("¡Descarga completada con éxito!");
    } else {
      showToast("Error del servidor al generar entregable.");
    }
  } catch (err) {
    showToast("Error de conexión al exportar.");
  }
}

function handlePlanUpload(event) {
  const f = event.target.files[0];
  if (f) {
    const statusEl = document.getElementById("scs-file-status");
    if (statusEl) {
      statusEl.textContent = `✓ Archivo cargado: ${f.name} (${Math.round(f.size / 1024)} KB)`;
      statusEl.style.color = "#0057FE";
    }
    showToast(`Plano ${f.name} cargado. Pasa al Paso 2 para ver y ajustar el sembrado.`);
  }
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
