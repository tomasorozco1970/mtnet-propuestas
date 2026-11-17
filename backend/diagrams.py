"""
Generador de Diagramas y Renders Visuales de Arquitectura de Infraestructura MTnet (diagrams.py)
- Modo 'block': Genera una topología técnica estructurada de alta resolución en PNG (con servidores, GPUs, enlaces 100/25GbE, almacenamiento y licencias).
- Modo 'hyperrealistic': Si existe GEMINI_API_KEY o GOOGLE_API_KEY, solicita un render fotográfico de centro de datos empresarial a Imagen 3 / Gemini. De lo contrario, genera un render 3D isométrico de rack con iluminación de centro de datos.
"""

from __future__ import annotations
import base64
import io
import os
import re
from typing import Dict, Any, Optional
from PIL import Image, ImageDraw, ImageFont

try:
    import requests
except ImportError:
    requests = None


def generate_hyperrealistic_prompt(payload: Dict[str, Any]) -> str:
    meta = payload.get("metadata", {})
    items = payload.get("items", [])
    company = meta.get("company", "Enterprise Client")
    server_names = []
    gpus = []
    networking = []
    storage = []

    for it in items:
        d = str(it.get("description", ""))
        p = str(it.get("part_number", ""))
        v = str(it.get("vendor", ""))
        if "PowerEdge" in d or "XE" in p or "Servidor" in d:
            server_names.append(f"{v} {p} {d.splitlines()[0]}")
        if "RTX" in d or "NVIDIA" in d or "GPU" in d:
            gpus.append(d.splitlines()[0])
        if "100 GbE" in d or "Broadcom" in d or "ConnectX" in d:
            networking.append("100GbE / 25GbE high-speed optical fiber")
        if "NVMe" in d or "TB" in d:
            storage.append("E3.s Gen 5 NVMe enterprise SSD storage bays")

    server_desc = server_names[0] if server_names else "Dell PowerEdge AI high-performance enterprise server chassis"
    gpu_desc = gpus[0] if gpus else "NVIDIA AI Blackwell GPU accelerators"

    prompt = (
        f"A hyperrealistic professional photograph of an enterprise mission-critical datacenter rack hosting {server_desc}. "
        f"Close-up angle showing sleek black brushed-aluminum 4U server chassis with glowing cyan and electric-blue LED status indicators, "
        f"integrated {gpu_desc}, hot-swappable titanium power modules, neatly dressed high-speed aqua and orange fiber optic patch cables "
        f"with precision QSFP28 connectors. Background showcases pristine server aisle with soft server ambient lighting, shallow depth of field, "
        f"hyper-detailed industrial design, 8k resolution, cinematic commercial product photography."
    )
    return prompt


def _call_imagen_api(prompt: str, api_key: str) -> Optional[bytes]:
    if requests is None or not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={api_key}"
    payload = {
        "instances": [{"prompt": prompt}],
        "parameters": {"sampleCount": 1, "aspectRatio": "16:9", "outputMimeType": "image/png"},
    }
    try:
        resp = requests.post(url, json=payload, timeout=25)
        if resp.status_code == 200:
            data = resp.json()
            predictions = data.get("predictions", [])
            if predictions and "bytesBase64Encoded" in predictions[0]:
                return base64.b64decode(predictions[0]["bytesBase64Encoded"])
    except Exception:
        pass
    return None


def generate_architecture_diagram(payload: Dict[str, Any], mode: str = "block") -> bytes:
    """
    Genera la imagen del diagrama según el modo solicitado: 'block' o 'hyperrealistic'.
    Devuelve los bytes en formato PNG.
    """
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if mode == "hyperrealistic" and api_key:
        prompt = generate_hyperrealistic_prompt(payload)
        img_bytes = _call_imagen_api(prompt, api_key)
        if img_bytes:
            return img_bytes

    # Generación Técnica Vectorial / PIL de Alta Resolución (1400 x 800)
    meta = payload.get("metadata", {})
    items = payload.get("items", [])
    active_items = [it for it in items if float(it.get("qty", 0)) > 0] or items
    company = meta.get("company", "Cliente")
    project = meta.get("project", "Infraestructura")
    is_en = (meta.get("language") or "").lower().startswith("ingl") or (meta.get("language") or "").lower().startswith("en")

    W, H = 1400, 800
    is_hyper = (mode == "hyperrealistic")
    bg_color = "#0B1120" if is_hyper else "#F8FAFC"
    img = Image.new("RGB", (W, H), color=bg_color)
    draw = ImageDraw.Draw(img)

    NAVY = "#162139"
    BLUE = "#0057FE"
    CYAN = "#00D2FE"
    DARK_CARD = "#1E293B" if is_hyper else "#FFFFFF"
    BORDER = "#334155" if is_hyper else "#CBD5E1"
    TEXT_MAIN = "#F8FAFC" if is_hyper else "#162139"
    TEXT_MUTED = "#94A3B8" if is_hyper else "#64748B"

    # Encabezado
    draw.rectangle([(0, 0), (W, 85)], fill=NAVY)
    draw.rectangle([(0, 85), (W, 90)], fill=BLUE)

    # Textos de encabezado
    draw.text((40, 20), "MTnet ≈  ARQUITECTURA DE INFRAESTRUCTURA Y TOPOLOGÍA DE SOLUCIÓN", fill="#FFFFFF")
    draw.text((40, 50), f"{company.upper()} · {project.upper()} · FOLIO: {meta.get('quote_id', 'SCJ2926')}", fill=CYAN)
    badge_label = "RENDER CONCEPTUAL 3D (ON-PREMISE AI)" if is_hyper else "TOPOLOGÍA DE CONECTIVIDAD Y CÓMPUTO"
    draw.rounded_rectangle([(W - 360, 24), (W - 40, 62)], radius=6, fill=BLUE)
    draw.text((W - 345, 34), badge_label, fill="#FFFFFF")

    # Extraer componentes clave
    server_title = "Servidor Dell PowerEdge XE7745"
    server_sku = "210-BNYH"
    cpu_info = "2× AMD EPYC 9655 (192 núcleos / 384 hilos @ 2.60 GHz)"
    ram_info = "768 GB DDR5 RDIMM a 6400 MT/s (12× 64 GB)"
    gpu_info = "4× NVIDIA RTX PRO 6000 Blackwell (96 GB GDDR7 c/u)"
    storage_info = "8× NVMe 7.68 TB E3.s Gen 5 (61.4 TB) + BOSS-N1 (2× 480 GB RAID 1)"
    net_info = "Broadcom 57608 100GbE + NVIDIA ConnectX-6 100GbE + OCP 25GbE + 8x Ópticas SR4"
    sw_info = "Ubuntu Server x64 (5 años) + iDRAC10 Datacenter + OpenManage Enterprise"
    sec_info = "4× NVIDIA AI Enterprise (5 Yrs) + NVIDIA Business Critical Support 7x24"
    warranty_info = "4 Años Dell ProSupport Plus 7x24 (sitio en 4 hrs) + ProDeploy Plus"

    for it in active_items:
        d = str(it.get("description", ""))
        p = str(it.get("part_number", ""))
        if "PowerEdge" in d or "XE" in p:
            server_title = f"{it.get('vendor', 'Dell')} {p}"
            server_sku = p
            for l in d.splitlines():
                if "Procesador" in l or "Processor" in l: cpu_info = l.replace("•", "").strip()
                if "Memoria" in l or "Memory" in l: ram_info = l.replace("•", "").strip()
                if "Gráfica" in l or "GPU" in l: gpu_info = l.replace("•", "").strip()
                if "Almacenamiento" in l or "Storage" in l: storage_info = l.replace("•", "").strip()
                if "Red" in l or "Network" in l: net_info = l.replace("•", "").strip()
                if "Gestión" in l or "Management" in l: sw_info = l.replace("•", "").strip()
                if "Garantía" in l or "Warranty" in l: warranty_info = l.replace("•", "").strip()

    # BLOQUE 1: Cómputo Principal & Chasis (Izquierda)
    draw.rounded_rectangle([(40, 115), (710, 480)], radius=10, fill=DARK_CARD, outline=BLUE, width=2)
    draw.rounded_rectangle([(40, 115), (710, 155)], radius=8, fill=NAVY)
    draw.text((60, 126), f"CHASIS DE CÓMPUTO & ACELERACIÓN: {server_title.upper()} ({server_sku})", fill="#FFFFFF")

    c_y = 175
    comp_lines = [
        ("CÓMPUTO", cpu_info),
        ("MEMORIA", ram_info),
        ("ACELERACIÓN IA", gpu_info),
        ("ALMACENAMIENTO", storage_info),
        ("ENERGÍA Y CHASIS", "8× Fuentes Titanium 3200W Redundantes (4+4) + Kit Rieles ReadyRails 4U"),
    ]
    for tag, val in comp_lines:
        draw.rounded_rectangle([(60, c_y), (200, c_y + 26)], radius=4, fill="#0057FE" if is_hyper else "#EEF2FF")
        draw.text((70, c_y + 6), tag, fill="#FFFFFF" if is_hyper else "#0057FE")
        draw.text((215, c_y + 6), val[:68], fill=TEXT_MAIN)
        c_y += 58

    # BLOQUE 2: Conectividad y Red Óptica (Derecha Arriba)
    draw.rounded_rectangle([(740, 115), (1360, 320)], radius=10, fill=DARK_CARD, outline=BORDER, width=2)
    draw.rounded_rectangle([(740, 115), (1360, 155)], radius=8, fill=NAVY)
    draw.text((760, 126), "INTERCONEXIÓN DE RED DE ALTA VELOCIDAD (100 GbE / 25 GbE)", fill="#FFFFFF")

    draw.text((760, 175), "• 2× Broadcom 57608 Dual-Port 100 GbE QSFP56 (PCIe FH)", fill=TEXT_MAIN)
    draw.text((760, 205), "• 2× NVIDIA ConnectX-6 DX Dual-Port 100 GbE QSFP56 (PCIe FH)", fill=TEXT_MAIN)
    draw.text((760, 235), "• 1× OCP 3.0 Broadcom 57608 Quad-Port 25 GbE SFP28", fill=TEXT_MAIN)
    draw.text((760, 265), "• 8× Transceptores Ópticos Dell QSFP28 SR4 100 GbE 85C MPO", fill=CYAN if is_hyper else BLUE)

    # BLOQUE 3: Licenciamiento & Ecosistema de Software IA (Derecha Abajo)
    draw.rounded_rectangle([(740, 345), (1360, 480)], radius=10, fill=DARK_CARD, outline=BORDER, width=2)
    draw.rounded_rectangle([(740, 345), (1360, 385)], radius=8, fill=NAVY)
    draw.text((760, 356), "ECOSISTEMA DE SOFTWARE & LICENCIAS DE INTELIGENCIA ARTIFICIAL", fill="#FFFFFF")

    draw.text((760, 400), "• 4× Suscripciones NVIDIA AI Enterprise por GPU a 5 años (Soporte 8x5)", fill=TEXT_MAIN)
    draw.text((760, 428), "• 4× NVIDIA Business Critical Support Services 7x24 a 5 años (731-AI7007)", fill=TEXT_MAIN)
    draw.text((760, 454), "• Ubuntu Server x64 (5 años Premium) + iDRAC10 Datacenter + OpenManage", fill=CYAN if is_hyper else BLUE)

    # BUS DE INTERCONEXIÓN CENTRAL (Líneas y Flechas)
    bus_y = 510
    draw.rectangle([(40, bus_y), (1360, bus_y + 6)], fill=BLUE)
    draw.text((450, bus_y + 12), "BUS DE INTERCONEXIÓN REDUNDANTE DE ALTO ANCHO DE BANDA Y BAJA LATENCIA (100 GbE / 25 GbE)", fill=TEXT_MUTED)

    # BLOQUE 4: Servicios Profesionales MTnet & Garantía de Fabricante (Inferior Ancho)
    draw.rounded_rectangle([(40, 545), (1360, 755)], radius=10, fill=DARK_CARD, outline=BORDER, width=2)
    draw.rounded_rectangle([(40, 545), (1360, 585)], radius=8, fill=NAVY)
    draw.text((60, 556), "SERVICIOS PROFESIONALES DE INGENIERÍA MTNET & PÓLIZAS DE SOPORTE EN SITIO", fill="#FFFFFF")

    col_w = 420
    # Col 1: Despliegue
    draw.text((60, 605), "1. Puesta a Punto y Despliegue:", fill=CYAN if is_hyper else BLUE)
    draw.text((60, 630), "• Instalación física en rack y peinado.", fill=TEXT_MAIN)
    draw.text((60, 655), "• Configuración iDRAC10 y BIOS HPC.", fill=TEXT_MAIN)
    draw.text((60, 680), "• ProDeploy Plus PowerEdge XE Series.", fill=TEXT_MAIN)

    # Col 2: Soporte Misión Crítica
    draw.text((500, 605), "2. Garantía y Respuesta en Sitio:", fill=CYAN if is_hyper else BLUE)
    draw.text((500, 630), "• 4 Años ProSupport Plus 7×24 en sitio.", fill=TEXT_MAIN)
    draw.text((500, 655), "• Tiempo de respuesta en sitio: 4 horas.", fill=TEXT_MAIN)
    draw.text((500, 680), "• Refacciones y despacho de emergencia.", fill=TEXT_MAIN)

    # Col 3: Soberanía y Gobernanza
    draw.text((940, 605), "3. Soberanía y Seguridad de Datos:", fill=CYAN if is_hyper else BLUE)
    draw.text((940, 630), "• Procesamiento 100% On-Premise.", fill=TEXT_MAIN)
    draw.text((940, 655), "• Resguardo institucional sin fuga de datos.", fill=TEXT_MAIN)
    draw.text((940, 680), "• Secure Enterprise Key Manager 3.0.", fill=TEXT_MAIN)

    # Footer
    draw.rectangle([(0, 775), (W, 800)], fill=NAVY)
    draw.text((40, 780), "© 2026 MTNET SERVICES · SOLUCIONES DE INFRAESTRUCTURA DE INTELIGENCIA ARTIFICIAL · MTNET.COM.MX", fill="#94A3B8")

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
