"""
Generadores de Documentos Oficiales MTnet (generators.py):
1. Excel (.xlsm) -> Clon exacto de SCJ2926-A01_Corregido.xlsm con todas las fórmulas vivas,
   protección cambiaria DOF, hoja Listas y estilos Space Grotesk / Inter Tight Light (#0057FE / #162239),
   re-combinación exacta de celdas (Subtotal y Supuestos Técnicos), alturas de fila dinámicas,
   limpieza de Defined Names (#REF!) y costos directos reflejados en T{subtotal+1..subtotal+6} -> K2:K8.
2. Word (.docx)  -> Montado sobre la hoja membretada oficial plantilla_word.docx conservando
   encabezado y pie de página intactos, tipografía Inter Tight Light (#162139), tabla comercial (#0057FE)
   y soporte bilingüe completo (Español / Inglés).
3. Presentación (.pptx) -> Montado sobre plantilla_presentacion.pptx respetando tipografía Aptos,
   colores (#075AFF, #002781, #1C2838, #637083), tabla de Inversión Consolidada, experiencia MTnet
   y soporte bilingüe completo (Español / Inglés).
"""

from __future__ import annotations
import base64
import copy
import datetime
import io
import os
import re
import zipfile
from typing import Dict, Any, List, Tuple

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import docx
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
import pptx
from pptx.util import Pt as PptxPt, Inches as PptxInches
from pptx.dml.color import RGBColor as PptxRGB
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

from pricing_engine import (
    build_leasing_justification_content,
    calculate_proposal,
    resolve_commercial_terms_lines,
)
from parsers import _reconstruct_flowing_paragraphs, _convert_licitacion_to_mtnet_proposal


def _decode_architecture_image_png(arch_img_data: Any) -> bytes | None:
    """Decodifica imagen (data URL base64, ruta o bytes) y la normaliza a PNG estándar para Word/PPTX."""
    if not arch_img_data:
        return None
    raw_bytes: bytes | None = None
    try:
        if isinstance(arch_img_data, str) and arch_img_data.startswith("data:image"):
            _, b64_payload = arch_img_data.split(",", 1)
            raw_bytes = base64.b64decode(b64_payload)
        elif isinstance(arch_img_data, str) and os.path.exists(arch_img_data):
            with open(arch_img_data, "rb") as f_img:
                raw_bytes = f_img.read()
        elif isinstance(arch_img_data, (bytes, bytearray)):
            raw_bytes = bytes(arch_img_data)
    except Exception:
        return None

    if not raw_bytes:
        return None
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw_bytes))
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
        out = io.BytesIO()
        im.save(out, format="PNG")
        return out.getvalue()
    except Exception:
        return raw_bytes


def _copy_cell_style(src_cell, dst_cell):
    if src_cell.has_style:
        dst_cell.font = copy.copy(src_cell.font)
        dst_cell.fill = copy.copy(src_cell.fill)
        dst_cell.border = copy.copy(src_cell.border)
        dst_cell.alignment = copy.copy(src_cell.alignment)
        dst_cell.number_format = src_cell.number_format


def _is_english(meta: Dict[str, Any]) -> bool:
    lang = str(meta.get("language", "Español")).strip().lower()
    return lang.startswith("ingl") or lang.startswith("en")


def _translate_es_to_en_fallback(txt: str) -> str:
    """Si el usuario cambió el selector a Inglés sin volver a pulsar Auto-Deducir, traduce las frases estándar."""
    if not txt:
        return ""
    replacements = [
        ("6-8 semanas", "6-8 weeks"),
        ("semanas", "weeks"),
        ("días", "days"),
        ("ANTECEDENTES Y ALCANCE DE LA PROPUESTA", "BACKGROUND & PROPOSAL SCOPE"),
        ("ANTECEDENTES Y ALCANCE", "BACKGROUND & TECHNICAL SCOPE"),
        ("ANTECEDENTES", "BACKGROUND"),
        ("Favor de revisar y validar infraestructura y requerimientos (energía/UPS, red, cableado y licencias). Solo se suministrará lo descrito en la cotización; lo no especificado queda fuera de alcance y se cotiza aparte. Entrega y existencia sujetas a fabricante, pueden variar por inventario/logística.",
         "Please review and validate site infrastructure requirements (power/UPS, network, cabling, and licenses). Only the items explicitly described in this quotation will be supplied; any unspecified items are out of scope and quoted separately. Subject to manufacturer lead time and inventory availability."),
        ("Facturación del monto total del anticipo (40%) a la recepción de la orden de compra",
         "40% advance payment invoice upon receipt of purchase order."),
        ("Facturación del 40% contra entrega de material.",
         "40% progress billing upon hardware/material delivery."),
        ("Facturación del 20% al término de los trabajos.",
         "20% final billing upon project completion."),
        ("Solo suministro", "Hardware & Licensing Supply"),
        ("Suministro e Implementación Local (Soberanía de Datos)", "On-Premise Supply & Deployment (Data Sovereignty)"),
    ]
    out = str(txt)
    for k_es, v_en in replacements:
        out = out.replace(k_es, v_en)
    return out


def generate_excel_bytes(payload: Dict[str, Any], template_xlsm_path: str) -> bytes:
    """
    Genera el archivo Excel (.xlsm) lleno con todas sus fórmulas vivas,
    ajustando dinámicamente las filas de partidas, re-combinando celdas desplazadas,
    ajustando alturas de fila y conectando costos adicionales directos a K2:K8.
    """
    calc = calculate_proposal(payload)
    meta = calc["metadata"]
    cc = calc["currency_control"]
    gp_cfg = calc["gp_config"]
    trav = calc["travel_table"]
    items = list(calc["items"])
    annex_xl = calc.get("annexes", {}).get("excel_notes", {})
    is_en = _is_english(meta)

    if not items:
        items = [{
            "section": 1,
            "code": "1.1",
            "vendor": "MTnet",
            "description": "Pending item specification" if is_en else "Partida pendiente de especificar",
            "part_number": "S/N",
            "qty": 1,
            "unit": "ea" if is_en else "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 0.0,
            "gp_var": 0.0,
            "cost_var": 0.0,
        }]

    wb = openpyxl.load_workbook(template_xlsm_path, keep_vba=True)
    ws = wb["Plantilla-USD"]

    # 1. Actualizar Metadatos y Parámetros de Control (Celdas N2:N5 de la hoja Listas usan "Español" o "Inglés")
    ws["N2"].value = "Inglés" if is_en else "Español"
    ws["N3"].value = meta.get("currency", "USD")
    ws["N4"].value = int(meta.get("validity_days", 10))
    ws["N5"].value = int(meta.get("credit_days", 30))

    ws["C12"].value = meta.get("company", "Cliente")
    ws["C16"].value = meta.get("project", "Proyecto")
    ws["C17"].value = _translate_es_to_en_fallback(meta.get("scope", "Suministro e Integración")) if is_en else meta.get("scope", "Suministro e Integración")
    ws["H12"].value = meta.get("quote_id", "SCJ2926-A01")
    ws["H14"].value = meta.get("created_by", "Tomas Orozco")
    ws["H15"].value = meta.get("author_email", "info@mtnet.com.mx")

    # Control Cambiario DOF y Fórmulas de Protección por Tiempo (usando fecha congelada si existe)
    pub_date_str = str(cc.get("dof_published_date") or "").strip()
    excel_date_val = datetime.datetime.now()
    if pub_date_str:
        try:
            excel_date_val = datetime.datetime.strptime(pub_date_str[:10], "%Y-%m-%d")
        except Exception:
            pass
    ws["N8"].value = excel_date_val
    ws["N9"].value = float(cc.get("dof_rate", 18.54))
    ws["N10"].value = float(cc.get("projected_months", 3.0))
    ws["N11"].value = "=N9*POWER(1.01115,N10)"
    ws["N12"].value = "=N9*POWER(0.991,N10)"

    # Márgenes GP por Categoría y Descuento
    ws["K15"].value = float(gp_cfg.get("Material", 0.20))
    ws["K16"].value = float(gp_cfg.get("MT Service", 0.40))
    ws["K17"].value = float(gp_cfg.get("Inst. Specialized", 0.25))
    ws["K18"].value = float(gp_cfg.get("Inst. Conduit", 0.25))
    ws["K19"].value = float(gp_cfg.get("Inst. SCS", 0.50))
    ws["K20"].value = float(gp_cfg.get("Travel Expenses", 0.30))
    ws["K21"].value = float(gp_cfg.get("general_discount", 0.0))

    ws["T2"].value = float(gp_cfg.get("mt_service_rate_usd", 45.0))
    ws["T3"].value = float(gp_cfg.get("mt_cloud_rate_usd", 60.0))

    # Tabla de Viáticos (S5:T14)
    t_rows = trav.get("rows", [])
    if t_rows:
        def _sum_cat(cat_names):
            return sum(float(r.get("unit_cost", 0.0) or 0.0) for r in t_rows if r.get("category") in cat_names)
        ws["T6"].value = _sum_cat(["Avión", "Avion", "Vuelos"])
        ws["T7"].value = _sum_cat(["Comidas", "Alimentos"])
        ws["T8"].value = float(trav.get("personas", 1) or 1)
        ws["T9"].value = _sum_cat(["Hotel", "Hospedaje"])
        ws["T10"].value = _sum_cat(["Taxis", "Traslados", "Auto / Gasolina"])
        extra_fixed = sum(
            float(r.get("row_total_mxn", 0.0) or 0.0)
            for r in t_rows
            if r.get("category") not in ["Avión", "Avion", "Vuelos", "Comidas", "Alimentos", "Hotel", "Hospedaje", "Taxis", "Traslados", "Auto / Gasolina", "Otros"]
        )
        ws["S11"].value = "Gastos Adic."
        ws["T11"].value = round(extra_fixed, 2)
        ws["T12"].value = _sum_cat(["Otros"])
        ws["T13"].value = float(trav.get("dias", 8) or 8)
        ws["T14"].value = "=((T7+T9)*MAX(1,T8)+T10+T12)*T13+T6*MAX(1,T8)+T11"
    else:
        ws["T6"].value = float(trav.get("avion", 0.0) or 0.0)
        ws["T7"].value = float(trav.get("comidas", 0.0) or 0.0)
        ws["T8"].value = float(trav.get("personas", 0.0) or 0.0)
        ws["T9"].value = float(trav.get("hotel", 0.0) or 0.0)
        ws["T10"].value = float(trav.get("taxis", 0.0) or 0.0)
        ws["T12"].value = float(trav.get("otros", 0.0) or 0.0)
        ws["T13"].value = float(trav.get("dias", 0.0) or 0.0)
        ws["T14"].value = "=((T7+T9)*MAX(1,T8)+T10+T12)*T13+T6*MAX(1,T8)"

    # 2. Capturar estilos y alturas originales de las filas del pie (filas 34..57) ANTES de insertar/borrar filas
    template_item_count = 8
    target_item_count = len(items)
    delta = target_item_count - template_item_count

    style_item_short = {col: copy.copy(ws.cell(26, col)) for col in range(1, 21)}
    style_item_tall = {col: copy.copy(ws.cell(29, col)) for col in range(1, 21)}
    footer_styles = {
        orig_r: {col: copy.copy(ws.cell(orig_r, col)) for col in range(1, 21)}
        for orig_r in range(34, 58)
    }
    footer_heights = {
        orig_r: ws.row_dimensions[orig_r].height
        for orig_r in range(34, 58)
    }

    # Descombinar G34:H34 y B41:E41 antes de mover filas para que no queden en posiciones huérfanas
    for rng_str in ["G34:H34", "B41:E41"]:
        if rng_str in [str(r) for r in ws.merged_cells.ranges]:
            ws.unmerge_cells(rng_str)

    if delta > 0:
        ws.insert_rows(34, amount=delta)
    elif delta < 0:
        ws.delete_rows(26 + target_item_count, amount=abs(delta))

    subtotal_row = 34 + delta

    # 3. Poblar partidas con sus fórmulas vivas y alturas dinámicas en filas 26 .. (26 + target_item_count - 1)
    for i, item in enumerate(items):
        r = 26 + i
        desc_str = str(item.get("description", ""))
        line_count = max(1, len(desc_str.splitlines())) + int(len(desc_str) // 95)
        src_style = style_item_tall if line_count > 2 else style_item_short

        for col in range(1, 21):
            _copy_cell_style(src_style[col], ws.cell(r, col))

        # Altura dinámica limpia por partida (sin dejar huecos de 395pt en filas cortas)
        ws.row_dimensions[r].height = max(22.0, min(360.0, line_count * 16.5 + 8.0))

        ws[f"A{r}"].value = "=IF(INDIRECT(ADDRESS(ROW()-1,COLUMN()))=0,INDIRECT(ADDRESS(ROW()-1,COLUMN()+1)),INDIRECT(ADDRESS(ROW()-1,COLUMN())))"
        ws[f"B{r}"].value = (
            '=IF(ISNUMBER(FIND(".",INDIRECT(ADDRESS(ROW()-1,COLUMN())))),'
            '_xlfn.CONCAT(LEFT(INDIRECT(ADDRESS(ROW()-1,COLUMN())),FIND(".",INDIRECT(ADDRESS(ROW()-1,COLUMN())))-1),".",MID(INDIRECT(ADDRESS(ROW()-1,COLUMN())),FIND(".",INDIRECT(ADDRESS(ROW()-1,COLUMN())))+1,LEN(INDIRECT(ADDRESS(ROW()-1,COLUMN()))))+1),'
            '_xlfn.CONCAT(INDIRECT(ADDRESS(ROW()-1,COLUMN())),".1"))'
        )
        ws[f"C{r}"].value = item.get("vendor", "")
        ws[f"D{r}"].value = desc_str
        ws[f"D{r}"].font = Font(name="Inter Tight Light", size=11 if len(desc_str) > 90 else 12, color="FF162239")
        ws[f"D{r}"].alignment = Alignment(wrap_text=True, vertical="center")

        ws[f"E{r}"].value = item.get("part_number", "")
        ws[f"F{r}"].value = float(item.get("qty", 0))
        ws[f"G{r}"].value = item.get("unit", "ea" if is_en else "pza")
        ws[f"H{r}"].value = f"=ROUND((1-Disc)*$S{r}/(1-_xlfn.XLOOKUP($J{r},$J$2:$J$7,GP_Mat:GP_Trav)-Q{r}),2)"
        ws[f"I{r}"].value = f"=F{r}*H{r}"
        ws[f"J{r}"].value = item.get("cost_type", "Material")
        ws[f"K{r}"].value = f"=IFERROR(($I{r}-$T{r})/$I{r},0)"
        ws[f"L{r}"].value = "N/A"
        ws[f"M{r}"].value = "N/A"
        ws[f"N{r}"].value = "N/A"

        base_usd = float(item.get("base_cost_usd", 0.0) or 0.0)
        base_mxn = float(item.get("base_cost_mxn", 0.0) or 0.0)
        usd_formula = item.get("base_cost_usd_formula")
        mxn_formula = item.get("base_cost_mxn_formula")
        ws[f"O{r}"].value = usd_formula if usd_formula else (base_usd if base_usd != 0 else None)
        ws[f"P{r}"].value = mxn_formula if mxn_formula else (base_mxn if base_mxn != 0 else None)
        ws[f"Q{r}"].value = float(item.get("gp_var", 0.0)) if item.get("gp_var") else None
        ws[f"R{r}"].value = float(item.get("cost_var", 0.0)) if item.get("cost_var") else None
        ws[f"S{r}"].value = f'=IF(Currency="USD",(O{r}+P{r}/$N$12)*(1+R{r}),(O{r}*$N$11+P{r})*(1+R{r}))'
        ws[f"T{r}"].value = f"=S{r}*$F{r}"

    # 4. Restaurar estilos y alturas exactas del bloque inferior (Subtotal + Notas + Condiciones) en filas (34+delta .. 57+delta)
    for orig_r in range(34, 58):
        new_r = orig_r + delta
        for col in range(1, 21):
            _copy_cell_style(footer_styles[orig_r][col], ws.cell(new_r, col))
        ws.row_dimensions[new_r].height = footer_heights[orig_r] or 20.0

    # Asegurar alturas limpias en Subtotal y Supuestos Técnicos
    ws.row_dimensions[subtotal_row].height = 25.0
    ws.row_dimensions[41 + delta].height = 64.0

    # Re-combinar exactamente en las nuevas posiciones desplazadas
    ws.merge_cells(f"G{subtotal_row}:H{subtotal_row}")
    ws.merge_cells(f"B{41 + delta}:E{41 + delta}")

    # 5. Actualizar fila de Subtotal y sumatorias de costos (filas subtotal_row .. subtotal_row + 6)
    ws[f"A{subtotal_row}"].value = 0
    ws[f"G{subtotal_row}"].value = '=IF(Currency="USD","Subtotal (USD)","Subtotal (MXN)")'
    ws[f"I{subtotal_row}"].value = "=SUMIF($A$25:INDIRECT(ADDRESS(ROW()-1,COLUMN()-8)),0,$I$25:INDIRECT(ADDRESS(ROW()-1,COLUMN())))"
    ws[f"R{subtotal_row}"].value = "Total Cost"

    # Calcular adiciones directas de costo por categoría (del Resumen Financiero manual o del constructor de viáticos)
    # para que se sumen en T{subtotal_row+1..subtotal_row+6} -> K2:K8 sin inflar las partidas de venta (I)
    manual_cat = payload.get("manual_category_costs", {}) or {}
    extra_cat_direct: Dict[str, float] = {
        "Material": float(manual_cat.get("Material", 0.0) or 0.0) + float(manual_cat.get("Additional Expenses", 0.0) or 0.0),
        "MT Service": float(manual_cat.get("MT Service", 0.0) or 0.0),
        "Inst. Specialized": float(manual_cat.get("Inst. Specialized", 0.0) or 0.0),
        "Inst. Conduit": float(manual_cat.get("Inst. Conduit", 0.0) or 0.0),
        "Inst. SCS": float(manual_cat.get("Inst. SCS", 0.0) or 0.0),
        "Travel Expenses": float(manual_cat.get("Travel Expenses", 0.0) or 0.0),
    }
    if trav.get("include_in_summary"):
        for tr_r in calc["travel_table"].get("rows", []):
            ct = tr_r.get("cost_type", "Travel Expenses")
            target_ct = "Material" if ct == "Additional Expenses" else ct
            extra_cat_direct[target_ct] = extra_cat_direct.get(target_ct, 0.0) + float(tr_r.get("row_prop_cost", 0.0) or 0.0)

    cat_offsets = [
        (1, 2, "$J2", "Material Cost", "Material"),
        (2, 3, "$J3", "MT Service Cost", "MT Service"),
        (3, 4, "$J4", "Inst. Specialized Cost", "Inst. Specialized"),
        (4, 5, "$J5", "Inst. Conduit Cost", "Inst. Conduit"),
        (5, 6, "$J6", "Inst. SCS Cost", "Inst. SCS"),
        (6, 7, "$J7", "Travel Cost", "Travel Expenses"),
    ]
    for idx_off, row_back, j_ref, label, cat_key in cat_offsets:
        rr = subtotal_row + idx_off
        ws[f"R{rr}"].value = label
        base_sumif = (
            f"SUMIF(OFFSET($J$24,2,0):INDIRECT(ADDRESS(ROW()-{row_back},10)),"
            f"{j_ref},"
            f"OFFSET($T$24,2,0):INDIRECT(ADDRESS(ROW()-{row_back},20)))"
        )
        add_val = round(extra_cat_direct.get(cat_key, 0.0), 2)
        ws[f"T{rr}"].value = f"={base_sumif}+{add_val}" if add_val > 0 else f"={base_sumif}"

    ws[f"T{subtotal_row}"].value = f"=SUM(T{subtotal_row+1}:T{subtotal_row+6})"

    # Conectar Resumen Superior (K2:K11)
    ws["K2"].value = f"=T{subtotal_row + 1}"
    ws["K3"].value = f"=T{subtotal_row + 2}"
    ws["K4"].value = f"=T{subtotal_row + 3}"
    ws["K5"].value = f"=T{subtotal_row + 4}"
    ws["K6"].value = f"=T{subtotal_row + 5}"
    ws["K7"].value = f"=T{subtotal_row + 6}"
    ws["K8"].value = "=SUM(K2:K7)"
    ws["K9"].value = f"=I{subtotal_row}"
    ws["K10"].value = "=Sale-SumCost"
    ws["K11"].value = "=IFERROR(Profit/Sale,0)"

    # 6. Actualizar Notas del Excel provenientes del Anexo (traducidas si el idioma es Inglés)
    deliv_txt = annex_xl.get("delivery_time", "6-8 weeks" if is_en else "6-8 semanas")
    assump_txt = annex_xl.get(
        "technical_assumptions",
        "Favor de revisar y validar infraestructura y requerimientos (energía/UPS, red, cableado y licencias).",
    )
    pay1_txt = annex_xl.get("payment_terms_1", "Facturación del monto total del anticipo (40%) a la recepción de la orden de compra")
    pay2_txt = annex_xl.get("payment_terms_2", "Facturación del 40% contra entrega de material.")
    pay3_txt = annex_xl.get("payment_terms_3", "Facturación del 20% al término de los trabajos.")

    if is_en:
        deliv_txt = _translate_es_to_en_fallback(deliv_txt)
        assump_txt = _translate_es_to_en_fallback(assump_txt)
        pay1_txt = _translate_es_to_en_fallback(pay1_txt)
        pay2_txt = _translate_es_to_en_fallback(pay2_txt)
        pay3_txt = _translate_es_to_en_fallback(pay3_txt)

    leasing_xl = calc.get("leasing") or {}
    if leasing_xl.get("enabled"):
        lease_xl_info = build_leasing_justification_content(
            leasing_xl, meta.get("currency", "USD"), is_en=is_en
        )
        if "arrendamiento" not in assump_txt.lower() and "lease" not in assump_txt.lower():
            assump_txt = f"{assump_txt}\n{lease_xl_info['terms_bullet']}".strip()

    ws[f"B{38 + delta}"].value = deliv_txt
    ws[f"B{41 + delta}"].value = assump_txt
    ws[f"B{41 + delta}"].alignment = Alignment(wrap_text=True, vertical="top")
    ws[f"B{48 + delta}"].value = pay1_txt
    ws[f"B{49 + delta}"].value = pay2_txt
    ws[f"B{50 + delta}"].value = pay3_txt
    ws[f"B{54 + delta}"].value = "=N5"

    out_buf = io.BytesIO()
    wb.save(out_buf)
    raw_bytes = out_buf.getvalue()

    # 7. Post-procesar XML para limpiar Defined Names con #REF!, ajustar Print_Area y forzar fullCalcOnLoad
    in_zip = io.BytesIO(raw_bytes)
    out_zip_buf = io.BytesIO()
    with zipfile.ZipFile(in_zip, "r") as zin:
        contents = {name: zin.read(name) for name in zin.namelist()}

    wb_xml = contents["xl/workbook.xml"].decode("utf-8")
    wb_xml = re.sub(r"<externalReferences>.*?</externalReferences>", "", wb_xml, flags=re.DOTALL)
    # Eliminar cualquier definedName que contenga #REF! o Table43235
    wb_xml = re.sub(r"<definedName[^>]*>(?:#REF!|Table43235\[Price\])</definedName>", "", wb_xml)
    last_print_row = max(58, 57 + delta)
    wb_xml = re.sub(
        r"(<definedName[^>]*name=\"_xlnm\.Print_Area\"[^>]*>)[^<]*(</definedName>)",
        rf"\g<1>'Plantilla-USD'!$B$1:$I${last_print_row}\g<2>",
        wb_xml,
    )
    if "fullCalcOnLoad" not in wb_xml:
        wb_xml = wb_xml.replace("<calcPr", '<calcPr fullCalcOnLoad="1"')
    contents["xl/workbook.xml"] = wb_xml.encode("utf-8")

    rels_xml = contents["xl/_rels/workbook.xml.rels"].decode("utf-8")
    rels_xml = re.sub(r"<Relationship[^>]*externalLink[^>]*/>", "", rels_xml)
    contents["xl/_rels/workbook.xml.rels"] = rels_xml.encode("utf-8")

    with zipfile.ZipFile(out_zip_buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in contents.items():
            if "externalLinks" in name:
                continue
            zout.writestr(name, data)

    return out_zip_buf.getvalue()


def _set_cell_background(cell, hex_color: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_cell_left_border(cell, hex_color: str = "0057FE", sz: str = "36"):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'  <w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{hex_color}"/>'
        f'  <w:top w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:bottom w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)


def _has_service_scope(items: list, meta: dict) -> bool:
    """Indica si el proyecto realmente contempla servicios/instalación/implementación en partidas o alcance."""
    scope_l = str(meta.get("scope") or "").lower()
    has_service_items = any(
        it.get("cost_type") in ("MT Service", "Inst. Specialized", "Inst. Conduit", "Inst. SCS")
        for it in items
    )
    if has_service_items:
        return True
    if "solo suministro" in scope_l or "supply only" in scope_l:
        return False
    return any(w in scope_l for w in ("instal", "llave", "turnkey", "implement", "integraci", "puesta", "servicio"))


def _smart_truncate(text: str, max_len: int = 68) -> str:
    """Recorta sin cortar palabras a la mitad ni dejar especificaciones truncadas (ej. 'hasta 0.8')."""
    s = str(text or "").strip()
    if len(s) <= max_len:
        return s.rstrip(" ,;:-")
    # Si hay una primera cláusula completa antes de coma o paréntesis de longitud razonable (>= 24 chars), usarla
    for sep in (",", "("):
        if sep in s:
            head = s.split(sep, 1)[0].strip()
            if 22 <= len(head) <= max_len:
                return head.rstrip(" ,;:-")
    cut = s[:max_len]
    if " " in cut[max(10, max_len // 2):]:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:-")


def _add_rich_runs(p, text: str, font_name: str, font_size: float, base_color: RGBColor, base_bold: bool = False):
    """Agrega texto al párrafo interpretando **negritas** Markdown como runs en negrita real."""
    parts = re.split(r"(\*\*[^*]+?\*\*)", str(text or ""))
    for part in parts:
        if not part:
            continue
        is_b = base_bold
        txt = part
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            txt = part[2:-2]
            is_b = True
        r = p.add_run(txt)
        r.font.name = font_name
        r.font.size = Pt(font_size)
        r.font.bold = is_b
        r.font.color.rgb = base_color


def build_turnkey_narrative(items: list, meta: dict, is_en: bool = False) -> str:
    """
    Construye un resumen ejecutivo estrictamente fiel a las partidas activas y al alcance definido.
    Nunca inventa especificaciones, marcas, soportes ni servicios que no existan en la cotización.
    """
    if not items:
        return ""
    company = meta.get("company", "").strip() or ("the client" if is_en else "el cliente")
    project_str = str(meta.get("project", "")).strip()
    scope_str = str(meta.get("scope", "")).strip() or ("Supply only" if is_en else "Solo suministro")
    has_services = _has_service_scope(items, meta)

    item_bits = []
    vendors = []
    for it in items[:4]:
        qty = int(float(it.get("qty", 1) or 1))
        vendor = str(it.get("vendor") or "").strip()
        if vendor and vendor.lower() not in ("proveedor", "n/a") and vendor not in vendors:
            vendors.append(vendor)
        desc_first = str(it.get("description") or "").splitlines()[0].replace("Modelo:", "").strip()
        if vendor and vendor.lower() in desc_first.lower():
            label = _smart_truncate(desc_first, 68)
        elif vendor:
            label = _smart_truncate(f"{vendor} {desc_first}", 68)
        else:
            label = _smart_truncate(desc_first, 68)
        item_bits.append(f"{qty}× {label}")

    if len(items) > 4:
        extra = len(items) - 4
        item_bits.append(f"and {extra} additional item(s)" if is_en else f"y {extra} partida(s) adicional(es)")

    items_summary = ", ".join(item_bits)
    vendors_txt = ", ".join(vendors) if vendors else ("quoted manufacturers" if is_en else "las marcas cotizadas")

    if is_en:
        lead = f"Executive Summary for {company}" + (f" ({project_str})" if project_str else "")
        svc_clause = (
            "Includes deployment/services as itemized in the commercial schedule."
            if has_services
            else f"Scope strictly aligned to {scope_str}, covering exclusively the quoted line items ({vendors_txt})."
        )
        return f"{lead}: {items_summary}. {svc_clause}"
    else:
        lead = f"Resumen Ejecutivo para {company}" + (f" ({project_str})" if project_str else "")
        svc_clause = (
            "Incluye los servicios de implementación/soporte desglosados en la tabla comercial."
            if has_services
            else f"Alcance estrictamente bajo modalidad {scope_str}, cubriendo únicamente las partidas cotizadas ({vendors_txt})."
        )
        return f"{lead}: {items_summary}. {svc_clause}"


def _split_markdown_tables(text: str) -> List[Tuple[str, Any]]:
    """
    Separa bloques de texto vs tablas Markdown (incluyendo tablas pegadas en una sola línea con '| |').
    Retorna lista de tuplas ('text', str) o ('table', List[List[str]]).
    """
    # Separar filas de tablas Markdown cuando quedaron pegadas en una línea (ej. "... | | :--- | | 1 | ...")
    normalized = re.sub(r"\|\s+\|\s*(?=(?:[:\-]+|\d+|Partida|Item|Marca|Brand|N\.?[º°o]))", "|\n|", text)
    raw_lines = normalized.splitlines()
    blocks: List[Tuple[str, Any]] = []
    text_buf: List[str] = []
    table_buf: List[str] = []

    def _flush_text():
        if text_buf:
            chunk = "\n".join(text_buf).strip()
            if chunk:
                blocks.append(("text", chunk))
            text_buf.clear()

    def _flush_table():
        if table_buf:
            parsed_rows: List[List[str]] = []
            for tl in table_buf:
                cells = [c.strip() for c in tl.strip().strip("|").split("|")]
                # Saltar fila separadora | :--- | :--- |
                if cells and all(re.fullmatch(r"[:\-\s]+", c or "") for c in cells):
                    continue
                if any(cells):
                    parsed_rows.append(cells)
            if len(parsed_rows) >= 2:
                blocks.append(("table", parsed_rows))
            else:
                text_buf.extend(table_buf)
            table_buf.clear()

    for ln in raw_lines:
        s = ln.strip()
        if s.startswith("|") and s.count("|") >= 2:
            _flush_text()
            table_buf.append(s)
        else:
            _flush_table()
            text_buf.append(ln)
    _flush_table()
    _flush_text()
    return blocks


def _is_redundant_items_table(rows: List[List[str]], items: List[Dict[str, Any]]) -> bool:
    """Detecta si una tabla Markdown en alcance_tecnico solo repite el catálogo de partidas cotizadas."""
    if not rows or not items:
        return False
    hdr = " ".join(rows[0]).lower()
    looks_like_item_table = any(k in hdr for k in ("partida", "item", "núm", "num", "parte", "sku", "descripción", "descripcion", "modelo", "equipo"))
    if not looks_like_item_table:
        return False
    body_blob = " ".join(" ".join(r) for r in rows[1:]).lower()
    pns = [str(it.get("part_number") or "").strip().lower() for it in items if len(str(it.get("part_number") or "").strip()) >= 3]
    matches = sum(1 for pn in pns if pn in body_blob)
    return matches >= min(2, max(1, len(pns)))


def _render_styled_md_table(doc, rows: List[List[str]], DARK_NAVY: RGBColor, MTNET_BLUE: RGBColor):
    if not rows:
        return
    num_cols = max(len(r) for r in rows)
    tbl = doc.add_table(rows=len(rows), cols=num_cols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    WHITE = RGBColor(0xFF, 0xFF, 0xFF)
    for r_i, row_vals in enumerate(rows):
        row_cells = tbl.rows[r_i].cells
        is_hdr = r_i == 0
        bg_hex = "0057FE" if is_hdr else ("FFFFFF" if r_i % 2 == 1 else "F7F9FC")
        for c_i in range(num_cols):
            val = row_vals[c_i] if c_i < len(row_vals) else ""
            _set_cell_background(row_cells[c_i], bg_hex)
            _set_cell_margins(row_cells[c_i], 70, 70, 80, 80)
            p = row_cells[c_i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            _add_rich_runs(
                p,
                val,
                "Space Grotesk" if is_hdr else "Inter Tight Light",
                9.5 if is_hdr else 8.8,
                WHITE if is_hdr else DARK_NAVY,
                base_bold=False if is_hdr else False,
            )


def _render_structured_annex_body(
    doc,
    raw_text: str,
    is_en: bool,
    DARK_NAVY: RGBColor,
    MTNET_BLUE: RGBColor,
    SLATE_GRAY: RGBColor,
    items: Optional[List[Dict[str, Any]]] = None,
) -> bool:
    """
    Formatea el Anexo Técnico con jerarquía visual ejecutiva y profesional.
    Retorna True si se renderizó contenido real (párrafos o tablas no redundantes).
    """
    cleaned = re.sub(r"Poder Judicial del Estado de Nuevo León\s*\|\s*Dirección de Informática\s*Página\s*\d+", "", raw_text, flags=re.I)
    cleaned = re.sub(r"Poder Judicial del Estado de Nuevo León\s*\n\s*Dirección de Informática", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\bPágina\s*\d+\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"==Start of OCR.*|==End of OCR.*|==Screenshot.*", "", cleaned)
    cleaned = re.sub(r"\bJUSTIFICACIÓN TECNOLÓGICA Y RETORNO OPERATIVO\b", "", cleaned)
    cleaned = re.sub(r"\bALCANCE TÉCNICO DE LA SOLUCIÓN\b", "", cleaned)

    blocks = _split_markdown_tables(cleaned)
    filtered_blocks: List[Tuple[str, Any]] = []
    skipped_redundant_table = False
    for b_type, b_val in blocks:
        if b_type == "table" and items and _is_redundant_items_table(b_val, items):
            skipped_redundant_table = True
            continue
        filtered_blocks.append((b_type, b_val))

    if not filtered_blocks:
        return False

    rendered_any = False
    for b_type, b_val in filtered_blocks:
        if b_type == "table":
            _render_styled_md_table(doc, b_val, DARK_NAVY, MTNET_BLUE)
            rendered_any = True
            continue

        raw_paras = _reconstruct_flowing_paragraphs(b_val)
        lines = [_convert_licitacion_to_mtnet_proposal(p) for p in raw_paras if p.strip()]
        if skipped_redundant_table and len(lines) == 1 and lines[0].rstrip().endswith(":"):
            lines[0] = lines[0].rstrip()[:-1].rstrip() + "."

        idx = 0
        while idx < len(lines):
            line = lines[idx]
            rendered_any = True

            # A. Sección Mayor
            major_sec_match = re.match(r"^(\d+\.\s+[A-ZÁÉÍÓÚÑa-záéíóúñ\s\(\/\-]{3,65})$", line)
            if major_sec_match and not re.match(r"^\d+\.\d+", line):
                sec_title = major_sec_match.group(1).strip()
                b_tbl = doc.add_table(rows=1, cols=1)
                b_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                b_cell = b_tbl.cell(0, 0)
                b_cell.width = Inches(7.5)
                _set_cell_background(b_cell, "F0F4FA")
                _set_cell_left_border(b_cell, "0057FE", "36")
                _set_cell_margins(b_cell, top=70, bottom=70, left=140, right=140)
                bp = b_cell.paragraphs[0]
                bp.paragraph_format.space_before = Pt(2)
                bp.paragraph_format.space_after = Pt(2)
                brun = bp.add_run(sec_title)
                brun.font.name = "Space Grotesk"
                brun.font.size = Pt(10.5)
                brun.font.bold = False
                brun.font.color.rgb = MTNET_BLUE
                idx += 1
                continue

            # B. Subsección
            sub_sec_match = re.match(r"^(\d+\.\d+\.\s+[A-ZÁÉÍÓÚÑa-záéíóúñ\s\(\/\-]{3,80})$", line)
            if sub_sec_match and not re.match(r"^\d+\.\d+\.\d+", line):
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(10)
                p.paragraph_format.space_after = Pt(4)
                _add_rich_runs(p, line, "Space Grotesk", 10.5, DARK_NAVY, base_bold=False)
                idx += 1
                continue

            # C. Requerimiento numerado
            req_match = re.match(r"^(\d+\.\d+(?:\.\d+)?\.?)\s+(.*)$", line)
            if req_match:
                num_prefix = req_match.group(1).strip()
                req_text = req_match.group(2).strip()
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p.paragraph_format.left_indent = Inches(0.35)
                p.paragraph_format.first_line_indent = Inches(-0.25)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.line_spacing = 1.15

                r_num = p.add_run(num_prefix + " ")
                r_num.font.name = "Inter Tight Light"
                r_num.font.size = Pt(9.5)
                r_num.font.bold = True
                r_num.font.color.rgb = MTNET_BLUE

                if ":" in req_text[:45]:
                    t_part, d_part = req_text.split(":", 1)
                    _add_rich_runs(p, t_part.strip() + ": ", "Inter Tight Light", 9.5, DARK_NAVY, base_bold=True)
                    _add_rich_runs(p, d_part.strip(), "Inter Tight Light", 9.5, DARK_NAVY)
                else:
                    _add_rich_runs(p, req_text, "Inter Tight Light", 9.5, DARK_NAVY)

                idx += 1
                continue

            # D. Viñetas con sangría francesa
            if line.startswith(("▪", "•", "*", "✓")) or (line.startswith("-") and not line.startswith("--")):
                if not (line.startswith("**") and line.endswith("**")):
                    clean_b = re.sub(r"^[▪•\*\✓\-]\s*", "", line)
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    p.paragraph_format.left_indent = Inches(0.40)
                    p.paragraph_format.first_line_indent = Inches(-0.18)
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(3)
                    p.paragraph_format.line_spacing = 1.15

                    r_bullet = p.add_run("• ")
                    r_bullet.font.name = "Inter Tight Light"
                    r_bullet.font.size = Pt(9.5)
                    r_bullet.font.bold = True
                    r_bullet.font.color.rgb = MTNET_BLUE

                    if ":" in clean_b[:45]:
                        bp_t, bp_d = clean_b.split(":", 1)
                        _add_rich_runs(p, bp_t.strip() + ": ", "Inter Tight Light", 9.5, DARK_NAVY, base_bold=True)
                        _add_rich_runs(p, bp_d.strip(), "Inter Tight Light", 9.5, DARK_NAVY)
                    else:
                        _add_rich_runs(p, clean_b, "Inter Tight Light", 9.5, DARK_NAVY)

                    idx += 1
                    continue

            # E. Clave-valor corta
            if ":" in line[:45] and len(line) < 300:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p.paragraph_format.left_indent = Inches(0.35)
                p.paragraph_format.first_line_indent = Inches(-0.18)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.line_spacing = 1.15

                r_bullet = p.add_run("• ")
                r_bullet.font.name = "Inter Tight Light"
                r_bullet.font.size = Pt(9.5)
                r_bullet.font.bold = True
                r_bullet.font.color.rgb = MTNET_BLUE

                lbl_part, desc_part = line.split(":", 1)
                _add_rich_runs(p, lbl_part.strip() + ": ", "Inter Tight Light", 9.5, DARK_NAVY, base_bold=True)
                _add_rich_runs(p, desc_part.strip(), "Inter Tight Light", 9.5, DARK_NAVY)
                idx += 1
                continue

            # F. Párrafo regular
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Inches(0.0)
            p.paragraph_format.first_line_indent = Inches(0.0)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.line_spacing = 1.15
            _add_rich_runs(p, line, "Inter Tight Light", 9.5, DARK_NAVY)
            idx += 1

    return rendered_any


def _add_indented_line(doc, line: str, is_en: bool, DARK_NAVY: RGBColor, MTNET_BLUE: RGBColor):
    """
    Agrega una línea con formato profesional de sangría francesa (hanging indent)
    para viñetas principales y secundarias en Word, 100% justificado.
    """
    p = doc.add_paragraph()
    s = line.strip()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.35)
    p.paragraph_format.first_line_indent = Inches(-0.18)

    clean = re.sub(r"^[•\*\-\▪\✓]\s*", "", s)
    r_bullet = p.add_run("• ")
    r_bullet.font.name = "Inter Tight Light"
    r_bullet.font.size = Pt(9.5)
    r_bullet.font.bold = True
    r_bullet.font.color.rgb = MTNET_BLUE

    if ":" in clean[:50]:
        prefix, rest = clean.split(":", 1)
        r_prefix = p.add_run(prefix.strip() + ": ")
        r_prefix.font.bold = True
        r_prefix.font.name = "Inter Tight Light"
        r_prefix.font.size = Pt(9.5)
        r_prefix.font.color.rgb = DARK_NAVY

        r_rest = p.add_run(rest.strip())
        r_rest.font.name = "Inter Tight Light"
        r_rest.font.size = Pt(9.5)
        r_rest.font.color.rgb = DARK_NAVY
    else:
        r_rest = p.add_run(clean)
        r_rest.font.name = "Inter Tight Light"
        r_rest.font.size = Pt(9.5)
        r_rest.font.color.rgb = DARK_NAVY


def _format_sentence_heading(text: str) -> str:
    """Normaliza encabezados en MAYÚSCULAS a formato tipo oración (Sentence case)."""
    s = str(text or "").strip()
    if not s:
        return s
    if s.isupper():
        return s[:1].upper() + s[1:].lower()
    return s


def generate_word_bytes(payload: Dict[str, Any], template_docx_path: str) -> bytes:
    """
    Genera la Propuesta Formal en Word (.docx) sobre la hoja membretada oficial de MTnet,
    respetando tipografía Helvetica Neue en títulos/encabezados e Inter Tight Light (#162139) en cuerpo y tablas,
    con soporte bilingüe (Español / Inglés).
    """
    calc = calculate_proposal(payload)
    meta = calc["metadata"]
    summary = calc["summary"]
    is_en = _is_english(meta)
    items = [it for it in calc["items"] if float(it.get("qty", 0)) > 0] or calc["items"]

    # Si el idioma seleccionado es Inglés y los anexos siguen con el texto por defecto en español, regenerarlos en inglés
    annexes_dict = calc.get("annexes", {}) or {}
    annex_w = dict(annexes_dict.get("word_details", {}))
    annex_xl = dict(annexes_dict.get("excel_notes", {}))
    if is_en and ("ANTECEDENTES" in str(annex_w.get("section_title", "")).upper() or "presente documento" in str(annex_w.get("antecedentes", ""))):
        from parsers import deduce_annexes_from_proposal
        ded_en = deduce_annexes_from_proposal(payload, "")
        annex_w = ded_en["annexes"]["word_details"]
        annex_xl = ded_en["annexes"]["excel_notes"]

    doc = docx.Document(template_docx_path)

    for p in list(doc.paragraphs):
        p_elem = p._element
        p_elem.getparent().remove(p_elem)

    # Helper para hipervínculos reales en Word (.docx)
    def _add_word_hyperlink(paragraph, url: str, label: str, font_name: str = "Inter Tight Light", size_pt: float = 9.5, color_hex: str = "0057FE", underline: bool = True):
        part = paragraph.part
        r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
        hl = OxmlElement("w:hyperlink")
        hl.set(qn("r:id"), r_id)
        new_run = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        rFonts = OxmlElement("w:rFonts")
        rFonts.set(qn("w:ascii"), font_name)
        rFonts.set(qn("w:hAnsi"), font_name)
        rPr.append(rFonts)
        c_el = OxmlElement("w:color")
        c_el.set(qn("w:val"), color_hex)
        rPr.append(c_el)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), str(int(size_pt * 2)))
        rPr.append(sz)
        if underline:
            u_el = OxmlElement("w:u")
            u_el.set(qn("w:val"), "single")
            rPr.append(u_el)
        new_run.append(rPr)
        t_el = OxmlElement("w:t")
        t_el.text = label
        new_run.append(t_el)
        hl.append(new_run)
        paragraph._p.append(hl)

    # Ajustar Header (hipervínculo en MTNET.COM.MX e INFO@MTNET.COM.MX) y Footer (Folio + Página sin encimarse)
    quote_id_str = str(meta.get("quote_id") or "SCJ2926-A01").strip()
    try:
        sec0 = doc.sections[0]
        for hp in sec0.header.paragraphs:
            txt_u = hp.text.strip().upper()
            if "MTNET.COM.MX" in txt_u and "INFO@" not in txt_u:
                hp.clear()
                _add_word_hyperlink(hp, "https://www.mtnet.com.mx", "MTNET.COM.MX", font_name="Inter Tight Light", size_pt=9.5, color_hex="0057FE", underline=False)
            elif "INFO@MTNET.COM.MX" in txt_u:
                hp.clear()
                _add_word_hyperlink(hp, "mailto:info@mtnet.com.mx", "INFO@MTNET.COM.MX", font_name="Inter Tight Light", size_pt=9.5, color_hex="0057FE", underline=False)

        # Limpiar textos antiguos del footer y colocar PROPUESTA: <FOLIO> + PÁGINA <N> limpia
        fp_list = [fp for fp in sec0.footer.paragraphs]
        for idx_fp, fp in enumerate(fp_list):
            fp.clear()
            if idx_fp == 0:
                r_f1 = fp.add_run(f"{'PROPOSAL' if is_en else 'PROPUESTA'}: {quote_id_str}")
                r_f1.font.name = "Inter Tight Light"
                r_f1.font.size = Pt(9.0)
                r_f1.font.color.rgb = RGBColor(0x00, 0x57, 0xFE)
            elif idx_fp == 1:
                r_f2 = fp.add_run(f"{'PAGE' if is_en else 'PÁGINA'} ")
                r_f2.font.name = "Inter Tight Light"
                r_f2.font.size = Pt(9.0)
                r_f2.font.color.rgb = RGBColor(0x00, 0x57, 0xFE)
                fld = OxmlElement("w:fldSimple")
                fld.set(qn("w:instr"), "PAGE")
                r_num = OxmlElement("w:r")
                rPr = OxmlElement("w:rPr")
                c_el = OxmlElement("w:color"); c_el.set(qn("w:val"), "0057FE"); rPr.append(c_el)
                sz = OxmlElement("w:sz"); sz.set(qn("w:val"), "18"); rPr.append(sz)
                r_num.append(rPr)
                t_el = OxmlElement("w:t"); t_el.text = "1"; r_num.append(t_el)
                fld.append(r_num)
                fp._p.append(fld)
    except Exception as exc:
        print(f"Warning: could not customize Word header/footer: {exc}")

    DARK_NAVY = RGBColor(0x16, 0x21, 0x39)
    MTNET_BLUE = RGBColor(0x00, 0x57, 0xFE)
    SLATE_GRAY = RGBColor(0x63, 0x70, 0x83)
    WHITE = RGBColor(0xFF, 0xFF, 0xFF)

    def add_styled_para(text: str = "", size: float = 9.5, bold: bool = False, color: RGBColor = DARK_NAVY,
                        font_name: str = "Inter Tight Light", space_before: float = 0, space_after: float = 6,
                        align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing: float = None):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        if line_spacing is not None:
            p.paragraph_format.line_spacing = line_spacing
        if text:
            r = p.add_run(text)
            r.font.name = font_name
            r.font.size = Pt(size)
            r.font.bold = bold
            r.font.color.rgb = color
        return p

    # 1. Bloque de Ficha de Propuesta Comercial (Título arriba en Helvetica Neue 20pt + Kicker debajo en Inter Tight Light 11pt)
    header_kicker = (
        f"TECHNICAL & COMMERCIAL PROPOSAL · {meta.get('quote_id', 'SCJ2926-A01')}"
        if is_en
        else f"PROPUESTA TÉCNICA Y ECONÓMICA · {meta.get('quote_id', 'SCJ2926-A01')}"
    )
    p_hdr = doc.add_paragraph()
    p_hdr.paragraph_format.space_before = Pt(4)
    p_hdr.paragraph_format.space_after = Pt(8)
    r_title = p_hdr.add_run(f"{meta.get('company', 'Cliente')} – {meta.get('project', 'Proyecto')}")
    r_title.font.name = "Space Grotesk"
    r_title.font.size = Pt(20)
    r_title.font.bold = False
    r_title.font.color.rgb = DARK_NAVY
    r_title.add_break()
    r_kicker = p_hdr.add_run(header_kicker)
    r_kicker.font.name = "Space Grotesk Light"
    r_kicker.font.size = Pt(11)
    r_kicker.font.bold = False
    r_kicker.font.color.rgb = MTNET_BLUE

    tbd_str = "To be confirmed" if is_en else "Por definir"
    delivery_weeks = (
        str(meta.get("delivery_weeks") or "").strip()
        or str(meta.get("delivery_time") or "").strip()
        or str(annex_xl.get("delivery_time") or "").strip()
        or tbd_str
    )
    has_services = _has_service_scope(items, meta)
    proj_ver = str(meta.get("project_version") or payload.get("project_version") or "1")
    doc.core_properties.title = f"{meta.get('quote_id', '')} - {meta.get('project', '')}".strip(" -")
    doc.core_properties.comments = f"quote_id={meta.get('quote_id', '')};project_version={proj_ver};generated_at={datetime.datetime.now(datetime.timezone.utc).isoformat()}"

    author_name = str(meta.get("created_by") or meta.get("author") or "Tomas Orozco").strip()
    contact_val = str(meta.get("contact") or meta.get("email") or meta.get("author_email") or tbd_str).strip()

    leasing_w = calc.get("leasing") or {}
    lease_w_enabled = bool(leasing_w.get("enabled"))
    lease_w_info = (
        build_leasing_justification_content(leasing_w, meta.get("currency", "USD"), is_en=is_en)
        if lease_w_enabled
        else None
    )

    meta_table = doc.add_table(rows=6 if lease_w_enabled else 5, cols=4)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    if is_en:
        meta_pairs = [
            [("CLIENT:", meta.get("company", "")), ("QUOTE ID:", meta.get("quote_id", ""))],
            [("PROJECT:", meta.get("project", "")), ("CREATED:", f"{meta.get('created_date', '')}")],
            [("CONTACT:", contact_val), ("EXPIRES:", f"{meta.get('expires_date', '')} (Valid {meta.get('validity_days', 10)} days)")],
            [("SCOPE:", _translate_es_to_en_fallback(meta.get("scope", ""))), ("CURRENCY / TERMS:", f"{meta.get('currency', 'USD')} · Net {meta.get('credit_days', 30)} days")],
            [("LEAD TIME:", f"{delivery_weeks}"), ("CREATED BY:", author_name)],
        ]
        if lease_w_enabled:
            meta_pairs.append([
                ("MODALITY:", f"Operating Lease ({leasing_w['term_months']}m · ${leasing_w['buyout_usd']:,.2f} USD buyout)"),
                ("MONTHLY RENT:", f"${leasing_w['monthly_rent']:,.2f} {meta.get('currency', 'USD')}/mo + VAT (Factor {leasing_w['factor']:.4f})"),
            ])
    else:
        meta_pairs = [
            [("CLIENTE:", meta.get("company", "")), ("FOLIO:", meta.get("quote_id", ""))],
            [("PROYECTO:", meta.get("project", "")), ("CREADO:", f"{meta.get('created_date', '')}")],
            [("CONTACTO:", contact_val), ("CADUCA:", f"{meta.get('expires_date', '')} (Válida {meta.get('validity_days', 10)} días)")],
            [("ALCANCE:", meta.get("scope", "")), ("MONEDA / CRÉDITO:", f"{meta.get('currency', 'USD')} · Crédito {meta.get('credit_days', 30)} días")],
            [("TIEMPO DE ENTREGA:", f"{delivery_weeks}"), ("CREADO POR:", author_name)],
        ]
        if lease_w_enabled:
            meta_pairs.append([
                ("MODALIDAD:", f"Arrendamiento Puro ({leasing_w['term_months']} meses · Compra ${leasing_w['buyout_usd']:,.2f} USD)"),
                ("RENTA MENSUAL:", f"${leasing_w['monthly_rent']:,.2f} {meta.get('currency', 'USD')}/mes + IVA (Factor {leasing_w['factor']:.4f})"),
            ])
    for r_idx, row_pairs in enumerate(meta_pairs):
        for p_idx, (lbl, val) in enumerate(row_pairs):
            c_lbl = meta_table.cell(r_idx, p_idx * 2)
            c_val = meta_table.cell(r_idx, p_idx * 2 + 1)
            _set_cell_background(c_lbl, "EEF0F5")
            _set_cell_background(c_val, "FFFFFF")
            _set_cell_margins(c_lbl, 60, 60, 100, 100)
            _set_cell_margins(c_val, 60, 60, 100, 100)
            p1 = c_lbl.paragraphs[0]
            r1 = p1.add_run(lbl)
            r1.font.name = "Inter Tight Light"
            r1.font.size = Pt(9.0)
            r1.font.bold = False
            r1.font.color.rgb = MTNET_BLUE

            p2 = c_val.paragraphs[0]
            r2 = p2.add_run(str(val))
            r2.font.name = "Inter Tight Light"
            r2.font.size = Pt(9.0)
            r2.font.bold = False
            r2.font.color.rgb = DARK_NAVY

    # 2. Sección de Antecedentes / Background
    sec_title = _format_sentence_heading(annex_w.get("section_title", "Background" if is_en else "Antecedentes"))
    add_styled_para(
        f"01. {sec_title}",
        size=13.0, bold=False, color=DARK_NAVY, font_name="Space Grotesk", space_before=16, space_after=4
    )
    if annex_w.get("subtitle"):
        add_styled_para(
            annex_w.get("subtitle", ""),
            size=13.0, bold=False, color=DARK_NAVY, font_name="Space Grotesk", space_before=0, space_after=8
        )
    antecedentes_raw = str(annex_w.get("antecedentes", ""))
    antecedentes_paras = _reconstruct_flowing_paragraphs(antecedentes_raw)
    for para_txt in antecedentes_paras:
        clean_p = _convert_licitacion_to_mtnet_proposal(para_txt.strip())
        if clean_p:
            add_styled_para(
                clean_p,
                size=9.5, bold=False, color=DARK_NAVY, font_name="Inter Tight Light", space_before=0, space_after=6,
                align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=1.15
            )

    # 3. Sección de Justificación Tecnológica y Retorno Operativo (solo si el proyecto tiene justificación capturada)
    justificacion_txt = str(annex_w.get("justificacion_tecnica") or annex_w.get("justificacion") or "").strip()

    if justificacion_txt:
        j_tbl = doc.add_table(rows=1, cols=1)
        j_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        j_cell = j_tbl.cell(0, 0)
        j_cell.width = Inches(7.5)
        _set_cell_background(j_cell, "F0F6FF")
        _set_cell_margins(j_cell, top=120, bottom=120, left=160, right=160)

        jp_title = j_cell.paragraphs[0]
        jp_title.paragraph_format.space_before = Pt(0)
        jp_title.paragraph_format.space_after = Pt(4)
        jr_title = jp_title.add_run(
            "★ JUSTIFICACIÓN TECNOLÓGICA Y VALOR OPERATIVO" if not is_en
            else "★ TECHNOLOGICAL JUSTIFICATION & OPERATIONAL VALUE"
        )
        jr_title.font.name = "Helvetica Neue"
        jr_title.font.size = Pt(9.5)
        jr_title.font.bold = True
        jr_title.font.color.rgb = MTNET_BLUE

        justificacion_paras = _reconstruct_flowing_paragraphs(str(justificacion_txt))
        for para_txt in justificacion_paras:
            clean_j = _convert_licitacion_to_mtnet_proposal(para_txt.strip())
            if clean_j:
                jp_txt = j_cell.add_paragraph()
                jp_txt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                jp_txt.paragraph_format.space_before = Pt(2)
                jp_txt.paragraph_format.space_after = Pt(4)
                jp_txt.paragraph_format.line_spacing = 1.15
                jr_txt = jp_txt.add_run(clean_j)
                jr_txt.font.name = "Inter Tight Light"
                jr_txt.font.size = Pt(9.5)
                jr_txt.font.color.rgb = DARK_NAVY

    if lease_w_enabled and lease_w_info:
        p_lsp = doc.add_paragraph()
        p_lsp.paragraph_format.space_before = Pt(6)
        p_lsp.paragraph_format.space_after = Pt(2)
        l_box = doc.add_table(rows=1, cols=1)
        l_box.alignment = WD_TABLE_ALIGNMENT.CENTER
        l_cell = l_box.cell(0, 0)
        l_cell.width = Inches(7.5)
        _set_cell_background(l_cell, "EFF6FF")
        _set_cell_margins(l_cell, top=110, bottom=110, left=150, right=150)

        lp_t = l_cell.paragraphs[0]
        lp_t.paragraph_format.space_before = Pt(0)
        lp_t.paragraph_format.space_after = Pt(3)
        lr_t = lp_t.add_run(f"★ {lease_w_info['title'].upper()}")
        lr_t.font.name = "Helvetica Neue"
        lr_t.font.size = Pt(9.5)
        lr_t.font.bold = True
        lr_t.font.color.rgb = MTNET_BLUE

        lp_sub = l_cell.add_paragraph()
        lp_sub.paragraph_format.space_before = Pt(0)
        lp_sub.paragraph_format.space_after = Pt(4)
        lr_sub = lp_sub.add_run(lease_w_info["subtitle"])
        lr_sub.font.name = "Inter Tight Light"
        lr_sub.font.size = Pt(8.8)
        lr_sub.font.bold = True
        lr_sub.font.color.rgb = DARK_NAVY

        lp_body = l_cell.add_paragraph()
        lp_body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        lp_body.paragraph_format.space_before = Pt(0)
        lp_body.paragraph_format.space_after = Pt(4)
        lp_body.paragraph_format.line_spacing = 1.15
        lr_body = lp_body.add_run(lease_w_info["summary_paragraph"])
        lr_body.font.name = "Inter Tight Light"
        lr_body.font.size = Pt(9.2)
        lr_body.font.color.rgb = DARK_NAVY

        p_ltbl_sp = doc.add_paragraph()
        p_ltbl_sp.paragraph_format.space_before = Pt(3)
        p_ltbl_sp.paragraph_format.space_after = Pt(2)
        l_tbl = doc.add_table(rows=1, cols=3)
        l_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        l_headers = (
            ["Criterion", "Pure Operating Lease (OPEX · 100% Deductible)", "Direct Physical Purchase (CAPEX)"]
            if is_en
            else ["Criterio Financiero / Fiscal", "Arrendamiento Puro (OPEX · 100% Deducible)", "Compra Física Directa (CAPEX)"]
        )
        l_widths = [Inches(1.55), Inches(3.10), Inches(2.85)]
        for ci, h_txt in enumerate(l_headers):
            hc = l_tbl.rows[0].cells[ci]
            hc.width = l_widths[ci]
            _set_cell_background(hc, "002781" if ci != 1 else "0057FE")
            _set_cell_margins(hc, 65, 65, 80, 80)
            hr = hc.paragraphs[0].add_run(h_txt)
            hr.font.name = "Space Grotesk"
            hr.font.size = Pt(8.8)
            hr.font.bold = True
            hr.font.color.rgb = WHITE
        for r_idx, lrow in enumerate(lease_w_info["comparison_rows"]):
            rc = l_tbl.add_row().cells
            bg = "FFFFFF" if r_idx % 2 == 0 else "F8FAFC"
            for ci in range(3):
                rc[ci].width = l_widths[ci]
                _set_cell_background(rc[ci], bg)
                _set_cell_margins(rc[ci], 55, 55, 80, 80)
                rr = rc[ci].paragraphs[0].add_run(str(lrow[ci]))
                rr.font.name = "Inter Tight Light"
                rr.font.size = Pt(8.5)
                rr.font.bold = (ci == 0)
                rr.font.color.rgb = MTNET_BLUE if ci == 1 else DARK_NAVY

    # 4. Alcance Técnico (solo narrativa conceptual; tablas redundantes de partidas se omiten porque abajo van en Alcance Técnico y Económico)
    sec_num = 2
    if annex_w.get("alcance_tecnico"):
        alc_raw = str(annex_w.get("alcance_tecnico", ""))
        has_non_redundant = bool(
            [
                b for b in _split_markdown_tables(alc_raw)
                if not (b[0] == "table" and _is_redundant_items_table(b[1], items))
            ]
        )
        if has_non_redundant:
            scope_heading = (
                ("Technical turnkey solution scope" if has_services else "Technical scope overview")
                if is_en
                else ("Alcance técnico de la solución llave en mano" if has_services else "Alcance técnico general")
            )
            add_styled_para(
                f"{sec_num:02d}. {scope_heading}",
                size=13.0, bold=False, color=DARK_NAVY, font_name="Helvetica Neue", space_before=16, space_after=6
            )
            _render_structured_annex_body(doc, alc_raw, is_en, DARK_NAVY, MTNET_BLUE, SLATE_GRAY, items=items)
            sec_num += 1

    # Diagrama de Arquitectura / Render Hiperrealista (solo si fue generado o subido)
    arch_img_data = (
        payload.get("annexes", {}).get("architecture_image")
        or payload.get("architecture_image")
        or annex_w.get("architecture_image")
    )

    img_bytes = _decode_architecture_image_png(arch_img_data)
    if img_bytes:
        try:
            img_buf = io.BytesIO(img_bytes)
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(14)
            p_img.paragraph_format.space_after = Pt(4)
            p_img.add_run().add_picture(img_buf, width=Inches(6.6))

            caption_text = (
                "Figura 1: Arquitectura de la solución técnica propuesta, conectividad física y topología operativa"
                if not is_en
                else "Figure 1: Proposed solution technical architecture, physical connectivity, and operational topology"
            )
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_before = Pt(0)
            p_cap.paragraph_format.space_after = Pt(12)
            r_cap = p_cap.add_run(caption_text)
            r_cap.font.name = "Inter Tight Light"
            r_cap.font.size = Pt(8.5)
            r_cap.font.italic = True
            r_cap.font.color.rgb = SLATE_GRAY
        except Exception as e:
            print(f"Warning: could not insert architecture image into docx: {e}")

    # Estudio Comparativo Gráfico: Infraestructura Actual vs. Nueva (si viene de Dell Architect)
    comp_chart_b64 = annex_w.get("comparison_chart_b64")
    comp_rows = annex_w.get("comparison_rows") or []
    if comp_chart_b64 or comp_rows:
        comp_title = (
            "Comparative Study: Current Infrastructure vs. New Dell Proposal"
            if is_en
            else "Estudio comparativo gráfico: Infraestructura actual vs. nueva propuesta Dell"
        )
        add_styled_para(
            f"{sec_num:02d}. {comp_title}",
            size=13.0, bold=False, color=DARK_NAVY, font_name="Helvetica Neue", space_before=14, space_after=6
        )
        sec_num += 1
        comp_bytes = _decode_architecture_image_png(comp_chart_b64)
        if comp_bytes:
            try:
                p_cimg = doc.add_paragraph()
                p_cimg.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cimg.paragraph_format.space_before = Pt(4)
                p_cimg.paragraph_format.space_after = Pt(6)
                p_cimg.add_run().add_picture(io.BytesIO(comp_bytes), width=Inches(6.8))
            except Exception as exc:
                print(f"Warning: could not insert comparison chart into docx: {exc}")
        if comp_rows:
            c_tbl = doc.add_table(rows=1, cols=4)
            c_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            c_headers = ["Dimensión / Rubro", "Infraestructura Actual", "Nueva Propuesta Dell", "Mejora Obtenida"]
            c_widths = [Inches(1.45), Inches(1.70), Inches(1.85), Inches(2.40)]
            for i, ch in enumerate(c_headers):
                cell = c_tbl.rows[0].cells[i]
                cell.width = c_widths[i]
                _set_cell_background(cell, "0A1128")
                _set_cell_margins(cell, 70, 70, 80, 80)
                r = cell.paragraphs[0].add_run(ch)
                r.font.name = "Helvetica Neue"
                r.font.size = Pt(9.0)
                r.font.bold = True
                r.font.color.rgb = WHITE
            for r_idx, crow in enumerate(comp_rows):
                rc = c_tbl.add_row().cells
                bg = "FFFFFF" if r_idx % 2 == 0 else "F8FAFC"
                for ci in range(4):
                    rc[ci].width = c_widths[ci]
                    _set_cell_background(rc[ci], bg)
                    _set_cell_margins(rc[ci], 60, 60, 80, 80)
                    rr = rc[ci].paragraphs[0].add_run(str(crow[ci] if ci < len(crow) else ""))
                    rr.font.name = "Inter Tight Light"
                    rr.font.size = Pt(8.5)
                    rr.font.bold = (ci == 0 or ci == 3)
                    rr.font.color.rgb = DARK_NAVY if ci != 3 else MTNET_BLUE

    # 5. Entregables Considerados
    if annex_w.get("entregables"):
        deliv_heading = (
            ("Key deliverables & implementation" if has_services else "Key deliverables & supply terms")
            if is_en
            else ("Entregables y compromisos de implementación" if has_services else "Entregables y condiciones de suministro")
        )
        add_styled_para(
            f"{sec_num:02d}. {deliv_heading}",
            size=13.0, bold=False, color=DARK_NAVY, font_name="Space Grotesk", space_before=16, space_after=6
        )
        sec_num += 1
        if delivery_weeks and delivery_weeks.lower() not in ("por definir", "to be confirmed"):
            deliv_banner = (
                f"• Estimated Lead Time: {delivery_weeks} upon official purchase order placement."
                if is_en
                else f"• Tiempo de Entrega Estimado: {delivery_weeks} a partir de la recepción de la orden de compra."
            )
        else:
            deliv_banner = (
                f"• Estimated Lead Time: {delivery_weeks}."
                if is_en
                else f"• Tiempo de Entrega Estimado: {delivery_weeks}."
            )
        _add_indented_line(doc, deliv_banner, is_en, DARK_NAVY, MTNET_BLUE)
        for line in str(annex_w.get("entregables", "")).splitlines():
            if line.strip() and "entrega" not in line.lower() and "lead time" not in line.lower():
                _add_indented_line(doc, line, is_en, DARK_NAVY, MTNET_BLUE)

    # Salto de página para que el Alcance Técnico y Económico inicie en hoja limpia y ordenada
    doc.add_page_break()

    # 6. Alcance Técnico y Económico de la Solución + Resumen Ejecutivo antes de la Tabla
    currency = meta.get("currency", "USD")
    hide_prices = bool(meta.get("hide_prices") or payload.get("hide_prices"))
    if hide_prices:
        sec6_title = (
            "Technical scope & equipment schedule (Engineering — No pricing)"
            if is_en
            else "Alcance técnico y relación de equipamiento (Ingeniería — Sin precios)"
        )
    else:
        sec6_title = (
            f"Technical & commercial solution scope ({currency})"
            if is_en
            else f"Alcance técnico y económico de la solución ({currency})"
        )
    add_styled_para(
        f"{sec_num:02d}. {sec6_title}",
        size=13.0, bold=False, color=DARK_NAVY, font_name="Space Grotesk", space_before=8, space_after=6
    )

    # Caja de Resumen Ejecutivo (justo antes de la tabla económica)
    turnkey_summary = (
        annex_w.get("resumen_ejecutivo")
        or annex_w.get("bundle_narrative")
        or build_turnkey_narrative(items, meta, is_en)
    )
    if turnkey_summary:
        summary_box = doc.add_table(rows=1, cols=1)
        summary_box.alignment = WD_TABLE_ALIGNMENT.CENTER
        c_box = summary_box.cell(0, 0)
        c_box.width = Inches(7.5)
        _set_cell_background(c_box, "F0F4FA")
        _set_cell_margins(c_box, top=100, bottom=100, left=140, right=140)

        p_box_title = c_box.paragraphs[0]
        p_box_title.paragraph_format.space_before = Pt(2)
        p_box_title.paragraph_format.space_after = Pt(3)
        box_title_txt = (
            ("EXECUTIVE TURNKEY SOLUTION SUMMARY" if has_services else "EXECUTIVE PROPOSAL SUMMARY")
            if is_en
            else ("RESUMEN EJECUTIVO DE LA SOLUCIÓN LLAVE EN MANO" if has_services else "RESUMEN EJECUTIVO DE LA PROPUESTA")
        )
        r_bt = p_box_title.add_run(box_title_txt)
        r_bt.font.name = "Inter Tight Light"
        r_bt.font.size = Pt(9.5)
        r_bt.font.bold = False
        r_bt.font.color.rgb = MTNET_BLUE

        p_box_txt = c_box.add_paragraph()
        p_box_txt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_box_txt.paragraph_format.space_before = Pt(0)
        p_box_txt.paragraph_format.space_after = Pt(2)
        r_txt = p_box_txt.add_run(turnkey_summary)
        r_txt.font.name = "Inter Tight Light"
        r_txt.font.size = Pt(9.5)
        r_txt.font.color.rgb = DARK_NAVY

        # Espacio separador antes de la tabla detallada
        p_sep = doc.add_paragraph()
        p_sep.paragraph_format.space_before = Pt(0)
        p_sep.paragraph_format.space_after = Pt(4)

    show_item_delivery = any(
        str(it.get("delivery_time") or "").strip()
        and str(it.get("delivery_time") or "").strip().lower() not in ("por definir", "to be confirmed", "n/a", "tbd")
        for it in items
    )

    if hide_prices:
        if show_item_delivery:
            headers = (
                ["Item", "Brand", "Description / Specifications", "SKU", "Qty", "Unit", "Lead Time"]
                if is_en
                else ["Partida", "Marca", "Descripción / Especificaciones", "SKU", "Cant.", "Unidad", "Entrega"]
            )
            col_widths = [Inches(0.50), Inches(0.62), Inches(3.58), Inches(1.00), Inches(0.45), Inches(0.55), Inches(0.80)]
            center_cols = {0, 1, 3, 4, 5, 6}
            right_cols = set()
        else:
            headers = (
                ["Item", "Brand", "Description / Specifications", "SKU", "Qty", "Unit"]
                if is_en
                else ["Partida", "Marca", "Descripción / Especificaciones", "SKU", "Cant.", "Unidad"]
            )
            col_widths = [Inches(0.50), Inches(0.68), Inches(4.14), Inches(1.10), Inches(0.48), Inches(0.60)]
            center_cols = {0, 1, 3, 4, 5}
            right_cols = set()
    elif show_item_delivery:
        headers = (
            ["Item", "Brand", "Description / Specifications", "SKU", "Qty", "Unit", "Lead Time", f"Unit Price ({currency})", f"Extended ({currency})"]
            if is_en
            else ["Partida", "Marca", "Descripción", "SKU", "Cant.", "Unidad", "Entrega", f"Precio Unitario ({currency})", f"Monto ({currency})"]
        )
        col_widths = [Inches(0.48), Inches(0.54), Inches(2.21), Inches(0.88), Inches(0.42), Inches(0.46), Inches(0.65), Inches(0.90), Inches(0.96)]
        center_cols = {0, 1, 3, 4, 5, 6}
        right_cols = {7, 8}
    else:
        headers = (
            ["Item", "Brand", "Description / Specifications", "SKU", "Qty", "Unit", f"Unit Price ({currency})", f"Extended ({currency})"]
            if is_en
            else ["Partida", "Marca", "Descripción", "SKU", "Cant.", "Unidad", f"Precio Unitario ({currency})", f"Monto ({currency})"]
        )
        col_widths = [Inches(0.50), Inches(0.56), Inches(2.54), Inches(0.96), Inches(0.44), Inches(0.50), Inches(0.98), Inches(1.02)]
        center_cols = {0, 1, 3, 4, 5}
        right_cols = {6, 7}

    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    for c_i, c_w in enumerate(col_widths):
        tbl.columns[c_i].width = c_w
    # Repetir encabezado en cada página automáticamente
    trPr_hdr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr_hdr.append(OxmlElement("w:tblHeader"))
    trPr_hdr.append(OxmlElement("w:cantSplit"))

    hdr_cells = tbl.rows[0].cells
    for i, h_text in enumerate(headers):
        hdr_cells[i].width = col_widths[i]
        _set_cell_background(hdr_cells[i], "0057FE")
        _set_cell_margins(hdr_cells[i], 55, 55, 65, 65)
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i not in (2,) else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        run = p.add_run(h_text)
        run.font.name = "Space Grotesk"
        run.font.size = Pt(6.5)
        run.font.bold = False
        run.font.color.rgb = WHITE

    for idx, item in enumerate(items):
        row = tbl.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        row_cells = row.cells
        bg_hex = "FFFFFF" if idx % 2 == 0 else "F7F9FC"
        unit_val = str(item.get("unit", "pza"))
        if is_en and unit_val.lower() == "pza":
            unit_val = "ea"
        vals = [
            str(item.get("code", f"1.{idx+1}")),
            str(item.get("vendor", "")),
            str(item.get("description", "")),
            str(item.get("part_number", "")),
            f"{float(item.get('qty', 0)):,.0f}",
            unit_val,
        ]
        if show_item_delivery:
            vals.append(str(item.get("delivery_time") or "").strip() or tbd_str)
        if not hide_prices:
            vals.extend([
                f"${float(item.get('unit_price', 0)):,.2f}",
                f"${float(item.get('amount', 0)):,.2f}",
            ])
        for c_i, val in enumerate(vals):
            row_cells[c_i].width = col_widths[c_i]
            _set_cell_background(row_cells[c_i], bg_hex)
            _set_cell_margins(row_cells[c_i], 45, 45, 60, 60)
            p = row_cells[c_i].paragraphs[0]
            if c_i in right_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif c_i in center_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            run = p.add_run(val)
            run.font.name = "Inter Tight Light"
            run.font.size = Pt(5.0)
            run.font.bold = c_i == 0 or c_i == (len(headers) - 1) or (show_item_delivery and c_i == 6)
            run.font.color.rgb = DARK_NAVY

    if not hide_prices:
        sub_cells = tbl.add_row().cells
        lbl_idx = len(headers) - 2
        val_idx = len(headers) - 1
        for c_i in range(len(headers)):
            sub_cells[c_i].width = col_widths[c_i]
            p_empty = sub_cells[c_i].paragraphs[0]
            p_empty.paragraph_format.space_before = Pt(0)
            p_empty.paragraph_format.space_after = Pt(0)
            p_empty.paragraph_format.line_spacing = 1.08
        for c_i in range(lbl_idx):
            _set_cell_background(sub_cells[c_i], "EEF0F5")
            _set_cell_margins(sub_cells[c_i], 55, 55, 60, 60)
        _set_cell_background(sub_cells[lbl_idx], "0057FE")
        _set_cell_background(sub_cells[val_idx], "0056FF")
        _set_cell_margins(sub_cells[lbl_idx], 60, 60, 65, 65)
        _set_cell_margins(sub_cells[val_idx], 60, 60, 65, 65)

        p_sub_lbl = sub_cells[lbl_idx].paragraphs[0]
        p_sub_lbl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_sub_lbl = p_sub_lbl.add_run(f"Subtotal ({currency})")
        r_sub_lbl.font.name = "Space Grotesk"
        r_sub_lbl.font.size = Pt(6.5)
        r_sub_lbl.font.bold = True
        r_sub_lbl.font.color.rgb = WHITE

        p_sub_val = sub_cells[val_idx].paragraphs[0]
        p_sub_val.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_sub_val = p_sub_val.add_run(f"${float(summary.get('subtotal_sale', 0)):,.2f}")
        r_sub_val.font.name = "Inter Tight Light"
        r_sub_val.font.size = Pt(6.0)
        r_sub_val.font.bold = True
        r_sub_val.font.color.rgb = WHITE

    if not hide_prices and lease_w_enabled:
        p_lfin_sp = doc.add_paragraph()
        p_lfin_sp.paragraph_format.space_before = Pt(4)
        p_lfin_sp.paragraph_format.space_after = Pt(2)
        lfin_tbl = doc.add_table(rows=4, cols=2)
        lfin_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        lfin_rows = (
            [
                ("OPERATING LEASE SCHEDULE", f"{leasing_w['term_months']} months ({leasing_w['term_years']} years) · Factor {leasing_w['factor']:.4f}"),
                (f"Estimated Monthly Lease Payment ({currency}, before VAT)", f"${leasing_w['monthly_rent']:,.2f} {currency} / month"),
                (f"Estimated Monthly Payment incl. 16% VAT ({currency})", f"${leasing_w['monthly_rent_with_iva']:,.2f} {currency} / month"),
                ("End-of-Term Purchase Option", f"${leasing_w['buyout_usd']:,.2f} USD"),
            ]
            if is_en
            else [
                ("ESQUEMA DE ARRENDAMIENTO PURO", f"{leasing_w['term_months']} meses ({leasing_w['term_years']} años) · Factor {leasing_w['factor']:.4f}"),
                (f"Renta Mensual Estimada ({currency}, antes de IVA)", f"${leasing_w['monthly_rent']:,.2f} {currency} / mes"),
                (f"Renta Mensual Estimada con IVA (16%)", f"${leasing_w['monthly_rent_with_iva']:,.2f} {currency} / mes"),
                ("Opción de Adquisición al Término del Plazo", f"${leasing_w['buyout_usd']:,.2f} USD"),
            ]
        )
        for lr_idx, (lk, lv) in enumerate(lfin_rows):
            c0, c1 = lfin_tbl.rows[lr_idx].cells
            c0.width = Inches(4.75)
            c1.width = Inches(2.75)
            bg_c = "002781" if lr_idx == 0 else ("EFF6FF" if lr_idx == 1 else "FFFFFF")
            _set_cell_background(c0, bg_c)
            _set_cell_background(c1, bg_c)
            _set_cell_margins(c0, 60, 60, 100, 100)
            _set_cell_margins(c1, 60, 60, 100, 100)
            p0 = c0.paragraphs[0]
            r0 = p0.add_run(lk)
            r0.font.name = "Space Grotesk" if lr_idx <= 1 else "Inter Tight Light"
            r0.font.size = Pt(9.2)
            r0.font.bold = lr_idx <= 1
            r0.font.color.rgb = WHITE if lr_idx == 0 else DARK_NAVY
            p1 = c1.paragraphs[0]
            p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r1 = p1.add_run(lv)
            r1.font.name = "Space Grotesk" if lr_idx <= 1 else "Inter Tight Light"
            r1.font.size = Pt(9.5 if lr_idx == 1 else 9.0)
            r1.font.bold = lr_idx <= 1 or lr_idx == 3
            r1.font.color.rgb = WHITE if lr_idx == 0 else (MTNET_BLUE if lr_idx == 1 else DARK_NAVY)

    # 5. Sección de Pedidos con Órdenes de Compra + Términos y condiciones comerciales
    p_po_sp = doc.add_paragraph()
    p_po_sp.paragraph_format.space_before = Pt(4)
    p_po_sp.paragraph_format.space_after = Pt(4)
    po_box = doc.add_table(rows=1, cols=1)
    po_box.alignment = WD_TABLE_ALIGNMENT.CENTER
    po_cell = po_box.cell(0, 0)
    po_cell.width = Inches(7.5)
    _set_cell_background(po_cell, "EEF2F7")
    _set_cell_margins(po_cell, top=110, bottom=110, left=140, right=140)
    p_po_t = po_cell.paragraphs[0]
    p_po_t.paragraph_format.space_before = Pt(2)
    p_po_t.paragraph_format.space_after = Pt(4)
    p_po_t.paragraph_format.keep_with_next = True
    r_po_t = p_po_t.add_run("Purchase Order Instructions" if is_en else "Pedidos con órdenes de compra")
    r_po_t.font.name = "Space Grotesk"
    r_po_t.font.size = Pt(12.0)
    r_po_t.font.bold = False
    r_po_t.font.color.rgb = DARK_NAVY

    p_po_b = po_cell.add_paragraph()
    p_po_b.paragraph_format.space_before = Pt(0)
    p_po_b.paragraph_format.space_after = Pt(2)
    po_email = str(meta.get("author_email") or meta.get("email") or "torozco@mtnet.com.mx").strip()
    if "@" not in po_email:
        po_email = "torozco@mtnet.com.mx"
    r_po_b1 = p_po_b.add_run(
        "Please send all purchase orders via email to: "
        if is_en
        else "Favor de enviar todas las órdenes de compra por correo electrónico a la cuenta: "
    )
    r_po_b1.font.name = "Inter Tight Light"; r_po_b1.font.size = Pt(9.5); r_po_b1.font.color.rgb = DARK_NAVY
    _add_word_hyperlink(p_po_b, f"mailto:{po_email}", po_email, font_name="Inter Tight Light", size_pt=9.5, color_hex="0057FE", underline=True)
    r_po_b1.add_break() if False else None
    p_po_b2 = po_cell.add_paragraph()
    p_po_b2.paragraph_format.space_before = Pt(1)
    p_po_b2.paragraph_format.space_after = Pt(2)
    r_po_b2 = p_po_b2.add_run(
        "All orders are subject to approval and acceptance by MTnet."
        if is_en
        else "Todos los pedidos están sujetos a la aprobación y aceptación de MTnet."
    )
    r_po_b2.font.name = "Inter Tight Light"; r_po_b2.font.size = Pt(9.5); r_po_b2.font.color.rgb = DARK_NAVY

    raw_pay_terms = [
        str(annex_xl.get("payment_terms_1") or "").strip(),
        str(annex_xl.get("payment_terms_2") or "").strip(),
        str(annex_xl.get("payment_terms_3") or "").strip(),
    ]
    non_empty_pay = [p for p in raw_pay_terms if p and p.lower() not in ("por definir", "to be confirmed")]
    pay_summary_str = " | ".join(non_empty_pay) if non_empty_pay else tbd_str

    terms_heading = "Commercial terms & conditions" if is_en else "Términos y condiciones comerciales"
    add_styled_para(
        terms_heading,
        size=13.0, bold=False, color=DARK_NAVY, font_name="Space Grotesk", space_before=12, space_after=4
    )

    raw_terms = annexes_dict.get("commercial_terms") or payload.get("commercial_terms")
    terms_lines = resolve_commercial_terms_lines(
        raw_terms=raw_terms,
        credit_days=meta.get("credit_days", 30),
        payment_terms=pay_summary_str,
        currency=currency,
        expires_date=str(meta.get("expires_date", "")),
        is_en=is_en,
    )
    if lease_w_enabled and lease_w_info:
        terms_lines.append(lease_w_info["terms_bullet"])
    for t_idx, line_txt in enumerate(terms_lines):
        clean_line = line_txt if line_txt.startswith("•") else f"• {line_txt}"
        add_styled_para(
            clean_line,
            size=9.0,
            bold=False,
            color=DARK_NAVY if t_idx == 0 else SLATE_GRAY,
            font_name="Inter Tight Light",
            space_before=2,
            space_after=4,
            align=WD_ALIGN_PARAGRAPH.LEFT,
        )

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _replace_shape_text(shape, new_text: str):
    if not shape or not shape.has_text_frame:
        return
    tf = shape.text_frame
    if not tf.paragraphs:
        tf.text = new_text
        return
    p0 = tf.paragraphs[0]
    font_name = None
    font_size = None
    font_bold = None
    font_color = None
    if p0.runs:
        r0 = p0.runs[0]
        font_name = r0.font.name
        font_size = r0.font.size
        font_bold = r0.font.bold
        if r0.font.color and r0.font.color.type == 1:
            font_color = r0.font.color.rgb

    lines = str(new_text).split("\n")
    for idx, line in enumerate(lines):
        if idx == 0:
            p = p0
            p.text = ""
        else:
            p = tf.add_paragraph()
        run = p.add_run()
        run.text = line
        if font_name:
            run.font.name = font_name
        if font_size:
            run.font.size = font_size
        if font_bold is not None:
            run.font.bold = font_bold
        if font_color is not None:
            run.font.color.rgb = font_color

    while len(tf.paragraphs) > len(lines):
        p_del = tf.paragraphs[-1]._p
        p_del.getparent().remove(p_del)


def _find_shape_by_name(slide, name: str):
    for sh in slide.shapes:
        if sh.name == name:
            return sh
    return None


def generate_pptx_bytes(payload: Dict[str, Any], template_pptx_path: str) -> bytes:
    """
    Genera la Presentación Ejecutiva (.pptx) respetando al 100% el Look & Feel de plantilla_presentacion.pptx
    y adaptando textos al idioma seleccionado (Español o Inglés).
    """
    calc = calculate_proposal(payload)
    meta = calc["metadata"]
    summary = calc["summary"]
    is_en = _is_english(meta)
    active_items = [it for it in calc["items"] if float(it.get("qty", 0)) > 0] or calc["items"]

    annex_p = dict(calc.get("annexes", {}).get("pptx_details", {}))
    annex_w = dict(calc.get("annexes", {}).get("word_details", {}))
    annex_xl = dict(calc.get("annexes", {}).get("excel_notes", {}))
    if is_en and ("RENOVACIÓN" in str(annex_p.get("summary_headline", "")).upper() or "CÓMPUTO" in str(annex_p.get("cover_title", "")).upper()):
        from parsers import deduce_annexes_from_proposal
        ded_en = deduce_annexes_from_proposal(payload, "")
        annex_p = ded_en["annexes"]["pptx_details"]
        annex_xl = ded_en["annexes"]["excel_notes"]

    corp_path = os.path.join(os.path.dirname(template_pptx_path), "plantilla_corporativa_mtnet.pptx")
    if os.path.exists(corp_path):
        return _generate_pptx_from_corporativa(calc, annex_p, annex_w, annex_xl, corp_path)

    prs = pptx.Presentation(template_pptx_path)
    slides = list(prs.slides)
    company = meta.get("company", "Cliente")
    project = meta.get("project", "Infrastructure Evolution" if is_en else "Evolución de Infraestructura")
    scope = _translate_es_to_en_fallback(meta.get("scope", "")) if is_en else meta.get("scope", "Propuesta Técnica y Comercial")
    currency = meta.get("currency", "USD")
    tbd_str = "To be confirmed" if is_en else "Por definir"
    delivery_weeks = (
        str(meta.get("delivery_weeks") or "").strip()
        or str(meta.get("delivery_time") or "").strip()
        or str(annex_xl.get("delivery_time") or "").strip()
        or tbd_str
    )
    has_services = _has_service_scope(active_items, meta)
    proj_ver = str(meta.get("project_version") or payload.get("project_version") or "1")
    prs.core_properties.title = f"{meta.get('quote_id', '')} - {project}".strip(" -")
    prs.core_properties.comments = f"quote_id={meta.get('quote_id', '')};project_version={proj_ver};generated_at={datetime.datetime.now(datetime.timezone.utc).isoformat()}"

    # 1. SLIDE 1: Portada Principal
    s1 = slides[0]
    cover_title = annex_p.get("cover_title") or f"{company.upper()} | {project.upper()}"
    cover_sub = annex_p.get("cover_subtitle") or scope
    _replace_shape_text(_find_shape_by_name(s1, "Text 1"), cover_title)
    _replace_shape_text(_find_shape_by_name(s1, "Text 2"), cover_sub)

    # Cubrir recuadro azul fijo #0057FA ("Nidec / Noviembre 2026" en Picture 5) con cliente y fecha dinámicos
    _months_es = [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
    ]
    _months_en = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    _now = datetime.date.today()
    _default_month_year = (
        f"{_months_en[_now.month - 1]} {_now.year}"
        if is_en
        else f"{_months_es[_now.month - 1]} {_now.year}"
    )
    cover_client_label = str(annex_p.get("cover_client") or company or "CLIENTE").strip().upper()[:38]
    cover_date_label = str(annex_p.get("cover_date") or _default_month_year).strip().upper()[:30]
    try:
        box_patch = s1.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            PptxInches(9.10),
            PptxInches(6.32),
            PptxInches(3.65),
            PptxInches(0.74),
        )
        box_patch.fill.solid()
        box_patch.fill.fore_color.rgb = PptxRGB(0, 87, 250)  # #0057FA exacto de Picture 5
        box_patch.line.fill.background()
        tf = box_patch.text_frame
        tf.word_wrap = True
        tf.margin_left = PptxInches(0.14)
        tf.margin_top = PptxInches(0.08)
        tf.margin_right = PptxInches(0.08)
        tf.margin_bottom = PptxInches(0.04)
        p1 = tf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = cover_client_label
        r1.font.name = "Aptos"
        r1.font.size = PptxPt(14.5)
        r1.font.bold = False
        r1.font.color.rgb = PptxRGB(255, 255, 255)
        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = cover_date_label
        r2.font.name = "Aptos"
        r2.font.size = PptxPt(14.5)
        r2.font.bold = False
        r2.font.color.rgb = PptxRGB(255, 255, 255)
    except Exception:
        pass

    # 2. SLIDE 2: Propuesta Integral
    s2 = slides[1]
    _replace_shape_text(_find_shape_by_name(s2, "Text 2"), "Executive Summary" if is_en else "Propuesta integral")
    _replace_shape_text(_find_shape_by_name(s2, "Text 3"), f"{company.upper()} · {project.upper()} ({meta.get('quote_id', '')})")
    _replace_shape_text(
        _find_shape_by_name(s2, "Text 8"),
        annex_p.get("summary_headline") or (f"Proposed {project} solution for {company}" if is_en else f"Propuesta de {project} estructurada para {company}"),
    )
    _replace_shape_text(_find_shape_by_name(s2, "Text 10"), annex_p.get("pillar_1_title") or ("01  Quoted Equipment & Line Items" if is_en else "01  Equipamiento y Partidas"))
    _replace_shape_text(
        _find_shape_by_name(s2, "Text 11"),
        annex_p.get("pillar_1_desc") or (f"Supply of {len(active_items)} line item(s) for {company}." if is_en else f"Suministro de {len(active_items)} partida(s) para {company}."),
    )
    _replace_shape_text(_find_shape_by_name(s2, "Text 13"), annex_p.get("pillar_2_title") or ("02  Scope & Delivery Terms" if is_en else "02  Alcance y Condiciones"))
    _replace_shape_text(
        _find_shape_by_name(s2, "Text 14"),
        annex_p.get("pillar_2_desc") or (f"Scope: {scope}. Lead time: {delivery_weeks}." if is_en else f"Modalidad: {scope}. Tiempo de entrega: {delivery_weeks}."),
    )
    _replace_shape_text(
        _find_shape_by_name(s2, "Text 15"),
        f"Commercial Proposal {meta.get('quote_id', '')} in {currency}. Validity: {meta.get('validity_days', 10)} days."
        if is_en
        else f"Propuesta comercial {meta.get('quote_id', '')} en {currency}. Vigencia: {meta.get('validity_days', 10)} días.",
    )

    # 3. SLIDE 3: Separador de Sección
    s3 = slides[2]
    _replace_shape_text(_find_shape_by_name(s3, "Text 1"), project)
    _replace_shape_text(_find_shape_by_name(s3, "Text 2"), f"{company.upper()} · {scope.upper()}")

    # 4. SLIDE 4: Situación Actual y Objetivo
    s4 = slides[3]
    _replace_shape_text(_find_shape_by_name(s4, "Text 2"), "Current Situation & Objective" if is_en else "Situación actual y objetivo")
    _replace_shape_text(_find_shape_by_name(s4, "Text 3"), f"{company.upper()} | {project.upper()}")
    curr_bullets = list(annex_p.get("current_situation") or [])
    prop_bullets = list(annex_p.get("proposed_solution") or [])
    while len(curr_bullets) < 3:
        curr_bullets.append("Operational continuity and technological scalability." if is_en else "Continuidad operativa y escalabilidad tecnológica.")
    while len(prop_bullets) < 3:
        prop_bullets.append("Manufacturer warranty and certified engineering support by MTnet." if is_en else "Garantía y acompañamiento especializado por ingeniería MTnet.")

    _replace_shape_text(_find_shape_by_name(s4, "Text 8"), "Context & Requirements" if is_en else "Contexto y requerimientos")
    _replace_shape_text(_find_shape_by_name(s4, "Text 10"), curr_bullets[0])
    _replace_shape_text(_find_shape_by_name(s4, "Text 12"), curr_bullets[1])
    _replace_shape_text(_find_shape_by_name(s4, "Text 14"), curr_bullets[2])

    _replace_shape_text(_find_shape_by_name(s4, "Text 15"), "MTnet Proposed Solution" if is_en else "Solución propuesta MTnet")
    _replace_shape_text(_find_shape_by_name(s4, "Text 17"), prop_bullets[0])
    _replace_shape_text(_find_shape_by_name(s4, "Text 19"), prop_bullets[1])
    _replace_shape_text(_find_shape_by_name(s4, "Text 21"), prop_bullets[2])
    _replace_shape_text(_find_shape_by_name(s4, "Text 22"), _translate_es_to_en_fallback(annex_xl.get("technical_assumptions", ""))[:140] if is_en else annex_xl.get("technical_assumptions", "")[:140])

    # 5. SLIDE 5: Especificaciones de las Partidas Principales
    s5 = slides[4]
    _replace_shape_text(_find_shape_by_name(s5, "Text 2"), "Solution Specifications" if is_en else "Especificaciones de la solución")
    _replace_shape_text(_find_shape_by_name(s5, "Text 3"), f"CORE LINE ITEMS · {company.upper()}" if is_en else f"PARTIDAS PRINCIPALES · {company.upper()}")
    card_pairs = [("Text 9", "Text 10"), ("Text 12", "Text 13"), ("Text 15", "Text 16"), ("Text 18", "Text 19")]
    for c_idx, (title_sh, desc_sh) in enumerate(card_pairs):
        if c_idx < len(active_items):
            it = active_items[c_idx]
            first_line = str(it.get("description", "")).splitlines()[0].replace("Modelo:", "").strip()
            vend = str(it.get("vendor", "")).strip()
            pn = str(it.get("part_number", "")).strip()
            head_lbl = pn if (not vend or vend.lower() in pn.lower()) else f"{vend} {pn}"
            _replace_shape_text(
                _find_shape_by_name(s5, title_sh),
                f"{head_lbl} ({int(it.get('qty', 0))} {it.get('unit', 'ea' if is_en else 'pza')})",
            )
            _replace_shape_text(_find_shape_by_name(s5, desc_sh), first_line[:95])
        else:
            _replace_shape_text(_find_shape_by_name(s5, title_sh), "Delivery & Terms" if is_en else "Entrega y Alcance")
            _replace_shape_text(_find_shape_by_name(s5, desc_sh), f"Lead time: {delivery_weeks}" if is_en else f"Entrega: {delivery_weeks}")
    _replace_shape_text(
        _find_shape_by_name(s5, "Text 20"),
        f"Validated configurations for {company}. Reference Quote ID: {meta.get('quote_id', 'SCJ2926-A01')}."
        if is_en
        else f"Configuraciones validadas para {company}. Folio de referencia: {meta.get('quote_id', 'SCJ2926-A01')}.",
    )

    # 5B. SLIDE 6: Render Hiperrealista / Diagrama de Arquitectura (Index 5 en plantilla)
    arch_img_data = (
        payload.get("annexes", {}).get("architecture_image")
        or payload.get("architecture_image")
        or annex_p.get("architecture_image")
    )

    has_arch_img = False
    img_bytes = _decode_architecture_image_png(arch_img_data)
    if img_bytes and len(slides) > 5:
        try:
            s6 = slides[5]
            # Reemplazar las formas/imágenes de la plantilla en Slide 6 con la generada a pantalla completa 16:9
            for sh in list(s6.shapes):
                sp_elem = sh._element
                sp_elem.getparent().remove(sp_elem)
            s6.shapes.add_picture(io.BytesIO(img_bytes), 0, 0, prs.slide_width, prs.slide_height)
            has_arch_img = True
        except Exception as e:
            print(f"Warning: could not insert architecture image into pptx: {e}")

    # 5C. SLIDE 11: Justificación Tecnológica y Retorno Operativo (Index 10 en plantilla, previa a Inversión Consolidada)
    if len(slides) > 10:
        s11 = slides[10]
        _replace_shape_text(
            _find_shape_by_name(s11, "Text 2"),
            annex_p.get("justification_title") or ("Technological Justification & Operational Value" if is_en else "Justificación tecnológica y valor operativo")
        )
        _replace_shape_text(
            _find_shape_by_name(s11, "Text 3"),
            f"VALUE PROPOSITION & CONTINUITY · {company.upper()}" if is_en else f"VALOR OPERATIVO Y CONTINUIDAD · {company.upper()}"
        )

        raw_just = annex_p.get("justification_bullets")
        if raw_just and isinstance(raw_just, list) and len(raw_just) >= 4:
            just_bullets = raw_just[:4]
        else:
            # Derivar dinámicamente de los pilares, solución propuesta y justificación técnica capturada por el usuario/IA
            p1_t = (annex_p.get("pillar_1_title") or ("Equipamiento Cotizado" if not is_en else "Quoted Equipment")).strip()
            p1_d = (annex_p.get("pillar_1_desc") or (f"Suministro de {len(active_items)} partidas clave seleccionadas para {company}." if not is_en else f"Supply of {len(active_items)} key line items selected for {company}.")).strip()
            p2_t = (annex_p.get("pillar_2_title") or ("Implementación y Alcance" if not is_en else "Deployment & Scope")).strip()
            p2_d = (annex_p.get("pillar_2_desc") or (f"Integración, configuración y puesta en marcha conforme al alcance de {project}." if not is_en else f"Integration, configuration, and commissioning aligned with {project}.")).strip()

            just_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", str(annex_w.get("justificacion_tecnica") or annex_w.get("justificacion") or "").strip()) if len(s.strip()) > 15]
            c3_d = (
                (prop_bullets[0] if prop_bullets else "")
                or (just_sentences[0] if just_sentences else "")
                or (f"Solución diseñada a la medida de los requerimientos operativos de {company}." if not is_en else f"Solution tailored to {company}'s operational requirements.")
            )
            c4_d = (
                (prop_bullets[1] if len(prop_bullets) > 1 else "")
                or (just_sentences[1] if len(just_sentences) > 1 else "")
                or (f"Respaldo técnico MTnet, entregas programadas ({delivery_weeks}) y garantía vigente." if not is_en else f"MTnet engineering support, scheduled delivery ({delivery_weeks}), and active warranty.")
            )
            just_bullets = [
                (re.sub(r"^\d+[\s.\-–·•:]+", "", p1_t).strip()[:36], p1_d[:145]),
                (re.sub(r"^\d+[\s.\-–·•:]+", "", p2_t).strip()[:36], p2_d[:145]),
                ("Beneficio Operativo" if not is_en else "Operational Value", c3_d[:145]),
                ("Respaldo y Entrega" if not is_en else "Delivery & Support", c4_d[:145]),
            ]

        card_map = [("Text 9", "Text 10"), ("Text 12", "Text 13"), ("Text 15", "Text 16"), ("Text 18", "Text 19")]
        for j_i, (t_sh, d_sh) in enumerate(card_map):
            if j_i < len(just_bullets):
                jb_item = just_bullets[j_i]
                jb_t = jb_item[0] if isinstance(jb_item, (list, tuple)) else jb_item.get("title", "")
                jb_d = jb_item[1] if isinstance(jb_item, (list, tuple)) else jb_item.get("desc", "")
                _replace_shape_text(_find_shape_by_name(s11, t_sh), jb_t)
                _replace_shape_text(_find_shape_by_name(s11, d_sh), jb_d)

        just_footer = annex_p.get("justification_footer") or (
            (annex_w.get("justificacion_tecnica") or annex_w.get("justificacion") or "").strip()[:190]
            or (
                f"La solución integral de {project} ofrece a {company} equipamiento confiable, integración ordenada y respaldo técnico MTnet."
                if not is_en
                else f"The comprehensive {project} solution provides {company} with reliable equipment, structured integration, and MTnet technical support."
            )
        )
        _replace_shape_text(_find_shape_by_name(s11, "Text 20"), just_footer)

    # 6. SLIDE 12: INVERSIÓN CONSOLIDADA (TABLA NATIVA PARTIDA | CONCEPTO | IMPORTE)
    s12 = slides[11]
    quote_folio = str(meta.get("quote_id", "") or "S/N").strip()
    _replace_shape_text(_find_shape_by_name(s12, "Text 2"), "Consolidated Investment" if is_en else "Inversión consolidada")
    _replace_shape_text(
        _find_shape_by_name(s12, "Text 3"),
        f"Budgetary quotation, quote {quote_folio} ({currency})"
        if is_en
        else f"Orientación presupuestal, folio {quote_folio}",
    )

    turnkey_summary = (
        annex_p.get("bundle_narrative")
        or annex_p.get("resumen_ejecutivo")
        or build_turnkey_narrative(active_items, meta, is_en)
    )

    # Limpiar los 4 renglones rígidos originales de s12 preservando header, título, línea y pie MTnet
    _old_s12_names = {
        "Shape 8", "Text 9", "Text 10",
        "Shape 11", "Text 12", "Text 13",
        "Shape 14", "Text 15", "Text 16",
        "Shape 17", "Text 18", "Text 19",
        "Shape 20", "Text 21", "Text 22",
        "Shape 23", "Text 24", "Text 25", "Text 26",
    }
    for _sh in list(s12.shapes):
        if _sh.name in _old_s12_names:
            _sp = _sh._element
            _sp.getparent().remove(_sp)

    def _truncate_clean(txt: str, max_len: int) -> str:
        t = txt.strip()
        if len(t) <= max_len:
            return t
        cut = t[:max_len]
        last_sp = max(cut.rfind(" "), cut.rfind(";"), cut.rfind(","))
        if last_sp > max_len * 0.55:
            cut = cut[:last_sp].rstrip(" ,;·")
        return cut + "…"

    def _split_concept_lines(it: Dict[str, Any]) -> Tuple[str, str]:
        lines = [
            ln.replace("Modelo:", "").strip()
            for ln in str(it.get("description", "")).splitlines()
            if ln.strip()
        ]
        title_txt = lines[0] if lines else (str(it.get("category") or it.get("part_number") or "Partida").strip())
        vendor = str(it.get("vendor", "")).strip()
        if vendor and vendor.lower() not in title_txt.lower() and vendor.lower() not in ("mtnet", "mtnet services"):
            title_txt = f"{vendor} {title_txt}".strip()
        qty_v = float(it.get("qty", 0) or 0)
        qty_s = f"{int(qty_v)}" if qty_v.is_integer() else f"{qty_v:.1f}"
        unit_s = str(it.get("unit") or ("ea" if is_en else "pza")).strip()
        line1 = f"{_truncate_clean(title_txt, 82)} ({qty_s} {unit_s})".strip()
        spec_rest = " · ".join(lines[1:]) if len(lines) > 1 else ""
        if not spec_rest and len(title_txt) > 82:
            spec_rest = title_txt[82:].strip()
        return line1, _truncate_clean(spec_rest, 112)

    def _draw_consolidated_table_on_slide(
        target_slide: Any,
        chunk_items: List[Dict[str, Any]],
        chunk_start_idx: int,
        include_total_bar: bool,
    ) -> None:
        from pptx.oxml import parse_xml as _pptx_parse_xml

        def _set_cell_thin_border(cell: Any, border_hex: str = "D6E2F0") -> None:
            tcPr = cell._tc.get_or_add_tcPr()
            for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                existing = tcPr.find(f"{{{tcPr.nsmap['a']}}}{tag.split(':')[1]}") if 'a' in tcPr.nsmap else None
                if existing is not None:
                    tcPr.remove(existing)
            b_xml = (
                f'<a:lnB xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="6350" cap="flat" cmpd="sng" algn="ctr">'
                f'<a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill></a:lnB>'
            )
            tcPr.append(_pptx_parse_xml(b_xml))

        n_body = max(1, len(chunk_items))
        row_h = 0.56 if n_body <= 7 else 0.46
        tbl_h = min(4.25, 0.44 + row_h * n_body)
        tbl_shape = target_slide.shapes.add_table(
            n_body + 1, 3,
            PptxInches(0.71), PptxInches(1.38),
            PptxInches(11.94), PptxInches(tbl_h),
        )
        tbl = tbl_shape.table
        col_widths = [PptxInches(1.10), PptxInches(8.54), PptxInches(2.30)]
        for ci, cw in enumerate(col_widths):
            tbl.columns[ci].width = cw

        hdrs = (
            ["Item", "Concept", f"Amount ({currency})"]
            if is_en
            else ["Partida", "Concepto", f"Importe ({currency})"]
        )
        tbl.rows[0].height = PptxInches(0.42)
        for ci, h_txt in enumerate(hdrs):
            cell = tbl.cell(0, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = PptxRGB(0, 39, 129)  # #002781
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = PptxInches(0.10)
            cell.margin_right = PptxInches(0.12)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if ci == 0 else (PP_ALIGN.RIGHT if ci == 2 else PP_ALIGN.LEFT)
            r = p.add_run()
            r.text = h_txt
            r.font.name = "Aptos"
            r.font.size = PptxPt(10.5)
            r.font.bold = True
            r.font.color.rgb = PptxRGB(255, 255, 255)

        if not chunk_items:
            for ci, txt in enumerate(["—", "Sin partidas registradas", "$0.00"]):
                cell = tbl.cell(1, ci)
                cell.fill.solid()
                cell.fill.fore_color.rgb = PptxRGB(255, 255, 255)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                p = cell.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER if ci == 0 else (PP_ALIGN.RIGHT if ci == 2 else PP_ALIGN.LEFT)
                r = p.add_run()
                r.text = txt
                r.font.name = "Aptos"
                r.font.size = PptxPt(10.5)
                r.font.color.rgb = PptxRGB(28, 40, 56)
        else:
            for ri, it in enumerate(chunk_items, start=1):
                tbl.rows[ri].height = PptxInches(row_h)
                row_bg = PptxRGB(255, 255, 255) if ri % 2 == 1 else PptxRGB(237, 243, 250)  # #EDF3FA
                code_txt = str(it.get("code") or f"1.{chunk_start_idx + ri}").strip()
                line1, line2 = _split_concept_lines(it)
                amt_txt = f"${float(it.get('amount', 0) or 0):,.2f}"

                # Col 0: Partida
                c0 = tbl.cell(ri, 0)
                c0.fill.solid()
                c0.fill.fore_color.rgb = row_bg
                c0.vertical_anchor = MSO_ANCHOR.MIDDLE
                _set_cell_thin_border(c0)
                p0 = c0.text_frame.paragraphs[0]
                p0.alignment = PP_ALIGN.CENTER
                r0 = p0.add_run()
                r0.text = code_txt
                r0.font.name = "Aptos"
                r0.font.size = PptxPt(10.5)
                r0.font.bold = True
                r0.font.color.rgb = PptxRGB(28, 40, 56)

                # Col 1: Concepto (2 líneas limpias)
                c1 = tbl.cell(ri, 1)
                c1.fill.solid()
                c1.fill.fore_color.rgb = row_bg
                c1.vertical_anchor = MSO_ANCHOR.MIDDLE
                c1.margin_left = PptxInches(0.10)
                c1.margin_top = PptxInches(0.03)
                c1.margin_bottom = PptxInches(0.03)
                _set_cell_thin_border(c1)
                p1 = c1.text_frame.paragraphs[0]
                p1.alignment = PP_ALIGN.LEFT
                r1 = p1.add_run()
                r1.text = line1
                r1.font.name = "Aptos"
                r1.font.size = PptxPt(10.5)
                r1.font.bold = False
                r1.font.color.rgb = PptxRGB(28, 40, 56)
                if line2:
                    p1_sub = c1.text_frame.add_paragraph()
                    r1_sub = p1_sub.add_run()
                    r1_sub.text = line2
                    r1_sub.font.name = "Aptos"
                    r1_sub.font.size = PptxPt(9)
                    r1_sub.font.color.rgb = PptxRGB(71, 85, 105)

                # Col 2: Importe
                c2 = tbl.cell(ri, 2)
                c2.fill.solid()
                c2.fill.fore_color.rgb = row_bg
                c2.vertical_anchor = MSO_ANCHOR.MIDDLE
                c2.margin_right = PptxInches(0.14)
                _set_cell_thin_border(c2)
                p2 = c2.text_frame.paragraphs[0]
                p2.alignment = PP_ALIGN.RIGHT
                r2 = p2.add_run()
                r2.text = amt_txt
                r2.font.name = "Aptos"
                r2.font.size = PptxPt(11)
                r2.font.bold = True
                r2.font.color.rgb = PptxRGB(28, 40, 56)

        if include_total_bar:
            bar_top = max(5.68, min(5.78, 1.48 + tbl_h + 0.14))
            tot_bar = target_slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                PptxInches(0.71), PptxInches(bar_top),
                PptxInches(11.94), PptxInches(0.56),
            )
            tot_bar.fill.solid()
            tot_bar.fill.fore_color.rgb = PptxRGB(0, 39, 129)  # #002781
            tot_bar.line.fill.background()

            lbl_box = target_slide.shapes.add_textbox(PptxInches(0.86), PptxInches(bar_top + 0.10), PptxInches(7.0), PptxInches(0.36))
            lp = lbl_box.text_frame.paragraphs[0]
            lr = lp.add_run()
            lr.text = (
                f"Total investment before VAT ({currency})"
                if is_en
                else "Inversión total antes de IVA"
            )
            lr.font.name = "Aptos"
            lr.font.size = PptxPt(12)
            lr.font.bold = True
            lr.font.color.rgb = PptxRGB(255, 255, 255)

            val_box = target_slide.shapes.add_textbox(PptxInches(8.20), PptxInches(bar_top + 0.06), PptxInches(4.30), PptxInches(0.44))
            vp = val_box.text_frame.paragraphs[0]
            vp.alignment = PP_ALIGN.RIGHT
            vr = vp.add_run()
            vr.text = f"${float(summary.get('subtotal_sale', 0)):,.2f}"
            vr.font.name = "Aptos"
            vr.font.size = PptxPt(17)
            vr.font.bold = True
            vr.font.color.rgb = PptxRGB(255, 255, 255)

            terms_box = target_slide.shapes.add_textbox(PptxInches(0.71), PptxInches(bar_top + 0.62), PptxInches(11.94), PptxInches(0.32))
            tp = terms_box.text_frame.paragraphs[0]
            tr = tp.add_run()
            leasing_p_legacy = calc.get("leasing") or {}
            lease_foot_legacy = ""
            if leasing_p_legacy.get("enabled"):
                lease_foot_legacy = (
                    f"  |  Operating Lease ({leasing_p_legacy['term_months']}m, factor {leasing_p_legacy['factor']:.4f}): ${leasing_p_legacy['monthly_rent']:,.2f} {currency}/mo + VAT · Buyout ${leasing_p_legacy['buyout_usd']:,.2f} USD"
                    if is_en
                    else f"  |  Arrendamiento Puro ({leasing_p_legacy['term_months']}m, factor {leasing_p_legacy['factor']:.4f}): ${leasing_p_legacy['monthly_rent']:,.2f} {currency}/mes + IVA · Compra ${leasing_p_legacy['buyout_usd']:,.2f} USD"
                )
            tr.text = (
                f"Validity: {meta.get('validity_days', 15)} days    Terms: Net {meta.get('credit_days', 30)} days    Lead time: {delivery_weeks}{lease_foot_legacy}"
                if is_en
                else f"Vigencia: {meta.get('validity_days', 15)} días    Crédito: {meta.get('credit_days', 30)} días    Entrega: {delivery_weeks}{lease_foot_legacy}"
            )
            tr.font.name = "Aptos"
            tr.font.size = PptxPt(10)
            tr.font.color.rgb = PptxRGB(71, 85, 105)

    consolidated_chunk_size = 7
    s12_chunks = [
        active_items[i : i + consolidated_chunk_size]
        for i in range(0, len(active_items), consolidated_chunk_size)
    ] or [[]]
    _draw_consolidated_table_on_slide(
        s12,
        s12_chunks[0],
        0,
        include_total_bar=(len(s12_chunks) == 1),
    )

    # 7. SLIDE 13: Secuencia recomendada contextualizada al proyecto
    s13 = slides[12]
    is_cabling_ppt = bool(meta.get("is_cabling") or any(str(it.get("cost_type") or "") in ("Inst. Conduit", "Inst. SCS") for it in active_items))
    vendors_list = sorted({str(it.get("vendor") or "").strip() for it in active_items if str(it.get("vendor") or "").strip() and str(it.get("vendor") or "").strip().lower() not in ("proveedor", "n/a", "")})
    vendors_txt = ", ".join(vendors_list[:3]) if vendors_list else ("manufacturer" if is_en else "fabricante")

    default_seq_title = (
        ("Recommended Cabling Execution Sequence" if is_cabling_ppt else ("Recommended Implementation Sequence" if has_services else "Recommended Supply & Delivery Sequence"))
        if is_en
        else ("Secuencia recomendada de ejecución de cableado" if is_cabling_ppt else ("Secuencia recomendada de implementación" if has_services else "Secuencia recomendada de suministro y entrega"))
    )
    _replace_shape_text(
        _find_shape_by_name(s13, "Text 2"),
        str(annex_p.get("sequence_title") or "").strip() or default_seq_title,
    )
    _replace_shape_text(
        _find_shape_by_name(s13, "Text 3"),
        f"COMMERCIAL & DELIVERY MILESTONES · {company.upper()}" if is_en else f"ALINEACIÓN COMERCIAL Y ENTREGA · {company.upper()}",
    )

    raw_steps = annex_p.get("steps") if isinstance(annex_p.get("steps"), list) else []
    cleaned_steps = [
        st for st in raw_steps
        if (isinstance(st, (list, tuple)) and len(st) >= 2 and str(st[0] or "").strip())
        or (isinstance(st, dict) and str(st.get("title") or "").strip())
    ]
    if cleaned_steps:
        steps = cleaned_steps
    elif is_en:
        if is_cabling_ppt:
            steps = [
                ("Site Kickoff", f"Confirm site access, routes, and pathway plans at {company}."),
                ("Purchase Order & Materials", f"Process PO and stage {vendors_txt} cabling & hardware."),
                ("Pathway & Termination", "Install containment, pull cabling, dress IDF/MDF racks, and terminate ports."),
                ("Fluke Certification & Handover", "Deliver passing certification reports, labels, and as-built closure."),
            ]
        elif has_services:
            steps = [
                ("Purchase Order & Kickoff", f"Receive PO and confirm site conditions and schedule for {project}."),
                ("Manufacturer Processing", f"Place orders with {vendors_txt} and coordinate shipment ({delivery_weeks})."),
                ("Delivery & Integration", "Receive hardware on site, install, configure, and run validation tests."),
                ("Commissioning & Handover", "Transfer serial numbers, warranties, documentation, and sign-off."),
            ]
        else:
            steps = [
                ("Purchase Order", f"Receive PO and confirm delivery address and schedule for {company}."),
                ("Manufacturer Processing", f"Place order with {vendors_txt} and lock production & allocation."),
                ("Manufacturing & Transit", f"Track factory build, import logistics, and customs clearance ({delivery_weeks})."),
                ("Arrival & Final Delivery", "Deliver equipment to site with serial numbers, invoice, and warranty."),
            ]
    else:
        if is_cabling_ppt:
            steps = [
                ("Orden de Compra e Inicio", f"Validación de accesos, trayectorias y programa de obra en {company}."),
                ("Abasto de Materiales", f"Procesamiento con {vendors_txt} y recepción de cableado y canalización."),
                ("Canalización, Tendido y Remate", "Instalación de tubería/charola, tendido, peinado y remate en IDF/MDF."),
                ("Certificación Fluke y Entrega", "Entrega de memorias de certificación, etiquetado y acta de cierre."),
            ]
        elif has_services:
            steps = [
                ("Orden de Compra y Arranque", f"Recepción de OC, validación técnica y ventana de trabajo en {company}."),
                ("Procesamiento con Fabricante", f"Colocación de pedido con {vendors_txt} y seguimiento de embarque ({delivery_weeks})."),
                ("Recepción e Implementación", "Llegada de equipamiento a sitio, instalación, configuración y pruebas."),
                ("Entrega y Garantías", "Entrega de números de serie, memoria técnica, pólizas y acta de cierre."),
            ]
        else:
            steps = [
                ("Orden de Compra", f"Recepción formal de OC y confirmación de domicilio de entrega en {company}."),
                ("Procesamiento con Fabricante", f"Colocación de orden ante {vendors_txt} y confirmación de fecha de despacho."),
                ("Fabricación y Tránsito", f"Seguimiento de manufactura, importación y logística controlada ({delivery_weeks})."),
                ("Llegada y Entrega", "Entrega en sitio, relación de números de serie, facturación y garantías."),
            ]
    step_shapes = [("Text 10", "Text 11"), ("Text 14", "Text 15"), ("Text 18", "Text 19"), ("Text 22", "Text 23")]
    for idx_s, (st_title_sh, st_desc_sh) in enumerate(step_shapes):
        if idx_s < len(steps):
            st_item = steps[idx_s]
            st_t = st_item[0] if isinstance(st_item, (list, tuple)) else st_item.get("title", f"Phase {idx_s+1}")
            st_d = st_item[1] if isinstance(st_item, (list, tuple)) else st_item.get("desc", "")
            _replace_shape_text(_find_shape_by_name(s13, st_title_sh), st_t)
            _replace_shape_text(_find_shape_by_name(s13, st_desc_sh), st_d)

    default_seq_footer = (
        f"Estimated delivery schedule ({delivery_weeks}) confirmed upon Purchase Order receipt."
        if is_en
        else f"Secuencia estimada sujeta a recepción de Orden de Compra y tiempos de entrega acordados ({delivery_weeks})."
    )
    _replace_shape_text(
        _find_shape_by_name(s13, "Text 24"),
        str(annex_p.get("sequence_footer") or "").strip() or default_seq_footer,
    )

    keep_nidec_diagrams = bool(annex_p.get("keep_all_template_slides", False))
    sldIdLst = prs.slides._sldIdLst
    if not keep_nidec_diagrams:
        # Si se generó o adjuntó el render hiperrealista / diagrama de arquitectura, conservamos Slide 6 (index 5)
        # Y SIEMPRE conservamos Slide 11 (index 10) que es la Justificación Tecnológica antes de Inversión Consolidada.
        # Removemos también Slide 18 (index 17, "Experiencia de MTnet" texto blanco sobre fondo blanco).
        if has_arch_img:
            indices_to_remove = [17, 16, 15, 14, 13, 9, 8, 7, 6]
        else:
            indices_to_remove = [17, 16, 15, 14, 13, 9, 8, 7, 6, 5]

        for rem_idx in indices_to_remove:
            if rem_idx < len(sldIdLst):
                rId = sldIdLst[rem_idx].rId
                prs.part.drop_rel(rId)
                del sldIdLst[rem_idx]

    # Hojas de continuación de Inversión Consolidada cuando hay más de 7 partidas (mismo diseño exacto)
    if len(s12_chunks) > 1:
        try:
            seq_insert_pos = list(prs.slides).index(s13)
        except Exception:
            seq_insert_pos = max(0, len(sldIdLst) - 1)
        blank_layout = prs.slide_layouts[min(6, len(prs.slide_layouts) - 1)]

        for chunk_idx in range(1, len(s12_chunks)):
            chunk = s12_chunks[chunk_idx]
            d_slide = prs.slides.add_slide(blank_layout)

            bg = d_slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(0), PptxInches(0), PptxInches(13.333), PptxInches(7.5))
            bg.fill.solid()
            bg.fill.fore_color.rgb = PptxRGB(255, 255, 255)
            bg.line.fill.background()

            # Raya azul superior izquierda igual al template
            dash = d_slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(0.55), PptxInches(0.24), PptxInches(0.38), PptxInches(0.05))
            dash.fill.solid()
            dash.fill.fore_color.rgb = PptxRGB(7, 90, 255)
            dash.line.fill.background()

            title_box = d_slide.shapes.add_textbox(PptxInches(0.54), PptxInches(0.36), PptxInches(11.0), PptxInches(0.50))
            tp = title_box.text_frame.paragraphs[0]
            tr = tp.add_run()
            tr.text = (
                f"Consolidated Investment (cont. {chunk_idx + 1}/{len(s12_chunks)})"
                if is_en
                else f"Inversión consolidada (continuación {chunk_idx + 1}/{len(s12_chunks)})"
            )
            tr.font.name = "Aptos"
            tr.font.size = PptxPt(24)
            tr.font.bold = True
            tr.font.color.rgb = PptxRGB(28, 40, 56)

            sub_box = d_slide.shapes.add_textbox(PptxInches(0.55), PptxInches(0.92), PptxInches(11.1), PptxInches(0.30))
            sp = sub_box.text_frame.paragraphs[0]
            sr = sp.add_run()
            sr.text = (
                f"Budgetary quotation, quote {quote_folio} ({currency})"
                if is_en
                else f"Orientación presupuestal, folio {quote_folio}"
            )
            sr.font.name = "Aptos"
            sr.font.size = PptxPt(11)
            sr.font.color.rgb = PptxRGB(99, 112, 131)

            _draw_consolidated_table_on_slide(
                d_slide,
                chunk,
                chunk_idx * consolidated_chunk_size,
                include_total_bar=(chunk_idx == len(s12_chunks) - 1),
            )

            # Línea inferior y pie corporativo idéntico a Slide 12
            f_line = d_slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(0.54), PptxInches(6.86), PptxInches(12.26), PptxInches(0.015))
            f_line.fill.solid()
            f_line.fill.fore_color.rgb = PptxRGB(226, 232, 240)
            f_line.line.fill.background()

            logo_box = d_slide.shapes.add_textbox(PptxInches(0.55), PptxInches(6.95), PptxInches(1.2), PptxInches(0.24))
            lp = logo_box.text_frame.paragraphs[0]
            lr = lp.add_run()
            lr.text = "MTnet"
            lr.font.name = "Aptos"
            lr.font.size = PptxPt(11)
            lr.font.bold = True
            lr.font.color.rgb = PptxRGB(7, 90, 255)

            foot_box = d_slide.shapes.add_textbox(PptxInches(2.35), PptxInches(6.97), PptxInches(9.2), PptxInches(0.22))
            fp = foot_box.text_frame.paragraphs[0]
            fr = fp.add_run()
            fr.text = "© 2024 MTNET SERVICES     CONFIDENCIAL, USO INTERNO     MTNET.COM.MX"
            fr.font.name = "Aptos"
            fr.font.size = PptxPt(8.5)
            fr.font.color.rgb = PptxRGB(99, 112, 131)

            # Mover justo antes de Secuencia Recomendada (s13)
            new_sld_el = sldIdLst[-1]
            sldIdLst.remove(new_sld_el)
            sldIdLst.insert(seq_insert_pos, new_sld_el)
            seq_insert_pos += 1

    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


def _generate_pptx_from_corporativa(
    calc: Dict[str, Any],
    annex_p: Dict[str, Any],
    annex_w: Dict[str, Any],
    annex_xl: Dict[str, Any],
    corp_pptx_path: str,
) -> bytes:
    """
    Genera la Presentación Ejecutiva (.pptx) usando el Look & Feel oficial de
    plantilla_corporativa_mtnet.pptx (26.67x15.00 in, carátula con recuadro azul inferior derecho
    y última filmina Contacto), conservando intacto el contenido de la propuesta.
    """
    meta = calc["metadata"]
    summary = calc["summary"]
    is_en = _is_english(meta)
    active_items = [it for it in calc["items"] if float(it.get("qty", 0)) > 0] or calc["items"]

    prs = pptx.Presentation(corp_pptx_path)
    company = str(meta.get("company") or "Cliente").strip()
    project = str(meta.get("project") or ("Infrastructure Evolution" if is_en else "Evolución de Infraestructura")).strip()
    scope = _translate_es_to_en_fallback(meta.get("scope", "")) if is_en else str(meta.get("scope") or "Propuesta Técnica y Comercial").strip()
    currency = meta.get("currency", "USD")
    quote_folio = str(meta.get("quote_id") or "SCJ2926-A01").strip()
    tbd_str = "To be confirmed" if is_en else "Por definir"
    delivery_weeks = (
        str(meta.get("delivery_weeks") or "").strip()
        or str(meta.get("delivery_time") or "").strip()
        or str(annex_xl.get("delivery_time") or "").strip()
        or tbd_str
    )
    has_services = _has_service_scope(active_items, meta)
    proj_ver = str(meta.get("project_version") or "1")
    prs.core_properties.title = f"{quote_folio} - {project}".strip(" -")
    prs.core_properties.comments = f"quote_id={quote_folio};project_version={proj_ver};generated_at={datetime.datetime.now(datetime.timezone.utc).isoformat()}"

    _months_es = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
    _months_en = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    _now = datetime.date.today()
    _default_month_year = f"{_months_en[_now.month - 1]} {_now.year}" if is_en else f"{_months_es[_now.month - 1]} {_now.year}"
    cover_client_label = str(annex_p.get("cover_client") or company or "CLIENTE").strip()
    cover_date_label = str(annex_p.get("cover_date") or _default_month_year).strip()

    # 1. Mantener únicamente Slide 1 (index 0, Portada oficial con ondas + recuadro azul inferior derecho)
    # y Slide 34 (index 33, Contacto) para evitar colisiones de nombres slideN.xml en add_slide()
    sldIdLst = prs.slides._sldIdLst
    keep_indices = {0, len(sldIdLst) - 1}
    for rem_idx in range(len(sldIdLst) - 1, -1, -1):
        if rem_idx not in keep_indices:
            rId = sldIdLst[rem_idx].rId
            prs.part.drop_rel(rId)
            del sldIdLst[rem_idx]

    slides_now = list(prs.slides)
    s_cover = slides_now[0]

    # Actualizar Carátula: Título principal = Nombre del Proyecto; Recuadro azul inferior derecho = Cliente + Mes y Año
    placed_right_box = False
    for sh in s_cover.shapes:
        if not sh.has_text_frame:
            continue
        if sh.left.inches < 10.0 and sh.top.inches > 2.5:
            _replace_shape_text(sh, project)
        elif sh.left.inches > 15.0 and sh.top.inches > 8.0:
            placed_right_box = True
            tf = sh.text_frame
            tf.clear()
            p1 = tf.paragraphs[0]
            r1 = p1.add_run()
            r1.text = cover_client_label
            r1.font.name = "Space Grotesk"
            r1.font.size = PptxPt(32)
            r1.font.bold = True
            r1.font.color.rgb = PptxRGB(255, 255, 255)
            p2 = tf.add_paragraph()
            r2 = p2.add_run()
            r2.text = cover_date_label
            r2.font.name = "Space Grotesk Light"
            r2.font.size = PptxPt(24)
            r2.font.bold = False
            r2.font.color.rgb = PptxRGB(219, 234, 254)
    if not placed_right_box:
        # Slide 1 (Portada) tiene el recuadro azul en el layout: insertamos ahí Cliente + Mes y Año
        rb = s_cover.shapes.add_textbox(PptxInches(18.55), PptxInches(10.75), PptxInches(4.60), PptxInches(2.90))
        tf = rb.text_frame
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        p1.space_after = PptxPt(8)
        r1 = p1.add_run()
        r1.text = cover_client_label
        r1.font.name = "Space Grotesk"
        r1.font.size = PptxPt(30)
        r1.font.bold = True
        r1.font.color.rgb = PptxRGB(255, 255, 255)
        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = cover_date_label
        r2.font.name = "Space Grotesk Light"
        r2.font.size = PptxPt(22)
        r2.font.bold = False
        r2.font.color.rgb = PptxRGB(219, 234, 254)

    # Layouts oficiales del nuevo Look & Feel (26.67 x 15.00 in)
    lay_title_sub = prs.slide_layouts[2]   # Título + subtítulo + texto
    lay_sep = prs.slide_layouts[4]         # Separador
    lay_white = prs.slide_layouts[9]       # Blanco + folio
    lay_blue = prs.slide_layouts[10]       # Azul + folio

    NAVY = PptxRGB(22, 33, 57)
    BLUE = PptxRGB(0, 87, 254)
    SLATE = PptxRGB(71, 85, 105)
    WHITE = PptxRGB(255, 255, 255)
    CARD_BG = PptxRGB(248, 250, 252)
    BORDER = PptxRGB(203, 213, 225)

    def _add_card(slide, left_in, top_in, w_in, h_in, title_txt, body_txt, dark=False, accent_rgb=None):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(left_in), PptxInches(top_in), PptxInches(w_in), PptxInches(h_in))
        card.adjustments[0] = 0.06 if dark else 0.03
        card.fill.solid()
        card.fill.fore_color.rgb = PptxRGB(15, 35, 92) if dark else CARD_BG
        if dark:
            card.line.fill.background()
            spPr = card._element.spPr
            for old_eff in spPr.findall(qn("a:effectLst")):
                spPr.remove(old_eff)
            eff_lst = OxmlElement("a:effectLst")
            soft_edge = OxmlElement("a:softEdge")
            soft_edge.set("rad", "177800")  # ~14 pt bordes suaves
            eff_lst.append(soft_edge)
            spPr.append(eff_lst)
        else:
            card.line.color.rgb = BORDER
            bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(left_in), PptxInches(top_in), PptxInches(0.16), PptxInches(h_in))
            bar.fill.solid()
            bar.fill.fore_color.rgb = accent_rgb or BLUE
            bar.line.fill.background()
        tf = card.text_frame
        tf.word_wrap = True
        tf.margin_left = PptxInches(0.55 if not dark else 0.45)
        tf.margin_right = PptxInches(0.45)
        tf.margin_top = PptxInches(0.35)
        tf.margin_bottom = PptxInches(0.28)
        p1 = tf.paragraphs[0]
        p1.space_after = PptxPt(10)
        if dark:
            p1.alignment = PP_ALIGN.CENTER
        r1 = p1.add_run()
        r1.text = str(title_txt or "")
        r1.font.name = "Space Grotesk"
        r1.font.size = PptxPt(26 if dark else 25)
        r1.font.bold = True
        r1.font.color.rgb = PptxRGB(147, 197, 253) if dark else BLUE
        p2 = tf.add_paragraph()
        if dark:
            p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run()
        r2.text = str(body_txt or "")
        r2.font.name = "Inter Tight Light"
        r2.font.size = PptxPt(22 if dark else 19.5)
        r2.font.color.rgb = WHITE if dark else NAVY
        return card

    def _build_investment_mix_chart() -> Optional[bytes]:
        """Genera una gráfica horizontal visual con la composición del proyecto por rubro."""
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            cat_totals: Dict[str, float] = {}
            for it in active_items:
                ct = str(it.get("cost_type") or "Material").strip()
                lbl_map = {
                    "Material": "Equipamiento / Material" if not is_en else "Equipment / Material",
                    "MT Service": "Ingeniería MTnet" if not is_en else "MTnet Engineering",
                    "Inst. Specialized": "Inst. Especializada" if not is_en else "Specialized Inst.",
                    "Inst. Conduit": "Canalización / Obra" if not is_en else "Conduit / Civil",
                    "Inst. SCS": "Cableado Estructurado" if not is_en else "Structured Cabling",
                    "Travel Expenses": "Viáticos" if not is_en else "Travel Expenses",
                    "Additional Expenses": "Gastos Adicionales" if not is_en else "Additional Expenses",
                }
                lbl = lbl_map.get(ct, ct)
                val = float(it.get("amount", 0) or 0) or float(it.get("qty", 1) or 1)
                cat_totals[lbl] = cat_totals.get(lbl, 0.0) + val
            if not cat_totals:
                return None

            pairs = sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)[:5]
            labels = [p[0] for p in pairs][::-1]
            values = [p[1] for p in pairs][::-1]
            total_v = sum(values) or 1.0
            pcts = [(v / total_v) * 100.0 for v in values]

            fig, ax = plt.subplots(figsize=(5.6, 4.3), dpi=160)
            fig.patch.set_facecolor("#F8FAFC")
            ax.set_facecolor("#F8FAFC")
            colors = ["#64748B", "#0D9488", "#0284C7", "#1D4ED8", "#0057FE"][-len(labels):]
            bars = ax.barh(labels, pcts, color=colors, height=0.55)
            ax.set_title("Distribución de Solución (%)" if not is_en else "Solution Mix (%)", fontsize=12, fontweight="bold", color="#162139", pad=10)
            ax.set_xlim(0, max(pcts) * 1.28)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.spines["bottom"].set_visible(False)
            ax.xaxis.set_visible(False)
            ax.tick_params(axis="y", labelsize=10, colors="#162139")
            for b, pct in zip(bars, pcts):
                ax.text(b.get_width() + 2.0, b.get_y() + b.get_height() / 2, f"{pct:.1f}%", va="center", ha="left", fontsize=10, fontweight="bold", color="#0057FE")
            plt.tight_layout(pad=1.2)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches="tight")
            plt.close(fig)
            return buf.getvalue()
        except Exception:
            return None

    def _set_title_sub(slide, title_txt, sub_txt):
        for ph in slide.placeholders:
            if ph.placeholder_format.idx == 0:
                _replace_shape_text(ph, title_txt)
            elif ph.placeholder_format.idx == 1:
                _replace_shape_text(ph, sub_txt)

    def _add_header_on_blank(slide, title_txt, sub_txt):
        tb = slide.shapes.add_textbox(PptxInches(1.05), PptxInches(0.95), PptxInches(24.5), PptxInches(1.3))
        p = tb.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = title_txt
        r.font.name = "Space Grotesk"
        r.font.size = PptxPt(40)
        r.font.bold = True
        r.font.color.rgb = NAVY
        sb = slide.shapes.add_textbox(PptxInches(1.05), PptxInches(2.25), PptxInches(24.5), PptxInches(0.65))
        sp = sb.text_frame.paragraphs[0]
        sr = sp.add_run()
        sr.text = sub_txt
        sr.font.name = "Space Grotesk Light"
        sr.font.size = PptxPt(20)
        sr.font.color.rgb = BLUE

    def _add_clean_block(slide, left_in, top_in, w_in, tag_txt, title_txt, body_txt, accent_rgb=BLUE):
        """Bloque tipográfico limpio estilo Caso de Éxito (sin cajitas pesadas, tipografía amplia)."""
        line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(left_in), PptxInches(top_in), PptxInches(w_in), PptxInches(0.07))
        line.fill.solid(); line.fill.fore_color.rgb = accent_rgb; line.line.fill.background()
        tb = slide.shapes.add_textbox(PptxInches(left_in), PptxInches(top_in + 0.20), PptxInches(w_in), PptxInches(5.4))
        tf = tb.text_frame; tf.word_wrap = True
        if tag_txt:
            p0 = tf.paragraphs[0]; p0.space_after = PptxPt(6)
            r0 = p0.add_run(); r0.text = str(tag_txt).upper()
            r0.font.name = "Space Grotesk"; r0.font.size = PptxPt(16); r0.font.bold = True; r0.font.color.rgb = accent_rgb
            p1 = tf.add_paragraph()
        else:
            p1 = tf.paragraphs[0]
        p1.space_after = PptxPt(12)
        r1 = p1.add_run(); r1.text = str(title_txt or "")
        r1.font.name = "Space Grotesk"; r1.font.size = PptxPt(32); r1.font.bold = True; r1.font.color.rgb = NAVY
        p2 = tf.add_paragraph()
        p2.line_spacing = 1.22
        r2 = p2.add_run(); r2.text = str(body_txt or "")
        r2.font.name = "Inter Tight Light"; r2.font.size = PptxPt(23.5); r2.font.color.rgb = SLATE
        return tb

    def _build_consolidated_groups(items_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Deduce si las partidas se consolidan en 1 bloque conceptual o en pilares funcionales separados."""
        sub_val = float(summary.get("subtotal_sale", 0) or 0)
        custom_blocks = annex_p.get("consolidated_blocks")
        if isinstance(custom_blocks, list) and custom_blocks:
            parsed_custom = []
            for idx_c, blk in enumerate(custom_blocks, 1):
                if isinstance(blk, dict) and blk.get("concept"):
                    parsed_custom.append({
                        "code": str(blk.get("code") or f"1.{idx_c}"),
                        "concept": str(blk.get("concept")).strip(),
                        "amount": float(blk.get("amount", 0) or 0),
                    })
            if parsed_custom and abs(sum(b["amount"] for b in parsed_custom) - sub_val) <= 1.0:
                return parsed_custom

        order = [
            "Cómputo y Almacenamiento Central" if not is_en else "Compute & Central Storage",
            "Protección y Respaldo de Datos" if not is_en else "Backup & Data Protection",
            "Conectividad, Redes y Cableado" if not is_en else "Networking & Structured Cabling",
            "Licenciamiento y Software" if not is_en else "Licensing & Software",
            "Servicios Profesionales e Implementación" if not is_en else "Professional Services & Deployment",
            "Viáticos y Gastos Adicionales" if not is_en else "Travel & Additional Expenses",
        ]

        def _classify(it: Dict[str, Any]) -> str:
            ct = str(it.get("cost_type") or "").strip()
            txt = f"{it.get('description', '')} {it.get('part_number', '')}".lower()
            if ct in ("MT Service", "Inst. Specialized", "Inst. Conduit", "Inst. SCS"):
                return order[4]
            if ct in ("Travel Expenses", "Additional Expenses"):
                return order[5]
            if any(k in txt for k in ("licenc", "license", "windows", "rhel", "ubuntu", "vmware", "nutanix", "suscrip", "cal ", "self-paced", "plataforma", "busuu")):
                return order[3]
            if any(k in txt for k in ("powerprotect", "data domain", "dd6", "dd3", "dd9", "dm55", "respaldo", "backup", "veeam")):
                return order[1]
            if any(k in txt for k in ("switch", "powerswitch", "transceiver", "sfp", "om4", "cat 6", "cat6", "utp", "fibra", "jack", "patch", "charofil", "cablofil", "cable")):
                return order[2]
            return order[0]

        buckets: Dict[str, Dict[str, Any]] = {}
        for it in items_list:
            grp = _classify(it)
            b = buckets.setdefault(grp, {"items": [], "amount": 0.0})
            dl = str(it.get("description") or "").splitlines()[0].replace("Modelo:", "").strip()
            pn = str(it.get("part_number") or "").strip()
            qty_n = int(float(it.get("qty", 0) or 0))
            short_lbl = f"{qty_n:,}× {pn or dl[:42]}"
            if len(b["items"]) < 4:
                b["items"].append(short_lbl)
            b["amount"] += float(it.get("amount", 0) or 0)

        present_groups = [g for g in order if g in buckets]
        has_services_or_travel = any(g in buckets for g in (order[4], order[5]))
        has_infra_pillars = sum(1 for g in (order[0], order[1], order[2]) if g in buckets) > 1
        ctx_text = " ".join([
            str(project or ""),
            str(scope or ""),
            str(annex_w.get("alcance_tecnico") or ""),
            str(annex_p.get("summary_headline") or ""),
        ]).lower()
        is_unified_supply = (
            not has_services_or_travel
            and not has_infra_pillars
            and len(items_list) <= 3
            and set(present_groups).issubset({order[0], order[3]})
            and (
                len(present_groups) == 1
                or any(k in ctx_text for k in ("suministro", "incluy", "paquete", "solución integral", "equipamiento", "supply", "bundle"))
            )
        )

        if is_unified_supply and items_list:
            # Consolidar conceptualmente en 1 bloque (ej. Equipamiento + Licencia incluida)
            main_it = max(items_list, key=lambda x: float(x.get("amount", 0) or 0))
            main_qty = int(float(main_it.get("qty", 0) or 0))
            main_desc = str(main_it.get("description") or main_it.get("part_number") or project).splitlines()[0].strip()
            if len(main_desc) > 75:
                main_desc = main_desc[:72].rstrip() + "..."
            lic_items = [it for it in items_list if _classify(it) == order[3] and it is not main_it]
            if lic_items:
                lic_desc = str(lic_items[0].get("description") or lic_items[0].get("part_number") or "licenciamiento").splitlines()[0].strip()
                if len(lic_desc) > 55:
                    lic_desc = lic_desc[:52].rstrip() + "..."
                concept_txt = (
                    f"{project}: {main_qty:,}× {main_desc} incluyendo {lic_desc}"
                    if not is_en
                    else f"{project}: {main_qty:,}× {main_desc} including {lic_desc}"
                )
            else:
                concept_txt = f"{project}: {main_qty:,}× {main_desc}"
            total_amt = sub_val if sub_val > 0 else sum(float(it.get("amount", 0) or 0) for it in items_list)
            return [{"code": "1.1", "concept": concept_txt, "amount": total_amt}]

        out_groups = []
        idx_num = 1
        for g_name in order:
            b = buckets.get(g_name)
            if not b:
                continue
            detail = ", ".join(b["items"])
            extra = " + adicionales" if len(b["items"]) >= 4 else ""
            out_groups.append({
                "code": f"{idx_num:02d}",
                "concept": f"{g_name}: {detail}{extra}",
                "amount": b["amount"],
            })
            idx_num += 1
        return out_groups

    # 2. Filmina 2 · Antecedentes (Filmina azul con olitas - formato ejecutivo con tarjetas)
    s_ant = prs.slides.add_slide(lay_blue)
    hb = s_ant.shapes.add_textbox(PptxInches(1.05), PptxInches(1.05), PptxInches(24.5), PptxInches(1.2))
    hr = hb.text_frame.paragraphs[0].add_run()
    hr.text = "Background & Context" if is_en else "Antecedentes"
    hr.font.name = "Space Grotesk"; hr.font.size = PptxPt(48); hr.font.bold = True; hr.font.color.rgb = WHITE
    sb_e = s_ant.shapes.add_textbox(PptxInches(1.05), PptxInches(2.35), PptxInches(24.5), PptxInches(0.75))
    sr_e = sb_e.text_frame.paragraphs[0].add_run()
    sr_e.text = f"{company.upper()} · {project.upper()} ({quote_folio})"
    sr_e.font.name = "Space Grotesk Light"; sr_e.font.size = PptxPt(22); sr_e.font.color.rgb = PptxRGB(147, 197, 253)

    ant_txt = str(annex_w.get("antecedentes") or annex_p.get("summary_headline") or (
        f"{company} requiere evolucionar su infraestructura actual para garantizar continuidad operativa, desempeño y escalabilidad."
        if not is_en else f"{company} requires evolving its current infrastructure to ensure operational continuity, performance, and scalability."
    )).strip()
    ant_box = s_ant.shapes.add_textbox(PptxInches(1.05), PptxInches(3.55), PptxInches(24.5), PptxInches(4.3))
    ant_box.text_frame.word_wrap = True
    ant_p = ant_box.text_frame.paragraphs[0]
    ant_p.line_spacing = 1.25
    ant_r = ant_p.add_run()
    ant_r.text = ant_txt[:600]
    ant_r.font.name = "Inter Tight Light"; ant_r.font.size = PptxPt(29); ant_r.font.color.rgb = WHITE

    _add_card(
        s_ant, 1.05, 8.35, 7.8, 3.35,
        "01 · MODALIDAD / ALCANCE" if not is_en else "01 · SCOPE",
        scope,
        dark=True,
    )
    _add_card(
        s_ant, 9.40, 8.35, 7.8, 3.35,
        "02 · TIEMPO ESTIMADO" if not is_en else "02 · LEAD TIME",
        delivery_weeks,
        dark=True,
    )
    _add_card(
        s_ant, 17.75, 8.35, 7.8, 3.35,
        "03 · FOLIO Y VIGENCIA" if not is_en else "03 · QUOTE & VALIDITY",
        f"{quote_folio} · {meta.get('validity_days', 10)} días ({currency})",
        dark=True,
    )

    # 3. Filmina 3 · Propuesta / Separador (Filmina azul con letras blancas)
    s_sep = prs.slides.add_slide(lay_sep)
    for ph in s_sep.placeholders:
        if ph.placeholder_format.idx == 0:
            _replace_shape_text(ph, f"{'Proposal' if is_en else 'Propuesta'}: {project}")

    # 4. Filmina 4 · Situación Actual y Objetivo (Estilo visual Caso de Éxito: tipografía limpia, sin cuadros feos)
    s_sit = prs.slides.add_slide(lay_title_sub)
    _set_title_sub(s_sit, "Current Situation & Objective" if is_en else "Situación actual y objetivo", f"{company.upper()} | {project.upper()}")
    curr_bullets = list(annex_p.get("current_situation") or [])
    prop_bullets = list(annex_p.get("proposed_solution") or [])
    while len(curr_bullets) < 3:
        curr_bullets.append("Operational continuity and technological scalability." if is_en else "Continuidad operativa y escalabilidad tecnológica.")
    while len(prop_bullets) < 3:
        prop_bullets.append("Manufacturer warranty and certified engineering support by MTnet." if is_en else "Garantía y acompañamiento especializado por ingeniería MTnet.")
    _add_clean_block(
        s_sit, 1.05, 4.15, 11.4,
        "01 · DIAGNÓSTICO" if not is_en else "01 · DIAGNOSIS",
        "Situación actual" if not is_en else "Current situation",
        "\n\n".join(f"•  {b}" for b in curr_bullets[:3]),
        accent_rgb=PptxRGB(100, 116, 139),
    )
    _add_clean_block(
        s_sit, 13.85, 4.15, 11.7,
        "02 · META DEL PROYECTO" if not is_en else "02 · PROJECT GOAL",
        "Objetivo estratégico" if not is_en else "Strategic objective",
        "\n\n".join(f"•  {b}" for b in prop_bullets[:3]),
        accent_rgb=BLUE,
    )

    # 5. Filmina 5 · Solución (Descriptiva: qué solucionamos y de qué manera + Diagrama/Render si existe)
    s_sol = prs.slides.add_slide(lay_title_sub)
    _set_title_sub(s_sol, "Proposed Solution" if is_en else "Solución propuesta", f"{'HOW WE SOLVE IT' if is_en else 'QUÉ SOLUCIONAMOS Y DE QUÉ MANERA'} · {company.upper()}")
    sol_desc = str(annex_w.get("alcance_tecnico") or annex_p.get("pillar_1_desc") or "").strip()
    if not sol_desc:
        sol_desc = f"MTnet integra una solución de {project} para {company} bajo modalidad {scope}, asegurando disponibilidad, rendimiento y soporte especializado."
    arch_img_data = calc.get("annexes", {}).get("architecture_image") or annex_w.get("architecture_image")
    arch_png = _decode_architecture_image_png(arch_img_data)
    if arch_png:
        _add_clean_block(
            s_sol, 1.05, 3.95, 9.6,
            "ARQUITECTURA INTEGRAL" if not is_en else "END-TO-END ARCHITECTURE",
            "Descripción de la solución" if not is_en else "Solution overview",
            sol_desc[:520],
            accent_rgb=BLUE,
        )
        s_sol.shapes.add_picture(io.BytesIO(arch_png), PptxInches(11.15), PptxInches(3.75), width=PptxInches(14.4))
    else:
        _add_clean_block(
            s_sol, 1.05, 4.15, 11.4,
            "QUÉ SOLUCIONAMOS" if not is_en else "WHAT WE SOLVE",
            "Enfoque operativo" if not is_en else "Operational approach",
            sol_desc[:460],
            accent_rgb=BLUE,
        )
        _add_clean_block(
            s_sol, 13.85, 4.15, 11.7,
            "DE QUÉ MANERA" if not is_en else "HOW WE DELIVER IT",
            "Modalidad y entregables" if not is_en else "Scope & deliverables",
            f"• Modalidad: {scope}\n\n• Tiempo de entrega: {delivery_weeks}\n\n• Partidas integradas: {len(active_items)}",
            accent_rgb=PptxRGB(5, 150, 105),
        )

    # 6. Filmina 6 · Especificación de la Solución (formato limpio tipográfico sin bloques repetidos)
    s_spec = prs.slides.add_slide(lay_title_sub)
    _set_title_sub(s_spec, "Solution Specifications" if is_en else "Especificaciones de la solución", f"PARTIDAS PRINCIPALES · {company.upper()}")
    if len(active_items) == 1:
        it = active_items[0]
        first_line = str(it.get("description", "")).splitlines()[0].replace("Modelo:", "").strip()
        vend = str(it.get("vendor", "")).strip()
        pn = str(it.get("part_number", "")).strip()
        head_lbl = pn if (not vend or vend.lower() in pn.lower()) else f"{vend} {pn}"
        _add_clean_block(s_spec, 1.05, 4.15, 11.4, "ESPECIFICACIÓN 01", f"{head_lbl} ({int(it.get('qty', 0)):,} {it.get('unit', 'ea' if is_en else 'pza')})", first_line[:220])
        _add_clean_block(s_spec, 13.85, 4.15, 11.7, "CONDICIONES", "Entrega, Alcance y Garantía", f"• Modalidad: {scope}\n\n• Tiempo de entrega: {delivery_weeks}\n\n• Garantía directa de fabricante")
    else:
        coords_4 = [(1.05, 4.05), (13.85, 4.05), (1.05, 8.75), (13.85, 8.75)]
        fillers = [
            ("CONDICIONES", "Entrega y Alcance" if not is_en else "Delivery & Scope", f"Modalidad: {scope} · Entrega: {delivery_weeks}"),
            ("RESPALDO", "Garantía y Soporte" if not is_en else "Warranty & Support", "Cobertura de garantía oficial de fabricante y acompañamiento MTnet."),
        ]
        f_idx = 0
        for c_idx, (cx, cy) in enumerate(coords_4):
            if c_idx < len(active_items):
                it = active_items[c_idx]
                first_line = str(it.get("description", "")).splitlines()[0].replace("Modelo:", "").strip()
                vend = str(it.get("vendor", "")).strip()
                pn = str(it.get("part_number", "")).strip()
                head_lbl = pn if (not vend or vend.lower() in pn.lower()) else f"{vend} {pn}"
                _add_clean_block(s_spec, cx, cy, 11.7, f"ESPECIFICACIÓN 0{c_idx + 1}", f"{head_lbl} ({int(it.get('qty', 0)):,} {it.get('unit', 'ea' if is_en else 'pza')})", first_line[:140])
            else:
                ftag, ftitle, fdesc = fillers[min(f_idx, len(fillers) - 1)]
                f_idx += 1
                _add_clean_block(s_spec, cx, cy, 11.7, ftag, ftitle, fdesc)

    # 7. Filmina 7 · Justificación Tecnológica + Gráfica Visual de Composición
    s_just = prs.slides.add_slide(lay_title_sub)
    _set_title_sub(
        s_just,
        "Technological Justification & Value" if is_en else "Justificación tecnológica y valor operativo",
        annex_p.get("justification_footer") or f"{company.upper()} · {scope.upper()}",
    )
    just_bullets = list(annex_p.get("justification_bullets") or [])
    if not just_bullets:
        just_bullets = [
            {"title": "01 Continuidad Operativa", "desc": "Arquitectura diseñada para alta disponibilidad y resiliencia ante fallas."},
            {"title": "02 Vigencia Tecnológica", "desc": "Equipamiento de generación vigente con respaldo directo del fabricante."},
            {"title": "03 Escalabilidad", "desc": "Crecimiento modular acorde a la demanda operativa del cliente."},
            {"title": "04 Ingeniería Certificada", "desc": "Acompañamiento especializado de MTnet hasta la entrega final."},
        ]
    def _unpack_td(item: Any, default_title: str = "") -> Tuple[str, str]:
        if isinstance(item, (list, tuple)):
            t = str(item[0]) if len(item) > 0 else default_title
            d = str(item[1]) if len(item) > 1 else ""
            return t, d
        if isinstance(item, dict):
            return str(item.get("title", default_title)), str(item.get("desc", ""))
        return default_title, str(item or "")

    mix_png = _build_investment_mix_chart()
    if mix_png:
        for j_idx in range(4):
            jb = just_bullets[j_idx] if j_idx < len(just_bullets) else {"title": "", "desc": ""}
            jb_t, jb_d = _unpack_td(jb)
            _add_clean_block(s_just, 1.05, 3.85 + j_idx * 2.35, 14.3, "", jb_t, jb_d)
        s_just.shapes.add_picture(io.BytesIO(mix_png), PptxInches(15.85), PptxInches(4.10), width=PptxInches(9.75))
    else:
        for j_idx, (jx, jy) in enumerate(coords_4):
            jb = just_bullets[j_idx] if j_idx < len(just_bullets) else {"title": "", "desc": ""}
            jb_t, jb_d = _unpack_td(jb)
            _add_clean_block(s_just, jx, jy, 11.7, "", jb_t, jb_d)

    # 7B. Filmina Opcional · Arrendamiento Puro (OPEX vs CAPEX) con opción de adquisición a $1 USD
    leasing_p = calc.get("leasing") or {}
    if leasing_p.get("enabled"):
        lease_p_info = build_leasing_justification_content(leasing_p, currency, is_en=is_en)
        s_lease = prs.slides.add_slide(lay_title_sub)
        _set_title_sub(
            s_lease,
            "Operating Lease ($1 USD Buyout)" if is_en else "Arrendamiento puro con opción a $1 USD",
            lease_p_info["subtitle"],
        )
        opex_body = "\n\n".join(
            f"•  {row[0]}: {row[1]}" for row in lease_p_info["comparison_rows"]
        )
        _add_card(
            s_lease,
            1.05,
            3.95,
            13.6,
            9.3,
            "01 · ARRENDAMIENTO PURO (OPEX — 100% DEDUCIBLE)" if not is_en else "01 · OPERATING LEASE (OPEX — 100% DEDUCTIBLE)",
            opex_body,
            dark=False,
            accent_rgb=BLUE,
        )
        capex_body = (
            (
                f"•  Compra Física (CAPEX): Desembolso inicial del 100% del capital (${float(summary.get('subtotal_sale', 0)):,.2f} {currency} + IVA) y deducción diferida por depreciación fiscal de activo fijo.\n\n"
                f"•  Esquema Arrendamiento ({leasing_p['term_months']} meses / {leasing_p['term_years']} años): Factor {leasing_p['factor']:.4f}\n\n"
                f"•  Renta Mensual Estimada: ${leasing_p['monthly_rent']:,.2f} {currency}/mes + IVA (${leasing_p['monthly_rent_with_iva']:,.2f} {currency} c/IVA)\n\n"
                f"•  Opción de Adquisición Final: ${leasing_p['buyout_usd']:,.2f} USD al concluir el plazo"
            )
            if not is_en
            else (
                f"•  Direct Purchase (CAPEX): 100% upfront capital outlay (${float(summary.get('subtotal_sale', 0)):,.2f} {currency} + VAT) with deferred multi-year depreciation.\n\n"
                f"•  Lease Terms ({leasing_p['term_months']} months / {leasing_p['term_years']} years): Factor {leasing_p['factor']:.4f}\n\n"
                f"•  Estimated Monthly Rent: ${leasing_p['monthly_rent']:,.2f} {currency}/mo + VAT (${leasing_p['monthly_rent_with_iva']:,.2f} {currency} incl. VAT)\n\n"
                f"•  End-of-Term Buyout Option: ${leasing_p['buyout_usd']:,.2f} USD"
            )
        )
        _add_card(
            s_lease,
            15.15,
            3.95,
            10.45,
            9.3,
            "02 · RESUMEN OPEX VS. COMPRA FÍSICA" if not is_en else "02 · OPEX VS. CAPEX SUMMARY",
            capex_body,
            dark=True,
        )

    # 8. Filmina 8 · Inversión Consolidada (Mismo tamaño de título/subtítulo que el resto + tabla amplia)
    consolidated_rows = _build_consolidated_groups(active_items)
    chunk_sz = 7
    chunks = [consolidated_rows[i:i + chunk_sz] for i in range(0, len(consolidated_rows), chunk_sz)] or [[]]
    for ch_idx, chunk in enumerate(chunks):
        s_inv = prs.slides.add_slide(lay_title_sub)
        ttl = (
            f"Consolidated Investment ({ch_idx + 1}/{len(chunks)})" if len(chunks) > 1 else "Consolidated Investment"
        ) if is_en else (
            f"Inversión consolidada ({ch_idx + 1}/{len(chunks)})" if len(chunks) > 1 else "Inversión consolidada"
        )
        _set_title_sub(s_inv, ttl, f"FOLIO {quote_folio} · BLOQUES CONCEPTUALES EN {currency} (ANTES DE IVA)")
        include_tot = (ch_idx == len(chunks) - 1)
        n_rows = 1 + len(chunk) + (1 if include_tot else 0)
        row_h = 1.25 if n_rows <= 4 else 1.05
        tbl_h = min(8.8, row_h * n_rows)
        tbl_sh = s_inv.shapes.add_table(n_rows, 3, PptxInches(1.05), PptxInches(4.05), PptxInches(24.55), PptxInches(tbl_h))
        tbl = tbl_sh.table
        tbl.columns[0].width = PptxInches(2.4)
        tbl.columns[1].width = PptxInches(17.15)
        tbl.columns[2].width = PptxInches(5.0)
        hdrs = ["Bloque" if not is_en else "Block", "Solución / Concepto Consolidado" if not is_en else "Consolidated Solution / Concept", f"Importe ({currency})"]
        for ci, htxt in enumerate(hdrs):
            cell = tbl.cell(0, ci)
            cell.fill.solid(); cell.fill.fore_color.rgb = BLUE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.RIGHT if ci == 2 else (PP_ALIGN.CENTER if ci == 0 else PP_ALIGN.LEFT)
            r = p.add_run(); r.text = htxt; r.font.name = "Space Grotesk"; r.font.size = PptxPt(22); r.font.bold = True; r.font.color.rgb = WHITE
        for ri, grp_row in enumerate(chunk, start=1):
            bg = WHITE if ri % 2 == 1 else CARD_BG
            vals = [grp_row["code"], grp_row["concept"], f"${grp_row['amount']:,.2f}"]
            for ci, v in enumerate(vals):
                cell = tbl.cell(ri, ci)
                cell.fill.solid(); cell.fill.fore_color.rgb = bg
                p = cell.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.RIGHT if ci == 2 else (PP_ALIGN.CENTER if ci == 0 else PP_ALIGN.LEFT)
                r = p.add_run(); r.text = v; r.font.name = "Inter Tight Light"; r.font.size = PptxPt(21); r.font.color.rgb = NAVY
        if include_tot:
            t_row = len(chunk) + 1
            for ci, v in enumerate(["", f"Subtotal ({currency})", f"${float(summary.get('subtotal_sale', 0)):,.2f}"]):
                cell = tbl.cell(t_row, ci)
                cell.fill.solid(); cell.fill.fore_color.rgb = NAVY
                p = cell.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.RIGHT if ci >= 1 else PP_ALIGN.LEFT
                r = p.add_run(); r.text = v; r.font.name = "Space Grotesk"; r.font.size = PptxPt(22); r.font.bold = True; r.font.color.rgb = WHITE
            if leasing_p.get("enabled"):
                l_top = 4.05 + tbl_h + 0.22
                if l_top < 12.2:
                    l_bar = s_inv.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(1.05), PptxInches(l_top), PptxInches(24.55), PptxInches(0.95))
                    l_bar.adjustments[0] = 0.08
                    l_bar.fill.solid(); l_bar.fill.fore_color.rgb = PptxRGB(239, 246, 255)
                    l_bar.line.color.rgb = BLUE
                    ltf = l_bar.text_frame; ltf.word_wrap = True
                    ltf.margin_left = PptxInches(0.35); ltf.margin_top = PptxInches(0.20)
                    lp0 = ltf.paragraphs[0]
                    lr0 = lp0.add_run()
                    lr0.text = (
                        f"Operating Lease Option ({leasing_p['term_months']}m · Factor {leasing_p['factor']:.4f}): "
                        f"${leasing_p['monthly_rent']:,.2f} {currency}/month + VAT · 100% OPEX tax-deductible · "
                        f"End-of-term buyout: ${leasing_p['buyout_usd']:,.2f} USD"
                        if is_en
                        else f"Opción Arrendamiento Puro ({leasing_p['term_months']} meses · Factor {leasing_p['factor']:.4f}): "
                        f"${leasing_p['monthly_rent']:,.2f} {currency}/mes + IVA · 100% deducible OPEX · "
                        f"Adquisición al término: ${leasing_p['buyout_usd']:,.2f} USD"
                    )
                    lr0.font.name = "Space Grotesk"; lr0.font.size = PptxPt(19); lr0.font.bold = True; lr0.font.color.rgb = NAVY

    # 9. Filmina 9 · Secuencia Recomendada (Workflow gráfico visual con Chevrons + Hitos de Seguimiento)
    s_seq = prs.slides.add_slide(lay_title_sub)
    _set_title_sub(
        s_seq,
        "Implementation Workflow" if is_en else "Workflow de implementación y seguimiento",
        str(annex_p.get("sequence_footer") or f"Ruta crítica estimada sujeta a Orden de Compra ({delivery_weeks})."),
    )
    steps = list(annex_p.get("steps") or [])
    if not steps:
        steps = [
            ("Orden de Compra", f"Recepción formal de OC, validación técnica y arranque con {company}."),
            ("Abasto y Logística", f"Colocación con fabricante, seguimiento de embarque y tránsito ({delivery_weeks})."),
            ("Despliegue / Entrega", "Recepción en sitio, integración física y pruebas de operación."),
            ("Cierre y Garantías", "Acta de entrega, números de serie, memoria técnica y pólizas."),
        ]
    wf_colors = [PptxRGB(0, 87, 254), PptxRGB(2, 132, 199), PptxRGB(13, 148, 136), PptxRGB(22, 33, 57)]
    for s_idx in range(4):
        sx = 1.05 + s_idx * 6.25
        # Chevron superior de fase
        chev = s_seq.shapes.add_shape(MSO_SHAPE.CHEVRON, PptxInches(sx), PptxInches(4.20), PptxInches(6.05), PptxInches(1.45))
        chev.fill.solid(); chev.fill.fore_color.rgb = wf_colors[s_idx]; chev.line.fill.background()
        cp = chev.text_frame.paragraphs[0]; cp.alignment = PP_ALIGN.CENTER
        cr = cp.add_run(); cr.text = f"FASE 0{s_idx + 1}"; cr.font.name = "Space Grotesk"; cr.font.size = PptxPt(24); cr.font.bold = True; cr.font.color.rgb = WHITE

        st = steps[s_idx] if s_idx < len(steps) else ("Fase", "")
        st_t = st[0] if isinstance(st, (list, tuple)) else st.get("title", f"Fase {s_idx+1}")
        st_d = st[1] if isinstance(st, (list, tuple)) else st.get("desc", "")
        _add_clean_block(
            s_seq, sx + 0.15, 6.10, 5.65,
            f"SEGUIMIENTO · HITO {s_idx + 1}",
            st_t,
            st_d,
            accent_rgb=wf_colors[s_idx],
        )

    # 10. Mover la filmina de Contacto (índice 1) al final absoluto
    contact_el = sldIdLst[1]
    sldIdLst.remove(contact_el)
    sldIdLst.append(contact_el)

    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()
