/**
 * Redimensionamiento interactivo de columnas arrastrando el mouse sobre el encabezado (<th>).
 * Funciona de forma automática en todas las tablas de los cotizadores (/datacenter, /cabling, /cctv,
 * /dell-architect y /dc-physical), soporta re-renderizados dinámicos y persiste anchos en localStorage.
 */
(function () {
  "use strict";

  const STORAGE_PREFIX = "mtnet_col_widths_v1:";
  let activeDrag = null;
  let scheduledScan = null;

  function _getHeaderCells(table) {
    if (!table || !table.tHead || !table.tHead.rows || !table.tHead.rows.length) return [];
    const lastRow = table.tHead.rows[table.tHead.rows.length - 1];
    const cells = Array.from(lastRow.cells || []).filter((c) => c.tagName === "TH");
    return cells.length >= 2 ? cells : [];
  }

  function _getTableStorageKey(table, ths) {
    const parentId = table.parentElement && table.parentElement.id ? table.parentElement.id : "";
    const sig = ths
      .map((th) => th.id || (th.textContent || "").trim().slice(0, 18))
      .join("|");
    return `${STORAGE_PREFIX}${window.location.pathname}:${table.id || parentId}:${ths.length}:${sig}`;
  }

  function _snapshotOriginals(table, ths) {
    if (table.dataset.mtOrigSaved === "1") return;
    table.dataset.mtOrigSaved = "1";
    table.dataset.origWidth = table.style.width || "";
    table.dataset.origMinWidth = table.style.minWidth || "";
    table.dataset.origTableLayout = table.style.tableLayout || "";
    ths.forEach((th) => {
      th.dataset.origWidth = th.style.width || "";
      th.dataset.origMinWidth = th.style.minWidth || "";
    });
  }

  function _restoreSavedWidths(table, ths) {
    if (!ths.length || table.offsetParent === null) return;
    const key = _getTableStorageKey(table, ths);
    let saved = null;
    try {
      const raw = localStorage.getItem(key);
      if (raw) saved = JSON.parse(raw);
    } catch (_) {
      saved = null;
    }
    if (!Array.isArray(saved) || saved.length !== ths.length) return;
    if (saved.some((w) => typeof w !== "number" || !Number.isFinite(w) || w < 20)) return;

    _snapshotOriginals(table, ths);
    const totalW = Math.round(saved.reduce((a, b) => a + b, 0));
    table.classList.add("mt-resized");
    table.style.tableLayout = "fixed";
    table.style.minWidth = `${totalW}px`;
    table.style.width = `${totalW}px`;
    ths.forEach((th, idx) => {
      th.style.minWidth = "0px";
      th.style.width = `${Math.round(saved[idx])}px`;
    });
  }

  function _resetTableWidths(table) {
    const ths = _getHeaderCells(table);
    if (!ths.length) return;
    const key = _getTableStorageKey(table, ths);
    try {
      localStorage.removeItem(key);
    } catch (_) {}
    table.classList.remove("mt-resized");
    if (table.dataset.mtOrigSaved === "1") {
      table.style.width = table.dataset.origWidth || "";
      table.style.minWidth = table.dataset.origMinWidth || "";
      table.style.tableLayout = table.dataset.origTableLayout || "";
      ths.forEach((th) => {
        th.style.width = th.dataset.origWidth || "";
        th.style.minWidth = th.dataset.origMinWidth || "";
      });
    }
  }

  function _attachResizers(table) {
    const ths = _getHeaderCells(table);
    if (!ths.length) return;

    table.classList.add("mt-resizable-table");
    if (table.parentElement && getComputedStyle(table.parentElement).overflowY === "auto") {
      table.parentElement.style.overflowX = "auto";
    }
    _snapshotOriginals(table, ths);

    const lastIdx = ths.length - 1;
    ths.forEach((th, idx) => {
      // Omitir el tirador en una última columna vacía de acción (ej. botón "×")
      const label = (th.textContent || "").trim();
      if (idx === lastIdx && !label) return;

      if (getComputedStyle(th).position === "static") {
        th.style.position = "relative";
      }

      if (th.querySelector(":scope > .mt-col-resizer")) return;

      const handle = document.createElement("span");
      handle.className = "mt-col-resizer";
      handle.dataset.mtResizer = "1";
      handle.title = "Arrastra para hacer la columna más ancha o más angosta · Doble clic para restablecer";

      handle.addEventListener("mousedown", (ev) => {
        if (ev.button !== 0) return;
        ev.preventDefault();
        ev.stopPropagation();

        const currentThs = _getHeaderCells(table);
        const colIdx = currentThs.indexOf(th);
        if (colIdx < 0) return;

        _snapshotOriginals(table, currentThs);
        const startWidths = currentThs.map((cell) => Math.max(24, Math.round(cell.getBoundingClientRect().width)));
        const startTotalW = startWidths.reduce((a, b) => a + b, 0);

        table.classList.add("mt-resized");
        table.style.tableLayout = "fixed";
        table.style.minWidth = `${startTotalW}px`;
        table.style.width = `${startTotalW}px`;
        currentThs.forEach((cell, cIdx) => {
          cell.style.minWidth = "0px";
          cell.style.width = `${startWidths[cIdx]}px`;
        });

        handle.classList.add("active");
        document.body.style.cursor = "col-resize";
        document.body.style.userSelect = "none";

        activeDrag = {
          table,
          ths: currentThs,
          colIdx,
          handle,
          startX: ev.clientX,
          startColW: startWidths[colIdx],
          startTotalW,
          minW: colIdx === 0 && ((th.textContent || "").trim() === "#" || startWidths[colIdx] <= 42) ? 24 : 36,
        };
      });

      handle.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
      });

      handle.addEventListener("dblclick", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        _resetTableWidths(table);
      });

      th.appendChild(handle);
    });

    if (!table.classList.contains("mt-resized")) {
      _restoreSavedWidths(table, ths);
    }
  }

  function scanTables() {
    document.querySelectorAll("table").forEach((tbl) => _attachResizers(tbl));
  }

  function scheduleScan() {
    if (scheduledScan) return;
    scheduledScan = requestAnimationFrame(() => {
      scheduledScan = null;
      scanTables();
    });
  }

  document.addEventListener("mousemove", (ev) => {
    if (!activeDrag) return;
    const dx = ev.clientX - activeDrag.startX;
    const newColW = Math.max(activeDrag.minW, Math.round(activeDrag.startColW + dx));
    const delta = newColW - activeDrag.startColW;
    const newTotalW = Math.max(180, Math.round(activeDrag.startTotalW + delta));

    activeDrag.ths[activeDrag.colIdx].style.width = `${newColW}px`;
    activeDrag.table.style.minWidth = `${newTotalW}px`;
    activeDrag.table.style.width = `${newTotalW}px`;
  });

  document.addEventListener("mouseup", () => {
    if (!activeDrag) return;
    const { table, ths, handle } = activeDrag;
    activeDrag = null;
    if (handle) handle.classList.remove("active");
    document.body.style.cursor = "";
    document.body.style.userSelect = "";

    try {
      const widths = ths.map((cell) => Math.max(20, Math.round(cell.getBoundingClientRect().width)));
      localStorage.setItem(_getTableStorageKey(table, ths), JSON.stringify(widths));
    } catch (_) {}
  });

  function _ensureFallbackStyles() {
    if (document.getElementById("mt-col-resizer-fallback-style")) return;
    const hasRootCss = Array.from(document.querySelectorAll('link[rel="stylesheet"]')).some((el) =>
      String(el.getAttribute("href") || "").includes("/assets/styles.css")
    );
    if (hasRootCss) return;
    const st = document.createElement("style");
    st.id = "mt-col-resizer-fallback-style";
    st.textContent = `
      .mt-resizable-table thead th { position: relative; }
      .mt-col-resizer { position: absolute; top: 0; right: 0; width: 8px; height: 100%; cursor: col-resize; user-select: none; touch-action: none; z-index: 4; }
      .mt-col-resizer::after { content: ""; position: absolute; top: 22%; bottom: 22%; right: 2px; width: 2px; border-radius: 2px; background: rgba(148,163,184,0.45); transition: background 0.12s, width 0.12s; }
      .mt-col-resizer:hover::after, .mt-col-resizer.active::after { width: 3px; top: 10%; bottom: 10%; background: #38BDF8; }
      .mt-resizable-table.mt-resized td, .mt-resizable-table.mt-resized th { box-sizing: border-box; overflow: hidden; text-overflow: ellipsis; }
      .mt-resizable-table.mt-resized td input, .mt-resizable-table.mt-resized td select, .mt-resizable-table.mt-resized td textarea { min-width: 0 !important; max-width: 100%; box-sizing: border-box; }
    `;
    document.head.appendChild(st);
  }

  function init() {
    _ensureFallbackStyles();
    scanTables();
    const observer = new MutationObserver((mutations) => {
      for (const m of mutations) {
        if (m.type === "childList") {
          const addedOnlyResizer =
            m.addedNodes.length === 1 &&
            m.addedNodes[0].nodeType === 1 &&
            m.addedNodes[0].dataset &&
            m.addedNodes[0].dataset.mtResizer === "1";
          if (!addedOnlyResizer) {
            scheduleScan();
            return;
          }
        } else if (m.type === "attributes" && (m.attributeName === "style" || m.attributeName === "class" || m.attributeName === "open")) {
          scheduleScan();
          return;
        }
      }
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["style", "class", "open"],
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.MTnetTableResize = { scan: scanTables, reset: _resetTableWidths };
})();
