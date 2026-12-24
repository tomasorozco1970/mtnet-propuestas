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
from typing import Any, Dict, List, Optional, Tuple
import hashlib

try:
    from google.cloud import storage as gcs_storage
    from google.api_core.exceptions import NotFound as GCSNotFound, PreconditionFailed as GCSPreconditionFailed
except ImportError:
    gcs_storage = None
    GCSNotFound = Exception
    GCSPreconditionFailed = Exception

logger = logging.getLogger("mtnet.db")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
DB_PATH = os.path.join(PROJECT_ROOT, "projects.db")
GCS_PROJECTS_PREFIX = "projects/"
GCS_HISTORY_PREFIX = "projects_history/"
GCS_CUSTOM_SKUS_BLOB = "knowledge/custom_skus.json"


class ProjectPermissionError(PermissionError):
    """Error cuando un usuario no tiene permiso sobre un proyecto."""


class ProjectConflictError(Exception):
    """Error 409 cuando dos ediciones intentan sobrescribir la misma revisión."""

    def __init__(self, message: str, conflict: Dict[str, Any]):
        super().__init__(message)
        self.message = message
        self.conflict = conflict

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
        existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(projects)").fetchall()}
        migrations = [
            ("owner_email", "TEXT DEFAULT ''"),
            ("updated_by", "TEXT DEFAULT ''"),
            ("visibility", "TEXT DEFAULT 'private'"),
            ("shared_with_json", "TEXT DEFAULT '[]'"),
            ("revision", "INTEGER DEFAULT 1"),
            ("snapshot_hash", "TEXT DEFAULT ''"),
            ("alias", "TEXT DEFAULT ''"),
        ]
        for col, ddl in migrations:
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE projects ADD COLUMN {col} {ddl}")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS project_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                snapshot_hash TEXT NOT NULL,
                actor_email TEXT DEFAULT '',
                summary_json TEXT DEFAULT '{}',
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_proj_rev_pid ON project_revisions(project_id, revision DESC)")
        conn.commit()


def compute_proposal_snapshot_hash(payload: Dict[str, Any]) -> str:
    """Calcula huella determinista SHA-256 del contenido técnico/financiero congelado."""
    canonical = {
        "metadata": payload.get("metadata") or {},
        "currency_control": {
            "dof_rate": (payload.get("currency_control") or {}).get("dof_rate"),
            "dof_published_date": (payload.get("currency_control") or {}).get("dof_published_date"),
            "projected_months": (payload.get("currency_control") or {}).get("projected_months"),
            "is_official_dof": (payload.get("currency_control") or {}).get("is_official_dof"),
        },
        "gp_config": payload.get("gp_config") or {},
        "items": payload.get("items") or [],
        "travel": payload.get("travel") or {},
        "annexes": payload.get("annexes") or {},
    }
    raw = json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _normalize_shared_list(raw_shared: Any) -> List[str]:
    if not isinstance(raw_shared, list):
        return []
    out: List[str] = []
    seen = set()
    for item in raw_shared:
        em = str(item or "").strip().lower()
        if "@" in em and em not in seen:
            seen.add(em)
            out.append(em)
    return out


def can_access_project(record: Dict[str, Any], actor: Optional[Dict[str, Any]], action: str = "read") -> bool:
    if not actor:
        return False
    email = str(actor.get("email") or "").strip().lower()
    role = str(actor.get("role") or ("admin" if actor.get("is_admin") else "editor")).strip().lower()
    if role == "admin" or actor.get("is_admin"):
        return True
    owner = str(record.get("owner_email") or "").strip().lower()
    shared = _normalize_shared_list(record.get("shared_with") or [])
    vis = str(record.get("visibility") or "private").strip().lower()
    if action == "delete":
        return bool(owner and owner == email and role != "viewer")
    if action == "share":
        return bool(owner and owner == email)
    if action == "write":
        if role == "viewer":
            return False
        return (owner == email and bool(owner)) or (email in shared) or (vis == "team")
    return (owner == email and bool(owner)) or (email in shared) or (vis == "team")


def _extract_project_fields(
    payload: Dict[str, Any],
    project_id: Optional[str],
    actor: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    meta = payload.get("metadata") or {}
    quote_id = str(meta.get("quote_id") or "PROP-" + uuid.uuid4().hex[:6].upper()).strip()
    company = str(meta.get("company") or "Cliente sin nombre").strip()
    project_title = str(meta.get("project") or "Proyecto sin título").strip()
    alias_present = ("alias" in payload) or ("alias" in meta)
    alias_val = str(
        (payload.get("alias") if "alias" in payload else meta.get("alias", "")) or ""
    ).strip()[:200]
    scope = str(meta.get("scope") or "Solo suministro").strip()
    currency = str(meta.get("currency") or "USD").strip()
    actor_email = str((actor or {}).get("email") or "").strip().lower()
    actor_name = str((actor or {}).get("name") or actor_email or "Usuario MTnet").strip()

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
        "alias": alias_val,
        "alias_present": alias_present,
        "scope": scope,
        "currency": currency,
        "actor_email": actor_email,
        "actor_name": actor_name,
        "created_by": actor_name,
        "items_count": items_count,
        "has_diagram": has_diagram,
        "subtotal_sale": subtotal_sale,
        "total_cost": total_cost,
        "profit": profit,
        "global_gp": global_gp,
        "snapshot_hash": compute_proposal_snapshot_hash(payload),
    }


def _build_conflict_info(
    current_record: Dict[str, Any],
    fields: Dict[str, Any],
    expected_revision: Optional[int],
) -> Dict[str, Any]:
    prev_rev = int(current_record.get("revision") or 1)
    prev_sub = float(current_record.get("subtotal_sale") or 0.0)
    prev_cnt = int(current_record.get("items_count") or 0)
    return {
        "project_id": current_record.get("id") or fields["target_id"],
        "expected_revision": expected_revision,
        "current_revision": prev_rev,
        "current_updated_by": current_record.get("updated_by") or current_record.get("created_by") or "",
        "current_updated_at": current_record.get("updated_at") or "",
        "current_items_count": prev_cnt,
        "incoming_items_count": fields["items_count"],
        "current_subtotal_sale": round(prev_sub, 2),
        "incoming_subtotal_sale": round(fields["subtotal_sale"], 2),
        "subtotal_delta": round(fields["subtotal_sale"] - prev_sub, 2),
        "current_generation": current_record.get("generation"),
    }


def save_project(
    payload: Dict[str, Any],
    project_id: Optional[str] = None,
    actor: Optional[Dict[str, Any]] = None,
    expected_revision: Optional[int] = None,
    expected_generation: Optional[int] = None,
    force_overwrite: bool = False,
) -> Dict[str, Any]:
    """
    Guarda o actualiza un proyecto con control de permisos, revisión e historial
    (GCS con if_generation_match en Cloud Run o SQLite en local).
    """
    if actor and str(actor.get("role") or "") == "viewer":
        raise ProjectPermissionError("Tu rol (solo consulta) no permite guardar ni modificar proyectos.")

    fields = _extract_project_fields(payload, project_id, actor=actor)
    target_id = fields["target_id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{target_id}.json")
        created_at = now_iso
        existing_record: Optional[Dict[str, Any]] = None
        current_gen: Optional[int] = 0
        if blob.exists():
            blob.reload()
            current_gen = getattr(blob, "generation", None)
            try:
                existing_record = json.loads(blob.download_as_text(encoding="utf-8"))
                created_at = str(existing_record.get("created_at") or (blob.metadata or {}).get("created_at") or now_iso)
            except Exception:
                existing_record = None

        if existing_record is not None:
            if actor and not can_access_project(existing_record, actor, action="write"):
                raise ProjectPermissionError("No tienes permiso para modificar este proyecto.")
            cur_rev = int(existing_record.get("revision") or 1)
            if expected_revision is not None and int(expected_revision) != cur_rev and not force_overwrite:
                raise ProjectConflictError(
                    f"Conflicto de edición: el proyecto fue actualizado a la revisión v{cur_rev} por {existing_record.get('updated_by') or 'otro usuario'}.",
                    _build_conflict_info({**existing_record, "generation": current_gen}, fields, expected_revision),
                )
            next_rev = cur_rev + 1
            owner_email = str(existing_record.get("owner_email") or fields["actor_email"]).strip().lower()
            created_by = str(existing_record.get("created_by") or fields["created_by"])
            visibility = str(existing_record.get("visibility") or "private")
            shared_with = _normalize_shared_list(existing_record.get("shared_with") or [])
            alias_val = fields["alias"] if fields["alias_present"] else str(existing_record.get("alias") or "").strip()[:200]
        else:
            next_rev = 1
            owner_email = fields["actor_email"]
            created_by = fields["created_by"]
            visibility = str(payload.get("visibility") or "private")
            if visibility not in ("private", "shared", "team"):
                visibility = "private"
            shared_with = _normalize_shared_list(payload.get("shared_with") or [])
            alias_val = fields["alias"]

        updated_by = fields["actor_email"] or fields["actor_name"]
        payload_with_rev = {
            **payload,
            "alias": alias_val,
            "project_uid": target_id,
            "project_version": next_rev,
            "revision": next_rev,
            "snapshot_hash": fields["snapshot_hash"],
        }
        record = {
            "id": target_id,
            "quote_id": fields["quote_id"],
            "company": fields["company"],
            "project": fields["project"],
            "alias": alias_val,
            "scope": fields["scope"],
            "currency": fields["currency"],
            "created_by": created_by,
            "owner_email": owner_email,
            "updated_by": updated_by,
            "visibility": visibility,
            "shared_with": shared_with,
            "revision": next_rev,
            "snapshot_hash": fields["snapshot_hash"],
            "subtotal_sale": fields["subtotal_sale"],
            "total_cost": fields["total_cost"],
            "profit": fields["profit"],
            "global_gp": fields["global_gp"],
            "items_count": fields["items_count"],
            "has_diagram": fields["has_diagram"],
            "created_at": created_at,
            "updated_at": now_iso,
            "payload": payload_with_rev,
        }
        blob.metadata = {
            "id": target_id,
            "quote_id": fields["quote_id"][:100],
            "company": fields["company"][:200],
            "project": fields["project"][:240],
            "alias": alias_val[:200],
            "scope": fields["scope"][:120],
            "currency": fields["currency"][:16],
            "created_by": created_by[:100],
            "owner_email": owner_email[:120],
            "updated_by": updated_by[:120],
            "visibility": visibility[:20],
            "shared_with": ",".join(shared_with)[:400],
            "revision": str(next_rev),
            "snapshot_hash": fields["snapshot_hash"][:64],
            "subtotal_sale": str(fields["subtotal_sale"]),
            "total_cost": str(fields["total_cost"]),
            "profit": str(fields["profit"]),
            "global_gp": str(fields["global_gp"]),
            "items_count": str(fields["items_count"]),
            "has_diagram": str(fields["has_diagram"]),
            "created_at": created_at,
            "updated_at": now_iso,
        }
        precond = current_gen if (expected_generation is None or force_overwrite) else int(expected_generation)
        try:
            blob.upload_from_string(
                json.dumps(record, ensure_ascii=False),
                content_type="application/json; charset=utf-8",
                if_generation_match=precond,
            )
        except GCSPreconditionFailed:
            blob.reload()
            latest = json.loads(blob.download_as_text(encoding="utf-8"))
            latest["generation"] = getattr(blob, "generation", None)
            raise ProjectConflictError(
                f"Conflicto concurrente en Cloud Storage (revisión actual v{latest.get('revision', 1)}).",
                _build_conflict_info(latest, fields, expected_revision),
            )
        blob.reload()
        new_gen = getattr(blob, "generation", None)
        try:
            rev_blob = bucket.blob(f"{GCS_HISTORY_PREFIX}{target_id}/rev_{next_rev:04d}.json")
            rev_blob.upload_from_string(
                json.dumps({
                    "project_id": target_id,
                    "revision": next_rev,
                    "snapshot_hash": fields["snapshot_hash"],
                    "actor_email": updated_by,
                    "summary": {
                        "quote_id": fields["quote_id"],
                        "subtotal_sale": fields["subtotal_sale"],
                        "global_gp": fields["global_gp"],
                        "items_count": fields["items_count"],
                    },
                    "created_at": now_iso,
                    "payload": payload_with_rev,
                }, ensure_ascii=False),
                content_type="application/json; charset=utf-8",
            )
        except Exception as exc:
            logger.warning("No se pudo guardar historial GCS %s rev %s: %s", target_id, next_rev, exc)

        return {
            "status": "ok",
            "storage": "gcs",
            "id": target_id,
            "quote_id": fields["quote_id"],
            "company": fields["company"],
            "project": fields["project"],
            "alias": alias_val,
            "owner_email": owner_email,
            "updated_by": updated_by,
            "revision": next_rev,
            "generation": new_gen,
            "snapshot_hash": fields["snapshot_hash"],
            "updated_at": now_iso,
        }

    init_db()
    with _open_db() as conn:
        existing = conn.execute("SELECT * FROM projects WHERE id = ?", (target_id,)).fetchone()
        if existing:
            ex_dict = dict(existing)
            try:
                ex_dict["shared_with"] = json.loads(ex_dict.get("shared_with_json") or "[]")
            except Exception:
                ex_dict["shared_with"] = []
            if actor and not can_access_project(ex_dict, actor, action="write"):
                raise ProjectPermissionError("No tienes permiso para modificar este proyecto.")
            cur_rev = int(ex_dict.get("revision") or 1)
            if expected_revision is not None and int(expected_revision) != cur_rev and not force_overwrite:
                raise ProjectConflictError(
                    f"Conflicto de edición: otro usuario guardó la revisión v{cur_rev} ({ex_dict.get('updated_by') or ex_dict.get('created_by') or ''}).",
                    _build_conflict_info(ex_dict, fields, expected_revision),
                )
            next_rev = cur_rev + 1
            created_at = ex_dict["created_at"]
            owner_email = str(ex_dict.get("owner_email") or fields["actor_email"]).strip().lower()
            created_by = str(ex_dict.get("created_by") or fields["created_by"])
            visibility = str(ex_dict.get("visibility") or "private")
            shared_with = _normalize_shared_list(ex_dict.get("shared_with") or [])
            alias_val = fields["alias"] if fields["alias_present"] else str(ex_dict.get("alias") or "").strip()[:200]
            updated_by = fields["actor_email"] or fields["actor_name"]
            payload_with_rev = {
                **payload,
                "alias": alias_val,
                "project_uid": target_id,
                "project_version": next_rev,
                "revision": next_rev,
                "snapshot_hash": fields["snapshot_hash"],
            }
            conn.execute(
                """
                UPDATE projects
                SET quote_id = ?, company = ?, project = ?, alias = ?, scope = ?, currency = ?,
                    created_by = ?, owner_email = ?, updated_by = ?, visibility = ?,
                    shared_with_json = ?, revision = ?, snapshot_hash = ?,
                    subtotal_sale = ?, total_cost = ?, profit = ?,
                    global_gp = ?, items_count = ?, has_diagram = ?, payload_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    fields["quote_id"], fields["company"], fields["project"], alias_val, fields["scope"], fields["currency"],
                    created_by, owner_email, updated_by, visibility,
                    json.dumps(shared_with, ensure_ascii=False), next_rev, fields["snapshot_hash"],
                    fields["subtotal_sale"], fields["total_cost"], fields["profit"],
                    fields["global_gp"], fields["items_count"], fields["has_diagram"],
                    json.dumps(payload_with_rev, ensure_ascii=False), now_iso, target_id,
                ),
            )
        else:
            next_rev = 1
            created_at = now_iso
            owner_email = fields["actor_email"]
            created_by = fields["created_by"]
            updated_by = fields["actor_email"] or fields["actor_name"]
            visibility = str(payload.get("visibility") or "private")
            if visibility not in ("private", "shared", "team"):
                visibility = "private"
            shared_with = _normalize_shared_list(payload.get("shared_with") or [])
            alias_val = fields["alias"]
            payload_with_rev = {
                **payload,
                "alias": alias_val,
                "project_uid": target_id,
                "project_version": 1,
                "revision": 1,
                "snapshot_hash": fields["snapshot_hash"],
            }
            conn.execute(
                """
                INSERT INTO projects (
                    id, quote_id, company, project, alias, scope, currency, created_by,
                    owner_email, updated_by, visibility, shared_with_json, revision, snapshot_hash,
                    subtotal_sale, total_cost, profit, global_gp, items_count,
                    has_diagram, payload_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    target_id, fields["quote_id"], fields["company"], fields["project"], alias_val, fields["scope"], fields["currency"],
                    created_by, owner_email, updated_by, visibility, json.dumps(shared_with, ensure_ascii=False),
                    next_rev, fields["snapshot_hash"], fields["subtotal_sale"], fields["total_cost"], fields["profit"],
                    fields["global_gp"], fields["items_count"], fields["has_diagram"],
                    json.dumps(payload_with_rev, ensure_ascii=False), created_at, now_iso,
                ),
            )

        conn.execute(
            """
            INSERT INTO project_revisions (
                project_id, revision, snapshot_hash, actor_email, summary_json, payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                target_id,
                next_rev,
                fields["snapshot_hash"],
                updated_by,
                json.dumps({
                    "quote_id": fields["quote_id"],
                    "subtotal_sale": fields["subtotal_sale"],
                    "global_gp": fields["global_gp"],
                    "items_count": fields["items_count"],
                }, ensure_ascii=False),
                json.dumps(payload_with_rev, ensure_ascii=False),
                now_iso,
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
        "alias": alias_val,
        "owner_email": owner_email,
        "updated_by": updated_by,
        "revision": next_rev,
        "generation": None,
        "snapshot_hash": fields["snapshot_hash"],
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

        def _i(k: str, default: int = 0) -> int:
            try:
                return int(float(meta.get(k) or default))
            except (TypeError, ValueError):
                return default

        shared_raw = [s.strip().lower() for s in str(meta.get("shared_with") or "").split(",") if s.strip()]
        return {
            "id": meta.get("id") or fallback_id,
            "quote_id": meta.get("quote_id") or "",
            "company": meta.get("company") or "",
            "project": meta.get("project") or "",
            "alias": str(meta.get("alias") or ""),
            "scope": meta.get("scope") or "",
            "currency": meta.get("currency") or "USD",
            "created_by": meta.get("created_by") or "",
            "owner_email": str(meta.get("owner_email") or "").strip().lower(),
            "updated_by": str(meta.get("updated_by") or ""),
            "visibility": str(meta.get("visibility") or "private"),
            "shared_with": shared_raw,
            "revision": _i("revision", 1),
            "snapshot_hash": str(meta.get("snapshot_hash") or ""),
            "generation": getattr(blob, "generation", None),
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
            "alias": str(data.get("alias") or ""),
            "scope": data.get("scope") or "",
            "currency": data.get("currency") or "USD",
            "created_by": data.get("created_by") or "",
            "owner_email": str(data.get("owner_email") or "").strip().lower(),
            "updated_by": str(data.get("updated_by") or ""),
            "visibility": str(data.get("visibility") or "private"),
            "shared_with": _normalize_shared_list(data.get("shared_with") or []),
            "revision": int(data.get("revision") or 1),
            "snapshot_hash": str(data.get("snapshot_hash") or ""),
            "generation": getattr(blob, "generation", None),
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


def list_projects(search: str = "", actor: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Lista los proyectos visibles para el usuario autorizado con filtro de búsqueda opcional."""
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
            if actor is not None and not can_access_project(summary, actor, action="read"):
                continue
            if q:
                hay = " ".join([
                    str(summary.get("quote_id") or ""),
                    str(summary.get("company") or ""),
                    str(summary.get("project") or ""),
                    str(summary.get("alias") or ""),
                    str(summary.get("created_by") or ""),
                    str(summary.get("owner_email") or ""),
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
                SELECT id, quote_id, company, project, COALESCE(alias, '') AS alias, scope, currency, created_by,
                       owner_email, updated_by, visibility, shared_with_json, revision, snapshot_hash,
                       subtotal_sale, total_cost, profit, global_gp, items_count,
                       has_diagram, created_at, updated_at
                FROM projects
                WHERE lower(quote_id) LIKE ? OR lower(company) LIKE ? OR lower(project) LIKE ? OR lower(COALESCE(alias, '')) LIKE ? OR lower(created_by) LIKE ? OR lower(owner_email) LIKE ?
                ORDER BY updated_at DESC
                LIMIT 200
            """
            pat = f"%{q}%"
            rows = conn.execute(query, (pat, pat, pat, pat, pat, pat)).fetchall()
        else:
            query = """
                SELECT id, quote_id, company, project, COALESCE(alias, '') AS alias, scope, currency, created_by,
                       owner_email, updated_by, visibility, shared_with_json, revision, snapshot_hash,
                       subtotal_sale, total_cost, profit, global_gp, items_count,
                       has_diagram, created_at, updated_at
                FROM projects
                ORDER BY updated_at DESC
                LIMIT 200
            """
            rows = conn.execute(query).fetchall()

    out: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        try:
            d["shared_with"] = _normalize_shared_list(json.loads(d.pop("shared_with_json", "[]") or "[]"))
        except Exception:
            d["shared_with"] = []
        d["revision"] = int(d.get("revision") or 1)
        if actor is not None and not can_access_project(d, actor, action="read"):
            continue
        out.append(d)
    return out[:100]


def get_project(project_id: str, actor: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Obtiene un proyecto completo por su ID validando permisos de lectura."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return None
    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{safe_pid}.json")
        try:
            blob.reload()
            raw = blob.download_as_text(encoding="utf-8")
            data = json.loads(raw)
            if "payload" not in data or not isinstance(data["payload"], dict):
                data["payload"] = {}
            data["shared_with"] = _normalize_shared_list(data.get("shared_with") or [])
            data["revision"] = int(data.get("revision") or 1)
            data["generation"] = getattr(blob, "generation", None)
            if actor is not None and not can_access_project(data, actor, action="read"):
                raise ProjectPermissionError("No tienes permiso para ver este proyecto.")
            alias_resolved = str(data.get("alias") or data["payload"].get("alias") or "").strip()[:200]
            data["alias"] = alias_resolved
            data["payload"]["alias"] = alias_resolved
            return data
        except ProjectPermissionError:
            raise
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
            data["shared_with"] = _normalize_shared_list(json.loads(data.pop("shared_with_json", "[]") or "[]"))
        except Exception:
            data["shared_with"] = []
        data["revision"] = int(data.get("revision") or 1)
        if actor is not None and not can_access_project(data, actor, action="read"):
            raise ProjectPermissionError("No tienes permiso para ver este proyecto.")
        try:
            data["payload"] = json.loads(data["payload_json"])
        except Exception:
            data["payload"] = {}
        data.pop("payload_json", None)
        alias_resolved = str(data.get("alias") or data["payload"].get("alias") or "").strip()[:200]
        data["alias"] = alias_resolved
        if isinstance(data["payload"], dict):
            data["payload"]["alias"] = alias_resolved
        return data


def delete_project(project_id: str, actor: Optional[Dict[str, Any]] = None) -> bool:
    """Elimina un proyecto por su ID validando propietario o administrador."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return False
    existing = get_project(safe_pid, actor=None)
    if not existing:
        return False
    if actor is not None and not can_access_project(existing, actor, action="delete"):
        raise ProjectPermissionError("Solo el propietario del proyecto o un administrador puede eliminarlo.")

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


def list_project_revisions(project_id: str, actor: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Lista el historial de revisiones de un proyecto."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return []
    proj = get_project(safe_pid, actor=actor)
    if not proj:
        return []
    if _use_gcs():
        bucket = _get_gcs_bucket()
        out: List[Dict[str, Any]] = []
        for blob in bucket.list_blobs(prefix=f"{GCS_HISTORY_PREFIX}{safe_pid}/"):
            if not blob.name.endswith(".json"):
                continue
            try:
                d = json.loads(blob.download_as_text(encoding="utf-8"))
                out.append({
                    "revision": int(d.get("revision") or 1),
                    "snapshot_hash": d.get("snapshot_hash") or "",
                    "actor_email": d.get("actor_email") or "",
                    "summary": d.get("summary") or {},
                    "created_at": d.get("created_at") or "",
                })
            except Exception:
                continue
        out.sort(key=lambda r: r["revision"], reverse=True)
        return out[:30]

    init_db()
    with _open_db() as conn:
        rows = conn.execute(
            """
            SELECT revision, snapshot_hash, actor_email, summary_json, created_at
            FROM project_revisions
            WHERE project_id = ?
            ORDER BY revision DESC
            LIMIT 30
            """,
            (safe_pid,),
        ).fetchall()
    out = []
    for r in rows:
        try:
            summ = json.loads(r["summary_json"] or "{}")
        except Exception:
            summ = {}
        out.append({
            "revision": int(r["revision"]),
            "snapshot_hash": r["snapshot_hash"],
            "actor_email": r["actor_email"],
            "summary": summ,
            "created_at": r["created_at"],
        })
    return out


def get_project_revision(project_id: str, revision: int, actor: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Recupera el snapshot exacto de una revisión histórica."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return None
    proj = get_project(safe_pid, actor=actor)
    if not proj:
        return None
    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_HISTORY_PREFIX}{safe_pid}/rev_{int(revision):04d}.json")
        try:
            return json.loads(blob.download_as_text(encoding="utf-8"))
        except Exception:
            return None
    init_db()
    with _open_db() as conn:
        row = conn.execute(
            "SELECT * FROM project_revisions WHERE project_id = ? AND revision = ?",
            (safe_pid, int(revision)),
        ).fetchone()
    if not row:
        return None
    return {
        "project_id": safe_pid,
        "revision": int(row["revision"]),
        "snapshot_hash": row["snapshot_hash"],
        "actor_email": row["actor_email"],
        "created_at": row["created_at"],
        "payload": json.loads(row["payload_json"]),
    }


def update_project_permissions(
    project_id: str,
    actor: Optional[Dict[str, Any]],
    shared_with: Optional[List[str]] = None,
    visibility: Optional[str] = None,
    owner_email: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Actualiza permisos/colaboradores de un proyecto (solo propietario o administrador)."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return None
    existing = get_project(safe_pid, actor=None)
    if not existing:
        return None
    if actor is not None and not can_access_project(existing, actor, action="share"):
        raise ProjectPermissionError("Solo el propietario o administrador puede modificar permisos de este proyecto.")

    new_shared = _normalize_shared_list(shared_with if shared_with is not None else existing.get("shared_with") or [])
    new_vis = str(visibility if visibility is not None else (existing.get("visibility") or "private")).strip().lower()
    if new_vis not in ("private", "shared", "team"):
        new_vis = "private"
    new_owner = str(owner_email if (owner_email and actor and actor.get("is_admin")) else (existing.get("owner_email") or "")).strip().lower()
    now_iso = datetime.now(timezone.utc).isoformat()

    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{safe_pid}.json")
        blob.reload()
        rec = json.loads(blob.download_as_text(encoding="utf-8"))
        rec["shared_with"] = new_shared
        rec["visibility"] = new_vis
        rec["owner_email"] = new_owner
        rec["updated_at"] = now_iso
        meta = dict(blob.metadata or {})
        meta["shared_with"] = ",".join(new_shared)[:400]
        meta["visibility"] = new_vis
        meta["owner_email"] = new_owner[:120]
        meta["updated_at"] = now_iso
        blob.metadata = meta
        blob.upload_from_string(json.dumps(rec, ensure_ascii=False), content_type="application/json; charset=utf-8")
        return {"id": safe_pid, "owner_email": new_owner, "shared_with": new_shared, "visibility": new_vis}


def rename_project(
    project_id: str,
    actor: Optional[Dict[str, Any]],
    alias: Optional[str] = None,
    project: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Actualiza el alias / referencia coloquial (y opcionalmente el título) de un proyecto guardado sin alterar su folio ni partidas."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return None
    existing = get_project(safe_pid, actor=None)
    if not existing:
        return None
    if actor is not None and not can_access_project(existing, actor, action="write"):
        raise ProjectPermissionError("No tienes permiso para renombrar este proyecto.")

    new_alias = str(alias if alias is not None else (existing.get("alias") or "")).strip()[:200]
    new_project = str(
        project if (project is not None and str(project).strip()) else (existing.get("project") or "")
    ).strip()[:240]
    updated_by = str(
        (actor or {}).get("email") or (actor or {}).get("name") or existing.get("updated_by") or ""
    ).strip()[:120]
    now_iso = datetime.now(timezone.utc).isoformat()

    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{safe_pid}.json")
        blob.reload()
        rec = json.loads(blob.download_as_text(encoding="utf-8"))
        rec["alias"] = new_alias
        rec["project"] = new_project
        rec["updated_by"] = updated_by
        rec["updated_at"] = now_iso
        if isinstance(rec.get("payload"), dict):
            rec["payload"]["alias"] = new_alias
            if project is not None and new_project:
                rec["payload"].setdefault("metadata", {})["project"] = new_project
        meta = dict(blob.metadata or {})
        meta["alias"] = new_alias[:200]
        meta["project"] = new_project[:240]
        meta["updated_by"] = updated_by[:120]
        meta["updated_at"] = now_iso
        blob.metadata = meta
        blob.upload_from_string(json.dumps(rec, ensure_ascii=False), content_type="application/json; charset=utf-8")
        return {
            "status": "ok",
            "id": safe_pid,
            "quote_id": str(rec.get("quote_id") or ""),
            "alias": new_alias,
            "project": new_project,
            "updated_at": now_iso,
        }

    payload_obj = dict(existing.get("payload") or {})
    payload_obj["alias"] = new_alias
    if project is not None and new_project:
        meta_obj = dict(payload_obj.get("metadata") or {})
        meta_obj["project"] = new_project
        payload_obj["metadata"] = meta_obj

    init_db()
    with _open_db() as conn:
        conn.execute(
            """
            UPDATE projects
            SET alias = ?, project = ?, updated_by = ?, payload_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_alias, new_project, updated_by, json.dumps(payload_obj, ensure_ascii=False), now_iso, safe_pid),
        )
        conn.commit()
    return {
        "status": "ok",
        "id": safe_pid,
        "quote_id": str(existing.get("quote_id") or ""),
        "alias": new_alias,
        "project": new_project,
        "updated_at": now_iso,
    }

    init_db()
    with _open_db() as conn:
        conn.execute(
            "UPDATE projects SET owner_email = ?, visibility = ?, shared_with_json = ?, updated_at = ? WHERE id = ?",
            (new_owner, new_vis, json.dumps(new_shared, ensure_ascii=False), now_iso, safe_pid),
        )
        conn.commit()
    return {"id": safe_pid, "owner_email": new_owner, "shared_with": new_shared, "visibility": new_vis}


def rename_project(
    project_id: str,
    actor: Optional[Dict[str, Any]],
    alias: Optional[str] = None,
    project: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Actualiza el alias / referencia coloquial (y opcionalmente el título) de un proyecto guardado sin alterar su folio ni partidas."""
    safe_pid = _safe_id(project_id)
    if not safe_pid:
        return None
    existing = get_project(safe_pid, actor=None)
    if not existing:
        return None
    if actor is not None and not can_access_project(existing, actor, action="write"):
        raise ProjectPermissionError("No tienes permiso para renombrar este proyecto.")

    new_alias = str(alias if alias is not None else (existing.get("alias") or "")).strip()[:200]
    new_project = str(
        project if (project is not None and str(project).strip()) else (existing.get("project") or "")
    ).strip()[:240]
    updated_by = str(
        (actor or {}).get("email") or (actor or {}).get("name") or existing.get("updated_by") or ""
    ).strip()[:120]
    now_iso = datetime.now(timezone.utc).isoformat()

    if _use_gcs():
        bucket = _get_gcs_bucket()
        blob = bucket.blob(f"{GCS_PROJECTS_PREFIX}{safe_pid}.json")
        blob.reload()
        rec = json.loads(blob.download_as_text(encoding="utf-8"))
        rec["alias"] = new_alias
        rec["project"] = new_project
        rec["updated_by"] = updated_by
        rec["updated_at"] = now_iso
        if isinstance(rec.get("payload"), dict):
            rec["payload"]["alias"] = new_alias
            if project is not None and new_project:
                rec["payload"].setdefault("metadata", {})["project"] = new_project
        meta = dict(blob.metadata or {})
        meta["alias"] = new_alias[:200]
        meta["project"] = new_project[:240]
        meta["updated_by"] = updated_by[:120]
        meta["updated_at"] = now_iso
        blob.metadata = meta
        blob.upload_from_string(json.dumps(rec, ensure_ascii=False), content_type="application/json; charset=utf-8")
        return {
            "status": "ok",
            "id": safe_pid,
            "quote_id": str(rec.get("quote_id") or ""),
            "alias": new_alias,
            "project": new_project,
            "updated_at": now_iso,
        }

    payload_obj = dict(existing.get("payload") or {})
    payload_obj["alias"] = new_alias
    if project is not None and new_project:
        meta_obj = dict(payload_obj.get("metadata") or {})
        meta_obj["project"] = new_project
        payload_obj["metadata"] = meta_obj

    init_db()
    with _open_db() as conn:
        conn.execute(
            """
            UPDATE projects
            SET alias = ?, project = ?, updated_by = ?, payload_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_alias, new_project, updated_by, json.dumps(payload_obj, ensure_ascii=False), now_iso, safe_pid),
        )
        conn.commit()
    return {
        "status": "ok",
        "id": safe_pid,
        "quote_id": str(existing.get("quote_id") or ""),
        "alias": new_alias,
        "project": new_project,
        "updated_at": now_iso,
    }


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

