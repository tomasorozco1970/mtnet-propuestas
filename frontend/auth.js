/**
 * MTnet Engineering Suite — Autenticación Corporativa con Google (auth.js)
 * - Verifica /api/auth/me en Portal, Cotizador Data Center y Estudio de Cableado SCS
 * - Muestra pantalla de acceso MTnet con el botón oficial de Google Identity Services
 * - Agrega barra superior de sesión + modal de administración de usuarios autorizados (solo Admin)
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
    allowed_domain: "mtnet.com.mx",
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

  // Envolver window.fetch para interceptar 401 si la sesión expira durante la operación
  const _origFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const resp = await _origFetch(input, init);
    try {
      const urlStr = typeof input === "string" ? input : (input && input.url) || "";
      if (resp && resp.status === 401 && urlStr.includes("/api/") && !urlStr.includes("/api/auth/")) {
        authState.authenticated = false;
        authState.user = null;
        renderAuthOverlay(true, "Tu sesión expiró. Vuelve a iniciar sesión con Google.");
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
      }
      .mtnet-auth-card {
        width: 100%;
        max-width: 440px;
        background: #FFFFFF;
        color: #0F172A;
        border-radius: 16px;
        box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
        padding: 32px 28px;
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
        margin-bottom: 18px;
      }
      .mtnet-auth-card h2 {
        margin: 0 0 8px;
        font-family: 'Space Grotesk', sans-serif;
        font-size: 22px;
        font-weight: 700;
        color: #0A1128;
      }
      .mtnet-auth-card p.sub {
        margin: 0 0 22px;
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
      .mtnet-auth-error {
        display: none;
        background: #FEF2F2;
        border: 1px solid #FECACA;
        color: #B91C1C;
        font-size: 12.5px;
        padding: 10px 12px;
        border-radius: 8px;
        margin-bottom: 14px;
        text-align: left;
      }
      .mtnet-auth-help {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 12px 14px;
        font-size: 11.5px;
        color: #475569;
        text-align: left;
        line-height: 1.45;
      }
      #mtnet-auth-topbar {
        background: #071026;
        color: #E2E8F0;
        padding: 6px 20px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        font-family: 'Inter Tight', -apple-system, sans-serif;
        font-size: 12px;
        border-bottom: 1px solid rgba(56, 189, 248, 0.2);
      }
      .mtnet-top-btn {
        background: rgba(255,255,255,0.1);
        color: #FFFFFF;
        border: 1px solid rgba(255,255,255,0.2);
        border-radius: 6px;
        padding: 3px 10px;
        font-size: 11.5px;
        font-weight: 600;
        cursor: pointer;
      }
      .mtnet-top-btn:hover { background: rgba(255,255,255,0.2); }
      .mtnet-top-btn.admin { background: rgba(0, 87, 254, 0.35); border-color: rgba(56, 189, 248, 0.45); }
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
        max-width: 560px;
        border-radius: 14px;
        padding: 24px;
        box-shadow: 0 20px 50px rgba(0,0,0,0.35);
        max-height: 85vh;
        overflow-y: auto;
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

  function setAuthError(msg) {
    const el = document.getElementById("mtnet-auth-err");
    if (!el) return;
    if (msg) {
      el.textContent = msg;
      el.style.display = "block";
    } else {
      el.textContent = "";
      el.style.display = "none";
    }
  }

  async function handleGoogleCredential(response) {
    setAuthError("");
    const credential = response && response.credential;
    if (!credential) {
      setAuthError("Google no devolvió una credencial válida.");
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
        setAuthError(data.detail || `Acceso denegado (${resp.status}).`);
        return;
      }
      authState.authenticated = true;
      authState.user = data.user;
      window.MTNET_AUTH_USER = data.user;
      removeAuthOverlay();
      renderUserTopbar();
      applyUserToAppState(data.user);
      window.dispatchEvent(new CustomEvent("mtnet-auth-ready", { detail: data.user }));
    } catch (err) {
      setAuthError("Error de conexión verificando tu cuenta de Google.");
    }
  }

  function removeAuthOverlay() {
    const ov = document.getElementById("mtnet-auth-overlay");
    if (ov) ov.remove();
  }

  function renderAuthOverlay(showLoginPrompt, errorMsg) {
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

    const domTxt = authState.allowed_domain ? `@${_escHtml(authState.allowed_domain)}` : "correos autorizados";
    ov.innerHTML = `
      <div class="mtnet-auth-card">
        <div class="mtnet-auth-logo"><span>MTnet</span> <span>≈</span></div>
        <h2>Acceso Interno MTnet</h2>
        <p class="sub">Inicia sesión con tu cuenta de Google autorizada (<strong>${domTxt}</strong> o lista blanca del administrador).</p>
        <div id="mtnet-auth-err" class="mtnet-auth-error"></div>
        <div id="mtnet-google-btn" class="mtnet-google-btn-wrap">
          <span style="font-size:12px;color:#64748B;">Cargando botón de Google...</span>
        </div>
        <div class="mtnet-auth-help">
          <strong>¿Primera vez con correo corporativo ${domTxt}?</strong><br/>
          Si tu correo aún no tiene cuenta de Google vinculada, créala en 1 minuto usando <em>"Usar tu dirección de correo electrónico existente"</em> y pide al administrador agregarte en usuarios permitidos.
        </div>
      </div>
    `;
    if (errorMsg) setAuthError(errorMsg);

    if (!authState.google_client_id) {
      setAuthError("Falta configurar GOOGLE_CLIENT_ID en el servidor.");
      return;
    }

    const container = document.getElementById("mtnet-google-btn");
    if (!container) return;

    if (authState.oauth_mode === "redirect") {
      const nextUrl = encodeURIComponent(window.location.pathname || "/");
      container.innerHTML = `
        <a href="${API_BASE}/api/auth/login?next=${nextUrl}" style="display:inline-flex;align-items:center;justify-content:center;gap:12px;width:100%;max-width:320px;padding:11px 18px;border-radius:8px;background:#1A73E8;color:#FFFFFF;font-family:'Space Grotesk',sans-serif;font-weight:700;font-size:14.5px;text-decoration:none;box-shadow:0 4px 14px rgba(26,115,232,0.3);transition:background .15s ease;">
          <span style="background:#FFFFFF;border-radius:4px;width:24px;height:24px;display:inline-flex;align-items:center;justify-content:center;font-weight:800;color:#1A73E8;font-size:14px;">G</span>
          <span>Continuar con Google</span>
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
          width: 310,
          text: "continue_with",
          locale: "es",
        });
      })
      .catch((err) => {
        setAuthError(err.message || "No se pudo inicializar el acceso con Google.");
      });
  }

  function applyUserToAppState(user) {
    if (!user || typeof window.appState === "undefined" || !window.appState.metadata) return;
    const m = window.appState.metadata;
    if (!m.author_email || m.author_email === "torozco@mtnet.com.mx") {
      if (user.email) m.author_email = user.email;
    }
    if (!m.created_by || m.created_by === "Tomas Orozco") {
      if (user.name) m.created_by = user.name;
    }
    if (typeof window.populateUIFromState === "function") {
      try {
        window.populateUIFromState();
      } catch (_) {}
    }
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
    bar.innerHTML = `
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <span style="color:#38BDF8;font-weight:700;">🔐 Sesión Activa</span>
        <span>${_escHtml(u.name)} (${_escHtml(u.email)})</span>
        ${u.is_admin ? '<span style="background:rgba(16,185,129,0.2);color:#34D399;padding:1px 7px;border-radius:10px;font-weight:700;font-size:10.5px;">Admin</span>' : ""}
      </div>
      <div style="display:flex;align-items:center;gap:8px;">
        ${u.is_admin ? '<button type="button" class="mtnet-top-btn admin" id="btn-mtnet-users">👥 Usuarios autorizados</button>' : ""}
        <button type="button" class="mtnet-top-btn" id="btn-mtnet-logout">Cerrar sesión</button>
      </div>
    `;
    const logoutBtn = document.getElementById("btn-mtnet-logout");
    if (logoutBtn) logoutBtn.onclick = logoutMtnet;
    const usersBtn = document.getElementById("btn-mtnet-users");
    if (usersBtn) usersBtn.onclick = openUsersModal;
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
    renderAuthOverlay(true, "Has cerrado sesión correctamente.");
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
          <h3 style="margin:0;font-family:'Space Grotesk',sans-serif;font-size:18px;color:#0A1128;">👥 Usuarios Autorizados (MTnet)</h3>
          <button type="button" id="mtnet-users-close" style="border:none;background:#F1F5F9;border-radius:6px;padding:4px 10px;cursor:pointer;font-weight:700;">✕</button>
        </div>
        <div id="mtnet-users-body" style="font-size:13px;color:#475569;">Cargando lista blanca...</div>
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

      const dom = data.allowed_domain ? `@${_escHtml(data.allowed_domain)}` : "Ninguno";
      const admins = (data.admins || []).map((e) => `<span style="background:#EEF2FF;color:#1D4ED8;padding:2px 8px;border-radius:6px;font-size:11.5px;font-weight:600;">${_escHtml(e)}</span>`).join(" ");
      const usersHtml = (data.users || []).length
        ? (data.users || []).map((u) => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;border:1px solid #E2E8F0;border-radius:8px;margin-bottom:6px;">
              <div>
                <div style="font-weight:600;color:#0F172A;">${_escHtml(u.email)}</div>
                ${u.note ? `<div style="font-size:11.5px;color:#64748B;">${_escHtml(u.note)}</div>` : ""}
              </div>
              <button type="button" data-del-email="${_escHtml(u.email)}" class="btn-del-user" style="background:#FEE2E2;color:#B91C1C;border:1px solid #FECACA;border-radius:6px;padding:4px 9px;font-size:11.5px;font-weight:600;cursor:pointer;">Quitar</button>
            </div>
          `).join("")
        : '<div style="color:#94A3B8;font-size:12.5px;padding:8px 0;">Aún no hay correos extra agregados (todos los correos verificados ' + dom + ' ya pueden pasar).</div>';

      bodyEl.innerHTML = `
        <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:10px 12px;margin-bottom:14px;font-size:12px;">
          <div><strong>Dominio corporativo automático:</strong> ${dom}</div>
          <div style="margin-top:6px;"><strong>Administradores:</strong> ${admins || "—"}</div>
        </div>
        <form id="mtnet-add-user-form" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;">
          <input id="mtnet-new-email" type="email" required placeholder="correo@gmail.com o usuario@mtnet.com.mx" style="flex:2;min-width:200px;padding:8px 10px;border:1px solid #CBD5E1;border-radius:8px;font-size:12.5px;" />
          <input id="mtnet-new-note" type="text" placeholder="Nombre / área (opc.)" style="flex:1;min-width:120px;padding:8px 10px;border:1px solid #CBD5E1;border-radius:8px;font-size:12.5px;" />
          <button type="submit" style="background:#0057FE;color:#FFFFFF;border:none;border-radius:8px;padding:8px 14px;font-weight:700;font-size:12.5px;cursor:pointer;">+ Autorizar</button>
        </form>
        <div id="mtnet-users-msg" style="font-size:12px;margin-bottom:8px;color:#059669;"></div>
        <div style="margin-bottom:12px;">${usersHtml}</div>
        <div style="background:#FFFBEB;border:1px solid #FDE68A;color:#92400E;font-size:11.5px;padding:9px 11px;border-radius:8px;">
          <strong>Recordatorio Google Cloud:</strong> Mientras la app en Google Auth Platform siga en estado <em>Prueba</em>, recuerda agregar también este correo en <strong>Público → Usuarios de prueba (+ Add users)</strong>.
        </div>
      `;

      const form = document.getElementById("mtnet-add-user-form");
      if (form) {
        form.onsubmit = async (ev) => {
          ev.preventDefault();
          const email = document.getElementById("mtnet-new-email").value.trim();
          const note = document.getElementById("mtnet-new-note").value.trim();
          const r = await _origFetch(`${API_BASE}/api/auth/users`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, note }),
          });
          const resData = await r.json().catch(() => ({}));
          if (!r.ok) {
            document.getElementById("mtnet-users-msg").style.color = "#B91C1C";
            document.getElementById("mtnet-users-msg").textContent = resData.detail || "No se pudo agregar.";
            return;
          }
          await refreshUsersModalBody();
        };
      }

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

  function _consumeUrlAuthError() {
    try {
      const qs = new URLSearchParams(window.location.search || "");
      const errCode = qs.get("auth_error");
      if (!errCode) return "";
      const email = qs.get("email") || "";
      qs.delete("auth_error");
      qs.delete("email");
      const cleanQs = qs.toString();
      const newUrl = window.location.pathname + (cleanQs ? "?" + cleanQs : "") + (window.location.hash || "");
      window.history.replaceState({}, "", newUrl);
      if (errCode === "unauthorized") {
        return `La cuenta ${email || "seleccionada"} no está autorizada. Solicita acceso al administrador.`;
      }
      if (errCode === "cancelled") {
        return "Inicio de sesión cancelado. Intenta de nuevo cuando estés listo.";
      }
      if (errCode === "invalid_state") {
        return "La solicitud de acceso expiró. Presiona Continuar con Google nuevamente.";
      }
      return "No se pudo validar tu sesión con Google. Intenta nuevamente.";
    } catch (_) {
      return "";
    }
  }

  async function initAuth() {
    if (document.body) {
      renderAuthOverlay(false);
    }
    const urlErrorMsg = _consumeUrlAuthError();
    try {
      const resp = await _origFetch(`${API_BASE}/api/auth/me`);
      const data = await resp.json();
      authState = { ...authState, ...data, checked: true };
      window.MTNET_AUTH_USER = data.user || null;
      window.MTNET_AUTH_REQUIRED = Boolean(data.auth_required);

      if (!data.auth_required || data.authenticated) {
        removeAuthOverlay();
        if (data.auth_required) {
          renderUserTopbar();
          applyUserToAppState(data.user);
        }
        window.dispatchEvent(new CustomEvent("mtnet-auth-ready", { detail: data.user || null }));
      } else {
        renderAuthOverlay(true, urlErrorMsg);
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
