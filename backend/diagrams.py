"""
Generador de Diagramas y Renders Visuales de Arquitectura de Infraestructura MTnet (diagrams.py)
Genera diagramas técnicos y renders hiperrealistas de alta resolución (1800 x 1050 px)
con servidores Dell PowerEdge 4U, aceleradores NVIDIA GPU, switches de red Core 100GbE/25GbE,
cableado de fibra óptica y bus de datos vectorial Milvus / RAG.
"""

from __future__ import annotations
import base64
import io
import math
import os
import re
from typing import Dict, Any, Optional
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
        f"connected to dual 1U top-of-rack enterprise core switches and vertical Zero-U PDU power modules. "
        f"Soft ambient datacenter illumination, depth of field, hyper-detailed industrial engineering, 8k resolution, crisp photorealistic commercial render."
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
    Genera la imagen del diagrama de arquitectura y topología de red según el modo solicitado:
    'block' o 'hyperrealistic'. Devuelve los bytes en formato PNG (1800 x 1050 px).
    """
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if mode == "hyperrealistic" and api_key:
        prompt = generate_hyperrealistic_prompt(payload)
        img_bytes = _call_imagen_api(prompt, api_key)
        if img_bytes:
            return img_bytes

    # Render Hiperrealista Técnico Vectorial / PIL de Alta Resolución (1800 x 1050 px)
    meta = payload.get("metadata", {})
    items = payload.get("items", [])
    active_items = [it for it in items if float(it.get("qty", 0)) > 0] or items
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    project = meta.get("project", "Infraestructura IA On-Premise")
    is_en = (meta.get("language") or "").lower().startswith("ingl") or (meta.get("language") or "").lower().startswith("en")

    W, H = 1800, 1050
    img = Image.new("RGB", (W, H), color="#080E1A")
    draw = ImageDraw.Draw(img)

    # Fuentes
    f_title = _get_font(22, bold=True)
    f_sub = _get_font(13, bold=False)
    f_kicker = _get_font(11, bold=True, mono=True)
    f_h2 = _get_font(15, bold=True)
    f_h3 = _get_font(12, bold=True)
    f_body = _get_font(11, bold=False)
    f_mono = _get_font(10, mono=True)
    f_micro = _get_font(9, mono=True)

    # 1. Cuadrícula técnica sutil de fondo
    grid_color = "#0F1A2E"
    for x in range(0, W, 40):
        draw.line([(x, 0), (x, H)], fill=grid_color, width=1)
    for y in range(0, H, 40):
        draw.line([(0, y), (W, y)], fill=grid_color, width=1)

    # 2. Barra Superior de Encabezado Corporativo MTnet
    draw.rectangle([(0, 0), (W, 95)], fill="#0D1527")
    draw.rectangle([(0, 95), (W, 98)], fill="#0057FE")
    draw.line([(0, 98), (W // 3, 98)], fill="#00D2FE", width=2)

    logo_text = "MTnet ≈"
    draw.text((45, 22), logo_text, font=_get_font(24, bold=True), fill="#0057FE")
    draw.text((165, 25), "ARQUITECTURA DE INFRAESTRUCTURA Y TOPOLOGÍA DE IA ON-PREMISE", font=f_title, fill="#FFFFFF")
    draw.text((165, 58), f"{company.upper()} · {project.upper()} · FOLIO: {meta.get('quote_id', 'SCJ2926-A01')}", font=f_sub, fill="#00D2FE")

    # Badge superior derecho
    badge_x1, badge_y1, badge_x2, badge_y2 = W - 380, 26, W - 45, 68
    draw.rounded_rectangle([(badge_x1, badge_y1), (badge_x2, badge_y2)], radius=8, fill="#0057FE")
    draw.text((badge_x1 + 18, badge_y1 + 12), "TOPOLOGÍA HIGH-PERFORMANCE COMPUTING (HPC)", font=_get_font(11, bold=True), fill="#FFFFFF")

    # =========================================================================
    # SECCIÓN IZQUIERDA: GABINETE DE PISO 42U CON SERVIDORES Y SWITCHES REALES
    # =========================================================================
    rack_x = 55
    rack_y = 120
    rack_w = 680
    rack_h = 750

    # Marco exterior del rack (Acabado negro mate electrostático)
    draw.rounded_rectangle([(rack_x, rack_y), (rack_x + rack_w, rack_y + rack_h)], radius=12, fill="#0A101D", outline="#1E293B", width=3)
    # Postes verticales EIA-310-E
    draw.rectangle([(rack_x + 12, rack_y + 12), (rack_x + 36, rack_y + rack_h - 12)], fill="#111827", outline="#374151", width=1)
    draw.rectangle([(rack_x + rack_w - 76, rack_y + 12), (rack_x + rack_w - 52, rack_y + rack_h - 12)], fill="#111827", outline="#374151", width=1)
    # Zero-U PDU vertical en el lateral derecho
    pdu_x = rack_x + rack_w - 44
    draw.rectangle([(pdu_x, rack_y + 16), (pdu_x + 32, rack_y + rack_h - 16)], fill="#1E293B", outline="#475569", width=1)
    draw.text((pdu_x + 4, rack_y + 24), "PDU 208V", font=f_micro, fill="#00D2FE")
    # Indicador digital LED de voltaje
    draw.rectangle([(pdu_x + 3, rack_y + 40), (pdu_x + 29, rack_y + 58)], fill="#020617")
    draw.text((pdu_x + 5, rack_y + 43), "208V", font=_get_font(8, mono=True), fill="#10B981")
    for pdu_dot_y in range(rack_y + 70, rack_y + rack_h - 40, 24):
        draw.ellipse([(pdu_x + 10, pdu_dot_y), (pdu_x + 22, pdu_dot_y + 12)], fill="#020617", outline="#38BDF8", width=1)
        draw.ellipse([(pdu_x + 14, pdu_dot_y + 4), (pdu_x + 18, pdu_dot_y + 8)], fill="#10B981")

    # Título del rack
    draw.text((rack_x + 50, rack_y + 22), "GABINETE CERRADO DE PISO 42U · EIA-310-E (19\" - PROFUNDIDAD 1,100 MM)", font=f_h3, fill="#F8FAFC")
    draw.text((rack_x + 50, rack_y + 40), "Suministro e integración con 2× PDUs Verticales Zero-U (208V 30A NEMA L6-30P)", font=f_micro, fill="#94A3B8")

    # 1. SWITCH CORE 1 (1U) - Dell S5248F-ON (38U)
    sw1_y = rack_y + 70
    sw_h = 58
    sw_w = rack_w - 130
    draw.rounded_rectangle([(rack_x + 45, sw1_y), (rack_x + 45 + sw_w, sw1_y + sw_h)], radius=4, fill="#1E293B", outline="#3B82F6", width=2)
    # Orejas de montaje
    draw.rectangle([(rack_x + 37, sw1_y + 8), (rack_x + 45, sw1_y + sw_h - 8)], fill="#374151")
    draw.rectangle([(rack_x + 45 + sw_w, sw1_y + 8), (rack_x + 45 + sw_w + 8, sw1_y + sw_h - 8)], fill="#374151")
    # Front panel
    draw.text((rack_x + 56, sw1_y + 8), "SWITCH CORE 1 (1U) · DELL S5248F-ON (OS10 ENTERPRISE)", font=_get_font(10, bold=True), fill="#FFFFFF")
    draw.text((rack_x + 56, sw1_y + 22), "24× 25GbE SFP28 + 4× 100GbE QSFP28 · Doble Fuente Redundante Hot-Swap", font=f_micro, fill="#38BDF8")
    # Puertos SFP28 dibujados
    for p_i in range(16):
        px = rack_x + 56 + p_i * 18
        draw.rectangle([(px, sw1_y + 36), (px + 12, sw1_y + 48)], fill="#020617", outline="#64748B", width=1)
        draw.ellipse([(px + 3, sw1_y + 40), (px + 9, sw1_y + 44)], fill="#10B981" if p_i < 8 else "#0284C7")
    # Puertos QSFP28 (100GbE)
    for q_i in range(4):
        qx = rack_x + 360 + q_i * 30
        draw.rectangle([(qx, sw1_y + 34), (qx + 22, sw1_y + 50)], fill="#002781", outline="#00D2FE", width=1)
        draw.text((qx + 3, sw1_y + 37), "100G", font=_get_font(7, mono=True), fill="#FFFFFF")

    # 2. SWITCH CORE 2 (1U) - Dell S5248F-ON (36U) (Redundancia Activa)
    sw2_y = sw1_y + 72
    draw.rounded_rectangle([(rack_x + 45, sw2_y), (rack_x + 45 + sw_w, sw2_y + sw_h)], radius=4, fill="#1E293B", outline="#3B82F6", width=2)
    draw.rectangle([(rack_x + 37, sw2_y + 8), (rack_x + 45, sw2_y + sw_h - 8)], fill="#374151")
    draw.rectangle([(rack_x + 45 + sw_w, sw2_y + 8), (rack_x + 45 + sw_w + 8, sw2_y + sw_h - 8)], fill="#374151")
    draw.text((rack_x + 56, sw2_y + 8), "SWITCH CORE 2 (1U) · DELL S5248F-ON (OS10 ENTERPRISE)", font=_get_font(10, bold=True), fill="#FFFFFF")
    draw.text((rack_x + 56, sw2_y + 22), "VLT / MLAG Inter-Switch Trunk · Enlace Activo-Activo de Ultrabaja Latencia", font=f_micro, fill="#38BDF8")
    for p_i in range(16):
        px = rack_x + 56 + p_i * 18
        draw.rectangle([(px, sw2_y + 36), (px + 12, sw2_y + 48)], fill="#020617", outline="#64748B", width=1)
        draw.ellipse([(px + 3, sw2_y + 40), (px + 9, sw2_y + 44)], fill="#10B981" if p_i < 8 else "#0284C7")
    for q_i in range(4):
        qx = rack_x + 360 + q_i * 30
        draw.rectangle([(qx, sw2_y + 34), (qx + 22, sw2_y + 50)], fill="#002781", outline="#00D2FE", width=1)
        draw.text((qx + 3, sw2_y + 37), "100G", font=_get_font(7, mono=True), fill="#FFFFFF")

    # Organizador de Cableado Horizontal (1U)
    tray_y = sw2_y + 68
    draw.rounded_rectangle([(rack_x + 45, tray_y), (rack_x + 45 + sw_w, tray_y + 26)], radius=2, fill="#111827", outline="#334155")
    draw.text((rack_x + 180, tray_y + 7), "ORGANIZADOR DE FIBRA ÓPTICA Y GUÍAS DE PARCHEO 1U", font=f_micro, fill="#64748B")

    # 3. SERVIDOR DE INTELIGENCIA ARTIFICIAL DELL POWEREDGE XE7745 (4U)
    srv_y = tray_y + 40
    srv_h = 240
    draw.rounded_rectangle([(rack_x + 45, srv_y), (rack_x + 45 + sw_w, srv_y + srv_h)], radius=6, fill="#0F172A", outline="#0057FE", width=3)
    # Orejas de rack 4U
    draw.rectangle([(rack_x + 35, srv_y + 12), (rack_x + 45, srv_y + srv_h - 12)], fill="#374151", outline="#4B5563")
    draw.rectangle([(rack_x + 45 + sw_w, srv_y + 12), (rack_x + 45 + sw_w + 10, srv_y + srv_h - 12)], fill="#374151", outline="#4B5563")

    # Cabecera del servidor XE7745
    draw.rectangle([(rack_x + 46, srv_y + 1), (rack_x + 44 + sw_w, srv_y + 36)], fill="#002781")
    draw.text((rack_x + 58, srv_y + 8), "SERVIDOR IA DELL POWEREDGE XE7745 (4U) · NÚMERO DE PARTE: 210-BNYH", font=_get_font(11, bold=True), fill="#FFFFFF")
    draw.text((rack_x + 58, srv_y + 22), "Optimizado para Cargas de Trabajo RAG, Embeddings y Modelos de Lenguaje 70B+", font=f_micro, fill="#38BDF8")

    # Pantalla LCD iDRAC10 Datacenter
    idrac_x = rack_x + sw_w - 95
    draw.rectangle([(idrac_x, srv_y + 8), (idrac_x + 85, srv_y + 28)], fill="#0284C7", outline="#38BDF8")
    draw.text((idrac_x + 5, srv_y + 12), "iDRAC10 OK", font=_get_font(9, bold=True, mono=True), fill="#FFFFFF")

    # Chasis interno - Vista de bahías NVMe frontales (12x bahías E3.s Gen 5)
    nvme_box_x = rack_x + 58
    nvme_box_y = srv_y + 45
    draw.rounded_rectangle([(nvme_box_x, nvme_box_y), (nvme_box_x + 230, nvme_box_y + 90)], radius=4, fill="#1E293B", outline="#475569")
    draw.text((nvme_box_x + 8, nvme_box_y + 6), "ALMACENAMIENTO NVMe E3.S GEN 5", font=_get_font(9, bold=True), fill="#F8FAFC")
    draw.text((nvme_box_x + 8, nvme_box_y + 18), "12× SSD NVMe 7.68 TB (92.16 TB Brutos)", font=f_micro, fill="#38BDF8")
    # Dibujar bahías individuales de discos con LEDs verdes
    for d_row in range(2):
        for d_col in range(6):
            dx = nvme_box_x + 8 + d_col * 36
            dy = nvme_box_y + 32 + d_row * 26
            draw.rectangle([(dx, dy), (dx + 30, dy + 20)], fill="#0B1322", outline="#64748B")
            draw.ellipse([(dx + 3, dy + 7), (dx + 8, dy + 12)], fill="#10B981")
            draw.text((dx + 11, dy + 6), f"D{d_row*6+d_col+1}", font=_get_font(7, mono=True), fill="#94A3B8")

    # Módulo de Procesadores (2x AMD EPYC 9655)
    cpu_box_x = rack_x + 305
    cpu_box_y = srv_y + 45
    draw.rounded_rectangle([(cpu_box_x, cpu_box_y), (cpu_box_x + 235, cpu_box_y + 90)], radius=4, fill="#1E293B", outline="#475569")
    draw.text((cpu_box_x + 8, cpu_box_y + 6), "PROCESAMIENTO & MEMORIA DDR5", font=_get_font(9, bold=True), fill="#F8FAFC")
    draw.text((cpu_box_x + 8, cpu_box_y + 18), "2× AMD EPYC 9655 · 192 Núcleos / 384 Hilos", font=f_micro, fill="#F59E0B")
    draw.text((cpu_box_x + 8, cpu_box_y + 32), "• 768 GB RAM DDR5-6400 ECC (12× 64GB RDIMM)", font=f_micro, fill="#E2E8F0")
    draw.text((cpu_box_x + 8, cpu_box_y + 46), "• BOSS-N1 (2× M.2 480 GB NVMe RAID 1 Arranque)", font=f_micro, fill="#E2E8F0")
    draw.text((cpu_box_x + 8, cpu_box_y + 60), "• Sistema Operativo: Ubuntu Server x64 Premium", font=f_micro, fill="#38BDF8")
    draw.text((cpu_box_x + 8, cpu_box_y + 74), "• OpenManage Enterprise Advanced Plus Lic.", font=f_micro, fill="#10B981")

    # Módulo de 4x Tarjetas Aceleradoras GPU NVIDIA RTX 6000 Blackwell
    gpu_box_y = srv_y + 144
    draw.rounded_rectangle([(nvme_box_x, gpu_box_y), (cpu_box_x + 235, gpu_box_y + 84)], radius=4, fill="#0A182E", outline="#00D2FE", width=2)
    draw.text((nvme_box_x + 10, gpu_box_y + 6), "ACELERADORES DE INTELIGENCIA ARTIFICIAL (4× NVIDIA RTX PRO 6000 96GB GDDR7)", font=_get_font(10, bold=True), fill="#FFFFFF")
    draw.text((nvme_box_x + 10, gpu_box_y + 20), "384 GB VRAM Consolidada Multi-GPU · Cables OEM CEM 600W · Despliegue de Modelos LLM 70B+ / Milvus HNSW", font=f_micro, fill="#38BDF8")

    # Dibujar 4 tarjetas gráficas físicas con disipadores y ventilación
    for g_i in range(4):
        gx = nvme_box_x + 12 + g_i * 116
        gy = gpu_box_y + 36
        draw.rounded_rectangle([(gx, gy), (gx + 104, gy + 40)], radius=3, fill="#1E293B", outline="#10B981", width=1)
        draw.text((gx + 6, gy + 4), f"GPU {g_i+1}: RTX 6000", font=_get_font(8, bold=True), fill="#FFFFFF")
        draw.text((gx + 6, gy + 16), "96GB GDDR7 · 600W", font=_get_font(7, mono=True), fill="#10B981")
        draw.ellipse([(gx + 88, gy + 8), (gx + 96, gy + 16)], fill="#10B981")
        for fin_x in range(gx + 6, gx + 95, 6):
            draw.line([(fin_x, gy + 28), (fin_x, gy + 36)], fill="#475569", width=1)

    # 4. Enlaces de Cableado de Fibra Óptica Luminosos Curvados (100GbE / 25GbE)
    draw.line([(rack_x + 450, srv_y + 10), (rack_x + 450, sw1_y + 55)], fill="#00D2FE", width=4)
    draw.line([(rack_x + 470, srv_y + 10), (rack_x + 470, sw2_y + 55)], fill="#00D2FE", width=4)
    draw.line([(rack_x + 410, sw1_y + 50), (rack_x + 410, sw2_y + 34)], fill="#F59E0B", width=3)
    draw.text((rack_x + 480, (sw1_y + sw2_y) // 2 - 2), "100 GbE SR4 TRUNK (FIBRA MPO/LC)", font=_get_font(8, bold=True, mono=True), fill="#00D2FE")
    draw.text((rack_x + 480, (sw2_y + tray_y) // 2 + 5), "25 GbE SFP28 DAC (REDUNDANTE)", font=_get_font(8, bold=True, mono=True), fill="#38BDF8")
    draw.text((rack_x + 310, (sw1_y + sw2_y) // 2 + 4), "VLT 100G", font=_get_font(8, mono=True), fill="#F59E0B")

    # =========================================================================
    # SECCIÓN DERECHA: STACK DE SOFTWARE IA, BASE VECTORIAL MILVUS Y PIPELINE RAG
    # =========================================================================
    pipe_x = 770
    pipe_y = 120
    pipe_w = 975
    pipe_h = 750

    draw.rounded_rectangle([(pipe_x, pipe_y), (pipe_x + pipe_w, pipe_y + pipe_h)], radius=12, fill="#0A101D", outline="#1E293B", width=3)
    draw.text((pipe_x + 35, pipe_y + 22), "ARQUITECTURA DE SOFTWARE · PIPELINE RAG & BASE VECTORIAL MILVUS", font=f_h2, fill="#FFFFFF")
    draw.text((pipe_x + 35, pipe_y + 44), "Flujo de Ingesta Documental Jurídica, Búsqueda Semántica y Generación con Aceleración GPU Local", font=f_sub, fill="#00D2FE")

    # 4 Capas del Pipeline de Software
    steps = [
        {
            "tag": "PASO 01 · INGESTA DOCUMENTAL JURÍDICA",
            "title": "Ingesta & Digitalización de Expedientes PJENL",
            "color": "#3B82F6",
            "bullets": [
                "• Ingesta automatizada de expedientes, resoluciones y sentencias judiciales.",
                "• Microservicios NVIDIA NIM Ingestores: PaddleOCR NIM, Table Structure NIM y Page Elements NIM.",
                "• Soporte nativo para formatos PDF digitalizados y escaneados, DOCX, TXT y HTML.",
            ],
            "spec": "Throughput: >1,000 páginas/minuto con OCR acelerado por GPU",
        },
        {
            "tag": "PASO 02 · EMBEDDINGS & BASE DE DATOS VECTORIAL",
            "title": "Milvus Enterprise Vector DB (Acelerada por GPU)",
            "color": "#00D2FE",
            "bullets": [
                "• Licencia Milvus Enterprise On-Premise con vigencia 4 años y soporte 24×7.",
                "• Indexación HNSW / CAGRA acelerada directamente en memoria de las GPUs RTX 6000.",
                "• Capacidad para miles de millones de vectores (embeddings) de expedientes y sentencias.",
                "• Integración nativa con NVIDIA NeMo Retriever y frameworks LangChain / LlamaIndex.",
            ],
            "spec": "Latencia de Búsqueda Semántica: <10 ms sobre millones de vectores",
        },
        {
            "tag": "PASO 03 · INFERENCIA DE MODELOS DE LENGUAJE (LLM)",
            "title": "Ejecución Privada de Modelos LLM 70B+ (NVIDIA NIM)",
            "color": "#10B981",
            "bullets": [
                "• Ejecución multi-GPU distribuida sobre las 4 tarjetas NVIDIA RTX PRO 6000 (384GB VRAM).",
                "• Modelos de código abierto de 70B a 405B parámetros (Llama 3.1 70B, Mixtral, DeepSeek).",
                "• Contextos extendidos de entrada de al menos 32,000 tokens para documentos jurídicos largos.",
                "• Concurrencia mínima de 20 solicitudes simultáneas con primer token en <2 segundos.",
            ],
            "spec": "Soberanía de Datos: Procesamiento 100% On-Premise (Cero Fuga a Nube)",
        },
        {
            "tag": "PASO 04 · SISTEMA RAG & CONSUMO INSTITUCIONAL",
            "title": "Plataforma RAG Judicial y APIs REST Documentadas",
            "color": "#8B5CF6",
            "bullets": [
                "• Generación Aumentada por Recuperación (RAG) con respuestas fundamentadas en sentencias.",
                "• Asistencia automatizada en dictámenes, detección de discrepancias y extracción jurídica.",
                "• APIs REST documentadas para integración segura con los sistemas del Poder Judicial.",
                "• Pila desplegada sobre Kubernetes con soporte Run:AI en entorno Air-Gapped aislado.",
            ],
            "spec": "Entrega: Cronograma 10 semanas infraestructura + 4 semanas pipeline RAG",
        },
    ]

    card_y = pipe_y + 75
    for s_idx, st in enumerate(steps):
        draw.rounded_rectangle([(pipe_x + 35, card_y), (pipe_x + pipe_w - 35, card_y + 138)], radius=8, fill="#0F172A", outline=st["color"], width=2)
        draw.rectangle([(pipe_x + 36, card_y + 1), (pipe_x + pipe_w - 36, card_y + 28)], fill="#1E293B")
        draw.text((pipe_x + 48, card_y + 6), st["tag"], font=f_kicker, fill=st["color"])
        draw.text((pipe_x + pipe_w - 430, card_y + 6), st["spec"], font=f_micro, fill="#94A3B8")

        draw.text((pipe_x + 48, card_y + 36), st["title"], font=f_h3, fill="#FFFFFF")
        by = card_y + 56
        for bl in st["bullets"][:3]:
            draw.text((pipe_x + 48, by), bl, font=f_body, fill="#CBD5E1")
            by += 18
        if len(st["bullets"]) > 3:
            draw.text((pipe_x + 48, by), st["bullets"][3], font=f_body, fill="#38BDF8")

        if s_idx < 3:
            arrow_x = pipe_x + pipe_w // 2
            arrow_y = card_y + 138
            draw.line([(arrow_x, arrow_y), (arrow_x, arrow_y + 14)], fill=st["color"], width=3)
            draw.polygon([(arrow_x - 5, arrow_y + 10), (arrow_x + 5, arrow_y + 10), (arrow_x, arrow_y + 16)], fill=st["color"])

        card_y += 154

    # =========================================================================
    # BARRA INFERIOR DE ESPECIFICACIONES TÉCNICAS Y CERTIFICACIONES MTnet
    # =========================================================================
    bot_y = 890
    bot_h = 135
    draw.rounded_rectangle([(rack_x, bot_y), (W - 45, bot_y + bot_h)], radius=10, fill="#0D1527", outline="#1E293B", width=2)

    pillars = [
        ("CÓMPUTO & GPU DE ALTO RENDIMIENTO", "Dell PowerEdge XE7745 (4U)\n2× AMD EPYC 9655 (192 Cores / 384 Hilos)\n768 GB RAM DDR5-6400 (12× 64GB RDIMM)\n4× NVIDIA RTX 6000 Blackwell (384GB VRAM)"),
        ("ALMACENAMIENTO & REDES REDUNDANTES", "12× SSD NVMe E3.s Gen 5 7.68TB (92.1TB)\n2× Switches Core (24× 25G + 4× 100GbE)\nÓptica QSFP28 100GbE SR4 + DAC Pasivos\nBOSS-N1 (2× M.2 480GB NVMe RAID 1)"),
        ("STACK IA, VECTOR DB & SOBERANÍA", "Milvus Enterprise Vector DB (4 Años)\nNVIDIA AI Enterprise 4 Years + Support 24×7\nPipeline RAG con NVIDIA NIMs Microservicios\n100% On-Premise Air-Gapped (PJENL)"),
        ("GARANTÍA, SLA 48M & CERTIFICACIONES", "48 Meses ProSupport Plus 7×24 (Sitio 4 hrs)\nTechnical CSM Dedicado + Protocolo CritSit\nGabinete 42U + 2× PDU Zero-U Medidos\nPartner Dell Platinum & NVIDIA AI Advisor"),
    ]

    col_w = (W - 130) // 4
    for c_i, (c_title, c_desc) in enumerate(pillars):
        cx = rack_x + 20 + c_i * col_w
        draw.text((cx, bot_y + 14), c_title, font=_get_font(10, bold=True), fill="#00D2FE")
        dy = bot_y + 36
        for dl in c_desc.splitlines():
            draw.text((cx, dy), dl, font=f_micro, fill="#E2E8F0")
            dy += 18
        if c_i < 3:
            sep_x = cx + col_w - 20
            draw.line([(sep_x, bot_y + 15), (sep_x, bot_y + bot_h - 15)], fill="#1E293B", width=1)

    out = io.BytesIO()
    img.save(out, format="PNG", quality=95)
    return out.getvalue()
