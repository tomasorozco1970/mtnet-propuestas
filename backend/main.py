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
import zipfile
from typing import Dict, Any, Optional
from urllib.parse import urlencode

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from pricing_engine import DEFAULT_PROPOSAL_DATA, calculate_proposal, fetch_dof_rate
from parsers import parse_supplier_quote_file, parse_supplier_quote_text, parse_annex_content, deduce_annexes_from_proposal
from generators import generate_excel_bytes, generate_word_bytes, generate_pptx_bytes
from validator import validate_proposal
from diagrams import generate_architecture_diagram
from ai_diagrams import AIDiagramError, ai_status, get_job, start_job, generate_ai_diagram_bytes, get_api_key
from db import init_db, save_project, list_projects, get_project, delete_project
from scs_engine import (
    compute_scs_design,
    convert_scs_bom_to_mtnet_proposal,
    DEFAULT_SCS_CATALOG,
    match_multiple_supplier_quotes,
    render_blueprint_to_canvas_png,
    build_supplier_quote_review,
)
from auth import (
    OAUTH_STATE_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    AuthError,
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
    sanitize_next_path,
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_origin_regex=r".*",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _is_https_request(request: Request) -> bool:
    proto = str(request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto == "https"


@app.middleware("http")
async def enforce_auth_and_headers(request: Request, call_next):
    path = request.url.path
    if (
        path.startswith("/api/")
        and path != "/api/health"
        and not path.startswith("/api/auth/")
        and is_auth_enforced()
    ):
        user = parse_session_token(request.cookies.get(SESSION_COOKIE_NAME))
        if not user:
            return JSONResponse(
                status_code=401,
                content={"detail": "Sesión requerida. Inicia sesión con tu cuenta de Google autorizada."},
            )
        request.state.user = user

    response = await call_next(request)
    if path in ("/", "/datacenter", "/cabling", "/portal") or path.startswith("/assets") or path.endswith((".html", ".js", ".css")):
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
    except AuthError:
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
        "google_console_url": f"https://console.cloud.google.com/auth/audience?project=ia-mtnet&authuser={admin_user['email']}",
    }


@app.post("/api/auth/users")
def api_auth_add_user(body: Dict[str, Any], request: Request):
    admin_user = _require_admin_user(request)
    email = str((body or {}).get("email") or "").strip().lower()
    note = str((body or {}).get("note") or "").strip()
    try:
        users = add_allowed_user(email, note=note, added_by=admin_user["email"])
        return {"status": "ok", "users": users, "pending": load_pending_users()}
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
def api_list_projects(q: str = ""):
    """Lista todos los proyectos guardados en la base de datos."""
    return {"status": "ok", "projects": list_projects(search=q)}


@app.post("/api/projects")
def api_save_project(body: Dict[str, Any]):
    """Guarda o actualiza un proyecto en la base de datos."""
    payload = body.get("payload", body)
    project_id = body.get("id") or payload.get("id")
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
    res = save_project(payload, project_id=project_id)
    return res


@app.get("/api/projects/{project_id}")
def api_get_project(project_id: str):
    """Obtiene un proyecto guardado completo para cargarlo en el cotizador."""
    proj = get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado.")
    return {"status": "ok", "project": proj}


@app.delete("/api/projects/{project_id}")
def api_delete_project(project_id: str):
    """Elimina un proyecto de la base de datos."""
    ok = delete_project(project_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado.")
    return {"status": "ok", "deleted": True}


@app.post("/api/validate-proposal")
def api_validate_proposal(payload: Dict[str, Any]):
    """Audita la consistencia del proyecto activo antes de generar o exportar salidas."""
    return validate_proposal(payload)


@app.post("/api/generate/{output_format}")
def api_generate_document(output_format: str, payload: Dict[str, Any]):
    """
    Genera y descarga el formato seleccionado:
    - 'excel': Cotización Excel (.xlsm) con todas las fórmulas vivas y estilos originales.
    - 'word': Propuesta en Hoja Membretada Word (.docx).
    - 'pptx': Presentación Ejecutiva PowerPoint (.pptx).
    - 'all': Paquete ZIP con las 3 salidas generadas simultáneamente desde la misma versión.
    """
    fmt = output_format.lower().strip()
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
    project_version = str(payload.get("project_version") or meta.get("project_version") or 1)
    generated_at = datetime.now(timezone.utc).isoformat()
    common_headers = {
        "X-MTnet-Project-Version": project_version,
        "X-MTnet-Project-UID": project_uid,
        "X-MTnet-Validation-Status": str(validation.get("status", "ready")),
        "X-MTnet-Export-Mode": export_mode,
    }
    draft_prefix = "BORRADOR_" if export_mode == "draft" and not validation.get("ready_for_client", False) else ""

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
    """Devuelve el catálogo de materiales base para canalización y cableado."""
    return {"status": "ok", "catalog": DEFAULT_SCS_CATALOG}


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
def api_scs_generate_document(output_format: str, body: Dict[str, Any]):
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
            cabling_prop = convert_scs_bom_to_mtnet_proposal(scs_design, meta, supplier_quotes=body.get("supplier_quotes", []))
            body["annexes"] = cabling_prop.get("annexes", {})
        return api_generate_document(output_format, body)

    scs_design = body.get("scs_design", body)
    metadata = body.get("metadata", {})
    if "annexes" in body:
        metadata["annexes"] = body["annexes"]
    quotes = body.get("supplier_quotes", [])
    prop = convert_scs_bom_to_mtnet_proposal(scs_design, metadata, supplier_quotes=quotes)
    return api_generate_document(output_format, prop)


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
