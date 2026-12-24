"""
Motor de Inteligencia Artificial y Analizador Estructural de Documentos MTnet (parsers.py)
- Analiza cotizaciones de proveedores (Dell, HP, Cisco, Mayoristas) en PDF, Excel, CSV o Word:
  * Separa la Tabla de Resumen Comercial de la sección de Desglose de Componentes/SKU (evitando duplicar partidas).
  * Filtra encabezados de correo (De:, Asunto:, Fecha:, Cc:), direcciones postales, RFC, régimen fiscal y teléfonos.
  * Elimina prefijos artificiales ("Modelo: 1", "Modelo: 4") y extrae el Número de Parte / SKU real por partida
    (nunca usa el folio de presupuesto 3000208240853.1 como SKU de partida).
  * Detecta automáticamente si la moneda de origen del proveedor es USD o MXN.
- Transforma dictados a viva voz o instrucciones de chat en redacción ejecutiva formal
  en Español o Inglés para las 3 salidas (Notas de Excel, Documento Word Membretado y Presentación Ejecutiva PPTX),
  actualizando además automáticamente el Nombre del Cliente y del Proyecto.
"""

from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import ast
import base64
import csv
import io
import json
import operator
import os
import re
import zipfile
from typing import Dict, List, Any, Optional, Tuple
import openpyxl
import docx
import pptx
from pricing_engine import calculate_proposal, build_leasing_justification_content

try:
    import xlrd
except ImportError:
    xlrd = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import requests
except ImportError:
    requests = None


_SAFE_ARITH_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _safe_eval_arithmetic(expr: str) -> float:
    node = ast.parse(expr, mode="eval").body

    def _eval_node(n: ast.AST) -> float:
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _SAFE_ARITH_OPS:
            return float(_SAFE_ARITH_OPS[type(n.op)](_eval_node(n.operand)))
        if isinstance(n, ast.BinOp) and type(n.op) in _SAFE_ARITH_OPS:
            right = _eval_node(n.right)
            if isinstance(n.op, ast.Div) and right == 0:
                raise ZeroDivisionError("division by zero")
            return float(_SAFE_ARITH_OPS[type(n.op)](_eval_node(n.left), right))
        raise ValueError("unsupported expression")

    return _eval_node(node)


def _validate_office_zip_safety(content: bytes, max_entries: int = 1500, max_uncompressed: int = 120 * 1024 * 1024) -> None:
    """Protege contra archivos Office comprimidos desproporcionados (ZIP bombs)."""
    try:
        with zipfile.ZipFile(io.BytesIO(content), "r") as zf:
            infos = zf.infolist()
            if len(infos) > max_entries:
                raise ValueError("El archivo contiene demasiadas entradas internas comprimidas.")
            total_size = sum(max(0, zi.file_size) for zi in infos)
            if total_size > max_uncompressed:
                raise ValueError("El tamaño descomprimido del documento supera el límite permitido.")
    except zipfile.BadZipFile as exc:
        raise ValueError("El archivo Office no tiene un formato ZIP válido.") from exc


def _clean_number(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if s.startswith("="):
        expr = s[1:].strip()
        if re.match(r"^[0-9.\s+\-*/()]+$", expr):
            try:
                return _safe_eval_arithmetic(expr)
            except Exception:
                pass
    if re.search(r"\d+\.\d{3},\d{2}$", s):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    s = re.sub(r"[^0-9.\-]", "", s)
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def _adapt_case(matched_text: str, replacement: str) -> str:
    if matched_text.isupper():
        return replacement.upper()
    elif matched_text[0].isupper():
        return replacement[0].upper() + replacement[1:]
    else:
        return replacement.lower()


def _convert_licitacion_to_mtnet_proposal(text: str) -> str:
    """
    Convierte el lenguaje de licitación/RFP ('el licitante deberá', 'el proveedor debe de', 'se deberá contar con')
    al tono afirmativo y formal de propuesta técnica de MTnet ('MTnet suministra y garantiza', 'Esta propuesta incluye...').
    """
    if not text:
        return ""
    rules = [
        # Combinaciones específicas verbo + acción
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+suministrar\b", "MTnet suministra"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+entregar\b", "MTnet entrega"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+garantizar\b", "MTnet garantiza"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+incluir\b", "Esta propuesta incluye"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+contar\s+con\b", "Nuestra solución cuenta con"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+realizar\b", "MTnet realiza"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+proporcionar\b", "MTnet proporciona"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+presentar\b", "MTnet presenta"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\s+cumplir(?:\s+con)?\b", "MTnet cumple cabalmente con"),
        (r"\b(?:el\s+licitante|el\s+proveedor|el\s+prestador(?:\s+de\s+servicios?)?)\s+deber[aá](?:\s+de)?\b", "MTnet se compromete a"),
        (r"\b(?:el\s+licitante|el\s+proveedor)\s+debe(?:\s+de)?\b", "MTnet"),
        (r"\b(?:el\s+adjudicado|la\s+empresa\s+adjudicada)\s+deber[aá](?:\s+de)?\b", "MTnet"),
        (r"\b(?:los\s+licitantes|los\s+proveedores)\s+deber[aá]n(?:\s+de)?\b", "Esta propuesta contempla"),
        # Formas pasivas e impersonales
        (r"\bse\s+deber[aá](?:\s+de)?\s+contar\s+con\b", "La solución cuenta con"),
        (r"\bse\s+deber[aá](?:\s+de)?\s+suministrar\b", "Se suministra"),
        (r"\bse\s+deber[aá](?:\s+de)?\s+incluir\b", "Se incluye"),
        (r"\bse\s+deber[aá](?:\s+de)?\s+realizar\b", "Se realiza"),
        (r"\bse\s+deber[aá](?:\s+de)?\s+entregar\b", "Se entrega"),
        (r"\bse\s+deber[aá](?:\s+de)?\s+garantizar\b", "Se garantiza"),
        (r"\bse\s+debe(?:\s+de)?\s+contar\s+con\b", "La solución cuenta con"),
        (r"\bdeber[aá](?:\s+de)?\s+cumplir\s+con\b", "cumple satisfactoriamente con"),
        (r"\bdeber[aá](?:\s+de)?\s+incluir\b", "incluye"),
        (r"\bdeber[aá](?:\s+de)?\s+ser\b", "es"),
        (r"\bdeber[aá](?:\s+de)?\s+tener\b", "cuenta con"),
        (r"\bdeber[aá](?:\s+de)?\s+estar\b", "se encuentra"),
        (r"\bdeber[aá]n\s+ser\b", "son"),
        (r"\bdeber[aá]n\s+cumplir\b", "cumplen"),
    ]
    res = text
    for pattern, repl in rules:
        def repl_func(match, r=repl):
            return _adapt_case(match.group(0), r)
        res = re.sub(pattern, repl_func, res, flags=re.IGNORECASE)
    return res


def _reconstruct_flowing_paragraphs(text: str) -> List[str]:
    """
    Reconstruye párrafos fluidos y continuos eliminando saltos de línea artificiales (hard wraps de PDF/OCR).
    Mantiene intactos encabezados, subencabezados, requerimientos numerados (1.1, 2.1.1) y viñetas.
    """
    if not text:
        return []

    def is_header_line(s: str) -> bool:
        if re.match(r"^(\d+\.\s+[A-ZÁÉÍÓÚÑa-záéíóúñ\s\(\/\-]{3,65})$", s) and not re.match(r"^\d+\.\d+", s):
            return True
        if re.match(r"^(\d+\.\d+\.\s+[A-ZÁÉÍÓÚÑa-záéíóúñ\s\(\/\-]{3,80})$", s) and not re.match(r"^\d+\.\d+\.\d+", s):
            return True
        return False

    def is_block_lead(s: str) -> bool:
        if not s:
            return False
        if is_header_line(s):
            return True
        if re.match(r"^(\d+\.\d+(?:\.\d+)?\.?)\s+", s):
            return True
        if s.startswith(("▪", "•", "*", "✓")) or (s.startswith("-") and not s.startswith("--")):
            return True
        return False

    raw_lines = [ln.strip() for ln in text.splitlines()]
    paragraphs: List[str] = []
    curr: List[str] = []

    for ln in raw_lines:
        if not ln:
            if curr:
                paragraphs.append(" ".join(curr))
                curr = []
            continue

        if is_header_line(ln):
            if curr:
                paragraphs.append(" ".join(curr))
                curr = []
            paragraphs.append(ln)
            continue

        if is_block_lead(ln):
            if curr:
                paragraphs.append(" ".join(curr))
                curr = []
            curr.append(ln)
        else:
            if not curr:
                curr.append(ln)
            else:
                last = curr[-1]
                if last.endswith((".", ":", ";")) and len(last) > 35:
                    paragraphs.append(" ".join(curr))
                    curr = [ln]
                else:
                    curr.append(ln)

    if curr:
        paragraphs.append(" ".join(curr))

    return paragraphs


def _extract_gemini_json_text(resp_json: Dict[str, Any]) -> Optional[str]:
    candidates = resp_json.get("candidates") or []
    if not candidates:
        return None
    parts = (candidates[0].get("content") or {}).get("parts") or []
    texts = [str(p.get("text") or "") for p in parts if p.get("text") and not p.get("thought")]
    if not texts:
        texts = [str(p.get("text") or "") for p in parts if p.get("text")]
    if not texts:
        return None
    raw = "\n".join(texts).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw).strip()
    return raw


_LAST_GEMINI_ERROR: str = ""


def _sanitize_pdf_quote_text(text: str) -> str:
    """Normaliza guiones Unicode / reemplazos U+FFFD y espacios duros en texto extraído de PDFs."""
    if not text:
        return ""
    cleaned = text.replace("\ufffd", "-")
    cleaned = re.sub(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212]", "-", cleaned)
    cleaned = cleaned.replace("\xa0", " ")
    return cleaned


def _call_gemini_json(
    system_instruction: str,
    user_content: str,
    media_parts: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Invoca al modelo de lenguaje configurado (por defecto gemini-3.8-flash) para extracción y redacción JSON,
    con soporte opcional multimodal (imágenes / capturas).
    """
    global _LAST_GEMINI_ERROR
    try:
        from ai_diagrams import get_api_key, text_model
        api_key = get_api_key()
        model_name = text_model()
    except Exception:
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        model_name = os.environ.get("GEMINI_TEXT_MODEL") or "gemini-3.8-flash"

    if not api_key or requests is None:
        return None
    if not media_parts and not (user_content and user_content.strip()):
        return None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}

    parts: List[Dict[str, Any]] = []
    if media_parts:
        parts.extend(media_parts)
    if user_content:
        parts.append({"text": user_content})

    gen_cfg_fast = {
        "temperature": 0.15,
        "responseMimeType": "application/json",
        "thinkingConfig": {"thinkingBudget": 0},
    }
    gen_cfg_plain = {
        "temperature": 0.15,
        "responseMimeType": "application/json",
    }

    for cfg in (gen_cfg_fast, gen_cfg_plain):
        payload = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": cfg,
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=(10, 65))
            if resp.status_code == 200:
                _LAST_GEMINI_ERROR = ""
                txt = _extract_gemini_json_text(resp.json())
                if txt:
                    return json.loads(txt)
            elif resp.status_code == 400 and cfg is gen_cfg_fast:
                continue
            else:
                _LAST_GEMINI_ERROR = f"HTTP {resp.status_code} ({model_name}): {resp.text[:160]}"
                print(f"[_call_gemini_json] Gemini ({model_name}) HTTP {resp.status_code}: {resp.text[:250]}")
                return None
        except Exception as exc:
            _LAST_GEMINI_ERROR = str(exc)[:160]
            print(f"[_call_gemini_json] Error llamando a {model_name}: {exc}")
            return None
    return None


_QUOTE_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
_DOCX_MEDIA_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff")
_WML_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"

_KNOWN_VENDOR_PATTERNS: Tuple[Tuple[str, str], ...] = (
    (r"\bomnissa\b", "Omnissa"),
    (r"\bvmware\b", "VMware"),
    (r"\bbroadcom\b", "Broadcom"),
    (r"\bdell(?:\s+technologies|\s+emc)?\b|poweredge|powerstore|powervault|powerswitch|idrac|prosupport|precision|optiplex|latitude", "Dell"),
    (r"\bnvidia\b", "NVIDIA"),
    (r"\bhpe\b|hewlett\s+packard\s+enterprise|proliant|\baruba\b", "HPE"),
    (r"\bhp\b|laserjet|elitebook|probook|zbook", "HP"),
    (r"\bcisco\b|catalyst|\bnexus\b|meraki", "Cisco"),
    (r"\blenovo\b|thinksystem|thinkpad|thinkcentre", "Lenovo"),
    (r"\bmicrosoft\b|windows\s+server|office\s+365|microsoft\s+365|sql\s+server|\bazure\b", "Microsoft"),
    (r"\bfortinet\b|fortigate|fortiswitch|fortiap", "Fortinet"),
    (r"\bpalo\s+alto\b", "Palo Alto Networks"),
    (r"\bveeam\b", "Veeam"),
    (r"\bapc\b|schneider\s+electric", "APC"),
    (r"\bpanduit\b", "Panduit"),
    (r"\bcharofil\b", "Charofil"),
    (r"\baxis\b", "Axis"),
    (r"\bgenetec\b", "Genetec"),
    (r"\bmilestone\b", "Milestone"),
    (r"\bjuniper\b", "Juniper"),
    (r"\bubiquiti\b|\bunifi\b", "Ubiquiti"),
    (r"\bmikrotik\b", "MikroTik"),
    (r"\bstarlink\b", "Starlink"),
    (r"\bsamsung\b", "Samsung"),
    (r"\btp-?link\b", "TP-Link"),
    (r"\bhikvision\b", "Hikvision"),
    (r"\bhanwha\b", "Hanwha"),
    (r"\beaton\b", "Eaton"),
    (r"\bvertiv\b|\bliebert\b", "Vertiv"),
    (r"\bred\s*hat\b|\brhel\b", "Red Hat"),
    (r"\bnutanix\b", "Nutanix"),
    (r"\bpure\s+storage\b", "Pure Storage"),
    (r"\bnetapp\b", "NetApp"),
    (r"\bcitrix\b", "Citrix"),
    (r"\bsophos\b", "Sophos"),
    (r"\bcheck\s*point\b", "Check Point"),
)


def _infer_vendor_from_text(text: str, default_vendor: str = "Proveedor") -> str:
    low = str(text or "").lower()
    if not low:
        return default_vendor
    for pat, label in _KNOWN_VENDOR_PATTERNS:
        if re.search(pat, low, re.IGNORECASE):
            return label
    return default_vendor


def _wml_local(tag: Any) -> str:
    s = str(tag or "")
    return s.rsplit("}", 1)[-1] if "}" in s else s


def _extract_wml_paragraph_text(p_elem: Any) -> str:
    """Extrae texto de un párrafo Word (<w:p>) incluyendo inserciones/hipervínculos/campos, sin duplicar <mc:Fallback> ni cajas embebidas."""
    chunks: List[str] = []

    def _walk(node: Any) -> None:
        loc = _wml_local(node.tag)
        if loc in ("del", "instrText", "delInstrText", "txbxContent", "tbl"):
            return
        if loc == "AlternateContent":
            choice = next((c for c in node if _wml_local(c.tag) == "Choice"), None)
            targets = [choice] if choice is not None else [c for c in node if _wml_local(c.tag) == "Fallback"]
            for tgt in targets:
                _walk(tgt)
            return
        if loc == "t":
            if node.text:
                chunks.append(node.text)
        elif loc == "noBreakHyphen":
            chunks.append("-")
        elif loc == "tab":
            chunks.append(" ")
        elif loc in ("br", "cr"):
            chunks.append("\n")
        for child in node:
            _walk(child)

    _walk(p_elem)
    txt = "".join(chunks).replace("\r", "").replace("\xa0", " ")
    return txt.strip()


def _extract_wml_cell_text(tc_elem: Any) -> str:
    """Extrae el texto directo de una celda <w:tc> sin absorber tablas anidadas ni cajas de texto flotantes."""
    para_texts: List[str] = []

    def _collect_cell_paras(node: Any) -> None:
        for child in node:
            loc = _wml_local(child.tag)
            if loc in ("tbl", "txbxContent"):
                continue
            if loc == "AlternateContent":
                choice = next((c for c in child if _wml_local(c.tag) == "Choice"), None)
                targets = [choice] if choice is not None else [c for c in child if _wml_local(c.tag) == "Fallback"]
                for tgt in targets:
                    _collect_cell_paras(tgt)
                continue
            if loc == "p":
                pt = _extract_wml_paragraph_text(child)
                if pt:
                    para_texts.append(pt)
            else:
                _collect_cell_paras(child)

    _collect_cell_paras(tc_elem)
    return "\n".join(para_texts).strip()


def _extract_wml_table_rows(tbl_elem: Any) -> List[List[str]]:
    """Extrae filas de una tabla Word (<w:tbl>) respetando gridSpan sin duplicar celdas combinadas."""
    rows_out: List[List[str]] = []

    def _collect_trs(node: Any) -> List[Any]:
        trs: List[Any] = []
        for child in node:
            loc = _wml_local(child.tag)
            if loc == "tr":
                trs.append(child)
            elif loc in ("sdt", "sdtContent"):
                trs.extend(_collect_trs(child))
        return trs

    def _collect_tcs(tr_node: Any) -> List[Any]:
        tcs: List[Any] = []
        for child in tr_node:
            loc = _wml_local(child.tag)
            if loc == "tc":
                tcs.append(child)
            elif loc in ("sdt", "sdtContent"):
                tcs.extend(_collect_tcs(child))
        return tcs

    for tr in _collect_trs(tbl_elem):
        tcs = _collect_tcs(tr)
        if not tcs:
            continue
        row_cells: List[str] = []
        for tc in tcs:
            c_txt = _extract_wml_cell_text(tc)
            grid_span = 1
            tc_pr = next((c for c in tc if _wml_local(c.tag) == "tcPr"), None)
            if tc_pr is not None:
                gs_el = next((c for c in tc_pr if _wml_local(c.tag) == "gridSpan"), None)
                if gs_el is not None:
                    val_attr = gs_el.attrib.get(f"{{{_WML_NS}}}val") or gs_el.attrib.get("val")
                    try:
                        grid_span = max(1, min(64, int(val_attr)))
                    except (TypeError, ValueError):
                        grid_span = 1
            if len(tcs) == 1:
                row_cells.append(c_txt)
            else:
                row_cells.append(c_txt)
                if grid_span > 1:
                    row_cells.extend([""] * (grid_span - 1))
        if any(c.strip() for c in row_cells):
            rows_out.append(row_cells)
    return rows_out


def _walk_wml_container(
    elem: Any,
    tables_out: List[List[List[str]]],
    paras_out: List[str],
    in_table: bool = False,
) -> None:
    """Recorre contenedores Word en orden de documento, incluyendo cuadros de texto (<w:txbxContent>), SDTs y tablas anidadas."""
    for child in elem:
        loc = _wml_local(child.tag)
        if loc == "AlternateContent":
            choice = next((c for c in child if _wml_local(c.tag) == "Choice"), None)
            targets = [choice] if choice is not None else [c for c in child if _wml_local(c.tag) == "Fallback"]
            for tgt in targets:
                _walk_wml_container(tgt, tables_out, paras_out, in_table=in_table)
        elif loc == "tbl":
            tbl_rows = _extract_wml_table_rows(child)
            if tbl_rows:
                tables_out.append(tbl_rows)
            _walk_wml_container(child, tables_out, paras_out, in_table=True)
        elif loc == "txbxContent":
            _walk_wml_container(child, tables_out, paras_out, in_table=False)
        elif loc == "p":
            if not in_table:
                pt = _extract_wml_paragraph_text(child)
                if pt:
                    paras_out.append(pt)
            _walk_wml_container(child, tables_out, paras_out, in_table=in_table)
        else:
            _walk_wml_container(child, tables_out, paras_out, in_table=in_table)


def _extract_docx_quote_content(content: bytes) -> Tuple[List[List[List[str]]], str]:
    """
    Extrae todas las tablas (incluyendo tablas dentro de cuadros de texto, SDTs, tablas anidadas y encabezados/pies)
    y párrafos fuera de tabla de un documento Word (.docx).
    """
    _validate_office_zip_safety(content)
    doc = docx.Document(io.BytesIO(content))
    tables_out: List[List[List[str]]] = []
    paras_out: List[str] = []

    if doc.element.body is not None:
        _walk_wml_container(doc.element.body, tables_out, paras_out, in_table=False)

    seen_parts: set = set()
    for sec in doc.sections:
        for hf in (
            sec.header,
            sec.first_page_header,
            sec.even_page_header,
            sec.footer,
            sec.first_page_footer,
            sec.even_page_footer,
        ):
            try:
                if hf is None or hf.is_linked_to_previous:
                    continue
                pname = str(hf.part.partname)
                if pname in seen_parts:
                    continue
                seen_parts.add(pname)
                _walk_wml_container(hf._element, tables_out, paras_out, in_table=False)
            except Exception:
                continue

    return tables_out, "\n".join(paras_out)


def _extract_docx_media_parts(content: bytes, max_images: int = 6) -> List[Dict[str, Any]]:
    """Extrae imágenes raster embebidas en word/media/* de un .docx para respaldo multimodal con IA."""
    media_cands: List[Tuple[int, str, bytes]] = []
    try:
        from PIL import Image
    except ImportError:
        Image = None

    try:
        with zipfile.ZipFile(io.BytesIO(content), "r") as zf:
            for name in zf.namelist():
                low = name.lower()
                if not low.startswith("word/media/") or not low.endswith(_DOCX_MEDIA_EXTS):
                    continue
                try:
                    info = zf.getinfo(name)
                    if info.file_size <= 0 or info.file_size > 15 * 1024 * 1024:
                        continue
                    raw = zf.read(name)
                    area = len(raw)
                    enc_ext = low
                    enc_bytes = raw
                    if Image is not None:
                        with Image.open(io.BytesIO(raw)) as im:
                            w, h = im.size
                            area = w * h
                            if w < 120 or h < 80:
                                continue
                            if low.endswith((".tif", ".tiff", ".bmp", ".gif")) or max(w, h) > 1800:
                                conv = im.convert("RGB") if im.mode not in ("RGB", "L") else im
                                if max(conv.size) > 1800:
                                    conv.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
                                buf = io.BytesIO()
                                conv.save(buf, format="JPEG", quality=88, optimize=True)
                                enc_bytes = buf.getvalue()
                                enc_ext = "image.jpg"
                    media_cands.append((area, enc_ext, enc_bytes))
                except Exception:
                    continue
    except Exception:
        return []

    if not media_cands:
        return []
    media_cands.sort(key=lambda x: x[0], reverse=True)
    return [_encode_image_media_part(ext_name, img_b) for _, ext_name, img_b in media_cands[:max_images]]


def _render_pdf_media_parts(content: bytes, max_pages: int = 6) -> List[Dict[str, Any]]:
    """Renderiza páginas clave de un PDF a JPEG con pypdfium2 para respaldo multimodal cuando el texto no es extraíble."""
    media_parts: List[Dict[str, Any]] = []
    try:
        import pypdfium2 as pdfium
        from PIL import Image
    except ImportError:
        return media_parts

    pdf = None
    try:
        pdf = pdfium.PdfDocument(content)
        for idx in range(min(len(pdf), max_pages)):
            try:
                bitmap = pdf[idx].render(scale=1.75)
                pil_img = bitmap.to_pil()
                if pil_img.mode != "RGB":
                    pil_img = pil_img.convert("RGB")
                if max(pil_img.size) > 1800:
                    pil_img.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                pil_img.save(buf, format="JPEG", quality=88, optimize=True)
                media_parts.append({
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": base64.b64encode(buf.getvalue()).decode("ascii"),
                    }
                })
            except Exception:
                continue
    except Exception:
        return []
    finally:
        if pdf is not None:
            try:
                pdf.close()
            except Exception:
                pass
    return media_parts


def _encode_image_media_part(filename: str, content: bytes) -> Dict[str, Any]:
    low = (filename or "").lower()
    mime = "image/png"
    if low.endswith((".jpg", ".jpeg")):
        mime = "image/jpeg"
    elif low.endswith(".webp"):
        mime = "image/webp"
    elif low.endswith(".gif"):
        mime = "image/gif"
    elif low.endswith(".bmp"):
        mime = "image/bmp"
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(content).decode("ascii")}}


def _extract_pdf_text(content: bytes) -> str:
    if PdfReader is not None:
        try:
            reader = PdfReader(io.BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
            return _sanitize_pdf_quote_text("\n".join(pages))
        except Exception:
            pass
    return _sanitize_pdf_quote_text(content.decode("latin1", errors="ignore"))


def detect_currency_from_text(text: str, sample_prices: List[float] = None) -> str:
    """
    Detecta automáticamente si un documento de proveedor está en MXN (Moneda Nacional) o USD (Dólares).
    """
    up = text.upper()
    mxn_score = len(re.findall(r"\b(?:MXN|PESOS|MONEDA\s+NACIONAL|M\.N\.|IVA\s+16%|16%\s+IVA|RFC|REGIMEN|RÉGIMEN)\b", up))
    usd_score = len(re.findall(r"\b(?:USD|US\$|DOLARES|DÓLARES|DLLS)\b", up))

    if mxn_score > usd_score:
        return "MXN"
    if usd_score > mxn_score:
        return "USD"

    if sample_prices:
        avg_p = sum(sample_prices) / len(sample_prices)
        if avg_p > 18000:
            return "MXN"
        if 100 <= avg_p <= 8000:
            return "USD"

    return "MXN"


def _is_noise_or_email_line(ln: str) -> bool:
    """
    Filtra cabeceras de correo, direcciones postales/fiscales (RFC, Ciudad Juárez, CP, Teléfono),
    metadatos de tabla de Dell ('Entrega estimada si se compra hoy', 'Módulo Descripción SKU') y pies de página.
    """
    s = ln.strip()
    if not s or len(s) < 2:
        return True
    low = s.lower()

    # Si la línea es únicamente un número entero suelto (ej. "1", "4" de columna de cantidad o página)
    if re.match(r"^[0-9]{1,3}$", s):
        return True

    noise_prefixes = (
        "de:", "from:", "para:", "to:", "cc:", "cco:", "bcc:", "asunto:", "subject:",
        "fecha:", "date:", "enviado:", "sent:", "página ", "pagina ", "page ",
        "http://", "https://", "www.", "aviso de privacidad", "confidencial",
        "términos y condiciones", "terminos y condiciones", "atentamente",
        "saludos", "estimado", "gracias por elegir", "dell inc", "todos los derechos",
        "entrega estimada si se compra", "módulo descripción sku", "modulo descripcion sku",
        "descripción sku tipo", "número de identificación fiscal", "numero de identificacion fiscal",
        "régimen tributario", "regimen tributario", "régimen fiscal", "regimen fiscal",
        "teléfono:", "telefono:", "tel:", "rfc:", "mtn040706lva", "facturar a:", "enviar a:",
        "dirección de envío", "direccion de envio", "dirección de facturación",
        "vendedor:", "representante de ventas", "validez de la oferta", "fecha de vencimiento",
        "n.º de presupuesto", "no. de presupuesto", "número de presupuesto", "numero de presupuesto",
        "propuesta de dell", "cotización dell", "quote number", "quote id",
    )
    if low.startswith(noise_prefixes):
        return True

    # Filtrar líneas de dirección postal de MTnet o clientes (ej. "32472, CHH. CIUDAD JUAREZ", "México")
    if any(k in low for k in [
        "ciudad juarez", "ciudad juárez", "chh.", "chihuahua", "guadalajara",
        "mtn040706lva", "4146967", "identificación fiscal", "régimen tributario",
        "entrega estimada si se compra", "módulo descripción sku",
    ]):
        if not re.search(r"\b(?:PowerEdge|NVIDIA|Precision|Latitude|OptiPlex|Dell\s+Pro|Xeon|ProSupport)\b", s, re.IGNORECASE):
            return True

    if low in ("méxico", "mexico", "componentes", "opciones", "resumen", "detalles", "cantidad", "precio unitario", "subtotal", "total"):
        return True

    # Líneas que son correos electrónicos
    if "@" in s and any(dom in low for dom in ["@dell.com", "@mtnet.com", "@mtnmx.com", "@gmail.com", "@outlook.com", ".gob.mx"]):
        if not re.search(r"\$\s*[0-9]{1,3}(?:,[0-9]{3})+", s):
            return True

    if re.match(r"^[A-Za-z0-9_\-]+\.(?:pdf|xlsx|xlsm|docx|pptx|zip)$", s, re.IGNORECASE):
        return True
    if re.match(r"^XE-cumplimiento-anexo", s, re.IGNORECASE):
        return True

    return False


def _extract_sku_from_block(title: str, specs: List[str], quote_id: str, fallback_idx: int) -> str:
    """
    Extrae el SKU / Número de Parte verdadero de un producto o licencia:
    - Busca primero códigos entre corchetes o formato Dell SKU: `210-BNYH`, `731-AI7007`, `P3CMI60`, `210-BGLV`.
    - Luego modelos explícitos (`XE7745`, `R760xs`, `T560`, `QBT1250`, `PW514261`, `PC14255`).
    - NUNCA devuelve el folio de presupuesto (`3000208240853.1`).
    """
    combined = title + "\n" + "\n".join(specs)
    if quote_id:
        combined = combined.replace(quote_id, "")

    # 1. Buscar modelo de hardware conocido en el título principal primero (ej. XE7745, R760xs, T560, QBT1250, PW514261, PC14255)
    m_hw = re.search(r"\b(XE[0-9]{4}|R[0-9]{3,4}[a-z]{0,2}|T[0-9]{3,4}|QBT[0-9]{4}|PW[0-9]{6}|PC[0-9]{5}|P[0-9]{4}H|DS[0-9]{4}-[A-Z]{2}|ZD[0-9]{3}[a-z]?|M[0-9]{3}[A-Z]{2})\b", title)
    if m_hw:
        return m_hw.group(1)

    # 2. Buscar SKU base en línea "Base PowerEdge ... 210-XXXX"
    m_base = re.search(r"Base\s+[^\n]*?\b([0-9]{3}-[A-Z0-9]{4})\b", combined, re.IGNORECASE)
    if m_base:
        return m_base.group(1)

    # 3. Buscar códigos de parte compuestos o SKU Dell (ej. 731-AI7007+P3CMI60, 210-BNYH, 210-BGLV)
    m_comp = re.search(r"\b([0-9]{3}-[A-Z0-9]{4,8}(?:\+[A-Z0-9]{4,10})?)\b", combined)
    if m_comp:
        return m_comp.group(1)

    # 4. Buscar cualquier SKU alfanumérico con uno o múltiples guiones o letras+números (excluyendo fechas, CP y teléfonos)
    for token in re.findall(r"\b([A-Z0-9]{1,8}(?:-[A-Za-z0-9]{1,10}){1,5}|[A-Z]{2,5}[0-9]{3,6}[A-Z0-9]*)\b", combined):
        if token.upper() in ("MTN040706LVA", "UTF-8", "RAID-5", "DDR5-5600", "ON-PREM"):
            continue
        if re.match(r"^[0-9\-]+$", token):
            continue
        return token

    return f"SKU-{fallback_idx:02d}"


def _clean_product_title(raw_title: str, specs: List[str]) -> str:
    """
    Limpia el título de una partida para eliminar prefijos como 'Modelo: 1', 'Modelo: 4',
    números de fila ('1. ', '2. **') o fragmentos de dirección postal.
    """
    t = raw_title.strip()
    t = re.sub(r"^Modelo\s*:\s*[0-9]{1,3}\s*$", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"^Modelo\s*:\s*", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"^(?:[0-9]{1,2}\.[0-9]{1,2}\.?|[0-9]{1,2}\.)\s*\*{0,2}\s*", "", t).strip()
    t = re.sub(r"^[0-9]{1,2}\s+(?=[A-ZÁÉÍÓÚÑ])", "", t).strip()
    t = re.sub(r"\b(?:Cantidad|Cant\.?|Qty|Precio\s+unitario|Precio|Importe|Total|Subtotal)\s*:?\s*[0-9.,$]*", "", t, flags=re.IGNORECASE).strip(" -–|:,\t*")

    # Si el título quedó vacío o era solo un número o dirección, promover la primera línea técnica real de specs
    if not t or re.match(r"^[0-9.,\s$]+$", t) or _is_noise_or_email_line(t):
        for idx, sp in enumerate(specs):
            sp_clean = re.sub(r"^[0-9]{1,2}\.\s*\*{0,2}\s*", "", sp.strip(" -•*")).strip()
            if sp_clean and not _is_noise_or_email_line(sp_clean) and len(sp_clean) > 4:
                t = sp_clean
                specs.pop(idx)
                break

    # Limpiar corchetes truncados al final (ej. "PowerEdge XE7745 [PowerEdge XE7745 -")
    t = re.sub(r"\[[^\]]*$", "", t).strip(" -–|:,")
    return t or "Partida de Equipamiento / Licenciamiento"


def _synthesize_dell_server_specs(comp_text: str, is_en: bool = False) -> str:
    """
    Sintetiza de 30 a 50 líneas individuales de componentes de Dell (procesadores, RAM, discos, GPUs,
    fuentes, iDRAC, garantías) en viñetas ejecutivas limpias para preventa e ingeniería.
    """
    bullets = []

    # 1. Procesadores
    if "9655" in comp_text:
        if is_en:
            bullets.append("• Processors: 2× AMD EPYC 9655 (96 cores / 192 threads @ 2.60 GHz, 384 MB L3 cache, 400W each - Total 192 cores / 384 threads)")
        else:
            bullets.append("• Procesadores: 2× AMD EPYC 9655 (96 núcleos / 192 hilos a 2.60 GHz, 384 MB caché L3, 400 W c/u - Total 192 núcleos / 384 hilos)")
    else:
        procs = re.findall(r"(AMD[ \t]+EPYC[ \t]+[0-9]{4}[A-Za-z0-9\-]*[^\n\|;\[\]]{0,70}|Intel[ \t]+Xeon[ \t]+[A-Za-z0-9\-\t \+\.,/]{3,70})", comp_text, re.IGNORECASE)
        m_cpu_q = re.search(r"(?:^|\n)\s*(\d)\s*[x×]\s*(?:Processor|Additional\s+Processor|Procesador|AMD[ \t]+EPYC|Intel[ \t]+Xeon)\b", comp_text, re.IGNORECASE)
        cpu_count = int(m_cpu_q.group(1)) if m_cpu_q else len(re.findall(r"(?:Processor|Additional\s+Processor|Procesador)\b", comp_text, re.IGNORECASE))
        if procs:
            p_lbl = "Processors" if is_en else "Procesadores"
            best_p = max(procs, key=lambda x: (any(k in x.lower() for k in ("ghz", "c/", "core", "mb")), len(x)))
            p_clean = re.sub(r"[ \t]{2,}", " ", best_p).strip(" -–|,")
            p_clean = re.sub(r"\s+[0-9]{1,2}$", "", p_clean).strip()[:95]
            bullets.append(f"• {p_lbl}: {max(1, min(4, cpu_count)) if cpu_count else 2}× {p_clean}")

    # 2. Memoria RAM
    if re.search(r"768\s*GB|12\s*[x×]\s*64\s*GB", comp_text, re.IGNORECASE):
        if is_en:
            bullets.append("• Memory: 768 GB DDR5 RDIMM @ 6400 MT/s (12× 64 GB Dual-Rank, performance optimized)")
        else:
            bullets.append("• Memoria RAM: 768 GB DDR5 RDIMM a 6400 MT/s (12 módulos de 64 GB en doble rango, optimizada para rendimiento)")
    else:
        ram_lines = [
            ln.strip() for ln in comp_text.splitlines()
            if re.search(r"[0-9]{1,4}\s*GB\s*(?:de\s+)?(?:Appliance\s+)?(?:RDIMM|LRDIMM|UDIMM|DDR[45])", ln, re.IGNORECASE)
        ]
        if ram_lines:
            rln = ram_lines[0]
            mem_sz_m = re.search(r"([0-9]{1,4})\s*GB\b", rln, re.IGNORECASE)
            sz = int(mem_sz_m.group(1)) if mem_sz_m else 64
            spd_m = re.search(r"([0-9]{4})\s*MT/s", rln, re.IGNORECASE) or re.search(r"([0-9]{4})\s*MT/s", comp_text, re.IGNORECASE)
            spd = spd_m.group(1) if spd_m else "5600"
            m_cnt = (
                re.search(r"^\s*([0-9]{1,3})\s*[x×]\b", rln)
                or re.search(r"\b([0-9]{1,3})\s*[x×]\s*" + str(sz) + r"\s*GB", rln, re.IGNORECASE)
                or re.search(r"^\s*([0-9]{1,3})\s+(?=" + str(sz) + r"\s*GB)", rln, re.IGNORECASE)
                or re.search(r"\s([0-9]{1,3})\s*$", re.sub(r"\[[^\]]+\]|\$\s*[0-9.,]+", "", rln).strip())
            )
            cnt = int(m_cnt.group(1)) if (m_cnt and 1 <= int(m_cnt.group(1)) <= 64) else 1
            tot = sz * cnt
            ddr_gen = "DDR4" if int(spd) < 4000 else "DDR5"
            if is_en:
                bullets.append(f"• Memory: {tot} GB {ddr_gen} RDIMM @ {spd} MT/s ({cnt}× {sz} GB)")
            else:
                bullets.append(f"• Memoria RAM: {tot} GB {ddr_gen} RDIMM a {spd} MT/s ({cnt} módulos de {sz} GB)")

    # 3. GPUs
    if "RTX PRO 6000" in comp_text or "RTX 6000" in comp_text:
        if is_en:
            bullets.append("• GPU Acceleration: 4× NVIDIA RTX PRO 6000 Blackwell Server Edition PCIe (96 GB GDDR7 per GPU, with 600W CEM cables)")
        else:
            bullets.append("• Aceleración Gráfica: 4× NVIDIA RTX PRO 6000 Blackwell Server Edition PCIe (96 GB GDDR7 por GPU, con cables CEM de 600W)")
    elif "GPU" in comp_text or "NVIDIA" in comp_text:
        gpu_matches = re.findall(r"(?:(\d{1,2})\s*[x×]\s*)?(NVIDIA\s+(?:L40S|L4|H100|H200|B200|A100|A16|T4|RTX)[^\n\|;\[\]]{0,55})", comp_text, re.IGNORECASE)
        if gpu_matches:
            g_q, g_nm = gpu_matches[0]
            lbl = "GPU Acceleration" if is_en else "Aceleración Gráfica"
            bullets.append(f"• {lbl}: {(g_q + '× ') if g_q else ''}{g_nm.strip()}")

    # 4. Almacenamiento Primario, RAID y Arranque
    if "7,68 TB" in comp_text or "7.68 TB" in comp_text:
        m_drv = re.search(r"(\d{1,2})\s*[x×]?\s*[^\n]*?7[.,]68\s*TB", comp_text, re.IGNORECASE)
        dc = f"{m_drv.group(1)}× " if m_drv else ""
        if is_en:
            bullets.append(f"• Storage: {dc}NVMe Read Intensive 7.68 TB SSDs" + (" + BOSS-N1 RAID 1" if "BOSS" in comp_text else ""))
        else:
            bullets.append(f"• Almacenamiento: {dc}SSD NVMe Read Intensive 7.68 TB" + (" + Controladora BOSS-N1 RAID 1" if "BOSS" in comp_text else ""))
    else:
        drv_lines = [
            ln.strip() for ln in comp_text.splitlines()
            if "boss" not in ln.lower()
            and "no hard drive" not in ln.lower()
            and re.search(r"(?:[0-9]+(?:[.,][0-9]+)?\s*(?:TB|GB)\s+(?:Enterprise\s+)?(?:NVMe|SSD|SAS|SATA|Hot-Plug)|(?:NVMe|SAS|SATA)\s+[0-9]+(?:[.,][0-9]+)?\s*(?:TB|GB))", ln, re.IGNORECASE)
        ]
        perc_m = re.search(r"(PERC\s+H[0-9]{3,4}[A-Za-z]?)", comp_text, re.IGNORECASE)
        if drv_lines or perc_m or "BOSS" in comp_text:
            parts_st = []
            for dln in drv_lines[:2]:
                d_qty_m = re.search(r"^\s*(\d{1,3})\s*[x×]\b|\b(\d{1,3})\s*[x×]\s*[0-9]+(?:[.,][0-9]+)?\s*(?:TB|GB)", dln, re.IGNORECASE)
                d_nm_m = re.search(r"([0-9]+(?:[.,][0-9]+)?\s*(?:TB|GB)[^\n\|;\[\]]{0,52})", dln, re.IGNORECASE)
                if d_nm_m:
                    dq = (d_qty_m.group(1) or d_qty_m.group(2)) if d_qty_m else ""
                    d_nm_c = re.sub(r"\s+[0-9]{1,2}$", "", d_nm_m.group(1).strip()).strip()
                    parts_st.append(f"{dq + '× ' if dq else ''}{d_nm_c}")
            if perc_m:
                parts_st.append(perc_m.group(1).upper())
            if "BOSS" in comp_text:
                parts_st.append("BOSS-N1 M.2 RAID 1")
            if parts_st:
                lbl = "Storage & RAID" if is_en else "Almacenamiento y RAID"
                bullets.append(f"• {lbl}: {' + '.join(parts_st)}")

    # 5. Red
    if "Broadcom 57608" in comp_text or "ConnectX-6" in comp_text or any(k in comp_text.lower() for k in ("ocp 3.0", "25gbe", "100gbe", "sfp28", "10gbe")):
        nics = re.findall(r"((?:Broadcom|Intel|NVIDIA\s+ConnectX|Mellanox)[^\n\|;\[\]]{5,60}(?:25GbE|100GbE|10GbE|SFP28|QSFP\d*|OCP\s*3\.0)[^\n\|;\[\]]{0,25})", comp_text, re.IGNORECASE)
        if nics:
            lbl = "Networking" if is_en else "Conectividad de Red"
            bullets.append(f"• {lbl}: " + " + ".join(dict.fromkeys(n.strip()[:65] for n in nics[:3])))

    # 6. Energía y Chasis
    if any(k in comp_text.lower() for k in ("titanium", "platinum", "3200 w", "power supply", "fuente", "readyrails", "hot-plug")):
        psu_m = re.search(r"((?:Dual|Octo|Single|Redundant)[^\n\|;\[\]]{0,55}(?:Titanium|Platinum|\d{3,4}\s*W\b|Power\s+Supply)[^\n\|;\[\]]{0,25})", comp_text, re.IGNORECASE)
        if psu_m:
            lbl = "Power & Rack" if is_en else "Energía y Chasis"
            psu_clean = re.sub(r"^\s*\d+[x×]\s*", "", psu_m.group(1).strip())
            extra_r = " + ReadyRails" if "readyrail" in comp_text.lower() else ""
            bullets.append(f"• {lbl}: {psu_clean}{extra_r}")

    # 7. Gestión y Sistema Operativo
    if "iDRAC" in comp_text or "Ubuntu" in comp_text or "VMware" in comp_text or "Red Hat" in comp_text or "Windows Server" in comp_text:
        mg = []
        id_m = re.search(r"(iDRAC\s*(?:9|10)\s*(?:Datacenter|Enterprise)?)", comp_text, re.IGNORECASE)
        if id_m:
            mg.append(id_m.group(1).strip())
        os_m = re.search(r"(Ubuntu\s+Server[^\n\|;\[\]]{0,35}|Windows\s+Server[^\n\|;\[\]]{0,35}|VMware\s+vSphere[^\n\|;\[\]]{0,35}|Red\s+Hat[^\n\|;\[\]]{0,35})", comp_text, re.IGNORECASE)
        if os_m:
            mg.append(os_m.group(1).strip())
        if mg:
            lbl = "Management & OS" if is_en else "Gestión y SO"
            bullets.append(f"• {lbl}: {' + '.join(mg)}")

    # 8. Garantía y Servicios
    if "ProSupport" in comp_text or "ProDeploy" in comp_text:
        ps_m = re.search(r"(\d+\s*(?:Years?|Años?)\s*ProSupport[^\n\|;\[\]]{0,55}|ProSupport[^\n\|;\[\]]{0,55})", comp_text, re.IGNORECASE)
        pd_m = re.search(r"(ProDeploy[^\n\|;\[\]]{0,55})", comp_text, re.IGNORECASE)
        srv_p = [m.group(1).strip() for m in (ps_m, pd_m) if m]
        if srv_p:
            lbl = "Warranty & Services" if is_en else "Garantía y Servicios"
            bullets.append(f"• {lbl}: {' + '.join(srv_p)}")

    return "\n".join(bullets)


_NON_SERVER_ANCHOR_RE = re.compile(
    r"\b(?:powerstore|powervault|powerscale|powerprotect|powerswitch|catalyst|nexus|fortigate|"
    r"switch|router|firewall|ups|apc|no[\-\s]*break|monitor|laptop|latitude|optiplex|"
    r"workstation|impresora|printer|scanner|esc[aá]ner|c[aá]mara|camera|irisity|genetec|milestone|veeam)\b",
    re.IGNORECASE,
)

_SERVER_COMPONENT_SUBLINE_RE = re.compile(
    r"\b(?:rail|readyrail|bezel|riser|cable|cord|power\s+supply|psu\b|prosupport|prodeploy|"
    r"onsite|warranty|garant[ií]a|heatsink|thermal|tpm\b|trusted\s+platform|idrac|boss-|perc\b|"
    r"rdimm|lrdimm|udimm|ddr[45]|dimm\b|nvme|ssd\b|hdd\b|hard\s+drive|xeon|epyc|processor|"
    r"procesador|broadcom|mellanox|connectx|nic\b|adapter|motherboard|tarjeta\s+madre|fan\b|"
    r"shroud|os\s+media|system\s+doc|regulatory|eccn|shipping|cma\b|backplane)\b",
    re.IGNORECASE,
)

_DELL_COMPONENT_SKU_PREFIX_RE = re.compile(
    r"^(?:321|325|329|330|338|340|343|350|370|379|384|385|400|403|405|412|450|461|470|490|540|555|610|618|619|634|750|770|800|812|865|891)-[A-Z0-9]{3,}",
    re.IGNORECASE,
)


def _is_server_anchor_text(desc: str, sku: str = "") -> bool:
    """Detecta si una partida representa el chasis/base principal de un servidor físico."""
    head = str(desc or "").splitlines()[0].strip()
    d = head.lower()
    s = str(sku or "").strip().upper()
    if not d:
        return False
    if _NON_SERVER_ANCHOR_RE.search(d):
        return False
    is_srv_model = bool(
        re.search(
            r"\b(?:poweredge|proliant|thinksystem|ucs\s*[cb]\d+|servidor|xe\d{4}|mx\d{3}c?|hs\d{4}|c6\d{3})\b",
            d,
        )
        or (
            re.search(r"\bserver\b", d)
            and not re.search(
                r"\b(?:windows\s+server|ubuntu\s+server|sql\s+server|server\s+edition|server\s+cal|license|licencia)\b",
                d,
            )
        )
    )
    if not is_srv_model:
        return False
    has_base_flag = bool(re.search(r"\b(?:server\s+base|base|chasis\s+base)\b", d)) or s.startswith("210-")
    if has_base_flag:
        return True
    if _SERVER_COMPONENT_SUBLINE_RE.search(d):
        return False
    return True


def _is_server_component_item(it: Dict[str, Any], anchor_it: Dict[str, Any]) -> bool:
    """Indica si una partida desglosada con o sin costo pertenece al servidor abierto `anchor_it`."""
    desc = str(it.get("description") or "").strip()
    head = desc.splitlines()[0].strip()
    d = head.lower()
    s = str(it.get("part_number") or "").strip().upper()
    if not d:
        return False
    if _is_server_anchor_text(desc, s):
        return False
    if s.startswith("210-") or _NON_SERVER_ANCHOR_RE.search(d):
        return False

    # No mezclar monedas distintas si ambos tienen precio no nulo
    a_usd = float(anchor_it.get("base_cost_usd") or 0.0)
    a_mxn = float(anchor_it.get("base_cost_mxn") or 0.0)
    i_usd = float(it.get("base_cost_usd") or 0.0)
    i_mxn = float(it.get("base_cost_mxn") or 0.0)
    if (a_usd > 0 and i_mxn > 0 and i_usd == 0) or (a_mxn > 0 and i_usd > 0 and i_mxn == 0):
        return False

    # Respetar servicios de implementación en sitio/viáticos de MTnet fuera del servidor OEM
    if str(it.get("cost_type") or "") in ("MT Service", "Travel Expenses", "Inst. Specialized", "Inst. Conduit", "Inst. SCS"):
        if not any(k in d for k in ("prosupport", "prodeploy", "warranty", "garant")):
            return False

    if _DELL_COMPONENT_SKU_PREFIX_RE.match(s):
        return True

    return bool(
        re.search(
            r"\b(?:xeon|epyc|processor|additional\s+processor|procesador|heatsink|thermal|"
            r"rdimm|lrdimm|udimm|ddr[45]|dimm|memory\s+(?:capacity|config|dimm)|memoria\s+ram|"
            r"nvme|enterprise\s+ssd|sas\b|sata\b|hard\s+drive|hdd|ssd|u\.[23]|e3\.s|m\.2|perc\b|hba\b|boss|boot\s+optimized|raid|backplane|"
            r"nvidia|rtx|tesla|l40?s?|h100|h200|a100|gpu|riser|pcie\s+riser|chassis|chasis|bezel|tpm|trusted\s+platform|readyrails|rack\s+rails|rails|cma|fan\b|"
            r"ocp\b|broadcom|mellanox|connectx|x710|e810|qlogic|emulex|25gbe|10gbe|100gbe|sfp28|qsfp|network\s+daughter|network\s+adapter|adapter|nic\b|"
            r"power\s+supply|psu\b|titanium|platinum|fuente\s+de\s+poder|power\s+cord|cable\s+de\s+alimentaci[oó]n|c13|c19|"
            r"idrac|openmanage|bmc|ubuntu\s+server|windows\s+server|red\s+hat|rhel|vmware\s+esxi|os\s+media|system\s+doc|regulatory|eccn|shipping|"
            r"prosupport|prodeploy|next\s+business\s+day|4[\-\s]?hour|mission\s+critical|onsite\s+service|kyhd|keep\s+your\s+hard\s+drive|garant[ií]a|warranty|"
            r"base\b)\b",
            d,
        )
    )


def _extract_server_base_title(desc: str, is_en: bool = False) -> str:
    """Construye el título ejecutivo limpio de la base del servidor consolidado."""
    head = str(desc or "").splitlines()[0].strip()
    head = re.sub(r"^(?:[0-9]{1,2}\.[0-9]{1,2}\.?|[0-9]{1,2}\.)\s*", "", head).strip()
    head = re.sub(r"\[[^\]]+\]", "", head).strip(" -–|,:")
    head = re.sub(r"\b(?:server\s+base|chasis\s+base|configuraci[oó]n\s+base)\b", "", head, flags=re.IGNORECASE).strip(" -–|,:")
    head = re.sub(r"\s{2,}", " ", head).strip()
    if "poweredge" in head.lower() and not head.lower().startswith(("servidor", "dell", "server")):
        return f"Server Dell {head}" if is_en else f"Servidor Dell {head}"
    return head or ("Server Dell PowerEdge" if is_en else "Servidor Dell PowerEdge")


def _reconcile_sub_costs(sub_costs: List[Dict[str, Any]], target_total: float) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Normaliza montos a 2 decimales ajustando centavos al mayor componente y genera fórmula Excel =a+b+..."""
    clean_subs = [
        {"label": str(sc.get("label") or "Componente").strip()[:65], "amount": round(float(sc.get("amount") or 0.0), 2)}
        for sc in sub_costs
        if float(sc.get("amount") or 0.0) > 0
    ]
    if not clean_subs:
        return [], None
    sum_s = round(sum(c["amount"] for c in clean_subs), 2)
    diff = round(target_total - sum_s, 2)
    if 0.0 < abs(diff) <= max(1.0, target_total * 0.01):
        max_i = max(range(len(clean_subs)), key=lambda idx: clean_subs[idx]["amount"])
        clean_subs[max_i]["amount"] = round(clean_subs[max_i]["amount"] + diff, 2)
    formula = ("=" + "+".join(f"{c['amount']:.2f}" for c in clean_subs)) if len(clean_subs) > 1 else None
    return clean_subs, formula


def _consolidate_itemized_server_groups(items: List[Dict[str, Any]], is_en: bool = False) -> List[Dict[str, Any]]:
    """
    Si una cotización viene desglosada renglón por renglón para un servidor (ej. Dell PowerEdge con
    Base, CPU, RAM, discos, NIC, PSU, iDRAC y ProSupport en partidas separadas con costo propio):
    - Consolida todo el bloque bajo 1 sola partida de servidor.
    - Calcula el costo proporcional por servidor de cada componente, lo guarda en sub_costs_usd / sub_costs_mxn
      con fórmula (=c1+c2+...) y actualiza base_cost_usd / base_cost_mxn exacto.
    - Genera el resumen ejecutivo de la base + viñetas técnicas (_synthesize_dell_server_specs).
    """
    if not items or len(items) < 2:
        return items

    groups: List[Tuple[bool, List[Dict[str, Any]]]] = []
    active_srv: Optional[List[Dict[str, Any]]] = None

    for it in items:
        desc = str(it.get("description") or "")
        sku = str(it.get("part_number") or "")
        if _is_server_anchor_text(desc, sku):
            if active_srv is not None:
                groups.append((True, active_srv))
            active_srv = [it]
        elif active_srv is not None and _is_server_component_item(it, active_srv[0]):
            active_srv.append(it)
        else:
            if active_srv is not None:
                groups.append((True, active_srv))
                active_srv = None
            groups.append((False, [it]))

    if active_srv is not None:
        groups.append((True, active_srv))

    consolidated: List[Dict[str, Any]] = []
    for is_srv, grp in groups:
        if not is_srv or len(grp) == 1:
            consolidated.extend(grp)
            continue

        anchor = dict(grp[0])
        srv_qty = max(1.0, float(anchor.get("qty") or 1.0))
        a_usd = float(anchor.get("base_cost_usd") or 0.0)
        a_mxn = float(anchor.get("base_cost_mxn") or 0.0)

        # Si la cabecera venía en $0 y cant=1 pero el Base/ProSupport interno indica cantidad real de nodos
        if a_usd == 0 and a_mxn == 0 and srv_qty == 1.0:
            for c_it in grp[1:]:
                cd_l = str(c_it.get("description") or "").lower()
                cq_c = float(c_it.get("qty") or 1.0)
                if cq_c > 1 and any(k in cd_l for k in ("base", "chassis", "idrac", "prosupport")):
                    srv_qty = cq_c
                    anchor["qty"] = srv_qty
                    break

        tot_usd_raw = sum(float(it.get("qty") or 1.0) * float(it.get("base_cost_usd") or 0.0) for it in grp)
        tot_mxn_raw = sum(float(it.get("qty") or 1.0) * float(it.get("base_cost_mxn") or 0.0) for it in grp)
        use_usd = tot_usd_raw > 0 and tot_mxn_raw <= 0

        sub_costs: List[Dict[str, Any]] = []
        synth_lines: List[str] = []
        pns_seen: List[str] = []
        base_210_sku = ""

        for idx_g, it in enumerate(grp):
            raw_d = str(it.get("description") or "").strip()
            pn = str(it.get("part_number") or "").strip()
            if pn and pn.upper() not in ("S/N", "N/A") and not pn.upper().startswith("SKU-"):
                pns_seen.append(pn)
                if pn.upper().startswith("210-") and not base_210_sku:
                    base_210_sku = pn

            c_qty = max(1.0, float(it.get("qty") or 1.0))
            per_srv_qty = c_qty / srv_qty
            if abs(per_srv_qty - round(per_srv_qty)) < 0.01 and round(per_srv_qty) >= 1:
                qi = int(round(per_srv_qty))
                q_pref = f"{qi}x " if qi > 1 else ""
            else:
                q_pref = f"{per_srv_qty:g}x "

            for ln in raw_d.splitlines():
                ln_c = ln.strip(" -•*")
                if ln_c:
                    synth_lines.append(f"{q_pref}{ln_c}" if ln == raw_d.splitlines()[0] else ln_c)

            u_cost = float(it.get("base_cost_usd") or 0.0) if use_usd else float(it.get("base_cost_mxn") or 0.0)
            if u_cost > 0:
                # Respetar sub_costs previos si ya venía compuesto (y ajustar por relación de cantidad)
                existing_subs = it.get("sub_costs_usd" if use_usd else "sub_costs_mxn") or []
                if len(existing_subs) > 1 and abs(sum(float(sc.get("amount") or 0) for sc in existing_subs) - u_cost) < 1.0:
                    scale_q = c_qty / srv_qty
                    for sc in existing_subs:
                        amt_s = float(sc.get("amount") or 0.0) * scale_q
                        if amt_s > 0:
                            sub_costs.append({"label": str(sc.get("label") or "Componente")[:60], "amount": round(amt_s, 2)})
                else:
                    per_srv_c = (c_qty * u_cost) / srv_qty
                    head_ln = raw_d.splitlines()[0].strip()
                    lbl = f"{q_pref}{head_ln}"[:62]
                    sub_costs.append({"label": lbl, "amount": round(per_srv_c, 2)})

        exact_unit_total = round((tot_usd_raw if use_usd else tot_mxn_raw) / srv_qty, 2)
        clean_subs, formula_str = _reconcile_sub_costs(sub_costs, exact_unit_total)
        if not clean_subs and exact_unit_total > 0:
            clean_subs = [{"label": _extract_server_base_title(anchor.get("description", ""), is_en=is_en)[:55], "amount": exact_unit_total}]
            formula_str = None

        base_title = _extract_server_base_title(anchor.get("description", ""), is_en=is_en)
        synth_bullets = _synthesize_dell_server_specs("\n".join(synth_lines), is_en=is_en)
        anchor_pn = str(anchor.get("part_number") or "").strip()
        if not base_210_sku:
            m_210 = re.search(r"\b(210-[A-Z0-9]{4,6})\b", "\n".join(synth_lines), re.IGNORECASE)
            if m_210:
                base_210_sku = m_210.group(1).upper()
        if base_210_sku:
            chosen_pn = base_210_sku
            base_title = re.sub(rf"\b{re.escape(base_210_sku)}\b", "", base_title, flags=re.IGNORECASE).strip(" -–|,:")
            base_title = re.sub(r"\s{2,}", " ", base_title)
        elif anchor_pn and anchor_pn.upper() not in ("S/N", "N/A") and not anchor_pn.upper().startswith("SKU-"):
            chosen_pn = anchor_pn
        elif pns_seen:
            chosen_pn = pns_seen[0]
        else:
            chosen_pn = _extract_sku_from_block(base_title, [], "", len(consolidated) + 1)

        if synth_bullets and len(synth_bullets.splitlines()) >= 2:
            full_desc = f"{base_title}\n{synth_bullets}"
        else:
            fallback_specs = []
            for it in grp[1:]:
                fl = str(it.get("description") or "").splitlines()[0].strip()
                if fl and fl not in fallback_specs:
                    fallback_specs.append(fl)
            full_desc = base_title + ("\n" + "\n".join(f"- {s}" for s in fallback_specs[:12]) if fallback_specs else "")

        anchor["vendor"] = "Dell" if ("dell" in base_title.lower() or "poweredge" in base_title.lower() or base_210_sku) else anchor.get("vendor", "Proveedor")
        anchor["description"] = full_desc
        anchor["part_number"] = chosen_pn
        anchor["qty"] = srv_qty
        anchor["unit"] = "equipo" if str(anchor.get("unit") or "").lower() in ("", "pza", "unit", "ea") else anchor["unit"]
        anchor["cost_type"] = "Material"
        if use_usd:
            anchor["base_cost_usd"] = exact_unit_total
            anchor["base_cost_usd_formula"] = formula_str
            anchor["sub_costs_usd"] = clean_subs
            anchor["base_cost_mxn"] = 0.0
            anchor["base_cost_mxn_formula"] = None
            anchor["sub_costs_mxn"] = [{"label": "Costo Base MXN", "amount": 0.0}]
        else:
            anchor["base_cost_mxn"] = exact_unit_total
            anchor["base_cost_mxn_formula"] = formula_str
            anchor["sub_costs_mxn"] = clean_subs
            anchor["base_cost_usd"] = 0.0
            anchor["base_cost_usd_formula"] = None
            anchor["sub_costs_usd"] = [{"label": "Costo Base USD", "amount": 0.0}]
        consolidated.append(anchor)

    for idx_c, it in enumerate(consolidated, start=1):
        it["code"] = f"1.{idx_c}"
    return consolidated


def _scale_item_discount(it: Dict[str, Any], disc_factor: float, osc_discount_pct: float) -> None:
    """Aplica descuento proporcional a costos base y preserva el desglose multi-componente en sub_costs y fórmula."""
    if float(it.get("base_cost_usd") or 0) > 0:
        new_base_u = round(float(it["base_cost_usd"]) * disc_factor, 4)
        it["base_cost_usd"] = new_base_u
        orig_subs_u = [sc for sc in (it.get("sub_costs_usd") or []) if float(sc.get("amount") or 0) > 0]
        if len(orig_subs_u) > 1:
            scaled_u = [{"label": sc.get("label") or "Componente", "amount": round(float(sc["amount"]) * disc_factor, 2)} for sc in orig_subs_u]
            clean_u, form_u = _reconcile_sub_costs(scaled_u, round(new_base_u, 2))
            it["sub_costs_usd"] = clean_u
            it["base_cost_usd_formula"] = form_u
        else:
            it["base_cost_usd_formula"] = None
            it["sub_costs_usd"] = [{"label": f"Importado (-{osc_discount_pct:g}% desc.)", "amount": new_base_u}]

    if float(it.get("base_cost_mxn") or 0) > 0:
        new_base_m = round(float(it["base_cost_mxn"]) * disc_factor, 4)
        it["base_cost_mxn"] = new_base_m
        orig_subs_m = [sc for sc in (it.get("sub_costs_mxn") or []) if float(sc.get("amount") or 0) > 0]
        if len(orig_subs_m) > 1:
            scaled_m = [{"label": sc.get("label") or "Componente", "amount": round(float(sc["amount"]) * disc_factor, 2)} for sc in orig_subs_m]
            clean_m, form_m = _reconcile_sub_costs(scaled_m, round(new_base_m, 2))
            it["sub_costs_mxn"] = clean_m
            it["base_cost_mxn_formula"] = form_m
        else:
            it["base_cost_mxn_formula"] = None
            it["sub_costs_mxn"] = [{"label": f"Importado (-{osc_discount_pct:g}% desc.)", "amount": new_base_m}]


def _parse_dell_structured_quote(text: str, default_currency: str = "AUTO", is_en: bool = False) -> Optional[Dict[str, Any]]:
    """
    Parser especializado y de alta precisión para cotizaciones oficiales de Dell (PDF/texto):
    - Identifica 'Usuario final' (e.g. GOB. NUEVO LEON) y descarta estrictamente 'Claudia Ruiz' y 'MTNET SERVICES' como cliente.
    - Extrae el folio de presupuesto (3000208240853.1).
    - Extrae exactamente las partidas comerciales del 'Resumen de precios' (pág. 2).
    - Asocia sus SKUs verdaderos (210-BNYH, AC566093, AC566101) desde 'Detalles del producto'.
    - Sintetiza la lista masiva de 45+ componentes del servidor en viñetas técnicas ejecutivas (ES o EN).
    - Evita crear partidas fantasmas a partir de direcciones postales de Ciudad Juárez, RFC o números sueltos.
    """
    low_text = text.lower()
    is_dell_quote = any(k in low_text for k in [
        "propuesta de dell", "dell inc", "dell technologies", "dell mexico", "dell emc",
        "xe7745", "nvidia ai enterprise", "731-ai7007", "chasis xe", "poweredge", "powerstore",
    ]) and bool(re.search(r"^[0-9]{1,2}\.\s+", text, re.MULTILINE)) and bool(re.search(r"\$[0-9,]+\.[0-9]{2}", text))
    if not is_dell_quote:
        return None

    # 1. Metadata
    meta: Dict[str, Any] = {}
    m_uf = re.search(r"Usuario\s+final\s*:\s*([^|\n\r]+)", text, re.IGNORECASE)
    if m_uf:
        comp_cand = m_uf.group(1).strip()
        if not any(k in comp_cand.lower() for k in ["mtnet", "claudia ruiz", "dell", "barria"]):
            meta["company"] = comp_cand

    if not meta.get("company"):
        m_c = re.search(r"(?:cliente\s+final|destinatario|preparado\s+para)\s*[:]\s*([^\n\r|]{3,65})", text, re.IGNORECASE)
        if m_c:
            comp_cand = m_c.group(1).strip()
            if not any(k in comp_cand.lower() for k in ["mtnet", "claudia ruiz", "claudia", "dell", "juarez", "juárez", "mtn040706"]):
                meta["company"] = comp_cand

    m_qid = re.search(r"(?:N\.º\s+de\s+presupuesto|Propuesta\s+de\s+Dell)\s*[:#]?\s*([0-9]{7,15}(?:\.[0-9]+)?)", text, re.IGNORECASE)
    if m_qid:
        meta["supplier_quote_id"] = m_qid.group(1).strip()

    detected_curr = default_currency if default_currency in ("USD", "MXN") else (
        "MXN" if any(k in text for k in ["Total (MXN):", "IVA (MXN)", "MXN", "PESOS"]) else "USD"
    )
    meta["currency"] = detected_curr

    # 2. Extraer partidas comerciales del Resumen de la Cotización
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    raw_items = []
    seen_nums = set()
    curr_num = None
    curr_desc_lines: List[str] = []

    for l in lines:
        if any(k in l.lower() for k in [
            "ciudad juarez", "número de identificación fiscal", "numero de identificacion fiscal",
            "resumen de precios", "dirección de envío", "direccion de envio", "método de envío"
        ]):
            if curr_num is not None:
                curr_num = None
                curr_desc_lines = []
            continue

        m_start = re.match(r"^([0-9]{1,2})\.\s*(.*)", l)
        if m_start:
            n_val = int(m_start.group(1))
            if n_val in seen_nums:
                # Ya se procesó la tabla comercial principal; detener para no duplicar con Detalles del Producto
                break
            curr_num = n_val
            seen_nums.add(curr_num)
            curr_desc_lines = [m_start.group(2)]
            continue

        m_price = re.search(r"^([0-9]{1,4})\s+\$([0-9,]+\.[0-9]{2})\s+\$([0-9,]+\.[0-9]{2})$", l)
        if m_price and curr_num is not None:
            qty = float(m_price.group(1))
            unit_price = float(m_price.group(2).replace(",", ""))
            subtotal = float(m_price.group(3).replace(",", ""))
            raw_desc = " ".join(curr_desc_lines).strip()
            raw_desc = re.sub(r"^\*+\s*", "", raw_desc).strip()
            raw_items.append({
                "num": curr_num,
                "desc": raw_desc,
                "qty": qty,
                "unit_price": unit_price,
                "subtotal": subtotal,
            })
            curr_num = None
            curr_desc_lines = []
            continue

        if curr_num is not None:
            curr_desc_lines.append(l)

    if not raw_items:
        return None

    # 3. Buscar SKUs verdaderos entre paréntesis (210-BNYH, AC566093, AC566101)
    skus_in_parens = re.findall(r"\(([A-Z0-9]{3,6}-[A-Z0-9]{3,8}|[A-Z]{2,4}[0-9]{5,8})\)", text)

    # 4. Sección de componentes técnicos (para el servidor)
    comp_section = ""
    m_comp = re.search(r"Componentes\s*(.*?)(?=(?:Ctd\.\s*Precio\s*unitario|Esta\s*cotización|importante:|\Z))", text, re.DOTALL)
    if m_comp:
        comp_section = m_comp.group(1)

    items = []
    for idx, r_it in enumerate(raw_items):
        sku = skus_in_parens[idx] if idx < len(skus_in_parens) else f"SKU-{idx+1:02d}"
        d_lower = r_it["desc"].lower()

        if ("poweredge" in d_lower or "xe7745" in d_lower or "servidor" in d_lower) and ("xe7745" in d_lower or "xe7745" in low_text):
            vendor = "Dell"
            sku = sku if sku != f"SKU-{idx+1:02d}" else "210-BNYH"
            synth_bullets = _synthesize_dell_server_specs(comp_section or text, is_en=is_en)
            if is_en:
                desc = (
                    "Dell PowerEdge XE7745 High-Performance & AI Server:\n"
                    + synth_bullets
                )
            else:
                desc = (
                    "Servidor Dell PowerEdge XE7745 para Inteligencia Artificial y Cómputo de Alto Rendimiento (HPC):\n"
                    + synth_bullets
                )
            unit = "pza"
        elif "poweredge" in d_lower or "powerstore" in d_lower or "powerswitch" in d_lower or "servidor" in d_lower:
            vendor = "Dell"
            synth_bullets = _synthesize_dell_server_specs(comp_section or text, is_en=is_en)
            clean_head = re.sub(r"\s*\([A-Z0-9\-]+\)\s*", " ", r_it["desc"]).strip()
            desc = f"{clean_head}\n{synth_bullets}".strip() if synth_bullets else clean_head
            unit = "pza"
        elif "business critical" in d_lower or "731-ai7007" in d_lower:
            vendor = "Dell / NVIDIA"
            sku = sku if sku != f"SKU-{idx+1:02d}" else "AC566101"
            desc = (
                "NVIDIA Business Critical Support Services for NVIDIA AI Enterprise per GPU, 5 Years (731-AI7007+P3CMI60)"
                if is_en
                else "Servicios de Soporte Crítico de Negocio NVIDIA para NVIDIA AI Enterprise por GPU a 5 años (731-AI7007+P3CMI60)"
            )
            unit = "srv"
        elif "nvidia ai enterprise" in d_lower:
            vendor = "Dell / NVIDIA"
            sku = sku if sku != f"SKU-{idx+1:02d}" else "AC566093"
            desc = (
                "NVIDIA AI Enterprise Subscription per GPU 5 Years (Includes Standard 8x5 Support)"
                if is_en
                else "Suscripción NVIDIA AI Enterprise por GPU a 5 años (Incluye Soporte Estándar 8x5)"
            )
            unit = "lic"
        else:
            vendor = "Dell"
            desc = r_it["desc"]
            unit = "pza"

        items.append({
            "section": 1,
            "code": f"1.{idx+1}",
            "vendor": vendor,
            "description": desc,
            "part_number": sku,
            "qty": r_it["qty"],
            "unit": unit,
            "cost_type": "Material",
            "base_cost_usd": 0.0 if detected_curr == "MXN" else r_it["unit_price"],
            "base_cost_mxn": r_it["unit_price"] if detected_curr == "MXN" else 0.0,
            "sub_costs_usd": [{"label": "Costo Base USD", "amount": 0.0 if detected_curr == "MXN" else r_it["unit_price"]}],
            "sub_costs_mxn": [{"label": "Costo Base", "amount": r_it["unit_price"] if detected_curr == "MXN" else 0.0}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    items = _consolidate_itemized_server_groups(items, is_en=is_en)
    return {
        "items": items,
        "metadata": meta,
        "detected_currency": detected_curr,
        "source_type": f"Cotización Estructurada Dell ({detected_curr})",
    }


def _extract_quote_from_media_parts(
    media_parts: List[Dict[str, Any]],
    filename: str,
    default_currency: str = "AUTO",
    is_en: bool = False,
    source_label: str = "Imagen de Proveedor IA",
    context_text: str = "",
) -> Dict[str, Any]:
    """Extrae partidas comerciales desde imágenes o páginas renderizadas mediante Gemini Vision."""
    if not media_parts:
        return {
            "items": [],
            "metadata": {},
            "detected_currency": default_currency if default_currency in ("USD", "MXN") else "USD",
            "source_type": source_label,
        }

    sys_inst = (
        "Eres un ingeniero de costos y preventa de MTnet Services. Analiza estas imágenes/páginas de cotización "
        "y extrae EXCLUSIVAMENTE las partidas comerciales visibles con precios reales.\n"
        "REGLAS CRÍTICAS:\n"
        "0. PROHIBICIÓN DE ALUCINAR: Si las imágenes no muestran partidas ni precios legibles, devuelve 'items': []. "
        "NUNCA inventes equipos, marcas ni códigos.\n"
        "1. Si existen columnas de Precio de Lista (MSRP / List Price) y Precio Unitario / Neto con descuento "
        "(Unit Price / Net Price), usa el Precio Unitario / Neto real en 'unit_cost' (NO el precio de lista sin descuento).\n"
        "2. Si la imagen muestra un servidor desglosado en componentes con costos individuales (Base, Xeon/EPYC, RAM, "
        "discos NVMe/SSD, fuentes, iDRAC, ProSupport), extrae cada renglón con su cantidad y unit_cost exacto "
        "(o si prefieres consolidarlo, conserva todos los SKUs y suma sus costos).\n"
        "3. NUNCA pongas porcentajes de descuento del fabricante/distribuidor (ej. '35% desc', '20% off') en 'description'; "
        "aplícalos al costo numérico y deja en 'description' solo la descripción técnica.\n"
        "Devuelve JSON válido con esquema: "
        "{'detected_currency': 'USD'|'MXN', 'metadata': {'company': str, 'project': str, 'quote_id': str}, "
        "'items': [{'vendor': str, 'description': str, 'part_number': str, 'qty': float, 'unit': str, "
        "'cost_type': 'Material'|'MT Service'|'Inst. Specialized'|'Inst. SCS'|'Travel Expenses'|'Additional Expenses', "
        "'unit_cost': float}]}"
    )
    prompt_user = f"Archivo: {filename}. Moneda sugerida: {default_currency}. Extrae todas las partidas comerciales visibles."
    if context_text and context_text.strip():
        prompt_user += f"\n\nTexto auxiliar extraído del documento:\n{context_text[:4000]}"

    ai_res = _call_gemini_json(sys_inst, prompt_user, media_parts=media_parts) or {}
    det_curr = str(ai_res.get("detected_currency") or (default_currency if default_currency in ("USD", "MXN") else "USD")).upper()
    if det_curr not in ("USD", "MXN"):
        det_curr = "USD"
    out_items: List[Dict[str, Any]] = []
    for raw_it in ai_res.get("items") or []:
        if not isinstance(raw_it, dict):
            continue
        qty_v = _clean_number(raw_it.get("qty")) or 1.0
        uc_v = round(_clean_number(raw_it.get("unit_cost")), 2)
        if qty_v <= 0 or uc_v <= 0:
            continue
        desc_v = str(raw_it.get("description") or "").strip()
        if not desc_v:
            continue
        vendor_v = str(raw_it.get("vendor") or "").strip()
        if not vendor_v or vendor_v.lower() in ("proveedor", "n/a"):
            vendor_v = _infer_vendor_from_text(desc_v)
        out_items.append({
            "section": 1,
            "code": f"1.{len(out_items) + 1}",
            "vendor": vendor_v,
            "description": desc_v,
            "part_number": str(raw_it.get("part_number") or "S/N").strip(),
            "qty": qty_v,
            "unit": str(raw_it.get("unit") or "pza").strip(),
            "cost_type": str(raw_it.get("cost_type") or "Material").strip(),
            "base_cost_usd": uc_v if det_curr == "USD" else 0.0,
            "base_cost_mxn": uc_v if det_curr == "MXN" else 0.0,
            "sub_costs_usd": [{"label": "Costo Base", "amount": uc_v if det_curr == "USD" else 0.0}],
            "sub_costs_mxn": [{"label": "Costo Base", "amount": uc_v if det_curr == "MXN" else 0.0}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        })
    out_items = _consolidate_itemized_server_groups(out_items, is_en=is_en)
    return {
        "items": _deduplicate_quote_items(out_items),
        "metadata": ai_res.get("metadata") or {},
        "detected_currency": det_curr,
        "source_type": f"{source_label} ({det_curr})",
    }


def parse_supplier_quote_file(filename: str, content: bytes, default_currency: str = "AUTO", is_en: bool = False) -> Dict[str, Any]:
    fname = filename.lower()

    if fname.endswith(_QUOTE_IMAGE_EXTS):
        media = [_encode_image_media_part(filename, content)]
        return _extract_quote_from_media_parts(
            media,
            filename,
            default_currency=default_currency,
            is_en=is_en,
            source_label="Imagen de Proveedor IA",
        )

    if fname.endswith(".pdf"):
        pdf_text = _extract_pdf_text(content)
        res = parse_supplier_quote_text(pdf_text, default_currency, is_en=is_en)
        if res.get("items") and not res.get("_is_coarse_fallback"):
            res["source_type"] = f"PDF de Proveedor ({res.get('detected_currency', 'MXN')})"
            return res
        pdf_media = _render_pdf_media_parts(content)
        if pdf_media:
            vis_res = _extract_quote_from_media_parts(
                pdf_media,
                filename,
                default_currency=default_currency,
                is_en=is_en,
                source_label="PDF Visual IA",
                context_text=pdf_text,
            )
            if vis_res.get("items"):
                return vis_res
        res.pop("_is_coarse_fallback", None)
        res["source_type"] = f"PDF de Proveedor ({res.get('detected_currency', 'MXN')})"
        return res

    if fname.endswith((".xlsx", ".xlsm", ".xls")):
        try:
            from dell_architect_engine import _parse_osc_solutions_excel
            osc = _parse_osc_solutions_excel(filename, content)
            if osc and osc.get("products"):
                osc_meta = osc.get("meta") or {}
                det_curr = default_currency if default_currency in ("USD", "MXN") else str(osc_meta.get("detected_currency") or "MXN").upper()
                osc_items: List[Dict[str, Any]] = []
                for op in osc["products"]:
                    oq = max(1, int(op.get("qty") or 1))
                    ulp = round(float(op.get("unit_list_price") or 0.0), 2)
                    raw_lines_blk = [
                        f"{(str(m.get('qty_per_unit')) + 'x ') if (m.get('qty_per_unit') or 1) > 1 else ''}{m.get('module_name')}: {m.get('option_name')}"
                        + (f" [{m['sku']}]" if m.get("sku") else "")
                        for m in (op.get("modules") or [])
                        if m.get("option_name") and "no hard drive" not in str(m.get("option_name") or "").lower()
                        and not any(s in str(m.get("module_name") or "").lower() for s in ("shipping", "regulatory", "eccn", "system documentation"))
                    ]
                    nm = str(op.get("clean_name") or "Equipo Dell").strip()
                    synth_txt = _synthesize_dell_server_specs("\n".join(raw_lines_blk), is_en=is_en) if "poweredge" in nm.lower() else ""
                    if synth_txt and len(synth_txt.splitlines()) >= 3:
                        desc_body = nm + "\n" + synth_txt
                    else:
                        desc_body = nm + ("\n" + "\n".join(f"- {b}" for b in raw_lines_blk[:12]) if raw_lines_blk else "")

                    # Extraer desglose de sub-costos por componente si el OSC export trae precios por módulo
                    mod_raw_subs = [
                        {
                            "label": (
                                f"{(str(m.get('qty_per_unit')) + 'x ') if (m.get('qty_per_unit') or 1) > 1 else ''}"
                                f"{m.get('module_name')}: {m.get('option_name')}"
                            )[:62],
                            "amount": round(float(m.get("option_list_price") or 0.0), 2),
                        }
                        for m in (op.get("modules") or [])
                        if float(m.get("option_list_price") or 0.0) > 0
                    ]
                    mod_sum = sum(c["amount"] for c in mod_raw_subs)
                    if len(mod_raw_subs) > 1 and ulp > 0 and abs(mod_sum - ulp) <= max(1.0, ulp * 0.015):
                        osc_subs, osc_formula = _reconcile_sub_costs(mod_raw_subs, ulp)
                    else:
                        osc_subs = [{"label": "Precio OSC Lista/Neto", "amount": ulp}]
                        osc_formula = None

                    osc_items.append({
                        "section": 1,
                        "code": f"1.{len(osc_items) + 1}",
                        "vendor": "Dell Technologies",
                        "description": desc_body,
                        "part_number": op.get("base_sku") or nm,
                        "qty": float(oq),
                        "unit": "equipo",
                        "cost_type": "Material",
                        "base_cost_usd": ulp if det_curr == "USD" else 0.0,
                        "base_cost_usd_formula": osc_formula if det_curr == "USD" else None,
                        "base_cost_mxn": ulp if det_curr == "MXN" else 0.0,
                        "base_cost_mxn_formula": osc_formula if det_curr == "MXN" else None,
                        "sub_costs_usd": osc_subs if det_curr == "USD" else [{"label": "Costo Base USD", "amount": 0.0}],
                        "sub_costs_mxn": osc_subs if det_curr == "MXN" else [{"label": "Costo Base MXN", "amount": 0.0}],
                        "list_unit_price": ulp,
                        "is_osc_list_price": True,
                        "gp_var": 0.0,
                        "cost_var": 0.0,
                    })
                return {
                    "items": osc_items,
                    "metadata": {"project": str(osc_meta.get("solution_name") or "").strip(), "quote_id": str(osc_meta.get("solution_id") or "").strip()},
                    "detected_currency": det_curr,
                    "is_osc_export": True,
                    "source_type": f"Excel Dell Solutions Configurator ({det_curr})",
                }
        except Exception:
            pass

    if fname.endswith((".xlsx", ".xlsm")):
        _validate_office_zip_safety(content)
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=False)
        wb_val = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
        if "Plantilla-USD" in wb.sheetnames:
            ws = wb["Plantilla-USD"]
            ws_v = wb_val["Plantilla-USD"]
            items: List[Dict[str, Any]] = []
            detected_meta = {
                "company": str(ws_v["C12"].value or "").strip(),
                "project": str(ws_v["C16"].value or "").strip(),
                "scope": str(ws_v["C17"].value or "").strip(),
                "currency": str(ws_v["N3"].value or "USD").strip(),
                "validity_days": int(_clean_number(ws_v["N4"].value) or 10),
                "credit_days": int(_clean_number(ws_v["N5"].value) or 30),
                "dof_rate": float(_clean_number(ws_v["N9"].value) or 18.54),
                "projected_months": float(_clean_number(ws_v["N10"].value) or 3.0),
            }
            for r in range(26, ws.max_row + 1):
                idx_val = ws_v.cell(r, 1).value
                desc = ws_v.cell(r, 4).value
                if idx_val == 0 and ws_v.cell(r, 7).value and "Subtotal" in str(ws_v.cell(r, 7).value):
                    break
                if desc:
                    raw_p = ws.cell(r, 16).value
                    val_p = _clean_number(ws_v.cell(r, 16).value) or _clean_number(raw_p)
                    val_o = _clean_number(ws_v.cell(r, 15).value)
                    sub_costs = [{"label": "Costo Base", "amount": val_p}]
                    p_formula = None
                    if isinstance(raw_p, str) and raw_p.startswith("=") and "+" in raw_p:
                        p_formula = raw_p
                        parts = [p.strip() for p in raw_p[1:].split("+") if _clean_number(p) > 0]
                        if len(parts) > 1:
                            sub_costs = [{"label": f"Componente #{i+1}", "amount": _clean_number(p)} for i, p in enumerate(parts)]

                    items.append({
                        "section": 1,
                        "code": f"1.{len(items)+1}",
                        "vendor": str(ws_v.cell(r, 3).value or "Proveedor").strip(),
                        "description": str(desc).strip(),
                        "part_number": str(ws_v.cell(r, 5).value or "S/N").strip(),
                        "qty": _clean_number(ws_v.cell(r, 6).value),
                        "unit": str(ws_v.cell(r, 7).value or "pza").strip(),
                        "cost_type": str(ws_v.cell(r, 10).value or "Material").strip(),
                        "base_cost_usd": val_o,
                        "base_cost_mxn": val_p,
                        "base_cost_mxn_formula": p_formula,
                        "sub_costs_mxn": sub_costs,
                        "gp_var": _clean_number(ws_v.cell(r, 17).value),
                        "cost_var": _clean_number(ws_v.cell(r, 18).value),
                    })
            orig_curr = "USD" if any(it["base_cost_usd"] > 0 for it in items) else "MXN"
            return {
                "items": items,
                "metadata": detected_meta,
                "detected_currency": orig_curr,
                "source_type": "Plantilla MTnet Excel",
            }

        all_sheets_rows: List[Tuple[str, List[List[Any]]]] = []
        for sname in wb_val.sheetnames:
            ws_v = wb_val[sname]
            ws_f = wb[sname]
            s_rows: List[List[Any]] = []
            max_r = max(ws_v.max_row or 0, ws_f.max_row or 0)
            max_c = max(ws_v.max_column or 0, ws_f.max_column or 0)
            for r_idx in range(1, max_r + 1):
                row_vals: List[Any] = []
                for c_idx in range(1, max_c + 1):
                    v = ws_v.cell(r_idx, c_idx).value
                    if v is None:
                        fv = ws_f.cell(r_idx, c_idx).value
                        if fv is not None and not (isinstance(fv, str) and fv.startswith("=")):
                            v = fv
                    row_vals.append(v)
                if any(c is not None and str(c).strip() != "" for c in row_vals):
                    s_rows.append(row_vals)
            if s_rows:
                all_sheets_rows.append((sname, s_rows))

        return _parse_excel_sheets_with_ai_fallback(all_sheets_rows, default_currency, is_en, "Excel de Proveedor")

    if fname.endswith(".xls"):
        if xlrd is None:
            raise ValueError("Falta la librería xlrd para leer archivos .xls antiguos; guarda como .xlsx o instala xlrd.")
        book = xlrd.open_workbook(file_contents=content)
        all_sheets_rows = []
        for sname in book.sheet_names():
            sh = book.sheet_by_name(sname)
            s_rows = []
            for r_idx in range(sh.nrows):
                row_vals = sh.row_values(r_idx)
                if any(c is not None and str(c).strip() != "" for c in row_vals):
                    s_rows.append(row_vals)
            if s_rows:
                all_sheets_rows.append((sname, s_rows))
        return _parse_excel_sheets_with_ai_fallback(all_sheets_rows, default_currency, is_en, "Excel (.xls) de Proveedor")

    elif fname.endswith(".csv"):
        text = content.decode("utf-8-sig", errors="ignore")
        reader = csv.reader(io.StringIO(text))
        rows = [row for row in reader if any(c.strip() for c in row)]
        res = _parse_tabular_rows(rows, default_currency, "CSV de Proveedor")
        if res.get("items"):
            refined_items, ai_meta = _refine_quote_items_with_ai(res["items"], context_text=text[:3000], is_en=is_en)
            refined_items = _consolidate_itemized_server_groups(refined_items, is_en=is_en)
            res["items"] = _deduplicate_quote_items(refined_items)
            if ai_meta:
                res["metadata"] = {**(res.get("metadata") or {}), **{k: v for k, v in ai_meta.items() if str(v or "").strip()}}
            return res
        if not res.get("items") and text.strip():
            ai_res = parse_supplier_quote_text(text, default_currency, is_en=is_en)
            if ai_res.get("items"):
                ai_res["source_type"] = f"CSV de Proveedor IA ({ai_res.get('detected_currency', 'MXN')})"
                return ai_res
        return res

    elif fname.endswith(".docx"):
        tables, doc_text = _extract_docx_quote_content(content)

        # Unir tablas partidas entre páginas si la siguiente tabla no tiene encabezado propio y coincide en columnas
        merged_tables: List[List[List[str]]] = []
        for tbl in tables:
            if (
                merged_tables
                and tbl
                and not any(_row_looks_like_quote_header(r) for r in tbl[:4])
                and abs(max((len(r) for r in merged_tables[-1]), default=0) - max((len(r) for r in tbl), default=0)) <= 1
            ):
                merged_tables[-1].extend(tbl)
            else:
                merged_tables.append(list(tbl))

        all_table_text = "\n".join(
            " | ".join(str(c) for c in r if str(c).strip())
            for tbl in merged_tables
            for r in tbl
        )
        full_context = "\n".join(p for p in (doc_text, all_table_text) if p and p.strip())

        parsed_table_items: List[Dict[str, Any]] = []
        table_curr = ""
        for tbl in merged_tables:
            res_t = _parse_tabular_rows(tbl, default_currency, "Tabla Word de Proveedor", context_text=full_context)
            if res_t.get("items"):
                parsed_table_items.extend(res_t["items"])
                if not table_curr:
                    table_curr = res_t.get("detected_currency") or ""

        if not parsed_table_items and merged_tables:
            flat_rows = [r for tbl in merged_tables for r in tbl]
            res_flat = _parse_tabular_rows(flat_rows, default_currency, "Tabla Word de Proveedor", context_text=full_context)
            if res_flat.get("items"):
                parsed_table_items = res_flat["items"]
                table_curr = res_flat.get("detected_currency") or ""

        if parsed_table_items:
            det_curr = table_curr or (default_currency if default_currency in ("USD", "MXN") else detect_currency_from_text(full_context))
            refined_items, ai_meta = _refine_quote_items_with_ai(
                parsed_table_items,
                context_text=full_context[:3000],
                is_en=is_en,
            )
            refined_items = _consolidate_itemized_server_groups(refined_items, is_en=is_en)
            deduped_items = _deduplicate_quote_items(refined_items)
            if deduped_items:
                return {
                    "items": deduped_items,
                    "metadata": {k: v for k, v in (ai_meta or {}).items() if str(v or "").strip()},
                    "detected_currency": det_curr,
                    "source_type": f"Tabla Word de Proveedor ({det_curr})",
                }

        res_txt: Optional[Dict[str, Any]] = None
        if full_context.strip() and re.search(r"\d", full_context):
            res_txt = parse_supplier_quote_text(full_context, default_currency, is_en=is_en)
            if res_txt.get("items") and not res_txt.get("_is_coarse_fallback"):
                res_txt.pop("_is_coarse_fallback", None)
                return res_txt

        docx_media = _extract_docx_media_parts(content)
        if docx_media:
            vis_res = _extract_quote_from_media_parts(
                docx_media,
                filename,
                default_currency=default_currency,
                is_en=is_en,
                source_label="Word con Imagen IA",
                context_text=full_context,
            )
            if vis_res.get("items"):
                return vis_res

        if res_txt and res_txt.get("items"):
            res_txt.pop("_is_coarse_fallback", None)
            return res_txt

        return {
            "items": [],
            "metadata": {},
            "detected_currency": default_currency if default_currency in ("USD", "MXN") else "USD",
            "source_type": "Word sin partidas legibles",
        }

    else:
        text = content.decode("utf-8", errors="ignore")
        return parse_supplier_quote_text(text, default_currency, is_en=is_en)


def parse_multiple_supplier_quote_files(
    files_payload: List[Tuple[str, bytes]],
    default_currency: str = "AUTO",
    is_en: bool = False,
    osc_discount_pct: float = 0.0,
) -> Dict[str, Any]:
    """
    Analiza en paralelo múltiples cotizaciones de proveedor (.pdf, .xlsx, .xls, .csv, .docx, .txt e imágenes),
    conservando la moneda independiente de cada archivo (USD o MXN), aplica descuento opcional sobre exports
    OSC de lista, deduplica exactos y consolida un solo BOM unificado para el cotizador.
    """
    global _LAST_GEMINI_ERROR
    _LAST_GEMINI_ERROR = ""
    if not files_payload:
        raise ValueError("Proporciona al menos un archivo para analizar.")

    disc_factor = max(0.05, 1.0 - max(0.0, min(95.0, float(osc_discount_pct or 0.0))) / 100.0)

    def _run_one(item_tuple: Tuple[int, str, bytes]) -> Tuple[int, str, Dict[str, Any]]:
        idx_f, fn, raw_b = item_tuple
        try:
            res = parse_supplier_quote_file(fn, raw_b, default_currency=default_currency, is_en=is_en)
            if disc_factor < 0.9999:
                for it in res.get("items") or []:
                    _scale_item_discount(it, disc_factor, float(osc_discount_pct))
                res["applied_extra_discount_pct"] = float(osc_discount_pct)
            return idx_f, fn, {"ok": True, "res": res}
        except Exception as exc:
            return idx_f, fn, {"ok": False, "error": str(exc)}

    indexed = [(i, fn, raw) for i, (fn, raw) in enumerate(files_payload)]
    ordered_results: List[Tuple[int, str, Dict[str, Any]]] = []
    if len(indexed) == 1:
        ordered_results.append(_run_one(indexed[0]))
    else:
        with ThreadPoolExecutor(max_workers=min(4, len(indexed))) as pool:
            ordered_results = list(pool.map(_run_one, indexed))
        ordered_results.sort(key=lambda x: x[0])

    merged_items: List[Dict[str, Any]] = []
    merged_meta: Dict[str, Any] = {}
    file_summaries: List[Dict[str, Any]] = []
    currencies_seen: set = set()

    for _, fn, outcome in ordered_results:
        if not outcome["ok"]:
            file_summaries.append({
                "filename": fn,
                "status": "error",
                "items_count": 0,
                "detected_currency": "N/A",
                "source_type": "Error",
                "error": outcome["error"],
            })
            continue
        res = outcome["res"]
        f_items = res.get("items") or []
        f_curr = str(res.get("detected_currency") or "MXN").upper()
        if f_items:
            currencies_seen.add(f_curr)
        for it in f_items:
            it_c = dict(it)
            it_c["_source_file"] = fn
            merged_items.append(it_c)
        f_meta = res.get("metadata") or {}
        for mk in ("company", "project", "quote_id", "scope", "delivery_weeks"):
            mv = str(f_meta.get(mk) or "").strip()
            if mv and not merged_meta.get(mk):
                merged_meta[mk] = mv
        file_summaries.append({
            "filename": fn,
            "status": "ok" if f_items else "error",
            "items_count": len(f_items),
            "detected_currency": f_curr,
            "source_type": res.get("source_type") or fn,
            "is_osc_export": bool(res.get("is_osc_export")),
            **({} if f_items else {"error": "No se encontraron partidas con precios legibles en el archivo."}),
        })

    deduped = _deduplicate_quote_items(merged_items)
    for idx_i, it in enumerate(deduped, start=1):
        it["code"] = f"1.{idx_i}"

    if len(currencies_seen) > 1:
        batch_curr = "MIXTA (USD + MXN)"
    elif len(currencies_seen) == 1:
        batch_curr = next(iter(currencies_seen))
    else:
        batch_curr = default_currency if default_currency in ("USD", "MXN") else "MXN"

    return {
        "items": deduped,
        "metadata": merged_meta,
        "detected_currency": batch_curr,
        "files_processed": len(files_payload),
        "file_summaries": file_summaries,
        "applied_discount_pct": float(osc_discount_pct or 0.0),
        "ai_notice": (
            f"Créditos/cuota de Gemini IA no disponibles ({_LAST_GEMINI_ERROR}); se usó extracción estructural exacta."
            if _LAST_GEMINI_ERROR
            else ""
        ),
        "source_type": f"Lote Multi-Archivo ({len(files_payload)} archivo(s) · {batch_curr})",
    }


def _rows_to_structured_text(sheets_rows: List[Tuple[str, List[List[Any]]]]) -> str:
    chunks: List[str] = []
    for sname, rows in sheets_rows:
        chunks.append(f"=== HOJA: {sname} ===")
        for row in rows:
            cells = [str(c).strip() for c in row if c is not None and str(c).strip() != ""]
            if cells:
                chunks.append(" | ".join(cells))
    return "\n".join(chunks)


def _clean_wrapped_sku(raw_sku: str) -> str:
    """Reconstruye SKUs partidos por saltos de línea en celdas estrechas (ej. 'HAH\\n-\\nCRC\\nUB-1' -> 'HAH-CRCUB-1')."""
    s = str(raw_sku or "").replace("\r", "").replace("\xa0", " ").strip()
    if not s:
        return ""
    if "\n" not in s:
        return re.sub(r"\s{2,}", " ", s).strip()
    s = re.sub(r"-\s*\n+\s*", "-", s)
    s = re.sub(r"\s*\n+\s*-", "-", s)
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    if len(lines) > 1 and all(" " not in ln for ln in lines) and len("".join(lines)) <= 48:
        return "".join(lines)
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def _clean_wrapped_cell_desc(raw_desc: str) -> str:
    """Limpia saltos de línea de ajuste de columna en celdas tabulares preservando viñetas reales."""
    s = str(raw_desc or "").replace("\r", "").replace("\xa0", " ").strip()
    if not s or "\n" not in s:
        return re.sub(r"\s{2,}", " ", s).strip()
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    if len(lines) <= 1:
        return lines[0] if lines else ""
    bullet_lines = sum(1 for ln in lines if ln.startswith(("-", "•", "*")))
    if bullet_lines >= 2:
        return "\n".join(lines)
    merged: List[str] = [lines[0]]
    for ln in lines[1:]:
        if ln.startswith(("•", "*")) or (ln.startswith("-") and len(ln) > 2 and ln[1] == " "):
            merged.append(ln)
        else:
            merged[-1] = f"{merged[-1]} {ln}"
    return "\n".join(re.sub(r" {2,}", " ", part).strip() for part in merged if part.strip())


def _clean_tabular_desc_and_sku(desc: str, raw_sku: str, vendor: str, fallback_idx: int) -> Tuple[str, str]:
    """Limpia texto crudo tabular y separa el número de parte exacto sin duplicar marca ni SKU en la descripción."""
    d = _clean_wrapped_cell_desc(desc)
    sku = _clean_wrapped_sku(raw_sku)

    # Quitar numeración inicial ("1.1 ", "1. ", "2) ")
    d = re.sub(r"^(?:\d+\.\d+\s*[.\-–):]?\s*|\d+\s*[.\-–)]\s*)", "", d).strip()

    # Si no viene SKU en columna dedicada, extraerlo si está explícito (ej. "N/P: ABC-123" o "(QC24251)")
    if not sku:
        m_np = re.search(r"(?:N/P|P/N|SKU|Part\s*No\.?|Núm\.?\s*Parte)\s*[:#]?\s*([A-Za-z0-9._\-/+]{3,32})", d, re.IGNORECASE)
        if m_np:
            sku = m_np.group(1).strip(".,;:")
            d = (d[:m_np.start()] + " " + d[m_np.end():]).strip()

    if not sku:
        sku = _extract_sku_from_block(d, [], "", fallback_idx)

    # Eliminar etiquetas redundantes del mismo SKU dentro de la descripción
    if sku and not sku.startswith("SKU-"):
        d = re.sub(rf"\(\s*{re.escape(sku)}\s*\)", "", d, flags=re.IGNORECASE)
        d = re.sub(rf"(?:N/P|P/N|SKU|Part\s*No\.?)\s*[:#]?\s*{re.escape(sku)}\b", "", d, flags=re.IGNORECASE)

    # Evitar marca duplicada ("Dell Dell Pro 24" -> "Dell Pro 24")
    if vendor and vendor.lower() != "proveedor":
        d = re.sub(rf"\b({re.escape(vendor)})(?:\s+\1)+\b", r"\1", d, flags=re.IGNORECASE)

    d = re.sub(r"\s{2,}", " ", d).strip(" -–|,;:")
    return d or desc.strip(), sku


def _refine_quote_items_with_ai(
    items: List[Dict[str, Any]],
    context_text: str = "",
    is_en: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Normaliza y limpia con Gemini 3.8 Flash las partidas extraídas de Excel/CSV/Word:
    - Separa exactamente `vendor`, `part_number` (tal cual en la cotización) y `description` limpia.
    - Nunca modifica cantidades ni costos numéricos originales.
    """
    if not items:
        return items, {}

    compact_rows = [
        {
            "idx": i,
            "vendor": it.get("vendor", ""),
            "part_number": it.get("part_number", ""),
            "description": it.get("description", ""),
            "qty": it.get("qty", 1),
            "unit": it.get("unit", "pza"),
        }
        for i, it in enumerate(items[:40])
    ]

    lang_lbl = "English" if is_en else "Español"
    sys_inst = (
        f"Eres un ingeniero de preventa experto de MTnet Services. Te entregamos partidas extraídas crudas de una cotización de proveedor (idioma objetivo: {lang_lbl}).\n"
        "TU TAREA ES PROCESAR Y NORMALIZAR CADA PARTIDA (NO copiarla tal cual en bruto):\n"
        "1. `vendor`: identifica la marca real del fabricante (ej. Dell, Samsung, TP-Link, Panduit, Charofil, Cisco, HPE, Lenovo, Starlink, APC). Nunca repitas la marca dentro de la descripción si ya es redundante como 'Dell Dell Pro 24'.\n"
        "2. `part_number`: extrae y conserva el NÚMERO DE PARTE / SKU / MODELO EXACTO tal cual aparece en la partida o texto del proveedor (sin modificar letras/dígitos ni inventar códigos). Si el número de parte venía incrustado dentro de la descripción cruda, sácalo a `part_number` exacto.\n"
        "3. `description`: redacta una descripción técnica limpia, comercial y profesional (nombre real del equipo/servicio + especificaciones técnicas clave en máximo 2-3 líneas o viñetas). QUITA de `description` el número de parte si ya quedó en `part_number`, quita numeraciones iniciales ('1.1 ', 'Item 1'), quita precios/monedas o basura de celdas y NUNCA incluyas textos de descuentos del proveedor/distribuidor (ej. '35% descuento', '20% off', 'MSRP').\n"
        "4. `is_valid_item`: pon `false` SOLO si la fila es realmente un subtotal, impuesto/IVA, nota al pie o texto administrativo que no es un producto/servicio.\n"
        "5. `metadata`: si el encabezado de contexto menciona cliente (`company`), proyecto (`project`) o folio del proveedor (`supplier_quote_id`), inclúyelos; si no, déjalos vacíos.\n"
        "Devuelve JSON válido: {'metadata': {'company': str, 'project': str, 'supplier_quote_id': str}, "
        "'items': [{'idx': int, 'is_valid_item': bool, 'vendor': str, 'part_number': str, 'description': str, 'cost_type': 'Material'|'MT Service'|'Inst. Specialized'|'Inst. Conduit'|'Inst. SCS'}]}"
    )

    ai_res = _call_gemini_json(
        system_instruction=sys_inst,
        user_content=json.dumps(
            {
                "header_context": context_text[:3000],
                "items": compact_rows,
            },
            ensure_ascii=False,
        ),
    )
    if not ai_res or not isinstance(ai_res.get("items"), list):
        return items, {}

    by_idx: Dict[int, Dict[str, Any]] = {}
    for row in ai_res["items"]:
        if isinstance(row, dict) and "idx" in row:
            try:
                by_idx[int(row["idx"])] = row
            except (TypeError, ValueError):
                pass

    refined: List[Dict[str, Any]] = []
    for i, orig in enumerate(items):
        upd = by_idx.get(i)
        if upd is not None and upd.get("is_valid_item") is False:
            continue
        item_copy = dict(orig)
        if upd:
            new_vendor = str(upd.get("vendor") or "").strip()
            new_pn = str(upd.get("part_number") or "").strip()
            new_desc = str(upd.get("description") or "").strip()
            new_ct = str(upd.get("cost_type") or "").strip()
            if new_vendor and new_vendor.lower() not in ("proveedor", "n/a"):
                item_copy["vendor"] = new_vendor
            if new_pn and new_pn.upper() not in ("N/A", "S/N", "NONE"):
                orig_pn = str(item_copy.get("part_number") or "").strip()
                orig_is_real = bool(orig_pn) and orig_pn.upper() not in ("N/A", "S/N", "NONE") and not orig_pn.upper().startswith("SKU-")
                haystack_pn = re.sub(r"[\s\-_]+", "", f"{orig_pn} {item_copy.get('description', '')} {context_text[:3000]}".lower())
                cand_pn = re.sub(r"[\s\-_]+", "", new_pn.lower())
                if not orig_is_real or cand_pn in haystack_pn:
                    item_copy["part_number"] = new_pn
            if new_desc:
                item_copy["description"] = new_desc
            if new_ct in ("Material", "MT Service", "Inst. Specialized", "Inst. Conduit", "Inst. SCS", "Travel Expenses", "Additional Expenses"):
                item_copy["cost_type"] = new_ct
        item_copy["code"] = f"1.{len(refined) + 1}"
        refined.append(item_copy)

    return refined or items, (ai_res.get("metadata") or {})


def _parse_excel_sheets_with_ai_fallback(
    all_sheets_rows: List[Tuple[str, List[List[Any]]]],
    default_currency: str,
    is_en: bool,
    source_label: str,
) -> Dict[str, Any]:
    best_res: Optional[Dict[str, Any]] = None
    for _, s_rows in all_sheets_rows:
        res = _parse_tabular_rows(s_rows, default_currency, source_label)
        if res.get("items") and (best_res is None or len(res["items"]) > len(best_res["items"])):
            best_res = res

    excel_text = _rows_to_structured_text(all_sheets_rows)
    if best_res and best_res.get("items"):
        refined_items, ai_meta = _refine_quote_items_with_ai(
            best_res["items"],
            context_text=excel_text[:3000],
            is_en=is_en,
        )
        # Si Gemini no está disponible (ej. HTTP 402), sintetizar bloques crudos de PowerEdge/servidor en viñetas ejecutivas
        if refined_items is best_res["items"] or not ai_meta:
            for it in refined_items:
                d_txt = str(it.get("description") or "")
                if ("poweredge" in d_txt.lower() or "servidor" in d_txt.lower()) and d_txt.count("\n") >= 5:
                    head_line = d_txt.splitlines()[0].strip()
                    synth = _synthesize_dell_server_specs(d_txt, is_en=is_en)
                    if synth and len(synth.splitlines()) >= 2:
                        it["description"] = f"{head_line}\n{synth}"
        refined_items = _consolidate_itemized_server_groups(refined_items, is_en=is_en)
        best_res["items"] = _deduplicate_quote_items(refined_items)
        if ai_meta:
            clean_meta = {k: v for k, v in ai_meta.items() if str(v or "").strip()}
            best_res["metadata"] = {**(best_res.get("metadata") or {}), **clean_meta}
        return best_res

    # Fallback inteligente: convertir las hojas de Excel a texto estructurado y analizar con Gemini IA / parser multi-pasada
    if excel_text.strip():
        ai_res = parse_supplier_quote_text(excel_text, default_currency, is_en=is_en)
        if ai_res.get("items"):
            ai_res["source_type"] = f"{source_label} IA ({ai_res.get('detected_currency', 'MXN')})"
            return ai_res

    return best_res or {
        "items": [],
        "metadata": {},
        "detected_currency": default_currency if default_currency in ("USD", "MXN") else "MXN",
        "source_type": source_label,
    }


def _is_summary_or_tax_row(desc: str) -> bool:
    """Detecta renglones de totales, subtotales, IVA, descuentos o encabezados repetidos que no son productos."""
    d = re.sub(r"[:\-\.\s]+$", "", str(desc or "").strip().lower())
    if not d:
        return True
    exact_noise = {
        "subtotal", "sub-total", "sub total", "total", "gran total", "neto", "total neto",
        "iva", "i.v.a", "impuesto", "impuestos", "tax", "vat", "descuento", "discount",
        "descripción", "descripcion", "description", "producto", "concepto", "importe",
    }
    if d in exact_noise:
        return True
    if re.match(r"^(?:sub[\s\-]?total|total(?:\s+general|\s+neto|\s+usd|\s+mxn)?|gran\s+total|i\.?v\.?a\.?(?:\s*\d+%)?|impuestos?|descuento\s+total)\b", d):
        return True
    return False


def _strip_discount_leaks_from_desc(desc: str) -> str:
    """Elimina menciones de descuentos internos de fabricante/distribuidor para dejar solo descripción técnica."""
    if not desc:
        return ""
    out_lines: List[str] = []
    for raw_ln in str(desc).splitlines():
        ln = raw_ln
        # Quitar fragmentos explícitos de descuento (ej. "Desc. línea: 35%", "Desc. Distribuidor 20%", "(35% off)")
        ln = re.sub(
            r"(?:·\s*)?(?:Desc(?:uento)?\.?\s*(?:de\s*)?(?:l[ií]nea|distribuidor|reseller|adicional|extra)?|Distributor\s+Discount|Reseller\s+Discount|Line\s+Discount|Discount)\s*:?\s*-?\s*\d+(?:\.\d+)?\s*%?",
            "",
            ln,
            flags=re.IGNORECASE,
        )
        ln = re.sub(
            r"[\(\[]?\s*(?:\d+(?:\.\d+)?\s*%\s*(?:de\s+)?(?:descuento|desc\.?|discount|off))(?:\s+adicional)?\s*[\)\]]?",
            "",
            ln,
            flags=re.IGNORECASE,
        )
        ln = re.sub(r"\s*[·|]\s*$", "", re.sub(r"^\s*-\s*[·|]\s*", "- ", ln)).strip()
        if ln in ("-", "•", "*", "·"):
            continue
        if ln:
            out_lines.append(ln)
    return "\n".join(out_lines).strip()


def _deduplicate_quote_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Elimina partidas resumen/impuesto coladas y duplicados exactos por SKU, título, cantidad y costo."""
    cleaned: List[Dict[str, Any]] = []
    seen: set = set()
    for it in items:
        desc = _strip_discount_leaks_from_desc(str(it.get("description") or "").strip())
        it["description"] = desc
        if _is_summary_or_tax_row(desc):
            continue
        pn = str(it.get("part_number") or "").strip().upper()
        headline = desc.splitlines()[0].strip().lower()[:80]
        qty = round(float(it.get("qty") or 0), 3)
        c_usd = round(float(it.get("base_cost_usd") or 0), 2)
        c_mxn = round(float(it.get("base_cost_mxn") or 0), 2)
        if qty <= 0 or (c_usd <= 0 and c_mxn <= 0):
            continue
        sig = (pn if pn and pn not in ("S/N", "N/A") else headline, qty, c_usd, c_mxn, headline[:32])
        if sig in seen:
            continue
        seen.add(sig)
        it["code"] = f"1.{len(cleaned) + 1}"
        cleaned.append(it)
    return cleaned


def _clean_cell_number(val: Any) -> float:
    """Convierte celdas numéricas (incluyendo números partidos por salto de línea en columnas estrechas) a float."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).replace("\r", "").replace("\xa0", " ").strip()
    if not s or s.upper() in ("N/A", "NA", "TBD", "-", "--", "NONE"):
        return 0.0
    if "\n" in s:
        lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
        if len(lines) >= 2 and not re.search(r"\.\d{2}\s*$", lines[0]):
            joined = "".join(lines)
            if re.search(r"\d", joined):
                s = joined
        elif lines:
            s = lines[0]
    return _clean_number(s)


def _match_quote_table_headers(row: List[Any]) -> Optional[Dict[str, Any]]:
    """Detecta y puntúa columnas de una fila candidata a encabezado comercial (ignorando descuentos/márgenes)."""
    row_norm = [re.sub(r"\s+", " ", str(c or "")).strip().lower() for c in row]
    if len({v for v in row_norm if v}) < 2:
        return None
    joined = " ".join(row_norm)
    joined_c = re.sub(r"\s+", "", joined)
    if not any(
        k in joined_c
        for k in ("descrip", "concepto", "producto", "artículo", "articulo", "item", "part", "sku", "clave", "costo", "precio", "price", "qty", "cant")
    ) and not re.search(r"\bp\.?u\.?\b", joined):
        return None

    col_map: Dict[str, Any] = {}
    cost_cands: Dict[str, Tuple[int, int]] = {}
    total_cands: Dict[str, Tuple[int, int]] = {}
    part_number_cands: List[Tuple[int, int]] = []

    for c_i, val in enumerate(row_norm):
        if not val:
            continue
        val_c = re.sub(r"\s+", "", val)
        is_discount_or_margin = any(
            k in val_c for k in ("descuento", "discount", "margen", "margin", "rebate")
        ) or val.endswith("%")
        if is_discount_or_margin:
            continue

        is_usd_hdr = ("usd" in val_c or "dll" in val_c or "us$" in val_c)
        is_mxn_hdr = ("mxn" in val_c or "peso" in val_c or "m.n" in val_c)
        curr_suffix = "usd" if is_usd_hdr else ("mxn" if is_mxn_hdr else "generic")

        is_list_hdr = any(
            k in val_c for k in ("delista", "listprice", "preciolista", "msrp", "alpúblico", "alpublico", "público", "publico", "sugerido")
        )
        is_contract_hdr = any(k in val_c for k in ("contrato", "contract"))
        is_unit_hdr = any(
            k in val_c
            for k in (
                "unitario", "unitcost", "unitprice", "precioneto", "netprice",
                "costounit", "preciounit", "suprecio", "yourprice", "distribuidor",
                "reseller", "partnerprice", "precioespecial",
            )
        ) or bool(re.search(r"\b(?:p\.?u\.?|pu)\b", val))
        is_ext_hdr = any(k in val_c for k in ("extend", "extprice", "import", "subtot", "monto", "valortotal", "total"))
        has_price_word = any(k in val_c for k in ("precio", "price", "costo", "cost", "neto")) or is_unit_hdr
        is_money_hdr = has_price_word or is_ext_hdr

        if is_ext_hdr:
            score = 1 if (is_list_hdr or is_contract_hdr) else (20 if any(k in val_c for k in ("extend", "extprice", "import", "subtot", "monto")) else 10)
            key = f"total_{curr_suffix}"
            if key not in total_cands or score > total_cands[key][0]:
                total_cands[key] = (score, c_i)
        elif has_price_word:
            score = 1 if is_list_hdr else (20 if is_unit_hdr else 10)
            key = f"cost_{curr_suffix}"
            if key not in cost_cands or score > cost_cands[key][0]:
                cost_cands[key] = (score, c_i)
        elif any(k in val_c for k in ("proveed", "vendor", "marca", "brand", "fabricante")):
            col_map.setdefault("vendor", c_i)
        elif any(k in val_c for k in ("descrip", "concepto", "producto", "detalle", "specification", "artículo", "articulo", "nombre")):
            col_map.setdefault("description", c_i)
        elif not is_money_hdr and (
            any(k in val_c for k in ("parte", "part", "sku", "modelo", "model", "código", "codigo", "clave", "n/p", "p/n", "noparte"))
            or bool(re.search(r"\bnp\b", val))
        ):
            pn_score = 20 if "sku" in val_c else (15 if any(k in val_c for k in ("parte", "part", "n/p", "p/n")) else 8)
            part_number_cands.append((pn_score, c_i))
        elif any(k in val_c for k in ("cant", "qty", "cantidad", "unidades", "pzas", "piezas")):
            col_map.setdefault("qty", c_i)
        elif not is_money_hdr and ("unitario" not in val_c) and (
            any(k in val_c for k in ("unidad", "unid", "uom"))
            or bool(re.search(r"\bunits?\b", val))
        ):
            col_map.setdefault("unit", c_i)
        elif any(k in val_c for k in ("moneda", "currency", "divisa")):
            col_map.setdefault("currency", c_i)

    for k, (sc, idx) in cost_cands.items():
        col_map[k] = idx
        col_map[f"{k}_score"] = sc
    for k, (sc, idx) in total_cands.items():
        col_map[k] = idx
        col_map[f"{k}_score"] = sc
    if part_number_cands:
        part_number_cands.sort(key=lambda x: (-x[0], x[1]))
        col_map["part_number"] = part_number_cands[0][1]
        col_map["part_number_cols"] = [idx for _, idx in part_number_cands]

    has_desc_or_pn = "description" in col_map or "part_number" in col_map
    has_money = any(k in col_map for k in ("cost_usd", "cost_mxn", "cost_generic", "total_usd", "total_mxn", "total_generic"))
    if not (has_desc_or_pn and has_money):
        return None
    return col_map


def _row_looks_like_quote_header(row: List[Any]) -> bool:
    return _match_quote_table_headers(row) is not None


def _parse_tabular_rows(
    rows: List[Any],
    default_currency: str = "AUTO",
    source_label: str = "Tabla",
    context_text: str = "",
) -> Dict[str, Any]:
    header_idx = -1
    col_map: Dict[str, Any] = {}
    all_text = "\n".join(" ".join(str(c or "") for c in r) for r in rows[:120])
    if context_text:
        all_text = f"{all_text}\n{context_text[:4000]}"

    for r_i, row in enumerate(rows[:120]):
        matched = _match_quote_table_headers(row)
        if matched is not None:
            header_idx = r_i
            col_map = matched
            break

    if header_idx < 0:
        return {"items": [], "metadata": {}, "detected_currency": "MXN", "source_type": source_label}

    detected_curr = default_currency if default_currency in ("USD", "MXN") else detect_currency_from_text(all_text)
    items: List[Dict[str, Any]] = []
    start_row = header_idx + 1

    for row in rows[start_row:]:
        if not row or all(c is None or str(c).strip() == "" for c in row):
            continue
        desc_col = col_map.get("description", col_map.get("part_number", 0))
        desc = str(row[desc_col] if desc_col < len(row) and row[desc_col] is not None else "").strip()
        if not desc:
            row_non_empty = [re.sub(r"\s+", " ", str(c or "")).strip() for c in row if str(c or "").strip()]
            joined_row_c = re.sub(r"\s+", "", " ".join(row_non_empty)).lower()
            if items and row_non_empty and re.search(r"(?:comentarios?|comments?|vigencia|start\d|end\d)", joined_row_c):
                note_parts = [
                    re.sub(r"(\d)-\s+([A-Za-z0-9])", r"\1-\2", p)
                    for p in row_non_empty
                    if not re.match(r"^(?:comme?ntarios?|comments?):?$", re.sub(r"\s+", "", p), re.IGNORECASE)
                ]
                if note_parts:
                    note_txt = " ".join(note_parts)
                    if note_txt not in items[-1]["description"]:
                        items[-1]["description"] += f"\n- {note_txt}"
            continue
        if _is_noise_or_email_line(desc) or _is_summary_or_tax_row(desc):
            continue

        raw_vendor = str(row[col_map["vendor"]] if "vendor" in col_map and col_map["vendor"] < len(row) and row[col_map["vendor"]] else "").strip()
        vendor = raw_vendor or _infer_vendor_from_text(desc)
        raw_sku = ""
        for pn_col in col_map.get("part_number_cols", [col_map["part_number"]] if "part_number" in col_map else []):
            if pn_col < len(row) and row[pn_col] is not None and str(row[pn_col]).strip():
                raw_sku = str(row[pn_col]).strip()
                break
        desc, part_num = _clean_tabular_desc_and_sku(desc, raw_sku, vendor, len(items) + 1)
        qty_raw = _clean_cell_number(row[col_map["qty"]]) if "qty" in col_map and col_map["qty"] < len(row) else 1.0
        qty = qty_raw if qty_raw > 0 else 1.0
        unit = str(row[col_map["unit"]] if "unit" in col_map and col_map["unit"] < len(row) and row[col_map["unit"]] else "pza").strip()

        row_curr = detected_curr
        if "currency" in col_map and col_map["currency"] < len(row) and row[col_map["currency"]]:
            rc_up = str(row[col_map["currency"]]).upper()
            if "USD" in rc_up or "DLL" in rc_up:
                row_curr = "USD"
            elif "MXN" in rc_up or "PESO" in rc_up or "M.N" in rc_up:
                row_curr = "MXN"

        cost_usd = _clean_cell_number(row[col_map["cost_usd"]]) if "cost_usd" in col_map and col_map["cost_usd"] < len(row) else 0.0
        cost_mxn = _clean_cell_number(row[col_map["cost_mxn"]]) if "cost_mxn" in col_map and col_map["cost_mxn"] < len(row) else 0.0
        cost_gen = _clean_cell_number(row[col_map["cost_generic"]]) if "cost_generic" in col_map and col_map["cost_generic"] < len(row) else 0.0

        # Si el encabezado con moneda era solo Precio de Lista pero hay columna Unitaria sin moneda, preferir el Unitario real
        if col_map.get("cost_generic_score", 0) >= 15 and cost_gen > 0:
            if row_curr == "USD" and col_map.get("cost_usd_score", 0) < 10:
                cost_usd = cost_gen
            elif row_curr == "MXN" and col_map.get("cost_mxn_score", 0) < 10:
                cost_mxn = cost_gen

        if cost_usd == 0.0 and cost_mxn == 0.0 and cost_gen > 0:
            if row_curr == "USD":
                cost_usd = cost_gen
            else:
                cost_mxn = cost_gen

        # Si solo viene importe total sin precio unitario, dividir entre cantidad
        if cost_usd == 0.0 and cost_mxn == 0.0:
            tot_usd = _clean_cell_number(row[col_map["total_usd"]]) if "total_usd" in col_map and col_map["total_usd"] < len(row) else 0.0
            tot_mxn = _clean_cell_number(row[col_map["total_mxn"]]) if "total_mxn" in col_map and col_map["total_mxn"] < len(row) else 0.0
            tot_gen = _clean_cell_number(row[col_map["total_generic"]]) if "total_generic" in col_map and col_map["total_generic"] < len(row) else 0.0
            if col_map.get("total_generic_score", 0) >= 15 and tot_gen > 0:
                if row_curr == "USD" and col_map.get("total_usd_score", 0) < 10:
                    tot_usd = tot_gen
                elif row_curr == "MXN" and col_map.get("total_mxn_score", 0) < 10:
                    tot_mxn = tot_gen
            if tot_usd == 0.0 and tot_mxn == 0.0 and tot_gen > 0:
                if row_curr == "USD":
                    tot_usd = tot_gen
                else:
                    tot_mxn = tot_gen
            if tot_usd > 0:
                cost_usd = round(tot_usd / qty, 4)
            elif tot_mxn > 0:
                cost_mxn = round(tot_mxn / qty, 4)

        is_zero_srv_anchor = (cost_usd == 0.0 and cost_mxn == 0.0 and _is_server_anchor_text(desc, part_num))
        if cost_usd == 0.0 and cost_mxn == 0.0 and items and not is_zero_srv_anchor:
            items[-1]["description"] += f"\n- {desc}"
            continue

        if cost_usd == 0.0 and cost_mxn == 0.0 and not is_zero_srv_anchor:
            continue

        items.append({
            "section": 1,
            "code": f"1.{len(items)+1}",
            "vendor": vendor,
            "description": desc,
            "part_number": part_num,
            "qty": qty,
            "unit": unit,
            "cost_type": "Material",
            "base_cost_usd": cost_usd,
            "base_cost_mxn": cost_mxn,
            "sub_costs_usd": [{"label": "Costo Base", "amount": cost_usd}],
            "sub_costs_mxn": [{"label": "Costo Base", "amount": cost_mxn}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    items = _consolidate_itemized_server_groups(items)
    return {
        "items": _deduplicate_quote_items(items),
        "metadata": {},
        "detected_currency": detected_curr,
        "source_type": f"{source_label} ({detected_curr})",
    }


def _parse_discounted_tabular_pdf_quote(
    text: str,
    default_currency: str = "AUTO",
    is_en: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Parser determinista para cotizaciones PDF multi-columna con descuentos por renglón y globales
    (ej. Irisity / SaaS / OEM: Product Name | Product Code | List Price | Qty | Duration | Total MSRP |
    Discount | Discount (%) | Total + Sub Total / Distributor Discount (%) / Grand Total).
    """
    clean = _sanitize_pdf_quote_text(text)
    low = clean.lower()
    if not ("list price" in low and ("total msrp" in low or "duration" in low) and "discount" in low):
        return None

    # Detectar moneda y metadatos
    curr = default_currency if default_currency in ("USD", "MXN") else (
        "USD" if re.search(r"Currency\s*:?\s*USD|\bUSD\b", clean, re.IGNORECASE) else detect_currency_from_text(clean)
    )
    meta: Dict[str, Any] = {}
    m_ref = re.search(r"Quote\s*Reference\s*#?\s*:\s*([A-Za-z0-9\-_.]+)", clean, re.IGNORECASE)
    if m_ref:
        meta["supplier_quote_id"] = m_ref.group(1).strip()
    m_subj = re.search(r"Subject\s*:\s*(?:Quote\s*for\s*:\s*)?([^\n]+)", clean, re.IGNORECASE)
    if m_subj:
        subj_s = m_subj.group(1).strip()
        parts_s = [s.strip() for s in subj_s.split(" - ") if s.strip()]
        if parts_s:
            meta["company"] = parts_s[0]
        if len(parts_s) >= 2:
            meta["project"] = " - ".join(parts_s[1:])

    vendor = "Irisity" if "irisity" in low else "Proveedor"

    # Calcular factor global por Distributor/Reseller Discount al pie (Sub Total vs Grand Total)
    m_sub = re.search(r"Sub\s*Total\s*\$?\s*([0-9,]+\.[0-9]{2})", clean, re.IGNORECASE)
    m_grand = re.search(r"Grand\s*Total\s*\$?\s*([0-9,]+\.[0-9]{2})", clean, re.IGNORECASE)
    m_dist = re.search(r"Distributor\s*Discount\s*\(\s*([0-9]+(?:\.[0-9]+)?)\s*%\s*\)", clean, re.IGNORECASE)
    global_factor = 1.0
    dist_note = ""
    if m_sub and m_grand:
        sub_v = _clean_number(m_sub.group(1))
        gr_v = _clean_number(m_grand.group(1))
        if sub_v > 0 and 0 < gr_v < sub_v:
            global_factor = gr_v / sub_v
            pct_g = round((1.0 - global_factor) * 100.0, 2)
            dist_note = f"Desc. Distribuidor {pct_g:g}%"
    elif m_dist:
        d_pct = float(m_dist.group(1))
        if 0 < d_pct < 95:
            global_factor = 1.0 - (d_pct / 100.0)
            dist_note = f"Desc. Distribuidor {d_pct:g}%"

    # Recortar desde la primera tabla de productos hasta Standard Terms / Special Note
    # IMPORTANTE: en algunos PDFs (ej. Irisity multi-página), el bloque "Sub Total ... Grand Total"
    # aparece intercalado en el flujo de extracción antes de los últimos renglones de la última página.
    body_start = 0
    m_tbl = re.search(r"Product\s+Name\s+Product\s+Code|Product\s+Name", clean, re.IGNORECASE)
    if m_tbl:
        body_start = m_tbl.start()
    body_end = len(clean)
    m_end = re.search(
        r"\bStandard\s+Terms\b|\bThe\s+Purchase\s+Order\b|\bSpecial\s+Note\s*:",
        clean[body_start:],
        re.IGNORECASE,
    )
    if m_end:
        body_end = body_start + m_end.start()
    body = clean[body_start:body_end]

    # Limpiar bloque resumen intercalado (Sub Total ... Grand Total $X,XXX.XX), encabezados repetidos y límites OCR
    body = re.sub(
        r"\bSub\s*Total\b[\s\S]*?\bGrand\s*Total\s*\$?\s*[0-9,]+\.[0-9]{2}",
        "\n",
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(r"==(?:Start|End) of (?:OCR for )?page \d+==", " ", body, flags=re.IGNORECASE)
    body = re.sub(
        r"Product\s+Name\s+Product\s*(?:\n\s*Code)?\s*List\s+Price\s+Qty\s+Duration\s+Total\s+MSRP\s+Discount\s+Discount\s*\(%\)\s+Total",
        "\n",
        body,
        flags=re.IGNORECASE,
    )

    # Patrón exacto de 7 columnas numéricas finales de fila
    row_nums_re = re.compile(
        r"\$\s*([0-9,]+\.[0-9]{2})\s+"      # 1: List Price
        r"([0-9]{1,5})\s+"                  # 2: Qty
        r"([0-9]{1,3})\s+"                  # 3: Duration
        r"\$\s*([0-9,]+\.[0-9]{2})\s+"      # 4: Total MSRP
        r"\$\s*([0-9,]+\.[0-9]{2})\s+"      # 5: Discount ($)
        r"([0-9]+(?:\.[0-9]+)?)\s+"         # 6: Discount (%)
        r"\$\s*([0-9,]+\.[0-9]{2})"         # 7: Line Total
    )

    matches = list(row_nums_re.finditer(body))
    if not matches:
        return None

    items: List[Dict[str, Any]] = []
    prev_end = 0
    for idx_m, m in enumerate(matches):
        chunk = body[prev_end:m.start()].strip()
        prev_end = m.end()

        qty_val = max(1.0, float(int(m.group(2))))
        dur_val = max(1, int(m.group(3)))
        line_disc_pct = float(m.group(6))
        line_total = _clean_number(m.group(7))
        net_line_total = line_total * global_factor
        unit_cost = round(net_line_total / qty_val, 4)

        # Unir guiones partidos por salto de línea en SKUs (ej. AI-GRD-HLTH-SUP-\n1Yr)
        chunk_joined_sku = re.sub(r"-\s*\n\s*", "-", chunk)
        sku = "S/N"
        sku_cands = re.findall(r"\b([A-Z0-9]{1,8}(?:-[A-Za-z0-9]{1,12}){1,5})\b", chunk_joined_sku)
        for cand in reversed(sku_cands):
            cu = cand.upper()
            if cu in ("ON-PREM", "GPU-BASED", "1-YEAR", "PER-DAY"):
                continue
            sku = cand
            break

        # Quitar el SKU de la descripción legible
        desc_text = chunk_joined_sku
        if sku != "S/N":
            desc_text = desc_text.replace(sku, " ")
        lines_c = [re.sub(r"\s+", " ", ln).strip() for ln in desc_text.splitlines() if re.sub(r"\s+", " ", ln).strip()]
        title_line = lines_c[0] if lines_c else sku
        extra_specs = " ".join(lines_c[1:]) if len(lines_c) > 1 else ""
        tags = []
        if dur_val > 1:
            tags.append(f"Duración: {dur_val} años" if not is_en else f"Duration: {dur_val} years")
        # Nunca exponer porcentajes de descuento del fabricante/distribuidor dentro de la descripción técnica
        desc_clean = title_line
        if extra_specs:
            desc_clean += f"\n- {extra_specs[:180]}"
        if tags:
            desc_clean += f"\n- {' · '.join(tags)}"
        desc_clean = _strip_discount_leaks_from_desc(desc_clean)

        items.append({
            "section": 1,
            "code": f"1.{len(items) + 1}",
            "vendor": vendor,
            "description": desc_clean,
            "part_number": sku,
            "qty": qty_val,
            "unit": "lic" if ("license" in title_line.lower() or "bundle" in title_line.lower() or "plan" in title_line.lower() or "health" in title_line.lower() or "stats" in title_line.lower()) else "srv",
            "cost_type": "Material",
            "base_cost_usd": unit_cost if curr == "USD" else 0.0,
            "base_cost_mxn": unit_cost if curr == "MXN" else 0.0,
            "sub_costs_usd": [{"label": "Costo Base", "amount": unit_cost if curr == "USD" else 0.0}],
            "sub_costs_mxn": [{"label": "Costo Base", "amount": unit_cost if curr == "MXN" else 0.0}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    if not items:
        return None
    lbl_extra = f" ({curr} · {dist_note})" if dist_note else f" ({curr})"
    return {
        "items": items,
        "metadata": meta,
        "detected_currency": curr,
        "source_type": f"Tabla PDF con Descuentos{lbl_extra}",
    }


_GENERIC_GROUNDING_WORDS = {
    "servidor", "server", "equipo", "equipos", "unidad", "unidades", "chasis",
    "hasta", "licencia", "licencias", "soporte", "support", "servicio", "servicios",
    "material", "pza", "pieza", "piezas", "incluye", "para", "con", "por", "dell", "proveedor",
}


def _verify_ai_quote_items_grounded(ai_items: List[Dict[str, Any]], source_text: str) -> List[Dict[str, Any]]:
    """Verifica que las partidas devueltas por IA tengan respaldo verificable en el texto fuente (anti-alucinación)."""
    if not ai_items or not source_text or not source_text.strip():
        return []
    src_low = source_text.lower()
    src_compact = re.sub(r"[\s,\-_./:;|]+", "", src_low)
    src_digits = re.sub(r"[\s,$]+", "", src_low)

    grounded: List[Dict[str, Any]] = []
    for it in ai_items:
        pn = str(it.get("part_number") or "").strip()
        pn_compact = re.sub(r"[\s,\-_./:;|]+", "", pn.lower())
        pn_ok = (
            len(pn_compact) >= 3
            and pn_compact not in ("sin", "na", "none", "sn")
            and not pn_compact.startswith("sku")
            and pn_compact in src_compact
        )

        uc = float(it.get("base_cost_usd") or it.get("base_cost_mxn") or 0.0)
        qty = float(it.get("qty") or 1.0)
        ext = round(uc * qty, 2)
        price_ok = False
        for num in (uc, ext):
            if num <= 0:
                continue
            num_2d = f"{num:.2f}"
            num_int = str(int(round(num)))
            if num_2d in src_digits or (len(num_int) >= 3 and num_int in src_digits):
                price_ok = True
                break

        desc_tokens = [
            w for w in re.findall(r"[a-z0-9]{4,}", f"{it.get('vendor', '')} {it.get('description', '')}".lower())
            if w not in _GENERIC_GROUNDING_WORDS
        ]
        word_hits = sum(1 for w in set(desc_tokens) if w in src_low)

        if pn_ok or price_ok or word_hits >= 2:
            grounded.append(it)
    return grounded


def parse_supplier_quote_text(text: str, default_currency: str = "AUTO", is_en: bool = False) -> Dict[str, Any]:
    """
    Motor inteligente de 2 pasadas + IA para extraer partidas de cotizaciones en PDF o texto (ej. Dell 3000208240853.1):
    0. Si es una cotización estructurada de Dell o tabla multi-columna con descuentos, aplica el analizador determinista exacto.
    1. Si Gemini API está activa, extrae directamente la tabla comercial unificando el desglose técnico de SKUs (con verificación anti-alucinación).
    2. En modo estructural local/cloud:
       - Filtra direcciones fiscales, correos y cabeceras de tabla.
       - Nunca usa números sueltos ("1", "4") como "Modelo: 1" ni el número de presupuesto como SKU.
       - Fusiona automáticamente las secciones repetidas de "Detalles / Componentes".
    """
    text = _sanitize_pdf_quote_text(text)
    if not text.strip() or not re.search(r"\d", text):
        return {
            "items": [],
            "metadata": {},
            "detected_currency": default_currency if default_currency in ("USD", "MXN") else "USD",
            "source_type": "Texto sin partidas numéricas",
        }

    # 0. Analizadores Especializados y Deterministas (Dell estructurado + PDF multi-columna con descuentos)
    dell_res = _parse_dell_structured_quote(text, default_currency, is_en=is_en)
    if dell_res and len(dell_res.get("items", [])) > 0:
        return dell_res
    disc_tbl_res = _parse_discounted_tabular_pdf_quote(text, default_currency, is_en=is_en)
    if disc_tbl_res and len(disc_tbl_res.get("items", [])) > 0:
        return disc_tbl_res
    # 1. Intentar con Gemini API si está configurada
    ai_res = _call_gemini_json(
        system_instruction=(
            "Eres un ingeniero de preventa experto de MTnet. Analiza el documento completo de esta cotización de proveedor. "
            "REGLAS ESTRICTAS:\n"
            "0. PROHIBICIÓN ABSOLUTA DE ALUCINAR: Extrae EXCLUSIVAMENTE partidas, marcas, SKUs y precios que aparezcan "
            "LITERALMENTE en el texto del documento recibido. Si el texto está vacío, incompleto o no contiene partidas "
            "con precios numéricos reales, devuelve 'items': []. NUNCA inventes equipos ni códigos de ejemplo.\n"
            "1. Identifica únicamente las partidas comerciales reales del Resumen de Cotización.\n"
            "2. Si más abajo en el documento viene el desglose detallado de módulos/SKUs (procesadores, RAM, discos, etc.) "
            "que repite o desglosa la partida principal, NO crees una partida duplicada: "
            "agrega esos componentes como viñetas ('- ...') dentro de la descripción de la partida principal correspondiente.\n"
            "3. Ignora por completo encabezados de correo (De, Para, Asunto), direcciones de envío/facturación, RFC, teléfonos y fechas de entrega.\n"
            "4. En 'part_number' coloca el SKU o Número de Parte EXACTO del producto/licencia tal cual figura en la cotización "
            "(ej. '<SKU_EXACTO>'). Si viene dentro de la descripción cruda, extráelo aquí sin modificarlo y NO pongas el número de cotización/presupuesto.\n"
            "5. Si existen columnas de Precio de Lista (MSRP / List Price) y Precio Unitario / Neto con descuento "
            "(Precio unitario / Unit Price / Net Price), usa en 'unit_cost' el Precio Unitario / Neto real (NO el de lista sin descuento).\n"
            "6. En 'description' procesa y redacta de forma ejecutiva el nombre real del equipo o servicio seguido de sus especificaciones técnicas clave. "
            "NO dupliques la marca, NO dejes pegado el número de parte si ya está en 'part_number' y NUNCA incluyas porcentajes de descuento del fabricante/distribuidor.\n"
            "Devuelve JSON con: {'detected_currency': 'MXN'|'USD', 'metadata': {'company': str, 'project': str, 'supplier_quote_id': str}, "
            "'items': [{'vendor': str, 'part_number': str, 'description': str, 'qty': number, 'unit': 'pza'|'srv'|'lic', "
            "'cost_type': 'Material'|'MT Service', 'unit_cost': number}]}"
        ),
        user_content=f"=== DOCUMENTO DE COTIZACIÓN ===\n{text[:24000]}\n=== FIN DEL DOCUMENTO ===",
    )
    if ai_res and isinstance(ai_res.get("items"), list) and len(ai_res["items"]) > 0:
        det_curr = str(ai_res.get("detected_currency") or (default_currency if default_currency in ("USD", "MXN") else "USD")).upper()
        if det_curr not in ("USD", "MXN"):
            det_curr = "USD"
        out_items = []
        for idx, it in enumerate(ai_res["items"]):
            uc = float(it.get("unit_cost", 0) or 0)
            if uc <= 0:
                continue
            v_str = str(it.get("vendor") or "").strip()
            if not v_str or v_str.lower() in ("proveedor", "n/a"):
                v_str = _infer_vendor_from_text(str(it.get("description") or ""))
            pn_str = str(it.get("part_number") or f"SKU-{idx+1:02d}").strip()
            d_clean, pn_clean = _clean_tabular_desc_and_sku(str(it.get("description") or ""), pn_str, v_str, len(out_items) + 1)
            out_items.append({
                "section": 1,
                "code": f"1.{len(out_items)+1}",
                "vendor": v_str,
                "description": d_clean,
                "part_number": pn_clean,
                "qty": float(it.get("qty", 1) or 1),
                "unit": it.get("unit", "pza"),
                "cost_type": it.get("cost_type", "Material"),
                "base_cost_usd": uc if det_curr == "USD" else 0.0,
                "base_cost_mxn": uc if det_curr == "MXN" else 0.0,
                "sub_costs_usd": [{"label": "Costo Base", "amount": uc if det_curr == "USD" else 0.0}],
                "sub_costs_mxn": [{"label": "Costo Base", "amount": uc if det_curr == "MXN" else 0.0}],
                "gp_var": 0.0,
                "cost_var": 0.0,
            })
        out_items = _verify_ai_quote_items_grounded(out_items, text)
        out_items = _consolidate_itemized_server_groups(out_items, is_en=is_en)
        out_items = _deduplicate_quote_items(out_items)
        if out_items:
            return {
                "items": out_items,
                "metadata": ai_res.get("metadata", {}),
                "detected_currency": det_curr,
                "source_type": f"Motor IA Gemini ({det_curr})",
            }

    # 2. Analizador Estructural en 2 Pasadas (Resumen Comercial + Fusión de Desglose SKU)
    raw_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    detected_meta: Dict[str, Any] = {}
    quote_match = re.search(
        r"(?:presupuesto|propuesta\s+de\s+dell|quote\s*(?:id|number|#)?|cotizaci[oó]n)\s*[:#]?\s*([0-9]{7,15}(?:\.[0-9]+)?|[A-Z]{2,5}[0-9]{4,10}(?:-[A-Z0-9]+)?)",
        text,
        re.IGNORECASE,
    )
    supplier_quote_id = ""
    if quote_match:
        supplier_quote_id = quote_match.group(1).strip()
        detected_meta["supplier_quote_id"] = supplier_quote_id

    m_uf = re.search(r"Usuario\s+final\s*:\s*([^|\n\r]+)", text, re.IGNORECASE)
    if m_uf:
        c_cand = m_uf.group(1).strip()
        if not any(w in c_cand.lower() for w in ["mtnet", "claudia ruiz", "dell", "barria"]):
            detected_meta["company"] = c_cand

    if not detected_meta.get("company"):
        client_match = re.search(
            r"(?:cliente\s+final|destinatario|preparado\s+para)\s*[:]\s*([^\n\r|]{3,65})",
            text,
            re.IGNORECASE,
        )
        if client_match:
            c_cand = client_match.group(1).strip()
            if not any(w in c_cand.lower() for w in ["mtnet", "claudia ruiz", "claudia", "mtnmx", "barria", "dell", "juarez", "juárez", "mtn040706"]):
                detected_meta["company"] = c_cand

    # Filtrar líneas de ruido, correos, direcciones fiscales y números sueltos
    clean_lines = [ln for ln in raw_lines if not _is_noise_or_email_line(ln)]

    money_regex = re.compile(
        r"(?:\$\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{2})?|[0-9]{1,9}\.[0-9]{2}))"
        r"|(?:([0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{2})\s*(?:MXN|USD|MN|M\.N\.|DLLS)?)",
        re.IGNORECASE,
    )

    all_found_prices: List[float] = []
    for ln in clean_lines:
        for m in money_regex.finditer(ln):
            val = _clean_number(m.group(1) or m.group(2))
            if val >= 1.0:
                all_found_prices.append(val)

    detected_curr = default_currency if default_currency in ("USD", "MXN") else detect_currency_from_text(text, all_found_prices)

    global_subtotal = 0.0
    for ln in clean_lines:
        if re.search(r"\b(?:subtotal|total\s+sin\s+impuestos|importe\s+neto|total\s+antes\s+de\s+iva)\b", ln, re.IGNORECASE):
            ms = [m.group(1) or m.group(2) for m in money_regex.finditer(ln)]
            if ms:
                v = _clean_number(ms[-1])
                if v > 0:
                    global_subtotal = v

    summary_keywords = re.compile(
        r"^(?:subtotal|iva|impuesto|tax|total|env[ií]o|shipping|descuento|discount|gran\s+total|importe\s+total)\b",
        re.IGNORECASE,
    )
    is_component_line_re = re.compile(
        r"^(?:"
        r"\[?(?:3[0-9]{2}|4[0-9]{2}|5[0-9]{2}|6[0-9]{2}|7[0-9]{2}|8[0-9]{2}|9[0-9]{2})-[A-Z0-9]{4}\b"
        r"|Base(?:\s+PowerEdge|\s*$)|Chassis(?:\s+Configuration)?|PCIe\s+Riser|Additional\s+Processor|Processor\s+Thermal"
        r"|Memory\s+(?:Configuration|DIMM|Capacity)|RAID\s+Configuration|RAID/Internal|Hard\s+Drives|Boot\s+Optimized|BOSS-"
        r"|OCP\s+3\.0|Additional\s+Network|Optics\s+and\s+Cables|Power\s+Management|Advanced\s+System|Power\s+Supply|Power\s+Cords"
        r"|Motherboard|Bezel|Operating\s+System|OS\s+Media|Embedded\s+Systems|iDRAC|KVM|BMC\s+Password|Rack\s+Rails|ReadyRails"
        r"|SHIPPING|Regulatory|Shipping\s+Material|ECCN|Dell\s+Services|Deployment\s+Services|ProSupport|ProDeploy"
        r"|[-•*]|Procesador|Memoria|Disco|Almacenamiento|RAID|Chasis|Fuente|Garant[ií]a|Teclado|Mouse|Sistema\s+Operativo|Windows|Red\b"
        r")",
        re.IGNORECASE,
    )
    details_section_re = re.compile(
        r"^(?:detalles?\s+del\s+producto|product\s+details|desglose\s+de\s+componentes|componentes\s+del\s+sistema|componentes\b)\s*:?$",
        re.IGNORECASE,
    )

    raw_blocks: List[Dict[str, Any]] = []
    current_block: Optional[Dict[str, Any]] = None
    pending_lines_before_price: List[str] = []
    in_details_only_section = False

    for ln in clean_lines:
        if summary_keywords.search(ln):
            continue
        if details_section_re.match(ln) and (raw_blocks or current_block is not None):
            in_details_only_section = True
            if current_block is not None:
                raw_blocks.append(current_block)
                current_block = None
            continue

        line_prices = []
        for m in money_regex.finditer(ln):
            v = _clean_number(m.group(1) or m.group(2))
            if v >= 1.0 and (global_subtotal == 0 or abs(v - global_subtotal * 1.16) > 1.0) and (global_subtotal == 0 or abs(v - global_subtotal) > 0.5):
                line_prices.append(v)

        is_comp = bool(is_component_line_re.match(ln))

        if in_details_only_section:
            if raw_blocks and not _is_noise_or_email_line(ln):
                raw_blocks[-1]["specs"].append(money_regex.sub("", ln).strip(" -•*"))
            continue

        # Solo absorber componente sin precio como especificación; si trae precio propio, conservarlo para sumarlo
        if is_comp and not line_prices and (current_block is not None or raw_blocks):
            target_blk = current_block if current_block is not None else raw_blocks[-1]
            cleaned_spec = money_regex.sub("", ln).strip(" -•*")
            if cleaned_spec:
                target_blk["specs"].append(cleaned_spec)
            continue

        if line_prices:
            unit_cost = line_prices[0]
            qty = 1.0
            if len(line_prices) >= 2 and line_prices[-1] >= line_prices[0] and line_prices[0] > 0:
                ratio = round(line_prices[-1] / line_prices[0])
                if 1 <= ratio <= 5000 and abs(ratio * line_prices[0] - line_prices[-1]) < (line_prices[0] * 0.05):
                    qty = float(ratio)
                    unit_cost = line_prices[0]

            if qty == 1.0:
                qty_m = re.search(r"(?:Cantidad|Cant\.?|Qty)\s*:?\s*([1-9][0-9]{0,3})\b|\b([1-9][0-9]{0,2})\s*(?:pza|pzas|unidades|u\.|ea|srv|lic)?\s+\$", ln, re.IGNORECASE)
                if qty_m:
                    q_cand = float(qty_m.group(1) or qty_m.group(2))
                    if 1 <= q_cand <= 500:
                        qty = q_cand

            title_inline = money_regex.sub("", ln)
            title_inline = re.sub(r"\b(?:MXN|USD|M\.N\.|MN)\b", "", title_inline, flags=re.IGNORECASE)
            if qty >= 1:
                title_inline = re.sub(rf"\s+{int(round(qty))}\s*$", "", title_inline)
            title_inline = re.sub(r"\s{2,}[0-9]{1,4}\s*$", "", title_inline).strip(" -–|:,\t")

            # Si en la línea del precio solo venía la cantidad (ej. "1 $4,810,687.29" o "4 $286,808.00"),
            # significa que el precio está CERRANDO el bloque de líneas de arriba (formato PDF Dell)
            is_price_footer_line = False
            if re.match(r"^[0-9]{1,4}$", title_inline) or not title_inline:
                is_price_footer_line = True
                if title_inline and re.match(r"^[0-9]{1,4}$", title_inline):
                    q_from_line = float(title_inline)
                    if 1 <= q_from_line <= 5000 and qty == 1.0:
                        qty = q_from_line
                title_inline = ""

            if is_price_footer_line and pending_lines_before_price:
                # La línea de precio cierra el bloque acumulado en pending_lines_before_price
                raw_blocks.append({
                    "raw_title": pending_lines_before_price[0],
                    "qty": qty,
                    "unit_cost": unit_cost,
                    "specs": pending_lines_before_price[1:],
                })
                pending_lines_before_price = []
            else:
                # Si la cabecera pendiente abre un nuevo servidor, pasa al nuevo bloque en lugar de pegarse al anterior
                new_block_specs: List[str] = []
                if current_block is not None:
                    if pending_lines_before_price and len(pending_lines_before_price) == 1 and _is_server_anchor_text(pending_lines_before_price[0]):
                        new_block_specs = list(pending_lines_before_price)
                    elif pending_lines_before_price:
                        current_block["specs"].extend(pending_lines_before_price)
                    raw_blocks.append(current_block)
                elif pending_lines_before_price:
                    new_block_specs = list(pending_lines_before_price)
                current_block = {
                    "raw_title": title_inline,
                    "qty": qty,
                    "unit_cost": unit_cost,
                    "specs": new_block_specs,
                }
                pending_lines_before_price = []
        else:
            cleaned_non_priced = money_regex.sub("", ln).strip(" -•*")
            if len(cleaned_non_priced) > 3 and not re.match(r"^[0-9.,\s$]+$", cleaned_non_priced):
                if current_block is not None and "$" in ln:
                    # Renglón de componente con $0.00 perteneciente al bloque activo (ej. PDF Dell/OSC)
                    current_block["specs"].append(cleaned_non_priced)
                elif (
                    current_block is not None
                    and "$" not in ln
                    and _is_server_anchor_text(cleaned_non_priced)
                    and not re.search(r"\bbase\b", cleaned_non_priced, re.IGNORECASE)
                ):
                    raw_blocks.append(current_block)
                    current_block = None
                    pending_lines_before_price.append(cleaned_non_priced)
                else:
                    pending_lines_before_price.append(cleaned_non_priced)

    if current_block is not None:
        if pending_lines_before_price:
            current_block["specs"].extend(pending_lines_before_price)
        raw_blocks.append(current_block)

    # Pasada 2: Limpiar cada bloque y FUSIONAR bloques de desglose repetidos (sin colisionar componentes de igual costo)
    merged_blocks: List[Dict[str, Any]] = []
    for blk in raw_blocks:
        specs = [s for s in blk["specs"] if not _is_noise_or_email_line(s)]
        clean_title = _clean_product_title(blk["raw_title"], specs)
        uc = blk["unit_cost"]

        w_cur = {w for w in re.findall(r"[a-z0-9]{4,}", clean_title.lower())}
        duplicate_target = None
        for existing in merged_blocks:
            if abs(existing["unit_cost"] - uc) < 0.05:
                w_ex = {w for w in re.findall(r"[a-z0-9]{4,}", existing["title"].lower())}
                same_item = (
                    clean_title.lower() == existing["title"].lower()
                    or (len(w_cur & w_ex) >= 2 and uc >= 5000.0)
                    or clean_title.lower().startswith("partida ")
                )
                if same_item:
                    duplicate_target = existing
                    break

        if duplicate_target is not None:
            # Fusionar sus especificaciones técnicas dentro de la partida original sin duplicar la partida
            extra_lines = ([clean_title] if clean_title and clean_title != duplicate_target["title"] else []) + specs
            for sp in extra_lines:
                sp_norm = sp.strip(" -•*")
                if sp_norm and sp_norm not in duplicate_target["specs"] and not _is_noise_or_email_line(sp_norm):
                    duplicate_target["specs"].append(sp_norm)
        elif (
            merged_blocks
            and abs(merged_blocks[-1]["qty"] - blk["qty"]) < 0.01
            and any(w in clean_title.lower() for w in ["mochila", "ecoloop", "maletín", "maletin", "backpack", "monitor", "p2426h", "p2425h", "teclado", "dock"])
            and any(w in merged_blocks[-1]["title"].lower() for w in ["laptop", "precision", "latitude", "dell pro", "tower", "optiplex", "workstation", "desktop", "computadora"])
        ):
            # Acoplar accesorio directo (ej. Mochila a Laptop o Monitor a Desktop) en sub_costs (=A+B)
            parent = merged_blocks[-1]
            parent.setdefault("sub_components", [{"label": parent["title"][:50], "amount": parent["unit_cost"]}])
            parent["sub_components"].append({"label": clean_title[:50], "amount": uc})
            parent["unit_cost"] = round(parent["unit_cost"] + uc, 2)
            parent["specs"].append(f"Incluye accesorio integrado: {clean_title}")
            for sp in specs:
                if sp not in parent["specs"]:
                    parent["specs"].append(sp)
        else:
            merged_blocks.append({
                "title": clean_title,
                "qty": blk["qty"],
                "unit_cost": uc,
                "specs": specs,
                "sub_components": [{"label": clean_title[:55], "amount": uc}],
            })

    # Construir las partidas finales con SKU real y descripción limpia
    items: List[Dict[str, Any]] = []
    for idx, mb in enumerate(merged_blocks):
        title = mb["title"]
        specs_clean = []
        for s in mb["specs"]:
            s_c = re.sub(r"^[0-9]{1,2}\.\s*\*{0,2}\s*", "", s.strip(" -•*")).strip()
            if s_c and s_c.lower() != title.lower() and not _is_noise_or_email_line(s_c) and s_c not in specs_clean:
                specs_clean.append(s_c)

        sku = _extract_sku_from_block(title, specs_clean, supplier_quote_id, idx + 1)

        low_t = (title + " " + " ".join(specs_clean[:3])).lower()
        vendor = _infer_vendor_from_text(low_t, default_vendor="")
        if not vendor:
            vendor = "Dell" if "dell" in text.lower() else "Proveedor"

        full_desc = title
        if specs_clean:
            if ("poweredge" in title.lower() or "servidor" in title.lower()) and len(specs_clean) >= 5:
                synth_desc = _synthesize_dell_server_specs(title + "\n" + "\n".join(specs_clean), is_en=is_en)
                if synth_desc and len(synth_desc.splitlines()) >= 2:
                    full_desc = f"{title}\n{synth_desc}"
                else:
                    full_desc += "\n" + "\n".join(f"- {s}" for s in specs_clean[:12])
            else:
                full_desc += "\n" + "\n".join(f"- {s}" for s in specs_clean[:20])

        uc = mb["unit_cost"]
        sub_comps = mb.get("sub_components") or [{"label": title[:55], "amount": uc}]
        formula_str = (
            "=" + "+".join(f"{float(c['amount']):.2f}" for c in sub_comps)
            if len(sub_comps) > 1
            else None
        )
        items.append({
            "section": 1,
            "code": f"1.{idx+1}",
            "vendor": vendor,
            "description": full_desc,
            "part_number": sku,
            "qty": mb["qty"],
            "unit": "lic" if any(w in low_t for w in ["subscription", "suscripción", "licencia", "support services"]) else "pza",
            "cost_type": "MT Service" if any(w in low_t for w in ["instalación", "implementación", "puesta a punto"]) else "Material",
            "base_cost_usd": uc if detected_curr == "USD" else 0.0,
            "base_cost_usd_formula": formula_str if detected_curr == "USD" else None,
            "base_cost_mxn": uc if detected_curr == "MXN" else 0.0,
            "base_cost_mxn_formula": formula_str if detected_curr == "MXN" else None,
            "sub_costs_usd": sub_comps if detected_curr == "USD" else [{"label": "Costo Base USD", "amount": 0.0}],
            "sub_costs_mxn": sub_comps if detected_curr == "MXN" else [{"label": "Costo Base MXN", "amount": 0.0}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    is_coarse_fallback = False
    if not items and (global_subtotal > 0 or all_found_prices):
        is_coarse_fallback = True
        fallback_cost = global_subtotal if global_subtotal > 0 else max(all_found_prices)
        headline = _clean_product_title("", pending_lines_before_price)
        sku = _extract_sku_from_block(headline, pending_lines_before_price, supplier_quote_id, 1)
        details = "\n".join(f"- {s}" for s in pending_lines_before_price[:18] if not _is_noise_or_email_line(s))
        items.append({
            "section": 1,
            "code": "1.1",
            "vendor": _infer_vendor_from_text(headline + " " + details, default_vendor=("Dell" if "dell" in text.lower() else "Proveedor")),
            "description": headline + (f"\n{details}" if details else ""),
            "part_number": sku,
            "qty": 1,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": fallback_cost if detected_curr == "USD" else 0.0,
            "base_cost_mxn": fallback_cost if detected_curr == "MXN" else 0.0,
            "sub_costs_mxn": [{"label": headline[:55], "amount": fallback_cost if detected_curr == "MXN" else 0.0}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    items = _consolidate_itemized_server_groups(items, is_en=is_en)
    out_res = {
        "items": _deduplicate_quote_items(items),
        "metadata": detected_meta,
        "detected_currency": detected_curr,
        "source_type": f"Cotización Analizada ({detected_curr})",
    }
    if is_coarse_fallback:
        out_res["_is_coarse_fallback"] = True
    return out_res


def _clean_annex_noise_lines(text: str) -> str:
    """
    Elimina encabezados de página repetitivos, números de página y pies de página
    de documentos oficiales (ej. Poder Judicial del Estado de Nuevo León).
    """
    cleaned = re.sub(r"Poder Judicial del Estado de Nuevo León\s*\|\s*Dirección de Informática\s*Página\s*\d+", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"Poder Judicial del Estado de Nuevo León\s*\n\s*Dirección de Informática", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bPágina\s*\d+\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"==Start of OCR.*|==End of OCR.*|==Screenshot.*", "", cleaned)
    # Eliminar títulos inyectados huérfanos que hayan quedado pegados en el texto
    cleaned = re.sub(r"\bJUSTIFICACIÓN TECNOLÓGICA Y RETORNO OPERATIVO\b", "", cleaned)
    cleaned = re.sub(r"\bALCANCE TÉCNICO DE LA SOLUCIÓN\b", "", cleaned)
    return cleaned


def _normalize_item_delivery_times(raw_list: Any) -> List[Dict[str, str]]:
    """Normaliza la lista opcional de tiempos de entrega por partida devuelta por la IA."""
    if not isinstance(raw_list, list):
        return []
    tbd_set = {"", "por definir", "to be confirmed", "n/a", "tbd", "na"}
    cleaned: List[Dict[str, str]] = []
    for entry in raw_list:
        if not isinstance(entry, dict):
            continue
        dt = str(entry.get("delivery_time") or "").strip()
        if dt.lower() in tbd_set:
            continue
        cleaned.append({
            "code": str(entry.get("code") or "").strip(),
            "part_number": str(entry.get("part_number") or "").strip(),
            "delivery_time": dt[:80],
        })
    return cleaned


def _extract_raw_annex_paragraphs(filename: str, content: bytes) -> List[str]:
    """Extrae párrafos limpios de anexos técnicos (.pdf, .docx, .pptx, .xlsx, .xls, .txt, .md e imágenes)."""
    fname = (filename or "").lower()
    paragraphs: List[str] = []
    if fname.endswith(_QUOTE_IMAGE_EXTS):
        media = [_encode_image_media_part(filename, content)]
        ai_img = _call_gemini_json(
            "Extrae fielmente todo el texto técnico, alcance, requerimientos, tiempos y condiciones visibles en esta imagen. "
            "Devuelve JSON válido: {'extracted_text': str}.",
            f"Imagen de anexo técnico: {filename}",
            media_parts=media,
        ) or {}
        raw = _clean_annex_noise_lines(str(ai_img.get("extracted_text") or ""))
        paragraphs = _reconstruct_flowing_paragraphs(raw)
    elif fname.endswith(".pdf"):
        raw = _extract_pdf_text(content)
        raw = _clean_annex_noise_lines(raw)
        paragraphs = _reconstruct_flowing_paragraphs(raw)
    elif fname.endswith(".docx"):
        tables, doc_text = _extract_docx_quote_content(content)
        raw_paras = []
        for ln in doc_text.splitlines():
            txt = _clean_annex_noise_lines(ln.strip())
            if txt:
                raw_paras.append(txt)
        for tbl in tables:
            for r in tbl:
                row_txt = " | ".join(str(c).strip() for c in r if str(c).strip())
                row_txt = _clean_annex_noise_lines(row_txt)
                if row_txt:
                    raw_paras.append(row_txt)
        paragraphs = _reconstruct_flowing_paragraphs("\n".join(raw_paras))
    elif fname.endswith(".pptx"):
        _validate_office_zip_safety(content)
        prs = pptx.Presentation(io.BytesIO(content))
        raw_paras = []
        for s in prs.slides:
            for sh in s.shapes:
                if sh.has_text_frame:
                    t = _clean_annex_noise_lines(sh.text.strip())
                    if t and "CONFIDENCIAL - USO INTERNO" not in t:
                        raw_paras.append(t)
        paragraphs = _reconstruct_flowing_paragraphs("\n".join(raw_paras))
    elif fname.endswith((".xlsx", ".xlsm")):
        _validate_office_zip_safety(content)
        wb_v = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
        raw_rows = []
        for sname in wb_v.sheetnames:
            for r in wb_v[sname].iter_rows(values_only=True):
                cells = [str(c).strip() for c in r if c is not None and str(c).strip()]
                if cells:
                    raw_rows.append(" | ".join(cells))
        paragraphs = [p for p in raw_rows if p.strip()]
    elif fname.endswith(".xls") and xlrd is not None:
        book = xlrd.open_workbook(file_contents=content)
        raw_rows = []
        for sname in book.sheet_names():
            sh = book.sheet_by_name(sname)
            for ri in range(sh.nrows):
                cells = [str(c).strip() for c in sh.row_values(ri) if c is not None and str(c).strip()]
                if cells:
                    raw_rows.append(" | ".join(cells))
        paragraphs = [p for p in raw_rows if p.strip()]
    else:
        raw = content.decode("utf-8", errors="ignore")
        raw = _clean_annex_noise_lines(raw)
        paragraphs = _reconstruct_flowing_paragraphs(raw)
    return [_convert_licitacion_to_mtnet_proposal(p) for p in paragraphs if p.strip()]


def parse_annex_content(
    filename: str,
    content: bytes,
    target_scope: str = "all",
    language: str = "Español",
    items: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    lang_l = str(language or "Español").strip().lower()
    is_en = lang_l.startswith("ingl") or lang_l.startswith("en")
    tbd_label = "To be confirmed" if is_en else "Por definir"
    target_lang_name = "Formal Business English" if is_en else "Español Ejecutivo Formal"
    paragraphs = _extract_raw_annex_paragraphs(filename, content)
    full_text = "\n\n".join(paragraphs)

    delivery_match = re.search(
        r"(\d+\s*(?:a|-|to)\s*\d+\s*(?:semanas|días|dias|weeks|days)|\d+\s*(?:semanas|días|dias|weeks|days))",
        full_text,
        re.IGNORECASE,
    )
    delivery_time = delivery_match.group(1) if delivery_match else tbd_label

    items_preview = []
    for it in (items or [])[:15]:
        if not isinstance(it, dict):
            continue
        items_preview.append({
            "vendor": it.get("vendor", ""),
            "part_number": it.get("part_number", ""),
            "description": str(it.get("description", ""))[:180],
            "qty": it.get("qty", 0),
            "unit": it.get("unit", ""),
            "cost_type": it.get("cost_type", "Material"),
        })

    sys_inst = (
        "Eres el Director de Ingeniería Preventa de MTnet Services. "
        "Analiza el documento o fragmento de Anexo Técnico proporcionado por el usuario (y las partidas cotizadas si se incluyen) "
        "y organízalo fielmente en las tres salidas comerciales (Excel, Word y Presentación Ejecutiva).\n"
        f"IDIOMA OBLIGATORIO DE TODA LA SALIDA: {target_lang_name}.\n"
        "REGLAS ESTRICTAS:\n"
        "1. Basa TODA la información EXCLUSIVAMENTE en el texto del anexo proporcionado y las partidas activas. "
        "PROHIBIDO inventar hardware, GPUs, 100GbE, ProSupport Plus, Milvus, soberanía de datos, certificaciones o porcentajes de pago que no estén en el texto.\n"
        f"2. Si el texto no menciona tiempo de entrega o hitos de pago, usa literalmente '{tbd_label}'.\n"
        "3. Redacta en tono institucional afirmativo de MTnet (nunca en tono de pliego de licitación como 'el licitante deberá').\n"
        "4. En 'word_details.alcance_tecnico', redacta en párrafos o viñetas limpias el alcance técnico y operativo general; "
        "PROHIBIDO insertar tablas Markdown ('| ... |') repitiendo la lista de equipos/partidas (eso ya va en la tabla económica oficial).\n"
        "5. SOLO llena 'item_delivery_times' con cada partida/modelo si el anexo indica tiempos de entrega específicos o diferentes por partida; si el plazo es único o general, devuelve 'item_delivery_times': [].\n"
        "6. Responde en JSON válido con esta estructura exacta: "
        "{'excel_notes': {'delivery_time': str, 'technical_assumptions': str, 'payment_terms_1': str, 'payment_terms_2': str, 'payment_terms_3': str}, "
        "'word_details': {'section_title': str, 'subtitle': str, 'antecedentes': str, 'justificacion_tecnica': str, 'alcance_tecnico': str, 'entregables': str}, "
        "'pptx_details': {'cover_title': str, 'cover_subtitle': str, 'summary_headline': str, "
        "'pillar_1_title': str, 'pillar_1_desc': str, 'pillar_2_title': str, 'pillar_2_desc': str, "
        "'current_situation': [str, str, str], 'proposed_solution': [str, str, str], "
        "'justification_bullets': [{'title': str, 'desc': str}, {'title': str, 'desc': str}], 'justification_footer': str, "
        "'sequence_title': str, 'steps': [{'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}], 'sequence_footer': str}, "
        "'item_delivery_times': [{'code': str, 'part_number': str, 'delivery_time': str}]}"
    )
    ai_res = _call_gemini_json(
        system_instruction=sys_inst,
        user_content=json.dumps(
            {
                "filename": filename,
                "language": target_lang_name,
                "target_scope": target_scope,
                "detected_delivery": delivery_time,
                "quoted_items": items_preview,
                "annex_text": full_text[:18000],
            },
            ensure_ascii=False,
        ),
    )

    if ai_res and "word_details" in ai_res and "pptx_details" in ai_res:
        xl_ai = ai_res.get("excel_notes") or {}
        wd_ai = ai_res.get("word_details") or {}
        pt_ai = ai_res.get("pptx_details") or {}
        return {
            "raw_text": full_text,
            "target_scope": target_scope,
            "excel_notes": {
                "delivery_time": str(xl_ai.get("delivery_time") or delivery_time or tbd_label),
                "technical_assumptions": str(xl_ai.get("technical_assumptions") or "")[:600],
                "payment_terms_1": str(xl_ai.get("payment_terms_1") or tbd_label),
                "payment_terms_2": str(xl_ai.get("payment_terms_2") or tbd_label),
                "payment_terms_3": str(xl_ai.get("payment_terms_3") or tbd_label),
            },
            "word_details": {
                "section_title": str(wd_ai.get("section_title") or "ANTECEDENTES Y ALCANCE TÉCNICO")[:120].upper(),
                "subtitle": str(wd_ai.get("subtitle") or "")[:250],
                "antecedentes": str(wd_ai.get("antecedentes") or ""),
                "justificacion_tecnica": str(wd_ai.get("justificacion_tecnica") or ""),
                "alcance_tecnico": str(wd_ai.get("alcance_tecnico") or full_text),
                "entregables": str(wd_ai.get("entregables") or ""),
            },
            "pptx_details": {
                "cover_title": str(pt_ai.get("cover_title") or "PROPUESTA TÉCNICA Y COMERCIAL")[:100].upper(),
                "cover_subtitle": str(pt_ai.get("cover_subtitle") or "")[:180],
                "summary_headline": str(pt_ai.get("summary_headline") or ""),
                "pillar_1_title": str(pt_ai.get("pillar_1_title") or "01  Alcance Técnico"),
                "pillar_1_desc": str(pt_ai.get("pillar_1_desc") or ""),
                "pillar_2_title": str(pt_ai.get("pillar_2_title") or "02  Entregables y Operación"),
                "pillar_2_desc": str(pt_ai.get("pillar_2_desc") or ""),
                "current_situation": list(pt_ai.get("current_situation") or [])[:3],
                "proposed_solution": list(pt_ai.get("proposed_solution") or [])[:3],
                "justification_title": "Justificación Tecnológica y Valor Operativo",
                "justification_bullets": [
                    (b.get("title", ""), b.get("desc", "")) if isinstance(b, dict) else tuple(b[:2])
                    for b in (pt_ai.get("justification_bullets") or [])
                    if b
                ][:4],
                "justification_footer": str(pt_ai.get("justification_footer") or ""),
                "sequence_title": str(pt_ai.get("sequence_title") or ""),
                "steps": [
                    [str(s.get("title", "")).strip(), str(s.get("desc", "")).strip()]
                    if isinstance(s, dict)
                    else [str(s[0]).strip(), str(s[1]).strip()]
                    for s in (pt_ai.get("steps") or [])
                    if s and (isinstance(s, dict) or (isinstance(s, (list, tuple)) and len(s) >= 2))
                ][:4],
                "sequence_footer": str(pt_ai.get("sequence_footer") or ""),
            },
            "item_delivery_times": _normalize_item_delivery_times(ai_res.get("item_delivery_times")),
        }

    # Fallback estructural limpio (sin plantillas heredadas ni supuestos inventados)
    title_para = paragraphs[0] if paragraphs else "ANTECEDENTES Y ALCANCE TÉCNICO"
    subtitle_para = paragraphs[1] if len(paragraphs) > 1 else "Propuesta basada en anexo técnico del proyecto"
    assumptions = [
        p for p in paragraphs
        if any(w in p.lower() for w in ["supuesto", "requerimiento", "energía", "ups", "alcance", "sujeto", "validar", "garantía"])
    ]
    excel_assumptions = " ".join(assumptions[:3]) if assumptions else (
        "Alcance y especificaciones sujetos estrictamente al anexo técnico proporcionado y a las partidas cotizadas."
    )
    body_paras = paragraphs[2:] if len(paragraphs) > 2 else paragraphs
    antecedentes_txt = "\n\n".join(body_paras[:2]) if body_paras else full_text
    alcance_txt = "\n\n".join(body_paras[2:]) if len(body_paras) > 2 else full_text
    bullets = [p.lstrip("-•*0123456789. ") for p in paragraphs if len(p) > 20][:6]
    deliv_lines = [f"{i+1}. {b[:160]}" for i, b in enumerate(bullets[:4])]

    return {
        "raw_text": full_text,
        "target_scope": target_scope,
        "excel_notes": {
            "delivery_time": delivery_time,
            "technical_assumptions": excel_assumptions[:600],
            "payment_terms_1": tbd_label,
            "payment_terms_2": tbd_label,
            "payment_terms_3": tbd_label,
        },
        "word_details": {
            "section_title": title_para[:120].upper(),
            "subtitle": subtitle_para[:250],
            "antecedentes": antecedentes_txt,
            "justificacion_tecnica": "",
            "alcance_tecnico": alcance_txt,
            "entregables": "\n".join(deliv_lines) if deliv_lines else "Conforme al anexo técnico y partidas cotizadas.",
        },
        "pptx_details": {
            "cover_title": title_para[:100].upper(),
            "cover_subtitle": subtitle_para[:180],
            "summary_headline": subtitle_para[:140],
            "pillar_1_title": "01  Alcance del Anexo Técnico",
            "pillar_1_desc": (bullets[0][:140] if bullets else subtitle_para[:140]),
            "pillar_2_title": "02  Entregables y Condiciones",
            "pillar_2_desc": f"Entrega estimada: {delivery_time}. Condiciones conforme a partidas cotizadas.",
            "current_situation": bullets[:3],
            "proposed_solution": bullets[3:6] if len(bullets) > 3 else bullets[:3],
            "justification_title": "Resumen y Valor Operativo",
            "justification_bullets": [],
            "justification_footer": "",
            "sequence_title": "Secuencia recomendada de entrega" if "solo suministro" in (target_scope or "").lower() else "Secuencia recomendada del proyecto",
            "steps": (
                [
                    ["Orden de Compra", "Recepción formal de OC y validación final de partidas del anexo técnico."],
                    ["Procesamiento con Fabricante", "Colocación de pedido y asignación de producción conforme al anexo."],
                    ["Fabricación y Tránsito", f"Seguimiento logístico e importación controlada ({delivery_time})."],
                    ["Llegada y Entrega", "Entrega en sitio, números de serie y póliza de garantía aplicable."],
                ]
                if "solo suministro" in (target_scope or "").lower()
                else [
                    ["Confirmación Técnica", "Validación de especificaciones y programa conforme al anexo técnico."],
                    ["Orden de Compra y Abasto", "Colocación con fabricante y logística controlada hacia sitio."],
                    ["Ejecución / Despliegue", "Suministro, integración y/o pruebas operativas definidas en el anexo."],
                    ["Entrega y Cierre", "Liberación documental, garantías y acta de entrega-recepción."],
                ]
            ),
            "sequence_footer": f"Tiempo de entrega estimado: {delivery_time}. Secuencia alineada estrictamente al anexo técnico proporcionado.",
        },
    }


def parse_multiple_annex_files(
    files_payload: List[Tuple[str, bytes]],
    target_scope: str = "all",
    language: str = "Español",
    items: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Combina varios documentos de anexo técnico (.pdf, .docx, .pptx, .xlsx, .txt e imágenes) en un análisis unificado."""
    if not files_payload:
        raise ValueError("Proporciona al menos un documento de anexo técnico.")
    if len(files_payload) == 1:
        fn, raw = files_payload[0]
        return parse_annex_content(fn, raw, target_scope=target_scope, language=language, items=items)

    merged_chunks: List[str] = []
    file_names: List[str] = []
    for fn, raw in files_payload:
        file_names.append(fn)
        paras = _extract_raw_annex_paragraphs(fn, raw)
        if paras:
            merged_chunks.append(f"=== DOCUMENTO ANEXO: {fn} ===\n" + "\n\n".join(paras))

    combined_text = "\n\n".join(merged_chunks).strip()
    if not combined_text:
        raise ValueError("No se pudo extraer contenido legible de los archivos de anexo seleccionados.")
    res = parse_annex_content(
        filename=f"{len(files_payload)} anexos ({', '.join(file_names[:3])})",
        content=combined_text.encode("utf-8"),
        target_scope=target_scope,
        language=language,
        items=items,
    )
    res["files_processed"] = len(files_payload)
    res["filenames"] = file_names
    return res


def _detect_explicit_client_in_prompt(prompt: str) -> str:
    """Detecta un cliente nombrado explícitamente en el dictado/prompt (evitando capturar frases coloquiales)."""
    if not prompt:
        return ""
    norm = re.sub(r"\bpara(?:\s+para)+\b", "para", prompt, flags=re.IGNORECASE)
    stop_nouns = {
        "oficinas", "escuelas", "aulas", "suministro", "instalacion", "instalación",
        "proyecto", "servidores", "equipos", "computadoras", "cotizacion", "cotización",
        "infraestructura", "despliegue", "entrega", "datos", "cableado", "renglon", "renglón",
        "de", "ahí", "ahi", "pues", "ya", "le", "lo", "la", "el", "un", "una", "como",
        "si", "no", "pero", "este", "esta", "que", "porque", "nivel", "lista", "finales",
    }
    patterns = [
        r"\b(?:cliente|empresa)\s*[:=]\s*([A-ZÁÉÍÓÚÑa-záéíóúñ0-9&.,\s]{2,45}?)(?=\s*\(|\s*[:;\n]|$)",
        r"(?:para\s+(?:el\s+|la\s+)?)(?:cliente\s+)?([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ0-9&.\s]{1,42}?)\s*\(\s*(?:el\s+)?cliente\s*\)",
        r"(?:para\s+el\s+)(gobierno\s+(?:del\s+estado\s+)?de\s+[A-ZÁÉÍÓÚÑa-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑa-záéíóúñ]+)?)",
        r"(?:para\s+la\s+)((?:secretar[ií]a|fiscal[ií]a|universidad|empresa|compañ[ií]a)\s+[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ0-9&\s]{2,45}?)(?=\s*\(|\s*[:,.\n]|\s+(?:este|ellos|donde|que|para|tienen|quieren|suministro|con\s+(?:entrega|tiempos))\b|$)",
        r"(?:proyecto\s+para\s+)(?:(?:el|la)\s+)?([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ0-9&.\s]{2,45}?)(?=\s*\(|\s*[:,.\n]|\s+(?:suministro|este|ellos|donde|que|para|tienen|quieren|con\s+(?:entrega|tiempos))\b|$)",
        r"\b(?:para\s+(?:el\s+)?cliente|for\s+client)\s+([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ0-9&.\s]{2,45}?)(?=\s*\(|\s*[:,.\n]|\s+(?:este|ellos|donde|que|para|tienen|quieren|suministro|con\s+(?:entrega|tiempos))\b|$)",
    ]
    small = {"de", "del", "la", "el", "los", "las", "y", "en", "of", "the"}
    for pat in patterns:
        m = re.search(pat, norm, re.IGNORECASE)
        if not m:
            continue
        raw_c = re.sub(r"\s*\([^)]*\)\s*$", "", m.group(1)).strip(" .,:;-")
        raw_c = re.split(r"\b(?:este|ellos|donde|que|para|tienen|quieren|suministro|de\s+ah[ií]|pues|ya\s+le|con\s+(?:entrega|tiempos))\b", raw_c, flags=re.IGNORECASE)[0].strip(" .,:;-")
        words = [w for w in raw_c.split() if w]
        if len(raw_c) < 3 or not words or words[0][0].isdigit():
            continue
        if words[0].lower() in stop_nouns:
            continue
        if len(words) == 1 and words[0].lower() in stop_nouns:
            continue
        if sum(1 for w in words if w.lower() in stop_nouns) > len(words) / 2:
            continue
        return " ".join(w.capitalize() if (i == 0 or w.lower() not in small) else w.lower() for i, w in enumerate(words))
    return ""


def _extract_item_delivery_times_from_prompt(prompt: str, items: List[Dict[str, Any]], is_en: bool = False) -> List[Dict[str, str]]:
    """
    Extrae de forma determinista tiempos de entrega por partida cuando el usuario pega una lista SKU/semanas
    o dicta plazos por partida (ej. 'QSC1250 + SE2225HM\\t3' o 'Partida 1: 4 a 6 semanas').
    Aplica rango +N semanas solo si el prompt pide agregar margen (ej. 'agregarle dos semanas').
    """
    if not prompt or not items:
        return []
    low = prompt.lower()

    # Detectar si pidió agregar N semanas como rango (ej. "agregarle dos semanas más", "si dice 10 semanas poner de 10 a 12")
    add_weeks = 0
    if re.search(r"agregar(?:le)?\s+(?:dos|2)\s+semanas|de\s+10\s+a\s+12\s+semanas|de\s+(?:seis|6)\s+a\s+(?:ocho|8)\s+semanas", low):
        add_weeks = 2
    else:
        m_add = re.search(r"agregar(?:le)?\s+(\d+)\s+semanas", low)
        if m_add:
            add_weeks = max(0, min(8, int(m_add.group(1))))

    unit_lbl = "weeks" if is_en else "semanas"
    conn_lbl = "to" if is_en else "a"

    def _fmt_dt(n1: int, n2: Optional[int] = None) -> str:
        if n2 is not None and n2 > n1:
            return f"{n1} {conn_lbl} {n2} {unit_lbl}"
        if add_weeks > 0:
            return f"{n1} {conn_lbl} {n1 + add_weeks} {unit_lbl}"
        return f"{n1} {unit_lbl}"

    # 1. Buscar líneas tabulares o clave-valor con SKU / ID al inicio y semanas/número al final
    # Ej: "QSC1250 + SE2225HM\t3" o "ec24260   5" o "ec24250_reg_01: 6 semanas"
    pn_set = {str(it.get("part_number") or "").strip().lower() for it in items if str(it.get("part_number") or "").strip()}
    pn_prefixes = {pn[:6] for pn in pn_set if len(pn) >= 5}

    row_candidates: List[Tuple[str, str]] = []  # (key_lower, formatted_dt)
    for ln in prompt.splitlines():
        s = ln.strip()
        if not s or "semanas desde hoy" in s.lower() or "n.º de parte" in s.lower():
            continue
        # Partida N ...
        m_p = re.match(r"^(?:partida|rengl[oó]n|item)\s*(\d+(?:\.\d+)?)\s*[:\-–\t ]+(?:.*?\b)?(\d{1,2})(?:\s*(?:a|-|to)\s*(\d{1,2}))?\s*(?:semanas|weeks)?\b", s, re.IGNORECASE)
        if m_p:
            dt_str = _fmt_dt(int(m_p.group(2)), int(m_p.group(3)) if m_p.group(3) else None)
            row_candidates.append((f"code:{m_p.group(1).strip()}", dt_str))
            continue
        # SKU [tab/espacios/:] numero [a numero] [semanas]
        m_sku = re.match(r"^([A-Za-z0-9_+.\-/ ]{3,45}?)(?:\t+|\s{2,}|\s*[:=]\s*|\s+)(\d{1,2})(?:\s*(?:a|-|to)\s*(\d{1,2}))?\s*(?:semanas|weeks)?\.?\s*$", s, re.IGNORECASE)
        if m_sku:
            key = m_sku.group(1).strip().lower()
            n1 = int(m_sku.group(2))
            n2 = int(m_sku.group(3)) if m_sku.group(3) else None
            if 1 <= n1 <= 52 and (key in pn_set or any(key.startswith(pref) or pref in key for pref in pn_prefixes)):
                row_candidates.append((key, _fmt_dt(n1, n2)))

    if len(row_candidates) < 2:
        return []

    results: List[Dict[str, str]] = []
    used_item_idxs = set()

    # Emparejar respetando orden secuencial para SKUs repetidos (ej. ec24260 aparece 3 veces)
    for key, dt_str in row_candidates:
        if key.startswith("code:"):
            target_code = key[5:]
            for idx, it in enumerate(items):
                if idx in used_item_idxs:
                    continue
                it_c = str(it.get("code") or f"1.{idx+1}").strip()
                if it_c == target_code or str(idx + 1) == target_code:
                    used_item_idxs.add(idx)
                    results.append({"code": it_c, "part_number": str(it.get("part_number") or ""), "delivery_time": dt_str})
                    break
        else:
            # 1) Coincidencia exacta de SKU pendiente, 2) prefijo/subcadena pendiente
            matched_idx = None
            for idx, it in enumerate(items):
                if idx in used_item_idxs:
                    continue
                pn = str(it.get("part_number") or "").strip().lower()
                if pn and pn == key:
                    matched_idx = idx
                    break
            if matched_idx is None:
                for idx, it in enumerate(items):
                    if idx in used_item_idxs:
                        continue
                    pn = str(it.get("part_number") or "").strip().lower()
                    if pn and (pn in key or key in pn or (len(pn) >= 5 and len(key) >= 5 and pn[:5] == key[:5])):
                        matched_idx = idx
                        break
            if matched_idx is not None:
                used_item_idxs.add(matched_idx)
                it = items[matched_idx]
                results.append({
                    "code": str(it.get("code") or f"1.{matched_idx+1}").strip(),
                    "part_number": str(it.get("part_number") or ""),
                    "delivery_time": dt_str,
                })

    return results


def _extract_entities_from_voice_prompt(prompt: str, current_meta: Dict[str, Any], is_en: bool = False) -> Tuple[str, str, str]:
    raw_company = str(current_meta.get("company") or "").strip()
    raw_project = str(current_meta.get("project") or "").strip()
    raw_scope = str(current_meta.get("scope") or "").strip()

    company = raw_company or "Cliente"
    project = raw_project or "Infraestructura Tecnológica"
    scope = raw_scope or "Solo suministro"

    if not prompt:
        return company, project, scope

    explicit_client = _detect_explicit_client_in_prompt(prompt)
    low = prompt.lower()
    is_placeholder_company = not raw_company or raw_company.lower() in ("cliente", "cliente sin nombre", "client")
    if explicit_client and (is_placeholder_company or raw_company.lower() not in low):
        company = explicit_client
    if not raw_project or raw_project.lower() in ("infraestructura tecnológica", "proyecto", "proyecto sin título"):
        if "inteligencia artificial" in low or " ia " in f" {low} " or "ai " in f" {low} ":
            project = "Enterprise AI Infrastructure" if is_en else "Infraestructura de Cómputo e IA"
        elif "virtualizaci" in low or "clúster" in low or "cluster" in low:
            project = "Virtualization Cluster Infrastructure" if is_en else "Infraestructura de Virtualización"
        elif "respaldo" in low or "replicaci" in low or "contingencia" in low:
            project = "Data Protection & Replication Infrastructure" if is_en else "Infraestructura de Respaldo y Protección"
        elif "cableado" in low:
            project = "Structured Cabling Infrastructure" if is_en else "Infraestructura de Cableado Estructurado"

    if not raw_scope:
        if any(k in low for k in ["solo suministro", "supply only", "únicamente suministro", "unicamente suministro"]):
            scope = "Supply Only" if is_en else "Solo suministro"
        elif any(k in low for k in ["instalación", "instalacion", "implementación", "implementacion", "puesta en marcha", "llave en mano"]):
            scope = "Supply and Implementation" if is_en else "Suministro e Implementación"

    return company, project, scope


def _sanitize_cabling_annexes(annexes: Dict[str, Any], pref_brand: str = "Panduit", tray_brand: str = "Charofil") -> Dict[str, Any]:
    """
    Elimina cualquier remanente o alucinación de Dell, Dell Technologies, PowerEdge, servidores o GPUs
    en los textos de cableado estructurado, reemplazándolos con las marcas oficiales de cableado.
    """
    brands_combo = f"{pref_brand} y {tray_brand}"
    replacements = [
        ("Dell Technologies", brands_combo),
        ("Dell", pref_brand),
        ("DELL", pref_brand),
        ("PowerEdge", "Enlaces y Conectividad"),
        ("poweredge", "cableado estructurado"),
        ("Servidor de Inteligencia Artificial", "Infraestructura de Cableado Estructurado"),
        ("servidores locales", "nodos certificados de red"),
        ("servidores dedicados", "enlaces dedicados"),
        ("servidor empresarial", "infraestructura certificada"),
        ("servidores empresariales", "enlaces certificados empresariales"),
        ("servidores", "enlaces de cableado"),
        ("Servidores", "Enlaces Certificados"),
        ("servidor", "enlace certificado"),
        ("Servidor", "Enlace Certificado"),
        ("Blackwell", "PoE++ (802.3bt)"),
        ("GPU", "enlace UTP"),
        ("gpus", "enlaces UTP"),
    ]

    def _clean_val(val):
        if isinstance(val, str):
            res = val
            for src, dst in replacements:
                res = res.replace(src, dst)
            return res
        elif isinstance(val, list):
            return [_clean_val(v) for v in val]
        elif isinstance(val, tuple):
            return tuple(_clean_val(v) for v in val)
        elif isinstance(val, dict):
            return {k: _clean_val(v) for k, v in val.items()}
        return val

    return _clean_val(annexes)


def deduce_annexes_from_proposal(payload: Dict[str, Any], user_prompt: str = "") -> Dict[str, Any]:
    """
    Transforma el dictado por voz / instrucciones de chat y las partidas cotizadas
    en textos ejecutivos formales en el idioma seleccionado (Español o Inglés).
    """
    meta = dict(payload.get("metadata", {}))
    lang_str = str(meta.get("language", "Español")).strip().lower()
    is_en = lang_str.startswith("ingl") or lang_str.startswith("en")
    calc_snap = calculate_proposal(payload)
    leasing_info = calc_snap.get("leasing") or {}
    lease_enabled = bool(leasing_info.get("enabled", False))
    lease_currency = str(calc_snap.get("metadata", {}).get("currency") or meta.get("currency") or "USD").upper()
    lease_copy = build_leasing_justification_content(leasing_info, lease_currency, is_en=is_en) if lease_enabled else None

    raw_items = payload.get("items", [])
    valid_items = [
        it for it in raw_items
        if float(it.get("qty", 0) or 0) > 0
        and (float(it.get("base_cost_mxn", 0) or 0) > 0 or float(it.get("base_cost_usd", 0) or 0) > 0 or float(it.get("unit_price", 0) or 0) > 0)
        and not _is_noise_or_email_line(str(it.get("description", "")))
    ]
    if not valid_items:
        valid_items = [it for it in raw_items if not _is_noise_or_email_line(str(it.get("description", "")))][:8]

    prompt_raw = (user_prompt or "").strip()
    company, project, scope = _extract_entities_from_voice_prompt(prompt_raw, meta, is_en=is_en)
    meta["company"] = company
    meta["project"] = project
    meta["scope"] = scope

    # Extraer cuadros de texto existentes y anexos subidos
    annexes_in = payload.get("annexes", {})
    word_in = annexes_in.get("word_details", {}) or payload.get("word_details", {})
    excel_in = annexes_in.get("excel_notes", {}) or payload.get("excel_notes", {})
    pptx_in = annexes_in.get("pptx_details", {}) or payload.get("pptx_details", {})
    raw_annex_txt = str(annexes_in.get("raw_text") or "").strip()
    existing_text_context = {
        "antecedentes": word_in.get("antecedentes", ""),
        "alcance_tecnico": (word_in.get("alcance_tecnico", "") or "")[:3000],
        "justificacion": word_in.get("justificacion_tecnica", "") or word_in.get("justificacion", ""),
        "entregables": (word_in.get("entregables", "") or "")[:1200],
        "supuestos": excel_in.get("technical_assumptions", ""),
        "uploaded_annex_excerpt": raw_annex_txt[:4000] if raw_annex_txt else "",
        "pptx_current_situation": pptx_in.get("current_situation", []),
        "pptx_proposed_solution": pptx_in.get("proposed_solution", []),
    }

    # -----------------------------------------------------------------------
    # Detección Inteligente de Dominancia de Hardware (Cómputo/IA vs Cableado)
    # -----------------------------------------------------------------------
    compute_score = 0
    cabling_score = 0

    compute_signals = [
        "server", "servidor", "poweredge", "proliant", "thinksystem", "xeon", "epyc",
        "processor", "procesador", "rdimm", "ddr4", "ddr5", "nvme", "ssd", "rtx",
        "gpu", "h100", "a100", "b200", "blackwell", "powerstore", "storage",
        "almacenamiento", "vmware", "vsphere", "san", "switch s5", "connectx", "broadcom",
        "computo", "cómputo", "inteligencia artificial", "workstation", "precision", "latitude"
    ]

    cabling_signals = [
        "cableado estructurado", "cat 6", "cat 6a", "cat6", "utp", "f/utp", "bobina 305",
        "jack rj45", "jack modular", "patch panel", "patch cord", "faceplate", "escalerilla",
        "charola tipo malla", "charofil", "cablofil", "mg-50", "cf54", "dsx-8000", "linkware",
        "fibra optica mpo", "mpo propel", "mpo-24", "troncal mpo", "tia-568", "tia-569"
    ]

    for it in valid_items:
        desc_l = str(it.get("description", "")).lower()
        vend_l = str(it.get("vendor", "")).lower()
        comb = f"{desc_l} {vend_l}"
        if any(cs in comb for cs in compute_signals):
            compute_score += 2
        if any(cb in comb for cb in cabling_signals):
            cabling_score += 2

    # Revisar contexto y dictado del usuario
    low_prompt = f"{prompt_raw} {company} {project} {scope}".lower()
    if any(cs in low_prompt for cs in ["servidor", "server", "ia", "inteligencia artificial", "gpu", "storage", "datacenter", "virtualizaci", "nube", "cluster"]):
        compute_score += 3
    if any(cb in low_prompt for cb in ["cableado", "cabling", "escalerilla", "charola", "jack", "fluke", "cat 6", "cat 6a", "tia-568", "tia-569"]):
        cabling_score += 3

    module_hint = str(payload.get("module") or meta.get("module") or "").lower()
    if module_hint == "cabling":
        is_cabling = compute_score == 0 or cabling_score >= compute_score
    elif module_hint in ["datacenter", "infraestructura"]:
        is_cabling = False
    else:
        # Clasificación por dominancia
        if compute_score > cabling_score:
            is_cabling = False
        elif cabling_score > compute_score:
            is_cabling = True
        else:
            is_cabling = False

    target_lang_name = "Formal Business English" if is_en else "Español Ejecutivo Formal"
    leasing_prompt_block = ""
    if lease_enabled and lease_copy:
        leasing_prompt_block = (
            f"\nMODALIDAD FINANCIERA ACTIVA — ARRENDAMIENTO PURO CON OPCIÓN DE ADQUISICIÓN $1.00 USD:\n"
            f"- Plazo: {leasing_info['term_months']} meses ({leasing_info['term_years']} años) | Factor: {leasing_info['factor']:.4f} | "
            f"Renta mensual estimada: ${leasing_info['monthly_rent']:,.2f} {lease_currency} + IVA | Opción de adquisición al término: ${leasing_info['buyout_usd']:,.2f} USD.\n"
            f"- OBLIGATORIO incluir en `word_details.justificacion_tecnica`, `pptx_details.proposed_solution`, `pptx_details.justification_bullets` y `exec_summary` "
            f"las ventajas estratégicas y fiscales del Arrendamiento Puro: 100% deducible fiscalmente al manejarse como servicio / gasto operativo (OPEX) "
            f"contra la deducción lenta vía depreciación de la compra física de activo fijo (CAPEX), cero descapitalización inicial, preservación de flujo de efectivo y líneas de crédito, "
            f"y adquisición final por $1.00 USD al concluir el plazo.\n"
        )
    else:
        leasing_prompt_block = (
            "\nMODALIDAD FINANCIERA ACTIVA: COMPRA TRADICIONAL (Arrendamiento Puro DESACTIVADO). "
            "NO menciones Arrendamiento Puro, comparativa OPEX vs CAPEX ni opción de compra de $1.00 USD.\n"
        )
    
    if is_cabling:
        sys_inst = (
            f"Eres el Director de Consultoría e Ingeniería Preventa de Telecomunicaciones y Cableado Estructurado de MTnet Services. "
            f"ESTE ES UN PROYECTO 100% DE CABLEADO ESTRUCTURADO, CANALIZACIONES Y FIBRA ÓPTICA (ANSI/TIA-568, ANSI/TIA-569, ANSI/TIA-942, CERTIFICACIÓN FLUKE NETWORKS DSX-8000). "
            f"QUEDA ESTRICTAMENTE PROHIBIDO MENCIONAR SERVIDORES, COMPUTO, POWEREDGE, GPUS, ALMACENAMIENTO O EXPEDIENTES/CARPETAS DE IA. "
            f"Debes enfocarte exclusivamente en conectividad física, tendido y peinado de cable UTP/F-UTP, canalizaciones de escalerilla tipo malla, backbone de fibra óptica MPO, identificación normativa TIA-606 y certificación con reflectómetro/certificador Fluke DSX-8000. "
            f"REGLA DE ORO DE TONO Y VOZ:\n"
            f"Escribe SIEMPRE en tono afirmativo en primera persona institucional de MTnet (ej. 'Esta propuesta incluye...', 'MTnet suministra, canaliza, conectoriza y certifica...', 'Nuestra ingeniería contempla...').\n"
            f"NUNCA redactes como si fuera un pliego de licitación o pliego petitorio hacia un tercero (está prohibido escribir 'El licitante deberá', 'El proveedor debe', 'Se deberá contar con'). "
            f"{leasing_prompt_block}"
            f"Redacta todos los textos de salida en {target_lang_name} de manera fluida y ejecutiva. "
            f"Devuelve JSON con: {{'metadata': {{'company': str, 'project': str, 'scope': str}}, "
            "'excel_notes': {'delivery_time': str, 'technical_assumptions': str, 'payment_terms_1': str, 'payment_terms_2': str, 'payment_terms_3': str}, "
            "'word_details': {'section_title': str, 'subtitle': str, 'antecedentes': str, 'alcance_tecnico': str, 'justificacion_tecnica': str, 'entregables': str}, "
            "'pptx_details': {'cover_title': str, 'cover_subtitle': str, 'summary_headline': str, "
            "'pillar_1_title': str, 'pillar_1_desc': str, 'pillar_2_title': str, 'pillar_2_desc': str, "
            "'current_situation': [str, str, str], 'proposed_solution': [str, str, str], "
            "'justification_bullets': [{'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}], "
            "'justification_footer': str, "
            "'sequence_title': str, 'steps': [{'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}], 'sequence_footer': str}, "
            "'exec_summary': str (4a salida dedicada al Resumen Ejecutivo interno para todo el equipo: 2-3 oraciones claras explicando de qué se trata el proyecto, su propósito, alcance y equipos/servicios clave en tono formal, sin mencionar 'autorización' ni copiar dictado crudo), "
            "'assistant_reply': str}"
        )
    else:
        has_service_items = any(
            it.get("cost_type") in ("MT Service", "Inst. Specialized", "Inst. Conduit", "Inst. SCS")
            for it in valid_items
        )
        scope_l = scope.lower()
        supply_only = ("solo suministro" in scope_l or "supply only" in scope_l) and not has_service_items
        sys_inst = (
            f"Eres el Director de Consultoría e Ingeniería Preventa de Soluciones Empresariales y Tecnología de MTnet Services. "
            f"Interpreta conjuntamente las partidas reales cotizadas y las instrucciones o dictado del usuario. "
            f"REGLAS ESTRICTAS DE FIDELIDAD:\n"
            f"1. Escribe en tono afirmativo institucional de MTnet ('Esta propuesta incluye...', 'MTnet suministra...'). NUNCA redactes como pliego de licitación.\n"
            f"2. Basa TODA afirmación exclusivamente en las partidas activas, metadatos y dictado del proyecto activo.\n"
            f"3. PROHIBIDO inventar marcas, modelos, capacidades, certificaciones, garantías, soporte 7x24, IA, GPUs, On-Premise, soberanía de datos, 100GbE o ProSupport Plus salvo que aparezcan explícitamente en las partidas o dictado. NUNCA agregues '(Soberanía de Datos)' ni inventes textos en el campo scope.\n"
            f"4. CONDICIONES COMERCIALES: Si el tiempo de entrega o hitos de pago (payment_terms_1/2/3) NO aparecen en metadata/dictado/cajas existentes, coloca literalmente '{'To be confirmed' if is_en else 'Por definir'}'. NO inventes '6-8 semanas' ni porcentajes '40%/40%/20%'.\n"
            f"5. ALCANCE ({scope}): {'ESTE PROYECTO ES SOLO SUMINISTRO (NO incluye servicios ni instalación). NO afirmes llave en mano, instalación en sitio, configuración, ni puesta en marcha.' if supply_only else 'Solo menciona instalación, configuración o soporte si está respaldado por partidas de servicio o el alcance.'}\n"
            f"6. NO menciones normas de cableado estructurado pasivo (TIA-568/Fluke) salvo que haya partidas de cableado explícitas.\n"
            f"7. CLIENTE Y DICTADO: Si el dictado del usuario indica un cliente distinto al actual (ej. 'Proyecto para Pablo Cañedo (el cliente)'), usa ese cliente del dictado en `metadata.company` y en todos los textos. Si el dictado describe agrupación/paquetes, redáctalo con claridad respetando las partidas reales.\n"
            f"8. SECUENCIA DE ENTREGA / IMPLEMENTACIÓN ('sequence_title', 'steps', 'sequence_footer'): Genera exactamente 4 pasos reales y concretos acordes al proyecto y su alcance (NO genéricos): "
            f"{'siendo SOLO SUMINISTRO, usa la ruta real de abastecimiento y logística (ej. 1. Recepción de Orden de Compra, 2. Procesamiento de pedido con fabricante/mayorista, 3. Fabricación, embarque y tránsito, 4. Llegada y entrega al cliente con garantías), y en sequence_footer indica únicamente la confirmación del programa tras la Orden de Compra (NO menciones instalación en sitio ni exclusiones en sequence_footer)' if supply_only else 'adapta los 4 pasos estrictamente a los equipos, servicios, entrega y puesta en marcha reales del proyecto'}.\n"
            f"9. ALCANCE EN WORD Y ENTREGAS POR PARTIDA: En 'word_details.alcance_tecnico', redacta únicamente párrafos o viñetas claras sobre modalidad, alcance y cobertura general; PROHIBIDO generar tablas Markdown ('| ... |') ni repetir partida por partida las máquinas/SKUs (eso ya aparece en la tabla oficial de Alcance Técnico y Económico). "
            f"Además, SOLO llena 'item_delivery_times' (con UN elemento por CADA partida en el mismo orden usando su `code` exacto `1.1`, `1.2`, etc., incluso si dos partidas comparten SKU) cuando el dictado o anexo especifique tiempos de entrega por partida/máquina o una tabla SKU-semanas. Si el usuario pide sumar margen de semanas (ej. 'si dice 10 poner de 10 a 12' o 'agregar 2 semanas más'), aplica esa suma dando el rango '10 a 12 semanas' SIN escribir frases como 'margen' ni 'le agregué'. Si el plazo es único/global, devuelve 'item_delivery_times': [].\n"
            f"{leasing_prompt_block}"
            f"Redacta todos los textos de salida en {target_lang_name}. "
            "Devuelve JSON con: {'metadata': {'company': str, 'project': str, 'scope': str}, "
            "'excel_notes': {'delivery_time': str, 'technical_assumptions': str, 'payment_terms_1': str, 'payment_terms_2': str, 'payment_terms_3': str}, "
            "'word_details': {'section_title': str, 'subtitle': str, 'antecedentes': str, 'alcance_tecnico': str, 'justificacion_tecnica': str, 'entregables': str}, "
            "'pptx_details': {'cover_title': str, 'cover_subtitle': str, 'summary_headline': str, "
            "'pillar_1_title': str, 'pillar_1_desc': str, 'pillar_2_title': str, 'pillar_2_desc': str, "
            "'current_situation': [str, str, str], 'proposed_solution': [str, str, str], "
            "'justification_bullets': [{'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}], "
            "'justification_footer': str, "
            "'sequence_title': str, 'steps': [{'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}, {'title': str, 'desc': str}], 'sequence_footer': str}, "
            "'item_delivery_times': [{'code': str, 'part_number': str, 'delivery_time': str}], "
            "'exec_summary': str (4a salida dedicada al Resumen Ejecutivo interno para todo el equipo: 2-3 oraciones claras explicando de qué se trata el proyecto, su propósito, alcance y equipos/servicios clave en tono formal, sin mencionar 'autorización' ni copiar dictado crudo), "
            "'assistant_reply': str}"
        )

    ai_res = _call_gemini_json(
        system_instruction=sys_inst,
        user_content=json.dumps({
            "is_structured_cabling_project": is_cabling,
            "language": target_lang_name,
            "user_voice_dictation": prompt_raw,
            "existing_form_boxes": existing_text_context,
            "metadata": meta,
            "leasing": leasing_info if lease_enabled else {"enabled": False},
            "items": valid_items[:30],
        }, ensure_ascii=False),
    )
    pref_brand = meta.get("preferred_brand") or meta.get("brand") or "Panduit"
    tray_brand = meta.get("tray_brand") or "Charofil"

    existing_xl_in = dict(payload.get("annexes", {}).get("excel_notes", {}) or {})
    if not lease_enabled:
        p1_prev = str(existing_xl_in.get("payment_terms_1") or "").strip()
        if p1_prev.startswith("Esquema de Arrendamiento Puro") or p1_prev.startswith("Pure Operating Lease"):
            existing_xl_in["payment_terms_1"] = ""
    tbd_label = "To be confirmed" if is_en else "Por definir"
    explicit_deliv = str(meta.get("delivery_weeks") or existing_xl_in.get("delivery_time") or "").strip()

    if ai_res and "word_details" in ai_res and "pptx_details" in ai_res:
        ai_meta = ai_res.get("metadata") or {}
        new_meta = dict(meta)
        orig_company = str(payload.get("metadata", {}).get("company") or "").strip()
        orig_project = str(payload.get("metadata", {}).get("project") or "").strip()
        orig_scope = str(payload.get("metadata", {}).get("scope") or "").strip()
        explicit_in_prompt = _detect_explicit_client_in_prompt(prompt_raw)
        if explicit_in_prompt and (not orig_company or orig_company.lower() in ("cliente", "cliente sin nombre", "client") or orig_company.lower() not in prompt_raw.lower()):
            new_meta["company"] = explicit_in_prompt
        elif ai_meta.get("company"):
            ai_c = str(ai_meta["company"]).strip()
            if not orig_company or orig_company.lower() in ("cliente", "cliente sin nombre", "client") or (prompt_raw and orig_company.lower() not in prompt_raw.lower() and ai_c.lower() in prompt_raw.lower()):
                new_meta["company"] = ai_c
        if (not orig_project or orig_project.lower() in ("infraestructura tecnológica", "proyecto")) and ai_meta.get("project"):
            new_meta["project"] = str(ai_meta["project"]).strip()
        if not orig_scope and ai_meta.get("scope"):
            ai_sc = str(ai_meta["scope"]).strip()
            if "soberan" not in ai_sc.lower() or "soberan" in prompt_raw.lower():
                new_meta["scope"] = ai_sc
        default_pay = {
            "delivery_time": explicit_deliv or tbd_label,
            "payment_terms_1": str(existing_xl_in.get("payment_terms_1") or "").strip() or (
                lease_copy["terms_bullet"] if (lease_enabled and lease_copy) else tbd_label
            ),
            "payment_terms_2": str(existing_xl_in.get("payment_terms_2") or "").strip() or tbd_label,
            "payment_terms_3": str(existing_xl_in.get("payment_terms_3") or "").strip() or tbd_label,
        }
        ai_xl = ai_res.get("excel_notes") or {}
        tbd_variants = ("por definir", "to be confirmed", "tbd", "n/a")
        xl_n = dict(default_pay)
        if str(existing_xl_in.get("technical_assumptions") or "").strip():
            xl_n["technical_assumptions"] = str(existing_xl_in["technical_assumptions"]).strip()
        for k, v in ai_xl.items():
            v_str = str(v or "").strip()
            if not v_str:
                continue
            cur_v = str(xl_n.get(k) or "").strip()
            # No pisar un tiempo de entrega o hito real ya capturado con "Por definir"
            if k in ("delivery_time", "payment_terms_1", "payment_terms_2", "payment_terms_3"):
                if cur_v and cur_v.lower() not in tbd_variants and v_str.lower() in tbd_variants:
                    continue
            xl_n[k] = v_str
        effective_prompt = prompt_raw or str(annexes_in.get("user_prompt") or "").strip()
        annexes_res = {
            "user_prompt": effective_prompt,
            "excel_notes": xl_n,
            "word_details": ai_res["word_details"],
            "pptx_details": ai_res["pptx_details"],
            "exec_summary": str(ai_res.get("exec_summary") or "").strip(),
        }
        if raw_annex_txt:
            annexes_res["raw_text"] = raw_annex_txt
        if is_cabling:
            annexes_res = _sanitize_cabling_annexes(annexes_res, pref_brand, tray_brand)
        ai_idts = _normalize_item_delivery_times(ai_res.get("item_delivery_times"))
        det_idts = _extract_item_delivery_times_from_prompt(prompt_raw, valid_items, is_en=is_en)
        # Si el extractor determinista captó la lista de partidas/semanas del usuario (ej. 14 renglones con SKUs repetidos), priorizarlo si cubre más partidas o complementar
        if len(det_idts) >= max(2, len(ai_idts)):
            final_idts = det_idts
        else:
            final_idts = ai_idts
        if lease_enabled and lease_copy:
            wd_ai = annexes_res.get("word_details") or {}
            j_cur = str(wd_ai.get("justificacion_tecnica") or wd_ai.get("justificacion") or "").strip()
            if "arrendamiento" not in j_cur.lower() and "opex" not in j_cur.lower() and "lease" not in j_cur.lower():
                wd_ai["justificacion_tecnica"] = f"{j_cur}\n\n{lease_copy['summary_paragraph']}".strip()
            annexes_res["word_details"] = wd_ai
        return {
            "metadata": new_meta,
            "annexes": annexes_res,
            "item_delivery_times": final_idts,
            "assistant_reply": ai_res.get("assistant_reply", "Outputs generated with AI."),
        }

    deliv_match = re.search(r"(\d+\s*(?:a|-|to)\s*\d+\s*(?:semanas|días|dias|weeks|days)|\d+\s*(?:semanas|días|dias|weeks|days))", prompt_raw, re.IGNORECASE)
    delivery_time = (deliv_match.group(1) if deliv_match else explicit_deliv) or tbd_label

    if is_cabling:
        cabling_vendors = sorted(list({
            str(it.get("vendor", "")).strip() 
            for it in valid_items 
            if it.get("vendor") and it.get("vendor") not in ["Proveedor", "Dell", "Dell Technologies"]
        }))
        vendors_str = ", ".join(cabling_vendors) if cabling_vendors else f"{pref_brand} y {tray_brand}"
    else:
        vendors = sorted(list({str(it.get("vendor", "")).strip() for it in valid_items if it.get("vendor") and str(it.get("vendor", "")).strip().lower() not in ("proveedor", "n/a", "")}))
        vendors_str = ", ".join(vendors) if vendors else ("Selected Hardware" if is_en else "Marcas Cotizadas")

    item_summaries = []
    equip_bullets = []
    for it in valid_items[:6]:
        qty = int(float(it.get("qty", 1) or 1))
        unit = it.get("unit", "ea" if is_en else "pza")
        vendor = it.get("vendor") or (pref_brand if is_cabling else "MTnet")
        if is_cabling and vendor in ["Dell", "Dell Technologies", "Proveedor"]:
            vendor = pref_brand
        sku = it.get("part_number", "")
        desc_lines = [ln.strip(" -•") for ln in str(it.get("description", "")).splitlines() if ln.strip()]
        headline = desc_lines[0].replace("Modelo:", "").strip() if desc_lines else f"{vendor} {sku}"
        specs = "; ".join(desc_lines[1:3]) if len(desc_lines) > 1 else ""
        item_summaries.append(f"• {qty} {unit} — {vendor} {headline} ({sku}){': ' + specs if specs else '.'}")
        equip_bullets.append(f"{qty}× {vendor} {headline[:65]} ({sku}).")

    low = prompt_raw.lower()
    has_services_scope = (
        any(it.get("cost_type") in ("MT Service", "Inst. Specialized", "Inst. Conduit", "Inst. SCS") for it in valid_items)
        or any(w in scope.lower() for w in ("instal", "llave", "implement", "servicio", "puesta"))
    )
    if is_cabling:
        is_ai_case = False
    else:
        is_ai_case = (
            "inteligencia artificial" in low
            or " ia " in f" {low} "
            or any(
                any(k in str(it.get("description", "")).lower() for k in ["xe7745", "nvidia ai enterprise", "h100", "h200", "b200"])
                for it in valid_items
            )
        )

    if is_en:
        if is_cabling:
            word_section_title = f"STRUCTURED CABLING & TELECOMMUNICATIONS PATHWAYS · {company.upper()}"
            word_subtitle = (
                f"Certified Structured Cabling Infrastructure (ANSI/TIA-568/569/942), "
                f"Mesh Cable Tray Pathways, and Fluke Networks DSX-8000 Link Certification"
            )
            antecedentes_text = (
                f"{company} requires the modernization and standardization of its passive network layer through the deployment "
                f"of a fully certified Structured Cabling System (SCS) and telecommunications pathways. The primary objective is "
                f"to replace legacy, non-standard, or uncertified cabling with an enterprise-grade infrastructure engineered "
                f"under ANSI/TIA-568 (Commercial Building Telecommunications), ANSI/TIA-569 (Pathways and Spaces), and ANSI/TIA-942 standards.\n\n"
                f"MTnet Services presents this turnkey proposal integrating industry-leading connectivity ({vendors_str}) "
                f"backed by certified engineering, structured cable combing, and complete link certification."
            )
            alcance_text = (
                f"The technical scope includes the supply, pathway routing, installation, and certification of the following components configured for {company}:\n\n"
                + ("\n".join(item_summaries) if item_summaries else f"• Enterprise structured cabling hardware and professional services ({vendors_str}).")
            )
            justificacion_text = (
                f"The technological justification for upgrading the structured cabling infrastructure lies in the critical need to eliminate "
                f"network degradation, packet retransmissions, and intermittent connectivity caused by legacy, uncertified cabling and improper pathways. "
                f"Deploying certified Cat 6/6A copper links and low-loss MPO fiber backbones ({vendors_str}) guarantees optimal bandwidth throughput, "
                f"full support for high-power Power over Ethernet (PoE++ / IEEE 802.3bt), and preparation for 10GbE / 40GbE / 100GbE enterprise backbones. "
                f"Furthermore, testing 100% of links with Fluke Networks DSX-8000 analyzers provides verifiable performance compliance and qualifies {company} "
                f"for a 20-to-25-year manufacturer application warranty backed by MTnet's certified engineering."
            )
            entregables_text = (
                f"1. Complete supply and deployment of {vendors_str} structured cabling, pathways, and connectivity hardware.\n"
                "2. 100% permanent link and channel certification test reports using Fluke Networks DSX-8000 in native LinkWare / PDF format.\n"
                "3. ANSI/TIA-606 compliant cable labeling, as-built node distribution drawings, and 25-year manufacturer system warranty registration."
            )
            excel_assumptions = (
                f"Turnkey Structured Cabling proposal for {company} ({project}). "
                "Scope includes supply, cable tray routing, cabling, termination, labeling, and Fluke DSX-8000 certification. "
                "Assumes free access to ceiling plenums, risers, and IDF telecommunications rooms during agreed working schedules."
            )
            cover_title = f"{company.upper()} | STRUCTURED CABLING & FIBER"
            cover_subtitle = f"Certified ANSI/TIA-568/569/942 Infrastructure · {vendors_str}"
            summary_headline = f"Enterprise structured cabling, mesh pathways, and Fluke Networks certification for {company}"
            p1_title = "01  ANSI/TIA-568 Horizontal & Backbone Cabling"
            p1_desc = f"Enterprise {vendors_str} copper and low-loss MPO fiber optic infrastructure engineered for high throughput."
            p2_title = "02  Fluke DSX-8000 Testing & 25-Year Warranty"
            p2_desc = "100% link certification with Fluke Networks analyzers and manufacturer system warranty registration."
            curr_sit = [
                f"Passive infrastructure at {company} requiring standardization under ANSI/TIA standards.",
                "Need for certified high-speed copper and fiber links supporting PoE++ and VoIP/Data traffic.",
                "Demand for formal pathway management, cable combing, and complete link certification.",
            ]
            prop_sol = [
                f"Deployment of high-performance {vendors_str} structured cabling and pathway containment.",
                "100% field testing and link validation using Fluke Networks DSX-8000 cable analyzers.",
                "Turnkey execution with as-built drawings, LinkWare reports, and 25-year manufacturer warranty.",
            ]
        else:
            scope_phrase = f"{scope} including supply and configured services" if has_services_scope else f"{scope} (hardware/licensing supply only as itemized)"
            word_section_title = f"BACKGROUND & TECHNICAL SCOPE · {company.upper()}"
            word_subtitle = f"{project} — {scope} ({vendors_str})"
            antecedentes_text = (
                f"{company} is advancing the \"{project}\" initiative to address its operational and technological requirements "
                f"with reliable equipment aligned to the project scope.\n\n"
                f"MTnet Services presents this proposal under the {scope.lower()} modality, covering the specific {vendors_str} "
                f"line items listed in the commercial schedule."
            )
            alcance_text = (
                f"The technical scope covers {scope_phrase} for {company}:\n\n"
                + ("\n".join(item_summaries) if item_summaries else f"• Items defined in {project} ({vendors_str}).")
            )
            entregables_text = (
                f"1. Delivery of all specified line items ({vendors_str}) according to approved configurations.\n"
                f"2. Execution strictly aligned to scope: {scope} (Estimated delivery: {delivery_time}).\n"
                "3. Serial number listing, manufacturer warranty details per quoted item, and delivery documentation."
            )
            excel_assumptions = (
                f"Technical and commercial proposal for {company} ({project}). "
                f"Scope: {scope}. Only the items explicitly quoted are included; any additional installation, cabling, civil works, or services not itemized are quoted separately."
            )
            cover_title = f"{company.upper()} | {project.upper()}"
            cover_subtitle = f"{scope} · {vendors_str}"
            summary_headline = f"Proposed {project} solution tailored for {company}"
            p1_title = "01  Quoted Equipment & Solution Scope"
            p1_desc = equip_bullets[0] if equip_bullets else f"Line items configured in {vendors_str} for {company}."
            p2_title = "02  Delivery & Commercial Alignment"
            p2_desc = f"Modality: {scope}. Delivery lead time: {delivery_time}. Backing aligned to quoted warranties."
            curr_sit = [
                f"Requirement at {company} for the project: {project}.",
                f"Need for vetted {vendors_str} equipment aligned to operational capacity and budget.",
                f"Agreed execution scope ({scope}) with delivery lead time: {delivery_time}.",
            ]
            prop_sol = equip_bullets[:3] if len(equip_bullets) >= 3 else (equip_bullets + [
                f"Manufacturer warranty coverage strictly as stated in each {vendors_str} line item.",
                f"Execution aligned to {scope} and confirmed project parameters.",
            ])[:3]

        if not is_cabling:
            justificacion_text = (
                f"This proposal equips {company} with current-generation {vendors_str} components configured specifically for {project}, "
                f"eliminating compatibility risks and aligning directly with the technical and commercial scope ({scope}). "
                f"Every specification and commitment corresponds strictly to the quoted line items."
            )

        pay1 = str(existing_xl_in.get("payment_terms_1") or "").strip() or (
            lease_copy["terms_bullet"] if (lease_enabled and lease_copy) else tbd_label
        )
        pay2 = str(existing_xl_in.get("payment_terms_2") or "").strip() or tbd_label
        pay3 = str(existing_xl_in.get("payment_terms_3") or "").strip() or tbd_label
    else:
        if is_cabling:
            word_section_title = f"CABLEADO ESTRUCTURADO, CANALIZACIONES Y FIBRA ÓPTICA · {company.upper()}"
            word_subtitle = (
                f"Infraestructura de Cableado Estructurado Certificado (ANSI/TIA-568/569/942), "
                f"Canalizaciones de Escalerilla Tipo Malla y Certificación Fluke Networks DSX-8000"
            )
            antecedentes_text = (
                f"{company} impulsa la modernización y estandarización integral de su capa física de red mediante el "
                f"despliegue de un Sistema de Cableado Estructurado (SCS) y canalizaciones normativas de última generación. "
                f"El objetivo central consiste en reemplazar tendidos degradados, empalmes no normativos y cableado obsoleto "
                f"por una infraestructura de alto rendimiento diseñada bajo las normas internacionales ANSI/TIA-568 "
                f"(Cableado en Edificios Comerciales), ANSI/TIA-569 (Espacios y Canalizaciones) y ANSI/TIA-942 (Infraestructura de Data Centers).\n\n"
                f"MTnet Services presenta esta propuesta llave en mano integrando marcas líderes ({vendors_str}), ingeniería "
                f"certificada en peinado de cable, canalización adecuada y entrega de memorias de certificación punto a punto."
            )
            alcance_text = (
                f"El alcance técnico contempla el suministro, trazado, canalización, conectorización y certificación de los siguientes componentes configurados para {company}:\n\n"
                + ("\n".join(item_summaries) if item_summaries else f"• Sistema integral de cableado estructurado, canalizaciones y accesorios {vendors_str}.")
            )
            justificacion_text = (
                f"La justificación técnica de la modernización radica en la necesidad imperativa de erradicar pérdidas de paquetes, "
                f"diafonía (NEXT/PS-NEXT) y caídas de servicio derivadas de cableados deficientes o fuera de norma. La instalación de "
                f"cobre de alto rendimiento y backbones de fibra óptica MPO ({vendors_str}) garantiza anchos de banda simétricos, disipación térmica "
                f"para alimentación PoE++ (IEEE 802.3bt de alta potencia) y preparación para velocidades de 10GbE / 40GbE / 100GbE. "
                f"Asimismo, la certificación al 100% de los enlaces con equipo reflectómetro/certificador Fluke Networks DSX-8000 asegura el "
                f"cumplimiento de estándares de enlace permanente y habilita el otorgamiento de la garantía de fábrica de 20 a 25 años del fabricante, "
                f"respaldada por la cuadrilla de ingenieros certificados de MTnet Services."
            )
            entregables_text = (
                f"1. Suministro e instalación llave en mano de cableado estructurado, escalerillas y accesorios {vendors_str}.\n"
                "2. Reportes oficiales de certificación permanente de cada enlace con equipo Fluke Networks DSX-8000 en formato nativo LinkWare y PDF.\n"
                "3. Etiquetado normativo TIA-606 en ambos extremos, planos as-built de sembrado de nodos y certificado de garantía de fábrica por 25 años."
            )
            excel_assumptions = (
                f"Propuesta de Cableado Estructurado llave en mano para {company} ({project}). "
                "Incluye suministro de cable UTP/fibra, escalerilla/canalización, herrajes, peinado, remate en patch panels y certificación Fluke Networks DSX-8000. "
                "Se asume libre acceso a áreas de trabajo, cuartos IDF/MDF y plafones en los horarios acordados."
            )
            cover_title = f"{company.upper()} | CABLEADO ESTRUCTURADO Y FIBRA"
            cover_subtitle = f"Infraestructura Certificada ANSI/TIA-568/569/942 · {vendors_str}"
            summary_headline = f"Cableado estructurado empresarial, escalerillas normativas y certificación Fluke Networks para {company}"
            p1_title = "01  Cableado Horizontal Cobre y Backbone Fibra MPO"
            p1_desc = f"Infraestructura {vendors_str} de cobre Cat 6/6A y fibra óptica de baja pérdida con canalización normativa."
            p2_title = "02  Certificación Fluke DSX-8000 y Garantía 25 Años"
            p2_desc = "Pruebas punto a punto al 100% con certificador de campo Fluke Networks y póliza de garantía de fabricante."
            curr_sit = [
                f"Infraestructura pasiva en {company} que requiere estandarización y ordenamiento bajo normas ANSI/TIA.",
                "Necesidad de enlaces certificados con capacidad PoE++ para puntos de acceso, cámaras y puestos de trabajo.",
                "Falta de canalizaciones estructuradas, peinado de cable y reportes de certificación de enlaces.",
            ]
            prop_sol = [
                f"Instalación de cableado estructurado {vendors_str} y canalizaciones de escalerilla tipo malla.",
                "Certificación electrónica del 100% de enlaces con analizadores de cable Fluke Networks DSX-8000.",
                "Entrega de planos as-built, reportes de pruebas LinkWare y registro de garantía de fabricante por 25 años.",
            ]
        else:
            scope_phrase_es = f"{scope} conforme a los equipos y servicios cotizados" if has_services_scope else f"{scope} (suministro exclusivo de las partidas especificadas)"
            word_section_title = f"ANTECEDENTES Y ALCANCE · {company.upper()}"
            word_subtitle = f"{project} — {scope} ({vendors_str})"
            antecedentes_text = (
                f"{company} impulsa el proyecto \"{project}\" con el objetivo de atender sus requerimientos operativos y tecnológicos "
                f"mediante equipamiento confiable alineado al alcance definido.\n\n"
                f"MTnet Services presenta esta propuesta bajo la modalidad de {scope.lower()}, integrando únicamente las partidas de {vendors_str} "
                f"detalladas en la cotización."
            )
            alcance_text = (
                f"El alcance técnico contempla {scope_phrase_es} para {company}:\n\n"
                + ("\n".join(item_summaries) if item_summaries else f"• Partidas definidas en {project} ({vendors_str}).")
            )
            entregables_text = (
                f"1. Suministro de las partidas especificadas ({vendors_str}) conforme a configuraciones autorizadas.\n"
                f"2. Ejecución estricta bajo modalidad: {scope} (Tiempo estimado de entrega: {delivery_time}).\n"
                "3. Relación de números de serie, pólizas de garantía aplicables por partida y documentación de entrega."
            )
            excel_assumptions = (
                f"Propuesta técnica-comercial para {company} ({project}). Alcance: {scope}. "
                "Solo se suministrará lo descrito explícitamente en la cotización; cualquier adecuación, instalación o servicio no desglosado se cotiza por separado."
            )
            cover_title = f"{company.upper()} | {project.upper()}"
            cover_subtitle = f"{scope} · {vendors_str}"
            summary_headline = f"Propuesta {project} estructurada para {company}"
            p1_title = "01  Equipamiento y Partidas Cotizadas"
            p1_desc = equip_bullets[0] if equip_bullets else f"Suministro de partidas {vendors_str} para {company}."
            p2_title = "02  Alcance y Condiciones de Entrega"
            p2_desc = f"Modalidad: {scope}. Tiempo estimado de entrega: {delivery_time}. Garantías conforme a partidas."
            curr_sit = [
                f"Requerimiento de {company} para el proyecto: {project}.",
                f"Necesidad de equipamiento {vendors_str} alineado a la capacidad operativa requerida.",
                f"Esquema definido de {scope.lower()} con tiempo de entrega estimado: {delivery_time}.",
            ]
            prop_sol = equip_bullets[:3] if len(equip_bullets) >= 3 else (equip_bullets + [
                f"Garantías de fabricante estrictamente conforme a cada partida {vendors_str}.",
                f"Alineación técnica y comercial bajo modalidad: {scope}.",
            ])[:3]

        if not is_cabling:
            justificacion_text = (
                f"La presente propuesta dota a {company} de equipamiento {vendors_str} seleccionado específicamente para el proyecto {project}, "
                f"asegurando compatibilidad técnica, orden operativo y apego estricto al alcance acordado ({scope}). "
                f"Cada especificación y cobertura corresponde exclusivamente a las partidas activas en la cotización."
            )

        pay1 = str(existing_xl_in.get("payment_terms_1") or "").strip() or (
            lease_copy["terms_bullet"] if (lease_enabled and lease_copy) else tbd_label
        )
        pay2 = str(existing_xl_in.get("payment_terms_2") or "").strip() or tbd_label
        pay3 = str(existing_xl_in.get("payment_terms_3") or "").strip() or tbd_label

    if lease_enabled and lease_copy:
        justificacion_text = f"{justificacion_text}\n\n{lease_copy['summary_paragraph']}".strip()
        excel_assumptions = f"{excel_assumptions} {lease_copy['terms_bullet']}".strip()
        if prop_sol:
            prop_sol = [prop_sol[0], prop_sol[1] if len(prop_sol) > 1 else lease_copy["bullets"][0]["desc"], lease_copy["bullets"][0]["desc"]][:3]

    annexes_out = {
        "excel_notes": {
            "delivery_time": delivery_time,
            "technical_assumptions": excel_assumptions,
            "payment_terms_1": pay1,
            "payment_terms_2": pay2,
            "payment_terms_3": pay3,
        },
        "word_details": {
            "section_title": word_section_title,
            "subtitle": word_subtitle,
            "antecedentes": antecedentes_text,
            "justificacion_tecnica": justificacion_text,
            "alcance_tecnico": alcance_text,
            "entregables": entregables_text,
        },
        "pptx_details": {
            "cover_title": cover_title,
            "cover_subtitle": cover_subtitle,
            "summary_headline": summary_headline,
            "pillar_1_title": p1_title,
            "pillar_1_desc": p1_desc,
            "pillar_2_title": p2_title,
            "pillar_2_desc": p2_desc,
            "current_situation": curr_sit,
            "proposed_solution": prop_sol,
            "justification_title": "Justificación Tecnológica y Retorno Operativo" if not is_en else "Technological Justification & Operational Value",
            "justification_bullets": (
                lease_copy["bullets"]
                if (lease_enabled and lease_copy)
                else (
                    [
                        {"title": "Norma ANSI/TIA" if not is_en else "ANSI/TIA Standards", "desc": "Diseño e instalación estricta bajo normas TIA-568, TIA-569 y TIA-942."},
                        {"title": "Certificación Fluke" if not is_en else "Fluke Certification", "desc": "Pruebas punto a punto al 100% de enlaces con reflectómetro Fluke DSX-8000."},
                        {"title": "Soporte PoE++" if not is_en else "PoE++ Ready", "desc": "Disipación térmica y capacidad para alimentación remota 802.3bt de alta potencia."},
                        {"title": "Garantía 25 Años" if not is_en else "25-Year Warranty", "desc": "Garantía de aplicación y componentes registrada directamente ante el fabricante."},
                    ]
                    if is_cabling
                    else (
                        [
                            {"title": re.sub(r"^\d+[\s.\-–·•:]+", "", p1_title)[:32] or ("Equipamiento" if not is_en else "Equipment"), "desc": p1_desc[:135]},
                            {"title": re.sub(r"^\d+[\s.\-–·•:]+", "", p2_title)[:32] or ("Alcance" if not is_en else "Scope"), "desc": p2_desc[:135]},
                            {"title": "Alcance Operativo" if not is_en else "Operational Scope", "desc": (prop_sol[0] if prop_sol else f"Solución alineada a {scope} con entrega: {delivery_time}.")[:135]},
                            {"title": "Respaldo y Entrega" if not is_en else "Delivery & Backing", "desc": (prop_sol[-1] if prop_sol else f"Entrega: {delivery_time}. Cobertura conforme a partidas.")[:135]},
                        ]
                    )
                )
            ),
            "justification_footer": (
                f"La solución propuesta brinda a {company} equipamiento confiable y apego estricto al alcance y condiciones de {project}."
                if not is_en
                else f"The proposed solution delivers reliable equipment for {company} strictly aligned to the scope and terms of {project}."
            ),
            "sequence_title": (
                ("Cabling, Pathway & Certification Sequence" if is_cabling else ("Supply & Implementation Sequence" if has_services_scope else "Supply & Delivery Sequence"))
                if is_en
                else ("Secuencia de canalización, cableado y certificación" if is_cabling else ("Secuencia de suministro e implementación" if has_services_scope else "Secuencia recomendada de suministro y entrega"))
            ),
            "steps": (
                (
                    [
                        ("Site & Layout Check", f"Confirm cable routes, IDF placement, and {vendors_str} pathway details."),
                        ("Material Supply", f"Purchase order processing and delivery of {vendors_str} cabling and trays."),
                        ("Installation & Dressing", "Tray mounting, cable pulling, dressing, and rack termination."),
                        ("Fluke Testing & Handover", "100% Fluke DSX-8000 link certification, labeling, and As-Built closure."),
                    ]
                    if is_cabling
                    else (
                        [
                            ("Order & Readiness", f"PO reception and site/operational readiness check for {company}."),
                            ("Vendor Processing", f"Equipment/licensing order placement with {vendors_str}."),
                            ("Delivery & Setup", f"Controlled delivery ({delivery_time}) and on-site installation as itemized."),
                            ("Validation & Handover", "Operational testing, warranties delivery, and final sign-off."),
                        ]
                        if has_services_scope
                        else [
                            ("Purchase Order", f"Receive formal PO from {company} and confirm delivery address."),
                            ("Vendor Processing", f"Place order and confirm allocation with manufacturers/distributors ({vendors_str})."),
                            ("Transit & Logistics", f"Manufacturing, import, and inbound shipment tracking ({delivery_time})."),
                            ("Arrival & Delivery", "Physical delivery, serial number registry, and applicable warranty handover."),
                        ]
                    )
                )
                if is_en
                else (
                    [
                        ("Levantamiento de Rutas", f"Validar trayectorias en plano, cuarto IDF y accesorios {vendors_str}."),
                        ("Suministro de Materiales", f"Gestión de orden de compra y arribo de cableado y charola {vendors_str}."),
                        ("Canalización y Tendido", "Montaje de escalerilla, tendido ordenado, peinado y remate en racks."),
                        ("Certificación y Cierre", "Pruebas al 100% con Fluke DSX-8000, etiquetado y entrega As-Built."),
                    ]
                    if is_cabling
                    else (
                        [
                            ("Orden y Preparación", f"Recepción de OC y confirmación de sitio/requerimientos con {company}."),
                            ("Gestión con Fabricante", f"Colocación de pedido y asignación de partidas ({vendors_str})."),
                            ("Entrega e Instalación", f"Recepción controlada ({delivery_time}) y despliegue conforme a partidas."),
                            ("Pruebas y Cierre", "Verificación operativa, entrega de garantías y acta de recepción."),
                        ]
                        if has_services_scope
                        else [
                            ("Orden de Compra", f"Recepción de OC de {company} y confirmación de especificaciones/domicilio."),
                            ("Procesamiento con Fabricante", f"Colocación de pedido y asignación con marcas/mayoristas ({vendors_str})."),
                            ("Fabricación y Envío", f"Seguimiento de fabricación, importación y tránsito ({delivery_time})."),
                            ("Llegada y Entrega", "Arribo a almacén, entrega física, relación de series y garantías."),
                        ]
                    )
                )
            ),
            "sequence_footer": (
                f"Estimated lead time ({delivery_time}) applies from formal purchase order confirmation."
                if is_en
                else f"El tiempo estimado de entrega ({delivery_time}) corre a partir de la confirmación formal de la orden de compra."
            ),
        },
    }

    reply_msg = (
        f"✨ ¡Análisis completado con éxito ({'Inglés' if is_en else 'Español'})!\n"
        f"• Cliente detectado y actualizado: {company}\n"
        f"• Proyecto estructurado: {project} ({scope})\n"
        f"• Se redactaron formalmente las Notas del Excel (B38 y B41), el documento Word Membretado "
        f"y las diapositivas de la Presentación Ejecutiva PPTX."
    )

    if is_cabling:
        annexes_out = _sanitize_cabling_annexes(annexes_out, pref_brand, tray_brand)

    annexes_out["user_prompt"] = prompt_raw or str(annexes_in.get("user_prompt") or "").strip()
    if raw_annex_txt:
        annexes_out["raw_text"] = raw_annex_txt

    return {
        "metadata": meta,
        "annexes": annexes_out,
        "item_delivery_times": _extract_item_delivery_times_from_prompt(prompt_raw, valid_items, is_en=is_en),
        "assistant_reply": reply_msg,
    }
