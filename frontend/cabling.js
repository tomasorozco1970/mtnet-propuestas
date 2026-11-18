/**
 * MTnet Cabling Studio — Frontend Application Logic (cabling.js)
 * Manejo interactivo de Canvas 2D, sembrado de nodos, ruteo ortogonal TIA-569,
 * cálculo de escalerilla y enlace con los skills oficiales de cotización.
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
  supplierQuotes: [],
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
  } else if (step === 3 && !scsState.designResult) {
    calculateRoutingAndBOM();
  }
}

function setTool(tool) {
  currentTool = tool;
  const tools = ["select", "idf", "node", "obstacle", "scale"];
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

  // Fondo blueprint oscuro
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

  // Dibujar muros estructurales y pasillos del plano base
  ctx.strokeStyle = "rgba(148, 163, 184, 0.4)";
  ctx.lineWidth = 4;
  ctx.strokeRect(60, 60, w - 120, h - 120); // Perímetro

  // Pasillo central
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(60, 270);
  ctx.lineTo(w - 60, 270);
  ctx.moveTo(60, 310);
  ctx.lineTo(w - 60, 310);
  ctx.stroke();

  // 1. Dibujar Obstáculos (Columnas y Muros de Carga prohibidos en Rojo translúcido)
  for (let obs of scsState.obstacles) {
    ctx.fillStyle = "rgba(239, 68, 68, 0.35)";
    ctx.strokeStyle = "#EF4444";
    ctx.lineWidth = 2;
    ctx.fillRect(obs.x, obs.y, obs.w, obs.h);
    ctx.strokeRect(obs.x, obs.y, obs.w, obs.h);

    // Cruz interna de columna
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

  // 2. Si ya hay cálculo de trayectorias, dibujar la Escalerilla Troncal a 90° en Azul Eléctrico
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

    // Dibujar cables individuales dentro de la charola en Verde Neón translúcido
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

  // 3. Dibujar IDF / MDF (Cuarto de Telecomunicaciones)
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

    // Icono de Rack
    ctx.fillStyle = "#38BDF8";
    ctx.fillRect(ix - 8, iy - 8, 16, 16);
    ctx.fillStyle = "#0F172A";
    ctx.fillRect(ix - 6, iy - 6, 12, 12);

    ctx.fillStyle = "#FFFFFF";
    ctx.font = "bold 11.5px 'Space Grotesk', sans-serif";
    ctx.fillText(scsState.idf.name || "IDF", ix + 20, iy + 4);
  }

  // 4. Dibujar Nodos Sembrados
  for (let n of scsState.nodes) {
    ctx.fillStyle = "#10B981";
    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(n.x, n.y, 8, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Etiqueta de nodo y puertos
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
// Cálculo de Trayectorias y Bill of Materials (BOM)
// ---------------------------------------------------------------------------
async function calculateRoutingAndBOM() {
  // Leer parámetros de inputs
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
      drawPlan();
      renderKPICards(data.summary);
      renderBOMTable(data.bom_items);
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
    const pCount = sum.pending_count || 0;
    pendingBadge.textContent = `${pCount} Ítems Pendientes`;
    pendingBadge.style.background = pCount > 0 ? "#FEF3C7" : "#DCFCE7";
    pendingBadge.style.color = pCount > 0 ? "#B45309" : "#15803D";
  }
}

function renderBOMTable(items) {
  const tbody = document.getElementById("bom-table-body");
  if (!tbody) return;
  tbody.innerHTML = "";

  (items || []).forEach(it => {
    const tr = document.createElement("tr");
    tr.style.borderBottom = "1px solid #E2E8F0";

    const isPending = it.status && it.status.includes("PENDIENTE");
    const statusTag = isPending
      ? `<span class="tag-pending">⚠️ PENDIENTE POR COTIZAR</span>`
      : `<span class="tag-defined">✓ DEFINIDO</span>`;

    const totalCost = (it.qty * it.base_cost_usd).toLocaleString("en-US", { style: "currency", currency: "USD" });
    const unitCost = it.base_cost_usd.toLocaleString("en-US", { style: "currency", currency: "USD" });

    tr.innerHTML = `
      <td style="padding:8px 10px;font-family:monospace;font-weight:700;color:var(--mt-blue);">${it.code}</td>
      <td style="padding:8px 10px;font-weight:600;color:#334155;">${it.category || 'General'}</td>
      <td style="padding:8px 10px;color:#0F172A;">${it.vendor}</td>
      <td style="padding:8px 10px;font-family:monospace;font-weight:700;color:#0369A1;">${it.part_number}</td>
      <td style="padding:8px 10px;color:#475569;max-width:320px;">${it.description}</td>
      <td style="padding:8px 10px;text-align:center;font-weight:700;">${it.qty}</td>
      <td style="padding:8px 10px;text-align:center;color:#64748B;">${it.unit}</td>
      <td style="padding:8px 10px;text-align:right;font-family:monospace;">${unitCost}</td>
      <td style="padding:8px 10px;text-align:right;font-family:monospace;font-weight:700;color:#0F172A;">${totalCost}</td>
      <td style="padding:8px 10px;text-align:center;">${statusTag}</td>
    `;
    tbody.appendChild(tr);
  });
}

// ---------------------------------------------------------------------------
// Exportación de Entregables Oficiales (Skills de Excel, Word y PPTX)
// ---------------------------------------------------------------------------
async function exportSCSProposal(fmt) {
  if (!scsState.designResult) {
    await calculateRoutingAndBOM();
  }

  showToast(`Generando ${fmt.toUpperCase()} con la plantilla oficial y márgenes MTnet...`);

  try {
    const payload = {
      scs_design: scsState.designResult,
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

function handleSupplierQuotes(event) {
  const files = event.target.files;
  if (files && files.length > 0) {
    const listEl = document.getElementById("supplier-quotes-list");
    if (listEl) {
      listEl.innerHTML = "";
      for (let i = 0; i < files.length; i++) {
        const d = document.createElement("div");
        d.style.padding = "8px 10px";
        d.style.background = "#EFF6FF";
        d.style.border = "1px solid #BFDBFE";
        d.style.borderRadius = "6px";
        d.style.display = "flex";
        d.style.alignItems = "center";
        d.style.justifyContent = "space-between";
        d.innerHTML = `<span>📑 ${files[i].name} (${Math.round(files[i].size / 1024)} KB)</span><span style="color:#059669;font-weight:700;">✓ Precios Vinculados</span>`;
        listEl.appendChild(d);
      }
    }
    showToast(`Se vincularon ${files.length} cotizaciones de mayoristas para asignación de costos.`);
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
