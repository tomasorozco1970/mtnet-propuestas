"""
Consorcio Multiagente y Verificador de Fichas Técnicas (engineering_agents.py)
Para MTnet Cabling Studio (SCS) y MTnet CCTV Studio.

Diseñado siguiendo el patrón del Consorcio Agéntico de MTNet Datacenter:
- Caché persistente en SQLite (`datasheet_cache`) con TTL configurable (por defecto 30 días)
  para validar vigencia/EOL y especificaciones oficiales de hojas técnicas vía Gemini + Google Search.
- Motores multiagente en modo dual (Gemini + RAG Normativo cuando hay clave API, con respaldo
  determinista local 100% funcional sin alterar las matemáticas ni el ruteo de `scs_engine` / `cctv_engine`).
"""

from __future__ import annotations

import datetime
import json
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

from db import GCSNotFound, _get_gcs_bucket, _open_db, _use_gcs, init_db


DEFAULT_CACHE_TTL_DAYS = 30
GCS_DATASHEET_CACHE_BLOB = "knowledge/datasheet_cache.json"
_GCS_CACHE_LOCK = threading.Lock()
_GCS_CACHE_HYDRATED = False

# ---------------------------------------------------------------------------
# Bases Normativas RAG (SCS & CCTV)
# ---------------------------------------------------------------------------
SCS_NORMATIVE_CHUNKS: List[Dict[str, str]] = [
    {
        "id": "tia-568-permanent-link",
        "source": "ANSI/TIA-568.2-D",
        "section": "Longitud Máxima de Enlace Permanente",
        "content": (
            "El enlace permanente de cobre horizontal (Cat 6 / Cat 6A) no debe exceder 90 metros "
            "(100 m de canal incluyendo 10 m de patch cords). Si un nodo supera 90 m se requiere "
            "un IDF/TE intermedio o enlace por fibra óptica."
        ),
    },
    {
        "id": "tia-569-tray-fill",
        "source": "ANSI/TIA-569-E",
        "section": "Dimensionamiento de Charolas y Soportes",
        "content": (
            "Factor de llenado inicial máximo recomendado en escalerilla/charola: 40% (máximo futuro 50%). "
            "Soportes de trapecio con varilla roscada cada 1.2 a 1.5 m. Separación mínima de 300 mm respecto a "
            "canalizaciones eléctricas para mitigar EMI."
        ),
    },
    {
        "id": "tia-607-grounding",
        "source": "ANSI/TIA-607-D",
        "section": "Puesta a Tierra y Enlace Equipotencial",
        "content": (
            "Toda charola metálica y gabinete MDF/IDF debe contar con continuidad eléctrica y kits de puesta "
            "a tierra conectados a la barra TMGB/TGB cada 15 m como buena práctica."
        ),
    },
    {
        "id": "tia-942-fiber-mpo",
        "source": "ANSI/TIA-942-C",
        "section": "Backbone Óptico de Alta Densidad",
        "content": (
            "Enlaces troncales pre-conectorizados MPO-12/MPO-24 OM4 deben mantener polaridad consistente "
            "(Tipo A/B) entre troncales, cassettes de transición y jumpers LC dúplex."
        ),
    },
]

CCTV_NORMATIVE_CHUNKS: List[Dict[str, str]] = [
    {
        "id": "iec-62676-4-dori",
        "source": "IEC/EN 62676-4",
        "section": "Densidades de Píxeles DORI",
        "content": (
            "Densidades mínimas en plano objetivo: Identificación >= 250 px/m (accesos/cajas), "
            "Reconocimiento >= 125 px/m (pasillos/andenes), Observación >= 62.5 px/m (naves/salas), "
            "Detección >= 25 px/m (perímetros). Ángulo de inclinación máximo <= 13-15 grados en accesos para evitar vistas cenitales."
        ),
    },
    {
        "id": "cctv-lpr-best-practice",
        "source": "Genetec / Axis LPR Guide",
        "section": "Captura Vehicular ANPR/LPR",
        "content": (
            "Para lectura confiable de placas se requiere >= 130-150 px/m horizontales sobre el carril, "
            "ángulo horizontal <= 25-30 grados respecto al eje del vehículo y velocidad de obturación >= 1/1000 s con IR dedicado."
        ),
    },
    {
        "id": "cctv-field-connectivity",
        "source": "ANSI/TIA-568 & Ingeniería de Campo MTnet",
        "section": "Reglas de Conectividad por Distancia",
        "content": (
            "Enlaces UTP Cat6 hasta 90 m máximo. Distancias mayores o sin ductería/energía requieren "
            "Fibra Óptica + SFP, Fibra Energizada + Gabinete NEMA, Enlace de Radio PtP o Kit Solar autónomo."
        ),
    },
    {
        "id": "cctv-poe-raid",
        "source": "IEEE 802.3at/bt & Dell/Genetec Storage",
        "section": "Presupuesto PoE y Almacenamiento RAID",
        "content": (
            "Mantener al menos 20% de holgura en el presupuesto PoE del switch. Dimensionar discos duros "
            "considerando overhead de paridad (RAID 5, RAID 6 recomendado enterprise, RAID 10) y retención continua."
        ),
    },
]


def _search_rag(chunks: List[Dict[str, str]], query: str, top_k: int = 3) -> List[Dict[str, str]]:
    tokens = [t for t in re.split(r"[^a-z0-9áéíóúñ]+", query.lower()) if len(t) > 2]
    scored = []
    for ch in chunks:
        haystack = f"{ch['source']} {ch['section']} {ch['content']}".lower()
        score = sum(1 for tok in tokens if tok in haystack)
        scored.append((score, ch))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def semantic_rag_search(
    domain: str,
    query: str,
    fallback_chunks: List[Dict[str, str]],
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """Busca semánticamente en la BD vectorial del dominio; respalda con _search_rag si falla."""
    try:
        from vector_store import vector_search
        hits = vector_search(domain=domain, query=query, top_k=top_k, baseline_chunks=fallback_chunks)
        if hits:
            return hits
    except Exception:
        pass
    return _search_rag(fallback_chunks, query, top_k=top_k)


# ---------------------------------------------------------------------------
# Caché SQLite de Fichas Técnicas Verificadas
# ---------------------------------------------------------------------------
def _sync_cache_from_gcs() -> None:
    """Hidrata `datasheet_cache` desde Google Cloud Storage una vez por proceso si GCS está activo."""
    global _GCS_CACHE_HYDRATED
    if _GCS_CACHE_HYDRATED or not _use_gcs():
        return
    with _GCS_CACHE_LOCK:
        if _GCS_CACHE_HYDRATED:
            return
        try:
            bucket = _get_gcs_bucket()
            if bucket is None:
                _GCS_CACHE_HYDRATED = True
                return
            blob = bucket.blob(GCS_DATASHEET_CACHE_BLOB)
            raw_bytes = blob.download_as_bytes()
            payload = json.loads(raw_bytes.decode("utf-8"))
            rows = payload.get("records") if isinstance(payload, dict) else (payload if isinstance(payload, list) else [])
            if isinstance(rows, list) and rows:
                with _open_db() as conn:
                    for r in rows:
                        if not isinstance(r, dict) or not r.get("domain") or not r.get("sku"):
                            continue
                        specs_raw = r.get("specs_json")
                        if not specs_raw:
                            specs_raw = json.dumps(r.get("specs") or {}, ensure_ascii=False)
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO datasheet_cache (
                                domain, sku, brand, category, lifecycle_status,
                                replacement_sku, specs_json, source_url, source_summary, verified_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                str(r.get("domain") or "").strip().lower(),
                                str(r.get("sku") or "").strip(),
                                str(r.get("brand") or "").strip(),
                                str(r.get("category") or "").strip(),
                                str(r.get("lifecycle_status") or "active").strip().lower(),
                                str(r.get("replacement_sku") or "").strip(),
                                str(specs_raw),
                                str(r.get("source_url") or "").strip(),
                                str(r.get("source_summary") or "").strip(),
                                str(r.get("verified_at") or "").strip(),
                            ),
                        )
                    conn.commit()
        except GCSNotFound:
            pass
        except Exception:
            pass
        _GCS_CACHE_HYDRATED = True


def _persist_cache_to_gcs() -> None:
    """Respalda toda la tabla `datasheet_cache` en GCS (`knowledge/datasheet_cache.json`)."""
    if not _use_gcs():
        return
    with _GCS_CACHE_LOCK:
        try:
            bucket = _get_gcs_bucket()
            if bucket is None:
                return
            with _open_db() as conn:
                rows = conn.execute(
                    "SELECT domain, sku, brand, category, lifecycle_status, replacement_sku, specs_json, source_url, source_summary, verified_at "
                    "FROM datasheet_cache ORDER BY domain, sku"
                ).fetchall()
            records = [dict(r) for r in rows]
            payload = {
                "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "count": len(records),
                "records": records,
            }
            blob = bucket.blob(GCS_DATASHEET_CACHE_BLOB)
            blob.upload_from_string(
                json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"),
                content_type="application/json",
            )
        except Exception:
            pass


def init_datasheet_cache() -> None:
    """Crea la tabla `datasheet_cache` en SQLite si no existe e hidrata desde GCS si aplica."""
    init_db()
    with _open_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS datasheet_cache (
                domain TEXT NOT NULL,
                sku TEXT NOT NULL,
                brand TEXT,
                category TEXT,
                lifecycle_status TEXT DEFAULT 'active',
                replacement_sku TEXT,
                specs_json TEXT NOT NULL,
                source_url TEXT,
                source_summary TEXT,
                verified_at TEXT NOT NULL,
                PRIMARY KEY (domain, sku)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ds_cache_domain ON datasheet_cache(domain)")
        conn.commit()
    _sync_cache_from_gcs()


def _is_cache_fresh(verified_at: str, ttl_days: int = DEFAULT_CACHE_TTL_DAYS) -> bool:
    if not verified_at:
        return False
    try:
        dt = datetime.datetime.fromisoformat(str(verified_at).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        age = datetime.datetime.now(datetime.timezone.utc) - dt
        return age.total_seconds() <= ttl_days * 86400
    except Exception:
        return False


def get_cached_datasheets(domain: str) -> Dict[str, Dict[str, Any]]:
    """Devuelve un diccionario {SKU_UPPER: record} con las fichas cacheadas para el dominio."""
    init_datasheet_cache()
    out: Dict[str, Dict[str, Any]] = {}
    with _open_db() as conn:
        rows = conn.execute(
            "SELECT * FROM datasheet_cache WHERE domain = ?",
            (domain.strip().lower(),),
        ).fetchall()
        for r in rows:
            d = dict(r)
            try:
                d["specs"] = json.loads(d.get("specs_json") or "{}")
            except Exception:
                d["specs"] = {}
            d["is_fresh"] = _is_cache_fresh(d.get("verified_at") or "")
            out[str(d["sku"]).strip().upper()] = d
    return out


def upsert_cached_datasheet(
    domain: str,
    sku: str,
    brand: str,
    category: str,
    lifecycle_status: str,
    replacement_sku: str,
    specs: Dict[str, Any],
    source_url: str,
    source_summary: str,
) -> Dict[str, Any]:
    init_datasheet_cache()
    sku_clean = str(sku or "").strip()
    if not sku_clean:
        raise ValueError("SKU vacío al guardar ficha técnica.")
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    status_clean = str(lifecycle_status or "active").strip().lower()
    if status_clean not in ("active", "eol", "unverified"):
        status_clean = "active"
    rec = {
        "domain": domain.strip().lower(),
        "sku": sku_clean,
        "brand": str(brand or "").strip(),
        "category": str(category or "").strip(),
        "lifecycle_status": status_clean,
        "replacement_sku": str(replacement_sku or "").strip(),
        "specs": specs or {},
        "specs_json": json.dumps(specs or {}, ensure_ascii=False),
        "source_url": str(source_url or "").strip(),
        "source_summary": str(source_summary or "").strip(),
        "verified_at": now_iso,
        "is_fresh": True,
    }
    with _open_db() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO datasheet_cache (
                domain, sku, brand, category, lifecycle_status,
                replacement_sku, specs_json, source_url, source_summary, verified_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec["domain"],
                rec["sku"],
                rec["brand"],
                rec["category"],
                rec["lifecycle_status"],
                rec["replacement_sku"],
                rec["specs_json"],
                rec["source_url"],
                rec["source_summary"],
                rec["verified_at"],
            ),
        )
        conn.commit()
    _persist_cache_to_gcs()
    try:
        from vector_store import index_verified_datasheet
        index_verified_datasheet(rec["domain"], rec, persist_gcs=True)
    except Exception:
        pass
    return rec


# ---------------------------------------------------------------------------
# Invocación Segura a Gemini (con Google Search Grounding + Respaldo)
# ---------------------------------------------------------------------------
def _gemini_json_call(
    prompt: str,
    use_search: bool = True,
    timeout: int = 80,
    temperature: float = 0.15,
    model: Optional[str] = None,
    max_output_tokens: Optional[int] = None,
    thinking_budget: Optional[int] = None,
) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, str]], str]:
    try:
        from ai_diagrams import (
            _extract_json,
            _grounding_sources,
            _post,
            _text_of,
            get_api_key,
            text_model,
        )
        if not get_api_key():
            return None, [], "no_api_key"
    except Exception:
        return None, [], "no_ai_module"

    default_mdl = text_model()
    mdl = (model or default_mdl).strip() or default_mdl
    gen_cfg: Dict[str, Any] = {"temperature": temperature}
    if max_output_tokens and int(max_output_tokens) > 0:
        gen_cfg["maxOutputTokens"] = int(max_output_tokens)
    if thinking_budget is not None and int(thinking_budget) >= 0:
        gen_cfg["thinkingConfig"] = {"thinkingBudget": int(thinking_budget)}

    body_primary: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": gen_cfg,
    }
    if use_search:
        body_primary["tools"] = [{"google_search": {}}]

    data = None
    mode = "gemini_web_search" if use_search else "gemini_rag"
    try:
        data = _post(mdl, body_primary, timeout=timeout, retries=1)
    except Exception:
        # Si thinkingConfig fue rechazado (ej. modelo futuro incompatible), reintentar sin thinkingConfig
        if "thinkingConfig" in gen_cfg:
            gen_cfg_clean = {k: v for k, v in gen_cfg.items() if k != "thinkingConfig"}
            body_clean = {**body_primary, "generationConfig": gen_cfg_clean}
            try:
                data = _post(mdl, body_clean, timeout=timeout, retries=0)
            except Exception:
                data = None
        # Si un modelo específico de arquitectura falla (ej. 404/cuota), degradar limpiamente a GEMINI_TEXT_MODEL
        if data is None and mdl != default_mdl:
            try:
                data = _post(default_mdl, body_primary, timeout=timeout, retries=1)
                mdl = default_mdl
            except Exception:
                data = None
        if data is None and use_search:
            mode = "gemini_plain_fallback"
            gen_cfg_plain = {k: v for k, v in gen_cfg.items() if k != "thinkingConfig"}
            body_plain = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": gen_cfg_plain,
            }
            try:
                data = _post(default_mdl, body_plain, timeout=60, retries=0)
            except Exception:
                data = None

    if not data:
        return None, [], "gemini_error_fallback"

    sources = _grounding_sources(data) if use_search else []
    raw_text = _text_of(data)
    try:
        parsed = _extract_json(raw_text)
        if isinstance(parsed, dict):
            return parsed, sources, mode
    except Exception:
        pass
    return None, sources, "parse_error_fallback"


# ---------------------------------------------------------------------------
# Verificador de Fichas Técnicas SCS (Cableado Estructurado)
# ---------------------------------------------------------------------------
def _select_active_scs_catalog_items(
    preferred_brand: str,
    tray_brand: str,
    cable_category: str,
    include_fiber: bool,
    extra_skus: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    from scs_engine import DEFAULT_SCS_CATALOG

    brand_norm = str(preferred_brand or "Panduit").strip().lower()
    tray_norm = str(tray_brand or "Charofil").strip().lower()
    is_6a = "6A" in str(cable_category or "")

    selected: Dict[str, Dict[str, Any]] = {}
    for item in DEFAULT_SCS_CATALOG:
        pn = str(item.get("part_number") or "").strip()
        if not pn:
            continue
        item_brand = str(item.get("brand") or "").lower()
        cat = str(item.get("category") or "").lower()
        desc = str(item.get("description") or "").lower()

        include = False
        if item_brand == brand_norm:
            if "cable utp" in cat:
                include = ("6a" in desc or "6a" in pn.lower() or "1071" not in desc) if is_6a else ("6a" not in desc and "z6a" not in pn.lower())
            elif "jack" in cat:
                include = ("6a" in desc or "6a" in pn.lower()) if is_6a else ("6a" not in desc)
            elif "fibra" in cat or "mpo" in cat:
                include = bool(include_fiber)
            else:
                include = True
        elif item_brand == tray_norm or (item_brand == "b-line" and "soporte" in cat) or (pn == "LD5IW8-A") or (pn == "CTBK-1/0"):
            include = True
        elif include_fiber and item_brand == "commscope" and ("mpo" in cat or "fibra" in cat) and brand_norm == "siemon":
            include = True

        if include:
            selected[pn.upper()] = dict(item)

    for ex in (extra_skus or []):
        pn = str(ex.get("part_number") or "").strip()
        if not pn or pn.startswith("MO-") or pn.startswith("PEND-"):
            continue
        selected.setdefault(pn.upper(), {
            "category": ex.get("category") or "Material",
            "brand": ex.get("vendor") or ex.get("brand") or preferred_brand,
            "part_number": pn,
            "description": ex.get("description") or pn,
            "standard": ex.get("standard") or "ANSI/TIA-568.2-D",
        })

    return list(selected.values())


_SALES_URL_PATTERNS = (
    "/shop/", "/buy/", "/cart", "/spd/", "/en-us/dt/", "/es-mx/dt/",
    "/en-us/work/", "/es-mx/work/", "/pricing", "/configure/",
)


def is_sales_or_marketing_url(url: str) -> bool:
    low = str(url or "").strip().lower()
    if not low:
        return False
    if ".pdf" in low or "/asset/" in low or "/csdocuments/" in low or "/support/" in low or "infohub." in low:
        return False
    return any(p in low for p in _SALES_URL_PATTERNS)


def resolve_technical_datasheet_url(
    raw_url: str,
    sources: Optional[List[Dict[str, str]]] = None,
    model_or_sku: str = "",
    fallback_url: str = "",
) -> str:
    """
    Prioriza URLs reales de fichas técnicas PDF (.pdf, /asset/, /csdocuments/, /datasheet/, /content/dam/)
    o portales de documentación técnica (infohub, /support/manuals), descartando páginas comerciales (/shop/, /spd/).
    """
    candidates: List[str] = []
    if raw_url and str(raw_url).strip().startswith("http"):
        candidates.append(str(raw_url).strip())
    for s in (sources or []):
        if isinstance(s, dict):
            u = str(s.get("url") or s.get("uri") or "").strip()
            if u.startswith("http") and u not in candidates:
                candidates.append(u)
    if fallback_url and str(fallback_url).strip().startswith("http") and str(fallback_url).strip() not in candidates:
        candidates.append(str(fallback_url).strip())

    if not candidates:
        return str(fallback_url or "").strip()

    tokens = [t.lower() for t in re.split(r"[\s\-_/]+", str(model_or_sku or "")) if len(t) >= 3]

    def _score(u: str) -> int:
        low = u.lower()
        sc = 0
        if low.endswith(".pdf") or ".pdf?" in low or "/csdocuments/" in low or "/asset/" in low:
            sc += 120
        if any(k in low for k in ("datasheet", "spec-sheet", "specsheet", "spec_sheet", "/files/datasheet/", "/content/dam/")):
            sc += 80
        if "infohub.delltechnologies.com" in low or "/support/" in low or "/manuals" in low or "/docs" in low:
            sc += 65
        for tok in tokens:
            if tok in low:
                sc += 25
        if is_sales_or_marketing_url(u):
            sc -= 220
        return sc

    ranked = sorted(candidates, key=_score, reverse=True)
    best = ranked[0]
    if is_sales_or_marketing_url(best) and fallback_url and not is_sales_or_marketing_url(fallback_url):
        return fallback_url
    return best


def verify_scs_datasheets(
    preferred_brand: str = "Panduit",
    tray_brand: str = "Charofil",
    cable_category: str = "Cat 6 UTP",
    include_fiber: bool = False,
    extra_skus: Optional[List[Dict[str, Any]]] = None,
    force_refresh: bool = False,
    ttl_days: int = DEFAULT_CACHE_TTL_DAYS,
) -> Dict[str, Any]:
    """
    Verifica vigencia, reemplazo EOL, norma y especificaciones clave (ej. diámetro exterior de cable)
    de los SKUs de cableado estructurado usando caché SQLite + Gemini Google Search Grounding.
    """
    targets = _select_active_scs_catalog_items(
        preferred_brand, tray_brand, cable_category, include_fiber, extra_skus
    )
    cache = get_cached_datasheets("scs")

    cached_hits: List[Dict[str, Any]] = []
    to_query: List[Dict[str, Any]] = []
    for item in targets:
        pn_upper = str(item["part_number"]).strip().upper()
        c = cache.get(pn_upper)
        if c and not force_refresh and _is_cache_fresh(c.get("verified_at") or "", ttl_days):
            cached_hits.append(c)
        else:
            to_query.append(item)

    live_results: List[Dict[str, Any]] = []
    sources: List[Dict[str, str]] = []
    mode = "cache_hit"

    if to_query:
        sku_lines = "\n".join(
            f"- SKU: {it['part_number']} | Marca: {it.get('brand', '')} | Categoría: {it.get('category', '')} | Desc: {it.get('description', '')}"
            for it in to_query[:18]
        )
        prompt = (
            "Eres un Ingeniero Senior RCDD especialista en Cableado Estructurado (ANSI/TIA-568.2-D, TIA-569-E, TIA-942-C).\n"
            "Consulta en la web las hojas técnicas oficiales (datasheets) VIGENTES de los siguientes números de parte (SKUs):\n"
            f"{sku_lines}\n\n"
            "Devuelve EXCLUSIVAMENTE un objeto JSON válido con esta estructura:\n"
            "{\n"
            '  "items": [\n'
            "    {\n"
            '      "part_number": "SKU exacto consultado",\n'
            '      "brand": "Fabricante",\n'
            '      "lifecycle_status": "active | eol | unverified",\n'
            '      "replacement_sku": "SKU de reemplazo oficial si es EOL, o cadena vacía",\n'
            '      "official_description": "Descripción técnica verificada corta en español",\n'
            '      "cable_od_mm": 6.0,\n'
            '      "standard": "ANSI/TIA-568.2-D o norma aplicable",\n'
            '      "source_url": "URL oficial de ficha técnica PDF (.pdf, /content/dam/, /datasheet/) o documentación técnica; PROHIBIDO usar URLs de tienda (/shop/, /buy/)"\n'
            "    }\n"
            "  ]\n"
            "}\n"
            "Nota: `cable_od_mm` solo aplica a cables UTP/F-UTP (valor numérico en mm, ej. 5.8 o 7.1); para jacks/placas/charolas pon null."
        )
        parsed, sources, mode = _gemini_json_call(prompt, use_search=True, timeout=85, temperature=0.1)
        by_pn = {}
        if parsed and isinstance(parsed.get("items"), list):
            for raw in parsed["items"]:
                if isinstance(raw, dict) and raw.get("part_number"):
                    by_pn[str(raw["part_number"]).strip().upper()] = raw

        fallback_url = resolve_technical_datasheet_url("", sources=sources, model_or_sku=camera_brand)
        for it in to_query:
            pn = str(it["part_number"]).strip()
            raw = by_pn.get(pn.upper()) or {}
            is_cable = "cable" in str(it.get("category") or "").lower()
            default_od = (7.8 if "6A" in str(cable_category) else 6.0) if is_cable else None
            od_val = raw.get("cable_od_mm")
            try:
                od_clean = round(float(od_val), 2) if od_val not in (None, "", 0, "null") else default_od
            except Exception:
                od_clean = default_od

            lifecycle = str(raw.get("lifecycle_status") or ("active" if raw else "unverified")).lower()
            if not raw and mode in ("no_api_key", "no_ai_module", "gemini_error_fallback"):
                lifecycle = "unverified"

            specs = {
                "official_description": str(raw.get("official_description") or it.get("description") or "").strip(),
                "cable_od_mm": od_clean,
                "standard": str(raw.get("standard") or it.get("standard") or "ANSI/TIA-568.2-D").strip(),
            }
            if raw:
                saved = upsert_cached_datasheet(
                    domain="scs",
                    sku=pn,
                    brand=str(raw.get("brand") or it.get("brand") or preferred_brand),
                    category=str(it.get("category") or "Material"),
                    lifecycle_status=lifecycle,
                    replacement_sku=str(raw.get("replacement_sku") or ""),
                    specs=specs,
                    source_url=resolve_technical_datasheet_url(
                        str(raw.get("source_url") or ""),
                        sources=sources,
                        model_or_sku=pn,
                        fallback_url=fallback_url,
                    ),
                    source_summary="Verificado vía Gemini + Google Search",
                )
            else:
                saved = {
                    "domain": "scs",
                    "sku": pn,
                    "brand": str(it.get("brand") or preferred_brand),
                    "category": str(it.get("category") or "Material"),
                    "lifecycle_status": "unverified",
                    "replacement_sku": "",
                    "specs": specs,
                    "source_url": "",
                    "source_summary": "Respaldo de catálogo local MTnet (sin consulta web)",
                    "verified_at": "",
                    "is_fresh": False,
                }
            live_results.append(saved)

    all_items = cached_hits + live_results
    eol_items = [x for x in all_items if x.get("lifecycle_status") == "eol"]
    active_items = [x for x in all_items if x.get("lifecycle_status") == "active"]

    return {
        "status": "ok",
        "domain": "scs",
        "mode": mode,
        "total_checked": len(all_items),
        "cached_count": len(cached_hits),
        "live_searched_count": len(live_results),
        "active_count": len(active_items),
        "eol_count": len(eol_items),
        "items": all_items,
        "sources": sources,
        "vector_stats": _safe_vector_stats("scs"),
        "message": (
            f"Fichas SCS revisadas ({len(all_items)} SKUs: {len(active_items)} vigentes, "
            f"{len(eol_items)} EOL, {len(cached_hits)} desde caché SQLite)."
        ),
    }


def _safe_vector_stats(domain: str) -> Dict[str, Any]:
    try:
        from vector_store import get_vector_store_stats
        return get_vector_store_stats(domain)
    except Exception:
        return {"total_vectors": 0, "by_domain": {}, "embedding_models": []}


_STANDARDS_REFRESH_TARGETS: Dict[str, Dict[str, Any]] = {
    "scs": {
        "title": "Cableado Estructurado SCS",
        "standards": "ANSI/TIA-568.2-D (y 568.5-E/Cat6A), ANSI/TIA-569-E (canalizaciones), ANSI/TIA-607-D (puesta a tierra), ANSI/TIA-942-C (backbone MPO) y guías oficiales Panduit / CommScope / Siemon / BICSI",
        "sites": "site:tiaonline.org OR site:bicsi.org OR site:panduit.com OR site:commscope.com OR site:siemon.com",
        "fallback": SCS_NORMATIVE_CHUNKS,
    },
    "cctv": {
        "title": "Videovigilancia CCTV",
        "standards": "IEC/EN 62676-4 (densidad DORI px/m), IEEE 802.3at/bt PoE+, mejores prácticas de Genetec Security Center / Streamvault, Axis Site Designer / LPR y almacenamiento RAID Enterprise",
        "sites": "site:axis.com OR site:genetec.com OR site:hanwhavision.com OR site:iec.ch",
        "fallback": CCTV_NORMATIVE_CHUNKS,
    },
    "dc_physical": {
        "title": "Infraestructura Física Data Center",
        "standards": "ANSI/TIA-942-C (pasillos frío/caliente y espacios), ANSI/BICSI 002-2024 (canalización y tierras), ASHRAE TC 9.9 (envolvente térmica Clase A1), NOM-001-SEDE Art. 645, NFPA 70/75/180 y guías Schneider Electric / Vertiv / CPI",
        "sites": "site:ashrae.org OR site:tiaonline.org OR site:bicsi.org OR site:se.com OR site:vertiv.com",
        "fallback": [],
    },
    "dell": {
        "title": "Infraestructura Empresarial Dell Technologies",
        "standards": (
            "Dell PowerEdge 17G (R670, R770) y 16G (R660, R760, R860, XE9680), PowerStore Gen2 (500T/1200T/3200T/5200T/9200T), "
            "PowerScale (F210/F710/F910), PowerVault ME5, PowerProtect One (DM5510 1U + DD6410 2U) y Data Domain (DD3410/DD6410/DD9410/DD9910), "
            "SmartFabric OS10 VLT, guías de arquitectura de Dell Technologies Info Hub y documentos de mejores prácticas en Dell Support"
        ),
        "sites": "site:infohub.delltechnologies.com OR site:dell.com/support OR site:dell.com",
        "fallback": [],
    },
}


def refresh_official_standards_vectors(
    domain: str,
    force_web: bool = True,
) -> Dict[str, Any]:
    """
    Actualiza los estándares y mejores prácticas oficiales de un dominio en la base de datos
    vectorial (`knowledge_vectors` + GCS), consultando fuentes oficiales vía Gemini Search.
    """
    from vector_store import ensure_baseline_chunks, get_vector_store_stats, upsert_knowledge_chunks

    dom = str(domain or "scs").strip().lower()
    cfg = _STANDARDS_REFRESH_TARGETS.get(dom)
    if not cfg:
        raise ValueError(f"Dominio no soportado para estándares: {domain}")

    baseline = list(cfg.get("fallback") or [])
    if dom == "dc_physical":
        try:
            from dc_physical_engine import STANDARDS_CHUNKS
            baseline = list(STANDARDS_CHUNKS)
        except Exception:
            pass
    elif dom == "dell":
        try:
            from dell_architect_engine import DELL_RAG_CHUNKS
            baseline = list(DELL_RAG_CHUNKS)
        except Exception:
            pass

    if baseline:
        ensure_baseline_chunks(dom, baseline)

    mode = "local_baseline"
    sources: List[Dict[str, str]] = []
    web_chunks: List[Dict[str, Any]] = []

    if force_web:
        prompt = (
            f"Eres un Ingeniero Principal especialista en {cfg['title']}.\n"
            f"Consulta en fuentes oficiales ({cfg['sites']}) las versiones vigentes y mejores prácticas más recientes sobre:\n"
            f"{cfg['standards']}.\n\n"
            "Devuelve EXCLUSIVAMENTE un objeto JSON válido con 4 a 6 reglas técnicas concretas y accionables en español:\n"
            "{\n"
            '  "standards": [\n'
            "    {\n"
            '      "id": "slug-unico-corto",\n'
            '      "source": "Norma o Fabricante oficial (ej. ANSI/TIA-568.2-D o ASHRAE TC 9.9)",\n'
            '      "section": "Tema técnico específico",\n'
            '      "doc_url": "URL oficial verificada",\n'
            '      "content": "Regla numérica o mejor práctica oficial actualizada (2-3 oraciones concretas)"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        parsed, sources, mode = _gemini_json_call(prompt, use_search=True, timeout=80, temperature=0.1)
        if parsed and isinstance(parsed.get("standards"), list):
            for idx, raw in enumerate(parsed["standards"][:8], start=1):
                if not isinstance(raw, dict) or not raw.get("content"):
                    continue
                sid = re.sub(r"[^a-z0-9]+", "-", str(raw.get("id") or f"std-{idx}").lower()).strip("-")
                web_chunks.append({
                    "id": f"std-{dom}-{sid}",
                    "domain": dom,
                    "source": str(raw.get("source") or cfg["title"]).strip(),
                    "section": str(raw.get("section") or "Mejores Prácticas Oficiales").strip(),
                    "doc_url": str(raw.get("doc_url") or (sources[0]["url"] if sources else "")).strip(),
                    "content": str(raw.get("content") or "").strip(),
                    "metadata": {"type": "official_standard_web", "verified_web": True},
                })
            if web_chunks:
                upsert_knowledge_chunks(web_chunks, persist_gcs=True)

    stats = get_vector_store_stats(dom)
    return {
        "status": "ok",
        "domain": dom,
        "mode": mode,
        "updated_from_web": len(web_chunks),
        "sources": sources,
        "vector_stats": stats,
        "message": (
            f"Estándares {cfg['title']} actualizados en BD Vectorial: {len(web_chunks)} reglas web + base normativa "
            f"(Total: {stats.get('total_vectors', 0)} vectores)."
            if web_chunks
            else f"Base normativa {cfg['title']} verificada localmente ({stats.get('total_vectors', 0)} vectores disponibles)."
        ),
    }


# ---------------------------------------------------------------------------
# Verificador de Fichas Técnicas CCTV (Cámaras, Infraestructura y VMS)
# ---------------------------------------------------------------------------
def verify_cctv_datasheets(
    camera_brand: str = "Axis",
    vms_platform: str = "genetec",
    camera_models: Optional[List[str]] = None,
    force_refresh: bool = False,
    ttl_days: int = DEFAULT_CACHE_TTL_DAYS,
) -> Dict[str, Any]:
    """
    Verifica vigencia, reemplazo EOL y parámetros ópticos/PoE de modelos de cámaras del proyecto
    contra hojas técnicas oficiales, almacenando en `datasheet_cache` y `cctv_custom_models`.
    """
    from cctv_engine import list_all_camera_models, save_custom_camera_model

    all_models = list_all_camera_models()
    by_name = {str(m["model"]).strip().upper(): m for m in all_models}

    req_names = [str(n).strip() for n in (camera_models or []) if str(n).strip()]
    if req_names:
        targets = [
            by_name.get(n.upper()) or {"model": n, "brand": camera_brand, "form_factor": "dome"}
            for n in dict.fromkeys(req_names)
        ]
    else:
        brand_low = str(camera_brand or "Axis").strip().lower()
        targets = [m for m in all_models if brand_low in str(m.get("brand") or "").lower()]
        if not targets:
            targets = all_models[:6]

    cache = get_cached_datasheets("cctv")
    cached_hits: List[Dict[str, Any]] = []
    to_query: List[Dict[str, Any]] = []
    for m in targets:
        m_upper = str(m["model"]).strip().upper()
        c = cache.get(m_upper)
        if c and not force_refresh and _is_cache_fresh(c.get("verified_at") or "", ttl_days):
            cached_hits.append(c)
        else:
            to_query.append(m)

    live_results: List[Dict[str, Any]] = []
    sources: List[Dict[str, str]] = []
    mode = "cache_hit"

    if to_query:
        model_lines = "\n".join(
            f"- Modelo: {m['model']} | Marca: {m.get('brand', camera_brand)} | Tipo: {m.get('form_factor', 'dome')}"
            for m in to_query[:12]
        )
        prompt = (
            "Eres un Ingeniero Senior PSP/ASIS especialista en CCTV (IEC/EN 62676-4).\n"
            f"Verifica en la web las hojas técnicas oficiales (datasheets) VIGENTES para estos modelos (VMS objetivo: {vms_platform}):\n"
            f"{model_lines}\n\n"
            "Devuelve EXCLUSIVAMENTE un objeto JSON válido con esta estructura:\n"
            "{\n"
            '  "models": [\n'
            "    {\n"
            '      "model": "SKU exacto",\n'
            '      "brand": "Fabricante",\n'
            '      "form_factor": "dome | bullet | turret | ptz | fisheye | multisensor",\n'
            '      "lifecycle_status": "active | eol | unverified",\n'
            '      "replacement_sku": "Modelo sucesor oficial si es EOL, o vacío",\n'
            '      "description": "Resumen técnico verificado en español (MP, lente, WDR, IR, IP/IK)",\n'
            '      "resolution_mp": 4.0,\n'
            '      "width_px": 2560,\n'
            '      "height_px": 1440,\n'
            '      "sensor_width_mm": 5.37,\n'
            '      "focal_min_mm": 2.8,\n'
            '      "focal_max_mm": 8.0,\n'
            '      "hfov_min_deg": 40.0,\n'
            '      "hfov_max_deg": 100.0,\n'
            '      "ir_range_m": 40.0,\n'
            '      "poe_watts": 12.95,\n'
            '      "source_url": "URL oficial de ficha técnica PDF (.pdf, /files/datasheet/, /datasheet/) o documentación técnica; PROHIBIDO usar URLs de tienda (/shop/, /buy/)"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        parsed, sources, mode = _gemini_json_call(prompt, use_search=True, timeout=90, temperature=0.1)
        by_mdl = {}
        if parsed and isinstance(parsed.get("models"), list):
            for raw in parsed["models"]:
                if isinstance(raw, dict) and raw.get("model"):
                    by_mdl[str(raw["model"]).strip().upper()] = raw

        fallback_url = resolve_technical_datasheet_url("", sources=sources, model_or_sku=camera_brand)
        for m in to_query:
            m_name = str(m["model"]).strip()
            raw = by_mdl.get(m_name.upper()) or {}
            lifecycle = str(raw.get("lifecycle_status") or ("active" if raw else "unverified")).lower()
            if not raw and mode in ("no_api_key", "no_ai_module", "gemini_error_fallback"):
                lifecycle = "unverified"

            merged = {
                "model": m_name,
                "brand": str(raw.get("brand") or m.get("brand") or camera_brand).strip(),
                "form_factor": str(raw.get("form_factor") or m.get("form_factor") or "dome").strip().lower(),
                "description": str(raw.get("description") or m.get("description") or f"Cámara {m_name}").strip(),
                "resolution_mp": float(raw.get("resolution_mp") or m.get("resolution_mp") or 4.0),
                "width_px": int(float(raw.get("width_px") or m.get("width_px") or 2560)),
                "height_px": int(float(raw.get("height_px") or m.get("height_px") or 1440)),
                "sensor_width_mm": float(raw.get("sensor_width_mm") or m.get("sensor_width_mm") or 5.37),
                "focal_min_mm": float(raw.get("focal_min_mm") or m.get("focal_min_mm") or 2.8),
                "focal_max_mm": float(raw.get("focal_max_mm") or m.get("focal_max_mm") or 8.0),
                "hfov_min_deg": float(raw.get("hfov_min_deg") or m.get("hfov_min_deg") or 36.0),
                "hfov_max_deg": float(raw.get("hfov_max_deg") or m.get("hfov_max_deg") or 100.0),
                "ir_range_m": float(raw.get("ir_range_m") or m.get("ir_range_m") or 35.0),
                "poe_watts": float(raw.get("poe_watts") or m.get("poe_watts") or 12.0),
                "default_height_m": float(m.get("default_height_m") or 3.2),
                "list_price_usd": float(m.get("list_price_usd") or 650.0),
                "default_codec": str(m.get("default_codec") or "H.265+"),
                "smart_codec_factor": float(m.get("smart_codec_factor") or 0.58),
            }
            if raw:
                try:
                    save_custom_camera_model(merged)
                except Exception:
                    pass
                saved = upsert_cached_datasheet(
                    domain="cctv",
                    sku=m_name,
                    brand=merged["brand"],
                    category="Cámaras",
                    lifecycle_status=lifecycle,
                    replacement_sku=str(raw.get("replacement_sku") or ""),
                    specs=merged,
                    source_url=resolve_technical_datasheet_url(
                        str(raw.get("source_url") or ""),
                        sources=sources,
                        model_or_sku=pn,
                        fallback_url=fallback_url,
                    ),
                    source_summary="Verificado vía Gemini + Google Search",
                )
            else:
                saved = {
                    "domain": "cctv",
                    "sku": m_name,
                    "brand": merged["brand"],
                    "category": "Cámaras",
                    "lifecycle_status": "unverified",
                    "replacement_sku": "",
                    "specs": merged,
                    "source_url": "",
                    "source_summary": "Respaldo de catálogo local MTnet (sin consulta web)",
                    "verified_at": "",
                    "is_fresh": False,
                }
            live_results.append(saved)

    all_items = cached_hits + live_results
    eol_items = [x for x in all_items if x.get("lifecycle_status") == "eol"]
    active_items = [x for x in all_items if x.get("lifecycle_status") == "active"]

    return {
        "status": "ok",
        "domain": "cctv",
        "mode": mode,
        "total_checked": len(all_items),
        "cached_count": len(cached_hits),
        "live_searched_count": len(live_results),
        "active_count": len(active_items),
        "eol_count": len(eol_items),
        "items": all_items,
        "sources": sources,
        "vector_stats": _safe_vector_stats("cctv"),
        "message": (
            f"Fichas CCTV revisadas ({len(all_items)} modelos: {len(active_items)} vigentes, "
            f"{len(eol_items)} EOL, {len(cached_hits)} desde caché SQLite)."
        ),
    }


# ---------------------------------------------------------------------------
# Consorcio Multiagente para Cableado Estructurado (SCS)
# ---------------------------------------------------------------------------
def run_scs_agent_pipeline(
    design_payload: Dict[str, Any],
    design_result: Optional[Dict[str, Any]] = None,
    verify_datasheets_first: bool = False,
    use_ai: bool = True,
) -> Dict[str, Any]:
    """
    Ejecuta el Consorcio Multiagente SCS (4 agentes especializados) sobre el diseño calculado:
    1. Agente Catálogo & Fichas Técnicas
    2. Agente Normativo TIA-568 / TIA-569 / TIA-607
    3. Agente Costos & Distribuidores (BOM / SCJ2926-A01)
    4. Director Técnico SCS (Síntesis)
    """
    from scs_engine import compute_scs_design

    params = design_payload.get("params") or {}
    preferred_brand = str(params.get("preferred_brand") or "Panduit")
    tray_brand = str(params.get("tray_brand") or "Charofil")
    cable_category = str(params.get("cable_category") or "Cat 6 UTP")
    include_fiber = bool(params.get("include_fiber", False))

    if not design_result or not design_result.get("summary"):
        calc_input = dict(design_payload)
        calc_params = dict(params)
        calc_params.setdefault("require_verified_design", False)
        calc_input["params"] = calc_params
        design_result = compute_scs_design(calc_input)

    summary = design_result.get("summary") or {}
    bom_items = design_result.get("bom_items") or []

    ds_report = None
    if verify_datasheets_first:
        ds_report = verify_scs_datasheets(
            preferred_brand=preferred_brand,
            tray_brand=tray_brand,
            cable_category=cable_category,
            include_fiber=include_fiber,
            extra_skus=bom_items,
        )

    cache = get_cached_datasheets("scs")
    bom_skus = [str(it.get("part_number") or "").strip().upper() for it in bom_items if it.get("part_number") and not str(it.get("part_number")).startswith("MO-")]
    verified_skus = [s for s in bom_skus if s in cache and cache[s].get("lifecycle_status") == "active" and cache[s].get("is_fresh")]
    eol_skus = [s for s in bom_skus if s in cache and cache[s].get("lifecycle_status") == "eol"]

    # --- Determinismo Agente 1: Catálogo & Vigencia ---
    if eol_skus:
        cat_status = "WARNING"
        cat_verdict = f"{len(eol_skus)} SKU(s) marcados EOL en fichas"
        cat_details = f"Revisar reemplazos sugeridos para: {', '.join(eol_skus[:5])}. Marca cobre: {preferred_brand} ({cable_category}), escalerilla: {tray_brand}."
    elif verified_skus:
        cat_status = "APPROVED"
        cat_verdict = f"{len(verified_skus)}/{len(bom_skus)} SKUs verificados vigentes"
        cat_details = f"Conectividad {preferred_brand} ({cable_category}) y charola {tray_brand} consistentes; interoperabilidad canaleta Pan-Way LD5 aplicada."
    else:
        cat_status = "WARNING"
        cat_verdict = "Catálogo base sin verificación web reciente"
        cat_details = f"Usando catálogo curado {preferred_brand} / {tray_brand}. Ejecuta 'Verificar Fichas' para confirmar vigencia y diámetro real de cable."

    # --- Determinismo Agente 2: Normativa TIA-568 / TIA-569 ---
    exceeds_90 = summary.get("exceeds_90m_nodes") or []
    fill_pct = float(summary.get("fill_ratio_percent") or 0.0)
    support_spacing = float(params.get("support_spacing_m") or 1.5)
    scale_ok = bool(summary.get("scale_verified", True))
    total_ports = int(summary.get("total_ports") or 0)
    tray_m = float(summary.get("tray_meters") or 0.0)

    std_issues: List[str] = []
    std_status = "APPROVED"
    if not scale_ok:
        std_issues.append("escala del plano no calibrada")
        std_status = "WARNING"
    if exceeds_90:
        std_issues.append(f"{len(exceeds_90)} nodo(s) exceden límite TIA-568 de 90 m")
        std_status = "WARNING"
    if fill_pct > 50.0:
        std_issues.append(f"llenado de charola al {fill_pct}% (supera máximo TIA-569 de 50%)")
        std_status = "REJECTED"
    elif fill_pct > 40.0:
        std_issues.append(f"llenado de charola al {fill_pct}% (supera 40% inicial recomendado)")
        if std_status == "APPROVED":
            std_status = "WARNING"
    if support_spacing > 1.5:
        std_issues.append(f"soportes cada {support_spacing} m (supera máx 1.5 m)")
        if std_status == "APPROVED":
            std_status = "WARNING"

    std_verdict = (
        "Cumplimiento TIA-568 / TIA-569 validado"
        if not std_issues
        else "; ".join(std_issues[:2]).capitalize()
    )
    std_details = (
        f"{total_ports} puertos, {tray_m} m de charola única con factor de llenado {fill_pct}%, "
        f"soportes cada {support_spacing} m. "
        + ("Sin nodos >90 m." if not exceeds_90 else f"Nodos >90 m detectados: {', '.join(str(x.get('id') if isinstance(x, dict) else x) for x in exceeds_90[:5])}.")
    )

    # --- Determinismo Agente 3: Costos & Distribuidores ---
    unquoted = [it for it in bom_items if str(it.get("cost_source") or "catalog_estimate") != "supplier_quote"]
    quoted = [it for it in bom_items if str(it.get("cost_source") or "") == "supplier_quote"]
    if not bom_items:
        comm_status = "WARNING"
        comm_verdict = "BOM vacío: siembra nodos en el plano"
        comm_details = "No hay partidas generadas aún para alimentar la matriz financiera SCJ2926-A01."
    elif quoted and not unquoted:
        comm_status = "APPROVED"
        comm_verdict = f"100% ({len(quoted)}/{len(bom_items)}) con cotización real"
        comm_details = "Todas las partidas cuentan con costo respaldado por distribuidor."
    else:
        comm_status = "WARNING" if len(unquoted) > 0 else "APPROVED"
        comm_verdict = f"{len(quoted)} cotizadas · {len(unquoted)} con costo estimado"
        comm_details = (
            f"De {len(bom_items)} partidas, {len(quoted)} tienen precio de distribuidor y {len(unquoted)} "
            "usan precio base de referencia. Recomendado cruzar con Syscom/Anixter/Luger antes de emitir oferta final."
        )

    # --- Determinismo Agente 4: Director Técnico SCS ---
    statuses = [cat_status, std_status, comm_status]
    if "REJECTED" in statuses:
        chief_final = "REJECTED"
    elif "WARNING" in statuses:
        chief_final = "APPROVED WITH WARNINGS"
    else:
        chief_final = "APPROVED"

    key_risks = std_issues[:]
    if eol_skus:
        key_risks.append(f"SKUs EOL detectados: {', '.join(eol_skus[:3])}")
    if unquoted:
        key_risks.append(f"{len(unquoted)} partidas aún con precio estimado de catálogo")

    agents: Dict[str, Any] = {
        "catalog": {
            "status": cat_status,
            "verdict": cat_verdict,
            "details": cat_details,
            "standardsCited": ["ANSI/TIA-568.2-D"],
        },
        "standards": {
            "status": std_status,
            "verdict": std_verdict,
            "details": std_details,
            "standardsCited": ["ANSI/TIA-568.2-D", "ANSI/TIA-569-E", "ANSI/TIA-607-D"],
        },
        "commercial": {
            "status": comm_status,
            "verdict": comm_verdict,
            "details": comm_details,
            "standardsCited": ["MTnet SCJ2926-A01"],
        },
        "chief": {
            "finalVerdict": chief_final,
            "summary": (
                f"Diseño SCS ({preferred_brand} {cable_category} + {tray_brand}) para {total_ports} puertos "
                f"y {tray_m} m de escalerilla listo para cotización."
            ),
            "keyRisks": key_risks,
        },
    }

    rag_docs = semantic_rag_search(
        "scs",
        f"{cable_category} {preferred_brand} {tray_brand} 90m llenado charola mpo {' '.join(bom_skus[:5])}",
        SCS_NORMATIVE_CHUNKS,
        top_k=5,
    )
    mode = "local_deterministic"

    if use_ai:
        rag_txt = "\n".join(f"[{d['source']} - {d['section']}]: {d['content']}" for d in rag_docs)
        ai_prompt = (
            "Eres el Consorcio Agéntico de Ingeniería SCS de MTnet (TIA-568.2-D, TIA-569-E, TIA-607-D, TIA-942-C).\n"
            "NO inventes cantidades ni precios; usa exclusivamente las métricas exactas proporcionadas abajo para redactar "
            "observaciones técnicas ejecutivas y accionables en español.\n\n"
            f"MÉTRICAS REALES DEL PROYECTO:\n"
            f"- Conectividad: {preferred_brand} ({cable_category}) | Escalerilla: {tray_brand} | Fibra MPO: {include_fiber}\n"
            f"- Puertos totales: {total_ports} | Charola única: {tray_m} m | Llenado TIA-569: {fill_pct}% | Soporte cada {support_spacing} m\n"
            f"- Nodos >90m: {len(exceeds_90)} | Partidas BOM: {len(bom_items)} ({len(quoted)} cotizadas, {len(unquoted)} estimadas)\n"
            f"- Fichas verificadas vigentes: {len(verified_skus)}/{len(bom_skus)} | EOL: {eol_skus}\n\n"
            f"CONTEXTO NORMATIVO:\n{rag_txt}\n\n"
            "Devuelve JSON válido con llaves `catalog`, `standards`, `commercial`, `chief` (en `catalog/standards/commercial` "
            "incluye `verdict` breve <=90 chars y `details` técnico <=240 chars; en `chief` incluye `summary` y `keyRisks` array)."
        )
        parsed, _, ai_mode = _gemini_json_call(ai_prompt, use_search=False, timeout=45, temperature=0.2)
        if parsed:
            mode = ai_mode
            for k in ("catalog", "standards", "commercial"):
                if isinstance(parsed.get(k), dict):
                    if parsed[k].get("verdict"):
                        agents[k]["verdict"] = str(parsed[k]["verdict"])[:140]
                    if parsed[k].get("details"):
                        agents[k]["details"] = str(parsed[k]["details"])[:450]
            if isinstance(parsed.get("chief"), dict):
                if parsed["chief"].get("summary"):
                    agents["chief"]["summary"] = str(parsed["chief"]["summary"])[:450]
                if isinstance(parsed["chief"].get("keyRisks"), list) and parsed["chief"]["keyRisks"]:
                    agents["chief"]["keyRisks"] = [str(r) for r in parsed["chief"]["keyRisks"][:6]]

    logs = [
        {"agent": "system", "text": f"Iniciando Consorcio Multiagente SCS ({mode}) con normativa TIA-568 / TIA-569 / TIA-607."},
        {"agent": "catalog", "text": f"[Agente Catálogo] {agents['catalog']['verdict']} — {agents['catalog']['details']}"},
        {"agent": "standards", "text": f"[Agente Normativa TIA] {agents['standards']['verdict']} — {agents['standards']['details']}"},
        {"agent": "commercial", "text": f"[Agente Costos & BOM] {agents['commercial']['verdict']} — {agents['commercial']['details']}"},
        {"agent": "chief", "text": f"[Director Técnico SCS] Dictamen: {agents['chief']['finalVerdict']}. {agents['chief']['summary']}"},
    ]

    return {
        "status": "ok",
        "domain": "scs",
        "mode": mode,
        "agents": agents,
        "logs": logs,
        "rag_context": rag_docs,
        "datasheet_report": ds_report,
        "vector_stats": _safe_vector_stats("scs"),
    }


# ---------------------------------------------------------------------------
# Consorcio Multiagente para Videovigilancia (CCTV)
# ---------------------------------------------------------------------------
def run_cctv_agent_pipeline(
    design_payload: Dict[str, Any],
    design_result: Optional[Dict[str, Any]] = None,
    verify_datasheets_first: bool = False,
    use_ai: bool = True,
) -> Dict[str, Any]:
    """
    Ejecuta el Consorcio Multiagente CCTV (4 agentes especializados):
    1. Agente Hojas Técnicas & Vigencia OEM
    2. Agente Óptica & Cobertura DORI (IEC 62676-4)
    3. Agente Infraestructura, PoE & Almacenamiento RAID
    4. Director Técnico CCTV & Comercial
    """
    from cctv_engine import compute_cctv_design

    cameras = design_payload.get("cameras") or (design_result or {}).get("recommended_cameras") or []
    zones = design_payload.get("zones") or []
    storage_cfg = design_payload.get("storage_config") or {}
    camera_brand = str(design_payload.get("camera_brand_pref") or (cameras[0].get("brand") if cameras else "Axis") or "Axis")
    vms_platform = str(storage_cfg.get("vms_platform") or design_payload.get("vms_platform") or "genetec")

    if not design_result or not design_result.get("summary"):
        calc_payload = dict(design_payload)
        calc_payload["cameras"] = cameras
        calc_payload["scale_calibrated"] = True if design_payload.get("scale_calibrated") else False
        if calc_payload["scale_calibrated"] or design_payload.get("survey_mode") == "manual":
            design_result = compute_cctv_design(calc_payload)
        else:
            design_result = {"summary": {}, "bom_items": [], "cameras_analysis": [], "blind_spots": []}

    summary = design_result.get("summary") or {}
    bom_items = design_result.get("bom_items") or []
    cams_analysis = design_result.get("cameras_analysis") or []
    blind_spots = design_result.get("blind_spots") or []

    cam_models = [str(c.get("model") or "").strip() for c in cameras if c.get("model")]
    ds_report = None
    if verify_datasheets_first and cam_models:
        ds_report = verify_cctv_datasheets(
            camera_brand=camera_brand,
            vms_platform=vms_platform,
            camera_models=cam_models,
        )

    cache = get_cached_datasheets("cctv")
    unique_models = list(dict.fromkeys(m.upper() for m in cam_models))
    verified_models = [m for m in unique_models if m in cache and cache[m].get("lifecycle_status") == "active" and cache[m].get("is_fresh")]
    eol_models = [m for m in unique_models if m in cache and cache[m].get("lifecycle_status") == "eol"]

    # --- Agente 1: Datasheets & Vigencia ---
    if not unique_models:
        ds_status = "WARNING"
        ds_verdict = "Sin cámaras sembradas en plano"
        ds_details = "Coloca cámaras o ejecuta Auto-Ingeniería para validar modelos contra hojas técnicas."
    elif eol_models:
        ds_status = "WARNING"
        ds_verdict = f"{len(eol_models)} modelo(s) EOL detectados"
        ds_details = f"Modelos descontinuados/EOL en caché: {', '.join(eol_models[:4])}. Considera usar el reemplazo sugerido."
    elif len(verified_models) == len(unique_models):
        ds_status = "APPROVED"
        ds_verdict = f"{len(verified_models)}/{len(unique_models)} modelos verificados al día"
        ds_details = f"Fichas técnicas de {', '.join(unique_models[:4])} verificadas y sincronizadas con parámetros ópticos/PoE."
    else:
        ds_status = "WARNING"
        ds_verdict = f"{len(verified_models)}/{len(unique_models)} modelos verificados en caché"
        ds_details = f"Existen {len(unique_models) - len(verified_models)} modelo(s) usando catálogo base sin verificación web reciente."

    # --- Agente 2: Óptica & DORI ---
    total_cams = int(summary.get("total_cameras") or len(cameras) or 0)
    dori_issues = []
    for ca in cams_analysis:
        if ca.get("dori_warning") or ca.get("occluded") or ca.get("meets_target") is False:
            dori_issues.append(str(ca.get("label") or ca.get("id") or "Cámara"))

    if total_cams == 0:
        opt_status = "WARNING"
        opt_verdict = "Sin cobertura DORI calculada"
        opt_details = "Marca áreas en el plano y ejecuta Auto-Ingeniería o añade cámaras."
    elif blind_spots or dori_issues:
        opt_status = "WARNING"
        opt_verdict = f"{len(blind_spots)} zona(s) ciega(s) · {len(dori_issues)} alerta(s) DORI"
        opt_details = (
            f"Revisar cobertura en {len(blind_spots)} punto(s) ciego(s) y enfoque/px-m en: "
            f"{', '.join(dori_issues[:4]) or 'zonas marcadas'}."
        )
    else:
        opt_status = "APPROVED"
        opt_verdict = f"{total_cams} cámara(s) cumplen IEC 62676-4"
        opt_details = f"Cobertura DORI validada sobre {len(zones)} zona(s) sin zonas ciegas reportadas."

    # --- Agente 3: Infraestructura, Conectividad, PoE & RAID ---
    total_poe = float(summary.get("total_poe_watts") or 0.0)
    net_tb = float(summary.get("net_storage_tb") or 0.0)
    raw_tb = float(summary.get("raw_storage_tb") or 0.0)
    mbps = float(summary.get("total_bandwidth_mbps") or 0.0)
    rec_srv = str(summary.get("recommended_server") or "Por dimensionar")
    utp_over_90 = [
        ca for ca in cams_analysis
        if str(ca.get("link_type") or "utp") == "utp" and float(ca.get("cable_meters") or 0) > 90.0
    ]

    if utp_over_90:
        inf_status = "WARNING"
        inf_verdict = f"{len(utp_over_90)} enlace(s) UTP >90 m"
        inf_details = (
            f"Cámaras con tiro UTP mayor a 90 m: {', '.join(str(x.get('label') or x.get('id')) for x in utp_over_90[:4])}. "
            "Cambiar a Fibra + SFP, Fibra Energizada o Radio PtP."
        )
    elif total_cams > 0:
        inf_status = "APPROVED"
        inf_verdict = f"PoE {total_poe} W · {raw_tb} TB brutos ({rec_srv})"
        inf_details = (
            f"Ancho de banda total {mbps} Mbps, almacenamiento {net_tb} TB netos / {raw_tb} TB brutos "
            f"({storage_cfg.get('raid_level', 'RAID 6')}), potencia PoE {total_poe} W."
        )
    else:
        inf_status = "WARNING"
        inf_verdict = "Pendiente dimensionamiento PoE/RAID"
        inf_details = "Calcula el BOM desde el plano para validar PoE, enlaces de campo y almacenamiento."

    # --- Agente 4: Director Técnico CCTV & Comercial ---
    discounted_items = [it for it in bom_items if it.get("price_list_source") or (it.get("discount_pct") or 0) > 0]
    statuses = [ds_status, opt_status, inf_status]
    if "REJECTED" in statuses:
        chief_final = "REJECTED"
    elif "WARNING" in statuses:
        chief_final = "APPROVED WITH WARNINGS"
    else:
        chief_final = "APPROVED"

    key_risks: List[str] = []
    if eol_models:
        key_risks.append(f"Modelos EOL: {', '.join(eol_models[:3])}")
    if blind_spots:
        key_risks.append(f"{len(blind_spots)} zona(s) ciega(s) o sin cobertura completa")
    if utp_over_90:
        key_risks.append(f"{len(utp_over_90)} cámara(s) en UTP superan 90 m")
    if bom_items and not discounted_items:
        key_risks.append("Sin lista de precios contractual cargada (usando precios de referencia)")

    agents: Dict[str, Any] = {
        "datasheets": {
            "status": ds_status,
            "verdict": ds_verdict,
            "details": ds_details,
            "standardsCited": ["Datasheets OEM"],
        },
        "optics": {
            "status": opt_status,
            "verdict": opt_verdict,
            "details": opt_details,
            "standardsCited": ["IEC/EN 62676-4 (DORI)"],
        },
        "infra": {
            "status": inf_status,
            "verdict": inf_verdict,
            "details": inf_details,
            "standardsCited": ["ANSI/TIA-568", "IEEE 802.3at/bt", "RAID Enterprise"],
        },
        "chief": {
            "finalVerdict": chief_final,
            "summary": (
                f"Estudio CCTV ({camera_brand} + {vms_platform}) con {total_cams} cámara(s), "
                f"{mbps} Mbps, {raw_tb} TB brutos y {len(bom_items)} partidas listas para SCJ2926-A01."
            ),
            "keyRisks": key_risks,
        },
    }

    rag_docs = semantic_rag_search(
        "cctv",
        f"{camera_brand} {vms_platform} dori lpr poe raid 90m {' '.join(unique_models[:5])}",
        CCTV_NORMATIVE_CHUNKS,
        top_k=5,
    )
    mode = "local_deterministic"

    if use_ai and total_cams > 0:
        rag_txt = "\n".join(f"[{d['source']} - {d['section']}]: {d['content']}" for d in rag_docs)
        ai_prompt = (
            "Eres el Consorcio Agéntico de Ingeniería CCTV de MTnet (IEC/EN 62676-4, TIA-568, IEEE 802.3bt).\n"
            "NO inventes modelos, cantidades ni precios; usa estrictamente las métricas reales abajo para redactar "
            "un dictamen técnico conciso y accionable en español.\n\n"
            f"MÉTRICAS REALES:\n"
            f"- Marca cámaras: {camera_brand} | VMS: {vms_platform} | Cámaras: {total_cams} | Zonas: {len(zones)}\n"
            f"- Modelos únicos: {unique_models} | Verificados: {len(verified_models)} | EOL: {eol_models}\n"
            f"- Zonas ciegas: {len(blind_spots)} | Alertas DORI: {len(dori_issues)} | UTP >90m: {len(utp_over_90)}\n"
            f"- Ancho de banda: {mbps} Mbps | PoE total: {total_poe} W | Storage: {net_tb}/{raw_tb} TB ({rec_srv})\n"
            f"- BOM: {len(bom_items)} partidas ({len(discounted_items)} con lista/descuento)\n\n"
            f"CONTEXTO NORMATIVO:\n{rag_txt}\n\n"
            "Devuelve JSON válido con llaves `datasheets`, `optics`, `infra`, `chief` (en los primeros tres "
            "`verdict` <=90 chars y `details` <=240 chars; en `chief` `summary` y `keyRisks`)."
        )
        parsed, _, ai_mode = _gemini_json_call(ai_prompt, use_search=False, timeout=45, temperature=0.2)
        if parsed:
            mode = ai_mode
            for k in ("datasheets", "optics", "infra"):
                if isinstance(parsed.get(k), dict):
                    if parsed[k].get("verdict"):
                        agents[k]["verdict"] = str(parsed[k]["verdict"])[:140]
                    if parsed[k].get("details"):
                        agents[k]["details"] = str(parsed[k]["details"])[:450]
            if isinstance(parsed.get("chief"), dict):
                if parsed["chief"].get("summary"):
                    agents["chief"]["summary"] = str(parsed["chief"]["summary"])[:450]
                if isinstance(parsed["chief"].get("keyRisks"), list) and parsed["chief"]["keyRisks"]:
                    agents["chief"]["keyRisks"] = [str(r) for r in parsed["chief"]["keyRisks"][:6]]

    logs = [
        {"agent": "system", "text": f"Iniciando Consorcio Multiagente CCTV ({mode}) bajo IEC 62676-4 y TIA-568."},
        {"agent": "datasheets", "text": f"[Agente Hojas Técnicas] {agents['datasheets']['verdict']} — {agents['datasheets']['details']}"},
        {"agent": "optics", "text": f"[Agente Óptica & DORI] {agents['optics']['verdict']} — {agents['optics']['details']}"},
        {"agent": "infra", "text": f"[Agente Conectividad & RAID] {agents['infra']['verdict']} — {agents['infra']['details']}"},
        {"agent": "chief", "text": f"[Director Técnico CCTV] Dictamen: {agents['chief']['finalVerdict']}. {agents['chief']['summary']}"},
    ]

    return {
        "status": "ok",
        "domain": "cctv",
        "mode": mode,
        "agents": agents,
        "logs": logs,
        "rag_context": rag_docs,
        "datasheet_report": ds_report,
        "vector_stats": _safe_vector_stats("cctv"),
    }
