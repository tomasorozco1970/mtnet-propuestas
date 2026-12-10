"""
Generación de diagramas de arquitectura con IA (Gemini) — ai_diagrams.py

Flujo (cada proyecto es distinto; nada está fijo en el código):
  1. Lee la cotización (partidas), el anexo técnico y la descripción de la pestaña de Anexos.
  2. Gemini (texto + Búsqueda de Google) investiga en internet los equipos reales y cómo se conecta
     la arquitectura descrita (clúster, direct attach, fabric de GPUs, HA, respaldo, etc.) y devuelve
     una especificación estructurada: componentes, capas y conexiones (con número y color de cables).
  3. Gemini Imagen/"Nano Banana" genera la imagen del diagrama a partir de esa especificación.
  4. Gemini revisa la imagen contra el proyecto y, si hay errores materiales, la corrige una vez.

El trabajo corre en un hilo y expone progreso real (por etapas) para que la interfaz lo muestre.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

from PIL import Image

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
ENV_PATH = os.path.join(PROJECT_ROOT, ".env")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

STYLE_REF_FILES = {
    # En modo hyperrealistic no se adjunta tablero/infografía plana para lograr render 3D fotorrealista de estudio
    "hyperrealistic": [],
    "conceptual": [os.path.join(ASSETS_DIR, "style_refs", "conceptual.png")],
    "technical": [os.path.join(ASSETS_DIR, "style_refs", "technical.png")],
}

CABLE_PALETTE = {
    "azul": "#1D4ED8",
    "morado": "#8B5CF6",
    "verde": "#059669",
    "rojo": "#DC2626",
    "naranja": "#EA580C",
    "gris": "#64748B",
    "cian": "#0891B2",
}

VALID_MODES = ("hyperrealistic", "conceptual", "technical")


class AIDiagramError(Exception):
    """Error controlado del pipeline de IA (con código para la interfaz)."""

    def __init__(self, message: str, code: str = "AI_ERROR"):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
def _read_env_file() -> Dict[str, str]:
    values: Dict[str, str] = {}
    try:
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def _cfg(name: str, default: str = "") -> str:
    """Variable de entorno o valor en .env (se relee cada vez: no hace falta reiniciar el servidor)."""
    return os.environ.get(name) or _read_env_file().get(name) or default


def get_api_key() -> str:
    return _cfg("GEMINI_API_KEY") or _cfg("GOOGLE_API_KEY")


def text_model() -> str:
    return _cfg("GEMINI_TEXT_MODEL", "gemini-3.8-flash")


def architect_model() -> str:
    """Modelo para decisiones arquitectónicas y auditoría crítica (respalda con GEMINI_TEXT_MODEL para cuidar tokens)."""
    return _cfg("GEMINI_ARCHITECT_MODEL") or text_model()


def image_models() -> List[str]:
    raw = _cfg(
        "GEMINI_IMAGE_MODEL",
        "gemini-nano-banana-3,gemini-nano-banana-2.1,gemini-3-pro-image,gemini-3.1-flash-lite-image",
    )
    return [m.strip() for m in raw.split(",") if m.strip()]


def verify_enabled() -> bool:
    return _cfg("GEMINI_VERIFY", "1").strip() not in ("0", "false", "no")


def ai_status() -> Dict[str, Any]:
    return {
        "configured": bool(get_api_key()) and requests is not None,
        "has_key": bool(get_api_key()),
        "text_model": text_model(),
        "image_models": image_models(),
        "verify": verify_enabled(),
    }


# ---------------------------------------------------------------------------
# Llamadas HTTP a Gemini
# ---------------------------------------------------------------------------
def _redact(msg: str) -> str:
    key = get_api_key()
    return msg.replace(key, "***") if key else msg


def _post(model: str, body: Dict[str, Any], timeout: int, retries: int = 2) -> Dict[str, Any]:
    if requests is None:
        raise AIDiagramError("Falta la librería 'requests' (pip install requests).", "NO_REQUESTS")
    key = get_api_key()
    if not key:
        raise AIDiagramError("No hay API key de Gemini configurada.", "NO_API_KEY")
    url = f"{API_ROOT}/{model}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    last_err = ""
    for attempt in range(retries + 1):
        try:
            resp = requests.post(url, headers=headers, json=body, timeout=(15, timeout))
        except requests.exceptions.RequestException as exc:
            last_err = _redact(str(exc))
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise AIDiagramError(f"No se pudo conectar con Gemini: {last_err}", "NETWORK")
        if resp.status_code == 200:
            return resp.json()
        try:
            detail = resp.json().get("error", {}).get("message", resp.text[:300])
        except Exception:
            detail = resp.text[:300]
        last_err = _redact(f"HTTP {resp.status_code}: {detail}")
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
            time.sleep(3 * (attempt + 1))
            continue
        code = {400: "BAD_REQUEST", 401: "BAD_KEY", 403: "FORBIDDEN", 404: "MODEL_NOT_FOUND", 429: "QUOTA"}.get(
            resp.status_code, "API_ERROR"
        )
        raise AIDiagramError(f"Gemini ({model}) respondió {last_err}", code)
    raise AIDiagramError(last_err or "Error desconocido de Gemini", "API_ERROR")


def _text_of(data: Dict[str, Any]) -> str:
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return ""
    return "".join(p.get("text", "") for p in parts if isinstance(p, dict))


def _grounding_sources(data: Dict[str, Any]) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    try:
        chunks = data["candidates"][0].get("groundingMetadata", {}).get("groundingChunks", [])
    except (KeyError, IndexError, TypeError):
        return out
    seen = set()
    for ch in chunks:
        web = ch.get("web") or {}
        uri = web.get("uri")
        if uri and uri not in seen:
            seen.add(uri)
            out.append({"title": web.get("title", uri), "uri": uri, "url": uri})
    return out[:12]


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    try:
        return json.loads(t)
    except Exception:
        pass
    start = t.find("{")
    if start == -1:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(t[start:])
        return obj if isinstance(obj, dict) else None
    except Exception:
        end = t.rfind("}")
        if end > start:
            try:
                return json.loads(t[start : end + 1])
            except Exception:
                return None
    return None


# ---------------------------------------------------------------------------
# 1. Resumen del proyecto (cotización + anexo + descripción)
# ---------------------------------------------------------------------------
def build_project_brief(payload: Dict[str, Any]) -> Dict[str, Any]:
    meta = payload.get("metadata", {}) or {}
    ann = payload.get("annexes", {}) or {}
    wd = ann.get("word_details", {}) or {}
    xl = ann.get("excel_notes", {}) or {}
    pp = ann.get("pptx_details", {}) or {}

    items: List[Dict[str, Any]] = []
    for it in payload.get("items", []) or []:
        try:
            qty = float(it.get("qty") or 0)
        except (TypeError, ValueError):
            qty = 0
        if qty <= 0:
            continue  # partida inactiva en la cotización
        items.append(
            {
                "codigo": str(it.get("code", "")),
                "marca": str(it.get("vendor", "")),
                "numero_parte": str(it.get("part_number", "")),
                "descripcion": str(it.get("description", ""))[:600],
                "cantidad": qty if qty != int(qty) else int(qty),
                "unidad": str(it.get("unit", "")),
                "tipo_costo": str(it.get("cost_type", "")),
            }
        )

    def clean(v: Any) -> str:
        return str(v or "").strip()

    texts = {
        "descripcion_para_el_diagrama": clean(ann.get("diagram_description")),
        "dictado_contexto_proyecto": clean(meta.get("context_dictation") or ann.get("user_prompt") or wd.get("bundle_narrative") or pp.get("bundle_narrative")),
        "resumen_ejecutivo": clean(wd.get("resumen_ejecutivo")),
        "alcance_tecnico": clean(wd.get("alcance_tecnico")),
        "antecedentes": clean(wd.get("antecedentes")),
        "justificacion": clean(wd.get("justificacion_tecnica") or wd.get("justificacion")),
        "subtitulo": clean(wd.get("subtitle")),
        "entregables": clean(wd.get("entregables")),
        "supuestos_tecnicos": clean(xl.get("technical_assumptions")),
        "situacion_actual": "\n".join(pp.get("current_situation", []) or []),
        "solucion_propuesta": "\n".join(pp.get("proposed_solution", []) or []),
    }
    texts = {k: v for k, v in texts.items() if v}

    brief = {
        "cliente": clean(meta.get("company")),
        "proyecto": clean(meta.get("project")),
        "folio": clean(meta.get("quote_id")),
        "alcance_comercial": clean(meta.get("scope")),
        "partidas": items,
        "textos": texts,
    }
    if not items and not texts:
        raise AIDiagramError(
            "No hay partidas con cantidad mayor a 0 ni anexo/descripción. Captura la cotización o describe "
            "la arquitectura en el Selector de Salida para poder generar el diagrama.",
            "EMPTY_PROJECT",
        )
    return brief


def _brief_to_text(brief: Dict[str, Any]) -> str:
    lines = [
        f"CLIENTE: {brief['cliente'] or '(no indicado)'}",
        f"PROYECTO: {brief['proyecto'] or '(no indicado)'}",
        f"FOLIO: {brief['folio'] or '(no indicado)'}",
        f"ALCANCE COMERCIAL: {brief['alcance_comercial'] or '(no indicado)'}",
        "",
        "PARTIDAS DE LA COTIZACIÓN (solo equipos/servicios con cantidad > 0):",
    ]
    if brief["partidas"]:
        for p in brief["partidas"]:
            lines.append(
                f"- [{p['codigo']}] {p['cantidad']} {p['unidad']} · marca: {p['marca'] or 's/m'} · "
                f"parte: {p['numero_parte'] or 's/n'} · tipo: {p['tipo_costo'] or 's/t'} · {p['descripcion']}"
            )
    else:
        lines.append("(sin partidas; guíate por el anexo/descripción)")
    lines.append("")
    labels = {
        "descripcion_para_el_diagrama": "DESCRIPCIÓN DE LA ARQUITECTURA Y CONEXIONES (escrita por el preventa — PRIORIDAD MÁXIMA)",
        "dictado_contexto_proyecto": "CONTEXTO Y NARRATIVA DEL PROYECTO (dictado / escrito por el usuario)",
        "resumen_ejecutivo": "RESUMEN EJECUTIVO DE LA PROPUESTA",
        "alcance_tecnico": "ALCANCE TÉCNICO / ANEXO TÉCNICO",
        "antecedentes": "ANTECEDENTES",
        "justificacion": "JUSTIFICACIÓN TECNOLÓGICA",
        "subtitulo": "SUBTÍTULO",
        "entregables": "ENTREGABLES",
        "supuestos_tecnicos": "SUPUESTOS TÉCNICOS",
        "situacion_actual": "SITUACIÓN ACTUAL",
        "solucion_propuesta": "SOLUCIÓN PROPUESTA",
    }
    for k, v in brief["textos"].items():
        lines.append(f"## {labels.get(k, k.upper())}\n{v[:6000]}\n")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 2. Investigación y especificación de topología
# ---------------------------------------------------------------------------
RESEARCH_SYSTEM = """Eres un arquitecto de soluciones de TI senior de preventa (redes, servidores, almacenamiento, \
cómputo de usuario final, IA/GPU, virtualización, ciberseguridad). Recibes la cotización y el anexo técnico / \
descripción de UN proyecto y debes definir la arquitectura física y lógica que se dibujará en un diagrama.

REGLAS
1. La fuente de verdad es SOLO el proyecto recibido (partidas + anexo + descripción). Usa exactamente las marcas y \
modelos que aparecen (o resuélvelos por el número de parte). NUNCA asumas ni inventes una marca: si un equipo no trae \
marca/modelo, descríbelo en genérico (p. ej. "Switch 48 puertos 10 GbE") y deja brand/model vacíos.
2. No agregues equipos que no estén en la cotización/anexo. Solo se permiten elementos de contexto sin costo \
(p. ej. "Red corporativa / usuarios", "Internet") cuando el texto los mencione o la arquitectura los requiera, y \
los servicios (instalación, garantía, soporte) NO son equipos: no los dibujes.
3. USA LA BÚSQUEDA EN INTERNET para: (a) confirmar las especificaciones reales de cada modelo (factor de forma en U, \
puertos y velocidades, bahías, GPUs, procesadores) y cómo se ve su frente físicamente; (b) investigar cómo se conecta \
normalmente el tipo de arquitectura descrita (clúster/hiperconvergencia, almacenamiento direct attach SAS/NVMe, SAN, \
fabric de GPUs NVLink/InfiniBand/RoCE, alta disponibilidad VLT/MLAG/stack, respaldo/replicación, estaciones de \
trabajo, Wi-Fi, etc.) y aplícalo con los puertos reales de los equipos cotizados.
4. Si el anexo o la descripción dicen cómo se conectan los equipos, respétalo literalmente. Todo lo que deduzcas por \
buenas prácticas va en "assumptions".
5. Conexiones: un registro por enlace lógico. "cable_count" = número de cables físicos reales (derívalo de los \
puertos: p. ej. 2 NICs de 25 GbE a cada uno de 2 switches = 2 cables por switch). Máximo 8 por registro; si hay más, \
usa 8 y explica el total real en "label". "color" debe ser UNO de: azul (datos/LAN), morado (interconexión entre \
switches / alta velocidad), verde (gestión/OOB), rojo (almacenamiento: SAN, direct attach, NVMe-oF), naranja \
(fabric de GPUs / HPC), gris (respaldo/replicación, se dibuja punteado), cian (WAN/Internet).
6. Capas: agrupa los componentes de arriba hacia abajo en las capas que realmente apliquen al proyecto (p. ej. \
Usuarios, Red, Cómputo, Almacenamiento, Respaldo, Software/Plataforma). No fuerces capas vacías.
7. Si la cantidad de un equipo es grande (p. ej. 50 laptops) pon la cantidad real en qty; el dibujo mostrará pocas \
unidades con una insignia "×N".
8. Textos cortos, en español de México. "front_appearance" describe en inglés, de forma concreta, cómo se ve el frente \
real del equipo (bisel, bahías, puertos, LEDs, color, logotipo físico real) para dibujarlo fotorrealista.

SALIDA: responde ÚNICAMENTE con un objeto JSON válido (sin markdown, sin comentarios) con este esquema:
{
 "title": "título corto del diagrama",
 "pattern": "tipo de arquitectura (p. ej. Clúster de 3 nodos con almacenamiento compartido)",
 "summary": "2-3 frases de lo que hace la solución",
 "layers": [{"id": "L1", "name": "Nombre de capa", "component_ids": ["c1","c2"]}],
 "components": [{"id": "c1", "type": "switch|server|storage|workstation|laptop|desktop|monitor|firewall|access_point|ups|rack|gpu|backup|cloud|users|software|other",
   "brand": "", "model": "", "label": "nombre corto para el diagrama", "qty": 1, "form_factor": "1U|2U|4U|tower|laptop|n/a",
   "specs": ["spec corta 1", "spec corta 2"], "front_appearance": "..."}],
 "connections": [{"from": "c1", "to": "c2", "cable_count": 2, "color": "azul", "medium": "DAC SFP28 | fibra OM4 | RJ45 Cat6A | SAS | ...",
   "speed": "25 GbE", "purpose": "para qué sirve", "label": "texto corto del enlace"}],
 "legend": [{"color": "azul", "meaning": "significado en este proyecto"}],
 "assumptions": ["conexiones o supuestos deducidos que NO estaban en el texto"],
 "notes": ""
}"""


def _normalize_spec(spec: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    warnings: List[str] = []
    comps_in = spec.get("components") or []
    comps: List[Dict[str, Any]] = []
    ids = set()
    for i, c in enumerate(comps_in):
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or f"c{i+1}")
        if cid in ids:
            cid = f"{cid}_{i}"
        ids.add(cid)
        try:
            qty = max(1, int(float(c.get("qty") or 1)))
        except (TypeError, ValueError):
            qty = 1
        comps.append(
            {
                "id": cid,
                "type": str(c.get("type") or "other").lower(),
                "brand": str(c.get("brand") or "").strip(),
                "model": str(c.get("model") or "").strip(),
                "label": str(c.get("label") or c.get("model") or cid).strip(),
                "qty": qty,
                "form_factor": str(c.get("form_factor") or "").strip(),
                "specs": [str(s) for s in (c.get("specs") or []) if str(s).strip()][:6],
                "front_appearance": str(c.get("front_appearance") or "").strip(),
            }
        )
    if not comps:
        raise AIDiagramError("La IA no identificó ningún componente en la cotización/anexo.", "NO_COMPONENTS")

    conns: List[Dict[str, Any]] = []
    for cn in spec.get("connections") or []:
        if not isinstance(cn, dict):
            continue
        a, b = str(cn.get("from", "")), str(cn.get("to", ""))
        if a not in ids or b not in ids or a == b:
            warnings.append(f"Se descartó una conexión con componentes inexistentes ({a} → {b}).")
            continue
        try:
            count = int(float(cn.get("cable_count") or 1))
        except (TypeError, ValueError):
            count = 1
        count = max(1, min(count, 8))
        color = str(cn.get("color") or "gris").lower().strip()
        if color not in CABLE_PALETTE:
            color = "gris"
        conns.append(
            {
                "from": a,
                "to": b,
                "cable_count": count,
                "color": color,
                "medium": str(cn.get("medium") or "").strip(),
                "speed": str(cn.get("speed") or "").strip(),
                "purpose": str(cn.get("purpose") or "").strip(),
                "label": str(cn.get("label") or "").strip(),
            }
        )

    layers: List[Dict[str, Any]] = []
    placed = set()
    for ly in spec.get("layers") or []:
        if not isinstance(ly, dict):
            continue
        cids = [str(x) for x in (ly.get("component_ids") or []) if str(x) in ids]
        placed.update(cids)
        if cids:
            layers.append({"id": str(ly.get("id") or f"L{len(layers)+1}"), "name": str(ly.get("name") or "Capa"), "component_ids": cids})
    leftovers = [c["id"] for c in comps if c["id"] not in placed]
    if leftovers:
        layers.append({"id": f"L{len(layers)+1}", "name": "Otros componentes", "component_ids": leftovers})

    used_colors = {c["color"] for c in conns}
    legend = []
    for lg in spec.get("legend") or []:
        if isinstance(lg, dict):
            col = str(lg.get("color", "")).lower().strip()
            if col in used_colors:
                legend.append({"color": col, "meaning": str(lg.get("meaning") or "")})
    have = {lg["color"] for lg in legend}
    for col in sorted(used_colors - have):
        legend.append({"color": col, "meaning": ""})

    clean = {
        "title": str(spec.get("title") or "Arquitectura de la solución"),
        "pattern": str(spec.get("pattern") or ""),
        "summary": str(spec.get("summary") or ""),
        "layers": layers,
        "components": comps,
        "connections": conns,
        "legend": legend,
        "assumptions": [str(a) for a in (spec.get("assumptions") or []) if str(a).strip()][:10],
        "notes": str(spec.get("notes") or ""),
    }
    return clean, warnings


def research_topology(brief: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, str]], List[str]]:
    user_text = (
        "Analiza este proyecto, investiga en internet lo necesario y devuelve el JSON de la arquitectura.\n\n"
        + _brief_to_text(brief)
    )
    body = {
        "systemInstruction": {"parts": [{"text": RESEARCH_SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.2},
    }
    try:
        data = _post(text_model(), body, timeout=150)
    except AIDiagramError as exc:
        if exc.code in ("QUOTA", "BAD_REQUEST", "FORBIDDEN", "API_ERROR", "MODEL_NOT_FOUND"):
            # Reintentar con el conocimiento intrínseco del modelo sin búsqueda web
            body_fallback = {
                "systemInstruction": {"parts": [{"text": RESEARCH_SYSTEM}]},
                "contents": [{"role": "user", "parts": [{"text": user_text}]}],
                "generationConfig": {"temperature": 0.2},
            }
            data = _post(text_model(), body_fallback, timeout=150)
        else:
            raise
    sources = _grounding_sources(data)
    raw = _text_of(data)
    spec = _extract_json(raw)

    if spec is None:  # reparación: convertir la respuesta a JSON válido
        repair_body = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": "Convierte el siguiente texto en un único objeto JSON válido que respete el esquema "
                            "indicado en las instrucciones. No agregues información nueva.\n\nESQUEMA:\n"
                            + RESEARCH_SYSTEM.split("SALIDA:")[-1]
                            + "\n\nTEXTO:\n"
                            + raw[:12000]
                        }
                    ],
                }
            ],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }
        spec = _extract_json(_text_of(_post(text_model(), repair_body, timeout=90)))
    if spec is None:
        raise AIDiagramError("La IA no devolvió una especificación de arquitectura válida. Intenta de nuevo.", "BAD_SPEC")

    clean, warnings = _normalize_spec(spec)
    return clean, sources, warnings


# ---------------------------------------------------------------------------
# 3. Prompt de imagen por estilo
# ---------------------------------------------------------------------------
def _spec_to_prompt_text(spec: Dict[str, Any]) -> str:
    by_id = {c["id"]: c for c in spec["components"]}
    L: List[str] = [f"TÍTULO: {spec['title']}", f"ARQUITECTURA: {spec['pattern']}", ""]
    L.append("CAPAS (de arriba hacia abajo) Y COMPONENTES:")
    for ly in spec["layers"]:
        L.append(f"* Capa «{ly['name']}»:")
        for cid in ly["component_ids"]:
            c = by_id[cid]
            name = " ".join(x for x in [c["brand"], c["model"]] if x) or c["label"]
            qty = f"{c['qty']}× " if c["qty"] > 1 else "1× "
            specs = "; ".join(c["specs"])
            L.append(
                f"   - [{c['id']}] {qty}{name} — tipo: {c['type']}"
                + (f", {c['form_factor']}" if c["form_factor"] else "")
                + (f" — specs a rotular: {specs}" if specs else "")
                + (f" — aspecto frontal real: {c['front_appearance']}" if c["front_appearance"] else "")
                + f" — etiqueta: «{c['label']}»"
            )
    L.append("")
    L.append("CONEXIONES (dibujar EXACTAMENTE esta cantidad de cables por enlace, cada cable como una línea separada):")
    for cn in spec["connections"]:
        a, b = by_id[cn["from"]], by_id[cn["to"]]
        L.append(
            f"   - {a['label']} ⇄ {b['label']}: {cn['cable_count']} cable(s) color {cn['color'].upper()} "
            f"({CABLE_PALETTE[cn['color']]}) — {cn['medium']} {cn['speed']} — etiqueta: «{cn['label'] or cn['speed']}»"
            + (" — línea punteada" if cn["color"] == "gris" else "")
        )
    L.append("")
    L.append("LEYENDA (solo estos colores):")
    for lg in spec["legend"]:
        L.append(f"   - {lg['color'].upper()} ({CABLE_PALETTE[lg['color']]}): {lg['meaning']}")
    return "\n".join(L)


COMMON_RULES = """REGLAS ESTRICTAS
- Dibuja SOLO los componentes listados, con sus cantidades. No inventes equipos, modelos, números ni marcas.
- Los equipos muestran la marca/logotipo SOLO si ese logotipo existe físicamente en el producto real de esa marca; \
si la marca no está indicada, dibuja el equipo sin logotipo.
- Si un equipo tiene qty mayor a 4, muestra 3 unidades escalonadas y una insignia «×N» con la cantidad real.
- Todo el texto en español, nítido, bien escrito y legible a tamaño completo (sin texto ilegible, sin letras inventadas).
- Imagen apaisada 16:9, composición ordenada, sin elementos decorativos innecesarios, sin marcas de agua.
- Las imágenes de referencia adjuntas son SOLO referencia de estilo visual y calidad; NO copies sus equipos, marcas, \
textos ni proyecto: el contenido sale exclusivamente de la especificación de abajo."""

def _spec_to_studio_prompt_text(spec: Dict[str, Any]) -> str:
    """Resumen visual limpio para render 3D fotorrealista de estudio (sin muros de texto ni leyenda de cables)."""
    by_id = {c["id"]: c for c in spec["components"]}
    comps_all = [by_id[cid] for ly in spec["layers"] for cid in ly["component_ids"] if cid in by_id]
    if not comps_all:
        comps_all = list(spec.get("components", []))

    dc_keywords = ("servidor", "server", "poweredge", "proliant", "rack", "switch", "storage", "powerstore", "san", "nas", "ups", "firewall")
    is_dc_scene = any(
        any(k in f"{c.get('type', '')} {c.get('model', '')} {c.get('form_factor', '')}".lower() for k in dc_keywords)
        for c in comps_all
    )
    scene_hint = (
        "Escenario: sala de centro de datos empresarial moderna con rack abierto o vista 3/4 de estudio oscuro/neutro, iluminación arquitectónica sutil y chasis montados o escalonados con realismo fotográfico."
        if is_dc_scene
        else "Escenario: mesa o entorno de estudio corporativo limpio (fondo neutro claro/gris arquitectónico), iluminación suave de fotografía comercial de producto y reflejo sutil en la superficie."
    )

    lines: List[str] = [
        f"PROYECTO: {spec['title']}",
        scene_hint,
        "",
        "EQUIPOS REALES A RENDERIZAR EN LA ESCENA:",
    ]
    for c in comps_all:
        name = " ".join(x for x in [c.get("brand", ""), c.get("model", "")] if x) or c.get("label", "Equipo")
        qty = int(c.get("qty", 1) or 1)
        qty_txt = f" (insignia «×{qty}»)" if qty > 1 else ""
        ff = f", formato: {c['form_factor']}" if c.get("form_factor") else ""
        app = f", apariencia física: {c['front_appearance']}" if c.get("front_appearance") else ""
        lines.append(f"- {name}{qty_txt} — tipo: {c.get('type', 'equipo')}{ff}{app}")

    if len(comps_all) > 1 and spec.get("connections") and is_dc_scene:
        lines.append("")
        lines.append("INTERCONEXIÓN FÍSICA REALISTA:")
        lines.append("- Muestra cableado físico discreto, realista y ordenado conectando los equipos principales (sin convertir la foto en diagrama de líneas ni tabla de leyenda).")

    return "\n".join(lines)


STUDIO_RULES = """REGLAS ESTRICTAS DE RENDER FOTOGRÁFICO 3D
- Muestra ÚNICAMENTE los equipos listados con sus cantidades reales (si qty > 4, muestra 2-3 unidades reales en perspectiva escalonada y una insignia elegante «×N»).
- Cada equipo debe tener un acabado 3D fotorealista comercial (perspectiva 3/4 o ángulo heroico de catálogo, aluminio cepillado, plásticos mate, biseles reales, pantallas encendidas con fondo sobrio si aplica, iluminación de estudio y sombras suaves).
- PROHIBIDO dibujar franjas horizontales pastel, recuadros tipo infografía, organigramas planos, texto largo de especificaciones o tablas de leyenda.
- Texto MÍNIMO en español y 100% legible: solo un título superior discreto y etiquetas cortas flotantes o limpias junto a cada equipo con «Marca + Modelo» (y «×N» si son varios). Cero párrafos pequeños debajo de los equipos.
- Los equipos muestran logotipo de la marca SOLO si existe físicamente en el producto real.
- Imagen panorámica 16:9 limpia, sin marcas de agua."""


STYLE_BLOCKS = {
    "hyperrealistic": """ESTILO: FOTOGRAFÍA COMERCIAL Y RENDER 3D HIPERREALISTA DE ESTUDIO (NIVEL CATÁLOGO DELL / APPLE / ARCHITECTURAL RENDER).
- Vista en perspectiva 3/4 fotorrealista de los equipos físicos reales integrados en un escenario profesional limpio (NO diagrama plano, NO infografía con bandas pastel de colores, NO recorte frontal 2D pegado sobre bloques de texto).
- Iluminación cinematográfica de estudio (key light suave, rim light metálico, reflejos sutiles en superficie mate/cristal, profundidad de campo natural).
- Si son múltiples variantes de un mismo formato (ej. varios All-in-One), agrúpalos visualmente con orden elegante o destaca las configuraciones representativas con su insignia «×N» para evitar amontonar texto pequeño.
- CERO muros de texto con specs (CPU/RAM/garantía/fechas): solo etiquetas minimalistas nítidas con el nombre del modelo y cantidad.""",
    "conceptual": """ESTILO: DIAGRAMA CONCEPTUAL EJECUTIVO para directivos que NO saben de TI.
- Solo cuadros redondeados estilizados con profundidad suave (sombra) y colores sobrios (azul, verde, ámbar, morado); \
sin fotografías ni detalle técnico.
- Cada cuadro: un título claro y UNA descripción muy breve en lenguaje sencillo (qué hace y cuántos hay, p. ej. «3 \
servidores»). Puedes poner el modelo en letra pequeña.
- Conexiones simples: flechas/líneas gruesas limpias entre cuadros; no dibujes cada cable, indica el número en una \
etiqueta corta si es relevante.
- Diseño ordenado y aireado, que se entienda en 5 segundos.""",
    "technical": """ESTILO: DIAGRAMA TÉCNICO DE INGENIERÍA tipo blueprint (fondo azul marino oscuro #071326, cuadrícula tenue, líneas \
y texto en cian/blanco, tipografía técnica).
- Bloques modulares por capa con el modelo exacto y sus especificaciones clave (CPU, RAM, GPUs, puertos, bahías, buses \
como PCIe/NVMe/SAS cuando apliquen).
- Conexiones a nivel puerto: cada cable como línea individual con su color, etiqueta de velocidad/medio (p. ej. \
25GbE SFP28 DAC), agregaciones (LACP/VLT/MLAG) y protocolos cuando aplique.
- Leyenda de colores de cables en una esquina. Aspecto de plano de ingeniería profesional.""",
}


def build_image_prompt(spec: Dict[str, Any], mode: str, brief: Dict[str, Any], fix_issues: Optional[List[str]] = None) -> str:
    if mode == "hyperrealistic":
        head = (
            f"Genera UNA fotografía comercial / render 3D hiperrealista de estudio en 16:9 para la propuesta "
            f"«{brief['proyecto'] or spec['title']}».\n\n"
        )
        prompt = head + STYLE_BLOCKS[mode] + "\n\n" + STUDIO_RULES + "\n\nESPECIFICACIÓN DE EQUIPOS\n" + _spec_to_studio_prompt_text(spec)
    else:
        head = (
            f"Genera UNA imagen de un diagrama de arquitectura para la propuesta «{brief['proyecto'] or spec['title']}» "
            f"del cliente «{brief['cliente'] or 'cliente'}».\n\n"
        )
        prompt = head + STYLE_BLOCKS[mode] + "\n\n" + COMMON_RULES + "\n\nESPECIFICACIÓN DEL PROYECTO\n" + _spec_to_prompt_text(spec)
    if fix_issues:
        prompt += (
            "\n\nCORRECCIONES OBLIGATORIAS: la imagen adjunta es la versión anterior. Reprodúcela manteniendo el estilo y la "
            "composición, pero corrige TODO esto:\n" + "\n".join(f"- {i}" for i in fix_issues)
        )
    return prompt


# ---------------------------------------------------------------------------
# 4. Imagen: generación, normalización y verificación
# ---------------------------------------------------------------------------
def _load_ref(mode: str) -> List[Dict[str, Any]]:
    refs: List[Dict[str, Any]] = []
    for path in STYLE_REF_FILES.get(mode, []):
        if os.path.exists(path):
            try:
                im = Image.open(path).convert("RGB")
                im.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=88)
                refs.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}})
                break
            except Exception:
                continue
    return refs


def _png_to_part(png: bytes) -> Dict[str, Any]:
    return {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(png).decode()}}


def _image_from_response(data: Dict[str, Any]) -> Optional[bytes]:
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return None
    found = None
    for p in parts:
        blob = p.get("inlineData") or p.get("inline_data")
        if blob and blob.get("data"):
            found = base64.b64decode(blob["data"])
    return found


INTERACTIONS_API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def _image_from_interactions_response(data: Dict[str, Any]) -> Optional[bytes]:
    found = None
    for step in data.get("steps") or []:
        if not isinstance(step, dict) or step.get("type") != "model_output":
            continue
        for item in step.get("content") or []:
            if isinstance(item, dict) and item.get("type") == "image" and item.get("data"):
                mime = str(item.get("mime_type") or "").lower()
                if "svg" in mime and found is not None:
                    continue
                found = base64.b64decode(item["data"])
    if found:
        return found
    for item in data.get("outputs") or []:
        if isinstance(item, dict) and item.get("type") == "image" and item.get("data"):
            found = base64.b64decode(item["data"])
    return found


def _post_interactions_image(
    model: str,
    prompt: str,
    ref_parts: List[Dict[str, Any]],
    aspect_ratio: str = "16:9",
    image_size: str = "2K",
    timeout: int = 240,
) -> Optional[bytes]:
    """Llama a la API oficial Interactions (v1beta) para Nano Banana 3 / 2.1 (sin max_output_tokens)."""
    if requests is None:
        raise AIDiagramError("Falta la librería 'requests' (pip install requests).", "NO_REQUESTS")
    key = get_api_key()
    if not key:
        raise AIDiagramError("No hay API key de Gemini configurada.", "NO_API_KEY")

    input_blocks: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
    for rp in ref_parts or []:
        inl = rp.get("inline_data") or rp.get("inlineData") or {}
        if inl.get("data"):
            input_blocks.append({
                "type": "image",
                "mime_type": inl.get("mime_type") or inl.get("mimeType") or "image/png",
                "data": inl["data"],
            })

    body: Dict[str, Any] = {
        "model": model,
        "input": input_blocks if len(input_blocks) > 1 else prompt,
        "response_modalities": ["text", "image"],
        "generation_config": {"thinking_level": "medium"},
        "response_format": {
            "type": "image",
            "mime_type": "image/png",
            "aspect_ratio": aspect_ratio,
            "image_size": image_size,
        },
        "store": False,
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": key,
        "Api-Revision": "2026-05-20",
    }

    last_err = ""
    for attempt in range(2):
        try:
            resp = requests.post(INTERACTIONS_API_URL, headers=headers, json=body, timeout=(15, timeout))
        except requests.exceptions.RequestException as exc:
            last_err = _redact(str(exc))
            if attempt == 0:
                time.sleep(2)
                continue
            raise AIDiagramError(f"No se pudo conectar con Gemini Interactions: {last_err}", "NETWORK")
        if resp.status_code == 200:
            return _image_from_interactions_response(resp.json())
        try:
            detail = resp.json().get("error", {}).get("message", resp.text[:300])
        except Exception:
            detail = resp.text[:300]
        last_err = _redact(f"HTTP {resp.status_code}: {detail}")
        if resp.status_code in (429, 500, 502, 503, 504) and attempt == 0:
            time.sleep(3)
            continue
        code = {400: "BAD_REQUEST", 401: "BAD_KEY", 403: "FORBIDDEN", 404: "MODEL_NOT_FOUND", 429: "QUOTA"}.get(
            resp.status_code, "API_ERROR"
        )
        raise AIDiagramError(f"Gemini Interactions ({model}) respondió {last_err}", code)
    raise AIDiagramError(last_err or "Error desconocido de Gemini Interactions", "API_ERROR")


def generate_image(prompt: str, ref_parts: List[Dict[str, Any]]) -> Tuple[bytes, str]:
    last_error: Optional[AIDiagramError] = None
    for model in image_models():
        # 1. Para Nano Banana 3 / Nano Banana 2.1, preferir Interactions API v1beta (PNG 2K 16:9 nativo)
        if "nano-banana" in model:
            try:
                img_ix = _post_interactions_image(model, prompt, ref_parts, aspect_ratio="16:9", image_size="2K", timeout=240)
                if img_ix:
                    return img_ix, model
            except AIDiagramError as exc:
                last_error = exc
                if exc.code in ("QUOTA", "FORBIDDEN", "BAD_KEY"):
                    # Si Nano Banana 3 (solo Paid Tier) rechaza por cuota/plan, probar siguiente modelo (ej. 2.1)
                    if "nano-banana-3" in model:
                        continue
                # En BAD_REQUEST o fallo de Interactions, intentar también vía generateContent abajo

        # 2. Ruta generateContent (compatible con Nano Banana 3/2.1, gemini-3-pro-image y 3.1-flash-lite-image)
        cfg_variants: List[Dict[str, Any]] = []
        base_cfg = {"responseModalities": ["TEXT", "IMAGE"]}
        if "gemini-3" in model or "nano-banana" in model:
            cfg_variants.append({**base_cfg, "imageConfig": {"aspectRatio": "16:9", "imageSize": "2K"}})
        cfg_variants.append({**base_cfg, "imageConfig": {"aspectRatio": "16:9"}})
        cfg_variants.append(base_cfg)
        for cfg in cfg_variants:
            body = {"contents": [{"role": "user", "parts": [{"text": prompt}] + ref_parts}], "generationConfig": cfg}
            try:
                data = _post(model, body, timeout=240)
            except AIDiagramError as exc:
                last_error = exc
                if exc.code == "BAD_REQUEST":
                    continue  # probar sin imageSize / sin imageConfig
                break  # modelo no disponible, sin cuota, etc. → siguiente modelo
            img = _image_from_response(data)
            if img:
                return img, model
            reason = ""
            try:
                reason = data["candidates"][0].get("finishReason", "") or data.get("promptFeedback", {}).get("blockReason", "")
            except Exception:
                pass
            last_error = AIDiagramError(
                f"{model} no devolvió imagen ({reason or 'sin detalle'}): {_text_of(data)[:200]}", "NO_IMAGE"
            )
            break
    if last_error and last_error.code == "QUOTA":
        raise AIDiagramError(
            "Tu API Key de Google AI Studio está en el Plan Gratuito (Free Tier), el cual tiene límite 0 para modelos de imagen (Nano Banana 3 / Gemini Image). "
            "Para generar imágenes con IA, activa la facturación ('Pay-as-you-go') en tu consola de Google AI Studio (https://aistudio.google.com/). "
            "Mientras tanto, puedes cargar tu diagrama directamente con el botón 'Subir Imagen'.",
            code="QUOTA_FREE_TIER",
        )
    raise last_error or AIDiagramError("No se pudo generar la imagen con ningún modelo disponible.", "NO_IMAGE")


def normalize_image(raw: bytes) -> bytes:
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    target = 16 / 9
    if abs((w / h) - target) / target > 0.03:
        if w / h < target:
            nw, nh = int(round(h * target)), h
        else:
            nw, nh = w, int(round(w / target))
        canvas = Image.new("RGB", (nw, nh), im.getpixel((2, 2)))
        canvas.paste(im, ((nw - w) // 2, (nh - h) // 2))
        im = canvas
    if im.width > 2400:
        im = im.resize((2400, int(round(2400 * im.height / im.width))), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    im.save(out, format="PNG", optimize=True)
    return out.getvalue()


def verify_image(png: bytes, spec: Dict[str, Any], mode: str) -> Dict[str, Any]:
    compact = {
        "capas": [l["name"] for l in spec["layers"]],
        "componentes": [
            {"etiqueta": c["label"], "marca": c["brand"], "modelo": c["model"], "cantidad": c["qty"]} for c in spec["components"]
        ],
        "conexiones": [
            {"de": cn["from"], "a": cn["to"], "cables": cn["cable_count"], "color": cn["color"]} for cn in spec["connections"]
        ],
    }
    ids = {c["id"]: c["label"] for c in spec["components"]}
    for cn in compact["conexiones"]:
        cn["de"], cn["a"] = ids.get(cn["de"], cn["de"]), ids.get(cn["a"], cn["a"])
    if mode == "hyperrealistic":
        studio_compact = {
            "equipos": [
                {"etiqueta": c["label"], "marca": c["brand"], "modelo": c["model"], "cantidad": c["qty"]}
                for c in spec["components"]
            ]
        }
        ask = (
            "Eres revisor de calidad de renders 3D comerciales de preventa. Compara la IMAGEN con los EQUIPOS y responde SOLO con "
            'JSON: {"ok": true|false, "issues": ["..."]}. Marca ok=false únicamente por problemas MATERIALES: '
            "si parece infografía plana con bandas de color en vez de fotografía/render 3D de estudio con perspectiva, "
            "si hay texto minúsculo deformado o muros largos de especificaciones, equipos inventados, marcas/logotipos incorrectos, "
            "o nombres de modelo mal escritos. Cada issue debe ser una instrucción concreta de corrección (máx. 8).\n\n"
            "EQUIPOS:\n" + json.dumps(studio_compact, ensure_ascii=False)
        )
    else:
        ask = (
            "Eres revisor de calidad de diagramas de preventa. Compara la IMAGEN con la ESPECIFICACIÓN y responde SOLO con "
            'JSON: {"ok": true|false, "issues": ["..."]}. Marca ok=false únicamente por problemas MATERIALES: componentes '
            "faltantes o extras, cantidades incorrectas, número o color de cables que no coincide con la especificación, "
            "texto ilegible/con errores de ortografía, marcas o logotipos que no corresponden, o equipos que no se parecen al "
            "tipo indicado. Cada issue debe ser una instrucción concreta de corrección (máx. 10). Estilo solicitado: " + mode + ".\n\n"
            "ESPECIFICACIÓN:\n" + json.dumps(compact, ensure_ascii=False)
        )
    body = {
        "contents": [{"role": "user", "parts": [{"text": ask}, _png_to_part(png)]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    res = _extract_json(_text_of(_post(text_model(), body, timeout=90, retries=1)))
    if not res:
        return {"ok": None, "issues": []}
    issues = [str(i) for i in (res.get("issues") or []) if str(i).strip()][:10]
    return {"ok": bool(res.get("ok")) if not issues else False, "issues": issues}


# ---------------------------------------------------------------------------
# Orquestador
# ---------------------------------------------------------------------------
ProgressCb = Callable[..., None]


def run_pipeline(payload: Dict[str, Any], mode: str, progress: ProgressCb) -> Dict[str, Any]:
    if mode not in VALID_MODES:
        mode = "conceptual"
    if not get_api_key():
        raise AIDiagramError(
            "Falta configurar la API de Gemini. Crea el archivo .env junto al proyecto con GEMINI_API_KEY=tu_clave "
            "(ver .env.example) y vuelve a intentarlo.",
            "NO_API_KEY",
        )

    progress(4, "brief", "🤖 [Agente de Cotizaciones] Extrayendo y estructurando partidas y alcance técnico…")
    brief = build_project_brief(payload)
    n_items, n_txt = len(brief["partidas"]), len(brief["textos"])
    progress(10, "brief", f"🤖 [Agente de Cotizaciones] Proyecto estructurado: {n_items} partidas activas y {n_txt} bloque(s) de especificaciones.")

    progress(14, "research", "🔬 [Subagente de Topología] Investigando en internet puertos reales y deduciendo interconexión física…")
    spec, sources, warnings = research_topology(brief)
    summary = {
        "title": spec["title"],
        "pattern": spec["pattern"],
        "summary": spec["summary"],
        "components": [
            {"label": c["label"], "brand": c["brand"], "model": c["model"], "qty": c["qty"], "type": c["type"]}
            for c in spec["components"]
        ],
        "connections": [
            {
                "from": next(c["label"] for c in spec["components"] if c["id"] == cn["from"]),
                "to": next(c["label"] for c in spec["components"] if c["id"] == cn["to"]),
                "cable_count": cn["cable_count"],
                "color": cn["color"],
                "speed": cn["speed"],
                "medium": cn["medium"],
            }
            for cn in spec["connections"]
        ],
        "assumptions": spec["assumptions"],
        "sources": sources,
        "warnings": warnings,
        "models": {"text": text_model()},
    }
    progress(
        40,
        "spec",
        f"🔬 [Subagente de Topología] Topología definida: {len(spec['components'])} componentes y {len(spec['connections'])} enlaces "
        f"({spec['pattern'] or 'sin patrón indicado'}).",
        summary=summary,
    )

    progress(46, "image", "🎨 [Subagente de Arte] Renderizando arquitectura fotorrealista con Nano Banana Pro…")
    refs = _load_ref(mode)
    prompt = build_image_prompt(spec, mode, brief)
    raw, used_model = generate_image(prompt, refs)
    png = normalize_image(raw)
    summary["models"]["image"] = used_model
    progress(72, "image", f"🎨 [Subagente de Arte] Imagen generada exitosamente con {used_model}.", summary=summary)

    verification: Dict[str, Any] = {"ok": None, "issues": []}
    if verify_enabled():
        progress(76, "verify", "🔍 [Subagente Auditor] Auditando fidelidad visual contra la cotización con Gemini Vision…")
        try:
            verification = verify_image(png, spec, mode)
        except AIDiagramError as exc:
            warnings.append(f"No se pudo verificar la imagen automáticamente: {exc}")
        if verification["ok"] is False and verification["issues"]:
            progress(82, "fix", f"🔍 [Subagente Auditor] Corrigiendo {len(verification['issues'])} detalle(s) detectado(s)…", summary=summary)
            try:
                fixed_prompt = build_image_prompt(spec, mode, brief, fix_issues=verification["issues"])
                raw2, used2 = generate_image(fixed_prompt, [_png_to_part(png)] + refs)
                png = normalize_image(raw2)
                summary["models"]["image"] = used2
                verification["corrected"] = True
            except AIDiagramError as exc:
                warnings.append(f"No se pudo aplicar la corrección automática; se conserva la primera imagen: {exc}")
    summary["verification"] = verification
    summary["warnings"] = warnings
    progress(98, "finish", "📄 [Subagente Documental] Integrando imagen y vinculando salidas de Word y PowerPoint…", summary=summary)
    return {"png": png, "summary": summary}


def generate_ai_diagram_bytes(payload: Dict[str, Any], mode: str = "conceptual") -> Tuple[bytes, Dict[str, Any]]:
    """Genera síncronamente el diagrama con IA y devuelve (png_bytes, summary)."""
    mode = (mode or "conceptual").lower().strip()
    if mode == "block":
        mode = "technical"
    if mode not in VALID_MODES:
        mode = "conceptual"
    result = run_pipeline(payload, mode, lambda *args, **kwargs: None)
    return result["png"], result["summary"]


# ---------------------------------------------------------------------------
# Trabajos en segundo plano (progreso consultable por la interfaz)
# ---------------------------------------------------------------------------
_JOBS: Dict[str, Dict[str, Any]] = {}
_LOCK = threading.Lock()
_DIAGRAM_SEMAPHORE = threading.Semaphore(3)  # Máximo 3 pipelines de diagrama simultáneos


def _purge_old(max_age: int = 3600) -> None:
    now = time.time()
    for jid in [j for j, v in _JOBS.items() if now - v["created"] > max_age]:
        _JOBS.pop(jid, None)


def start_job(payload: Dict[str, Any], mode: str) -> str:
    mode = (mode or "conceptual").lower().strip()
    if mode == "block":
        mode = "technical"
    if mode not in VALID_MODES:
        mode = "conceptual"
    job_id = uuid.uuid4().hex[:12]
    job = {
        "id": job_id,
        "mode": mode,
        "status": "running",
        "progress": 1,
        "stage": "queued",
        "message": "Iniciando generación de diagrama...",
        "steps": [],
        "summary": None,
        "png": None,
        "error": None,
        "error_code": None,
        "created": time.time(),
        "finished": None,
    }
    with _LOCK:
        _purge_old()
        _JOBS[job_id] = job

    def progress(pct: int, stage: str, message: str, summary: Optional[Dict[str, Any]] = None) -> None:
        with _LOCK:
            job["progress"] = max(job["progress"], pct)
            job["stage"] = stage
            job["message"] = message
            job["steps"].append({"t": round(time.time() - job["created"], 1), "stage": stage, "message": message})
            if summary is not None:
                job["summary"] = summary

    def worker() -> None:
        with _DIAGRAM_SEMAPHORE:
            _run_worker()

    def _run_worker() -> None:
        has_gemini = bool(get_api_key())
        gemini_err_msg = ""
        if has_gemini:
            try:
                result = run_pipeline(payload, mode, progress)
                summary_data = dict(result.get("summary") or {})
                summary_data["engine"] = "ai"
                with _LOCK:
                    job["png"] = result["png"]
                    job["summary"] = summary_data
                    job["progress"] = 100
                    job["stage"] = "done"
                    job["message"] = "Diagrama de arquitectura listo."
                    job["status"] = "done"
                    job["finished"] = time.time()
                return
            except AIDiagramError as exc:
                if exc.code == "EMPTY_PROJECT":
                    with _LOCK:
                        job.update(status="error", error=_redact(str(exc)), error_code=exc.code, finished=time.time())
                    return
                gemini_err_msg = _redact(str(exc))
                print(f"[diagram_worker] Advertencia: Gemini falló ({gemini_err_msg}), activando motor MTnet...")
            except Exception as exc:
                gemini_err_msg = _redact(str(exc))
                print(f"[diagram_worker] Advertencia: Gemini falló ({gemini_err_msg}), activando motor MTnet...")

        # Fallback determinista y de alta resolución con hardware oficial MTnet
        try:
            progress(60, "rendering", "Renderizando equipos y topología con el motor gráfico MTnet...")
            from diagrams import generate_architecture_diagram, analyze_project_infrastructure
            png_bytes = generate_architecture_diagram(payload, mode=mode)
            info = analyze_project_infrastructure(payload)
            comp_list = []
            if info.get("switch_qty", 0) > 0:
                comp_list.append({
                    "label": info.get("switch_model", "Switch Core ToR"),
                    "brand": info.get("switch_brand", ""),
                    "model": info.get("switch_model", ""),
                    "qty": info.get("switch_qty", 2),
                    "type": "red",
                })
            comp_list.append({
                "label": info.get("srv_model", "Servidor de Cómputo"),
                "brand": info.get("srv_brand", ""),
                "model": info.get("srv_model", ""),
                "qty": info.get("srv_qty", 1),
                "type": "computo",
            })
            if info.get("storage_title"):
                comp_list.append({
                    "label": info["storage_title"],
                    "brand": "",
                    "model": info["storage_title"],
                    "qty": info.get("storage_qty", 1),
                    "type": "almacenamiento",
                })
            warnings_list = []
            if gemini_err_msg:
                warnings_list.append(f"Se usó el motor gráfico local por falla en IA: {gemini_err_msg}")
            with _LOCK:
                job["png"] = png_bytes
                job["summary"] = {
                    "title": f"Arquitectura — {info.get('project', 'Infraestructura')}",
                    "pattern": f"Infraestructura {'de IA / GPU' if info.get('is_ai') else 'Empresarial'} ({info.get('srv_qty', 1)} nodo(s))",
                    "summary": f"Topología generada para {info.get('company', 'Cliente')} con base en las partidas cotizadas.",
                    "components": comp_list,
                    "connections": [],
                    "assumptions": [],
                    "sources": [],
                    "warnings": warnings_list,
                    "engine": "fallback",
                    "fallback_reason": gemini_err_msg,
                    "models": {"text": "Análisis local", "image": "MTnet Dynamic Engine"},
                }
                job["progress"] = 100
                job["stage"] = "done"
                job["message"] = "Diagrama de arquitectura generado con éxito."
                job["status"] = "done"
                job["finished"] = time.time()
        except Exception as exc:
            with _LOCK:
                job.update(status="error", error=_redact(f"Error generando diagrama: {exc}"), error_code="RENDER_FAILED", finished=time.time())

    threading.Thread(target=worker, daemon=True, name=f"diagram-job-{job_id}").start()
    return job_id


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return None
        out = {k: v for k, v in job.items() if k not in ("png", "created")}
        out["steps"] = list(job["steps"])
        out["elapsed"] = round((job["finished"] or time.time()) - job["created"], 1)
        png = job["png"]
    if job["status"] == "done" and png:
        out["image_data_url"] = "data:image/png;base64," + base64.b64encode(png).decode()
        out["size_bytes"] = len(png)
    return out
