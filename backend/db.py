"""
Módulo de Persistencia y Base de Datos de Proyectos — MTnet Proposal Studio (db.py)
Almacena proyectos completos de cotización de forma persistente:
- En producción (Cloud Run): usa Google Cloud Storage (GCS_PROJECTS_BUCKET) para que
  los proyectos sobrevivan reinicios, escalado a cero y nuevos despliegues.
- En local sin bucket configurado: usa SQLite (projects.db) como respaldo local.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:
    from google.cloud import storage as gcs_storage
    from google.api_core.exceptions import NotFound as GCSNotFound
except ImportError:
    gcs_storage = None
    GCSNotFound = Exception

logger = logging.getLogger("mtnet.db")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
DB_PATH = os.path.join(PROJECT_ROOT, "projects.db")
GCS_PROJECTS_PREFIX = "projects/"
GCS_CUSTOM_SKUS_BLOB = "knowledge/custom_skus.json"

_gcs_client = None


def _gcs_bucket_name() -> str:
    return str(os.environ.get("GCS_PROJECTS_BUCKET") or "").strip()


def _use_gcs() -> bool:
    return bool(_gcs_bucket_name() and gcs_storage is not None)


def _get_gcs_bucket():
    global _gcs_client
    bucket_name = _gcs_bucket_name()
    if not bucket_name or gcs_storage is None:
        return None
    if _gcs_client is None:
        _gcs_client = gcs_storage.Client()
    return _gcs_client.bucket(bucket_name)


def get_storage_info() -> Dict[str, Any]:
    bucket_name = _gcs_bucket_name()
    return {
        "backend": "gcs" if _use_gcs() else "sqlite",
        "gcs_bucket": bucket_name or None,
        "gcs_sdk_available": gcs_storage is not None,
    }


def _safe_id(raw_id: str) -> str:
    cleaned = "".join(c for c in str(raw_id or "").strip() if c.isalnum() or c in ("-", "_"))
    return cleaned[:64]


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@contextlib.contextmanager
def _open_db():
    conn = _get_connection()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Crea la tabla de proyectos e índices en SQLite si no existen."""
    with _open_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                quote_id TEXT NOT NULL,
                company TEXT NOT NULL,
                project TEXT NOT NULL,
                scope TEXT,
                currency TEXT DEFAULT 'USD',
                created_by TEXT,
                subtotal_sale REAL DEFAULT 0.0,
                total_cost REAL DEFAULT 0.0,
                profit REAL DEFAULT 0.0,
                global_gp REAL DEFAULT 0.0,
                items_count INTEGER DEFAULT 0,
                has_diagram INTEGER DEFAULT 0,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_projects_quote_id ON projects(quote_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_projects_company ON projects(company)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_projects_updated_at ON projects(updated_at DESC)")
        conn.commit()


def _extract_project_fields(payload: Dict[str, Any], project_id: Optional[str]) -> Dict[str, Any]:
    meta = payload.get("metadata") or {}
    quote_id = str(meta.get("quote_id") or "PROP-" + uuid.uuid4().hex[:6].upper()).strip()
    company = str(meta.get("company") or "Cliente sin nombre").strip()
    project_title = str(meta.get("project") or "Proyecto sin título").strip()
    scope = str(meta.get("scope") or "Solo suministro").strip()
    currency = str(meta.get("currency") or "USD").strip()
    created_by = str(meta.get("created_by") or "Tomas Orozco").strip()

    items = payload.get("items") or []
    items_count = len([it for it in items if float(it.get("qty") or 0) > 0])
    annexes = payload.get("annexes") or {}
    has_diagram = 1 if bool(annexes.get("architecture_image")) else 0

    summary = payload.get("_summary") or {}
    subtotal_sale = float(summary.get("subtotal_sale") or 0.0)
    total_cost = float(summary.get("total_cost") or 0.0)
    profit = float(summary.get("profit") or 0.0)
    global_gp = float(summary.get("global_gp") or 0.0)

    safe_explicit_id = _safe_id(project_id) if project_id else ""
    safe_uid = _safe_id(payload.get("project_uid") or meta.get("project_uid") or "")
    target_id = safe_explicit_id or safe_uid or uuid.uuid4().hex[:12]

    return {
        "target_id": target_id,
        "quote_id": quote_id,
        "company": company,
        "project": project_title,
        "scope": scope,
        "currency": currency,
        "created_by": created_by,
        "items_count": items_count,
        "has_diagram": has_diagram,
        "subtotal_sale": subtotal_sale,
        "total_cost": total_cost,
        "profit": profit,
        "global_gp": global_gp,
    }


def save_project(payload: Dict[str, Any], project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Guarda o actualiza un proyecto de forma persistente (GCS en Cloud Run o SQLite en local).
    """
    fields = _extract_project_fields(payload, project_id)
    target_id = fields["target_id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{target_id}.json")
        created_at = now_iso
        try:
            if blob.exists():
                blob.reload()
                existing_meta = blob.metadata or {}
                created_at = str(existing_meta.get("created_at") or now_iso)
        except Exception:
            pass

        record = {
            "id": target_id,
            "quote_id": fields["quote_id"],
            "company": fields["company"],
            "project": fields["project"],
            "scope": fields["scope"],
            "currency": fields["currency"],
            "created_by": fields["created_by"],
            "subtotal_sale": fields["subtotal_sale"],
            "total_cost": fields["total_cost"],
            "profit": fields["profit"],
            "global_gp": fields["global_gp"],
            "items_count": fields["items_count"],
            "has_diagram": fields["has_diagram"],
            "created_at": created_at,
            "updated_at": now_iso,
            "payload": payload,
        }
        blob.metadata = {
            "id": target_id,
            "quote_id": fields["quote_id"][:100],
            "company": fields["company"][:200],
            "project": fields["project"][:240],
            "scope": fields["scope"][:120],
            "currency": fields["currency"][:16],
            "created_by": fields["created_by"][:100],
            "subtotal_sale": str(fields["subtotal_sale"]),
            "total_cost": str(fields["total_cost"]),
            "profit": str(fields["profit"]),
            "global_gp": str(fields["global_gp"]),
            "items_count": str(fields["items_count"]),
            "has_diagram": str(fields["has_diagram"]),
            "created_at": created_at,
            "updated_at": now_iso,
        }
        blob.upload_from_string(
            json.dumps(record, ensure_ascii=False),
            content_type="application/json; charset=utf-8",
        )
        return {
            "status": "ok",
            "storage": "gcs",
            "id": target_id,
            "quote_id": fields["quote_id"],
            "company": fields["company"],
            "project": fields["project"],
            "updated_at": now_iso,
        }

    init_db()
    with _open_db() as conn:
        existing = conn.execute("SELECT id, created_at FROM projects WHERE id = ?", (target_id,)).fetchone()
        if existing:
            created_at = existing["created_at"]
            conn.execute(
                """
                UPDATE projects
                SET quote_id = ?, company = ?, project = ?, scope = ?, currency = ?,
                    created_by = ?, subtotal_sale = ?, total_cost = ?, profit = ?,
                    global_gp = ?, items_count = ?, has_diagram = ?, payload_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    fields["quote_id"], fields["company"], fields["project"], fields["scope"], fields["currency"],
                    fields["created_by"], fields["subtotal_sale"], fields["total_cost"], fields["profit"],
                    fields["global_gp"], fields["items_count"], fields["has_diagram"],
                    json.dumps(payload, ensure_ascii=False), now_iso, target_id,
                ),
            )
        else:
            created_at = now_iso
            conn.execute(
                """
                INSERT INTO projects (
                    id, quote_id, company, project, scope, currency, created_by,
                    subtotal_sale, total_cost, profit, global_gp, items_count,
                    has_diagram, payload_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    target_id, fields["quote_id"], fields["company"], fields["project"], fields["scope"], fields["currency"],
                    fields["created_by"], fields["subtotal_sale"], fields["total_cost"], fields["profit"],
                    fields["global_gp"], fields["items_count"], fields["has_diagram"],
                    json.dumps(payload, ensure_ascii=False), created_at, now_iso,
                ),
            )
        conn.commit()

    return {
        "status": "ok",
        "storage": "sqlite",
        "id": target_id,
        "quote_id": fields["quote_id"],
        "company": fields["company"],
        "project": fields["project"],
        "updated_at": now_iso,
    }


def _summary_from_gcs_blob(blob) -> Optional[Dict[str, Any]]:
    meta = blob.metadata or {}
    fallback_id = blob.name.rsplit("/", 1)[-1][:-5]
    if meta.get("updated_at"):
        def _f(k: str) -> float:
            try:
                return float(meta.get(k) or 0.0)
            except (TypeError, ValueError):
                return 0.0

        def _i(k: str) -> int:
            try:
                return int(float(meta.get(k) or 0))
            except (TypeError, ValueError):
                return 0

        return {
            "id": meta.get("id") or fallback_id,
            "quote_id": meta.get("quote_id") or "",
            "company": meta.get("company") or "",
            "project": meta.get("project") or "",
            "scope": meta.get("scope") or "",
            "currency": meta.get("currency") or "USD",
            "created_by": meta.get("created_by") or "",
            "subtotal_sale": _f("subtotal_sale"),
            "total_cost": _f("total_cost"),
            "profit": _f("profit"),
            "global_gp": _f("global_gp"),
            "items_count": _i("items_count"),
            "has_diagram": _i("has_diagram"),
            "created_at": meta.get("created_at") or "",
            "updated_at": meta.get("updated_at") or "",
        }

    try:
        data = json.loads(blob.download_as_text(encoding="utf-8"))
        return {
            "id": data.get("id") or fallback_id,
            "quote_id": data.get("quote_id") or "",
            "company": data.get("company") or "",
            "project": data.get("project") or "",
            "scope": data.get("scope") or "",
            "currency": data.get("currency") or "USD",
            "created_by": data.get("created_by") or "",
            "subtotal_sale": float(data.get("subtotal_sale") or 0.0),
            "total_cost": float(data.get("total_cost") or 0.0),
            "profit": float(data.get("profit") or 0.0),
            "global_gp": float(data.get("global_gp") or 0.0),
            "items_count": int(data.get("items_count") or 0),
            "has_diagram": int(data.get("has_diagram") or 0),
            "created_at": data.get("created_at") or "",
            "updated_at": data.get("updated_at") or "",
        }
    except Exception as exc:
        logger.warning("Error leyendo resumen de proyecto GCS %s: %s", blob.name, exc)
        return None


def list_projects(search: str = "") -> List[Dict[str, Any]]:
    """Lista todos los proyectos guardados con filtro de búsqueda opcional."""
    q = (search or "").strip().lower()
    if _use_gcs():
        bucket = _get_gcs_bucket()
        items: List[Dict[str, Any]] = []
        for blob in bucket.list_blobs(prefix=GCS_PROJECTS_PREFIX):
            if not blob.name.endswith(".json"):
                continue
            summary = _summary_from_gcs_blob(blob)
            if not summary:
                continue
            if q:
                hay = " ".join([
                    str(summary.get("quote_id") or ""),
                    str(summary.get("company") or ""),
                    str(summary.get("project") or ""),
                    str(summary.get("created_by") or ""),
                ]).lower()
                if q not in hay:
                    continue
            items.append(summary)
        items.sort(key=lambda r: str(r.get("updated_at") or ""), reverse=True)
        return items[:100]

    init_db()
    with _open_db() as conn:
        if q:
            query = """
                SELECT id, quote_id, company, project, scope, currency, created_by,
                       subtotal_sale, total_cost, profit, global_gp, items_count,
                       has_diagram, created_at, updated_at
                FROM projects
                WHERE lower(quote_id) LIKE ? OR lower(company) LIKE ? OR lower(project) LIKE ? OR lower(created_by) LIKE ?
                ORDER BY updated_at DESC
                LIMIT 100
            """
            pat = f"%{q}%"
            rows = conn.execute(query, (pat, pat, pat, pat)).fetchall()
        else:
            query = """
                SELECT id, quote_id, company, project, scope, currency, created_by,
                       subtotal_sale, total_cost, profit, global_gp, items_count,
                       has_diagram, created_at, updated_at
                FROM projects
                ORDER BY updated_at DESC
                LIMIT 100
            """
            rows = conn.execute(query).fetchall()

    return [dict(r) for r in rows]


def get_project(project_id: str) -> Optional[Dict[str, Any]]:
    """Obtiene un proyecto completo por su ID."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return None
    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{safe_pid}.json")
        try:
            raw = blob.download_as_text(encoding="utf-8")
            data = json.loads(raw)
            if "payload" not in data or not isinstance(data["payload"], dict):
                data["payload"] = {}
            return data
        except GCSNotFound:
            return None
        except Exception as exc:
            logger.warning("No se pudo descargar proyecto GCS %s: %s", safe_pid, exc)
            return None

    init_db()
    with _open_db() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (safe_pid,)).fetchone()
        if not row:
            return None
        data = dict(row)
        try:
            data["payload"] = json.loads(data["payload_json"])
        except Exception:
            data["payload"] = {}
        data.pop("payload_json", None)
        return data


def delete_project(project_id: str) -> bool:
    """Elimina un proyecto por su ID."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return False
    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{safe_pid}.json")
        try:
            if not blob.exists():
                return False
            blob.delete()
            return True
        except Exception as exc:
            logger.warning("No se pudo eliminar proyecto GCS %s: %s", safe_pid, exc)
            return False

    init_db()
    with _open_db() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (safe_pid,))
        conn.commit()
        return cur.rowcount > 0


# ===========================================================================
# Base de Conocimientos y Base Vectorial / SKUs de Fabricantes y Proveedores
# ===========================================================================

def init_knowledge_store() -> None:
    """
    Inicializa las tablas de catálogo maestro de SKUs y cotizaciones históricas
    de mayoristas (Syscom, Anixter, Luger, Panduit, CommScope, Charofil).
    """
    init_db()
    with _open_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS catalog_skus (
                part_number TEXT PRIMARY KEY,
                brand TEXT NOT NULL,
                category TEXT,
                description TEXT NOT NULL,
                unit TEXT DEFAULT 'pza',
                cost_usd REAL DEFAULT 0.0,
                cost_type TEXT DEFAULT 'Material',
                standard TEXT,
                source TEXT DEFAULT 'Catálogo Oficial MTnet',
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_catalog_brand ON catalog_skus(brand)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_catalog_category ON catalog_skus(category)")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS knowledge_quotes (
                id TEXT PRIMARY KEY,
                supplier_name TEXT NOT NULL,
                filename TEXT NOT NULL,
                items_count INTEGER DEFAULT 0,
                items_json TEXT NOT NULL,
                uploaded_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_quotes_supplier ON knowledge_quotes(supplier_name)")
        conn.commit()

        # Sembrar el catálogo oficial si la tabla está vacía
        cnt = conn.execute("SELECT COUNT(*) as c FROM catalog_skus").fetchone()["c"]
        if cnt == 0:
            from scs_engine import DEFAULT_SCS_CATALOG
            now_iso = datetime.now().isoformat()
            for it in DEFAULT_SCS_CATALOG:
                p_num = str(it.get("part_number", "")).strip()
                if not p_num:
                    continue
                conn.execute(
                    """
                    INSERT OR REPLACE INTO catalog_skus (
                        part_number, brand, category, description, unit, cost_usd, cost_type, standard, source, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p_num,
                        str(it.get("brand") or "Panduit"),
                        str(it.get("category") or "Material"),
                        str(it.get("description") or ""),
                        str(it.get("unit") or "pza"),
                        float(it.get("cost_usd") or 0.0),
                        str(it.get("cost_type") or "Material"),
                        str(it.get("standard") or "ANSI/TIA-568.2-D"),
                        "Catálogo Maestro SCS MTnet",
                        now_iso,
                    ),
                )
            conn.commit()


def save_knowledge_quote(supplier_name: str, filename: str, items: List[Dict[str, Any]]) -> str:
    """
    Persiste una cotización de proveedor en la base de conocimientos y actualiza
    los costos y descripciones en la base de SKUs.
    """
    init_knowledge_store()
    quote_id = f"KQUOTE-{uuid.uuid4().hex[:8].upper()}"
    now_iso = datetime.now().isoformat()
    clean_items = [it for it in items if str(it.get("part_number") or it.get("sku") or "").strip()]

    with _open_db() as conn:
        conn.execute(
            """
            INSERT INTO knowledge_quotes (id, supplier_name, filename, items_count, items_json, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (quote_id, supplier_name, filename, len(clean_items), json.dumps(clean_items, ensure_ascii=False), now_iso),
        )

        # Actualizar / enriquecer el catálogo de SKUs con las cotizaciones recibidas
        for it in clean_items:
            sku = str(it.get("part_number") or it.get("sku") or "").strip()
            desc = str(it.get("description") or "").strip()
            cost = float(it.get("unit_cost") or it.get("unit_price") or it.get("cost_usd") or 0.0)
            brand = str(it.get("vendor") or it.get("brand") or supplier_name or "General").strip()

            if sku and cost > 0:
                conn.execute(
                    """
                    INSERT INTO catalog_skus (part_number, brand, category, description, unit, cost_usd, cost_type, standard, source, updated_at)
                    VALUES (?, ?, 'Cotizado Proveedor', ?, 'pza', ?, 'Material', 'ANSI/TIA', ?, ?)
                    ON CONFLICT(part_number) DO UPDATE SET
                        cost_usd = excluded.cost_usd,
                        description = CASE WHEN length(excluded.description) > length(catalog_skus.description) THEN excluded.description ELSE catalog_skus.description END,
                        source = excluded.source,
                        updated_at = excluded.updated_at
                    """,
                    (sku, brand, desc or sku, cost, f"Cotización {supplier_name} ({filename})", now_iso),
                )
        conn.commit()

    return quote_id


def list_knowledge_skus(search: str = "") -> List[Dict[str, Any]]:
    """Consulta la base de conocimientos de SKUs de cableado con búsqueda rápida."""
    init_knowledge_store()
    with _open_db() as conn:
        if search:
            pat = f"%{search.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM catalog_skus
                WHERE part_number LIKE ? OR description LIKE ? OR brand LIKE ?
                ORDER BY brand ASC, part_number ASC
                """,
                (pat, pat, pat),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM catalog_skus ORDER BY brand ASC, part_number ASC").fetchall()
    return [dict(r) for r in rows]

