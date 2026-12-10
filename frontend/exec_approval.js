/**
 * exec_approval.js
 * Resumen Ejecutivo Corto para Autorización de Dirección (Jefes)
 * Hoja Membretada MTnet + Marca de Agua CONFIDENCIAL · USO INTERNO
 * Lee el estado vivo del Resumen Financiero (J1:K11), contexto del proyecto y appState.
 */
(function () {
  function getVal(id, fallback = "") {
    const el = document.getElementById(id);
    if (!el) return fallback;
    if (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT") {
      return (el.value || "").trim() || fallback;
    }
    return (el.textContent || "").trim() || fallback;
  }

  function parseMoney(str) {
    if (typeof str === "number") return isFinite(str) ? str : 0;
    const cleaned = String(str || "0").replace(/[^0-9.\-]/g, "");
    const n = parseFloat(cleaned);
    return isFinite(n) ? n : 0;
  }

  function fmtMoney(num, curr) {
    const n = Number(num) || 0;
    const formatted = n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return curr === "MXN" ? `$${formatted} MXN` : `$${formatted} USD`;
  }

  function esc(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function extractProjectContext(state) {
    const candidates = [
      (state?.annexes?.exec_summary || "").trim(),
      (state?.annexes?.word_details?.subtitle || "").trim(),
      (state?.annexes?.word?.subtitle || "").trim(),
      getVal("anx-w-subtitle"),
      (state?.annexes?.word_details?.alcance_tecnico || "").trim(),
      (state?.annexes?.word?.alcance_tecnico || "").trim(),
      getVal("anx-w-alcance"),
      (state?.narrative?.alcance || "").trim(),
      getVal("narrative-alcance"),
      (state?.annexes?.word_details?.antecedentes || "").trim(),
      (state?.annexes?.word?.antecedentes || "").trim(),
      getVal("anx-w-antecedentes"),
      (state?.narrative?.antecedentes || "").trim(),
      getVal("narrative-antecedentes"),
    ].filter(Boolean);

    if (!candidates.length) return "";
    return candidates[0].replace(/\s+/g, " ").trim();
  }

  function collectFinancialSnapshot() {
    const state = (typeof appState !== "undefined" ? appState : window.appState) || {};
    const currEl = document.getElementById("badge-curr-summary") || document.getElementById("curr-badge");
    const currRaw = (currEl ? currEl.textContent : "") || state?.metadata?.currency || "USD";
    const curr = currRaw.toUpperCase().includes("MXN") ? "MXN" : "USD";

    const project = getVal("meta-project", state?.metadata?.project || "Proyecto sin nombre");
    const client = getVal("meta-company", state?.metadata?.company || "Cliente por definir");
    const folio = getVal("meta-quote-id", state?.metadata?.quote_id || "S/F");
    const scope = getVal("meta-scope", state?.metadata?.scope || "Suministro e implementación");
    const author = getVal("meta-author", state?.metadata?.author || "Equipo Comercial MTnet");
    const todayStr = new Date().toLocaleDateString("es-MX", { year: "numeric", month: "short", day: "2-digit" });

    const totalCost = parseMoney(getVal("sum-total-cost", "0"));
    const subtotalSale = parseMoney(getVal("sum-sale", "0"));
    const profit = parseMoney(getVal("sum-profit", "0"));
    const addExpenses = parseMoney(getVal("man-cat-add", "0"));
    const gpPct = parseMoney(getVal("sum-gp-pct", "0"));

    const categories = [
      { label: "Materiales / Equipos", color: "#0057FE", val: parseMoney(getVal("sum-mat", "0")) },
      { label: "MT Service (Ing.)", color: "#0284C7", val: parseMoney(getVal("man-cat-serv", "0")) },
      { label: "Inst. Especializada", color: "#7C3AED", val: parseMoney(getVal("man-cat-spec", "0")) },
      { label: "Inst. Conduit / Obra", color: "#D97706", val: parseMoney(getVal("man-cat-cond", "0")) },
      { label: "Inst. SCS (Cableado)", color: "#0D9488", val: parseMoney(getVal("man-cat-scs", "0")) },
      { label: "Viáticos (Travel)", color: "#EC4899", val: parseMoney(getVal("man-cat-trav", "0")) },
      { label: "Gastos Adicionales", color: "#64748B", val: parseMoney(getVal("man-cat-add", "0")) },
    ];

    const items = Array.isArray(state?.items) ? state.items : [];
    const activeItems = items.filter((it) => (Number(it.qty) || 0) > 0);
    const contextText = extractProjectContext(state);

    return {
      curr,
      project,
      client,
      folio,
      scope,
      author,
      todayStr,
      totalCost,
      subtotalSale,
      profit,
      addExpenses,
      gpPct,
      categories,
      itemCount: activeItems.length,
      items: activeItems,
      contextText,
    };
  }

  function buildDonutSvg(gpPct) {
    const pct = Math.max(0, Math.min(100, gpPct));
    const r = 42;
    const c = 2 * Math.PI * r;
    const profitDash = (pct / 100) * c;
    const costDash = c - profitDash;
    const gpColor = pct >= 20 ? "#059669" : pct >= 14 ? "#D97706" : "#DC2626";

    return `
      <svg viewBox="0 0 120 120" width="124" height="124" style="display:block;flex-shrink:0;">
        <circle cx="60" cy="60" r="${r}" fill="none" stroke="#E2E8F0" stroke-width="14" />
        <circle cx="60" cy="60" r="${r}" fill="none" stroke="#1E3A8A" stroke-width="14"
          stroke-dasharray="${costDash.toFixed(2)} ${c.toFixed(2)}"
          transform="rotate(-90 60 60)" />
        <circle cx="60" cy="60" r="${r}" fill="none" stroke="${gpColor}" stroke-width="14"
          stroke-dasharray="${profitDash.toFixed(2)} ${c.toFixed(2)}"
          stroke-dashoffset="${(-costDash).toFixed(2)}"
          transform="rotate(-90 60 60)" />
        <text x="60" y="56" text-anchor="middle" font-size="16" font-weight="800" fill="${gpColor}">${pct.toFixed(1)}%</text>
        <text x="60" y="71" text-anchor="middle" font-size="8.5" font-weight="700" fill="#475569">GP GLOBAL</text>
      </svg>
    `;
  }

  function buildCategoryBarsHtml(categories, totalCost, curr) {
    const nonZero = categories.filter((c) => c.val > 0).sort((a, b) => b.val - a.val);
    if (nonZero.length === 0) {
      return `<div style="font-size:12px;color:#64748B;padding:8px 0;">Sin costos registrados todavía.</div>`;
    }
    const denom = totalCost > 0 ? totalCost : nonZero.reduce((s, c) => s + c.val, 0) || 1;
    return nonZero
      .map((c) => {
        const share = Math.min(100, (c.val / denom) * 100);
        return `
          <div style="margin-bottom:7px;">
            <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:2px;">
              <span style="font-weight:600;color:#1E293B;">${esc(c.label)}</span>
              <span style="font-weight:700;color:#0F172A;">${fmtMoney(c.val, curr)} <span style="color:#64748B;font-weight:500;">(${share.toFixed(1)}%)</span></span>
            </div>
            <div style="height:8px;background:#E2E8F0;border-radius:999px;overflow:hidden;">
              <div style="height:100%;width:${share.toFixed(1)}%;background:${c.color};border-radius:999px;"></div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function syncDescPrint() {
    const ta = document.getElementById("ea-desc");
    const pr = document.getElementById("ea-desc-print");
    if (ta) {
      ta.style.height = "auto";
      ta.style.height = Math.max(54, ta.scrollHeight) + "px";
    }
    if (ta && pr) pr.textContent = ta.value;
  }

  function ensureModalExists() {
    if (document.getElementById("exec-approval-modal")) return;

    const style = document.createElement("style");
    style.id = "exec-approval-styles";
    style.textContent = `
      #exec-approval-modal {
        display: none;
        position: fixed;
        inset: 0;
        z-index: 9999;
        background: rgba(10, 17, 40, 0.68);
        backdrop-filter: blur(4px);
        align-items: center;
        justify-content: center;
        padding: 16px;
      }
      #exec-approval-modal.open { display: flex; }
      #exec-approval-card {
        position: relative;
        background: #FFFFFF;
        width: 100%;
        max-width: 800px;
        max-height: 92vh;
        overflow-y: auto;
        border-radius: 14px;
        box-shadow: 0 24px 60px rgba(10, 17, 40, 0.35);
        border: 1px solid #CBD5E1;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        color: #0F172A;
      }
      .ea-watermark {
        position: absolute;
        inset: 0;
        pointer-events: none;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        z-index: 5;
      }
      .ea-watermark span {
        transform: rotate(-28deg);
        font-size: 36px;
        font-weight: 900;
        letter-spacing: 3px;
        color: rgba(220, 38, 38, 0.11);
        border: 4px solid rgba(220, 38, 38, 0.13);
        padding: 10px 26px;
        border-radius: 12px;
        text-transform: uppercase;
        white-space: nowrap;
        user-select: none;
      }
      #ea-desc-print {
        display: none;
        font-size: 12.5px;
        line-height: 1.48;
        color: #1E293B;
        white-space: pre-wrap;
        background: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 7px;
        padding: 8px 10px;
      }
      @media print {
        body > *:not(#exec-approval-modal) { display: none !important; }
        #exec-approval-modal {
          position: static !important;
          display: block !important;
          background: none !important;
          padding: 0 !important;
        }
        #exec-approval-card {
          box-shadow: none !important;
          border: 1px solid #CBD5E1 !important;
          max-height: none !important;
          max-width: 100% !important;
          -webkit-print-color-adjust: exact;
          print-color-adjust: exact;
        }
        #ea-desc { display: none !important; }
        #ea-desc-print { display: block !important; }
        .exec-no-print { display: none !important; }
      }
    `;
    document.head.appendChild(style);

    const modal = document.createElement("div");
    modal.id = "exec-approval-modal";
    modal.innerHTML = `
      <div id="exec-approval-card">
        <div class="ea-watermark"><span>CONFIDENCIAL · USO INTERNO</span></div>

        <!-- Cintillo rojo de confidencialidad -->
        <div style="background:#991B1B;color:#FEE2E2;padding:5px 20px;font-size:10.5px;font-weight:800;letter-spacing:0.9px;text-transform:uppercase;display:flex;justify-content:space-between;align-items:center;">
          <span>🔒 CONFIDENCIAL · USO INTERNO EXCLUSIVO (NO ENTREGAR AL CLIENTE)</span>
          <span>RESUMEN EJECUTIVO · MTnet</span>
        </div>

        <!-- Encabezado oficial Hoja Membretada Word MTnet -->
        <div style="background:#FFFFFF;padding:18px 28px 12px;border-bottom:2px solid #0057FE;display:flex;justify-content:space-between;align-items:center;">
          <div style="display:flex;align-items:center;gap:10px;">
            <span style="font-family:'Space Grotesk',sans-serif;font-weight:700;font-size:24px;color:#0057FE;">MTnet ≈</span>
          </div>
          <div style="text-align:right;font-size:9.5px;color:#475569;font-weight:600;line-height:1.45;">
            <div>MTNET.COM.MX</div>
            <div>INFO@MTNET.COM.MX</div>
            <div style="color:#0A1128;margin-top:2px;"><span id="ea-date">—</span> · <span id="ea-folio" style="color:#0057FE;font-weight:800;">—</span></div>
          </div>
        </div>

        <!-- Título estilo Hoja Membretada Word + GP Global -->
        <div id="exec-approval-header" style="background:#FFFFFF;padding:14px 28px 8px;display:flex;justify-content:space-between;align-items:center;gap:14px;">
          <div>
            <h2 id="ea-project-title" style="margin:0 0 3px;font-family:'Helvetica Neue',sans-serif;font-size:19px;font-weight:500;color:#162139;line-height:1.25;">—</h2>
            <div id="ea-meta-line" style="font-size:11.5px;color:#0057FE;font-weight:600;">—</div>
          </div>
          <div style="display:flex;align-items:center;gap:10px;flex-shrink:0;">
            <div id="ea-gp-badge" style="background:#059669;color:#FFF;padding:8px 14px;border-radius:10px;text-align:center;min-width:96px;box-shadow:0 4px 12px rgba(0,0,0,0.14);">
              <div style="font-size:9.5px;text-transform:uppercase;opacity:0.9;font-weight:700;">GP Global</div>
              <div id="ea-gp-val" style="font-size:20px;font-weight:800;line-height:1.1;">0.0%</div>
            </div>
            <button type="button" class="exec-no-print" onclick="closeExecApprovalModal()" style="background:#F1F5F9;border:1px solid #CBD5E1;color:#334155;width:30px;height:30px;border-radius:8px;cursor:pointer;font-size:15px;font-weight:700;">✕</button>
          </div>
        </div>

        <div style="padding:10px 28px 18px;display:flex;flex-direction:column;gap:13px;">
          <!-- KPIs -->
          <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;">
            <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:10px 12px;">
              <div style="font-size:10.5px;color:#64748B;font-weight:700;">COSTO TOTAL</div>
              <div id="ea-cost" style="font-size:15.5px;font-weight:800;color:#1E3A8A;margin-top:2px;">$0.00</div>
            </div>
            <div style="background:#EFF6FF;border:1px solid #BFDBFE;border-radius:10px;padding:10px 12px;">
              <div style="font-size:10.5px;color:#1D4ED8;font-weight:700;">SUBTOTAL VENTA</div>
              <div id="ea-sale" style="font-size:15.5px;font-weight:800;color:#0F172A;margin-top:2px;">$0.00</div>
            </div>
            <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:10px;padding:10px 12px;">
              <div style="font-size:10.5px;color:#047857;font-weight:700;">UTILIDAD BRUTA</div>
              <div id="ea-profit" style="font-size:15.5px;font-weight:800;color:#065F46;margin-top:2px;">$0.00</div>
            </div>
            <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:10px 12px;">
              <div style="font-size:10.5px;color:#64748B;font-weight:700;">GASTOS ADICIONALES</div>
              <div id="ea-add-exp" style="font-size:15.5px;font-weight:800;color:#334155;margin-top:2px;">$0.00</div>
            </div>
          </div>

          <!-- Descripción Ejecutiva corta (lee contexto del proyecto + impresión completa) -->
          <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:10px 12px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px;">
              <span style="font-size:11.5px;font-weight:700;color:#0F172A;">📝 Descripción Ejecutiva del Proyecto (editable)</span>
              <span id="ea-items-count" style="font-size:11px;font-weight:600;color:#475569;">0 partidas</span>
            </div>
            <textarea id="ea-desc" rows="2" style="width:100%;box-sizing:border-box;border:1px solid #CBD5E1;border-radius:7px;padding:7px 9px;font-size:12.5px;line-height:1.45;color:#1E293B;resize:vertical;overflow:hidden;font-family:inherit;background:#FFF;"></textarea>
            <div id="ea-desc-print"></div>
          </div>

          <!-- Parte Gráfica -->
          <div style="display:grid;grid-template-columns:1.35fr 1fr;gap:12px;">
            <div style="border:1px solid #E2E8F0;border-radius:10px;padding:12px 14px;background:#FFF;">
              <div style="font-size:12px;font-weight:700;color:#0F172A;margin-bottom:8px;">📊 Distribución de Costos y Gastos</div>
              <div id="ea-cat-bars"></div>
            </div>
            <div style="border:1px solid #E2E8F0;border-radius:10px;padding:12px 14px;background:#FFF;display:flex;flex-direction:column;justify-content:space-between;">
              <div style="font-size:12px;font-weight:700;color:#0F172A;margin-bottom:6px;">🎯 Estructura Venta = Costo + Utilidad</div>
              <div style="display:flex;align-items:center;gap:12px;">
                <div id="ea-donut-wrap"></div>
                <div style="font-size:11.5px;display:flex;flex-direction:column;gap:6px;flex:1;">
                  <div><span style="display:inline-block;width:9px;height:9px;border-radius:2px;background:#1E3A8A;margin-right:5px;"></span><strong>Costo:</strong> <span id="ea-legend-cost">—</span></div>
                  <div><span style="display:inline-block;width:9px;height:9px;border-radius:2px;background:#059669;margin-right:5px;"></span><strong>Utilidad:</strong> <span id="ea-legend-profit">—</span></div>
                  <div style="font-size:10.5px;color:#64748B;border-top:1px dashed #CBD5E1;padding-top:4px;" id="ea-margin-note">—</div>
                </div>
              </div>
            </div>
          </div>

          <!-- Pie membretado oficial Word -->
          <div style="margin-top:6px;padding-top:10px;border-top:1px solid #CBD5E1;display:flex;justify-content:space-between;font-size:10px;font-weight:700;color:#64748B;letter-spacing:0.8px;">
            <span>GUADALAJARA</span>
            <span>CIUDAD JUÁREZ</span>
            <span>CHIHUAHUA</span>
            <span>CIUDAD DE MÉXICO</span>
            <span style="color:#B91C1C;">CONFIDENCIAL · USO INTERNO</span>
          </div>

          <!-- Botones de acción -->
          <div class="exec-no-print" style="display:flex;justify-content:space-between;align-items:center;gap:10px;border-top:1px solid #E2E8F0;padding-top:10px;">
            <span id="ea-copy-status" style="font-size:12px;font-weight:600;color:#059669;"></span>
            <div style="display:flex;gap:8px;">
              <button type="button" onclick="copyExecApprovalText()" style="background:#0057FE;color:#FFF;border:none;border-radius:8px;padding:8px 14px;font-size:12.5px;font-weight:700;cursor:pointer;">📋 Copiar Resumen (WhatsApp / Correo)</button>
              <button type="button" onclick="window.print()" style="background:#0A1128;color:#FFF;border:none;border-radius:8px;padding:8px 14px;font-size:12.5px;font-weight:700;cursor:pointer;">🖨️ Imprimir / PDF</button>
              <button type="button" onclick="closeExecApprovalModal()" style="background:#F1F5F9;color:#334155;border:1px solid #CBD5E1;border-radius:8px;padding:8px 12px;font-size:12.5px;font-weight:600;cursor:pointer;">Cerrar</button>
            </div>
          </div>
        </div>
      </div>
    `;
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeExecApprovalModal();
    });
    document.body.appendChild(modal);
    const descEl = document.getElementById("ea-desc");
    if (descEl) descEl.addEventListener("input", syncDescPrint);
  }

  window.openExecApprovalModal = function () {
    ensureModalExists();
    const s = collectFinancialSnapshot();
    const gpColor = s.gpPct >= 20 ? "#059669" : s.gpPct >= 14 ? "#D97706" : "#DC2626";
    const gpLabel = s.gpPct >= 20 ? "Margen saludable (≥ 20%)" : s.gpPct >= 14 ? "Margen moderado (revisar)" : "Margen bajo (< 14%)";

    document.getElementById("ea-date").textContent = s.todayStr;
    document.getElementById("ea-folio").textContent = s.folio;
    document.getElementById("ea-project-title").textContent = `${s.client} – ${s.project}`;
    document.getElementById("ea-meta-line").textContent = `ALCANCE: ${s.scope.toUpperCase()} · EJECUTIVO: ${s.author.toUpperCase()}`;
    document.getElementById("ea-gp-badge").style.background = gpColor;
    document.getElementById("ea-gp-val").textContent = `${s.gpPct.toFixed(1)}%`;

    document.getElementById("ea-cost").textContent = fmtMoney(s.totalCost, s.curr);
    document.getElementById("ea-sale").textContent = fmtMoney(s.subtotalSale, s.curr);
    document.getElementById("ea-profit").textContent = fmtMoney(s.profit, s.curr);
    document.getElementById("ea-add-exp").textContent = fmtMoney(s.addExpenses, s.curr);
    document.getElementById("ea-items-count").textContent = `${s.itemCount} partida(s) en BOM`;

    const aiExecSummary = (
      (typeof appState !== "undefined" ? appState?.annexes?.exec_summary : window.appState?.annexes?.exec_summary) || ""
    ).trim();

    let descText = aiExecSummary
      ? aiExecSummary
      : `${s.project} para ${s.client} (${s.scope}, ${s.itemCount} partida(s) en BOM). ` +
        `Venta neta de ${fmtMoney(s.subtotalSale, s.curr)} sobre un costo total de ${fmtMoney(s.totalCost, s.curr)}, generando utilidad bruta de ${fmtMoney(s.profit, s.curr)} (GP Global ${s.gpPct.toFixed(1)}%).` +
        (s.contextText ? `\n\n${s.contextText}` : "");

    document.getElementById("ea-desc").value = descText;
    document.getElementById("exec-approval-modal").classList.add("open");
    syncDescPrint();

    document.getElementById("ea-cat-bars").innerHTML = buildCategoryBarsHtml(s.categories, s.totalCost, s.curr);
    document.getElementById("ea-donut-wrap").innerHTML = buildDonutSvg(s.gpPct);

    const costShare = s.subtotalSale > 0 ? (s.totalCost / s.subtotalSale) * 100 : 0;
    document.getElementById("ea-legend-cost").textContent = `${costShare.toFixed(1)}%`;
    document.getElementById("ea-legend-profit").textContent = `${s.gpPct.toFixed(1)}%`;
    document.getElementById("ea-margin-note").textContent = gpLabel;
    document.getElementById("ea-copy-status").textContent = "";
  };

  window.closeExecApprovalModal = function () {
    const m = document.getElementById("exec-approval-modal");
    if (m) m.classList.remove("open");
  };

  window.copyExecApprovalText = function () {
    const s = collectFinancialSnapshot();
    const desc = (document.getElementById("ea-desc")?.value || "").trim();
    const nonZero = s.categories.filter((c) => c.val > 0);
    const breakdown = nonZero.map((c) => `  • ${c.label}: ${fmtMoney(c.val, s.curr)}`).join("\n");

    const text = [
      `*RESUMEN EJECUTIVO INTERNO — MTnet (CONFIDENCIAL)*`,
      `*Proyecto:* ${s.project}`,
      `*Cliente:* ${s.client} | *Folio:* ${s.folio} | *Fecha:* ${s.todayStr}`,
      `*GP Global:* ${s.gpPct.toFixed(1)}% | *Utilidad Bruta:* ${fmtMoney(s.profit, s.curr)}`,
      ``,
      `*Resumen Financiero (${s.curr}):*`,
      `• Costo Total: ${fmtMoney(s.totalCost, s.curr)}`,
      `• Subtotal Venta: ${fmtMoney(s.subtotalSale, s.curr)}`,
      `• Utilidad Bruta: ${fmtMoney(s.profit, s.curr)}`,
      `• Gastos Adicionales: ${fmtMoney(s.addExpenses, s.curr)}`,
      breakdown ? `\n*Desglose de Costos:*\n${breakdown}` : "",
      desc ? `\n*Descripción:* ${desc}` : "",
    ]
      .filter((l) => l !== "")
      .join("\n");

    navigator.clipboard
      .writeText(text)
      .then(() => {
        const st = document.getElementById("ea-copy-status");
        if (st) st.textContent = "✅ Resumen copiado al portapapeles";
      })
      .catch(() => {
        const st = document.getElementById("ea-copy-status");
        if (st) st.textContent = "⚠️ No se pudo copiar automático; usa Imprimir/PDF";
      });
  };
})();
