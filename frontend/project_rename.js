/**
 * Helper compartido para editar el nombre / referencia coloquial (alias) de proyectos guardados
 * desde el modal "Abrir Proyectos Guardados" en /datacenter, /cabling, /cctv y /dell-architect.
 */
(function () {
  "use strict";

  function _esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function _domSafeId(id) {
    return String(id || "").replace(/[^A-Za-z0-9_-]/g, "_");
  }

  function matchesSearch(p, query) {
    const q = String(query || "").trim().toLowerCase();
    if (!q) return true;
    const hay = [
      p.alias || "",
      p.quote_id || "",
      p.company || "",
      p.project || "",
      p.created_by || "",
      p.owner_email || "",
    ]
      .join(" ")
      .toLowerCase();
    return hay.includes(q);
  }

  function buildAliasBadgeHtml(p) {
    const alias = String((p && p.alias) || "").trim();
    if (!alias) return "";
    return `
      <div style="margin-bottom:4px;font-size:12.5px;font-weight:700;color:#0A1128;display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
        <span style="background:#FEF3C7;color:#92400E;border:1px solid #FCD34D;font-size:10.5px;font-weight:700;padding:1px 6px;border-radius:4px;">📌 Referencia</span>
        <span>${_esc(alias)}</span>
      </div>`;
  }

  function buildRenameButtonHtml(projectId) {
    const sid = _domSafeId(projectId);
    return `<button type="button" class="btn btn-secondary btn-xs" style="padding:6px 10px;background:#F8FAFC;color:#1E3A8A;border:1px solid #BFDBFE;border-radius:6px;font-weight:600;cursor:pointer;" onclick="window.MTnetProjects.toggleRename('${_esc(projectId)}', '${sid}', event)" title="Editar referencia coloquial / nombre del proyecto">✏️</button>`;
  }

  function buildRenameEditorHtml(p, onSavedCallbackName) {
    const pid = String((p && p.id) || "");
    const sid = _domSafeId(pid);
    const aliasVal = String((p && p.alias) || "");
    const titleVal = String((p && p.project) || "");
    const folioVal = String((p && p.quote_id) || "S/F");
    const cb = _esc(onSavedCallbackName || "");
    const pidEsc = _esc(pid);
    return `
      <div id="mt-rename-box-${sid}" style="display:none;margin-top:9px;padding:10px 12px;background:#F8FAFC;border:1px solid #93C5FD;border-radius:8px;width:100%;box-sizing:border-box;" onclick="event.stopPropagation()">
        <div style="display:grid;grid-template-columns:1.25fr 1fr;gap:8px;align-items:end;">
          <div>
            <label style="display:block;font-size:10.5px;font-weight:700;color:#1E3A8A;margin-bottom:3px;">📌 Referencia coloquial / Pistas manuales</label>
            <input type="text" id="mt-rename-alias-${sid}" value="${_esc(aliasVal)}" maxlength="200" placeholder="Ej. Nutanix 3 nodos sin respaldo · rev con Luis" style="width:100%;padding:6px 8px;border:1px solid #CBD5E1;border-radius:6px;font-size:12px;box-sizing:border-box;" onkeydown="if(event.key==='Enter'){event.preventDefault();window.MTnetProjects.submitRename('${pidEsc}','${sid}','${cb}');}else if(event.key==='Escape'){window.MTnetProjects.toggleRename('${pidEsc}','${sid}',event,false);}">
          </div>
          <div>
            <label style="display:block;font-size:10.5px;font-weight:700;color:#475569;margin-bottom:3px;">Título del proyecto (Opcional)</label>
            <input type="text" id="mt-rename-title-${sid}" value="${_esc(titleVal)}" maxlength="240" placeholder="Título del proyecto" style="width:100%;padding:6px 8px;border:1px solid #CBD5E1;border-radius:6px;font-size:12px;box-sizing:border-box;" onkeydown="if(event.key==='Enter'){event.preventDefault();window.MTnetProjects.submitRename('${pidEsc}','${sid}','${cb}');}else if(event.key==='Escape'){window.MTnetProjects.toggleRename('${pidEsc}','${sid}',event,false);}">
          </div>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:8px;flex-wrap:wrap;">
          <span id="mt-rename-status-${sid}" style="font-size:11px;color:#64748B;">Folio oficial (${_esc(folioVal)}) y precios/partidas no cambian.</span>
          <div style="display:flex;gap:6px;">
            <button type="button" onclick="window.MTnetProjects.toggleRename('${pidEsc}','${sid}',event,false)" style="padding:5px 10px;border:1px solid #CBD5E1;background:#FFFFFF;color:#475569;border-radius:6px;font-size:11.5px;font-weight:600;cursor:pointer;">Cancelar</button>
            <button type="button" id="mt-rename-save-${sid}" onclick="window.MTnetProjects.submitRename('${pidEsc}','${sid}','${cb}')" style="padding:5px 12px;border:none;background:#0057FE;color:#FFFFFF;border-radius:6px;font-size:11.5px;font-weight:700;cursor:pointer;">✓ Guardar nombre</button>
          </div>
        </div>
      </div>`;
  }

  function toggleRename(projectId, sidArg, event, forceOpen) {
    if (event) event.stopPropagation();
    const sid = sidArg || _domSafeId(projectId);
    const box = document.getElementById(`mt-rename-box-${sid}`);
    if (!box) return;
    const isHidden = box.style.display === "none" || !box.style.display;
    const open = typeof forceOpen === "boolean" ? forceOpen : isHidden;
    box.style.display = open ? "block" : "none";
    if (open) {
      const inp = document.getElementById(`mt-rename-alias-${sid}`);
      if (inp) {
        inp.focus();
        inp.select();
      }
    }
  }

  async function submitRename(projectId, sidArg, callbackName) {
    const sid = sidArg || _domSafeId(projectId);
    const aliasInp = document.getElementById(`mt-rename-alias-${sid}`);
    const titleInp = document.getElementById(`mt-rename-title-${sid}`);
    const saveBtn = document.getElementById(`mt-rename-save-${sid}`);
    const statusEl = document.getElementById(`mt-rename-status-${sid}`);
    const alias = aliasInp ? aliasInp.value.trim() : "";
    const project = titleInp ? titleInp.value.trim() : "";

    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.textContent = "Guardando...";
    }
    if (statusEl) {
      statusEl.style.color = "#475569";
      statusEl.textContent = "Actualizando referencia...";
    }
    try {
      const apiBase =
        typeof API_BASE !== "undefined" && API_BASE
          ? API_BASE
          : window.location.protocol.startsWith("http")
          ? ""
          : "http://127.0.0.1:8080";
      const resp = await fetch(`${apiBase}/api/projects/${encodeURIComponent(projectId)}/rename`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ alias, project }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        throw new Error(data.detail || `HTTP ${resp.status}`);
      }
      if (callbackName && typeof window[callbackName] === "function") {
        window[callbackName](projectId, data);
      }
    } catch (err) {
      if (statusEl) {
        statusEl.style.color = "#DC2626";
        statusEl.textContent = `❌ Error: ${err.message}`;
      }
      if (saveBtn) {
        saveBtn.disabled = false;
        saveBtn.textContent = "✓ Guardar nombre";
      }
    }
  }

  const MONTH_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L"];

  function extractClientPrefix(company) {
    const raw = String(company || "").trim().toUpperCase();
    if (!raw || raw === "CLIENTE" || raw === "SIN CLIENTE" || raw === "CLIENTE EMPRESARIAL") return "MT";
    const words = raw
      .replace(/[.,\-_/]/g, " ")
      .split(/\s+/)
      .filter(
        (w) =>
          w &&
          !["DE", "DEL", "LA", "EL", "LOS", "LAS", "Y", "E", "EN", "PARA", "POR", "SA", "CV", "SAPI", "RL", "S", "A", "C", "V"].includes(w)
      );
    if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
    if (words.length === 1 && words[0].length >= 2) return words[0].slice(0, 2).toUpperCase();
    if (words.length === 1 && words[0].length === 1) return (words[0] + "T").toUpperCase();
    return "MT";
  }

  function parseFolioRevision(currFolio) {
    const m = String(currFolio || "").trim().match(/-([A-Za-z])(\d{2})$/);
    if (m) return { major: m[1].toUpperCase(), minor: parseInt(m[2], 10) || 1 };
    return { major: "A", minor: 1 };
  }

  function calculateFolio(company, major = "A", minor = 1, date = new Date()) {
    const cli = extractClientPrefix(company);
    const mLetter = MONTH_LETTERS[date.getMonth()] || "A";
    const dayStr = String(date.getDate()).padStart(2, "0");
    const yrStr = String(date.getFullYear()).slice(-2);
    const majLetter = String(major || "A").toUpperCase()[0] || "A";
    const minStr = String(minor || 1).padStart(2, "0");
    return `${cli}${mLetter}${dayStr}${yrStr}-${majLetter}${minStr}`;
  }

  function bumpFolio(currFolio, company, kind = "minor", date = new Date()) {
    let { major, minor } = parseFolioRevision(currFolio);
    if (kind === "major") {
      const nextCode = major.charCodeAt(0) + 1;
      major = nextCode <= 90 ? String.fromCharCode(nextCode) : "Z";
      minor = 1;
    } else {
      minor += 1;
    }
    return { folio: calculateFolio(company, major, minor, date), major, minor };
  }

  function isAutoReplaceableFolio(currFolio, manualFlag = false) {
    if (manualFlag) return false;
    const cur = String(currFolio || "").trim();
    if (!cur) return true;
    return (
      /^SCJ/i.test(cur) ||
      /^CCTV-A01$/i.test(cur) ||
      /^DELL-A01$/i.test(cur) ||
      /^[A-Z]{2,4}[A-L]?\d{4,6}-[A-Z]\d{2}$/i.test(cur)
    );
  }

  function composeSaveName(quoteId, projectDesc) {
    const q = String(quoteId || "").trim();
    const p = String(projectDesc || "").trim();
    if (q && p) return `${q} - ${p}`;
    return q || p || "";
  }

  function isAutoSaveName(currVal, quoteId, projectDesc, manualFlag = false) {
    if (manualFlag) return false;
    const cur = String(currVal || "").trim();
    if (!cur) return true;
    const q = String(quoteId || "").trim();
    const composed = composeSaveName(quoteId, projectDesc);
    return cur === composed || (q && cur === q);
  }

  window.MTnetProjects = {
    matchesSearch,
    buildAliasBadgeHtml,
    buildRenameButtonHtml,
    buildRenameEditorHtml,
    toggleRename,
    submitRename,
    extractClientPrefix,
    parseFolioRevision,
    calculateFolio,
    bumpFolio,
    isAutoReplaceableFolio,
    composeSaveName,
    isAutoSaveName,
  };
})();
