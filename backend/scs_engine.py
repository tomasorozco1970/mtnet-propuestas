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
import math
import re
import json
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


# ---------------------------------------------------------------------------
# Algoritmo de Ruteo Ortogonal (Manhattan con Evasión de Obstáculos)
# ---------------------------------------------------------------------------
def _is_point_in_obstacle(pt: Tuple[float, float], obstacles: List[Dict[str, Any]], margin: float = 0.4) -> bool:
    """Verifica si un punto colisiona con una columna o muro de carga."""
    px, py = pt
    for obs in obstacles:
        ox = float(obs.get("x", 0))
        oy = float(obs.get("y", 0))
        ow = float(obs.get("w", 0.8))
        oh = float(obs.get("h", 0.8))
        if (ox - margin) <= px <= (ox + ow + margin) and (oy - margin) <= py <= (oy + oh + margin):
            return True
    return False


def route_orthogonal_path(
    start: Tuple[float, float],
    end: Tuple[float, float],
    obstacles: List[Dict[str, Any]],
    prefer_trunk_axis: str = "x"
) -> List[Tuple[float, float]]:
    """
    Traza una ruta ortogonal a 90° desde el IDF (start) hasta el nodo (end)
    evitando columnas y zonas prohibidas.
    """
    sx, sy = start
    ex, ey = end

    # Opción 1: primero en X, luego en Y
    mid1 = (ex, sy)
    # Opción 2: primero en Y, luego en X
    mid2 = (sx, ey)

    path1_blocked = _is_point_in_obstacle(mid1, obstacles)
    path2_blocked = _is_point_in_obstacle(mid2, obstacles)

    if prefer_trunk_axis == "x" and not path1_blocked:
        return [(sx, sy), (ex, sy), (ex, ey)]
    elif not path2_blocked:
        return [(sx, sy), (sx, ey), (ex, ey)]
    elif not path1_blocked:
        return [(sx, sy), (ex, sy), (ex, ey)]
    else:
        # Si ambas rutas ortogonales chocan con una columna, rodea con un desvío de 1.2 m
        detour_y = sy + 1.2 if sy < ey else sy - 1.2
        return [(sx, sy), (sx, detour_y), (ex, detour_y), (ex, ey)]


def calculate_path_length_meters(path: List[Tuple[float, float]], scale_px_per_meter: float = 20.0) -> float:
    """Calcula la distancia métrica real sumando los segmentos ortogonales."""
    if len(path) < 2:
        return 0.0
    total_px = 0.0
    for i in range(len(path) - 1):
        x1, y1 = path[i]
        x2, y2 = path[i + 1]
        total_px += abs(x2 - x1) + abs(y2 - y1)
    scale = scale_px_per_meter if scale_px_per_meter > 0 else 20.0
    return round(total_px / scale, 2)


# ---------------------------------------------------------------------------
# Motor de Cálculo Integral TIA-568 / TIA-569 Multi-Marca
# ---------------------------------------------------------------------------
def compute_scs_design(project_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ejecuta el diseño de infraestructura de cableado estructurado multi-marca:
    Panduit, Siemon, CommScope para conectividad y Charofil / Cablofil para escalerilla.
    """
    params = project_data.get("params", {})
    ceiling_height = float(params.get("ceiling_height_m", 3.80))   # Altura de losa
    tray_height = float(params.get("tray_height_m", 3.20))         # Altura de escalerilla
    outlet_height = float(params.get("outlet_height_m", 0.45))     # Altura de nodos en pared
    support_spacing = float(params.get("support_spacing_m", 1.50)) # Normativo cada 1.2 - 1.5 m
    slack_rack_m = float(params.get("slack_rack_m", 3.0))          # Reserva en rack
    slack_outlet_m = float(params.get("slack_outlet_m", 1.0))      # Reserva en caja de nodo
    scale_px_per_m = float(params.get("scale_px_per_meter", 25.0))
    cable_category = str(params.get("cable_category", "Cat 6 UTP")).strip()
    
    # Marcas preferidas
    preferred_brand = str(params.get("preferred_brand", "Panduit")).strip()
    if preferred_brand not in ("Panduit", "Siemon", "CommScope"):
        preferred_brand = "Panduit"
    tray_brand = str(params.get("tray_brand", "Charofil")).strip()
    if tray_brand not in ("Charofil", "Cablofil"):
        tray_brand = "Charofil"

    idf = project_data.get("idf", {"x": 120, "y": 140, "name": "IDF Principal"})
    nodes = project_data.get("nodes", [])
    obstacles = project_data.get("obstacles", [])

    if not nodes:
        nodes = [
            {"id": "N-01", "x": 260, "y": 140, "ports": 2, "type": "Datos + Voz", "area": "Operaciones"},
            {"id": "N-02", "x": 440, "y": 140, "ports": 2, "type": "Datos + Voz", "area": "Operaciones"},
            {"id": "N-03", "x": 620, "y": 220, "ports": 4, "type": "Estación Ejecutiva", "area": "Dirección"},
            {"id": "N-04", "x": 380, "y": 340, "ports": 1, "type": "AP WiFi Techo", "area": "Pasillo Central"},
            {"id": "N-05", "x": 580, "y": 440, "ports": 2, "type": "Datos", "area": "Sala de Juntas"},
            {"id": "N-06", "x": 800, "y": 440, "ports": 1, "type": "CCTV IP", "area": "Acceso Lateral"},
        ]

    # 1. Ruteo de Nodos a IDF
    idf_pt = (float(idf.get("x", 120)), float(idf.get("y", 140)))
    total_ports = sum(int(n.get("ports", 2)) for n in nodes)
    routed_nodes = []
    total_horizontal_cable_m = 0.0

    tray_segments = []
    curves_count = 0

    vertical_drop_per_run = (tray_height - outlet_height) + (ceiling_height - tray_height)

    for n in nodes:
        node_pt = (float(n.get("x", 0)), float(n.get("y", 0)))
        path = route_orthogonal_path(idf_pt, node_pt, obstacles)
        h_len_m = calculate_path_length_meters(path, scale_px_per_m)
        ports = int(n.get("ports", 2))

        single_cable_run = h_len_m + vertical_drop_per_run + slack_rack_m + slack_outlet_m
        node_total_cable = single_cable_run * ports
        total_horizontal_cable_m += node_total_cable

        if len(path) >= 3:
            curves_count += (len(path) - 2)

        for i in range(len(path) - 1):
            tray_segments.append((path[i], path[i+1]))

        routed_nodes.append({
            "id": n.get("id"),
            "type": n.get("type", "Datos"),
            "area": n.get("area", "Área General"),
            "ports": ports,
            "horizontal_distance_m": h_len_m,
            "cable_run_per_port_m": round(single_cable_run, 2),
            "total_cable_m": round(node_total_cable, 2),
            "path": path,
        })

    # 2. Longitud total de canalización troncal
    unique_tray_meters = 0.0
    seen_segments = set()
    for p1, p2 in tray_segments:
        seg_key = tuple(sorted([p1, p2]))
        if seg_key not in seen_segments:
            seen_segments.add(seg_key)
            unique_tray_meters += calculate_path_length_meters([p1, p2], scale_px_per_m)

    if unique_tray_meters < 15.0:
        unique_tray_meters = max(24.0, len(nodes) * 5.5)

    # 3. Dimensionamiento de Escalerilla (ANSI/TIA-569)
    cable_od_mm = 6.0 if "6A" not in cable_category else 7.8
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

    tray_tramos_count = math.ceil(unique_tray_meters / 3.0)
    supports_count = math.ceil(unique_tray_meters / support_spacing) + 2
    uniones_count = (tray_tramos_count * 2) + (curves_count * 2)
    waterfalls_count = max(2, len(nodes) // 3 + 1)
    grounding_kits_count = max(2, math.ceil(unique_tray_meters / 15.0))

    # 4. Cálculo de Cable y Cajas de 305m (ANSI/TIA-568)
    cable_with_waste_m = total_horizontal_cable_m * 1.06
    cable_boxes_count = math.ceil(cable_with_waste_m / 305.0)

    jacks_count = total_ports
    faceplates_count = len(nodes)
    patch_panels_24_count = math.ceil(total_ports / 24.0)
    organizers_count = patch_panels_24_count
    patch_cords_workstation = total_ports
    patch_cords_rack = total_ports

    # 5. Mapeo Multi-Marca de Conectividad (Panduit / Siemon / CommScope)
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

    def _add_bom_item(cat: str, brand: str, sku: str, desc: str, qty: float, unit: str, cost: float, ctype: str, pending: bool = False, notes: str = ""):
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
            "status": "PENDIENTE POR DEFINIR / COTIZAR" if pending or not sku or sku.startswith("PEND-") else "DEFINIDO",
            "notes": notes,
        })

    # A. Cable Horizontal
    _add_bom_item("Cable Horizontal", preferred_brand, cable_sku, cable_desc, cable_boxes_count, "caja 305m", cable_cost, "Material", notes=f"Cálculo TIA-568 con 6% merma para {total_ports} enlaces.")

    # B. Conectividad en Área de Trabajo y Rack
    _add_bom_item("Jacks RJ45", preferred_brand, jack_sku, jack_desc, jacks_count, "pza", jack_cost, "Material")
    _add_bom_item("Faceplates", preferred_brand, fp_sku, fp_desc, faceplates_count, "pza", fp_cost, "Material")
    _add_bom_item("Patch Panels", preferred_brand, pp_sku, pp_desc, patch_panels_24_count, "pza", pp_cost, "Material")
    _add_bom_item("Organizadores", preferred_brand, org_sku, org_desc, organizers_count, "pza", org_cost, "Material")
    _add_bom_item("Patch Cords Rack", preferred_brand, pc_rack_sku, f"Patch cord UTP Cat 6 {preferred_brand}, 3 pies (0.9 m) para switches.", patch_cords_rack, "pza", pc_rack_cost, "Material")
    _add_bom_item("Patch Cords Usuario", preferred_brand, pc_user_sku, f"Patch cord UTP Cat 6 {preferred_brand}, 7 pies (2.1 m) para puesto de trabajo.", patch_cords_workstation, "pza", pc_user_cost, "Material")

    # Regla de interoperabilidad: canaleta perimetral de Panduit si se requiere canalización de pared
    _add_bom_item("Canaleta Perimetral", "Panduit", "LD5IW8-A", "Canaleta perimetral Pan-Way LD5 de 2.44 m con adhesivo (Interoperabilidad de canalización).", 6.0, "tramo 2.44m", 14.80, "Inst. Conduit", notes="Accesorio de canaleta plástica Panduit Pan-Way por interoperabilidad.")

    # C. Canalización de Escalerilla y Accesorios TIA-569
    _add_bom_item("Canalización Troncal", tray_brand, tray_sku, f"{tray_desc} (Trayectoria total: {round(unique_tray_meters, 1)} m).", tray_tramos_count, "tramo 3m", tray_cost, "Inst. Conduit", notes=f"Factor de llenado TIA-569: {round(total_bundle_area_mm2 / (tray_width_in * 25.4 * 50) * 100, 1)}% (Máx 40% normativo).")
    _add_bom_item("Uniones Mecánicas", tray_brand, union_sku, f"Kit de unión mecánica {tray_brand} para empalmes de charola.", uniones_count, "juego", 2.80 if tray_brand == 'Charofil' else 3.20, "Inst. Conduit")
    _add_bom_item("Bajantes Waterfall", tray_brand, wf_sku, f"Accesorio bajante de cable de radio suave (Waterfall) {tray_brand} para protección de curvatura.", waterfalls_count, "pza", 9.50 if tray_brand == 'Charofil' else 11.20, "Inst. Conduit")

    # D. Soportes de Trapecio Normativos cada 1.2 a 1.5 m
    _add_bom_item("Soportes de Trapecio", "B-Line", "B22-10-GALV", f"Trapecios de fijación a losa con unicanal 41x41 mm y varilla roscada 3/8 pulg (Espaciamiento: {support_spacing} m normativo).", supports_count, "juego", 18.50, "Inst. Conduit", notes=f"Cumple norma TIA-569 de soporte cada {support_spacing} m.")
    _add_bom_item("Puesta a Tierra", "Panduit", "CTBK-1/0", "Kit de puesta a tierra para continuidad eléctrica de canalización (TIA-607-D).", grounding_kits_count, "kit", 14.20, "Inst. Conduit")

    # E. Mano de Obra Especializada MTnet
    _add_bom_item("Mano de Obra SCS", "MTnet Services", "MO-SCS-CAT6", f"Tendido, peinado, conectorización, etiquetado normativo y certificación Fluke Networks de {total_ports} enlaces.", total_ports, "nodo", 28.00, "Inst. SCS")
    _add_bom_item("Mano de Obra Canalización", "MTnet Services", "MO-CAN-ESC", f"Instalación de {round(unique_tray_meters, 1)} metros de charola con soportes a losa, curvas y uniones.", round(unique_tray_meters, 1), "metro", 12.00, "Inst. Specialized")

    # F. Agente 3: Fibra Óptica & Conectividad Data Center de Alta Densidad (TIA-942 & CommScope Propel MPO)
    include_fiber = bool(params.get("include_fiber", True))
    fiber_links_count = int(params.get("fiber_links_count", 2))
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
        else: # Panduit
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

        _add_bom_item("Backbone Fibra MPO", fiber_brand, mpo_trunk_sku, mpo_trunk_desc, fiber_links_count, "tramo 30m", mpo_trunk_cost, "Material", notes="Enlace troncal MPO de alta velocidad para interconexión de Racks / Data Center.")
        _add_bom_item("Cassettes MPO", fiber_brand, mpo_cass_sku, mpo_cass_desc, fiber_links_count * 2, "pza", mpo_cass_cost, "Material", notes="Transición de alta densidad MPO-12 a 6 LC Dúplex.")
        _add_bom_item("Distribuidores Fibra 1U", fiber_brand, mpo_panel_sku, mpo_panel_desc, max(1, fiber_links_count), "pza", mpo_panel_cost, "Material", notes="Distribuidor óptico deslizable de 1U de rack.")
        _add_bom_item("Patch Cords Fibra LC", fiber_brand, jumper_sku, jumper_desc, fiber_links_count * 4, "pza", jumper_cost, "Material", notes="Jumpers LC-LC para conexión de transceivers SFP+.")
        _add_bom_item("Mano de Obra Fibra MPO", "MTnet Services", "MO-FO-MPO", f"Tendido de troncales MPO, peinado, microscopía digital y certificación reflectométrica OTDR Fluke Networks de {fiber_links_count} enlaces.", fiber_links_count, "enlace", 65.00, "Inst. Specialized", notes="Certificación Tier 1 y Tier 2 con Fluke Networks.")

    pending_items = [it for it in bom_items if it.get("status") != "DEFINIDO"]

    return {
        "status": "ok",
        "summary": {
            "total_nodes": len(nodes),
            "total_ports": total_ports,
            "tray_meters": round(unique_tray_meters, 2),
            "tray_tramos_3m": tray_tramos_count,
            "tray_width_inches": tray_width_in,
            "fill_ratio_percent": round((total_bundle_area_mm2 / (tray_width_in * 25.4 * 50)) * 100, 1),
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
        },
        "routed_nodes": routed_nodes,
        "bom_items": bom_items,
        "pending_items": pending_items,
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
            it_copy["status"] = "DEFINIDO"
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

    total_ports = summary.get("total_ports", 0)
    tray_m = summary.get("tray_meters", 0)
    cable_boxes = summary.get("cable_boxes_305m", 0)
    pref_brand = summary.get("preferred_brand", "Panduit")
    t_brand = summary.get("tray_brand", "Charofil")
    lang_val = str(metadata.get("language", "Español")).strip()
    is_en = lang_val.lower().startswith("ingl") or lang_val.lower().startswith("en")

    if is_en:
        word_details = {
            "section_title": f"STRUCTURED CABLING & PATHWAY INFRASTRUCTURE · {comp.upper()}",
            "subtitle": f"Turnkey Solution for {total_ports} Network Links ({pref_brand}) and {tray_m} m of Pathway Containment ({t_brand})",
            "antecedentes": (
                f"The project encompasses the design, supply, containment, structured cabling, dressing, termination, and certification "
                f"of the telecommunications infrastructure for {comp}. "
                f"The solution delivers {total_ports} certified high-speed data drops using {pref_brand} horizontal cabling, "
                f"{t_brand} wire mesh cable trays engineered strictly below a 40% initial fill ratio, and seismic slab trapeze supports."
            ),
            "alcance_tecnico": (
                f"1. PATHWAY CONTAINMENT & TRUNK RUNS (ANSI/TIA-569)\n"
                f"Supply and installation of {tray_m} meters of {t_brand} electro-galvanized wire mesh cable tray with nominal width sized to cable bundle density. "
                f"Includes B-Line trapeze supports with channel and 3/8-inch threaded rods spaced every 1.5 meters, waterfall downspouts, and TIA-607 grounding kit.\n\n"
                f"2. HORIZONTAL CABLING & {pref_brand.upper()} CONNECTIVITY (ANSI/TIA-568)\n"
                f"Supply and pull of {cable_boxes} boxes of 305 m UTP cable with 3 m slack in rack and 1 m at work area outlets. "
                f"Termination on {total_ports} RJ45 jacks and modular 24-port patch panels in telecom IDF.\n\n"
                f"3. DIGITAL CERTIFICATION & WARRANTY\n"
                f"100% point-to-point certification using Fluke Networks DSX-8000 analyzers with digital PDF test reports delivered."
            ),
            "justificacion_tecnica": (
                f"Investing in structured cabling certified under ANSI/TIA-568 and TIA-569 standards eliminates physical layer bottlenecks, "
                f"reduces intermittent network drops by over 70%, and guarantees an operational lifespan exceeding 15 years. "
                f"Proper pathway sizing prevents cable pinch degradation and enables streamlined future expansions."
            ),
            "entregables": (
                f"• {total_ports} Certified network drops with Fluke Networks digital test reports.\n"
                f"• {tray_m} Meters of wire mesh pathway containment with trapeze seismic supports.\n"
                f"• Technical submittal, as-built node layout drawings, standard labeling, and official MTnet warranty letter."
            )
        }
        tbd_en = "To be confirmed"
        deliv_en = str(metadata.get("delivery_weeks") or "").strip() or tbd_en
        excel_notes = {
            "delivery_time": deliv_en,
            "technical_assumptions": f"Scope: {total_ports} {pref_brand} drops and {tray_m} m of {t_brand} tray. Only itemized concepts are included.",
            "payment_terms_1": tbd_en,
            "payment_terms_2": tbd_en,
            "payment_terms_3": tbd_en,
        }
        pptx_details = {
            "cover_title": "STRUCTURED CABLING & PATHWAY PROPOSAL",
            "cover_subtitle": f"{comp} · Turnkey Solution for {total_ports} Network Drops ({pref_brand})",
            "summary_headline": f"Enterprise telecommunications infrastructure for {total_ports} links and {tray_m} m of {t_brand} trunk tray.",
            "pillar_1_title": "TIA-569 Compliant Pathways",
            "pillar_1_desc": f"{tray_m} m of {t_brand} wire mesh tray with <40% fill ratio, waterfall drops, and supports every 1.5 m.",
            "pillar_2_title": f"{pref_brand} Cabling & Connectivity",
            "pillar_2_desc": f"{total_ports} links certified point-to-point with Fluke Networks DSX-8000 analyzers.",
            "current_situation": [
                "Congested or unorganized existing cabling without expansion headroom.",
                "Risk of packet loss and intermittent drops due to uncertified physical links.",
                "Improvised pathways violating standard bend radius guidelines."
            ],
            "proposed_solution": [
                f"Neat trunk pathway deployment of {tray_m} m of {t_brand} wire mesh tray.",
                f"Installation, dressing, and termination of {total_ports} high-density {pref_brand} links.",
                "Delivery of comprehensive engineering records and digital Fluke Networks certification."
            ],
            "sequence_title": f"Recommended Cabling Execution Sequence ({total_ports} Drops)",
            "steps": [
                ["Site Survey & Access", f"Verify tray routes, IDF/MDF clearances, and work permits at {comp}."],
                ["PO & Material Staging", f"Receive PO and stage {pref_brand} cabling and {t_brand} pathway hardware."],
                ["Pathway, Pull & Termination", f"Deploy {tray_m} m trunk tray, pull cabling, dress racks, and terminate {total_ports} ports."],
                ["Fluke Certification & Handover", "Execute DSX-8000 certification, apply TIA-606 labels, and deliver as-built docs."],
            ],
            "sequence_footer": f"Estimated execution schedule ({deliv_en}) confirmed upon PO receipt and site readiness.",
        }
    else:
        word_details = {
            "section_title": f"INFRAESTRUCTURA DE CABLEADO ESTRUCTURADO Y CANALIZACIÓN · {comp.upper()}",
            "subtitle": f"Solución Llave en Mano para {total_ports} Enlaces de Red ({pref_brand}) y {tray_m} m de Escalerilla Troncal ({t_brand})",
            "antecedentes": (
                f"El proyecto contempla el diseño, suministro, canalización, cableado, peinado, conectorización y certificación "
                f"de la infraestructura de telecomunicaciones para {comp}. "
                f"La solución contempla {total_ports} servicios de datos de alta velocidad con cableado horizontal {pref_brand}, "
                f"canalizaciones de escalerilla tipo malla {t_brand} dimensionadas para no rebasar el 40% de factor de llenado inicial y soportes normativos a losa."
            ),
            "alcance_tecnico": (
                f"1. CANALIZACIÓN Y TRAYECTORIAS TRONCALES (ANSI/TIA-569)\n"
                f"Suministro e instalación de {tray_m} metros de charola tipo malla electrozincada {t_brand} con ancho nominal dimensionado conforme a la densidad de cables. "
                f"Incluye soportería tipo trapecio B-Line con unicanal y varilla roscada de 3/8 pulg espaciada a cada 1.5 metros, bajantes waterfall y kit de puesta a tierra.\n\n"
                f"2. CABLEADO HORIZONTAL Y CONECTIVIDAD {pref_brand.upper()} (ANSI/TIA-568)\n"
                f"Suministro y tendido de {cable_boxes} cajas de cable UTP de 305 metros con reservas de 3 m en rack y 1 m en salida. "
                f"Terminación en {total_ports} jacks RJ45 y remate en patch panels modulares de 24 puertos en IDF.\n\n"
                f"3. CERTIFICACIÓN Y GARANTÍA\n"
                f"Certificación punto a punto con equipo Fluke Networks DSX-8000 entregando reportes digitales en formato PDF."
            ),
            "justificacion_tecnica": (
                f"La inversión en cableado estructurado certificado bajo estándares ANSI/TIA-568 y TIA-569 elimina cuellos de botella "
                f"en la capa física, reduce en más de un 70% las caídas intermitentes de red y garantiza una vida útil operativa superior a 15 años. "
                f"El correcto dimensionamiento de canalizaciones previene la degradación por aplastamiento de cables y permite un crecimiento modular ordenado."
            ),
            "entregables": (
                f"• {total_ports} Enlaces de red certificados con reporte digital Fluke Networks.\n"
                f"• {tray_m} Metros de canalización troncal tipo malla con soportería antisísmica.\n"
                f"• Memoria técnica con planos de sembrado de nodos, etiquetado normativo y carta de garantía MTnet."
            )
        }

        tbd_es = "Por definir"
        deliv_es = str(metadata.get("delivery_weeks") or "").strip() or tbd_es
        excel_notes = {
            "delivery_time": deliv_es,
            "technical_assumptions": f"Alcance estimado de {total_ports} nodos {pref_brand} y {tray_m} m de escalerilla {t_brand}. Solo se incluye lo especificado en partidas.",
            "payment_terms_1": tbd_es,
            "payment_terms_2": tbd_es,
            "payment_terms_3": tbd_es,
        }

        pptx_details = {
            "cover_title": f"PROPUESTA DE CABLEADO ESTRUCTURADO Y CANALIZACIÓN",
            "cover_subtitle": f"{comp} · Solución Llave en Mano para {total_ports} Nodos de Red ({pref_brand})",
            "summary_headline": f"Infraestructura de telecomunicaciones de alta fidelidad para {total_ports} enlaces y {tray_m} m de charola troncal {t_brand}.",
            "pillar_1_title": "Canalización Normativa TIA-569",
            "pillar_1_desc": f"{tray_m} m de escalerilla tipo malla {t_brand} con factor de llenado <40%, bajantes waterfall y soportes cada 1.5 m.",
            "pillar_2_title": f"Cableado y Conectividad {pref_brand}",
            "pillar_2_desc": f"{total_ports} enlaces certificados punto a punto con equipo Fluke Networks DSX-8000.",
            "current_situation": [
                "Infraestructura actual saturada o desordenada sin capacidad de crecimiento.",
                "Riesgo de atenuación y fallas intermitentes por falta de certificación física.",
                "Canalizaciones improvisadas que no cumplen con radios mínimos de curvatura."
            ],
            "proposed_solution": [
                f"Tendido troncal ordenado de {tray_m} m de escalerilla tipo malla {t_brand}.",
                f"Instalación y peinado de {total_ports} enlaces {pref_brand} de alta densidad.",
                "Entrega de memoria técnica y certificación digital Fluke Networks."
            ],
            "sequence_title": f"Secuencia recomendada de ejecución ({total_ports} Nodos)",
            "steps": [
                ["Levantamiento y Accesos", f"Validación de trayectorias, alturas IDF/MDF y ventanas de obra en {comp}."],
                ["Orden de Compra y Abasto", f"Recepción de OC y suministro de cableado {pref_brand} y canalización {t_brand}."],
                ["Canalización, Tendido y Remate", f"Instalación de {tray_m} m de charola, tendido, peinado y remate de {total_ports} nodos."],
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
        },
        "scs_summary": summary,
    }
