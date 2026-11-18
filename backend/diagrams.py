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
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if api_key:
            prompt = generate_hyperrealistic_prompt(payload)
            img_bytes = _call_imagen_api(prompt, api_key)
            if img_bytes:
                return img_bytes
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
def _render_conceptual_executive_diagram(payload: Dict[str, Any]) -> bytes:
    """
    Genera un diagrama conceptual ultra-limpio con cuadritos redondeados estilizados,
    sin tecnicismos complejos, enfocado en que un Director General o tomador de decisiones
    entienda la solución en 5 segundos.
    """
    meta = payload.get("metadata", {})
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    project = meta.get("project", "Solución de Inteligencia Artificial On-Premise")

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
    draw.rounded_rectangle([(b1_x + 30, b1_y - 12), (b1_x + 320, b1_y + 14)], radius=10, fill="#3B82F6")
    draw.text((b1_x + 45, b1_y - 6), "USUARIOS Y PERSONAL DEL PJENL", font=f_pill, fill="#FFFFFF")
    draw.text((b1_x + 30, b1_y + 26), "Jueces, secretarios, proyectistas y áreas jurídicas del Poder Judicial", font=f_h2, fill="#0F172A")
    draw.text((b1_x + 30, b1_y + 54), "• Acceso directo y seguro desde sus computadoras a consultas, búsqueda de sentencias y dictámenes.", font=f_body, fill="#475569")
    draw.text((b1_x + 30, b1_y + 76), "• Interfaz amigable tipo asistente de trabajo que responde dudas con base en expedientes reales.", font=f_body, fill="#475569")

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
    draw.rounded_rectangle([(b2_x + 30, b2_y - 12), (b2_x + 330, b2_y + 14)], radius=10, fill="#10B981")
    draw.text((b2_x + 45, b2_y - 6), "EQUIPOS DE RED Y CONECTIVIDAD (SWITCHES)", font=f_pill, fill="#FFFFFF")
    draw.text((b2_x + 30, b2_y + 24), "Red interna redundante de ultra-alta velocidad (2 Switches de alta capacidad)", font=f_h2, fill="#0F172A")
    draw.text((b2_x + 30, b2_y + 52), "• Comunica a todos los usuarios con el servidor de inteligencia artificial sin retrasos.", font=f_body, fill="#475569")
    draw.text((b2_x + 30, b2_y + 74), "• Si un equipo llegara a fallar, el segundo entra automáticamente para que el servicio nunca se detenga.", font=f_body, fill="#475569")

    arr2_y1 = b2_y + b2_h
    arr2_y2 = arr2_y1 + 45
    draw.line([(arr1_x, arr2_y1), (arr1_x, arr2_y2)], fill="#10B981", width=4)
    draw.polygon([(arr1_x - 6, arr2_y2 - 2), (arr1_x + 6, arr2_y2 - 2), (arr1_x, arr2_y2 + 8)], fill="#10B981")

    # BLOQUE 3: SERVIDOR IA
    b3_w, b3_h = 920, 160
    b3_x = center_x - b3_w // 2
    b3_y = arr2_y2 + 10
    draw.rounded_rectangle([(b3_x + 4, b3_y + 4), (b3_x + b3_w + 4, b3_y + b3_h + 4)], radius=14, fill="#CBD5E1")
    draw.rounded_rectangle([(b3_x, b3_y), (b3_x + b3_w, b3_y + b3_h)], radius=14, fill="#FFFFFF", outline="#0057FE", width=3)
    draw.rounded_rectangle([(b3_x + 40, b3_y - 14), (b3_x + 440, b3_y + 16)], radius=12, fill="#0057FE")
    draw.text((b3_x + 55, b3_y - 7), "SERVIDOR PRINCIPAL DE INTELIGENCIA ARTIFICIAL", font=_get_font(12, bold=True), fill="#FFFFFF")
    draw.text((b3_x + 40, b3_y + 26), "Cerebro del Sistema · Servidor de Alto Desempeño Dell con 4 Aceleradores de IA", font=f_h1, fill="#002781")
    draw.text((b3_x + 40, b3_y + 60), "• 4 Tarjetas Aceleradoras de IA (GPUs NVIDIA) para leer, entender y razonar sentencias jurídicas al instante.", font=f_bold, fill="#0F172A")
    draw.text((b3_x + 40, b3_y + 86), "• 768 GB de memoria de trabajo para atender decenas de consultas de usuarios al mismo tiempo sin trabarse.", font=f_body, fill="#334155")
    draw.text((b3_x + 40, b3_y + 112), "• Instalado en sitio (On-Premise): los datos NUNCA salen a internet ni a servidores públicos de terceros.", font=f_bold, fill="#059669")

    arr3_y1 = b3_y + b3_h
    arr3_y2 = arr3_y1 + 45
    draw.line([(arr1_x, arr3_y1), (arr1_x, arr3_y2)], fill="#0057FE", width=4)
    fork_y = arr3_y2 + 10
    draw.line([(center_x - 280, fork_y), (center_x + 280, fork_y)], fill="#0057FE", width=3)
    draw.line([(center_x, arr3_y2), (center_x, fork_y)], fill="#0057FE", width=3)

    # BLOQUE 4: ALMACENAMIENTO
    b4_w, b4_h = 560, 185
    b4_x = center_x - b4_w - 30
    b4_y = fork_y + 20
    draw.rounded_rectangle([(b4_x + 3, b4_y + 3), (b4_x + b4_w + 3, b4_y + b4_h + 3)], radius=12, fill="#E2E8F0")
    draw.rounded_rectangle([(b4_x, b4_y), (b4_x + b4_w, b4_y + b4_h)], radius=12, fill="#FFFFFF", outline="#D97706", width=2)
    draw.rounded_rectangle([(b4_x + 25, b4_y - 12), (b4_x + 320, b4_y + 14)], radius=10, fill="#D97706")
    draw.text((b4_x + 40, b4_y - 6), "ALMACENAMIENTO ULTRARRÁPIDO", font=f_pill, fill="#FFFFFF")
    draw.text((b4_x + 25, b4_y + 22), "Bóveda Local de Expedientes y Sentencias", font=f_h2, fill="#92400E")
    draw.text((b4_x + 25, b4_y + 50), "• 92 Terabytes de almacenamiento en discos de estado sólido.", font=f_bold, fill="#0F172A")
    draw.text((b4_x + 25, b4_y + 74), "• Velocidad instantánea para buscar entre millones de páginas.", font=f_body, fill="#475569")
    draw.text((b4_x + 25, b4_y + 98), "• Copia de seguridad y protección contra pérdida de información.", font=f_body, fill="#475569")
    draw.text((b4_x + 25, b4_y + 122), "• Capacidad para almacenar todo el historial judicial del estado.", font=f_body, fill="#475569")
    draw.text((b4_x + 25, b4_y + 148), "✓ Resguardo 100% privado y confidencial", font=f_pill, fill="#059669")

    draw.line([(center_x - 280, fork_y), (center_x - 280, b4_y)], fill="#0057FE", width=3)
    draw.polygon([(center_x - 284, b4_y - 2), (center_x - 276, b4_y - 2), (center_x - 280, b4_y + 6)], fill="#0057FE")

    # BLOQUE 5: SOFTWARE IA
    b5_w, b5_h = 560, 185
    b5_x = center_x + 30
    b5_y = fork_y + 20
    draw.rounded_rectangle([(b5_x + 3, b5_y + 3), (b5_x + b5_w + 3, b5_y + b5_h + 3)], radius=12, fill="#E2E8F0")
    draw.rounded_rectangle([(b5_x, b5_y), (b5_x + b5_w, b5_y + b5_h)], radius=12, fill="#FFFFFF", outline="#7C3AED", width=2)
    draw.rounded_rectangle([(b5_x + 25, b5_y - 12), (b5_x + 330, b5_y + 14)], radius=10, fill="#7C3AED")
    draw.text((b5_x + 40, b5_y - 6), "SOFTWARE DE INTELIGENCIA ARTIFICIAL", font=f_pill, fill="#FFFFFF")
    draw.text((b5_x + 25, b5_y + 22), "Asistente Judicial Privado en Sitio", font=f_h2, fill="#6B21A8")
    draw.text((b5_x + 25, b5_y + 50), "• Búsqueda por significado (encuentra casos similares de inmediato).", font=f_bold, fill="#0F172A")
    draw.text((b5_x + 25, b5_y + 74), "• Lee expedientes completos en segundos y resume lo más relevante.", font=f_body, fill="#475569")
    draw.text((b5_x + 25, b5_y + 98), "• Apoyo para redactar acuerdos y proyectos de sentencia.", font=f_body, fill="#475569")
    draw.text((b5_x + 25, b5_y + 122), "• Modelo de IA privado: cero suscripciones a nubes externas.", font=f_body, fill="#475569")
    draw.text((b5_x + 25, b5_y + 148), "✓ Soporte técnico y actualizaciones por 4 años", font=f_pill, fill="#7C3AED")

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
    Renderiza el diagrama hiperrealista con acabado FOTORREALISTA de hardware físico oficial de Dell
    (biseles 3D cromados facetados, logos metálicos, jaulas de puertos metálicas, monitores fotográficos)
    montado sobre las 5 capas con franjas pastel suaves y la caja de Leyenda de Conexiones idéntica a la referencia.
    """
    meta = payload.get("metadata", {})
    company = meta.get("company", "Poder Judicial del Estado de Nuevo León")
    project = meta.get("project", "Infraestructura IA On-Premise")

    W, H = 1800, 1050
    img = Image.new("RGB", (W, H), color="#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_band_title = _get_font(15, bold=True)
    f_card_title = _get_font(12, bold=True)
    f_body = _get_font(10, bold=False)
    f_bold = _get_font(10, bold=True)
    f_micro = _get_font(9, mono=True)

    left_margin = 210
    content_w = 1260
    right_margin_x = left_margin + content_w + 20

    # 5 Franjas pastel horizontales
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
        ty = by + bh // 2 - 16
        draw.text((32, ty), b["title"], font=f_band_title, fill=b["color"])

    # LEYENDA DE CONEXIONES (Esquina Superior Derecha)
    leg_x, leg_y, leg_w, leg_h = W - 310, 16, 290, 155
    draw.rounded_rectangle([(leg_x + 4, leg_y + 4), (leg_x + leg_w + 4, leg_y + leg_h + 4)], radius=8, fill="#CBD5E1")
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

    # CAPA 1: USUARIOS Y ADMINISTRACIÓN CON MONITORES FOTOGRÁFICOS
    c1_y = 20
    # Monitor 1: Administración
    m1_img = _draw_photorealistic_monitor(105, 88, screen_color=(2, 132, 199, 255))
    t1_x = left_margin + 90
    img.paste(m1_img, (t1_x, c1_y), m1_img)
    draw.text((t1_x - 10, c1_y + 92), "Administración PJENL", font=f_bold, fill="#0F172A")
    draw.text((t1_x + 2, c1_y + 107), "(Hyper-V / iDRAC)", font=f_micro, fill="#64748B")

    # Nube Central LAN
    cloud_x = left_margin + 460
    draw.rounded_rectangle([(cloud_x + 3, c1_y + 23), (cloud_x + 243, c1_y + 75)], radius=18, fill="#E2E8F0")
    draw.rounded_rectangle([(cloud_x, c1_y + 20), (cloud_x + 240, c1_y + 72)], radius=18, fill="#FFFFFF", outline="#0284C7", width=2)
    draw.text((cloud_x + 36, c1_y + 34), "Red Corporativa LAN", font=f_bold, fill="#0284C7")
    draw.text((cloud_x + 62, c1_y + 50), "Campus PJENL", font=f_micro, fill="#64748B")

    # Monitor 2: Usuarios / Aplicaciones
    m2_img = _draw_photorealistic_monitor(105, 88, screen_color=(16, 185, 129, 255))
    t2_x = left_margin + 880
    img.paste(m2_img, (t2_x, c1_y), m2_img)
    draw.text((t2_x - 10, c1_y + 92), "Usuarios / Aplicaciones", font=f_bold, fill="#0F172A")
    draw.text((t2_x + 6, c1_y + 107), "(APIs / Sentencias)", font=f_micro, fill="#64748B")

    # CAPA 2: SWITCHES DELL S5248F-ON FOTORREALISTAS
    c2_y = 158
    sw_w, sw_h = 440, 68

    # Switch 1 Cutout Fotográfico
    sw1_x = left_margin + 60
    sw1_img = _draw_photorealistic_switch(sw_w, sw_h)
    # Sombra del switch
    draw.rounded_rectangle([(sw1_x + 4, c2_y + 4), (sw1_x + sw_w + 4, c2_y + sw_h + 4)], radius=4, fill="#CBD5E1")
    img.paste(sw1_img, (sw1_x, c2_y), sw1_img)
    draw.text((sw1_x + 130, c2_y + sw_h + 6), "Dell S5248F-ON (Switch 1)", font=f_bold, fill="#0F172A")

    # Switch 2 Cutout Fotográfico
    sw2_x = left_margin + 600
    sw2_img = _draw_photorealistic_switch(sw_w, sw_h)
    draw.rounded_rectangle([(sw2_x + 4, c2_y + 4), (sw2_x + sw_w + 4, c2_y + sw_h + 4)], radius=4, fill="#CBD5E1")
    img.paste(sw2_img, (sw2_x, c2_y), sw2_img)
    draw.text((sw2_x + 130, c2_y + sw_h + 6), "Dell S5248F-ON (Switch 2)", font=f_bold, fill="#0F172A")

    # Enlace VLT horizontal morado entre switches
    vlt_start_x = sw1_x + sw_w
    vlt_end_x = sw2_x
    vlt_y = c2_y + 34
    draw.line([(vlt_start_x, vlt_y), (vlt_end_x, vlt_y)], fill="#8B5CF6", width=4)
    pill_vlt_w = 170
    pill_vlt_x = vlt_start_x + (vlt_end_x - vlt_start_x - pill_vlt_w) // 2
    draw.rounded_rectangle([(pill_vlt_x, vlt_y - 12), (pill_vlt_x + pill_vlt_w, vlt_y + 12)], radius=10, fill="#EDE9FE", outline="#8B5CF6", width=1)
    draw.text((pill_vlt_x + 14, vlt_y - 6), "2 × 100 GbE (VLT Trunk)", font=_get_font(9, bold=True), fill="#6B21A8")

    # Píldora lateral derecha
    p_tor_x = right_margin_x
    p_tor_y = c2_y + 16
    draw.rounded_rectangle([(p_tor_x + 3, p_tor_y + 3), (p_tor_x + 240, p_tor_y + 46)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(p_tor_x, p_tor_y), (p_tor_x + 238, p_tor_y + 44)], radius=8, fill="#E0F2FE", outline="#0284C7", width=1)
    draw.text((p_tor_x + 16, p_tor_y + 8), "Alta Disponibilidad ToR", font=f_bold, fill="#0369A1")
    draw.text((p_tor_x + 16, p_tor_y + 24), "Redundancia Activa L2/L3 Wire-Speed", font=f_micro, fill="#0284C7")

    draw.line([(cloud_x + 60, c1_y + 72), (cloud_x + 60, c2_y), (sw1_x + 200, c2_y)], fill="#2563EB", width=2)
    draw.line([(cloud_x + 180, c1_y + 72), (cloud_x + 180, c2_y), (sw2_x + 200, c2_y)], fill="#2563EB", width=2)
    draw.line([(t1_x + 50, c1_y + 88), (t1_x + 50, c2_y + 34), (sw1_x, c2_y + 34)], fill="#10B981", width=2)

    # CAPA 3: SERVIDOR DELL POWEREDGE XE7745 (CHASIS REAL FOTOGRÁFICO)
    c3_y = 338
    srv_card_w = 980
    srv_card_h = 222
    srv_card_x = left_margin + 60

    # Sombra del contenedor
    draw.rounded_rectangle([(srv_card_x + 4, c3_y + 4), (srv_card_x + srv_card_w + 4, c3_y + srv_card_h + 4)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(srv_card_x, c3_y), (srv_card_x + srv_card_w, c3_y + srv_card_h)], radius=8, fill="#FFFFFF", outline="#0284C7", width=2)

    # Píldora superior
    pill_srv_w = 480
    pill_srv_x = srv_card_x + (srv_card_w - pill_srv_w) // 2
    draw.rounded_rectangle([(pill_srv_x, c3_y - 12), (pill_srv_x + pill_srv_w, c3_y + 14)], radius=12, fill="#0057FE", outline="#002781", width=1)
    draw.text((pill_srv_x + 28, c3_y - 6), "Servidor IA Principal · Dell PowerEdge XE7745 (4U)", font=f_card_title, fill="#FFFFFF")

    # Chasis Fotográfico Real Dell con rejilla panal 3D y emblema cromado
    srv_bezel_w = srv_card_w - 40
    srv_bezel_h = 76
    srv_img = _draw_photorealistic_server_xe7745(srv_bezel_w, srv_bezel_h)
    img.paste(srv_img, (srv_card_x + 20, c3_y + 24), srv_img)

    # Viñetas
    col1_x = srv_card_x + 35
    col2_x = srv_card_x + 510
    v_y = c3_y + 112

    bullets_col1 = [
        ("• 2 × Procesadores AMD EPYC 9655", " (192 Cores / 384 Hilos, 2.60 GHz, 384MB Cache)"),
        ("• 768 GB RAM DDR5-6400 ECC", " (12 × 64 GB RDIMM Alta Velocidad)"),
        ("• 4 × NVIDIA RTX PRO 6000 Server Edition", " (384 GB VRAM Consolidada GDDR7)"),
    ]
    bullets_col2 = [
        ("• 2 × 25 GbE SFP28 LACP Bonding", " (Conexión redundante activo-activo a Switches ToR)"),
        ("• BOSS-N1 Controller RAID 1", " (2 × M.2 NVMe 480 GB para Sistema Operativo y Boot)"),
        ("• iDRAC 10 Enterprise", " (Telemetría térmica, monitoreo remoto y soporte ProSupport 48M)"),
    ]

    for b_bold, b_desc in bullets_col1:
        draw.text((col1_x, v_y), b_bold, font=f_bold, fill="#0F172A")
        draw.text((col1_x + draw.textlength(b_bold, font=f_bold), v_y), b_desc, font=f_body, fill="#334155")
        v_y += 34

    v_y = c3_y + 112
    for b_bold, b_desc in bullets_col2:
        draw.text((col2_x, v_y), b_bold, font=f_bold, fill="#0F172A")
        draw.text((col2_x + draw.textlength(b_bold, font=f_bold), v_y), b_desc, font=f_body, fill="#334155")
        v_y += 34

    # Píldora lateral derecha
    p_comp_x = right_margin_x
    p_comp_y = c3_y + 40
    draw.rounded_rectangle([(p_comp_x + 3, p_comp_y + 3), (p_comp_x + 240, p_comp_y + 54)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(p_comp_x, p_comp_y), (p_comp_x + 238, p_comp_y + 52)], radius=8, fill="#E0F2FE", outline="#0284C7", width=1)
    draw.text((p_comp_x + 16, p_comp_y + 10), "4 × 25 GbE hacia Servidor", font=f_bold, fill="#0369A1")
    draw.text((p_comp_x + 16, p_comp_y + 28), "2 enlaces redundantes por Switch", font=f_micro, fill="#0284C7")

    draw.line([(sw1_x + 160, c2_y + sw_h), (sw1_x + 160, c3_y), (srv_card_x + 160, c3_y)], fill="#2563EB", width=3)
    draw.line([(sw1_x + 220, c2_y + sw_h), (sw1_x + 220, c3_y), (srv_card_x + 220, c3_y)], fill="#2563EB", width=3)
    draw.line([(sw2_x + 160, c2_y + sw_h), (sw2_x + 160, c3_y), (srv_card_x + srv_card_w - 220, c3_y)], fill="#2563EB", width=3)
    draw.line([(sw2_x + 220, c2_y + sw_h), (sw2_x + 220, c3_y), (srv_card_x + srv_card_w - 160, c3_y)], fill="#2563EB", width=3)

    # CAPA 4: ALMACENAMIENTO PRIMARIO (CHASIS POWERSTORE FOTOGRÁFICO)
    c4_y = 595
    st_card_w = 720
    st_card_h = 175
    st_card_x = left_margin + 190

    draw.rounded_rectangle([(st_card_x + 4, c4_y + 4), (st_card_x + st_card_w + 4, c4_y + st_card_h + 4)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(st_card_x, c4_y), (st_card_x + st_card_w, c4_y + st_card_h)], radius=8, fill="#FFFFFF", outline="#D97706", width=2)

    pill_st_w = 440
    pill_st_x = st_card_x + (st_card_w - pill_st_w) // 2
    draw.rounded_rectangle([(pill_st_x, c4_y - 12), (pill_st_x + pill_st_w, c4_y + 14)], radius=12, fill="#F59E0B", outline="#B45309", width=1)
    draw.text((pill_st_x + 24, c4_y - 6), "Matriz Direct-Attach NVMe E3.s Gen 5 (92.16 TB)", font=f_card_title, fill="#FFFFFF")

    # Cutout PowerStore Fotográfico
    pst_img = _draw_photorealistic_storage_powerstore(st_card_w - 40, 65)
    img.paste(pst_img, (st_card_x + 20, c4_y + 24), pst_img)

    draw.text((st_card_x + 35, c4_y + 98), "• 12 × SSD NVMe E3.s 7.68 TB Gen 5 Hot-Swap (Capacidad Bruta: 92.16 TB)", font=f_bold, fill="#0F172A")
    draw.text((st_card_x + 35, c4_y + 120), "• Bus Directo PCIe 5.0 x4 (>14,000 MB/s por disco) sin cuellos de botella de red", font=f_body, fill="#334155")
    draw.text((st_card_x + 35, c4_y + 142), "• Ingesta ultrarrápida para millones de sentencias jurídicas, base vectorial y pesos LLM", font=f_body, fill="#334155")

    p_st_x = right_margin_x
    p_st_y = c4_y + 10
    draw.rounded_rectangle([(p_st_x + 3, p_st_y + 3), (p_st_x + 240, p_st_y + 130)], radius=8, fill="#CBD5E1")
    draw.rounded_rectangle([(p_st_x, p_st_y), (p_st_x + 238, p_st_y + 128)], radius=8, fill="#FEF3C7", outline="#D97706", width=1)
    draw.text((p_st_x + 16, p_st_y + 10), "Configuración Almacenamiento", font=f_bold, fill="#92400E")
    draw.text((p_st_x + 16, p_st_y + 32), "• 12 × NVMe 7.68 TB E3.s", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 50), "• 92.16 TB Capacidad Total", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 68), "• Interfaz Direct-Attach CPU", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 86), "• Latencia ultra-baja <15 µs", font=f_micro, fill="#78350F")
    draw.text((p_st_x + 16, p_st_y + 104), "• Respaldo BOSS-N1 RAID 1", font=f_micro, fill="#78350F")

    draw.line([(st_card_x + 140, c3_y + srv_card_h), (st_card_x + 140, c4_y)], fill="#DC2626", width=3)
    draw.line([(st_card_x + st_card_w - 140, c3_y + srv_card_h), (st_card_x + st_card_w - 140, c4_y)], fill="#DC2626", width=3)

    # CAPA 5: SOFTWARE, RAG Y BASE VECTORIAL CON PROFUNDIDAD
    c5_y = 805
    mod_w = 460
    mod_h = 175

    m1_x = left_margin + 60
    draw.rounded_rectangle([(m1_x + 3, c5_y + 3), (m1_x + mod_w + 3, c5_y + mod_h + 3)], radius=6, fill="#CBD5E1")
    draw.rounded_rectangle([(m1_x, c5_y), (m1_x + mod_w, c5_y + mod_h)], radius=6, fill="#FFFFFF", outline="#7C3AED", width=2)
    draw.rounded_rectangle([(m1_x + 20, c5_y - 10), (m1_x + mod_w - 20, c5_y + 14)], radius=10, fill="#7C3AED", outline="#5B21B6")
    draw.text((m1_x + 40, c5_y - 5), "Milvus Enterprise Vector DB (Acelerada por GPU)", font=_get_font(11, bold=True), fill="#FFFFFF")

    draw.text((m1_x + 20, c5_y + 26), "Funciones de Indexación y Búsqueda Semántica:", font=f_bold, fill="#0F172A")
    draw.text((m1_x + 20, c5_y + 48), "• Indexación GPU CAGRA / HNSW (<10 ms de latencia)", font=f_body, fill="#334155")
    draw.text((m1_x + 20, c5_y + 70), "• Capacidad para millones de vectores de sentencias judiciales", font=f_body, fill="#334155")
    draw.text((m1_x + 20, c5_y + 92), "• Integración con LangChain, LlamaIndex y NVIDIA NeMo", font=f_body, fill="#334155")
    draw.text((m1_x + 20, c5_y + 114), "• Licencia empresarial con soporte 7×24 por 48 meses", font=f_bold, fill="#7C3AED")
    draw.text((m1_x + 20, c5_y + 138), "• Resguardo 100% On-Premise (Soberanía Absoluta de Datos)", font=f_micro, fill="#059669")

    m2_x = left_margin + 580
    draw.rounded_rectangle([(m2_x + 3, c5_y + 3), (m2_x + mod_w + 3, c5_y + mod_h + 3)], radius=6, fill="#CBD5E1")
    draw.rounded_rectangle([(m2_x, c5_y), (m2_x + mod_w, c5_y + mod_h)], radius=6, fill="#FFFFFF", outline="#7C3AED", width=2)
    draw.rounded_rectangle([(m2_x + 20, c5_y - 10), (m2_x + mod_w - 20, c5_y + 14)], radius=10, fill="#7C3AED", outline="#5B21B6")
    draw.text((m2_x + 35, c5_y - 5), "NVIDIA AI Enterprise (NIM Microservicios 70B+)", font=_get_font(11, bold=True), fill="#FFFFFF")

    draw.text((m2_x + 20, c5_y + 26), "Funciones de Inferencia y Pipeline RAG:", font=f_bold, fill="#0F172A")
    draw.text((m2_x + 20, c5_y + 48), "• Inferencia privada de LLMs 70B+ (Llama 3.1 70B / DeepSeek)", font=f_body, fill="#334155")
    draw.text((m2_x + 20, c5_y + 70), "• Microservicio PaddleOCR NIM para digitalización jurídica", font=f_body, fill="#334155")
    draw.text((m2_x + 20, c5_y + 92), "• APIs REST documentadas para integración con sistemas PJENL", font=f_body, fill="#334155")
    draw.text((m2_x + 20, c5_y + 114), "• Despliegue sobre Kubernetes con soporte Run:AI en sitio", font=f_bold, fill="#7C3AED")
    draw.text((m2_x + 20, c5_y + 138), "• Tiempo a primer token <2s con concurrencia garantizada", font=f_micro, fill="#059669")

    for dx in range(m1_x + mod_w + 6, m2_x - 6, 10):
        draw.line([(dx, c5_y + mod_h // 2), (dx + 5, c5_y + mod_h // 2)], fill="#7C3AED", width=3)
    draw.text((m1_x + mod_w + 14, c5_y + mod_h // 2 - 16), "Flujo RAG", font=_get_font(9, bold=True), fill="#7C3AED")

    out = io.BytesIO()
    img.save(out, format="PNG", quality=95)
    return out.getvalue()


# =============================================================================
# ESTILO 3: DIAGRAMA TÉCNICO DE INGENIERÍA (BLUEPRINT MODULAR L2/L3)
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

    # CAPA 2 & 3: CÓMPUTO & BUS PCIE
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
