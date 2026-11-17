"""
Generador de Diagramas y Renders Visuales de Arquitectura de Infraestructura MTnet (diagrams.py)
Genera diagramas técnicos y renders visuales de alta resolución (1800 x 1050 px) en dos modos:
1. 'hyperrealistic': Render de hardware de centro de datos a gran escala (el servidor y switches son los actores principales)
   con el pipeline de software en la base horizontal.
2. 'block': Diagrama técnico de bloques y topología de red modular de ingeniería de preventa.
"""

from __future__ import annotations
import base64
import io
import math
import os
import re
from typing import Dict, Any, Optional, List
from PIL import Image, ImageDraw, ImageFont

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


def generate_architecture_diagram(payload: Dict[str, Any], mode: str = "hyperrealistic") -> bytes:
    """
    Genera la imagen del diagrama de arquitectura según el modo solicitado:
    - 'hyperrealistic': Render de hardware de centro de datos a gran escala donde el servidor Dell XE7745
      y los switches Core son los protagonistas principales, con el pipeline de software en la base.
    - 'block': Diagrama técnico formal de bloques y topología de red modular de ingeniería.
    Devuelve los bytes en formato PNG (1800 x 1050 px).
    """
    clean_mode = str(mode or "hyperrealistic").lower().strip()

    if clean_mode == "hyperrealistic":
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if api_key:
            prompt = generate_hyperrealistic_prompt(payload)
            img_bytes = _call_imagen_api(prompt, api_key)
            if img_bytes:
                return img_bytes
        return _render_hyperrealistic_hardware_diagram(payload)
    else:
        return _render_technical_block_diagram(payload)


# =============================================================================
# MODO 1: RENDER HIPERREALISTA DE HARDWARE DE DATACENTER (HARDWARE ACTOR PRINCIPAL)
# =============================================================================
def _render_hyperrealistic_hardware_diagram(payload: Dict[str, Any]) -> bytes:
    meta = payload.get("metadata", {})
    items = payload.get("items", [])
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    project = meta.get("project", "Infraestructura IA On-Premise")
    quote_id = meta.get("quote_id", "SCJ2926-A01")

    W, H = 1800, 1050
    img = Image.new("RGB", (W, H), color="#080E1A")
    draw = ImageDraw.Draw(img)

    f_title = _get_font(21, bold=True)
    f_sub = _get_font(12, bold=False)
    f_kicker = _get_font(11, bold=True, mono=True)
    f_h2 = _get_font(14, bold=True)
    f_h3 = _get_font(12, bold=True)
    f_body = _get_font(10, bold=False)
    f_mono = _get_font(10, mono=True)
    f_micro = _get_font(9, mono=True)

    # Cuadrícula técnica sutil de fondo
    grid_color = "#0E1829"
    for x in range(0, W, 36):
        draw.line([(x, 0), (x, H)], fill=grid_color, width=1)
    for y in range(0, H, 36):
        draw.line([(0, y), (W, y)], fill=grid_color, width=1)

    # 1. Cabecera Corporativa MTnet
    draw.rectangle([(0, 0), (W, 88)], fill="#0D1527")
    draw.rectangle([(0, 88), (W, 91)], fill="#0057FE")
    draw.line([(0, 91), (W // 3, 91)], fill="#00D2FE", width=2)

    draw.text((45, 20), "MTnet ≈", font=_get_font(24, bold=True), fill="#0057FE")
    draw.text((165, 22), "ARQUITECTURA DE INFRAESTRUCTURA Y TOPOLOGÍA DE IA ON-PREMISE", font=f_title, fill="#FFFFFF")
    draw.text((165, 52), f"{company.upper()} · {project.upper()} · FOLIO: {quote_id}", font=f_sub, fill="#00D2FE")

    # Badge superior derecho
    badge_x1, badge_y1, badge_x2, badge_y2 = W - 370, 22, W - 45, 64
    draw.rounded_rectangle([(badge_x1, badge_y1), (badge_x2, badge_y2)], radius=6, fill="#0057FE")
    draw.text((badge_x1 + 16, badge_y1 + 10), "TOPOLOGÍA HIGH-PERFORMANCE COMPUTING (HPC)", font=_get_font(11, bold=True), fill="#FFFFFF")

    # =========================================================================
    # NIVEL SUPERIOR DE HARDWARE: 2 SWITCHES CORE 1U DELL S5248F-ON (ANCHO COMPLETO)
    # =========================================================================
    hw_x = 55
    hw_w = W - 110  # 1690 px de ancho

    # SWITCH CORE 1
    sw1_y = 108
    sw1_h = 72
    draw.rounded_rectangle([(hw_x, sw1_y), (hw_x + hw_w, sw1_y + sw1_h)], radius=6, fill="#111827", outline="#374151", width=2)
    # Rejilla de ventilación izquierda
    for vx in range(hw_x + 10, hw_x + 90, 6):
        draw.line([(vx, sw1_y + 14), (vx, sw1_y + sw1_h - 14)], fill="#1F2937", width=2)
    # Etiqueta Switch 1
    draw.text((hw_x + 105, sw1_y + 14), "SWITCH CORE 1 (1U) · DELL S5248F-ON (OS10 ENTERPRISE)", font=f_h3, fill="#F3F4F6")
    draw.text((hw_x + 105, sw1_y + 38), "24× 25GbE SFP28 + 4× 100GbE QSFP28 Uplink · Enrutamiento L2/L3 Wire-Speed · Fuentes Redundantes Hot-Swap 550W", font=f_micro, fill="#9CA3AF")

    # Bloques de puertos SFP28 y QSFP28
    p_start_x = hw_x + 820
    # 24 jaulas SFP28
    for p_col in range(12):
        px = p_start_x + p_col * 24
        # Puerto superior e inferior
        draw.rectangle([(px, sw1_y + 18), (px + 18, sw1_y + 36)], fill="#0B132B", outline="#4B5563", width=1)
        draw.rectangle([(px, sw1_y + 40), (px + 18, sw1_y + 58)], fill="#0B132B", outline="#4B5563", width=1)
        # LEDs de enlace activos (verde)
        draw.ellipse([(px + 6, sw1_y + 12), (px + 11, sw1_y + 17)], fill="#10B981")
        draw.ellipse([(px + 6, sw1_y + 60), (px + 11, sw1_y + 65)], fill="#10B981")

    # 4 jaulas QSFP28 100G
    q_start_x = p_start_x + 12 * 24 + 30
    for q_i in range(4):
        qx = q_start_x + q_i * 48
        draw.rectangle([(qx, sw1_y + 20), (qx + 40, sw1_y + 54)], fill="#0369A1", outline="#38BDF8", width=1)
        draw.text((qx + 5, sw1_y + 28), "100G", font=f_micro, fill="#FFFFFF")
        draw.ellipse([(qx + 16, sw1_y + 10), (qx + 23, sw1_y + 17)], fill="#00D2FE")

    # Módulo de gestión y PSU
    psu_x = hw_x + hw_w - 230
    draw.rectangle([(psu_x, sw1_y + 12), (hw_x + hw_w - 15, sw1_y + sw1_h - 12)], fill="#1F2937", outline="#475569", width=1)
    draw.text((psu_x + 12, sw1_y + 20), "MGMT OOB · 1GbE", font=f_micro, fill="#F59E0B")
    draw.text((psu_x + 12, sw1_y + 40), "PSU 1 & 2 · OK (208V)", font=f_micro, fill="#10B981")

    # SWITCH CORE 2
    sw2_y = sw1_y + sw1_h + 10
    sw2_h = 72
    draw.rounded_rectangle([(hw_x, sw2_y), (hw_x + hw_w, sw2_y + sw2_h)], radius=6, fill="#111827", outline="#374151", width=2)
    # Rejilla ventilación
    for vx in range(hw_x + 10, hw_x + 90, 6):
        draw.line([(vx, sw2_y + 14), (vx, sw2_y + sw2_h - 14)], fill="#1F2937", width=2)
    # Etiqueta Switch 2
    draw.text((hw_x + 105, sw2_y + 14), "SWITCH CORE 2 (1U) · DELL S5248F-ON (OS10 ENTERPRISE)", font=f_h3, fill="#F3F4F6")
    draw.text((hw_x + 105, sw2_y + 38), "VLT / MLAG Inter-Switch Trunk · Enlace Activo-Activo de Cero Latencia · Redundancia Total ToR", font=f_micro, fill="#9CA3AF")

    # Puertos Switch 2
    for p_col in range(12):
        px = p_start_x + p_col * 24
        draw.rectangle([(px, sw2_y + 18), (px + 18, sw2_y + 36)], fill="#0B132B", outline="#4B5563", width=1)
        draw.rectangle([(px, sw2_y + 40), (px + 18, sw2_y + 58)], fill="#0B132B", outline="#4B5563", width=1)
        draw.ellipse([(px + 6, sw2_y + 12), (px + 11, sw2_y + 17)], fill="#10B981")
        draw.ellipse([(px + 6, sw2_y + 60), (px + 11, sw2_y + 65)], fill="#10B981")

    for q_i in range(4):
        qx = q_start_x + q_i * 48
        draw.rectangle([(qx, sw2_y + 20), (qx + 40, sw2_y + 54)], fill="#0369A1", outline="#38BDF8", width=1)
        draw.text((qx + 5, sw2_y + 28), "100G", font=f_micro, fill="#FFFFFF")
        draw.ellipse([(qx + 16, sw2_y + 10), (qx + 23, sw2_y + 17)], fill="#00D2FE")

    draw.rectangle([(psu_x, sw2_y + 12), (hw_x + hw_w - 15, sw2_y + sw2_h - 12)], fill="#1F2937", outline="#475569", width=1)
    draw.text((psu_x + 12, sw2_y + 20), "VLT TRUNK ACTIVE", font=f_micro, fill="#00D2FE")
    draw.text((psu_x + 12, sw2_y + 40), "PSU 1 & 2 · OK (208V)", font=f_micro, fill="#10B981")

    # Enlace VLT entre Switch 1 y Switch 2
    vlt_x = q_start_x + 3 * 48 + 20
    draw.line([(vlt_x, sw1_y + 54), (vlt_x, sw2_y + 20)], fill="#F59E0B", width=3)
    draw.text((vlt_x + 8, sw1_y + sw1_h + 1), "2× 100G VLT TRUNK", font=f_micro, fill="#F59E0B")

    # =========================================================================
    # NIVEL CENTRAL: SERVIDOR IA DELL POWEREDGE XE7745 (4U) - ACTOR PRINCIPAL
    # =========================================================================
    srv_y = sw2_y + sw2_h + 20
    srv_h = 445  # Altura imponente para el chasis 4U

    # Marco exterior del chasis (Titanio y aluminio oscuro)
    draw.rounded_rectangle([(hw_x, srv_y), (hw_x + hw_w, srv_y + srv_h)], radius=8, fill="#0C1220", outline="#2563EB", width=3)
    # Orejas de montaje de rack EIA y tornillos
    draw.rectangle([(hw_x, srv_y), (hw_x + 24, srv_y + srv_h)], fill="#1E293B", outline="#475569", width=1)
    draw.rectangle([(hw_x + hw_w - 24, srv_y), (hw_x + hw_w, srv_y + srv_h)], fill="#1E293B", outline="#475569", width=1)
    for ey in range(srv_y + 25, srv_y + srv_h - 20, 60):
        draw.ellipse([(hw_x + 6, ey), (hw_x + 18, ey + 12)], fill="#0B132B", outline="#94A3B8")
        draw.ellipse([(hw_x + hw_w - 18, ey), (hw_x + hw_w - 6, ey + 12)], fill="#0B132B", outline="#94A3B8")

    # Barra superior del bisel del servidor
    bezel_top_y = srv_y + 8
    draw.rectangle([(hw_x + 32, bezel_top_y), (hw_x + hw_w - 32, bezel_top_y + 44)], fill="#162139", outline="#1E40AF", width=1)
    draw.text((hw_x + 48, bezel_top_y + 12), "SERVIDOR DE ALTO DESEMPEÑO E IA: DELL POWEREDGE XE7745 (4U CHASSIS) · SKU: 210-BNYH", font=f_h2, fill="#FFFFFF")

    # Pantalla LCD iDRAC10 en vivo
    idrac_w = 260
    idrac_x = hw_x + hw_w - 32 - idrac_w - 15
    draw.rounded_rectangle([(idrac_x, bezel_top_y + 6), (idrac_x + idrac_w, bezel_top_y + 38)], radius=4, fill="#0369A1", outline="#38BDF8", width=1)
    draw.text((idrac_x + 12, bezel_top_y + 14), "● iDRAC10 ENTERPRISE · OK", font=f_kicker, fill="#FFFFFF")

    # SUB-ZONA 1: ALMACENAMIENTO NVMe E3.S GEN 5 (Lado Izquierdo)
    st_x = hw_x + 40
    st_y = bezel_top_y + 55
    st_w = 460
    st_h = srv_h - 75
    draw.rounded_rectangle([(st_x, st_y), (st_x + st_w, st_y + st_h)], radius=6, fill="#0F172A", outline="#1E293B", width=2)
    draw.rectangle([(st_x, st_y), (st_x + st_w, st_y + 32)], fill="#1E293B")
    draw.text((st_x + 14, st_y + 8), "ALMACENAMIENTO NVMe E3.S GEN 5 (HOT-SWAP)", font=_get_font(11, bold=True), fill="#00D2FE")
    draw.text((st_x + 14, st_y + 40), "12× SSD NVMe 7.68 TB (92.16 TB Brutos) · Bus Directo PCIe 5.0", font=f_micro, fill="#94A3B8")

    # Dibujar 12 bahías horizontales en 6 filas x 2 columnas
    bay_start_y = st_y + 64
    for b_row in range(6):
        for b_col in range(2):
            bx = st_x + 14 + b_col * 218
            by = bay_start_y + b_row * 48
            draw.rounded_rectangle([(bx, by), (bx + 208, by + 40)], radius=4, fill="#1E293B", outline="#475569", width=1)
            # Palanca de expulsión
            draw.rectangle([(bx + 4, by + 4), (bx + 18, by + 36)], fill="#334155", outline="#64748B", width=1)
            # Texto disco
            b_num = b_row * 2 + b_col + 1
            draw.text((bx + 26, by + 8), f"BAY #{b_num:02d} · 7.68 TB NVMe", font=f_micro, fill="#FFFFFF")
            draw.text((bx + 26, by + 22), "PCIe 5.0 x4 · 14,000 MB/s", font=_get_font(8, mono=True), fill="#94A3B8")
            # LED de actividad
            draw.ellipse([(bx + 192, by + 16), (bx + 198, by + 22)], fill="#10B981")

    # Módulo BOSS-N1 de arranque en la parte inferior de almacenamiento
    boss_y = st_y + st_h - 44
    draw.rounded_rectangle([(st_x + 14, boss_y), (st_x + st_w - 14, boss_y + 34)], radius=4, fill="#0B132B", outline="#38BDF8", width=1)
    draw.text((st_x + 24, boss_y + 10), "BOOT CONTROLLER: BOSS-N1 (2× M.2 NVMe 480GB RAID 1 OS)", font=f_micro, fill="#38BDF8")

    # SUB-ZONA 2: PROCESAMIENTO CENTRAL AMD EPYC (Centro)
    cpu_x = st_x + st_w + 20
    cpu_y = st_y
    cpu_w = 410
    cpu_h = st_h
    draw.rounded_rectangle([(cpu_x, cpu_y), (cpu_x + cpu_w, cpu_y + cpu_h)], radius=6, fill="#0F172A", outline="#1E293B", width=2)
    draw.rectangle([(cpu_x, cpu_y), (cpu_x + cpu_w, cpu_y + 32)], fill="#1E293B")
    draw.text((cpu_x + 14, cpu_y + 8), "PROCESAMIENTO & MEMORIA DDR5", font=_get_font(11, bold=True), fill="#F59E0B")
    draw.text((cpu_x + 14, cpu_y + 40), "2× AMD EPYC 9655 (192 Cores / 384 Hilos) a 2.60 GHz", font=f_micro, fill="#94A3B8")

    # 2 Bloques térmicos de CPU de Cobre
    for c_i, c_lbl in enumerate(["CPU 1 · AMD EPYC 9655 (400W)", "CPU 2 · AMD EPYC 9655 (400W)"]):
        cy = cpu_y + 68 + c_i * 115
        draw.rounded_rectangle([(cpu_x + 16, cy), (cpu_x + cpu_w - 16, cy + 96)], radius=6, fill="#451A03", outline="#D97706", width=2)
        # Aletas de disipador de cobre
        for fx in range(cpu_x + 28, cpu_x + cpu_w - 28, 8):
            draw.line([(fx, cy + 24), (fx, cy + 88)], fill="#92400E", width=3)
        draw.text((cpu_x + 28, cy + 6), c_lbl, font=f_micro, fill="#FEF3C7")
        # Silkscreen central
        draw.rectangle([(cpu_x + 110, cy + 32), (cpu_x + cpu_w - 110, cy + 80)], fill="#78350F", outline="#F59E0B")
        draw.text((cpu_x + 120, cy + 42), "96 CORES / 192 THREADS", font=f_micro, fill="#FFFFFF")
        draw.text((cpu_x + 128, cy + 58), "384 MB L3 CACHE", font=_get_font(8, mono=True), fill="#FDE68A")

    # Módulo de memoria RAM DDR5
    ram_y = cpu_y + cpu_h - 68
    draw.rounded_rectangle([(cpu_x + 16, ram_y), (cpu_x + cpu_w - 16, ram_y + 54)], radius=4, fill="#1E293B", outline="#475569", width=1)
    draw.text((cpu_x + 26, ram_y + 8), "CANALES DE MEMORIA DDR5-6400 ECC:", font=f_micro, fill="#38BDF8")
    draw.text((cpu_x + 26, ram_y + 28), "768 GB RAM (12× 64GB RDIMM) · 460 GB/s Ancho de Banda", font=f_body, fill="#FFFFFF")

    # SUB-ZONA 3: 4× ACELERADORES NVIDIA GPU RTX 6000 BLACKWELL (Lado Derecho - Gran Escala)
    gpu_x = cpu_x + cpu_w + 20
    gpu_y = st_y
    gpu_w = hw_x + hw_w - 40 - gpu_x
    gpu_h = st_h
    draw.rounded_rectangle([(gpu_x, gpu_y), (gpu_x + gpu_w, gpu_y + gpu_h)], radius=6, fill="#0F172A", outline="#10B981", width=2)
    draw.rectangle([(gpu_x, gpu_y), (gpu_x + gpu_w, gpu_y + 32)], fill="#064E3B")
    draw.text((gpu_x + 14, gpu_y + 8), "ACELERACIÓN IA: 4× NVIDIA RTX PRO 6000 SERVER EDITION", font=_get_font(11, bold=True), fill="#6EE7B7")
    draw.text((gpu_x + 14, gpu_y + 40), "384 GB VRAM Total · Arquitectura Blackwell / Ada · 4× PCIe Gen 5 x16", font=f_micro, fill="#A7F3D0")

    # 4 Tarjetas Aceleradoras Físicas
    card_gap = (gpu_h - 110) // 4
    for g_i in range(4):
        gy = gpu_y + 64 + g_i * card_gap
        gh = card_gap - 10
        draw.rounded_rectangle([(gpu_x + 16, gy), (gpu_x + gpu_w - 16, gy + gh)], radius=6, fill="#022C22", outline="#059669", width=2)
        # Disipador y aspas dobles
        fan1_cx, fan1_cy = gpu_x + 80, gy + gh // 2
        fan2_cx, fan2_cy = gpu_x + 200, gy + gh // 2
        for fcx, fcy in [(fan1_cx, fan1_cy), (fan2_cx, fan2_cy)]:
            draw.ellipse([(fcx - 22, fcy - 22), (fcx + 22, fcy + 22)], fill="#064E3B", outline="#34D399", width=2)
            # Aspas
            for ang in range(0, 360, 45):
                rad = math.radians(ang)
                ax = fcx + int(16 * math.cos(rad))
                ay = fcy + int(16 * math.sin(rad))
                draw.line([(fcx, fcy), (ax, ay)], fill="#10B981", width=2)

        # Serigrafía y especificación
        draw.text((gpu_x + 250, gy + 12), f"GPU #{g_i+1} · NVIDIA RTX PRO 6000 (96 GB GDDR7 ECC)", font=f_h3, fill="#FFFFFF")
        draw.text((gpu_x + 250, gy + 32), "1,914 TFLOPS FP8 IA · Dual Blower Active Thermal System", font=f_micro, fill="#6EE7B7")
        # LED Indicador
        draw.ellipse([(gpu_x + gpu_w - 38, gy + gh // 2 - 4), (gpu_x + gpu_w - 30, gy + gh // 2 + 4)], fill="#10B981")

    # Barra inferior de interconexión NVLink
    nvl_y = gpu_y + gpu_h - 38
    draw.rounded_rectangle([(gpu_x + 16, nvl_y), (gpu_x + gpu_w - 16, nvl_y + 28)], radius=4, fill="#1E293B", outline="#F59E0B", width=1)
    draw.text((gpu_x + 30, nvl_y + 8), "INTERCONEXIÓN GPU: DUAL PCIE 5.0 FABRIC + SOPORTE RUN:AI AIR-GAPPED", font=f_micro, fill="#FBBF24")

    # Cableado de fibra óptica desde Switches Core al Servidor
    c1_x = q_start_x + 20
    c2_x = q_start_x + 68
    draw.line([(c1_x, sw2_y + sw2_h), (c1_x, srv_y)], fill="#00D2FE", width=3)
    draw.line([(c2_x, sw2_y + sw2_h), (c2_x, srv_y)], fill="#38BDF8", width=3)
    draw.text((c1_x - 145, srv_y - 14), "TRUNK 100GbE QSFP28 SR4", font=f_micro, fill="#00D2FE")

    # =========================================================================
    # BASE HORIZONTAL: ARQUITECTURA DE SOFTWARE, PIPELINE RAG & VECTOR DB
    # =========================================================================
    base_y = srv_y + srv_h + 18
    base_h = H - base_y - 18
    draw.rounded_rectangle([(hw_x, base_y), (hw_x + hw_w, base_y + base_h)], radius=8, fill="#0D1527", outline="#1E293B", width=2)

    # Título de la franja
    draw.rectangle([(hw_x, base_y), (hw_x + hw_w, base_y + 28)], fill="#1E293B")
    draw.text((hw_x + 20, base_y + 6), "ARQUITECTURA DE SOFTWARE · PIPELINE RAG & BASE VECTORIAL MILVUS (FLUJO DE PROCESAMIENTO ON-PREMISE)", font=_get_font(11, bold=True), fill="#00D2FE")

    # 4 Pasos dispuestos horizontalmente
    steps = [
        {
            "tag": "PASO 01 · INGESTA DOCUMENTAL",
            "title": "Ingesta & OCR Jurídico",
            "desc": "PaddleOCR NIM y Table Structure NIM sobre PDFs de sentencias y expedientes judiciales.",
            "color": "#3B82F6",
        },
        {
            "tag": "PASO 02 · BASE VECTORIAL",
            "title": "Milvus Enterprise DB",
            "desc": "Indexación HNSW / CAGRA acelerada directamente en memoria de las 4 GPUs RTX 6000.",
            "color": "#00D2FE",
        },
        {
            "tag": "PASO 03 · INFERENCIA PRIVADA",
            "title": "Modelos LLM 70B+ (NIM)",
            "desc": "Inferencia privada de Llama 3.1 70B/405B con tiempo a primer token <2s en entorno aislado.",
            "color": "#10B981",
        },
        {
            "tag": "PASO 04 · PLATAFORMA RAG",
            "title": "APIs REST y Asistencia",
            "desc": "Respuestas fundamentadas jurídicamente, dictámenes y extracción segura para el PJENL.",
            "color": "#8B5CF6",
        },
    ]

    card_w = (hw_w - 40 - 3 * 30) // 4
    card_start_y = base_y + 38
    card_h = base_h - 48

    for s_i, st in enumerate(steps):
        cx = hw_x + 20 + s_i * (card_w + 30)
        draw.rounded_rectangle([(cx, card_start_y), (cx + card_w, card_start_y + card_h)], radius=6, fill="#0F172A", outline=st["color"], width=2)
        # Cabecera de la tarjeta
        draw.rectangle([(cx + 1, card_start_y + 1), (cx + card_w - 1, card_start_y + 24)], fill="#1E293B")
        draw.text((cx + 10, card_start_y + 6), st["tag"], font=_get_font(9, bold=True, mono=True), fill=st["color"])

        draw.text((cx + 10, card_start_y + 32), st["title"], font=f_h3, fill="#FFFFFF")
        # Descripción con salto de línea limpio
        draw.text((cx + 10, card_start_y + 54), st["desc"][:52], font=f_micro, fill="#CBD5E1")
        draw.text((cx + 10, card_start_y + 70), st["desc"][52:108], font=f_micro, fill="#CBD5E1")
        if len(st["desc"]) > 108:
            draw.text((cx + 10, card_start_y + 86), st["desc"][108:160], font=f_micro, fill="#94A3B8")

        # Flecha de flujo horizontal hacia el siguiente paso
        if s_i < 3:
            arrow_start_x = cx + card_w + 6
            arrow_end_x = arrow_start_x + 18
            arrow_y = card_start_y + card_h // 2
            draw.line([(arrow_start_x, arrow_y), (arrow_end_x, arrow_y)], fill="#00D2FE", width=3)
            draw.polygon([(arrow_end_x - 4, arrow_y - 5), (arrow_end_x + 4, arrow_y), (arrow_end_x - 4, arrow_y + 5)], fill="#00D2FE")

    out = io.BytesIO()
    img.save(out, format="PNG", quality=95)
    return out.getvalue()


# =============================================================================
# MODO 2: DIAGRAMA TÉCNICO FORMAL DE BLOQUES Y TOPOLOGÍA DE RED MODULAR
# =============================================================================
def _render_technical_block_diagram(payload: Dict[str, Any]) -> bytes:
    meta = payload.get("metadata", {})
    items = payload.get("items", [])
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    project = meta.get("project", "Infraestructura IA On-Premise")
    quote_id = meta.get("quote_id", "SCJ2926-A01")

    W, H = 1800, 1050
    # Fondo técnico formal de ingeniería (Blueprint oscuro de ingeniería)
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

    # Cuadrícula técnica Blueprint milimétrica
    for x in range(0, W, 25):
        draw.line([(x, 0), (x, H)], fill="#0B1E38", width=1)
    for y in range(0, H, 25):
        draw.line([(0, y), (W, y)], fill="#0B1E38", width=1)

    # 1. Cabecera Formal de Ingeniería MTnet
    draw.rectangle([(0, 0), (W, 85)], fill="#0A1832")
    draw.rectangle([(0, 85), (W, 88)], fill="#0057FE")
    draw.line([(0, 88), (W // 3, 88)], fill="#00D2FE", width=2)

    draw.text((45, 18), "MTnet ≈", font=_get_font(24, bold=True), fill="#0057FE")
    draw.text((165, 20), "DIAGRAMA TÉCNICO DE BLOQUES Y TOPOLOGÍA DE RED MODULAR", font=f_title, fill="#FFFFFF")
    draw.text((165, 50), f"{company.upper()} · {project.upper()} · FOLIO: {quote_id} · PREVENTA DE ARQUITECTURA", font=f_sub, fill="#00D2FE")

    # Badge superior derecho
    badge_x1, badge_y1, badge_x2, badge_y2 = W - 350, 22, W - 45, 62
    draw.rounded_rectangle([(badge_x1, badge_y1), (badge_x2, badge_y2)], radius=6, fill="#1E3A8A", outline="#3B82F6", width=1)
    draw.text((badge_x1 + 14, badge_y1 + 10), "📐 ESQUEMA TÉCNICO L2 / L3 & HPC FABRIC", font=f_kicker, fill="#93C5FD")

    # =========================================================================
    # CAPA 1: RED CORE Y ENLACES INSTITUCIONALES (SUPERIOR)
    # =========================================================================
    net_y = 105
    net_h = 175
    draw.rounded_rectangle([(50, net_y), (W - 50, net_y + net_h)], radius=8, fill="#0B1A33", outline="#1E3A8A", width=2)
    draw.rectangle([(50, net_y), (W - 50, net_y + 26)], fill="#1E3A8A")
    draw.text((65, net_y + 6), "CAPA 1: CONMUTACIÓN CORE TOP-OF-RACK (ToR) & RED DE CAMPUS INSTITUCIONAL", font=_get_font(11, bold=True), fill="#FFFFFF")

    # Nube Red de Campus
    cloud_x, cloud_y, cloud_w, cloud_h = 80, net_y + 45, 260, 110
    draw.rounded_rectangle([(cloud_x, cloud_y), (cloud_x + cloud_w, cloud_y + cloud_h)], radius=12, fill="#172554", outline="#3B82F6", width=2)
    draw.text((cloud_x + 25, cloud_y + 20), "RED DE CAMPUS PJENL", font=f_h3, fill="#FFFFFF")
    draw.text((cloud_x + 25, cloud_y + 45), "Backbone 10G/40G/100G", font=f_micro, fill="#93C5FD")
    draw.text((cloud_x + 25, cloud_y + 65), "VLAN 10: Datos Jurídicos", font=f_micro, fill="#CBD5E1")
    draw.text((cloud_x + 25, cloud_y + 82), "VLAN 20: Inferencia / RAG", font=f_micro, fill="#CBD5E1")

    # Switch Core 1
    sw1_x = 420
    sw_w = 540
    draw.rounded_rectangle([(sw1_x, cloud_y), (sw1_x + sw_w, cloud_y + cloud_h)], radius=6, fill="#0F172A", outline="#00D2FE", width=2)
    draw.rectangle([(sw1_x, cloud_y), (sw1_x + sw_w, cloud_y + 24)], fill="#0369A1")
    draw.text((sw1_x + 12, cloud_y + 5), "DELL S5248F-ON · SWITCH CORE 1 (PRIMARIO)", font=f_kicker, fill="#FFFFFF")
    draw.text((sw1_x + 14, cloud_y + 34), "• 24× 25GbE SFP28 Downlinks hacia Servidores / Nodos", font=f_body, fill="#E2E8F0")
    draw.text((sw1_x + 14, cloud_y + 54), "• 4× 100GbE QSFP28 Uplinks de Conexión Core / Almacenamiento", font=f_body, fill="#E2E8F0")
    draw.text((sw1_x + 14, cloud_y + 74), "• Enlace VLT Inter-Switch Trunk Activo-Activo (200 Gbps)", font=f_body, fill="#F59E0B")

    # Switch Core 2
    sw2_x = sw1_x + sw_w + 60
    draw.rounded_rectangle([(sw2_x, cloud_y), (sw2_x + sw_w, cloud_y + cloud_h)], radius=6, fill="#0F172A", outline="#00D2FE", width=2)
    draw.rectangle([(sw2_x, cloud_y), (sw2_x + sw_w, cloud_y + 24)], fill="#0369A1")
    draw.text((sw2_x + 12, cloud_y + 5), "DELL S5248F-ON · SWITCH CORE 2 (SECUNDARIO / VLT PEER)", font=f_kicker, fill="#FFFFFF")
    draw.text((sw2_x + 14, cloud_y + 34), "• Redundancia Total ToR sin Spanning-Tree Bloqueado", font=f_body, fill="#E2E8F0")
    draw.text((sw2_x + 14, cloud_y + 54), "• Fuentes Redundantes Hot-Swap 550W conectadas a PDUs separadas", font=f_body, fill="#E2E8F0")
    draw.text((sw2_x + 14, cloud_y + 74), "• VRRP / Anycast Gateway para clientes y servicios IA", font=f_body, fill="#10B981")

    # Enlace VLT horizontal entre switches
    draw.line([(sw1_x + sw_w, cloud_y + 50), (sw2_x, cloud_y + 50)], fill="#F59E0B", width=4)
    draw.text((sw1_x + sw_w + 8, cloud_y + 32), "VLT TRUNK", font=f_micro, fill="#F59E0B")

    # Enlace desde Campus a Switches
    draw.line([(cloud_x + cloud_w, cloud_y + 50), (sw1_x, cloud_y + 50)], fill="#3B82F6", width=3)

    # =========================================================================
    # CAPA 2 & 3: BLOQUE MODULAR DE SERVIDOR DE CÓMPUTO IA (CENTRAL)
    # =========================================================================
    srv_y = net_y + net_h + 20
    srv_h = 490
    draw.rounded_rectangle([(50, srv_y), (W - 50, srv_y + srv_h)], radius=8, fill="#0B1A33", outline="#2563EB", width=2)
    draw.rectangle([(50, srv_y), (W - 50, srv_y + 26)], fill="#1E40AF")
    draw.text((65, srv_y + 6), "CAPA 2 & 3: ARQUITECTURA MODULAR DEL SERVIDOR DELL POWEREDGE XE7745 (4U) & SUBSISTEMA DE BUS PCIE GEN 5", font=_get_font(11, bold=True), fill="#FFFFFF")

    # Módulo de Red del Servidor (LACP Dual NIC)
    nic_x, nic_y, nic_w, nic_h = 80, srv_y + 45, 340, 95
    draw.rounded_rectangle([(nic_x, nic_y), (nic_x + nic_w, nic_y + nic_h)], radius=6, fill="#0F172A", outline="#38BDF8", width=1)
    draw.text((nic_x + 12, nic_y + 8), "INTERFAZ DE RED DEL SERVIDOR", font=f_kicker, fill="#38BDF8")
    draw.text((nic_x + 12, nic_y + 28), "• Dual-Port 25GbE SFP28 PCIe Adapter", font=f_micro, fill="#FFFFFF")
    draw.text((nic_x + 12, nic_y + 46), "• LACP Bonding (Activo/Activo) hacia Core", font=f_micro, fill="#E2E8F0")
    draw.text((nic_x + 12, nic_y + 64), "• OOB Management: iDRAC10 Dedicated 1GbE", font=f_micro, fill="#F59E0B")

    # Módulo de Procesamiento Central (2x AMD EPYC 9655)
    cpu_b_x = nic_x
    cpu_b_y = nic_y + nic_h + 15
    cpu_b_w = nic_w
    cpu_b_h = 295
    draw.rounded_rectangle([(cpu_b_x, cpu_b_y), (cpu_b_x + cpu_b_w, cpu_b_y + cpu_b_h)], radius=6, fill="#0F172A", outline="#F59E0B", width=2)
    draw.rectangle([(cpu_b_x, cpu_b_y), (cpu_b_x + cpu_b_w, cpu_b_y + 24)], fill="#78350F")
    draw.text((cpu_b_x + 12, cpu_b_y + 5), "SUBSISTEMA DE PROCESAMIENTO (CPU)", font=f_kicker, fill="#FEF3C7")
    draw.text((cpu_b_x + 14, cpu_b_y + 36), "SOCKET 1: AMD EPYC 9655", font=f_h3, fill="#FDE68A")
    draw.text((cpu_b_x + 14, cpu_b_y + 56), "96 Núcleos / 192 Hilos · 384MB L3 · 400W", font=f_micro, fill="#CBD5E1")

    draw.line([(cpu_b_x + 14, cpu_b_y + 80), (cpu_b_x + cpu_b_w - 14, cpu_b_y + 80)], fill="#374151", width=1)

    draw.text((cpu_b_x + 14, cpu_b_y + 96), "SOCKET 2: AMD EPYC 9655", font=f_h3, fill="#FDE68A")
    draw.text((cpu_b_x + 14, cpu_b_y + 116), "96 Núcleos / 192 Hilos · 384MB L3 · 400W", font=f_micro, fill="#CBD5E1")

    draw.line([(cpu_b_x + 14, cpu_b_y + 140), (cpu_b_x + cpu_b_w - 14, cpu_b_y + 140)], fill="#374151", width=1)

    draw.text((cpu_b_x + 14, cpu_b_y + 156), "TOTAL DE CAPACIDAD DE CÓMPUTO:", font=f_kicker, fill="#38BDF8")
    draw.text((cpu_b_x + 14, cpu_b_y + 176), "• 192 Cores Físicos / 384 VCPUs", font=f_micro, fill="#FFFFFF")
    draw.text((cpu_b_x + 14, cpu_b_y + 196), "• 768 GB DDR5-6400 ECC (12× 64GB)", font=f_micro, fill="#FFFFFF")
    draw.text((cpu_b_x + 14, cpu_b_y + 216), "• Enlace Inter-Socket AMD Infinity Fabric", font=f_micro, fill="#94A3B8")
    draw.text((cpu_b_x + 14, cpu_b_y + 236), "• 128 Líneas PCIe Gen 5 Directas por Socket", font=f_micro, fill="#94A3B8")
    draw.text((cpu_b_x + 14, cpu_b_y + 258), "• BOSS-N1: 2× M.2 NVMe RAID 1 (SO / Boot)", font=f_micro, fill="#10B981")

    # Módulo de Bus PCIe Gen 5 Conmutado y Aceleración GPU (Centro y Derecha)
    pcie_x = cpu_b_x + cpu_b_w + 35
    pcie_y = nic_y
    pcie_w = W - 50 - pcie_x - 30
    pcie_h = srv_h - 60
    draw.rounded_rectangle([(pcie_x, pcie_y), (pcie_x + pcie_w, pcie_y + pcie_h)], radius=6, fill="#0F172A", outline="#10B981", width=2)
    draw.rectangle([(pcie_x, pcie_y), (pcie_x + pcie_w, pcie_y + 24)], fill="#064E3B")
    draw.text((pcie_x + 12, pcie_y + 5), "POOL DE ACELERADORES GRÁFICOS NVIDIA GPU & MATRIZ DE ALMACENAMIENTO NVMe DIRECT-ATTACH", font=f_kicker, fill="#A7F3D0")

    # Bloques de las 4 GPUs
    gpu_box_w = (pcie_w - 50) // 2
    gpu_box_h = 135
    for gi in range(4):
        gx = pcie_x + 20 + (gi % 2) * (gpu_box_w + 15)
        gy = pcie_y + 40 + (gi // 2) * (gpu_box_h + 15)
        draw.rounded_rectangle([(gx, gy), (gx + gpu_box_w, gy + gpu_box_h)], radius=6, fill="#022C22", outline="#059669", width=2)
        draw.text((gx + 12, gy + 10), f"NVIDIA RTX PRO 6000 GPU #{gi+1}", font=f_h3, fill="#FFFFFF")
        draw.text((gx + 12, gy + 32), "• 96 GB VRAM GDDR7 con ECC (1,792 GB/s Bandwidth)", font=f_micro, fill="#6EE7B7")
        draw.text((gx + 12, gy + 50), "• 18,176 CUDA Cores · 568 Tensor Cores Gen 5", font=f_micro, fill="#E2E8F0")
        draw.text((gx + 12, gy + 68), "• Interfaz PCIe 5.0 x16 (64 GB/s por dirección)", font=f_micro, fill="#E2E8F0")
        draw.text((gx + 12, gy + 86), "• Inferencia Multimodal: PaddleOCR + LLMs 70B+", font=f_micro, fill="#38BDF8")
        draw.text((gx + 12, gy + 106), "• Aceleración de Embeddings & Milvus CAGRA", font=f_micro, fill="#FDE68A")

    # Bloque de Almacenamiento NVMe Gen 5
    nvme_y = pcie_y + 2 * (gpu_box_h + 15) + 35
    nvme_h = pcie_h - (nvme_y - pcie_y) - 15
    draw.rounded_rectangle([(pcie_x + 20, nvme_y), (pcie_x + pcie_w - 20, nvme_y + nvme_h)], radius=6, fill="#172554", outline="#0284C7", width=2)
    draw.text((pcie_x + 35, nvme_y + 10), "MATRIZ DE DISCOS LOCALES: 12× NVMe E3.S GEN 5 HOT-SWAP (92.16 TB TOTAL)", font=_get_font(11, bold=True), fill="#38BDF8")
    draw.text((pcie_x + 35, nvme_y + 32), "• Lectura Secuencial: >14,000 MB/s por bahía · Bus Directo conectado a líneas PCIe de AMD EPYC", font=f_body, fill="#FFFFFF")
    draw.text((pcie_x + 35, nvme_y + 52), "• Pool de Ingesta para millones de fojas judiciales, vectores Milvus y checkpoints de pesos LLM en disco local ultra-rápido.", font=f_micro, fill="#CBD5E1")

    # Líneas de bus entre componentes
    # Conexión NIC hacia Switches Core
    draw.line([(nic_x + nic_w // 2, srv_y), (nic_x + nic_w // 2, net_y + net_h)], fill="#00D2FE", width=3)
    draw.text((nic_x + nic_w // 2 + 6, srv_y - 12), "2× 25GbE LACP UPLINK", font=f_micro, fill="#00D2FE")

    # =========================================================================
    # CAPA 4: STACK DE SOFTWARE, MIDDLEWARE Y ORQUESTACIÓN (BASE HORIZONTAL)
    # =========================================================================
    app_y = srv_y + srv_h + 18
    app_h = H - app_y - 16
    draw.rounded_rectangle([(50, app_y), (W - 50, app_y + app_h)], radius=8, fill="#0B1A33", outline="#1E3A8A", width=2)
    draw.rectangle([(50, app_y), (W - 50, app_y + 24)], fill="#1E3A8A")
    draw.text((65, app_y + 5), "CAPA 4: MIDDLEWARE DE INTELIGENCIA ARTIFICIAL, MICROSERVICIOS NVIDIA NIM Y CONSUMO INSTITUCIONAL", font=_get_font(11, bold=True), fill="#FFFFFF")

    sw_blocks = [
        ("NVIDIA NIM Ingestion", "PaddleOCR & Text Extraction\nConversión a Markdown estructurado\nThroughput: >1,000 pág/min"),
        ("Milvus Enterprise DB", "Base de Datos Vectorial 48M SLA\nIndexación GPU CAGRA / HNSW\nBúsqueda semántica <10ms"),
        ("Inferencia LLM 70B+", "NVIDIA NeMo & TensorRT-LLM\nLlama 3.1 70B/405B Air-Gapped\nTTFT <2 seg · Soberanía Total"),
        ("Plataforma RAG Judicial", "APIs REST documentadas\nIntegración con ERP/Sistemas PJENL\nAsistencia en Dictámenes Judiciales"),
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
