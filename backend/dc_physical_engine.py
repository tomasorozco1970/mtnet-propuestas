"""
Motor Backend para MTNet Datacenter (Infraestructura Física) — dc_physical_engine.py
Portado desde MTNET DC (server.js / geminiService.js / vectorStore.js):
- Prueba de conexión Gemini (/api/test-gemini)
- Pipeline agéntico con contexto normativo RAG (TIA-942-C, BICSI 002-2024, ASHRAE TC 9.9, NOM-001-SEDE, NFPA 70/180)
- Generador de render 3D isométrico Nano Banana (/api/nanobanana-render)
"""

from __future__ import annotations

import base64
import json
import math
import re
from typing import Any, Dict, List, Optional

import requests

from ai_diagrams import generate_image, get_api_key, image_models, normalize_image, text_model

STANDARDS_CHUNKS: List[Dict[str, str]] = [
    {
        "id": "tia-clearances-spatial",
        "category": "standards_spatial",
        "source": "ANSI/TIA-942-C",
        "section": "Espaciamiento Arquitectónico y Pasillos",
        "title": "Reglas de Espacio en Sala Blanca TIA-942-C",
        "content": (
            "Pasillo frío mínimo recomendado: 1200 mm (1.20m). Pasillo caliente mínimo: 1000 mm (1.00m). "
            "Despeje frontal/posterior de racks: 1000-1200 mm. Puerta de acceso mínimo 1000x2100 mm para paso de gabinetes y UPS. "
            "Separación física obligatoria entre charolas de datos y fuerza eléctrica: mínimo 300 mm (30 cm) contra EMI."
        ),
    },
    {
        "id": "bicsi-002-rules",
        "category": "standards_cabling",
        "source": "ANSI/BICSI 002-2024",
        "section": "Mejores Prácticas de Infraestructura Física",
        "title": "Reglas de Canalización y Puesta a Tierra BICSI 002",
        "content": (
            "Factor de llenado inicial máximo en charolas de cableado: 40% (máximo absoluto 50%). "
            "Malla de puesta a tierra referenciada a señal (SRG): retícula de 0.6m x 0.6m / 1.2m x 1.2m bajo piso falso o barra perimetral en losa directa."
        ),
    },
    {
        "id": "ashrae-tc99-thermal",
        "category": "standards_thermal",
        "source": "ASHRAE TC 9.9 (2021)",
        "section": "Límites Térmicos Clase A1",
        "title": "Envolvente Térmica Recomendada ASHRAE TC 9.9",
        "content": (
            "Temperatura de inyección recomendada Clase A1: 18°C a 27°C (óptimo 22°C-24°C). Humedad relativa: 20% a 80% (punto de rocío máx 17°C). "
            "Contención de pasillo frío (Cold Aisle Containment) con Delta T ~20°F para evitar recirculación y mejorar eficiencia en unidades InRow DX."
        ),
    },
    {
        "id": "nom-001-sede-elec",
        "category": "standards_electrical",
        "source": "NOM-001-SEDE-2012 Art. 645",
        "section": "Equipos de Procesamiento de Datos",
        "title": "Requisitos Eléctricos Oficiales en México",
        "content": (
            "Interruptores y alimentadores de cargas continuas (servidores/UPS) dimensionados al 125% de la carga continua. "
            "Neutro sobredimensionado al 173%-200% ante armónicos de 3er orden. Sistema de puesta a tierra dedicado < 5 Ohms."
        ),
    },
    {
        "id": "nfpa-70-180",
        "category": "standards_safety_thermal",
        "source": "NFPA 70 / NFPA 75 / NFPA 180",
        "section": "Potencia Crítica y Seguridad Térmica",
        "title": "Requisitos de Continuidad, Protección y Termografía",
        "content": (
            "NFPA 70 Art. 645 y 700/702 para circuitos críticos, respaldo de baterías/generador y protección Arc Flash. "
            "Inspección termográfica preventiva en tableros y PDU, protección contra descargas atmosféricas y envolvente resistente al fuego."
        ),
    },
]


def _search_rag_chunks(query: str, top_k: int = 3) -> List[Dict[str, str]]:
    try:
        from vector_store import vector_search
        hits = vector_search("dc_physical", query, top_k=top_k, baseline_chunks=STANDARDS_CHUNKS)
        if hits:
            return hits
    except Exception:
        pass
    tokens = [t for t in re.split(r"[^a-z0-9áéíóúñ]+", query.lower()) if len(t) > 2]
    scored = []
    for ch in STANDARDS_CHUNKS:
        haystack = f"{ch['title']} {ch['section']} {ch['content']} {ch['source']}".lower()
        score = sum(1 for tok in tokens if tok in haystack)
        scored.append((score, ch))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def test_gemini_connection(api_key: Optional[str], model: Optional[str] = None) -> Dict[str, Any]:
    key = (api_key or "").strip() or get_api_key()
    mdl = (model or "").strip() or text_model() or "gemini-2.0-flash"
    if not key:
        return {"success": False, "message": "No se proporcionó API Key de Gemini."}

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={key}"
    try:
        resp = requests.post(
            url,
            json={"contents": [{"parts": [{"text": "Responde únicamente: 'MTNet Gemini API OK'"}]}]},
            timeout=20,
        )
        if not resp.ok:
            err = resp.json().get("error", {}) if resp.headers.get("content-type", "").startswith("application/json") else {}
            msg = err.get("message") or f"HTTP {resp.status_code}"
            return {"success": False, "message": f"Error de autenticación con Gemini: {msg}"}
        data = resp.json()
        reply = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "OK")
        return {"success": True, "model": mdl, "message": f"Conexión exitosa con {mdl}. Respuesta: {reply.strip()}"}
    except Exception as exc:
        return {"success": False, "message": f"Error de red al conectar con Google Gemini: {str(exc)}"}


def run_dc_agent_pipeline(state: Dict[str, Any], api_key: Optional[str] = None, model: Optional[str] = None) -> Dict[str, Any]:
    key = (api_key or "").strip() or get_api_key()
    mdl = (model or "").strip() or text_model() or "gemini-2.0-flash"
    if not key:
        raise ValueError("No se configuró Gemini API Key.")

    room = state.get("room") or {}
    loc = state.get("location") or {}
    racks = state.get("racks") or {}
    it_load = state.get("itLoad") or {}
    elec = state.get("electrical") or {}
    cool = state.get("cooling") or {}

    arch_rag = _search_rag_chunks(f"sala blanca pasillo frio dimensiones TIA-942-C {room.get('widthM', 6)} {room.get('lengthM', 8)}", 3)
    hvac_rag = _search_rag_chunks(f"enfriamiento InRow ASHRAE TC 9.9 sensible contencion {cool.get('brandPreference', '')}", 3)
    elec_rag = _search_rag_chunks(f"UPS {elec.get('upsRedundancy', '2N')} NOM-001-SEDE potencia {elec.get('brandPreference', '')}", 3)
    cpi_rag = _search_rag_chunks(f"charola escalerilla separacion BICSI 002 gabinetes {racks.get('brandPreference', '')}", 3)

    def _fmt(docs: List[Dict[str, str]]) -> str:
        return "\n".join(f"[{d['source']} - {d['section']}]: {d['content']}" for d in docs)

    rack_count = max(1, int(racks.get("count") or 8))
    target_kw = float(it_load.get("targetKw") or 40.0)
    width_m = float(room.get("widthM") or 6.0)
    length_m = float(room.get("lengthM") or 8.0)

    system_prompt = (
        "Eres el Consorcio Agéntico Especializado de MTNet para Diseño y Cotización de Infraestructura Física "
        "de Centros de Datos (ANSI/TIA-942-C, BICSI 002-2024, ASHRAE TC 9.9, NOM-001-SEDE). "
        "Responde ESTRICTAMENTE en JSON válido con las llaves: arch, hvac, elec, cpi, chief "
        "(cada especialista con status APPROVED|WARNING|REJECTED, verdict, details, standardsCited; "
        "hvac incluye recommendedUnits, unitCapacityKw, sensibleTotalKw, recommendedModel; "
        "elec incluye selectedUpsModel, upsCapacityKw, unitsQty; "
        "chief incluye finalVerdict, summary, keyRisks, bomPreApproval)."
    )

    user_prompt = f"""Analiza el siguiente proyecto de Centro de Datos para MTNet:
- Ubicación: {loc.get('country', 'México')} - {loc.get('region', '')} (Altitud: {loc.get('altitude', 0)} msnm, Temp máx: {loc.get('tempSummerMax', 35)}°C)
- Sala Blanca: {width_m}m ancho x {length_m}m largo ({width_m * length_m:.1f} m²), Altura libre: {room.get('heightM', 3.2)}m
- Piso: {'Piso Falso (Raised Floor)' if room.get('raisedFloor') else 'Sin Piso Falso (Slab / Losa directa)'}
- Racks: {rack_count} gabinetes, Carga TI objetivo: {target_kw} kW ({target_kw / rack_count:.1f} kW/rack), Marca: {racks.get('brandPreference', 'Schneider Electric')}
- Topología Eléctrica UPS: {elec.get('upsRedundancy', '2N')} ({elec.get('upsCapacityKw') or 'Automático'} kW), Marca: {elec.get('brandPreference', 'Schneider Electric')}
- Climatización: {cool.get('strategy', 'InRow')}, Redundancia {cool.get('redundancy', 'N+1')}, Contención {cool.get('containmentType', 'Cold Aisle')}, Marca: {cool.get('brandPreference', 'Schneider Electric')}

CONTEXTO NORMATIVO RAG:
[ARQUITECTURA]: {_fmt(arch_rag)}
[CLIMATIZACIÓN]: {_fmt(hvac_rag)}
[ENERGÍA]: {_fmt(elec_rag)}
[CANALIZACIÓN]: {_fmt(cpi_rag)}"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={key}"
    resp = requests.post(
        url,
        json={
            "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048, "responseMimeType": "application/json"},
        },
        timeout=45,
    )
    if not resp.ok:
        err = resp.json().get("error", {}) if resp.headers.get("content-type", "").startswith("application/json") else {}
        raise RuntimeError(err.get("message") or f"Gemini API HTTP Error {resp.status_code}")

    raw_text = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "{}")
    cleaned = raw_text.replace("```json", "").replace("```", "").strip()
    evaluation = json.loads(cleaned)
    return {
        "ragContext": {"arch": arch_rag, "hvac": hvac_rag, "elec": elec_rag, "cpi": cpi_rag},
        "evaluation": evaluation,
    }


def run_nanobanana_render(state: Dict[str, Any], api_key: Optional[str] = None) -> Dict[str, Any]:
    key = (api_key or "").strip() or get_api_key()
    racks = state.get("racks") or {}
    elec = state.get("electrical") or {}
    room = state.get("room") or {}

    brand_pref = str(racks.get("brandPreference") or "Schneider Electric")
    brand_name = "Schneider Electric NetShelter SX (AR3100)"
    if "vertiv" in brand_pref.lower():
        brand_name = "Vertiv VR Rack (VR3100) & Liebert InRow"
    elif "cpi" in brand_pref.lower():
        brand_name = "CPI Chatsworth ZetaFrame"

    rack_count = int(racks.get("count") or 8)
    ups_kw = elec.get("upsCapacityKw") or 40
    room_l = room.get("lengthM") or 8.0
    room_w = room.get("widthM") or 6.0

    redundancy = str(elec.get("upsRedundancy") or "2N").upper()
    is_2n = redundancy == "2N"
    ups_layout = elec.get("upsLayout") or "perimeter"
    floor_pdu_type = elec.get("floorPduType") or "none"
    include_main_panel = elec.get("includeMainPanel", True) is not False
    is_ups_inrow = ups_layout == "inrow"
    is_pdu_inrow = floor_pdu_type == "inrow"
    confine_inrow = elec.get("confineInRowPower", True) is not False
    has_aligned = confine_inrow and (is_ups_inrow or is_pdu_inrow)

    row1 = math.ceil(rack_count / 2)
    row2 = rack_count - row1
    blanking = " with sealed blanking containment panels closing the row hermetically" if row1 != row2 else ""
    rack_desc = f"2 opposing rows ({row1} racks in row 1, {row2} racks in row 2, total {rack_count} racks{blanking})"

    if is_2n:
        ups_desc = (
            f"- Critical Power 2N: Two isolated In-Row modular double-conversion UPS cabinets (UPS A and UPS B, {ups_kw}kW each) "
            "aligned directly at the right end of Row 1 and Row 2 inside the extended cold aisle containment, both facing inward face-to-face toward the cold aisle."
            if is_ups_inrow
            else f"- Critical Power 2N: Two isolated double-conversion UPS cabinets (UPS A and UPS B, {ups_kw}kW each) positioned along the perimeter wall outside the cold aisle containment."
        )
    else:
        ups_desc = (
            f"- Critical Power ({redundancy}): One single modular In-Row double-conversion UPS cabinet ({ups_kw}kW) aligned at the end of the upper server row inside the extended cold aisle containment facing inward toward the cold aisle."
            if is_ups_inrow
            else f"- Critical Power ({redundancy}): One single modular double-conversion UPS cabinet ({ups_kw}kW) along the perimeter wall outside the cold aisle containment."
        )

    pdu_desc = ""
    if floor_pdu_type != "none":
        if is_2n:
            pdu_desc = (
                f"- Power Distribution (2N): Two independent Floor PDU / RPP cabinets (84 poles each) "
                f"{'aligned in-row inside the extended cold aisle containment facing inward toward the cold aisle' if is_pdu_inrow else 'mounted on the perimeter wall outside the containment corridor'}."
            )
        else:
            pdu_desc = (
                f"- Power Distribution ({redundancy}): One Floor PDU / RPP cabinet "
                f"{'aligned in-row inside the extended cold aisle containment facing the aisle' if is_pdu_inrow else 'mounted on the perimeter wall outside the containment'}."
            )

    main_panel_desc = (
        "- Main Switchboard: Wall-mounted AC Electrical Distribution Panelboard (0.60m W x 0.25m D x 0.85m H, mounted 1.05m above floor) with metallic NEMA-1 steel enclosure."
        if include_main_panel
        else "- Power Feed: Directly fed from external building switchboard."
    )
    containment_scope = (
        "extending continuously from the InRow cooling units past the server racks to cover the last aligned in-row UPS/PDU cabinet"
        if has_aligned
        else "covering strictly the InRow cooling units and server racks"
    )

    prompt = (
        f"Photorealistic 3D isometric cutaway architectural visualization of a modern mission-critical enterprise Data Center room ({room_l}m x {room_w}m), "
        "30-degree isometric axonometric perspective, perfectly centered composition, fully in-frame, 8k resolution, raytraced reflections, Octane render style.\n"
        "EQUIPMENT SPECIFICATIONS:\n"
        f"- Racks: {rack_desc}, 42U high, 600mm x 1200mm, [{brand_name}] in deep matte black finish RAL 9005 with microperforated front mesh doors facing inward into the cold aisle.\n"
        f"- Thermal Containment: Cold Aisle Containment System (1.2m width) {containment_scope}, with transparent polycarbonate ceiling panels and bi-parting sliding glass end doors.\n"
        "- InRow Cooling: Two InRow DX cooling units positioned in-line with the racks with glowing digital display showing 21.8°C.\n"
        f"{main_panel_desc}\n{ups_desc}\n"
        f"{pdu_desc + chr(10) if pdu_desc else ''}"
        "- Raised Floor: 600x600mm anti-static ESD light gray tiles with perforated airflow tiles in the cold aisle.\n"
        "- Overhead Infrastructure: Electro-galvanized steel wire-mesh cable basket trays suspended above the server rows.\n"
        "- Lighting: 5000K cool-white linear ceiling LED fixtures, clean corporate MTNet engineering aesthetics."
    )

    generated_url = None
    gen_status = "prompt_ready"
    used_model = None

    if key:
        try:
            raw_img, used_model = generate_image(prompt, [])
            if raw_img:
                png_bytes = normalize_image(raw_img)
                b64 = base64.b64encode(png_bytes).decode("ascii")
                generated_url = f"data:image/png;base64,{b64}"
                gen_status = "ai_generated"
        except Exception:
            pass

    return {
        "success": True,
        "status": gen_status,
        "prompt": prompt,
        "imageUrl": generated_url,
        "modelUsed": used_model,
        "brandName": brand_name,
    }
