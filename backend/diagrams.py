"""
Generador de Diagramas y Renders Visuales de Arquitectura de Infraestructura MTnet (diagrams.py)
Genera diagramas técnicos y visuales de alta resolución (1800 x 1050 px) en tres estilos bautizados:

1. 'hyperrealistic': 🖼️ Render Hiperrealista de Datacenter (Hardware Dominante a Gran Escala con Chasis 4U,
   Switches Core 100G y Pipeline de Software en la Base).
2. 'technical': 📐 Diagrama Técnico de Ingeniería (Topología L2/L3, Bus Modular PCIe Gen 5 y Matrix de Componentes).
3. 'conceptual': 📊 Diagrama Conceptual por Capas (Estilo Dell Enterprise con Franjas Pastel, Cuadritos con Profundidad,
   Frontales de Equipos y Leyenda de Conexiones).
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


def generate_architecture_diagram(payload: Dict[str, Any], mode: str = "conceptual") -> bytes:
    """
    Genera la imagen del diagrama de arquitectura según el estilo solicitado:
    - 'hyperrealistic': 🖼️ Render Hiperrealista de Datacenter (Hardware Dominante).
    - 'technical' o 'block': 📐 Diagrama Técnico de Ingeniería (Topología y Arquitectura Modular).
    - 'conceptual' o 'layered': 📊 Diagrama Conceptual por Capas (Estilo Dell Enterprise con franjas pastel).
    Devuelve los bytes en formato PNG (1800 x 1050 px).
    """
    clean_mode = str(mode or "conceptual").lower().strip()

    if clean_mode == "hyperrealistic":
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if api_key:
            prompt = generate_hyperrealistic_prompt(payload)
            img_bytes = _call_imagen_api(prompt, api_key)
            if img_bytes:
                return img_bytes
        return _render_hyperrealistic_hardware_diagram(payload)
    elif clean_mode in ("technical", "block"):
        return _render_technical_block_diagram(payload)
    else:
        # Por defecto o cuando se elige conceptual
        return _render_conceptual_layered_diagram(payload)


# =============================================================================
# MODO 1: RENDER HIPERREALISTA DE HARDWARE DE DATACENTER (HARDWARE ACTOR PRINCIPAL)
# =============================================================================
def _render_hyperrealistic_hardware_diagram(payload: Dict[str, Any]) -> bytes:
    meta = payload.get("metadata", {})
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

    grid_color = "#0E1829"
    for x in range(0, W, 36):
        draw.line([(x, 0), (x, H)], fill=grid_color, width=1)
    for y in range(0, H, 36):
        draw.line([(0, y), (W, y)], fill=grid_color, width=1)

    draw.rectangle([(0, 0), (W, 88)], fill="#0D1527")
    draw.rectangle([(0, 88), (W, 91)], fill="#0057FE")
    draw.line([(0, 91), (W // 3, 91)], fill="#00D2FE", width=2)

    draw.text((45, 20), "MTnet ≈", font=_get_font(24, bold=True), fill="#0057FE")
    draw.text((165, 22), "ARQUITECTURA DE INFRAESTRUCTURA Y TOPOLOGÍA DE IA ON-PREMISE", font=f_title, fill="#FFFFFF")
    draw.text((165, 52), f"{company.upper()} · {project.upper()} · FOLIO: {quote_id}", font=f_sub, fill="#00D2FE")

    badge_x1, badge_y1, badge_x2, badge_y2 = W - 370, 22, W - 45, 64
    draw.rounded_rectangle([(badge_x1, badge_y1), (badge_x2, badge_y2)], radius=6, fill="#0057FE")
    draw.text((badge_x1 + 16, badge_y1 + 10), "TOPOLOGÍA HIGH-PERFORMANCE COMPUTING (HPC)", font=_get_font(11, bold=True), fill="#FFFFFF")

    hw_x = 55
    hw_w = W - 110

    # SWITCH CORE 1
    sw1_y = 108
    sw1_h = 72
    draw.rounded_rectangle([(hw_x, sw1_y), (hw_x + hw_w, sw1_y + sw1_h)], radius=6, fill="#111827", outline="#374151", width=2)
    for vx in range(hw_x + 10, hw_x + 90, 6):
        draw.line([(vx, sw1_y + 14), (vx, sw1_y + sw1_h - 14)], fill="#1F2937", width=2)
    draw.text((hw_x + 105, sw1_y + 14), "SWITCH CORE 1 (1U) · DELL S5248F-ON (OS10 ENTERPRISE)", font=f_h3, fill="#F3F4F6")
    draw.text((hw_x + 105, sw1_y + 38), "24× 25GbE SFP28 + 4× 100GbE QSFP28 Uplink · Enrutamiento L2/L3 Wire-Speed · Fuentes Redundantes Hot-Swap 550W", font=f_micro, fill="#9CA3AF")

    p_start_x = hw_x + 820
    for p_col in range(12):
        px = p_start_x + p_col * 24
        draw.rectangle([(px, sw1_y + 18), (px + 18, sw1_y + 36)], fill="#0B132B", outline="#4B5563", width=1)
        draw.rectangle([(px, sw1_y + 40), (px + 18, sw1_y + 58)], fill="#0B132B", outline="#4B5563", width=1)
        draw.ellipse([(px + 6, sw1_y + 12), (px + 11, sw1_y + 17)], fill="#10B981")
        draw.ellipse([(px + 6, sw1_y + 60), (px + 11, sw1_y + 65)], fill="#10B981")

    q_start_x = p_start_x + 12 * 24 + 30
    for q_i in range(4):
        qx = q_start_x + q_i * 48
        draw.rectangle([(qx, sw1_y + 20), (qx + 40, sw1_y + 54)], fill="#0369A1", outline="#38BDF8", width=1)
        draw.text((qx + 5, sw1_y + 28), "100G", font=f_micro, fill="#FFFFFF")
        draw.ellipse([(qx + 16, sw1_y + 10), (qx + 23, sw1_y + 17)], fill="#00D2FE")

    psu_x = hw_x + hw_w - 230
    draw.rectangle([(psu_x, sw1_y + 12), (hw_x + hw_w - 15, sw1_y + sw1_h - 12)], fill="#1F2937", outline="#475569", width=1)
    draw.text((psu_x + 12, sw1_y + 20), "MGMT OOB · 1GbE", font=f_micro, fill="#F59E0B")
    draw.text((psu_x + 12, sw1_y + 40), "PSU 1 & 2 · OK (208V)", font=f_micro, fill="#10B981")

    # SWITCH CORE 2
    sw2_y = sw1_y + sw1_h + 10
    sw2_h = 72
    draw.rounded_rectangle([(hw_x, sw2_y), (hw_x + hw_w, sw2_y + sw2_h)], radius=6, fill="#111827", outline="#374151", width=2)
    for vx in range(hw_x + 10, hw_x + 90, 6):
        draw.line([(vx, sw2_y + 14), (vx, sw2_y + sw2_h - 14)], fill="#1F2937", width=2)
    draw.text((hw_x + 105, sw2_y + 14), "SWITCH CORE 2 (1U) · DELL S5248F-ON (OS10 ENTERPRISE)", font=f_h3, fill="#F3F4F6")
    draw.text((hw_x + 105, sw2_y + 38), "VLT / MLAG Inter-Switch Trunk · Enlace Activo-Activo de Cero Latencia · Redundancia Total ToR", font=f_micro, fill="#9CA3AF")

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

    vlt_x = q_start_x + 3 * 48 + 20
    draw.line([(vlt_x, sw1_y + 54), (vlt_x, sw2_y + 20)], fill="#F59E0B", width=3)
    draw.text((vlt_x + 8, sw1_y + sw1_h + 1), "2× 100G VLT TRUNK", font=f_micro, fill="#F59E0B")

    # SERVIDOR DELL POWEREDGE XE7745
    srv_y = sw2_y + sw2_h + 20
    srv_h = 445

    draw.rounded_rectangle([(hw_x, srv_y), (hw_x + hw_w, srv_y + srv_h)], radius=8, fill="#0C1220", outline="#2563EB", width=3)
    draw.rectangle([(hw_x, srv_y), (hw_x + 24, srv_y + srv_h)], fill="#1E293B", outline="#475569", width=1)
    draw.rectangle([(hw_x + hw_w - 24, srv_y), (hw_x + hw_w, srv_y + srv_h)], fill="#1E293B", outline="#475569", width=1)
    for ey in range(srv_y + 25, srv_y + srv_h - 20, 60):
        draw.ellipse([(hw_x + 6, ey), (hw_x + 18, ey + 12)], fill="#0B132B", outline="#94A3B8")
        draw.ellipse([(hw_x + hw_w - 18, ey), (hw_x + hw_w - 6, ey + 12)], fill="#0B132B", outline="#94A3B8")

    bezel_top_y = srv_y + 8
    draw.rectangle([(hw_x + 32, bezel_top_y), (hw_x + hw_w - 32, bezel_top_y + 44)], fill="#162139", outline="#1E40AF", width=1)
    draw.text((hw_x + 48, bezel_top_y + 12), "SERVIDOR DE ALTO DESEMPEÑO E IA: DELL POWEREDGE XE7745 (4U CHASSIS) · SKU: 210-BNYH", font=f_h2, fill="#FFFFFF")

    idrac_w = 260
    idrac_x = hw_x + hw_w - 32 - idrac_w - 15
    draw.rounded_rectangle([(idrac_x, bezel_top_y + 6), (idrac_x + idrac_w, bezel_top_y + 38)], radius=4, fill="#0369A1", outline="#38BDF8", width=1)
    draw.text((idrac_x + 12, bezel_top_y + 14), "● iDRAC10 ENTERPRISE · OK", font=f_kicker, fill="#FFFFFF")

    st_x = hw_x + 40
    st_y = bezel_top_y + 55
    st_w = 460
    st_h = srv_h - 75
    draw.rounded_rectangle([(st_x, st_y), (st_x + st_w, st_y + st_h)], radius=6, fill="#0F172A", outline="#1E293B", width=2)
    draw.rectangle([(st_x, st_y), (st_x + st_w, st_y + 32)], fill="#1E293B")
    draw.text((st_x + 14, st_y + 8), "ALMACENAMIENTO NVMe E3.S GEN 5 (HOT-SWAP)", font=_get_font(11, bold=True), fill="#00D2FE")
    draw.text((st_x + 14, st_y + 40), "12× SSD NVMe 7.68 TB (92.16 TB Brutos) · Bus Directo PCIe 5.0", font=f_micro, fill="#94A3B8")

    bay_start_y = st_y + 64
    for b_row in range(6):
        for b_col in range(2):
            bx = st_x + 14 + b_col * 218
            by = bay_start_y + b_row * 48
            draw.rounded_rectangle([(bx, by), (bx + 208, by + 40)], radius=4, fill="#1E293B", outline="#475569", width=1)
            draw.rectangle([(bx + 4, by + 4), (bx + 18, by + 36)], fill="#334155", outline="#64748B", width=1)
            b_num = b_row * 2 + b_col + 1
            draw.text((bx + 26, by + 8), f"BAY #{b_num:02d} · 7.68 TB NVMe", font=f_micro, fill="#FFFFFF")
            draw.text((bx + 26, by + 22), "PCIe 5.0 x4 · 14,000 MB/s", font=_get_font(8, mono=True), fill="#94A3B8")
            draw.ellipse([(bx + 192, by + 16), (bx + 198, by + 22)], fill="#10B981")

    boss_y = st_y + st_h - 44
    draw.rounded_rectangle([(st_x + 14, boss_y), (st_x + st_w - 14, boss_y + 34)], radius=4, fill="#0B132B", outline="#38BDF8", width=1)
    draw.text((st_x + 24, boss_y + 10), "BOOT CONTROLLER: BOSS-N1 (2× M.2 NVMe 480GB RAID 1 OS)", font=f_micro, fill="#38BDF8")

    cpu_x = st_x + st_w + 20
    cpu_y = st_y
    cpu_w = 410
    cpu_h = st_h
    draw.rounded_rectangle([(cpu_x, cpu_y), (cpu_x + cpu_w, cpu_y + cpu_h)], radius=6, fill="#0F172A", outline="#1E293B", width=2)
    draw.rectangle([(cpu_x, cpu_y), (cpu_x + cpu_w, cpu_y + 32)], fill="#1E293B")
    draw.text((cpu_x + 14, cpu_y + 8), "PROCESAMIENTO & MEMORIA DDR5", font=_get_font(11, bold=True), fill="#F59E0B")
    draw.text((cpu_x + 14, cpu_y + 40), "2× AMD EPYC 9655 (192 Cores / 384 Hilos) a 2.60 GHz", font=f_micro, fill="#94A3B8")

    for c_i, c_lbl in enumerate(["CPU 1 · AMD EPYC 9655 (400W)", "CPU 2 · AMD EPYC 9655 (400W)"]):
        cy = cpu_y + 68 + c_i * 115
        draw.rounded_rectangle([(cpu_x + 16, cy), (cpu_x + cpu_w - 16, cy + 96)], radius=6, fill="#451A03", outline="#D97706", width=2)
        for fx in range(cpu_x + 28, cpu_x + cpu_w - 28, 8):
            draw.line([(fx, cy + 24), (fx, cy + 88)], fill="#92400E", width=3)
        draw.text((cpu_x + 28, cy + 6), c_lbl, font=f_micro, fill="#FEF3C7")
        draw.rectangle([(cpu_x + 110, cy + 32), (cpu_x + cpu_w - 110, cy + 80)], fill="#78350F", outline="#F59E0B")
        draw.text((cpu_x + 120, cy + 42), "96 CORES / 192 THREADS", font=f_micro, fill="#FFFFFF")
        draw.text((cpu_x + 128, cy + 58), "384 MB L3 CACHE", font=_get_font(8, mono=True), fill="#FDE68A")

    ram_y = cpu_y + cpu_h - 68
    draw.rounded_rectangle([(cpu_x + 16, ram_y), (cpu_x + cpu_w - 16, ram_y + 54)], radius=4, fill="#1E293B", outline="#475569", width=1)
    draw.text((cpu_x + 26, ram_y + 8), "CANALES DE MEMORIA DDR5-6400 ECC:", font=f_micro, fill="#38BDF8")
    draw.text((cpu_x + 26, ram_y + 28), "768 GB RAM (12× 64GB RDIMM) · 460 GB/s Ancho de Banda", font=f_body, fill="#FFFFFF")

    gpu_x = cpu_x + cpu_w + 20
    gpu_y = st_y
    gpu_w = hw_x + hw_w - 40 - gpu_x
    gpu_h = st_h
    draw.rounded_rectangle([(gpu_x, gpu_y), (gpu_x + gpu_w, gpu_y + gpu_h)], radius=6, fill="#0F172A", outline="#10B981", width=2)
    draw.rectangle([(gpu_x, gpu_y), (gpu_x + gpu_w, gpu_y + 32)], fill="#064E3B")
    draw.text((gpu_x + 14, gpu_y + 8), "ACELERACIÓN IA: 4× NVIDIA RTX PRO 6000 SERVER EDITION", font=_get_font(11, bold=True), fill="#6EE7B7")
    draw.text((gpu_x + 14, gpu_y + 40), "384 GB VRAM Total · Arquitectura Blackwell / Ada · 4× PCIe Gen 5 x16", font=f_micro, fill="#A7F3D0")

    card_gap = (gpu_h - 110) // 4
    for g_i in range(4):
        gy = gpu_y + 64 + g_i * card_gap
        gh = card_gap - 10
        draw.rounded_rectangle([(gpu_x + 16, gy), (gpu_x + gpu_w - 16, gy + gh)], radius=6, fill="#022C22", outline="#059669", width=2)
        fan1_cx, fan1_cy = gpu_x + 80, gy + gh // 2
        fan2_cx, fan2_cy = gpu_x + 200, gy + gh // 2
        for fcx, fcy in [(fan1_cx, fan1_cy), (fan2_cx, fan2_cy)]:
            draw.ellipse([(fcx - 22, fcy - 22), (fcx + 22, fcy + 22)], fill="#064E3B", outline="#34D399", width=2)
            for ang in range(0, 360, 45):
                rad = math.radians(ang)
                ax = fcx + int(16 * math.cos(rad))
                ay = fcy + int(16 * math.sin(rad))
                draw.line([(fcx, fcy), (ax, ay)], fill="#10B981", width=2)

        draw.text((gpu_x + 250, gy + 12), f"GPU #{g_i+1} · NVIDIA RTX PRO 6000 (96 GB GDDR7 ECC)", font=f_h3, fill="#FFFFFF")
        draw.text((gpu_x + 250, gy + 32), "1,914 TFLOPS FP8 IA · Dual Blower Active Thermal System", font=f_micro, fill="#6EE7B7")
        draw.ellipse([(gpu_x + gpu_w - 38, gy + gh // 2 - 4), (gpu_x + gpu_w - 30, gy + gh // 2 + 4)], fill="#10B981")

    nvl_y = gpu_y + gpu_h - 38
    draw.rounded_rectangle([(gpu_x + 16, nvl_y), (gpu_x + gpu_w - 16, nvl_y + 28)], radius=4, fill="#1E293B", outline="#F59E0B", width=1)
    draw.text((gpu_x + 30, nvl_y + 8), "INTERCONEXIÓN GPU: DUAL PCIE 5.0 FABRIC + SOPORTE RUN:AI AIR-GAPPED", font=f_micro, fill="#FBBF24")

    c1_x = q_start_x + 20
    c2_x = q_start_x + 68
    draw.line([(c1_x, sw2_y + sw2_h), (c1_x, srv_y)], fill="#00D2FE", width=3)
    draw.line([(c2_x, sw2_y + sw2_h), (c2_x, srv_y)], fill="#38BDF8", width=3)
    draw.text((c1_x - 145, srv_y - 14), "TRUNK 100GbE QSFP28 SR4", font=f_micro, fill="#00D2FE")

    base_y = srv_y + srv_h + 18
    base_h = H - base_y - 18
    draw.rounded_rectangle([(hw_x, base_y), (hw_x + hw_w, base_y + base_h)], radius=8, fill="#0D1527", outline="#1E293B", width=2)
    draw.rectangle([(hw_x, base_y), (hw_x + hw_w, base_y + 28)], fill="#1E293B")
    draw.text((hw_x + 20, base_y + 6), "ARQUITECTURA DE SOFTWARE · PIPELINE RAG & BASE VECTORIAL MILVUS (FLUJO DE PROCESAMIENTO ON-PREMISE)", font=_get_font(11, bold=True), fill="#00D2FE")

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
        draw.rectangle([(cx + 1, card_start_y + 1), (cx + card_w - 1, card_start_y + 24)], fill="#1E293B")
        draw.text((cx + 10, card_start_y + 6), st["tag"], font=_get_font(9, bold=True, mono=True), fill=st["color"])
        draw.text((cx + 10, card_start_y + 32), st["title"], font=f_h3, fill="#FFFFFF")
        draw.text((cx + 10, card_start_y + 54), st["desc"][:52], font=f_micro, fill="#CBD5E1")
        draw.text((cx + 10, card_start_y + 70), st["desc"][52:108], font=f_micro, fill="#CBD5E1")
        if len(st["desc"]) > 108:
            draw.text((cx + 10, card_start_y + 86), st["desc"][108:160], font=f_micro, fill="#94A3B8")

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
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    project = meta.get("project", "Infraestructura IA On-Premise")
    quote_id = meta.get("quote_id", "SCJ2926-A01")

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
    draw.text((cloud_x + 25, cloud_y + 20), "RED DE CAMPUS PJENL", font=f_h3, fill="#FFFFFF")
    draw.text((cloud_x + 25, cloud_y + 45), "Backbone 10G/40G/100G", font=f_micro, fill="#93C5FD")
    draw.text((cloud_x + 25, cloud_y + 65), "VLAN 10: Datos Jurídicos", font=f_micro, fill="#CBD5E1")
    draw.text((cloud_x + 25, cloud_y + 82), "VLAN 20: Inferencia / RAG", font=f_micro, fill="#CBD5E1")

    sw1_x = 420
    sw_w = 540
    draw.rounded_rectangle([(sw1_x, cloud_y), (sw1_x + sw_w, cloud_y + cloud_h)], radius=6, fill="#0F172A", outline="#00D2FE", width=2)
    draw.rectangle([(sw1_x, cloud_y), (sw1_x + sw_w, cloud_y + 24)], fill="#0369A1")
    draw.text((sw1_x + 12, cloud_y + 5), "DELL S5248F-ON · SWITCH CORE 1 (PRIMARIO)", font=f_kicker, fill="#FFFFFF")
    draw.text((sw1_x + 14, cloud_y + 34), "• 24× 25GbE SFP28 Downlinks hacia Servidores / Nodos", font=f_body, fill="#E2E8F0")
    draw.text((sw1_x + 14, cloud_y + 54), "• 4× 100GbE QSFP28 Uplinks de Conexión Core / Almacenamiento", font=f_body, fill="#E2E8F0")
    draw.text((sw1_x + 14, cloud_y + 74), "• Enlace VLT Inter-Switch Trunk Activo-Activo (200 Gbps)", font=f_body, fill="#F59E0B")

    sw2_x = sw1_x + sw_w + 60
    draw.rounded_rectangle([(sw2_x, cloud_y), (sw2_x + sw_w, cloud_y + cloud_h)], radius=6, fill="#0F172A", outline="#00D2FE", width=2)
    draw.rectangle([(sw2_x, cloud_y), (sw2_x + sw_w, cloud_y + 24)], fill="#0369A1")
    draw.text((sw2_x + 12, cloud_y + 5), "DELL S5248F-ON · SWITCH CORE 2 (SECUNDARIO / VLT PEER)", font=f_kicker, fill="#FFFFFF")
    draw.text((sw2_x + 14, cloud_y + 34), "• Redundancia Total ToR sin Spanning-Tree Bloqueado", font=f_body, fill="#E2E8F0")
    draw.text((sw2_x + 14, cloud_y + 54), "• Fuentes Redundantes Hot-Swap 550W conectadas a PDUs separadas", font=f_body, fill="#E2E8F0")
    draw.text((sw2_x + 14, cloud_y + 74), "• VRRP / Anycast Gateway para clientes y servicios IA", font=f_body, fill="#10B981")

    draw.line([(sw1_x + sw_w, cloud_y + 50), (sw2_x, cloud_y + 50)], fill="#F59E0B", width=4)
    draw.text((sw1_x + sw_w + 8, cloud_y + 32), "VLT TRUNK", font=f_micro, fill="#F59E0B")
    draw.line([(cloud_x + cloud_w, cloud_y + 50), (sw1_x, cloud_y + 50)], fill="#3B82F6", width=3)

    # CAPA 2 & 3: CÓMPUTO & SUBSISTEMA PCIE
    srv_y = net_y + net_h + 20
    srv_h = 490
    draw.rounded_rectangle([(50, srv_y), (W - 50, srv_y + srv_h)], radius=8, fill="#0B1A33", outline="#2563EB", width=2)
    draw.rectangle([(50, srv_y), (W - 50, srv_y + 26)], fill="#1E40AF")
    draw.text((65, srv_y + 6), "CAPA 2 & 3: ARQUITECTURA MODULAR DEL SERVIDOR DELL POWEREDGE XE7745 (4U) & SUBSISTEMA DE BUS PCIE GEN 5", font=_get_font(11, bold=True), fill="#FFFFFF")

    nic_x, nic_y, nic_w, nic_h = 80, srv_y + 45, 340, 95
    draw.rounded_rectangle([(nic_x, nic_y), (nic_x + nic_w, nic_y + nic_h)], radius=6, fill="#0F172A", outline="#38BDF8", width=1)
    draw.text((nic_x + 12, nic_y + 8), "INTERFAZ DE RED DEL SERVIDOR", font=f_kicker, fill="#38BDF8")
    draw.text((nic_x + 12, nic_y + 28), "• Dual-Port 25GbE SFP28 PCIe Adapter", font=f_micro, fill="#FFFFFF")
    draw.text((nic_x + 12, nic_y + 46), "• LACP Bonding (Activo/Activo) hacia Core", font=f_micro, fill="#E2E8F0")
    draw.text((nic_x + 12, nic_y + 64), "• OOB Management: iDRAC10 Dedicated 1GbE", font=f_micro, fill="#F59E0B")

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

    pcie_x = cpu_b_x + cpu_b_w + 35
    pcie_y = nic_y
    pcie_w = W - 50 - pcie_x - 30
    pcie_h = srv_h - 60
    draw.rounded_rectangle([(pcie_x, pcie_y), (pcie_x + pcie_w, pcie_y + pcie_h)], radius=6, fill="#0F172A", outline="#10B981", width=2)
    draw.rectangle([(pcie_x, pcie_y), (pcie_x + pcie_w, pcie_y + 24)], fill="#064E3B")
    draw.text((pcie_x + 12, pcie_y + 5), "POOL DE ACELERADORES GRÁFICOS NVIDIA GPU & MATRIZ DE ALMACENAMIENTO NVMe DIRECT-ATTACH", font=f_kicker, fill="#A7F3D0")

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

    nvme_y = pcie_y + 2 * (gpu_box_h + 15) + 35
    nvme_h = pcie_h - (nvme_y - pcie_y) - 15
    draw.rounded_rectangle([(pcie_x + 20, nvme_y), (pcie_x + pcie_w - 20, nvme_y + nvme_h)], radius=6, fill="#172554", outline="#0284C7", width=2)
    draw.text((pcie_x + 35, nvme_y + 10), "MATRIZ DE DISCOS LOCALES: 12× NVMe E3.S GEN 5 HOT-SWAP (92.16 TB TOTAL)", font=_get_font(11, bold=True), fill="#38BDF8")
    draw.text((pcie_x + 35, nvme_y + 32), "• Lectura Secuencial: >14,000 MB/s por bahía · Bus Directo conectado a líneas PCIe de AMD EPYC", font=f_body, fill="#FFFFFF")
    draw.text((pcie_x + 35, nvme_y + 52), "• Pool de Ingesta para millones de fojas judiciales, vectores Milvus y checkpoints de pesos LLM en disco local ultra-rápido.", font=f_micro, fill="#CBD5E1")

    draw.line([(nic_x + nic_w // 2, srv_y), (nic_x + nic_w // 2, net_y + net_h)], fill="#00D2FE", width=3)
    draw.text((nic_x + nic_w // 2 + 6, srv_y - 12), "2× 25GbE LACP UPLINK", font=f_micro, fill="#00D2FE")

    # CAPA 4: MIDDLEWARE IA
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


# =============================================================================
# MODO 3: DIAGRAMA CONCEPTUAL POR CAPAS (ESTILO DELL ENTERPRISE / CAPAS PASTEL)
# =============================================================================
def _render_conceptual_layered_diagram(payload: Dict[str, Any]) -> bytes:
    """
    Renderiza el diagrama conceptual estilizado por capas horizontales con colores pastel suaves,
    cuadritos redondeados con profundidad sutil, frontales de hardware icónicos y caja de conexiones,
    reproduciendo exactamente el estilo y la estructura de la referencia empresarial Dell.
    """
    meta = payload.get("metadata", {})
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    project = meta.get("project", "Infraestructura IA On-Premise")
    quote_id = meta.get("quote_id", "SCJ2926-A01")

    W, H = 1800, 1050
    # Fondo base blanco nítido
    img = Image.new("RGB", (W, H), color="#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_title = _get_font(18, bold=True)
    f_band_title = _get_font(15, bold=True)
    f_card_title = _get_font(12, bold=True)
    f_card_sub = _get_font(10, bold=True)
    f_body = _get_font(10, bold=False)
    f_bold = _get_font(10, bold=True)
    f_micro = _get_font(9, mono=True)
    f_pill = _get_font(10, bold=True)

    # Coordenadas maestras de layout
    left_margin = 210  # Ancho reservado para títulos verticales de las capas
    content_w = 1260
    right_margin_x = left_margin + content_w + 20

    # -------------------------------------------------------------------------
    # 5 FRANJAS HORIZONTALES CON FONDOS PASTEL SUAVES
    # -------------------------------------------------------------------------
    bands = [
        {"y": 10, "h": 125, "bg": "#F8FAFC", "border": "#E2E8F0", "title": "Usuarios y\nAdministración", "color": "#1E3A8A"},
        {"y": 140, "h": 175, "bg": "#E6F7F2", "border": "#A7F3D0", "title": "Capa de Red\n(25/100 GbE)", "color": "#065F46"},
        {"y": 320, "h": 255, "bg": "#E0F2FE", "border": "#BAE6FD", "title": "Capa de Cómputo\n(Servidor IA)", "color": "#0369A1"},
        {"y": 580, "h": 205, "bg": "#FEF3C7", "border": "#FDE68A", "title": "Capa de\nAlmacenamiento\nPrimario NVMe", "color": "#92400E"},
        {"y": 790, "h": 250, "bg": "#F3E8FF", "border": "#E9D5FF", "title": "Capa de Software\n& Pipeline RAG\n(Air-Gapped)", "color": "#6B21A8"},
    ]

    for b in bands:
        by, bh = b["y"], b["h"]
        draw.rectangle([(0, by), (W, by + bh)], fill=b["bg"], outline=b["border"], width=1)
        # Etiqueta de la capa a la izquierda
        ty = by + bh // 2 - 16
        draw.text((32, ty), b["title"], font=f_band_title, fill=b["color"])

    # -------------------------------------------------------------------------
    # LEYENDA DE CONEXIONES (ESQUINA SUPERIOR DERECHA) - CAJA AZUL OSCURA
    # -------------------------------------------------------------------------
    leg_x, leg_y, leg_w, leg_h = W - 310, 16, 290, 155
    # Sombra sutil de la leyenda
    draw.rounded_rectangle([(leg_x + 3, leg_y + 3), (leg_x + leg_w + 3, leg_y + leg_h + 3)], radius=8, fill="#E2E8F0")
    draw.rounded_rectangle([(leg_x, leg_y), (leg_x + leg_w, leg_y + leg_h)], radius=8, fill="#0F172A", outline="#1E293B", width=2)
    draw.text((leg_x + 16, leg_y + 12), "Leyenda de Conexiones", font=_get_font(12, bold=True), fill="#FFFFFF")

    legend_items = [
        ("#2563EB", False, "25 GbE (Datos y Cómputo)"),
        ("#8B5CF6", False, "100 GbE (Interconexión / VLT)"),
        ("#10B981", False, "Gestión (1 GbE iDRAC OOB)"),
        ("#DC2626", False, "Almacenamiento (Bus NVMe Directo)"),
        ("#64748B", True, "Flujo de Inferencia / RAG Judicial"),
    ]

    ly = leg_y + 38
    for l_color, is_dashed, l_text in legend_items:
        if is_dashed:
            for dx in range(leg_x + 16, leg_x + 56, 8):
                draw.line([(dx, ly + 5), (dx + 4, ly + 5)], fill=l_color, width=3)
        else:
            draw.line([(leg_x + 16, ly + 5), (leg_x + 56, ly + 5)], fill=l_color, width=3)
        draw.text((leg_x + 68, ly - 1), l_text, font=f_body, fill="#F1F5F9")
        ly += 22

    # -------------------------------------------------------------------------
    # CAPA 1: USUARIOS Y ADMINISTRACIÓN
    # -------------------------------------------------------------------------
    c1_y = 25
    # Terminal 1: Administración
    t1_x = left_margin + 60
    # Icono Monitor
    draw.rounded_rectangle([(t1_x + 40, c1_y + 8), (t1_x + 110, c1_y + 54)], radius=4, fill="#1E293B", outline="#475569", width=2)
    draw.rectangle([(t1_x + 48, c1_y + 16), (t1_x + 102, c1_y + 46)], fill="#0284C7")
    draw.rectangle([(t1_x + 72, c1_y + 54), (t1_x + 78, c1_y + 64)], fill="#475569")
    draw.rectangle([(t1_x + 60, c1_y + 64), (t1_x + 90, c1_y + 68)], fill="#475569")
    draw.text((t1_x + 10, c1_y + 74), "Administración PJENL", font=f_bold, fill="#0F172A")
    draw.text((t1_x + 16, c1_y + 90), "(iDRAC / OOB 1GbE)", font=f_micro, fill="#64748B")

    # Nube Central: Red Corporativa LAN
    cloud_x = left_margin + 460
    draw.rounded_rectangle([(cloud_x, c1_y + 20), (cloud_x + 240, c1_y + 72)], radius=18, fill="#FFFFFF", outline="#0284C7", width=2)
    draw.text((cloud_x + 36, c1_y + 34), "Red Corporativa LAN", font=f_bold, fill="#0284C7")
    draw.text((cloud_x + 62, c1_y + 50), "Campus PJENL", font=f_micro, fill="#64748B")

    # Terminal 2: Usuarios / Aplicaciones
    t2_x = left_margin + 860
    draw.rounded_rectangle([(t2_x + 40, c1_y + 8), (t2_x + 110, c1_y + 54)], radius=4, fill="#1E293B", outline="#475569", width=2)
    draw.rectangle([(t2_x + 48, c1_y + 16), (t2_x + 102, c1_y + 46)], fill="#10B981")
    draw.rectangle([(t2_x + 72, c1_y + 54), (t2_x + 78, c1_y + 64)], fill="#475569")
    draw.rectangle([(t2_x + 60, c1_y + 64), (t2_x + 90, c1_y + 68)], fill="#475569")
    draw.text((t2_x + 15, c1_y + 74), "Usuarios / Aplicaciones", font=f_bold, fill="#0F172A")
    draw.text((t2_x + 32, c1_y + 90), "(Consumo APIs REST)", font=f_micro, fill="#64748B")

    # -------------------------------------------------------------------------
    # CAPA 2: CAPA DE RED (25/100 GbE) - 2 SWITCHES DELL S5248F-ON
    # -------------------------------------------------------------------------
    c2_y = 158
    sw_card_w = 420
    sw_card_h = 75

    # Switch 1
    sw1_x = left_margin + 60
    # Sombra del switch
    draw.rounded_rectangle([(sw1_x + 2, c2_y + 2), (sw1_x + sw_card_w + 2, c2_y + sw_card_h + 2)], radius=4, fill="#CBD5E1")
    draw.rounded_rectangle([(sw1_x, c2_y), (sw1_x + sw_card_w, c2_y + sw_card_h)], radius=4, fill="#1E293B", outline="#0F172A", width=2)
    # Puertos
    for px in range(sw1_x + 16, sw1_x + 280, 16):
        draw.rectangle([(px, c2_y + 20), (px + 10, c2_y + 36)], fill="#0B132B", outline="#475569", width=1)
        draw.ellipse([(px + 3, c2_y + 12), (px + 7, c2_y + 16)], fill="#10B981")
    # Jaulas 100G
    for qx in range(sw1_x + 300, sw1_x + 390, 24):
        draw.rectangle([(qx, c2_y + 18), (qx + 18, c2_y + 42)], fill="#0369A1", outline="#38BDF8", width=1)
        draw.ellipse([(qx + 6, c2_y + 10), (qx + 12, c2_y + 16)], fill="#00D2FE")
    draw.text((sw1_x + 14, c2_y + 50), "Dell S5248F-ON (Switch 1)", font=f_bold, fill="#F8FAFC")

    # Switch 2
    sw2_x = left_margin + 620
    draw.rounded_rectangle([(sw2_x + 2, c2_y + 2), (sw2_x + sw_card_w + 2, c2_y + sw_card_h + 2)], radius=4, fill="#CBD5E1")
    draw.rounded_rectangle([(sw2_x, c2_y), (sw2_x + sw_card_w, c2_y + sw_card_h)], radius=4, fill="#1E293B", outline="#0F172A", width=2)
    for px in range(sw2_x + 16, sw2_x + 280, 16):
        draw.rectangle([(px, c2_y + 20), (px + 10, c2_y + 36)], fill="#0B132B", outline="#475569", width=1)
        draw.ellipse([(px + 3, c2_y + 12), (px + 7, c2_y + 16)], fill="#10B981")
    for qx in range(sw2_x + 300, sw2_x + 390, 24):
        draw.rectangle([(qx, c2_y + 18), (qx + 18, c2_y + 42)], fill="#0369A1", outline="#38BDF8", width=1)
        draw.ellipse([(qx + 6, c2_y + 10), (qx + 12, c2_y + 16)], fill="#00D2FE")
    draw.text((sw2_x + 14, c2_y + 50), "Dell S5248F-ON (Switch 2)", font=f_bold, fill="#F8FAFC")

    # Enlace VLT horizontal morado entre switches
    vlt_start_x = sw1_x + sw_card_w
    vlt_end_x = sw2_x
    vlt_y = c2_y + 32
    draw.line([(vlt_start_x, vlt_y), (vlt_end_x, vlt_y)], fill="#8B5CF6", width=4)
    # Píldora central morada sobre la línea
    pill_vlt_w = 170
    pill_vlt_x = vlt_start_x + (vlt_end_x - vlt_start_x - pill_vlt_w) // 2
    draw.rounded_rectangle([(pill_vlt_x, vlt_y - 12), (pill_vlt_x + pill_vlt_w, vlt_y + 12)], radius=10, fill="#EDE9FE", outline="#8B5CF6", width=1)
    draw.text((pill_vlt_x + 14, vlt_y - 6), "2 × 100 GbE (VLT Trunk)", font=_get_font(9, bold=True), fill="#6B21A8")

    # Píldora lateral derecha
    p_tor_x = right_margin_x
    p_tor_y = c2_y + 16
    draw.rounded_rectangle([(p_tor_x + 2, p_tor_y + 2), (p_tor_x + 240, p_tor_y + 44)], radius=8, fill="#E2E8F0")
    draw.rounded_rectangle([(p_tor_x, p_tor_y), (p_tor_x + 238, p_tor_y + 42)], radius=8, fill="#E0F2FE", outline="#0284C7", width=1)
    draw.text((p_tor_x + 16, p_tor_y + 8), "Alta Disponibilidad ToR", font=f_bold, fill="#0369A1")
    draw.text((p_tor_x + 16, p_tor_y + 24), "Redundancia Activa L2/L3 Wire-Speed", font=f_micro, fill="#0284C7")

    # Conexiones desde Nube LAN a Switches
    draw.line([(cloud_x + 60, c1_y + 72), (cloud_x + 60, c2_y), (sw1_x + 200, c2_y)], fill="#2563EB", width=2)
    draw.line([(cloud_x + 180, c1_y + 72), (cloud_x + 180, c2_y), (sw2_x + 200, c2_y)], fill="#2563EB", width=2)

    # Conexión Gestión iDRAC verde desde Administración
    draw.line([(t1_x + 75, c1_y + 98), (t1_x + 75, c2_y + 60)], fill="#10B981", width=2)

    # -------------------------------------------------------------------------
    # CAPA 3: CAPA DE CÓMPUTO E INTELIGENCIA ARTIFICIAL (SERVIDOR DELL XE7745)
    # -------------------------------------------------------------------------
    c3_y = 338
    srv_card_w = 980
    srv_card_h = 220
    srv_card_x = left_margin + 60

    # Sombra del servidor
    draw.rounded_rectangle([(srv_card_x + 3, c3_y + 3), (srv_card_x + srv_card_w + 3, c3_y + srv_card_h + 3)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(srv_card_x, c3_y), (srv_card_x + srv_card_w, c3_y + srv_card_h)], radius=8, fill="#FFFFFF", outline="#0284C7", width=2)

    # Píldora superior azul del servidor
    pill_srv_w = 480
    pill_srv_x = srv_card_x + (srv_card_w - pill_srv_w) // 2
    draw.rounded_rectangle([(pill_srv_x, c3_y - 12), (pill_srv_x + pill_srv_w, c3_y + 14)], radius=12, fill="#0057FE", outline="#002781", width=1)
    draw.text((pill_srv_x + 28, c3_y - 6), "Servidor IA Principal · Dell PowerEdge XE7745 (4U)", font=f_card_title, fill="#FFFFFF")

    # Frontal gráfico estilizado del servidor Dell (Bisel de Titanio con textura panal)
    bz_x = srv_card_x + 25
    bz_y = c3_y + 26
    bz_w = srv_card_w - 50
    bz_h = 48
    draw.rounded_rectangle([(bz_x, bz_y), (bz_x + bz_w, bz_y + bz_h)], radius=4, fill="#1E293B", outline="#475569", width=2)
    # Textura hexagonal panal Dell
    for hx in range(bz_x + 14, bz_x + bz_w - 180, 16):
        draw.ellipse([(hx, bz_y + 12), (hx + 10, bz_y + 24)], fill="#0F172A", outline="#334155")
        draw.ellipse([(hx, bz_y + 24), (hx + 10, bz_y + 36)], fill="#0F172A", outline="#334155")
    # Logotipo Dell
    draw.text((bz_x + bz_w // 2 - 25, bz_y + 15), "DELL", font=_get_font(14, bold=True), fill="#FFFFFF")
    # LCD iDRAC10 a la derecha
    draw.rectangle([(bz_x + bz_w - 170, bz_y + 10), (bz_x + bz_w - 15, bz_y + 38)], fill="#0369A1", outline="#38BDF8")
    draw.text((bz_x + bz_w - 160, bz_y + 18), "iDRAC10 · OPTIMAL", font=_get_font(9, bold=True, mono=True), fill="#FFFFFF")

    # Columnas de Viñetas Técnicas Ejecutivas
    col1_x = srv_card_x + 35
    col2_x = srv_card_x + 510
    v_y = c3_y + 88

    bullets_col1 = [
        ("• 2 × Procesadores AMD EPYC 9655", " (192 Cores / 384 Hilos, 2.60 GHz, 384MB Cache)"),
        ("• 768 GB RAM DDR5-6400 ECC", " (12 × 64 GB RDIMM Alta Velocidad)"),
        ("• 4 × NVIDIA RTX PRO 6000 Ada/Blackwell", " (384 GB VRAM Consolidada GDDR7)"),
    ]
    bullets_col2 = [
        ("• 2 × 25 GbE SFP28 LACP Bonding", " (Conexión redundante activo-activo a Switches ToR)"),
        ("• BOSS-N1 Controller RAID 1", " (2 × M.2 NVMe 480 GB para Sistema Operativo y Boot)"),
        ("• iDRAC 10 Enterprise", " (Telemetría térmica, monitoreo remoto y soporte ProSupport 48M)"),
    ]

    for b_bold, b_desc in bullets_col1:
        draw.text((col1_x, v_y), b_bold, font=f_bold, fill="#0F172A")
        draw.text((col1_x + draw.textlength(b_bold, font=f_bold), v_y), b_desc, font=f_body, fill="#334155")
        v_y += 36

    v_y = c3_y + 88
    for b_bold, b_desc in bullets_col2:
        draw.text((col2_x, v_y), b_bold, font=f_bold, fill="#0F172A")
        draw.text((col2_x + draw.textlength(b_bold, font=f_bold), v_y), b_desc, font=f_body, fill="#334155")
        v_y += 36

    # Píldora lateral derecha de Cómputo
    p_comp_x = right_margin_x
    p_comp_y = c3_y + 40
    draw.rounded_rectangle([(p_comp_x + 2, p_comp_y + 2), (p_comp_x + 240, p_comp_y + 54)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(p_comp_x, p_comp_y), (p_comp_x + 238, p_comp_y + 52)], radius=8, fill="#E0F2FE", outline="#0284C7", width=1)
    draw.text((p_comp_x + 16, p_comp_y + 10), "4 × 25 GbE hacia Servidor", font=f_bold, fill="#0369A1")
    draw.text((p_comp_x + 16, p_comp_y + 28), "2 enlaces redundantes por Switch", font=f_micro, fill="#0284C7")

    # Cableado Azul 25 GbE desde Switches hacia el Servidor
    # Switch 1 -> Servidor
    draw.line([(sw1_x + 160, c2_y + sw_card_h), (sw1_x + 160, c3_y), (srv_card_x + 160, c3_y)], fill="#2563EB", width=3)
    draw.line([(sw1_x + 220, c2_y + sw_card_h), (sw1_x + 220, c3_y), (srv_card_x + 220, c3_y)], fill="#2563EB", width=3)
    # Switch 2 -> Servidor
    draw.line([(sw2_x + 160, c2_y + sw_card_h), (sw2_x + 160, c3_y), (srv_card_x + srv_card_w - 220, c3_y)], fill="#2563EB", width=3)
    draw.line([(sw2_x + 220, c2_y + sw_card_h), (sw2_x + 220, c3_y), (srv_card_x + srv_card_w - 160, c3_y)], fill="#2563EB", width=3)

    # -------------------------------------------------------------------------
    # CAPA 4: CAPA DE ALMACENAMIENTO PRIMARIO NVMe GEN 5
    # -------------------------------------------------------------------------
    c4_y = 595
    st_card_w = 680
    st_card_h = 160
    st_card_x = left_margin + 210

    draw.rounded_rectangle([(st_card_x + 3, c4_y + 3), (st_card_x + st_card_w + 3, c4_y + st_card_h + 3)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(st_card_x, c4_y), (st_card_x + st_card_w, c4_y + st_card_h)], radius=8, fill="#FFFFFF", outline="#D97706", width=2)

    # Píldora dorada superior
    pill_st_w = 420
    pill_st_x = st_card_x + (st_card_w - pill_st_w) // 2
    draw.rounded_rectangle([(pill_st_x, c4_y - 12), (pill_st_x + pill_st_w, c4_y + 14)], radius=12, fill="#F59E0B", outline="#B45309", width=1)
    draw.text((pill_st_x + 24, c4_y - 6), "Matriz Direct-Attach NVMe E3.s Gen 5 (92.16 TB)", font=f_card_title, fill="#FFFFFF")

    # Frontal visual de las bahías
    st_bz_x = st_card_x + 25
    st_bz_y = c4_y + 24
    st_bz_w = st_card_w - 50
    st_bz_h = 42
    draw.rounded_rectangle([(st_bz_x, st_bz_y), (st_bz_x + st_bz_w, st_bz_y + st_bz_h)], radius=4, fill="#1E293B", outline="#475569", width=2)
    for bx in range(st_bz_x + 14, st_bz_x + st_bz_w - 60, 44):
        draw.rectangle([(bx, st_bz_y + 8), (bx + 36, st_bz_y + 34)], fill="#0F172A", outline="#64748B", width=1)
        draw.ellipse([(bx + 16, st_bz_y + 12), (bx + 20, st_bz_y + 16)], fill="#10B981")
    draw.text((st_bz_x + st_bz_w - 55, st_bz_y + 14), "NVMe", font=_get_font(9, bold=True), fill="#F59E0B")

    # Viñetas de almacenamiento
    draw.text((st_card_x + 35, c4_y + 78), "• 12 × SSD NVMe E3.s 7.68 TB Gen 5 Hot-Swap (Capacidad Bruta: 92.16 TB)", font=f_bold, fill="#0F172A")
    draw.text((st_card_x + 35, c4_y + 102), "• Bus Directo PCIe 5.0 x4 (>14,000 MB/s por disco) sin cuellos de botella de red", font=f_body, fill="#334155")
    draw.text((st_card_x + 35, c4_y + 124), "• Ingesta ultrarrápida para millones de sentencias jurídicas, base vectorial y pesos LLM", font=f_body, fill="#334155")

    # Tarjeta lateral derecha de Configuración Almacenamiento
    p_st_x = right_margin_x
    p_st_y = c4_y + 10
    draw.rounded_rectangle([(p_st_x + 2, p_st_y + 2), (p_st_x + 240, p_st_y + 130)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(p_st_x, p_st_y), (p_st_x + 238, p_st_y + 128)], radius=8, fill="#FEF3C7", outline="#D97706", width=1)
    draw.text((p_st_x + 16, p_st_y + 10), "Configuración Almacenamiento", font=f_bold, fill="#92400E")
    draw.text((p_st_x + 16, p_st_y + 32), "• 12 × NVMe 7.68 TB E3.s", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 50), "• 92.16 TB Capacidad Total", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 68), "• Interfaz Direct-Attach CPU", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 86), "• Latencia ultra-baja <15 µs", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 104), "• Respaldo BOSS-N1 RAID 1", font=f_micro, fill="#78350F")

    # Conexión Roja PCIe / NVMe desde el Servidor hacia el Almacenamiento
    draw.line([(st_card_x + 120, c3_y + srv_card_h), (st_card_x + 120, c4_y)], fill="#DC2626", width=3)
    draw.line([(st_card_x + st_card_w - 120, c3_y + srv_card_h), (st_card_x + st_card_w - 120, c4_y)], fill="#DC2626", width=3)

    # -------------------------------------------------------------------------
    # CAPA 5: CAPA DE SOFTWARE, PIPELINE RAG Y BASE VECTORIAL
    # -------------------------------------------------------------------------
    c5_y = 805
    mod_w = 460
    mod_h = 175

    # Módulo 1: Milvus Enterprise Vector DB
    m1_x = left_margin + 60
    draw.rounded_rectangle([(m1_x + 2, c5_y + 2), (m1_x + mod_w + 2, c5_y + mod_h + 2)], radius=6, fill="#CBD5E1")
    draw.rounded_rectangle([(m1_x, c5_y), (m1_x + mod_w, c5_y + mod_h)], radius=6, fill="#FFFFFF", outline="#7C3AED", width=2)
    # Píldora
    draw.rounded_rectangle([(m1_x + 20, c5_y - 10), (m1_x + mod_w - 20, c5_y + 14)], radius=10, fill="#7C3AED", outline="#5B21B6")
    draw.text((m1_x + 40, c5_y - 5), "Milvus Enterprise Vector DB (Acelerada por GPU)", font=_get_font(11, bold=True), fill="#FFFFFF")

    draw.text((m1_x + 20, c5_y + 26), "Funciones de Indexación y Búsqueda Semántica:", font=f_bold, fill="#0F172A")
    draw.text((m1_x + 20, c5_y + 48), "• Indexación GPU CAGRA / HNSW (<10 ms de latencia)", font=f_body, fill="#334155")
    draw.text((m1_x + 20, c5_y + 70), "• Capacidad para millones de vectores de sentencias judiciales", font=f_body, fill="#334155")
    draw.text((m1_x + 20, c5_y + 92), "• Integración con LangChain, LlamaIndex y NVIDIA NeMo", font=f_body, fill="#334155")
    draw.text((m1_x + 20, c5_y + 114), "• Licencia empresarial con soporte 7×24 por 48 meses", font=f_bold, fill="#7C3AED")
    draw.text((m1_x + 20, c5_y + 138), "• Resguardo 100% On-Premise (Soberanía Absoluta de Datos)", font=f_micro, fill="#059669")

    # Módulo 2: NVIDIA AI Enterprise & Inferencia LLM
    m2_x = left_margin + 580
    draw.rounded_rectangle([(m2_x + 2, c5_y + 2), (m2_x + mod_w + 2, c5_y + mod_h + 2)], radius=6, fill="#CBD5E1")
    draw.rounded_rectangle([(m2_x, c5_y), (m2_x + mod_w, c5_y + mod_h)], radius=6, fill="#FFFFFF", outline="#7C3AED", width=2)
    draw.rounded_rectangle([(m2_x + 20, c5_y - 10), (m2_x + mod_w - 20, c5_y + 14)], radius=10, fill="#7C3AED", outline="#5B21B6")
    draw.text((m2_x + 35, c5_y - 5), "NVIDIA AI Enterprise (NIM Microservicios 70B+)", font=_get_font(11, bold=True), fill="#FFFFFF")

    draw.text((m2_x + 20, c5_y + 26), "Funciones de Inferencia y Pipeline RAG:", font=f_bold, fill="#0F172A")
    draw.text((m2_x + 20, c5_y + 48), "• Inferencia privada de LLMs 70B+ (Llama 3.1 70B / DeepSeek)", font=f_body, fill="#334155")
    draw.text((m2_x + 20, c5_y + 70), "• Microservicio PaddleOCR NIM para digitalización jurídica", font=f_body, fill="#334155")
    draw.text((m2_x + 20, c5_y + 92), "• APIs REST documentadas para integración con sistemas PJENL", font=f_body, fill="#334155")
    draw.text((m2_x + 20, c5_y + 114), "• Despliegue sobre Kubernetes con soporte Run:AI en sitio", font=f_bold, fill="#7C3AED")
    draw.text((m2_x + 20, c5_y + 138), "• Tiempo a primer token <2s con concurrencia garantizada", font=f_micro, fill="#059669")

    # Enlace punteado horizontal entre Módulo 1 y Módulo 2
    for dx in range(m1_x + mod_w + 6, m2_x - 6, 10):
        draw.line([(dx, c5_y + mod_h // 2), (dx + 5, c5_y + mod_h // 2)], fill="#7C3AED", width=3)
    draw.text((m1_x + mod_w + 14, c5_y + mod_h // 2 - 16), "Flujo RAG", font=_get_font(9, bold=True), fill="#7C3AED")

    out = io.BytesIO()
    img.save(out, format="PNG", quality=95)
    return out.getvalue()
