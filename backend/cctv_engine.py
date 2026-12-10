"""
MTnet CCTV Studio — Motor de Ingeniería de Videovigilancia, Cobertura DORI,
Multi-VMS (Genetec, Axis ACS, Avigilon Unity, Dahua DSS, Hanwha WAVE, Milestone, Personalizado),
Almacenamiento (Streamvault + Dell PowerEdge), Investigación Web de Hojas Técnicas y Precios.
"""

from __future__ import annotations

import csv
import datetime
import io
import json
import math
import re
import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

from db import _open_db, init_db, _use_gcs, _get_gcs_bucket, GCSNotFound
from parsers import parse_supplier_quote_file, parse_supplier_quote_text

GCS_CCTV_CATALOG_BLOB = "cctv/catalog_store.json"
_GCS_CCTV_LOCK = threading.Lock()
_GCS_CCTV_HYDRATED = False


# ---------------------------------------------------------------------------
# Catálogo Base Curado: Genetec, Axis, Avigilon, Dahua y Servidores Dell
# ---------------------------------------------------------------------------
DEFAULT_CCTV_MODELS: List[Dict[str, Any]] = [
    # ==================== AXIS ====================
    {
        "model": "AXIS P3265-LVE",
        "brand": "Axis",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo IP Exterior IK10 IP66 2MP (1080p), lente varifocal 3.4–8.9 mm, Zipstream, OptimizedIR 40m.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 3.4,
        "focal_max_mm": 8.9,
        "hfov_min_deg": 36.0,
        "hfov_max_deg": 100.0,
        "ir_range_m": 40.0,
        "poe_watts": 10.5,
        "default_height_m": 3.2,
        "list_price_usd": 749.00,
        "default_codec": "H.265+ / Zipstream",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "AXIS P3267-LVE",
        "brand": "Axis",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo IP Exterior 5MP (2592x1944), lente varifocal 3–8 mm, Deep Learning, IK10, IR 40m.",
        "resolution_mp": 5.0,
        "width_px": 2592,
        "height_px": 1944,
        "sensor_width_mm": 5.18,
        "focal_min_mm": 3.0,
        "focal_max_mm": 8.0,
        "hfov_min_deg": 40.0,
        "hfov_max_deg": 104.0,
        "ir_range_m": 40.0,
        "poe_watts": 11.2,
        "default_height_m": 3.5,
        "list_price_usd": 949.00,
        "default_codec": "H.265+ / Zipstream",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "AXIS M3085-V",
        "brand": "Axis",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Minidomo IP Interior 2MP (1080p), lente fijo 3.1 mm, 102° HFOV, analítica Deep Learning, PoE.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 3.1,
        "focal_max_mm": 3.1,
        "hfov_min_deg": 102.0,
        "hfov_max_deg": 102.0,
        "ir_range_m": 15.0,
        "poe_watts": 4.2,
        "default_height_m": 2.8,
        "list_price_usd": 369.00,
        "default_codec": "H.265+ / Zipstream",
        "smart_codec_factor": 0.58,
    },
    {
        "model": "AXIS P1465-LE",
        "brand": "Axis",
        "category": "Cámaras",
        "form_factor": "bullet",
        "description": "Cámara Bullet IP Exterior 2MP (1080p), lente varifocal 2.9–8.2 mm, Forensic WDR, OptimizedIR 40m.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 2.9,
        "focal_max_mm": 8.2,
        "hfov_min_deg": 37.0,
        "hfov_max_deg": 109.0,
        "ir_range_m": 40.0,
        "poe_watts": 12.95,
        "default_height_m": 4.0,
        "list_price_usd": 799.00,
        "default_codec": "H.265+ / Zipstream",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "AXIS P1468-LE",
        "brand": "Axis",
        "category": "Cámaras",
        "form_factor": "bullet",
        "description": "Cámara Bullet IP Exterior 4K UHD 8MP (3840x2160), varifocal 6.2–12.9 mm, perimetral largo alcance, IR 40m.",
        "resolution_mp": 8.3,
        "width_px": 3840,
        "height_px": 2160,
        "sensor_width_mm": 7.68,
        "focal_min_mm": 6.2,
        "focal_max_mm": 12.9,
        "hfov_min_deg": 35.0,
        "hfov_max_deg": 70.0,
        "ir_range_m": 40.0,
        "poe_watts": 12.95,
        "default_height_m": 4.5,
        "list_price_usd": 1149.00,
        "default_codec": "H.265+ / Zipstream",
        "smart_codec_factor": 0.58,
    },
    {
        "model": "AXIS Q6135-LE",
        "brand": "Axis",
        "category": "Cámaras",
        "form_factor": "ptz",
        "description": "Cámara PTZ Domo Alta Velocidad 2MP, Zoom Óptico 32x (4.3–137.6 mm), 360° continuo, IR 250m, PoE+.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 4.3,
        "focal_max_mm": 137.6,
        "hfov_min_deg": 2.3,
        "hfov_max_deg": 58.3,
        "ir_range_m": 250.0,
        "poe_watts": 25.5,
        "default_height_m": 6.0,
        "list_price_usd": 2799.00,
        "default_codec": "H.265+ / Zipstream",
        "smart_codec_factor": 0.60,
    },
    {
        "model": "AXIS M3077-PLVE",
        "brand": "Axis",
        "category": "Cámaras",
        "form_factor": "fisheye",
        "description": "Cámara Fisheye 360° Exterior 6MP (2016x2016), lente 1.56 mm, cobertura panorámica 185°, IR 20m.",
        "resolution_mp": 6.0,
        "width_px": 2016,
        "height_px": 2016,
        "sensor_width_mm": 6.2,
        "focal_min_mm": 1.56,
        "focal_max_mm": 1.56,
        "hfov_min_deg": 360.0,
        "hfov_max_deg": 360.0,
        "ir_range_m": 20.0,
        "poe_watts": 12.95,
        "default_height_m": 3.2,
        "list_price_usd": 699.00,
        "default_codec": "H.265+ / Zipstream",
        "smart_codec_factor": 0.60,
    },

    # ==================== AVIGILON ====================
    {
        "model": "5.0C-H6SL-DO1-IR",
        "brand": "Avigilon",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo Exterior Avigilon H6SL 5MP (2592x1944), varifocal 3.4–10.5 mm, Analítica AdaptAI, IR 40m.",
        "resolution_mp": 5.0,
        "width_px": 2592,
        "height_px": 1944,
        "sensor_width_mm": 5.18,
        "focal_min_mm": 3.4,
        "focal_max_mm": 10.5,
        "hfov_min_deg": 31.0,
        "hfov_max_deg": 91.0,
        "ir_range_m": 40.0,
        "poe_watts": 13.0,
        "default_height_m": 3.5,
        "list_price_usd": 1080.00,
        "default_codec": "H.265 / HDSM SmartCodec",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "8.0C-H6A-DO1-IR",
        "brand": "Avigilon",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo Exterior Avigilon H6A 4K (8MP, 3840x2160), varifocal 4.4–9.3 mm, AdaptAI Audio/Video, IR 40m.",
        "resolution_mp": 8.3,
        "width_px": 3840,
        "height_px": 2160,
        "sensor_width_mm": 7.18,
        "focal_min_mm": 4.4,
        "focal_max_mm": 9.3,
        "hfov_min_deg": 47.0,
        "hfov_max_deg": 95.0,
        "ir_range_m": 40.0,
        "poe_watts": 25.5,
        "default_height_m": 3.8,
        "list_price_usd": 1650.00,
        "default_codec": "H.265 / HDSM SmartCodec",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "4.0C-H6SL-BO1-IR",
        "brand": "Avigilon",
        "category": "Cámaras",
        "form_factor": "bullet",
        "description": "Cámara Bullet Exterior Avigilon H6SL 4MP (2560x1440), varifocal 3.4–10.5 mm, IP66/IP67, IR 50m.",
        "resolution_mp": 4.0,
        "width_px": 2560,
        "height_px": 1440,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 3.4,
        "focal_max_mm": 10.5,
        "hfov_min_deg": 31.0,
        "hfov_max_deg": 91.0,
        "ir_range_m": 50.0,
        "poe_watts": 13.0,
        "default_height_m": 4.2,
        "list_price_usd": 1020.00,
        "default_codec": "H.265 / HDSM SmartCodec",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "2.0C-H5A-PTZ-DP36",
        "brand": "Avigilon",
        "category": "Cámaras",
        "form_factor": "ptz",
        "description": "Cámara PTZ Colgante Exterior Avigilon H5A 2MP, Zoom Óptico 36x, seguimiento automático, PoE+.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 4.6,
        "focal_max_mm": 165.0,
        "hfov_min_deg": 2.0,
        "hfov_max_deg": 63.0,
        "ir_range_m": 150.0,
        "poe_watts": 25.5,
        "default_height_m": 6.0,
        "list_price_usd": 3100.00,
        "default_codec": "H.265 / HDSM SmartCodec",
        "smart_codec_factor": 0.60,
    },

    # ==================== DAHUA ====================
    {
        "model": "IPC-HDBW5442R-ASE",
        "brand": "Dahua",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo WizMind Dahua 4MP (2688x1520) 1/1.8\" Starlight+, lente fijo 2.8 mm (113° HFOV), ePoE, IR 50m.",
        "resolution_mp": 4.0,
        "width_px": 2688,
        "height_px": 1520,
        "sensor_width_mm": 7.18,
        "focal_min_mm": 2.8,
        "focal_max_mm": 2.8,
        "hfov_min_deg": 113.0,
        "hfov_max_deg": 113.0,
        "ir_range_m": 50.0,
        "poe_watts": 7.8,
        "default_height_m": 3.0,
        "list_price_usd": 325.00,
        "default_codec": "H.265 / Smart H.265+",
        "smart_codec_factor": 0.60,
    },
    {
        "model": "IPC-HFW5541E-ZE",
        "brand": "Dahua",
        "category": "Cámaras",
        "form_factor": "bullet",
        "description": "Cámara Bullet WizMind Dahua 5MP (2592x1944), motorizada 2.7–13.5 mm, SMD 3.0 / Protección Perimetral, IR 60m.",
        "resolution_mp": 5.0,
        "width_px": 2592,
        "height_px": 1944,
        "sensor_width_mm": 5.18,
        "focal_min_mm": 2.7,
        "focal_max_mm": 13.5,
        "hfov_min_deg": 28.0,
        "hfov_max_deg": 100.0,
        "ir_range_m": 60.0,
        "poe_watts": 10.2,
        "default_height_m": 4.0,
        "list_price_usd": 415.00,
        "default_codec": "H.265 / Smart H.265+",
        "smart_codec_factor": 0.60,
    },
    {
        "model": "IPC-HDW5442T-ZE",
        "brand": "Dahua",
        "category": "Cámaras",
        "form_factor": "turret",
        "description": "Cámara Eyeball/Turret WizMind Dahua 4MP 1/1.8\", varifocal motorizada 2.7–12 mm, Starlight+, IR 40m.",
        "resolution_mp": 4.0,
        "width_px": 2688,
        "height_px": 1520,
        "sensor_width_mm": 7.18,
        "focal_min_mm": 2.7,
        "focal_max_mm": 12.0,
        "hfov_min_deg": 35.0,
        "hfov_max_deg": 114.0,
        "ir_range_m": 40.0,
        "poe_watts": 9.5,
        "default_height_m": 3.2,
        "list_price_usd": 360.00,
        "default_codec": "H.265 / Smart H.265+",
        "smart_codec_factor": 0.60,
    },
    {
        "model": "SD5A425GA-HNR",
        "brand": "Dahua",
        "category": "Cámaras",
        "form_factor": "ptz",
        "description": "Cámara PTZ WizSense Dahua 4MP, Zoom Óptico 25x (4.8–120 mm), Auto-Tracking, IR 150m, PoE+.",
        "resolution_mp": 4.0,
        "width_px": 2560,
        "height_px": 1440,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 4.8,
        "focal_max_mm": 120.0,
        "hfov_min_deg": 2.8,
        "hfov_max_deg": 58.5,
        "ir_range_m": 150.0,
        "poe_watts": 25.0,
        "default_height_m": 6.0,
        "list_price_usd": 980.00,
        "default_codec": "H.265 / Smart H.265+",
        "smart_codec_factor": 0.62,
    },
    {
        "model": "IPC-EBW81242-AS-S2",
        "brand": "Dahua",
        "category": "Cámaras",
        "form_factor": "fisheye",
        "description": "Cámara Fisheye 360° Dahua WizMind 12MP (4000x3000), lente 1.85 mm, Mapa de Calor y Conteo, IR 15m.",
        "resolution_mp": 12.0,
        "width_px": 4000,
        "height_px": 3000,
        "sensor_width_mm": 7.6,
        "focal_min_mm": 1.85,
        "focal_max_mm": 1.85,
        "hfov_min_deg": 360.0,
        "hfov_max_deg": 360.0,
        "ir_range_m": 15.0,
        "poe_watts": 12.95,
        "default_height_m": 3.5,
        "list_price_usd": 690.00,
        "default_codec": "H.265 / Smart H.265+",
        "smart_codec_factor": 0.65,
    },

    # ==================== HANWHA VISION ====================
    {
        "model": "XND-6081RV",
        "brand": "Hanwha Vision",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo IP Hanwha Wisenet X 2MP (1080p), varifocal 2.8–12 mm, WiseStream II, IR 50m.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.57,
        "focal_min_mm": 2.8,
        "focal_max_mm": 12.0,
        "hfov_min_deg": 27.9,
        "hfov_max_deg": 119.5,
        "ir_range_m": 50.0,
        "poe_watts": 12.95,
        "default_height_m": 3.2,
        "list_price_usd": 790.00,
        "default_codec": "H.265 / WiseStream III",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "XNO-8082R",
        "brand": "Hanwha Vision",
        "category": "Cámaras",
        "form_factor": "bullet",
        "description": "Cámara Bullet IP Hanwha Wisenet X 5MP, varifocal 3.9–9.4 mm, WDR 120dB, IR 50m, ideal LPR y perímetro.",
        "resolution_mp": 5.0,
        "width_px": 2560,
        "height_px": 1920,
        "sensor_width_mm": 7.18,
        "focal_min_mm": 3.9,
        "focal_max_mm": 9.4,
        "hfov_min_deg": 38.7,
        "hfov_max_deg": 92.1,
        "ir_range_m": 50.0,
        "poe_watts": 12.95,
        "default_height_m": 4.2,
        "list_price_usd": 1080.00,
        "default_codec": "H.265 / WiseStream III",
        "smart_codec_factor": 0.55,
    },
    {
        "model": "XNF-9013RV",
        "brand": "Hanwha Vision",
        "category": "Cámaras",
        "form_factor": "fisheye",
        "description": "Cámara Fisheye 360° Hanwha Vision 12MP (3008x3008 útil), lente 1.08 mm, analítica IA, IR 15m.",
        "resolution_mp": 12.0,
        "width_px": 3008,
        "height_px": 3008,
        "sensor_width_mm": 7.6,
        "focal_min_mm": 1.08,
        "focal_max_mm": 1.08,
        "hfov_min_deg": 360.0,
        "hfov_max_deg": 360.0,
        "ir_range_m": 15.0,
        "poe_watts": 12.95,
        "default_height_m": 3.4,
        "list_price_usd": 860.00,
        "default_codec": "H.265 / WiseStream III",
        "smart_codec_factor": 0.60,
    },
    {
        "model": "XNP-6400RW",
        "brand": "Hanwha Vision",
        "category": "Cámaras",
        "form_factor": "ptz",
        "description": "Cámara PTZ Hanwha Vision 2MP Zoom Óptico 40x, seguimiento IA, IR 200m, IP66/IK10.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.57,
        "focal_min_mm": 4.25,
        "focal_max_mm": 170.0,
        "hfov_min_deg": 1.9,
        "hfov_max_deg": 65.6,
        "ir_range_m": 200.0,
        "poe_watts": 45.0,
        "default_height_m": 6.0,
        "list_price_usd": 2450.00,
        "default_codec": "H.265 / WiseStream III",
        "smart_codec_factor": 0.58,
    },

    # ==================== BOSCH ====================
    {
        "model": "NDE-5702-AL",
        "brand": "Bosch",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo Bosch FLEXIDOME IP 5100i 2MP (1080p), varifocal 3.2–10.5 mm, Starlight, IVA Pro, IR 45m.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.57,
        "focal_min_mm": 3.2,
        "focal_max_mm": 10.5,
        "hfov_min_deg": 31.0,
        "hfov_max_deg": 105.0,
        "ir_range_m": 45.0,
        "poe_watts": 11.5,
        "default_height_m": 3.2,
        "list_price_usd": 810.00,
        "default_codec": "H.265 / Intelligent Streaming",
        "smart_codec_factor": 0.56,
    },
    {
        "model": "NBE-5703-AL",
        "brand": "Bosch",
        "category": "Cámaras",
        "form_factor": "bullet",
        "description": "Cámara Bullet Bosch DINION IP 5100i 5MP (2560x1920), varifocal 3.2–10.5 mm, IR 60m, IP66/IK10.",
        "resolution_mp": 5.0,
        "width_px": 2560,
        "height_px": 1920,
        "sensor_width_mm": 7.18,
        "focal_min_mm": 3.2,
        "focal_max_mm": 10.5,
        "hfov_min_deg": 29.0,
        "hfov_max_deg": 98.0,
        "ir_range_m": 60.0,
        "poe_watts": 12.95,
        "default_height_m": 4.2,
        "list_price_usd": 980.00,
        "default_codec": "H.265 / Intelligent Streaming",
        "smart_codec_factor": 0.58,
    },
    {
        "model": "NDS-5704-F360",
        "brand": "Bosch",
        "category": "Cámaras",
        "form_factor": "fisheye",
        "description": "Cámara Panorámica Bosch FLEXIDOME 5100i IR 12MP 360°, IVA Pro, IR 15m.",
        "resolution_mp": 12.0,
        "width_px": 3008,
        "height_px": 3008,
        "sensor_width_mm": 7.6,
        "focal_min_mm": 1.26,
        "focal_max_mm": 1.26,
        "hfov_min_deg": 360.0,
        "hfov_max_deg": 360.0,
        "ir_range_m": 15.0,
        "poe_watts": 12.95,
        "default_height_m": 3.5,
        "list_price_usd": 950.00,
        "default_codec": "H.265 / Intelligent Streaming",
        "smart_codec_factor": 0.62,
    },
    {
        "model": "NDP-5512-Z30L",
        "brand": "Bosch",
        "category": "Cámaras",
        "form_factor": "ptz",
        "description": "Cámara PTZ Bosch AUTODOME IP Starlight 5100i IR 2MP, Zoom 30x, IR 200m, IP66.",
        "resolution_mp": 2.1,
        "width_px": 1920,
        "height_px": 1080,
        "sensor_width_mm": 5.57,
        "focal_min_mm": 4.5,
        "focal_max_mm": 135.0,
        "hfov_min_deg": 2.4,
        "hfov_max_deg": 61.0,
        "ir_range_m": 200.0,
        "poe_watts": 48.0,
        "default_height_m": 6.0,
        "list_price_usd": 2290.00,
        "default_codec": "H.265 / Intelligent Streaming",
        "smart_codec_factor": 0.60,
    },

    # ==================== HIKVISION ====================
    {
        "model": "DS-2CD2743G2-IZS",
        "brand": "Hikvision",
        "category": "Cámaras",
        "form_factor": "dome",
        "description": "Cámara Domo IP Hikvision AcuSense 4MP (2688x1520), varifocal 2.8–12 mm, IR 40m, IP67/IK10.",
        "resolution_mp": 4.0,
        "width_px": 2688,
        "height_px": 1520,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 2.8,
        "focal_max_mm": 12.0,
        "hfov_min_deg": 29.2,
        "hfov_max_deg": 95.8,
        "ir_range_m": 40.0,
        "poe_watts": 10.5,
        "default_height_m": 3.2,
        "list_price_usd": 340.00,
        "default_codec": "H.265+",
        "smart_codec_factor": 0.62,
    },
    {
        "model": "DS-2CD2646G2T-IZS",
        "brand": "Hikvision",
        "category": "Cámaras",
        "form_factor": "bullet",
        "description": "Cámara Bullet IP Hikvision DarkFighter AcuSense 4MP (2688x1520), varifocal 2.8–12 mm, IR 60m, IP67.",
        "resolution_mp": 4.0,
        "width_px": 2688,
        "height_px": 1520,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 2.8,
        "focal_max_mm": 12.0,
        "hfov_min_deg": 30.0,
        "hfov_max_deg": 108.0,
        "ir_range_m": 60.0,
        "poe_watts": 12.95,
        "default_height_m": 4.2,
        "list_price_usd": 410.00,
        "default_codec": "H.265+",
        "smart_codec_factor": 0.62,
    },
    {
        "model": "DS-2CD63C5G1-IVS",
        "brand": "Hikvision",
        "category": "Cámaras",
        "form_factor": "fisheye",
        "description": "Cámara Fisheye 360° Hikvision DeepinView 12MP (4000x3000), Mapa de calor, IR 15m.",
        "resolution_mp": 12.0,
        "width_px": 4000,
        "height_px": 3000,
        "sensor_width_mm": 7.6,
        "focal_min_mm": 1.29,
        "focal_max_mm": 1.29,
        "hfov_min_deg": 360.0,
        "hfov_max_deg": 360.0,
        "ir_range_m": 15.0,
        "poe_watts": 12.95,
        "default_height_m": 3.5,
        "list_price_usd": 680.00,
        "default_codec": "H.265+",
        "smart_codec_factor": 0.65,
    },
    {
        "model": "DS-2DE7A432IW-AEB",
        "brand": "Hikvision",
        "category": "Cámaras",
        "form_factor": "ptz",
        "description": "Cámara PTZ Hikvision DarkFighter AcuSense 4MP, Zoom Óptico 32x, IR 200m, IP66.",
        "resolution_mp": 4.0,
        "width_px": 2560,
        "height_px": 1440,
        "sensor_width_mm": 5.37,
        "focal_min_mm": 5.9,
        "focal_max_mm": 188.8,
        "hfov_min_deg": 2.3,
        "hfov_max_deg": 56.8,
        "ir_range_m": 200.0,
        "poe_watts": 42.0,
        "default_height_m": 6.0,
        "list_price_usd": 1420.00,
        "default_codec": "H.265+",
        "smart_codec_factor": 0.64,
    },
]

VMS_PLATFORM_DEFS: Dict[str, Dict[str, Any]] = {
    "genetec": {
        "key": "genetec",
        "name": "Genetec Security Center (Omnicast)",
        "vendor": "Genetec",
        "base_sku": "GSC-Om-E",
        "cam_sku": "GSC-Om-E-1C",
        "failover_sku": "GSC-Om-E-F",
        "sma_sku": "GSC-1U-SMA-1Y",
    },
    "axis_acs": {
        "key": "axis_acs",
        "name": "Axis Camera Station Pro",
        "vendor": "Axis",
        "base_sku": "ACS-PRO-BASE",
        "cam_sku": "ACS-PRO-1C",
        "failover_sku": "ACS-PRO-FO",
        "sma_sku": "ACS-PRO-SMA-1Y",
    },
    "avigilon_unity": {
        "key": "avigilon_unity",
        "name": "Avigilon Unity Video (ACC)",
        "vendor": "Avigilon",
        "base_sku": "UNITY-ACC-BASE",
        "cam_sku": "UNITY-ACC-1C",
        "failover_sku": "UNITY-ACC-FO",
        "sma_sku": "UNITY-ACC-SMA-1Y",
    },
    "dahua_dss": {
        "key": "dahua_dss",
        "name": "Dahua DSS Pro",
        "vendor": "Dahua",
        "base_sku": "DSS-PRO-BASE",
        "cam_sku": "DSS-PRO-1C",
        "failover_sku": "DSS-PRO-FO",
        "sma_sku": "DSS-PRO-SMA-1Y",
    },
    "hanwha_wave": {
        "key": "hanwha_wave",
        "name": "Hanwha Wisenet WAVE",
        "vendor": "Hanwha Vision",
        "base_sku": "WAVE-PRO-BASE",
        "cam_sku": "WAVE-PRO-01",
        "failover_sku": "WAVE-FO-01",
        "sma_sku": "WAVE-SMA-1Y",
    },
    "milestone_xprotect": {
        "key": "milestone_xprotect",
        "name": "Milestone XProtect",
        "vendor": "Milestone",
        "base_sku": "XPCO-BASE-BL",
        "cam_sku": "XPCO-DL-1C",
        "failover_sku": "XPCO-FO-REC",
        "sma_sku": "XPCO-CARE-1Y",
    },
}


# ---------------------------------------------------------------------------
# Catálogo de VMS (Genetec), Almacenamiento (Streamvault / Dell) y PoE
# ---------------------------------------------------------------------------
DEFAULT_INFRA_CATALOG: List[Dict[str, Any]] = [
    # Genetec Security Center (Omnicast)
    {
        "part_number": "GSC-Om-E",
        "brand": "Genetec",
        "category": "VMS / Licencias",
        "description": "Paquete Base Genetec Security Center Omnicast Enterprise (incluye Directory, Archiver y 1 cliente Security Desk).",
        "unit": "lic",
        "list_price_usd": 3850.00,
        "cost_type": "Material",
    },
    {
        "part_number": "GSC-Om-E-1C",
        "brand": "Genetec",
        "category": "VMS / Licencias",
        "description": "Licencia de conexión de 1 cámara IP para Genetec Security Center Omnicast Enterprise.",
        "unit": "lic",
        "list_price_usd": 295.00,
        "cost_type": "Material",
    },
    {
        "part_number": "GSC-Om-E-F",
        "brand": "Genetec",
        "category": "VMS / Licencias",
        "description": "Licencia Genetec Omnicast Enterprise Failover Archiver para alta disponibilidad N+1.",
        "unit": "lic",
        "list_price_usd": 1950.00,
        "cost_type": "Material",
    },
    {
        "part_number": "GSC-1U-SMA-1Y",
        "brand": "Genetec",
        "category": "VMS / Licencias",
        "description": "Genetec Advantage (SMA) soporte y actualizaciones de software por 1 año (por canal de cámara).",
        "unit": "lic",
        "list_price_usd": 48.00,
        "cost_type": "Material",
    },

    # Axis Camera Station Pro
    {
        "part_number": "ACS-PRO-BASE",
        "brand": "Axis",
        "category": "VMS / Licencias",
        "description": "Paquete Servidor Base Axis Camera Station Pro (consola central, administración de sitios y cliente unificado).",
        "unit": "lic",
        "list_price_usd": 980.00,
        "cost_type": "Material",
    },
    {
        "part_number": "ACS-PRO-1C",
        "brand": "Axis",
        "category": "VMS / Licencias",
        "description": "Licencia Device E-License Axis Camera Station Pro por 1 cámara / dispositivo IP.",
        "unit": "lic",
        "list_price_usd": 145.00,
        "cost_type": "Material",
    },
    {
        "part_number": "ACS-PRO-FO",
        "brand": "Axis",
        "category": "VMS / Licencias",
        "description": "Módulo de Redundancia y Alta Disponibilidad Axis Camera Station Pro Failover Server.",
        "unit": "lic",
        "list_price_usd": 1250.00,
        "cost_type": "Material",
    },
    {
        "part_number": "ACS-PRO-SMA-1Y",
        "brand": "Axis",
        "category": "VMS / Licencias",
        "description": "Soporte y mantenimiento anual Axis Camera Station Pro Software Care (por canal).",
        "unit": "lic",
        "list_price_usd": 28.00,
        "cost_type": "Material",
    },

    # Avigilon Unity Video (ACC)
    {
        "part_number": "UNITY-ACC-BASE",
        "brand": "Avigilon",
        "category": "VMS / Licencias",
        "description": "Servidor Base Avigilon Unity Video Enterprise (ACC Enterprise Site Management + Web Endpoint).",
        "unit": "lic",
        "list_price_usd": 2450.00,
        "cost_type": "Material",
    },
    {
        "part_number": "UNITY-ACC-1C",
        "brand": "Avigilon",
        "category": "VMS / Licencias",
        "description": "Licencia Avigilon Unity Video Enterprise para 1 canal de cámara IP (incluye analítica Appearance Search).",
        "unit": "lic",
        "list_price_usd": 265.00,
        "cost_type": "Material",
    },
    {
        "part_number": "UNITY-ACC-FO",
        "brand": "Avigilon",
        "category": "VMS / Licencias",
        "description": "Licencia de Redundancia Avigilon Unity Video Failover Connection (N+1).",
        "unit": "lic",
        "list_price_usd": 1650.00,
        "cost_type": "Material",
    },
    {
        "part_number": "UNITY-ACC-SMA-1Y",
        "brand": "Avigilon",
        "category": "VMS / Licencias",
        "description": "Plan Avigilon Smart Assurance / Upgrade Plan por 1 año (por canal de cámara).",
        "unit": "lic",
        "list_price_usd": 42.00,
        "cost_type": "Material",
    },

    # Dahua DSS Pro
    {
        "part_number": "DSS-PRO-BASE",
        "brand": "Dahua",
        "category": "VMS / Licencias",
        "description": "Licencia Base Servidor VMS Dahua DSS Pro V8 (gestión centralizada, videowall y mapas E-Map).",
        "unit": "lic",
        "list_price_usd": 1150.00,
        "cost_type": "Material",
    },
    {
        "part_number": "DSS-PRO-1C",
        "brand": "Dahua",
        "category": "VMS / Licencias",
        "description": "Licencia de Canal de Video IP para plataforma Dahua DSS Pro (1 cámara).",
        "unit": "lic",
        "list_price_usd": 65.00,
        "cost_type": "Material",
    },
    {
        "part_number": "DSS-PRO-FO",
        "brand": "Dahua",
        "category": "VMS / Licencias",
        "description": "Licencia Hot-Standby Failover Server para Dahua DSS Pro.",
        "unit": "lic",
        "list_price_usd": 950.00,
        "cost_type": "Material",
    },
    {
        "part_number": "DSS-PRO-SMA-1Y",
        "brand": "Dahua",
        "category": "VMS / Licencias",
        "description": "Soporte técnico y actualizaciones anuales Dahua DSS Pro Care (por canal).",
        "unit": "lic",
        "list_price_usd": 16.00,
        "cost_type": "Material",
    },

    # Hanwha Wisenet WAVE
    {
        "part_number": "WAVE-PRO-BASE",
        "brand": "Hanwha Vision",
        "category": "VMS / Licencias",
        "description": "Servidor Central Hanwha Wisenet WAVE VMS (arquitectura Hive sin cuota base de consola).",
        "unit": "lic",
        "list_price_usd": 0.00,
        "cost_type": "Material",
    },
    {
        "part_number": "WAVE-PRO-01",
        "brand": "Hanwha Vision",
        "category": "VMS / Licencias",
        "description": "Licencia Perpetua Wisenet WAVE Professional para 1 canal de grabación de cámara IP.",
        "unit": "lic",
        "list_price_usd": 115.00,
        "cost_type": "Material",
    },
    {
        "part_number": "WAVE-FO-01",
        "brand": "Hanwha Vision",
        "category": "VMS / Licencias",
        "description": "Módulo de conmutación por error automática (Server Failover Hive) Wisenet WAVE.",
        "unit": "lic",
        "list_price_usd": 750.00,
        "cost_type": "Material",
    },
    {
        "part_number": "WAVE-SMA-1Y",
        "brand": "Hanwha Vision",
        "category": "VMS / Licencias",
        "description": "Póliza de actualizaciones y soporte anual Hanwha WAVE (por canal).",
        "unit": "lic",
        "list_price_usd": 22.00,
        "cost_type": "Material",
    },

    # Milestone XProtect
    {
        "part_number": "XPCO-BASE-BL",
        "brand": "Milestone",
        "category": "VMS / Licencias",
        "description": "Licencia Base Servidor Milestone XProtect Corporate / Expert Management Server.",
        "unit": "lic",
        "list_price_usd": 2950.00,
        "cost_type": "Material",
    },
    {
        "part_number": "XPCO-DL-1C",
        "brand": "Milestone",
        "category": "VMS / Licencias",
        "description": "Licencia de Dispositivo (Device License) Milestone XProtect por 1 cámara IP.",
        "unit": "lic",
        "list_price_usd": 245.00,
        "cost_type": "Material",
    },
    {
        "part_number": "XPCO-FO-REC",
        "brand": "Milestone",
        "category": "VMS / Licencias",
        "description": "Licencia Milestone XProtect Failover Recording Server para continuidad operativa.",
        "unit": "lic",
        "list_price_usd": 1590.00,
        "cost_type": "Material",
    },
    {
        "part_number": "XPCO-CARE-1Y",
        "brand": "Milestone",
        "category": "VMS / Licencias",
        "description": "Suscripción Milestone Care Plus por 1 año (por licencia de dispositivo).",
        "unit": "lic",
        "list_price_usd": 45.00,
        "cost_type": "Material",
    },

    # Genetec Streamvault Appliances
    {
        "part_number": "SV-2010E-R8-32T",
        "brand": "Genetec",
        "category": "Almacenamiento Genetec",
        "description": "Appliance Genetec Streamvault SV-2010E Rack 2U, hasta 32 TB brutos (4x 8TB), Xeon, Security Center preinstalado.",
        "unit": "pza",
        "list_price_usd": 8450.00,
        "max_tb_raw": 32.0,
        "max_mbps": 350.0,
        "drive_bays": 4,
        "cost_type": "Material",
    },
    {
        "part_number": "SV-2010E-R8-64T",
        "brand": "Genetec",
        "category": "Almacenamiento Genetec",
        "description": "Appliance Genetec Streamvault SV-2010E Rack 2U, 64 TB brutos (8x 8TB), RAID 5/6, doble fuente redundante.",
        "unit": "pza",
        "list_price_usd": 12800.00,
        "max_tb_raw": 64.0,
        "max_mbps": 450.0,
        "drive_bays": 8,
        "cost_type": "Material",
    },
    {
        "part_number": "SV-4010E-R12-144T",
        "brand": "Genetec",
        "category": "Almacenamiento Genetec",
        "description": "Servidor de Grabación Genetec Streamvault SV-4010E Rack 2U, 144 TB brutos (12x 12TB), 10GbE SFP+, RAID 6.",
        "unit": "pza",
        "list_price_usd": 23900.00,
        "max_tb_raw": 144.0,
        "max_mbps": 900.0,
        "drive_bays": 12,
        "cost_type": "Material",
    },

    # Servidores Dell PowerEdge 16G Vigentes para Genetec Archiver / VMS
    {
        "part_number": "DELL-PE-R760XS-64T",
        "brand": "Dell",
        "category": "Servidores Dell",
        "description": "Servidor Dell PowerEdge R760xs (16G) 2U, Intel Xeon 4ta/5ta Gen, 32GB DDR5, PERC H755, iDRAC9 Ent, 8 bahías 3.5\" (config. 64 TB brutos para VMS).",
        "unit": "pza",
        "list_price_usd": 9600.00,
        "max_tb_raw": 64.0,
        "max_mbps": 700.0,
        "drive_bays": 8,
        "cost_type": "Material",
    },
    {
        "part_number": "DELL-PE-R760XS-144T",
        "brand": "Dell",
        "category": "Servidores Dell",
        "description": "Servidor Dell PowerEdge R760xs (16G) 2U, Dual Intel Xeon 4ta/5ta Gen, 64GB DDR5, PERC H755, 2x 25GbE SFP28, 12x 12TB SAS (144 TB brutos), iDRAC9 Ent.",
        "unit": "pza",
        "list_price_usd": 18400.00,
        "max_tb_raw": 144.0,
        "max_mbps": 1400.0,
        "drive_bays": 12,
        "cost_type": "Material",
    },
    {
        "part_number": "DELL-PE-R760XS-240T",
        "brand": "Dell",
        "category": "Servidores Dell",
        "description": "Servidor Dell PowerEdge R760xs 2U, Dual Xeon 4ta Gen, 128GB RAM, 12x 20TB Enterprise SAS (240 TB brutos), 2x 25GbE, iDRAC9 Ent.",
        "unit": "pza",
        "list_price_usd": 24800.00,
        "max_tb_raw": 240.0,
        "max_mbps": 1800.0,
        "drive_bays": 12,
        "cost_type": "Material",
    },

    # Switches PoE+ & Energía
    {
        "part_number": "SW-POE-24P-370W",
        "brand": "Dell / Networking",
        "category": "Networking PoE",
        "description": "Switch Administrable Capa 2/3 de 24 puertos Gigabit PoE+ (370W) + 4 uplinks SFP+ 10GbE para red de videovigilancia.",
        "unit": "pza",
        "list_price_usd": 1150.00,
        "ports": 24,
        "poe_budget_w": 370.0,
        "cost_type": "Material",
    },
    {
        "part_number": "SW-POE-48P-740W",
        "brand": "Dell / Networking",
        "category": "Networking PoE",
        "description": "Switch Administrable Capa 2/3 de 48 puertos Gigabit PoE+ (740W) + 4 uplinks SFP+ 10GbE para red de videovigilancia.",
        "unit": "pza",
        "list_price_usd": 2150.00,
        "ports": 48,
        "poe_budget_w": 740.0,
        "cost_type": "Material",
    },

    # Conectividad de Campo, Fibra Óptica, Fibra Energizada, Radios y Celdas Solares
    {
        "part_number": "UTP-CAT6-EXT-305",
        "brand": "Panduit / Belden",
        "category": "Cableado UTP",
        "description": "Bobina de Cable UTP Categoría 6 (305 m) para enlace de cámaras IP a IDF/Switch PoE.",
        "unit": "bobina",
        "list_price_usd": 245.00,
        "cost_type": "Material",
    },
    {
        "part_number": "UTP-JACK-PATCH",
        "brand": "Panduit",
        "category": "Cableado UTP",
        "description": "Kit de terminación por cámara: Jack RJ45 Cat6 + Patch Cord 1m + Plug RJ45 blindado.",
        "unit": "kit",
        "list_price_usd": 24.00,
        "cost_type": "Material",
    },
    {
        "part_number": "FO-OS2-6H-M",
        "brand": "Panduit / Corning",
        "category": "Fibra Óptica",
        "description": "Cable de Fibra Óptica Monomodo OS2 6 Hilos Exterior/Armada para enlaces de larga distancia CCTV.",
        "unit": "m",
        "list_price_usd": 2.40,
        "cost_type": "Material",
    },
    {
        "part_number": "SFP-1G-LX",
        "brand": "Genérico / Dell",
        "category": "Transceivers",
        "description": "Módulo Transceiver Óptico SFP 1Gbps Monomodo 10km LC Dúplex (para enlace fibra de cámara/gabinete).",
        "unit": "pza",
        "list_price_usd": 45.00,
        "cost_type": "Material",
    },
    {
        "part_number": "FO-HYB-PWR-M",
        "brand": "CommScope / Corning",
        "category": "Fibra Energizada",
        "description": "Cable Híbrido Fibra Óptica Energizada (2 hilos SM + 2 conductores 12 AWG) para alimentación DC remota.",
        "unit": "m",
        "list_price_usd": 5.80,
        "cost_type": "Material",
    },
    {
        "part_number": "CAB-NEMA4X-SWPOE",
        "brand": "MTnet / Industrial",
        "category": "Gabinete de Campo",
        "description": "Gabinete Exterior NEMA 4X c/ Switch PoE+ Industrial 8 puertos + 2 SFP + Fuente DC/Protección contra descargas.",
        "unit": "kit",
        "list_price_usd": 1290.00,
        "cost_type": "Material",
    },
    {
        "part_number": "RADIO-PTP-5GHZ-PAR",
        "brand": "Ubiquiti / Cambium",
        "category": "Enlaces de Radio",
        "description": "Enlace Inalámbrico de Radio Punto a Punto 5GHz Exterior IP67 (Par Emisor/Receptor + Inyectores PoE + Montajes).",
        "unit": "par",
        "list_price_usd": 420.00,
        "cost_type": "Material",
    },
    {
        "part_number": "SOLAR-KIT-200W",
        "brand": "MTnet Solar",
        "category": "Celdas Solares",
        "description": "Kit Celda Solar Autónoma 200W + Controlador MPPT + 2 Baterías Ciclo Profundo + Gabinete NEMA + Herraje en Poste.",
        "unit": "kit",
        "list_price_usd": 1650.00,
        "cost_type": "Material",
    },
    {
        "part_number": "DELL-EXP-DISK-16T",
        "brand": "Dell / Enterprise",
        "category": "Expansión Almacenamiento",
        "description": "Disco Duro Enterprise SAS/SATA 16TB 7.2K RPM Hot-Plug para crecimiento de almacenamiento en servidor existente.",
        "unit": "pza",
        "list_price_usd": 520.00,
        "cost_type": "Material",
    },
    {
        "part_number": "MT-CCTV-CONDUIT-M",
        "brand": "MTnet Services",
        "category": "Canalización",
        "description": "Suministro e instalación de tubería Conduit pared gruesa/galvanizada, coples, abrazaderas y registros por metro.",
        "unit": "m",
        "list_price_usd": 14.50,
        "cost_type": "Inst. Conduit",
    },
    {
        "part_number": "MT-CCTV-TRAY-M",
        "brand": "MTnet Services",
        "category": "Canalización",
        "description": "Suministro e instalación de escalerilla/charola portacables tipo malla o aluminio con soportes, trapecios y tornillería por metro.",
        "unit": "m",
        "list_price_usd": 24.50,
        "cost_type": "Inst. Conduit",
    },
    {
        "part_number": "MT-CCTV-SCS-DROP",
        "brand": "MTnet Services",
        "category": "Mano de Obra SCS",
        "description": "Tendido de cableado/fibra, remate en jack/pigtail, fusión o conectorización y certificación de enlace CCTV.",
        "unit": "enlace",
        "list_price_usd": 65.00,
        "cost_type": "Inst. SCS",
    },
]


# ---------------------------------------------------------------------------
# Persistencia SQLite para Modelos Propios, Listas de Precios y Descuentos
# ---------------------------------------------------------------------------
def _sync_cctv_catalog_from_gcs() -> None:
    """Hidrata modelos personalizados, listas de precios y descuentos CCTV desde GCS tras reinicio."""
    global _GCS_CCTV_HYDRATED
    if _GCS_CCTV_HYDRATED or not _use_gcs():
        return
    with _GCS_CCTV_LOCK:
        if _GCS_CCTV_HYDRATED:
            return
        try:
            bucket = _get_gcs_bucket()
            if bucket is None:
                _GCS_CCTV_HYDRATED = True
                return
            blob = bucket.blob(GCS_CCTV_CATALOG_BLOB)
            data = json.loads(blob.download_as_text(encoding="utf-8"))
            if isinstance(data, dict):
                with _open_db() as conn:
                    for m in data.get("custom_models") or []:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO cctv_custom_models (
                                model, brand, category, form_factor, description,
                                resolution_mp, width_px, height_px, sensor_width_mm,
                                focal_min_mm, focal_max_mm, hfov_min_deg, hfov_max_deg,
                                ir_range_m, poe_watts, default_height_m, list_price_usd,
                                default_codec, smart_codec_factor, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                m["model"], m["brand"], m.get("category", "Cámaras"), m.get("form_factor", "dome"),
                                m.get("description", ""), float(m.get("resolution_mp") or 4.0),
                                int(m.get("width_px") or 2560), int(m.get("height_px") or 1440),
                                float(m.get("sensor_width_mm") or 5.37), float(m.get("focal_min_mm") or 2.8),
                                float(m.get("focal_max_mm") or 2.8), float(m.get("hfov_min_deg") or 95.0),
                                float(m.get("hfov_max_deg") or 95.0), float(m.get("ir_range_m") or 30.0),
                                float(m.get("poe_watts") or 12.0), float(m.get("default_height_m") or 3.2),
                                float(m.get("list_price_usd") or 0.0), m.get("default_codec", "H.265"),
                                float(m.get("smart_codec_factor") or 0.60), m.get("updated_at") or "",
                            ),
                        )
                    for pl in data.get("price_lists") or []:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO cctv_price_lists (
                                id, name, brand_or_supplier, filename, currency, effective_date, items_count, uploaded_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                pl["id"], pl["name"], pl["brand_or_supplier"], pl["filename"],
                                pl.get("currency", "USD"), pl.get("effective_date", ""),
                                int(pl.get("items_count") or 0), pl.get("uploaded_at") or "",
                            ),
                        )
                    for pi in data.get("price_items") or []:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO cctv_price_items (
                                sku, list_id, brand, category, description, list_price, currency, unit, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                pi["sku"], pi["list_id"], pi.get("brand", ""), pi.get("category", ""),
                                pi.get("description", ""), float(pi.get("list_price") or 0.0),
                                pi.get("currency", "USD"), pi.get("unit", "pza"), pi.get("updated_at") or "",
                            ),
                        )
                    for dr in data.get("discounts") or []:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO cctv_discounts (
                                rule_key, rule_type, brand, category, sku, discount_pct, notes, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                dr["rule_key"], dr["rule_type"], dr.get("brand", ""), dr.get("category", ""),
                                dr.get("sku", ""), float(dr.get("discount_pct") or 0.0),
                                dr.get("notes", ""), dr.get("updated_at") or "",
                            ),
                        )
                    conn.commit()
        except GCSNotFound:
            pass
        except Exception:
            pass
        _GCS_CCTV_HYDRATED = True


def _persist_cctv_catalog_to_gcs() -> None:
    """Respalda modelos, listas de precios y descuentos CCTV en GCS de forma persistente."""
    if not _use_gcs():
        return
    with _GCS_CCTV_LOCK:
        try:
            bucket = _get_gcs_bucket()
            if bucket is None:
                return
            with _open_db() as conn:
                payload = {
                    "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "custom_models": [dict(r) for r in conn.execute("SELECT * FROM cctv_custom_models").fetchall()],
                    "price_lists": [dict(r) for r in conn.execute("SELECT * FROM cctv_price_lists").fetchall()],
                    "price_items": [dict(r) for r in conn.execute("SELECT * FROM cctv_price_items").fetchall()],
                    "discounts": [dict(r) for r in conn.execute("SELECT * FROM cctv_discounts").fetchall()],
                }
            bucket.blob(GCS_CCTV_CATALOG_BLOB).upload_from_string(
                json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                content_type="application/json; charset=utf-8",
            )
        except Exception:
            pass


def init_cctv_store() -> None:
    """Inicializa tablas para modelos de cámaras personalizados, listas de precios y descuentos."""
    init_db()
    with _open_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cctv_custom_models (
                model TEXT PRIMARY KEY,
                brand TEXT NOT NULL,
                category TEXT DEFAULT 'Cámaras',
                form_factor TEXT DEFAULT 'dome',
                description TEXT,
                resolution_mp REAL DEFAULT 4.0,
                width_px INTEGER DEFAULT 2560,
                height_px INTEGER DEFAULT 1440,
                sensor_width_mm REAL DEFAULT 5.37,
                focal_min_mm REAL DEFAULT 2.8,
                focal_max_mm REAL DEFAULT 2.8,
                hfov_min_deg REAL DEFAULT 95.0,
                hfov_max_deg REAL DEFAULT 95.0,
                ir_range_m REAL DEFAULT 30.0,
                poe_watts REAL DEFAULT 12.0,
                default_height_m REAL DEFAULT 3.2,
                list_price_usd REAL DEFAULT 0.0,
                default_codec TEXT DEFAULT 'H.265',
                smart_codec_factor REAL DEFAULT 0.60,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cctv_price_lists (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                brand_or_supplier TEXT NOT NULL,
                filename TEXT NOT NULL,
                currency TEXT DEFAULT 'USD',
                effective_date TEXT,
                items_count INTEGER DEFAULT 0,
                uploaded_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cctv_price_items (
                sku TEXT NOT NULL,
                list_id TEXT NOT NULL,
                brand TEXT,
                category TEXT,
                description TEXT,
                list_price REAL NOT NULL,
                currency TEXT DEFAULT 'USD',
                unit TEXT DEFAULT 'pza',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (sku, list_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cctv_pi_sku ON cctv_price_items(sku)")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cctv_discounts (
                rule_key TEXT PRIMARY KEY,
                rule_type TEXT NOT NULL,
                brand TEXT,
                category TEXT,
                sku TEXT,
                discount_pct REAL NOT NULL,
                notes TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    _sync_cctv_catalog_from_gcs()


def list_all_camera_models() -> List[Dict[str, Any]]:
    """Retorna modelos curados + modelos personalizados guardados por el usuario, enriquecidos con caché de fichas."""
    init_cctv_store()
    by_model: Dict[str, Dict[str, Any]] = {}
    for m in DEFAULT_CCTV_MODELS:
        copy_m = dict(m)
        copy_m["is_custom"] = False
        by_model[copy_m["model"].upper()] = copy_m

    with _open_db() as conn:
        rows = conn.execute("SELECT * FROM cctv_custom_models ORDER BY brand ASC, model ASC").fetchall()
        for r in rows:
            d = dict(r)
            d["is_custom"] = True
            by_model[str(d["model"]).upper()] = d

    try:
        from engineering_agents import get_cached_datasheets
        cache = get_cached_datasheets("cctv")
    except Exception:
        cache = {}

    for key_up, item in by_model.items():
        c = cache.get(key_up)
        if c:
            item["datasheet_verified"] = bool(c.get("is_fresh")) and c.get("lifecycle_status") == "active"
            item["lifecycle_status"] = c.get("lifecycle_status") or "active"
            item["replacement_sku"] = c.get("replacement_sku") or ""
            item["verified_at"] = c.get("verified_at") or ""
            item["source_url"] = c.get("source_url") or ""
        else:
            item["datasheet_verified"] = False
            item["lifecycle_status"] = "unverified"

    return list(by_model.values())


def _compute_hfov_from_focal(focal_mm: float, sensor_width_mm: float) -> float:
    if focal_mm <= 0 or sensor_width_mm <= 0:
        return 90.0
    rad = 2.0 * math.atan(sensor_width_mm / (2.0 * focal_mm))
    return round(max(2.0, min(180.0, math.degrees(rad))), 1)


def save_custom_camera_model(model_data: Dict[str, Any]) -> Dict[str, Any]:
    """Guarda o actualiza un modelo personalizado de cámara con parámetros ópticos."""
    init_cctv_store()
    model_name = str(model_data.get("model") or model_data.get("sku") or "").strip()
    if not model_name:
        raise ValueError("El nombre o SKU del modelo de cámara es obligatorio.")

    brand = str(model_data.get("brand") or "Custom").strip()
    form_factor = str(model_data.get("form_factor") or "dome").strip().lower()
    if form_factor not in ("dome", "bullet", "turret", "ptz", "fisheye", "multisensor"):
        form_factor = "dome"

    width_px = int(float(model_data.get("width_px") or 2560))
    height_px = int(float(model_data.get("height_px") or 1440))
    mp = float(model_data.get("resolution_mp") or round((width_px * height_px) / 1_000_000.0, 1))
    sensor_w = float(model_data.get("sensor_width_mm") or 5.37)
    focal_min = float(model_data.get("focal_min_mm") or 2.8)
    focal_max = float(model_data.get("focal_max_mm") or focal_min)
    if focal_max < focal_min:
        focal_max = focal_min

    if form_factor == "fisheye":
        hfov_min = 360.0
        hfov_max = 360.0
    else:
        raw_hfov_max = model_data.get("hfov_max_deg")
        raw_hfov_min = model_data.get("hfov_min_deg")
        hfov_max = float(raw_hfov_max) if raw_hfov_max not in (None, "", 0) else _compute_hfov_from_focal(focal_min, sensor_w)
        hfov_min = float(raw_hfov_min) if raw_hfov_min not in (None, "", 0) else _compute_hfov_from_focal(focal_max, sensor_w)
        if hfov_min > hfov_max:
            hfov_min, hfov_max = hfov_max, hfov_min

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    cleaned = {
        "model": model_name,
        "brand": brand,
        "category": "Cámaras",
        "form_factor": form_factor,
        "description": str(model_data.get("description") or f"Cámara {brand} {model_name} {mp}MP ({focal_min}–{focal_max}mm)").strip(),
        "resolution_mp": mp,
        "width_px": width_px,
        "height_px": height_px,
        "sensor_width_mm": sensor_w,
        "focal_min_mm": focal_min,
        "focal_max_mm": focal_max,
        "hfov_min_deg": hfov_min,
        "hfov_max_deg": hfov_max,
        "ir_range_m": float(model_data.get("ir_range_m") or 30.0),
        "poe_watts": float(model_data.get("poe_watts") or 12.0),
        "default_height_m": float(model_data.get("default_height_m") or 3.2),
        "list_price_usd": float(model_data.get("list_price_usd") or 0.0),
        "default_codec": str(model_data.get("default_codec") or "H.265"),
        "smart_codec_factor": float(model_data.get("smart_codec_factor") or 0.60),
        "updated_at": now_iso,
    }

    with _open_db() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO cctv_custom_models (
                model, brand, category, form_factor, description,
                resolution_mp, width_px, height_px, sensor_width_mm,
                focal_min_mm, focal_max_mm, hfov_min_deg, hfov_max_deg,
                ir_range_m, poe_watts, default_height_m, list_price_usd,
                default_codec, smart_codec_factor, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cleaned["model"], cleaned["brand"], cleaned["category"], cleaned["form_factor"],
                cleaned["description"], cleaned["resolution_mp"], cleaned["width_px"], cleaned["height_px"],
                cleaned["sensor_width_mm"], cleaned["focal_min_mm"], cleaned["focal_max_mm"],
                cleaned["hfov_min_deg"], cleaned["hfov_max_deg"], cleaned["ir_range_m"],
                cleaned["poe_watts"], cleaned["default_height_m"], cleaned["list_price_usd"],
                cleaned["default_codec"], cleaned["smart_codec_factor"], cleaned["updated_at"],
            ),
        )
        conn.commit()
    cleaned["is_custom"] = True
    _persist_cctv_catalog_to_gcs()
    return cleaned


def delete_custom_camera_model(model_name: str) -> bool:
    init_cctv_store()
    with _open_db() as conn:
        cur = conn.execute("DELETE FROM cctv_custom_models WHERE UPPER(model) = UPPER(?)", (model_name.strip(),))
        conn.commit()
        ok = cur.rowcount > 0
    if ok:
        _persist_cctv_catalog_to_gcs()
    return ok


# ---------------------------------------------------------------------------
# Cálculos Ópticos & DORI (EN 62676-4)
# ---------------------------------------------------------------------------
def compute_dori_distances_m(
    width_px: int,
    hfov_deg: float,
    mount_height_m: float = 3.2,
    target_height_m: float = 1.6,
    ir_range_m: float = 40.0,
) -> Dict[str, float]:
    """
    Calcula distancias horizontales reales (metros) para los 4 umbrales DORI
    con base en resolución horizontal, HFOV y diferencia de altura.
    Umbrales EN 62676-4:
      - Identificación: 250 px/m
      - Reconocimiento: 125 px/m
      - Observación:     62 px/m
      - Detección:       25 px/m
    """
    if hfov_deg >= 350.0:
        # Fisheye 360°: diámetro efectivo por radio ~ width_px / pi
        eff_fov_rad = math.radians(110.0)
    else:
        eff_fov_rad = math.radians(max(2.0, min(175.0, hfov_deg)))

    tan_half = math.tan(eff_fov_rad / 2.0)
    dh = max(0.0, float(mount_height_m) - float(target_height_m))

    def _dist_for_ppm(ppm: float) -> float:
        if tan_half <= 0 or ppm <= 0:
            return 0.0
        # W_slant = 2 * R * tan(hfov/2) = width_px / ppm  =>  R = width_px / (2 * ppm * tan(hfov/2))
        slant_r = float(width_px) / (2.0 * ppm * tan_half)
        if slant_r <= dh:
            return 0.0
        horiz_d = math.sqrt(max(0.0, slant_r * slant_r - dh * dh))
        return round(min(horiz_d, 260.0), 1)

    return {
        "identification_m": _dist_for_ppm(250.0),
        "recognition_m": _dist_for_ppm(125.0),
        "observation_m": _dist_for_ppm(62.0),
        "detection_m": _dist_for_ppm(25.0),
        "ir_range_m": round(float(ir_range_m), 1),
    }


# ---------------------------------------------------------------------------
# Gestor de Listas de Precios y Reglas de Descuento del Fabricante
# ---------------------------------------------------------------------------
def _norm_sku(val: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(val or "").upper())


def list_discount_rules() -> List[Dict[str, Any]]:
    init_cctv_store()
    with _open_db() as conn:
        rows = conn.execute(
            "SELECT * FROM cctv_discounts ORDER BY rule_type ASC, brand ASC, sku ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_discount_rule(rule: Dict[str, Any]) -> Dict[str, Any]:
    init_cctv_store()
    rule_type = str(rule.get("rule_type") or "brand").strip().lower()
    if rule_type not in ("brand", "category", "sku"):
        rule_type = "brand"
    brand = str(rule.get("brand") or "").strip()
    category = str(rule.get("category") or "").strip()
    sku = str(rule.get("sku") or "").strip()
    pct = max(0.0, min(95.0, float(rule.get("discount_pct") or 0.0)))
    notes = str(rule.get("notes") or "").strip()

    if rule_type == "sku":
        if not sku:
            raise ValueError("Especifica el SKU para la regla de descuento por SKU.")
        rule_key = f"SKU::{_norm_sku(sku)}"
    elif rule_type == "category":
        if not brand or not category:
            raise ValueError("Especifica marca y categoría para la regla.")
        rule_key = f"CAT::{brand.upper()}::{category.upper()}"
    else:
        if not brand:
            raise ValueError("Especifica la marca para la regla de descuento.")
        rule_key = f"BRAND::{brand.upper()}"

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with _open_db() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO cctv_discounts (rule_key, rule_type, brand, category, sku, discount_pct, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (rule_key, rule_type, brand, category, sku, pct, notes, now_iso),
        )
        conn.commit()
    _persist_cctv_catalog_to_gcs()
    return {
        "rule_key": rule_key,
        "rule_type": rule_type,
        "brand": brand,
        "category": category,
        "sku": sku,
        "discount_pct": pct,
        "notes": notes,
        "updated_at": now_iso,
    }


def delete_discount_rule(rule_key: str) -> bool:
    init_cctv_store()
    with _open_db() as conn:
        cur = conn.execute("DELETE FROM cctv_discounts WHERE rule_key = ?", (rule_key,))
        conn.commit()
        ok = cur.rowcount > 0
    if ok:
        _persist_cctv_catalog_to_gcs()
    return ok


def _parse_pricelist_tabular_bytes(filename: str, content: bytes, default_brand: str, default_currency: str) -> List[Dict[str, Any]]:
    """Extrae filas de lista de precios desde CSV o Excel preservando Precio Lista explícito."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    rows: List[List[Any]] = []
    if ext == "csv":
        text = content.decode("utf-8", errors="replace")
        # Detectar delimitador
        sep = ";" if text.count(";") > text.count(",") else ","
        reader = csv.reader(io.StringIO(text), delimiter=sep)
        rows = [r for r in reader if any(str(c or "").strip() for c in r)]
    elif ext in ("xlsx", "xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                if any(c is not None and str(c).strip() != "" for c in row):
                    rows.append(list(row))
    else:
        return []

    if not rows:
        return []

    # Buscar fila de encabezados en primeras 12 filas
    header_idx = -1
    col_map: Dict[str, int] = {}
    for idx, r in enumerate(rows[:12]):
        cells = [str(c or "").strip().lower() for c in r]
        joined = " | ".join(cells)
        if any(k in joined for k in ("sku", "modelo", "model", "part", "número de parte", "numero de parte", "clave")) and any(
            k in joined for k in ("precio", "price", "msrp", "lista", "costo", "cost")
        ):
            header_idx = idx
            for c_idx, h in enumerate(cells):
                if not h:
                    continue
                if "sku" not in col_map and any(k in h for k in ("sku", "modelo", "model", "part_number", "part number", "número de parte", "numero de parte", "clave")):
                    col_map["sku"] = c_idx
                elif "brand" not in col_map and any(k in h for k in ("marca", "brand", "fabricante", "vendor")):
                    col_map["brand"] = c_idx
                elif "category" not in col_map and any(k in h for k in ("categor", "linea", "línea", "familia", "tipo")):
                    col_map["category"] = c_idx
                elif "description" not in col_map and any(k in h for k in ("descrip", "nombre", "producto", "concepto")):
                    col_map["description"] = c_idx
                elif "list_price" not in col_map and any(k in h for k in ("precio lista", "lista", "msrp", "gpl", "list price", "precio", "price", "costo", "cost")):
                    col_map["list_price"] = c_idx
                elif "currency" not in col_map and any(k in h for k in ("moneda", "currency", "divisa")):
                    col_map["currency"] = c_idx
                elif "unit" not in col_map and any(k in h for k in ("unidad", "unit", "uom")):
                    col_map["unit"] = c_idx
            break

    extracted: List[Dict[str, Any]] = []
    if header_idx >= 0 and "sku" in col_map and "list_price" in col_map:
        for r in rows[header_idx + 1:]:
            sku_idx = col_map["sku"]
            pr_idx = col_map["list_price"]
            if sku_idx >= len(r) or pr_idx >= len(r):
                continue
            sku = str(r[sku_idx] or "").strip()
            raw_price = r[pr_idx]
            if not sku or raw_price is None:
                continue
            if isinstance(raw_price, (int, float)):
                price = float(raw_price)
            else:
                cleaned_p = re.sub(r"[^0-9.\-]", "", str(raw_price).replace(",", ""))
                try:
                    price = float(cleaned_p) if cleaned_p else 0.0
                except ValueError:
                    price = 0.0
            if price <= 0:
                continue

            brand_val = str(r[col_map["brand"]] or "").strip() if "brand" in col_map and col_map["brand"] < len(r) else ""
            cat_val = str(r[col_map["category"]] or "").strip() if "category" in col_map and col_map["category"] < len(r) else ""
            desc_val = str(r[col_map["description"]] or "").strip() if "description" in col_map and col_map["description"] < len(r) else sku
            curr_val = str(r[col_map["currency"]] or "").strip().upper() if "currency" in col_map and col_map["currency"] < len(r) else default_currency
            if curr_val not in ("USD", "MXN"):
                curr_val = default_currency
            unit_val = str(r[col_map["unit"]] or "").strip() if "unit" in col_map and col_map["unit"] < len(r) else "pza"

            extracted.append({
                "sku": sku,
                "brand": brand_val or default_brand,
                "category": cat_val or "Material",
                "description": desc_val or sku,
                "list_price": round(price, 2),
                "currency": curr_val,
                "unit": unit_val or "pza",
            })
    return extracted


def upload_cctv_price_list(
    name: str,
    brand_or_supplier: str,
    filename: str,
    content: Optional[bytes] = None,
    raw_text: str = "",
    currency: str = "USD",
    effective_date: str = "",
) -> Dict[str, Any]:
    """
    Sube o actualiza una lista de precios (Excel/CSV/PDF/texto), detecta cambios de
    Precio Lista respecto a listas previas del mismo fabricante/proveedor y guarda en BD.
    """
    init_cctv_store()
    brand_clean = str(brand_or_supplier or "General").strip()
    curr_clean = "MXN" if str(currency or "USD").upper() == "MXN" else "USD"
    eff_date = str(effective_date or datetime.date.today().isoformat()).strip()

    parsed_items: List[Dict[str, Any]] = []
    if content:
        parsed_items = _parse_pricelist_tabular_bytes(filename, content, brand_clean, curr_clean)
        if not parsed_items:
            res = parse_supplier_quote_file(filename, content, default_currency=curr_clean)
            for it in res.get("items", []):
                sku = str(it.get("part_number") or "").strip()
                cost = float(it.get("unit_cost") or 0.0)
                if sku and cost > 0:
                    parsed_items.append({
                        "sku": sku,
                        "brand": str(it.get("vendor") or brand_clean).strip(),
                        "category": "Cámaras / CCTV",
                        "description": str(it.get("description") or sku).strip(),
                        "list_price": round(cost, 2),
                        "currency": str(res.get("detected_currency") or curr_clean),
                        "unit": str(it.get("unit") or "pza"),
                    })
    elif raw_text.strip():
        res = parse_supplier_quote_text(raw_text, default_currency=curr_clean)
        for it in res.get("items", []):
            sku = str(it.get("part_number") or "").strip()
            cost = float(it.get("unit_cost") or 0.0)
            if sku and cost > 0:
                parsed_items.append({
                    "sku": sku,
                    "brand": str(it.get("vendor") or brand_clean).strip(),
                    "category": "Cámaras / CCTV",
                    "description": str(it.get("description") or sku).strip(),
                    "list_price": round(cost, 2),
                    "currency": str(res.get("detected_currency") or curr_clean),
                    "unit": str(it.get("unit") or "pza"),
                })

    if not parsed_items:
        raise ValueError("No se encontraron SKUs con precio válido en el archivo o texto de lista de precios.")

    # Comparar contra precios previos en BD para detectar aumentos/bajas
    prev_prices: Dict[str, float] = {}
    with _open_db() as conn:
        rows = conn.execute(
            """
            SELECT pi.sku, pi.list_price
            FROM cctv_price_items pi
            JOIN cctv_price_lists pl ON pi.list_id = pl.id
            ORDER BY pl.uploaded_at ASC
            """
        ).fetchall()
        for r in rows:
            prev_prices[_norm_sku(r["sku"])] = float(r["list_price"])

    diff_stats = {"new": 0, "up": 0, "down": 0, "unchanged": 0, "changes_sample": []}
    for it in parsed_items:
        nk = _norm_sku(it["sku"])
        if nk not in prev_prices:
            diff_stats["new"] += 1
        else:
            old_p = prev_prices[nk]
            new_p = float(it["list_price"])
            if abs(new_p - old_p) < 0.01:
                diff_stats["unchanged"] += 1
            elif new_p > old_p:
                diff_stats["up"] += 1
                if len(diff_stats["changes_sample"]) < 12:
                    diff_stats["changes_sample"].append({"sku": it["sku"], "old": old_p, "new": new_p, "trend": "up"})
            else:
                diff_stats["down"] += 1
                if len(diff_stats["changes_sample"]) < 12:
                    diff_stats["changes_sample"].append({"sku": it["sku"], "old": old_p, "new": new_p, "trend": "down"})

    list_id = f"PL-{uuid.uuid4().hex[:8].upper()}"
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    list_name = str(name or f"Lista {brand_clean} ({eff_date})").strip()

    with _open_db() as conn:
        conn.execute(
            """
            INSERT INTO cctv_price_lists (id, name, brand_or_supplier, filename, currency, effective_date, items_count, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (list_id, list_name, brand_clean, filename or "texto", curr_clean, eff_date, len(parsed_items), now_iso),
        )
        for it in parsed_items:
            conn.execute(
                """
                INSERT OR REPLACE INTO cctv_price_items (sku, list_id, brand, category, description, list_price, currency, unit, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    it["sku"], list_id, it["brand"], it["category"],
                    it["description"], float(it["list_price"]), it["currency"], it["unit"], now_iso,
                ),
            )
        conn.commit()
    _persist_cctv_catalog_to_gcs()

    return {
        "status": "ok",
        "price_list": {
            "id": list_id,
            "name": list_name,
            "brand_or_supplier": brand_clean,
            "filename": filename,
            "currency": curr_clean,
            "effective_date": eff_date,
            "items_count": len(parsed_items),
            "uploaded_at": now_iso,
        },
        "diff_summary": diff_stats,
    }


def list_cctv_price_lists() -> List[Dict[str, Any]]:
    init_cctv_store()
    with _open_db() as conn:
        rows = conn.execute("SELECT * FROM cctv_price_lists ORDER BY uploaded_at DESC").fetchall()
    return [dict(r) for r in rows]


def delete_cctv_price_list(list_id: str) -> bool:
    init_cctv_store()
    with _open_db() as conn:
        conn.execute("DELETE FROM cctv_price_items WHERE list_id = ?", (list_id,))
        cur = conn.execute("DELETE FROM cctv_price_lists WHERE id = ?", (list_id,))
        conn.commit()
        ok = cur.rowcount > 0
    if ok:
        _persist_cctv_catalog_to_gcs()
    return ok


def _resolve_discount_for_item(
    sku: str,
    brand: str,
    category: str,
    rules: List[Dict[str, Any]],
) -> Tuple[float, str]:
    """Precedencia: SKU exacto > Marca+Categoría > Marca."""
    nsku = _norm_sku(sku)
    b_up = str(brand or "").strip().upper()
    c_up = str(category or "").strip().upper()

    for r in rules:
        if r.get("rule_type") == "sku" and _norm_sku(r.get("sku")) == nsku and nsku:
            return float(r["discount_pct"]), f"Descuento SKU ({r['discount_pct']:.1f}%)"
    for r in rules:
        if r.get("rule_type") == "category":
            rb = str(r.get("brand") or "").strip().upper()
            rc = str(r.get("category") or "").strip().upper()
            if rb == b_up and rc == c_up and rb:
                return float(r["discount_pct"]), f"Descuento {r['brand']} / {r['category']} ({r['discount_pct']:.1f}%)"
    for r in rules:
        if r.get("rule_type") == "brand":
            rb = str(r.get("brand") or "").strip().upper()
            if rb and (rb == b_up or rb in b_up or b_up in rb):
                return float(r["discount_pct"]), f"Descuento Marca {r['brand']} ({r['discount_pct']:.1f}%)"
    return 0.0, "Sin descuento configurado (Precio Lista)"


def apply_price_lists_and_discounts(bom_items: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Cruza cada partida del BOM CCTV contra las listas de precios subidas y reglas de descuento.
    Agrega trazabilidad clara: list_price, discount_pct, net_cost, discount_status y origen de lista.
    """
    init_cctv_store()
    rules = list_discount_rules()

    latest_by_sku: Dict[str, Dict[str, Any]] = {}
    with _open_db() as conn:
        rows = conn.execute(
            """
            SELECT pi.*, pl.name as list_name, pl.effective_date, pl.uploaded_at
            FROM cctv_price_items pi
            JOIN cctv_price_lists pl ON pi.list_id = pl.id
            ORDER BY pl.uploaded_at ASC
            """
        ).fetchall()
        for r in rows:
            d = dict(r)
            latest_by_sku[_norm_sku(d["sku"])] = d

    enriched: List[Dict[str, Any]] = []
    stats = {"total_items": 0, "from_pricelist": 0, "discounted": 0, "list_only": 0, "unmatched": 0}

    for item in bom_items:
        row = dict(item)
        stats["total_items"] += 1
        sku = str(row.get("part_number") or row.get("sku") or "").strip()
        nsku = _norm_sku(sku)
        brand = str(row.get("vendor") or row.get("brand") or "").strip()
        category = str(row.get("category") or "Material").strip()

        pl_entry = latest_by_sku.get(nsku)
        if pl_entry:
            list_price = float(pl_entry["list_price"])
            price_currency = str(pl_entry.get("currency") or row.get("unit_currency") or "USD")
            brand = brand or str(pl_entry.get("brand") or "")
            category = str(pl_entry.get("category") or category)
            pl_source = f"{pl_entry['list_name']} ({pl_entry.get('effective_date') or ''})"
            in_pricelist = True
            stats["from_pricelist"] += 1
        else:
            list_price = float(row.get("list_price") or row.get("unit_cost") or 0.0)
            price_currency = str(row.get("unit_currency") or "USD")
            pl_source = str(row.get("price_source") or "Catálogo Referencia MTnet")
            in_pricelist = False
            stats["unmatched"] += 1

        disc_pct, disc_label = _resolve_discount_for_item(sku, brand, category, rules)
        if disc_pct > 0:
            net_cost = round(list_price * (1.0 - disc_pct / 100.0), 2)
            disc_status = "discounted"
            stats["discounted"] += 1
        else:
            net_cost = round(list_price, 2)
            disc_status = "list_only" if in_pricelist else "no_pricelist"
            stats["list_only"] += 1

        row["list_price"] = round(list_price, 2)
        row["discount_pct"] = round(disc_pct, 2)
        row["discount_label"] = disc_label
        row["discount_status"] = disc_status
        row["in_pricelist"] = in_pricelist
        row["price_list_source"] = pl_source
        row["unit_cost"] = net_cost
        row["unit_currency"] = price_currency
        enriched.append(row)

    return enriched, stats


# ---------------------------------------------------------------------------
# Motor de Cálculo de Diseño CCTV, Almacenamiento y BOM
# ---------------------------------------------------------------------------
def _estimate_camera_bitrate_mbps(
    resolution_mp: float,
    fps: float,
    codec: str,
    complexity: str,
    smart_codec_factor: float = 0.60,
) -> float:
    """Estima bitrate promedio (Mbps) realista para cámaras H.264 / H.265 / Smart Codec."""
    base_h264_15fps = max(1.0, float(resolution_mp) * 1.15)
    fps_factor = max(0.2, float(fps) / 15.0) ** 0.72
    comp_map = {"low": 0.75, "medium": 1.0, "high": 1.38}
    comp_factor = comp_map.get(str(complexity or "medium").lower(), 1.0)

    c_low = str(codec or "H.265").lower()
    if "smart" in c_low or "zipstream" in c_low or "hdsm" in c_low or "h.265+" in c_low:
        codec_factor = 0.56 * float(smart_codec_factor or 0.60) / 0.60
    elif "265" in c_low:
        codec_factor = 0.68
    else:
        codec_factor = 1.0

    mbps = base_h264_15fps * fps_factor * comp_factor * codec_factor
    return round(max(0.45, mbps), 2)


def _resolve_vms_config(
    storage_cfg: Dict[str, Any],
    infra_map: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Resuelve la plataforma VMS seleccionada (o personalizada) y sus SKUs de licenciamiento."""
    raw_plat = str(storage_cfg.get("vms_platform") or "genetec").strip()
    plat_key = raw_plat.lower()
    custom_name = str(storage_cfg.get("vms_custom_name") or "").strip()
    vms_research = storage_cfg.get("vms_research") or {}

    if plat_key in VMS_PLATFORM_DEFS:
        cfg = VMS_PLATFORM_DEFS[plat_key]
        return {
            "key": cfg["key"],
            "name": cfg["name"],
            "vendor": cfg["vendor"],
            "base": infra_map[cfg["base_sku"]],
            "cam": infra_map[cfg["cam_sku"]],
            "failover": infra_map[cfg["failover_sku"]],
            "sma": infra_map[cfg["sma_sku"]],
        }

    # Alias rápidos en texto libre
    if "axis" in plat_key or "acs" in plat_key:
        return _resolve_vms_config({"vms_platform": "axis_acs"}, infra_map)
    if "avigilon" in plat_key or "unity" in plat_key or "acc" in plat_key:
        return _resolve_vms_config({"vms_platform": "avigilon_unity"}, infra_map)
    if "dahua" in plat_key or "dss" in plat_key:
        return _resolve_vms_config({"vms_platform": "dahua_dss"}, infra_map)
    if "hanwha" in plat_key or "wave" in plat_key or "wisenet" in plat_key:
        return _resolve_vms_config({"vms_platform": "hanwha_wave"}, infra_map)
    if "milestone" in plat_key or "xprotect" in plat_key:
        return _resolve_vms_config({"vms_platform": "milestone_xprotect"}, infra_map)
    if "genetec" in plat_key or "omnicast" in plat_key:
        return _resolve_vms_config({"vms_platform": "genetec"}, infra_map)

    # Plataforma VMS personalizada ("Otro") o investigada en web
    display_name = (
        custom_name
        or str(vms_research.get("vms_name") or "").strip()
        or (raw_plat if plat_key not in ("otro", "other", "custom", "") else "VMS Personalizado")
    )
    slug = re.sub(r"[^A-Z0-9]+", "-", display_name.upper()).strip("-")[:10] or "CUSTOM"
    vendor = str(vms_research.get("vendor") or display_name.split()[0] or "VMS").strip()

    base_pn = str(vms_research.get("base_part_number") or f"VMS-{slug}-BASE").strip()
    cam_pn = str(vms_research.get("cam_part_number") or f"VMS-{slug}-1C").strip()
    sma_pn = str(vms_research.get("sma_part_number") or f"VMS-{slug}-SMA-1Y").strip()
    fo_pn = f"VMS-{slug}-FO"

    try:
        base_price = max(0.0, float(vms_research.get("base_price_usd") or 1200.0))
    except (TypeError, ValueError):
        base_price = 1200.0
    try:
        cam_price = max(0.0, float(vms_research.get("cam_price_usd") or 150.0))
    except (TypeError, ValueError):
        cam_price = 150.0
    try:
        sma_price = max(0.0, float(vms_research.get("sma_price_usd") or 28.0))
    except (TypeError, ValueError):
        sma_price = 28.0

    return {
        "key": "custom",
        "name": display_name,
        "vendor": vendor,
        "base": {
            "part_number": base_pn,
            "brand": vendor,
            "category": "VMS / Licencias",
            "description": str(vms_research.get("base_description") or f"Licencia Servidor Base VMS {display_name} (gestión central, cliente y grabación)."),
            "unit": "lic",
            "list_price_usd": round(base_price, 2),
            "cost_type": "Material",
        },
        "cam": {
            "part_number": cam_pn,
            "brand": vendor,
            "category": "VMS / Licencias",
            "description": str(vms_research.get("cam_description") or f"Licencia de conexión por canal de 1 cámara IP para {display_name}."),
            "unit": "lic",
            "list_price_usd": round(cam_price, 2),
            "cost_type": "Material",
        },
        "failover": {
            "part_number": fo_pn,
            "brand": vendor,
            "category": "VMS / Licencias",
            "description": f"Licencia de redundancia Failover N+1 para servidor {display_name}.",
            "unit": "lic",
            "list_price_usd": round(max(650.0, base_price * 0.75), 2),
            "cost_type": "Material",
        },
        "sma": {
            "part_number": sma_pn,
            "brand": vendor,
            "category": "VMS / Licencias",
            "description": f"Soporte técnico y actualizaciones anuales {display_name} (por canal).",
            "unit": "lic",
            "list_price_usd": round(sma_price, 2),
            "cost_type": "Material",
        },
    }


def _synthesize_fallback_models(brand_name: str) -> List[Dict[str, Any]]:
    """Genera perfiles ópticos preliminares (marcados sin validar) si no hay conectividad web."""
    b = brand_name.strip() or "Genérica"
    slug = re.sub(r"[^A-Z0-9]+", "", b.upper())[:6] or "CAM"
    specs = [
        {
            "model": f"{slug}-DOME-2MP-VF",
            "brand": b,
            "form_factor": "dome",
            "is_synthesized": True,
            "datasheet_verified": False,
            "description": f"[SIN VALIDAR] Cámara Domo IP {b} 2MP (1080p), lente varifocal 2.8–12 mm, WDR 120dB, IR 40m.",
            "resolution_mp": 2.1,
            "width_px": 1920,
            "height_px": 1080,
            "sensor_width_mm": 5.37,
            "focal_min_mm": 2.8,
            "focal_max_mm": 12.0,
            "hfov_min_deg": 32.0,
            "hfov_max_deg": 102.0,
            "ir_range_m": 40.0,
            "poe_watts": 11.0,
            "default_height_m": 3.2,
            "list_price_usd": 420.0,
            "default_codec": "H.265",
            "smart_codec_factor": 0.62,
        },
        {
            "model": f"{slug}-BULLET-5MP-LPR",
            "brand": b,
            "form_factor": "bullet",
            "is_synthesized": True,
            "datasheet_verified": False,
            "description": f"[SIN VALIDAR] Cámara Bullet Exterior {b} 5MP (2560x1920), lente varifocal 3.6–11 mm, IR 60m, IP67/IK10.",
            "resolution_mp": 5.0,
            "width_px": 2560,
            "height_px": 1920,
            "sensor_width_mm": 7.18,
            "focal_min_mm": 3.6,
            "focal_max_mm": 11.0,
            "hfov_min_deg": 34.0,
            "hfov_max_deg": 94.0,
            "ir_range_m": 60.0,
            "poe_watts": 12.95,
            "default_height_m": 4.2,
            "list_price_usd": 560.0,
            "default_codec": "H.265",
            "smart_codec_factor": 0.62,
        },
        {
            "model": f"{slug}-FISH-12MP",
            "brand": b,
            "form_factor": "fisheye",
            "description": f"Cámara Fisheye 360° {b} 12MP (3008x3008 útil), cobertura cenital 360°, IR 15m.",
            "resolution_mp": 12.0,
            "width_px": 3008,
            "height_px": 3008,
            "sensor_width_mm": 7.6,
            "focal_min_mm": 1.4,
            "focal_max_mm": 1.4,
            "hfov_min_deg": 360.0,
            "hfov_max_deg": 360.0,
            "ir_range_m": 15.0,
            "poe_watts": 12.95,
            "default_height_m": 3.4,
            "list_price_usd": 650.0,
            "default_codec": "H.265",
            "smart_codec_factor": 0.65,
        },
        {
            "model": f"{slug}-PTZ-30X",
            "brand": b,
            "form_factor": "ptz",
            "description": f"Cámara PTZ {b} 2MP Zoom Óptico 30x, IR 180m, exterior IP66 para patios.",
            "resolution_mp": 2.1,
            "width_px": 1920,
            "height_px": 1080,
            "sensor_width_mm": 5.37,
            "focal_min_mm": 4.5,
            "focal_max_mm": 135.0,
            "hfov_min_deg": 2.3,
            "hfov_max_deg": 62.0,
            "ir_range_m": 180.0,
            "poe_watts": 42.0,
            "default_height_m": 6.0,
            "list_price_usd": 1490.0,
            "default_codec": "H.265",
            "smart_codec_factor": 0.62,
        },
    ]
    saved = []
    for sp in specs:
        try:
            saved.append(save_custom_camera_model(sp))
        except Exception:
            saved.append(sp)
    return saved


def research_cctv_brand_and_vms_online(
    camera_brand: str,
    vms_name: str = "",
    roles_needed: Optional[List[str]] = None,
    custom_notes: str = "",
) -> Dict[str, Any]:
    """
    Consulta en la web (vía Gemini + Google Search grounding) las hojas técnicas
    oficiales (datasheets) de cámaras de la marca indicada y la arquitectura / SKUs
    de licenciamiento del VMS elegido, guardando los modelos válidos en SQLite.
    """
    brand_clean = str(camera_brand or "Axis").strip()
    vms_clean = str(vms_name or "").strip()
    roles = roles_needed or ["dome (access/corridor/open_area)", "bullet (perimeter/lpr)", "fisheye (360)", "ptz (yard)"]

    # Si no hay clave de Gemini configurada, devolver fallback elegante sin romper flujo
    try:
        from ai_diagrams import (
            AIDiagramError,
            _extract_json,
            _grounding_sources,
            _post,
            _text_of,
            get_api_key,
            text_model,
        )
        has_key = bool(get_api_key())
    except Exception:
        has_key = False

    if not has_key:
        existing_brand = [
            m for m in list_all_camera_models()
            if brand_clean.lower() in str(m.get("brand") or "").lower()
        ]
        fallback_models = existing_brand if existing_brand else _synthesize_fallback_models(brand_clean)
        return {
            "status": "ok",
            "source": "local_fallback",
            "camera_brand": brand_clean,
            "vms_name": vms_clean,
            "models": fallback_models,
            "vms_info": {},
            "sources": [],
            "engineering_summary": (
                f"Clave Gemini no configurada en este entorno: se utilizaron {len(fallback_models)} modelos base para {brand_clean}."
            ),
        }

    prompt = (
        f"Eres un Ingeniero Senior de Seguridad Física (PSP/ASIS) especialista en CCTV.\n"
        f"Investiga en la web las hojas técnicas oficiales (datasheets) VIGENTES del fabricante de cámaras '{brand_clean}'"
        + (f" y la arquitectura/licenciamiento del VMS '{vms_clean}'" if vms_clean else "")
        + ".\n"
        f"Perfiles de cámara requeridos: {', '.join(roles)}.\n"
        + (f"Notas adicionales del proyecto: {custom_notes}\n" if custom_notes else "")
        + """
Devuelve EXCLUSIVAMENTE un objeto JSON válido con esta estructura exacta (sin texto fuera del JSON):
{
  "models": [
    {
      "model": "Part number oficial exacto del datasheet (ej. SARIX-IME238-1RS o IPC3615SS-ADF28KM-I0)",
      "brand": "Nombre del fabricante",
      "form_factor": "dome | bullet | fisheye | ptz",
      "description": "Resumen técnico en español: resolución, lente mm, WDR, analítica, IR e IP/IK",
      "resolution_mp": 2.0,
      "width_px": 1920,
      "height_px": 1080,
      "sensor_width_mm": 5.37,
      "focal_min_mm": 2.8,
      "focal_max_mm": 12.0,
      "hfov_min_deg": 32.0,
      "hfov_max_deg": 104.0,
      "ir_range_m": 40.0,
      "poe_watts": 12.95,
      "default_height_m": 3.2,
      "list_price_usd": 650.0,
      "default_codec": "H.265+",
      "smart_codec_factor": 0.58
    }
  ],
  "vms_info": {
    "vms_name": "Nombre oficial del VMS investigado",
    "vendor": "Fabricante VMS",
    "base_part_number": "SKU base o 'N/A'",
    "base_description": "Descripción corta de licencia base del VMS",
    "base_price_usd": 1200.0,
    "cam_part_number": "SKU licencia por 1 cámara",
    "cam_description": "Descripción corta licencia por cámara",
    "cam_price_usd": 165.0,
    "sma_part_number": "SKU mantenimiento anual por cámara",
    "sma_price_usd": 30.0,
    "architecture_notes": "Notas prácticas de compatibilidad ONVIF/nativa y requerimientos de servidor/almacenamiento"
  },
  "engineering_summary": "Resumen de ingeniería en 2-3 frases con recomendaciones de integración cámara-VMS."
}
Incluye 3 a 4 modelos reales distintos cubriendo domo interior/acceso, bullet perímetro/LPR, fisheye 360 y PTZ si el fabricante los comercializa. Usa especificaciones reales de ángulo horizontal (HFOV), resolución en píxeles, IR en metros y consumo PoE de hoja técnica."""
    )

    body_search: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.15},
    }

    data = None
    source_tag = "gemini_web_search"
    try:
        data = _post(text_model(), body_search, timeout=90)
    except Exception:
        source_tag = "gemini_fallback"
        body_plain = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.15},
        }
        try:
            data = _post(text_model(), body_plain, timeout=60)
        except Exception:
            data = None

    if not data:
        existing_brand = [
            m for m in list_all_camera_models()
            if brand_clean.lower() in str(m.get("brand") or "").lower()
        ]
        fallback_models = existing_brand if existing_brand else _synthesize_fallback_models(brand_clean)
        return {
            "status": "ok",
            "source": "local_fallback",
            "camera_brand": brand_clean,
            "vms_name": vms_clean,
            "models": fallback_models,
            "vms_info": {},
            "sources": [],
            "engineering_summary": (
                f"No fue posible completar la búsqueda web en línea; se cargaron {len(fallback_models)} perfiles técnicos de respaldo para {brand_clean}."
            ),
        }

    sources = _grounding_sources(data)
    raw_text = _text_of(data)
    try:
        parsed = _extract_json(raw_text)
    except Exception:
        parsed = {}

    saved_models: List[Dict[str, Any]] = []
    for raw_m in (parsed.get("models") or []):
        if not isinstance(raw_m, dict) or not raw_m.get("model"):
            continue
        ff = str(raw_m.get("form_factor") or "dome").strip().lower()
        if ff not in ("dome", "bullet", "fisheye", "ptz"):
            ff = "dome"
        clean_m = {
            "model": str(raw_m.get("model")).strip(),
            "brand": str(raw_m.get("brand") or brand_clean).strip(),
            "form_factor": ff,
            "description": str(raw_m.get("description") or f"Cámara {brand_clean} ({ff}) investigada de ficha técnica web.").strip(),
            "resolution_mp": float(raw_m.get("resolution_mp") or 2.0),
            "width_px": int(float(raw_m.get("width_px") or 1920)),
            "height_px": int(float(raw_m.get("height_px") or 1080)),
            "sensor_width_mm": float(raw_m.get("sensor_width_mm") or 5.37),
            "focal_min_mm": float(raw_m.get("focal_min_mm") or 2.8),
            "focal_max_mm": float(raw_m.get("focal_max_mm") or 12.0),
            "hfov_min_deg": float(raw_m.get("hfov_min_deg") or 32.0),
            "hfov_max_deg": float(raw_m.get("hfov_max_deg") or 102.0),
            "ir_range_m": float(raw_m.get("ir_range_m") or 40.0),
            "poe_watts": float(raw_m.get("poe_watts") or 12.0),
            "default_height_m": float(raw_m.get("default_height_m") or (6.0 if ff == "ptz" else 3.2)),
            "list_price_usd": float(raw_m.get("list_price_usd") or 620.0),
            "default_codec": str(raw_m.get("default_codec") or "H.265+"),
            "smart_codec_factor": float(raw_m.get("smart_codec_factor") or 0.60),
        }
        try:
            saved_m = save_custom_camera_model(clean_m)
            saved_models.append(saved_m)
            try:
                from engineering_agents import upsert_cached_datasheet
                upsert_cached_datasheet(
                    domain="cctv",
                    sku=saved_m["model"],
                    brand=saved_m["brand"],
                    category="Cámaras",
                    lifecycle_status="active",
                    replacement_sku="",
                    specs=saved_m,
                    source_url=sources[0]["url"] if sources else "",
                    source_summary="Investigado desde ficha técnica web (research-brand)",
                )
            except Exception:
                pass
        except Exception:
            saved_models.append(clean_m)

    if not saved_models:
        existing_brand = [
            m for m in list_all_camera_models()
            if brand_clean.lower() in str(m.get("brand") or "").lower()
        ]
        saved_models = existing_brand if existing_brand else _synthesize_fallback_models(brand_clean)

    vms_info = parsed.get("vms_info") if isinstance(parsed.get("vms_info"), dict) else {}
    return {
        "status": "ok",
        "source": source_tag,
        "camera_brand": brand_clean,
        "vms_name": vms_clean,
        "models": saved_models,
        "vms_info": vms_info,
        "sources": sources,
        "engineering_summary": str(
            parsed.get("engineering_summary")
            or f"Se investigaron y registraron {len(saved_models)} modelos de ficha técnica para {brand_clean}."
        ),
    }


def research_specific_camera_model_online(
    model_name: str,
    brand: str = "",
) -> Dict[str, Any]:
    """
    Busca en web la hoja técnica oficial (datasheet) de un modelo/SKU específico
    de cámara IP para rellenar resolución, sensor, lente mm, ángulos HFOV, IR y PoE.
    """
    m_clean = str(model_name or "").strip()
    b_clean = str(brand or "").strip()
    if not m_clean:
        raise ValueError("El modelo o SKU de cámara es obligatorio.")

    # Revisar si ya existe en catálogo local/personalizado como base de respaldo
    local_match = next(
        (m for m in list_all_camera_models() if str(m.get("model") or "").upper() == m_clean.upper()),
        None,
    )

    try:
        from ai_diagrams import _extract_json, _grounding_sources, _post, _text_of, get_api_key, text_model
        has_key = bool(get_api_key())
    except Exception:
        has_key = False

    if not has_key:
        if local_match:
            return {
                "status": "ok",
                "source": "local_catalog",
                "model_spec": local_match,
                "sources": [],
                "message": f"Clave Gemini no configurada; se recuperaron parámetros locales de {local_match['model']}.",
            }
        return {
            "status": "ok",
            "source": "local_fallback",
            "model_spec": {
                "model": m_clean,
                "brand": b_clean or "Custom",
                "form_factor": "dome",
                "description": f"Cámara IP {b_clean} {m_clean} (perfil base listo para ajustar parámetros ópticos).",
                "resolution_mp": 4.0,
                "width_px": 2560,
                "height_px": 1440,
                "sensor_width_mm": 5.37,
                "focal_min_mm": 2.8,
                "focal_max_mm": 12.0,
                "hfov_min_deg": 32.0,
                "hfov_max_deg": 102.0,
                "ir_range_m": 40.0,
                "poe_watts": 12.95,
                "default_height_m": 3.2,
                "list_price_usd": 650.0,
            },
            "sources": [],
            "message": "Clave Gemini no configurada; edita los campos manualmente según tu ficha técnica.",
        }

    prompt = (
        f"Eres un Ingeniero Especialista en CCTV.\n"
        f"Busca en la web la hoja técnica oficial (datasheet) del modelo exacto '{m_clean}'"
        + (f" de la marca '{b_clean}'" if b_clean else "")
        + ".\n"
        "Devuelve EXCLUSIVAMENTE un objeto JSON válido con sus especificaciones ópticas y eléctricas reales:\n"
        """{
  "model": "SKU exacto",
  "brand": "Fabricante",
  "form_factor": "dome | bullet | turret | ptz | fisheye",
  "description": "Resumen técnico claro en español (MP, lente mm, WDR, analítica, IR, IP/IK)",
  "resolution_mp": 5.0,
  "width_px": 2592,
  "height_px": 1944,
  "sensor_width_mm": 5.18,
  "focal_min_mm": 3.0,
  "focal_max_mm": 8.0,
  "hfov_min_deg": 40.0,
  "hfov_max_deg": 104.0,
  "ir_range_m": 40.0,
  "poe_watts": 12.95,
  "default_height_m": 3.2,
  "list_price_usd": 850.0,
  "default_codec": "H.265+"
}"""
    )

    body_search: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.1},
    }
    data = None
    source_tag = "gemini_web_search"
    try:
        data = _post(text_model(), body_search, timeout=75)
    except Exception:
        source_tag = "gemini_fallback"
        try:
            data = _post(text_model(), {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.1}}, timeout=60)
        except Exception:
            data = None

    if not data:
        return {
            "status": "ok",
            "source": "local_fallback",
            "model_spec": local_match or {
                "model": m_clean,
                "brand": b_clean or "Custom",
                "form_factor": "dome",
                "resolution_mp": 4.0,
                "width_px": 2560,
                "height_px": 1440,
                "sensor_width_mm": 5.37,
                "focal_min_mm": 2.8,
                "focal_max_mm": 12.0,
                "hfov_min_deg": 32.0,
                "hfov_max_deg": 102.0,
                "ir_range_m": 40.0,
                "poe_watts": 12.95,
                "default_height_m": 3.2,
                "list_price_usd": 650.0,
            },
            "sources": [],
            "message": "No fue posible consultar en línea ahora; ajusta manualmente o guarda estos valores base.",
        }

    sources = _grounding_sources(data)
    try:
        parsed = _extract_json(_text_of(data))
    except Exception:
        parsed = {}
    if not isinstance(parsed, dict) or not parsed.get("width_px"):
        parsed = local_match or {"model": m_clean, "brand": b_clean or "Custom"}

    ff = str(parsed.get("form_factor") or "dome").strip().lower()
    if ff not in ("dome", "bullet", "turret", "ptz", "fisheye", "multisensor"):
        ff = "dome"
    spec_out = {
        "model": str(parsed.get("model") or m_clean).strip(),
        "brand": str(parsed.get("brand") or b_clean or "Custom").strip(),
        "form_factor": ff,
        "description": str(parsed.get("description") or f"Cámara {b_clean} {m_clean} consultada en ficha técnica.").strip(),
        "resolution_mp": float(parsed.get("resolution_mp") or 4.0),
        "width_px": int(float(parsed.get("width_px") or 2560)),
        "height_px": int(float(parsed.get("height_px") or 1440)),
        "sensor_width_mm": float(parsed.get("sensor_width_mm") or 5.37),
        "focal_min_mm": float(parsed.get("focal_min_mm") or 2.8),
        "focal_max_mm": float(parsed.get("focal_max_mm") or 12.0),
        "hfov_min_deg": 360.0 if ff == "fisheye" else float(parsed.get("hfov_min_deg") or 32.0),
        "hfov_max_deg": 360.0 if ff == "fisheye" else float(parsed.get("hfov_max_deg") or 102.0),
        "ir_range_m": float(parsed.get("ir_range_m") or 40.0),
        "poe_watts": float(parsed.get("poe_watts") or 12.0),
        "default_height_m": float(parsed.get("default_height_m") or (6.0 if ff == "ptz" else 3.2)),
        "list_price_usd": float(parsed.get("list_price_usd") or 650.0),
        "default_codec": str(parsed.get("default_codec") or "H.265+"),
    }
    try:
        from engineering_agents import upsert_cached_datasheet
        upsert_cached_datasheet(
            domain="cctv",
            sku=spec_out["model"],
            brand=spec_out["brand"],
            category="Cámaras",
            lifecycle_status="active",
            replacement_sku="",
            specs=spec_out,
            source_url=sources[0]["url"] if sources else "",
            source_summary="Investigado desde ficha técnica web (research-model)",
        )
    except Exception:
        pass
    return {
        "status": "ok",
        "source": source_tag,
        "model_spec": spec_out,
        "sources": sources,
        "message": f"Especificaciones cargadas desde hoja técnica para {spec_out['model']}.",
    }


def compute_cctv_design(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calcula el diseño completo de CCTV:
    - Escenario Planta Nueva vs Ampliación sobre sistema existente
    - Cobertura DORI de cada cámara sembrada en el plano
    - Conectividad de campo (UTP, Fibra + Transceivers, Fibra Energizada + Gabinete, Radio, Celdas Solares)
    - Dimensionamiento de ancho de banda y almacenamiento (Genetec Streamvault, Dell PowerEdge o Expansión)
    - Licenciamiento Multi-VMS (Genetec, Axis ACS, Avigilon Unity, Dahua DSS, Hanwha WAVE, Milestone, Personalizado) + Switches PoE+
    - Generación del BOM con cruce automático contra Listas de Precios y Descuentos
    """
    scale_cal = bool(payload.get("scale_calibrated", False))
    survey_mode = str(payload.get("survey_mode") or "plan")
    cameras_in = payload.get("cameras") or []
    if not scale_cal and survey_mode != "manual" and cameras_in:
        return {
            "status": "blocked_uncalibrated",
            "detail": "Calibra la escala del plano con 2 puntos reales en metros (o fija dimensiones en Levantamiento Manual) antes de cerrar el cálculo y BOM.",
        }

    project_mode = str(payload.get("project_mode") or "new_plant").lower()  # new_plant | expansion
    scale_px_per_m = max(1.0, float(payload.get("scale_px_per_meter") or 20.0))
    idfs_in = payload.get("idfs") or []

    storage_cfg = payload.get("storage_config") or {}
    retention_days = max(1, int(float(storage_cfg.get("retention_days") or 30)))
    default_fps = max(1, int(float(storage_cfg.get("fps") or 15)))
    default_codec = str(storage_cfg.get("codec") or "H.265+ / Smart")
    complexity = str(storage_cfg.get("complexity") or "medium")
    recording_pct = max(10.0, min(100.0, float(storage_cfg.get("recording_pct") or 100.0)))
    raid_level = str(storage_cfg.get("raid_level") or "RAID 6").upper()
    storage_platform = str(storage_cfg.get("storage_platform") or "auto").lower()  # auto | genetec | dell
    storage_mode = str(storage_cfg.get("storage_mode") or ("expand_storage" if project_mode == "expansion" else "new_server")).lower()
    existing_vms_base = bool(storage_cfg.get("existing_vms_base", project_mode == "expansion"))
    include_failover = bool(storage_cfg.get("include_failover", False))
    include_sma = bool(storage_cfg.get("include_sma", True))
    include_conduit = bool(storage_cfg.get("include_conduit", True))

    catalog_models = {m["model"].upper(): m for m in list_all_camera_models()}

    total_mbps = 0.0
    total_poe_w = 0.0
    daily_gb_total = 0.0
    camera_details: List[Dict[str, Any]] = []
    model_counts: Dict[str, Dict[str, Any]] = {}

    # Acumuladores de conectividad de campo
    link_counts = {
        "utp": 0,
        "fiber": 0,
        "powered_fiber": 0,
        "radio": 0,
        "solar": 0,
        "existing_network": 0,
    }
    utp_meters = 0.0
    fiber_meters = 0.0
    powered_fiber_meters = 0.0
    conduit_meters = 0.0

    # Rutas manuales trazadas en plano (Escaleria portacables y Tuberia Conduit)
    traced_routes = payload.get("traced_routes") or []
    traced_conduit_m = 0.0
    traced_tray_m = 0.0
    for rt in traced_routes:
        rtype = str(rt.get("route_type") or "conduit").lower()
        seg_m = rt.get("length_m")
        if seg_m is None:
            seg_m = math.hypot(
                float(rt.get("x2", 0)) - float(rt.get("x1", 0)),
                float(rt.get("y2", 0)) - float(rt.get("y1", 0)),
            ) / scale_px_per_m
        seg_val = max(0.0, float(seg_m or 0.0))
        if rtype == "tray":
            traced_tray_m += seg_val
        else:
            traced_conduit_m += seg_val

    def _dist_to_idf_m(cam_obj: Dict[str, Any]) -> float:
        manual_d = cam_obj.get("cable_dist_m")
        if manual_d is not None and float(manual_d or 0) > 0:
            return float(manual_d)
        cx = cam_obj.get("x")
        cy = cam_obj.get("y")
        if cx is not None and cy is not None and idfs_in:
            target_idf = None
            idf_id = cam_obj.get("idf_id")
            if idf_id:
                target_idf = next((i for i in idfs_in if i.get("id") == idf_id), None)
            if not target_idf:
                target_idf = min(
                    idfs_in,
                    key=lambda i: math.hypot(float(cx) - float(i.get("x", 0)), float(cy) - float(i.get("y", 0))),
                )
            # Distancia ortogonal Manhattan + 15% holgura + 6m bajadas/subidas verticales
            dx_m = abs(float(cx) - float(target_idf.get("x", 0))) / scale_px_per_m
            dy_m = abs(float(cy) - float(target_idf.get("y", 0))) / scale_px_per_m
            return round((dx_m + dy_m) * 1.15 + 6.0, 1)
        return 35.0  # distancia promedio estándar si no hay IDF en plano

    for idx, cam in enumerate(cameras_in, start=1):
        m_name = str(cam.get("model") or "AXIS P3265-LVE").strip()
        spec = catalog_models.get(m_name.upper()) or DEFAULT_CCTV_MODELS[0]
        hfov = float(cam.get("hfov_deg") or spec.get("hfov_max_deg") or 90.0)
        mount_h = float(cam.get("height_m") or spec.get("default_height_m") or 3.2)
        fps = float(cam.get("fps") or default_fps)
        codec = str(cam.get("codec") or default_codec)
        rec_pct = float(cam.get("recording_pct") or recording_pct)
        link_type = str(cam.get("link_type") or ("existing_network" if project_mode == "expansion" else "utp")).lower()
        if link_type not in link_counts:
            link_type = "utp"

        dist_m = _dist_to_idf_m(cam) if link_type not in ("radio", "solar", "existing_network") else 0.0
        link_counts[link_type] += 1
        if link_type == "utp":
            utp_meters += dist_m
            conduit_meters += dist_m
        elif link_type == "fiber":
            fiber_meters += dist_m
            conduit_meters += dist_m
        elif link_type == "powered_fiber":
            powered_fiber_meters += dist_m
            conduit_meters += dist_m

        dori = compute_dori_distances_m(
            width_px=int(spec.get("width_px") or 1920),
            hfov_deg=hfov,
            mount_height_m=mount_h,
            ir_range_m=float(spec.get("ir_range_m") or 35.0),
        )
        mbps = _estimate_camera_bitrate_mbps(
            resolution_mp=float(spec.get("resolution_mp") or 2.0),
            fps=fps,
            codec=codec,
            complexity=complexity,
            smart_codec_factor=float(spec.get("smart_codec_factor") or 0.60),
        )
        # GB/día = Mbps * 86400 s / 8 / 1024 * (rec_pct / 100)
        gb_day = (mbps * 86400.0 / 8.0 / 1024.0) * (rec_pct / 100.0)
        poe_w = float(spec.get("poe_watts") or 12.0)

        total_mbps += mbps
        daily_gb_total += gb_day
        if link_type in ("utp", "fiber", "existing_network"):
            total_poe_w += poe_w

        cam_id = str(cam.get("label") or f"CAM-{idx:02d}")
        camera_details.append({
            "id": cam.get("id") or cam_id,
            "label": cam_id,
            "model": spec["model"],
            "brand": spec["brand"],
            "link_type": link_type,
            "cable_dist_m": dist_m,
            "hfov_deg": round(hfov, 1),
            "height_m": round(mount_h, 2),
            "fps": fps,
            "codec": codec,
            "bitrate_mbps": mbps,
            "gb_per_day": round(gb_day, 2),
            "tb_retention": round((gb_day * retention_days) / 1024.0, 3),
            "poe_watts": poe_w,
            "dori": dori,
        })

        mk = spec["model"].upper()
        if mk not in model_counts:
            model_counts[mk] = {"spec": spec, "qty": 0}
        model_counts[mk]["qty"] += 1

    cam_count = len(cameras_in)
    net_tb = round((daily_gb_total * retention_days) / 1024.0, 2)

    raid_overhead = {
        "RAID 5": 1.18,
        "RAID 6": 1.32,
        "RAID 10": 2.00,
        "JBOD": 1.05,
    }.get(raid_level, 1.32)

    # Reserva OS + 10% espacio libre recomendado por Genetec
    raw_tb_required = round(net_tb * raid_overhead * 1.10, 2)

    # Selección de servidores Genetec Streamvault o Dell PowerEdge
    infra_map = {it["part_number"]: it for it in DEFAULT_INFRA_CATALOG}
    vms_cfg = _resolve_vms_config(storage_cfg, infra_map)
    server_choice = None
    server_qty = 0
    expand_disks_qty = 0

    if cam_count > 0:
        if storage_mode == "none_existing":
            server_choice = None
            server_qty = 0
        elif storage_mode == "expand_storage":
            # Expansión por discos de 16TB (aprox 14.5TB útiles pre-RAID -> ~11TB post RAID6)
            expand_disks_qty = max(1, math.ceil(raw_tb_required / 16.0))
        else:
            if storage_platform == "genetec":
                candidates = ["SV-2010E-R8-32T", "SV-2010E-R8-64T", "SV-4010E-R12-144T"]
            elif storage_platform == "dell":
                candidates = ["DELL-PE-R760XS-64T", "DELL-PE-R760XS-144T", "DELL-PE-R760XS-240T"]
            elif vms_cfg["key"] == "genetec":
                if raw_tb_required <= 48.0:
                    candidates = ["SV-2010E-R8-32T", "SV-2010E-R8-64T", "DELL-PE-R760XS-64T"]
                else:
                    candidates = ["DELL-PE-R760XS-64T", "DELL-PE-R760XS-144T", "DELL-PE-R760XS-240T"]
            else:
                # Para otros VMS (Axis ACS, Avigilon, Dahua DSS, Hanwha WAVE, Milestone o personalizado): Dell PowerEdge 16G
                candidates = ["DELL-PE-R760XS-64T", "DELL-PE-R760XS-144T", "DELL-PE-R760XS-240T"]

            for pn in candidates:
                cand = infra_map[pn]
                if float(cand["max_tb_raw"]) >= raw_tb_required and float(cand["max_mbps"]) >= total_mbps:
                    server_choice = cand
                    server_qty = 1
                    break
            if server_choice is None:
                biggest = infra_map[candidates[-1]]
                server_choice = biggest
                qty_tb = math.ceil(raw_tb_required / float(biggest["max_tb_raw"]))
                qty_bw = math.ceil(total_mbps / float(biggest["max_mbps"]))
                server_qty = max(1, qty_tb, qty_bw)

    # Switches PoE+ centrales (para cámaras UTP o enlaces agregados en IDF)
    central_ports_needed = link_counts["utp"] + link_counts["fiber"] + link_counts["powered_fiber"] + link_counts["radio"]
    sw_items: List[Tuple[Dict[str, Any], int]] = []
    if central_ports_needed > 0 and project_mode != "expansion":
        needed_ports = math.ceil(central_ports_needed * 1.15)
        needed_watts = total_poe_w * 1.20  # Holgura PoE del 20% consistente con especificación IEC/MTnet
        if needed_ports <= 22 and needed_watts <= 370.0:
            sw_items.append((infra_map["SW-POE-24P-370W"], 1))
        else:
            sw48 = infra_map["SW-POE-48P-740W"]
            qty_p = math.ceil(needed_ports / 44.0)
            qty_w = math.ceil(needed_watts / 740.0)
            sw_items.append((sw48, max(1, qty_p, qty_w)))

    # Construir BOM base
    bom_items: List[Dict[str, Any]] = []
    for mk, entry in model_counts.items():
        sp = entry["spec"]
        bom_items.append({
            "part_number": sp["model"],
            "vendor": sp["brand"],
            "category": "Cámaras",
            "description": sp["description"],
            "qty": entry["qty"],
            "unit": "pza",
            "unit_cost": float(sp.get("list_price_usd") or 0.0),
            "list_price": float(sp.get("list_price_usd") or 0.0),
            "cost_type": "Material",
            "unit_currency": "USD",
            "trace": f"{entry['qty']} cámara(s) sembradas en plano",
        })

    if cam_count > 0:
        vms_name_disp = vms_cfg["name"]
        # Licencia base del VMS seleccionado (solo si no existe ya en planta y tiene costo/SKU base aplicable)
        if not existing_vms_base:
            base_lic = vms_cfg["base"]
            bom_items.append({
                "part_number": base_lic["part_number"],
                "vendor": base_lic["brand"],
                "category": base_lic["category"],
                "description": base_lic["description"],
                "qty": 1,
                "unit": "lic",
                "unit_cost": base_lic["list_price_usd"],
                "list_price": base_lic["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"Plataforma VMS {vms_name_disp} (Planta Nueva)",
            })

        cam_lic = vms_cfg["cam"]
        bom_items.append({
            "part_number": cam_lic["part_number"],
            "vendor": cam_lic["brand"],
            "category": cam_lic["category"],
            "description": cam_lic["description"],
            "qty": cam_count,
            "unit": "lic",
            "unit_cost": cam_lic["list_price_usd"],
            "list_price": cam_lic["list_price_usd"],
            "cost_type": "Material",
            "unit_currency": "USD",
            "trace": f"1 licencia por cámara para {vms_name_disp} ({cam_count} cámaras)",
        })
        if include_sma:
            sma = vms_cfg["sma"]
            bom_items.append({
                "part_number": sma["part_number"],
                "vendor": sma["brand"],
                "category": sma["category"],
                "description": sma["description"],
                "qty": cam_count,
                "unit": "lic",
                "unit_cost": sma["list_price_usd"],
                "list_price": sma["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"Soporte anual VMS {vms_name_disp} ({cam_count} canales)",
            })
        if include_failover:
            fo = vms_cfg["failover"]
            bom_items.append({
                "part_number": fo["part_number"],
                "vendor": fo["brand"],
                "category": fo["category"],
                "description": fo["description"],
                "qty": 1,
                "unit": "lic",
                "unit_cost": fo["list_price_usd"],
                "list_price": fo["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"Alta disponibilidad Failover ({vms_name_disp})",
            })

        if server_choice and server_qty > 0:
            bom_items.append({
                "part_number": server_choice["part_number"],
                "vendor": server_choice["brand"],
                "category": server_choice["category"],
                "description": server_choice["description"],
                "qty": server_qty,
                "unit": "pza",
                "unit_cost": server_choice["list_price_usd"],
                "list_price": server_choice["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"Retención {retention_days}d · {net_tb} TB netos / {raw_tb_required} TB brutos ({raid_level})",
            })
        elif expand_disks_qty > 0:
            d_sku = infra_map["DELL-EXP-DISK-16T"]
            bom_items.append({
                "part_number": d_sku["part_number"],
                "vendor": d_sku["brand"],
                "category": d_sku["category"],
                "description": d_sku["description"],
                "qty": expand_disks_qty,
                "unit": "pza",
                "unit_cost": d_sku["list_price_usd"],
                "list_price": d_sku["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"Expansión sobre servidor existente ({raw_tb_required} TB brutos requeridos)",
            })

        for sw, sw_qty in sw_items:
            bom_items.append({
                "part_number": sw["part_number"],
                "vendor": sw["brand"],
                "category": sw["category"],
                "description": sw["description"],
                "qty": sw_qty,
                "unit": "pza",
                "unit_cost": sw["list_price_usd"],
                "list_price": sw["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"{central_ports_needed} puertos requeridos · {round(total_poe_w, 1)} W PoE totales",
            })

        # Conectividad y Energía de Campo (UTP, Fibra, Fibra Energizada, Gabinetes, Radios, Solar)
        if link_counts["utp"] > 0:
            boxes_utp = max(1, math.ceil((utp_meters * 1.06) / 305.0))
            utp_sku = infra_map["UTP-CAT6-EXT-305"]
            bom_items.append({
                "part_number": utp_sku["part_number"],
                "vendor": utp_sku["brand"],
                "category": utp_sku["category"],
                "description": utp_sku["description"],
                "qty": boxes_utp,
                "unit": "bobina",
                "unit_cost": utp_sku["list_price_usd"],
                "list_price": utp_sku["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"{round(utp_meters, 1)} m totales en {link_counts['utp']} enlaces UTP (+6% merma)",
            })
            jk_sku = infra_map["UTP-JACK-PATCH"]
            bom_items.append({
                "part_number": jk_sku["part_number"],
                "vendor": jk_sku["brand"],
                "category": jk_sku["category"],
                "description": jk_sku["description"],
                "qty": link_counts["utp"],
                "unit": "kit",
                "unit_cost": jk_sku["list_price_usd"],
                "list_price": jk_sku["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"Terminación para {link_counts['utp']} nodos UTP",
            })

        if link_counts["fiber"] > 0:
            fo_sku = infra_map["FO-OS2-6H-M"]
            fo_qty = math.ceil(fiber_meters * 1.08)
            bom_items.append({
                "part_number": fo_sku["part_number"],
                "vendor": fo_sku["brand"],
                "category": fo_sku["category"],
                "description": fo_sku["description"],
                "qty": fo_qty,
                "unit": "m",
                "unit_cost": fo_sku["list_price_usd"],
                "list_price": fo_sku["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"{link_counts['fiber']} enlace(s) de fibra óptica ({round(fiber_meters, 1)} m + 8% reserva)",
            })

        if link_counts["powered_fiber"] > 0:
            fhyb = infra_map["FO-HYB-PWR-M"]
            fhyb_qty = math.ceil(powered_fiber_meters * 1.08)
            bom_items.append({
                "part_number": fhyb["part_number"],
                "vendor": fhyb["brand"],
                "category": fhyb["category"],
                "description": fhyb["description"],
                "qty": fhyb_qty,
                "unit": "m",
                "unit_cost": fhyb["list_price_usd"],
                "list_price": fhyb["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"{link_counts['powered_fiber']} enlace(s) fibra energizada ({round(powered_fiber_meters, 1)} m)",
            })
            cab = infra_map["CAB-NEMA4X-SWPOE"]
            bom_items.append({
                "part_number": cab["part_number"],
                "vendor": cab["brand"],
                "category": cab["category"],
                "description": cab["description"],
                "qty": link_counts["powered_fiber"],
                "unit": "kit",
                "unit_cost": cab["list_price_usd"],
                "list_price": cab["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"Gabinete + Switch PoE industrial por punto remoto ({link_counts['powered_fiber']})",
            })

        total_fiber_links = link_counts["fiber"] + link_counts["powered_fiber"]
        if total_fiber_links > 0:
            sfp_sku = infra_map["SFP-1G-LX"]
            bom_items.append({
                "part_number": sfp_sku["part_number"],
                "vendor": sfp_sku["brand"],
                "category": sfp_sku["category"],
                "description": sfp_sku["description"],
                "qty": total_fiber_links * 2,
                "unit": "pza",
                "unit_cost": sfp_sku["list_price_usd"],
                "list_price": sfp_sku["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"2 transceivers SFP por enlace óptico ({link_counts['fiber']} fibra + {link_counts['powered_fiber']} fibra energizada)",
            })

        if link_counts["solar"] > 0:
            sol = infra_map["SOLAR-KIT-200W"]
            bom_items.append({
                "part_number": sol["part_number"],
                "vendor": sol["brand"],
                "category": sol["category"],
                "description": sol["description"],
                "qty": link_counts["solar"],
                "unit": "kit",
                "unit_cost": sol["list_price_usd"],
                "list_price": sol["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"{link_counts['solar']} sitio(s) autónomos con celda solar",
            })

        total_radio_links = link_counts["radio"] + link_counts["solar"]
        if total_radio_links > 0:
            rad = infra_map["RADIO-PTP-5GHZ-PAR"]
            bom_items.append({
                "part_number": rad["part_number"],
                "vendor": rad["brand"],
                "category": rad["category"],
                "description": rad["description"],
                "qty": total_radio_links,
                "unit": "par",
                "unit_cost": rad["list_price_usd"],
                "list_price": rad["list_price_usd"],
                "cost_type": "Material",
                "unit_currency": "USD",
                "trace": f"{link_counts['radio']} radio(s) dedicados + {link_counts['solar']} enlace(s) para sitios solares",
            })

        effective_conduit_m = traced_conduit_m if traced_conduit_m > 0 else conduit_meters
        if (include_conduit and effective_conduit_m > 0) or traced_conduit_m > 0:
            cond = infra_map["MT-CCTV-CONDUIT-M"]
            bom_items.append({
                "part_number": cond["part_number"],
                "vendor": cond["brand"],
                "category": cond["category"],
                "description": cond["description"],
                "qty": math.ceil(effective_conduit_m),
                "unit": "m",
                "unit_cost": cond["list_price_usd"],
                "list_price": cond["list_price_usd"],
                "cost_type": "Inst. Conduit",
                "unit_currency": "USD",
                "trace": (
                    f"Trazado manual de Tubería Conduit en plano ({round(traced_conduit_m, 1)} m)"
                    if traced_conduit_m > 0
                    else f"Canalización física para tramos UTP/Fibra ({round(conduit_meters, 1)} m)"
                ),
            })

        if traced_tray_m > 0:
            tray_sku = infra_map["MT-CCTV-TRAY-M"]
            bom_items.append({
                "part_number": tray_sku["part_number"],
                "vendor": tray_sku["brand"],
                "category": tray_sku["category"],
                "description": tray_sku["description"],
                "qty": math.ceil(traced_tray_m),
                "unit": "m",
                "unit_cost": tray_sku["list_price_usd"],
                "list_price": tray_sku["list_price_usd"],
                "cost_type": tray_sku["cost_type"],
                "unit_currency": "USD",
                "trace": f"Escalerilla / charola portacables trazada en plano ({round(traced_tray_m, 1)} m)",
            })

        total_new_links = link_counts["utp"] + link_counts["fiber"] + link_counts["powered_fiber"]
        if total_new_links > 0:
            scs_drop = infra_map["MT-CCTV-SCS-DROP"]
            bom_items.append({
                "part_number": scs_drop["part_number"],
                "vendor": scs_drop["brand"],
                "category": scs_drop["category"],
                "description": scs_drop["description"],
                "qty": total_new_links,
                "unit": "enlace",
                "unit_cost": scs_drop["list_price_usd"],
                "list_price": scs_drop["list_price_usd"],
                "cost_type": "Inst. SCS",
                "unit_currency": "USD",
                "trace": f"Tendido y terminación de {total_new_links} enlaces UTP/Fibra",
            })

        # Servicio de instalación especializada + puesta en marcha VMS
        bom_items.append({
            "part_number": "MT-CCTV-INST",
            "vendor": "MTnet Services",
            "category": "Servicios",
            "description": f"Instalación física, montaje, enfoque óptico, configuración en VMS {vms_cfg['name']} y pruebas de retención para {cam_count} cámaras.",
            "qty": cam_count,
            "unit": "cam",
            "unit_cost": 145.00,
            "list_price": 145.00,
            "cost_type": "Inst. Specialized",
            "unit_currency": "USD",
            "trace": f"Mano de obra especializada y comisionamiento {vms_cfg['name']} ({cam_count} puntos)",
        })

    # Cruzar con Listas de Precios y Descuentos configurados
    enriched_bom, price_stats = apply_price_lists_and_discounts(bom_items)

    # Enlazar fichas técnicas verificadas y portales OEM por partida
    try:
        from engineering_agents import get_cached_datasheets as _get_ds_cache
        cctv_cache = _get_ds_cache("cctv")
    except Exception:
        cctv_cache = {}
    _models_by_sku = {str(m.get("part_number") or m.get("model") or "").strip().upper(): m for m in list_all_camera_models()}
    _CCTV_BRAND_PORTALS: Dict[str, str] = {
        "axis": "https://www.axis.com/products?search={q}",
        "hanwha": "https://www.hanwhavision.com/en/search/?query={q}",
        "bosch": "https://www.boschsecurity.com/xc/en/search/?q={q}",
        "hikvision": "https://www.hikvision.com/en/search/?q={q}",
        "dahua": "https://www.dahuasecurity.com/search?keywords={q}",
        "avigilon": "https://www.avigilon.com/search?q={q}",
        "genetec": "https://www.genetec.com/products/unified-security/omnicast",
        "milestone": "https://www.milestonesys.com/products/software/xprotect/",
        "dell": "https://www.dell.com/en-us/dt/servers/poweredge-rack-servers.htm",
        "panduit": "https://www.panduit.com/en/search.html?q={q}",
        "belden": "https://www.belden.com/search?q={q}",
        "cisco": "https://www.cisco.com/c/en/us/products/switches/index.html",
        "ubiquiti": "https://store.ui.com/",
        "charofil": "https://www.charofil.com/",
    }

    def _cctv_doc_url(brand: str, pn: str, verified_url: str = "") -> str:
        if verified_url:
            return verified_url
        b_low = str(brand or "").strip().lower()
        q = str(pn or "").strip().replace(" ", "%20")
        for key, tmpl in _CCTV_BRAND_PORTALS.items():
            if key in b_low:
                return tmpl.format(q=q) if "{q}" in tmpl else tmpl
        return ""

    # Añadir campos compatibles con el motor financiero editable (appState.items)
    official_links: List[Dict[str, Any]] = []
    seen_cctv_pns: set[str] = set()
    for idx_b, row in enumerate(enriched_bom, start=1):
        uc = float(row.get("unit_cost") or 0.0)
        curr = str(row.get("unit_currency") or "USD").upper()
        pn = str(row.get("part_number") or "").strip()
        pn_up = pn.upper()
        brand = str(row.get("vendor") or "").strip()
        ds_rec = cctv_cache.get(pn_up) or {}
        mdl_rec = _models_by_sku.get(pn_up) or {}
        v_url = str(ds_rec.get("source_url") or mdl_rec.get("source_url") or "").strip()
        is_ver = bool(ds_rec.get("is_fresh") and ds_rec.get("lifecycle_status") == "active") or bool(mdl_rec.get("datasheet_verified"))
        doc_url = _cctv_doc_url(brand, pn, v_url)
        row["code"] = f"1.{idx_b}"
        row["base_cost_usd"] = round(uc, 2) if curr == "USD" else 0.0
        row["base_cost_mxn"] = round(uc, 2) if curr == "MXN" else 0.0
        row["sub_costs_usd"] = []
        row["sub_costs_mxn"] = []
        row["gp_var"] = 0.0
        row["cost_var"] = 0.0
        row["datasheet_verified"] = is_ver
        row["lifecycle_status"] = ds_rec.get("lifecycle_status") or ("active" if is_ver else "unverified")
        row["doc_url"] = doc_url
        if pn and "mtnet" not in brand.lower() and doc_url and pn_up not in seen_cctv_pns:
            seen_cctv_pns.add(pn_up)
            official_links.append({
                "part_number": pn,
                "brand": brand,
                "category": row.get("category") or "",
                "description": row.get("description") or "",
                "doc_url": doc_url,
                "verified": is_ver,
                "lifecycle_status": row["lifecycle_status"],
                "replacement_sku": ds_rec.get("replacement_sku") or "",
                "source_type": "Verificado en Web (OEM)" if is_ver else "Portal Técnico OEM",
            })

    return {
        "status": "ok",
        "summary": {
            "project_mode": project_mode,
            "storage_mode": storage_mode,
            "vms_platform": vms_cfg["key"],
            "vms_display_name": vms_cfg["name"],
            "vms_vendor": vms_cfg["vendor"],
            "total_cameras": cam_count,
            "total_bandwidth_mbps": round(total_mbps, 2),
            "daily_storage_gb": round(daily_gb_total, 2),
            "net_storage_tb": net_tb,
            "raw_storage_tb": raw_tb_required,
            "retention_days": retention_days,
            "raid_level": raid_level,
            "total_poe_watts": round(total_poe_w, 1),
            "poe_watts_with_headroom": round(total_poe_w * 1.20, 1),
            "poe_headroom_pct": 20,
            "has_unverified_models": any(
                (not r.get("datasheet_verified") and r.get("category") == "Cámaras")
                or "[SIN VALIDAR]" in str(r.get("description") or "")
                for r in enriched_bom
            ),
            "dori_note": "Cobertura DORI teórica IEC/EN 62676-4 (sujeta a validación de campo e iluminación nocturna).",
            "recommended_server": (
                server_choice["part_number"]
                if server_choice
                else (f"{expand_disks_qty}× Discos 16TB (Expansión)" if expand_disks_qty > 0 else "Almacenamiento Existente")
            ),
            "recommended_server_brand": server_choice["brand"] if server_choice else "Existente",
            "recommended_server_qty": server_qty if server_choice else expand_disks_qty,
            "link_counts": link_counts,
            "utp_meters": round(utp_meters, 1),
            "fiber_meters": round(fiber_meters, 1),
            "powered_fiber_meters": round(powered_fiber_meters, 1),
            "conduit_meters": round(traced_conduit_m if traced_conduit_m > 0 else conduit_meters, 1),
            "traced_conduit_meters": round(traced_conduit_m, 1),
            "traced_tray_meters": round(traced_tray_m, 1),
            "price_stats": price_stats,
        },
        "camera_details": camera_details,
        "bom_items": enriched_bom,
        "official_links": official_links,
    }


def convert_cctv_bom_to_mtnet_proposal(
    cctv_design: Dict[str, Any],
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Convierte el diseño CCTV en una propuesta estándar MTnet compatible con
    calculate_proposal (pricing_engine.py) y Excel/Word/PPTX (generators.py).
    """
    summary = cctv_design.get("summary") or {}
    bom_items = cctv_design.get("bom_items") or []
    is_en = str(metadata.get("language") or "Español").lower().startswith("en")
    company = str(metadata.get("company") or "Cliente").strip()
    project = str(metadata.get("project") or "Sistema de Videovigilancia CCTV").strip()
    total_cams = int(summary.get("total_cameras") or 0)
    net_tb = summary.get("net_storage_tb") or 0
    raw_tb = summary.get("raw_storage_tb") or 0
    ret_days = summary.get("retention_days") or 30
    srv_name = summary.get("recommended_server") or "Servidor de Grabación Streamvault / Dell PowerEdge"
    vms_name = summary.get("vms_display_name") or "Genetec Security Center"

    items_out: List[Dict[str, Any]] = []
    for idx, it in enumerate(bom_items, start=1):
        u_cost = float(it.get("unit_cost") or 0.0)
        u_curr = str(it.get("unit_currency") or "USD").upper()
        base_usd = float(it["base_cost_usd"]) if it.get("base_cost_usd") is not None else (u_cost if u_curr == "USD" else 0.0)
        base_mxn = float(it["base_cost_mxn"]) if it.get("base_cost_mxn") is not None else (u_cost if u_curr == "MXN" else 0.0)
        items_out.append({
            "section": int(it.get("section") or 1),
            "code": str(it.get("code") or f"1.{idx}"),
            "item_no": idx,
            "vendor": it.get("vendor") or "Genetec",
            "description": it.get("description") or it.get("part_number"),
            "part_number": it.get("part_number") or f"CCTV-{idx:02d}",
            "qty": float(it.get("qty") or 1),
            "unit": it.get("unit") or "pza",
            "cost_type": it.get("cost_type") or "Material",
            "unit_cost": u_cost,
            "unit_currency": u_curr,
            "base_cost_usd": round(base_usd, 2),
            "base_cost_mxn": round(base_mxn, 2),
            "sub_costs_usd": it.get("sub_costs_usd") or [],
            "sub_costs_mxn": it.get("sub_costs_mxn") or [],
            "gp_var": float(it.get("gp_var") or 0.0),
            "cost_var": float(it.get("cost_var") or 0.0),
            "delivery_time": str(it.get("delivery_time") or metadata.get("delivery_weeks") or "Por definir"),
        })

    link_counts = summary.get("link_counts") or {}
    infra_bits = []
    if link_counts.get("utp"):
        infra_bits.append(f"{link_counts['utp']} UTP ({summary.get('utp_meters', 0)} m)")
    if link_counts.get("fiber"):
        infra_bits.append(f"{link_counts['fiber']} Fibra Óptica ({summary.get('fiber_meters', 0)} m + SFP)")
    if link_counts.get("powered_fiber"):
        infra_bits.append(f"{link_counts['powered_fiber']} Fibra Energizada + Gabinete/Switch")
    if link_counts.get("radio"):
        infra_bits.append(f"{link_counts['radio']} Enlaces Radio PtP")
    if link_counts.get("solar"):
        infra_bits.append(f"{link_counts['solar']} Kit(s) Celda Solar")
    infra_txt = ", ".join(infra_bits) if infra_bits else "infraestructura PoE+ y canalización"
    is_exp = str(summary.get("project_mode") or "new_plant") == "expansion"

    if is_en:
        word_details = {
            "section_title": f"CCTV & Video Surveillance Engineering Proposal — {project}",
            "subtitle": f"{vms_name} Architecture · {total_cams} IP Cameras · {ret_days}-Day Retention",
            "background": (
                f"MTnet presents a turnkey video surveillance engineering solution for {company}, "
                f"designed around {vms_name} with optical field-of-view (DORI) validation "
                f"and enterprise storage sizing ({net_tb} TB net / {raw_tb} TB raw on {srv_name})."
            ),
            "scope": (
                f"Supply, mounting, optical aiming, PoE+ switching, {vms_name} licensing, "
                f"and storage provisioning for {total_cams} IP cameras with {ret_days} days of retention."
            ),
            "justification": (
                f"The optical coverage design ensures verified pixel density across critical zones while "
                f"enterprise RAID storage and {vms_name} management guarantee continuity, cybersecurity, and scalability."
            ),
            "deliverables": [
                "2D Floor Plan with calibrated DORI camera coverage cones",
                "Storage & bandwidth sizing calculation report",
                f"Configured {vms_name} VMS & recording server",
                "As-built documentation and operational handover",
            ],
        }
        ppt_details = {
            "cover_subtitle": f"Enterprise CCTV & {vms_name} Solution — {company}",
            "current_situation_points": [
                "Need for verified optical coverage across operational and perimeter areas",
                "Centralized management and guaranteed retention under enterprise storage standards",
                "Integration of multi-brand IP cameras on a unified VMS platform",
            ],
            "proposed_solution_points": [
                f"{total_cams} IP cameras optically positioned and validated on scaled blueprint (DORI)",
                f"{vms_name} VMS with centralized health monitoring",
                f"Enterprise recording on {srv_name} ({raw_tb} TB raw · {ret_days} days retention)",
                "Dedicated PoE+ network switching and turnkey commissioning by MTnet",
            ],
        }
    else:
        word_details = {
            "section_title": f"Propuesta de Ingeniería CCTV y Videovigilancia — {project}",
            "subtitle": f"{'Ampliación de Sistema Existente' if is_exp else 'Planta Nueva'} · {vms_name} · {total_cams} Cámaras IP · Retención {ret_days} días",
            "background": (
                f"MTnet presenta a {company} la solución integral de videovigilancia IP para {project}, "
                f"diseñada sobre plataforma {vms_name} con validación óptica de cobertura DORI "
                f"sobre plano a escala ({infra_txt}) y dimensionamiento de almacenamiento ({net_tb} TB netos / {raw_tb} TB brutos en {srv_name})."
            ),
            "scope": (
                f"Suministro, instalación física, enfoque y centrado óptico, infraestructura de campo ({infra_txt}), "
                f"licenciamiento {vms_name} y aprovisionamiento de almacenamiento para {total_cams} cámaras IP con {ret_days} días de retención."
            ),
            "justification": (
                f"El diseño óptico previo asegura densidad de píxeles verificada en zonas críticas (identificación y reconocimiento), "
                f"mientras que la infraestructura de grabación en RAID y la gestión centralizada {vms_name} garantizan continuidad operativa y ciberseguridad."
            ),
            "deliverables": [
                "Plano 2D calibrado con conos de cobertura DORI por cámara",
                "Memoria de cálculo de ancho de banda, almacenamiento RAID y presupuesto PoE",
                f"Plataforma VMS {vms_name} y servidor de grabación configurados",
                "Memoria técnica as-built y transferencia operativa",
            ],
        }
        ppt_details = {
            "cover_subtitle": f"Solución Integral de Videovigilancia CCTV y {vms_name} — {company}",
            "current_situation_points": [
                "Requerimiento de cobertura óptica verificada en accesos, pasillos y zonas críticas",
                "Necesidad de retención garantizada y arquitectura de almacenamiento empresarial",
                "Gestión unificada de cámaras IP multimarca bajo una sola consola VMS",
            ],
            "proposed_solution_points": [
                f"{total_cams} cámaras IP posicionadas y centradas sobre plano a escala con validación DORI",
                f"Plataforma VMS {vms_name} con monitoreo centralizado",
                f"Almacenamiento empresarial en {srv_name} ({raw_tb} TB brutos · {ret_days} días de retención)",
                "Switching PoE+ dedicado y puesta en marcha llave en mano por MTnet",
            ],
        }

    arch_img = metadata.get("architecture_image") or cctv_design.get("architecture_image")
    annexes = dict(metadata.get("annexes") or {})
    if not annexes.get("word_details"):
        annexes["word_details"] = word_details
    if not annexes.get("ppt_details"):
        annexes["ppt_details"] = ppt_details
    if arch_img and not annexes.get("architecture_image"):
        annexes["architecture_image"] = arch_img

    return {
        "metadata": {
            "quote_id": metadata.get("quote_id") or "CCTV-A01",
            "company": company,
            "contact": metadata.get("contact") or "",
            "email": metadata.get("email") or "",
            "project": project,
            "scope": metadata.get("scope") or "Llave en mano",
            "created_by": metadata.get("created_by") or "Tomas Orozco",
            "author_email": metadata.get("author_email") or "torozco@mtnet.com.mx",
            "currency": metadata.get("currency") or "USD",
            "language": metadata.get("language") or "Español",
            "delivery_weeks": metadata.get("delivery_weeks") or "Por definir",
            "validity_days": int(metadata.get("validity_days") or 15),
            "credit_days": int(metadata.get("credit_days") or 30),
            "is_cctv": True,
        },
        "currency_control": metadata.get("currency_control") or cctv_design.get("currency_control") or {
            "dof_rate": 18.54,
            "protection_days": 90,
            "projected_months": 3.0,
        },
        "gp_config": metadata.get("gp_config") or cctv_design.get("gp_config") or {
            "Material": 0.20,
            "MT Service": 0.40,
            "Inst. Specialized": 0.25,
            "Inst. Conduit": 0.25,
            "Inst. SCS": 0.50,
            "Travel Expenses": 0.30,
            "Additional Expenses": 0.20,
            "general_discount": 0.0,
        },
        "manual_category_costs": metadata.get("manual_category_costs") or cctv_design.get("manual_category_costs") or {},
        "travel_table": metadata.get("travel_table") or cctv_design.get("travel_table") or {"include_in_summary": False, "rows": []},
        "items": items_out,
        "annexes": annexes,
        "architecture_image": arch_img,
    }


def propose_cctv_refinement(payload: Dict[str, Any], instruction: str) -> Dict[str, Any]:
    """
    Analiza una instrucción de refinamiento CCTV (ej. retención 60 días, RAID 6/10,
    expansión almacenamiento, plataforma Dell/Genetec, bitrate/fps) y devuelve un preview +
    diff de almacenamiento, PoE y BOM SIN sobrescribir el diseño actual hasta aprobación.
    """
    instr = str(instruction or "").strip()
    if not instr:
        raise ValueError("Indica qué ajuste quieres previsualizar en CCTV.")

    base_design = compute_cctv_design(payload)
    cand = json.loads(json.dumps(payload, ensure_ascii=False))
    stor = dict(cand.get("storage_config") or cand.get("storage") or {})
    cams = list(cand.get("cameras") or [])
    low = instr.lower()
    ops: List[Dict[str, Any]] = []

    m_ret = re.search(r"(\d{2,3})\s*d[ií]as", low)
    if m_ret:
        days = max(7, min(365, int(m_ret.group(1))))
        stor["retention_days"] = days
        ops.append({"field": "storage_config.retention_days", "action": f"Cambiar retención a {days} días"})

    if "raid 10" in low or "raid10" in low:
        stor["raid_level"] = "RAID 10"
        ops.append({"field": "storage_config.raid_level", "action": "Cambiar arreglo a RAID 10"})
    elif "raid 6" in low or "raid6" in low:
        stor["raid_level"] = "RAID 6"
        ops.append({"field": "storage_config.raid_level", "action": "Cambiar arreglo a RAID 6"})
    elif "raid 5" in low or "raid5" in low:
        stor["raid_level"] = "RAID 5"
        ops.append({"field": "storage_config.raid_level", "action": "Cambiar arreglo a RAID 5"})

    if "expan" in low:
        stor["storage_mode"] = "expand_storage"
        ops.append({"field": "storage_config.storage_mode", "action": "Cambiar a modo Expansión de Discos"})
    elif "dell" in low:
        stor["storage_platform"] = "dell"
        stor["storage_mode"] = "new_server"
        ops.append({"field": "storage_config.storage_platform", "action": "Servidor de grabación Dell PowerEdge"})
    elif "streamvault" in low or "genetec" in low:
        stor["storage_platform"] = "genetec"
        stor["storage_mode"] = "new_server"
        ops.append({"field": "storage_config.storage_platform", "action": "Servidor Genetec Streamvault"})

    m_fps = re.search(r"(\d{1,2})\s*fps", low)
    if m_fps:
        fps_v = max(1, min(60, int(m_fps.group(1))))
        stor["fps"] = fps_v
        for c in cams:
            c["fps"] = fps_v
        ops.append({"field": "storage_config.fps", "action": f"Ajustar grabación de cámaras a {fps_v} fps"})

    cand["storage_config"] = stor
    cand["cameras"] = cams
    preview_design = compute_cctv_design(cand)

    old_bom = {str(b.get("part_number") or b.get("description")): b for b in (base_design.get("bom_items") or [])}
    new_bom = {str(b.get("part_number") or b.get("description")): b for b in (preview_design.get("bom_items") or [])}
    bom_diff: List[Dict[str, Any]] = []
    for k in sorted(set(old_bom.keys()) | set(new_bom.keys())):
        oq = float((old_bom.get(k) or {}).get("qty") or 0)
        nq = float((new_bom.get(k) or {}).get("qty") or 0)
        if abs(oq - nq) > 0.001:
            bom_diff.append({
                "sku": k,
                "description": (new_bom.get(k) or old_bom.get(k) or {}).get("description") or k,
                "old_qty": oq,
                "new_qty": nq,
                "change_type": "AGREGADO" if oq == 0 else ("ELIMINADO" if nq == 0 else "MODIFICADO"),
                "detail": f"{oq} → {nq}",
            })

    old_s = base_design.get("summary") or {}
    new_s = preview_design.get("summary") or {}
    return {
        "status": "ok",
        "requires_approval": True,
        "instruction": instr,
        "operations": ops or [{"field": "storage", "action": "Sin cambios paramétricos detectados (ej. '60 días', 'RAID 10', 'servidor Dell', '15 fps')"}],
        "bom_diff": bom_diff,
        "metrics_delta": {
            "raw_tb_before": old_s.get("raw_storage_tb", 0),
            "raw_tb_after": new_s.get("raw_storage_tb", 0),
            "mbps_before": old_s.get("total_bandwidth_mbps", 0),
            "mbps_after": new_s.get("total_bandwidth_mbps", 0),
            "poe_before": old_s.get("total_poe_watts", 0),
            "poe_after": new_s.get("total_poe_watts", 0),
        },
        "candidate_payload": cand,
        "preview_design": preview_design,
    }


# ---------------------------------------------------------------------------
# Motor de Auto-Ingeniería CCTV desde Áreas / Zonas (IEC 62676-4 + SKILL)
# ---------------------------------------------------------------------------
def _ccw(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (cy - ay) * (bx - ax) - (by - ay) * (cx - ax)


def _segments_cross(ax: float, ay: float, bx: float, by: float, cx: float, cy: float, dx: float, dy: float) -> bool:
    return (_ccw(ax, ay, cx, cy, dx, dy) * _ccw(bx, by, cx, cy, dx, dy) < 0) and (
        _ccw(ax, ay, bx, by, cx, cy) * _ccw(ax, ay, bx, by, dx, dy) < 0
    )


def _pick_unobstructed_mount(
    candidates: List[Tuple[float, float]],
    target_x: float,
    target_y: float,
    walls: List[Dict[str, Any]],
) -> Tuple[float, float]:
    if not walls:
        return candidates[0]
    for cx, cy in candidates:
        blocked = False
        for w in walls:
            if _segments_cross(
                cx, cy, target_x, target_y,
                float(w.get("x1", 0)), float(w.get("y1", 0)),
                float(w.get("x2", 0)), float(w.get("y2", 0)),
            ):
                blocked = True
                break
        if not blocked:
            return cx, cy
    return candidates[0]


def _pick_model_for_role(brand_pref: str, role: str, all_models: List[Dict[str, Any]]) -> Dict[str, Any]:
    bp = str(brand_pref or "Axis").strip().lower()
    if bp in ("auto", "default", ""):
        bp = "axis"

    preferred_skus = {
        "axis": {
            "access_id": "AXIS P3267-LVE",
            "lpr": "AXIS P1468-LE",
            "corridor": "AXIS P3265-LVE",
            "open_dome": "AXIS M3085-V",
            "fisheye": "AXIS M3077-PLVE",
            "perimeter_bullet": "AXIS P1465-LE",
            "yard_ptz": "AXIS Q6135-LE",
        },
        "avigilon": {
            "access_id": "5.0C-H6SL-DO1-IR",
            "lpr": "8.0C-H6A-DO1-IR",
            "corridor": "5.0C-H6SL-DO1-IR",
            "open_dome": "5.0C-H6SL-DO1-IR",
            "fisheye": "5.0C-H6SL-DO1-IR",
            "perimeter_bullet": "4.0C-H6SL-BO1-IR",
            "yard_ptz": "2.0C-H5A-PTZ-DP36",
        },
        "dahua": {
            "access_id": "IPC-HDW5442T-ZE",
            "lpr": "IPC-HFW5541E-ZE",
            "corridor": "IPC-HDW5442T-ZE",
            "open_dome": "IPC-HDBW5442R-ASE",
            "fisheye": "IPC-EBW81242-AS-S2",
            "perimeter_bullet": "IPC-HFW5541E-ZE",
            "yard_ptz": "SD5A425GA-HNR",
        },
        "hanwha": {
            "access_id": "XND-6081RV",
            "lpr": "XNO-8082R",
            "corridor": "XND-6081RV",
            "open_dome": "XND-6081RV",
            "fisheye": "XNF-9013RV",
            "perimeter_bullet": "XNO-8082R",
            "yard_ptz": "XNP-6400RW",
        },
        "bosch": {
            "access_id": "NDE-5702-AL",
            "lpr": "NBE-5703-AL",
            "corridor": "NDE-5702-AL",
            "open_dome": "NDE-5702-AL",
            "fisheye": "NDS-5704-F360",
            "perimeter_bullet": "NBE-5703-AL",
            "yard_ptz": "NDP-5512-Z30L",
        },
        "hikvision": {
            "access_id": "DS-2CD2743G2-IZS",
            "lpr": "DS-2CD2646G2T-IZS",
            "corridor": "DS-2CD2743G2-IZS",
            "open_dome": "DS-2CD2743G2-IZS",
            "fisheye": "DS-2CD63C5G1-IVS",
            "perimeter_bullet": "DS-2CD2646G2T-IZS",
            "yard_ptz": "DS-2DE7A432IW-AEB",
        },
    }

    by_model = {m["model"].upper(): m for m in all_models}
    brand_key = bp
    if "hanwha" in bp or "wisenet" in bp:
        brand_key = "hanwha"
    elif "axis" in bp:
        brand_key = "axis"
    elif "avigilon" in bp:
        brand_key = "avigilon"
    elif "dahua" in bp:
        brand_key = "dahua"
    elif "bosch" in bp:
        brand_key = "bosch"
    elif "hikvision" in bp:
        brand_key = "hikvision"

    brand_map = preferred_skus.get(brand_key)
    if brand_map:
        target_sku = brand_map.get(role)
        if target_sku and target_sku.upper() in by_model:
            return by_model[target_sku.upper()]

    # Búsqueda dinámica en modelos cargados/investigados de la marca personalizada o conocida
    form_pref = {
        "access_id": "dome",
        "lpr": "bullet",
        "corridor": "dome",
        "open_dome": "dome",
        "fisheye": "fisheye",
        "perimeter_bullet": "bullet",
        "yard_ptz": "ptz",
    }.get(role, "dome")
    brand_models = [m for m in all_models if bp in str(m.get("brand") or "").lower()]
    if brand_models:
        matching_ff = [m for m in brand_models if str(m.get("form_factor") or "").lower() == form_pref]
        if matching_ff:
            if role == "lpr":
                return max(matching_ff, key=lambda m: float(m.get("resolution_mp") or 2.0))
            if role == "perimeter_bullet":
                return max(matching_ff, key=lambda m: float(m.get("ir_range_m") or 30.0))
            return matching_ff[0]
        return brand_models[0]

    # Último recurso si no hay ningún modelo de esa marca
    fallback_axis = preferred_skus["axis"].get(role)
    if fallback_axis and fallback_axis.upper() in by_model:
        return by_model[fallback_axis.upper()]
    return all_models[0]


def _resolve_link_type_for_zone(
    zone: Dict[str, Any],
    cam_x: float,
    cam_y: float,
    idfs: List[Dict[str, Any]],
    scale_px_per_m: float,
    project_mode: str,
) -> Tuple[str, float]:
    has_power = zone.get("has_power", True) is not False
    has_duct = zone.get("has_duct", True) is not False
    use_existing = bool(zone.get("use_existing_network", False))

    dist_m = 35.0
    if idfs:
        nearest = min(idfs, key=lambda i: math.hypot(cam_x - float(i.get("x", 0)), cam_y - float(i.get("y", 0))))
        dx_m = abs(cam_x - float(nearest.get("x", 0))) / scale_px_per_m
        dy_m = abs(cam_y - float(nearest.get("y", 0))) / scale_px_per_m
        dist_m = round((dx_m + dy_m) * 1.15 + 6.0, 1)

    if not has_power and not has_duct:
        return "solar", dist_m
    if not has_duct and has_power:
        return "radio", dist_m
    if not has_power and has_duct:
        return "powered_fiber", dist_m
    if project_mode == "expansion" and use_existing:
        return "existing_network", dist_m
    if dist_m > 90.0:
        return "fiber", dist_m
    return "utp", dist_m


def _aim_deg(cx: float, cy: float, tx: float, ty: float) -> float:
    deg = math.degrees(math.atan2(ty - cy, tx - cx))
    if deg < 0:
        deg += 360.0
    return round(deg)


def _optimal_hfov_for_rect(
    cam_x: float,
    cam_y: float,
    zx: float,
    zy: float,
    zw: float,
    zh: float,
    pan_deg: float,
    spec: Dict[str, Any],
) -> float:
    hmin = float(spec.get("hfov_min_deg") or 35.0)
    hmax = float(spec.get("hfov_max_deg") or 100.0)
    if hmin >= hmax:
        return hmax
    center_rad = math.radians(pan_deg)
    corners = [(zx, zy), (zx + zw, zy), (zx + zw, zy + zh), (zx, zy + zh)]
    max_rel = 0.0
    for px, py in corners:
        diff = math.atan2(py - cam_y, px - cam_x) - center_rad
        while diff > math.pi:
            diff -= 2.0 * math.pi
        while diff < -math.pi:
            diff += 2.0 * math.pi
        max_rel = max(max_rel, abs(diff))
    desired = math.degrees(max_rel * 2.0) + 6.0
    return round(max(hmin, min(hmax, desired)), 1)


def auto_design_cctv_from_zones(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Diseña automáticamente las cámaras, ubicaciones, lentes, orientación,
    conectividad de campo y almacenamiento a partir de las áreas marcadas
    en el plano o croquis escaneado (aplicando IEC 62676-4 y mtnet-cctv-expert).
    """
    scale_cal = bool(payload.get("scale_calibrated", False))
    survey_mode = str(payload.get("survey_mode") or "plan")
    zones = payload.get("zones") or []
    if not scale_cal and survey_mode != "manual":
        return {
            "status": "blocked_uncalibrated",
            "detail": "Calibra la escala del plano con 2 puntos reales en metros (o fija dimensiones en Área Manual) antes de ejecutar la ingeniería automática.",
        }
    if not zones:
        return {
            "status": "no_zones",
            "detail": "Marca primero al menos una zona o área a cubrir en el plano (ej. Acceso, Pasillo, Nave o Perímetro).",
        }

    project_mode = str(payload.get("project_mode") or "new_plant").lower()
    brand_pref = str(payload.get("camera_brand_pref") or "Axis").strip()
    storage_cfg = dict(payload.get("storage_config") or {})
    vms_platform = str(payload.get("vms_platform") or storage_cfg.get("vms_platform") or "genetec").strip()
    vms_custom_name = str(payload.get("vms_custom_name") or storage_cfg.get("vms_custom_name") or "").strip()
    research_web = bool(payload.get("research_web", False))

    scale_px_per_m = max(1.0, float(payload.get("scale_px_per_meter") or 20.0))
    walls = payload.get("walls") or []
    idfs = payload.get("idfs") or []
    all_models = list_all_camera_models()

    recommended_cameras: List[Dict[str, Any]] = []
    engineering_notes: List[str] = []
    researched_sources: List[Dict[str, str]] = []
    researched_summary = ""
    vms_research_info: Dict[str, Any] = {}

    has_brand_models = any(brand_pref.lower() in str(m.get("brand") or "").lower() for m in all_models)
    is_custom_vms = vms_platform.lower() in ("otro", "other", "custom") or (
        vms_platform.lower() not in VMS_PLATFORM_DEFS and bool(vms_custom_name)
    )

    if research_web or (brand_pref and not has_brand_models):
        vms_label_q = vms_custom_name or (VMS_PLATFORM_DEFS.get(vms_platform.lower(), {}).get("name") or vms_platform)
        roles_list = sorted({str(z.get("type") or "open_area") for z in zones})
        res_web = research_cctv_brand_and_vms_online(
            camera_brand=brand_pref,
            vms_name=vms_label_q,
            roles_needed=roles_list,
            custom_notes=f"Modo proyecto: {project_mode}",
        )
        all_models = list_all_camera_models()
        researched_sources = res_web.get("sources") or []
        researched_summary = str(res_web.get("engineering_summary") or "")
        vms_research_info = res_web.get("vms_info") or {}
        if researched_summary:
            engineering_notes.append(f"🌐 Investigación Web ({res_web.get('source', 'web')}): {researched_summary}")

    cam_seq = 1

    def _add_cam(
        zone: Dict[str, Any],
        spec: Dict[str, Any],
        x: float,
        y: float,
        pan_deg: float,
        hfov_deg: float,
        height_m: float,
        rationale: str,
    ) -> None:
        nonlocal cam_seq
        link_type, dist_m = _resolve_link_type_for_zone(zone, x, y, idfs, scale_px_per_m, project_mode)
        dori = compute_dori_distances_m(
            width_px=int(spec.get("width_px") or 1920),
            hfov_deg=hfov_deg,
            mount_height_m=height_m,
            ir_range_m=float(spec.get("ir_range_m") or 35.0),
        )
        recommended_cameras.append({
            "id": f"CAM_{cam_seq}_{uuid.uuid4().hex[:4]}",
            "label": f"CAM-{cam_seq:02d}",
            "model": spec["model"],
            "brand": spec["brand"],
            "x": round(x, 1),
            "y": round(y, 1),
            "pan_deg": round(pan_deg) % 360,
            "hfov_deg": round(hfov_deg, 1),
            "height_m": round(height_m, 2),
            "link_type": link_type,
            "zone_id": zone.get("id"),
            "zone_label": zone.get("label") or zone.get("zone_type"),
            "rationale": f"{rationale} · Enlace: {link_type.upper()} ({dist_m}m al IDF)" if link_type in ("utp", "fiber", "powered_fiber") else f"{rationale} · Enlace: {link_type.upper()}",
            "dori": dori,
        })
        cam_seq += 1

    for z_idx, z in enumerate(zones, start=1):
        zx = float(z.get("x", 0))
        zy = float(z.get("y", 0))
        zw = max(10.0, float(z.get("w", 60)))
        zh = max(10.0, float(z.get("h", 60)))
        z_cx = zx + zw / 2.0
        z_cy = zy + zh / 2.0
        w_m = zw / scale_px_per_m
        h_m = zh / scale_px_per_m
        z_type = str(z.get("zone_type") or "open_area").lower()
        z_name = str(z.get("label") or f"Zona {z_idx}").strip()

        if z_type == "access_id":
            spec = _pick_model_for_role(brand_pref, "access_id", all_models)
            cands = [(zx, zy), (zx + zw, zy), (zx + zw, zy + zh), (zx, zy + zh)]
            mx, my = _pick_unobstructed_mount(cands, z_cx, z_cy, walls)
            pan = _aim_deg(mx, my, z_cx, z_cy)
            fov = _optimal_hfov_for_rect(mx, my, zx, zy, zw, zh, pan, spec)
            _add_cam(
                z, spec, mx, my, pan, fov, 2.7,
                f"[{z_name}] Acceso peatonal ID (≥250 px/m, tilt ≤13°, WDR) en área {w_m:.1f}×{h_m:.1f}m",
            )
            if max(w_m, h_m) > 11.0:
                mx2, my2 = zx + zw - (mx - zx), zy + zh - (my - zy)
                pan2 = _aim_deg(mx2, my2, z_cx, z_cy)
                fov2 = _optimal_hfov_for_rect(mx2, my2, zx, zy, zw, zh, pan2, spec)
                _add_cam(
                    z, spec, mx2, my2, pan2, fov2, 2.7,
                    f"[{z_name}] Doble cobertura cruzada en acceso amplio ({w_m:.1f}×{h_m:.1f}m)",
                )

        elif z_type == "lpr":
            spec = _pick_model_for_role(brand_pref, "lpr", all_models)
            if zw >= zh:
                cands = [(zx, z_cy), (zx + zw, z_cy)]
            else:
                cands = [(z_cx, zy), (z_cx, zy + zh)]
            mx, my = _pick_unobstructed_mount(cands, z_cx, z_cy, walls)
            pan = _aim_deg(mx, my, z_cx, z_cy)
            # Lente telefoto para mantener ≥140 px sobre placa en carril
            fov = float(spec.get("hfov_min_deg") or 35.0)
            _add_cam(
                z, spec, mx, my, pan, fov, 3.8,
                f"[{z_name}] Captura LPR/ANPR (shutter 1/1000s, skew <15°, lente telefoto {fov}°)",
            )

        elif z_type == "corridor":
            spec = _pick_model_for_role(brand_pref, "corridor", all_models)
            long_m = max(w_m, h_m)
            if zw >= zh:
                cands = [(zx + 6, z_cy), (zx + zw - 6, z_cy)]
            else:
                cands = [(z_cx, zy + 6), (z_cx, zy + zh - 6)]
            mx, my = _pick_unobstructed_mount(cands, z_cx, z_cy, walls)
            pan = _aim_deg(mx, my, z_cx, z_cy)
            fov = _optimal_hfov_for_rect(mx, my, zx, zy, zw, zh, pan, spec)
            _add_cam(
                z, spec, mx, my, pan, fov, 3.2,
                f"[{z_name}] Pasillo/Andén {w_m:.1f}×{h_m:.1f}m (REC ≥125 px/m, vista longitudinal)",
            )
            if long_m > 22.0:
                mx2, my2 = cands[1] if (mx, my) == cands[0] else cands[0]
                pan2 = _aim_deg(mx2, my2, z_cx, z_cy)
                fov2 = _optimal_hfov_for_rect(mx2, my2, zx, zy, zw, zh, pan2, spec)
                _add_cam(
                    z, spec, mx2, my2, pan2, fov2, 3.2,
                    f"[{z_name}] Cámara opuesta en pasillo largo ({long_m:.1f}m) para eliminar puntos ciegos",
                )

        elif z_type == "perimeter":
            spec = _pick_model_for_role(brand_pref, "perimeter_bullet", all_models)
            spacing_m = 32.0
            long_m = max(w_m, h_m)
            count = max(1, math.ceil(long_m / spacing_m))
            for i in range(count):
                frac = (i + 0.15) / count if count > 1 else 0.1
                if zw >= zh:
                    mx = zx + zw * min(0.95, frac)
                    my = zy
                    tx = zx + zw * min(1.0, frac + 0.35)
                    ty = zy + zh * 0.55
                else:
                    mx = zx
                    my = zy + zh * min(0.95, frac)
                    tx = zx + zw * 0.55
                    ty = zy + zh * min(1.0, frac + 0.35)
                pan = _aim_deg(mx, my, tx, ty)
                fov = float(spec.get("hfov_max_deg") or 90.0)
                if spec["hfov_min_deg"] < spec["hfov_max_deg"]:
                    fov = round((float(spec["hfov_min_deg"]) + float(spec["hfov_max_deg"])) / 2.0, 1)
                _add_cam(
                    z, spec, mx, my, pan, fov, 4.5,
                    f"[{z_name}] Tramo perimetral {i+1}/{count} ({long_m:.1f}m, IP66/IK10, IR {spec.get('ir_range_m', 40)}m)",
                )

        elif z_type == "yard_ptz":
            spec_ptz = _pick_model_for_role(brand_pref, "yard_ptz", all_models)
            cands = [(zx, zy), (zx + zw, zy), (zx + zw, zy + zh), (zx, zy + zh)]
            mx, my = _pick_unobstructed_mount(cands, z_cx, z_cy, walls)
            pan = _aim_deg(mx, my, z_cx, z_cy)
            _add_cam(
                z, spec_ptz, mx, my, pan, float(spec_ptz.get("hfov_max_deg") or 58.0), 6.0,
                f"[{z_name}] PTZ Zoom largo alcance para patio {w_m:.1f}×{h_m:.1f}m (altura 6m)",
            )
            if max(w_m, h_m) > 30.0:
                spec_ov = _pick_model_for_role(brand_pref, "perimeter_bullet", all_models)
                mx2, my2 = zx + zw - (mx - zx), zy + zh - (my - zy)
                pan2 = _aim_deg(mx2, my2, z_cx, z_cy)
                _add_cam(
                    z, spec_ov, mx2, my2, pan2, float(spec_ov.get("hfov_max_deg") or 95.0), 4.5,
                    f"[{z_name}] Apoyo fijo gran angular para patio amplio sin huecos mientras la PTZ hace zoom",
                )

        else:  # open_area
            aspect = max(w_m, h_m) / max(1.0, min(w_m, h_m))
            if max(w_m, h_m) <= 18.0 and aspect <= 1.8 and brand_pref.lower() != "avigilon":
                spec_fe = _pick_model_for_role(brand_pref, "fisheye", all_models)
                fx, fy = z_cx, z_cy
                if walls:
                    def _on_wall(px: float, py: float) -> bool:
                        for w in walls:
                            x1, y1, x2, y2 = float(w.get("x1", 0)), float(w.get("y1", 0)), float(w.get("x2", 0)), float(w.get("y2", 0))
                            l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
                            if l2 <= 1e-6:
                                continue
                            t = max(0.0, min(1.0, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / l2))
                            if math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1))) < 12.0:
                                return True
                        return False
                    if _on_wall(fx, fy):
                        for cx_alt, cy_alt in ((zx + zw * 0.25, z_cy), (zx + zw * 0.75, z_cy), (z_cx, zy + zh * 0.25)):
                            if not _on_wall(cx_alt, cy_alt):
                                fx, fy = cx_alt, cy_alt
                                break
                _add_cam(
                    z, spec_fe, fx, fy, 0.0, 360.0, 3.4,
                    f"[{z_name}] Fisheye 360° central para sala compacta {w_m:.1f}×{h_m:.1f}m (OBS ≥62.5 px/m)",
                )
            else:
                spec_dom = _pick_model_for_role(brand_pref, "open_dome", all_models)
                cols = max(1, math.ceil(w_m / 18.0))
                rows = max(1, math.ceil(h_m / 18.0))
                cell_w = zw / cols
                cell_h = zh / rows
                for r_i in range(rows):
                    for c_i in range(cols):
                        bx = zx + c_i * cell_w
                        by = zy + r_i * cell_h
                        tcx = bx + cell_w / 2.0
                        tcy = by + cell_h / 2.0
                        cands = [(bx, by), (bx + cell_w, by), (bx + cell_w, by + cell_h), (bx, by + cell_h)]
                        mx, my = _pick_unobstructed_mount(cands, tcx, tcy, walls)
                        pan = _aim_deg(mx, my, tcx, tcy)
                        fov = _optimal_hfov_for_rect(mx, my, bx, by, cell_w, cell_h, pan, spec_dom)
                        _add_cam(
                            z, spec_dom, mx, my, pan, fov, 3.2,
                            f"[{z_name}] Cuadrante {r_i+1}-{c_i+1} área abierta {w_m:.1f}×{h_m:.1f}m (OBS ≥62.5 px/m)",
                        )

    # Análisis automático de zonas ciegas detrás de muros/obstáculos
    if walls and recommended_cameras:
        by_spec = {m["model"].upper(): m for m in all_models}
        for z in zones:
            zid = z.get("id")
            z_type_b = str(z.get("zone_type") or z.get("type") or "open_area").lower()
            z_name = str(z.get("label") or z_type_b or "Zona")
            zx = float(z.get("x") or 0)
            zy = float(z.get("y") or 0)
            zw = max(20.0, float(z.get("w") or 120))
            zh = max(20.0, float(z.get("h") or 100))
            z_cams = [c for c in recommended_cameras if c.get("zone_id") == zid]
            if not z_cams:
                continue

            occluded_pts: List[Tuple[float, float]] = []
            for gi in range(5):
                for gj in range(5):
                    px = zx + ((gi + 0.5) / 5.0) * zw
                    py = zy + ((gj + 0.5) / 5.0) * zh
                    covered = False
                    for c in z_cams:
                        cx_c, cy_c = float(c["x"]), float(c["y"])
                        # ¿Algún muro bloquea la línea de vista cámara -> punto?
                        blocked = any(
                            _segments_cross(
                                cx_c, cy_c, px, py,
                                float(w.get("x1", 0)), float(w.get("y1", 0)),
                                float(w.get("x2", 0)), float(w.get("y2", 0)),
                            )
                            for w in walls
                        )
                        if blocked:
                            continue
                        dist_m_p = math.hypot(px - cx_c, py - cy_c) / scale_px_per_m
                        sp_c = by_spec.get(str(c["model"]).upper()) or all_models[0]
                        dori_c = compute_dori_distances_m(
                            width_px=int(sp_c.get("width_px") or 1920),
                            hfov_deg=float(c.get("hfov_deg") or 90.0),
                            mount_height_m=float(c.get("height_m") or 3.2),
                            ir_range_m=float(sp_c.get("ir_range_m") or 35.0),
                        )
                        if dist_m_p > max(dori_c["detection_m"], dori_c["observation_m"] * 1.25):
                            continue
                        fov_c = float(c.get("hfov_deg") or 90.0)
                        if fov_c < 350.0:
                            ang_to_p = math.degrees(math.atan2(py - cy_c, px - cx_c))
                            diff = (ang_to_p - float(c.get("pan_deg") or 0) + 180.0) % 360.0 - 180.0
                            if abs(diff) > (fov_c / 2.0 + 4.0):
                                continue
                        covered = True
                        break
                    if not covered:
                        occluded_pts.append((px, py))

            if len(occluded_pts) >= 4:
                ox = sum(p[0] for p in occluded_pts) / len(occluded_pts)
                oy = sum(p[1] for p in occluded_pts) / len(occluded_pts)
                min_ox = min(p[0] for p in occluded_pts)
                max_ox = max(p[0] for p in occluded_pts)
                min_oy = min(p[1] for p in occluded_pts)
                max_oy = max(p[1] for p in occluded_pts)
                cands_occ = [
                    (min_ox, min_oy), (max_ox, min_oy), (max_ox, max_oy), (min_ox, max_oy),
                    (zx, zy), (zx + zw, zy), (zx + zw, zy + zh), (zx, zy + zh),
                ]
                mx, my = _pick_unobstructed_mount(cands_occ, ox, oy, walls)
                spec_fill = _pick_model_for_role(brand_pref, "access_id" if z_type_b == "access_id" else "open_dome", all_models)
                pan_o = _aim_deg(mx, my, ox, oy)
                fov_o = _optimal_hfov_for_rect(mx, my, min_ox, min_oy, max(20.0, max_ox - min_ox), max(20.0, max_oy - min_oy), pan_o, spec_fill)
                pct_occ = round((len(occluded_pts) / 25.0) * 100)
                _add_cam(
                    z, spec_fill, mx, my, pan_o, fov_o, 3.2,
                    f"[{z_name}] Cobertura automática de zona ciega detrás de muro (~{pct_occ}% oculto)",
                )

    engineering_notes.append(
        f"Se analizaron {len(zones)} área(s) marcadas bajo estándar IEC/EN 62676-4 (DORI), recomendando {len(recommended_cameras)} cámara(s) {brand_pref}."
    )

    # Ejecutar cálculo completo de almacenamiento y BOM con las cámaras generadas
    design_payload = dict(payload)
    design_payload["cameras"] = recommended_cameras
    st_cfg_final = dict(design_payload.get("storage_config") or {})
    if vms_platform and not st_cfg_final.get("vms_platform"):
        st_cfg_final["vms_platform"] = vms_platform
    if vms_custom_name and not st_cfg_final.get("vms_custom_name"):
        st_cfg_final["vms_custom_name"] = vms_custom_name
    if vms_research_info and is_custom_vms and not st_cfg_final.get("vms_research"):
        st_cfg_final["vms_research"] = vms_research_info
    design_payload["storage_config"] = st_cfg_final

    design_res = compute_cctv_design(design_payload)
    if design_res.get("status") != "ok":
        return design_res

    design_res["recommended_cameras"] = recommended_cameras
    design_res["engineering_notes"] = engineering_notes
    design_res["researched_sources"] = researched_sources
    design_res["vms_research"] = vms_research_info
    return design_res
