"""
Generador de Diagramas y Renders Visuales de Arquitectura de Infraestructura MTnet (diagrams.py)
Genera diagramas visuales de alta resolución (1800 x 1050 px) en tres estilos específicos:

1. 'conceptual': 📊 Diagrama Conceptual Ejecutivo (Cuadritos limpios y sencillos sin saturación técnica,
   diseñado para Directores y C-Level que no son de TI).
2. 'hyperrealistic': 🖼️ Render Hiperrealista Fotorrealista (Hardware Físico Real de Fábrica Dell con biseles 3D
   cromados facetados, logos metálicos, jaulas de puertos, monitores fotográficos, franjas pastel y leyenda de conexiones).
3. 'technical': 📐 Diagrama Técnico de Ingeniería (Blueprint detallado L2/L3, buses PCIe Gen 5, LACP y memoria
   para ingenieros de sistemas y redes).
"""

from __future__ import annotations
import base64
import io
import math
import os
import re
from typing import Dict, Any, Optional, List
from PIL import Image, ImageDraw, ImageFont, ImageFilter

try:
    import requests
except ImportError:
    requests = None


def _get_font(size: int = 14, bold: bool = False, mono: bool = False) -> ImageFont.ImageFont:
    candidate_paths = []
    if mono:
        candidate_paths = [
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/SFNSMono.ttf",
            "/Library/Fonts/Courier New.ttf",
        ]
    elif bold:
        candidate_paths = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    else:
        candidate_paths = [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]

    for p in candidate_paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_hyperrealistic_prompt(payload: Dict[str, Any]) -> str:
    meta = payload.get("metadata", {})
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    prompt = (
        f"A hyperrealistic cinematic commercial photograph of an enterprise mission-critical datacenter rack hosting a "
        f"Dell PowerEdge XE7745 4U AI server for {company}. "
        f"Close-up dynamic angle showcasing brushed titanium and black aluminum 4U server chassis with honeycomb ventilation mesh, "
        f"illuminated glowing cyan and electric-blue LED status lights, four integrated NVIDIA RTX 6000 Blackwell GPU accelerator blocks, "
        f"hot-swappable NVMe E3.s drive bays, neatly dressed aqua-blue high-speed QSFP28 100GbE fiber optic trunk patch cables with precision connectors, "
        f"redundant Dell S5248F-ON core switches, dramatic ambient blue and amber LED glow reflecting off dark server enclosure, "
        f"8k resolution, photorealistic industrial design, clean corporate MTnet look."
    )
    return prompt


def _call_imagen_api(prompt: str, api_key: str) -> Optional[bytes]:
    if not requests or not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={api_key}"
    payload = {
        "instances": [{"prompt": prompt}],
        "parameters": {
            "sampleCount": 1,
            "aspectRatio": "16:9",
            "outputMimeType": "image/png"
        }
    }
    try:
        resp = requests.post(url, json=payload, timeout=25)
        if resp.status_code == 200:
            data = resp.json()
            predictions = data.get("predictions", [])
            if predictions and "bytesBase64Encoded" in predictions[0]:
                b64 = predictions[0]["bytesBase64Encoded"]
                return base64.b64decode(b64)
    except Exception:
        pass
    return None


def generate_architecture_diagram(payload: Dict[str, Any], mode: str = "conceptual") -> bytes:
    """
    Punto de entrada principal. Genera el diagrama de arquitectura según el estilo seleccionado:
    - 'conceptual': 📊 Diagrama Conceptual Ejecutivo (cuadritos sencillos de alto nivel para Directores).
    - 'hyperrealistic': 🖼️ Render Hiperrealista Fotorrealista (hardware físico real estilo oficial Dell con stencils).
    - 'technical' o 'block': 📐 Diagrama Técnico de Ingeniería (blueprint detallado L2/L3 y buses PCIe).
    """
    clean_mode = str(mode or "conceptual").lower().strip()

    if clean_mode == "hyperrealistic":
        return _render_hyperrealistic_fotorrealista_diagram(payload)
    elif clean_mode in ("technical", "block"):
        return _render_technical_block_diagram(payload)
    else:
        return _render_conceptual_executive_diagram(payload)


# =============================================================================
# GENERADORES DE COMPONENTES DE HARDWARE FOTORREALISTA EN ALTA RESOLUCIÓN (STENCILS)
# =============================================================================
def _draw_photorealistic_switch(w: int = 440, h: int = 68) -> Image.Image:
    """Genera un cutout PNG fotorrealista del Switch Dell S5248F-ON (1U) con acabado metálico real."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Chasis base negro mate electrostático
    d.rounded_rectangle([(0, 0), (w, h)], radius=4, fill=(15, 20, 32, 255), outline=(5, 8, 15, 255), width=2)
    # Gradiente metálico horizontal
    for y in range(2, h - 2):
        shade = int(22 + 10 * math.cos(y / h * math.pi))
        d.line([(20, y), (w - 20, y)], fill=(shade, shade + 2, shade + 8, 255))

    # Orejas de rack plateadas de aluminio pulido con tornillos
    for ex in [0, w - 20]:
        d.rectangle([(ex, 0), (ex + 20, h)], fill=(165, 175, 188, 255), outline=(110, 120, 135, 255))
        d.ellipse([(ex + 5, 10), (ex + 15, 20)], fill=(30, 38, 50, 255), outline=(70, 80, 95, 255))
        d.ellipse([(ex + 5, h - 20), (ex + 15, h - 10)], fill=(30, 38, 50, 255), outline=(70, 80, 95, 255))

    # 24 jaulas SFP28 (12 columnas x 2 filas) con marcos metálicos y profundidad
    for c in range(12):
        px = 30 + c * 18
        # Puerto superior
        d.rectangle([(px, 14), (px + 14, 28)], fill=(5, 8, 15, 255), outline=(90, 100, 115, 255), width=1)
        d.line([(px + 3, 21), (px + 11, 21)], fill=(200, 160, 40, 255))  # Pines dorados
        # Puerto inferior
        d.rectangle([(px, 32), (px + 14, 46)], fill=(5, 8, 15, 255), outline=(90, 100, 115, 255), width=1)
        d.line([(px + 3, 39), (px + 11, 39)], fill=(200, 160, 40, 255))
        # LEDs de enlace bicolor iluminados
        d.ellipse([(px + 3, 8), (px + 9, 13)], fill=(16, 185, 129, 255))
        d.ellipse([(px + 3, 48), (px + 9, 53)], fill=(16, 185, 129, 255))

    # 4 jaulas QSFP28 100G de alta velocidad
    for q in range(4):
        qx = 260 + q * 26
        d.rectangle([(qx, 16), (qx + 22, 44)], fill=(3, 105, 161, 255), outline=(56, 189, 248, 255), width=1)
        d.ellipse([(qx + 8, 8), (qx + 14, 14)], fill=(0, 210, 254, 255))

    # Serigrafía y marca
    f_s = _get_font(9, bold=True)
    d.text((370, 26), "S5248F-ON", font=f_s, fill=(240, 245, 255, 255))
    return im


def _draw_photorealistic_server_xe7745(w: int = 940, h: int = 76) -> Image.Image:
    """Genera el chasis 4U fotorrealista con el bisel cromado 3D de panal de abeja oficial de Dell."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Chasis titanio oscuro
    d.rounded_rectangle([(0, 0), (w, h)], radius=4, fill=(12, 16, 26, 255), outline=(5, 8, 15, 255), width=2)

    # Orejas de montaje de rack en plata metálica
    for ex in [0, w - 26]:
        d.rectangle([(ex, 0), (ex + 26, h)], fill=(160, 170, 182, 255), outline=(100, 110, 125, 255))
        for oy in [14, h - 14]:
            d.ellipse([(ex + 7, oy - 6), (ex + 19, oy + 6)], fill=(30, 40, 55, 255), outline=(70, 80, 95, 255))

    # Rejilla hexagonal panal cromada tridimensional Dell (Honeycomb Bezel)
    step = 16
    for row, y in enumerate(range(10, h - 10, 14)):
        offset = 8 if (row % 2 == 1) else 0
        for x in range(36 + offset, w - 190, step):
            # Interior oscuro
            d.polygon([(x + 4, y), (x + 8, y + 3), (x + 8, y + 8), (x + 4, y + 11), (x, y + 8), (x, y + 3)], fill=(4, 7, 14, 255))
            # Brillo cromado superior (Highlight blanco/plata)
            d.line([(x, y + 3), (x + 4, y), (x + 8, y + 3)], fill=(225, 235, 250, 255), width=1)
            # Sombra cromada inferior
            d.line([(x + 8, y + 8), (x + 4, y + 11), (x, y + 8)], fill=(85, 95, 115, 255), width=1)

    # Emblema Circular Dell Cromado en el Centro con relieve
    cx, cy = (w - 190) // 2 + 18, h // 2
    d.ellipse([(cx - 24, cy - 24), (cx + 24, cy + 24)], fill=(30, 38, 50, 255), outline=(225, 235, 250, 255), width=2)
    d.ellipse([(cx - 20, cy - 20), (cx + 20, cy + 20)], outline=(110, 120, 135, 255), width=1)
    f_dell = _get_font(12, bold=True)
    d.text((cx - 16, cy - 8), "DELL", font=f_dell, fill=(255, 255, 255, 255))

    # Pantalla LCD iDRAC10 retroiluminada a la derecha
    lcd_x1, lcd_y1, lcd_x2, lcd_y2 = w - 180, 14, w - 36, h - 14
    d.rectangle([(lcd_x1, lcd_y1), (lcd_x2, lcd_y2)], fill=(2, 132, 199, 255), outline=(56, 189, 248, 255), width=1)
    f_lcd = _get_font(9, bold=True, mono=True)
    d.text((lcd_x1 + 10, lcd_y1 + 14), "● iDRAC10 · OPTIMAL", font=f_lcd, fill=(255, 255, 255, 255))

    return im


def _draw_photorealistic_storage_powerstore(w: int = 680, h: int = 65) -> Image.Image:
    """Genera la matriz de almacenamiento con la parrilla cromada facetada tridimensional tipo PowerStore."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Chasis titanio
    d.rounded_rectangle([(0, 0), (w, h)], radius=4, fill=(15, 20, 30, 255), outline=(5, 8, 15, 255), width=2)

    # Orejas de montaje
    for ex in [0, w - 22]:
        d.rectangle([(ex, 0), (ex + 22, h)], fill=(160, 170, 185, 255), outline=(100, 110, 125, 255))
        d.ellipse([(ex + 6, 12), (ex + 16, 22)], fill=(30, 38, 50, 255))
        d.ellipse([(ex + 6, h - 22), (ex + 16, h - 12)], fill=(30, 38, 50, 255))

    # Parrilla de lazos facetados cromados entrelazados (Dell PowerStore Style)
    step = 28
    for row, y in enumerate(range(10, h - 12, 16)):
        offset = 14 if (row % 2 == 1) else 0
        for x in range(32 + offset, w - 32, step):
            d.polygon([(x + 10, y), (x + 20, y + 6), (x + 20, y + 14), (x + 10, y + 20), (x, y + 14), (x, y + 6)], fill=(8, 12, 20, 255))
            d.line([(x, y + 14), (x, y + 6), (x + 10, y), (x + 20, y + 6)], fill=(235, 245, 255, 255), width=2)
            d.line([(x + 20, y + 6), (x + 20, y + 14), (x + 10, y + 20), (x, y + 14)], fill=(100, 115, 135, 255), width=1)

    # Emblema central Dell
    cx, cy = w // 2, h // 2
    d.ellipse([(cx - 24, cy - 20), (cx + 24, cy + 20)], fill=(35, 45, 60, 255), outline=(235, 245, 255, 255), width=2)
    f_d = _get_font(11, bold=True)
    d.text((cx - 15, cy - 7), "DELL", font=f_d, fill=(255, 255, 255, 255))
    return im


def _draw_photorealistic_monitor(w: int = 110, h: int = 95, screen_color: tuple = (2, 132, 199, 255)) -> Image.Image:
    """Genera un monitor fotográfico de pantalla plana IPS con reflejos y peana metálica."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Marco negro delgado
    d.rounded_rectangle([(8, 4), (w - 8, 62)], radius=4, fill=(20, 25, 35, 255), outline=(60, 70, 85, 255), width=2)
    # Pantalla encendida
    d.rectangle([(13, 9), (w - 13, 57)], fill=screen_color)
    # Reflejo especular diagonal en la pantalla
    for y in range(9, 32):
        alpha = int(110 * (1 - (y - 9) / 23))
        d.line([(13, y), (w - 13, y)], fill=(200, 230, 255, alpha))

    # Cuello metálico
    d.rectangle([(w // 2 - 4, 62), (w // 2 + 4, 78)], fill=(160, 170, 185, 255), outline=(100, 110, 125, 255))
    # Peana metálica
    d.rounded_rectangle([(w // 2 - 28, 78), (w // 2 + 28, 86)], radius=3, fill=(180, 190, 205, 255), outline=(120, 130, 145, 255))
    return im


# =============================================================================
# ESTILO 1: DIAGRAMA CONCEPTUAL EJECUTIVO (CUADRITOS LIMPIOS PARA DIRECTORES)
# =============================================================================

def analyze_project_infrastructure(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analiza dinámicamente la cotización, partidas, número de parte y anexo técnico/alcance
    para deducir con exactitud qué servidores, switches, GPUs, almacenamiento y capas de software componen la solución.
    """
    meta = payload.get("metadata", {}) or {}
    company = str(meta.get("company") or "").strip() or "CLIENTE"
    project = str(meta.get("project") or "").strip() or "Infraestructura Tecnológica Empresarial"
    quote_id = str(meta.get("quote_id") or "SCJ2926-A01")
    scope = str(meta.get("scope") or "").strip()

    annex = payload.get("annexes", {}) or {}
    w_details = annex.get("word_details", {}) or {}
    e_notes = annex.get("excel_notes", {}) or {}
    p_details = annex.get("pptx_details", {}) or {}

    all_text = ' '.join([
        company, project, scope,
        str(meta.get("context_dictation") or ""),
        str(annex.get("diagram_description") or ""),
        str(annex.get("user_prompt") or ""),
        str(w_details.get("resumen_ejecutivo") or ""),
        str(w_details.get("bundle_narrative") or ""),
        str(w_details.get("alcance_tecnico") or ""),
        str(w_details.get("antecedentes") or ""),
        str(w_details.get("entregables") or ""),
        str(e_notes.get("technical_assumptions") or ""),
        " ".join(p_details.get("proposed_solution", []) or []),
    ])
    items = [it for it in (payload.get("items") or []) if float(it.get("qty") or 0) > 0]
    items_text = ""
    for it in items:
        chunk = ' ' + str(it.get("description", "")) + ' ' + str(it.get("part_number", "")) + ' ' + str(it.get("vendor", ""))
        all_text += chunk
        items_text += chunk

    text_upper = all_text.upper()
    items_upper = items_text.upper()

    is_ai = any(k in text_upper for k in [
        "INTELIGENCIA ARTIFICIAL", " IA ", "GPU", "NVIDIA", "RTX", "H100", "H200",
        "L40S", "MILVUS", "LLM", "RAG", "VECTORIAL", "XE7745", "XE9680", "DEEPSEEK", "LLAMA"
    ])

    # Extract actual server items from quotation first
    srv_items = [
        it for it in items
        if any(k in (str(it.get("description", "")) + " " + str(it.get("part_number", ""))).upper()
               for k in ["SERVIDOR", "POWEREDGE", "PROLIANT", "SERVER", "XE7745", "XE9680", "R760", "R670", "R750", "R470", "DL380", "DL360"])
        and "GARANTIA" not in str(it.get("description", "")).upper()
        and "INSTALACION" not in str(it.get("description", "")).upper()
    ]
    if srv_items:
        srv_qty = int(sum(float(it.get("qty", 1) or 1) for it in srv_items))
        first_srv = srv_items[0]
        srv_vendor = str(first_srv.get("vendor") or "").strip()
        srv_pn = str(first_srv.get("part_number") or "").strip()
        srv_desc = str(first_srv.get("description") or "").strip()
        if "XE7745" in (srv_pn + srv_desc).upper():
            srv_model = "Dell PowerEdge XE7745 (4U)"
        elif "XE9680" in (srv_pn + srv_desc).upper():
            srv_model = "Dell PowerEdge XE9680 (6U)"
        elif "R760" in (srv_pn + srv_desc).upper():
            srv_model = "Dell PowerEdge R760"
        elif "R670" in (srv_pn + srv_desc).upper():
            srv_model = "Dell PowerEdge R670"
        elif "R470" in (srv_pn + srv_desc).upper():
            srv_model = "Dell PowerEdge R470"
        elif "DL380" in (srv_pn + srv_desc).upper():
            srv_model = "HPE ProLiant DL380 Gen11"
        else:
            srv_model = f"{srv_vendor} {srv_pn}".strip() if srv_pn else srv_desc[:42]
    else:
        srv_vendor = "Dell" if "DELL" in text_upper or "POWEREDGE" in text_upper else ""
        if "XE7745" in text_upper:
            srv_model = "Dell PowerEdge XE7745 (4U)"
            srv_qty = 1
        elif "R760" in text_upper:
            srv_model = "Dell PowerEdge R760"
            srv_qty = 2
        elif "R670" in text_upper:
            srv_model = "Dell PowerEdge R670"
            srv_qty = 3 if any(k in text_upper for k in ["3 NODOS", "TRES", "3 SERVIDORES"]) else 2
        else:
            srv_model = "Servidor Empresarial"
            srv_qty = 1 if is_ai else 2

    # Extract switches from quotation
    sw_items = [
        it for it in items
        if any(k in (str(it.get("description", "")) + " " + str(it.get("part_number", ""))).upper()
               for k in ["SWITCH", "S5248", "S5244", "S5224", "S4148", "NEXUS", "ARUBA", "CATALYST"])
    ]
    if sw_items:
        switch_qty = int(sum(float(it.get("qty", 1) or 1) for it in sw_items))
        first_sw = sw_items[0]
        switch_brand = str(first_sw.get("vendor") or "").strip()
        sw_text = (str(first_sw.get("part_number") or "") + " " + str(first_sw.get("description") or "")).strip()
        if "S5248" in sw_text.upper():
            switch_model = "Dell S5248F-ON"
        elif "S5244" in sw_text.upper():
            switch_model = "Dell S5244F-ON"
        else:
            switch_model = str(first_sw.get("part_number") or first_sw.get("description") or "Switch ToR 25/100GbE")[:34]
    else:
        switch_qty = 2 if ("SWITCH" in text_upper or "S524" in text_upper) else 2
        switch_brand = "Dell" if "S524" in text_upper or "DELL" in text_upper else ""
        switch_model = "Dell S5248F-ON" if "S5248" in text_upper else ("Dell S5244F-ON" if "S5244" in text_upper else "Switches Core / ToR Redundantes")

    if "EPYC 9655" in text_upper or ("EPYC" in text_upper and "9655" in text_upper):
        cpu_spec = "2 × AMD EPYC 9655 (192 Cores / 384 Hilos)"
    elif "EPYC" in text_upper or "AMD" in text_upper:
        cpu_spec = "Procesadores AMD EPYC Serie 9004/9005"
    elif "6527P" in text_upper or "6730P" in text_upper:
        cpu_spec = "2 × Intel Xeon Serie 6"
    elif "XEON" in text_upper:
        cpu_spec = "2 × Procesadores Intel Xeon Escalables"
    else:
        cpu_spec = "Procesadores de Alto Desempeño Enterprise"

    if "768" in text_upper:
        ram_spec = "768 GB RAM DDR5 ECC"
    elif any(k in text_upper for k in ["1024", "1 TB", "1TB"]):
        ram_spec = "1 TB RAM DDR5 ECC"
    elif "512" in text_upper:
        ram_spec = "512 GB RAM DDR5 ECC"
    elif "256" in text_upper:
        ram_spec = "256 GB RAM DDR5 ECC"
    else:
        ram_spec = "Memoria RAM DDR5 ECC Redundante"

    if "RTX PRO 6000" in text_upper or "RTX 6000" in text_upper:
        gpu_spec = "NVIDIA RTX PRO 6000 (96 GB GDDR7 c/u)"
    elif "H200" in text_upper:
        gpu_spec = "NVIDIA H200 Tensor Core GPU"
    elif "H100" in text_upper:
        gpu_spec = "NVIDIA H100 Tensor Core GPU"
    elif "L40S" in text_upper:
        gpu_spec = "NVIDIA L40S GPU (48 GB c/u)"
    elif is_ai:
        gpu_spec = "Aceleradores GPU NVIDIA Enterprise"
    else:
        gpu_spec = None

    store_items = [
        it for it in items
        if any(k in (str(it.get("description", "")) + " " + str(it.get("part_number", ""))).upper()
               for k in ["POWERSTORE", "ME5", "MSA", "ALMACENAMIENTO", "CABINA", "STORAGE", "SAN", "NVME"])
        and "SERVIDOR" not in str(it.get("description", "")).upper()
    ]
    if "POWERSTORE" in text_upper:
        storage_title = "Dell PowerStore All-Flash NVMe"
        storage_type = "array"
        storage_qty = int(sum(float(it.get("qty", 1) or 1) for it in store_items)) if store_items else 1
    elif store_items and any(k in items_upper for k in ["SAN", "CABINA", "ME5", "MSA", "ARRAY"]):
        storage_title = str(store_items[0].get("part_number") or store_items[0].get("description") or "Cabina SAN All-Flash")[:45]
        storage_type = "array"
        storage_qty = int(sum(float(it.get("qty", 1) or 1) for it in store_items))
    elif "DIRECT-ATTACH" in text_upper or "NVME" in text_upper or is_ai:
        storage_title = "Almacenamiento NVMe Gen 5 de Alta Velocidad"
        storage_type = "nvme_direct"
        storage_qty = 1
    else:
        storage_title = "Almacenamiento Empresarial Redundante"
        storage_type = "array"
        storage_qty = 1

    if is_ai:
        layer5_mode = "ai_software"
        l5_m1_title = "Base Vectorial / Ingesta" if "MILVUS" not in text_upper else "Milvus Enterprise Vector DB"
        l5_m1_sub = "Indexación y Búsqueda Semántica"
        l5_m2_title = "Plataforma de Inferencia IA" if "NIM" not in text_upper else "NVIDIA AI Enterprise (NIM)"
        l5_m2_sub = "Modelos Privados / Pipeline RAG On-Premise"
    else:
        layer5_mode = "backup"
        if "POWERPROTECT" in text_upper:
            l5_m1_title = "PowerProtect DM5510"
            l5_m1_sub = "Gestión y Políticas de Respaldo"
            l5_m2_title = "PowerProtect DD6410"
            l5_m2_sub = "Almacenamiento Deduplicado"
        else:
            l5_m1_title = "Respaldo y Continuidad"
            l5_m1_sub = "Políticas de Protección y Recuperación"
            l5_m2_title = "Operación y Monitoreo 7×24"
            l5_m2_sub = "Garantía y Soporte en Sitio MTnet"

    return {
        "company": company,
        "project": project,
        "quote_id": quote_id,
        "scope": scope,
        "is_ai": is_ai,
        "srv_vendor": srv_vendor,
        "srv_model": srv_model,
        "srv_qty": srv_qty,
        "switch_brand": switch_brand,
        "switch_model": switch_model,
        "switch_qty": switch_qty,
        "cpu_spec": cpu_spec,
        "ram_spec": ram_spec,
        "gpu_spec": gpu_spec,
        "storage_title": storage_title,
        "storage_type": storage_type,
        "storage_qty": storage_qty,
        "layer5_mode": layer5_mode,
        "l5_m1_title": l5_m1_title,
        "l5_m1_sub": l5_m1_sub,
        "l5_m2_title": l5_m2_title,
        "l5_m2_sub": l5_m2_sub,
    }


def _render_conceptual_executive_diagram(payload: Dict[str, Any]) -> bytes:
    """
    Genera un diagrama conceptual ultra-limpio con cuadritos redondeados estilizados,
    sin tecnicismos complejos, enfocado en que un Director General o tomador de decisiones
    entienda la solución en 5 segundos.
    Adapta dinámicamente el cliente, proyecto, servidores, almacenamiento y software de la propuesta.
    """
    info = analyze_project_infrastructure(payload)
    company = info["company"]
    project = info["project"]

    W, H = 1800, 1050
    img = Image.new("RGB", (W, H), color="#F8FAFC")
    draw = ImageDraw.Draw(img)

    f_title = _get_font(22, bold=True)
    f_sub = _get_font(13, bold=False)
    f_h1 = _get_font(18, bold=True)
    f_h2 = _get_font(14, bold=True)
    f_body = _get_font(12, bold=False)
    f_bold = _get_font(12, bold=True)
    f_pill = _get_font(11, bold=True)

    draw.rectangle([(0, 0), (W, 85)], fill="#FFFFFF", outline="#E2E8F0", width=1)
    draw.rectangle([(0, 85), (W, 88)], fill="#0057FE")
    draw.text((50, 22), "MTnet ≈", font=_get_font(24, bold=True), fill="#0057FE")
    draw.text((170, 22), "DIAGRAMA CONCEPTUAL DE LA SOLUCIÓN TECNOLÓGICA", font=f_title, fill="#0F172A")
    draw.text((170, 52), f"PREPARADO PARA: {company.upper()} · {project.upper()}", font=f_sub, fill="#64748B")

    badge_w = 260
    badge_x = W - badge_w - 50
    draw.rounded_rectangle([(badge_x, 24), (badge_x + badge_w, 64)], radius=8, fill="#EFF6FF", outline="#BFDBFE", width=1)
    draw.text((badge_x + 22, 34), "VISTA EJECUTIVA GENERAL", font=f_pill, fill="#1D4ED8")

    center_x = W // 2

    # BLOQUE 1: USUARIOS
    b1_w, b1_h = 750, 115
    b1_x = center_x - b1_w // 2
    b1_y = 115
    draw.rounded_rectangle([(b1_x + 3, b1_y + 3), (b1_x + b1_w + 3, b1_y + b1_h + 3)], radius=12, fill="#E2E8F0")
    draw.rounded_rectangle([(b1_x, b1_y), (b1_x + b1_w, b1_y + b1_h)], radius=12, fill="#FFFFFF", outline="#3B82F6", width=2)
    draw.rounded_rectangle([(b1_x + 30, b1_y - 12), (b1_x + 380, b1_y + 14)], radius=10, fill="#3B82F6")
    draw.text((b1_x + 45, b1_y - 6), f"USUARIOS Y ÁREAS DE {company.upper()[:24]}", font=f_pill, fill="#FFFFFF")
    scope_line = info["scope"][:68] if info.get("scope") else f"Personal operativo, áreas técnicas y sistemas de {company[:28]}"
    draw.text((b1_x + 30, b1_y + 26), scope_line, font=f_h2, fill="#0F172A")
    if info["is_ai"]:
        draw.text((b1_x + 30, b1_y + 54), "• Acceso directo y seguro desde estaciones de trabajo a consultas e inferencia de IA.", font=f_body, fill="#475569")
        draw.text((b1_x + 30, b1_y + 76), "• Procesamiento privado en sitio con respuesta rápida basada en información institucional.", font=f_body, fill="#475569")
    else:
        draw.text((b1_x + 30, b1_y + 54), "• Acceso continuo y seguro desde la red corporativa a aplicaciones y servicios críticos.", font=f_body, fill="#475569")
        draw.text((b1_x + 30, b1_y + 76), "• Alta disponibilidad y tiempos de respuesta óptimos para la operación diaria.", font=f_body, fill="#475569")

    arr1_x = center_x
    arr1_y1 = b1_y + b1_h
    arr1_y2 = arr1_y1 + 45
    draw.line([(arr1_x, arr1_y1), (arr1_x, arr1_y2)], fill="#3B82F6", width=4)
    draw.polygon([(arr1_x - 6, arr1_y2 - 2), (arr1_x + 6, arr1_y2 - 2), (arr1_x, arr1_y2 + 8)], fill="#3B82F6")

    # BLOQUE 2: RED
    b2_w, b2_h = 750, 110
    b2_x = center_x - b2_w // 2
    b2_y = arr1_y2 + 10
    draw.rounded_rectangle([(b2_x + 3, b2_y + 3), (b2_x + b2_w + 3, b2_y + b2_h + 3)], radius=12, fill="#E2E8F0")
    draw.rounded_rectangle([(b2_x, b2_y), (b2_x + b2_w, b2_y + b2_h)], radius=12, fill="#FFFFFF", outline="#10B981", width=2)
    draw.rounded_rectangle([(b2_x + 30, b2_y - 12), (b2_x + 360, b2_y + 14)], radius=10, fill="#10B981")
    draw.text((b2_x + 45, b2_y - 6), "EQUIPOS DE RED Y CONECTIVIDAD (SWITCHES)", font=f_pill, fill="#FFFFFF")
    sw_label = f"Red interna redundante ({info['switch_qty']}× {info['switch_model']})"
    draw.text((b2_x + 30, b2_y + 24), sw_label[:72], font=f_h2, fill="#0F172A")
    draw.text((b2_x + 30, b2_y + 52), "• Interconecta a todos los usuarios con la plataforma de cómputo sin cuellos de botella.", font=f_body, fill="#475569")
    draw.text((b2_x + 30, b2_y + 74), "• Arquitectura tolerante a fallos para garantizar la continuidad del servicio.", font=f_body, fill="#475569")

    arr2_y1 = b2_y + b2_h
    arr2_y2 = arr2_y1 + 45
    draw.line([(arr1_x, arr2_y1), (arr1_x, arr2_y2)], fill="#10B981", width=4)
    draw.polygon([(arr1_x - 6, arr2_y2 - 2), (arr1_x + 6, arr2_y2 - 2), (arr1_x, arr2_y2 + 8)], fill="#10B981")

    # BLOQUE 3: CÓMPUTO / SERVIDORES (DINÁMICO)
    b3_w, b3_h = 920, 160
    b3_x = center_x - b3_w // 2
    b3_y = arr2_y2 + 10
    draw.rounded_rectangle([(b3_x + 4, b3_y + 4), (b3_x + b3_w + 4, b3_y + b3_h + 4)], radius=14, fill="#CBD5E1")
    draw.rounded_rectangle([(b3_x, b3_y), (b3_x + b3_w, b3_y + b3_h)], radius=14, fill="#FFFFFF", outline="#0057FE", width=3)
    draw.rounded_rectangle([(b3_x + 40, b3_y - 14), (b3_x + 460, b3_y + 16)], radius=12, fill="#0057FE")
    
    b3_pill_title = "SERVIDOR PRINCIPAL DE INTELIGENCIA ARTIFICIAL" if info["is_ai"] else "INFRAESTRUCTURA DE CÓMPUTO Y VIRTUALIZACIÓN"
    draw.text((b3_x + 55, b3_y - 7), b3_pill_title, font=_get_font(11, bold=True), fill="#FFFFFF")
    
    b3_title = f"Cerebro del Sistema · {info['srv_model']}" if info["is_ai"] else f"Cómputo Empresarial · {info['srv_qty']} Nodos {info['srv_model']}"
    draw.text((b3_x + 40, b3_y + 26), b3_title[:80], font=f_h1, fill="#002781")
    
    if info["is_ai"]:
        draw.text((b3_x + 40, b3_y + 60), f"• {info['gpu_spec'] or 'Aceleradores GPU'} para procesamiento y razonamiento en sitio.", font=f_bold, fill="#0F172A")
        draw.text((b3_x + 40, b3_y + 86), f"• {info['ram_spec']} para atender alta concurrencia de consultas institucionales.", font=f_body, fill="#334155")
        draw.text((b3_x + 40, b3_y + 112), "• Despliegue en sitio (Air-Gapped On-Premise): Máxima privacidad y soberanía de datos.", font=f_bold, fill="#059669")
    else:
        draw.text((b3_x + 40, b3_y + 60), f"• {info['cpu_spec']} de última generación para máxima densidad de virtualización.", font=f_bold, fill="#0F172A")
        draw.text((b3_x + 40, b3_y + 86), f"• {info['ram_spec']} con enlaces de red redundantes en alta disponibilidad.", font=f_body, fill="#334155")
        draw.text((b3_x + 40, b3_y + 112), "• Garantía de continuidad operativa en sitio con soporte ProSupport 7×24.", font=f_bold, fill="#059669")

    arr3_y1 = b3_y + b3_h
    arr3_y2 = arr3_y1 + 45
    draw.line([(arr1_x, arr3_y1), (arr1_x, arr3_y2)], fill="#0057FE", width=4)
    fork_y = arr3_y2 + 10
    draw.line([(center_x - 280, fork_y), (center_x + 280, fork_y)], fill="#0057FE", width=3)
    draw.line([(center_x, arr3_y2), (center_x, fork_y)], fill="#0057FE", width=3)

    # BLOQUE 4: ALMACENAMIENTO (DINÁMICO)
    b4_w, b4_h = 560, 185
    b4_x = center_x - b4_w - 30
    b4_y = fork_y + 20
    draw.rounded_rectangle([(b4_x + 3, b4_y + 3), (b4_x + b4_w + 3, b4_y + b4_h + 3)], radius=12, fill="#E2E8F0")
    draw.rounded_rectangle([(b4_x, b4_y), (b4_x + b4_w, b4_y + b4_h)], radius=12, fill="#FFFFFF", outline="#D97706", width=2)
    draw.rounded_rectangle([(b4_x + 25, b4_y - 12), (b4_x + 360, b4_y + 14)], radius=10, fill="#D97706")
    draw.text((b4_x + 35, b4_y - 6), "ALMACENAMIENTO EMPRESARIAL", font=f_pill, fill="#FFFFFF")
    draw.text((b4_x + 25, b4_y + 22), info["storage_title"][:48], font=f_h2, fill="#92400E")
    draw.text((b4_x + 25, b4_y + 50), "• Discos de estado sólido de alta velocidad para acceso instantáneo.", font=f_bold, fill="#0F172A")
    draw.text((b4_x + 25, b4_y + 74), "• Controladores redundantes para operación continua sin caídas.", font=f_body, fill="#475569")
    draw.text((b4_x + 25, b4_y + 98), "• Protección integral de datos con tecnología RAID empresarial.", font=f_body, fill="#475569")
    draw.text((b4_x + 25, b4_y + 122), "• Capacidad optimizada para crecimiento modular futuro.", font=f_body, fill="#475569")
    draw.text((b4_x + 25, b4_y + 148), "✓ Resguardo 100% privado y confidencial", font=f_pill, fill="#059669")

    draw.line([(center_x - 280, fork_y), (center_x - 280, b4_y)], fill="#0057FE", width=3)
    draw.polygon([(center_x - 284, b4_y - 2), (center_x - 276, b4_y - 2), (center_x - 280, b4_y + 6)], fill="#0057FE")

    # BLOQUE 5: SOFTWARE / CONTINUIDAD (DINÁMICO)
    b5_w, b5_h = 560, 185
    b5_x = center_x + 30
    b5_y = fork_y + 20
    draw.rounded_rectangle([(b5_x + 3, b5_y + 3), (b5_x + b5_w + 3, b5_y + b5_h + 3)], radius=12, fill="#E2E8F0")
    draw.rounded_rectangle([(b5_x, b5_y), (b5_x + b5_w, b5_y + b5_h)], radius=12, fill="#FFFFFF", outline="#7C3AED", width=2)
    draw.rounded_rectangle([(b5_x + 25, b5_y - 12), (b5_x + 360, b5_y + 14)], radius=10, fill="#7C3AED")
    
    b5_pill_title = "PLATAFORMA DE IA Y SOFTWARE" if info["is_ai"] else "RESPALDO Y CONTINUIDAD DE NEGOCIO"
    draw.text((b5_x + 35, b5_y - 6), b5_pill_title, font=f_pill, fill="#FFFFFF")
    draw.text((b5_x + 25, b5_y + 22), (info["l5_m1_title"] + " & " + info["l5_m2_title"])[:48], font=f_h2, fill="#6B21A8")
    draw.text((b5_x + 25, b5_y + 50), f"• {info['l5_m1_title']}: {info['l5_m1_sub']}", font=f_bold, fill="#0F172A")
    draw.text((b5_x + 25, b5_y + 74), f"• {info['l5_m2_title']}: {info['l5_m2_sub']}", font=f_body, fill="#475569")
    draw.text((b5_x + 25, b5_y + 98), "• Integración y configuración validada por especialistas certificados MTnet.", font=f_body, fill="#475569")
    draw.text((b5_x + 25, b5_y + 122), "• Soporte técnico de misión crítica con cobertura integral.", font=f_body, fill="#475569")
    draw.text((b5_x + 25, b5_y + 148), "✓ Garantía empresarial y soporte en sitio", font=f_pill, fill="#7C3AED")

    draw.line([(center_x + 280, fork_y), (center_x + 280, b5_y)], fill="#0057FE", width=3)
    draw.polygon([(center_x + 276, b5_y - 2), (center_x + 284, b5_y - 2), (center_x + 280, b5_y + 6)], fill="#0057FE")

    draw.rectangle([(0, H - 40), (W, H)], fill="#F1F5F9", outline="#E2E8F0", width=1)
    draw.text((50, H - 28), "MTnet · Solución Llave en Mano: Suministro, Instalación, Puesta en Marcha y Garantía Empresarial en Sitio 7×24", font=f_pill, fill="#64748B")

    out = io.BytesIO()
    img.save(out, format="PNG", quality=95)
    return out.getvalue()


# =============================================================================
# ESTILO 2: RENDER HIPERREALISTA FOTORREALISTA (ESTILO DELL ENTERPRISE OFICIAL)
# =============================================================================
def _render_hyperrealistic_fotorrealista_diagram(payload: Dict[str, Any]) -> bytes:
    """
    Renderiza dinámicamente el diagrama hiperrealista utilizando recortes fotográficos oficiales de hardware Dell
    (switches S5244F, servidores PowerEdge con bisel cromado 3D de panal y logo Dell en relieve, PowerStore 2U,
    appliances PowerProtect DM5510/DD6410, monitores e iconos de red corporativa).
    Adapta automáticamente los servidores, procesadores, memoria, GPUs, almacenamiento y capas de software/respaldo
    según lo especificado en la cotización y en el anexo técnico del proyecto.
    """
    info = analyze_project_infrastructure(payload)

    W, H = 1800, 1200
    img = Image.new("RGB", (W, H), color="#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_title = _get_font(18, bold=True)
    f_band_title = _get_font(16, bold=True)
    f_card_title = _get_font(13, bold=True)
    f_body = _get_font(11, bold=False)
    f_bold = _get_font(11, bold=True)
    f_micro = _get_font(9.5, bold=False)

    # Top Brand / Project Banner
    draw.rectangle([(0, 0), (W, 45)], fill="#0B2555")
    draw.text((25, 12), "MTnet", font=_get_font(18, bold=True), fill="#00D1FF")
    banner_text = f"ARQUITECTURA DE INFRAESTRUCTURA — {info['company'].upper()} | {info['project'].upper()} (FOLIO: {info['quote_id']})"
    draw.text((105, 14), banner_text[:120], font=_get_font(12, bold=True), fill="#FFFFFF")

    y_off = 45
    bands = [
        (y_off, y_off + 130, "#F5F9FD", "#E2ECF7", "Usuarios y\nAdministración", "#0F2952"),
        (y_off + 130, y_off + 295, "#EAF7F1", "#D1F0E1", "Capa de Red\n(25/100 GbE)", "#064E3B"),
        (y_off + 295, y_off + 675, "#EAF4FE", "#CFE4FA", f"Capa de Cómputo\n({info['srv_model']})", "#0B3B70"),
        (y_off + 675, y_off + 885, "#FEF8EA", "#FCEEC7", "Capa de\nAlmacenamiento\nPrimario", "#8A3B00"),
        (y_off + 885, H, "#F6F2FE", "#E7DCFB", "Capa de " + ("Software / IA" if info["is_ai"] else "Respaldo"), "#4A1D80"),
    ]

    for y1, y2, bg, border, title, col in bands:
        draw.rectangle([(0, y1), (W, y2)], fill=bg, outline=border, width=1)
        draw.line([(0, y2), (W, y2)], fill="#FFFFFF", width=2)
        draw.text((25, y1 + (y2 - y1)//2 - 16), title, font=f_band_title, fill=col, spacing=5)

    sw_s = _draw_photorealistic_switch(440, 68)
    srv_s = _draw_photorealistic_server_xe7745(640 if info["is_ai"] else 350, 72)
    store_s = _draw_photorealistic_storage_powerstore(680, 65)
    pp1_s = _draw_photorealistic_storage_powerstore(420, 56)
    pp2_s = _draw_photorealistic_storage_powerstore(420, 56)
    mon_s = _draw_photorealistic_monitor(110, 95)

    # Nube LAN limpia
    cloud_s = Image.new("RGBA", (180, 75), (0, 0, 0, 0))
    dc = ImageDraw.Draw(cloud_s)
    dc.rounded_rectangle([(12, 22), (168, 66)], radius=22, fill=(239, 246, 255, 255), outline=(59, 130, 246, 255), width=3)
    dc.ellipse([(32, 6), (92, 56)], fill=(239, 246, 255, 255), outline=(59, 130, 246, 255), width=2)
    dc.ellipse([(76, 2), (144, 58)], fill=(239, 246, 255, 255), outline=(59, 130, 246, 255), width=2)
    dc.rectangle([(24, 28), (156, 62)], fill=(239, 246, 255, 255))
    dc.text((54, 34), "LAN CORE", font=_get_font(12, bold=True), fill=(30, 58, 138, 255))

    # Layer 1
    m1_x, m1_y = 360, y_off + 15
    img.paste(mon_s, (m1_x, m1_y), mon_s)
    draw.text((m1_x - 15, m1_y + mon_s.height + 4), "Administración TI (OOB / Consola)", font=f_micro, fill="#1E293B")

    cl_x, cl_y = 700, y_off + 20
    img.paste(cloud_s, (cl_x, cl_y), cloud_s)
    draw.text((cl_x - 10, cl_y + cloud_s.height + 4), f"Red Corporativa · {info['company'][:26]}", font=f_bold, fill="#0F2952")

    m2_x, m2_y = 1040, y_off + 15
    img.paste(mon_s, (m2_x, m2_y), mon_s)
    draw.text((m2_x, m2_y + mon_s.height + 4), "Usuarios / Aplicaciones (APIs)", font=f_micro, fill="#1E293B")

    # Layer 2
    sw1_x, sw2_x = 310, 830
    sw_y = y_off + 165
    img.paste(sw_s, (sw1_x, sw_y), sw_s)
    draw.text((sw1_x + 70, sw_y + sw_s.height + 6), f"{info['switch_model']} (Switch Core 1)", font=f_bold, fill="#0F172A")

    img.paste(sw_s, (sw2_x, sw_y), sw_s)
    draw.text((sw2_x + 70, sw_y + sw_s.height + 6), f"{info['switch_model']} (Switch Core 2)", font=f_bold, fill="#0F172A")

    trunk_x1, trunk_x2 = sw1_x + sw_s.width - 20, sw2_x + 20
    trunk_cy = sw_y + sw_s.height // 2
    draw.rectangle([(trunk_x1 + 30, trunk_cy - 16), (trunk_x2 - 30, trunk_cy + 16)], fill="#EDE9FE", outline="#8B5CF6", width=2)
    draw.text(((trunk_x1 + trunk_x2)//2 - 40, trunk_cy - 12), "2 x 100 GbE", font=f_bold, fill="#6D28D9")
    draw.text(((trunk_x1 + trunk_x2)//2 - 60, trunk_cy + 4), "(ISL / VLT - Alta Disponibilidad)", font=_get_font(9), fill="#4C1D95")
    draw.line([(trunk_x1, trunk_cy), (trunk_x1 + 30, trunk_cy)], fill="#8B5CF6", width=3)
    draw.line([(trunk_x2 - 30, trunk_cy), (trunk_x2, trunk_cy)], fill="#8B5CF6", width=3)

    # Layer 3
    c3_y = y_off + 320
    if info["is_ai"]:
        card_w = 900
        card_x = (W - card_w) // 2 - 40
        card_h = 320
        draw.rounded_rectangle([(card_x + 4, c3_y + 4), (card_x + card_w + 4, c3_y + card_h + 4)], radius=12, fill="#DCE7F5")
        draw.rounded_rectangle([(card_x, c3_y), (card_x + card_w, c3_y + card_h)], radius=12, fill="#FFFFFF", outline="#BFDBFE", width=2)

        draw.rounded_rectangle([(card_x, c3_y), (card_x + card_w, c3_y + 54)], radius=12, fill="#1D4ED8")
        draw.text((card_x + card_w//2 - 140, c3_y + 8), "Nodo Principal de Cómputo e Inferencia de IA", font=f_bold, fill="#FFFFFF")
        draw.text((card_x + card_w//2 - 90, c3_y + 30), info["srv_model"], font=f_body, fill="#DBEAFE")

        bezel_x = card_x + (card_w - srv_s.width) // 2
        bezel_y = c3_y + 64
        img.paste(srv_s, (bezel_x, bezel_y), srv_s)

        bullets_left = [
            '• Procesamiento: ' + info["cpu_spec"],
            '• Memoria: ' + info["ram_spec"],
            '• Aceleración IA: ' + (info["gpu_spec"] or 'N/A'),
            '• Red: 4 x 25 GbE SFP28 LACP Bonding Redundante'
        ]
        bullets_right = [
            '• Almacenamiento OS: BOSS-N1 RAID 1 (2x M.2 NVMe)',
            '• Bus: PCIe Gen 5.0 x16 Direct-to-GPU',
            '• Gestión: iDRAC 10 Enterprise + Telemetría',
            '• Sistema Operativo: Ubuntu Server / Enterprise Linux'
        ]
        by = bezel_y + srv_s.height + 15
        for b in bullets_left:
            draw.text((card_x + 35, by), b, font=f_body, fill="#1E293B")
            by += 24
        by = bezel_y + srv_s.height + 15
        for b in bullets_right:
            draw.text((card_x + 480, by), b, font=f_body, fill="#1E293B")
            by += 24
    else:
        node_w = srv_s.width + 10
        node_xs = [285, 680, 1075]
        card_h = 320
        for idx, nx in enumerate(node_xs):
            draw.rounded_rectangle([(nx + 4, c3_y + 4), (nx + node_w + 4, c3_y + card_h + 4)], radius=10, fill="#DCE7F5")
            draw.rounded_rectangle([(nx, c3_y), (nx + node_w, c3_y + card_h)], radius=10, fill="#FFFFFF", outline="#BFDBFE", width=2)
            draw.rounded_rectangle([(nx, c3_y), (nx + node_w, c3_y + 54)], radius=10, fill="#1D4ED8")
            draw.text((nx + node_w//2 - 30, c3_y + 8), f"Nodo {idx+1}", font=f_bold, fill="#FFFFFF")
            draw.text((nx + node_w//2 - 60, c3_y + 28), info["srv_model"], font=f_body, fill="#DBEAFE")

            bezel_y = c3_y + 60
            img.paste(srv_s, (nx + 5, bezel_y), srv_s)

            specs = [
                '• ' + info["cpu_spec"],
                '• ' + info["ram_spec"],
                '• Windows Server / Enterprise OS',
                '• 2 x 25 GbE SFP28 Redundantes',
                '• BOSS-N1 (RAID 1)',
                '• iDRAC 10 Enterprise'
            ]
            by = bezel_y + srv_s.height + 12
            for b in specs:
                draw.text((nx + 18, by), b, font=f_body, fill="#334155")
                by += 22

    # Layer 4 (Storage)
    c4_y = y_off + 705
    store_x = (W - store_s.width) // 2 - 40
    pill_w = 440
    pill_x = store_x + (store_s.width - pill_w) // 2
    draw.rounded_rectangle([(pill_x, c4_y - 28), (pill_x + pill_w, c4_y + 4)], radius=16, fill="#F59E0B")
    draw.text((pill_x + 25, c4_y - 20), info["storage_title"], font=f_card_title, fill="#FFFFFF")
    img.paste(store_s, (store_x, c4_y + 10), store_s)

    # Layer 5 (Software / Backup)
    c5_y = y_off + 925
    pp_w = pp1_s.width
    pp1_x = 340
    pp2_x = 880

    draw.rounded_rectangle([(pp1_x, c5_y - 26), (pp1_x + pp_w, c5_y + 4)], radius=14, fill="#7C3AED")
    draw.text((pp1_x + 25, c5_y - 20), info["l5_m1_title"], font=f_bold, fill="#FFFFFF")

    draw.rounded_rectangle([(pp2_x, c5_y - 26), (pp2_x + pp_w, c5_y + 4)], radius=14, fill="#7C3AED")
    draw.text((pp2_x + 25, c5_y - 20), info["l5_m2_title"], font=f_bold, fill="#FFFFFF")

    if info["is_ai"]:
        draw.rounded_rectangle([(pp1_x, c5_y + 8), (pp1_x + pp_w, c5_y + 160)], radius=8, fill="#FFFFFF", outline="#DDD6FE", width=2)
        draw.rounded_rectangle([(pp2_x, c5_y + 8), (pp2_x + pp_w, c5_y + 160)], radius=8, fill="#FFFFFF", outline="#DDD6FE", width=2)

        m1_bullets = [
            '• ' + info["l5_m1_sub"],
            '• Operación On-Premise de baja latencia',
            '• Indexación y búsqueda vectorial masiva',
            '• Integración vía APIs con sistemas existentes'
        ]
        m2_bullets = [
            '• ' + info["l5_m2_sub"],
            '• Inferencia privada multi-GPU en sitio',
            '• Procesamiento documental y OCR acelerado',
            '• 100% On-Premise (Soberanía total de datos)'
        ]
        by1 = c5_y + 20
        for b in m1_bullets:
            draw.text((pp1_x + 16, by1), b, font=f_micro, fill="#334155")
            by1 += 22
        by2 = c5_y + 20
        for b in m2_bullets:
            draw.text((pp2_x + 16, by2), b, font=f_micro, fill="#334155")
            by2 += 22
        arr_y = c5_y + 80
        for dx in range(pp1_x + pp_w + 10, pp2_x - 10, 10):
            draw.line([(dx, arr_y), (dx + 5, arr_y)], fill="#7C3AED", width=3)
        draw.text(((pp1_x + pp_w + pp2_x)//2 - 40, arr_y - 18), "Pipeline RAG", font=f_micro, fill="#7C3AED")
    else:
        img.paste(pp1_s, (pp1_x, c5_y + 10), pp1_s)
        img.paste(pp2_s, (pp2_x, c5_y + 10), pp2_s)
        dm_bullets = [
            '• ' + info["l5_m1_sub"],
            '• Políticas de protección y retención',
            '• Recuperación y restauración ante desastres'
        ]
        dd_bullets = [
            '• ' + info["l5_m2_sub"],
            '• Reducción de datos e inmutabilidad Cyber Recovery',
            '• Replicación remota cifrada MFR'
        ]
        by1 = c5_y + pp1_s.height + 16
        for b in dm_bullets:
            draw.text((pp1_x + 16, by1), b, font=f_body, fill="#334155")
            by1 += 18
        by2 = c5_y + pp2_s.height + 16
        for b in dd_bullets:
            draw.text((pp2_x + 16, by2), b, font=f_body, fill="#334155")
            by2 += 18
        arr_y = c5_y + pp1_s.height // 2 + 10
        for dx in range(pp1_x + pp_w + 10, pp2_x - 10, 10):
            draw.line([(dx, arr_y), (dx + 5, arr_y)], fill="#64748B", width=3)
        draw.text(((pp1_x + pp_w + pp2_x)//2 - 50, arr_y - 18), "Flujo de respaldos", font=f_micro, fill="#475569")

    # Right Column: Legend & Stats
    leg_x = 1500
    leg_w = 275
    leg_y = y_off + 15
    draw.rounded_rectangle([(leg_x + 3, leg_y + 3), (leg_x + leg_w + 3, leg_y + 163)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(leg_x, leg_y), (leg_x + leg_w, leg_y + 160)], radius=8, fill="#0B2555", outline="#1E3A8A", width=2)
    draw.text((leg_x + 16, leg_y + 12), "Leyenda de Conexiones", font=f_card_title, fill="#FFFFFF")

    legend_items = [
        ("#1D4ED8", False, "25 GbE (Datos y Cómputo)"),
        ("#8B5CF6", False, "100 GbE (Interconexión / ISL)"),
        ("#059669", False, "Gestión (1 GbE iDRAC OOB)"),
        ("#DC2626", False, "Almacenamiento (NVMe / SAN)"),
        ("#64748B", True, "Flujo de Inferencia / Respaldo"),
    ]
    ly = leg_y + 42
    for col, is_d, label in legend_items:
        if is_d:
            for dx in range(leg_x + 16, leg_x + 60, 8):
                draw.line([(dx, ly + 5), (dx + 4, ly + 5)], fill=col, width=3)
        else:
            draw.line([(leg_x + 16, ly + 5), (leg_x + 60, ly + 5)], fill=col, width=3)
        draw.text((leg_x + 72, ly - 2), label, font=f_body, fill="#F1F5F9")
        ly += 22

    # Card 1: Bandwidth / Uplinks
    c1_y = y_off + 430
    draw.rounded_rectangle([(leg_x + 10, c1_y), (leg_x + leg_w - 10, c1_y + 70)], radius=12, fill="#DBEAFE", outline="#93C5FD", width=2)
    draw.text((leg_x + 25, c1_y + 14), "4 x 25 GbE hacia Servidor", font=f_bold, fill="#1E3A8A")
    draw.text((leg_x + 40, c1_y + 38), "2 enlaces por switch (LACP)", font=f_body, fill="#2563EB")

    # Card 2: Storage Summary
    c2_y = y_off + 700
    draw.rounded_rectangle([(leg_x, c2_y), (leg_x + leg_w, c2_y + 180)], radius=10, fill="#FEF3C7", outline="#FDE68A", width=2)
    draw.rounded_rectangle([(leg_x + 12, c2_y + 10), (leg_x + leg_w - 12, c2_y + 42)], radius=8, fill="#FDE68A")
    draw.text((leg_x + 25, c2_y + 16), "Configuración Almacenamiento", font=_get_font(11, bold=True), fill="#92400E")

    draw.text((leg_x + 16, c2_y + 52), "Especificación Primaria", font=f_bold, fill="#78350F")
    store_bullets = [
        '• 12 x SSD NVMe Hot-Swap',
        '• Controladores de Alta Disp.',
        '• Interfaz Direct-Attach / 25G',
        '• Latencia ultra-baja (<15 µs)',
        '• Ingesta masiva optimizada'
    ]
    sy = c2_y + 74
    for b in store_bullets:
        draw.text((leg_x + 16, sy), b, font=f_micro, fill="#78350F")
        sy += 19

    if info["is_ai"]:
        card_w = 900
        card_x = (W - card_w) // 2 - 40
        draw.line([(sw1_x + sw_s.width//2, sw_y + sw_s.height), (card_x + 250, c3_y)], fill="#1D4ED8", width=3)
        draw.line([(sw2_x + sw_s.width//2, sw_y + sw_s.height), (card_x + card_w - 250, c3_y)], fill="#1D4ED8", width=3)
        draw.line([(card_x + card_w//2, c3_y + 320), (store_x + store_s.width//2, c4_y + 10)], fill="#DC2626", width=3)
    else:
        node_w = srv_s.width + 10
        node_xs = [285, 680, 1075]
        for nx in node_xs:
            cx = nx + node_w // 2
            draw.line([(sw1_x + sw_s.width//2, sw_y + sw_s.height), (cx - 20, c3_y)], fill="#1D4ED8", width=3)
            draw.line([(sw2_x + sw_s.width//2, sw_y + sw_s.height), (cx + 20, c3_y)], fill="#1D4ED8", width=3)
            draw.line([(cx, c3_y + 320), (store_x + store_s.width//2, c4_y + 10)], fill="#DC2626", width=3)

    draw.line([(m1_x + mon_s.width//2, m1_y + mon_s.height), (sw1_x + 40, sw_y)], fill="#059669", width=2)
    draw.line([(cl_x + 30, cl_y + cloud_s.height), (sw1_x + sw_s.width - 40, sw_y)], fill="#1D4ED8", width=2)
    draw.line([(cl_x + cloud_s.width - 30, cl_y + cloud_s.height), (sw2_x + 40, sw_y)], fill="#1D4ED8", width=2)

    out = io.BytesIO()
    img.save(out, format="PNG", quality=95)
    return out.getvalue()



def _render_technical_block_diagram(payload: Dict[str, Any]) -> bytes:
    """
    Diagrama técnico de ingeniería modular L2/L3 y buses de cómputo (Blueprint).
    Adapta dinámicamente el cliente, proyecto, servidores, procesadores y almacenamiento.
    """
    info = analyze_project_infrastructure(payload)
    company = info["company"]
    project = info["project"]
    quote_id = info["quote_id"]

    W, H = 1800, 1050
    img = Image.new("RGB", (W, H), color="#071326")
    draw = ImageDraw.Draw(img)

    f_title = _get_font(21, bold=True)
    f_sub = _get_font(12, bold=False)
    f_kicker = _get_font(11, bold=True, mono=True)
    f_h2 = _get_font(14, bold=True)
    f_h3 = _get_font(12, bold=True)
    f_body = _get_font(10, bold=False)
    f_mono = _get_font(10, mono=True)
    f_micro = _get_font(9, mono=True)

    for x in range(0, W, 25):
        draw.line([(x, 0), (x, H)], fill="#0B1E38", width=1)
    for y in range(0, H, 25):
        draw.line([(0, y), (W, y)], fill="#0B1E38", width=1)

    draw.rectangle([(0, 0), (W, 85)], fill="#0A1832")
    draw.rectangle([(0, 85), (W, 88)], fill="#0057FE")
    draw.line([(0, 88), (W // 3, 88)], fill="#00D2FE", width=2)

    draw.text((45, 18), "MTnet ≈", font=_get_font(24, bold=True), fill="#0057FE")
    draw.text((165, 20), "DIAGRAMA TÉCNICO DE BLOQUES Y TOPOLOGÍA DE RED MODULAR", font=f_title, fill="#FFFFFF")
    draw.text((165, 50), f"{company.upper()} · {project.upper()} · FOLIO: {quote_id} · PREVENTA DE ARQUITECTURA", font=f_sub, fill="#00D2FE")

    badge_x1, badge_y1, badge_x2, badge_y2 = W - 350, 22, W - 45, 62
    draw.rounded_rectangle([(badge_x1, badge_y1), (badge_x2, badge_y2)], radius=6, fill="#1E3A8A", outline="#3B82F6", width=1)
    draw.text((badge_x1 + 14, badge_y1 + 10), "📐 ESQUEMA TÉCNICO L2 / L3 & HPC FABRIC", font=f_kicker, fill="#93C5FD")

    # CAPA 1: RED CORE
    net_y = 105
    net_h = 175
    draw.rounded_rectangle([(50, net_y), (W - 50, net_y + net_h)], radius=8, fill="#0B1A33", outline="#1E3A8A", width=2)
    draw.rectangle([(50, net_y), (W - 50, net_y + 26)], fill="#1E3A8A")
    draw.text((65, net_y + 6), "CAPA 1: CONMUTACIÓN CORE TOP-OF-RACK (ToR) & RED DE CAMPUS INSTITUCIONAL", font=_get_font(11, bold=True), fill="#FFFFFF")

    cloud_x, cloud_y, cloud_w, cloud_h = 80, net_y + 45, 260, 110
    draw.rounded_rectangle([(cloud_x, cloud_y), (cloud_x + cloud_w, cloud_y + cloud_h)], radius=12, fill="#172554", outline="#3B82F6", width=2)
    draw.text((cloud_x + 20, cloud_y + 20), f"RED · {company.upper()[:18]}", font=f_h3, fill="#FFFFFF")
    draw.text((cloud_x + 20, cloud_y + 45), "Backbone 10G/25G/100G", font=f_micro, fill="#93C5FD")
    draw.text((cloud_x + 20, cloud_y + 65), "VLAN Datos Corporativos", font=f_micro, fill="#CBD5E1")
    draw.text((cloud_x + 20, cloud_y + 82), "VLAN Aplicaciones / Gestión", font=f_micro, fill="#CBD5E1")

    sw1_x = 420
    sw_w = 540
    sw_title = info["switch_model"].upper()
    draw.rounded_rectangle([(sw1_x, cloud_y), (sw1_x + sw_w, cloud_y + cloud_h)], radius=6, fill="#0F172A", outline="#00D2FE", width=2)
    draw.rectangle([(sw1_x, cloud_y), (sw1_x + sw_w, cloud_y + 24)], fill="#0369A1")
    draw.text((sw1_x + 12, cloud_y + 5), f"{sw_title[:34]} · SWITCH CORE 1 (PRIMARIO)", font=f_kicker, fill="#FFFFFF")
    draw.text((sw1_x + 14, cloud_y + 34), "• Puertos 25GbE SFP28 Downlinks hacia Servidores / Nodos", font=f_body, fill="#E2E8F0")
    draw.text((sw1_x + 14, cloud_y + 54), "• Uplinks 100GbE QSFP28 de Conexión Core / Almacenamiento", font=f_body, fill="#E2E8F0")
    draw.text((sw1_x + 14, cloud_y + 74), "• Enlace VLT/MLAG Inter-Switch Trunk Activo-Activo", font=f_body, fill="#F59E0B")

    sw2_x = sw1_x + sw_w + 60
    draw.rounded_rectangle([(sw2_x, cloud_y), (sw2_x + sw_w, cloud_y + cloud_h)], radius=6, fill="#0F172A", outline="#00D2FE", width=2)
    draw.rectangle([(sw2_x, cloud_y), (sw2_x + sw_w, cloud_y + 24)], fill="#0369A1")
    draw.text((sw2_x + 12, cloud_y + 5), f"{sw_title[:34]} · SWITCH CORE 2 (SECUNDARIO)", font=f_kicker, fill="#FFFFFF")
    draw.text((sw2_x + 14, cloud_y + 34), "• Redundancia Total ToR sin Spanning-Tree Bloqueado", font=f_body, fill="#E2E8F0")
    draw.text((sw2_x + 14, cloud_y + 54), "• Fuentes Redundantes Hot-Swap conectadas a PDUs separadas", font=f_body, fill="#E2E8F0")
    draw.text((sw2_x + 14, cloud_y + 74), "• Gateway Redundante para clientes y servicios", font=f_body, fill="#10B981")

    draw.line([(sw1_x + sw_w, cloud_y + 50), (sw2_x, cloud_y + 50)], fill="#F59E0B", width=4)
    draw.text((sw1_x + sw_w + 8, cloud_y + 32), "ISL TRUNK", font=f_micro, fill="#F59E0B")
    draw.line([(cloud_x + cloud_w, cloud_y + 50), (sw1_x, cloud_y + 50)], fill="#3B82F6", width=3)

    # CAPA 2 & 3: CÓMPUTO & BUS PCIE
    srv_y = net_y + net_h + 20
    srv_h = 490
    draw.rounded_rectangle([(50, srv_y), (W - 50, srv_y + srv_h)], radius=8, fill="#0B1A33", outline="#2563EB", width=2)
    draw.rectangle([(50, srv_y), (W - 50, srv_y + 26)], fill="#1E40AF")
    draw.text((65, srv_y + 6), f"CAPA 2 & 3: ARQUITECTURA DE CÓMPUTO ({info['srv_qty']}× {info['srv_model'].upper()[:45]}) & SUBSISTEMA DE BUS", font=_get_font(11, bold=True), fill="#FFFFFF")

    nic_x, nic_y, nic_w, nic_h = 80, srv_y + 45, 340, 95
    draw.rounded_rectangle([(nic_x, nic_y), (nic_x + nic_w, nic_y + nic_h)], radius=6, fill="#0F172A", outline="#38BDF8", width=1)
    draw.text((nic_x + 12, nic_y + 8), "INTERFAZ DE RED DEL SERVIDOR", font=f_kicker, fill="#38BDF8")
    draw.text((nic_x + 12, nic_y + 28), "• Dual-Port 25GbE SFP28 PCIe Adapter", font=f_micro, fill="#FFFFFF")
    draw.text((nic_x + 12, nic_y + 46), "• LACP Bonding (Activo/Activo) hacia Core", font=f_micro, fill="#E2E8F0")
    draw.text((nic_x + 12, nic_y + 64), "• OOB Management: Dedicated 1GbE IPMI/iDRAC", font=f_micro, fill="#F59E0B")

    cpu_b_x = nic_x
    cpu_b_y = nic_y + nic_h + 15
    cpu_b_w = nic_w
    cpu_b_h = 295
    draw.rounded_rectangle([(cpu_b_x, cpu_b_y), (cpu_b_x + cpu_b_w, cpu_b_y + cpu_b_h)], radius=6, fill="#0F172A", outline="#F59E0B", width=2)
    draw.rectangle([(cpu_b_x, cpu_b_y), (cpu_b_x + cpu_b_w, cpu_b_y + 24)], fill="#78350F")
    draw.text((cpu_b_x + 12, cpu_b_y + 5), "SUBSISTEMA DE PROCESAMIENTO (CPU)", font=f_kicker, fill="#FEF3C7")
    draw.text((cpu_b_x + 14, cpu_b_y + 36), f"MODELO: {info['srv_model'][:26]}", font=f_h3, fill="#FDE68A")
    draw.text((cpu_b_x + 14, cpu_b_y + 56), f"CANTIDAD: {info['srv_qty']} Nodo(s) Activo(s)", font=f_micro, fill="#CBD5E1")
    draw.line([(cpu_b_x + 14, cpu_b_y + 80), (cpu_b_x + cpu_b_w - 14, cpu_b_y + 80)], fill="#374151", width=1)
    draw.text((cpu_b_x + 14, cpu_b_y + 96), "PROCESADORES:", font=f_kicker, fill="#FDE68A")
    draw.text((cpu_b_x + 14, cpu_b_y + 116), info["cpu_spec"][:38], font=f_micro, fill="#CBD5E1")
    draw.line([(cpu_b_x + 14, cpu_b_y + 140), (cpu_b_x + cpu_b_w - 14, cpu_b_y + 140)], fill="#374151", width=1)
    draw.text((cpu_b_x + 14, cpu_b_y + 156), "MEMORIA Y CAPACIDAD:", font=f_kicker, fill="#38BDF8")
    draw.text((cpu_b_x + 14, cpu_b_y + 176), f"• {info['ram_spec'][:36]}", font=f_micro, fill="#FFFFFF")
    draw.text((cpu_b_x + 14, cpu_b_y + 196), "• Interconexión PCIe Alta Velocidad", font=f_micro, fill="#FFFFFF")
    draw.text((cpu_b_x + 14, cpu_b_y + 216), "• Fuentes Redundantes Hot-Plug", font=f_micro, fill="#94A3B8")
    draw.text((cpu_b_x + 14, cpu_b_y + 236), "• Discos Boot M.2 NVMe RAID 1", font=f_micro, fill="#10B981")
    draw.text((cpu_b_x + 14, cpu_b_y + 258), "• Soporte Empresarial en Sitio MTnet", font=f_micro, fill="#10B981")

    pcie_x = cpu_b_x + cpu_b_w + 35
    pcie_y = nic_y
    pcie_w = W - 50 - pcie_x - 30
    pcie_h = srv_h - 60
    draw.rounded_rectangle([(pcie_x, pcie_y), (pcie_x + pcie_w, pcie_y + pcie_h)], radius=6, fill="#0F172A", outline="#10B981", width=2)
    draw.rectangle([(pcie_x, pcie_y), (pcie_x + pcie_w, pcie_y + 24)], fill="#064E3B")

    if info["is_ai"]:
        draw.text((pcie_x + 12, pcie_y + 5), "POOL DE ACELERADORES GPU & ALMACENAMIENTO DE ALTA VELOCIDAD", font=f_kicker, fill="#A7F3D0")
        gpu_label = info["gpu_spec"] or "NVIDIA Enterprise GPU"
        gpu_box_w = (pcie_w - 50) // 2
        gpu_box_h = 135
        for gi in range(4):
            gx = pcie_x + 20 + (gi % 2) * (gpu_box_w + 15)
            gy = pcie_y + 40 + (gi // 2) * (gpu_box_h + 15)
            draw.rounded_rectangle([(gx, gy), (gx + gpu_box_w, gy + gpu_box_h)], radius=6, fill="#022C22", outline="#059669", width=2)
            draw.text((gx + 12, gy + 10), f"{gpu_label[:26]} #{gi+1}", font=f_h3, fill="#FFFFFF")
            draw.text((gx + 12, gy + 32), "• Memoria VRAM ECC de Alto Ancho de Banda", font=f_micro, fill="#6EE7B7")
            draw.text((gx + 12, gy + 50), "• Tensor Cores para Inferencia y Entrenamiento", font=f_micro, fill="#E2E8F0")
            draw.text((gx + 12, gy + 68), "• Interfaz PCIe Gen 5 x16 Dedicada", font=f_micro, fill="#E2E8F0")
            draw.text((gx + 12, gy + 86), "• Inferencia Multimodal y Modelos LLM", font=f_micro, fill="#38BDF8")
            draw.text((gx + 12, gy + 106), "• Aceleración de Embeddings Vectoriales", font=f_micro, fill="#FDE68A")
    else:
        draw.text((pcie_x + 12, pcie_y + 5), "NODOS DE CÓMPUTO, VIRTUALIZACIÓN Y EXPANSIÓN PCIe", font=f_kicker, fill="#A7F3D0")
        box_w = (pcie_w - 50) // 2
        box_h = 135
        for ni in range(min(4, max(2, info["srv_qty"]))):
            gx = pcie_x + 20 + (ni % 2) * (box_w + 15)
            gy = pcie_y + 40 + (ni // 2) * (box_h + 15)
            draw.rounded_rectangle([(gx, gy), (gx + box_w, gy + box_h)], radius=6, fill="#0F1E38", outline="#0284C7", width=2)
            draw.text((gx + 12, gy + 10), f"NODO #{ni+1} · {info['srv_model'][:24]}", font=f_h3, fill="#FFFFFF")
            draw.text((gx + 12, gy + 34), f"• {info['cpu_spec'][:36]}", font=f_micro, fill="#93C5FD")
            draw.text((gx + 12, gy + 54), f"• {info['ram_spec'][:36]}", font=f_micro, fill="#E2E8F0")
            draw.text((gx + 12, gy + 74), "• Puertos 2× 25GbE SFP28 Redundantes", font=f_micro, fill="#E2E8F0")
            draw.text((gx + 12, gy + 94), "• Clúster Activo-Activo Alta Disponibilidad", font=f_micro, fill="#6EE7B7")

    nvme_y = pcie_y + 2 * 150 + 35
    nvme_h = pcie_h - (nvme_y - pcie_y) - 15
    draw.rounded_rectangle([(pcie_x + 20, nvme_y), (pcie_x + pcie_w - 20, nvme_y + nvme_h)], radius=6, fill="#172554", outline="#0284C7", width=2)
    draw.text((pcie_x + 35, nvme_y + 10), f"SUBSISTEMA DE ALMACENAMIENTO: {info['storage_title'].upper()[:52]}", font=_get_font(11, bold=True), fill="#38BDF8")
    draw.text((pcie_x + 35, nvme_y + 32), "• Acceso de baja latencia NVMe / SAN con redundancia de controladores y rutas multipathing", font=f_body, fill="#FFFFFF")
    draw.text((pcie_x + 35, nvme_y + 52), "• Diseñado conforme a las partidas físicas de la cotización oficial y alcance técnico del proyecto.", font=f_micro, fill="#CBD5E1")

    draw.line([(nic_x + nic_w // 2, srv_y), (nic_x + nic_w // 2, net_y + net_h)], fill="#00D2FE", width=3)
    draw.text((nic_x + nic_w // 2 + 6, srv_y - 12), "2× 25GbE LACP UPLINK", font=f_micro, fill="#00D2FE")

    # CAPA 4: MIDDLEWARE / CONTINUIDAD
    app_y = srv_y + srv_h + 18
    app_h = H - app_y - 16
    draw.rounded_rectangle([(50, app_y), (W - 50, app_y + app_h)], radius=8, fill="#0B1A33", outline="#1E3A8A", width=2)
    draw.rectangle([(50, app_y), (W - 50, app_y + 24)], fill="#1E3A8A")
    if info["is_ai"]:
        draw.text((65, app_y + 5), f"CAPA 4: PLATAFORMA DE IA, ORQUESTACIÓN E INTEGRACIÓN · {company.upper()[:35]}", font=_get_font(11, bold=True), fill="#FFFFFF")
        sw_blocks = [
            ("Ingesta y OCR", "Extracción documental\nConversión estructurada\nPipeline automatizado"),
            (info["l5_m1_title"][:22], "Base de datos vectorial\nIndexación GPU rápida\nBúsqueda semántica"),
            (info["l5_m2_title"][:22], "Inferencia LLM On-Premise\nEjecución multi-GPU\nSoberanía total de datos"),
            ("APIs e Integración", f"Consumo para {company[:18]}\nSeguridad y control RBAC\nOperación continua 7×24"),
        ]
    else:
        draw.text((65, app_y + 5), f"CAPA 4: VIRTUALIZACIÓN, RESPALDO Y CONTINUIDAD OPERATIVA · {company.upper()[:35]}", font=_get_font(11, bold=True), fill="#FFFFFF")
        sw_blocks = [
            ("Hipervisor / Cómputo", "Consolidación de Cargas\nAlta Disponibilidad HA\nBalanceo Automático"),
            (info["l5_m1_title"][:22], f"{info['l5_m1_sub'][:28]}\nPolíticas de Protección\nRecuperación Granular"),
            (info["l5_m2_title"][:22], f"{info['l5_m2_sub'][:28]}\nAlmacenamiento Seguro\nIntegridad de Respaldos"),
            ("Soporte MTnet", "Puesta en Marcha\nTransferencia Tecnológica\nSoporte Especializado 7×24"),
        ]

    sw_box_w = (W - 140 - 3 * 20) // 4
    for si, (stitle, sdesc) in enumerate(sw_blocks):
        sx = 70 + si * (sw_box_w + 20)
        sy = app_y + 36
        sh = app_h - 46
        draw.rounded_rectangle([(sx, sy), (sx + sw_box_w, sy + sh)], radius=6, fill="#0F172A", outline="#3B82F6", width=1)
        draw.text((sx + 12, sy + 10), stitle, font=f_h3, fill="#38BDF8")
        dy = sy + 32
        for dl in sdesc.splitlines():
            draw.text((sx + 12, dy), dl, font=f_micro, fill="#E2E8F0")
            dy += 16
        if si < 3:
            ax = sx + sw_box_w + 3
            ay = sy + sh // 2
            draw.line([(ax, ay), (ax + 14, ay)], fill="#00D2FE", width=2)
            draw.polygon([(ax + 14, ay - 4), (ax + 18, ay), (ax + 14, ay + 4)], fill="#00D2FE")

    out = io.BytesIO()
    img.save(out, format="PNG", quality=95)
    return out.getvalue()
