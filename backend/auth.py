"""
Módulo de Autenticación con Google Identity Services + Lista Blanca Corporativa (auth.py)
- Verifica tokens ID criptográficos de Google (`google.oauth2.id_token`)
- Autoriza por dominio (@mtnet.com.mx) y lista blanca administrada (env + GCS/local JSON)
- Emite cookies de sesión firmadas con HMAC-SHA256 (`HttpOnly`, `SameSite=Lax`, `Secure` en HTTPS)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlencode

import requests
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

import db

try:
    from google.api_core.exceptions import PreconditionFailed as GCSPreconditionFailed
except ImportError:
    GCSPreconditionFailed = Exception

SESSION_COOKIE_NAME = "mtnet_session"
OAUTH_STATE_COOKIE_NAME = "mtnet_oauth_state"
SESSION_TTL_SECONDS = 14 * 24 * 3600  # 14 días
GCS_ALLOWED_USERS_BLOB = "auth/allowed_users.json"
VALID_ROLES = ("admin", "editor", "catalog_admin", "viewer")
VALID_MODULES = (
    "datacenter",
    "cabling",
    "cctv",
    "dell_architect",
    "dc_physical",
)
MODULE_LABELS = {
    "datacenter": "Cotizador TI",
    "cabling": "Cableado",
    "cctv": "CCTV",
    "dell_architect": "Dell Architect",
    "dc_physical": "Data Center Física",
}

_GOOGLE_REQUEST = google_requests.Request()
_EPHEMERAL_SECRET: Optional[bytes] = None
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(txt: str) -> bytes:
    pad = "=" * (-len(txt) % 4)
    return base64.urlsafe_b64decode(txt + pad)


def _get_session_secret() -> bytes:
    global _EPHEMERAL_SECRET
    env_sec = str(os.environ.get("SESSION_SECRET") or "").strip()
    if env_sec:
        return env_sec.encode("utf-8")
    if _EPHEMERAL_SECRET is None:
        _EPHEMERAL_SECRET = secrets.token_bytes(32)
    return _EPHEMERAL_SECRET


def get_google_client_id() -> str:
    return str(os.environ.get("GOOGLE_CLIENT_ID") or "").strip()


def get_google_client_secret() -> str:
    return str(os.environ.get("GOOGLE_CLIENT_SECRET") or "").strip()


def get_allowed_domain() -> str:
    return str(os.environ.get("AUTH_ALLOWED_DOMAIN", "mtnet.com.mx") or "").strip().lower().lstrip("@")


def _parse_email_csv(raw: str) -> Set[str]:
    return {e.strip().lower() for e in str(raw or "").split(",") if e.strip() and "@" in e}


def get_admin_emails() -> Set[str]:
    if "AUTH_ADMIN_EMAILS" in os.environ:
        return _parse_email_csv(os.environ.get("AUTH_ADMIN_EMAILS") or "")
    return {"torozco@mtnet.com.mx"}


def get_env_allowed_emails() -> Set[str]:
    return _parse_email_csv(os.environ.get("AUTH_ALLOWED_EMAILS") or "")


def is_require_explicit_allowlist() -> bool:
    val = str(os.environ.get("AUTH_REQUIRE_EXPLICIT_ALLOWLIST", "true") or "").strip().lower()
    return val in ("1", "true", "yes", "on")


def is_auth_enforced() -> bool:
    val = str(os.environ.get("AUTH_REQUIRED") or "").strip().lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    # En Cloud Run (K_SERVICE presente), fail-closed por defecto.
    return bool(os.environ.get("K_SERVICE"))


def validate_auth_runtime() -> Optional[str]:
    """Verifica que en modo autenticado existan las credenciales mínimas en servidor."""
    if not is_auth_enforced():
        return None
    if os.environ.get("K_SERVICE") and not get_google_client_id():
        return "AUTH_REQUIRED activo en producción pero falta GOOGLE_CLIENT_ID en servidor."
    return None


def normalize_allowed_modules(modules: Optional[Any], role: str = "editor") -> List[str]:
    if str(role or "").strip().lower() == "admin":
        return list(VALID_MODULES)
    if modules is None:
        return list(VALID_MODULES)
    if isinstance(modules, (list, tuple, set)):
        allowed_set = {str(m or "").strip().lower() for m in modules}
        return [m for m in VALID_MODULES if m in allowed_set]
    return list(VALID_MODULES)


def role_capabilities(role: str) -> Dict[str, Any]:
    norm = str(role or "editor").strip().lower()
    if norm not in VALID_ROLES:
        norm = "editor"
    return {
        "role": norm,
        "is_admin": norm == "admin",
        "can_edit": norm in ("admin", "editor", "catalog_admin"),
        "can_approve": norm in ("admin", "editor"),
        "can_manage_catalog": norm in ("admin", "editor", "catalog_admin"),
    }


def user_can_access_module(user: Optional[Dict[str, Any]], module_key: str) -> bool:
    if not user:
        return False
    if user.get("is_admin") or str(user.get("role") or "").lower() == "admin":
        return True
    mods = user.get("allowed_modules")
    if mods is None:
        return True
    return str(module_key or "").strip().lower() in {str(m).strip().lower() for m in mods}


def _load_users_doc_with_gen() -> Tuple[Dict[str, List[Dict[str, Any]]], Optional[int]]:
    if db._use_gcs():
        bucket = db._get_gcs_bucket()
        blob = bucket.blob(GCS_ALLOWED_USERS_BLOB)
        try:
            if not blob.exists():
                return {"users": [], "pending": []}, 0
            blob.reload()
            gen = getattr(blob, "generation", None)
            raw = blob.download_as_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, dict):
                return {
                    "users": data.get("users") if isinstance(data.get("users"), list) else [],
                    "pending": data.get("pending") if isinstance(data.get("pending"), list) else [],
                }, gen
        except Exception:
            return {"users": [], "pending": []}, None
    return _load_users_doc(), None


def _local_users_path() -> str:
    db_dir = os.path.dirname(os.path.abspath(db.DB_PATH))
    return os.path.join(db_dir, "allowed_users.json")


def _load_users_doc() -> Dict[str, List[Dict[str, str]]]:
    if db._use_gcs():
        bucket = db._get_gcs_bucket()
        blob = bucket.blob(GCS_ALLOWED_USERS_BLOB)
        try:
            if not blob.exists():
                return {"users": [], "pending": []}
            raw = blob.download_as_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, dict):
                return {
                    "users": data.get("users") if isinstance(data.get("users"), list) else [],
                    "pending": data.get("pending") if isinstance(data.get("pending"), list) else [],
                }
        except Exception:
            return {"users": [], "pending": []}

    path = _local_users_path()
    if not os.path.exists(path):
        return {"users": [], "pending": []}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return {
                "users": data.get("users") if isinstance(data.get("users"), list) else [],
                "pending": data.get("pending") if isinstance(data.get("pending"), list) else [],
            }
    except Exception:
        pass
    return {"users": [], "pending": []}


def _save_users_doc(
    users: List[Dict[str, Any]],
    pending: Optional[List[Dict[str, Any]]] = None,
    expected_gen: Optional[int] = None,
) -> None:
    if pending is None:
        pending = _load_users_doc()["pending"]
    payload = json.dumps({"users": users, "pending": pending}, ensure_ascii=False, indent=2)
    if db._use_gcs():
        bucket = db._get_gcs_bucket()
        blob = bucket.blob(GCS_ALLOWED_USERS_BLOB)
        if expected_gen is not None:
            blob.upload_from_string(payload, content_type="application/json", if_generation_match=expected_gen)
        else:
            blob.upload_from_string(payload, content_type="application/json")
        return

    path = _local_users_path()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(payload)


def load_dynamic_allowed_users() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for u in _load_users_doc()["users"]:
        if not isinstance(u, dict):
            continue
        r = str(u.get("role") or "editor").strip().lower()
        if r not in VALID_ROLES:
            r = "editor"
        mods = normalize_allowed_modules(u.get("allowed_modules"), r)
        out.append({**u, "role": r, "allowed_modules": mods})
    return out


def load_pending_users() -> List[Dict[str, str]]:
    return _load_users_doc()["pending"]


def add_allowed_user(
    email: str,
    note: str = "",
    added_by: str = "",
    role: str = "editor",
    allowed_modules: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    clean = str(email or "").strip().lower()
    if not _EMAIL_RE.match(clean):
        raise AuthError("Ingresa un correo electrónico válido.", status_code=400)
    domain = get_allowed_domain()
    if domain and not clean.endswith(f"@{domain}"):
        raise AuthError(f"Solo se permiten correos corporativos @{domain}.", status_code=400)
    clean_role = str(role or "editor").strip().lower()
    if clean_role not in VALID_ROLES:
        clean_role = "editor"
    norm_mods = normalize_allowed_modules(allowed_modules, clean_role)
    for attempt in range(3):
        doc, gen = _load_users_doc_with_gen()
        users = [u for u in doc["users"] if str(u.get("email") or "").strip().lower() != clean]
        pending = [p for p in doc["pending"] if str(p.get("email") or "").strip().lower() != clean]
        users.append({
            "email": clean,
            "role": clean_role,
            "allowed_modules": norm_mods,
            "note": str(note or "").strip()[:120],
            "added_by": str(added_by or "").strip().lower(),
            "added_at": datetime.now(timezone.utc).isoformat(),
        })
        users.sort(key=lambda u: str(u.get("email") or ""))
        try:
            _save_users_doc(users, pending, expected_gen=gen)
            return load_dynamic_allowed_users()
        except GCSPreconditionFailed:
            if attempt == 2:
                raise AuthError("Conflicto concurrente actualizando usuarios; intenta de nuevo.", status_code=409)
    return load_dynamic_allowed_users()


def update_user_access(
    email: str,
    role: Optional[str] = None,
    allowed_modules: Optional[Any] = None,
    note: Optional[str] = None,
) -> List[Dict[str, Any]]:
    clean = str(email or "").strip().lower()
    if clean in get_admin_emails():
        raise AuthError("El rol de administrador principal se administra por configuración del servidor.", status_code=400)
    if role is not None:
        clean_role = str(role).strip().lower()
        if clean_role not in VALID_ROLES:
            raise AuthError("Rol inválido. Usa 'admin', 'editor', 'catalog_admin' o 'viewer'.", status_code=400)
    else:
        clean_role = None

    for attempt in range(3):
        doc, gen = _load_users_doc_with_gen()
        found = False
        users = []
        for u in doc["users"]:
            if str(u.get("email") or "").strip().lower() == clean:
                found = True
                next_role = clean_role or str(u.get("role") or "editor").strip().lower()
                if next_role not in VALID_ROLES:
                    next_role = "editor"
                next_mods = (
                    normalize_allowed_modules(allowed_modules, next_role)
                    if allowed_modules is not None
                    else normalize_allowed_modules(u.get("allowed_modules"), next_role)
                )
                updated = {**u, "role": next_role, "allowed_modules": next_mods}
                if note is not None:
                    updated["note"] = str(note).strip()[:120]
                u = updated
            users.append(u)
        if not found:
            raise AuthError("Usuario no encontrado en lista blanca.", status_code=404)
        try:
            _save_users_doc(users, doc["pending"], expected_gen=gen)
            return load_dynamic_allowed_users()
        except GCSPreconditionFailed:
            if attempt == 2:
                raise AuthError("Conflicto concurrente actualizando permisos; intenta de nuevo.", status_code=409)
    return load_dynamic_allowed_users()


def set_user_role(email: str, role: str) -> List[Dict[str, Any]]:
    return update_user_access(email, role=role)


def get_user_role(email: str) -> str:
    clean = str(email or "").strip().lower()
    if clean in get_admin_emails():
        return "admin"
    for u in load_dynamic_allowed_users():
        if str(u.get("email") or "").strip().lower() == clean:
            r = str(u.get("role") or "editor").strip().lower()
            return r if r in VALID_ROLES else "editor"
    if clean in get_env_allowed_emails():
        return "editor"
    return "viewer"


def get_user_allowed_modules(email: str, role: Optional[str] = None) -> List[str]:
    clean = str(email or "").strip().lower()
    eff_role = str(role or get_user_role(clean)).strip().lower()
    if eff_role == "admin" or clean in get_admin_emails():
        return list(VALID_MODULES)
    for u in load_dynamic_allowed_users():
        if str(u.get("email") or "").strip().lower() == clean:
            return normalize_allowed_modules(u.get("allowed_modules"), eff_role)
    if clean in get_env_allowed_emails():
        return list(VALID_MODULES)
    return list(VALID_MODULES)


def remove_allowed_user(email: str) -> List[Dict[str, str]]:
    clean = str(email or "").strip().lower()
    if clean in get_admin_emails():
        raise AuthError("No puedes eliminar una cuenta de administrador.", status_code=400)
    doc = _load_users_doc()
    users = [u for u in doc["users"] if str(u.get("email") or "").strip().lower() != clean]
    _save_users_doc(users, doc["pending"])
    return users


def record_pending_user(email: str, name: str = "") -> None:
    clean = str(email or "").strip().lower()
    domain = get_allowed_domain()
    if not _EMAIL_RE.match(clean):
        return
    if domain and not clean.endswith(f"@{domain}"):
        return
    if is_email_authorized(clean):
        return
    doc = _load_users_doc()
    pending = [p for p in doc["pending"] if str(p.get("email") or "").strip().lower() != clean]
    pending.insert(0, {
        "email": clean,
        "name": str(name or "").strip()[:120],
        "requested_at": datetime.now(timezone.utc).isoformat(),
    })
    _save_users_doc(doc["users"], pending[:100])


def remove_pending_user(email: str) -> List[Dict[str, str]]:
    clean = str(email or "").strip().lower()
    doc = _load_users_doc()
    pending = [p for p in doc["pending"] if str(p.get("email") or "").strip().lower() != clean]
    _save_users_doc(doc["users"], pending)
    return pending


def is_email_authorized(email: str) -> bool:
    clean = str(email or "").strip().lower()
    if not _EMAIL_RE.match(clean):
        return False
    domain = get_allowed_domain()
    if domain and not clean.endswith(f"@{domain}"):
        return False
    if clean in get_admin_emails() or clean in get_env_allowed_emails():
        return True
    if not is_require_explicit_allowlist():
        return True
    dynamic_emails = {str(u.get("email") or "").strip().lower() for u in load_dynamic_allowed_users()}
    return clean in dynamic_emails


def verify_google_id_token(token: str) -> Dict[str, Any]:
    client_id = get_google_client_id()
    if not client_id:
        raise AuthError("GOOGLE_CLIENT_ID no está configurado en el servidor.", status_code=500)
    if not token or not isinstance(token, str):
        raise AuthError("Token de Google faltante o inválido.", status_code=401)
    try:
        claims = google_id_token.verify_oauth2_token(token, _GOOGLE_REQUEST, client_id)
    except Exception as exc:
        raise AuthError(f"Token de Google inválido o expirado: {exc}", status_code=401)

    iss = str(claims.get("iss") or "")
    if iss not in ("accounts.google.com", "https://accounts.google.com"):
        raise AuthError("Emisor de token no autorizado.", status_code=401)
    if claims.get("email_verified") is not True:
        raise AuthError("Tu cuenta de Google no tiene el correo verificado.", status_code=403)

    email = str(claims.get("email") or "").strip().lower()
    if not _EMAIL_RE.match(email):
        raise AuthError("No se recibió un correo válido desde Google.", status_code=401)
    domain = get_allowed_domain()
    hd = str(claims.get("hd") or "").strip().lower()
    # Permitir cuentas Google personales vinculadas a correo corporativo (no incluyen claim `hd`),
    # siempre que `email_verified` sea True y el correo pertenezca a `@domain`.
    if domain and (not email.endswith(f"@{domain}") or (hd and hd != domain)):
        raise AuthError(f"Cuenta fuera del dominio corporativo @{domain}.", status_code=403)

    return {
        "email": email,
        "name": str(claims.get("name") or email.split("@")[0]).strip(),
        "picture": str(claims.get("picture") or "").strip(),
    }


def create_session_token(email: str, name: str, picture: str = "", ttl_seconds: int = SESSION_TTL_SECONDS) -> str:
    clean_email = str(email or "").strip().lower()
    payload = {
        "email": clean_email,
        "name": str(name or "").strip(),
        "picture": str(picture or "").strip(),
        "exp": int(time.time()) + int(ttl_seconds),
    }
    body_b64 = _b64u_encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    sig = hmac.new(_get_session_secret(), body_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{body_b64}.{_b64u_encode(sig)}"


def parse_session_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    try:
        body_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(_get_session_secret(), body_b64.encode("ascii"), hashlib.sha256).digest()
        provided_sig = _b64u_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64u_decode(body_b64).decode("utf-8"))
        if not isinstance(payload, dict):
            return None
        if int(payload.get("exp") or 0) <= int(time.time()):
            return None
        email = str(payload.get("email") or "").strip().lower()
        if not is_email_authorized(email):
            return None
        role = get_user_role(email)
        caps = role_capabilities(role)
        allowed_modules = get_user_allowed_modules(email, role)
        return {
            "email": email,
            "name": str(payload.get("name") or email.split("@")[0]),
            "picture": str(payload.get("picture") or ""),
            "allowed_modules": allowed_modules,
            **caps,
        }
    except Exception:
        return None


def sanitize_next_path(next_path: Optional[str]) -> str:
    val = str(next_path or "/").strip()
    if not val.startswith("/") or val.startswith("//") or val.startswith("/\\"):
        return "/"
    return val


def create_oauth_state_token(next_path: str = "/") -> str:
    payload = {
        "nonce": secrets.token_hex(16),
        "next": sanitize_next_path(next_path),
        "exp": int(time.time()) + 600,
    }
    body_b64 = _b64u_encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    sig = hmac.new(_get_session_secret(), body_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{body_b64}.{_b64u_encode(sig)}"


def verify_oauth_state_token(state_param: Optional[str], cookie_state: Optional[str]) -> Optional[str]:
    if not state_param or not cookie_state or "." not in state_param:
        return None
    if not hmac.compare_digest(str(state_param), str(cookie_state)):
        return None
    try:
        body_b64, sig_b64 = state_param.split(".", 1)
        expected_sig = hmac.new(_get_session_secret(), body_b64.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected_sig, _b64u_decode(sig_b64)):
            return None
        payload = json.loads(_b64u_decode(body_b64).decode("utf-8"))
        if int(payload.get("exp") or 0) <= int(time.time()):
            return None
        return sanitize_next_path(payload.get("next"))
    except Exception:
        return None


def build_google_authorize_url(redirect_uri: str, state: str) -> str:
    client_id = get_google_client_id()
    if not client_id:
        raise AuthError("GOOGLE_CLIENT_ID no está configurado en el servidor.", status_code=500)
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)


def exchange_google_code_for_user(code: str, redirect_uri: str) -> Dict[str, Any]:
    client_id = get_google_client_id()
    client_secret = get_google_client_secret()
    if not client_id or not client_secret:
        raise AuthError("Faltan credenciales OAuth (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).", status_code=500)
    if not code:
        raise AuthError("Falta código de autorización de Google.", status_code=400)

    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=15,
    )
    if resp.status_code != 200:
        raise AuthError(f"Error intercambiando código con Google (HTTP {resp.status_code}).", status_code=401)
    token_data = resp.json()
    raw_id_token = str(token_data.get("id_token") or "")
    if not raw_id_token:
        raise AuthError("Google no devolvió id_token.", status_code=401)
    return verify_google_id_token(raw_id_token)
