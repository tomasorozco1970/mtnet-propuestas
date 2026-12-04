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

SESSION_COOKIE_NAME = "mtnet_session"
OAUTH_STATE_COOKIE_NAME = "mtnet_oauth_state"
SESSION_TTL_SECONDS = 14 * 24 * 3600  # 14 días
GCS_ALLOWED_USERS_BLOB = "auth/allowed_users.json"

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
    return bool(os.environ.get("K_SERVICE")) and bool(get_google_client_id())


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


def _save_users_doc(users: List[Dict[str, str]], pending: Optional[List[Dict[str, str]]] = None) -> None:
    if pending is None:
        pending = _load_users_doc()["pending"]
    payload = json.dumps({"users": users, "pending": pending}, ensure_ascii=False, indent=2)
    if db._use_gcs():
        bucket = db._get_gcs_bucket()
        blob = bucket.blob(GCS_ALLOWED_USERS_BLOB)
        blob.upload_from_string(payload, content_type="application/json")
        return

    path = _local_users_path()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(payload)


def load_dynamic_allowed_users() -> List[Dict[str, str]]:
    return _load_users_doc()["users"]


def load_pending_users() -> List[Dict[str, str]]:
    return _load_users_doc()["pending"]


def add_allowed_user(email: str, note: str = "", added_by: str = "") -> List[Dict[str, str]]:
    clean = str(email or "").strip().lower()
    if not _EMAIL_RE.match(clean):
        raise AuthError("Ingresa un correo electrónico válido.", status_code=400)
    domain = get_allowed_domain()
    if domain and not clean.endswith(f"@{domain}"):
        raise AuthError(f"Solo se permiten correos corporativos @{domain}.", status_code=400)
    doc = _load_users_doc()
    users = [u for u in doc["users"] if str(u.get("email") or "").strip().lower() != clean]
    pending = [p for p in doc["pending"] if str(p.get("email") or "").strip().lower() != clean]
    users.append({
        "email": clean,
        "note": str(note or "").strip()[:120],
        "added_by": str(added_by or "").strip().lower(),
        "added_at": datetime.now(timezone.utc).isoformat(),
    })
    users.sort(key=lambda u: str(u.get("email") or ""))
    _save_users_doc(users, pending)
    return users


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
        return {
            "email": email,
            "name": str(payload.get("name") or email.split("@")[0]),
            "picture": str(payload.get("picture") or ""),
            "is_admin": email in get_admin_emails(),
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
