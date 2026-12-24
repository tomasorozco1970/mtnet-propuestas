"""
Motor Financiero y Cambiario de MTnet (pricing_engine.py)
Replica con exactitud matemática todas las fórmulas auditadas y corregidas
de la plantilla maestra SCJ2926-A01.xlsm, incluyendo:
- Sumatorias de sub-costos por partida (ej. P30 = 30262.44 + 3092.27)
- Desglose dinámico de Viáticos por renglón (Avión, Comidas, Hotel, Taxis, Otros, Personas, Días)
- Gastos y Servicios Adicionales reflejados en Summary (Costs) (J1:K11) y General Costs (S1:T14)
"""

from __future__ import annotations
import datetime
import math
import re
import ssl
import urllib.request
import json
from typing import Dict, List, Any, Optional


DEFAULT_GP_BY_CATEGORY: Dict[str, float] = {
    "Material": 0.20,
    "MT Service": 0.40,
    "Inst. Specialized": 0.25,
    "Inst. Conduit": 0.25,
    "Inst. SCS": 0.50,
    "Travel Expenses": 0.30,
    "Additional Expenses": 0.20,
}

DEFAULT_LEASING_FACTORS_BY_TERM: Dict[str, float] = {
    "36": 0.031,
    "48": 0.025,
    "60": 0.021,
}

DEFAULT_COMMERCIAL_TERMS_ES = "\n".join([
    "• Términos de pago y facturación (Crédito {CREDITO} días): {HITOS_PAGO}",
    "• Impuestos y vigencia: Los precios están expresados en {MONEDA} y no incluyen el 16% de IVA. Los precios podrán cambiar después de la fecha de caducidad ({CADUCIDAD}) o si las partidas son adquiridas por separado.",
    "• Todos los productos, precios y demás información se basan en los datos más recientes disponibles y están sujetos a cambios por cualquier motivo, incluyendo, entre otros, aranceles impuestos por autoridades gubernamentales, escasez de materiales o recursos, aumento en el costo de fabricación u otros factores fuera del control razonable de MTnet. Si se producen dichos cambios, los precios podrán ajustarse o las órdenes de compra podrán cancelarse, incluso después de haberse realizado el pedido. MTnet también se reserva el derecho de cancelar esta cotización y las órdenes de compra del cliente derivadas de errores de precios y/o cambios del cliente en la fecha de entrega planificada por MTnet.",
    "• Algunos productos son vendidos sin posibilidad de cancelación o devolución. En caso de que MTnet acepte una cancelación o devolución de un pedido de productos, se hará un cargo del 15% sobre el monto total de los productos cancelados o devueltos. Cualquier recomendación de producto ofrecida por MTnet es brindada como cortesía, sin ninguna garantía con respecto a su precisión o a la idoneidad para su propósito.",
    "• MTnet transfiere y adjudica todas las garantías transferibles obtenidas de los fabricantes de los productos, así como cualquier indemnidad de propiedad intelectual del fabricante de dichos productos. MTnet no confiere ninguna garantía más allá de la proporcionada por dicha transferencia y adjudicación.",
    "• El tiempo de entrega que se indica es estimado, el plazo de entrega se confirmará una vez que MTnet acepte por escrito su orden de compra. A menos que se indique lo contrario, todos los servicios se realizarán en el horario de 8:00 a.m. - 5:00 p.m. hora local, de lunes a viernes, excluyendo los días festivos oficiales.",
    "• Al ordenar los productos o servicios incluidos en esta cotización, está aceptando que las condiciones anteriores aplican a su compra, y que ningún otro término o condición (incluyendo cualquier término o condición incluido en su orden de compra) aplicará a los mismos.",
    "• Los nombres y logotipos de los productos y servicios de MTnet mencionados anteriormente son marcas comerciales de MTnet Services y pueden estar registrados en diversas jurisdicciones. Los demás nombres y logotipos pueden ser marcas comerciales de sus respectivos fabricantes.",
])

DEFAULT_COMMERCIAL_TERMS_EN = "\n".join([
    "• Payment & billing terms (Net {CREDITO} days): {HITOS_PAGO}",
    "• Taxes & validity: All prices are expressed in {MONEDA} and exclude 16% VAT (IVA). Prices are subject to change after the expiration date ({CADUCIDAD}) or if items are purchased separately.",
    "• All products, prices and other information are based on the latest available data and are subject to change for any reason, including, without limitation, tariffs imposed by governmental authorities, material or resource shortages, manufacturing cost increases, or other factors beyond MTnet's reasonable control. If such changes occur, prices may be adjusted or purchase orders canceled, even after placement. MTnet also reserves the right to cancel this quotation and customer purchase orders arising from pricing errors and/or customer-requested changes to MTnet's scheduled delivery date.",
    "• Certain products are sold on a non-cancelable, non-returnable basis. Should MTnet accept a cancellation or return of a product order, a 15% restocking fee will apply to the total amount of the canceled or returned products. Any product recommendation offered by MTnet is provided as a courtesy, without any warranty regarding accuracy or fitness for a particular purpose.",
    "• MTnet transfers and assigns all transferable warranties obtained from the product manufacturers, as well as any manufacturer intellectual property indemnities. MTnet grants no warranties beyond those provided by such transfer and assignment.",
    "• Indicated delivery lead times are estimates; exact delivery dates will be confirmed once MTnet accepts your purchase order in writing. Unless otherwise stated, all services will be performed Monday through Friday, 8:00 a.m. - 5:00 p.m. local time, excluding official holidays.",
    "• By ordering the products or services included in this quotation, you agree that the foregoing terms and conditions apply to your purchase, and that no other terms or conditions (including any terms or conditions on your purchase order) shall apply.",
    "• The MTnet product and service names and logos referenced herein are trademarks of MTnet Services and may be registered in various jurisdictions. All other names and logos may be trademarks of their respective manufacturers.",
])


def resolve_commercial_terms_lines(
    raw_terms: Optional[str],
    credit_days: Any,
    payment_terms: str,
    currency: str,
    expires_date: str,
    is_en: bool = False,
) -> List[str]:
    """Resuelve variables dinámicas ({CREDITO}, {HITOS_PAGO}, {MONEDA}, {CADUCIDAD}) y retorna líneas limpias."""
    template = str(raw_terms or "").strip()
    if not template:
        template = DEFAULT_COMMERCIAL_TERMS_EN if is_en else DEFAULT_COMMERCIAL_TERMS_ES
    elif not is_en and template == DEFAULT_COMMERCIAL_TERMS_EN:
        template = DEFAULT_COMMERCIAL_TERMS_ES
    elif is_en and template == DEFAULT_COMMERCIAL_TERMS_ES:
        template = DEFAULT_COMMERCIAL_TERMS_EN

    resolved = (
        template
        .replace("{CREDITO}", str(credit_days if credit_days is not None else 30))
        .replace("{HITOS_PAGO}", str(payment_terms or ("To be confirmed" if is_en else "Por definir")))
        .replace("{MONEDA}", str(currency or "USD"))
        .replace("{CADUCIDAD}", str(expires_date or ""))
    )
    lines = [ln.strip() for ln in resolved.splitlines() if ln.strip()]
    return lines


# Datos iniciales reales extraídos de SCJ2926-A01.xlsm
DEFAULT_PROPOSAL_DATA: Dict[str, Any] = {
    "metadata": {
        "quote_id": "SCJ2926-A01",
        "company": "",
        "contact": "",
        "email": "",
        "project": "",
        "scope": "Solo suministro",
        "created_by": "Tomas Orozco",
        "author_email": "torozco@mtnet.com.mx",
        "language": "Español",
        "currency": "USD",
        "validity_days": 10,
        "credit_days": 30,
    },
    "currency_control": {
        "dof_rate": 18.54,
        "dof_updated": "2026-11-17 11:30",
        "dof_source": "Diario Oficial de la Federación (DOF / Banxico)",
        "protection_days": 90,
        "projected_months": 3.0,
    },
    "gp_config": {
        "Material": 0.20,
        "MT Service": 0.40,
        "Inst. Specialized": 0.25,
        "Inst. Conduit": 0.25,
        "Inst. SCS": 0.50,
        "Travel Expenses": 0.30,
        "general_discount": 0.0,
        "mt_service_rate_usd": 45.0,
        "mt_cloud_rate_usd": 60.0,
    },
    "leasing": {
        "enabled": False,
        "term_months": 36,
        "factor": 0.031,
        "factors_by_term": {"36": 0.031, "48": 0.025, "60": 0.021},
        "buyout_usd": 1.0,
    },
    "travel_table": {
        "include_in_summary": False,
        "personas": 0,
        "dias": 0,
        "avion": 0.0,
        "comidas": 0.0,
        "hotel": 0.0,
        "taxis": 0.0,
        "otros": 0.0,
        "rows": [],
    },
    "sections": [
        {
            "section_id": "1",
            "title": "Equipamiento e Infraestructura Tecnológica",
        }
    ],
    "items": [],
    "annexes": {
        "excel_notes": {
            "delivery_time": "Por definir",
            "technical_assumptions": (
                "Favor de revisar y validar infraestructura y requerimientos (energía/UPS, red, cableado y licencias). "
                "Solo se suministrará lo descrito en la cotización; lo no especificado queda fuera de alcance y se cotiza aparte. "
                "Entrega y existencia sujetas a disponibilidad de fabricante y logística."
            ),
            "payment_terms_1": "Por definir",
            "payment_terms_2": "",
            "payment_terms_3": "",
        },
        "word_details": {
            "section_title": "ANTECEDENTES Y ALCANCE DE LA PROPUESTA",
            "subtitle": "Propuesta técnica y económica de infraestructura tecnológica",
            "antecedentes": "",
            "alcance_tecnico": "",
            "entregables": "",
        },
        "commercial_terms": DEFAULT_COMMERCIAL_TERMS_ES,
        "pptx_details": {
            "cover_title": "PROPUESTA TÉCNICA Y ECONÓMICA",
            "cover_subtitle": "Arquitectura, equipamiento y servicios profesionales MTnet",
            "cover_client_date": "",
            "summary_headline": "",
            "pillar_1_title": "",
            "pillar_1_desc": "",
            "pillar_2_title": "",
            "pillar_2_desc": "",
            "current_situation": [],
            "proposed_solution": [],
            "steps": [],
            "include_experience_slides": True,
        },
    },
}


def fetch_dof_rate() -> Dict[str, Any]:
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    ctx = ssl.create_default_context()

    dof_urls = [
        "https://www.banxico.org.mx/tipcamb/tipCamMIAction.do",
        "https://sidof.segob.gob.mx/",
        "https://www.dof.gob.mx/indicadores.php",
    ]
    for url in dof_urls:
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"},
            )
            with urllib.request.urlopen(req, timeout=4, context=ctx) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
                matches = re.findall(r"(?:DOLAR|FIX|DOF|pesos)[^0-9]{1,80}((?:1[6-9]|2[0-5])\.[0-9]{4})", html, re.IGNORECASE)
                if matches:
                    rate = round(float(matches[0]), 4)
                    return {
                        "rate": rate,
                        "updated_at": now_str,
                        "source": f"Diario Oficial de la Federación ({url.split('/')[2]})",
                        "live": True,
                        "is_official_dof": True,
                    }
        except Exception:
            pass

    api_urls = [
        "https://open.er-api.com/v6/latest/USD",
        "https://api.exchangerate-api.com/v4/latest/USD",
    ]
    for url in api_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=4, context=ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                mxn = data.get("rates", {}).get("MXN")
                if mxn and 14.0 <= float(mxn) <= 30.0:
                    return {
                        "rate": round(float(mxn), 4),
                        "updated_at": now_str,
                        "source": "Referencia de Mercado USD/MXN (No oficial DOF)",
                        "live": True,
                        "is_official_dof": False,
                    }
        except Exception:
            pass

    return {
        "rate": 18.54,
        "updated_at": now_str,
        "source": "Referencia Base Local (SCJ2926-A01)",
        "live": False,
        "is_official_dof": False,
    }


def excel_round(val: float, digits: int = 2) -> float:
    factor = 10 ** digits
    return math.floor(val * factor + 0.5) / factor if val >= 0 else math.ceil(val * factor - 0.5) / factor


def _evaluate_travel_row(row: Dict[str, Any]) -> float:
    unit = float(row.get("unit_cost", 0.0) or 0.0)
    personas = float(row.get("personas", 1.0) or 1.0)
    dias = float(row.get("dias", 1.0) or 1.0)
    mode = row.get("formula_mode", "per_person_day")
    if mode == "per_person_day":
        return unit * personas * dias
    elif mode == "per_day":
        return unit * dias
    elif mode == "per_person":
        return unit * personas
    else:
        return unit


def _finite_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"Valor numérico inválido (no finito): {val}")
    return f


def compute_leasing_summary(subtotal_sale: float, raw_leasing: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Calcula la renta mensual y parámetros de arrendamiento puro con opción de adquisición a $1 USD."""
    cfg = raw_leasing if isinstance(raw_leasing, dict) else {}
    enabled = bool(cfg.get("enabled", False))
    try:
        raw_term = int(round(_finite_float(cfg.get("term_months", 36), 36.0)))
    except Exception:
        raw_term = 36
    term_months = raw_term if raw_term in (36, 48, 60) else 36
    term_years = term_months // 12

    raw_fbt = cfg.get("factors_by_term") if isinstance(cfg.get("factors_by_term"), dict) else {}
    factors_by_term: Dict[str, float] = {}
    for k, default_f in DEFAULT_LEASING_FACTORS_BY_TERM.items():
        try:
            f_val = _finite_float(raw_fbt.get(k, default_f), default_f)
            factors_by_term[k] = round(max(0.0, f_val), 6)
        except Exception:
            factors_by_term[k] = default_f

    default_for_term = factors_by_term.get(str(term_months), DEFAULT_LEASING_FACTORS_BY_TERM[str(term_months)])
    try:
        factor = _finite_float(cfg.get("factor", default_for_term), default_for_term)
        factor = round(max(0.0, factor), 6)
    except Exception:
        factor = default_for_term

    try:
        buyout_usd = round(max(0.0, _finite_float(cfg.get("buyout_usd", 1.0), 1.0)), 2)
    except Exception:
        buyout_usd = 1.0

    monthly_rent = round(subtotal_sale * factor, 2) if enabled else 0.0
    monthly_rent_with_iva = round(monthly_rent * 1.16, 2) if enabled else 0.0
    total_lease_payments = round(monthly_rent * term_months, 2) if enabled else 0.0

    return {
        "enabled": enabled,
        "term_months": term_months,
        "term_years": term_years,
        "factor": factor,
        "factors_by_term": factors_by_term,
        "buyout_usd": buyout_usd,
        "monthly_rent": monthly_rent,
        "monthly_rent_with_iva": monthly_rent_with_iva,
        "total_lease_payments": total_lease_payments,
    }


def build_leasing_justification_content(
    leasing: Optional[Dict[str, Any]],
    currency: str = "USD",
    is_en: bool = False,
) -> Dict[str, Any]:
    """Construye los textos ejecutivos y comparativa OPEX vs CAPEX para arrendamiento puro con opción a $1 USD."""
    ls = leasing if isinstance(leasing, dict) else {}
    term_months = int(ls.get("term_months") or 36)
    term_years = int(ls.get("term_years") or (term_months // 12))
    factor = float(ls.get("factor") or 0.031)
    buyout_usd = float(ls.get("buyout_usd") or 1.0)
    monthly_rent = float(ls.get("monthly_rent") or 0.0)
    monthly_iva = float(ls.get("monthly_rent_with_iva") or round(monthly_rent * 1.16, 2))
    curr = str(currency or "USD").upper()
    rent_txt = f"${monthly_rent:,.2f} {curr}"
    rent_iva_txt = f"${monthly_iva:,.2f} {curr}"
    buyout_txt = f"${buyout_usd:,.2f} USD"

    if is_en:
        return {
            "title": "Operating Lease Advantages (OPEX vs. CAPEX)",
            "subtitle": (
                f"{term_months}-month ({term_years}-year) Pure Operating Lease · "
                f"Factor {factor:.4f} · Est. Monthly Rent: {rent_txt} + VAT · {buyout_txt} Buyout Option"
            ),
            "summary_paragraph": (
                f"This proposal incorporates a {term_months}-month ({term_years}-year) Pure Operating Lease scheme "
                f"(factor {factor:.4f}, estimated monthly payment of {rent_txt} plus VAT) with a {buyout_txt} end-of-term purchase option. "
                f"Unlike direct physical acquisition (CAPEX), which ties up upfront working capital and restricts tax deduction to multi-year fixed-asset depreciation, "
                f"an operating lease is accounted for as an operational service expense (OPEX), enabling 100% tax deductibility of monthly payments while preserving liquidity and credit lines."
            ),
            "comparison_rows": [
                ["Tax Deductibility", "100% tax-deductible monthly as an operating service expense (OPEX).", "Deferred deduction via multi-year fixed-asset depreciation (CAPEX)."],
                ["Cash Flow & Liquidity", f"Zero upfront capital depletion; predictable monthly rent of {rent_txt} + VAT.", "Immediate 100% capital outlay or short purchase milestones."],
                ["Balance & Credit Lines", "Off-balance-sheet service structure preserving bank credit lines.", "Impacts balance-sheet fixed assets, debt ratios, and cash reserves."],
                [f"End of Term ({term_months}m)", f"Transfer of ownership option for {buyout_txt} or technology refresh.", "Full upfront ownership exposed to hardware obsolescence."],
            ],
            "bullets": [
                {"title": "100% OPEX Tax Deductibility", "desc": "Monthly lease invoices qualify as an operating service expense (100% deductible vs. slow fixed-asset depreciation)."},
                {"title": "Capital Preservation", "desc": f"Avoid upfront CAPEX outflow; invest {rent_txt}/month + VAT over {term_months} months ({term_years} years)."},
                {"title": "Preserves Credit Capacity", "desc": "Keeps corporate bank credit lines untouched while maintaining predictable IT operating budgets."},
                {"title": f"{buyout_txt} Final Buyout", "desc": f"At the end of month {term_months}, acquire full equipment ownership for {buyout_txt} or upgrade to next-gen gear."},
            ],
            "terms_bullet": (
                f"Operating Lease Option ({term_months} months / factor {factor:.4f}): Estimated monthly payment of {rent_txt} + 16% VAT "
                f"({rent_iva_txt} incl. VAT) with a {buyout_txt} buyout option at term end, subject to lease agreement execution and credit approval."
            ),
        }

    return {
        "title": "Ventajas del Arrendamiento Puro (OPEX vs. Compra Física CAPEX)",
        "subtitle": (
            f"Esquema a {term_months} meses ({term_years} años) · Factor {factor:.4f} · "
            f"Renta mensual est.: {rent_txt} + IVA · Opción a compra {buyout_txt}"
        ),
        "summary_paragraph": (
            f"La presente propuesta contempla la modalidad de Arrendamiento Puro a {term_months} meses ({term_years} años) "
            f"con factor {factor:.4f} (renta mensual estimada de {rent_txt} más IVA) y opción de adquisición en propiedad al término por {buyout_txt}. "
            f"A diferencia de la compra física tradicional (CAPEX), que exige desembolso inmediato de capital y limita el beneficio fiscal a la depreciación gradual del activo fijo, "
            f"el arrendamiento puro se maneja como servicio / gasto operativo (OPEX), permitiendo deducir al 100% las rentas mensuales contra ISR, proteger el flujo de efectivo y conservar intactas las líneas de crédito."
        ),
        "comparison_rows": [
            ["Deducibilidad Fiscal", "100% deducible mensualmente al tratarse como servicio / gasto operativo (OPEX).", "Deducción diferida mediante depreciación contable/fiscal plurianual de activo fijo (CAPEX)."],
            ["Flujo de Efectivo", f"Sin descapitalización inicial; renta mensual fija de {rent_txt} + IVA.", "Desembolso del 100% del capital al inicio o en hitos cortos de compra."],
            ["Balance y Crédito", "No consume líneas de crédito bancarias ni inmoviliza capital de trabajo.", "Impacta liquidez inmediata, endeudamiento y carga de activos fijos."],
            [f"Término ({term_months} meses)", f"Adquisición definitiva de todo el equipamiento por {buyout_txt} o renovación tecnológica.", "Propiedad desde el inicio sujeta a obsolescencia tecnológica del activo."],
        ],
        "bullets": [
            {"title": "01 · 100% Deducible (OPEX)", "desc": "Cada renta mensual se registra como servicio operativo 100% deducible, frente a la depreciación lenta de una compra física."},
            {"title": "02 · Protege tu Flujo", "desc": f"Evita descapitalización inicial con mensualidad fija de {rent_txt} + IVA a {term_months} meses ({term_years} años)."},
            {"title": "03 · Líneas Libres", "desc": "No compromete líneas de crédito bancarias y facilita la aprobación presupuestal como gasto operativo."},
            {"title": f"04 · Adquisición a {buyout_txt}", "desc": f"Al concluir los {term_months} meses puedes quedarte con los equipos por {buyout_txt} o renovar plataforma."},
        ],
        "terms_bullet": (
            f"Modalidad Arrendamiento Puro ({term_months} meses · factor {factor:.4f}): Renta mensual estimada de {rent_txt} + 16% IVA "
            f"({rent_iva_txt} con IVA) y opción de adquisición al término por {buyout_txt}, sujeta a formalización de contrato y aprobación financiera."
        ),
    }


def calculate_proposal(payload: Dict[str, Any]) -> Dict[str, Any]:
    meta = payload.get("metadata", {})
    currency = meta.get("currency", "USD").upper()
    if currency not in ("USD", "MXN"):
        currency = "USD"

    validity_days = int(_finite_float(meta.get("validity_days", 10), 10.0) or 10)
    credit_days = int(_finite_float(meta.get("credit_days", 30), 30.0) or 30)

    cc = payload.get("currency_control", {})
    dof_rate = _finite_float(cc.get("dof_rate", 18.54), 18.54) or 18.54

    if cc.get("projected_months") is not None:
        projected_months = _finite_float(cc.get("projected_months", 3.0), 3.0)
        protection_days = int(round(projected_months * 30))
    elif cc.get("protection_days") is not None:
        protection_days = int(_finite_float(cc.get("protection_days", 90), 90.0))
        projected_months = round(protection_days / 30.0, 4)
    else:
        projected_months = 3.0
        protection_days = 90

    tc_dlls_mxn = dof_rate * math.pow(1.01115, projected_months)
    tc_mxn_dlls = dof_rate * math.pow(0.991, projected_months)

    gp_cfg = payload.get("gp_config", {})
    gp_map = {
        "Material": _finite_float(gp_cfg.get("Material", DEFAULT_GP_BY_CATEGORY["Material"]), DEFAULT_GP_BY_CATEGORY["Material"]),
        "MT Service": _finite_float(gp_cfg.get("MT Service", DEFAULT_GP_BY_CATEGORY["MT Service"]), DEFAULT_GP_BY_CATEGORY["MT Service"]),
        "Inst. Specialized": _finite_float(gp_cfg.get("Inst. Specialized", DEFAULT_GP_BY_CATEGORY["Inst. Specialized"]), DEFAULT_GP_BY_CATEGORY["Inst. Specialized"]),
        "Inst. Conduit": _finite_float(gp_cfg.get("Inst. Conduit", DEFAULT_GP_BY_CATEGORY["Inst. Conduit"]), DEFAULT_GP_BY_CATEGORY["Inst. Conduit"]),
        "Inst. SCS": _finite_float(gp_cfg.get("Inst. SCS", DEFAULT_GP_BY_CATEGORY["Inst. SCS"]), DEFAULT_GP_BY_CATEGORY["Inst. SCS"]),
        "Travel Expenses": _finite_float(gp_cfg.get("Travel Expenses", DEFAULT_GP_BY_CATEGORY["Travel Expenses"]), DEFAULT_GP_BY_CATEGORY["Travel Expenses"]),
        "Additional Expenses": _finite_float(gp_cfg.get("Additional Expenses", DEFAULT_GP_BY_CATEGORY["Additional Expenses"]), DEFAULT_GP_BY_CATEGORY["Additional Expenses"]),
    }
    disc = _finite_float(gp_cfg.get("general_discount", 0.0), 0.0)
    manual_cat_costs = payload.get("manual_category_costs", {}) or {}

    # Procesar Tabla Dinámica de Viáticos y Gastos Adicionales (S5:T14)
    trav = payload.get("travel_table", {})
    trav_rows = trav.get("rows", [])
    include_travel_in_summary = bool(trav.get("include_in_summary", False))

    total_viaticos_mxn = 0.0
    extra_category_costs_prop_curr: Dict[str, float] = {k: 0.0 for k in DEFAULT_GP_BY_CATEGORY.keys()}
    extra_sale_from_travel_and_extras = 0.0
    calculated_travel_rows: List[Dict[str, Any]] = []

    if trav_rows:
        for r in trav_rows:
            row_total_orig = _evaluate_travel_row(r)
            r_curr = str(r.get("currency", "MXN")).upper()
            c_type = r.get("cost_type", "Travel Expenses")
            if c_type not in gp_map:
                c_type = "Travel Expenses"

            # Equivalente en MXN para la celda T14
            row_mxn = row_total_orig if r_curr == "MXN" else (row_total_orig * tc_dlls_mxn)
            total_viaticos_mxn += row_mxn

            # Equivalente en la moneda de la propuesta (USD o MXN)
            if currency == "USD":
                row_prop_cost = row_total_orig if r_curr == "USD" else (row_total_orig / tc_mxn_dlls if tc_mxn_dlls else 0.0)
            else:
                row_prop_cost = (row_total_orig * tc_dlls_mxn) if r_curr == "USD" else row_total_orig

            c_gp = gp_map.get(c_type, 0.30)
            denom = max(0.01, 1.0 - c_gp)
            row_prop_sale = excel_round((1.0 - disc) * row_prop_cost / denom, 2)

            if include_travel_in_summary:
                extra_category_costs_prop_curr[c_type] = extra_category_costs_prop_curr.get(c_type, 0.0) + row_prop_cost
                extra_sale_from_travel_and_extras = round(extra_sale_from_travel_and_extras + row_prop_sale, 2)

            calculated_travel_rows.append({
                **r,
                "row_total_orig": round(row_total_orig, 2),
                "row_total_mxn": round(row_mxn, 2),
                "row_prop_cost": round(row_prop_cost, 2),
                "row_prop_sale": round(row_prop_sale, 2),
            })
    else:
        avion = _finite_float(trav.get("avion", 0.0), 0.0)
        comidas = _finite_float(trav.get("comidas", 0.0), 0.0)
        personas = max(0.0, _finite_float(trav.get("personas", 0.0), 0.0))
        hotel = _finite_float(trav.get("hotel", 0.0), 0.0)
        taxis = _finite_float(trav.get("taxis", 0.0), 0.0)
        otros = _finite_float(trav.get("otros", 0.0), 0.0)
        dias_viaticos = _finite_float(trav.get("dias", 0.0), 0.0)
        total_viaticos_mxn = ((comidas + hotel) * personas + taxis + otros) * dias_viaticos + (avion * personas)

    # Cálculo por partida
    raw_items = list(payload.get("items", []))
    calculated_items: List[Dict[str, Any]] = []
    category_costs: Dict[str, float] = {k: 0.0 for k in DEFAULT_GP_BY_CATEGORY.keys()}

    section_counters: Dict[int, int] = {}
    section_subtotals: Dict[int, float] = {}

    for idx, item in enumerate(raw_items):
        sec = int(item.get("section", 1) or 1)
        section_counters[sec] = section_counters.get(sec, 0) + 1
        code = item.get("code") or f"{sec}.{section_counters[sec]}"

        qty = _finite_float(item.get("qty", 0), 0.0)
        cost_type = item.get("cost_type", "Material")
        if cost_type not in gp_map:
            cost_type = "Material"

        # Soporte de sumatoria de sub-costos (como P30 = 30262.44 + 3092.27)
        sub_costs_mxn = item.get("sub_costs_mxn") or []
        sub_costs_usd = item.get("sub_costs_usd") or []
        explicit_mxn = _finite_float(item.get("base_cost_mxn", 0.0), 0.0)
        if len(sub_costs_mxn) > 1 or (len(sub_costs_mxn) == 1 and explicit_mxn == 0.0):
            base_mxn = sum(_finite_float(sc.get("amount", 0.0), 0.0) for sc in sub_costs_mxn)
            mxn_parts = [f"{_finite_float(sc.get('amount', 0.0), 0.0):.2f}" for sc in sub_costs_mxn if _finite_float(sc.get("amount", 0.0), 0.0) != 0]
            base_cost_mxn_formula = ("=" + "+".join(mxn_parts)) if len(mxn_parts) > 1 else None
        else:
            base_mxn = explicit_mxn
            base_cost_mxn_formula = item.get("base_cost_mxn_formula")

        explicit_usd = _finite_float(item.get("base_cost_usd", 0.0), 0.0)
        if len(sub_costs_usd) > 1 or (len(sub_costs_usd) == 1 and explicit_usd == 0.0):
            base_usd = sum(_finite_float(sc.get("amount", 0.0), 0.0) for sc in sub_costs_usd)
            usd_parts = [f"{_finite_float(sc.get('amount', 0.0), 0.0):.2f}" for sc in sub_costs_usd if _finite_float(sc.get("amount", 0.0), 0.0) != 0]
            base_cost_usd_formula = ("=" + "+".join(usd_parts)) if len(usd_parts) > 1 else None
        else:
            base_usd = explicit_usd
            base_cost_usd_formula = item.get("base_cost_usd_formula")

        gp_var = _finite_float(item.get("gp_var", 0.0), 0.0)
        cost_var = _finite_float(item.get("cost_var", 0.0), 0.0)

        unit_cost_usd = (base_usd + (base_mxn / tc_mxn_dlls if tc_mxn_dlls else 0.0)) * (1.0 + cost_var)
        unit_cost_mxn = (base_usd * tc_dlls_mxn + base_mxn) * (1.0 + cost_var)
        if currency == "USD":
            unit_cost = unit_cost_usd
        else:
            unit_cost = unit_cost_mxn

        total_cost = round(unit_cost * qty, 2)
        base_total_cost_usd = round(base_usd * (1.0 + cost_var) * qty, 2)
        base_total_cost_mxn = round(base_mxn * (1.0 + cost_var) * qty, 2)
        total_cost_usd = round(unit_cost_usd * qty, 2)
        total_cost_mxn = round(unit_cost_mxn * qty, 2)
        cat_gp = gp_map.get(cost_type, 0.20)
        denom = 1.0 - cat_gp - gp_var
        if denom <= 0.0001:
            denom = 0.01
        unit_price = excel_round((1.0 - disc) * unit_cost / denom, 2)
        amount = round(qty * unit_price, 2)
        real_gp = ((amount - (unit_cost * qty)) / amount) if amount > 0 else 0.0

        category_costs[cost_type] = category_costs.get(cost_type, 0.0) + (unit_cost * qty)
        section_subtotals[sec] = round(section_subtotals.get(sec, 0.0) + amount, 2)

        calculated_items.append({
            **item,
            "index": 1,
            "section": sec,
            "code": code,
            "qty": qty,
            "cost_type": cost_type,
            "base_cost_usd": round(base_usd, 2),
            "base_cost_mxn": round(base_mxn, 2),
            "base_total_cost_usd": base_total_cost_usd,
            "base_total_cost_mxn": base_total_cost_mxn,
            "base_cost_mxn_formula": base_cost_mxn_formula,
            "base_cost_usd_formula": base_cost_usd_formula,
            "gp_var": gp_var,
            "cost_var": cost_var,
            "category_gp": cat_gp,
            "unit_cost": unit_cost,
            "total_unit_cost_usd": round(unit_cost_usd, 2),
            "total_unit_cost_mxn": round(unit_cost_mxn, 2),
            "total_cost": total_cost,
            "total_cost_usd": total_cost_usd,
            "total_cost_mxn": total_cost_mxn,
            "unit_price": unit_price,
            "amount": amount,
            "real_gp": real_gp,
        })

    # Si include_travel_in_summary está activo, sumar los costos de viáticos/extras a las categorías superiores (K2:K7)
    # sin inflar artificialmente la venta de las partidas, para que un mayor costo reduzca la Utilidad y el GP Global.
    for k in category_costs:
        category_costs[k] += extra_category_costs_prop_curr.get(k, 0.0)

    # Sumar cualquier monto manual capturado directamente en el Resumen Financiero derecho (K2:K7)
    # Como es un costo directo absorbido en el proyecto, incrementa Costo Total (K8), disminuye Utilidad (K10) y baja GP (K11).
    for k in category_costs:
        m_val = float(manual_cat_costs.get(k, 0.0) or 0.0)
        if m_val > 0:
            category_costs[k] += m_val

    sum_cost = sum(category_costs.values())
    subtotal_sale = round(sum(section_subtotals.values()), 2)
    profit = subtotal_sale - sum_cost
    global_gp = (profit / subtotal_sale) if subtotal_sale > 0 else 0.0
    iva = round(subtotal_sale * 0.16, 2)
    total_with_iva = round(subtotal_sale + iva, 2)
    leasing_summary = compute_leasing_summary(subtotal_sale, payload.get("leasing"))

    today = datetime.date.today()
    expires = today + datetime.timedelta(days=validity_days)

    return {
        "metadata": {
            **meta,
            "currency": currency,
            "validity_days": validity_days,
            "credit_days": credit_days,
            "created_date": today.strftime("%Y-%m-%d"),
            "expires_date": expires.strftime("%Y-%m-%d"),
        },
        "currency_control": {
            "dof_rate": round(dof_rate, 4),
            "dof_updated": cc.get("dof_updated", datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
            "dof_source": cc.get("dof_source", "DOF / Banxico"),
            "protection_days": protection_days,
            "projected_months": projected_months,
            "tc_dlls_mxn": round(tc_dlls_mxn, 6),
            "tc_mxn_dlls": round(tc_mxn_dlls, 6),
            "pct_increase_dlls_mxn": round((math.pow(1.01115, projected_months) - 1.0) * 100, 2),
            "pct_protection_mxn_dlls": round(((1.0 / math.pow(0.991, projected_months)) - 1.0) * 100, 2),
        },
        "gp_config": {
            **gp_map,
            "general_discount": disc,
            "mt_service_rate_usd": float(gp_cfg.get("mt_service_rate_usd", 45.0)),
            "mt_cloud_rate_usd": float(gp_cfg.get("mt_cloud_rate_usd", 60.0)),
        },
        "travel_table": {
            **trav,
            "include_in_summary": include_travel_in_summary,
            "rows": calculated_travel_rows,
            "total_viaticos_mxn": round(total_viaticos_mxn, 2),
            "extra_sale_prop_curr": round(extra_sale_from_travel_and_extras, 2),
        },
        "summary": {
            "category_costs": {k: round(v, 2) for k, v in category_costs.items()},
            "total_cost": round(sum_cost, 2),
            "subtotal_sale": subtotal_sale,
            "profit": round(profit, 2),
            "global_gp": round(global_gp, 4),
            "iva": iva,
            "total_with_iva": total_with_iva,
            "section_subtotals": section_subtotals,
        },
        "leasing": leasing_summary,
        "items": calculated_items,
        "annexes": payload.get("annexes", DEFAULT_PROPOSAL_DATA["annexes"]),
    }
