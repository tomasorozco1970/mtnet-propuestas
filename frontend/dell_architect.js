/**
 * MTnet Dell Enterprise Solutions Architect — Frontend Multiagente (dell_architect.js)
 */

const API_BASE = window.location.protocol.startsWith("http")
  ? ""
  : "http://127.0.0.1:8080";

const dellState = {
  projectId: null,
  alias: "",
  manualAlias: false,
  manualFolio: false,
  workloadSource: null,
  lastDesign: null,
  bomItems: [],
  disaggregatedBom: [],
  infrastructureBreakdown: null,
  oscGuide: null,
  oscChecked: {},
  lastAuditResult: null,
  activeBomMode: "grouped", // "grouped" | "disaggregated"
  disaggFilter: "ALL",
  calculatedProposal: null,
  diagramBase64: null,
  pendingRefinement: null,
  approvedOverrides: {},
  undoStack: [],
};

let dellSpeechRec = null;
let dellIsRecording = false;

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function goToDellStep(step) {
  for (let i = 1; i <= 3; i++) {
    const sec = document.getElementById(`dell-step-${i}`);
    const btn = document.getElementById(`dell-step-btn-${i}`);
    if (sec) sec.style.display = i === step ? "block" : "none";
    if (btn) btn.classList.toggle("active", i === step);
  }
  if (step === 3) {
    buildDellHandoffContext();
    renderFormalDellDiagram();
    recalculateDellProposal();
  }
}

function _appendDellLog(text, color = "#E2E8F0") {
  const term = document.getElementById("dell-agent-terminal");
  if (!term) return;
  const line = document.createElement("div");
  line.style.color = color;
  line.textContent = `[${new Date().toLocaleTimeString()}] ${text}`;
  term.appendChild(line);
  term.scrollTop = term.scrollHeight;
}

function _applyDellCard(elId, status, text) {
  const card = document.getElementById(elId);
  if (!card) return;
  const palette = {
    APPROVED: { bg: "#ECFDF5", border: "#6EE7B7", fg: "#065F46" },
    WARNING: { bg: "#FFFBEB", border: "#FCD34D", fg: "#92400E" },
    REJECTED: { bg: "#FEF2F2", border: "#FCA5A5", fg: "#991B1B" },
  };
  const c = palette[status] || { bg: "#F8FAFC", border: "#CBD5E1", fg: "#334155" };
  card.style.background = c.bg;
  card.style.borderColor = c.border;
  const msg = card.querySelector(".agent-msg");
  if (msg) {
    msg.style.color = c.fg;
    msg.textContent = text;
  }
}

function _isImageUploadFile(file) {
  if (!file) return false;
  if (file.type && file.type.startsWith("image/")) return true;
  return /\.(png|jpe?g|webp|gif|bmp|tiff?)$/i.test(file.name || "");
}

function _isPdfUploadFile(file) {
  if (!file) return false;
  if (file.type && file.type.toLowerCase() === "application/pdf") return true;
  return /\.pdf$/i.test(file.name || "");
}

function onDellWorkloadFileSelected() {
  const input = document.getElementById("dell-workload-file");
  const file = input?.files?.[0];
  const imgWrap = document.getElementById("dell-workload-img-wrap");
  const imgPrev = document.getElementById("dell-workload-img-preview");
  const analysisBox = document.getElementById("dell-image-analysis-box");
  const resBox = document.getElementById("dell-research-agents-box");
  if (resBox) resBox.style.display = "none";
  if (!file) {
    if (imgWrap) imgWrap.style.display = "none";
    return;
  }
  const isImg = _isImageUploadFile(file);
  const isPdf = _isPdfUploadFile(file);
  if (imgPrev) {
    if (isImg) {
      try {
        if (imgPrev.dataset.objUrl) URL.revokeObjectURL(imgPrev.dataset.objUrl);
        const url = URL.createObjectURL(file);
        imgPrev.src = url;
        imgPrev.dataset.objUrl = url;
        imgPrev.style.display = "block";
      } catch (_) {}
    } else {
      imgPrev.style.display = "none";
    }
  }
  if (analysisBox) {
    const kindLbl = isImg ? "Imagen" : (isPdf ? "Documento PDF" : "Layout / Excel");
    analysisBox.innerHTML = `${kindLbl} <strong>${escapeHtml(file.name)}</strong> listo para investigación multi-agente. Haz clic en <strong>📥 Investigar con Agentes IA</strong> (cualquier nota en el recuadro superior se enviará como contexto).`;
  }
  if (imgWrap) imgWrap.style.display = "flex";
}

function _normalizeSelectAlias(id, rawVal) {
  const v = String(rawVal ?? "").trim();
  if (!v) return "";
  const low = v.toLowerCase();
  if (id === "pref-arch-type") {
    const m = {
      single: "single_server", standalone: "single_server", edge: "single_server",
      hci: "cluster_local", vsan: "cluster_local", sds: "cluster_local", local_cluster: "cluster_local", "3_nodes": "cluster_local", "3nodos": "cluster_local",
      pcie: "ai_pcie", l4: "ai_pcie", l40s: "ai_pcie", inference: "ai_pcie",
      gpu: "ai_gpu",
    };
    return m[low] || v;
  }
  if (id === "pref-storage-fam") {
    const m = { local: "local_das", internal: "local_das", das: "local_das", san: "powerstore", nas: "powerscale" };
    return m[low] || v;
  }
  if (id === "pref-redundancy") {
    const m = { "1": "N", "1n": "N", none: "N", single: "N", n: "N", ha: "N+1" };
    return m[low] || v.toUpperCase();
  }
  if (id === "pref-licensing") {
    const m = { ubuntu: "canonical_ubuntu", linux: "canonical_ubuntu", canonical: "canonical_ubuntu", windows: "windows_datacenter", rhel: "redhat_rhel", vmware: "vmware_vcf", nutanix: "nutanix_nci", byol: "none" };
    return m[low] || v;
  }
  return v;
}

function _syncPreferencesToUi(p) {
  if (!p || typeof p !== "object") return;
  const _setVal = (id, val) => {
    if (val === null || val === undefined || val === "") return;
    const el = document.getElementById(id);
    if (!el) return;
    if (el.tagName === "SELECT") {
      const candidate = _normalizeSelectAlias(id, val);
      const hasMatch = Array.from(el.options || []).some((opt) => String(opt.value) === String(candidate));
      if (!hasMatch) return;
      el.value = candidate;
    } else {
      el.value = val;
    }
    _pulseUpdatedField(el);
  };
  const _setChk = (id, val) => {
    if (typeof val !== "boolean") return;
    const el = document.getElementById(id);
    if (el) el.checked = val;
  };

  _setVal("pref-arch-type", p.architecture_type);
  _setVal("pref-storage-fam", p.storage_family);
  _setVal("pref-redundancy", p.redundancy);
  _setVal("pref-backup-days", p.backup_retention_days);
  if (p.support_years !== null && p.support_years !== undefined && p.support_years !== "") {
    _setVal("pref-support-years", String(p.support_years));
  }
  _setVal("pref-licensing", p.licensing_type);
  _setChk("pref-include-dap", Boolean(p.include_dell_private_cloud));
  if (Array.isArray(p.guest_licensing)) {
    const guestSet = new Set(p.guest_licensing.map((x) => String(x || "").toLowerCase()));
    document.querySelectorAll(".pref-guest-lic").forEach((chk) => {
      chk.checked = guestSet.has(String(chk.value || "").toLowerCase());
    });
  }
  if (p.growth_pct !== null && p.growth_pct !== undefined && p.growth_pct !== "") {
    _setVal("pref-growth-pct", p.growth_pct);
  }
  _setVal("pref-growth-basis", p.growth_basis);
  if (p.client_uplinks_qty !== null && p.client_uplinks_qty !== undefined && p.client_uplinks_qty !== "") {
    _setVal("pref-client-uplinks", p.client_uplinks_qty);
  }
  _setChk("pref-include-backup", p.include_backup);
  _setChk("pref-include-tor", p.include_tor);
}

function _applyDeducedFields(d) {
  if (!d || typeof d !== "object") return;
  const w = d.workload || {};
  const p = d.preferences || {};

  const _setVal = (id, val) => {
    if (val === null || val === undefined || val === "") return;
    const el = document.getElementById(id);
    if (!el) return;
    el.value = val;
    _pulseUpdatedField(el);
  };

  _setVal("dell-company", d.company);
  _setVal("dell-project", d.project);
  _setVal("dell-delivery", d.delivery_weeks);
  _setVal("dell-currency", d.currency);
  if (d.company && !dellState.manualFolio) autoCalculateDellQuoteId(false);
  else autoComposeDellSaveName(false);
  _setVal("wl-vms", w.vm_count);
  _setVal("wl-vcpus", w.vcpus);
  _setVal("wl-ram", w.ram_gb);
  _setVal("wl-used-tb", w.storage_used_tb);
  _setVal("wl-prov-tb", w.storage_provisioned_tb);
  _setVal("wl-iops", w.estimated_iops);
  _setVal("wl-gpus", w.ai_gpus);
  _setVal("wl-existing-hosts", w.existing_hosts);

  _syncPreferencesToUi({
    ...p,
    guest_licensing: Array.isArray(p.guest_licensing) ? p.guest_licensing : [],
    include_dell_private_cloud: Boolean(p.include_dell_private_cloud),
  });
}

async function uploadWorkloadFile() {
  const input = document.getElementById("dell-workload-file");
  const statusEl = document.getElementById("dell-workload-status");
  const file = input?.files?.[0];
  if (!file) {
    alert("Selecciona primero un archivo Excel (RVTools / LiveOptics / Layout), PDF o Imagen (PNG/JPG/WEBP).");
    return;
  }
  const isImage = _isImageUploadFile(file);
  const isPdf = _isPdfUploadFile(file);
  const fd = new FormData();
  fd.append("file", file);
  const narEl = document.getElementById("dell-narrative-input");
  const existingNar = (narEl?.value || "").trim();
  if (existingNar) {
    fd.append("extra_context", existingNar);
  }
  if (statusEl) {
    statusEl.style.color = "#0369A1";
    statusEl.textContent = isImage
      ? "⏳ Ejecutando investigación multi-agente sobre la imagen (cargas, ciclo de vida y right-sizing)..."
      : (isPdf
        ? "⏳ Analizando PDF (texto + páginas visuales) con consorcio multi-agente en paralelo..."
        : "⏳ Analizando layout/RVTools con investigación multi-agente en paralelo...");
  }
  try {
    const resp = await fetch(`${API_BASE}/api/dell/parse-workload`, { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo leer el archivo");
    const m = data.metrics || {};
    dellState.workloadSource = m;
    if (m.vm_count) document.getElementById("wl-vms").value = m.vm_count;
    if (m.vcpus) document.getElementById("wl-vcpus").value = m.vcpus;
    if (m.ram_gb) document.getElementById("wl-ram").value = m.ram_gb;
    if (m.storage_used_tb) document.getElementById("wl-used-tb").value = m.storage_used_tb;
    if (m.storage_provisioned_tb) document.getElementById("wl-prov-tb").value = m.storage_provisioned_tb;
    if (m.estimated_iops) document.getElementById("wl-iops").value = m.estimated_iops;
    if (document.getElementById("wl-peak-cpu")) document.getElementById("wl-peak-cpu").value = m.peak_cpu_pct || 0;
    if (document.getElementById("wl-peak-ram")) document.getElementById("wl-peak-ram").value = m.peak_ram_pct || 0;
    if (document.getElementById("wl-existing-hosts")) document.getElementById("wl-existing-hosts").value = m.existing_hosts || 0;
    if (document.getElementById("wl-gpus") && m.ai_gpus !== undefined) document.getElementById("wl-gpus").value = m.ai_gpus || 0;

    if (data.deduced) {
      _applyDeducedFields(data.deduced);
      const cleanNar = String(data.deduced.clean_narrative || "").trim();
      if (narEl && cleanNar) {
        narEl.value = existingNar && !existingNar.includes("[Análisis de Archivo") && !existingNar.includes("[Análisis de Imagen")
          ? `${existingNar}\n\n[Análisis de Archivo - ${file.name}]: ${cleanNar}`
          : cleanNar;
        _pulseUpdatedField(narEl);
      }
    }

    const imgWrap = document.getElementById("dell-workload-img-wrap");
    const imgPrev = document.getElementById("dell-workload-img-preview");
    const analysisBox = document.getElementById("dell-image-analysis-box");
    const ia = data.image_analysis;
    if (ia && (ia.summary || (ia.detected_equipment && ia.detected_equipment.length))) {
      if (imgPrev) imgPrev.style.display = isImage ? "block" : "none";
      if (imgWrap) imgWrap.style.display = "flex";
      if (analysisBox) {
        const eqList = Array.isArray(ia.detected_equipment) ? ia.detected_equipment : [];
        const eqHtml = eqList.slice(0, 6).map((eq) => {
          const obsBadge = eq.is_obsolete_or_eol
            ? `<span style="background:#FEE2E2;color:#991B1B;padding:1px 6px;border-radius:4px;font-weight:700;font-size:10.5px;">⚠ OBSOLETO / LEGADO</span>`
            : `<span style="background:#DCFCE7;color:#166534;padding:1px 6px;border-radius:4px;font-weight:700;font-size:10.5px;">✓ Vigente</span>`;
          const repl = eq.recommended_dell_replacement
            ? ` <span style="color:#0369A1;font-weight:700;">→ Recomendado: ${escapeHtml(eq.recommended_dell_replacement)}</span>`
            : "";
          return `<div style="margin-top:4px;padding:4px 6px;background:#F8FAFC;border-radius:5px;border:1px solid #E2E8F0;"><strong>${eq.qty || 1}x ${escapeHtml((eq.brand || "") + " " + (eq.model || ""))}</strong> ${obsBadge}${eq.cpu ? ` · ${escapeHtml(eq.cpu)}` : ""}${eq.ram_gb ? ` · ${eq.ram_gb} GB` : ""}${repl}</div>`;
        }).join("");
        const obsBanner = ia.obsolete_detected
          ? `<div style="margin-top:6px;padding:6px 8px;background:#FFFBEB;border:1px solid #F59E0B;border-radius:5px;color:#92400E;"><strong>🔄 Renovación Tecnológica Recomendada:</strong> ${escapeHtml(ia.modernization_recommendation || "Reemplazo sugerido por plataformas Dell vigentes 17G/16G y PowerStore.")}</div>`
          : "";
        const docIcon = isImage ? "🖼️" : (isPdf ? "📄" : "📊");
        analysisBox.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
            <strong style="color:#0A1128;">${docIcon} ${escapeHtml(ia.document_type || "Documento analizado")}</strong>
            ${ia.obsolete_detected ? `<span style="background:#FEF3C7;color:#92400E;padding:2px 7px;border-radius:999px;font-weight:700;font-size:10.5px;">Equipos legados detectados</span>` : `<span style="background:#ECFDF5;color:#065F46;padding:2px 7px;border-radius:999px;font-weight:700;font-size:10.5px;">Análisis completo</span>`}
          </div>
          <div style="color:#334155;">${escapeHtml(ia.summary || "")}</div>
          ${eqHtml}
          ${obsBanner}
        `;
      }
    } else if (imgWrap && !isImage) {
      imgWrap.style.display = "none";
    }

    const resBox = document.getElementById("dell-research-agents-box");
    const rep = data.research_report;
    if (resBox && rep && Array.isArray(rep.agents) && rep.agents.length) {
      const mdls = Array.isArray(rep.models_used) ? rep.models_used.join(", ") : "LLM";
      const rowsHtml = rep.agents.map((ag) => `
        <div style="padding:4px 0;border-top:1px dashed #E2E8F0;">
          <strong style="color:#1E3A8A;">${escapeHtml(ag.agent || "Agente")}:</strong>
          <span style="color:#334155;">${escapeHtml(ag.finding || "")}</span>
        </div>
      `).join("");
      const stgNote = rep.brand_storage_recommendation
        ? `<div style="margin-top:5px;padding:5px 7px;background:#EFF6FF;border-radius:5px;border:1px solid #BFDBFE;color:#1E3A8A;"><strong>💾 Recomendación Almacenamiento (Marca / I/O):</strong> ${escapeHtml(rep.brand_storage_recommendation)}</div>`
        : "";
      const cmpNote = rep.topology_comparison
        ? `<div style="margin-top:4px;padding:5px 7px;background:#F8FAFC;border-radius:5px;border:1px solid #E2E8F0;color:#334155;"><strong>⚖️ Comparativa de Topología:</strong> ${escapeHtml(rep.topology_comparison)}</div>`
        : "";
      const srcsList = Array.isArray(rep.web_sources) ? rep.web_sources : [];
      const srcsHtml = srcsList.length
        ? `<div style="margin-top:5px;font-size:10px;color:#475569;"><strong>🌐 Fuentes investigadas en vivo:</strong> ${srcsList.slice(0, 5).map((s) => `<a href="${escapeHtml(s.url || "#")}" target="_blank" rel="noopener" style="color:#0057FE;text-decoration:underline;margin-right:8px;">${escapeHtml((s.title || "Fuente").slice(0, 35))}</a>`).join("")}</div>`
        : "";
      resBox.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
          <strong style="color:#0A1128;">🤖 Investigación Multi-Agente Independiente (Búsqueda Web en Vivo)</strong>
          <span style="background:#EFF6FF;color:#1D4ED8;padding:1px 7px;border-radius:999px;font-weight:700;font-size:10px;">Modelo: ${escapeHtml(mdls)}</span>
        </div>
        ${rowsHtml}
        ${stgNote}
        ${cmpNote}
        ${srcsHtml}
      `;
      resBox.style.display = "block";
    } else if (resBox) {
      resBox.style.display = "none";
    }

    if (statusEl) {
      statusEl.style.color = "#059669";
      const pkInfo = (m.peak_cpu_pct || m.peak_ram_pct) ? ` · Picos CPU ${m.peak_cpu_pct || 0}% / RAM ${m.peak_ram_pct || 0}%` : "";
      const hostInfo = m.existing_hosts ? ` · ${m.existing_hosts} hosts actuales` : "";
      statusEl.textContent = `✅ ${m.source_type || "Archivo"} procesado: ${m.vm_count || 0} VMs · ${m.vcpus || 0} vCPUs · ${m.ram_gb || 0} GB RAM · ${m.storage_used_tb || 0} TB usados${pkInfo}${hostInfo}.`;
    }
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = "#DC2626";
      statusEl.textContent = `❌ ${err.message}`;
    }
  }
}

function _collectDellPayload(includeOverrides = false) {
  const ws = dellState.workloadSource || {};
  const guestLicensing = Array.from(document.querySelectorAll(".pref-guest-lic:checked"))
    .map((el) => String(el.value || "").trim())
    .filter(Boolean);
  const ov = includeOverrides && dellState.approvedOverrides ? dellState.approvedOverrides : {};
  return {
    workload: {
      source_type: ws.source_type || "Captura Manual",
      vm_count: Number(document.getElementById("wl-vms")?.value || 35),
      vcpus: Number(document.getElementById("wl-vcpus")?.value || 140),
      ram_gb: Number(document.getElementById("wl-ram")?.value || 512),
      storage_used_tb: Number(document.getElementById("wl-used-tb")?.value || 25),
      storage_provisioned_tb: Number(document.getElementById("wl-prov-tb")?.value || 38),
      estimated_iops: Number(document.getElementById("wl-iops")?.value || 35000),
      ai_gpus: Number(document.getElementById("wl-gpus")?.value || 0),
      gpu_profile: ws.gpu_profile || "",
      gpu_model: ws.gpu_model || "",
      is_video_cctv: Boolean(ws.is_video_cctv),
      brand_storage_recommendation: ws.brand_storage_recommendation || "",
      target_nodes: Number(ws.target_nodes || 0),
      target_server_model: ws.target_server_model || "",
      target_cores_per_node: Number(ws.target_cores_per_node || 0),
      target_ram_gb_per_node: Number(ws.target_ram_gb_per_node || 0),
      research_summary: ws.research_summary || "",
      peak_cpu_pct: Number(document.getElementById("wl-peak-cpu")?.value || ws.peak_cpu_pct || 0),
      peak_ram_pct: Number(document.getElementById("wl-peak-ram")?.value || ws.peak_ram_pct || 0),
      peak_throughput_mbps: Number(ws.peak_throughput_mbps || 0),
      existing_hosts: Number(document.getElementById("wl-existing-hosts")?.value || ws.existing_hosts || 0),
      existing_host_cores: Number(ws.existing_host_cores || 0),
      existing_host_ram_gb: Number(ws.existing_host_ram_gb || 0),
      legacy_summary: ws.legacy_summary || "",
      detected_equipment: Array.isArray(ws.detected_equipment) ? ws.detected_equipment : [],
    },
    preferences: {
      architecture_type: document.getElementById("pref-arch-type")?.value || "auto",
      storage_family: document.getElementById("pref-storage-fam")?.value || "auto",
      redundancy: document.getElementById("pref-redundancy")?.value || "N+1",
      backup_retention_days: Number(document.getElementById("pref-backup-days")?.value || 30),
      support_years: Number(document.getElementById("pref-support-years")?.value || 5),
      licensing_type: document.getElementById("pref-licensing")?.value || "auto",
      include_dell_private_cloud: Boolean(document.getElementById("pref-include-dap")?.checked),
      guest_licensing: guestLicensing,
      growth_pct: Number(document.getElementById("pref-growth-pct")?.value ?? 25),
      growth_basis: document.getElementById("pref-growth-basis")?.value || "performance",
      client_uplinks_qty: Number(document.getElementById("pref-client-uplinks")?.value || 4),
      include_backup: Boolean(document.getElementById("pref-include-backup")?.checked),
      include_tor: Boolean(document.getElementById("pref-include-tor")?.checked),
      ...ov,
      implementation_scope: {
        rack_mounting: Boolean(document.getElementById("scope-rack-mounting")?.checked),
        base_config: Boolean(document.getElementById("scope-base-config")?.checked),
        cluster_config: Boolean(document.getElementById("scope-cluster-config")?.checked),
        data_migration: Boolean(document.getElementById("scope-data-migration")?.checked),
      },
    },
    refinement_prompt: includeOverrides ? "" : (document.getElementById("dell-refinement-input")?.value || ""),
    verify_datasheets_first: Boolean(document.getElementById("dell-verify-before-design")?.checked),
    use_ai: true,
  };
}

function _renderDellDatasheetTable(items) {
  const wrap = document.getElementById("dell-datasheet-table-wrap");
  if (!wrap) return;
  if (!Array.isArray(items) || !items.length) {
    wrap.innerHTML = `<div style="padding:10px;color:#64748B;">Sin modelos Dell verificados aún.</div>`;
    return;
  }
  const rows = items.map((it) => {
    const st = String(it.lifecycle_status || "unverified").toLowerCase();
    const badge = st === "active"
      ? `<span style="background:#DCFCE7;color:#166534;padding:2px 6px;border-radius:4px;font-weight:700;">✓ Vigente Web</span>`
      : (st === "eol"
          ? `<span style="background:#FEE2E2;color:#991B1B;padding:2px 6px;border-radius:4px;font-weight:700;">⚠ EOL${it.replacement_sku ? ` → ${escapeHtml(it.replacement_sku)}` : ""}</span>`
          : `<span style="background:#FEF3C7;color:#92400E;padding:2px 6px;border-radius:4px;font-weight:700;">Local (sin verif. web)</span>`);
    const sp = it.specs || {};
    const docA = it.source_url ? `<a href="${escapeHtml(it.source_url)}" target="_blank" rel="noopener" style="color:#0057FE;font-weight:700;text-decoration:none;">↗ Ficha</a>` : "";
    const supUrl = it.support_url || sp.support_url || "";
    const supA = supUrl ? `<a href="${escapeHtml(supUrl)}" target="_blank" rel="noopener" style="color:#B45309;font-weight:700;text-decoration:none;margin-left:6px;">🛠️ Support</a>` : "";
    const link = (docA || supA) ? `${docA}${supA}` : "—";
    return `<tr style="border-bottom:1px solid #E2E8F0;">
      <td style="padding:5px 7px;font-weight:700;">${escapeHtml(it.sku || "")}</td>
      <td style="padding:5px 7px;">${badge}</td>
      <td style="padding:5px 7px;">${escapeHtml(sp.generation || "Current")} · ${sp.rack_u || "?"}U</td>
      <td style="padding:5px 7px;white-space:nowrap;">${link}</td>
    </tr>`;
  }).join("");
  wrap.innerHTML = `<table style="width:100%;border-collapse:collapse;">
    <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
      <th style="padding:5px 7px;">Modelo en Diseño</th><th style="padding:5px 7px;">Vigencia</th><th style="padding:5px 7px;">Gen / Rack</th><th style="padding:5px 7px;">Fuentes</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

function deleteDellBomRow(idx) {
  if (idx < 0 || idx >= dellState.bomItems.length) return;
  const removed = dellState.bomItems[idx];
  dellState.undoStack.push(JSON.parse(JSON.stringify({
    ...(dellState.lastDesign || {}),
    bom_items: dellState.bomItems,
    disaggregated_bom: dellState.disaggregatedBom,
  })));
  const undoBtn = document.getElementById("btn-dell-undo");
  if (undoBtn) undoBtn.disabled = false;
  dellState.bomItems.splice(idx, 1);
  if (dellState.lastDesign) {
    dellState.lastDesign.bom_items = dellState.bomItems;
  }
  _appendDellLog(`🗑️ Partida eliminada del BOM: ${removed.model || removed.part_number || "Ítem"}.`, "#FBBF24");
  _renderDellBomTable();
  buildDellHandoffContext();
  renderFormalDellDiagram();
  refreshDellOscGuide();
}

function updateDellBomQty(idx, val) {
  if (!dellState.bomItems[idx]) return;
  dellState.bomItems[idx].qty = Math.max(1, parseFloat(val) || 1);
  if (dellState.lastDesign) {
    dellState.lastDesign.bom_items = dellState.bomItems;
  }
  buildDellHandoffContext();
  renderFormalDellDiagram();
  refreshDellOscGuide();
}

function _renderDellBomTable() {
  const wrap = document.getElementById("dell-bom-table-wrap");
  if (!wrap) return;
  if (!dellState.bomItems.length) {
    wrap.innerHTML = `<div style="color:#64748B;">Ejecuta el Consorcio Multiagente para generar el BOM Dell.</div>`;
    return;
  }
  const rows = dellState.bomItems.map((it, idx) => `
    <tr style="border-bottom:1px solid #E2E8F0;">
      <td style="padding:6px;font-weight:700;">
        ${escapeHtml(it.model || it.part_number)}
        <div style="font-size:10px;color:#64748B;font-weight:600;">${escapeHtml(it.category || "")}</div>
      </td>
      <td style="padding:6px;text-align:center;"><input type="number" min="1" value="${it.qty}" onchange="updateDellBomQty(${idx}, this.value)" style="width:55px;padding:3px;border:1px solid #CBD5E1;border-radius:4px;text-align:center;"></td>
      <td style="padding:6px;font-size:10.5px;color:#475569;">${escapeHtml(it.description || "")}<div style="color:#0369A1;margin-top:2px;">📐 ${escapeHtml(it.calc_basis || "")}</div></td>
      <td style="padding:6px;text-align:center;"><button type="button" onclick="deleteDellBomRow(${idx})" title="Eliminar partida del BOM" style="background:#FEE2E2;color:#B91C1C;border:1px solid #FCA5A5;border-radius:5px;padding:3px 7px;font-weight:700;font-size:11px;cursor:pointer;">✕</button></td>
    </tr>
  `).join("");
  wrap.innerHTML = `<table style="width:100%;border-collapse:collapse;">
    <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
      <th style="padding:6px;">Equipo / Cable / Servicio</th><th style="padding:6px;text-align:center;">Cant.</th><th style="padding:6px;">Especificación Técnica y Sustento</th><th style="padding:6px;text-align:center;">Quitar</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

function _renderDellImplementationHours(est) {
  const wrap = document.getElementById("dell-impl-hours-wrap");
  const badge = document.getElementById("dell-impl-badge");
  if (!wrap) return;
  if (!est) {
    if (badge) badge.textContent = "Pendiente";
    wrap.innerHTML = `<div style="color:#64748B;">Ejecuta el Consorcio Multiagente para calcular las horas por fase.</div>`;
    return;
  }
  const phases = Array.isArray(est.phases) ? est.phases : [];
  if (!phases.length) {
    if (badge) {
      badge.textContent = "Solo Suministro";
      badge.style.background = "#F1F5F9";
      badge.style.color = "#475569";
    }
    wrap.innerHTML = `<div style="padding:10px;background:#F8FAFC;border-radius:6px;color:#475569;">No se marcaron fases de implementación en el Paso 1 (modalidad <strong>Solo Suministro</strong>).</div>`;
    return;
  }
  if (badge) {
    badge.textContent = `${est.total_team_hours} hrs (2 ing.) · ~${est.estimated_days_8h} días`;
    badge.style.background = "#DCFCE7";
    badge.style.color = "#166534";
  }
  const rows = phases.map((p) => `
    <tr style="border-bottom:1px solid #E2E8F0;">
      <td style="padding:6px;color:#0F172A;">${escapeHtml(p.label)}</td>
      <td style="padding:6px;text-align:center;font-weight:700;color:#0369A1;">${p.team_hours} h</td>
      <td style="padding:6px;text-align:center;color:#64748B;">${p.man_hours} HH</td>
    </tr>
  `).join("");
  wrap.innerHTML = `
    <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:7px;padding:8px 10px;margin-bottom:8px;font-size:11.5px;color:#065F46;">
      <strong>Equipo asignado:</strong> 2 Ingenieros de Implementación (experiencia media)<br>
      <strong>Duración estimada:</strong> ${est.total_team_hours} horas en sitio (~${est.estimated_days_8h} jornada(s) de 8h) · <strong>${est.total_man_hours} Horas-Hombre</strong>
    </div>
    <table style="width:100%;border-collapse:collapse;">
      <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
        <th style="padding:5px;">Fase incluida</th><th style="padding:5px;text-align:center;">Tiempo 2 Ing.</th><th style="padding:5px;text-align:center;">HH</th>
      </tr></thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

async function runDellDatasheetCheck(forceRefresh = false) {
  const hwCats = ["Servidores", "Servidores IA", "Almacenamiento SAN/NAS", "Almacenamiento NAS Scale-Out", "Almacenamiento Entry SAN", "Protección de Datos", "Redes ToR"];
  const activeDesignModels = dellState.bomItems
    .filter((b) => {
      const cat = String(b.category || "");
      const mdl = String(b.model || "");
      if (String(b.vendor || "").toLowerCase().startsWith("mtnet")) return false;
      if (cat.includes("Software") || /DATA MANAGER$/i.test(mdl)) return false;
      return hwCats.some((c) => cat.includes(c)) || /^(POWEREDGE|POWERSTORE|POWERSCALE|POWERVAULT|POWERPROTECT|POWERSWITCH)/i.test(mdl);
    })
    .map((b) => String(b.model || b.part_number).trim().toUpperCase());
  const models = forceRefresh ? [] : activeDesignModels;
  _appendDellLog(
    forceRefresh
      ? "🔄 Actualizando en vivo el portafolio Dell, Dell Info Hub, Dell Support (avisos EOS/EOL) y BD Vectorial..."
      : `🔍 Verificando hojas técnicas OEM (${models.length ? models.join(", ") : "catálogo vigente"})...`,
    "#38BDF8"
  );
  try {
    const resp = await fetch(`${API_BASE}/api/dell/verify-datasheets`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ models: models.length ? models : null, force_refresh: forceRefresh }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Error verificando fichas Dell");
    const rawItems = Array.isArray(data.items) ? data.items : [];
    const activeSet = new Set(activeDesignModels);
    const displayItems = activeSet.size
      ? rawItems.filter((it) => activeSet.has(String(it.sku || "").trim().toUpperCase()))
      : rawItems;
    const finalItems = displayItems.length ? displayItems : rawItems;
    _renderDellDatasheetTable(finalItems);
    const verifiedLinks = finalItems.map((it) => ({
      model: it.sku || "",
      brand: it.brand || "Dell Technologies",
      category: it.category || "",
      doc_url: it.source_url || "",
      infohub_url: it.infohub_url || it.specs?.infohub_url || "",
      support_url: it.support_url || it.specs?.support_url || "",
      verified: it.lifecycle_status === "active" && !!it.is_fresh,
      lifecycle_status: it.lifecycle_status || "unverified",
      replacement_sku: it.replacement_sku || "",
      source_type: it.source_summary || "Dell Info Hub, Support & Spec Sheet",
      best_practices: Array.isArray(it.specs?.best_practices) ? it.specs.best_practices : [],
    }));
    _renderDellOfficialLinks(verifiedLinks);
    if (data.vector_stats) _updateDellVectorBadge(data.vector_stats);
    _appendDellLog(`✅ ${data.message}`, "#34D399");
  } catch (err) {
    _appendDellLog(`⚠ Error verificando fichas: ${err.message}`, "#F87171");
  }
}

function _formatExecutiveOptionsJs(val) {
  if (!val) return "";
  if (typeof val === "object") {
    const p = val.opcion_principal || val.primary || val.principal || "";
    const a = val.opcion_alternativa || val.alternative || val.alternativa || "";
    const parts = [];
    if (p) parts.push(`Opción Principal: ${p}`);
    if (a) parts.push(`Opción Alternativa: ${a}`);
    return parts.length ? parts.join(" | ") : JSON.stringify(val);
  }
  return String(val);
}

function _applyDellDesignResult(data) {
  dellState.lastDesign = data;
  dellState.bomItems = data.bom_items || [];
  dellState.disaggregatedBom = data.disaggregated_bom || [];
  dellState.infrastructureBreakdown = data.infrastructure_breakdown || null;
  const ag = data.agents || {};
  if (ag.compute) _applyDellCard("dell-card-compute", ag.compute.status, `${ag.compute.verdict}. ${ag.compute.details}`);
  if (ag.storage) _applyDellCard("dell-card-storage", ag.storage.status, `${ag.storage.verdict}. ${ag.storage.details}`);
  if (ag.protection_net) _applyDellCard("dell-card-prot", ag.protection_net.status, `${ag.protection_net.verdict}. ${ag.protection_net.details}`);
  if (ag.chief) {
    const st = ag.chief.finalVerdict === "APPROVED" ? "APPROVED" : (ag.chief.finalVerdict === "REJECTED" ? "REJECTED" : "WARNING");
    _applyDellCard("dell-card-chief", st, `${ag.chief.finalVerdict}: ${ag.chief.summary}`);
    const badge = document.getElementById("dell-agent-verdict-badge");
    if (badge) {
      badge.textContent = ag.chief.finalVerdict;
      badge.style.background = st === "APPROVED" ? "#DCFCE7" : (st === "REJECTED" ? "#FEE2E2" : "#FEF3C7");
      badge.style.color = st === "APPROVED" ? "#166534" : (st === "REJECTED" ? "#991B1B" : "#92400E");
    }
  }
  (data.logs || []).forEach((l) => {
    const col = l.agent === "chief" ? "#34D399" : (l.agent === "auditor" ? "#38BDF8" : (l.agent === "system" ? "#94A3B8" : "#E2E8F0"));
    _appendDellLog(l.text, col);
  });
  const optTxt = _formatExecutiveOptionsJs(data.executive_options);
  if (optTxt) _appendDellLog(`💡 Opciones: ${optTxt}`, "#FDE68A");
  if (data.datasheet_report?.items) _renderDellDatasheetTable(data.datasheet_report.items);
  _renderDellBomTable();
  _renderDellImplementationHours(data.implementation_estimate || data.infrastructure_breakdown?.implementation || null);
  _renderDellDisaggregatedInfra();
  if (data.osc_capture_guide) {
    dellState.oscGuide = data.osc_capture_guide;
    _renderDellOscGuide(data.osc_capture_guide);
  } else {
    refreshDellOscGuide();
  }
  _renderDellOfficialLinks(data.official_links || [], data.infohub_guidance || []);
  if (data.vector_stats) _updateDellVectorBadge(data.vector_stats);
  renderFormalDellDiagram();
}

async function runDellMultiAgentDesign(moveStep2 = false) {
  if (moveStep2) {
    dellState.approvedOverrides = {};
    goToDellStep(2);
  }
  const term = document.getElementById("dell-agent-terminal");
  if (term) term.innerHTML = "";
  _appendDellLog("🚀 Ejecutando Consorcio Multiagente Dell Technologies...", "#38BDF8");
  try {
    const resp = await fetch(`${API_BASE}/api/dell/agent-pipeline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(_collectDellPayload(false)),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Error en consorcio Dell");
    dellState.pendingRefinement = null;
    const diffBox = document.getElementById("dell-refinement-diff-box");
    if (diffBox) diffBox.style.display = "none";
    _applyDellDesignResult(data);
  } catch (err) {
    _appendDellLog(`❌ Error: ${err.message}`, "#F87171");
  }
}

async function proposeDellRefinement() {
  const instr = (document.getElementById("dell-refinement-input")?.value || "").trim();
  const box = document.getElementById("dell-refinement-diff-box");
  if (!instr) {
    alert("Escribe primero qué cambio deseas previsualizar.");
    return;
  }
  if (!dellState.lastDesign) {
    await runDellMultiAgentDesign(false);
    return;
  }
  if (box) {
    box.style.display = "block";
    box.innerHTML = "⏳ Calculando impacto en BOM, licenciamiento, rack y energía...";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/dell/refine-proposal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        current_design: dellState.lastDesign,
        base_payload: _collectDellPayload(true),
        instruction: instr,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo calcular vista previa");
    dellState.pendingRefinement = data;
    const opsHtml = (data.operations || []).map((o) => `<li><strong>${escapeHtml(o.action)}</strong></li>`).join("");
    const diffHtml = (data.bom_diff || []).length
      ? data.bom_diff.map((d) => `<li><code>${escapeHtml(d.sku)}</code> (${escapeHtml(d.model)}): <strong>${escapeHtml(d.detail)}</strong> [${escapeHtml(d.change_type)}]</li>`).join("")
      : "<li>Sin cambios de cantidad en partidas principales (ajuste descriptivo).</li>";
    const md = data.metrics_delta || {};
    box.innerHTML = `
      <div style="font-weight:700;color:#92400E;margin-bottom:5px;">🔍 Propuesta de cambio previa (aún NO aplicada al BOM):</div>
      <ul style="margin:0 0 6px 16px;padding:0;">${opsHtml}</ul>
      <div style="font-weight:700;color:#0F172A;margin-bottom:3px;">Impacto en BOM y Rack:</div>
      <ul style="margin:0 0 8px 16px;padding:0;">${diffHtml}</ul>
      <div style="font-size:11px;color:#475569;margin-bottom:8px;">Rack: ${md.rack_u_before || 0}U → <strong>${md.rack_u_after || 0}U</strong> · Energía: ${md.watts_before || 0} W → <strong>${md.watts_after || 0} W</strong></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" onclick="approveDellRefinement()" style="background:#059669;color:#FFFFFF;border:none;border-radius:6px;padding:6px 12px;font-weight:700;font-size:11.5px;cursor:pointer;">✓ Aprobar Cambios</button>
        <button type="button" onclick="discardDellRefinement()" style="background:#FFFFFF;color:#475569;border:1px solid #CBD5E1;border-radius:6px;padding:6px 12px;font-weight:700;font-size:11.5px;cursor:pointer;">✕ Descartar</button>
      </div>
    `;
  } catch (err) {
    if (box) box.innerHTML = `<span style="color:#DC2626;">❌ ${escapeHtml(err.message)}</span>`;
  }
}

function approveDellRefinement() {
  if (!dellState.pendingRefinement?.preview_design) return;
  if (dellState.lastDesign) {
    dellState.undoStack.push(JSON.parse(JSON.stringify(dellState.lastDesign)));
    const undoBtn = document.getElementById("btn-dell-undo");
    if (undoBtn) undoBtn.disabled = false;
  }
  const preview = dellState.pendingRefinement.preview_design;
  dellState.pendingRefinement = null;
  if (preview.applied_preferences) {
    _syncPreferencesToUi(preview.applied_preferences);
    dellState.approvedOverrides = {
      ...(preview.applied_preferences.server_model ? { server_model_override: preview.applied_preferences.server_model } : {}),
      ...(preview.applied_preferences.node_qty ? { override_server_qty: preview.applied_preferences.node_qty } : {}),
      ...(preview.applied_preferences.ram_gb_per_node ? { node_ram_gb: preview.applied_preferences.ram_gb_per_node } : {}),
      ...(preview.applied_preferences.cores_per_node ? { node_cores_override: preview.applied_preferences.cores_per_node } : {}),
    };
  }
  const box = document.getElementById("dell-refinement-diff-box");
  if (box) box.style.display = "none";
  _appendDellLog("✅ Refinamiento aprobado por el ingeniero y aplicado al BOM.", "#34D399");
  _applyDellDesignResult(preview);
}

function discardDellRefinement() {
  dellState.pendingRefinement = null;
  const box = document.getElementById("dell-refinement-diff-box");
  if (box) box.style.display = "none";
}

function undoDellRefinement() {
  if (!dellState.undoStack.length) return;
  const prev = dellState.undoStack.pop();
  const undoBtn = document.getElementById("btn-dell-undo");
  if (undoBtn) undoBtn.disabled = dellState.undoStack.length === 0;
  if (prev?.applied_preferences) {
    _syncPreferencesToUi(prev.applied_preferences);
  }
  _appendDellLog("↩ Último refinamiento deshecho; BOM restaurado.", "#FBBF24");
  _applyDellDesignResult(prev);
}

function toggleDellVoiceDictation() {
  const btn = document.getElementById("btn-dell-voice");
  const icon = document.getElementById("dell-voice-icon");
  const txt = document.getElementById("dell-voice-text");
  const inputEl = document.getElementById("dell-narrative-input");
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    alert("Tu navegador no soporta dictado por voz. Escribe directamente en el recuadro de narrativa.");
    return;
  }
  if (dellIsRecording) {
    if (dellSpeechRec) dellSpeechRec.stop();
    dellIsRecording = false;
    if (icon) icon.textContent = "🎙️";
    if (txt) txt.textContent = "Dictar por Voz";
    if (btn) btn.style.background = "#0F172A";
    return;
  }
  dellSpeechRec = new SpeechRecognition();
  dellSpeechRec.lang = "es-MX";
  dellSpeechRec.continuous = true;
  dellSpeechRec.interimResults = true;
  dellIsRecording = true;
  if (icon) icon.textContent = "⏹️";
  if (txt) txt.textContent = "Detener Dictado...";
  if (btn) btn.style.background = "#DC2626";

  dellSpeechRec.onresult = (evt) => {
    let finalT = "";
    for (let i = evt.resultIndex; i < evt.results.length; i++) {
      if (evt.results[i].isFinal) finalT += evt.results[i][0].transcript + " ";
    }
    if (finalT && inputEl) {
      inputEl.value = (inputEl.value ? inputEl.value + " " : "") + finalT.trim();
    }
  };
  dellSpeechRec.onerror = () => {
    dellIsRecording = false;
    if (icon) icon.textContent = "🎙️";
    if (txt) txt.textContent = "Dictar por Voz";
    if (btn) btn.style.background = "#0F172A";
  };
  dellSpeechRec.onend = () => {
    dellIsRecording = false;
    if (icon) icon.textContent = "🎙️";
    if (txt) txt.textContent = "Dictar por Voz";
    if (btn) btn.style.background = "#0F172A";
    if (inputEl && inputEl.value.trim().length > 15) {
      deduceDellFromNarrative();
    }
  };
  dellSpeechRec.start();
}

function _pulseUpdatedField(el) {
  if (!el) return;
  el.style.transition = "box-shadow 0.3s ease, border-color 0.3s ease";
  el.style.borderColor = "#0057FE";
  el.style.boxShadow = "0 0 0 3px rgba(0, 87, 254, 0.25)";
  setTimeout(() => {
    el.style.borderColor = "#CBD5E1";
    el.style.boxShadow = "none";
  }, 1800);
}

async function deduceDellFromNarrative() {
  const inputEl = document.getElementById("dell-narrative-input");
  const statusEl = document.getElementById("dell-narrative-status");
  const narrative = (inputEl?.value || "").trim();
  if (!narrative) {
    alert("Escribe o dicta primero la narrativa de requerimientos del cliente.");
    return;
  }
  if (statusEl) {
    statusEl.style.display = "block";
    statusEl.style.color = "#0369A1";
    statusEl.textContent = "⏳ Analizando narrativa y seleccionando combos automáticamente...";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/dell/deduce-from-narrative`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ narrative, use_ai: true }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo deducir");
    const d = data.deduced || {};
    _applyDeducedFields(d);

    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "#065F46";
      statusEl.innerHTML = `✅ <strong>Combos y métricas actualizados:</strong> ${escapeHtml((data.summary_tags || []).join(" · "))}`;
    }
  } catch (err) {
    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "#DC2626";
      statusEl.textContent = `❌ ${err.message}`;
    }
  }
}

function setDisaggFilter(sub) {
  dellState.disaggFilter = sub || "ALL";
  document.querySelectorAll(".dell-sub-filter").forEach((b) => {
    const match = (sub === "ALL" && b.textContent.includes("Todos")) || b.getAttribute("onclick")?.includes(`'${sub}'`);
    b.style.background = match ? "#007DB8" : "#F8FAFC";
    b.style.color = match ? "#FFFFFF" : "#334155";
    b.style.borderColor = match ? "#007DB8" : "#CBD5E1";
  });
  _renderDellDisaggregatedInfra();
}

function toggleDellBomMode() {
  dellState.activeBomMode = dellState.activeBomMode === "grouped" ? "disaggregated" : "grouped";
  const btn = document.getElementById("btn-toggle-bom-mode");
  if (btn) {
    btn.textContent = dellState.activeBomMode === "disaggregated"
      ? "📦 Volver a BOM Agrupado"
      : "🔁 Usar Desagregado en Contexto";
    btn.style.background = dellState.activeBomMode === "disaggregated" ? "#059669" : "#EFF6FF";
    btn.style.color = dellState.activeBomMode === "disaggregated" ? "#FFFFFF" : "#1E40AF";
  }
  buildDellHandoffContext();
  recalculateDellProposal();
}

function _getActiveBomItems() {
  if (dellState.activeBomMode === "disaggregated" && dellState.disaggregatedBom.length) {
    return dellState.disaggregatedBom;
  }
  return dellState.bomItems;
}

function deleteDellDisaggRow(subIdx, partNumber, model) {
  const idx = dellState.disaggregatedBom.findIndex(
    (it, i) => (partNumber && it.part_number === partNumber) || (model && it.model === model) || i === subIdx
  );
  if (idx < 0) return;
  dellState.disaggregatedBom.splice(idx, 1);
  if (dellState.lastDesign) {
    dellState.lastDesign.disaggregated_bom = dellState.disaggregatedBom;
  }
  _renderDellDisaggregatedInfra();
  buildDellHandoffContext();
  refreshDellOscGuide();
}

function _renderDellDisaggregatedInfra() {
  const kpiWrap = document.getElementById("dell-infra-kpis");
  const tblWrap = document.getElementById("dell-disagg-table-wrap");
  const bd = dellState.infrastructureBreakdown;
  if (kpiWrap && bd) {
    kpiWrap.innerHTML = `
      <div class="kpi-box"><div class="kpi-label">Cómputo Total</div><div class="kpi-val" style="font-size:13px;">${escapeHtml(bd.compute?.summary || "—")}</div></div>
      <div class="kpi-box"><div class="kpi-label">Almacenamiento</div><div class="kpi-val" style="font-size:13px;">${escapeHtml(bd.storage?.summary || "—")}</div></div>
      <div class="kpi-box"><div class="kpi-label">Red &amp; Cableado</div><div class="kpi-val" style="font-size:13px;">${escapeHtml(bd.networking?.summary || "—")}</div></div>
      <div class="kpi-box"><div class="kpi-label">Protección Datos</div><div class="kpi-val" style="font-size:13px;">${escapeHtml(bd.backup?.summary || "—")}</div></div>
      <div class="kpi-box"><div class="kpi-label">Licenciamiento</div><div class="kpi-val" style="font-size:13px;">${escapeHtml(bd.licensing?.summary || "—")}</div></div>
      <div class="kpi-box"><div class="kpi-label">Rack / Energía / C13-C14</div><div class="kpi-val" style="font-size:13px;">${bd.rack_power?.rack_u || 0}U · ${bd.rack_power?.kw || 0} kW · ${bd.rack_power?.total_power_cords || 0} cables poder</div></div>
    `;
  }
  if (!tblWrap) return;
  const rowsData = (dellState.disaggregatedBom || []).filter(
    (it) => dellState.disaggFilter === "ALL" || it.subsystem === dellState.disaggFilter
  );
  if (!rowsData.length) {
    tblWrap.innerHTML = `<div style="color:#64748B;">Sin componentes desagregados para este filtro.</div>`;
    return;
  }
  const rowsHtml = rowsData.map((it, idx) => `
    <tr style="border-bottom:1px solid #E2E8F0;">
      <td style="padding:6px;font-weight:700;color:#007DB8;">${escapeHtml(it.subsystem)}</td>
      <td style="padding:6px;font-weight:700;">${escapeHtml(it.component_type)}</td>
      <td style="padding:6px;font-family:monospace;font-size:11px;">${escapeHtml(it.part_number)}</td>
      <td style="padding:6px;text-align:center;">${it.qty_per_unit || 1}</td>
      <td style="padding:6px;text-align:center;font-weight:700;">${it.qty} ${escapeHtml(it.unit)}</td>
      <td style="padding:6px;color:#334155;">${escapeHtml(it.description)}<div style="color:#0369A1;font-size:10.5px;margin-top:2px;">📐 ${escapeHtml(it.calc_basis)}</div></td>
      <td style="padding:6px;text-align:center;"><button type="button" onclick="deleteDellDisaggRow(${idx}, '${escapeHtml(it.part_number || "").replace(/'/g, "\\'")}', '${escapeHtml(it.model || "").replace(/'/g, "\\'")}')" title="Quitar partida desagregada" style="background:#FEE2E2;color:#B91C1C;border:1px solid #FCA5A5;border-radius:5px;padding:2px 6px;font-weight:700;font-size:10.5px;cursor:pointer;">✕</button></td>
    </tr>
  `).join("");
  tblWrap.innerHTML = `<table style="width:100%;border-collapse:collapse;">
    <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
      <th style="padding:6px;">Subsistema</th><th style="padding:6px;">Componente</th><th style="padding:6px;">Ref. / SKU</th><th style="padding:6px;text-align:center;">x Equipo</th><th style="padding:6px;text-align:center;">Total</th><th style="padding:6px;">Especificación Técnica y Sustento</th><th style="padding:6px;text-align:center;">Quitar</th>
    </tr></thead>
    <tbody>${rowsHtml}</tbody>
  </table>`;
}

let _oscGuideRefreshTimer = null;
function refreshDellOscGuide() {
  if (!dellState.bomItems.length && !dellState.lastDesign) return;
  clearTimeout(_oscGuideRefreshTimer);
  _oscGuideRefreshTimer = setTimeout(async () => {
    try {
      const designPayload = {
        ...(dellState.lastDesign || {}),
        bom_items: dellState.bomItems,
        disaggregated_bom: dellState.disaggregatedBom,
      };
      delete designPayload.osc_raw_products; // recalcular desde BOM actualizado si fue editado
      const resp = await fetch(`${API_BASE}/api/dell/osc-capture-guide`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dell_design: designPayload, metadata: _buildDellMetadata() }),
      });
      if (!resp.ok) return;
      const guide = await resp.json();
      dellState.oscGuide = guide;
      if (dellState.lastDesign) dellState.lastDesign.osc_capture_guide = guide;
      _renderDellOscGuide(guide);
    } catch (_) {}
  }, 180);
}

function _updateOscProgressBadge() {
  const badge = document.getElementById("dell-osc-progress-badge");
  const guide = dellState.oscGuide;
  if (!badge) return;
  const total = (guide?.flat_rows || []).length;
  let done = 0;
  (guide?.blocks || []).forEach((blk) => {
    (blk.modules || []).forEach((m) => {
      const k = `${blk.block_id}::${m.step}`;
      if (dellState.oscChecked[k]) done += 1;
    });
  });
  badge.textContent = `${done} / ${total} módulos`;
  badge.style.background = total > 0 && done === total ? "#DCFCE7" : "#EFF6FF";
  badge.style.color = total > 0 && done === total ? "#166534" : "#1D4ED8";
}

function toggleOscModuleCheck(key) {
  dellState.oscChecked[key] = !dellState.oscChecked[key];
  _renderDellOscGuide(dellState.oscGuide);
}

function copyOscBlockText(blockIdx) {
  const blk = dellState.oscGuide?.blocks?.[blockIdx];
  if (!blk) return;
  const lines = [
    `${blk.block_title} | Cant. de productos en OSC: ${blk.product_qty}x`,
    ...(blk.warnings || []).map((w) => `⚠ ${w}`),
    ...(blk.modules || []).map((m) => `${m.step}. ${m.module_name}: ${m.option_value}${m.sku_ref ? ` [${m.sku_ref}]` : ""} | x Equipo: ${m.qty_per_unit} | Total: ${m.total_qty}`),
  ];
  navigator.clipboard?.writeText(lines.join("\n")).then(() => {
    _appendDellLog(`📋 Bloque OSC '${blk.product_name}' copiado al portapapeles.`, "#34D399");
  }).catch(() => {});
}

function copyFullDellOscGuide() {
  const txt = dellState.oscGuide?.plain_text || "";
  if (!txt) {
    alert("Primero ejecuta el Consorcio o importa un Excel OSC.");
    return;
  }
  navigator.clipboard?.writeText(txt).then(() => {
    _appendDellLog("📋 Guía completa de captura OSC copiada al portapapeles.", "#34D399");
    alert("Guía completa copiada al portapapeles.");
  }).catch(() => alert("No se pudo copiar al portapapeles."));
}

function _renderDellOscGuide(guide) {
  const wrap = document.getElementById("dell-osc-guide-wrap");
  const banner = document.getElementById("dell-osc-policy-banner");
  const btnJson = document.getElementById("btn-dell-export-json-ps");
  if (!wrap) return;
  if (!guide || !(guide.blocks || []).length) {
    wrap.innerHTML = `<div style="color:#64748B;">Ejecuta el Consorcio Multiagente o importa un Excel OSC para ver la lista paso a paso de módulos.</div>`;
    _updateOscProgressBadge();
    return;
  }
  const ss = guide.solution_summary || {};
  if (banner && ss.osc_import_policy) {
    banner.innerHTML = `<strong>Regla oficial de Dell OSC:</strong> ${escapeHtml(ss.osc_import_policy)}`;
    banner.style.background = ss.has_powerstore ? "#ECFDF5" : "#FFFBEB";
    banner.style.borderColor = ss.has_powerstore ? "#6EE7B7" : "#FCD34D";
    banner.style.color = ss.has_powerstore ? "#065F46" : "#92400E";
  }
  if (btnJson) {
    btnJson.style.opacity = ss.has_powerstore ? "1" : "0.65";
    btnJson.title = ss.has_powerstore
      ? "Descarga JSON para Importar Dimensionador -> Archivo JSON (PowerStore)"
      : "Tu solución actual no incluye PowerStore (OSC solo importa JSON de Storage)";
  }

  const blocksHtml = (guide.blocks || []).map((blk, bIdx) => {
    const warnHtml = (blk.warnings || []).length
      ? blk.warnings.map((w) => `<div style="background:#FEF3C7;border:1px solid #FCD34D;color:#92400E;padding:6px 10px;border-radius:6px;margin-bottom:6px;font-size:11px;font-weight:700;">${escapeHtml(w)}</div>`).join("")
      : "";
    const rowsHtml = (blk.modules || []).map((m) => {
      const k = `${blk.block_id}::${m.step}`;
      const isDone = Boolean(dellState.oscChecked[k]);
      return `
        <tr style="border-bottom:1px solid #E2E8F0;background:${isDone ? "#ECFDF5" : "#FFFFFF"};">
          <td style="padding:5px 6px;text-align:center;">
            <input type="checkbox" ${isDone ? "checked" : ""} onchange="toggleOscModuleCheck('${escapeHtml(k).replace(/'/g, "\\'")}')" style="cursor:pointer;width:15px;height:15px;">
          </td>
          <td style="padding:5px 6px;text-align:center;color:#64748B;font-weight:700;">${m.step}</td>
          <td style="padding:5px 6px;font-weight:700;color:#0A1128;">${escapeHtml(m.module_name)}</td>
          <td style="padding:5px 6px;color:#0F172A;${isDone ? "text-decoration:line-through;opacity:0.75;" : ""}">
            ${escapeHtml(m.option_value)}
            ${m.tip ? `<div style="font-size:10.5px;color:#0369A1;margin-top:2px;">💡 ${escapeHtml(m.tip)}</div>` : ""}
          </td>
          <td style="padding:5px 6px;font-family:monospace;font-size:10.5px;color:#475569;">${escapeHtml(m.sku_ref || m.option_id || "—")}</td>
          <td style="padding:5px 6px;text-align:center;font-weight:800;color:#0057FE;background:#EFF6FF;">${m.qty_per_unit}</td>
          <td style="padding:5px 6px;text-align:center;font-weight:700;color:#0F172A;">${m.total_qty}</td>
        </tr>
      `;
    }).join("");

    return `
      <div style="border:1px solid #CBD5E1;border-radius:8px;overflow:hidden;margin-bottom:10px;background:#FFFFFF;">
        <div style="background:#0F172A;color:#FFFFFF;padding:8px 12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div>
            <strong style="font-size:12.5px;">${escapeHtml(blk.block_title)}</strong>
            <span style="margin-left:8px;background:#007DB8;color:#FFFFFF;padding:2px 8px;border-radius:999px;font-size:10.5px;font-weight:700;">Cant. Equipos en OSC: ${blk.product_qty}×</span>
            <span style="margin-left:6px;font-size:10.5px;color:#93C5FD;">${escapeHtml(blk.osc_capture_mode || "")}</span>
          </div>
          <button type="button" onclick="copyOscBlockText(${bIdx})" style="background:rgba(255,255,255,0.14);color:#FFFFFF;border:1px solid rgba(255,255,255,0.28);border-radius:5px;padding:3px 9px;font-size:10.5px;font-weight:700;cursor:pointer;">📋 Copiar Bloque</button>
        </div>
        <div style="padding:8px 10px;">
          ${warnHtml}
          <div style="overflow-x:auto;">
            <table style="width:100%;border-collapse:collapse;font-size:11px;">
              <thead>
                <tr style="background:#F1F5F9;text-align:left;border-bottom:1px solid #CBD5E1;">
                  <th style="padding:5px 6px;text-align:center;width:34px;">✓</th>
                  <th style="padding:5px 6px;text-align:center;width:34px;">#</th>
                  <th style="padding:5px 6px;width:190px;">Módulo en OSC</th>
                  <th style="padding:5px 6px;">Valor / Spec Exacta a Seleccionar</th>
                  <th style="padding:5px 6px;width:120px;">SKU / Ref.</th>
                  <th style="padding:5px 6px;text-align:center;width:95px;color:#0057FE;">Cant. x Equipo</th>
                  <th style="padding:5px 6px;text-align:center;width:72px;">Total</th>
                </tr>
              </thead>
              <tbody>${rowsHtml}</tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  }).join("");

  wrap.innerHTML = blocksHtml;
  _updateOscProgressBadge();
}

async function downloadDellOscGuide(fmt = "xlsx") {
  const activeItems = _getActiveBomItems();
  if (!dellState.lastDesign && !activeItems.length) {
    alert("Primero ejecuta el Consorcio Multiagente o importa un Excel OSC.");
    return;
  }
  const designPayload = { ...(dellState.lastDesign || {}), bom_items: activeItems, disaggregated_bom: dellState.disaggregatedBom };
  if (dellState.oscGuide) designPayload.osc_capture_guide = dellState.oscGuide;
  const meta = { ..._buildDellMetadata(), support_years: parseInt(document.getElementById("pref-support")?.value || "3", 10) || 3 };
  try {
    const resp = await fetch(`${API_BASE}/api/dell/osc-capture-guide/${fmt}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dell_design: designPayload, metadata: meta }),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || "No se pudo generar la guía OSC");
    }
    const blob = await resp.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${(meta.quote_id || "DELL-A01").replace(/[^A-Za-z0-9_-]+/g, "_")}_Guia_Captura_Dell_OSC.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  } catch (err) {
    alert(`Error: ${err.message}`);
  }
}

async function downloadPowerStoreOscJson() {
  const activeItems = _getActiveBomItems();
  if (!activeItems.length) {
    alert("Primero genera el BOM Dell.");
    return;
  }
  const designPayload = { ...(dellState.lastDesign || {}), bom_items: activeItems };
  const meta = _buildDellMetadata();
  try {
    const resp = await fetch(`${API_BASE}/api/dell/export-configurator-json`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dell_design: designPayload, metadata: meta }),
    });
    const payload = await resp.json();
    const hom = payload.MTnetHomologation || {};
    if (!(hom.homologated_families || []).length) {
      alert(hom.notice || "Esta solución no incluye PowerStore. Dell Solutions Configurator solo importa JSON de PowerMax/PowerStore/PowerScale.");
      return;
    }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${(meta.quote_id || "DELL-A01").replace(/[^A-Za-z0-9_-]+/g, "_")}_PowerStore_OSC_Sizer.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    if (hom.manual_capture_required) {
      alert(`JSON generado para: ${(hom.homologated_families || []).join(", ")}.\n\nRecuerda: servidores/switches se capturan con la Guía OSC (.xlsx/.docx).`);
    }
  } catch (err) {
    alert(`Error generando JSON: ${err.message}`);
  }
}

async function validateDellConfiguratorFile() {
  const input = document.getElementById("dell-osc-audit-file");
  const outEl = document.getElementById("dell-osc-audit-result");
  const file = input?.files?.[0];
  if (!file) {
    alert("Selecciona primero el archivo Excel (.xlsx), HTML o JSON exportado de Dell Configurator.");
    return;
  }
  if (outEl) {
    outEl.style.display = "block";
    outEl.innerHTML = `<div style="padding:10px;background:#EFF6FF;border:1px solid #93C5FD;border-radius:7px;color:#1D4ED8;font-weight:700;">⏳ Auditando '${escapeHtml(file.name)}' renglón por renglón contra el diseño...</div>`;
  }
  const fd = new FormData();
  fd.append("file", file);
  fd.append("proposed_bom_json", JSON.stringify(_getActiveBomItems()));
  fd.append("use_ai", "true");
  try {
    const resp = await fetch(`${API_BASE}/api/dell/validate-configurator`, { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo auditar el archivo");
    dellState.lastAuditResult = data;
    const okStatus = data.validation_status === "VALIDACIÓN EXITOSA";
    const bg = okStatus ? "#ECFDF5" : (data.validation_level === "BLOQUEADO" ? "#FEE2E2" : "#FFFBEB");
    const fg = okStatus ? "#065F46" : (data.validation_level === "BLOQUEADO" ? "#991B1B" : "#92400E");
    const rowsHtml = (data.diff_rows || []).map((r) => {
      const stCol = r.status === "COINCIDE" ? "#166534" : (r.status === "REVISAR" ? "#92400E" : "#991B1B");
      const stBg = r.status === "COINCIDE" ? "#DCFCE7" : (r.status === "REVISAR" ? "#FEF3C7" : "#FEE2E2");
      return `
        <tr style="border-bottom:1px solid #E2E8F0;">
          <td style="padding:5px 7px;font-weight:700;">${escapeHtml(r.component)}</td>
          <td style="padding:5px 7px;">${escapeHtml(r.detected)}</td>
          <td style="padding:5px 7px;text-align:center;"><span style="background:${stBg};color:${stCol};padding:2px 7px;border-radius:4px;font-weight:700;font-size:10.5px;">${escapeHtml(r.status)}</span></td>
          <td style="padding:5px 7px;color:#334155;">${escapeHtml(r.notes)}</td>
        </tr>
      `;
    }).join("");

    const qp = data.audited_quote_preview || {};
    const pricedItems = qp.priced_items || [];
    const compItems = qp.complementary_items || [];
    const detCurr = qp.detected_currency || "MXN";
    const solTotal = Number(qp.solution_list_total || 0);
    const hasPriced = pricedItems.length > 0;
    const pricedPreviewRows = pricedItems.map((it) => `
      <tr style="border-bottom:1px solid #E2E8F0;">
        <td style="padding:4px 6px;font-family:monospace;font-size:10.5px;">${escapeHtml(it.part_number)}</td>
        <td style="padding:4px 6px;font-weight:700;">${escapeHtml(String(it.description || "").split("\n")[0])}</td>
        <td style="padding:4px 6px;text-align:center;">${it.qty}</td>
        <td style="padding:4px 6px;text-align:right;font-weight:700;">$${Number(it.list_unit_price || it.base_cost_usd || it.base_cost_mxn || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${detCurr}</td>
      </tr>
    `).join("");

    const handoffConfigHtml = hasPriced ? `
      <div id="dell-osc-handoff-config" style="background:#EFF6FF;border-top:2px solid #93C5FD;padding:10px 12px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
          <div>
            <strong style="color:#1E3A8A;font-size:12px;">💼 Precios y partidas listos para llevar al Cotizador TI (/datacenter)</strong>
            <div style="font-size:11px;color:#334155;">Detectadas ${pricedItems.length} partida(s) con precio en <strong>${detCurr}</strong> (Total archivo: $${solTotal.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${detCurr})${compItems.length ? ` + ${compItems.length} complemento(s)/servicios MTnet` : ""}.</div>
          </div>
          <button type="button" onclick="handoffDellToQuoteEngine()" style="background:linear-gradient(135deg,#0057FE,#059669);color:#FFFFFF;border:none;border-radius:7px;padding:8px 14px;font-weight:700;font-size:12px;cursor:pointer;">💼 Autorizar y Abrir Cotizador TI ➔</button>
        </div>
        <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-bottom:8px;font-size:11.5px;color:#0F172A;">
          <label style="display:inline-flex;align-items:center;gap:5px;font-weight:700;cursor:pointer;">
            <input type="checkbox" id="osc-handoff-authorize" checked> Autorizar pase de estas partidas con sus precios al Cotizador (aun con diferencias menores)
          </label>
          <label style="display:inline-flex;align-items:center;gap:5px;font-weight:600;cursor:pointer;">
            <input type="checkbox" id="osc-handoff-complementary" checked> Incluir accesorios faltantes y horas MTnet (${compItems.length})
          </label>
          <label style="display:inline-flex;align-items:center;gap:5px;font-weight:700;">Moneda archivo:
            <select id="osc-handoff-currency" style="padding:3px 6px;border:1px solid #93C5FD;border-radius:5px;font-size:11.5px;">
              <option value="MXN" ${detCurr === "MXN" ? "selected" : ""}>MXN</option>
              <option value="USD" ${detCurr === "USD" ? "selected" : ""}>USD</option>
            </select>
          </label>
          <label style="display:inline-flex;align-items:center;gap:5px;font-weight:700;" title="0% si ya es tu precio contractual o deseas cotizar sobre lista">% Desc. s/ Lista:
            <input type="number" id="osc-handoff-discount" value="0" min="0" max="90" step="1" style="width:60px;padding:3px 6px;border:1px solid #93C5FD;border-radius:5px;font-size:11.5px;text-align:center;">
          </label>
        </div>
        <div style="overflow-x:auto;background:#FFFFFF;border:1px solid #BFDBFE;border-radius:6px;padding:6px;">
          <table style="width:100%;border-collapse:collapse;font-size:11px;">
            <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
              <th style="padding:4px 6px;">SKU Base</th><th style="padding:4px 6px;">Equipo / Configuración</th><th style="padding:4px 6px;text-align:center;">Cant.</th><th style="padding:4px 6px;text-align:right;">P. Unit. Archivo</th>
            </tr></thead>
            <tbody>${pricedPreviewRows}</tbody>
          </table>
        </div>
      </div>
    ` : "";

    if (outEl) {
      outEl.innerHTML = `
        <div style="border:1px solid #CBD5E1;border-radius:8px;overflow:hidden;background:#FFFFFF;">
          <div style="background:${bg};color:${fg};padding:8px 12px;font-weight:700;font-size:12px;">
            ${escapeHtml(data.validation_status)} (${escapeHtml(data.validation_level)})${data.osc_detected ? " · Excel Dell Solutions Configurator detectado ✓" : ""}
            <div style="font-weight:500;font-size:11px;margin-top:2px;">${escapeHtml(data.summary)}</div>
            ${data.ai_review ? `<div style="font-weight:500;font-size:11px;margin-top:4px;">🤖 <strong>Auditoría IA:</strong> ${escapeHtml(data.ai_review)}</div>` : ""}
          </div>
          <div style="overflow-x:auto;padding:8px;">
            <table style="width:100%;border-collapse:collapse;font-size:11px;">
              <thead><tr style="background:#F8FAFC;text-align:left;border-bottom:1px solid #CBD5E1;">
                <th style="padding:5px 7px;">Partida Diseño</th><th style="padding:5px 7px;">Detectado en OSC</th><th style="padding:5px 7px;text-align:center;">Estado</th><th style="padding:5px 7px;">Detalle</th>
              </tr></thead>
              <tbody>${rowsHtml}</tbody>
            </table>
          </div>
          ${handoffConfigHtml}
        </div>
      `;
    }
  } catch (err) {
    if (outEl) outEl.innerHTML = `<div style="padding:8px;background:#FEE2E2;color:#991B1B;border-radius:6px;font-size:11.5px;">❌ ${escapeHtml(err.message)}</div>`;
  }
}

async function importOscExcelToDell(inputId = "dell-osc-audit-file") {
  const input = document.getElementById(inputId);
  const file = input?.files?.[0];
  if (!file) {
    alert("Selecciona primero el archivo Excel (.xlsx) exportado de Dell Solutions Configurator.");
    return;
  }
  const st1 = document.getElementById("dell-osc-step1-status");
  if (inputId === "dell-osc-step1-file" && st1) {
    st1.style.color = "#1D4ED8";
    st1.textContent = `⏳ Importando '${file.name}' desde Dell Solutions Configurator...`;
  }
  const fd = new FormData();
  fd.append("file", file);
  fd.append("company", document.getElementById("dell-company")?.value || "Cliente Empresarial");
  fd.append("project", document.getElementById("dell-project")?.value || "");
  fd.append("quote_id", document.getElementById("dell-quote-id")?.value || "");
  try {
    const resp = await fetch(`${API_BASE}/api/dell/import-osc-excel`, { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo importar el Excel de OSC");
    const solMeta = data.osc_solution_meta || {};
    if (solMeta.solution_name && !document.getElementById("dell-project")?.value) {
      document.getElementById("dell-project").value = solMeta.solution_name;
    }
    if (solMeta.solution_id) {
      const qEl = document.getElementById("dell-quote-id");
      if (qEl) qEl.value = solMeta.solution_id;
    }
    dellState.oscChecked = {};
    _applyDellDesignResult(data);
    goToDellStep(2);
    if (inputId === "dell-osc-step1-file" && st1) {
      st1.style.color = "#065F46";
      st1.textContent = `✅ Solución '${solMeta.solution_id || file.name}' cargada (${(data.bom_items || []).length} productos principales).`;
    }
  } catch (err) {
    if (inputId === "dell-osc-step1-file" && st1) {
      st1.style.color = "#DC2626";
      st1.textContent = `❌ ${err.message}`;
    } else {
      alert(`Error importando Excel OSC: ${err.message}`);
    }
  }
}

function _renderDellOfficialLinks(links = [], guidance = []) {
  const wrap = document.getElementById("dell-official-links-wrap");
  const badge = document.getElementById("dell-links-badge");
  if (!wrap) return;
  const list = Array.isArray(links) ? links : [];
  if (!list.length) {
    if (badge) badge.textContent = "Pendiente";
    wrap.innerHTML = `<div style="color:#64748B;">Ejecuta el Consorcio Multiagente o presiona «Verificar Fichas OEM» para ver los enlaces oficiales y mejores prácticas de Info Hub.</div>`;
    return;
  }
  const verCount = list.filter((x) => x.verified).length;
  if (badge) {
    badge.textContent = `${list.length} modelo(s) · ${verCount} verif. en Web`;
    badge.style.background = verCount ? "#DCFCE7" : "#EFF6FF";
    badge.style.color = verCount ? "#166534" : "#1D4ED8";
  }
  const cardsHtml = list.map((it) => {
    const isEol = String(it.lifecycle_status || "").toLowerCase() === "eol";
    const statusChip = isEol
      ? `<span style="background:#FEE2E2;color:#991B1B;padding:2px 7px;border-radius:4px;font-weight:700;font-size:10.5px;">⚠ EOL${it.replacement_sku ? ` → ${escapeHtml(it.replacement_sku)}` : ""}</span>`
      : (it.verified
          ? `<span style="background:#DCFCE7;color:#166534;padding:2px 7px;border-radius:4px;font-weight:700;font-size:10.5px;">✓ Verificada Web</span>`
          : `<span style="background:#E0F2FE;color:#0369A1;padding:2px 7px;border-radius:4px;font-weight:700;font-size:10.5px;">🌐 Portal Oficial</span>`);
    const bp = Array.isArray(it.best_practices) ? it.best_practices : [];
    const bpHtml = bp.length
      ? `<ul style="margin:6px 0 0 16px;padding:0;color:#334155;font-size:11px;line-height:1.45;">${bp.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>`
      : "";
    const docBtn = it.doc_url
      ? `<a href="${escapeHtml(it.doc_url)}" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;gap:4px;padding:4px 9px;border-radius:6px;background:#EFF6FF;border:1px solid #93C5FD;color:#1D4ED8;font-weight:700;font-size:11px;text-decoration:none;">↗ Ficha Oficial</a>`
      : "";
    const ihBtn = it.infohub_url
      ? `<a href="${escapeHtml(it.infohub_url)}" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;gap:4px;padding:4px 9px;border-radius:6px;background:#F0FDF4;border:1px solid #86EFAC;color:#166534;font-weight:700;font-size:11px;text-decoration:none;">↗ Dell Info Hub</a>`
      : "";
    const supBtn = it.support_url
      ? `<a href="${escapeHtml(it.support_url)}" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;gap:4px;padding:4px 9px;border-radius:6px;background:#FEF3C7;border:1px solid #FCD34D;color:#92400E;font-weight:700;font-size:11px;text-decoration:none;">🛠️ Dell Support</a>`
      : "";
    return `
      <div style="border:1px solid ${isEol ? "#FCA5A5" : "#E2E8F0"};border-radius:8px;padding:10px 12px;background:${isEol ? "#FEF2F2" : "#F8FAFC"};">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div>
            <strong style="color:#0A1128;font-size:12px;">${escapeHtml(it.model || it.part_number || "")}</strong>
            <span style="color:#64748B;font-size:11px;margin-left:6px;">${escapeHtml(it.category || "Dell Technologies")}</span>
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            ${statusChip}
            ${docBtn}
            ${ihBtn}
            ${supBtn}
          </div>
        </div>
        ${bpHtml}
      </div>
    `;
  }).join("");
  wrap.innerHTML = `<div style="display:grid;grid-template-columns:1fr;gap:8px;">${cardsHtml}</div>`;
}

function autoCalculateDellQuoteId(force = false) {
  const comp = (document.getElementById("dell-company")?.value || "").trim();
  const qEl = document.getElementById("dell-quote-id");
  const cur = qEl ? qEl.value.trim() : "";
  const rev = window.MTnetProjects ? window.MTnetProjects.parseFolioRevision(cur) : { major: "A", minor: 1 };
  const newFolio = window.MTnetProjects ? window.MTnetProjects.calculateFolio(comp, rev.major, rev.minor) : (cur || "MT010126-A01");
  if (force) dellState.manualFolio = false;
  if (qEl) qEl.value = newFolio;
  autoComposeDellSaveName(false);
  if (typeof buildDellHandoffContext === "function") buildDellHandoffContext();
}

function autoComposeDellSaveName(force = false) {
  if (!force && dellState.manualAlias) return;
  const quoteVal = (document.getElementById("dell-quote-id")?.value || "").trim();
  const projVal = (document.getElementById("dell-project")?.value || "").trim();
  const composed = window.MTnetProjects ? window.MTnetProjects.composeSaveName(quoteVal, projVal) : (quoteVal && projVal ? `${quoteVal} - ${projVal}` : quoteVal || projVal);
  if (force) dellState.manualAlias = false;
  dellState.alias = composed;
  const aEl = document.getElementById("dell-alias");
  if (aEl) aEl.value = composed;
}

function handleDellCompanyChange() {
  const qEl = document.getElementById("dell-quote-id");
  const cur = qEl ? qEl.value.trim() : "";
  const canAuto = window.MTnetProjects
    ? window.MTnetProjects.isAutoReplaceableFolio(cur, dellState.manualFolio)
    : (!cur || !dellState.manualFolio);
  if (canAuto) {
    autoCalculateDellQuoteId(false);
  }
}

function handleDellProjectChange() {
  autoComposeDellSaveName(false);
  if (typeof buildDellHandoffContext === "function") buildDellHandoffContext();
}

function handleManualDellQuoteIdChange() {
  dellState.manualFolio = true;
  autoComposeDellSaveName(false);
  if (typeof buildDellHandoffContext === "function") buildDellHandoffContext();
}

function handleManualDellAliasChange() {
  const val = document.getElementById("dell-alias")?.value || "";
  const quoteVal = (document.getElementById("dell-quote-id")?.value || "").trim();
  const projVal = (document.getElementById("dell-project")?.value || "").trim();
  dellState.alias = val;
  dellState.manualAlias = window.MTnetProjects ? !window.MTnetProjects.isAutoSaveName(val, quoteVal, projVal, false) : Boolean(val.trim());
}

function _buildDellMetadata() {
  const qEl = document.getElementById("dell-quote-id");
  let qid = (qEl?.value || "").trim();
  if (!qid && window.MTnetProjects) {
    qid = window.MTnetProjects.calculateFolio(document.getElementById("dell-company")?.value || "");
    if (qEl) qEl.value = qid;
  }
  return {
    quote_id: qid || "DELL-A01",
    company: document.getElementById("dell-company")?.value || "Cliente Empresarial",
    project: document.getElementById("dell-project")?.value || "Modernización Dell Technologies",
    currency: document.getElementById("dell-currency")?.value || "USD",
    delivery_weeks: (document.getElementById("dell-delivery")?.value || "").trim() || "Por definir",
    redundancy: document.getElementById("pref-redundancy")?.value || "N+1",
  };
}

async function recalculateDellProposal() {
  const activeItems = _getActiveBomItems();
  if (!dellState.lastDesign && !activeItems.length) return;
  const designPayload = { ...(dellState.lastDesign || {}), bom_items: activeItems };
  try {
    const resp = await fetch(`${API_BASE}/api/dell/export-to-proposal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dell_design: designPayload, metadata: _buildDellMetadata() }),
    });
    const calc = await resp.json();
    if (!resp.ok) return;
    dellState.calculatedProposal = calc;
    const bd = dellState.infrastructureBreakdown || {};
    const ws = dellState.lastDesign?.workload_summary || {};
    const compEl = document.getElementById("dell-kpi-compute");
    const storEl = document.getElementById("dell-kpi-storage");
    const protEl = document.getElementById("dell-kpi-prot");
    const rackEl = document.getElementById("dell-kpi-rack");
    if (compEl) compEl.textContent = bd.compute?.summary || dellState.lastDesign?.agents?.compute?.verdict || "—";
    if (storEl) storEl.textContent = bd.storage?.summary || dellState.lastDesign?.agents?.storage?.verdict || "—";
    if (protEl) protEl.textContent = (bd.backup?.summary || dellState.lastDesign?.agents?.protection_net?.verdict || "—");
    if (rackEl) rackEl.textContent = `${ws.total_rack_u || 0}U / ${((ws.total_watts || 0) / 1000).toFixed(1)} kW`;
  } catch (e) {
    console.warn("recalc error:", e);
  }
}

function _buildCleanNarrativeText() {
  const meta = _buildDellMetadata();
  const ws = dellState.lastDesign?.workload_summary || {};
  const ag = dellState.lastDesign?.agents || {};
  const bd = dellState.infrastructureBreakdown || {};
  const narr = dellState.lastDesign?.justification_narrative || {};
  const impl = dellState.lastDesign?.implementation_estimate || bd.implementation || {};
  const items = _getActiveBomItems();
  const links = dellState.lastDesign?.official_links || [];

  const sitActual = narr.situacion_actual || (
    `El cliente ${meta.company} opera actualmente ${ws.vm_count || 0} máquinas virtuales (${ws.vcpus || 0} vCPUs, ${ws.ram_gb || 0} GB RAM) y ${ws.storage_used_tb || 0} TB útiles a ${Number(ws.estimated_iops || 0).toLocaleString()} IOPS.`
  );
  const critCrec = narr.criterio_crecimiento || (
    `El dimensionamiento considera un crecimiento del ${ws.growth_pct ?? 25}% bajo disponibilidad ${meta.redundancy}.`
  );
  const solProp = narr.solucion_propuesta || (
    `Se propone ${ag.compute?.verdict || "cómputo PowerEdge 16G"}, ${ag.storage?.verdict || "almacenamiento NVMe"} y ${ag.protection_net?.verdict || "protección y red 25GbE"}.`
  );

  const lines = [
    `JUSTIFICACIÓN TÉCNICA DE LA SOLUCIÓN — ${meta.company.toUpperCase()}`,
    `Proyecto: ${meta.project} (Ref. ${meta.quote_id} | Redundancia ${meta.redundancy} | Entrega est. ${meta.delivery_weeks})`,
    ``,
    `1. Situación Actual y Hallazgos de Carga`,
    sitActual,
    ``,
    `2. Criterio de Dimensionamiento y Crecimiento`,
    critCrec,
    ``,
    `3. Solución Propuesta y Conectividad`,
    solProp,
    `• Espacio y energía verificada: ${ws.total_rack_u || 0}U en rack · ${((ws.total_watts || 0) / 1000).toFixed(1)} kW · ${bd.rack_power?.btu_hr || Math.round((ws.total_watts || 0) * 3.412)} BTU/h.`,
    ...(bd.rack_power?.pdu_compatibility ? [`• Compatibilidad eléctrica: ${bd.rack_power.pdu_compatibility}.`] : []),
    ``,
    `4. Estimado de Implementación (2 Ingenieros de Nivel Medio)`,
    impl.summary || `2 ingenieros nivel medio: ${impl.total_team_hours || 0} horas estimadas.`,
    ...(Array.isArray(impl.phases) && impl.phases.length
      ? impl.phases.map((p) => `• ${p.label}: ${p.team_hours} hrs en sitio (${p.man_hours} HH)`)
      : []),
    ``,
    `5. Resumen de Partidas para Cotización`,
    ...items.map((it, idx) => `${idx + 1}. ${it.qty || 1} ${it.unit || "pza"} — ${it.model || it.part_number}: ${it.description || ""}`),
  ];

  if (links.length) {
    lines.push(``, `6. Referencias Oficiales Dell`);
    links.forEach((l) => {
      lines.push(`• ${l.model}: ${l.doc_url || l.infohub_url || ""}`);
    });
  }
  return {
    fullText: lines.join("\n"),
    sitActual,
    critCrec,
    solProp,
    implSummary: impl.summary || "",
  };
}

function buildDellHandoffContext() {
  const box = document.getElementById("dell-handoff-context");
  if (!box) return;
  const built = _buildCleanNarrativeText();
  box.value = built.fullText;
}

function copyDellHandoffContext() {
  const box = document.getElementById("dell-handoff-context");
  if (!box || !box.value.trim()) {
    buildDellHandoffContext();
  }
  const text = box?.value || "";
  if (!text) return;
  navigator.clipboard?.writeText(text).then(() => {
    _appendDellLog("📋 Contexto técnico copiado al portapapeles.", "#34D399");
    alert("Contexto copiado al portapapeles.");
  }).catch(() => {
    box.select();
    document.execCommand("copy");
    alert("Contexto copiado al portapapeles.");
  });
}

async function handoffDellToQuoteEngine() {
  const activeItems = _getActiveBomItems();
  if (!activeItems.length && !(dellState.lastAuditResult?.audited_quote_preview?.priced_items || []).length) {
    alert("Primero ejecuta el Consorcio Multiagente para tener la arquitectura y contexto Dell.");
    return;
  }
  const box = document.getElementById("dell-handoff-context");
  if (box && !box.value.trim()) buildDellHandoffContext();
  const meta = _buildDellMetadata();
  const designPayload = { ...(dellState.lastDesign || {}), bom_items: activeItems };
  const authChk = document.getElementById("osc-handoff-authorize");
  const compChk = document.getElementById("osc-handoff-complementary");
  const currSel = document.getElementById("osc-handoff-currency");
  const discEl = document.getElementById("osc-handoff-discount");
  const useAudited = Boolean(dellState.lastAuditResult?.audited_quote_preview?.priced_items?.length) && (authChk ? authChk.checked : true);

  try {
    const resp = await fetch(`${API_BASE}/api/dell/prepare-datacenter-handoff`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dell_design: designPayload,
        metadata: meta,
        audit_result: useAudited ? dellState.lastAuditResult : null,
        options: {
          use_audited_prices: useAudited,
          discount_pct: parseFloat(discEl?.value || "0") || 0,
          override_currency: currSel?.value || meta.currency,
          include_complementary: compChk ? compChk.checked : true,
          authorized_with_warnings: useAudited && dellState.lastAuditResult?.validation_status !== "VALIDACIÓN EXITOSA",
          diagram_b64: dellState.diagramBase64 || null,
        },
      }),
    });
    const handoffPayload = await resp.json();
    if (!resp.ok) throw new Error(handoffPayload.detail || "No se pudo preparar el pase al Cotizador");
    if (String(dellState.alias || "").trim()) {
      handoffPayload.alias = dellState.alias.trim();
    }
    localStorage.setItem("mtnet_dell_handoff_proposal", JSON.stringify(handoffPayload));
    window.location.href = "/datacenter?from_dell=1";
  } catch (err) {
    alert(`Error preparando pase al Cotizador TI: ${err.message}`);
  }
}

function _updateDellVectorBadge(stats) {
  const badge = document.getElementById("dell-vector-stats-badge");
  if (!badge || !stats) return;
  const total = Number(stats.total_vectors || 0);
  const mdl = Array.isArray(stats.embedding_models) && stats.embedding_models.length ? stats.embedding_models[0] : "local";
  badge.textContent = `🧠 BD Vectorial: ${total} vectores (${mdl})`;
}

async function refreshDellVectorStats() {
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/stats?domain=dell`);
    if (resp.ok) _updateDellVectorBadge(await resp.json());
  } catch (_) {}
}

async function uploadDellVectorDoc() {
  const input = document.getElementById("dell-vector-doc-file");
  const statusEl = document.getElementById("dell-vector-upload-status");
  if (!input?.files?.length) {
    alert("Selecciona un PDF, TXT, MD o HTML oficial (ej. guía de Dell Info Hub) para indexarlo.");
    return;
  }
  const fd = new FormData();
  fd.append("file", input.files[0]);
  fd.append("domain", "dell");
  if (statusEl) {
    statusEl.style.color = "#1D4ED8";
    statusEl.textContent = "⏳ Indexando documento en BD Vectorial...";
  }
  try {
    const resp = await fetch(`${API_BASE}/api/knowledge/vectors/upload-doc`, { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo indexar el documento");
    if (data.vector_stats) _updateDellVectorBadge(data.vector_stats);
    if (statusEl) {
      statusEl.style.color = "#065F46";
      statusEl.textContent = `✅ ${data.filename}: ${data.chunks_created || 0} chunks indexados (${data.embedding_model || "vector"}).`;
    }
    _appendDellLog(`🧠 Documento '${data.filename}' indexado en BD Vectorial (${data.chunks_created || 0} chunks).`, "#34D399");
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = "#DC2626";
      statusEl.textContent = `❌ ${err.message}`;
    }
  }
}

window.addEventListener("DOMContentLoaded", () => {
  refreshDellVectorStats();
});

function _svgToPngDataUrl(svgString, width = 1400, height = 820) {
  return new Promise((resolve) => {
    try {
      const img = new Image();
      const svgBlob = new Blob([svgString], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(svgBlob);
      img.onload = () => {
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(0, 0, width, height);
        ctx.drawImage(img, 0, 0, width, height);
        URL.revokeObjectURL(url);
        resolve(canvas.toDataURL("image/png"));
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        resolve(null);
      };
      img.src = url;
    } catch (_) {
      resolve(null);
    }
  });
}

function renderFormalDellDiagram() {
  const wrap = document.getElementById("dell-formal-diagram-wrap");
  if (!wrap) return;
  if (!dellState.lastDesign && !dellState.bomItems.length) {
    wrap.innerHTML = `<div style="padding:24px;text-align:center;color:#64748B;font-size:12px;">Ejecuta el Consorcio Multiagente para generar el diagrama técnico formal.</div>`;
    return;
  }

  const meta = _buildDellMetadata();
  const ws = dellState.lastDesign?.workload_summary || {};
  const bd = dellState.infrastructureBreakdown || {};
  const net = bd.networking || {};
  const rp = bd.rack_power || {};
  const ag = dellState.lastDesign?.agents || {};

  const computeTxt = escapeHtml((bd.compute?.summary || ag.compute?.verdict || "PowerEdge 17G").slice(0, 62));
  const idracTxt = escapeHtml(bd.compute?.idrac || "iDRAC10 Ent.");
  const cpuLineTxt = bd.compute?.generation === "17G"
    ? "Dual Intel Xeon 6 (17G) · RAM DDR5 · BOSS-N1 RAID1"
    : "Dual Intel Xeon Scalable · RAM DDR5 · BOSS-N1 RAID1";
  const stgBd = bd.storage || {};
  const isLocalHci = Boolean(
    stgBd.is_local_hci ||
      (!net.has_external_storage && /local|hci|vsan|nutanix|sds|raid/i.test(String(stgBd.summary || "")))
  );
  const sdsPlatTxt = escapeHtml(stgBd.sds_platform || "SDS / HCI Distribuido (Pass-Through NVMe)");
  const storageTxt = escapeHtml((stgBd.summary || ag.storage?.verdict || "Almacenamiento NVMe").slice(0, 62));
  const backupTxt = escapeHtml((bd.backup?.summary || "PowerProtect DD/DM").slice(0, 52));
  const isPpOnePair = Boolean(bd.backup?.is_powerprotect_one_pair);
  const backupApps = Array.isArray(bd.backup?.appliances) ? bd.backup.appliances : [];
  const postDedupTb = ws.backup_post_dedup_tb || bd.backup?.sizing_math?.post_dedup_active_tb || 0;
  const licTxt = escapeHtml((bd.licensing?.summary || "Licenciamiento / BYOL").slice(0, 56));
  const uplinksN = net.client_uplinks || 4;
  const dacN = net.dac_25g_cables || 0;
  const om4Int = net.internal_om4_cables || 0;
  const intLinkTxt = dacN > 0 ? `${dacN}x Cobre DAC 25GbE` : `${om4Int}x Fibra OM4 25GbE`;
  const oobN = net.oob_cat6a || 4;
  const c13N = rp.c13_c14_cords || 0;
  const c19N = rp.c19_c20_cords || 0;
  const pduTxt = `${rp.pdus || 2}x PDUs 0U (Ruta A + B) · ${c13N}x IEC C13-C14${c19N ? ` + ${c19N}x C19-C20` : ""}`;
  const hasTor = (net.summary || "").toLowerCase().includes("powerswitch");
  const swModelDisp = escapeHtml(net.switch_model || "POWERSWITCH S5248F-ON");
  const swQtyDisp = Number(net.switch_qty || 2);

  const backupInnerSvg = isPpOnePair
    ? `<rect x="795" y="366" width="270" height="30" rx="4" fill="#FFFFFF" stroke="#8B5CF6"/>
       <text x="930" y="380" fill="#0F172A" font-size="10.5" font-weight="700" text-anchor="middle">Appliance 1: 1x DM5510 (1U Gestión)</text>
       <text x="930" y="392" fill="#5B21B6" font-size="9" text-anchor="middle">Orquestación PowerProtect Data Manager</text>
       <rect x="795" y="403" width="270" height="30" rx="4" fill="#FFFFFF" stroke="#7C3AED"/>
       <text x="930" y="417" fill="#0F172A" font-size="10.5" font-weight="700" text-anchor="middle">Appliance 2: 1x DD6410 (2U Storage)</text>
       <text x="930" y="429" fill="#5B21B6" font-size="9" text-anchor="middle">Data Domain · Retention Lock · DD Boost</text>
       <text x="930" y="450" fill="#4C1D95" font-size="9.5" font-weight="700" text-anchor="middle">PowerProtect One (3U) · ${postDedupTb ? `${postDedupTb} TB post-dedup` : "25GbE Interconnect"}</text>`
    : (backupApps.length >= 2
        ? `<text x="930" y="376" fill="#0F172A" font-size="11" font-weight="700" text-anchor="middle">${escapeHtml(backupApps.map((a) => `${a.qty}x ${a.model}`).join(" + ").slice(0, 46))}</text>
           <text x="930" y="398" fill="#334155" font-size="10.5" text-anchor="middle">Orquestación PowerProtect Data Manager</text>
           <text x="930" y="416" fill="#334155" font-size="10.5" text-anchor="middle">Inmutabilidad Retention Lock + DD Boost</text>
           <text x="930" y="438" fill="#5B21B6" font-size="10" font-weight="700" text-anchor="middle">${postDedupTb ? `Active Tier: ${postDedupTb} TB post-dedup` : "Cyber Recovery Vault Ready"}</text>`
        : `<text x="930" y="378" fill="#0F172A" font-size="11" font-weight="700" text-anchor="middle">${backupTxt}</text>
           <text x="930" y="400" fill="#334155" font-size="10.5" text-anchor="middle">Inmutabilidad Retention Lock</text>
           <text x="930" y="418" fill="#334155" font-size="10.5" text-anchor="middle">Deduplicación en origen DD Boost</text>`);

  const svg = `<svg id="dell-formal-diagram-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 660" width="100%" style="max-width:1120px;display:block;margin:0 auto;font-family:'Segoe UI',Arial,sans-serif;">
    <defs>
      <marker id="arrBlue" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,1 L7,4 L0,7 Z" fill="#0057FE"/></marker>
      <marker id="arrAmber" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,1 L7,4 L0,7 Z" fill="#D97706"/></marker>
      <marker id="arrTeal" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,1 L7,4 L0,7 Z" fill="#0D9488"/></marker>
    </defs>

    <!-- Marco exterior y encabezado formal de ingeniería -->
    <rect x="4" y="4" width="1112" height="652" rx="8" fill="#FFFFFF" stroke="#0F172A" stroke-width="2"/>
    <rect x="4" y="4" width="1112" height="54" rx="8" fill="#0A1128"/>
    <rect x="4" y="44" width="1112" height="14" fill="#0A1128"/>
    <text x="24" y="28" fill="#FFFFFF" font-size="15" font-weight="700">DIAGRAMA TÉCNICO DE ARQUITECTURA E INTERCONEXIÓN — DELL TECHNOLOGIES</text>
    <text x="24" y="47" fill="#93C5FD" font-size="11">${escapeHtml(meta.company)} | ${escapeHtml(meta.project)} | Folio: ${escapeHtml(meta.quote_id)} | Redundancia ${escapeHtml(meta.redundancy)}</text>
    <text x="1092" y="34" fill="#38BDF8" font-size="12" font-weight="700" text-anchor="end">${ws.total_rack_u || 0}U · ${((ws.total_watts || 0) / 1000).toFixed(1)} kW · ${rp.btu_hr || 0} BTU/h</text>

    <!-- CAPA 1: INFRAESTRUCTURA DEL CLIENTE -->
    <rect x="260" y="76" width="600" height="68" rx="6" fill="#F8FAFC" stroke="#334155" stroke-width="1.8" stroke-dasharray="6,3"/>
    <text x="560" y="99" fill="#0F172A" font-size="13" font-weight="700" text-anchor="middle">INFRAESTRUCTURA CORE / SWITCHES EXISTENTES DEL CLIENTE</text>
    <text x="560" y="118" fill="#475569" font-size="11" text-anchor="middle">Puertos ópticos 25GbE / Distribución LAN &amp; WAN · Red de Gestión OOB</text>
    <text x="560" y="134" fill="#0369A1" font-size="10.5" font-weight="700" text-anchor="middle">Carga migrada: ${ws.vm_count || 0} VMs · ${ws.vcpus || 0} vCPUs · ${ws.ram_gb || 0} GB RAM · ${ws.storage_used_tb || 0} TB</text>

    <!-- Uplinks Fibra 25GbE hacia Cliente -->
    <line x1="420" y1="144" x2="420" y2="196" stroke="#D97706" stroke-width="2.6"/>
    <line x1="432" y1="144" x2="432" y2="196" stroke="#D97706" stroke-width="2.6"/>
    <line x1="688" y1="144" x2="688" y2="196" stroke="#D97706" stroke-width="2.6"/>
    <line x1="700" y1="144" x2="700" y2="196" stroke="#D97706" stroke-width="2.6"/>
    <rect x="448" y="154" width="224" height="30" rx="4" fill="#FFFBEB" stroke="#F59E0B"/>
    <text x="560" y="168" fill="#92400E" font-size="10.5" font-weight="700" text-anchor="middle">${uplinksN}x Uplinks Fibra OM4 + SFP28 25GbE</text>
    <text x="560" y="180" fill="#B45309" font-size="9.5" text-anchor="middle">Enlace óptico dedicado a Red del Cliente</text>

    <!-- CAPA 2: RED TOR (POWERSWITCH VLT) -->
    <rect x="130" y="196" width="860" height="80" rx="6" fill="#EFF6FF" stroke="#0057FE" stroke-width="2"/>
    <text x="560" y="216" fill="#1E3A8A" font-size="12.5" font-weight="700" text-anchor="middle">${hasTor ? `CAPA DE RED TOR — ${swQtyDisp}x DELL ${swModelDisp} (VLT)` : "PARCHEO DIRECTO 25GbE HACIA INFRAESTRUCTURA DEL CLIENTE"}</text>
    <rect x="160" y="226" width="320" height="36" rx="4" fill="#FFFFFF" stroke="#2563EB"/>
    <text x="320" y="242" fill="#0F172A" font-size="11" font-weight="700" text-anchor="middle">Switch ToR A · 48p 25GbE SFP28 + 4p 100GbE</text>
    <text x="320" y="255" fill="#475569" font-size="9.5" text-anchor="middle">PSU 1+1 · OS10 Enterprise · OOB Cat6A</text>
    <rect x="640" y="226" width="320" height="36" rx="4" fill="#FFFFFF" stroke="#2563EB"/>
    <text x="800" y="242" fill="#0F172A" font-size="11" font-weight="700" text-anchor="middle">Switch ToR B · 48p 25GbE SFP28 + 4p 100GbE</text>
    <text x="800" y="255" fill="#475569" font-size="9.5" text-anchor="middle">PSU 1+1 · OS10 Enterprise · OOB Cat6A</text>
    <!-- ISL VLTi 100GbE DAC -->
    <line x1="480" y1="240" x2="640" y2="240" stroke="#0F172A" stroke-width="3"/>
    <line x1="480" y1="248" x2="640" y2="248" stroke="#0F172A" stroke-width="3"/>
    <rect x="502" y="229" width="116" height="28" rx="4" fill="#0F172A"/>
    <text x="560" y="242" fill="#FFFFFF" font-size="9.5" font-weight="700" text-anchor="middle">2x 100GbE VLTi</text>
    <text x="560" y="252" fill="#38BDF8" font-size="9" text-anchor="middle">Cobre DAC QSFP28</text>

    <!-- Líneas Cobre DAC / OM4 hacia Cómputo, Storage y Backup -->
    <line x1="250" y1="276" x2="250" y2="332" stroke="#0D9488" stroke-width="2.4"/>
    <line x1="350" y1="276" x2="350" y2="332" stroke="#0D9488" stroke-width="2.4"/>
    <line x1="560" y1="276" x2="560" y2="332" stroke="#0D9488" stroke-width="2.4"/>
    <line x1="870" y1="276" x2="870" y2="332" stroke="#0D9488" stroke-width="2.4"/>
    <rect x="430" y="292" width="260" height="24" rx="4" fill="#CCFBF1" stroke="#0D9488"/>
    <text x="560" y="308" fill="#115E59" font-size="10" font-weight="700" text-anchor="middle">${intLinkTxt} (Intra-Rack) + ${oobN}x Cat6A OOB</text>

    <!-- CAPA 3: CÓMPUTO, ALMACENAMIENTO Y PROTECCIÓN -->
    <!-- Cómputo -->
    <rect x="40" y="332" width="380" height="150" rx="6" fill="#F0F9FF" stroke="#007DB8" stroke-width="2"/>
    <text x="230" y="354" fill="#0369A1" font-size="12.5" font-weight="700" text-anchor="middle">CLÚSTER DE CÓMPUTO / VIRTUALIZACIÓN</text>
    <text x="230" y="375" fill="#0F172A" font-size="11.5" font-weight="700" text-anchor="middle">${computeTxt}</text>
    <text x="230" y="395" fill="#334155" font-size="10.5" text-anchor="middle">${cpuLineTxt}</text>
    <text x="230" y="412" fill="#334155" font-size="10.5" text-anchor="middle">4p 25GbE SFP28 (OCP 3.0 + PCIe) + ${idracTxt}</text>
    <rect x="60" y="424" width="340" height="24" rx="4" fill="#E0F2FE" stroke="#7DD3FC"/>
    <text x="230" y="440" fill="#0C4A6E" font-size="10" font-weight="700" text-anchor="middle">SO/Hipervisor: ${licTxt}</text>
    <text x="230" y="468" fill="#475569" font-size="10" text-anchor="middle">Fuentes 1+1 Titanium (Ruta A + Ruta B)</text>

    <!-- Almacenamiento -->
    <rect x="440" y="332" width="320" height="150" rx="6" fill="#ECFDF5" stroke="#059669" stroke-width="2" ${isLocalHci ? 'stroke-dasharray="5,3"' : ""}/>
    ${isLocalHci ? `<line x1="420" y1="407" x2="440" y2="407" stroke="#059669" stroke-width="2.5"/><text x="430" y="399" fill="#065F46" font-size="8.5" font-weight="700" text-anchor="middle">SDS</text>` : ""}
    <text x="600" y="354" fill="#065F46" font-size="12.5" font-weight="700" text-anchor="middle">${isLocalHci ? "ALMACENAMIENTO VIRTUALIZADO (EN NODOS)" : "ALMACENAMIENTO EMPRESARIAL"}</text>
    <text x="600" y="376" fill="#0F172A" font-size="11" font-weight="700" text-anchor="middle">${storageTxt}</text>
    <text x="600" y="397" fill="#334155" font-size="10.5" text-anchor="middle">${isLocalHci ? sdsPlatTxt : "Doble Controladora Activo-Activo NVMe"}</text>
    <text x="600" y="415" fill="#334155" font-size="10.5" text-anchor="middle">${isLocalHci ? "Backplane NVMe directo en nodos (sin SAN externa)" : "Módulos I/O 25GbE · Reducción de datos inline"}</text>
    <text x="600" y="438" fill="#047857" font-size="10.5" font-weight="700" text-anchor="middle">Objetivo: ${ws.required_usable_tb || 0} TB usables · ${Number(ws.effective_iops || ws.estimated_iops || 0).toLocaleString()} IOPS</text>
    <text x="600" y="468" fill="#475569" font-size="10" text-anchor="middle">${isLocalHci ? "Replicación distribuida por Red ToR 25GbE" : "Fuentes Redundantes A+B · Multipath MPIO"}</text>

    <!-- Protección de Datos -->
    <rect x="780" y="332" width="300" height="150" rx="6" fill="#F5F3FF" stroke="#7C3AED" stroke-width="2"/>
    <text x="930" y="354" fill="#5B21B6" font-size="12.5" font-weight="700" text-anchor="middle">PROTECCIÓN &amp; CYBER RECOVERY</text>
    ${backupInnerSvg}
    <text x="930" y="468" fill="#475569" font-size="10" text-anchor="middle">Conectividad 25GbE DAC + PSU A+B</text>

    <!-- CAPA 4: ENERGÍA, PDUs Y CABLEADO ELÉCTRICO COMPATIBLE -->
    <line x1="230" y1="482" x2="230" y2="520" stroke="#DC2626" stroke-width="2" stroke-dasharray="4,2"/>
    <line x1="600" y1="482" x2="600" y2="520" stroke="#DC2626" stroke-width="2" stroke-dasharray="4,2"/>
    <line x1="930" y1="482" x2="930" y2="520" stroke="#DC2626" stroke-width="2" stroke-dasharray="4,2"/>

    <rect x="40" y="520" width="1040" height="68" rx="6" fill="#FEF2F2" stroke="#DC2626" stroke-width="1.8"/>
    <text x="560" y="542" fill="#991B1B" font-size="12" font-weight="700" text-anchor="middle">SUBSISTEMA DE ENERGÍA REDUNDANTE EN RACK (RUTA A + RUTA B)</text>
    <text x="560" y="560" fill="#0F172A" font-size="11" font-weight="700" text-anchor="middle">${escapeHtml(pduTxt)}</text>
    <text x="560" y="576" fill="#475569" font-size="10" text-anchor="middle">${escapeHtml(rp.pdu_compatibility || "Compatibilidad de salidas IEC C13/C19 validada contra fuentes redundantes")}</text>

    <!-- Leyenda / Pie de plano -->
    <rect x="40" y="600" width="1040" height="40" rx="5" fill="#F8FAFC" stroke="#CBD5E1"/>
    <line x1="60" y1="620" x2="95" y2="620" stroke="#0D9488" stroke-width="3"/><text x="103" y="624" fill="#334155" font-size="10.5">Cobre DAC 25G/100G + Cat6A</text>
    <line x1="305" y1="620" x2="340" y2="620" stroke="#D97706" stroke-width="3"/><text x="348" y="624" fill="#334155" font-size="10.5">Fibra OM4 + SFP28 25GbE (Uplinks Cliente)</text>
    <line x1="625" y1="620" x2="660" y2="620" stroke="#DC2626" stroke-width="2.5" stroke-dasharray="4,2"/><text x="668" y="624" fill="#334155" font-size="10.5">Alimentación A+B (IEC C13-C14 / C19-C20)</text>
    <text x="1065" y="624" fill="#64748B" font-size="10" font-weight="700" text-anchor="end">MTnet Engineering</text>
  </svg>`;

  dellState.formalDiagramSvg = svg;
  wrap.innerHTML = svg;
  _svgToPngDataUrl(svg, 1400, 825).then((pngUrl) => {
    if (pngUrl) {
      dellState.diagramBase64 = pngUrl;
      const st = document.getElementById("dell-render-status");
      if (st && !st.textContent.includes("Render IA")) {
        st.textContent = "✅ Diagrama técnico formal listo (se adjunta a Word/PPTX y puedes descargarlo en PNG/SVG).";
      }
    }
  });
}

async function downloadFormalDellDiagram(fmt = "png") {
  if (!dellState.formalDiagramSvg) {
    renderFormalDellDiagram();
  }
  if (!dellState.formalDiagramSvg) {
    alert("Primero ejecuta el Consorcio Multiagente para generar el diagrama técnico.");
    return;
  }
  const qid = (_buildDellMetadata().quote_id || "DELL-A01").replace(/[^A-Za-z0-9_-]+/g, "_");
  if (fmt === "svg") {
    const blob = new Blob([dellState.formalDiagramSvg], { type: "image/svg+xml;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${qid}_Diagrama_Tecnico_Dell.svg`;
    a.click();
    return;
  }
  const pngUrl = dellState.diagramBase64 || await _svgToPngDataUrl(dellState.formalDiagramSvg, 1600, 940);
  if (!pngUrl) {
    alert("No se pudo convertir el diagrama a PNG; intenta descargar en formato SVG.");
    return;
  }
  const a = document.createElement("a");
  a.href = pngUrl;
  a.download = `${qid}_Diagrama_Tecnico_Dell.png`;
  a.click();
}

async function downloadDellDeliverable(fmt) {
  const activeItems = _getActiveBomItems();
  if (!activeItems.length) {
    alert("Primero ejecuta el Consorcio Multiagente para generar el BOM Dell.");
    return;
  }
  const designPayload = { ...(dellState.lastDesign || {}), bom_items: activeItems };
  const meta = _buildDellMetadata();
  if (dellState.diagramBase64) {
    meta.annexes = { ...(meta.annexes || {}), architecture_diagram_base64: dellState.diagramBase64 };
  }
  const resp = await fetch(`${API_BASE}/api/dell/generate/${fmt}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dell_design: designPayload, metadata: meta, annexes: meta.annexes || {} }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    alert(err.detail || "No se pudo generar el entregable.");
    return;
  }
  const blob = await resp.blob();
  const ext = { excel: "xlsm", word: "docx", pptx: "pptx", all: "zip" }[fmt] || "zip";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${meta.quote_id || "DELL-A01"}_Dell.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

async function generateDell3DRender() {
  if (!dellState.bomItems.length) {
    alert("Primero genera el BOM Dell en el Paso 2.");
    return;
  }
  const stEl = document.getElementById("dell-render-status");
  if (stEl) stEl.textContent = "⏳ Generando diagrama técnico ilustrado con IA...";
  try {
    const resp = await fetch(`${API_BASE}/api/generate-diagram-image`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: "technical",
        payload: { metadata: _buildDellMetadata(), items: dellState.bomItems },
      }),
    });
    const data = await resp.json();
    const imgUrl = data.image_data_url || (data.image_base64 ? `data:image/png;base64,${data.image_base64}` : "");
    if (!resp.ok || !imgUrl) throw new Error(data.detail || "No se generó imagen");
    dellState.diagramBase64 = imgUrl;
    const img = document.getElementById("dell-render-preview");
    if (img) {
      img.src = imgUrl;
      img.style.display = "block";
    }
    if (stEl) stEl.textContent = "✅ Render IA técnico generado (también se incluirá en Word/PPTX).";
  } catch (err) {
    if (stEl) stEl.textContent = `❌ ${err.message}`;
  }
}

function confirmNewDellProject() {
  if (!confirm("¿Iniciar un nuevo diseño Dell Technologies?")) return;
  dellState.projectId = null;
  dellState.workloadSource = null;
  dellState.lastDesign = null;
  dellState.bomItems = [];
  dellState.disaggregatedBom = [];
  dellState.infrastructureBreakdown = null;
  dellState.oscGuide = null;
  dellState.oscChecked = {};
  dellState.lastAuditResult = null;
  dellState.diagramBase64 = null;
  dellState.formalDiagramSvg = null;
  dellState.approvedOverrides = {};
  dellState.pendingRefinement = null;
  dellState.projectId = null;
  dellState.manualAlias = false;
  dellState.manualFolio = false;
  if (document.getElementById("dell-company")) document.getElementById("dell-company").value = "";
  if (document.getElementById("dell-project")) document.getElementById("dell-project").value = "";
  const freshFolio = window.MTnetProjects ? window.MTnetProjects.calculateFolio("") : "DELL-A01";
  if (document.getElementById("dell-quote-id")) document.getElementById("dell-quote-id").value = freshFolio;
  dellState.alias = window.MTnetProjects ? window.MTnetProjects.composeSaveName(freshFolio, "") : freshFolio;
  if (document.getElementById("dell-alias")) document.getElementById("dell-alias").value = dellState.alias;
  const oscWrap = document.getElementById("dell-osc-guide-wrap");
  if (oscWrap) oscWrap.innerHTML = `<div style="color:#64748B;">Ejecuta el Consorcio Multiagente o importa un Excel OSC para ver la lista paso a paso de módulos.</div>`;
  const auditRes = document.getElementById("dell-osc-audit-result");
  if (auditRes) auditRes.style.display = "none";
  _updateOscProgressBadge();
  const imgWrap = document.getElementById("dell-workload-img-wrap");
  if (imgWrap) imgWrap.style.display = "none";
  const resBox = document.getElementById("dell-research-agents-box");
  if (resBox) resBox.style.display = "none";
  const wlFile = document.getElementById("dell-workload-file");
  if (wlFile) wlFile.value = "";
  const wlStatus = document.getElementById("dell-workload-status");
  if (wlStatus) {
    wlStatus.style.color = "#0369A1";
    wlStatus.textContent = "Sin archivo cargado (sube RVTools/LiveOptics, imagen o captura métricas manualmente abajo).";
  }
  _renderDellBomTable();
  _renderDellImplementationHours(null);
  _renderDellDisaggregatedInfra();
  renderFormalDellDiagram();
  goToDellStep(1);
}

async function saveCurrentDellProject() {
  const meta = _buildDellMetadata();
  if (!String(dellState.alias || "").trim()) {
    dellState.alias = window.MTnetProjects ? window.MTnetProjects.composeSaveName(meta.quote_id, document.getElementById("dell-project")?.value || meta.project) : meta.quote_id;
    const aEl = document.getElementById("dell-alias");
    if (aEl) aEl.value = dellState.alias;
  }
  const payload = {
    id: dellState.projectId,
    project_id: dellState.projectId,
    alias: dellState.alias || "",
    metadata: { ...meta, module: "dell_architect" },
    items: dellState.bomItems,
    dell_state: { inputs: _collectDellPayload(), lastDesign: dellState.lastDesign, diagramBase64: dellState.diagramBase64, oscChecked: dellState.oscChecked },
  };
  try {
    const resp = await fetch(`${API_BASE}/api/projects`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo guardar");
    dellState.projectId = data.id || data.project?.id || dellState.projectId;
    if (typeof data.alias === "string") dellState.alias = data.alias;
    alert(`✅ Diseño Dell guardado en la plataforma. Folio: ${data.quote_id || ""}${dellState.alias ? ` (${dellState.alias})` : ""}`);
  } catch (err) {
    alert(`Error guardando: ${err.message}`);
  }
}

let cachedSavedDellProjects = [];

function filterSavedDellProjects(val) {
  const q = (val || "").toLowerCase().trim();
  const filtered = q
    ? cachedSavedDellProjects.filter((p) =>
        window.MTnetProjects
          ? window.MTnetProjects.matchesSearch(p, q)
          : (p.alias || "").toLowerCase().includes(q) || (p.quote_id || "").toLowerCase().includes(q) || (p.company || "").toLowerCase().includes(q) || (p.project || "").toLowerCase().includes(q)
      )
    : cachedSavedDellProjects;
  renderSavedDellList(filtered);
}

window._onMtDellProjectRenamed = function (pid, res) {
  cachedSavedDellProjects = cachedSavedDellProjects.map((item) =>
    item.id === pid ? { ...item, alias: res.alias ?? item.alias ?? "", project: res.project || item.project, updated_at: res.updated_at || item.updated_at } : item
  );
  if (dellState.projectId === pid) {
    dellState.alias = res.alias || "";
    const aEl = document.getElementById("dell-alias");
    if (aEl) aEl.value = dellState.alias;
    dellState.manualAlias = window.MTnetProjects
      ? !window.MTnetProjects.isAutoSaveName(dellState.alias, document.getElementById("dell-quote-id")?.value, res.project || document.getElementById("dell-project")?.value, false)
      : Boolean(dellState.alias);
    if (res.project) {
      const el = document.getElementById("dell-project");
      if (el) el.value = res.project;
    }
  }
  filterSavedDellProjects(document.getElementById("input-search-dell-projects")?.value || "");
};

function renderSavedDellList(list) {
  const listEl = document.getElementById("saved-dell-list");
  if (!listEl) return;
  if (!list.length) {
    listEl.innerHTML = `<div style="color:#64748B;">No hay proyectos guardados.</div>`;
    return;
  }
  listEl.innerHTML = list.map((p) => {
    const aliasBadge = window.MTnetProjects ? window.MTnetProjects.buildAliasBadgeHtml(p) : "";
    const renameBtn = window.MTnetProjects ? window.MTnetProjects.buildRenameButtonHtml(p.id) : "";
    const renameEditor = window.MTnetProjects ? window.MTnetProjects.buildRenameEditorHtml(p, "_onMtDellProjectRenamed") : "";
    return `
    <div style="padding:10px 12px;border:1px solid #CBD5E1;border-radius:8px;background:#FFFFFF;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
        <div style="flex:1;min-width:0;">${aliasBadge}<div><strong>${escapeHtml(p.quote_id)}</strong> — ${escapeHtml(p.company)}</div><div style="font-size:11.5px;color:#64748B;">${escapeHtml(p.project)} · ${p.items_count} partidas</div></div>
        <div style="display:flex;gap:6px;align-items:center;">
          ${renameBtn}
          <button type="button" onclick="loadSavedDellProject('${p.id}')" style="background:#007DB8;color:#FFFFFF;border:none;border-radius:6px;padding:6px 12px;font-weight:700;cursor:pointer;">Cargar</button>
          <button type="button" onclick="deleteSavedDellProject('${p.id}', event)" style="background:#FFFFFF;color:#DC2626;border:1px solid #FECACA;border-radius:6px;padding:5px 8px;cursor:pointer;" title="Eliminar proyecto">🗑️</button>
        </div>
      </div>
      ${renameEditor}
    </div>`;
  }).join("");
}

async function openSavedDellProjects() {
  const modal = document.getElementById("modal-saved-dell");
  const listEl = document.getElementById("saved-dell-list");
  modal.style.display = "flex";
  listEl.innerHTML = "Cargando...";
  try {
    const resp = await fetch(`${API_BASE}/api/projects`);
    const data = await resp.json();
    cachedSavedDellProjects = data.projects || [];
    filterSavedDellProjects(document.getElementById("input-search-dell-projects")?.value || "");
  } catch (err) {
    listEl.innerHTML = `Error: ${escapeHtml(err.message)}`;
  }
}

async function deleteSavedDellProject(pid, event) {
  if (event) event.stopPropagation();
  if (!confirm("¿Seguro que deseas eliminar este proyecto guardado?")) return;
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${pid}`, { method: "DELETE" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    await openSavedDellProjects();
  } catch (err) {
    alert(`Error eliminando: ${err.message}`);
  }
}

async function loadSavedDellProject(pid) {
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${pid}`);
    const data = await resp.json();
    const p = data.project || data;
    const src = (p && p.payload && typeof p.payload === "object") ? p.payload : p;
    dellState.projectId = p.id || pid;
    dellState.alias = p.alias || src.alias || "";
    const ds = src.dell_state || {};
    dellState.lastDesign = ds.lastDesign || null;
    dellState.bomItems = Array.isArray(src.items) ? src.items : [];
    dellState.disaggregatedBom = ds.lastDesign?.disaggregated_bom || [];
    dellState.infrastructureBreakdown = ds.lastDesign?.infrastructure_breakdown || null;
    dellState.oscGuide = ds.lastDesign?.osc_capture_guide || null;
    dellState.oscChecked = ds.oscChecked || {};
    dellState.diagramBase64 = ds.diagramBase64 || null;
    if (src.metadata) {
      if (src.metadata.company) document.getElementById("dell-company").value = src.metadata.company;
      if (src.metadata.project) document.getElementById("dell-project").value = src.metadata.project;
      if (src.metadata.quote_id) document.getElementById("dell-quote-id").value = src.metadata.quote_id;
    }
    const curQid = document.getElementById("dell-quote-id")?.value || src.metadata?.quote_id || "";
    const curProj = document.getElementById("dell-project")?.value || src.metadata?.project || "";
    dellState.manualAlias = window.MTnetProjects
      ? !window.MTnetProjects.isAutoSaveName(dellState.alias, curQid, curProj, false)
      : Boolean(dellState.alias);
    if (!dellState.alias && window.MTnetProjects) {
      dellState.alias = window.MTnetProjects.composeSaveName(curQid, curProj);
    }
    if (document.getElementById("dell-alias")) {
      document.getElementById("dell-alias").value = dellState.alias || "";
    }
    if (ds.lastDesign?.applied_preferences) {
      _syncPreferencesToUi(ds.lastDesign.applied_preferences);
    }
    document.getElementById("modal-saved-dell").style.display = "none";
    _renderDellBomTable();
    _renderDellImplementationHours(ds.lastDesign?.implementation_estimate || ds.lastDesign?.infrastructure_breakdown?.implementation || null);
    _renderDellDisaggregatedInfra();
    if (dellState.oscGuide) {
      _renderDellOscGuide(dellState.oscGuide);
    } else {
      refreshDellOscGuide();
    }
    _renderDellOfficialLinks(ds.lastDesign?.official_links || [], ds.lastDesign?.infohub_guidance || []);
    renderFormalDellDiagram();
    goToDellStep(2);
  } catch (err) {
    alert(`Error cargando: ${err.message}`);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const qEl = document.getElementById("dell-quote-id");
  if (qEl && (!qEl.value.trim() || /^DELL-A01$/i.test(qEl.value.trim())) && window.MTnetProjects) {
    qEl.value = window.MTnetProjects.calculateFolio(document.getElementById("dell-company")?.value || "");
  }
  autoComposeDellSaveName(false);
});
