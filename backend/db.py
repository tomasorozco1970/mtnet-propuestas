"""
Módulo de Persistencia y Base de Datos de Proyectos — MTnet Proposal Studio (db.py)
Almacena proyectos completos de cotización en SQLite para consulta, edición y recuperación.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
DB_PATH = os.path.join(PROJECT_ROOT, "projects.db")


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Crea la tabla de proyectos e índices si no existen."""
    with _get_connection() as conn:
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


def save_project(payload: Dict[str, Any], project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Guarda o actualiza un proyecto en la base de datos.
    Si se proporciona project_id o si ya existe un proyecto con el mismo quote_id, se actualiza.
    """
    init_db()
    meta = payload.get("metadata", {})
    quote_id = str(meta.get("quote_id") or "PROP-" + uuid.uuid4().hex[:6].upper()).strip()
    company = str(meta.get("company") or "Cliente sin nombre").strip()
    project_title = str(meta.get("project") or "Proyecto sin título").strip()
    scope = str(meta.get("scope") or "Suministro e implementación").strip()
    currency = str(meta.get("currency") or "USD").strip()
    created_by = str(meta.get("created_by") or "Tomas Orozco").strip()

    items = payload.get("items") or []
    items_count = len([it for it in items if float(it.get("qty") or 0) > 0])

    annexes = payload.get("annexes") or {}
    has_diagram = 1 if bool(annexes.get("architecture_image")) else 0

    # Cálculos rápidos de resumen si están disponibles
    subtotal_sale = float(payload.get("_summary", {}).get("subtotal_sale", 0.0))
    total_cost = float(payload.get("_summary", {}).get("total_cost", 0.0))
    profit = float(payload.get("_summary", {}).get("profit", 0.0))
    global_gp = float(payload.get("_summary", {}).get("global_gp", 0.0))

    now_iso = datetime.now().isoformat()

    with _get_connection() as conn:
        existing = None
        if project_id:
            existing = conn.execute("SELECT id, created_at FROM projects WHERE id = ?", (project_id,)).fetchone()
        elif quote_id:
            existing = conn.execute("SELECT id, created_at FROM projects WHERE quote_id = ?", (quote_id,)).fetchone()

        if existing:
            target_id = existing["id"]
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
                    quote_id, company, project_title, scope, currency, created_by,
                    subtotal_sale, total_cost, profit, global_gp, items_count, has_diagram,
                    json.dumps(payload, ensure_ascii=False), now_iso, target_id
                ),
            )
        else:
            target_id = project_id or uuid.uuid4().hex[:12]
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
                    target_id, quote_id, company, project_title, scope, currency, created_by,
                    subtotal_sale, total_cost, profit, global_gp, items_count,
                    has_diagram, json.dumps(payload, ensure_ascii=False), created_at, now_iso
                ),
            )
        conn.commit()

    return {
        "status": "ok",
        "id": target_id,
        "quote_id": quote_id,
        "company": company,
        "project": project_title,
        "updated_at": now_iso,
    }


def list_projects(search: str = "") -> List[Dict[str, Any]]:
    """Lista todos los proyectos guardados con filtro de búsqueda opcional."""
    init_db()
    search = (search or "").strip()
    with _get_connection() as conn:
        if search:
            query = """
                SELECT id, quote_id, company, project, scope, currency, created_by,
                       subtotal_sale, total_cost, profit, global_gp, items_count,
                       has_diagram, created_at, updated_at
                FROM projects
                WHERE quote_id LIKE ? OR company LIKE ? OR project LIKE ? OR created_by LIKE ?
                ORDER BY updated_at DESC
                LIMIT 100
            """
            pat = f"%{search}%"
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
    init_db()
    with _get_connection() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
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
    init_db()
    with _get_connection() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        conn.commit()
        return cur.rowcount > 0
