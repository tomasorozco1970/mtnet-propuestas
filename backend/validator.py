"""
Validador de Consistencia Pre-Exportación MTnet (validator.py)
Audita que el proyecto activo sea consistente entre partidas, alcance, condiciones comerciales,
textos de Word, Presentación PPTX y Notas de Excel antes de liberar una propuesta al cliente.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List
from pricing_engine import calculate_proposal


def _flatten_strings(obj: Any, prefix: str = "") -> List[tuple[str, str]]:
    out: List[tuple[str, str]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("architecture_image",):
                continue
            path = f"{prefix}.{k}" if prefix else str(k)
            out.extend(_flatten_strings(v, path))
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            if isinstance(v, dict):
                out.extend(_flatten_strings(v, f"{prefix}[{idx}]"))
            elif isinstance(v, str) and v.strip():
                out.append((prefix, v))
    elif isinstance(obj, str) and obj.strip():
        out.append((prefix, obj))
    return out


_SECTION_LABELS = {
    "word_details.section_title": "Word · Título de sección",
    "word_details.subtitle": "Word · Subtítulo",
    "word_details.antecedentes": "Word · Antecedentes",
    "word_details.justificacion_tecnica": "Word · Justificación técnica",
    "word_details.justificacion": "Word · Justificación técnica",
    "word_details.alcance_tecnico": "Word · Alcance técnico",
    "word_details.entregables": "Word · Entregables",
    "pptx_details.cover_title": "Presentación · Portada",
    "pptx_details.cover_subtitle": "Presentación · Subtítulo portada",
    "pptx_details.summary_headline": "Presentación · Resumen ejecutivo",
    "pptx_details.pillar_1_title": "Presentación · Frente 01 título",
    "pptx_details.pillar_1_desc": "Presentación · Frente 01 descripción",
    "pptx_details.pillar_2_title": "Presentación · Frente 02 título",
    "pptx_details.pillar_2_desc": "Presentación · Frente 02 descripción",
    "pptx_details.current_situation": "Presentación · Situación actual",
    "pptx_details.proposed_solution": "Presentación · Solución propuesta",
    "pptx_details.justification_bullets": "Presentación · Justificación tecnológica",
    "pptx_details.justification_footer": "Presentación · Pie de justificación",
    "excel_notes.delivery_time": "Excel · Tiempo de entrega (B38)",
    "excel_notes.technical_assumptions": "Excel · Supuestos técnicos (B41)",
    "excel_notes.payment_terms_1": "Excel · Hito de pago 1 (B48)",
    "excel_notes.payment_terms_2": "Excel · Hito de pago 2 (B49)",
    "excel_notes.payment_terms_3": "Excel · Hito de pago 3 (B50)",
}


def _label_for(path: str) -> str:
    clean = re.sub(r"\[\d+\](?:\.\w+)?$", "", path)
    return _SECTION_LABELS.get(clean, path)


def validate_proposal(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ejecuta validación completa de consistencia sobre el proyecto activo.
    Distingue entre 'blocking_errors' (contradicciones materiales / texto heredado)
    y 'warnings' (datos comerciales pendientes de confirmar).
    """
    calc = calculate_proposal(payload)
    meta = calc.get("metadata", {})
    summary = calc.get("summary", {})
    items = calc.get("items", [])
    annexes = payload.get("annexes") or calc.get("annexes") or {}
    xl = annexes.get("excel_notes") or {}

    blocking: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []

    company = str(meta.get("company") or "").strip()
    project = str(meta.get("project") or "").strip()
    scope = str(meta.get("scope") or "").strip()
    quote_id = str(meta.get("quote_id") or "").strip()

    if not company:
        blocking.append({
            "section": "Datos Generales",
            "code": "MISSING_COMPANY",
            "message": "Falta el nombre del Cliente.",
            "evidence": "Campo Cliente vacío",
        })
    if not project:
        blocking.append({
            "section": "Datos Generales",
            "code": "MISSING_PROJECT",
            "message": "Falta el nombre del Proyecto.",
            "evidence": "Campo Proyecto vacío",
        })

    active_items = [it for it in items if float(it.get("qty") or 0) > 0]
    if not active_items:
        blocking.append({
            "section": "Partidas",
            "code": "NO_ACTIVE_ITEMS",
            "message": "No hay partidas activas con cantidad mayor a 0.",
            "evidence": "Tabla de partidas vacía",
        })
    else:
        for it in active_items:
            if float(it.get("unit_price") or 0) <= 0 and float(it.get("amount") or 0) <= 0:
                blocking.append({
                    "section": "Partidas",
                    "code": "ZERO_PRICE_ITEM",
                    "message": f"La partida {it.get('code', '')} ({str(it.get('description', ''))[:40]}) tiene precio $0.00.",
                    "evidence": str(it.get("part_number") or it.get("code") or ""),
                })

    # Evidencia permitida: lo que sí existe en las partidas activas + metadatos + contexto del proyecto
    evidence_parts = [
        company,
        project,
        scope,
        str(meta.get("context_dictation") or ""),
        str(annexes.get("user_prompt") or ""),
        str(annexes.get("diagram_description") or ""),
    ]
    leasing_info = calc.get("leasing") or {}
    if leasing_info.get("enabled"):
        evidence_parts.append("arrendamiento puro opex capex deducible servicio renta mensual adquisicion")
    for it in active_items:
        evidence_parts.append(str(it.get("vendor") or ""))
        evidence_parts.append(str(it.get("part_number") or ""))
        evidence_parts.append(str(it.get("description") or ""))
    evidence_blob = " ".join(evidence_parts).lower()

    # Reglas de términos específicos heredados (solo permitidos si existen en partidas o contexto)
    poweredge_models = (
        "poweredge", "servidor dell", "dell r",
        "r770", "r760", "r670", "r660", "r570", "r560", "r550",
        "r470", "r460", "r450", "r360", "r260", "r750", "r650",
        "t560", "t550", "xe7745", "xe9680", "xe8640",
    )
    guarded_claims = [
        (r"\bpoweredge\b", poweredge_models, "Equipos de servidor PowerEdge no cotizados"),
        (r"\bxe7745\b|\bxe9680\b|\bpowerstore\b|\bpowerprotect\b", ("xe7745", "xe9680", "powerstore", "powerprotect"), "Equipos de servidor/almacenamiento no cotizados"),
        (r"\brtx\s*6000\b|\bblackwell\b|\bh100\b|\bh200\b|\bl40s\b|\bamd\s+epyc\b", ("rtx", "blackwell", "h100", "h200", "l40", "epyc"), "Especificaciones de GPU/CPU no respaldadas por las partidas"),
        (r"\b100\s*gbe\b|\bqsfp28\b|\bsr4\b", ("100gbe", "100 gbe", "qsfp28", "sr4"), "Conectividad 100GbE / óptica SR4 no respaldada por las partidas"),
        (r"\bprosupport\s+plus\b", ("prosupport",), "Póliza ProSupport Plus no incluida en las partidas"),
        (r"\bfluke\b|\bdsx-8000\b|\btia-568\b|\btia-569\b", ("fluke", "dsx", "tia-568", "tia-569", "cableado", "utp", "jack"), "Normas/certificación de cableado en proyecto que no es de cableado"),
        (r"\bpoder\s+judicial\b|\bpjenl\b|\bdictaminaci[oó]n\s+de\s+expedientes\b|\bcarpetas\s+institucionales\b", ("poder judicial", "pjenl", "dictaminación", "dictaminacion", "expediente", "carpeta"), "Posible texto residual heredado de otro cliente/proyecto"),
    ]

    flat_texts = _flatten_strings({
        "word_details": annexes.get("word_details") or {},
        "pptx_details": annexes.get("pptx_details") or {},
        "excel_notes": xl,
    })

    for path, txt in flat_texts:
        txt_l = txt.lower()
        for pat, req_tokens, msg in guarded_claims:
            m = re.search(pat, txt_l)
            if m and not any(tok in evidence_blob for tok in req_tokens):
                blocking.append({
                    "section": _label_for(path),
                    "code": "UNSUPPORTED_CLAIM",
                    "message": f"{msg}: se encontró «{m.group(0)}» sin respaldo en partidas.",
                    "evidence": m.group(0),
                })

    # Contradicción de alcance: Solo suministro sin servicios vs afirmaciones de instalación / llave en mano
    has_service_items = any(
        it.get("cost_type") in ("MT Service", "Inst. Specialized", "Inst. Conduit", "Inst. SCS")
        for it in active_items
    )
    supply_only = ("solo suministro" in scope.lower() or "supply only" in scope.lower()) and not has_service_items
    if supply_only:
        service_claim_re = re.compile(r"\b(?:llave\s+en\s+mano|turnkey|instalaci[oó]n\s+en\s+sitio|puesta\s+en\s+marcha|soporte\s+7\s*[×x]\s*24)\b", re.IGNORECASE)
        negation_re = re.compile(
            r"\b(?:no\s+(?:se\s+)?(?:incluy(?:e|en)|contempla[n]?|considera[n]?|requier(?:e|en)|aplica[n]?|ofrec(?:e|en))|"
            r"sin|excluy(?:e|endo|en)|exento\s+de|fuera\s+de\s+alcance|"
            r"does\s+not\s+include|not\s+included|without|exclud(?:e|es|ing))\b",
            re.IGNORECASE,
        )
        for path, txt in flat_texts:
            for m in service_claim_re.finditer(txt):
                # Revisar solo la misma cláusula/oración antes de la coincidencia para detectar negaciones ("No incluye instalación en sitio")
                clause_start = max(
                    txt.rfind(".", 0, m.start()),
                    txt.rfind(";", 0, m.start()),
                    txt.rfind("\n", 0, m.start()),
                ) + 1
                preceding = txt[max(clause_start, m.start() - 120):m.start()]
                if negation_re.search(preceding):
                    continue
                blocking.append({
                    "section": _label_for(path),
                    "code": "SCOPE_CONTRADICTION",
                    "message": f"Contradicción con alcance «{scope}»: afirma «{m.group(0)}» sin partidas de servicio.",
                    "evidence": m.group(0),
                })
                break

    # Reglas comerciales obligatorias para emitir a cliente (en borrador se permiten pendientes)
    deliv = str(meta.get("delivery_weeks") or xl.get("delivery_time") or "").strip()
    if not deliv or deliv.lower() in ("por definir", "to be confirmed", "pendiente", "tbd"):
        blocking.append({
            "section": "Condiciones Comerciales",
            "code": "TBD_DELIVERY",
            "message": "El tiempo de entrega está pendiente («Por definir»); no se puede emitir al cliente como oferta firme.",
            "evidence": deliv or "vacío",
        })

    pay_vals = [
        str(xl.get("payment_terms_1") or "").strip(),
        str(xl.get("payment_terms_2") or "").strip(),
        str(xl.get("payment_terms_3") or "").strip(),
    ]
    if all(not p or p.lower() in ("por definir", "to be confirmed", "pendiente", "tbd") for p in pay_vals):
        blocking.append({
            "section": "Excel · Condiciones de Pago",
            "code": "TBD_PAYMENT_TERMS",
            "message": "Los hitos de facturación/pago están pendientes («Por definir»); define los términos antes de emitir al cliente.",
            "evidence": "Condiciones de pago indefinidas",
        })

    cc = calc.get("currency_control") or payload.get("currency_control") or {}
    if cc.get("is_official_dof") is False and not bool(cc.get("manual_rate_approved", False)):
        blocking.append({
            "section": "Control Cambiario (DOF)",
            "code": "UNCONFIRMED_DOF_RATE",
            "message": f"El tipo de cambio proviene de referencia no oficial ({cc.get('dof_source', 'referencia local')}). Actualiza el DOF oficial o aprueba manualmente el tipo de cambio antes de emitir.",
            "evidence": str(cc.get("dof_rate") or ""),
        })

    design_meta = payload.get("design_meta") or {}
    if design_meta.get("used_demo_fallback"):
        blocking.append({
            "section": "Ingeniería Cableado (SCS)",
            "code": "SCS_DEMO_NODES",
            "message": "El estudio usa nodos demo/estimación sin plano ni medidas reales confirmadas.",
        })
    if design_meta.get("has_unverified_models"):
        blocking.append({
            "section": "Ingeniería CCTV",
            "code": "CCTV_UNVERIFIED_MODELS",
            "message": "Existen cámaras sin ficha técnica verificada marcadas como «sin validar»; confirma los modelos antes de emitir al cliente.",
        })

    if leasing_info.get("enabled") and float(leasing_info.get("factor") or 0.0) <= 0.0:
        blocking.append({
            "section": "Arrendamiento Puro",
            "code": "INVALID_LEASE_FACTOR",
            "message": "El arrendamiento puro está activado, pero el factor de arrendamiento debe ser mayor a 0.",
            "evidence": str(leasing_info.get("factor") or "0"),
        })

    if not str(annexes.get("word_details", {}).get("alcance_tecnico") or "").strip():
        warnings.append({
            "section": "Word · Alcance Técnico",
            "code": "EMPTY_SCOPE_TEXT",
            "message": "El campo de Alcance Técnico para Word está vacío.",
        })

    # Validar márgenes GP >= 100% en partidas activas (evitar división por cero / saturación silenciosa)
    gp_cfg = calc.get("gp_config") or payload.get("gp_config") or {}
    for it in active_items:
        ctype = it.get("cost_type") or "Material"
        cat_gp = float(gp_cfg.get(ctype, 0.20) or 0.0)
        gp_var = float(it.get("gp_var") or 0.0)
        if 1.0 - cat_gp - gp_var <= 0.0001:
            blocking.append({
                "section": "Precios y Márgenes (GP)",
                "code": "INVALID_GP_MARGIN",
                "message": (
                    f"La partida {it.get('code') or it.get('part_number') or 'sin clave'} tiene margen combinado "
                    f"GP >= 100% ({(cat_gp + gp_var) * 100:.1f}%). Ajusta el GP antes de enviar al cliente."
                ),
            })
            break

    status = "blocked" if blocking else ("warning" if warnings else "ready")
    return {
        "status": status,
        "ready_for_client": len(blocking) == 0,
        "blocking_errors": blocking,
        "warnings": warnings,
        "metadata": {
            "quote_id": quote_id,
            "project_uid": str(payload.get("project_uid") or meta.get("project_uid") or ""),
            "project_version": int(payload.get("project_version") or meta.get("project_version") or 1),
            "subtotal_sale": float(summary.get("subtotal_sale") or 0.0),
            "currency": str(meta.get("currency") or "USD"),
            "active_items_count": len(active_items),
        },
    }
