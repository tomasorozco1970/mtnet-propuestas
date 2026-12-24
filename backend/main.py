"""
Servidor Backend FastAPI para el Generador de Propuestas MTnet (main.py)
Preparado para despliegue en Google Cloud Run (PORT=8080) y ejecución local.
"""

from __future__ import annotations
import base64
from datetime import datetime, timezone
import io
import json
import os
import re
import zipfile
from typing import Dict, Any, Optional, List
from urllib.parse import urlencode

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from pricing_engine import DEFAULT_PROPOSAL_DATA, calculate_proposal, fetch_dof_rate
from parsers import (
    parse_supplier_quote_file,
    parse_supplier_quote_text,
    parse_multiple_supplier_quote_files,
    parse_annex_content,
    parse_multiple_annex_files,
    deduce_annexes_from_proposal,
)
from generators import generate_excel_bytes, generate_word_bytes, generate_pptx_bytes
from validator import validate_proposal
from diagrams import generate_architecture_diagram
from ai_diagrams import AIDiagramError, ai_status, get_job, start_job, generate_ai_diagram_bytes, get_api_key
from db import (
    init_db,
    save_project,
    list_projects,
    get_project,
    delete_project,
    list_project_revisions,
    get_project_revision,
    update_project_permissions,
    rename_project,
    compute_proposal_snapshot_hash,
    ProjectPermissionError,
    ProjectConflictError,
)
from scs_engine import (
    compute_scs_design,
    convert_scs_bom_to_mtnet_proposal,
    DEFAULT_SCS_CATALOG,
    get_effective_scs_catalog,
    match_multiple_supplier_quotes,
    render_blueprint_to_canvas_png,
    build_supplier_quote_review,
    propose_scs_refinement,
)
from engineering_agents import (
    verify_scs_datasheets,
    verify_cctv_datasheets,
    run_scs_agent_pipeline,
    run_cctv_agent_pipeline,
    refresh_official_standards_vectors,
)
from cctv_engine import (
    list_all_camera_models,
    save_custom_camera_model,
    delete_custom_camera_model,
    compute_cctv_design,
    auto_design_cctv_from_zones,
    research_cctv_brand_and_vms_online,
    research_specific_camera_model_online,
    convert_cctv_bom_to_mtnet_proposal,
    upload_cctv_price_list,
    list_cctv_price_lists,
    delete_cctv_price_list,
    list_discount_rules,
    upsert_discount_rule,
    delete_discount_rule,
    apply_price_lists_and_discounts,
    propose_cctv_refinement,
    DEFAULT_INFRA_CATALOG,
    VMS_PLATFORM_DEFS,
)
from dc_physical_engine import (
    test_gemini_connection as dc_test_gemini,
    run_dc_agent_pipeline,
    run_nanobanana_render,
)
from dell_architect_engine import (
    DELL_CURRENT_CATALOG,
    parse_workload_file,
    parse_workload_image,
    verify_dell_datasheets,
    deduce_dell_requirements_from_narrative,
    run_dell_agent_pipeline,
    propose_dell_refinement,
    build_dell_configurator_export_json,
    build_dell_osc_capture_guide,
    generate_dell_osc_guide_xlsx,
    generate_dell_osc_guide_docx,
    import_dell_osc_excel,
    validate_dell_configurator,
    convert_dell_bom_to_mtnet_proposal,
    prepare_dell_datacenter_handoff,
)
from vector_store import (
    get_vector_store_stats,
    index_uploaded_document,
    vector_search,
)
from auth import (
    OAUTH_STATE_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    AuthError,
    MODULE_LABELS,
    VALID_MODULES,
    VALID_ROLES,
    add_allowed_user,
    build_google_authorize_url,
    create_oauth_state_token,
    create_session_token,
    exchange_google_code_for_user,
    get_admin_emails,
    get_allowed_domain,
    get_env_allowed_emails,
    get_google_client_id,
    get_google_client_secret,
    is_auth_enforced,
    is_email_authorized,
    is_require_explicit_allowlist,
    load_dynamic_allowed_users,
    load_pending_users,
    parse_session_token,
    record_pending_user,
    remove_allowed_user,
    remove_pending_user,
    role_capabilities,
    sanitize_next_path,
    set_user_role,
    update_user_access,
    user_can_access_module,
    validate_auth_runtime,
    verify_google_id_token,
    verify_oauth_state_token,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")


def _resolve_template(filename: str, fallback_paths: list[str]) -> str:
    candidate = os.path.join(TEMPLATES_DIR, filename)
    if os.path.exists(candidate):
        return candidate
    for p in fallback_paths:
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"No se encontró la plantilla requerida: {filename}")


def get_excel_template_path() -> str:
    return _resolve_template(
        "SCJ2926-A01_Corregido.xlsm",
        [
            os.path.join(PROJECT_ROOT, "SCJ2926-A01_Corregido.xlsm"),
        ],
    )


def get_word_template_path() -> str:
    return _resolve_template(
        "plantilla_word.docx",
        [
            os.path.join(PROJECT_ROOT, "plantilla_word.docx"),
        ],
    )


def get_pptx_template_path() -> str:
    return _resolve_template(
        "plantilla_presentacion.pptx",
        [
            os.path.join(PROJECT_ROOT, "plantilla_presentacion.pptx"),
        ],
    )


app = FastAPI(
    title="MTnet Proposal Studio API",
    description="Motor de Cotización y Generación de Propuestas (Excel, Word y Presentación) con Tipo de Cambio DOF",
    version="1.0.0",
)

_DEFAULT_CORS = (
    "https://mtnet-propuestas-725323529075.us-central1.run.app,"
    "http://localhost:8080,http://127.0.0.1:8080,http://localhost:8099,http://127.0.0.1:8099"
)
_CORS_ORIGINS = [
    o.strip().rstrip("/")
    for o in str(os.environ.get("CORS_ALLOWED_ORIGINS") or _DEFAULT_CORS).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


def _is_https_request(request: Request) -> bool:
    proto = str(request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto == "https"


def _get_request_actor(request: Request) -> Dict[str, Any]:
    """Obtiene el usuario autenticado en sesión; en desarrollo local sin auth permite cookie o fallback local-admin."""
    st_user = getattr(request.state, "user", None)
    if st_user:
        return st_user
    cookie_user = parse_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    if cookie_user:
        return cookie_user
    if is_auth_enforced():
        raise HTTPException(status_code=401, detail="Sesión requerida.")
    return {
        "email": "local-admin@mtnet.com.mx",
        "name": "Local Admin",
        **role_capabilities("admin"),
    }


def _require_editor(request: Request) -> Dict[str, Any]:
    actor = _get_request_actor(request)
    if not actor.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tu rol (solo consulta) no permite editar ni guardar.")
    return actor


def _require_catalog_manager(request: Request) -> Dict[str, Any]:
    actor = _get_request_actor(request)
    if not actor.get("can_manage_catalog", True):
        raise HTTPException(status_code=403, detail="No tienes permiso para modificar catálogos, listas o base vectorial.")
    return actor


def _required_module_for_api(path: str) -> Optional[str]:
    if path.startswith("/api/scs/"):
        return "cabling"
    if path.startswith("/api/cctv/"):
        return "cctv"
    if path.startswith("/api/dell/"):
        return "dell_architect"
    if path in ("/api/agent-pipeline", "/api/nanobanana-render", "/api/test-gemini"):
        return "dc_physical"
    if path == "/api/initial-data" or path.startswith("/api/generate/"):
        return "datacenter"
    return None


def _required_module_for_page(path: str) -> Optional[str]:
    if path == "/datacenter":
        return "datacenter"
    if path == "/cabling":
        return "cabling"
    if path == "/cctv":
        return "cctv"
    if path == "/dell-architect":
        return "dell_architect"
    if path in ("/dc-physical", "/dc-physical/"):
        return "dc_physical"
    return None


@app.middleware("http")
async def enforce_auth_and_headers(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path != "/api/health" and not path.startswith("/api/auth/"):
        auth_cfg_err = validate_auth_runtime()
        if auth_cfg_err:
            return JSONResponse(status_code=503, content={"detail": auth_cfg_err})
        if is_auth_enforced():
            user = parse_session_token(request.cookies.get(SESSION_COOKIE_NAME))
            if not user:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Sesión requerida. Inicia sesión con tu cuenta de Google autorizada."},
                )
            req_mod = _required_module_for_api(path)
            if req_mod and not user_can_access_module(user, req_mod):
                return JSONResponse(
                    status_code=403,
                    content={"detail": f"Tu perfil no tiene acceso al módulo '{MODULE_LABELS.get(req_mod, req_mod)}'."},
                )
            request.state.user = user
        else:
            cookie_user = parse_session_token(request.cookies.get(SESSION_COOKIE_NAME))
            if cookie_user:
                request.state.user = cookie_user
    elif is_auth_enforced():
        page_mod = _required_module_for_page(path)
        if page_mod:
            user = parse_session_token(request.cookies.get(SESSION_COOKIE_NAME))
            if user and not user_can_access_module(user, page_mod):
                mod_name = MODULE_LABELS.get(page_mod, page_mod)
                from fastapi.responses import HTMLResponse
                return HTMLResponse(
                    status_code=403,
                    content=(
                        f"<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><title>Acceso Restringido</title>"
                        f"<style>body{{font-family:-apple-system,BlinkMacSystemFont,sans-serif;background:#0A1128;color:#fff;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:20px;}}"
                        f".box{{max-width:460px;background:#fff;color:#0F172A;border-radius:14px;padding:28px;text-align:center;box-shadow:0 20px 50px rgba(0,0,0,0.4);}}"
                        f"a{{display:inline-block;margin-top:16px;background:#0057FE;color:#fff;text-decoration:none;padding:10px 18px;border-radius:8px;font-weight:700;}}</style></head>"
                        f"<body><div class='box'><h2>🚫 Módulo no habilitado</h2>"
                        f"<p>Tu perfil (<strong>{user.get('role', 'editor')}</strong>) no tiene permiso para acceder a <strong>{mod_name}</strong>.</p>"
                        f"<p style='font-size:13px;color:#64748B;'>Si necesitas acceso, solicítalo al administrador.</p>"
                        f"<a href='/portal'>← Volver al Portal MTnet</a></div></body></html>"
                    ),
                )

    response = await call_next(request)
    if path in ("/", "/datacenter", "/cabling", "/cctv", "/dell-architect", "/dc-physical", "/dc-physical/", "/portal") or path.startswith("/assets") or path.startswith("/dc-physical/") or path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB máximo por archivo subido
MAX_RAW_TEXT_CHARS = 250_000  # Máximo ~250k caracteres para entradas de texto pegado


def _validate_raw_text_limit(raw_text: Optional[str]) -> None:
    if raw_text and len(raw_text) > MAX_RAW_TEXT_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"El texto excede el límite máximo permitido ({MAX_RAW_TEXT_CHARS:,} caracteres).",
        )


async def _read_upload_limited(upload: UploadFile) -> bytes:
    data = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="El archivo excede el límite máximo permitido de 25 MB.",
        )
    if not data:
        raise HTTPException(status_code=400, detail="El archivo recibido está vacío.")
    return data


def _safe_template_exists(getter_fn) -> bool:
    try:
        return os.path.exists(getter_fn())
    except FileNotFoundError:
        return False


@app.get("/api/health")
def health_check():
    from db import get_storage_info
    tpl_status = {
        "excel": _safe_template_exists(get_excel_template_path),
        "word": _safe_template_exists(get_word_template_path),
        "pptx": _safe_template_exists(get_pptx_template_path),
    }
    return {
        "status": "ok" if all(tpl_status.values()) else "degraded",
        "service": "mtnet-proposal-studio",
        "auth_required": is_auth_enforced(),
        "storage": get_storage_info(),
        "templates": tpl_status,
    }


def _require_admin_user(request: Request) -> Dict[str, Any]:
    if not is_auth_enforced():
        return {"email": "local-admin@mtnet.com.mx", "name": "Local Admin", "is_admin": True}
    user = parse_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    if not user:
        raise HTTPException(status_code=401, detail="Sesión requerida.")
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Solo el administrador puede gestionar usuarios.")
    return user


@app.get("/api/auth/me")
def api_auth_me(request: Request):
    enforced = is_auth_enforced()
    user = parse_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    admins = sorted(get_admin_emails())
    return {
        "auth_required": enforced,
        "google_client_id": get_google_client_id(),
        "oauth_mode": "redirect" if get_google_client_secret() else "gsi",
        "has_redirect": bool(get_google_client_secret()),
        "allowed_domain": get_allowed_domain(),
        "admin_contact": admins[0] if admins else "torozco@mtnet.com.mx",
        "authenticated": bool(user) if enforced else True,
        "user": user,
    }


def _build_oauth_callback_uri(request: Request) -> str:
    override = str(os.environ.get("GOOGLE_REDIRECT_URI") or "").strip()
    if override:
        return override
    proto = "https" if _is_https_request(request) else (request.url.scheme or "http")
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}/api/auth/callback"


@app.get("/api/auth/login")
def api_auth_login(request: Request, next: str = "/"):
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(":")[0].strip().lower()
    canonical_origin = str(
        os.environ.get("AUTH_CANONICAL_ORIGIN")
        or ("https://mtnet-propuestas-725323529075.us-central1.run.app" if host == "mtnet-propuestas-rlmcotnh7q-uc.a.run.app" else "")
    ).strip().rstrip("/")
    if canonical_origin:
        from urllib.parse import urlparse
        target_host = (urlparse(canonical_origin).hostname or "").lower()
        if target_host and host and host != target_host:
            safe_next = sanitize_next_path(next)
            return RedirectResponse(
                url=f"{canonical_origin}/api/auth/login?{urlencode({'next': safe_next})}",
                status_code=302,
            )

    state = create_oauth_state_token(next)
    callback_uri = _build_oauth_callback_uri(request)
    try:
        auth_url = build_google_authorize_url(callback_uri, state)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    resp = RedirectResponse(url=auth_url, status_code=302)
    resp.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value=state,
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
    )
    return resp


@app.get("/api/auth/callback")
def api_auth_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
):
    if error:
        qs = urlencode({"auth_error": "cancelled"})
        return RedirectResponse(url=f"/?{qs}", status_code=302)

    cookie_state = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
    next_path = verify_oauth_state_token(state, cookie_state)
    if not next_path:
        qs = urlencode({"auth_error": "invalid_state"})
        return RedirectResponse(url=f"/?{qs}", status_code=302)

    callback_uri = _build_oauth_callback_uri(request)
    try:
        info = exchange_google_code_for_user(code or "", callback_uri)
    except AuthError as exc:
        print(f"[auth_callback] AuthError ({exc.status_code}) callback_uri={callback_uri}: {exc.message}", flush=True)
        qs = urlencode({"auth_error": "google_failed"})
        return RedirectResponse(url=f"/?{qs}", status_code=302)

    email = info["email"]
    if not is_email_authorized(email):
        domain = get_allowed_domain()
        if domain and email.endswith(f"@{domain}"):
            record_pending_user(email, info.get("name", ""))
            err_code = "pending_approval"
        else:
            err_code = "domain_restricted"
        qs = urlencode({"auth_error": err_code, "email": email})
        resp = RedirectResponse(url=f"/?{qs}", status_code=302)
        resp.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
        return resp

    session_token = create_session_token(email, info["name"], info.get("picture", ""))
    resp = RedirectResponse(url=next_path, status_code=302)
    resp.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
    )
    return resp


@app.post("/api/auth/google")
def api_auth_google(body: Dict[str, Any], request: Request):
    credential = str((body or {}).get("credential") or "").strip()
    try:
        info = verify_google_id_token(credential)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    email = info["email"]
    if not is_email_authorized(email):
        admins = sorted(get_admin_emails())
        admin_hint = f" ({admins[0]})" if admins else ""
        domain = get_allowed_domain()
        if domain and email.endswith(f"@{domain}"):
            record_pending_user(email, info.get("name", ""))
            raise HTTPException(
                status_code=403,
                detail=f"Tu correo {email} ya está verificado, pero se encuentra en espera de autorización del administrador{admin_hint}.",
            )
        raise HTTPException(
            status_code=403,
            detail=f"Acceso restringido: solo se permiten cuentas corporativas @{domain or 'mtnet.com.mx'} autorizadas.",
        )

    session_token = create_session_token(email, info["name"], info.get("picture", ""))
    user_obj = {
        "email": email,
        "name": info["name"],
        "picture": info.get("picture", ""),
        "is_admin": email in get_admin_emails(),
    }
    resp = JSONResponse({"status": "ok", "user": user_obj})
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
    )
    return resp


@app.post("/api/auth/logout")
def api_auth_logout():
    resp = JSONResponse({"status": "ok"})
    resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return resp


@app.get("/api/auth/users")
def api_auth_list_users(request: Request):
    admin_user = _require_admin_user(request)
    return {
        "allowed_domain": get_allowed_domain(),
        "require_explicit_allowlist": is_require_explicit_allowlist(),
        "admins": sorted(get_admin_emails()),
        "env_allowed": sorted(get_env_allowed_emails()),
        "users": load_dynamic_allowed_users(),
        "pending": load_pending_users(),
        "valid_roles": list(VALID_ROLES),
        "modules": [{"key": k, "label": MODULE_LABELS[k]} for k in VALID_MODULES],
        "google_console_url": f"https://console.cloud.google.com/auth/audience?project=ia-mtnet&authuser={admin_user['email']}",
    }


@app.post("/api/auth/users")
def api_auth_add_user(body: Dict[str, Any], request: Request):
    admin_user = _require_admin_user(request)
    email = str((body or {}).get("email") or "").strip().lower()
    note = str((body or {}).get("note") or "").strip()
    role = str((body or {}).get("role") or "editor").strip().lower()
    allowed_modules = (body or {}).get("allowed_modules")
    try:
        users = add_allowed_user(
            email,
            note=note,
            added_by=admin_user["email"],
            role=role,
            allowed_modules=allowed_modules,
        )
        return {"status": "ok", "users": users, "pending": load_pending_users()}
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.put("/api/auth/users/{email}/role")
def api_auth_set_user_role(email: str, body: Dict[str, Any], request: Request):
    _require_admin_user(request)
    role = str((body or {}).get("role") or "editor").strip().lower()
    try:
        users = set_user_role(email, role)
        return {"status": "ok", "users": users}
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.put("/api/auth/users/{email}/access")
def api_auth_update_user_access(email: str, body: Dict[str, Any], request: Request):
    _require_admin_user(request)
    payload = body or {}
    role = payload.get("role")
    allowed_modules = payload.get("allowed_modules")
    note = payload.get("note")
    try:
        users = update_user_access(
            email,
            role=str(role).strip().lower() if role is not None else None,
            allowed_modules=allowed_modules,
            note=note,
        )
        return {"status": "ok", "users": users}
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.delete("/api/auth/users/{email}")
def api_auth_remove_user(email: str, request: Request):
    _require_admin_user(request)
    try:
        users = remove_allowed_user(email)
        return {"status": "ok", "users": users, "pending": load_pending_users()}
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.delete("/api/auth/pending/{email}")
def api_auth_dismiss_pending(email: str, request: Request):
    _require_admin_user(request)
    pending = remove_pending_user(email)
    return {"status": "ok", "pending": pending}


@app.get("/api/initial-data")
def get_initial_data():
    """Devuelve los datos iniciales de la plantilla SCJ2926-A01 ya calculados."""
    return calculate_proposal(DEFAULT_PROPOSAL_DATA)


@app.get("/api/dof")
def get_dof_exchange_rate():
    """Consulta el tipo de cambio oficial del Diario Oficial de la Federación (DOF / Banxico)."""
    return fetch_dof_rate()


@app.post("/api/calculate")
def api_calculate(payload: Dict[str, Any]):
    """Recalcula todas las partidas, coberturas cambiarias USD<->MXN, márgenes GP y viáticos."""
    try:
        return calculate_proposal(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/parse-quote")
async def api_parse_quote(
    file: Optional[UploadFile] = File(None),
    raw_text: Optional[str] = Form(None),
    default_currency: str = Form("MXN"),
    language: Optional[str] = Form("Español"),
):
    """
    Fuente 2: Recibe una cotización de proveedor/mayorista (archivo .pdf, .xlsx, .xlsm, .csv, .docx o texto)
    y devuelve las partidas con sus costos base listos para cotizar.
    """
    try:
        is_en = (language or "").strip().lower() in ("inglés", "ingles", "en", "english")
        if file and file.filename:
            content = await _read_upload_limited(file)
            return await run_in_threadpool(parse_supplier_quote_file, file.filename, content, default_currency, is_en=is_en)
        elif raw_text and raw_text.strip():
            _validate_raw_text_limit(raw_text)
            return await run_in_threadpool(parse_supplier_quote_text, raw_text, default_currency, is_en=is_en)
        else:
            raise HTTPException(status_code=400, detail="Proporcione un archivo o texto con la cotización de proveedor.")
    except HTTPException:
        raise
    except Exception:
        import traceback
        import uuid
        err_ref = uuid.uuid4().hex[:8]
        print(f"[parse-quote][ref={err_ref}] Error inesperado:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"No se pudo analizar la cotización (Ref: {err_ref}).")


@app.post("/api/parse-quotes-batch")
async def api_parse_quotes_batch(
    files: List[UploadFile] = File(...),
    default_currency: str = Form("AUTO"),
    language: Optional[str] = Form("Español"),
    osc_discount_pct: float = Form(0.0),
):
    """Analiza en paralelo múltiples cotizaciones (.pdf, .xlsx, .xls, .csv, .docx, .txt e imágenes) y las unifica."""
    try:
        is_en = (language or "").strip().lower() in ("inglés", "ingles", "en", "english")
        files_payload = []
        for f in files:
            if not f or not f.filename:
                continue
            raw = await _read_upload_limited(f)
            files_payload.append((f.filename, raw))
        if not files_payload:
            raise HTTPException(status_code=400, detail="Selecciona al menos un archivo válido.")
        return await run_in_threadpool(
            parse_multiple_supplier_quote_files,
            files_payload,
            default_currency,
            is_en,
            osc_discount_pct,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        import traceback
        import uuid
        err_ref = uuid.uuid4().hex[:8]
        print(f"[parse-quotes-batch][ref={err_ref}] Error inesperado:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"No se pudieron consolidar las cotizaciones (Ref: {err_ref}).")


@app.post("/api/parse-annex")
async def api_parse_annex(
    file: Optional[UploadFile] = File(None),
    raw_text: Optional[str] = Form(None),
    target_scope: str = Form("all"),
    language: str = Form("Español"),
    items_json: Optional[str] = Form(None),
):
    """
    Fuente 3: Recibe un Anexo Técnico/Descriptivo (.pdf, .docx, .pptx, .txt, .md o texto)
    y clasifica la información para Notas del Excel, Detalle del Word y Diapositivas de la Presentación.
    """
    try:
        items_list = None
        if items_json and items_json.strip():
            try:
                parsed_items = json.loads(items_json)
                if isinstance(parsed_items, list):
                    items_list = parsed_items
            except Exception:
                items_list = None
        if file and file.filename:
            content = await _read_upload_limited(file)
            return await run_in_threadpool(parse_annex_content, file.filename, content, target_scope, language=language, items=items_list)
        elif raw_text and raw_text.strip():
            _validate_raw_text_limit(raw_text)
            return await run_in_threadpool(parse_annex_content, "anexo.txt", raw_text.encode("utf-8"), target_scope, language=language, items=items_list)
        else:
            raise HTTPException(status_code=400, detail="Proporcione un archivo o texto de anexo técnico.")
    except HTTPException:
        raise
    except Exception:
        import traceback
        import uuid
        err_ref = uuid.uuid4().hex[:8]
        print(f"[parse-annex][ref={err_ref}] Error inesperado:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"No se pudo procesar el anexo técnico (Ref: {err_ref}).")


@app.post("/api/parse-annexes-batch")
async def api_parse_annexes_batch(
    files: List[UploadFile] = File(...),
    target_scope: str = Form("all"),
    language: str = Form("Español"),
    items_json: Optional[str] = Form(None),
):
    """Fusiona múltiples documentos de anexo técnico (.pdf, .docx, .pptx, .xlsx, .txt, imágenes) en un análisis unificado."""
    try:
        items_list = None
        if items_json and items_json.strip():
            try:
                parsed_items = json.loads(items_json)
                if isinstance(parsed_items, list):
                    items_list = parsed_items
            except Exception:
                items_list = None
        files_payload = []
        for f in files:
            if not f or not f.filename:
                continue
            raw = await _read_upload_limited(f)
            files_payload.append((f.filename, raw))
        if not files_payload:
            raise HTTPException(status_code=400, detail="Selecciona al menos un documento de anexo.")
        return await run_in_threadpool(parse_multiple_annex_files, files_payload, target_scope, language, items_list)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        import traceback
        import uuid
        err_ref = uuid.uuid4().hex[:8]
        print(f"[parse-annexes-batch][ref={err_ref}] Error inesperado:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"No se pudieron procesar los anexos (Ref: {err_ref}).")


@app.post("/api/deduce-annex")
def api_deduce_annex(body: Dict[str, Any]):
    """
    Analiza las partidas actuales de la cotización y las instrucciones habladas/escritas
    en el chat para redactar y prellenar automáticamente las Notas de Excel, el Detalle de Word
    y las Diapositivas de la Presentación.
    """
    proposal = body.get("proposal", body)
    user_prompt = body.get("user_prompt", "") or ""
    _validate_raw_text_limit(str(user_prompt))
    return deduce_annexes_from_proposal(proposal, str(user_prompt))


@app.post("/api/generate-diagram-image")
def api_generate_diagram_image(body: Dict[str, Any]):
    """
    Genera bajo demanda el diagrama de arquitectura usando IA (Gemini 3.8 Flash + Nano Banana Pro)
    o el generador dinámico, devolviendo la imagen codificada en base64 (Data URL).
    """
    payload = body.get("payload", body)
    mode = str(body.get("mode", "conceptual")).lower().strip()
    if mode not in ("hyperrealistic", "technical", "block", "conceptual", "layered"):
        mode = "conceptual"

    fallback_reason = ""
    # Si hay clave de IA configurada, generar con la IA real
    if get_api_key():
        try:
            png_bytes, summary = generate_ai_diagram_bytes(payload, mode=mode)
            b64_str = base64.b64encode(png_bytes).decode("utf-8")
            data_url = f"data:image/png;base64,{b64_str}"
            if isinstance(summary, dict):
                summary = {**summary, "engine": "ai"}
            return {
                "status": "ok",
                "mode": mode,
                "engine": "ai",
                "image_data_url": data_url,
                "size_bytes": len(png_bytes),
                "summary": summary,
            }
        except Exception as exc:
            fallback_reason = str(exc)
            print(f"[api_generate_diagram_image] Falló generación con IA, usando fallback: {exc}")

    try:
        img_bytes = generate_architecture_diagram(payload, mode=mode)
        b64_str = base64.b64encode(img_bytes).decode("utf-8")
        data_url = f"data:image/png;base64,{b64_str}"
        resp = {
            "status": "ok",
            "mode": mode,
            "engine": "fallback",
            "image_data_url": data_url,
            "size_bytes": len(img_bytes),
        }
        if fallback_reason:
            resp["fallback_reason"] = fallback_reason
        return resp
    except Exception:
        import traceback
        import uuid
        err_ref = uuid.uuid4().hex[:8]
        print(f"[generate-diagram-image][ref={err_ref}] Error inesperado:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"No se pudo generar el diagrama/render (Ref: {err_ref}).")


@app.get("/api/ai-status")
def api_ai_status():
    """Indica si la API de Gemini está configurada (clave en .env o variable de entorno)."""
    return ai_status()


@app.post("/api/diagram-jobs")
def api_start_diagram_job(body: Dict[str, Any]):
    """
    Inicia la generación del diagrama con IA: lee cotización + anexo/descripción, investiga en internet
    los equipos y la topología, genera la imagen y la verifica. Devuelve un job_id para consultar el progreso.
    """
    payload = body.get("payload", body)
    mode = str(body.get("mode", "conceptual"))
    try:
        job_id = start_job(payload, mode)
    except AIDiagramError as exc:
        status = 400 if exc.code in ("NO_API_KEY", "EMPTY_PROJECT") else 502
        return JSONResponse(status_code=status, content={"status": "error", "code": exc.code, "detail": str(exc)})
    return {"status": "started", "job_id": job_id}


@app.get("/api/diagram-jobs/{job_id}")
def api_get_diagram_job(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Trabajo de diagrama no encontrado o expirado.")
    return job


# ---------------------------------------------------------------------------
# Base de Datos de Proyectos (Guardar, Listar, Cargar, Eliminar)
# ---------------------------------------------------------------------------
@app.get("/api/projects")
def api_list_projects(request: Request, q: str = ""):
    """Lista los proyectos asignados/visibles para el usuario autenticado."""
    actor = _get_request_actor(request)
    return {"status": "ok", "projects": list_projects(search=q, actor=actor)}


@app.post("/api/projects")
def api_save_project(body: Dict[str, Any], request: Request):
    """Guarda o actualiza un proyecto validando permisos, autoría por sesión y conflicto de revisión."""
    actor = _require_editor(request)
    payload = dict(body.get("payload", body))
    project_id = body.get("id") or payload.get("id")
    expected_revision = body.get("expected_revision")
    if expected_revision is None:
        expected_revision = payload.get("expected_revision")
    expected_generation = body.get("expected_generation")
    force_overwrite = bool(body.get("force_overwrite", False))

    # Autoría siempre tomada de la sesión verificada en servidor
    meta = dict(payload.get("metadata") or {})
    meta["created_by"] = meta.get("created_by") or actor.get("name") or actor.get("email")
    meta["author_email"] = actor.get("email")
    payload["metadata"] = meta

    try:
        calc = calculate_proposal(payload)
        summary = calc.get("summary", {})
        payload["_summary"] = {
            "subtotal_sale": summary.get("subtotal_sale", 0.0),
            "total_cost": summary.get("total_cost", 0.0),
            "profit": summary.get("profit", 0.0),
            "global_gp": summary.get("global_gp", 0.0),
        }
    except Exception:
        pass
    try:
        return save_project(
            payload,
            project_id=project_id,
            actor=actor,
            expected_revision=int(expected_revision) if expected_revision is not None else None,
            expected_generation=int(expected_generation) if expected_generation is not None else None,
            force_overwrite=force_overwrite,
        )
    except ProjectPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ProjectConflictError as exc:
        return JSONResponse(
            status_code=409,
            content={"detail": exc.message, "conflict": exc.conflict},
        )


@app.get("/api/projects/{project_id}")
def api_get_project(project_id: str, request: Request):
    """Obtiene un proyecto guardado completo validando permisos de lectura."""
    actor = _get_request_actor(request)
    try:
        proj = get_project(project_id, actor=actor)
    except ProjectPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    if not proj:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado.")
    return {"status": "ok", "project": proj}


@app.delete("/api/projects/{project_id}")
def api_delete_project(project_id: str, request: Request):
    """Elimina un proyecto validando que el usuario sea propietario o administrador."""
    actor = _require_editor(request)
    try:
        ok = delete_project(project_id, actor=actor)
    except ProjectPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    if not ok:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado.")
    return {"status": "ok", "deleted": True}


@app.get("/api/projects/{project_id}/revisions")
def api_list_project_revisions(project_id: str, request: Request):
    """Devuelve el historial de revisiones del proyecto."""
    actor = _get_request_actor(request)
    try:
        revs = list_project_revisions(project_id, actor=actor)
        return {"status": "ok", "revisions": revs}
    except ProjectPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.get("/api/projects/{project_id}/revisions/{revision}")
def api_get_project_revision(project_id: str, revision: int, request: Request):
    """Recupera la instantánea exacta de una revisión histórica."""
    actor = _get_request_actor(request)
    try:
        rev_doc = get_project_revision(project_id, revision, actor=actor)
    except ProjectPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    if not rev_doc:
        raise HTTPException(status_code=404, detail="Revisión no encontrada.")
    return {"status": "ok", "revision": rev_doc}


@app.post("/api/projects/{project_id}/permissions")
def api_update_project_permissions(project_id: str, body: Dict[str, Any], request: Request):
    """Actualiza visibilidad y lista de colaboradores asignados a un proyecto."""
    actor = _require_editor(request)
    try:
        res = update_project_permissions(
            project_id,
            actor=actor,
            shared_with=body.get("shared_with"),
            visibility=body.get("visibility"),
            owner_email=body.get("owner_email"),
        )
    except ProjectPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    if not res:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado.")
    return {"status": "ok", "permissions": res}


@app.patch("/api/projects/{project_id}/rename")
@app.post("/api/projects/{project_id}/rename")
def api_rename_project(project_id: str, body: Dict[str, Any], request: Request):
    """Actualiza el nombre/referencia coloquial (alias) y opcionalmente título de un proyecto guardado."""
    actor = _require_editor(request)
    try:
        res = rename_project(
            project_id,
            actor=actor,
            alias=body.get("alias"),
            project=body.get("project"),
        )
    except ProjectPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    if not res:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado.")
    return res


@app.post("/api/validate-proposal")
def api_validate_proposal(payload: Dict[str, Any]):
    """Audita la consistencia del proyecto activo antes de generar o exportar salidas."""
    return validate_proposal(payload)


@app.post("/api/generate/{output_format}")
def api_generate_document(output_format: str, payload: Dict[str, Any], request: Request):
    """
    Genera y descarga el formato seleccionado:
    - 'excel', 'word', 'pptx' o 'all' (ZIP con las 3 salidas desde la misma revisión congelada).
    """
    actor = _get_request_actor(request)
    fmt = output_format.lower().strip()

    # Si solicita emitir desde revisión guardada en servidor, congelar exactamente esa instantánea
    meta_in = payload.get("metadata") or {}
    saved_pid = str(
        payload.get("_id")
        or payload.get("project_id")
        or payload.get("project_uid")
        or meta_in.get("project_uid")
        or ""
    ).strip()
    frozen_rev_num = payload.get("approved_revision")
    if saved_pid and frozen_rev_num is not None:
        rev_doc = get_project_revision(saved_pid, int(frozen_rev_num), actor=actor)
        if not rev_doc or not isinstance(rev_doc.get("payload"), dict):
            raise HTTPException(status_code=404, detail=f"Revisión v{frozen_rev_num} no encontrada para este proyecto.")
        payload = dict(rev_doc["payload"])
        payload["_export_mode"] = payload.get("_export_mode") or meta_in.get("_export_mode") or "client"

    meta = payload.get("metadata") or {}
    quote_id = str(meta.get("quote_id") or "SCJ2926-A01").strip() or "Propuesta_MTnet"
    safe_id = "".join(c for c in quote_id if c.isalnum() or c in ("-", "_")) or "Propuesta_MTnet"

    export_mode = str(payload.get("_export_mode") or "draft").lower().strip()
    validation = validate_proposal(payload)
    if export_mode == "client" and not validation.get("ready_for_client", False):
        raise HTTPException(
            status_code=422,
            detail={
                "message": "La propuesta tiene errores bloqueantes y no puede marcarse como Listo para cliente.",
                "validation": validation,
            },
        )

    project_uid = str(payload.get("project_uid") or meta.get("project_uid") or "")
    project_version = str(payload.get("revision") or payload.get("project_version") or meta.get("project_version") or 1)
    snapshot_hash = str(payload.get("snapshot_hash") or compute_proposal_snapshot_hash(payload))
    generated_at = datetime.now(timezone.utc).isoformat()
    common_headers = {
        "X-MTnet-Project-Version": project_version,
        "X-MTnet-Project-UID": project_uid,
        "X-MTnet-Snapshot-Hash": snapshot_hash[:16],
        "X-MTnet-Validation-Status": str(validation.get("status", "ready")),
        "X-MTnet-Export-Mode": export_mode,
    }
    draft_prefix = "BORRADOR_" if (export_mode == "draft" and not validation.get("ready_for_client", False)) else ""

    if fmt == "excel":
        xl_bytes = generate_excel_bytes(payload, get_excel_template_path())
        return StreamingResponse(
            io.BytesIO(xl_bytes),
            media_type="application/vnd.ms-excel.sheet.macroEnabled.12",
            headers={
                **common_headers,
                "Content-Disposition": f'attachment; filename="{draft_prefix}{safe_id}.xlsm"',
            },
        )
    elif fmt == "word":
        doc_bytes = generate_word_bytes(payload, get_word_template_path())
        return StreamingResponse(
            io.BytesIO(doc_bytes),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                **common_headers,
                "Content-Disposition": f'attachment; filename="{draft_prefix}{safe_id}_Propuesta_Formal.docx"',
            },
        )
    elif fmt in ("pptx", "presentation"):
        ppt_bytes = generate_pptx_bytes(payload, get_pptx_template_path())
        return StreamingResponse(
            io.BytesIO(ppt_bytes),
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={
                **common_headers,
                "Content-Disposition": f'attachment; filename="{draft_prefix}{safe_id}_Presentacion_Ejecutiva.pptx"',
            },
        )
    elif fmt in ("all", "zip", "bundle"):
        def _build_deliverable(label: str, fn, template_path: str) -> bytes:
            try:
                return fn(payload, template_path)
            except Exception as exc:
                import uuid
                err_ref = uuid.uuid4().hex[:8]
                print(f"[generate/all][{label}][ref={err_ref}] Error generando entregable: {exc}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Error generando el entregable {label} del paquete (Ref: {err_ref}).",
                )

        xl_bytes = _build_deliverable("Excel (.xlsm)", generate_excel_bytes, get_excel_template_path())
        doc_bytes = _build_deliverable("Word (.docx)", generate_word_bytes, get_word_template_path())
        ppt_bytes = _build_deliverable("Presentación (.pptx)", generate_pptx_bytes, get_pptx_template_path())
        pkg_meta = {
            "quote_id": quote_id,
            "project_uid": project_uid,
            "project_version": project_version,
            "snapshot_hash": snapshot_hash,
            "generated_at": generated_at,
            "export_mode": export_mode,
            "validation": validation,
            "files": [
                f"{draft_prefix}{safe_id}.xlsm",
                f"{draft_prefix}{safe_id}_Propuesta_Formal.docx",
                f"{draft_prefix}{safe_id}_Presentacion_Ejecutiva.pptx",
            ],
        }
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{draft_prefix}{safe_id}.xlsm", xl_bytes)
            zf.writestr(f"{draft_prefix}{safe_id}_Propuesta_Formal.docx", doc_bytes)
            zf.writestr(f"{draft_prefix}{safe_id}_Presentacion_Ejecutiva.pptx", ppt_bytes)
            zf.writestr("METADATOS_PROYECTO.json", json.dumps(pkg_meta, ensure_ascii=False, indent=2))
        return StreamingResponse(
            io.BytesIO(zbuf.getvalue()),
            media_type="application/zip",
            headers={
                **common_headers,
                "Content-Disposition": f'attachment; filename="{draft_prefix}{safe_id}_Paquete_Propuesta_MTnet.zip"',
            },
        )
    else:
        raise HTTPException(status_code=400, detail=f"Formato de salida no soportado: {output_format}")


# ---------------------------------------------------------------------------
# Endpoints del Módulo de Cableado Estructurado (SCS / TIA-568 & TIA-569)
# ---------------------------------------------------------------------------
@app.get("/api/scs/catalog")
def api_get_scs_catalog():
    """Devuelve el catálogo de materiales base para canalización y cableado (con estado de fichas verificadas)."""
    return {"status": "ok", "catalog": get_effective_scs_catalog()}


@app.post("/api/scs/verify-datasheets")
async def api_scs_verify_datasheets(body: Dict[str, Any]):
    """Verifica y actualiza en caché SQLite las hojas técnicas de los SKUs SCS activos."""
    try:
        return await run_in_threadpool(
            verify_scs_datasheets,
            str(body.get("preferred_brand") or "Panduit"),
            str(body.get("tray_brand") or "Charofil"),
            str(body.get("cable_category") or "Cat 6 UTP"),
            bool(body.get("include_fiber", False)),
            body.get("extra_skus"),
            bool(body.get("force_refresh", False)),
        )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error verificando fichas SCS: {str(exc)}")


@app.post("/api/scs/agent-pipeline")
async def api_scs_agent_pipeline(body: Dict[str, Any]):
    """Ejecuta el Consorcio Multiagente de Ingeniería SCS (4 especialistas + RAG TIA-568/569)."""
    try:
        return await run_in_threadpool(
            run_scs_agent_pipeline,
            body.get("design_payload") or body,
            body.get("design_result"),
            bool(body.get("verify_datasheets_first", False)),
            bool(body.get("use_ai", True)),
        )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error en consorcio multiagente SCS: {str(exc)}")


@app.post("/api/scs/render-plan")
async def api_scs_render_plan(
    file: UploadFile = File(...),
    page_index: int = Form(0),
):
    """
    Rasteriza un plano PDF, CAD DXF o imagen raster (PNG/JPG) a PNG base64
    para cargarse como fondo real del canvas 2D de Cableado Estructurado.
    """
    filename = file.filename or "plano"
    content = await _read_upload_limited(file)
    try:
        return await run_in_threadpool(render_blueprint_to_canvas_png, filename, content, page_index)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"No se pudo renderizar el plano '{filename}': {str(exc)}")


@app.post("/api/scs/compute-design")
def api_compute_scs_design(body: Dict[str, Any]):
    """
    Calcula el diseño de cableado estructurado bajo TIA-568 y TIA-569:
    ruteo ortogonal a 90° esquivando columnas, fusión de charola compartida,
    cables individuales por enlace, dimensionamiento en U sugerido y trazabilidad del BOM.
    """
    try:
        res = compute_scs_design(body)
        if res.get("status") == "blocked_uncalibrated":
            return JSONResponse(status_code=400, content=res)
        return res
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error en cálculo de cableado SCS: {str(exc)}")


@app.post("/api/scs/match-quotes")
def api_scs_match_quotes(body: Dict[str, Any]):
    """
    Compara el BOM actual contra cotizaciones de distribuidores para revisión explícita
    (SKU, unidad, moneda, vigencia, costo actual vs propuesto) SIN modificar costos
    históricos automáticamente ni sobrescribir sin confirmación del usuario.
    """
    bom_items = body.get("bom_items", [])
    supplier_quotes = body.get("supplier_quotes", [])
    preview_only = bool(body.get("preview_only", False))

    review_rows = build_supplier_quote_review(bom_items, supplier_quotes)
    updated_bom, summary = match_multiple_supplier_quotes(bom_items, supplier_quotes)

    return {
        "status": "ok",
        "preview_only": preview_only,
        "bom_items": bom_items if preview_only else updated_bom,
        "quotes_summary": summary,
        "review_rows": review_rows,
    }


@app.get("/api/scs/catalog-skus")
def api_get_catalog_skus(search: str = ""):
    """Retorna los SKUs maestros y cotizados de la base de conocimientos."""
    from db import list_knowledge_skus
    return list_knowledge_skus(search)


@app.post("/api/scs/refine-proposal")
def api_scs_refine_proposal(body: Dict[str, Any]):
    """Propone cambios estructurados en Cableado Estructurado con diff previo antes de aplicar."""
    project_data = body.get("project_data") or body
    instruction = str(body.get("instruction") or body.get("refinement_prompt") or "").strip()
    try:
        return propose_scs_refinement(project_data, instruction)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/scs/export-to-proposal")
def api_scs_export_to_proposal(body: Dict[str, Any]):
    """
    Convierte el resultado del diseño SCS en una propuesta comercial completa
    lista para el motor financiero y los tres entregables corporativos.
    """
    scs_design = body.get("scs_design", body)
    metadata = body.get("metadata", {})
    quotes = body.get("supplier_quotes", [])
    prop = convert_scs_bom_to_mtnet_proposal(scs_design, metadata, supplier_quotes=quotes)
    calc = calculate_proposal(prop)
    return calc


@app.post("/api/scs/generate/{output_format}")
def api_scs_generate_document(output_format: str, body: Dict[str, Any], request: Request):
    """
    Genera y descarga los entregables oficiales (Excel .xlsm, Word .docx, PPTX .pptx)
    para el proyecto de Cableado Estructurado reutilizando el 100% de los skills oficiales MTnet.
    """
    # Si body ya viene con la estructura completa de propuesta (items + metadata)
    if "items" in body and "metadata" in body:
        meta = body.get("metadata", {})
        # Si no trae anexos redactados, generar los específicos usando únicamente partidas reales (sin cantidades inventadas)
        if not body.get("annexes") or not body.get("annexes", {}).get("word_details"):
            items = body.get("items", [])
            total_jacks = sum(int(float(it.get("qty", 0) or 0)) for it in items if any(k in str(it.get("description", "")).lower() for k in ["jack", "nodo", "rj45"]))
            tray_m = sum(float(it.get("qty", 0) or 0) * 3.0 for it in items if any(k in str(it.get("description", "")).lower() for k in ["malla", "charola", "escalerilla", "mg-50", "cf54"]))
            detected_vendors = [
                str(it.get("vendor") or "").strip()
                for it in items
                if str(it.get("vendor") or "").strip() and str(it.get("vendor") or "").strip().lower() not in ("mtnet", "mtnet services", "proveedor")
            ]
            scs_design = {
                "bom_items": items,
                "summary": {
                    "total_ports": total_jacks,
                    "tray_meters": tray_m,
                    "preferred_brand": meta.get("preferred_brand") or (detected_vendors[0] if detected_vendors else ""),
                    "tray_brand": meta.get("tray_brand") or "",
                }
            }
            prev_terms = (body.get("annexes") or {}).get("commercial_terms") or body.get("commercial_terms")
            cabling_prop = convert_scs_bom_to_mtnet_proposal(scs_design, meta, supplier_quotes=body.get("supplier_quotes", []))
            body["annexes"] = cabling_prop.get("annexes", {})
            if prev_terms:
                body["annexes"]["commercial_terms"] = prev_terms
        return api_generate_document(output_format, body, request)

    scs_design = body.get("scs_design", body)
    metadata = body.get("metadata", {})
    if "annexes" in body:
        metadata["annexes"] = body["annexes"]
    quotes = body.get("supplier_quotes", [])
    prop = convert_scs_bom_to_mtnet_proposal(scs_design, metadata, supplier_quotes=quotes)
    return api_generate_document(output_format, prop, request)


# ---------------------------------------------------------------------------
# Endpoints del Módulo de Diseño CCTV (Genetec, Axis, Avigilon, Dahua, Dell)
# ---------------------------------------------------------------------------
@app.get("/api/cctv/models")
def api_cctv_list_models():
    """Devuelve catálogo curado + modelos propios de cámaras y catálogo de infraestructura."""
    return {
        "status": "ok",
        "models": list_all_camera_models(),
        "infra_catalog": DEFAULT_INFRA_CATALOG,
    }


@app.post("/api/cctv/models")
def api_cctv_save_model(body: Dict[str, Any], request: Request):
    """Guarda o actualiza un modelo de cámara personalizado con parámetros ópticos."""
    _require_catalog_manager(request)
    try:
        saved = save_custom_camera_model(body)
        return {"status": "ok", "model": saved}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/cctv/models/{model_name}")
def api_cctv_delete_model(model_name: str, request: Request):
    """Elimina un modelo de cámara personalizado."""
    _require_catalog_manager(request)
    ok = delete_custom_camera_model(model_name)
    if not ok:
        raise HTTPException(status_code=404, detail="Modelo personalizado no encontrado.")
    return {"status": "ok"}


@app.post("/api/cctv/compute-design")
def api_cctv_compute_design(body: Dict[str, Any]):
    """Calcula DORI, bitrate, almacenamiento RAID (Genetec/Dell), licencias y BOM con descuentos."""
    try:
        res = compute_cctv_design(body)
        if res.get("status") == "blocked_uncalibrated":
            return JSONResponse(status_code=400, content=res)
        return res
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error en cálculo CCTV: {str(exc)}")


@app.post("/api/cctv/research-model")
async def api_cctv_research_model(body: Dict[str, Any]):
    """Busca en web la hoja técnica de un modelo/SKU específico para rellenar el editor de cámaras."""
    model_name = str(body.get("model") or body.get("sku") or "").strip()
    brand = str(body.get("brand") or "").strip()
    if not model_name:
        raise HTTPException(status_code=400, detail="Indica el modelo/SKU a buscar.")
    try:
        return await run_in_threadpool(research_specific_camera_model_online, model_name, brand)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error buscando modelo en web: {str(exc)}")


@app.post("/api/cctv/research-brand")
async def api_cctv_research_brand(body: Dict[str, Any]):
    """
    Investiga en web hojas técnicas oficiales de cámaras (marca estándar o 'Otro')
    y arquitectura/licenciamiento del VMS indicado, guardando los modelos en SQLite.
    """
    camera_brand = str(body.get("camera_brand") or body.get("camera_brand_pref") or "").strip()
    vms_name = str(body.get("vms_name") or body.get("vms_platform") or "").strip()
    if not camera_brand:
        raise HTTPException(status_code=400, detail="Indica una marca de cámara para investigar sus hojas técnicas.")
    try:
        return await run_in_threadpool(
            research_cctv_brand_and_vms_online,
            camera_brand,
            vms_name,
            body.get("roles_needed"),
            str(body.get("custom_notes") or ""),
        )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error en investigación web CCTV: {str(exc)}")


@app.post("/api/cctv/auto-design")
async def api_cctv_auto_design(body: Dict[str, Any]):
    """
    Motor de Auto-Ingeniería CCTV: analiza las zonas marcadas en el plano/croquis,
    investiga hojas técnicas si es marca personalizada, selecciona modelos óptimos,
    ubica/centra cámaras sin obstáculos, asigna conectividad y calcula almacenamiento y BOM.
    """
    try:
        res = await run_in_threadpool(auto_design_cctv_from_zones, body)
        if res.get("status") in ("blocked_uncalibrated", "no_zones"):
            return JSONResponse(status_code=400, content=res)
        return res
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error en auto-ingeniería CCTV: {str(exc)}")


@app.post("/api/cctv/verify-datasheets")
async def api_cctv_verify_datasheets(body: Dict[str, Any]):
    """Verifica y actualiza en caché SQLite las hojas técnicas de modelos CCTV del proyecto."""
    try:
        return await run_in_threadpool(
            verify_cctv_datasheets,
            str(body.get("camera_brand") or body.get("camera_brand_pref") or "Axis"),
            str(body.get("vms_platform") or "genetec"),
            body.get("camera_models"),
            bool(body.get("force_refresh", False)),
        )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error verificando fichas CCTV: {str(exc)}")


@app.post("/api/cctv/agent-pipeline")
async def api_cctv_agent_pipeline(body: Dict[str, Any]):
    """Ejecuta el Consorcio Multiagente de Ingeniería CCTV (4 especialistas + IEC 62676-4)."""
    try:
        return await run_in_threadpool(
            run_cctv_agent_pipeline,
            body.get("design_payload") or body,
            body.get("design_result"),
            bool(body.get("verify_datasheets_first", False)),
            bool(body.get("use_ai", True)),
        )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error en consorcio multiagente CCTV: {str(exc)}")


@app.get("/api/cctv/pricelists")
def api_cctv_list_pricelists():
    """Lista las listas de precios de fabricantes/distribuidores cargadas."""
    return {"status": "ok", "price_lists": list_cctv_price_lists()}


@app.post("/api/cctv/pricelists/upload")
async def api_cctv_upload_pricelist(
    request: Request,
    file: Optional[UploadFile] = File(None),
    name: str = Form(""),
    brand_or_supplier: str = Form("General"),
    currency: str = Form("USD"),
    effective_date: str = Form(""),
    raw_text: str = Form(""),
):
    """Sube o actualiza una lista de precios (Excel/CSV/PDF/texto) y detecta cambios."""
    _require_catalog_manager(request)
    _validate_raw_text_limit(raw_text)
    content = None
    filename = "texto"
    if file is not None:
        filename = file.filename or "lista_precios"
        content = await _read_upload_limited(file)
    try:
        return await run_in_threadpool(
            upload_cctv_price_list,
            name,
            brand_or_supplier,
            filename,
            content,
            raw_text,
            currency,
            effective_date,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error procesando lista de precios: {str(exc)}")


@app.delete("/api/cctv/pricelists/{list_id}")
def api_cctv_delete_pricelist(list_id: str, request: Request):
    _require_catalog_manager(request)
    if not delete_cctv_price_list(list_id):
        raise HTTPException(status_code=404, detail="Lista de precios no encontrada.")
    return {"status": "ok"}


@app.get("/api/cctv/discounts")
def api_cctv_list_discounts():
    return {"status": "ok", "discounts": list_discount_rules()}


@app.post("/api/cctv/discounts")
def api_cctv_upsert_discount(body: Dict[str, Any], request: Request):
    _require_catalog_manager(request)
    try:
        saved = upsert_discount_rule(body)
        return {"status": "ok", "discount": saved}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/cctv/discounts/{rule_key:path}")
def api_cctv_delete_discount(rule_key: str, request: Request):
    _require_catalog_manager(request)
    if not delete_discount_rule(rule_key):
        raise HTTPException(status_code=404, detail="Regla de descuento no encontrada.")
    return {"status": "ok"}


@app.post("/api/cctv/refine-proposal")
def api_cctv_refine_proposal(body: Dict[str, Any]):
    """Propone cambios estructurados en CCTV con vista previa de TB RAID / PoE / BOM antes de aplicar."""
    design_payload = body.get("design_payload") or body
    instruction = str(body.get("instruction") or body.get("refinement_prompt") or "").strip()
    try:
        return propose_cctv_refinement(design_payload, instruction)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/cctv/apply-discounts")
def api_cctv_apply_discounts(body: Dict[str, Any]):
    bom_items = body.get("bom_items", [])
    enriched, stats = apply_price_lists_and_discounts(bom_items)
    return {"status": "ok", "bom_items": enriched, "price_stats": stats}


@app.post("/api/cctv/export-to-proposal")
def api_cctv_export_to_proposal(body: Dict[str, Any]):
    cctv_design = body.get("cctv_design", body)
    metadata = body.get("metadata", {})
    prop = convert_cctv_bom_to_mtnet_proposal(cctv_design, metadata)
    return calculate_proposal(prop)


@app.post("/api/cctv/generate/{output_format}")
def api_cctv_generate_document(output_format: str, body: Dict[str, Any], request: Request):
    if "items" in body and "metadata" in body:
        return api_generate_document(output_format, body, request)
    cctv_design = body.get("cctv_design", body)
    metadata = body.get("metadata", {})
    if "annexes" in body:
        metadata["annexes"] = body["annexes"]
    prop = convert_cctv_bom_to_mtnet_proposal(cctv_design, metadata)
    return api_generate_document(output_format, prop, request)


# ---------------------------------------------------------------------------
# Endpoints del Módulo 3: MTNet Datacenter (Infraestructura Física)
# ---------------------------------------------------------------------------
@app.post("/api/test-gemini")
async def api_dc_test_gemini(request: Request, body: Dict[str, Any]):
    _get_request_actor(request)
    model = body.get("model")
    res = await run_in_threadpool(dc_test_gemini, None, model)
    if not res.get("success"):
        return JSONResponse(status_code=400, content=res)
    return res


@app.post("/api/agent-pipeline")
async def api_dc_agent_pipeline(request: Request, body: Dict[str, Any]):
    _get_request_actor(request)
    state = body.get("state")
    if not state:
        return JSONResponse(status_code=400, content={"error": "Se requiere el estado del proyecto (state)."})
    model = body.get("model") or "gemini-2.0-flash"
    try:
        res = await run_in_threadpool(run_dc_agent_pipeline, state, None, model)
        return {"success": True, "mode": "gemini_cloud_rag", "model": model, "data": res}
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc), "needKey": True})
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": str(exc)})


@app.post("/api/nanobanana-render")
async def api_dc_nanobanana_render(request: Request, body: Dict[str, Any]):
    _get_request_actor(request)
    state = body.get("state") or {}
    try:
        return await run_in_threadpool(run_nanobanana_render, state, None)
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": str(exc)})


# ---------------------------------------------------------------------------
# Endpoints del Módulo 5: Diseñador Dell Technologies Multiagente
# ---------------------------------------------------------------------------
@app.get("/api/dell/catalog")
def api_dell_catalog():
    """Devuelve el catálogo vigente Dell Technologies (PowerEdge 16G+, PowerStore Gen2, PowerScale, PowerProtect)."""
    return {"status": "ok", "catalog": DELL_CURRENT_CATALOG}


@app.post("/api/dell/parse-workload")
async def api_dell_parse_workload(
    file: UploadFile = File(...),
    extra_context: str = Form(""),
):
    """Analiza RVTools, LiveOptics, Layouts Excel, PDF o Imágenes con investigación multi-agente."""
    filename = file.filename or "workload.xlsx"
    content = await _read_upload_limited(file)
    _validate_raw_text_limit(extra_context)
    try:
        return await run_in_threadpool(parse_workload_file, filename, content, extra_context)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"No se pudo procesar '{filename}': {str(exc)}")


@app.post("/api/dell/verify-datasheets")
async def api_dell_verify_datasheets(body: Dict[str, Any]):
    """Verifica vigencia anti-EOL y fichas técnicas Dell en caché SQLite + Gemini Google Search."""
    try:
        return await run_in_threadpool(
            verify_dell_datasheets,
            body.get("models"),
            bool(body.get("force_refresh", False)),
        )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error verificando fichas Dell: {str(exc)}")


@app.post("/api/dell/deduce-from-narrative")
async def api_dell_deduce_from_narrative(body: Dict[str, Any]):
    """Deduce métricas y selecciona combos/preferencias desde texto libre o dictado por voz."""
    narrative = str(body.get("narrative") or "").strip()
    if not narrative:
        raise HTTPException(status_code=400, detail="Escribe o dicta una narrativa primero.")
    try:
        return await run_in_threadpool(
            deduce_dell_requirements_from_narrative,
            narrative,
            bool(body.get("use_ai", True)),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error deduciendo requerimientos: {str(exc)}")


@app.post("/api/dell/agent-pipeline")
async def api_dell_agent_pipeline(body: Dict[str, Any]):
    """Ejecuta el Consorcio Multiagente Dell (4 especialistas + BOM estructurado + refinamiento)."""
    try:
        return await run_in_threadpool(run_dell_agent_pipeline, body)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error en consorcio multiagente Dell: {str(exc)}")


@app.post("/api/dell/refine-proposal")
async def api_dell_refine_proposal(body: Dict[str, Any]):
    """Analiza una instrucción de refinamiento Dell y devuelve diff estructurado previo a aplicar."""
    current_design = body.get("current_design") or {}
    base_payload = body.get("base_payload") or body
    instruction = str(body.get("instruction") or body.get("refinement_prompt") or "").strip()
    try:
        return await run_in_threadpool(propose_dell_refinement, current_design, base_payload, instruction)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error proponiendo refinamiento Dell: {str(exc)}")


@app.post("/api/dell/export-configurator-json")
def api_dell_export_configurator_json(body: Dict[str, Any]):
    """Genera JSON estructurado del diseño Dell para captura/importación en Dell Partner Direct Configurator."""
    dell_design = body.get("dell_design", body)
    metadata = body.get("metadata", {})
    payload = build_dell_configurator_export_json(dell_design, metadata)
    qid = re.sub(r"[^A-Za-z0-9_\-]+", "_", str((metadata or {}).get("quote_id") or (payload.get("AdditionalInfo") or {}).get("FileID") or "DELL-A01"))
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="{qid}_Dell_PartnerDirect.json"'},
    )


@app.post("/api/dell/osc-capture-guide")
def api_dell_osc_capture_guide(body: Dict[str, Any]):
    """Genera la Guía Unificada de Captura módulo por módulo para Dell Solutions Configurator (OSC)."""
    dell_design = body.get("dell_design", body)
    metadata = body.get("metadata", {})
    return build_dell_osc_capture_guide(dell_design, metadata)


@app.post("/api/dell/osc-capture-guide/{fmt}")
def api_dell_osc_capture_guide_download(fmt: str, body: Dict[str, Any]):
    """Descarga la Guía Rápida de Captura para Dell Solutions Configurator en Excel (.xlsx) o Word (.docx)."""
    fmt_l = fmt.strip().lower()
    if fmt_l not in ("xlsx", "docx"):
        raise HTTPException(status_code=400, detail="Formato no soportado. Usa 'xlsx' o 'docx'.")
    dell_design = body.get("dell_design", body)
    metadata = body.get("metadata", {})
    guide = dell_design.get("osc_capture_guide") or build_dell_osc_capture_guide(dell_design, metadata)
    qid = re.sub(r"[^A-Za-z0-9_\-]+", "_", str((metadata or {}).get("quote_id") or "DELL-A01"))
    if fmt_l == "xlsx":
        data_bytes = generate_dell_osc_guide_xlsx(guide, dell_design)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        fname = f"{qid}_Guia_Captura_Dell_OSC.xlsx"
    else:
        data_bytes = generate_dell_osc_guide_docx(guide, dell_design)
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        fname = f"{qid}_Guia_Captura_Dell_OSC.docx"
    return StreamingResponse(
        io.BytesIO(data_bytes),
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.post("/api/dell/import-osc-excel")
async def api_dell_import_osc_excel(
    file: UploadFile = File(...),
    company: str = Form("Cliente Empresarial"),
    project: str = Form(""),
    quote_id: str = Form(""),
):
    """Importa un Excel real exportado de Dell Solutions Configurator (.xlsx) como solución completa."""
    filename = file.filename or "osc_solution.xlsx"
    content = await _read_upload_limited(file)
    try:
        return await run_in_threadpool(
            import_dell_osc_excel,
            filename,
            content,
            {"company": company, "project": project, "quote_id": quote_id},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"No se pudo importar '{filename}': {str(exc)}")


@app.post("/api/dell/validate-configurator")
async def api_dell_validate_configurator(
    file: UploadFile = File(...),
    proposed_bom_json: str = Form("[]"),
    use_ai: bool = Form(True),
):
    """Audita un export HTML/Excel/CSV/TXT de Dell Configurator contra el BOM diseñado."""
    filename = file.filename or "configurator.html"
    content = await _read_upload_limited(file)
    try:
        proposed_bom = json.loads(proposed_bom_json or "[]")
    except Exception:
        proposed_bom = []
    try:
        return await run_in_threadpool(validate_dell_configurator, filename, content, proposed_bom, use_ai)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"No se pudo validar '{filename}': {str(exc)}")


@app.post("/api/dell/export-to-proposal")
def api_dell_export_to_proposal(body: Dict[str, Any]):
    """Convierte el diseño Dell Multiagente en propuesta calculada con reglas SCJ2926-A01."""
    dell_design = body.get("dell_design", body)
    metadata = body.get("metadata", {})
    prop = convert_dell_bom_to_mtnet_proposal(dell_design, metadata)
    return calculate_proposal(prop)


@app.post("/api/dell/prepare-datacenter-handoff")
def api_dell_prepare_datacenter_handoff(body: Dict[str, Any]):
    """Prepara paquete completo (partidas + precios OSC autorizados opcionales + volumetría + anexos + narrativa) para /datacenter."""
    dell_design = body.get("dell_design", {})
    metadata = body.get("metadata", {})
    audit_result = body.get("audit_result")
    options = body.get("options") or {}
    return prepare_dell_datacenter_handoff(dell_design, metadata, audit_result=audit_result, options=options)


@app.get("/api/knowledge/vectors/stats")
def api_vector_stats(domain: Optional[str] = None):
    """Consulta el estado de la base de datos vectorial de conocimiento técnico."""
    return get_vector_store_stats(domain=domain)


@app.post("/api/knowledge/vectors/search")
def api_vector_search(body: Dict[str, Any]):
    """Ejecuta búsqueda semántica en la base de datos vectorial."""
    domain = str(body.get("domain") or "dell").strip().lower()
    query = str(body.get("query") or "").strip()
    top_k = max(1, min(15, int(body.get("top_k") or 5)))
    if not query:
        raise HTTPException(status_code=400, detail="El parámetro 'query' es obligatorio.")
    results = vector_search(domain=domain, query=query, top_k=top_k)
    return {"status": "ok", "domain": domain, "query": query, "results": results}


@app.post("/api/knowledge/vectors/refresh-standards")
async def api_vector_refresh_standards(body: Dict[str, Any], request: Request):
    """Consulta fuentes oficiales y actualiza los estándares/mejores prácticas en BD vectorial."""
    _require_catalog_manager(request)
    domain = str(body.get("domain") or "scs").strip().lower()
    force_web = bool(body.get("force_web", True))
    try:
        return await run_in_threadpool(refresh_official_standards_vectors, domain, force_web)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error actualizando estándares: {str(exc)}")


@app.post("/api/knowledge/vectors/upload-doc")
async def api_vector_upload_doc(
    request: Request,
    file: UploadFile = File(...),
    domain: str = Form("dell"),
    doc_url: str = Form(""),
):
    """Indexa un PDF, TXT, MD o HTML oficial (ej. Guía Dell Info Hub) en la BD vectorial."""
    _require_catalog_manager(request)
    filename = file.filename or "documento.pdf"
    content = await _read_upload_limited(file)
    try:
        res = await run_in_threadpool(index_uploaded_document, domain, filename, content, doc_url)
        res["vector_stats"] = get_vector_store_stats(domain)
        return {"status": "ok", **res}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error indexando '{filename}': {str(exc)}")


@app.post("/api/dell/generate/{output_format}")
def api_dell_generate_document(output_format: str, body: Dict[str, Any], request: Request):
    """Genera Excel (.xlsm), Word (.docx), PPTX (.pptx) o ZIP del diseño Dell Technologies."""
    if "items" in body and "metadata" in body:
        return api_generate_document(output_format, body, request)
    dell_design = body.get("dell_design", body)
    metadata = body.get("metadata", {})
    if "annexes" in body:
        metadata["annexes"] = body["annexes"]
    prop = convert_dell_bom_to_mtnet_proposal(dell_design, metadata)
    if str(output_format).lower() == "word":
        prop.setdefault("metadata", {})["hide_prices"] = True
        prop["hide_prices"] = True
    return api_generate_document(output_format, prop, request)


# ---------------------------------------------------------------------------
# Servir el Frontend estático y el Portal Principal para Google Cloud Run
# ---------------------------------------------------------------------------
if os.path.isdir(FRONTEND_DIR):
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR), name="assets")

    @app.get("/")
    def serve_index():
        portal_path = os.path.join(FRONTEND_DIR, "portal.html")
        if os.path.exists(portal_path):
            return FileResponse(portal_path)
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

    @app.get("/portal")
    def serve_portal():
        return FileResponse(os.path.join(FRONTEND_DIR, "portal.html"))

    @app.get("/datacenter")
    def serve_datacenter():
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

    @app.get("/cabling")
    def serve_cabling():
        return FileResponse(os.path.join(FRONTEND_DIR, "cabling.html"))

    @app.get("/cctv")
    def serve_cctv():
        return FileResponse(os.path.join(FRONTEND_DIR, "cctv.html"))

    @app.get("/dell-architect")
    def serve_dell_architect():
        return FileResponse(os.path.join(FRONTEND_DIR, "dell_architect.html"))

    DC_PHYSICAL_DIR = os.path.join(FRONTEND_DIR, "dc-physical")
    if os.path.isdir(DC_PHYSICAL_DIR):
        @app.get("/dc-physical")
        def serve_dc_physical_root():
            return FileResponse(os.path.join(DC_PHYSICAL_DIR, "index.html"))

        app.mount("/dc-physical", StaticFiles(directory=DC_PHYSICAL_DIR, html=True), name="dc-physical")
