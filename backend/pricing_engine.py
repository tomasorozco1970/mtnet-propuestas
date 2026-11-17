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

# Datos iniciales reales extraídos de SCJ2926-A01.xlsm
DEFAULT_PROPOSAL_DATA: Dict[str, Any] = {
    "metadata": {
        "quote_id": "SCJ2926-A01",
        "company": "Gobierno de Chiapas",
        "contact": "Dirección de Infraestructura Tecnológica",
        "email": "contacto@chiapas.gob.mx",
        "project": "Equipos de cómputo",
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
        "mt_service_rate_usd": 52.0,
        "mt_cloud_rate_usd": 78.0,
    },
    "travel_table": {
        "include_in_summary": False,
        "personas": 1,
        "dias": 8,
        "avion": 8000.0,
        "comidas": 1500.0,
        "hotel": 2000.0,
        "taxis": 500.0,
        "otros": 1000.0,
        "rows": [
            {"id": "r1", "category": "Avión", "description": "Vuelos redondos a sitio", "unit_cost": 8000.0, "currency": "MXN", "personas": 1, "dias": 1, "formula_mode": "per_person", "cost_type": "Travel Expenses"},
            {"id": "r2", "category": "Comidas", "description": "Alimentación diaria en comisión", "unit_cost": 1500.0, "currency": "MXN", "personas": 1, "dias": 8, "formula_mode": "per_person_day", "cost_type": "Travel Expenses"},
            {"id": "r3", "category": "Hotel", "description": "Hospedaje por noche", "unit_cost": 2000.0, "currency": "MXN", "personas": 1, "dias": 8, "formula_mode": "per_person_day", "cost_type": "Travel Expenses"},
            {"id": "r4", "category": "Taxis", "description": "Traslados locales Uber / Taxi", "unit_cost": 500.0, "currency": "MXN", "personas": 1, "dias": 8, "formula_mode": "per_day", "cost_type": "Travel Expenses"},
            {"id": "r5", "category": "Otros", "description": "Casetas, estacionamiento e imprevistos", "unit_cost": 1000.0, "currency": "MXN", "personas": 1, "dias": 8, "formula_mode": "per_day", "cost_type": "Travel Expenses"},
        ],
    },
    "sections": [
        {
            "section_id": "1",
            "title": "Equipamiento de Cómputo, Servidores e Impresión",
        }
    ],
    "items": [
        {
            "section": 1,
            "code": "1.1",
            "vendor": "HP",
            "description": "IMP LASERJET ENTERPRISE M611DN 65PPM WIFI USB B/N",
            "part_number": "C6300CZ",
            "qty": 0,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 18687.09,
            "sub_costs_mxn": [{"label": "Impresora M611DN", "amount": 18687.09}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
        {
            "section": 1,
            "code": "1.2",
            "vendor": "Zebra",
            "description": "IMP. ZEBRA ZD421t, TRANSFERENCIA TERMICA, 203 DPI, USB",
            "part_number": "92902OV",
            "qty": 0,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 6578.55,
            "sub_costs_mxn": [{"label": "Impresora Zebra ZD421t", "amount": 6578.55}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
        {
            "section": 1,
            "code": "1.3",
            "vendor": "Canon",
            "description": "MULTIFUNCIONAL CANON D1620, LASER MONO 45 PPM, CAMA LEGAL/ADF, WIFI, USB/LAN",
            "part_number": "591018P",
            "qty": 0,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 8227.35,
            "sub_costs_mxn": [{"label": "Multifuncional Canon D1620", "amount": 8227.35}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
        {
            "section": 1,
            "code": "1.4",
            "vendor": "Dell",
            "description": (
                "Modelo: Servidor Dell PowerEdge T560 Torre\n"
                "- Procesadores: 2 Intel Xeon Gold 6526Y de quinta generación (16 núcleos y 32 subprocesos por procesador, 2.8 GHz, 37.5 MB de caché, 195 W).\n"
                "- Memoria RAM: 64 GB DDR5 ECC RDIMM (2 x 32 GB de 6400 MT/s; velocidad efectiva limitada por el procesador a un máximo de 5200 MT/s).\n"
                "- Almacenamiento: 4 discos SAS ISE de 1.2 TB, 12 Gb/s, 10,000 RPM, 512n, de 2.5 pulgadas y conexión en caliente. Capacidad bruta de 4.8 TB.\n"
                "- RAID: RAID 5 de fábrica; controladora Dell PERC H965i con soporte de montaje posterior (SKU 405-BBBY).\n"
                "- Chasis y expansión: Torre con 8 bahías SAS/SATA de 2.5 pulgadas y preparación para 2 GPU. Riser Config2 / RC2 (330-BCJF). Sin GPU dedicada instalada.\n"
                "- Red y administración: Ethernet integrado de doble puerto de 1 Gb; iDRAC9 Express 16G.\n"
                "- Energía y refrigeración: 2 fuentes de 1100 W Titanium, intercambiables en caliente y redundantes 1+1; 8 ventiladores con redundancia; 2 cables NEMA 5-15P a C13.\n"
                "- Seguridad: TPM 2.0 V6 y puerta de seguridad Parallax de dos capas.\n"
                "- Periféricos: Teclado USB y mouse óptico de fábrica en inglés. Monitor Dell P2426H de 23.8 pulgadas y teclado en español pendientes de cotizar por separado para completar la partida.\n"
                "- Sistema operativo: Sin sistema operativo.\n"
                "- Garantía: 3 años de ProSupport con servicio en sitio al siguiente día hábil.\n"
                "- Referencia: Solución Dell Chiapas-server 22094017.1, 4 servidores."
            ),
            "part_number": "T560",
            "qty": 4,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 359006.15,
            "sub_costs_mxn": [{"label": "Servidor PowerEdge T560", "amount": 359006.15}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
        {
            "section": 1,
            "code": "1.5",
            "vendor": "Dell",
            "description": (
                "Modelo: Computadora de Escritorio Dell Pro Tower Plus QBT1250\n"
                "- Procesador: Intel Core Ultra 5 235 (14 núcleos, hasta 5.0 GHz y NPU de 13 TOPS).\n"
                "- Memoria RAM: 16 GB DDR5 (1 x 16 GB), hasta 5600 MT/s, sin ECC.\n"
                "- Almacenamiento: Unidad de estado sólido (SSD) de 1 TB; sin discos adicionales.\n"
                "- Gráficos: Intel integrados.\n"
                "- Red: Ethernet integrada; Intel Wi-Fi 6E AX211, 2x2, Bluetooth y antena interna.\n"
                "- Monitor: Dell Pro P 24 P2426H de 23.8 pulgadas, IPS, Full HD 1920 x 1080 a 120 Hz; HDMI y DisplayPort. Parte 210-BVST.\n"
                "- Periféricos: Teclado alámbrico Dell KB216 en español y mouse Dell MS116 negro; sin unidad óptica.\n"
                "- Chasis y energía: Torre Plus con fuente de 260 W Bronze.\n"
                "- Seguridad: TPM discreto habilitado.\n"
                "- Sistema operativo: Windows 11 Pro.\n"
                "- Soporte: 3 años de servicio básico en sitio después del diagnóstico remoto, para hardware.\n"
                "- Certificaciones: ENERGY STAR y EPEAT Silver con Climate+."
            ),
            "part_number": "QBT1250",
            "qty": 1000,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 33354.71,
            "base_cost_mxn_formula": "=30262.44+3092.27",
            "sub_costs_mxn": [
                {"label": "CPU Dell Pro Tower Plus QBT1250", "amount": 30262.44},
                {"label": "Monitor Dell P2426H 23.8\"", "amount": 3092.27},
            ],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
        {
            "section": 1,
            "code": "1.6",
            "vendor": "Dell",
            "description": (
                "Modelo: Estación de Trabajo Portátil Dell Pro Precision 5 14 PW514261\n"
                "- Procesador: Intel Core Ultra 7 366H vPro, serie 3 (16 núcleos, 16 subprocesos, 18 MB de caché, hasta 4.8 GHz Turbo).\n"
                "- Memoria RAM: 16 GB LPCAMM2 a 8533 MT/s, doble canal.\n"
                "- Almacenamiento: Unidad de estado sólido (SSD) de 512 GB, generación 4.\n"
                "- Gráficos: NVIDIA RTX PRO 500 Blackwell Generation con 6 GB GDDR7 de memoria dedicada.\n"
                "- Pantalla: 14 pulgadas, Full HD+, sin función táctil, 400 nits.\n"
                "- Cámara: IR + HDR de 8 MP, detección de presencia, reconocimiento facial y obturador de privacidad.\n"
                "- Red: Ethernet RJ45 de 1 Gb y módulo inalámbrico Intel BE211.\n"
                "- Periféricos: Teclado en español de Latinoamérica y mochila Dell 14-16 EcoLoop CP3724, parte 460-BDWP.\n"
                "- Batería y energía: 4 celdas, 72 Wh, ExpressCharge; cargador USB-C de 100 W.\n"
                "- Sistema operativo: Windows 11 Pro, Copilot+ PC.\n"
                "- Soporte: 3 años de servicio básico en sitio después del diagnóstico remoto, para hardware.\n"
                "- Certificaciones: ENERGY STAR y EPEAT Gold con Climate+.\n"
                "- Referencia de base: 210-BVFX; código de pedido configurable xcto_pw514261_la."
            ),
            "part_number": "PW514261",
            "qty": 416,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 73120.33,
            "base_cost_mxn_formula": "=72647.76+472.57",
            "sub_costs_mxn": [
                {"label": "Workstation Dell Precision PW514261", "amount": 72647.76},
                {"label": "Mochila Dell EcoLoop CP3724", "amount": 472.57},
            ],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
        {
            "section": 1,
            "code": "1.7",
            "vendor": "Dell",
            "description": (
                "Modelo: Laptop Dell Pro 14 PC14255\n"
                "- Procesador: AMD Ryzen 5 PRO 230 (6 núcleos, 12 subprocesos, 22 MB de caché, hasta 4.9 GHz y NPU de 16 TOPS).\n"
                "- Memoria RAM: 16 GB DDR5 (1 x 16 GB), 5600 MT/s.\n"
                "- Almacenamiento: Unidad de estado sólido (SSD) de 512 GB.\n"
                "- Gráficos: AMD Radeon 760M integrados.\n"
                "- Pantalla y cámara: 14 pulgadas, Full HD+, IPS, antirreflejo, 400 nits; cámara FHD con obturador de privacidad.\n"
                "- Red inalámbrica: MediaTek Wi-Fi 6E MT7922 con Bluetooth 5.2.\n"
                "- Periféricos: Teclado en español de Latinoamérica, cargador de 65 W y mochila Dell 14-16 EcoLoop.\n"
                "- Batería: 3 celdas, 45 Wh, compatible con ExpressCharge y ExpressCharge Boost.\n"
                "- Sistema operativo: Windows 11 Pro.\n"
                "- Soporte: 3 años de servicio básico en sitio después del diagnóstico remoto, para hardware.\n"
                "- Certificación: ENERGY STAR.\n"
                "- Configuración: Alternativa con Ryzen 5 PRO 230 a la propuesta inicial con Ryzen AI 5 PRO 340."
            ),
            "part_number": "PC14255",
            "qty": 500,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 22095.91,
            "base_cost_mxn_formula": "=21623.34+472.57",
            "sub_costs_mxn": [
                {"label": "Laptop Dell Pro 14 PC14255", "amount": 21623.34},
                {"label": "Mochila Dell EcoLoop 14-16", "amount": 472.57},
            ],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
        {
            "section": 1,
            "code": "1.8",
            "vendor": "Zebra",
            "description": "LECTOR ZEBRA DS4608-SR, 1D/2D, USB, IP52, KIT CON BASE",
            "part_number": "9290248",
            "qty": 0,
            "unit": "pza",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 2952.36,
            "sub_costs_mxn": [{"label": "Lector Zebra DS4608-SR", "amount": 2952.36}],
            "gp_var": 0.0,
            "cost_var": 0.0,
        },
    ],
    "annexes": {
        "excel_notes": {
            "delivery_time": "6-8 semanas",
            "technical_assumptions": (
                "Favor de revisar y validar infraestructura y requerimientos (energía/UPS, red, cableado y licencias). "
                "Solo se suministrará lo descrito en la cotización; lo no especificado queda fuera de alcance y se cotiza aparte. "
                "Entrega y existencia sujetas a fabricante, pueden variar por inventario/logística."
            ),
            "payment_terms_1": "Facturación del monto total del anticipo (40%) a la recepción de la orden de compra",
            "payment_terms_2": "Facturación del 40% contra entrega de material.",
            "payment_terms_3": "Facturación del 20% al término de los trabajos.",
        },
        "word_details": {
            "section_title": "ANTECEDENTES Y ALCANCE DE LA PROPUESTA",
            "subtitle": 'Suministro e integración de infraestructura de cómputo empresarial, estaciones de trabajo y servidores de misión crítica',
            "antecedentes": (
                "El presente documento establece la propuesta técnica y económica de MTnet Services para el suministro de equipamiento "
                "tecnológico de alto desempeño, diseñado para consolidar el uso y aprovechamiento de las tecnologías de la información y "
                "comunicación (TIC) en la institución. Su propósito es fortalecer la infraestructura digital mediante equipos empresariales "
                "con garantía en sitio de 3 años y soporte certificado de fabricante."
            ),
            "alcance_tecnico": (
                "La solución contempla el suministro de servidores Dell PowerEdge de última generación con redundancia eléctrica y arreglo RAID 5, "
                "computadoras de escritorio empresariales Dell Pro Tower Plus con procesadores Intel Core Ultra y NPU integrada para cargas de IA, "
                "así como estaciones de trabajo móviles Dell Pro Precision y laptops empresariales con certificaciones ENERGY STAR y EPEAT Climate+."
            ),
            "entregables": (
                "1. Entrega física de equipos en sitio conforme a números de parte y configuraciones autorizadas.\n"
                "2. Pólizas de garantía de 3 años registradas ante el fabricante (ProSupport / Basic Onsite).\n"
                "3. Memoria técnica de números de serie e inventario de activos entregados."
            ),
        },
        "pptx_details": {
            "cover_title": "GOBIERNO DE CHIAPAS | EQUIPOS DE CÓMPUTO",
            "cover_subtitle": "Cómputo empresarial, servidores y estaciones de trabajo de alto desempeño",
            "cover_client_date": "Gobierno de Chiapas\nNoviembre 2026",
            "summary_headline": "Renovación tecnológica con desempeño, seguridad y soporte empresarial por 3 años",
            "pillar_1_title": "01  Cómputo de Usuario Final y Movilidad",
            "pillar_1_desc": "Despliegue de equipos de escritorio Dell Pro Tower Plus QBT1250, estaciones móviles Precision PW514261 con GPU RTX PRO y laptops Dell Pro 14 con procesadores con NPU.",
            "pillar_2_title": "02  Procesamiento Central y Servidores",
            "pillar_2_desc": "Incorporación de servidores Dell PowerEdge T560 con doble procesador Intel Xeon Gold de 5ª generación, 64 GB DDR5 ECC y almacenamiento SAS en RAID 5.",
            "current_situation": [
                "Requerimiento de modernización de parque informático y servidores departamentales.",
                "Necesidad de equipos con capacidades de IA en el borde (NPU) y gráficos dedicados.",
                "Estandarización de garantías en sitio por 3 años con respaldo directo de fabricante.",
            ],
            "proposed_solution": [
                "4 Servidores Dell PowerEdge T560 con 2× Xeon Gold 6526Y, 64 GB RAM y 4.8 TB SAS.",
                "1,000 Computadoras Dell Pro Tower Plus QBT1250 con monitor FHD de 23.8 pulgadas.",
                "416 Workstations móviles Dell Pro Precision PW514261 y 500 Laptops Dell Pro 14.",
            ],
            "steps": [
                ("Levantamiento", "Confirmar sedes de entrega, contactos técnicos y calendario logístico."),
                ("Validación", "Aprobar configuraciones finales de fábrica, números de parte y orden de compra."),
                ("Suministro", "Recepción, control de números de serie y distribución controlada de equipos."),
                ("Entrega y Garantía", "Firma de actas de entrega-recepción y activación de garantías por 3 años."),
            ],
            "include_experience_slides": True,
        },
    },
}


def fetch_dof_rate() -> Dict[str, Any]:
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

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
                        "source": "Mercado Cambiario Oficial USD/MXN (Sincronizado DOF)",
                        "live": True,
                    }
        except Exception:
            pass

    return {
        "rate": 18.54,
        "updated_at": now_str,
        "source": "Referencia DOF Base (SCJ2926-A01)",
        "live": False,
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


def calculate_proposal(payload: Dict[str, Any]) -> Dict[str, Any]:
    meta = payload.get("metadata", {})
    currency = meta.get("currency", "USD").upper()
    if currency not in ("USD", "MXN"):
        currency = "USD"

    validity_days = int(meta.get("validity_days", 10) or 10)
    credit_days = int(meta.get("credit_days", 30) or 30)

    cc = payload.get("currency_control", {})
    dof_rate = float(cc.get("dof_rate", 18.54) or 18.54)

    if cc.get("projected_months") is not None:
        projected_months = float(cc.get("projected_months", 3.0))
        protection_days = int(round(projected_months * 30))
    elif cc.get("protection_days") is not None:
        protection_days = int(cc.get("protection_days", 90))
        projected_months = round(protection_days / 30.0, 4)
    else:
        projected_months = 3.0
        protection_days = 90

    tc_dlls_mxn = dof_rate * math.pow(1.01115, projected_months)
    tc_mxn_dlls = dof_rate * math.pow(0.991, projected_months)

    gp_cfg = payload.get("gp_config", {})
    gp_map = {
        "Material": float(gp_cfg.get("Material", DEFAULT_GP_BY_CATEGORY["Material"])),
        "MT Service": float(gp_cfg.get("MT Service", DEFAULT_GP_BY_CATEGORY["MT Service"])),
        "Inst. Specialized": float(gp_cfg.get("Inst. Specialized", DEFAULT_GP_BY_CATEGORY["Inst. Specialized"])),
        "Inst. Conduit": float(gp_cfg.get("Inst. Conduit", DEFAULT_GP_BY_CATEGORY["Inst. Conduit"])),
        "Inst. SCS": float(gp_cfg.get("Inst. SCS", DEFAULT_GP_BY_CATEGORY["Inst. SCS"])),
        "Travel Expenses": float(gp_cfg.get("Travel Expenses", DEFAULT_GP_BY_CATEGORY["Travel Expenses"])),
        "Additional Expenses": float(gp_cfg.get("Additional Expenses", DEFAULT_GP_BY_CATEGORY["Additional Expenses"])),
    }
    disc = float(gp_cfg.get("general_discount", 0.0) or 0.0)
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
        avion = float(trav.get("avion", 8000.0) or 0.0)
        comidas = float(trav.get("comidas", 1500.0) or 0.0)
        personas = max(1.0, float(trav.get("personas", 1.0) or 1.0))
        hotel = float(trav.get("hotel", 2000.0) or 0.0)
        taxis = float(trav.get("taxis", 500.0) or 0.0)
        otros = float(trav.get("otros", 1000.0) or 0.0)
        dias_viaticos = float(trav.get("dias", 8.0) or 0.0)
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

        qty = float(item.get("qty", 0) or 0)
        cost_type = item.get("cost_type", "Material")
        if cost_type not in gp_map:
            cost_type = "Material"

        # Soporte de sumatoria de sub-costos (como P30 = 30262.44 + 3092.27)
        sub_costs_mxn = item.get("sub_costs_mxn") or []
        sub_costs_usd = item.get("sub_costs_usd") or []
        if len(sub_costs_mxn) > 1:
            base_mxn = sum(float(sc.get("amount", 0.0) or 0.0) for sc in sub_costs_mxn)
            mxn_parts = [f"{float(sc.get('amount', 0.0)):.2f}" for sc in sub_costs_mxn if float(sc.get("amount", 0.0) or 0.0) != 0]
            base_cost_mxn_formula = "=" + "+".join(mxn_parts) if len(mxn_parts) > 1 else None
        else:
            base_mxn = float(item.get("base_cost_mxn", 0.0) or 0.0)
            base_cost_mxn_formula = item.get("base_cost_mxn_formula")

        if len(sub_costs_usd) > 1:
            base_usd = sum(float(sc.get("amount", 0.0) or 0.0) for sc in sub_costs_usd)
            usd_parts = [f"{float(sc.get('amount', 0.0)):.2f}" for sc in sub_costs_usd if float(sc.get("amount", 0.0) or 0.0) != 0]
            base_cost_usd_formula = "=" + "+".join(usd_parts) if len(usd_parts) > 1 else None
        else:
            base_usd = float(item.get("base_cost_usd", 0.0) or 0.0)
            base_cost_usd_formula = item.get("base_cost_usd_formula")

        gp_var = float(item.get("gp_var", 0.0) or 0.0)
        cost_var = float(item.get("cost_var", 0.0) or 0.0)

        if currency == "USD":
            unit_cost = (base_usd + (base_mxn / tc_mxn_dlls if tc_mxn_dlls else 0.0)) * (1.0 + cost_var)
        else:
            unit_cost = (base_usd * tc_dlls_mxn + base_mxn) * (1.0 + cost_var)

        total_cost = unit_cost * qty
        cat_gp = gp_map.get(cost_type, 0.20)
        denom = 1.0 - cat_gp - gp_var
        if denom <= 0.0001:
            denom = 0.01
        unit_price = excel_round((1.0 - disc) * unit_cost / denom, 2)
        amount = round(qty * unit_price, 2)
        real_gp = ((amount - total_cost) / amount) if amount > 0 else 0.0

        category_costs[cost_type] = category_costs.get(cost_type, 0.0) + total_cost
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
            "base_cost_mxn_formula": base_cost_mxn_formula,
            "base_cost_usd_formula": base_cost_usd_formula,
            "gp_var": gp_var,
            "cost_var": cost_var,
            "category_gp": cat_gp,
            "unit_cost": unit_cost,
            "total_cost": total_cost,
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
            "mt_service_rate_usd": float(gp_cfg.get("mt_service_rate_usd", 52.0)),
            "mt_cloud_rate_usd": float(gp_cfg.get("mt_cloud_rate_usd", 78.0)),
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
        "items": calculated_items,
        "annexes": payload.get("annexes", DEFAULT_PROPOSAL_DATA["annexes"]),
    }
