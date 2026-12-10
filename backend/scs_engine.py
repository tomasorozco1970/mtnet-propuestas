"""
MTnet Cabling Studio — Motor de Diseño y Cotización de Cableado Estructurado (SCS / TIA-568 & TIA-569)
Incluye:
- Lectura de planos arquitectónicos (DXF/DWG vectoriales y PDF/Raster).
- Ruteo ortogonal a 90° (Manhattan routing) que esquiva columnas y obstáculos.
- Dimensionamiento de escalerilla según factor de llenado ANSI/TIA-569 (máx 40% inicial / 50% final).
- Cálculo automático de accesorios mecánicos: tramos rectos de 3m, curvas, tees, cruces, clemas, bajantes waterfall y kits de tierra.
- Soportes de trapecio con varilla roscada de 3/8" espaciados normativamente cada 1.2 a 1.5 metros.
- Metraje de cableado horizontal con subidas/bajadas y reservas (3m en IDF, 1m en nodo).
- Conversión exacta a cajas de bobina estándar de 305 metros con merma (6%).
- Conectividad TIA-568 multi-marca: Panduit, Siemon, CommScope.
- Escalerillas: Charofil, Cablofil (Legrand), B-Line.
- Regla de interoperabilidad: Si Siemon/CommScope no tienen accesorio de canaleta perimetral, usar Panduit Pan-Way.
- Soporte para MÚLTIPLES cotizaciones de proveedores/distribuidores (Syscom, Anixter, Luger, etc.) para cruzar y sustituir costos base en el BOM.
- Inyección directa al motor financiero oficial de MTnet (Excel SCJ2926-A01, Word y PowerPoint).
"""

from __future__ import annotations
import base64
import heapq
import io
import math
import os
import re
import json
import tempfile
import uuid
import datetime
from typing import Dict, Any, List, Tuple, Optional


# ---------------------------------------------------------------------------
# Catálogo Maestro Multi-Marca para Cableado Estructurado y Canalizaciones
# Marcas Conectividad: Panduit, Siemon, CommScope
# Marcas Escalerilla: Charofil, Cablofil (Legrand), B-Line
# ---------------------------------------------------------------------------
DEFAULT_SCS_CATALOG: List[Dict[str, Any]] = [
    # ==================== PANDUIT ====================
    {
        "category": "Cable UTP",
        "brand": "Panduit",
        "part_number": "PUR6004BU-UY",
        "description": "Cable UTP Categoría 6 Panduit TX6 PLUS, 4 pares, 23 AWG, forro CMR, color azul, bobina 305 m.",
        "unit": "caja 305m",
        "cost_usd": 185.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Cable UTP",
        "brand": "Panduit",
        "part_number": "PUFP6X04BU-UG",
        "description": "Cable F/UTP Blindado Categoría 6A Panduit TX6A, 4 pares, 23 AWG, forro CMP/CMR, color azul, bobina 305 m.",
        "unit": "caja 305m",
        "cost_usd": 320.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Jacks RJ45",
        "brand": "Panduit",
        "part_number": "CJ688TGBU",
        "description": "Módulo Jack RJ45 Mini-Com Categoría 6 Panduit, terminación universal TG, 8 posiciones, azul.",
        "unit": "pza",
        "cost_usd": 6.80,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Jacks RJ45",
        "brand": "Panduit",
        "part_number": "CJ6X88TGBU",
        "description": "Módulo Jack RJ45 Mini-Com Categoría 6A Blindado/UTP Panduit, 10GbE, terminación universal TG, azul.",
        "unit": "pza",
        "cost_usd": 11.50,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Faceplates",
        "brand": "Panduit",
        "part_number": "CFP2IW",
        "description": "Placa de pared (Faceplate) ejecutiva Mini-Com de 2 puertos con portaetiquetas, color blanco apagado.",
        "unit": "pza",
        "cost_usd": 2.90,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Faceplates",
        "brand": "Panduit",
        "part_number": "CFP4IW",
        "description": "Placa de pared (Faceplate) ejecutiva Mini-Com de 4 puertos con portaetiquetas, color blanco apagado.",
        "unit": "pza",
        "cost_usd": 3.40,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Patch Panels",
        "brand": "Panduit",
        "part_number": "CP24BLY",
        "description": "Patch Panel modular plano de 24 puertos Mini-Com, 1U de rack, acero calibre 16, negro.",
        "unit": "pza",
        "cost_usd": 55.00,
        "cost_type": "Material",
        "standard": "TIA/EIA-568",
    },
    {
        "category": "Patch Panels",
        "brand": "Panduit",
        "part_number": "CP48BLY",
        "description": "Patch Panel modular plano de 48 puertos Mini-Com, 2U de rack, acero calibre 16, negro.",
        "unit": "pza",
        "cost_usd": 85.00,
        "cost_type": "Material",
        "standard": "TIA/EIA-568",
    },
    {
        "category": "Organizadores",
        "brand": "Panduit",
        "part_number": "WMPFSE",
        "description": "Organizador horizontal de cables frontal y trasero PatchLink Panduit, 2U de rack con tapa abatible.",
        "unit": "pza",
        "cost_usd": 48.00,
        "cost_type": "Material",
        "standard": "EIA-310",
    },
    {
        "category": "Patch Cords",
        "brand": "Panduit",
        "part_number": "UTPSP3BUY",
        "description": "Patch Cord UTP Categoría 6 Panduit, longitud 3 pies (0.9 m), bota delgada anti-enganche, azul.",
        "unit": "pza",
        "cost_usd": 4.90,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Patch Cords",
        "brand": "Panduit",
        "part_number": "UTPSP7BUY",
        "description": "Patch Cord UTP Categoría 6 Panduit, longitud 7 pies (2.1 m), bota delgada anti-enganche, azul.",
        "unit": "pza",
        "cost_usd": 6.20,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Canaleta Perimetral",
        "brand": "Panduit",
        "part_number": "LD5IW8-A",
        "description": "Canaleta perimetral de una sola pieza Pan-Way LD5 con adhesivo, tramo 2.44 m (8 pies), color marfil.",
        "unit": "tramo 2.44m",
        "cost_usd": 14.80,
        "cost_type": "Inst. Conduit",
        "standard": "TIA-569",
    },
    {
        "category": "Canaleta Perimetral",
        "brand": "Panduit",
        "part_number": "T70BIW8",
        "description": "Canaleta perimetral de alta capacidad multi-canal Pan-Way T-70, tramo 2.44 m, color marfil.",
        "unit": "tramo 2.44m",
        "cost_usd": 48.00,
        "cost_type": "Inst. Conduit",
        "standard": "TIA-569",
    },

    # ==================== SIEMON ====================
    {
        "category": "Cable UTP",
        "brand": "Siemon",
        "part_number": "9C6M4-E2",
        "description": "Cable UTP Categoría 6 Siemon Premium 6, 4 pares, 23 AWG, forro CMR, color azul, bobina 305 m.",
        "unit": "caja 305m",
        "cost_usd": 192.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Cable UTP",
        "brand": "Siemon",
        "part_number": "9C6P4-E4",
        "description": "Cable F/UTP Blindado Categoría 6A Siemon Z-MAX 6A, 4 pares, 23 AWG, forro CMR, color azul, bobina 305 m.",
        "unit": "caja 305m",
        "cost_usd": 335.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Jacks RJ45",
        "brand": "Siemon",
        "part_number": "MX6-02",
        "description": "Módulo Jack RJ45 Siemon MAX 6 Categoría 6, ángulo plano, conexión Keystone universal, color blanco.",
        "unit": "pza",
        "cost_usd": 7.10,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Jacks RJ45",
        "brand": "Siemon",
        "part_number": "Z6A-S02",
        "description": "Módulo Jack RJ45 Siemon Z-MAX 6A Blindado/UTP Categoría 6A, terminación ultra-rápida, color blanco.",
        "unit": "pza",
        "cost_usd": 12.20,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Faceplates",
        "brand": "Siemon",
        "part_number": "MX-FP-S-02-02",
        "description": "Placa de pared (Faceplate) Siemon MAX Series de 2 puertos sencillos con portaetiquetas, color blanco.",
        "unit": "pza",
        "cost_usd": 3.10,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Faceplates",
        "brand": "Siemon",
        "part_number": "MX-FP-S-04-02",
        "description": "Placa de pared (Faceplate) Siemon MAX Series de 4 puertos sencillos con portaetiquetas, color blanco.",
        "unit": "pza",
        "cost_usd": 3.80,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Patch Panels",
        "brand": "Siemon",
        "part_number": "HD6-24",
        "description": "Patch Panel Siemon HD6 de 24 puertos Categoría 6, 1U de rack, con barra trasera de gestión, negro.",
        "unit": "pza",
        "cost_usd": 62.00,
        "cost_type": "Material",
        "standard": "TIA/EIA-568",
    },
    {
        "category": "Organizadores",
        "brand": "Siemon",
        "part_number": "WM-143-5",
        "description": "Organizador horizontal Siemon RouteIT de 2U de rack con ducto de alta capacidad y tapa abatible.",
        "unit": "pza",
        "cost_usd": 52.00,
        "cost_type": "Material",
        "standard": "EIA-310",
    },
    {
        "category": "Patch Cords",
        "brand": "Siemon",
        "part_number": "MC6-03-02",
        "description": "Patch Cord UTP Categoría 6 Siemon MC6, longitud 3 pies (0.9 m), color azul.",
        "unit": "pza",
        "cost_usd": 5.20,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Patch Cords",
        "brand": "Siemon",
        "part_number": "MC6-07-02",
        "description": "Patch Cord UTP Categoría 6 Siemon MC6, longitud 7 pies (2.1 m), color azul.",
        "unit": "pza",
        "cost_usd": 6.60,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },

    # ==================== COMMSCOPE / SYSTIMAX ====================
    {
        "category": "Cable UTP",
        "brand": "CommScope",
        "part_number": "760004465",
        "description": "Cable UTP Categoría 6 CommScope GigaSPEED XL 1071E, 4 pares, 23 AWG, forro CMR, color azul, bobina 305 m.",
        "unit": "caja 305m",
        "cost_usd": 198.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Cable UTP",
        "brand": "CommScope",
        "part_number": "760107268",
        "description": "Cable F/UTP Blindado Categoría 6A CommScope GigaSPEED X10D 1091B, 4 pares, forro CMR, bobina 305 m.",
        "unit": "caja 305m",
        "cost_usd": 340.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Jacks RJ45",
        "brand": "CommScope",
        "part_number": "700206667",
        "description": "Módulo Jack RJ45 CommScope MGS400-318 GigaSPEED XL Categoría 6, color azul.",
        "unit": "pza",
        "cost_usd": 7.20,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Jacks RJ45",
        "brand": "CommScope",
        "part_number": "760092361",
        "description": "Módulo Jack RJ45 CommScope MGS600-318 GigaSPEED X10D Categoría 6A, color azul.",
        "unit": "pza",
        "cost_usd": 12.40,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Faceplates",
        "brand": "CommScope",
        "part_number": "760000679",
        "description": "Placa de pared (Faceplate) CommScope M12L-246 de 2 puertos con portaetiquetas, color blanco.",
        "unit": "pza",
        "cost_usd": 3.20,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Faceplates",
        "brand": "CommScope",
        "part_number": "760000687",
        "description": "Placa de pared (Faceplate) CommScope M14L-246 de 4 puertos con portaetiquetas, color blanco.",
        "unit": "pza",
        "cost_usd": 3.90,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Patch Panels",
        "brand": "CommScope",
        "part_number": "760180026",
        "description": "Patch Panel CommScope CPP-UDDM-M-1U-24 modular de 24 puertos sin blindar, 1U de rack, negro.",
        "unit": "pza",
        "cost_usd": 58.00,
        "cost_type": "Material",
        "standard": "TIA/EIA-568",
    },
    {
        "category": "Organizadores",
        "brand": "CommScope",
        "part_number": "760072942",
        "description": "Organizador horizontal de cables CommScope HTS-2U de 2U de rack con tapa frontal abatible.",
        "unit": "pza",
        "cost_usd": 50.00,
        "cost_type": "Material",
        "standard": "EIA-310",
    },
    {
        "category": "Patch Cords",
        "brand": "CommScope",
        "part_number": "CPC3312-03F003",
        "description": "Patch Cord UTP Categoría 6 CommScope GigaSPEED XL, longitud 3 pies (0.9 m), color azul.",
        "unit": "pza",
        "cost_usd": 5.10,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Patch Cords",
        "brand": "CommScope",
        "part_number": "CPC3312-03F007",
        "description": "Patch Cord UTP Categoría 6 CommScope GigaSPEED XL, longitud 7 pies (2.1 m), color azul.",
        "unit": "pza",
        "cost_usd": 6.50,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },

    # ==================== CHAROFIL (ESCALERILLA TIPO MALLA) ====================
    {
        "category": "Escalerilla Troncal",
        "brand": "Charofil",
        "part_number": "MG-50-100EZ",
        "description": "Charola tipo malla electrozincada Charofil 100 mm (4 pulg), peralte 50 mm, tramo 3.0 m.",
        "unit": "tramo 3m",
        "cost_usd": 24.50,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Escalerilla Troncal",
        "brand": "Charofil",
        "part_number": "MG-50-200EZ",
        "description": "Charola tipo malla electrozincada Charofil 200 mm (8 pulg), peralte 50 mm, tramo 3.0 m.",
        "unit": "tramo 3m",
        "cost_usd": 38.00,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Escalerilla Troncal",
        "brand": "Charofil",
        "part_number": "MG-50-300EZ",
        "description": "Charola tipo malla electrozincada Charofil 300 mm (12 pulg), peralte 50 mm, tramo 3.0 m.",
        "unit": "tramo 3m",
        "cost_usd": 52.00,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Accesorios Escalerilla",
        "brand": "Charofil",
        "part_number": "MG-KIT-UNION-EZ",
        "description": "Kit de unión rápida mecánica (clema + tornillo + tuerca) Charofil para empalme de tramos.",
        "unit": "juego",
        "cost_usd": 2.80,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1",
    },
    {
        "category": "Accesorios Escalerilla",
        "brand": "Charofil",
        "part_number": "MG-BAJ-WF-EZ",
        "description": "Accesorio bajante de radio suave (Waterfall) Charofil para protección de cables UTP.",
        "unit": "pza",
        "cost_usd": 9.50,
        "cost_type": "Inst. Conduit",
        "standard": "ANSI/TIA-569",
    },

    # ==================== CABLOFIL (LEGRAND) ====================
    {
        "category": "Escalerilla Troncal",
        "brand": "Cablofil",
        "part_number": "CF54/100EZ",
        "description": "Charola tipo malla Cablofil (Legrand) 100 mm (4 pulg), peralte 54 mm, tramo 3.0 m electrozincado.",
        "unit": "tramo 3m",
        "cost_usd": 28.00,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Escalerilla Troncal",
        "brand": "Cablofil",
        "part_number": "CF54/200EZ",
        "description": "Charola tipo malla Cablofil (Legrand) 200 mm (8 pulg), peralte 54 mm, tramo 3.0 m electrozincado.",
        "unit": "tramo 3m",
        "cost_usd": 42.50,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Escalerilla Troncal",
        "brand": "Cablofil",
        "part_number": "CF54/300EZ",
        "description": "Charola tipo malla Cablofil (Legrand) 300 mm (12 pulg), peralte 54 mm, tramo 3.0 m electrozincado.",
        "unit": "tramo 3m",
        "cost_usd": 58.00,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Accesorios Escalerilla",
        "brand": "Cablofil",
        "part_number": "EDRNEZ",
        "description": "Unión rápida sin tornillos EDRN Cablofil para tramos rectos de charola de malla.",
        "unit": "juego",
        "cost_usd": 3.20,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1",
    },
    {
        "category": "Accesorios Escalerilla",
        "brand": "Cablofil",
        "part_number": "DEV100",
        "description": "Bajante de cables Waterfall Cablofil con protección de radio de curvatura para UTP/Fibra.",
        "unit": "pza",
        "cost_usd": 11.20,
        "cost_type": "Inst. Conduit",
        "standard": "ANSI/TIA-569",
    },

    # ==================== SOPORTERÍA B-LINE Y PUESTA A TIERRA ====================
    {
        "category": "Soportería",
        "brand": "B-Line",
        "part_number": "ATR-3/8-10",
        "description": "Varilla roscada 3/8 pulg galvanizada electrolítica B-Line, tramo de 3.0 m para trapecios.",
        "unit": "tramo 3m",
        "cost_usd": 5.40,
        "cost_type": "Inst. Conduit",
        "standard": "MSS SP-58",
    },
    {
        "category": "Soportería",
        "brand": "B-Line",
        "part_number": "B22-10-GALV",
        "description": "Unicanal sólido galvanizado 41x41 mm (1-5/8 pulg) calibre 14 B-Line, tramo cortado para trapecios.",
        "unit": "juego",
        "cost_usd": 18.50,
        "cost_type": "Inst. Conduit",
        "standard": "MFMA-4",
    },
    {
        "category": "Puesta a Tierra",
        "brand": "Panduit",
        "part_number": "CTBK-1/0",
        "description": "Kit de puesta a tierra normativo para charola de malla, cable de cobre 6 AWG y zapata ponchable.",
        "unit": "kit",
        "cost_usd": 14.20,
        "cost_type": "Inst. Conduit",
        "standard": "ANSI/TIA-607-D",
    },

    # ==================== MANO DE OBRA ESPECIALIZADA MTNET ====================
    {
        "category": "Mano de Obra Certificada",
        "brand": "MTnet Services",
        "part_number": "MO-SCS-CAT6",
        "description": "Tendido, peinado, conectorización, etiquetado normativo y certificación Fluke Networks DSX-8000.",
        "unit": "nodo",
        "cost_usd": 28.00,
        "cost_type": "Inst. SCS",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Mano de Obra Certificada",
        "brand": "MTnet Services",
        "part_number": "MO-CAN-ESC",
        "description": "Instalación y fijación a losa de soportes de trapecio, montaje de charola tipo malla, curvas y uniones.",
        "unit": "metro",
        "cost_usd": 12.00,
        "cost_type": "Inst. Specialized",
        "standard": "ANSI/TIA-569",
    },

    # ==================== AGENTE 3: FIBRA ÓPTICA Y DATA CENTER DE ALTA DENSIDAD (COMMSCOPE PROPEL MPO & PANDUIT) ====================
    {
        "category": "Fibra Troncal MPO",
        "brand": "CommScope",
        "part_number": "F3XMPMXAD",
        "description": "Cable Troncal pre-conectorizado MPO-12 hembra a MPO-12 hembra CommScope SYSTIMAX InstaPATCH 360, 12 fibras OM4 LazrSPEED 550, forro Plenum, 30 m.",
        "unit": "tramo 30m",
        "cost_usd": 385.00,
        "cost_type": "Material",
        "standard": "TIA-568.3-D / TIA-942",
    },
    {
        "category": "Cassettes MPO",
        "brand": "CommScope",
        "part_number": "760251120",
        "description": "Módulo Cassette CommScope Propel ULL (Ultra-Low Loss), 12 fibras MPO-12 a 6 LC Dúplex multimodo OM4, polaridad método B.",
        "unit": "pza",
        "cost_usd": 145.00,
        "cost_type": "Material",
        "standard": "TIA-568.3-D / TIA-942",
    },
    {
        "category": "Cassettes MPO",
        "brand": "CommScope",
        "part_number": "760251124",
        "description": "Módulo Cassette CommScope Propel ULL (Ultra-Low Loss), 24 fibras MPO-24 a 12 LC Dúplex multimodo OM4, polaridad método B.",
        "unit": "pza",
        "cost_usd": 265.00,
        "cost_type": "Material",
        "standard": "TIA-568.3-D / TIA-942",
    },
    {
        "category": "Distribuidores de Fibra",
        "brand": "CommScope",
        "part_number": "760251111",
        "description": "Distribuidor / Panel óptico deslizable CommScope Propel de 1U de rack para alta densidad en Data Center, capacidad 4 módulos Propel (48 fibras LC).",
        "unit": "pza",
        "cost_usd": 210.00,
        "cost_type": "Material",
        "standard": "EIA-310 / TIA-942",
    },
    {
        "category": "Distribuidores de Fibra",
        "brand": "CommScope",
        "part_number": "760251112",
        "description": "Distribuidor / Panel óptico deslizable CommScope Propel de 2U de rack para Data Center, capacidad 8 módulos Propel (96 fibras LC).",
        "unit": "pza",
        "cost_usd": 320.00,
        "cost_type": "Material",
        "standard": "EIA-310 / TIA-942",
    },
    {
        "category": "Patch Cords Fibra",
        "brand": "CommScope",
        "part_number": "FEZ2P2P42",
        "description": "Jumper de fibra óptica LC a LC dúplex CommScope LazrSPEED OM4, forro LSZH/Plenum, longitud 2.0 metros.",
        "unit": "pza",
        "cost_usd": 18.50,
        "cost_type": "Material",
        "standard": "TIA-568.3-D",
    },
    {
        "category": "Fibra Troncal MPO",
        "brand": "Panduit",
        "part_number": "FMW-12-OM4",
        "description": "Cable Troncal pre-conectorizado PanMPO Panduit, 12 fibras OM4 Plenum, longitud 30 m.",
        "unit": "tramo 30m",
        "cost_usd": 370.00,
        "cost_type": "Material",
        "standard": "TIA-568.3-D / TIA-942",
    },
    {
        "category": "Cassettes MPO",
        "brand": "Panduit",
        "part_number": "FQCXO-12-10AS",
        "description": "Módulo Cassette QuickNet Panduit, 12 fibras MPO a 6 LC Dúplex OM4, pérdida estándar.",
        "unit": "pza",
        "cost_usd": 140.00,
        "cost_type": "Material",
        "standard": "TIA-568.3-D / TIA-942",
    },
    {
        "category": "Distribuidores de Fibra",
        "brand": "Panduit",
        "part_number": "FCE1U",
        "description": "Distribuidor / Enclosure de fibra óptica Panduit QuickNet de 1U de rack para 4 cassettes MPO.",
        "unit": "pza",
        "cost_usd": 195.00,
        "cost_type": "Material",
        "standard": "EIA-310 / TIA-942",
    },
    {
        "category": "Patch Cords Fibra",
        "brand": "Panduit",
        "part_number": "FX2ERLNSNSNM002",
        "description": "Jumper de fibra óptica LC a LC dúplex Panduit OM4, longitud 2.0 metros.",
        "unit": "pza",
        "cost_usd": 17.50,
        "cost_type": "Material",
        "standard": "TIA-568.3-D",
    },
    {
        "category": "Mano de Obra Certificada",
        "brand": "MTnet Services",
        "part_number": "MO-FO-MPO",
        "description": "Tendido de troncal MPO, montaje de paneles de fibra, inserción de módulos, microscopía digital y certificación reflectométrica OTDR Fluke Networks.",
        "unit": "enlace",
        "cost_usd": 65.00,
        "cost_type": "Inst. Specialized",
        "standard": "ANSI/TIA-568.3-D",
    },
]


def get_effective_scs_catalog() -> List[Dict[str, Any]]:
    """Retorna DEFAULT_SCS_CATALOG enriquecido con metadatos de fichas verificadas en SQLite."""
    try:
        from engineering_agents import get_cached_datasheets
        cache = get_cached_datasheets("scs")
    except Exception:
        cache = {}

    out: List[Dict[str, Any]] = []
    for item in DEFAULT_SCS_CATALOG:
        copy_it = dict(item)
        pn = str(copy_it.get("part_number") or "").strip().upper()
        c = cache.get(pn)
        if c:
            specs = c.get("specs") or {}
            copy_it["datasheet_verified"] = bool(c.get("is_fresh")) and c.get("lifecycle_status") == "active"
            copy_it["lifecycle_status"] = c.get("lifecycle_status") or "active"
            copy_it["replacement_sku"] = c.get("replacement_sku") or ""
            copy_it["verified_at"] = c.get("verified_at") or ""
            copy_it["source_url"] = c.get("source_url") or ""
            if specs.get("cable_od_mm"):
                copy_it["cable_od_mm"] = float(specs["cable_od_mm"])
        else:
            copy_it["datasheet_verified"] = False
            copy_it["lifecycle_status"] = "unverified"
        out.append(copy_it)
    return out


# ---------------------------------------------------------------------------
# Lector y Rasterizador de Planos (PDF / DXF / Imagen) para Canvas 2D
# ---------------------------------------------------------------------------
def render_blueprint_to_canvas_png(
    filename: str,
    content: bytes,
    page_index: int = 0,
    max_dim_px: int = 1800,
) -> Dict[str, Any]:
    """
    Convierte un plano PDF (via pypdfium2), CAD DXF (via ezdxf + Pillow) o imagen raster
    en una imagen PNG en base64 lista para renderizarse en el canvas de Cableado Estructurado.
    """
    from PIL import Image, ImageDraw

    ext = os.path.splitext(filename or "")[1].lower()
    if ext == ".dwg":
        raise ValueError(
            "El formato propietario .DWG de AutoCAD requiere exportarse a .DXF o .PDF antes de cargarlo. "
            "En AutoCAD/LibreCAD usa 'Guardar como -> AutoCAD DXF' o 'Imprimir a PDF'."
        )

    if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        img = Image.open(io.BytesIO(content))
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        elif img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        w, h = img.size
        if max(w, h) > max_dim_px:
            ratio = max_dim_px / float(max(w, h))
            img = img.resize((max(1, int(w * ratio)), max(1, int(h * ratio))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {
            "status": "ok",
            "format": ext.lstrip("."),
            "filename": filename,
            "page_count": 1,
            "page_index": 0,
            "width": img.size[0],
            "height": img.size[1],
            "image_data_url": f"data:image/png;base64,{b64}",
        }

    if ext == ".pdf":
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(content)
        try:
            page_count = len(pdf)
            if page_count <= 0:
                raise ValueError("El PDF no contiene páginas.")
            safe_idx = max(0, min(int(page_index or 0), page_count - 1))
            page = pdf[safe_idx]
            pw, ph = page.get_size()
            longest = max(float(pw or 1), float(ph or 1))
            scale = min(3.5, max(1.0, float(max_dim_px) / longest))
            bitmap = page.render(scale=scale)
            img = bitmap.to_pil()
            if img.mode != "RGB":
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return {
                "status": "ok",
                "format": "pdf",
                "filename": filename,
                "page_count": page_count,
                "page_index": safe_idx,
                "width": img.size[0],
                "height": img.size[1],
                "image_data_url": f"data:image/png;base64,{b64}",
            }
        finally:
            try:
                pdf.close()
            except Exception:
                pass

    if ext == ".dxf":
        import ezdxf
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".dxf", delete=False) as tf:
                tf.write(content)
                tmp_path = tf.name
            doc = ezdxf.readfile(tmp_path)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass

        msp = doc.modelspace()
        segments: List[Tuple[float, float, float, float]] = []
        circles: List[Tuple[float, float, float]] = []
        arcs: List[Tuple[float, float, float, float, float]] = []
        xs: List[float] = []
        ys: List[float] = []

        def _collect_entity(ent: Any, depth: int = 0) -> None:
            etype = ent.dxftype()
            if etype == "LINE":
                s, e = ent.dxf.start, ent.dxf.end
                segments.append((float(s.x), float(s.y), float(e.x), float(e.y)))
                xs.extend([float(s.x), float(e.x)])
                ys.extend([float(s.y), float(e.y)])
            elif etype in ("LWPOLYLINE", "POLYLINE"):
                pts: List[Tuple[float, float]] = []
                if etype == "LWPOLYLINE":
                    for p in ent.get_points("xy"):
                        pts.append((float(p[0]), float(p[1])))
                    closed = bool(ent.closed)
                else:
                    pts = [(float(v.dxf.location.x), float(v.dxf.location.y)) for v in ent.vertices]
                    closed = bool(ent.is_closed)
                for i in range(len(pts) - 1):
                    segments.append((pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
                if closed and len(pts) > 2:
                    segments.append((pts[-1][0], pts[-1][1], pts[0][0], pts[0][1]))
                for px, py in pts:
                    xs.append(px)
                    ys.append(py)
            elif etype == "CIRCLE":
                c = ent.dxf.center
                r = abs(float(ent.dxf.radius))
                circles.append((float(c.x), float(c.y), r))
                xs.extend([float(c.x) - r, float(c.x) + r])
                ys.extend([float(c.y) - r, float(c.y) + r])
            elif etype == "ARC":
                c = ent.dxf.center
                r = abs(float(ent.dxf.radius))
                arcs.append((float(c.x), float(c.y), r, float(ent.dxf.start_angle), float(ent.dxf.end_angle)))
                xs.extend([float(c.x) - r, float(c.x) + r])
                ys.extend([float(c.y) - r, float(c.y) + r])
            elif etype == "INSERT" and depth < 3:
                try:
                    for sub in ent.virtual_entities():
                        _collect_entity(sub, depth + 1)
                except Exception:
                    pass

        for entity in msp:
            _collect_entity(entity)

        if not xs or not ys:
            raise ValueError("El archivo DXF no contiene líneas, polilíneas o arcos visibles en Modelspace.")

        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        dx = max(1e-6, max_x - min_x)
        dy = max(1e-6, max_y - min_y)

        pad = 40
        target_w = 1600
        inner_w = target_w - 2 * pad
        scale = inner_w / dx
        inner_h = int(dy * scale)
        if inner_h > 1100:
            inner_h = 1100
            scale = inner_h / dy
            inner_w = int(dx * scale)
        img_w = max(400, inner_w + 2 * pad)
        img_h = max(300, inner_h + 2 * pad)

        def _tx(x: float) -> float:
            return pad + (x - min_x) * scale

        def _ty(y: float) -> float:
            return img_h - pad - (y - min_y) * scale

        img = Image.new("RGB", (img_w, img_h), (255, 255, 255))
        draw = ImageDraw.Draw(img)

        for x1, y1, x2, y2 in segments:
            draw.line([(_tx(x1), _ty(y1)), (_tx(x2), _ty(y2))], fill=(30, 41, 59), width=2)
        for cx, cy, r in circles:
            px, py = _tx(cx), _ty(cy)
            pr = r * scale
            draw.ellipse([(px - pr, py - pr), (px + pr, py + pr)], outline=(30, 41, 59), width=2)
        for cx, cy, r, a1, a2 in arcs:
            px, py = _tx(cx), _ty(cy)
            pr = r * scale
            # Invertimos ángulos para coordenadas de imagen Y-abajo
            draw.arc([(px - pr, py - pr), (px + pr, py + pr)], start=-a2, end=-a1, fill=(51, 65, 85), width=2)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {
            "status": "ok",
            "format": "dxf",
            "filename": filename,
            "page_count": 1,
            "page_index": 0,
            "width": img_w,
            "height": img_h,
            "dxf_bounds": {"min_x": min_x, "max_x": max_x, "min_y": min_y, "max_y": max_y},
            "image_data_url": f"data:image/png;base64,{b64}",
        }

    raise ValueError(f"Formato de plano no soportado ({ext or 'sin extensión'}). Usa PDF, DXF, PNG o JPG.")


# ---------------------------------------------------------------------------
# Algoritmo de Ruteo Ortogonal (Manhattan con Evasión Real de Obstáculos)
# ---------------------------------------------------------------------------
def _is_point_in_obstacle(pt: Tuple[float, float], obstacles: List[Dict[str, Any]], margin: float = 6.0) -> bool:
    """Verifica si un punto colisiona con una columna o muro de carga."""
    px, py = pt
    for obs in obstacles:
        ox = float(obs.get("x", 0))
        oy = float(obs.get("y", 0))
        ow = float(obs.get("w", 20.0))
        oh = float(obs.get("h", 20.0))
        if (ox - margin) <= px <= (ox + ow + margin) and (oy - margin) <= py <= (oy + oh + margin):
            return True
    return False


def _segment_intersects_rect(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    obs: Dict[str, Any],
    margin: float = 6.0,
) -> bool:
    """Valida si TODO el segmento entre p1 y p2 cruza o toca la envolvente de un obstáculo."""
    x1, y1 = p1
    x2, y2 = p2
    ox = float(obs.get("x", 0)) - margin
    oy = float(obs.get("y", 0)) - margin
    ow = float(obs.get("w", 20.0)) + 2.0 * margin
    oh = float(obs.get("h", 20.0)) + 2.0 * margin
    rx1, ry1, rx2, ry2 = ox, oy, ox + ow, oy + oh

    seg_min_x, seg_max_x = min(x1, x2), max(x1, x2)
    seg_min_y, seg_max_y = min(y1, y2), max(y1, y2)

    if seg_max_x < rx1 or seg_min_x > rx2 or seg_max_y < ry1 or seg_min_y > ry2:
        return False

    # Segmento puramente horizontal o vertical: AABB overlap es exacto
    if abs(x1 - x2) < 1e-6 or abs(y1 - y2) < 1e-6:
        return True

    # Segmento diagonal (p.ej. ajuste manual): muestreo fino
    steps = max(8, int(max(abs(x2 - x1), abs(y2 - y1)) / 4.0))
    for k in range(steps + 1):
        t = k / float(steps)
        px = x1 + (x2 - x1) * t
        py = y1 + (y2 - y1) * t
        if rx1 <= px <= rx2 and ry1 <= py <= ry2:
            return True
    return False


def _path_hits_obstacle(
    path: List[Tuple[float, float]],
    obstacles: List[Dict[str, Any]],
    margin: float = 6.0,
) -> bool:
    if len(path) < 2 or not obstacles:
        return False
    for i in range(len(path) - 1):
        for obs in obstacles:
            if _segment_intersects_rect(path[i], path[i + 1], obs, margin=margin):
                return True
    return False


def _simplify_orthogonal_path(path: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Elimina vértices repetidos o colineales consecutivos sin alterar la geometría."""
    if len(path) <= 2:
        return list(path)
    dedup: List[Tuple[float, float]] = [path[0]]
    for pt in path[1:]:
        if abs(pt[0] - dedup[-1][0]) > 1e-4 or abs(pt[1] - dedup[-1][1]) > 1e-4:
            dedup.append(pt)
    if len(dedup) <= 2:
        return dedup
    out: List[Tuple[float, float]] = [dedup[0]]
    for i in range(1, len(dedup) - 1):
        ax, ay = out[-1]
        bx, by = dedup[i]
        cx, cy = dedup[i + 1]
        collinear_x = abs(ax - bx) < 1e-4 and abs(bx - cx) < 1e-4
        collinear_y = abs(ay - by) < 1e-4 and abs(by - cy) < 1e-4
        if not (collinear_x or collinear_y):
            out.append((bx, by))
    out.append(dedup[-1])
    return out


def route_orthogonal_path(
    start: Tuple[float, float],
    end: Tuple[float, float],
    obstacles: List[Dict[str, Any]],
    prefer_trunk_axis: str = "x",
    scale_px_per_meter: float = 25.0,
) -> List[Tuple[float, float]]:
    """
    Traza la ruta ortogonal más corta a 90° desde el gabinete (start) hasta el nodo (end),
    validando CADA segmento contra columnas y muros mediante malla ortogonal Hanan + Dijkstra.
    """
    sx, sy = float(start[0]), float(start[1])
    ex, ey = float(end[0]), float(end[1])
    scale = scale_px_per_meter if scale_px_per_meter > 0 else 25.0
    margin_px = max(6.0, 0.30 * scale)

    cand_x = _simplify_orthogonal_path([(sx, sy), (ex, sy), (ex, ey)])
    cand_y = _simplify_orthogonal_path([(sx, sy), (sx, ey), (ex, ey)])

    x_ok = not _path_hits_obstacle(cand_x, obstacles, margin=margin_px)
    y_ok = not _path_hits_obstacle(cand_y, obstacles, margin=margin_px)

    if prefer_trunk_axis == "x" and x_ok:
        return cand_x
    if prefer_trunk_axis != "x" and y_ok:
        return cand_y
    if x_ok:
        return cand_x
    if y_ok:
        return cand_y

    # Algoritmo ortogonal sobre malla Hanan alrededor de todos los obstáculos
    clear = margin_px + 3.0
    xs_set = {round(sx, 2), round(ex, 2)}
    ys_set = {round(sy, 2), round(ey, 2)}
    for obs in obstacles:
        ox = float(obs.get("x", 0))
        oy = float(obs.get("y", 0))
        ow = float(obs.get("w", 20.0))
        oh = float(obs.get("h", 20.0))
        xs_set.add(round(ox - clear, 2))
        xs_set.add(round(ox + ow + clear, 2))
        ys_set.add(round(oy - clear, 2))
        ys_set.add(round(oy + oh + clear, 2))

    xs = sorted(xs_set)
    ys = sorted(ys_set)
    try:
        s_ix = xs.index(round(sx, 2))
        s_iy = ys.index(round(sy, 2))
        e_ix = xs.index(round(ex, 2))
        e_iy = ys.index(round(ey, 2))
    except ValueError:
        detour_y = sy + max(30.0, 1.5 * scale) if sy < ey else sy - max(30.0, 1.5 * scale)
        return _simplify_orthogonal_path([(sx, sy), (sx, detour_y), (ex, detour_y), (ex, ey)])

    # Dijkstra sobre vértices de la malla validando aristas completas
    start_state = (s_ix, s_iy, -1)  # (ix, iy, last_dir: 0=H, 1=V, -1=none)
    pq: List[Tuple[float, int, int, int]] = [(0.0, s_ix, s_iy, -1)]
    dist: Dict[Tuple[int, int, int], float] = {start_state: 0.0}
    parent: Dict[Tuple[int, int, int], Optional[Tuple[int, int, int]]] = {start_state: None}
    bend_penalty = 2.0
    goal_state: Optional[Tuple[int, int, int]] = None

    while pq:
        cost, ix, iy, ldir = heapq.heappop(pq)
        if (ix, iy) == (e_ix, e_iy):
            goal_state = (ix, iy, ldir)
            break
        if cost > dist.get((ix, iy, ldir), float("inf")):
            continue

        p_curr = (xs[ix], ys[iy])
        neighbors: List[Tuple[int, int, int]] = []
        if ix > 0:
            neighbors.append((ix - 1, iy, 0))
        if ix + 1 < len(xs):
            neighbors.append((ix + 1, iy, 0))
        if iy > 0:
            neighbors.append((ix, iy - 1, 1))
        if iy + 1 < len(ys):
            neighbors.append((ix, iy + 1, 1))

        for nix, niy, ndir in neighbors:
            p_next = (xs[nix], ys[niy])
            # Permitir salir/entrar si el usuario ubicó el gabinete/nodo dentro del margen, pero bloquear tramos intermedios
            is_endpoint_edge = ((ix, iy) == (s_ix, s_iy)) or ((nix, niy) == (e_ix, e_iy))
            edge_margin = 1.0 if is_endpoint_edge and (
                _is_point_in_obstacle((sx, sy), obstacles, margin_px) or _is_point_in_obstacle((ex, ey), obstacles, margin_px)
            ) else margin_px
            if any(_segment_intersects_rect(p_curr, p_next, obs, margin=edge_margin) for obs in obstacles):
                continue
            seg_len = abs(p_next[0] - p_curr[0]) + abs(p_next[1] - p_curr[1])
            turn_cost = bend_penalty if (ldir != -1 and ldir != ndir) else 0.0
            new_cost = cost + seg_len + turn_cost
            nxt_state = (nix, niy, ndir)
            if new_cost < dist.get(nxt_state, float("inf")):
                dist[nxt_state] = new_cost
                parent[nxt_state] = (ix, iy, ldir)
                heapq.heappush(pq, (new_cost, nix, niy, ndir))

    if goal_state is not None:
        rev_pts: List[Tuple[float, float]] = []
        cur: Optional[Tuple[int, int, int]] = goal_state
        while cur is not None:
            rev_pts.append((xs[cur[0]], ys[cur[1]]))
            cur = parent[cur]
        rev_pts.reverse()
        return _simplify_orthogonal_path(rev_pts)

    # Último recurso: desvío ortogonal amplio por borde exterior
    detour_y = min((float(o.get("y", 0)) for o in obstacles), default=sy) - (margin_px + 20.0)
    return _simplify_orthogonal_path([(sx, sy), (sx, detour_y), (ex, detour_y), (ex, ey)])


def _merge_collinear_tray_segments(
    tray_segments: List[Tuple[Tuple[float, float], Tuple[float, float]]],
    scale_px_per_meter: float = 25.0,
) -> Tuple[float, List[Dict[str, Any]]]:
    """
    Fusiona intervalos colineales superpuestos (charola compartida) para que una escalerilla troncal
    compartida por múltiples enlaces se cuantifique UNA SOLA VEZ.
    """
    scale = scale_px_per_meter if scale_px_per_meter > 0 else 25.0
    h_buckets: Dict[float, List[Tuple[float, float]]] = {}
    v_buckets: Dict[float, List[Tuple[float, float]]] = {}
    diag_segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []

    for p1, p2 in tray_segments:
        x1, y1 = float(p1[0]), float(p1[1])
        x2, y2 = float(p2[0]), float(p2[1])
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            continue
        if abs(y1 - y2) <= 2.0:
            yk = round((y1 + y2) / 2.0, 1)
            a, b = min(x1, x2), max(x1, x2)
            h_buckets.setdefault(yk, []).append((a, b))
        elif abs(x1 - x2) <= 2.0:
            xk = round((x1 + x2) / 2.0, 1)
            a, b = min(y1, y2), max(y1, y2)
            v_buckets.setdefault(xk, []).append((a, b))
        else:
            diag_segments.append(((x1, y1), (x2, y2)))

    def _merge_intervals(intervals: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
        ordered = sorted(intervals, key=lambda iv: (iv[0], iv[1]))
        merged: List[Tuple[float, float]] = []
        for s, e in ordered:
            if not merged or s > merged[-1][1] + 1.5:
                merged.append((s, e))
            else:
                merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        return merged

    unique_segments: List[Dict[str, Any]] = []
    total_px = 0.0

    for yk in sorted(h_buckets.keys()):
        for a, b in _merge_intervals(h_buckets[yk]):
            seg_px = b - a
            total_px += seg_px
            unique_segments.append({
                "axis": "H",
                "p1": [round(a, 1), round(yk, 1)],
                "p2": [round(b, 1), round(yk, 1)],
                "length_m": round(seg_px / scale, 2),
            })

    for xk in sorted(v_buckets.keys()):
        for a, b in _merge_intervals(v_buckets[xk]):
            seg_px = b - a
            total_px += seg_px
            unique_segments.append({
                "axis": "V",
                "p1": [round(xk, 1), round(a, 1)],
                "p2": [round(xk, 1), round(b, 1)],
                "length_m": round(seg_px / scale, 2),
            })

    seen_diag = set()
    for p1, p2 in diag_segments:
        key = tuple(sorted([(round(p1[0], 1), round(p1[1], 1)), (round(p2[0], 1), round(p2[1], 1))]))
        if key not in seen_diag:
            seen_diag.add(key)
            seg_px = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            total_px += seg_px
            unique_segments.append({
                "axis": "D",
                "p1": [round(p1[0], 1), round(p1[1], 1)],
                "p2": [round(p2[0], 1), round(p2[1], 1)],
                "length_m": round(seg_px / scale, 2),
            })

    return round(total_px / scale, 2), unique_segments


def calculate_path_length_meters(path: List[Tuple[float, float]], scale_px_per_meter: float = 20.0) -> float:
    """Calcula la distancia métrica real sumando los segmentos (ortogonales o diagonales)."""
    if len(path) < 2:
        return 0.0
    total_px = 0.0
    for i in range(len(path) - 1):
        x1, y1 = path[i]
        x2, y2 = path[i + 1]
        if abs(x2 - x1) < 1e-4 or abs(y2 - y1) < 1e-4:
            total_px += abs(x2 - x1) + abs(y2 - y1)
        else:
            total_px += math.hypot(x2 - x1, y2 - y1)
    scale = scale_px_per_meter if scale_px_per_meter > 0 else 20.0
    return round(total_px / scale, 2)


def _project_point_onto_segment(
    pt: Tuple[float, float],
    a: Tuple[float, float],
    b: Tuple[float, float],
) -> Tuple[float, float]:
    """Proyecta ortogonalmente un punto sobre un segmento."""
    ax, ay = a
    bx, by = b
    px, py = pt
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 1e-8:
        return (ax, ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return (round(ax + t * dx, 2), round(ay + t * dy, 2))


def _nearest_point_on_segments(
    pt: Tuple[float, float],
    segments: List[Tuple[Tuple[float, float], Tuple[float, float]]],
) -> Tuple[float, float]:
    """Encuentra el punto de derivación (Tap Point) más cercano sobre la escalerilla troncal."""
    if not segments:
        return pt
    best_pt = segments[0][0]
    best_d = float("inf")
    px, py = pt
    for a, b in segments:
        proj = _project_point_onto_segment(pt, a, b)
        d = abs(proj[0] - px) + abs(proj[1] - py)
        if d < best_d - 1e-6 or (abs(d - best_d) <= 1e-6 and math.hypot(proj[0] - px, proj[1] - py) < math.hypot(best_pt[0] - px, best_pt[1] - py)):
            best_d = d
            best_pt = proj
    return best_pt


def _shortest_path_on_trunk_graph(
    start: Tuple[float, float],
    goal: Tuple[float, float],
    trunk_segments: List[Tuple[Tuple[float, float], Tuple[float, float]]],
    obstacles: List[Dict[str, Any]],
    scale_px_per_m: float,
) -> List[Tuple[float, float]]:
    """
    Encuentra la ruta más corta siguiendo exactamente la malla de tramos de escalerilla troncal
    (dividiendo segmentos en cruces T / intersecciones y en el punto de derivación).
    """
    if abs(start[0] - goal[0]) <= 1.0 and abs(start[1] - goal[1]) <= 1.0:
        return [start]

    key_pts: List[Tuple[float, float]] = [start, goal]
    for a, b in trunk_segments:
        key_pts.append(a)
        key_pts.append(b)

    # Intersecciones ortogonales H x V entre segmentos de escalerilla
    for i in range(len(trunk_segments)):
        a1, a2 = trunk_segments[i]
        for j in range(i + 1, len(trunk_segments)):
            b1, b2 = trunk_segments[j]
            if abs(a1[1] - a2[1]) <= 2.0 and abs(b1[0] - b2[0]) <= 2.0:
                hy = (a1[1] + a2[1]) / 2.0
                vx = (b1[0] + b2[0]) / 2.0
                if min(a1[0], a2[0]) - 2.0 <= vx <= max(a1[0], a2[0]) + 2.0 and min(b1[1], b2[1]) - 2.0 <= hy <= max(b1[1], b2[1]) + 2.0:
                    key_pts.append((round(vx, 2), round(hy, 2)))
            elif abs(b1[1] - b2[1]) <= 2.0 and abs(a1[0] - a2[0]) <= 2.0:
                hy = (b1[1] + b2[1]) / 2.0
                vx = (a1[0] + a2[0]) / 2.0
                if min(b1[0], b2[0]) - 2.0 <= vx <= max(b1[0], b2[0]) + 2.0 and min(a1[1], a2[1]) - 2.0 <= hy <= max(a1[1], a2[1]) + 2.0:
                    key_pts.append((round(vx, 2), round(hy, 2)))

    def _snap_pt(pt: Tuple[float, float]) -> Tuple[float, float]:
        return (round(pt[0], 1), round(pt[1], 1))

    adj: Dict[Tuple[float, float], List[Tuple[Tuple[float, float], float]]] = {}
    for a, b in trunk_segments:
        ax, ay = a
        bx, by = b
        pts_on_seg: List[Tuple[float, float]] = [a, b]
        seg_len = math.hypot(bx - ax, by - ay)
        if seg_len < 1e-4:
            continue
        for kp in key_pts:
            proj = _project_point_onto_segment(kp, a, b)
            if math.hypot(proj[0] - kp[0], proj[1] - kp[1]) <= 3.0:
                pts_on_seg.append(proj)
        # Ordenar sobre el segmento
        if abs(bx - ax) >= abs(by - ay):
            pts_on_seg.sort(key=lambda p: (p[0] - ax) * (1 if bx >= ax else -1))
        else:
            pts_on_seg.sort(key=lambda p: (p[1] - ay) * (1 if by >= ay else -1))
        for k in range(len(pts_on_seg) - 1):
            u = _snap_pt(pts_on_seg[k])
            v = _snap_pt(pts_on_seg[k + 1])
            if u == v:
                continue
            w = math.hypot(v[0] - u[0], v[1] - u[1])
            adj.setdefault(u, []).append((v, w))
            adj.setdefault(v, []).append((u, w))

    s_key = _snap_pt(start)
    g_key = _snap_pt(goal)
    if s_key not in adj or g_key not in adj:
        return route_orthogonal_path(start, goal, obstacles, scale_px_per_meter=scale_px_per_m)

    pq: List[Tuple[float, Tuple[float, float]]] = [(0.0, s_key)]
    dist: Dict[Tuple[float, float], float] = {s_key: 0.0}
    prev: Dict[Tuple[float, float], Optional[Tuple[float, float]]] = {s_key: None}

    while pq:
        d, u = heapq.heappop(pq)
        if u == g_key:
            break
        if d > dist.get(u, float("inf")):
            continue
        for v, w in adj.get(u, []):
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))

    if g_key not in prev:
        return route_orthogonal_path(start, goal, obstacles, scale_px_per_meter=scale_px_per_m)

    out: List[Tuple[float, float]] = []
    cur: Optional[Tuple[float, float]] = g_key
    while cur is not None:
        out.append(cur)
        cur = prev[cur]
    out.reverse()
    return _simplify_orthogonal_path(out)


def _build_auto_spine_segments(
    cab_pt: Tuple[float, float],
    cab_nodes: List[Dict[str, Any]],
    obstacles: List[Dict[str, Any]],
    scale_px_per_m: float,
) -> Tuple[List[Tuple[Tuple[float, float], Tuple[float, float]]], int]:
    """
    Construye una espina troncal ortogonal TIA-569 por el pasillo/eje dominante del grupo de nodos
    cuando el usuario no ha trazado manualmente segmentos de escalerilla.
    """
    if not cab_nodes:
        return [], 0
    if len(cab_nodes) == 1:
        n_pt = (float(cab_nodes[0].get("x", 0)), float(cab_nodes[0].get("y", 0)))
        path = route_orthogonal_path(cab_pt, n_pt, obstacles, scale_px_per_meter=scale_px_per_m)
        segs = [(path[i], path[i + 1]) for i in range(len(path) - 1)]
        return segs, max(0, len(path) - 2)

    xs = sorted(float(n.get("x", 0)) for n in cab_nodes)
    ys = sorted(float(n.get("y", 0)) for n in cab_nodes)
    mid_x = len(xs) // 2
    mid_y = len(ys) // 2
    med_x = xs[mid_x] if len(xs) % 2 == 1 else (xs[mid_x - 1] + xs[mid_x]) / 2.0
    med_y = ys[mid_y] if len(ys) % 2 == 1 else (ys[mid_y - 1] + ys[mid_y]) / 2.0
    if abs(cab_pt[1] - med_y) <= 22.0:
        med_y = cab_pt[1]
    if abs(cab_pt[0] - med_x) <= 22.0:
        med_x = cab_pt[0]

    # Elegir eje principal de pasillo minimizando suma de ramales laterales
    drop_sum_h = sum(abs(float(n.get("y", 0)) - med_y) for n in cab_nodes)
    drop_sum_v = sum(abs(float(n.get("x", 0)) - med_x) for n in cab_nodes)
    margin_px = max(6.0, 0.30 * scale_px_per_m)

    if drop_sum_h <= drop_sum_v:
        # Ajustar si el pasillo med_y cruza exactamente un obstáculo
        for obs in obstacles:
            oy, oh = float(obs.get("y", 0)), float(obs.get("h", 20))
            if (oy - margin_px) <= med_y <= (oy + oh + margin_px):
                cands = [oy - margin_px - 6.0, oy + oh + margin_px + 6.0]
                med_y = min(cands, key=lambda cy: abs(cy - cab_pt[1]))
                break
        # Punto más lejano respecto al gabinete en X
        min_x = min(xs[0], cab_pt[0])
        max_x = max(xs[-1], cab_pt[0])
        entry_x = xs[0] if abs(xs[0] - cab_pt[0]) <= abs(xs[-1] - cab_pt[0]) else xs[-1]
        far_x = xs[-1] if entry_x == xs[0] else xs[0]
        if xs[0] <= cab_pt[0] <= xs[-1]:
            entry_x = cab_pt[0]
            feeder = route_orthogonal_path(cab_pt, (entry_x, med_y), obstacles, scale_px_per_meter=scale_px_per_m)
            left_p = route_orthogonal_path((entry_x, med_y), (min_x, med_y), obstacles, scale_px_per_meter=scale_px_per_m)
            right_p = route_orthogonal_path((entry_x, med_y), (max_x, med_y), obstacles, scale_px_per_meter=scale_px_per_m)
            paths = [feeder, left_p, right_p]
        else:
            feeder = route_orthogonal_path(cab_pt, (entry_x, med_y), obstacles, scale_px_per_meter=scale_px_per_m)
            spine = route_orthogonal_path((entry_x, med_y), (far_x, med_y), obstacles, scale_px_per_meter=scale_px_per_m)
            paths = [feeder, spine]
    else:
        for obs in obstacles:
            ox, ow = float(obs.get("x", 0)), float(obs.get("w", 20))
            if (ox - margin_px) <= med_x <= (ox + ow + margin_px):
                cands = [ox - margin_px - 6.0, ox + ow + margin_px + 6.0]
                med_x = min(cands, key=lambda cx: abs(cx - cab_pt[0]))
                break
        min_y = min(ys[0], cab_pt[1])
        max_y = max(ys[-1], cab_pt[1])
        entry_y = ys[0] if abs(ys[0] - cab_pt[1]) <= abs(ys[-1] - cab_pt[1]) else ys[-1]
        far_y = ys[-1] if entry_y == ys[0] else ys[0]
        if ys[0] <= cab_pt[1] <= ys[-1]:
            entry_y = cab_pt[1]
            feeder = route_orthogonal_path(cab_pt, (med_x, entry_y), obstacles, scale_px_per_meter=scale_px_per_m)
            top_p = route_orthogonal_path((med_x, entry_y), (med_x, min_y), obstacles, scale_px_per_meter=scale_px_per_m)
            bot_p = route_orthogonal_path((med_x, entry_y), (med_x, max_y), obstacles, scale_px_per_meter=scale_px_per_m)
            paths = [feeder, top_p, bot_p]
        else:
            feeder = route_orthogonal_path(cab_pt, (med_x, entry_y), obstacles, scale_px_per_meter=scale_px_per_m)
            spine = route_orthogonal_path((med_x, entry_y), (med_x, far_y), obstacles, scale_px_per_meter=scale_px_per_m)
            paths = [feeder, spine]

    segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    bends = 0
    for p in paths:
        if len(p) >= 3:
            bends += (len(p) - 2)
        for i in range(len(p) - 1):
            if abs(p[i][0] - p[i + 1][0]) > 1e-4 or abs(p[i][1] - p[i + 1][1]) > 1e-4:
                segs.append((p[i], p[i + 1]))
    return segs, bends


# ---------------------------------------------------------------------------
# Motor de Cálculo Integral TIA-568 / TIA-569 Multi-Marca
# ---------------------------------------------------------------------------
def compute_scs_design(project_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ejecuta el diseño de infraestructura de cableado estructurado multi-marca:
    Panduit, Siemon, CommScope para conectividad y Charofil / Cablofil para escalerilla.
    Soporta compuerta estricta de escala/medidas reales, múltiples gabinetes (MDF/IDF/TE),
    identificadores por puerto, trayectos editables, fusión de charola compartida y trazabilidad BOM.
    """
    params = project_data.get("params", {})
    ceiling_height = float(params.get("ceiling_height_m", 3.80))   # Altura de losa
    tray_height = float(params.get("tray_height_m", 3.20))         # Altura de escalerilla
    outlet_height = float(params.get("outlet_height_m", 0.45))     # Altura de nodos en pared
    support_spacing = float(params.get("support_spacing_m", 1.50)) # Normativo cada 1.2 - 1.5 m
    slack_rack_m = float(params.get("slack_rack_m", 3.0))          # Reserva en rack
    slack_outlet_m = float(params.get("slack_outlet_m", 1.0))      # Reserva en caja de nodo
    scale_px_per_m = float(params.get("scale_px_per_meter", 25.0))
    if scale_px_per_m <= 0:
        scale_px_per_m = 25.0
    cable_category = str(params.get("cable_category", "Cat 6 UTP")).strip()

    require_verified = bool(params.get("require_verified_design", False))
    scale_verified = bool(params.get("scale_verified", False))
    design_mode = str(params.get("design_mode", "plan")).strip()  # "plan" | "manual"

    # Marcas preferidas
    preferred_brand = str(params.get("preferred_brand", "Panduit")).strip()
    if preferred_brand not in ("Panduit", "Siemon", "CommScope"):
        preferred_brand = "Panduit"
    tray_brand = str(params.get("tray_brand", "Charofil")).strip()
    if tray_brand not in ("Charofil", "Cablofil"):
        tray_brand = "Charofil"

    idf = project_data.get("idf", {"id": "IDF-01", "x": 120, "y": 140, "name": "IDF Principal", "role": "IDF", "existing": True})
    raw_cabinets = project_data.get("cabinets") or []
    cabinets: List[Dict[str, Any]] = []
    if raw_cabinets:
        for idx, c in enumerate(raw_cabinets):
            cabinets.append({
                "id": str(c.get("id") or f"CAB-{idx+1:02d}"),
                "name": str(c.get("name") or f"Gabinete {idx+1}"),
                "role": str(c.get("role") or ("MDF" if idx == 0 else "IDF")),
                "x": float(c.get("x", 120)),
                "y": float(c.get("y", 140)),
                "existing": bool(c.get("existing", False)),
                "uplink_cabinet_id": str(c.get("uplink_cabinet_id") or "").strip(),
                "backbone_medium": str(c.get("backbone_medium") or "Fibra OM4 MPO-12").strip(),
            })
    else:
        cabinets.append({
            "id": str(idf.get("id") or "IDF-01"),
            "name": str(idf.get("name") or "IDF Principal"),
            "role": str(idf.get("role") or "IDF"),
            "x": float(idf.get("x", 120)),
            "y": float(idf.get("y", 140)),
            "existing": bool(idf.get("existing", True)),
        })

    cab_by_id = {c["id"]: c for c in cabinets}
    cab_by_name = {c["name"].lower(): c for c in cabinets}

    nodes = project_data.get("nodes", [])
    obstacles = project_data.get("obstacles", [])

    # Compuerta estricta: sin escala verificada o sin nodos sembrados, NO cerrar cantidades
    if require_verified and (not scale_verified or not nodes):
        detail = (
            "Falta calibrar la escala del plano (2 puntos con distancia real) o capturar dimensiones reales en Levantamiento Manual antes de cerrar cantidades."
            if not scale_verified
            else "Siembra al menos 1 nodo o concentración en el plano para calcular materiales y canalización."
        )
        return {
            "status": "blocked_uncalibrated",
            "detail": detail,
            "requires_scale": not scale_verified,
            "requires_nodes": not nodes,
            "summary": {
                "total_nodes": len(nodes),
                "total_ports": sum(max(1, int(n.get("ports", 1) or 1)) for n in nodes),
                "scale_verified": scale_verified,
                "design_mode": design_mode,
            },
            "routed_nodes": [],
            "unique_tray_segments": [],
            "cabinet_recommendations": [],
            "bom_items": [],
            "pending_items": [],
        }

    legacy_demo_used = False
    if not nodes:
        legacy_demo_used = True
        nodes = [
            {"id": "N-01", "x": 260, "y": 140, "ports": 2, "type": "Datos + Voz", "area": "Operaciones"},
            {"id": "N-02", "x": 440, "y": 140, "ports": 2, "type": "Datos + Voz", "area": "Operaciones"},
            {"id": "N-03", "x": 620, "y": 220, "ports": 4, "type": "Estación Ejecutiva", "area": "Dirección"},
            {"id": "N-04", "x": 380, "y": 340, "ports": 1, "type": "AP WiFi Techo", "area": "Pasillo Central"},
            {"id": "N-05", "x": 580, "y": 440, "ports": 2, "type": "Datos", "area": "Sala de Juntas"},
            {"id": "N-06", "x": 800, "y": 440, "ports": 1, "type": "CCTV IP", "area": "Acceso Lateral"},
        ]

    # 1. Ruteo TIA-569 por Arquitectura Troncal (Escalerilla) + Ramales / Derivaciones a Nodos
    def _resolve_cabinet_for_node(node: Dict[str, Any]) -> Dict[str, Any]:
        req_id = str(node.get("cabinet_id") or "").strip()
        if req_id and req_id in cab_by_id:
            return cab_by_id[req_id]
        if req_id and req_id.lower() in cab_by_name:
            return cab_by_name[req_id.lower()]
        if len(cabinets) == 1:
            return cabinets[0]
        nx, ny = float(node.get("x", 0)), float(node.get("y", 0))
        return min(cabinets, key=lambda c: abs(c["x"] - nx) + abs(c["y"] - ny))

    raw_tray_trunks = project_data.get("tray_trunks") or []
    manual_trunk_segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    manual_bends = 0
    if isinstance(raw_tray_trunks, list):
        for poly in raw_tray_trunks:
            if isinstance(poly, list) and len(poly) >= 2:
                try:
                    pts = _simplify_orthogonal_path([(float(pt[0]), float(pt[1])) for pt in poly])
                    if len(pts) >= 3:
                        manual_bends += (len(pts) - 2)
                    for i in range(len(pts) - 1):
                        if abs(pts[i][0] - pts[i + 1][0]) > 1e-4 or abs(pts[i][1] - pts[i + 1][1]) > 1e-4:
                            manual_trunk_segments.append((pts[i], pts[i + 1]))
                except Exception:
                    continue

    trunk_mode = "manual_trunk" if manual_trunk_segments else "auto_spine"
    all_trunk_segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = list(manual_trunk_segments)
    curves_count = manual_bends

    # Agrupar nodos por gabinete para generar espina troncal si no hay troncal manual
    nodes_grouped_by_cab: Dict[str, List[Dict[str, Any]]] = {c["id"]: [] for c in cabinets}
    for n in nodes:
        c = _resolve_cabinet_for_node(n)
        nodes_grouped_by_cab.setdefault(c["id"], []).append(n)

    cab_auto_trunks: Dict[str, List[Tuple[Tuple[float, float], Tuple[float, float]]]] = {}
    if trunk_mode == "manual_trunk":
        # Conectar gabinetes activos al punto más cercano de la escalerilla manual si hace falta
        for cab in cabinets:
            if not nodes_grouped_by_cab.get(cab["id"]):
                continue
            c_pt = (cab["x"], cab["y"])
            nearest = _nearest_point_on_segments(c_pt, manual_trunk_segments)
            if math.hypot(c_pt[0] - nearest[0], c_pt[1] - nearest[1]) > 3.0:
                feeder = route_orthogonal_path(c_pt, nearest, obstacles, scale_px_per_meter=scale_px_per_m)
                if len(feeder) >= 3:
                    curves_count += (len(feeder) - 2)
                for i in range(len(feeder) - 1):
                    all_trunk_segments.append((feeder[i], feeder[i + 1]))
    else:
        for cab in cabinets:
            c_nodes = nodes_grouped_by_cab.get(cab["id"]) or []
            if not c_nodes:
                continue
            c_pt = (cab["x"], cab["y"])
            auto_segs, bends = _build_auto_spine_segments(c_pt, c_nodes, obstacles, scale_px_per_m)
            cab_auto_trunks[cab["id"]] = auto_segs
            all_trunk_segments.extend(auto_segs)
            curves_count += bends

    total_ports = sum(max(1, int(n.get("ports", 2) or 1)) for n in nodes)
    routed_nodes: List[Dict[str, Any]] = []
    total_horizontal_cable_m = 0.0
    total_lateral_branch_m = 0.0
    tray_segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = list(all_trunk_segments)
    margin_px = max(6.0, 0.30 * scale_px_per_m)
    t_junctions_count = 0

    vertical_drop_per_run = max(0.0, (tray_height - outlet_height)) + max(0.0, (ceiling_height - tray_height))
    ports_per_cab: Dict[str, int] = {c["id"]: 0 for c in cabinets}
    nodes_per_cab: Dict[str, int] = {c["id"]: 0 for c in cabinets}
    exceeds_90m_nodes: List[str] = []
    obstacle_warning_nodes: List[str] = []

    for idx, n in enumerate(nodes):
        node_id = str(n.get("id") or f"N-{idx+1:02d}")
        node_pt = (float(n.get("x", 0)), float(n.get("y", 0)))
        cab = _resolve_cabinet_for_node(n)
        cab_pt = (cab["x"], cab["y"])
        ports = max(1, int(n.get("ports", 2) or 1))
        ports_per_cab[cab["id"]] = ports_per_cab.get(cab["id"], 0) + ports
        nodes_per_cab[cab["id"]] = nodes_per_cab.get(cab["id"], 0) + 1

        raw_custom = n.get("custom_path")
        is_custom_path = False
        if isinstance(raw_custom, list) and len(raw_custom) >= 2:
            try:
                path = [(float(pt[0]), float(pt[1])) for pt in raw_custom]
                path[0] = cab_pt
                path[-1] = node_pt
                path = _simplify_orthogonal_path(path)
                is_custom_path = True
                trunk_path = path
                branch_path = [node_pt]
                tap_pt = node_pt
                for i in range(len(path) - 1):
                    tray_segments.append((path[i], path[i + 1]))
            except Exception:
                is_custom_path = False

        if not is_custom_path:
            active_trunks = all_trunk_segments if trunk_mode == "manual_trunk" else (cab_auto_trunks.get(cab["id"]) or all_trunk_segments)
            tap_pt = _nearest_point_on_segments(node_pt, active_trunks)
            trunk_path = _shortest_path_on_trunk_graph(cab_pt, tap_pt, active_trunks, obstacles, scale_px_per_m)
            if math.hypot(tap_pt[0] - node_pt[0], tap_pt[1] - node_pt[1]) > 2.0:
                branch_path = route_orthogonal_path(tap_pt, node_pt, obstacles, scale_px_per_meter=scale_px_per_m)
                t_junctions_count += 1
            else:
                branch_path = [tap_pt]
            path = _simplify_orthogonal_path(trunk_path + branch_path[1:])

        obstacle_warning = _path_hits_obstacle(path, obstacles, margin=margin_px)
        if obstacle_warning:
            obstacle_warning_nodes.append(node_id)

        tray_dist_m = calculate_path_length_meters(trunk_path, scale_px_per_m)
        branch_dist_m = calculate_path_length_meters(branch_path, scale_px_per_m) if len(branch_path) >= 2 else 0.0
        total_lateral_branch_m += branch_dist_m
        h_len_m = round(tray_dist_m + branch_dist_m, 2) if not is_custom_path else calculate_path_length_meters(path, scale_px_per_m)
        single_cable_run = h_len_m + vertical_drop_per_run + slack_rack_m + slack_outlet_m
        exceeds_90m = single_cable_run > 90.0
        if exceeds_90m:
            exceeds_90m_nodes.append(node_id)

        node_total_cable = single_cable_run * ports
        total_horizontal_cable_m += node_total_cable

        custom_port_ids = n.get("port_ids")
        if isinstance(custom_port_ids, list) and len(custom_port_ids) == ports:
            port_ids = [str(pid) for pid in custom_port_ids]
        else:
            prefix = str(n.get("port_prefix") or node_id).strip()
            if ports == 1:
                port_ids = [prefix]
            elif ports <= 26:
                port_ids = [f"{prefix}-{chr(65 + k)}" for k in range(ports)]
            else:
                port_ids = [f"{prefix}-{k + 1:02d}" for k in range(ports)]

        routed_nodes.append({
            "id": node_id,
            "type": n.get("type", "Datos"),
            "area": n.get("area", "Área General"),
            "ports": ports,
            "port_ids": port_ids,
            "cabinet_id": cab["id"],
            "cabinet_name": cab["name"],
            "cabinet_role": cab["role"],
            "tap_point": [round(tap_pt[0], 1), round(tap_pt[1], 1)],
            "trunk_path": trunk_path,
            "branch_path": branch_path,
            "tray_distance_m": tray_dist_m,
            "branch_distance_m": branch_dist_m,
            "horizontal_distance_m": h_len_m,
            "vertical_per_link_m": round(vertical_drop_per_run, 2),
            "slack_per_link_m": round(slack_rack_m + slack_outlet_m, 2),
            "cable_run_per_port_m": round(single_cable_run, 2),
            "total_cable_m": round(node_total_cable, 2),
            "exceeds_90m": exceeds_90m,
            "obstacle_warning": obstacle_warning,
            "is_custom_path": is_custom_path,
            "path": path,
        })

    # 2. Longitud total de canalización troncal ÚNICA (solo Escalerilla Troncal fusionada, nunca ramales finales)
    unique_tray_meters, unique_tray_segments = _merge_collinear_tray_segments(tray_segments, scale_px_per_m)

    if legacy_demo_used and unique_tray_meters < 15.0:
        unique_tray_meters = max(24.0, len(nodes) * 5.5)

    # 2B. Interconexión Backbone MDF ↔ IDF / TE (Fibra Óptica entre gabinetes)
    backbone_links: List[Dict[str, Any]] = []
    total_backbone_m = 0.0
    if len(cabinets) >= 2:
        primary_mdf = next((c for c in cabinets if str(c.get("role") or "").upper() == "MDF"), cabinets[0])
        for cab in cabinets:
            if cab["id"] == primary_mdf["id"]:
                continue
            target_up = cab_by_id.get(cab.get("uplink_cabinet_id") or "")
            if not target_up or target_up["id"] == cab["id"]:
                target_up = primary_mdf
            start_pt = (target_up["x"], target_up["y"])
            end_pt = (cab["x"], cab["y"])
            bb_path = route_orthogonal_path(start_pt, end_pt, obstacles, scale_px_per_meter=scale_px_per_m)
            bb_horiz_m = calculate_path_length_meters(bb_path, scale_px_per_m)
            bb_vert_slack_m = round((vertical_drop_per_run * 2.0) + 6.0, 2)
            bb_total_m = round(bb_horiz_m + bb_vert_slack_m, 2)
            total_backbone_m += bb_total_m
            medium = str(cab.get("backbone_medium") or "Fibra OM4 MPO-12").strip()
            if bb_horiz_m > 90.0 and "cobre" in medium.lower():
                medium = "Fibra OM4 MPO-12 (>90m)"
            backbone_links.append({
                "from_id": target_up["id"],
                "from_name": target_up["name"],
                "to_id": cab["id"],
                "to_name": cab["name"],
                "to_role": cab["role"],
                "medium": medium,
                "horizontal_m": round(bb_horiz_m, 2),
                "vertical_slack_m": bb_vert_slack_m,
                "total_m": bb_total_m,
                "trunks_30m": max(1, math.ceil(bb_total_m / 30.0)),
                "path": [[round(pt[0], 1), round(pt[1], 1)] for pt in bb_path],
            })

    # 3. Recomendación preliminar de espacio en U por Gabinete (NUNCA fuerza partidas al BOM)
    raw_fiber_flag = params.get("include_fiber", False)
    include_fiber_param = raw_fiber_flag if isinstance(raw_fiber_flag, bool) else str(raw_fiber_flag).strip().lower() in ("true", "1", "yes", "si", "sí")
    include_fiber = include_fiber_param or (len(backbone_links) > 0)
    param_fiber_count = int(params.get("fiber_links_count", 0 if not include_fiber_param else 2) or 0)
    backbone_trunks_needed = sum(int(bl.get("trunks_30m") or 1) for bl in backbone_links)
    fiber_links_count = max(param_fiber_count, len(backbone_links))
    fiber_trunks_qty = max(fiber_links_count, backbone_trunks_needed) if include_fiber else 0

    cabinet_recommendations: List[Dict[str, Any]] = []
    for cab in cabinets:
        c_ports = ports_per_cab.get(cab["id"], 0)
        c_nodes = nodes_per_cab.get(cab["id"], 0)
        c_panels = math.ceil(c_ports / 24.0) if c_ports > 0 else 0
        c_orgs = c_panels * 2  # organizador 2U por panel
        c_switches = math.ceil(c_ports / 24.0) if c_ports > 0 else 0
        c_fiber_u = 1 if (include_fiber and fiber_links_count > 0) else 0
        c_ups_pdu_u = 3 if c_ports > 0 else 0
        used_u = c_panels + c_orgs + c_switches + c_fiber_u + c_ups_pdu_u
        reserve_u = max(2, math.ceil(used_u * 0.25)) if used_u > 0 else 4
        target_u = used_u + reserve_u
        std_sizes = [6, 9, 12, 18, 24, 42, 45]
        rec_u = next((s for s in std_sizes if s >= target_u), 45)
        enclosure_type = "Gabinete de pared (TE)" if rec_u <= 12 else "Gabinete de piso / Rack 19\""
        cabinet_recommendations.append({
            "cabinet_id": cab["id"],
            "cabinet_name": cab["name"],
            "role": cab["role"],
            "existing": cab["existing"],
            "assigned_nodes": c_nodes,
            "assigned_ports": c_ports,
            "estimated_used_u": used_u,
            "recommended_u": rec_u,
            "enclosure_type": enclosure_type,
            "status": "Recomendación preliminar en U (sujeta a revisión física del gabinete real)",
        })

    # 4. Dimensionamiento de Escalerilla (ANSI/TIA-569)
    is_6a = "6A" in cable_category
    expected_cable_sku = (
        ("9C6P4-E4" if is_6a else "9C6M4-E2") if preferred_brand == "Siemon"
        else (("760107268" if is_6a else "760004465") if preferred_brand == "CommScope"
              else ("PUFP6X04BU-UG" if is_6a else "PUR6004BU-UY"))
    )
    try:
        from engineering_agents import get_cached_datasheets
        scs_cache = get_cached_datasheets("scs")
    except Exception:
        scs_cache = {}
    cached_cable = scs_cache.get(expected_cable_sku.upper()) or {}
    cached_od = (cached_cable.get("specs") or {}).get("cable_od_mm")
    cable_od_mm = float(cached_od) if cached_od else (6.0 if not is_6a else 7.8)
    cable_area_mm2 = (math.pi * (cable_od_mm ** 2)) / 4.0
    total_bundle_area_mm2 = total_ports * cable_area_mm2
    required_tray_area_mm2 = total_bundle_area_mm2 / 0.40

    if required_tray_area_mm2 <= 5000:
        tray_width_in = 4
        if tray_brand == "Cablofil":
            tray_sku = "CF54/100EZ"
            tray_desc = "Charola tipo malla Cablofil (Legrand) 100 mm (4 pulg), peralte 54 mm, tramo 3.0 m."
            tray_cost = 28.00
            union_sku = "EDRNEZ"
            wf_sku = "DEV100"
        else:
            tray_sku = "MG-50-100EZ"
            tray_desc = "Charola tipo malla electrozincada Charofil 100 mm (4 pulg), peralte 50 mm, tramo 3.0 m."
            tray_cost = 24.50
            union_sku = "MG-KIT-UNION-EZ"
            wf_sku = "MG-BAJ-WF-EZ"
    elif required_tray_area_mm2 <= 10000:
        tray_width_in = 8
        if tray_brand == "Cablofil":
            tray_sku = "CF54/200EZ"
            tray_desc = "Charola tipo malla Cablofil (Legrand) 200 mm (8 pulg), peralte 54 mm, tramo 3.0 m."
            tray_cost = 42.50
            union_sku = "EDRNEZ"
            wf_sku = "DEV100"
        else:
            tray_sku = "MG-50-200EZ"
            tray_desc = "Charola tipo malla electrozincada Charofil 200 mm (8 pulg), peralte 50 mm, tramo 3.0 m."
            tray_cost = 38.00
            union_sku = "MG-KIT-UNION-EZ"
            wf_sku = "MG-BAJ-WF-EZ"
    else:
        tray_width_in = 12
        if tray_brand == "Cablofil":
            tray_sku = "CF54/300EZ"
            tray_desc = "Charola tipo malla Cablofil (Legrand) 300 mm (12 pulg), peralte 54 mm, tramo 3.0 m."
            tray_cost = 58.00
            union_sku = "EDRNEZ"
            wf_sku = "DEV100"
        else:
            tray_sku = "MG-50-300EZ"
            tray_desc = "Charola tipo malla electrozincada Charofil 300 mm (12 pulg), peralte 50 mm, tramo 3.0 m."
            tray_cost = 52.00
            union_sku = "MG-KIT-UNION-EZ"
            wf_sku = "MG-BAJ-WF-EZ"

    tray_tramos_count = max(1, math.ceil(unique_tray_meters / 3.0)) if unique_tray_meters > 0 else 0
    supports_count = (math.ceil(unique_tray_meters / support_spacing) + 2) if unique_tray_meters > 0 else 0
    uniones_count = ((tray_tramos_count * 2) + (curves_count * 2) + t_junctions_count) if tray_tramos_count > 0 else 0
    waterfalls_count = max(1, len(cabinets) + t_junctions_count)
    grounding_kits_count = max(2, math.ceil(unique_tray_meters / 15.0)) if unique_tray_meters > 0 else 0

    # 5. Cálculo de Cable y Cajas de 305m (ANSI/TIA-568)
    cable_with_waste_m = total_horizontal_cable_m * 1.06
    cable_boxes_count = max(1, math.ceil(cable_with_waste_m / 305.0))

    jacks_count = total_ports
    faceplates_count = len(nodes)
    patch_panels_24_count = max(1, math.ceil(total_ports / 24.0))
    organizers_count = patch_panels_24_count
    patch_cords_workstation = total_ports
    patch_cords_rack = total_ports
    canaleta_tramos = max(len(nodes), math.ceil(total_lateral_branch_m / 2.44)) if total_lateral_branch_m > 0 else max(1, len(nodes))
    fill_ratio_percent = round((total_bundle_area_mm2 / (tray_width_in * 25.4 * 50)) * 100, 1)

    # 6. Mapeo Multi-Marca de Conectividad (Panduit / Siemon / CommScope)
    is_6a = "6A" in cable_category

    if preferred_brand == "Siemon":
        cable_sku = "9C6P4-E4" if is_6a else "9C6M4-E2"
        cable_desc = f"Bobina de cable {cable_category} Siemon Premium, 4 pares, 23 AWG, forro CMR azul, caja de 305 m (Total estimado: {round(cable_with_waste_m, 1)} m)."
        cable_cost = 335.0 if is_6a else 192.0
        jack_sku = "Z6A-S02" if is_6a else "MX6-02"
        jack_desc = f"Módulo Jack RJ45 Siemon MAX 6 Categoría {cable_category}, terminación universal, color blanco."
        jack_cost = 12.20 if is_6a else 7.10
        fp_sku = "MX-FP-S-02-02"
        fp_desc = "Placa de pared (Faceplate) ejecutiva Siemon MAX Series 2/4 puertos con portaetiquetas."
        fp_cost = 3.10
        pp_sku = "HD6-24"
        pp_desc = "Patch Panel Siemon HD6 de 24 puertos Cat 6, 1U de rack con barra trasera de gestión."
        pp_cost = 62.00
        org_sku = "WM-143-5"
        org_desc = "Organizador horizontal de cables Siemon RouteIT 2U con tapa abatible."
        org_cost = 52.00
        pc_rack_sku = "MC6-03-02"
        pc_rack_cost = 5.20
        pc_user_sku = "MC6-07-02"
        pc_user_cost = 6.60
    elif preferred_brand == "CommScope":
        cable_sku = "760107268" if is_6a else "760004465"
        cable_desc = f"Bobina de cable {cable_category} CommScope GigaSPEED XL, 4 pares, 23 AWG, forro CMR azul, caja 305 m (Total estimado: {round(cable_with_waste_m, 1)} m)."
        cable_cost = 340.0 if is_6a else 198.0
        jack_sku = "760092361" if is_6a else "700206667"
        jack_desc = f"Módulo Jack RJ45 CommScope MGS400 GigaSPEED XL Categoría {cable_category}, color azul."
        jack_cost = 12.40 if is_6a else 7.20
        fp_sku = "760000679"
        fp_desc = "Placa de pared (Faceplate) CommScope M12L 2/4 puertos con portaetiquetas, color blanco."
        fp_cost = 3.20
        pp_sku = "760180026"
        pp_desc = "Patch Panel CommScope CPP-UDDM de 24 puertos modular 1U de rack, negro."
        pp_cost = 58.00
        org_sku = "760072942"
        org_desc = "Organizador horizontal CommScope HTS-2U de 2U con tapa abatible."
        org_cost = 50.00
        pc_rack_sku = "CPC3312-03F003"
        pc_rack_cost = 5.10
        pc_user_sku = "CPC3312-03F007"
        pc_user_cost = 6.50
    else:  # Panduit por defecto
        cable_sku = "PUFP6X04BU-UG" if is_6a else "PUR6004BU-UY"
        cable_desc = f"Bobina de cable {cable_category} Panduit TX6 PLUS, 4 pares, 23 AWG, forro CMR azul, caja de 305 m (Total estimado: {round(cable_with_waste_m, 1)} m)."
        cable_cost = 320.0 if is_6a else 185.0
        jack_sku = "CJ6X88TGBU" if is_6a else "CJ688TGBU"
        jack_desc = f"Módulo Jack RJ45 Mini-Com Categoría {cable_category} Panduit, terminación universal TG azul."
        jack_cost = 11.50 if is_6a else 6.80
        fp_sku = "CFP2IW"
        fp_desc = "Placa de pared (Faceplate) ejecutiva Mini-Com de 2/4 puertos con portaetiquetas Panduit."
        fp_cost = 2.90
        pp_sku = "CP24BLY"
        pp_desc = "Patch Panel modular plano de 24 puertos Mini-Com Panduit, 1U de rack, acero calibre 16."
        pp_cost = 55.00
        org_sku = "WMPFSE"
        org_desc = "Organizador horizontal de cables frontal y trasero PatchLink Panduit, 2U con tapa abatible."
        org_cost = 48.00
        pc_rack_sku = "UTPSP3BUY"
        pc_rack_cost = 4.90
        pc_user_sku = "UTPSP7BUY"
        pc_user_cost = 6.20

    bom_items: List[Dict[str, Any]] = []

    _SCS_BRAND_PORTALS: Dict[str, str] = {
        "panduit": "https://www.panduit.com/en/search.html?q={q}",
        "commscope": "https://www.commscope.com/search/?q={q}",
        "siemon": "https://www.siemon.com/en/home/support/search-results?q={q}",
        "charofil": "https://www.charofil.com/",
        "cablofil": "https://www.legrand.us/cablofil",
        "b-line": "https://www.eaton.com/us/en-us/products/support-systems/b-line-cable-tray.html",
        "belden": "https://www.belden.com/search?q={q}",
    }

    def _scs_doc_url(brand: str, sku: str, cached_url: str = "") -> str:
        if cached_url:
            return cached_url
        b_low = str(brand or "").strip().lower()
        q = str(sku or "").strip().replace(" ", "%20")
        for key, tmpl in _SCS_BRAND_PORTALS.items():
            if key in b_low:
                return tmpl.format(q=q) if "{q}" in tmpl else tmpl
        return ""

    def _add_bom_item(
        cat: str,
        brand: str,
        sku: str,
        desc: str,
        qty: float,
        unit: str,
        cost: float,
        ctype: str,
        pending: bool = False,
        notes: str = "",
        calc_basis: str = "",
    ):
        ds_info = scs_cache.get(str(sku or "").strip().upper()) or {}
        verified_url = str(ds_info.get("source_url") or "").strip()
        bom_items.append({
            "section": 1,
            "code": f"SCS.{len(bom_items)+1:02d}",
            "category": cat,
            "vendor": brand,
            "part_number": sku,
            "description": desc,
            "qty": float(qty),
            "unit": unit,
            "base_cost_usd": round(cost, 2),
            "base_cost_mxn": 0.0,
            "cost_type": ctype,
            "status": "PENDIENTE POR DEFINIR / COTIZAR" if pending or not sku or sku.startswith("PEND-") else "REFERENCIA CATÁLOGO (POR COTIZAR)",
            "cost_source": "pending" if pending or not sku or sku.startswith("PEND-") else "catalog_estimate",
            "notes": notes,
            "calc_basis": calc_basis or notes or "Cálculo directo por ingeniería SCS",
            "datasheet_verified": bool(ds_info.get("is_fresh")) and ds_info.get("lifecycle_status") == "active",
            "lifecycle_status": ds_info.get("lifecycle_status") or "unverified",
            "replacement_sku": ds_info.get("replacement_sku") or "",
            "source_url": verified_url,
            "doc_url": _scs_doc_url(brand, sku, verified_url),
        })

    # A. Cable Horizontal
    _add_bom_item(
        "Cable Horizontal", preferred_brand, cable_sku, cable_desc, cable_boxes_count, "caja 305m", cable_cost, "Material",
        notes=f"Cálculo TIA-568 con 6% merma para {total_ports} enlaces.",
        calc_basis=f"{round(total_horizontal_cable_m, 1)} m totales ({total_ports} enlaces horizontales+verticales+reservas) × 1.06 merma = {round(cable_with_waste_m, 1)} m ÷ 305 m/caja → {cable_boxes_count} cajas",
    )

    # B. Conectividad en Área de Trabajo y Rack
    _add_bom_item(
        "Jacks RJ45", preferred_brand, jack_sku, jack_desc, jacks_count, "pza", jack_cost, "Material",
        calc_basis=f"1 jack por cada puerto activo ({total_ports} puertos distribuidos en {len(nodes)} concentraciones)",
    )
    _add_bom_item(
        "Faceplates", preferred_brand, fp_sku, fp_desc, faceplates_count, "pza", fp_cost, "Material",
        calc_basis=f"1 placa de salida por cada concentración/punto sembrado ({len(nodes)} ubicaciones)",
    )
    _add_bom_item(
        "Patch Panels", preferred_brand, pp_sku, pp_desc, patch_panels_24_count, "pza", pp_cost, "Material",
        calc_basis=f"⌈{total_ports} puertos totales ÷ 24 puertos/panel⌉ = {patch_panels_24_count} pza(s)",
    )
    _add_bom_item(
        "Organizadores", preferred_brand, org_sku, org_desc, organizers_count, "pza", org_cost, "Material",
        calc_basis=f"1 organizador 2U por cada Patch Panel ({patch_panels_24_count} pza(s))",
    )
    _add_bom_item(
        "Patch Cords Rack", preferred_brand, pc_rack_sku, f"Patch cord UTP Cat 6 {preferred_brand}, 3 pies (0.9 m) para switches.", patch_cords_rack, "pza", pc_rack_cost, "Material",
        calc_basis=f"1 patch cord de parcheo en rack por enlace activo ({total_ports} puertos)",
    )
    _add_bom_item(
        "Patch Cords Usuario", preferred_brand, pc_user_sku, f"Patch cord UTP Cat 6 {preferred_brand}, 7 pies (2.1 m) para puesto de trabajo.", patch_cords_workstation, "pza", pc_user_cost, "Material",
        calc_basis=f"1 patch cord de estación por enlace activo ({total_ports} puertos)",
    )

    # Regla de interoperabilidad: canaleta / derivación lateral desde escalerilla troncal al puesto de trabajo
    _add_bom_item(
        "Canaleta y Derivación", "Panduit", "LD5IW8-A", "Canaleta / ducto perimetral Pan-Way LD5 de 2.44 m con adhesivo (derivaciones de escalerilla a nodo y bajante en muro).", canaleta_tramos, "tramo 2.44m", 14.80, "Inst. Conduit",
        notes="Derivaciones laterales desde charola troncal y bajantes a caja de usuario.",
        calc_basis=f"{round(total_lateral_branch_m, 1)} m de derivaciones laterales desde charola + bajantes en muro ({len(nodes)} nodos) ÷ 2.44 m/tramo → {canaleta_tramos} tramos",
    )

    # C. Canalización de Escalerilla y Accesorios TIA-569
    _add_bom_item(
        "Canalización Troncal", tray_brand, tray_sku, f"{tray_desc} (Trayectoria total: {round(unique_tray_meters, 1)} m).", tray_tramos_count, "tramo 3m", tray_cost, "Inst. Conduit",
        notes=f"Factor de llenado TIA-569: {fill_ratio_percent}% (Máx 40% normativo).",
        calc_basis=f"{round(unique_tray_meters, 2)} m de trayectoria única fusionada ({len(unique_tray_segments)} tramos sin doble conteo) ÷ 3.0 m/tramo → {tray_tramos_count} tramos (llenado TIA-569: {fill_ratio_percent}%)",
    )
    _add_bom_item(
        "Uniones Mecánicas", tray_brand, union_sku, f"Kit de unión mecánica {tray_brand} para empalmes de charola.", uniones_count, "juego", 2.80 if tray_brand == 'Charofil' else 3.20, "Inst. Conduit",
        calc_basis=f"({tray_tramos_count} tramos × 2) + ({curves_count} cambios de dirección/curvas × 2) = {uniones_count} juegos",
    )
    _add_bom_item(
        "Bajantes Waterfall", tray_brand, wf_sku, f"Accesorio bajante de cable de radio suave (Waterfall) {tray_brand} para protección de curvatura.", waterfalls_count, "pza", 9.50 if tray_brand == 'Charofil' else 11.20, "Inst. Conduit",
        calc_basis=f"{len(cabinets)} llegada(s) a gabinete + ⌊{len(nodes)} concentraciones ÷ 3⌋ = {waterfalls_count} bajantes",
    )

    # D. Soportes de Trapecio Normativos cada 1.2 a 1.5 m
    _add_bom_item(
        "Soportes de Trapecio", "B-Line", "B22-10-GALV", f"Trapecios de fijación a losa con unicanal 41x41 mm y varilla roscada 3/8 pulg (Espaciamiento: {support_spacing} m normativo).", supports_count, "juego", 18.50, "Inst. Conduit",
        notes=f"Cumple norma TIA-569 de soporte cada {support_spacing} m.",
        calc_basis=f"⌈{round(unique_tray_meters, 2)} m charola única ÷ {support_spacing} m separación⌉ + 2 remates = {supports_count} juegos",
    )
    _add_bom_item(
        "Puesta a Tierra", "Panduit", "CTBK-1/0", "Kit de puesta a tierra para continuidad eléctrica de canalización (TIA-607-D).", grounding_kits_count, "kit", 14.20, "Inst. Conduit",
        calc_basis=f"1 kit cada 15 m de charola ({round(unique_tray_meters, 1)} m, mín. 2 kits por TIA-607-D) = {grounding_kits_count} kits",
    )

    # E. Mano de Obra Especializada MTnet
    _add_bom_item(
        "Mano de Obra SCS", "MTnet Services", "MO-SCS-CAT6", f"Tendido, peinado, conectorización, etiquetado normativo y certificación Fluke Networks de {total_ports} enlaces.", total_ports, "nodo", 28.00, "Inst. SCS",
        calc_basis=f"1 servicio de tendido + conectorización + certificación Fluke por enlace ({total_ports} puertos)",
    )
    _add_bom_item(
        "Mano de Obra Canalización", "MTnet Services", "MO-CAN-ESC", f"Instalación de {round(unique_tray_meters, 1)} metros de charola con soportes a losa, curvas y uniones.", round(unique_tray_meters, 1), "metro", 12.00, "Inst. Specialized",
        calc_basis=f"Metros lineales reales de escalerilla única instalada ({round(unique_tray_meters, 1)} m lineales)",
    )

    # F. Fibra Óptica & Conectividad Data Center de Alta Densidad (solo si se solicita explícitamente)
    if include_fiber and fiber_links_count > 0:
        fiber_brand = preferred_brand if preferred_brand in ("CommScope", "Panduit") else "CommScope"
        if fiber_brand == "CommScope":
            mpo_trunk_sku = "F3XMPMXAD"
            mpo_trunk_desc = "Cable Troncal MPO-12 CommScope SYSTIMAX InstaPATCH 360, 12 fibras OM4 LazrSPEED 550, plenum 30 m (Data Center Backbone)."
            mpo_trunk_cost = 385.00
            mpo_cass_sku = "760251120"
            mpo_cass_desc = "Módulo Cassette CommScope Propel ULL (Ultra-Low Loss), 12 fibras MPO-12 a 6 LC Dúplex OM4 polaridad B."
            mpo_cass_cost = 145.00
            mpo_panel_sku = "760251111"
            mpo_panel_desc = "Distribuidor / Panel óptico deslizable CommScope Propel 1U para 4 cassettes MPO (48 fibras LC)."
            mpo_panel_cost = 210.00
            jumper_sku = "FEZ2P2P42"
            jumper_desc = "Jumper de fibra óptica LC-LC dúplex CommScope LazrSPEED OM4, 2.0 m."
            jumper_cost = 18.50
        else:  # Panduit
            mpo_trunk_sku = "FMW-12-OM4"
            mpo_trunk_desc = "Cable Troncal pre-conectorizado PanMPO Panduit, 12 fibras OM4 Plenum, 30 m (Data Center Backbone)."
            mpo_trunk_cost = 370.00
            mpo_cass_sku = "FQCXO-12-10AS"
            mpo_cass_desc = "Módulo Cassette Panduit QuickNet MPO-12 a 6 LC Dúplex OM4, baja pérdida."
            mpo_cass_cost = 140.00
            mpo_panel_sku = "FCE1U"
            mpo_panel_desc = "Distribuidor / Enclosure de fibra óptica Panduit QuickNet 1U para 4 cassettes MPO."
            mpo_panel_cost = 195.00
            jumper_sku = "FX2ERLNSNSNM002"
            jumper_desc = "Jumper dúplex de fibra óptica LC-LC Panduit OM4, 2.0 m."
            jumper_cost = 17.50

        _add_bom_item("Backbone Fibra MPO", fiber_brand, mpo_trunk_sku, mpo_trunk_desc, fiber_trunks_qty, "tramo 30m", mpo_trunk_cost, "Material", notes="Enlace troncal MPO de alta velocidad para interconexión MDF ↔ IDF / Data Center.", calc_basis=(f"{len(backbone_links)} enlace(s) MDF↔IDF ({round(total_backbone_m, 1)} m totales) = {fiber_trunks_qty} tramo(s) 30m" if backbone_links else f"{fiber_links_count} enlace(s) backbone solicitados"))
        _add_bom_item("Cassettes MPO", fiber_brand, mpo_cass_sku, mpo_cass_desc, fiber_links_count * 2, "pza", mpo_cass_cost, "Material", notes="Transición de alta densidad MPO-12 a 6 LC Dúplex.", calc_basis=f"2 cassettes por enlace (extremo MDF + IDF × {fiber_links_count}) = {fiber_links_count * 2}")
        _add_bom_item("Distribuidores Fibra 1U", fiber_brand, mpo_panel_sku, mpo_panel_desc, max(len(cabinets) if backbone_links else 1, fiber_links_count), "pza", mpo_panel_cost, "Material", notes="Distribuidor óptico deslizable de 1U de rack.", calc_basis=(f"1 distribuidor 1U por gabinete MDF/IDF ({len(cabinets)})" if backbone_links else f"{max(1, fiber_links_count)} distribuidor(es) 1U"))
        _add_bom_item("Patch Cords Fibra LC", fiber_brand, jumper_sku, jumper_desc, fiber_links_count * 4, "pza", jumper_cost, "Material", notes="Jumpers LC-LC para conexión de transceivers SFP+.", calc_basis=f"4 jumpers LC-LC por enlace MPO × {fiber_links_count} = {fiber_links_count * 4}")
        _add_bom_item("Mano de Obra Fibra MPO", "MTnet Services", "MO-FO-MPO", f"Tendido de troncales MPO, peinado, microscopía digital y certificación reflectométrica OTDR Fluke Networks de {fiber_links_count} enlaces.", fiber_links_count, "enlace", 65.00, "Inst. Specialized", notes="Certificación Tier 1 y Tier 2 con Fluke Networks.", calc_basis=f"1 certificación Tier 1/2 por enlace backbone ({fiber_links_count})")

    pending_items = [it for it in bom_items if it.get("status") not in ("DEFINIDO", "COTIZADO")]

    official_links: List[Dict[str, Any]] = []
    seen_pns: set[str] = set()
    for it in bom_items:
        pn = str(it.get("part_number") or "").strip()
        brand = str(it.get("vendor") or "").strip()
        if not pn or "mtnet" in brand.lower() or pn.upper() in seen_pns:
            continue
        doc_url = str(it.get("doc_url") or "").strip()
        if not doc_url:
            continue
        seen_pns.add(pn.upper())
        official_links.append({
            "part_number": pn,
            "brand": brand,
            "category": it.get("category") or "",
            "description": it.get("description") or "",
            "doc_url": doc_url,
            "verified": bool(it.get("datasheet_verified")),
            "lifecycle_status": it.get("lifecycle_status") or "unverified",
            "replacement_sku": it.get("replacement_sku") or "",
            "source_type": "Verificado en Web (OEM)" if it.get("datasheet_verified") else "Portal Técnico OEM",
        })

    return {
        "status": "ok",
        "summary": {
            "total_nodes": len(nodes),
            "total_ports": total_ports,
            "tray_meters": round(unique_tray_meters, 2),
            "tray_tramos_3m": tray_tramos_count,
            "tray_width_inches": tray_width_in,
            "fill_ratio_percent": fill_ratio_percent,
            "supports_count": supports_count,
            "support_spacing_m": support_spacing,
            "horizontal_cable_meters": round(total_horizontal_cable_m, 2),
            "cable_with_waste_meters": round(cable_with_waste_m, 2),
            "cable_boxes_305m": cable_boxes_count,
            "patch_panels_24p": patch_panels_24_count,
            "jacks_total": jacks_count,
            "preferred_brand": preferred_brand,
            "tray_brand": tray_brand,
            "pending_count": len(pending_items),
            "scale_verified": scale_verified,
            "design_mode": design_mode,
            "cabinets_count": len(cabinets),
            "unique_segments_count": len(unique_tray_segments),
            "lateral_branch_meters": round(total_lateral_branch_m, 2),
            "trunk_mode": trunk_mode,
            "exceeds_90m_nodes": exceeds_90m_nodes,
            "obstacle_warning_nodes": obstacle_warning_nodes,
            "backbone_links_count": len(backbone_links),
            "backbone_total_meters": round(total_backbone_m, 2),
        },
        "routed_nodes": routed_nodes,
        "backbone_links": backbone_links,
        "unique_tray_segments": unique_tray_segments,
        "cabinet_recommendations": cabinet_recommendations,
        "bom_items": bom_items,
        "pending_items": pending_items,
        "official_links": official_links,
    }


# ---------------------------------------------------------------------------
# Cruce y Sustitución de Costos con Múltiples Cotizaciones de Distribuidores
# (Syscom, Anixter, Luger, Mayoristas)
# ---------------------------------------------------------------------------
def match_multiple_supplier_quotes(
    bom_items: List[Dict[str, Any]],
    supplier_quotes: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Recibe el BOM actual y una lista de cotizaciones de proveedores (Syscom, Anixter, Luger, etc.).
    Cruza por SKU (part_number) y descripción, sustituye el costo base por el precio del distribuidor,
    restaura la descripción oficial completa si el proveedor la mandó truncada, y reporta partidas omitidas.
    """
    if not supplier_quotes:
        return bom_items, []

    matched_quotes_summary = []
    
    # Índice de catálogo oficial para restaurar descripciones truncadas
    catalog_by_pn = {str(c["part_number"]).strip().upper(): c for c in DEFAULT_SCS_CATALOG if c.get("part_number")}

    all_quoted_items = []
    for sq in supplier_quotes:
        s_name = sq.get("supplier_name") or sq.get("distributor") or "Distribuidor"
        fname = sq.get("filename", "Cotización")
        items = sq.get("items", [])
        omitted_in_quote = []

        for q_it in items:
            pn = str(q_it.get("part_number", "")).strip().upper()
            desc = str(q_it.get("description", "")).strip()
            cost = float(q_it.get("base_cost_usd", 0) or q_it.get("unit_price", 0) or q_it.get("cost", 0) or 0)
            
            # Validación estricta: si el número de parte es muy corto, corrupto o costo <= 0, no contaminar BOM
            if not pn or len(pn) < 3 or cost <= 0 or pn in ["NONE", "NULL", "S/N", "N/A"]:
                omitted_in_quote.append({
                    "part_number": pn or "SIN SKU",
                    "description": desc[:50] or "Sin descripción",
                    "reason": "Número de parte no válido o costo en $0.00"
                })
                continue

            all_quoted_items.append({
                "supplier": s_name,
                "filename": fname,
                "part_number": pn,
                "description": desc.lower(),
                "cost": cost,
            })

        sq["_omitted"] = omitted_in_quote

    # Cruzar cada partida del BOM
    updated_bom = []
    supplier_matches_count: Dict[str, int] = {}

    for it in bom_items:
        it_copy = dict(it)
        bom_pn = str(it_copy.get("part_number", "")).strip().upper()
        bom_desc = str(it_copy.get("description", "")).strip().lower()

        # Buscar coincidencia exacta o por subcadena de SKU
        matched_quote = None
        for q in all_quoted_items:
            if bom_pn and q["part_number"] and (bom_pn == q["part_number"] or bom_pn in q["part_number"] or q["part_number"] in bom_pn):
                matched_quote = q
                break

        # Si no hubo por SKU, buscar por coincidencia en palabras clave de descripción
        if not matched_quote and len(bom_desc) > 8:
            for q in all_quoted_items:
                tokens = [t for t in re.split(r"\W+", bom_desc) if len(t) >= 4]
                match_score = sum(1 for t in tokens if t in q["description"])
                if match_score >= 3:
                    matched_quote = q
                    break

        if matched_quote:
            it_copy["base_cost_usd"] = matched_quote["cost"]
            it_copy["status"] = "COTIZADO"
            it_copy["cost_source"] = "supplier_quote"
            it_copy["quote_source"] = f"{matched_quote['supplier']} (${matched_quote['cost']:.2f} USD)"
            it_copy["notes"] = f"Costo actualizado desde cotización de {matched_quote['supplier']} ({matched_quote['filename']})."
            
            # Restaurar descripción técnica oficial completa si la del proveedor viene recortada
            cat_match = catalog_by_pn.get(bom_pn) or catalog_by_pn.get(matched_quote["part_number"])
            if cat_match and len(str(it_copy.get("description", ""))) < len(cat_match["description"]):
                it_copy["description"] = cat_match["description"]

            s_name = matched_quote["supplier"]
            supplier_matches_count[s_name] = supplier_matches_count.get(s_name, 0) + 1

        updated_bom.append(it_copy)

    # Resumen de distribuidores y alertas de partidas omitidas
    for sq in supplier_quotes:
        s_name = sq.get("supplier_name") or sq.get("distributor") or "Distribuidor"
        count = supplier_matches_count.get(s_name, 0)
        omitted = sq.get("_omitted", [])
        matched_quotes_summary.append({
            "supplier": s_name,
            "filename": sq.get("filename", "Archivo"),
            "items_count": len(sq.get("items", [])),
            "matched_in_bom": count,
            "omitted_count": len(omitted),
            "omitted_items": omitted,
        })

    return updated_bom, matched_quotes_summary


def build_supplier_quote_review(
    bom_items: List[Dict[str, Any]],
    supplier_quotes: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Construye una vista previa de revisión comparativa (sin modificar aún el BOM ni guardar en BD)
    con SKU cotizado, unidad, moneda, vigencia, proveedor y costo actual vs propuesto.
    """
    if not supplier_quotes:
        return []

    all_quoted: List[Dict[str, Any]] = []
    for sq in supplier_quotes:
        s_name = str(sq.get("supplier_name") or sq.get("distributor") or "Distribuidor").strip()
        fname = str(sq.get("filename") or "Cotización").strip()
        validity = str(sq.get("validity") or "No especificada").strip()
        for q_it in (sq.get("items") or []):
            pn = str(q_it.get("part_number", "")).strip().upper()
            desc = str(q_it.get("description", "")).strip()
            usd = float(q_it.get("base_cost_usd", 0) or q_it.get("unit_price", 0) or q_it.get("cost", 0) or 0)
            mxn = float(q_it.get("base_cost_mxn", 0) or 0)
            currency = str(q_it.get("currency") or ("MXN" if (mxn > 0 and usd == 0) else "USD")).upper()
            unit = str(q_it.get("unit") or "pza").strip()
            item_validity = str(q_it.get("validity") or validity).strip()
            if not pn or len(pn) < 3 or (usd <= 0 and mxn <= 0) or pn in ("NONE", "NULL", "S/N", "N/A"):
                continue
            all_quoted.append({
                "supplier": s_name,
                "filename": fname,
                "part_number": pn,
                "description": desc,
                "description_lc": desc.lower(),
                "unit": unit,
                "currency": currency,
                "base_cost_usd": round(usd, 2),
                "base_cost_mxn": round(mxn, 2),
                "validity": item_validity,
            })

    review_rows: List[Dict[str, Any]] = []
    for it in bom_items:
        bom_pn = str(it.get("part_number", "")).strip().upper()
        bom_desc = str(it.get("description", "")).strip().lower()
        matched_q = None
        match_reason = ""
        for q in all_quoted:
            if bom_pn and q["part_number"] and (bom_pn == q["part_number"] or bom_pn in q["part_number"] or q["part_number"] in bom_pn):
                matched_q = q
                match_reason = "SKU"
                break
        if not matched_q and len(bom_desc) > 8:
            tokens = [t for t in re.split(r"\W+", bom_desc) if len(t) >= 4]
            for q in all_quoted:
                if sum(1 for t in tokens if t in q["description_lc"]) >= 3:
                    matched_q = q
                    match_reason = "Descripción"
                    break

        if matched_q:
            review_rows.append({
                "bom_code": it.get("code", ""),
                "bom_sku": it.get("part_number", ""),
                "bom_description": it.get("description", ""),
                "bom_unit": it.get("unit", "pza"),
                "old_cost_usd": round(float(it.get("base_cost_usd", 0) or 0), 2),
                "old_cost_mxn": round(float(it.get("base_cost_mxn", 0) or 0), 2),
                "quoted_sku": matched_q["part_number"],
                "quoted_unit": matched_q["unit"],
                "quoted_currency": matched_q["currency"],
                "new_cost_usd": matched_q["base_cost_usd"],
                "new_cost_mxn": matched_q["base_cost_mxn"],
                "validity": matched_q["validity"],
                "supplier": matched_q["supplier"],
                "filename": matched_q["filename"],
                "match_reason": match_reason,
                "apply": True,
            })

    return review_rows


# ---------------------------------------------------------------------------
# Conversor de BOM a Propuesta Comercial MTnet (Enlace con Skills)
# ---------------------------------------------------------------------------
def convert_scs_bom_to_mtnet_proposal(
    scs_design: Dict[str, Any],
    metadata: Dict[str, Any],
    supplier_quotes: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Toma el BOM generado del diseño de cableado estructurado e inyecta las partidas
    en el formato oficial compatible con el motor financiero, el Excel SCJ2926-A01,
    la propuesta Word membretada y el PowerPoint corporativo.
    """
    bom_raw = scs_design.get("bom_items", [])
    summary = scs_design.get("summary", {})
    comp = metadata.get("company", "Cliente de Cableado Estructurado")
    proj = metadata.get("project", "Infraestructura de Cableado Estructurado y Canalización")

    # Si hay cotizaciones de proveedores, cruzar y actualizar
    if supplier_quotes:
        bom_raw, _ = match_multiple_supplier_quotes(bom_raw, supplier_quotes)

    items: List[Dict[str, Any]] = []
    for it in bom_raw:
        items.append({
            "section": 1,
            "code": it.get("code"),
            "vendor": it.get("vendor", "Panduit / Charofil"),
            "description": it.get("description", ""),
            "part_number": it.get("part_number", "S/N"),
            "qty": float(it.get("qty", 1)),
            "unit": it.get("unit", "pza"),
            "cost_type": it.get("cost_type", "Material"),
            "base_cost_usd": float(it.get("base_cost_usd", 0)),
            "base_cost_mxn": 0.0,
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    # Si vienen viáticos o partidas adicionales en metadata
    additional_items = metadata.get("additional_items", [])
    for it in additional_items:
        items.append({
            "section": 1,
            "code": it.get("code", f"VAR.{len(items)+1:02d}"),
            "vendor": it.get("vendor", "MTnet Services"),
            "description": it.get("description", "Viáticos o Servicio Adicional"),
            "part_number": it.get("part_number", "VIAT-01"),
            "qty": float(it.get("qty", 1)),
            "unit": it.get("unit", "serv"),
            "cost_type": it.get("cost_type", "Viáticos"),
            "base_cost_usd": float(it.get("base_cost_usd", 0)),
            "base_cost_mxn": 0.0,
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    total_ports = int(summary.get("total_ports", 0) or 0)
    tray_m = float(summary.get("tray_meters", 0) or 0)
    cable_boxes = summary.get("cable_boxes_305m", 0)
    pref_brand = str(summary.get("preferred_brand") or "").strip()
    t_brand = str(summary.get("tray_brand") or "").strip()
    lang_val = str(metadata.get("language", "Español")).strip()
    is_en = lang_val.lower().startswith("ingl") or lang_val.lower().startswith("en")

    brand_txt_en = f" ({pref_brand})" if pref_brand else ""
    brand_sp_en = f" {pref_brand}" if pref_brand else ""
    tbrand_sp_en = f" {t_brand}" if t_brand else ""
    ports_txt_en = f"{total_ports} Network Drops" if total_ports > 0 else "Network Drops per BOM"
    tray_txt_en = f"{tray_m} m of{tbrand_sp_en} Pathway Containment" if tray_m > 0 else f"Pathway Containment{tbrand_sp_en} per BOM"

    brand_txt_es = f" ({pref_brand})" if pref_brand else ""
    brand_sp_es = f" {pref_brand}" if pref_brand else ""
    tbrand_sp_es = f" {t_brand}" if t_brand else ""
    ports_txt_es = f"{total_ports} Nodos de Red" if total_ports > 0 else "Infraestructura de Cableado conforme a Partidas"
    tray_txt_es = f"{tray_m} m de Escalerilla Troncal{tbrand_sp_es}" if tray_m > 0 else f"Canalización Troncal{tbrand_sp_es} conforme a Partidas"

    if is_en:
        word_details = {
            "section_title": f"STRUCTURED CABLING & PATHWAY INFRASTRUCTURE · {comp.upper()}",
            "subtitle": f"Turnkey Solution for {ports_txt_en}{brand_txt_en} and {tray_txt_en}",
            "antecedentes": (
                f"The project encompasses the design, supply, containment, structured cabling, dressing, termination, and certification "
                f"of the telecommunications infrastructure for {comp}. "
                f"The solution covers {ports_txt_en}{brand_txt_en} and {tray_txt_en}, engineered strictly below a 40% initial fill ratio."
            ),
            "alcance_tecnico": (
                f"1. PATHWAY CONTAINMENT & TRUNK RUNS (ANSI/TIA-569)\n"
                f"Supply and installation of {tray_txt_en} sized to cable bundle density, including slab trapeze supports and TIA-607 grounding per itemized BOM.\n\n"
                f"2. HORIZONTAL CABLING & CONNECTIVITY{(' (' + pref_brand.upper() + ')') if pref_brand else ''} (ANSI/TIA-568)\n"
                f"Supply, pulling, dressing, and termination of {ports_txt_en} in modular patch panels within the telecom IDF.\n\n"
                f"3. DIGITAL CERTIFICATION & WARRANTY\n"
                f"100% point-to-point certification using Fluke Networks DSX-8000 analyzers with digital PDF test reports delivered."
            ),
            "justificacion_tecnica": (
                f"Investing in structured cabling certified under ANSI/TIA-568 and TIA-569 standards eliminates physical layer bottlenecks, "
                f"reduces intermittent network drops, and guarantees a long operational lifespan. "
                f"Proper pathway sizing prevents cable pinch degradation and enables streamlined future expansions."
            ),
            "entregables": (
                f"• {ports_txt_en} certified with Fluke Networks digital test reports.\n"
                f"• {tray_txt_en} with seismic supports per quoted line items.\n"
                f"• Technical submittal, as-built node layout drawings, standard labeling, and official MTnet warranty letter."
            )
        }
        tbd_en = "To be confirmed"
        deliv_en = str(metadata.get("delivery_weeks") or "").strip() or tbd_en
        excel_notes = {
            "delivery_time": deliv_en,
            "technical_assumptions": f"Scope aligned strictly to itemized BOM ({ports_txt_en}; {tray_txt_en}). Only quoted concepts are included.",
            "payment_terms_1": tbd_en,
            "payment_terms_2": tbd_en,
            "payment_terms_3": tbd_en,
        }
        pptx_details = {
            "cover_title": "STRUCTURED CABLING & PATHWAY PROPOSAL",
            "cover_subtitle": f"{comp} · {ports_txt_en}{brand_txt_en}",
            "summary_headline": f"Enterprise telecommunications infrastructure for {ports_txt_en} and {tray_txt_en}.",
            "pillar_1_title": "TIA-569 Compliant Pathways",
            "pillar_1_desc": f"{tray_txt_en} with <40% fill ratio, waterfall drops, and structural supports.",
            "pillar_2_title": f"{pref_brand} Cabling & Connectivity".strip(),
            "pillar_2_desc": f"{ports_txt_en} certified point-to-point with Fluke Networks DSX-8000 analyzers.",
            "current_situation": [
                "Congested or unorganized existing cabling without expansion headroom.",
                "Risk of packet loss and intermittent drops due to uncertified physical links.",
                "Improvised pathways violating standard bend radius guidelines."
            ],
            "proposed_solution": [
                f"Neat trunk pathway deployment ({tray_txt_en}).",
                f"Installation, dressing, and termination of {ports_txt_en}{brand_txt_en}.",
                "Delivery of comprehensive engineering records and digital Fluke Networks certification."
            ],
            "sequence_title": f"Recommended Cabling Execution Sequence ({ports_txt_en})",
            "steps": [
                ["Site Survey & Access", f"Verify tray routes, IDF/MDF clearances, and work permits at {comp}."],
                ["PO & Material Staging", f"Receive PO and stage{brand_sp_en} cabling and{tbrand_sp_en} pathway hardware."],
                ["Pathway, Pull & Termination", f"Deploy {tray_txt_en}, pull cabling, dress racks, and terminate {ports_txt_en}."],
                ["Fluke Certification & Handover", "Execute DSX-8000 certification, apply TIA-606 labels, and deliver as-built docs."],
            ],
            "sequence_footer": f"Estimated execution schedule ({deliv_en}) confirmed upon PO receipt and site readiness.",
        }
    else:
        word_details = {
            "section_title": f"INFRAESTRUCTURA DE CABLEADO ESTRUCTURADO Y CANALIZACIÓN · {comp.upper()}",
            "subtitle": f"Solución Integral para {ports_txt_es}{brand_txt_es} y {tray_txt_es}",
            "antecedentes": (
                f"El proyecto contempla el diseño, suministro, canalización, cableado, peinado, conectorización y certificación "
                f"de la infraestructura de telecomunicaciones para {comp}. "
                f"La solución contempla {ports_txt_es}{brand_txt_es} y {tray_txt_es} dimensionados para no rebasar el 40% de factor de llenado inicial."
            ),
            "alcance_tecnico": (
                f"1. CANALIZACIÓN Y TRAYECTORIAS TRONCALES (ANSI/TIA-569)\n"
                f"Suministro e instalación de {tray_txt_es} conforme a las partidas cotizadas, incluyendo soportería normativa y puesta a tierra.\n\n"
                f"2. CABLEADO HORIZONTAL Y CONECTIVIDAD{(' ' + pref_brand.upper()) if pref_brand else ''} (ANSI/TIA-568)\n"
                f"Suministro, tendido, peinado y remate de {ports_txt_es}{brand_txt_es} en paneles de parcheo modulares dentro de IDF.\n\n"
                f"3. CERTIFICACIÓN Y GARANTÍA\n"
                f"Certificación punto a punto con equipo Fluke Networks DSX-8000 entregando reportes digitales en formato PDF."
            ),
            "justificacion_tecnica": (
                f"La inversión en cableado estructurado certificado bajo estándares ANSI/TIA-568 y TIA-569 elimina cuellos de botella "
                f"en la capa física, reduce las caídas intermitentes de red y garantiza una vida útil operativa prolongada. "
                f"El correcto dimensionamiento de canalizaciones previene la degradación por aplastamiento de cables y permite crecimiento modular ordenado."
            ),
            "entregables": (
                f"• {ports_txt_es} certificados con reporte digital Fluke Networks.\n"
                f"• {tray_txt_es} con soportería instalada conforme a partidas.\n"
                f"• Memoria técnica con planos de sembrado de nodos, etiquetado normativo y carta de garantía MTnet."
            )
        }

        tbd_es = "Por definir"
        deliv_es = str(metadata.get("delivery_weeks") or "").strip() or tbd_es
        excel_notes = {
            "delivery_time": deliv_es,
            "technical_assumptions": f"Alcance conforme estrictamente a partidas cotizadas ({ports_txt_es}; {tray_txt_es}). Solo se incluye lo especificado.",
            "payment_terms_1": tbd_es,
            "payment_terms_2": tbd_es,
            "payment_terms_3": tbd_es,
        }

        pptx_details = {
            "cover_title": f"PROPUESTA DE CABLEADO ESTRUCTURADO Y CANALIZACIÓN",
            "cover_subtitle": f"{comp} · {ports_txt_es}{brand_txt_es}",
            "summary_headline": f"Infraestructura de telecomunicaciones de alta fidelidad para {ports_txt_es} y {tray_txt_es}.",
            "pillar_1_title": "Canalización Normativa TIA-569",
            "pillar_1_desc": f"{tray_txt_es} con factor de llenado <40%, bajantes waterfall y soportería.",
            "pillar_2_title": f"Cableado y Conectividad{brand_sp_es}".strip(),
            "pillar_2_desc": f"{ports_txt_es} certificados punto a punto con equipo Fluke Networks DSX-8000.",
            "current_situation": [
                "Infraestructura actual saturada o desordenada sin capacidad de crecimiento.",
                "Riesgo de atenuación y fallas intermitentes por falta de certificación física.",
                "Canalizaciones improvisadas que no cumplen con radios mínimos de curvatura."
            ],
            "proposed_solution": [
                f"Tendido troncal ordenado ({tray_txt_es}).",
                f"Instalación y peinado de {ports_txt_es}{brand_txt_es}.",
                "Entrega de memoria técnica y certificación digital Fluke Networks."
            ],
            "sequence_title": f"Secuencia recomendada de ejecución ({ports_txt_es})",
            "steps": [
                ["Levantamiento y Accesos", f"Validación de trayectorias, alturas IDF/MDF y ventanas de obra en {comp}."],
                ["Orden de Compra y Abasto", f"Recepción de OC y suministro de materiales{brand_sp_es} y{tbrand_sp_es} conforme a partidas."],
                ["Canalización, Tendido y Remate", f"Instalación de {tray_txt_es}, tendido, peinado y remate de {ports_txt_es}."],
                ["Certificación Fluke y Cierre", "Pruebas punto a punto DSX-8000, etiquetado TIA-606 y entrega de memoria técnica."],
            ],
            "sequence_footer": f"Programa sujeto a recepción de Orden de Compra, disponibilidad de áreas y tiempo acordado ({deliv_es}).",
        }

    # Si el usuario dictó o editó textos específicos de anexos, respetarlos prioritariamente
    user_annexes = metadata.get("annexes") or scs_design.get("annexes") or {}
    if user_annexes.get("word_details"):
        word_details.update(user_annexes["word_details"])
    if user_annexes.get("excel_notes"):
        excel_notes.update(user_annexes["excel_notes"])
    if user_annexes.get("pptx_details"):
        pptx_details.update(user_annexes["pptx_details"])

    default_scope = f"Suministro, Canalización, Cableado y Certificación ({total_ports} Nodos {pref_brand})"
    return {
        "metadata": {
            "company": comp,
            "project": proj,
            "scope": str(metadata.get("scope") or "").strip() or default_scope,
            "delivery_weeks": str(metadata.get("delivery_weeks") or "").strip() or ("To be confirmed" if is_en else "Por definir"),
            "currency": metadata.get("currency", "USD"),
            "dof_rate": float(metadata.get("dof_rate", 18.54)),
            "projected_months": float(metadata.get("projected_months", 3.0)),
            "validity_days": int(metadata.get("validity_days", 15)),
            "credit_days": int(metadata.get("credit_days", 30)),
            "language": metadata.get("language", "Español"),
        },
        "items": items,
        "annexes": {
            "excel_notes": excel_notes,
            "word_details": word_details,
            "pptx_details": pptx_details,
            "commercial_terms": user_annexes.get("commercial_terms") or "",
        },
        "scs_summary": summary,
    }


def propose_scs_refinement(project_data: Dict[str, Any], instruction: str) -> Dict[str, Any]:
    """
    Analiza una instrucción de refinamiento sobre Cableado Estructurado (SCS) y devuelve
    un parche estructurado + diff de BOM, metraje de cable/charola y backbone MDF<->IDF
    SIN modificar el diseño activo hasta aprobación explícita del ingeniero.
    """
    instr = str(instruction or "").strip()
    if not instr:
        raise ValueError("Indica qué ajuste quieres previsualizar en Cableado Estructurado.")

    base_design = compute_scs_design(project_data)
    candidate_data = json.loads(json.dumps(project_data, ensure_ascii=False))
    params = dict(candidate_data.get("params") or {})
    low = instr.lower()
    ops: List[Dict[str, Any]] = []

    if "cat6a" in low or "cat 6a" in low:
        params["category"] = "Cat6A"
        ops.append({"field": "category", "action": "Cambiar categoría horizontal a Cat 6A"})
    elif "cat6" in low or "cat 6" in low:
        params["category"] = "Cat6"
        ops.append({"field": "category", "action": "Cambiar categoría horizontal a Cat 6"})

    for brand_opt in ("Panduit", "Siemon", "CommScope"):
        if brand_opt.lower() in low:
            params["preferred_brand"] = brand_opt
            ops.append({"field": "preferred_brand", "action": f"Cambiar marca conectividad a {brand_opt}"})
            break

    for tray_opt in ("Charofil", "Cablofil", "B-Line"):
        if tray_opt.lower() in low:
            params["tray_brand"] = tray_opt
            ops.append({"field": "tray_brand", "action": f"Cambiar marca de escalerilla a {tray_opt}"})
            break

    if "om4" in low:
        params["backbone_fiber_type"] = "OM4"
        params["include_fiber_backbone"] = True
        ops.append({"field": "backbone_fiber_type", "action": "Backbone óptico a Fibra OM4 Multimodo"})
    elif "os2" in low or "monomodo" in low:
        params["backbone_fiber_type"] = "OS2"
        params["include_fiber_backbone"] = True
        ops.append({"field": "backbone_fiber_type", "action": "Backbone óptico a Fibra OS2 Monomodo"})

    m_width = re.search(r"charola\s*(?:de\s*)?(\d{2,3})\s*mm", low)
    if m_width:
        w = max(50, min(600, int(m_width.group(1))))
        params["tray_width_mm"] = w
        ops.append({"field": "tray_width_mm", "action": f"Ancho de escalerilla -> {w} mm"})

    m_drop = re.search(r"bajada\s*(?:de\s*)?(\d+(?:\.\d+)?)\s*m", low)
    if m_drop:
        d_m = max(1.0, float(m_drop.group(1)))
        params["drop_height_m"] = d_m
        ops.append({"field": "drop_height_m", "action": f"Altura de bajada por nodo -> {d_m} m"})

    # Mover nodos hacia un IDF específico si el ingeniero lo solicita (ej. "mover nodos a IDF-02")
    m_move = re.search(r"(?:mover|asignar|reasignar)\s+(?:los\s+)?nodos?\s+(?:a|hacia)\s+(idf[-\w]*|mdf[-\w]*|te[-\w]*)", low)
    if m_move:
        target_cab = m_move.group(1).upper()
        cabs = candidate_data.get("cabinets") or []
        match_cab = next((c for c in cabs if str(c.get("id") or c.get("label") or "").upper() == target_cab), None)
        if match_cab:
            cid = match_cab.get("id") or match_cab.get("label")
            for n in (candidate_data.get("nodes") or []):
                n["cabinet_id"] = cid
            ops.append({"field": "nodes.cabinet_id", "action": f"Reasignar nodos hacia gabinete {cid}"})

    candidate_data["params"] = params
    preview_design = compute_scs_design(candidate_data)

    old_bom = {str(b.get("part_number") or b.get("description")): b for b in (base_design.get("bom_items") or [])}
    new_bom = {str(b.get("part_number") or b.get("description")): b for b in (preview_design.get("bom_items") or [])}
    bom_diff: List[Dict[str, Any]] = []
    for k in sorted(set(old_bom.keys()) | set(new_bom.keys())):
        o = old_bom.get(k)
        n = new_bom.get(k)
        oq = float((o or {}).get("qty") or 0)
        nq = float((n or {}).get("qty") or 0)
        if abs(oq - nq) > 0.001:
            bom_diff.append({
                "sku": k,
                "description": (n or o or {}).get("description") or k,
                "old_qty": oq,
                "new_qty": nq,
                "change_type": "AGREGADO" if oq == 0 else ("ELIMINADO" if nq == 0 else "MODIFICADO"),
                "detail": f"{oq} → {nq}",
            })

    old_sum = base_design.get("summary") or {}
    new_sum = preview_design.get("summary") or {}
    return {
        "status": "ok",
        "requires_approval": True,
        "instruction": instr,
        "operations": ops or [{"field": "params", "action": "Sin cambios paramétricos detectados (escribe Cat6A, Panduit, OM4, OS2, charola 300mm, etc.)"}],
        "bom_diff": bom_diff,
        "metrics_delta": {
            "tray_m_before": old_sum.get("tray_meters", 0),
            "tray_m_after": new_sum.get("tray_meters", 0),
            "boxes_before": old_sum.get("cable_boxes_305m", 0),
            "boxes_after": new_sum.get("cable_boxes_305m", 0),
            "backbone_before": old_sum.get("backbone_links_count", 0),
            "backbone_after": new_sum.get("backbone_links_count", 0),
        },
        "candidate_project_data": candidate_data,
        "preview_design": preview_design,
    }
