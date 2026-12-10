"""
Base de Datos Vectorial Semántica (vector_store.py) para MTnet Engineering Suite.

Almacena embeddings y chunks de conocimiento técnico (fichas técnicas verificadas,
mejores prácticas de Dell Info Hub, normativas TIA/DORI/Anti-EOL y PDFs oficiales)
en SQLite (`knowledge_vectors`) con persistencia en Google Cloud Storage (`knowledge/vector_store.json`).

Soporta:
- Embeddings de Gemini API (`gemini-embedding-001` / `text-embedding-004`) cuando hay clave API.
- Respaldo determinista local (`local_hash_256`) basado en n-gramas + tokens normalizados cuando
  el entorno corre sin clave o sin red, garantizando similitud coseno consistente.
- Indexación automática cada vez que se verifica/actualiza una ficha técnica o se sube un PDF/guía.
"""

from __future__ import annotations

import datetime
import hashlib
import io
import json
import math
import os
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

from db import GCSNotFound, _get_gcs_bucket, _open_db, _use_gcs, init_db


GCS_VECTOR_STORE_BLOB = "knowledge/vector_store.json"
_GCS_VEC_LOCK = threading.Lock()
_GCS_VEC_HYDRATED = False
LOCAL_EMBED_DIM = 256


# ---------------------------------------------------------------------------
# Configuración Gemini Embeddings (reutilizando helper seguro de ai_diagrams)
# ---------------------------------------------------------------------------
def _get_gemini_embed_cfg() -> Tuple[str, str]:
    try:
        from ai_diagrams import _cfg, get_api_key
        return get_api_key(), _cfg("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    except Exception:
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
        return key, os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")


def _local_hash_embedding(text: str, dim: int = LOCAL_EMBED_DIM) -> List[float]:
    """Embedding determinista multi-escala (palabras + trigramas) para respaldo sin API."""
    clean = re.sub(r"[^a-z0-9áéíóúñ]+", " ", str(text or "").lower()).strip()
    vec = np.zeros(dim, dtype=np.float32)
    if not clean:
        return vec.tolist()
    tokens = clean.split()
    for tok in tokens:
        if len(tok) < 2:
            continue
        h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest()[:8], 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[idx] += sign * (1.8 if len(tok) >= 5 else 1.2)
        if len(tok) >= 4:
            padded = f"^{tok}$"
            for i in range(len(padded) - 2):
                tri = padded[i:i + 3]
                ht = int(hashlib.md5(tri.encode("utf-8")).hexdigest()[:8], 16)
                vec[ht % dim] += (0.55 if ((ht >> 8) & 1) == 0 else -0.55)
    norm = float(np.linalg.norm(vec))
    if norm > 1e-9:
        vec /= norm
    return [round(float(x), 6) for x in vec]


def _embed_with_gemini(
    texts: List[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
    timeout: int = 30,
) -> Optional[Tuple[List[List[float]], str]]:
    api_key, preferred_model = _get_gemini_embed_cfg()
    if not api_key or requests is None or not texts:
        return None

    candidate_models = [preferred_model]
    if preferred_model != "text-embedding-004":
        candidate_models.append("text-embedding-004")

    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    for mdl in candidate_models:
        all_vecs: List[List[float]] = []
        failed = False
        for start in range(0, len(texts), 32):
            batch = texts[start:start + 32]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:batchEmbedContents"
            body = {
                "requests": [
                    {
                        "model": f"models/{mdl}",
                        "content": {"parts": [{"text": str(t)[:8000]}]},
                        "taskType": task_type,
                    }
                    for t in batch
                ]
            }
            try:
                resp = requests.post(url, headers=headers, json=body, timeout=(8, timeout))
                if resp.status_code != 200:
                    failed = True
                    break
                data = resp.json()
                embs = data.get("embeddings") or []
                if len(embs) != len(batch):
                    failed = True
                    break
                for e in embs:
                    vals = e.get("values") or []
                    if not vals:
                        failed = True
                        break
                    arr = np.asarray(vals, dtype=np.float32)
                    n = float(np.linalg.norm(arr))
                    if n > 1e-9:
                        arr /= n
                    all_vecs.append([round(float(x), 6) for x in arr])
                if failed:
                    break
            except Exception:
                failed = True
                break
        if not failed and len(all_vecs) == len(texts):
            return all_vecs, mdl
    return None


def _embed_texts(
    texts: List[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> Tuple[List[List[float]], str]:
    res = _embed_with_gemini(texts, task_type=task_type)
    if res is not None:
        return res
    return [_local_hash_embedding(t) for t in texts], f"local_hash_{LOCAL_EMBED_DIM}"


# ---------------------------------------------------------------------------
# Tabla SQLite + Sincronización GCS
# ---------------------------------------------------------------------------
def _sync_vectors_from_gcs() -> None:
    global _GCS_VEC_HYDRATED
    if _GCS_VEC_HYDRATED or not _use_gcs():
        return
    with _GCS_VEC_LOCK:
        if _GCS_VEC_HYDRATED:
            return
        try:
            bucket = _get_gcs_bucket()
            if bucket is None:
                _GCS_VEC_HYDRATED = True
                return
            blob = bucket.blob(GCS_VECTOR_STORE_BLOB)
            raw_bytes = blob.download_as_bytes()
            payload = json.loads(raw_bytes.decode("utf-8"))
            rows = payload.get("vectors") if isinstance(payload, dict) else (payload if isinstance(payload, list) else [])
            if isinstance(rows, list) and rows:
                with _open_db() as conn:
                    for r in rows:
                        if not isinstance(r, dict) or not r.get("id") or not r.get("content"):
                            continue
                        emb_raw = r.get("embedding_json")
                        if not emb_raw and r.get("embedding"):
                            emb_raw = json.dumps(r["embedding"])
                        meta_raw = r.get("metadata_json")
                        if not meta_raw:
                            meta_raw = json.dumps(r.get("metadata") or {}, ensure_ascii=False)
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO knowledge_vectors (
                                id, domain, source, section, doc_url, content,
                                content_hash, embedding_json, embedding_model, metadata_json, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                str(r["id"]).strip(),
                                str(r.get("domain") or "general").strip().lower(),
                                str(r.get("source") or "").strip(),
                                str(r.get("section") or "").strip(),
                                str(r.get("doc_url") or "").strip(),
                                str(r["content"]).strip(),
                                str(r.get("content_hash") or "").strip(),
                                str(emb_raw or "[]"),
                                str(r.get("embedding_model") or f"local_hash_{LOCAL_EMBED_DIM}"),
                                str(meta_raw or "{}"),
                                str(r.get("updated_at") or "").strip(),
                            ),
                        )
                    conn.commit()
        except GCSNotFound:
            pass
        except Exception:
            pass
        _GCS_VEC_HYDRATED = True


def _persist_vectors_to_gcs() -> None:
    if not _use_gcs():
        return
    with _GCS_VEC_LOCK:
        try:
            bucket = _get_gcs_bucket()
            if bucket is None:
                return
            with _open_db() as conn:
                rows = conn.execute(
                    "SELECT id, domain, source, section, doc_url, content, content_hash, "
                    "embedding_json, embedding_model, metadata_json, updated_at "
                    "FROM knowledge_vectors ORDER BY domain, id"
                ).fetchall()
            records = [dict(r) for r in rows]
            payload = {
                "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "count": len(records),
                "vectors": records,
            }
            blob = bucket.blob(GCS_VECTOR_STORE_BLOB)
            blob.upload_from_string(
                json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                content_type="application/json",
            )
        except Exception:
            pass


def init_vector_store() -> None:
    """Inicializa la tabla `knowledge_vectors` en SQLite y la hidrata desde GCS si aplica."""
    init_db()
    with _open_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS knowledge_vectors (
                id TEXT PRIMARY KEY,
                domain TEXT NOT NULL,
                source TEXT,
                section TEXT,
                doc_url TEXT,
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                embedding_json TEXT NOT NULL,
                embedding_model TEXT,
                metadata_json TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_kv_domain ON knowledge_vectors(domain)")
        conn.commit()
    _sync_vectors_from_gcs()


def _content_sha1(text: str) -> str:
    return hashlib.sha1(str(text or "").encode("utf-8")).hexdigest()


def upsert_knowledge_chunks(
    chunks: List[Dict[str, Any]],
    persist_gcs: bool = True,
) -> Dict[str, Any]:
    """
    Inserta o actualiza chunks en la base vectorial recalculando embeddings solo si
    el contenido cambió o si se dispone de un modelo superior (ej. Gemini vs local).
    """
    init_vector_store()
    if not chunks:
        return {"indexed": 0, "skipped": 0, "embedding_model": "none"}

    ids = [str(c.get("id") or "").strip() for c in chunks if str(c.get("id") or "").strip() and str(c.get("content") or "").strip()]
    if not ids:
        return {"indexed": 0, "skipped": 0, "embedding_model": "none"}

    existing: Dict[str, Dict[str, Any]] = {}
    with _open_db() as conn:
        placeholders = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"SELECT id, content_hash, embedding_model FROM knowledge_vectors WHERE id IN ({placeholders})",
            tuple(ids),
        ).fetchall()
        for r in rows:
            existing[str(r["id"])] = dict(r)

    api_key, _ = _get_gemini_embed_cfg()
    to_embed: List[Dict[str, Any]] = []
    skipped = 0
    for c in chunks:
        cid = str(c.get("id") or "").strip()
        content = str(c.get("content") or "").strip()
        if not cid or not content:
            continue
        domain = str(c.get("domain") or "general").strip().lower()
        source = str(c.get("source") or "").strip()
        section = str(c.get("section") or "").strip()
        embed_text = f"[{domain.upper()}] {source} - {section}: {content}".strip()
        chash = _content_sha1(embed_text + "|" + str(c.get("doc_url") or ""))
        prev = existing.get(cid)
        if prev and prev.get("content_hash") == chash:
            # Si antes se guardó local y ahora ya hay Gemini key, lo actualizamos; de otro modo se omite
            prev_mdl = str(prev.get("embedding_model") or "")
            if not (api_key and prev_mdl.startswith("local_hash")):
                skipped += 1
                continue
        to_embed.append({
            "id": cid,
            "domain": domain,
            "source": source,
            "section": section,
            "doc_url": str(c.get("doc_url") or "").strip(),
            "content": content,
            "embed_text": embed_text,
            "content_hash": chash,
            "metadata": c.get("metadata") or {},
        })

    if not to_embed:
        return {"indexed": 0, "skipped": skipped, "embedding_model": "cached"}

    vectors, emb_model = _embed_texts([x["embed_text"] for x in to_embed], task_type="RETRIEVAL_DOCUMENT")
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with _open_db() as conn:
        for item, vec in zip(to_embed, vectors):
            conn.execute(
                """
                INSERT OR REPLACE INTO knowledge_vectors (
                    id, domain, source, section, doc_url, content,
                    content_hash, embedding_json, embedding_model, metadata_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["id"],
                    item["domain"],
                    item["source"],
                    item["section"],
                    item["doc_url"],
                    item["content"],
                    item["content_hash"],
                    json.dumps(vec),
                    emb_model,
                    json.dumps(item["metadata"], ensure_ascii=False),
                    now_iso,
                ),
            )
        conn.commit()

    if persist_gcs:
        _persist_vectors_to_gcs()
    return {"indexed": len(to_embed), "skipped": skipped, "embedding_model": emb_model}


def index_verified_datasheet(
    domain: str,
    record: Dict[str, Any],
    persist_gcs: bool = True,
) -> Dict[str, Any]:
    """Convierte una ficha técnica verificada y sus mejores prácticas en chunks vectoriales."""
    dom = str(domain or "").strip().lower()
    sku = str(record.get("sku") or "").strip()
    if not dom or not sku:
        return {"indexed": 0, "skipped": 0}
    brand = str(record.get("brand") or "").strip()
    cat = str(record.get("category") or "").strip()
    status = str(record.get("lifecycle_status") or "active").strip().lower()
    repl = str(record.get("replacement_sku") or "").strip()
    specs = record.get("specs") or {}
    doc_url = str(record.get("source_url") or "").strip()
    ih_url = str(record.get("infohub_url") or specs.get("infohub_url") or "").strip()
    sku_slug = re.sub(r"[^a-z0-9]+", "-", sku.lower()).strip("-")

    chunks: List[Dict[str, Any]] = []
    if dom == "dell":
        summary = str(specs.get("official_summary") or "").strip()
        gen = str(specs.get("generation") or "").strip()
        watts = specs.get("power_watts") or ""
        rack_u = specs.get("rack_u") or ""
        spec_txt = (
            f"Equipo Dell {sku} ({cat}, generación {gen}, estado vigencia={status}"
            + (f", reemplazo={repl}" if repl else "")
            + f", consumo aprox={watts}W, {rack_u}U): {summary}"
        )
        chunks.append({
            "id": f"ds-dell-{sku_slug}-spec",
            "domain": "dell",
            "source": f"Ficha Oficial Dell {sku}",
            "section": f"{cat} ({gen or 'Vigente'})",
            "doc_url": doc_url or ih_url,
            "content": spec_txt,
            "metadata": {"sku": sku, "lifecycle_status": status, "infohub_url": ih_url, "type": "datasheet"},
        })
        bp_list = specs.get("best_practices") if isinstance(specs.get("best_practices"), list) else []
        if bp_list:
            chunks.append({
                "id": f"ds-dell-{sku_slug}-infohub",
                "domain": "dell",
                "source": f"Dell Technologies Info Hub — {sku}",
                "section": "Mejores Prácticas de Diseño Info Hub",
                "doc_url": ih_url or doc_url,
                "content": f"Mejores prácticas arquitectónicas para {sku}: " + " | ".join(str(b) for b in bp_list),
                "metadata": {"sku": sku, "lifecycle_status": status, "infohub_url": ih_url, "type": "infohub_best_practice"},
            })
    elif dom == "scs":
        desc = str(specs.get("official_description") or "").strip()
        std = str(specs.get("standard") or "ANSI/TIA-568.2-D").strip()
        od = specs.get("cable_od_mm")
        od_str = f", diámetro exterior={od} mm" if od else ""
        chunks.append({
            "id": f"ds-scs-{sku_slug}-spec",
            "domain": "scs",
            "source": f"Ficha Técnica {brand} {sku}",
            "section": f"{cat} ({std})",
            "doc_url": doc_url,
            "content": f"SKU {sku} ({brand}, {cat}, norma {std}, estado={status}{od_str}"
                       + (f", reemplazo={repl}" if repl else "")
                       + f"): {desc}",
            "metadata": {"sku": sku, "brand": brand, "lifecycle_status": status, "type": "datasheet"},
        })
    elif dom == "cctv":
        desc = str(specs.get("description") or "").strip()
        mp = specs.get("resolution_mp") or ""
        hfov_min = specs.get("hfov_min_deg") or ""
        hfov_max = specs.get("hfov_max_deg") or ""
        poe = specs.get("poe_watts") or ""
        ir = specs.get("ir_range_m") or ""
        chunks.append({
            "id": f"ds-cctv-{sku_slug}-spec",
            "domain": "cctv",
            "source": f"Ficha Técnica CCTV {brand} {sku}",
            "section": f"Óptica & PoE ({mp}MP)",
            "doc_url": doc_url,
            "content": f"Cámara {brand} {sku} (estado={status}, {mp} MP, HFOV {hfov_min}-{hfov_max}°, IR {ir} m, PoE {poe} W): {desc}",
            "metadata": {"sku": sku, "brand": brand, "lifecycle_status": status, "type": "datasheet"},
        })

    return upsert_knowledge_chunks(chunks, persist_gcs=persist_gcs)


def index_uploaded_document(
    domain: str,
    filename: str,
    content_bytes: bytes,
    doc_url: str = "",
    issuer: str = "",
    edition: str = "",
    trust_status: str = "candidato",
) -> Dict[str, Any]:
    """
    Extrae texto de un PDF/TXT/MD/HTML y lo indexa en BD vectorial con huella SHA-256
    para deduplicar aunque se suba el mismo archivo con distinto nombre.
    """
    dom = str(domain or "dell").strip().lower()
    fname = str(filename or "documento.pdf").strip()
    file_sha256 = hashlib.sha256(content_bytes or b"").hexdigest()

    # Deduplicación por huella exacta de archivo dentro del mismo dominio
    init_vector_store()
    with _open_db() as conn:
        existing_rows = conn.execute(
            "SELECT id, source, metadata_json FROM knowledge_vectors WHERE domain = ?",
            (dom,),
        ).fetchall()
    for er in existing_rows:
        try:
            meta_e = json.loads(er["metadata_json"] or "{}")
            if meta_e.get("file_sha256") == file_sha256:
                return {
                    "indexed": 0,
                    "skipped": 1,
                    "deduplicated": True,
                    "duplicate_of": er["source"],
                    "file_sha256": file_sha256,
                    "filename": fname,
                    "chunks_created": 0,
                    "chars_extracted": 0,
                    "embedding_model": "dedup",
                }
        except Exception:
            pass

    lower = fname.lower()
    text = ""
    if lower.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(content_bytes))
        pages = []
        for idx, page in enumerate(reader.pages[:120], start=1):
            pt = (page.extract_text() or "").strip()
            if pt:
                pages.append(f"[Pág. {idx}] {pt}")
        text = "\n\n".join(pages)
    else:
        raw = content_bytes.decode("utf-8", errors="ignore")
        if lower.endswith((".html", ".htm")):
            raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
            raw = re.sub(r"<[^>]+>", " ", raw)
        text = re.sub(r"\s+", " ", raw).strip()

    if not text:
        raise ValueError(f"No se pudo extraer texto legible de '{fname}'.")

    # Partir en chunks con traslape (~900 caracteres, traslape 150) y clave derivada del SHA-256 del documento
    norm_text = re.sub(r"\s+", " ", text).strip()
    step = 750
    max_len = 900
    doc_hash_short = file_sha256[:12]
    uploaded_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    chunks: List[Dict[str, Any]] = []
    pos = 0
    part = 1
    while pos < len(norm_text) and part <= 80:
        piece = norm_text[pos:pos + max_len].strip()
        if len(piece) >= 40:
            chunks.append({
                "id": f"doc-{dom}-{doc_hash_short}-p{part:03d}",
                "domain": dom,
                "source": fname,
                "section": f"Sección {part}",
                "doc_url": doc_url,
                "content": piece,
                "metadata": {
                    "type": "uploaded_doc",
                    "filename": fname,
                    "chunk_index": part,
                    "file_sha256": file_sha256,
                    "issuer": str(issuer or "Usuario / Fabricante").strip(),
                    "edition": str(edition or "").strip(),
                    "trust_status": trust_status if trust_status in ("oficial", "candidato") else "candidato",
                    "uploaded_at": uploaded_at,
                },
            })
        pos += step
        part += 1

    res = upsert_knowledge_chunks(chunks, persist_gcs=True)
    res["filename"] = fname
    res["file_sha256"] = file_sha256
    res["deduplicated"] = False
    res["chunks_created"] = len(chunks)
    res["chars_extracted"] = len(norm_text)
    return res


def ensure_baseline_chunks(domain: str, baseline_chunks: List[Dict[str, str]]) -> None:
    """Indexa los chunks normativos base del dominio si faltan en `knowledge_vectors`."""
    init_vector_store()
    formatted = [
        {
            "id": f"norm-{domain.lower()}-{c.get('id')}",
            "domain": domain.lower(),
            "source": c.get("source") or "",
            "section": c.get("section") or "",
            "doc_url": c.get("doc_url") or "",
            "content": c.get("content") or "",
            "metadata": {"type": "normative_rag"},
        }
        for c in (baseline_chunks or [])
        if c.get("id") and c.get("content")
    ]
    if formatted:
        upsert_knowledge_chunks(formatted, persist_gcs=False)


def vector_search(
    domain: str,
    query: str,
    top_k: int = 5,
    baseline_chunks: Optional[List[Dict[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """
    Búsqueda semántica coseno sobre `knowledge_vectors` filtrada por dominio.
    Combina similitud vectorial real con refuerzo léxico para SKUs/acrónimos exactos.
    """
    dom = str(domain or "dell").strip().lower()
    if baseline_chunks:
        ensure_baseline_chunks(dom, baseline_chunks)
    else:
        init_vector_store()

    with _open_db() as conn:
        rows = conn.execute(
            "SELECT id, domain, source, section, doc_url, content, embedding_json, embedding_model, metadata_json, updated_at "
            "FROM knowledge_vectors WHERE domain = ?",
            (dom,),
        ).fetchall()

    if not rows:
        return []

    q_vecs, q_model = _embed_texts([query], task_type="RETRIEVAL_QUERY")
    q_vec = np.asarray(q_vecs[0], dtype=np.float32)
    q_local = np.asarray(_local_hash_embedding(query), dtype=np.float32)
    q_tokens = [t for t in re.split(r"[^a-z0-9áéíóúñ]+", str(query or "").lower()) if len(t) > 2]

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for r in rows:
        d = dict(r)
        try:
            vec_list = json.loads(d.get("embedding_json") or "[]")
            c_vec = np.asarray(vec_list, dtype=np.float32)
        except Exception:
            c_vec = np.zeros(LOCAL_EMBED_DIM, dtype=np.float32)

        chunk_model = str(d.get("embedding_model") or "")
        # Comparar vectores únicamente cuando comparten modelo y dimensión; si difieren, usar respaldo local explícito
        if chunk_model == q_model and len(c_vec) == len(q_vec) and len(c_vec) > 0:
            cos_sim = float(np.dot(q_vec, c_vec))
            confidence = "high_semantic" if not q_model.startswith("local_hash") else "low_local_hash"
        else:
            c_local = np.asarray(_local_hash_embedding(f"{d['source']} {d['section']} {d['content']}"), dtype=np.float32)
            cos_sim = float(np.dot(q_local, c_local))
            confidence = "low_local_hash"

        hay = f"{d.get('source', '')} {d.get('section', '')} {d.get('content', '')}".lower()
        lex_hits = sum(1 for t in q_tokens if t in hay)
        lex_boost = min(0.25, 0.04 * lex_hits)
        score = round(cos_sim + lex_boost, 4)

        try:
            meta = json.loads(d.get("metadata_json") or "{}")
        except Exception:
            meta = {}

        scored.append((
            score,
            {
                "id": d["id"],
                "domain": d["domain"],
                "source": d["source"],
                "section": d["section"],
                "doc_url": d.get("doc_url") or "",
                "content": d["content"],
                "score": score,
                "embedding_model": chunk_model or q_model,
                "search_confidence": confidence,
                "trust_status": meta.get("trust_status") or ("oficial" if meta.get("type") == "normative_rag" else "candidato"),
                "metadata": meta,
            },
        ))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:max(1, top_k)]]


def get_vector_store_stats(domain: Optional[str] = None) -> Dict[str, Any]:
    """Devuelve conteo de vectores indexados por dominio y origen."""
    init_vector_store()
    with _open_db() as conn:
        if domain:
            rows = conn.execute(
                "SELECT domain, embedding_model, metadata_json FROM knowledge_vectors WHERE domain = ?",
                (domain.strip().lower(),),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT domain, embedding_model, metadata_json FROM knowledge_vectors"
            ).fetchall()

    by_domain: Dict[str, int] = {}
    by_type: Dict[str, int] = {}
    models: set[str] = set()
    for r in rows:
        dom = str(r["domain"] or "general")
        by_domain[dom] = by_domain.get(dom, 0) + 1
        if r["embedding_model"]:
            models.add(str(r["embedding_model"]))
        try:
            tp = str(json.loads(r["metadata_json"] or "{}").get("type") or "other")
        except Exception:
            tp = "other"
        by_type[tp] = by_type.get(tp, 0) + 1

    return {
        "status": "ok",
        "total_vectors": len(rows),
        "by_domain": by_domain,
        "by_type": by_type,
        "embedding_models": sorted(models),
        "gcs_persisted": _use_gcs(),
        "gcs_blob": GCS_VECTOR_STORE_BLOB if _use_gcs() else None,
    }
