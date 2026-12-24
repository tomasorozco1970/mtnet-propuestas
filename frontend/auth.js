/**
 * MTnet Engineering Suite — Autenticación Corporativa @mtnet.com.mx (auth.js)
 * - Verifica /api/auth/me en Portal, Cotizador Data Center y Estudio de Cableado SCS
 * - Pantalla de acceso estricta @mtnet.com.mx con botón único Google OAuth (redirección directa Safari + Chrome)
 * - Letrero claro de espera de autorización del administrador + guía rápida de alta para 1.ª vez
 * - Barra superior Admin con enlace directo a Google Cloud Console y modal de usuarios @mtnet.com.mx
 */

(function () {
  const API_BASE = window.location.protocol.startsWith("http")
    ? ""
    : "http://127.0.0.1:8080";

  let authState = {
    checked: false,
    auth_required: false,
    authenticated: false,
    google_client_id: "",
    oauth_mode: "redirect",
    has_redirect: true,
    allowed_domain: "mtnet.com.mx",
    admin_contact: "torozco@mtnet.com.mx",
    user: null,
  };
  let gsiScriptLoaded = false;
  let gsiLoadingPromise = null;

  function _escHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  const _origFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const resp = await _origFetch(input, init);
    try {
      const urlStr = typeof input === "string" ? input : (input && input.url) || "";
      if (resp && resp.status === 401 && urlStr.includes("/api/") && !urlStr.includes("/api/auth/")) {
        authState.authenticated = false;
        authState.user = null;
        renderAuthOverlay(true, { type: "error", text: "Tu sesión expiró. Vuelve a iniciar sesión." });
      }
    } catch (_) {}
    return resp;
  };

  function ensureStyles() {
    if (document.getElementById("mtnet-auth-styles")) return;
    const style = document.createElement("style");
    style.id = "mtnet-auth-styles";
    style.textContent = `
      #mtnet-auth-overlay {
        position: fixed;
        inset: 0;
        z-index: 99999;
        background: radial-gradient(circle at 50% 15%, #172554 0%, #0A1128 65%, #040814 100%);
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 20px;
        font-family: 'Inter Tight', -apple-system, BlinkMacSystemFont, sans-serif;
        overflow-y: auto;
      }
      .mtnet-auth-card {
        width: 100%;
        max-width: 470px;
        background: #FFFFFF;
        color: #0F172A;
        border-radius: 16px;
        box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
        padding: 30px 28px;
        text-align: center;
        border: 1px solid rgba(255,255,255,0.18);
      }
      .mtnet-auth-logo {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: linear-gradient(135deg, #0057FE, #00A8E8);
        color: #FFFFFF;
        font-family: 'Space Grotesk', sans-serif;
        font-weight: 700;
        font-size: 18px;
        padding: 8px 18px;
        border-radius: 10px;
        margin-bottom: 16px;
      }
      .mtnet-auth-card h2 {
        margin: 0 0 8px;
        font-family: 'Space Grotesk', sans-serif;
        font-size: 22px;
        font-weight: 700;
        color: #0A1128;
      }
      .mtnet-auth-card p.sub {
        margin: 0 0 20px;
        font-size: 13.5px;
        color: #475569;
        line-height: 1.5;
      }
      .mtnet-google-btn-wrap {
        display: flex;
        justify-content: center;
        min-height: 46px;
        margin-bottom: 16px;
      }
      .mtnet-auth-msg {
        display: none;
        font-size: 12.5px;
        padding: 11px 13px;
        border-radius: 10px;
        margin-bottom: 14px;
        text-align: left;
        line-height: 1.45;
      }
      .mtnet-auth-msg.error {
        background: #FEF2F2;
        border: 1px solid #FECACA;
        color: #B91C1C;
      }
      .mtnet-auth-msg.pending {
        background: #FFFBEB;
        border: 1px solid #FDE68A;
        color: #92400E;
      }
      .mtnet-auth-help {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 13px 15px;
        font-size: 12px;
        color: #334155;
        text-align: left;
        line-height: 1.5;
      }
      .mtnet-auth-help ol {
        margin: 6px 0 0 18px;
        padding: 0;
      }
      .mtnet-auth-help li { margin-bottom: 4px; }
      #mtnet-auth-topbar {
        background: #071026;
        color: #E2E8F0;
        padding: 7px 20px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        font-family: 'Inter Tight', -apple-system, sans-serif;
        font-size: 12px;
        border-bottom: 1px solid rgba(56, 189, 248, 0.22);
        flex-wrap: wrap;
      }
      .mtnet-top-btn {
        background: rgba(255,255,255,0.1);
        color: #FFFFFF;
        border: 1px solid rgba(255,255,255,0.2);
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 11.5px;
        font-weight: 600;
        cursor: pointer;
        text-decoration: none;
        display: inline-flex;
        align-items: center;
        gap: 5px;
      }
      .mtnet-top-btn:hover { background: rgba(255,255,255,0.2); }
      .mtnet-top-btn.admin { background: rgba(0, 87, 254, 0.35); border-color: rgba(56, 189, 248, 0.45); }
      .mtnet-top-btn.cloud { background: rgba(16, 185, 129, 0.22); border-color: rgba(52, 211, 153, 0.45); color: #A7F3D0; }
      #mtnet-users-modal {
        position: fixed;
        inset: 0;
        z-index: 100000;
        background: rgba(10, 17, 40, 0.7);
        backdrop-filter: blur(4px);
        display: none;
        align-items: center;
        justify-content: center;
        padding: 16px;
        font-family: 'Inter Tight', -apple-system, sans-serif;
      }
      .mtnet-users-panel {
        background: #FFFFFF;
        color: #0F172A;
        width: 100%;
        max-width: 740px;
        border-radius: 14px;
        padding: 24px;
        box-shadow: 0 20px 50px rgba(0,0,0,0.35);
        max-height: 88vh;
        overflow-y: auto;
      }
      .mtnet-mod-checks {
        display: flex;
        flex-wrap: wrap;
        gap: 8px 12px;
        align-items: center;
      }
      .mtnet-mod-chk {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        font-size: 11.5px;
        font-weight: 600;
        color: #334155;
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        padding: 3px 8px;
        border-radius: 6px;
        cursor: pointer;
        user-select: none;
      }
      .mtnet-mod-chk input {
        margin: 0;
        cursor: pointer;
      }
    `;
    document.head.appendChild(style);
  }

  function loadGoogleIdentityScript() {
    if (gsiScriptLoaded && window.google && window.google.accounts && window.google.accounts.id) {
      return Promise.resolve();
    }
    if (gsiLoadingPromise) return gsiLoadingPromise;
    gsiLoadingPromise = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = "https://accounts.google.com/gsi/client";
      s.async = true;
      s.defer = true;
      s.onload = () => {
        gsiScriptLoaded = true;
        resolve();
      };
      s.onerror = () => reject(new Error("No se pudo cargar Google Sign-In."));
      document.head.appendChild(s);
    });
    return gsiLoadingPromise;
  }

  function setAuthMessage(notice) {
    const el = document.getElementById("mtnet-auth-msg");
    if (!el) return;
    if (!notice || !notice.text) {
      el.textContent = "";
      el.className = "mtnet-auth-msg";
      el.style.display = "none";
      return;
    }
    el.className = `mtnet-auth-msg ${notice.type === "pending" ? "pending" : "error"}`;
    el.innerHTML = notice.html || _escHtml(notice.text);
    el.style.display = "block";
  }

  async function handleGoogleCredential(response) {
    setAuthMessage(null);
    const credential = response && response.credential;
    if (!credential) {
      setAuthMessage({ type: "error", text: "Google no devolvió una credencial válida." });
      return;
    }
    try {
      const resp = await _origFetch(`${API_BASE}/api/auth/google`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ credential }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const msg = data.detail || `Acceso denegado (${resp.status}).`;
        const isPend = msg.toLowerCase().includes("espera de autorización");
        setAuthMessage({ type: isPend ? "pending" : "error", text: msg });
        return;
      }
      authState.authenticated = true;
      authState.user = data.user;
      window.MTNET_AUTH_USER = data.user;
      removeAuthOverlay();
      renderUserTopbar();
      applyUserToAppState(data.user);
      window.dispatchEvent(new CustomEvent("mtnet-auth-ready", { detail: data.user }));
    } catch (_) {
      setAuthMessage({ type: "error", text: "Error de conexión verificando tu cuenta de Google." });
    }
  }

  function removeAuthOverlay() {
    const ov = document.getElementById("mtnet-auth-overlay");
    if (ov) ov.remove();
  }

  function renderAuthOverlay(showLoginPrompt, notice) {
    ensureStyles();
    let ov = document.getElementById("mtnet-auth-overlay");
    if (!ov) {
      ov = document.createElement("div");
      ov.id = "mtnet-auth-overlay";
      document.body.appendChild(ov);
    }

    if (!showLoginPrompt) {
      ov.innerHTML = `
        <div class="mtnet-auth-card" style="max-width:340px;">
          <div class="mtnet-auth-logo"><span>MTnet</span> <span>≈</span></div>
          <p class="sub" style="margin-bottom:0;">Verificando sesión segura...</p>
        </div>
      `;
      return;
    }

    const domTxt = `@${_escHtml(authState.allowed_domain || "mtnet.com.mx")}`;
    const adminMail = _escHtml(authState.admin_contact || "torozco@mtnet.com.mx");
    const mailtoHref = `mailto:${adminMail}?subject=${encodeURIComponent("Solicitud de acceso — MTnet Proposal Studio")}&body=${encodeURIComponent("Hola,\n\nYa vinculé mi correo corporativo @mtnet.com.mx en Google. ¿Me apoyas autorizando mi acceso a MTnet Proposal Studio?\n\nCorreo MTnet: ")}`;

    ov.innerHTML = `
      <div class="mtnet-auth-card">
        <div class="mtnet-auth-logo"><span>MTnet</span> <span>≈</span></div>
        <h2>Acceso Exclusivo MTnet</h2>
        <p class="sub">Uso interno restringido exclusivamente a cuentas corporativas <strong>${domTxt}</strong> autorizadas por el administrador.</p>
        <div id="mtnet-auth-msg" class="mtnet-auth-msg"></div>
        <div id="mtnet-google-btn" class="mtnet-google-btn-wrap">
          <span style="font-size:12px;color:#64748B;">Cargando acceso...</span>
        </div>
        <div class="mtnet-auth-help">
          <strong>¿Primera vez que ingresas? Sigue estos 3 pasos:</strong>
          <ol>
            <li>Si tu correo <strong>${domTxt}</strong> aún no tiene cuenta de Google, regístralo en 1 min <a href="https://accounts.google.com/SignUp" target="_blank" rel="noopener" style="color:#0057FE;font-weight:700;">aquí ↗</a>: pon tu Nombre y Fecha → en la 3.ª pantalla (<em>"Cómo acceder"</em>) <strong>no crees un @gmail.com</strong>, haz clic abajo en <strong>"Usar tu correo electrónico existente"</strong>, escribe tu <strong>nombre${domTxt}</strong> y confirma con el código de verificación que llegará a tu correo de MTnet.</li>
            <li>Avisa al administrador para que active tu acceso: <a href="${mailtoHref}" style="color:#0057FE;font-weight:700;">📧 Avisar a ${adminMail}</a>.</li>
            <li>Una vez autorizado, regresa aquí y presiona <strong>Continuar con Google</strong> con tu correo ${domTxt}.</li>
          </ol>
        </div>
      </div>
    `;
    if (notice) setAuthMessage(notice);

    if (!authState.google_client_id) {
      setAuthMessage({ type: "error", text: "Falta configurar GOOGLE_CLIENT_ID en el servidor." });
      return;
    }

    const container = document.getElementById("mtnet-google-btn");
    if (!container) return;

    if (authState.oauth_mode === "redirect") {
      const nextUrl = encodeURIComponent(window.location.pathname || "/");
      container.innerHTML = `
        <a href="${API_BASE}/api/auth/login?next=${nextUrl}" style="display:inline-flex;align-items:center;justify-content:center;gap:12px;width:100%;max-width:330px;padding:12px 18px;border-radius:8px;background:#1A73E8;color:#FFFFFF;font-family:'Space Grotesk',sans-serif;font-weight:700;font-size:14.5px;text-decoration:none;box-shadow:0 4px 14px rgba(26,115,232,0.3);">
          <span style="background:#FFFFFF;border-radius:4px;width:24px;height:24px;display:inline-flex;align-items:center;justify-content:center;font-weight:800;color:#1A73E8;font-size:14px;">G</span>
          <span>Continuar con Google (${domTxt})</span>
        </a>
      `;
      return;
    }

    loadGoogleIdentityScript()
      .then(() => {
        container.innerHTML = "";
        window.google.accounts.id.initialize({
          client_id: authState.google_client_id,
          callback: handleGoogleCredential,
          auto_select: false,
        });
        window.google.accounts.id.renderButton(container, {
          theme: "filled_blue",
          size: "large",
          width: 320,
          text: "continue_with",
          locale: "es",
        });
      })
      .catch((err) => {
        setAuthMessage({ type: "error", text: err.message || "No se pudo inicializar Google Sign-In." });
      });
  }

  const ROLE_LABELS = {
    admin: "Admin",
    editor: "Editor",
    catalog_admin: "Catálogo",
    viewer: "Lectura",
  };
  const MODULE_DEFS = [
    { key: "datacenter", label: "Cotizador TI", href: "/datacenter" },
    { key: "cabling", label: "Cableado", href: "/cabling" },
    { key: "cctv", label: "CCTV", href: "/cctv" },
    { key: "dell_architect", label: "Dell Architect", href: "/dell-architect" },
    { key: "dc_physical", label: "Data Center Física", href: "/dc-physical" },
  ];

  function applyModulePermissions(user) {
    if (!user) return;
    const isAdmin = Boolean(user.is_admin) || String(user.role || "").toLowerCase() === "admin";
    const allowed = isAdmin
      ? new Set(MODULE_DEFS.map((m) => m.key))
      : new Set(Array.isArray(user.allowed_modules) ? user.allowed_modules : MODULE_DEFS.map((m) => m.key));

    const cards = document.querySelectorAll(".portal-card[data-module]");
    if (cards.length) {
      let visibleCount = 0;
      cards.forEach((card) => {
        const mod = card.getAttribute("data-module");
        const ok = allowed.has(mod);
        card.style.display = ok ? "" : "none";
        if (ok) visibleCount += 1;
      });
      const container = document.querySelector(".cards-container");
      let emptyBanner = document.getElementById("mtnet-no-modules-msg");
      if (visibleCount === 0 && container) {
        if (!emptyBanner) {
          emptyBanner = document.createElement("div");
          emptyBanner.id = "mtnet-no-modules-msg";
          emptyBanner.style.cssText = "grid-column:1/-1;background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.2);color:#E2E8F0;border-radius:12px;padding:24px;text-align:center;font-size:14px;";
          emptyBanner.textContent = "Tu perfil no tiene módulos asignados todavía. Solicita al administrador que active tus accesos en Usuarios MTnet.";
          container.appendChild(emptyBanner);
        }
      } else if (emptyBanner) {
        emptyBanner.remove();
      }
    }

    MODULE_DEFS.forEach((m) => {
      if (!allowed.has(m.key)) {
        document.querySelectorAll(`a[href="${m.href}"]`).forEach((a) => {
          if (!a.closest(".portal-card")) {
            a.style.display = "none";
          }
        });
      }
    });
  }

  function applyUserToAppState(user) {
    if (!user) return;
    const st = typeof appState !== "undefined" ? appState : window.appState;
    if (st && st.metadata) {
      const m = st.metadata;
      if (!m.author_email || m.author_email === "torozco@mtnet.com.mx") {
        if (user.email) m.author_email = user.email;
      }
      if (!m.created_by || m.created_by === "Tomas Orozco") {
        if (user.name) m.created_by = user.name;
      }
    }
    const emailEl = document.getElementById("meta-email");
    if (emailEl && user.email && (!emailEl.value.trim() || emailEl.value.trim() === "torozco@mtnet.com.mx")) {
      emailEl.value = user.email;
    }
    const authorEl = document.getElementById("meta-author");
    if (authorEl && user.name && (!authorEl.value.trim() || authorEl.value.trim() === "Tomas Orozco")) {
      authorEl.value = user.name;
    }
    if (typeof window.populateUIFromState === "function") {
      try {
        window.populateUIFromState();
      } catch (_) {}
    } else if (typeof window.applyStateToUI === "function") {
      try {
        window.applyStateToUI();
      } catch (_) {}
    }
  }

  async function refreshPendingBadge() {
    if (!authState.user || !authState.user.is_admin) return;
    try {
      const resp = await _origFetch(`${API_BASE}/api/auth/users`);
      if (!resp.ok) return;
      const data = await resp.json();
      const count = (data.pending || []).length;
      const badge = document.getElementById("mtnet-pending-badge");
      if (badge) {
        if (count > 0) {
          badge.textContent = String(count);
          badge.style.display = "inline-flex";
        } else {
          badge.style.display = "none";
        }
      }
    } catch (_) {}
  }

  function renderUserTopbar() {
    if (!authState.auth_required || !authState.authenticated || !authState.user) return;
    ensureStyles();
    let bar = document.getElementById("mtnet-auth-topbar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "mtnet-auth-topbar";
      document.body.prepend(bar);
    }
    const u = authState.user;
    const roleKey = String(u.role || (u.is_admin ? "admin" : "editor")).toLowerCase();
    const roleLabel = ROLE_LABELS[roleKey] || roleKey;
    const roleBg = roleKey === "admin" ? "rgba(16,185,129,0.2)" : (roleKey === "catalog_admin" ? "rgba(245,158,11,0.22)" : (roleKey === "viewer" ? "rgba(148,163,184,0.22)" : "rgba(56,189,248,0.2)"));
    const roleFg = roleKey === "admin" ? "#34D399" : (roleKey === "catalog_admin" ? "#FCD34D" : (roleKey === "viewer" ? "#CBD5E1" : "#38BDF8"));
    const googleConsoleUrl = `https://console.cloud.google.com/auth/audience?project=ia-mtnet&authuser=${encodeURIComponent(u.email)}`;
    bar.innerHTML = `
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <span style="color:#38BDF8;font-weight:700;">🔐 Sesión Activa</span>
        <span>${_escHtml(u.name)} (${_escHtml(u.email)})</span>
        <span style="background:${roleBg};color:${roleFg};padding:1px 8px;border-radius:10px;font-weight:700;font-size:10.5px;">${_escHtml(roleLabel)}</span>
      </div>
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        ${u.is_admin ? `<a href="${googleConsoleUrl}" target="_blank" rel="noopener" class="mtnet-top-btn cloud" title="Abrir Usuarios de prueba (+ Add users) en Google Cloud con tu cuenta ${u.email}">🔑 Alta en Google Cloud ↗</a>` : ""}
        ${u.is_admin ? '<button type="button" class="mtnet-top-btn admin" id="btn-mtnet-users">👥 Usuarios MTnet <span id="mtnet-pending-badge" style="display:none;background:#F59E0B;color:#0A1128;border-radius:10px;padding:0 6px;font-size:10px;font-weight:800;"></span></button>' : ""}
        <button type="button" class="mtnet-top-btn" id="btn-mtnet-logout">Cerrar sesión</button>
      </div>
    `;
    const logoutBtn = document.getElementById("btn-mtnet-logout");
    if (logoutBtn) logoutBtn.onclick = logoutMtnet;
    const usersBtn = document.getElementById("btn-mtnet-users");
    if (usersBtn) usersBtn.onclick = openUsersModal;
    if (u.is_admin) refreshPendingBadge();
  }

  async function logoutMtnet() {
    try {
      await _origFetch(`${API_BASE}/api/auth/logout`, { method: "POST" });
    } catch (_) {}
    authState.authenticated = false;
    authState.user = null;
    window.MTNET_AUTH_USER = null;
    const bar = document.getElementById("mtnet-auth-topbar");
    if (bar) bar.remove();
    renderAuthOverlay(true, { type: "pending", text: "Has cerrado sesión correctamente." });
  }

  async function openUsersModal() {
    ensureStyles();
    let modal = document.getElementById("mtnet-users-modal");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "mtnet-users-modal";
      document.body.appendChild(modal);
    }
    modal.style.display = "flex";
    modal.innerHTML = `
      <div class="mtnet-users-panel">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <h3 style="margin:0;font-family:'Space Grotesk',sans-serif;font-size:18px;color:#0A1128;">👥 Acceso Corporativo (@${_escHtml(authState.allowed_domain || "mtnet.com.mx")})</h3>
          <button type="button" id="mtnet-users-close" style="border:none;background:#F1F5F9;border-radius:6px;padding:4px 10px;cursor:pointer;font-weight:700;">✕</button>
        </div>
        <div id="mtnet-users-body" style="font-size:13px;color:#475569;">Cargando usuarios...</div>
      </div>
    `;
    document.getElementById("mtnet-users-close").onclick = () => { modal.style.display = "none"; };
    modal.onclick = (ev) => { if (ev.target === modal) modal.style.display = "none"; };
    await refreshUsersModalBody();
  }

  async function refreshUsersModalBody() {
    const bodyEl = document.getElementById("mtnet-users-body");
    if (!bodyEl) return;
    try {
      const resp = await _origFetch(`${API_BASE}/api/auth/users`);
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "No se pudo leer la lista.");

      const dom = data.allowed_domain || "mtnet.com.mx";
      const consoleUrl = _escHtml(data.google_console_url || "https://console.cloud.google.com/auth/audience?project=ia-mtnet");
      const admins = (data.admins || []).map((e) => `<span style="background:#EEF2FF;color:#1D4ED8;padding:2px 8px;border-radius:6px;font-size:11.5px;font-weight:600;">${_escHtml(e)}</span>`).join(" ");

      const pendingList = data.pending || [];
      const _roleOptions = (selectedRole) => {
        const cur = String(selectedRole || "editor").toLowerCase();
        return [
          ["editor", "Editor (Preventa / Diseño)"],
          ["catalog_admin", "Catálogo (Fichas & BD)"],
          ["viewer", "Lectura (Solo consulta)"],
          ["admin", "Admin (Control total)"],
        ].map(([val, lbl]) => `<option value="${val}"${cur === val ? " selected" : ""}>${_escHtml(lbl)}</option>`).join("");
      };

      const _moduleCheckboxes = (selectedMods, disabledAll = false, cls = "chk-user-mod") => {
        const set = new Set(Array.isArray(selectedMods) ? selectedMods : MODULE_DEFS.map((m) => m.key));
        return MODULE_DEFS.map((m) => {
          const isChecked = disabledAll || set.has(m.key);
          return `<label class="mtnet-mod-chk"><input type="checkbox" class="${cls}" value="${m.key}"${isChecked ? " checked" : ""}${disabledAll ? " disabled" : ""}> ${_escHtml(m.label)}</label>`;
        }).join("");
      };

      const pendingHtml = pendingList.length
        ? `<div style="margin-bottom:14px;">
            <div style="font-weight:700;color:#92400E;font-size:12px;margin-bottom:6px;">⏳ En espera de tu autorización (${pendingList.length})</div>
            ${pendingList.map((p) => `
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:8px 10px;background:#FFFBEB;border:1px solid #FDE68A;border-radius:8px;margin-bottom:6px;">
                <div>
                  <div style="font-weight:700;color:#0F172A;">${_escHtml(p.email)}</div>
                  ${p.name ? `<div style="font-size:11.5px;color:#78350F;">${_escHtml(p.name)}</div>` : ""}
                </div>
                <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
                  <select class="sel-pending-role" data-pending-role-email="${_escHtml(p.email)}" style="padding:4px 6px;border:1px solid #F59E0B;border-radius:6px;font-size:11.5px;background:#FFFFFF;">${_roleOptions("editor")}</select>
                  <button type="button" data-approve-email="${_escHtml(p.email)}" data-approve-name="${_escHtml(p.name || "")}" class="btn-approve-user" style="background:#10B981;color:#FFFFFF;border:none;border-radius:6px;padding:5px 10px;font-size:11.5px;font-weight:700;cursor:pointer;">✅ Autorizar</button>
                  <button type="button" data-dismiss-email="${_escHtml(p.email)}" class="btn-dismiss-pending" style="background:#FFFFFF;color:#64748B;border:1px solid #CBD5E1;border-radius:6px;padding:5px 8px;font-size:11.5px;cursor:pointer;">Descartar</button>
                </div>
              </div>
            `).join("")}
          </div>`
        : "";

      const usersHtml = (data.users || []).length
        ? (data.users || []).map((u) => {
            const uRole = String(u.role || "editor").toLowerCase();
            const isUserAdmin = uRole === "admin";
            return `
            <div class="mtnet-user-row" data-user-email="${_escHtml(u.email)}" style="padding:10px 12px;border:1px solid #E2E8F0;border-radius:10px;margin-bottom:8px;background:#FFFFFF;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                <div>
                  <div style="font-weight:700;color:#0F172A;font-size:13px;">${_escHtml(u.email)}</div>
                  ${u.note ? `<div style="font-size:11.5px;color:#64748B;">${_escHtml(u.note)}</div>` : ""}
                </div>
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                  <select class="sel-user-role" style="padding:5px 8px;border:1px solid #CBD5E1;border-radius:6px;font-size:11.5px;font-weight:600;background:#F8FAFC;">${_roleOptions(uRole)}</select>
                  <button type="button" data-save-email="${_escHtml(u.email)}" class="btn-save-user-access" style="background:#0057FE;color:#FFFFFF;border:none;border-radius:6px;padding:5px 11px;font-size:11.5px;font-weight:700;cursor:pointer;">Guardar</button>
                  <button type="button" data-del-email="${_escHtml(u.email)}" class="btn-del-user" style="background:#FEE2E2;color:#B91C1C;border:1px solid #FECACA;border-radius:6px;padding:5px 9px;font-size:11.5px;font-weight:600;cursor:pointer;">Quitar</button>
                </div>
              </div>
              <div class="mtnet-mod-checks">
                <span style="font-size:11px;font-weight:700;color:#475569;">Módulos:</span>
                ${_moduleCheckboxes(u.allowed_modules, isUserAdmin, "chk-user-mod")}
              </div>
            </div>
          `;
          }).join("")
        : '<div style="color:#94A3B8;font-size:12.5px;padding:8px 0;">Aún no has agregado usuarios adicionales de @' + _escHtml(dom) + ".</div>";

      bodyEl.innerHTML = `
        <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:10px 12px;margin-bottom:14px;font-size:12px;">
          <div><strong>Restricción estricta:</strong> Solo correos <code>@${_escHtml(dom)}</code> previamente autorizados aquí.</div>
          <div style="margin-top:6px;"><strong>Administradores raíz:</strong> ${admins || "—"}</div>
        </div>
        ${pendingHtml}
        <form id="mtnet-add-user-form" style="background:#F8FAFC;border:1px solid #CBD5E1;border-radius:10px;padding:12px;margin-bottom:12px;">
          <div style="font-weight:700;color:#0A1128;font-size:12px;margin-bottom:8px;">➕ Autorizar nuevo usuario y asignar perfil / módulos</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
            <input id="mtnet-new-email" type="email" required placeholder="usuario@${_escHtml(dom)}" style="flex:2;min-width:180px;padding:7px 10px;border:1px solid #CBD5E1;border-radius:7px;font-size:12.5px;" />
            <input id="mtnet-new-note" type="text" placeholder="Nombre / área (opc.)" style="flex:1;min-width:120px;padding:7px 10px;border:1px solid #CBD5E1;border-radius:7px;font-size:12.5px;" />
            <select id="mtnet-new-role" style="padding:7px 8px;border:1px solid #CBD5E1;border-radius:7px;font-size:12px;font-weight:600;background:#FFFFFF;">${_roleOptions("editor")}</select>
            <button type="submit" style="background:#0057FE;color:#FFFFFF;border:none;border-radius:7px;padding:7px 14px;font-weight:700;font-size:12.5px;cursor:pointer;">+ Autorizar</button>
          </div>
          <div id="mtnet-new-modules-wrap" class="mtnet-mod-checks">
            <span style="font-size:11px;font-weight:700;color:#475569;">Módulos:</span>
            ${_moduleCheckboxes(null, false, "chk-new-mod")}
          </div>
        </form>
        <div id="mtnet-users-msg" style="font-size:12px;margin-bottom:8px;color:#059669;font-weight:600;"></div>
        <div style="font-weight:700;color:#334155;font-size:12px;margin-bottom:6px;">Usuarios autorizados (${(data.users || []).length})</div>
        <div style="margin-bottom:12px;">${usersHtml}</div>
        <div style="background:#F0FDF4;border:1px solid #BBF7D0;color:#166534;font-size:11.5px;padding:10px 12px;border-radius:8px;">
          <strong>Paso necesario en Google Cloud (estado Prueba):</strong> Para que Google deje pasar a un nuevo compañero <code>@${_escHtml(dom)}</code> (una vez que ya vinculó su correo en Google), agrégalo también aquí:
          <a href="${consoleUrl}" target="_blank" rel="noopener" style="color:#0057FE;font-weight:700;">Abrir Usuarios de prueba (+ Add users) ↗</a>
        </div>
      `;

      const newRoleSel = document.getElementById("mtnet-new-role");
      if (newRoleSel) {
        newRoleSel.onchange = () => {
          const isAdm = newRoleSel.value === "admin";
          document.querySelectorAll("#mtnet-new-modules-wrap .chk-new-mod").forEach((c) => {
            if (isAdm) c.checked = true;
            c.disabled = isAdm;
          });
        };
      }

      bodyEl.querySelectorAll(".sel-user-role").forEach((sel) => {
        sel.onchange = () => {
          const row = sel.closest(".mtnet-user-row");
          const isAdm = sel.value === "admin";
          row?.querySelectorAll(".chk-user-mod").forEach((c) => {
            if (isAdm) c.checked = true;
            c.disabled = isAdm;
          });
        };
      });

      const form = document.getElementById("mtnet-add-user-form");
      if (form) {
        form.onsubmit = async (ev) => {
          ev.preventDefault();
          const email = document.getElementById("mtnet-new-email").value.trim();
          const note = document.getElementById("mtnet-new-note").value.trim();
          const role = document.getElementById("mtnet-new-role")?.value || "editor";
          const allowedModules = Array.from(document.querySelectorAll("#mtnet-new-modules-wrap .chk-new-mod:checked")).map((c) => c.value);
          const r = await _origFetch(`${API_BASE}/api/auth/users`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, note, role, allowed_modules: allowedModules }),
          });
          const resData = await r.json().catch(() => ({}));
          if (!r.ok) {
            document.getElementById("mtnet-users-msg").style.color = "#B91C1C";
            document.getElementById("mtnet-users-msg").textContent = resData.detail || "No se pudo agregar.";
            return;
          }
          await refreshUsersModalBody();
          const msgEl = document.getElementById("mtnet-users-msg");
          if (msgEl) {
            msgEl.style.color = "#059669";
            msgEl.textContent = `✅ Usuario ${email} autorizado como ${ROLE_LABELS[role] || role}.`;
          }
          refreshPendingBadge();
        };
      }

      bodyEl.querySelectorAll(".btn-save-user-access").forEach((btn) => {
        btn.onclick = async () => {
          const row = btn.closest(".mtnet-user-row");
          const email = btn.getAttribute("data-save-email");
          if (!email || !row) return;
          const role = row.querySelector(".sel-user-role")?.value || "editor";
          const allowedModules = Array.from(row.querySelectorAll(".chk-user-mod:checked")).map((c) => c.value);
          const r = await _origFetch(`${API_BASE}/api/auth/users/${encodeURIComponent(email)}/access`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ role, allowed_modules: allowedModules }),
          });
          const resData = await r.json().catch(() => ({}));
          const msgEl = document.getElementById("mtnet-users-msg");
          if (!r.ok) {
            if (msgEl) {
              msgEl.style.color = "#B91C1C";
              msgEl.textContent = resData.detail || "No se pudieron guardar los permisos.";
            }
            return;
          }
          await refreshUsersModalBody();
          const msgElAfter = document.getElementById("mtnet-users-msg");
          if (msgElAfter) {
            msgElAfter.style.color = "#059669";
            msgElAfter.textContent = `✅ Perfil (${ROLE_LABELS[role] || role}) y módulos guardados para ${email}.`;
          }
        };
      });

      bodyEl.querySelectorAll(".btn-approve-user").forEach((btn) => {
        btn.onclick = async () => {
          const email = btn.getAttribute("data-approve-email");
          const note = btn.getAttribute("data-approve-name") || "";
          if (!email) return;
          const sel = bodyEl.querySelector(`.sel-pending-role[data-pending-role-email="${CSS.escape(email)}"]`);
          const role = sel ? sel.value : "editor";
          await _origFetch(`${API_BASE}/api/auth/users`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, note, role }),
          });
          await refreshUsersModalBody();
          refreshPendingBadge();
        };
      });

      bodyEl.querySelectorAll(".btn-dismiss-pending").forEach((btn) => {
        btn.onclick = async () => {
          const email = btn.getAttribute("data-dismiss-email");
          if (!email) return;
          await _origFetch(`${API_BASE}/api/auth/pending/${encodeURIComponent(email)}`, { method: "DELETE" });
          await refreshUsersModalBody();
          refreshPendingBadge();
        };
      });

      bodyEl.querySelectorAll(".btn-del-user").forEach((btn) => {
        btn.onclick = async () => {
          const email = btn.getAttribute("data-del-email");
          if (!email) return;
          await _origFetch(`${API_BASE}/api/auth/users/${encodeURIComponent(email)}`, { method: "DELETE" });
          await refreshUsersModalBody();
        };
      });
    } catch (err) {
      bodyEl.innerHTML = `<div style="color:#B91C1C;">Error: ${_escHtml(err.message)}</div>`;
    }
  }

  function _consumeUrlAuthNotice() {
    try {
      const qs = new URLSearchParams(window.location.search || "");
      const errCode = qs.get("auth_error");
      if (!errCode) return null;
      const email = qs.get("email") || "";
      qs.delete("auth_error");
      qs.delete("email");
      const cleanQs = qs.toString();
      const newUrl = window.location.pathname + (cleanQs ? "?" + cleanQs : "") + (window.location.hash || "");
      window.history.replaceState({}, "", newUrl);
      const adminMail = authState.admin_contact || "torozco@mtnet.com.mx";
      if (errCode === "pending_approval" || errCode === "unauthorized") {
        return {
          type: "pending",
          html: `<strong>⏳ En espera de autorización del administrador</strong><br/>Tu correo <strong>${_escHtml(email)}</strong> está verificado, pero todavía no está habilitado en la plataforma. Avisa a <strong>${_escHtml(adminMail)}</strong> para que autorice tu ingreso.`,
        };
      }
      if (errCode === "domain_restricted") {
        return {
          type: "error",
          html: `<strong>🚫 Acceso restringido a @${_escHtml(authState.allowed_domain || "mtnet.com.mx")}</strong><br/>La cuenta <strong>${_escHtml(email || "seleccionada")}</strong> no pertenece al dominio corporativo MTnet.`,
        };
      }
      if (errCode === "cancelled") {
        return { type: "error", text: "Inicio de sesión cancelado. Intenta de nuevo cuando estés listo." };
      }
      if (errCode === "invalid_state") {
        return { type: "error", text: "La solicitud de acceso expiró. Presiona Continuar con Google nuevamente." };
      }
      return { type: "error", text: "No se pudo validar tu sesión con Google. Intenta nuevamente." };
    } catch (_) {
      return null;
    }
  }

  async function initAuth() {
    if (document.body) {
      renderAuthOverlay(false);
    }
    try {
      const resp = await _origFetch(`${API_BASE}/api/auth/me`);
      const data = await resp.json();
      authState = { ...authState, ...data, checked: true };
      const urlNotice = _consumeUrlAuthNotice();
      window.MTNET_AUTH_USER = data.user || null;
      window.MTNET_AUTH_REQUIRED = Boolean(data.auth_required);

      if (!data.auth_required || data.authenticated) {
        removeAuthOverlay();
        if (data.auth_required) {
          renderUserTopbar();
          applyModulePermissions(data.user);
          applyUserToAppState(data.user);
        }
        window.dispatchEvent(new CustomEvent("mtnet-auth-ready", { detail: data.user || null }));
      } else {
        renderAuthOverlay(true, urlNotice);
      }
    } catch (_) {
      renderAuthOverlay(false);
      const card = document.querySelector("#mtnet-auth-overlay .mtnet-auth-card");
      if (card) {
        card.innerHTML = `
          <div class="mtnet-auth-logo"><span>MTnet</span> <span>≈</span></div>
          <h2>Sin conexión con el servidor</h2>
          <p class="sub">No fue posible validar la sesión de seguridad. Verifica tu red e intenta de nuevo.</p>
          <button type="button" onclick="window.location.reload()" style="background:#0057FE;color:#fff;border:none;border-radius:8px;padding:10px 18px;font-weight:700;cursor:pointer;">Reintentar</button>
        `;
      }
    }
  }

  window.__mtnetAuthPromise = new Promise((resolve) => {
    window.addEventListener("mtnet-auth-ready", (ev) => resolve(ev.detail || null), { once: true });
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAuth);
  } else {
    initAuth();
  }
})();
