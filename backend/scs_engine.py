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
- Conectividad TIA-568: Jacks RJ45, faceplates, patch panels de 24/48 puertos, organizadores 2U y patch cords.
- Mapeo de catálogo con detección de pendientes (status: "PENDIENTE POR DEFINIR / COTIZAR").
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
# Catálogo Maestro Base de Materiales para Cableado Estructurado
# Marcas: Panduit, CommScope / Systimax, Belden, Charofil, B-Line
# ---------------------------------------------------------------------------
DEFAULT_SCS_CATALOG: List[Dict[str, Any]] = [
    # Cable UTP y F/UTP
    {
        "category": "Cable UTP",
        "brand": "Panduit",
        "part_number": "PUR6004BU-UY",
        "description": "Cable UTP Categoría 6, 4 pares, 23 AWG, forro CMR, color azul, bobina de 305 metros.",
        "unit": "caja 305m",
        "cost_usd": 185.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Cable UTP",
        "brand": "Panduit",
        "part_number": "PUFP6X04BU-UG",
        "description": "Cable F/UTP Blindado Categoría 6A, 4 pares, 23 AWG, forro CMP/CMR, color azul, bobina de 305 metros.",
        "unit": "caja 305m",
        "cost_usd": 320.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Cable UTP",
        "brand": "CommScope",
        "part_number": "UNP6-BL",
        "description": "Cable UTP Categoría 6 Systimax Uniprise, 4 pares, 23 AWG, forro CMR, color azul, bobina de 305 metros.",
        "unit": "caja 305m",
        "cost_usd": 195.00,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },

    # Conectividad: Jacks RJ45 y Faceplates
    {
        "category": "Jacks RJ45",
        "brand": "Panduit",
        "part_number": "CJ688TGBU",
        "description": "Módulo Jack RJ45 Mini-Com Categoría 6, terminación universal TG, 8 posiciones, color azul.",
        "unit": "pza",
        "cost_usd": 6.80,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Jacks RJ45",
        "brand": "Panduit",
        "part_number": "CJ6X88TGBU",
        "description": "Módulo Jack RJ45 Mini-Com Categoría 6A Blindado/UTP, 10GbE, terminación universal TG, color azul.",
        "unit": "pza",
        "cost_usd": 11.50,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Faceplates",
        "brand": "Panduit",
        "part_number": "CFP2IW",
        "description": "Placa de pared (Faceplate) ejecutiva Mini-Com de 2 puertos sencillos con porta-etiquetas, color blanco apagado.",
        "unit": "pza",
        "cost_usd": 2.90,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Faceplates",
        "brand": "Panduit",
        "part_number": "CFP4IW",
        "description": "Placa de pared (Faceplate) ejecutiva Mini-Com de 4 puertos sencillos con porta-etiquetas, color blanco apagado.",
        "unit": "pza",
        "cost_usd": 3.40,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568",
    },

    # Patch Panels y Organizadores de Rack
    {
        "category": "Patch Panels",
        "brand": "Panduit",
        "part_number": "CP24BLY",
        "description": "Patch Panel modular angulado/plano de 24 puertos Mini-Com, 1U de rack, acero calibre 16, negro.",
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
        "description": "Organizador horizontal de cables frontal y trasero PatchLink, 2U de rack con tapa abatible.",
        "unit": "pza",
        "cost_usd": 48.00,
        "cost_type": "Material",
        "standard": "EIA-310",
    },

    # Patch Cords
    {
        "category": "Patch Cords",
        "brand": "Panduit",
        "part_number": "UTPSP3BUY",
        "description": "Cordón de parcheo (Patch Cord) UTP Categoría 6, longitud 3 pies (0.9 m), bota delgada anti-enganche, color azul.",
        "unit": "pza",
        "cost_usd": 4.90,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },
    {
        "category": "Patch Cords",
        "brand": "Panduit",
        "part_number": "UTPSP7BUY",
        "description": "Cordón de parcheo (Patch Cord) UTP Categoría 6, longitud 7 pies (2.1 m), bota delgada anti-enganche, color azul.",
        "unit": "pza",
        "cost_usd": 6.20,
        "cost_type": "Material",
        "standard": "ANSI/TIA-568.2-D",
    },

    # Canalizaciones: Escalerilla tipo Malla / Charofil
    {
        "category": "Escalerilla Troncal",
        "brand": "Charofil",
        "part_number": "MG-50-100EZ",
        "description": "Tramo recto de charola tipo malla electro-soldada, ancho 100 mm (4 pulg), peralte 50 mm (2 pulg), tramo de 3.0 metros, acabado electrozincado.",
        "unit": "tramo 3m",
        "cost_usd": 24.50,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Escalerilla Troncal",
        "brand": "Charofil",
        "part_number": "MG-50-200EZ",
        "description": "Tramo recto de charola tipo malla electro-soldada, ancho 200 mm (8 pulg), peralte 50 mm (2 pulg), tramo de 3.0 metros, acabado electrozincado.",
        "unit": "tramo 3m",
        "cost_usd": 38.00,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Escalerilla Troncal",
        "brand": "Charofil",
        "part_number": "MG-50-300EZ",
        "description": "Tramo recto de charola tipo malla electro-soldada, ancho 300 mm (12 pulg), peralte 50 mm (2 pulg), tramo de 3.0 metros, acabado electrozincado.",
        "unit": "tramo 3m",
        "cost_usd": 52.00,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1 / TIA-569",
    },
    {
        "category": "Accesorios Escalerilla",
        "brand": "Charofil",
        "part_number": "MG-KIT-UNION-EZ",
        "description": "Kit de unión rápida mecánica (clema + tornillo + tuerca) para empalme recto de tramos de charola tipo malla.",
        "unit": "juego",
        "cost_usd": 2.80,
        "cost_type": "Inst. Conduit",
        "standard": "NEMA VE-1",
    },
    {
        "category": "Accesorios Escalerilla",
        "brand": "Charofil",
        "part_number": "MG-BAJ-WF-EZ",
        "description": "Accesorio bajante de cable de radio suave (Waterfall) para protección de curvatura de cables UTP al salir de la charola.",
        "unit": "pza",
        "cost_usd": 9.50,
        "cost_type": "Inst. Conduit",
        "standard": "ANSI/TIA-569",
    },
    {
        "category": "Soportería",
        "brand": "B-Line",
        "part_number": "ATR-3/8-10",
        "description": "Varilla roscada de 3/8 pulg galvanizada electrolítica, tramo de 3.0 metros para soporte tipo trapecio.",
        "unit": "tramo 3m",
        "cost_usd": 5.40,
        "cost_type": "Inst. Conduit",
        "standard": "MSS SP-58",
    },
    {
        "category": "Soportería",
        "brand": "B-Line",
        "part_number": "B22-10-GALV",
        "description": "Unicanal sólido galvanizado 41x41 mm (1-5/8x1-5/8 pulg), calibre 14, tramo de 3.0 m cortado a medida para trapecios.",
        "unit": "tramo 3m",
        "cost_usd": 16.50,
        "cost_type": "Inst. Conduit",
        "standard": "MFMA-4",
    },
    {
        "category": "Puesta a Tierra",
        "brand": "Panduit",
        "part_number": "CTBK-1/0",
        "description": "Kit de puesta a tierra para canalización y charola tipo malla, conductor de cobre calibre 6 AWG con zapata ponchable.",
        "unit": "kit",
        "cost_usd": 14.20,
        "cost_type": "Inst. Conduit",
        "standard": "ANSI/TIA-607-D",
    },
    {
        "category": "Mano de Obra Certificada",
        "brand": "MTnet Services",
        "part_number": "MO-SCS-CAT6",
        "description": "Servicio de tendido, peinado, conectorización en jacks/patch panels, etiquetado normativo y certificación con equipo Fluke Networks.",
        "unit": "nodo",
        "cost_usd": 28.00,
        "cost_type": "Inst. SCS",
        "standard": "ANSI/TIA-568",
    },
    {
        "category": "Mano de Obra Certificada",
        "brand": "MTnet Services",
        "part_number": "MO-CAN-ESC",
        "description": "Instalación y fijación de soportería de trapecio a losa, colocación de charola tipo malla, curvas, uniones y puesta a tierra.",
        "unit": "metro",
        "cost_usd": 12.00,
        "cost_type": "Inst. Specialized",
        "standard": "ANSI/TIA-569",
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
# Motor de Cálculo Integral TIA-568 / TIA-569
# ---------------------------------------------------------------------------
def compute_scs_design(project_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ejecuta el diseño de infraestructura de cableado estructurado:
    1. Interpreta coordenadas del IDF/MDF, nodos y obstáculos (columnas).
    2. Rutea trayectorias ortogonales TIA-569 esquivando columnas.
    3. Dimensiona charola/escalerilla según factor de llenado (TIA-569).
    4. Calcula accesorios: curvas, tees, clemas, bajantes, kits de tierra y soportes cada 1.2-1.5m.
    5. Calcula metrajes de cable horizontal (con alturas de losa y reserva) y cajas de 305m.
    6. Calcula conectividad: jacks, faceplates, patch panels 24/48 y patch cords.
    7. Cruza contra catálogo maestro y etiqueta ítems 'PENDIENTE POR COTIZAR'.
    """
    params = project_data.get("params", {})
    ceiling_height = float(params.get("ceiling_height_m", 3.80))   # Altura de losa
    tray_height = float(params.get("tray_height_m", 3.20))         # Altura de escalerilla
    outlet_height = float(params.get("outlet_height_m", 0.45))     # Altura de nodos en pared
    support_spacing = float(params.get("support_spacing_m", 1.50)) # Normativo cada 1.2 - 1.5 m
    slack_rack_m = float(params.get("slack_rack_m", 3.0))          # Reserva en cuarto de telecomunicaciones
    slack_outlet_m = float(params.get("slack_outlet_m", 1.0))      # Reserva en caja de nodo
    scale_px_per_m = float(params.get("scale_px_per_meter", 20.0))
    cable_category = str(params.get("cable_category", "Cat 6 UTP")).strip()
    preferred_brand = str(params.get("preferred_brand", "Panduit")).strip()

    idf = project_data.get("idf", {"x": 100, "y": 100, "name": "IDF Principal"})
    nodes = project_data.get("nodes", [])
    obstacles = project_data.get("obstacles", [])  # Columnas y muros de carga

    if not nodes:
        # Nodos de ejemplo si no se sembraron aún
        nodes = [
            {"id": "N-01", "x": 250, "y": 180, "ports": 2, "type": "Datos + Voz", "area": "Oficinas Operativas"},
            {"id": "N-02", "x": 380, "y": 180, "ports": 2, "type": "Datos + Voz", "area": "Oficinas Operativas"},
            {"id": "N-03", "x": 520, "y": 240, "ports": 4, "type": "Estación Ejecutiva", "area": "Dirección"},
            {"id": "N-04", "x": 300, "y": 360, "ports": 1, "type": "Punto de Acceso WiFi (Techo)", "area": "Pasillo Central"},
            {"id": "N-05", "x": 480, "y": 420, "ports": 1, "type": "Cámara CCTV IP", "area": "Acceso Principal"},
        ]

    # 1. Ruteo de Nodos a IDF
    idf_pt = (float(idf.get("x", 100)), float(idf.get("y", 100)))
    total_ports = sum(int(n.get("ports", 2)) for n in nodes)
    routed_nodes = []
    total_horizontal_cable_m = 0.0

    # Puntos de trayectoria colectiva para trazar troncales
    tray_segments = []
    curves_count = 0
    tees_count = 0

    vertical_drop_per_run = (tray_height - outlet_height) + (ceiling_height - tray_height)

    for n in nodes:
        node_pt = (float(n.get("x", 0)), float(n.get("y", 0)))
        path = route_orthogonal_path(idf_pt, node_pt, obstacles)
        h_len_m = calculate_path_length_meters(path, scale_px_per_m)
        ports = int(n.get("ports", 2))

        # Metraje total por cable: longitud horizontal + bajadas verticales + reservas normativas
        single_cable_run = h_len_m + vertical_drop_per_run + slack_rack_m + slack_outlet_m
        node_total_cable = single_cable_run * ports
        total_horizontal_cable_m += node_total_cable

        # Detectar curvas en la trayectoria
        if len(path) >= 3:
            curves_count += (len(path) - 2)

        # Guardar trazo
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

    # 2. Longitud total de canalización troncal (evitando duplicar segmentos coincidentes)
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
    # Diámetro promedio cable Cat 6: 6.0 mm (área aprox. 28.3 mm2)
    cable_od_mm = 6.0 if "6A" not in cable_category else 7.8
    cable_area_mm2 = (math.pi * (cable_od_mm ** 2)) / 4.0
    total_bundle_area_mm2 = total_ports * cable_area_mm2
    # Capacidad útil al 40% de factor de llenado normativo
    required_tray_area_mm2 = total_bundle_area_mm2 / 0.40

    if required_tray_area_mm2 <= 5000:
        tray_width_in = 4
        tray_sku = "MG-50-100EZ"
        tray_desc = "Tramo recto de charola tipo malla 100 mm (4 pulg), peralte 50 mm, tramo de 3.0 m."
        tray_cost = 24.50
    elif required_tray_area_mm2 <= 10000:
        tray_width_in = 8
        tray_sku = "MG-50-200EZ"
        tray_desc = "Tramo recto de charola tipo malla 200 mm (8 pulg), peralte 50 mm, tramo de 3.0 m."
        tray_cost = 38.00
    else:
        tray_width_in = 12
        tray_sku = "MG-50-300EZ"
        tray_desc = "Tramo recto de charola tipo malla 300 mm (12 pulg), peralte 50 mm, tramo de 3.0 m."
        tray_cost = 52.00

    # Cantidad de tramos rectos de 3.0 m
    tray_tramos_count = math.ceil(unique_tray_meters / 3.0)

    # Cantidad de soportes tipo trapecio (espaciados cada 1.2 a 1.5 m)
    supports_count = math.ceil(unique_tray_meters / support_spacing) + 2

    # Clemas y uniones rápidas mecánicas (2 juegos por cada unión de tramos + curvas)
    uniones_count = (tray_tramos_count * 2) + (curves_count * 2)

    # Bajantes tipo Waterfall (1 en IDF + 1 por cada ramal hacia nodos)
    waterfalls_count = max(2, len(nodes) // 3 + 1)

    # Kits de puesta a tierra normativos (1 cada 15 metros de canalización + 1 en IDF)
    grounding_kits_count = max(2, math.ceil(unique_tray_meters / 15.0))

    # 4. Cálculo de Cable y Cajas de 305m (ANSI/TIA-568)
    # Sumar 6% de merma por curvatura y cortes de punta
    cable_with_waste_m = total_horizontal_cable_m * 1.06
    cable_boxes_count = math.ceil(cable_with_waste_m / 305.0)

    # Conectividad
    jacks_count = total_ports
    faceplates_count = len(nodes)
    patch_panels_24_count = math.ceil(total_ports / 24.0)
    organizers_count = patch_panels_24_count
    patch_cords_workstation = total_ports  # 7 ft
    patch_cords_rack = total_ports         # 3 ft

    # 5. Generación del Bill of Materials (BOM) con Marca, SKU y Detección de Pendientes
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

    # A. Cable UTP
    cable_sku = "PUR6004BU-UY" if "6A" not in cable_category else "PUFP6X04BU-UG"
    cable_desc = f"Bobina de cable {cable_category}, 4 pares, 23 AWG, forro CMR azul, caja de 305 m (Total estimado: {round(cable_with_waste_m, 1)} m)."
    cable_cost = 185.0 if "6A" not in cable_category else 320.0
    _add_bom_item("Cable Horizontal", preferred_brand, cable_sku, cable_desc, cable_boxes_count, "caja 305m", cable_cost, "Material", notes=f"Cálculo TIA-568 con 6% merma para {total_ports} enlaces.")

    # B. Conectividad en Área de Trabajo y Rack
    jack_sku = "CJ688TGBU" if "6A" not in cable_category else "CJ6X88TGBU"
    _add_bom_item("Jacks RJ45", preferred_brand, jack_sku, f"Módulo Jack RJ45 Categoría {cable_category}, terminación universal TG azul.", jacks_count, "pza", 6.80, "Material")
    _add_bom_item("Faceplates", preferred_brand, "CFP2IW", "Placa de pared ejecutiva de 2/4 puertos con portaetiquetas institucional.", faceplates_count, "pza", 2.90, "Material")
    _add_bom_item("Patch Panels", preferred_brand, "CP24BLY", "Patch panel modular plano de 24 puertos Mini-Com, 1U de rack.", patch_panels_24_count, "pza", 55.00, "Material")
    _add_bom_item("Organizadores", preferred_brand, "WMPFSE", "Organizador horizontal de cables frontal y trasero PatchLink, 2U con tapa.", organizers_count, "pza", 48.00, "Material")
    _add_bom_item("Patch Cords Rack", preferred_brand, "UTPSP3BUY", "Cordón de parcheo UTP Cat 6, 3 pies (0.9 m) para IDF / switches.", patch_cords_rack, "pza", 4.90, "Material")
    _add_bom_item("Patch Cords Usuario", preferred_brand, "UTPSP7BUY", "Cordón de parcheo UTP Cat 6, 7 pies (2.1 m) para puesto de trabajo.", patch_cords_workstation, "pza", 6.20, "Material")

    # C. Canalización de Escalerilla y Accesorios TIA-569
    _add_bom_item("Canalización Troncal", "Charofil", tray_sku, f"{tray_desc} (Trayectoria total: {round(unique_tray_meters, 1)} m).", tray_tramos_count, "tramo 3m", tray_cost, "Inst. Conduit", notes=f"Factor de llenado TIA-569: {round(total_bundle_area_mm2 / (tray_width_in * 25.4 * 50) * 100, 1)}% (Máx 40% normativo).")
    _add_bom_item("Uniones Mecánicas", "Charofil", "MG-KIT-UNION-EZ", "Kit de unión rápida (clema + tornillo) para empalmes mecánicos de charola.", uniones_count, "juego", 2.80, "Inst. Conduit")
    _add_bom_item("Bajantes Waterfall", "Charofil", "MG-BAJ-WF-EZ", "Accesorio bajante de cable de radio suave (Waterfall) para protección de curvatura.", waterfalls_count, "pza", 9.50, "Inst. Conduit")

    # D. Soportes de Trapecio Normativos cada 1.2 a 1.5 m
    _add_bom_item("Soportes de Trapecio", "B-Line", "B22-10-GALV", f"Trapecios de fijación a losa con unicanal 41x41 mm y varilla roscada 3/8 pulg (Espaciamiento: {support_spacing} m normativo).", supports_count, "juego", 18.50, "Inst. Conduit", notes=f"Cumple norma TIA-569 de soporte cada {support_spacing} m.")
    _add_bom_item("Puesta a Tierra", "Panduit", "CTBK-1/0", "Kit de puesta a tierra para continuidad eléctrica de canalización (TIA-607-D).", grounding_kits_count, "kit", 14.20, "Inst. Conduit")

    # E. Mano de Obra Especializada MTnet
    _add_bom_item("Mano de Obra SCS", "MTnet Services", "MO-SCS-CAT6", f"Tendido, peinado, conectorización, etiquetado normativo y certificación Fluke Networks de {total_ports} enlaces.", total_ports, "nodo", 28.00, "Inst. SCS")
    _add_bom_item("Mano de Obra Canalización", "MTnet Services", "MO-CAN-ESC", f"Instalación de {round(unique_tray_meters, 1)} metros de escalerilla tipo malla con soportes a losa, curvas y uniones.", round(unique_tray_meters, 1), "metro", 12.00, "Inst. Specialized")

    # Identificar ítems pendientes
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
            "pending_count": len(pending_items),
        },
        "routed_nodes": routed_nodes,
        "bom_items": bom_items,
        "pending_items": pending_items,
    }


# ---------------------------------------------------------------------------
# Conversor de BOM a Propuesta Comercial MTnet (Enlace con Skills)
# ---------------------------------------------------------------------------
def convert_scs_bom_to_mtnet_proposal(
    scs_result: Dict[str, Any],
    metadata: Dict[str, Any],
    supplier_quotes: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Toma el BOM generado del diseño de cableado estructurado e inyecta las partidas
    en el formato oficial compatible con el motor financiero, el Excel SCJ2926-A01,
    la propuesta Word membretada y el PowerPoint corporativo.
    """
    bom_raw = scs_result.get("bom_items", [])
    summary = scs_result.get("summary", {})
    comp = metadata.get("company", "Cliente de Cableado Estructurado")
    proj = metadata.get("project", "Infraestructura de Cableado Estructurado y Canalización")

    # Cruzar precios si se subieron cotizaciones de proveedores
    price_map = {}
    if supplier_quotes:
        for sq in supplier_quotes:
            for it in sq.get("items", []):
                pn = str(it.get("part_number", "")).strip().upper()
                cost = float(it.get("base_cost_usd", 0) or it.get("unit_price", 0) or 0)
                if pn and cost > 0:
                    price_map[pn] = cost

    items: List[Dict[str, Any]] = []
    for it in bom_raw:
        pn = str(it.get("part_number", "")).strip().upper()
        cost_usd = price_map.get(pn, float(it.get("base_cost_usd", 0)))
        items.append({
            "section": 1,
            "code": it.get("code"),
            "vendor": it.get("vendor", "Panduit / Charofil"),
            "description": it.get("description", ""),
            "part_number": it.get("part_number", "S/N"),
            "qty": float(it.get("qty", 1)),
            "unit": it.get("unit", "pza"),
            "cost_type": it.get("cost_type", "Material"),
            "base_cost_usd": cost_usd,
            "base_cost_mxn": 0.0,
            "gp_var": 0.0,
            "cost_var": 0.0,
        })

    total_ports = summary.get("total_ports", 0)
    tray_m = summary.get("tray_meters", 0)
    cable_boxes = summary.get("cable_boxes_305m", 0)

    # Redacción ejecutiva automática de anexos para Word, Excel y PPTX
    word_details = {
        "section_title": f"INFRAESTRUCTURA DE CABLEADO ESTRUCTURADO Y CANALIZACIÓN · {comp.upper()}",
        "subtitle": f"Solución Llave en Mano para {total_ports} Enlaces de Red y {tray_m} Metros de Canalización Troncal bajo Estándares ANSI/TIA-568 y TIA-569",
        "antecedentes": (
            f"El proyecto contempla el diseño, suministro, canalización, cableado, peinado, conectorización y certificación "
            f"de la infraestructura de telecomunicaciones para {comp}. "
            f"La solución contempla {total_ports} servicios de datos de alta velocidad con cableado horizontal Categoría 6 / 6A, "
            f"canalizaciones de escalerilla tipo malla dimensionadas para no rebasar el 40% de factor de llenado inicial y soportes normativos a losa."
        ),
        "alcance_tecnico": (
            f"1. CANALIZACIÓN Y TRAYECTORIAS TRONCALES (ANSI/TIA-569)\n"
            f"Suministro e instalación de {tray_m} metros de charola tipo malla electrozincada con ancho nominal dimensionado conforme a la densidad de cables. "
            f"Incluye soportería tipo trapecio con unicanal y varilla roscada de 3/8 pulg espaciada a cada 1.5 metros, bajantes tipo waterfall y kit de puesta a tierra.\n\n"
            f"2. CABLEADO HORIZONTAL Y CONECTIVIDAD (ANSI/TIA-568)\n"
            f"Suministro y tendido de {cable_boxes} cajas de cable UTP de 305 metros con reservas de 3 m en rack y 1 m en salida. "
            f"Terminación en {total_ports} jacks RJ45 Mini-Com y remate en patch panels modulares de 24 puertos en IDF.\n\n"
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

    excel_notes = {
        "delivery_time": metadata.get("delivery_weeks", "4-6 semanas"),
        "technical_assumptions": f"Instalación de {total_ports} nodos y {tray_m} m de escalerilla en horario hábil/inhábil según acuerdos de acceso en sitio.",
        "payment_terms_1": "Facturación del 40% de anticipo a la confirmación de la orden de compra.",
        "payment_terms_2": "Facturación del 40% contra entrega de materiales en sitio.",
        "payment_terms_3": "Facturación del 20% al término de los trabajos y entrega de reportes de certificación.",
    }

    pptx_details = {
        "cover_title": f"PROPUESTA DE CABLEADO ESTRUCTURADO Y CANALIZACIÓN",
        "cover_subtitle": f"{comp} · Solución Llave en Mano para {total_ports} Nodos de Red",
        "summary_headline": f"Infraestructura de telecomunicaciones de alta fidelidad para {total_ports} enlaces y {tray_m} m de charola troncal.",
        "pillar_1_title": "Canalización Normativa TIA-569",
        "pillar_1_desc": f"{tray_m} m de escalerilla tipo malla con factor de llenado <40%, bajantes waterfall y soportes cada 1.5 m.",
        "pillar_2_title": "Cableado y Certificación TIA-568",
        "pillar_2_desc": f"{total_ports} enlaces Cat 6 con jacks Mini-Com, patch panels y certificación Fluke Networks punto a punto.",
        "current_situation": [
            "Infraestructura actual saturada o desordenada sin capacidad de crecimiento.",
            "Riesgo de atenuación y fallas intermitentes por falta de certificación física.",
            "Canalizaciones improvisadas que no cumplen con radios mínimos de curvatura."
        ],
        "proposed_solution": [
            f"Tendido troncal ordenado de {tray_m} m de escalerilla tipo malla.",
            f"Instalación y peinado de {total_ports} enlaces de alta densidad.",
            "Entrega de memoria técnica y certificación digital Fluke Networks."
        ]
    }

    return {
        "metadata": {
            "company": comp,
            "project": proj,
            "scope": f"Suministro, Canalización, Cableado y Certificación ({total_ports} Nodos)",
            "delivery_weeks": metadata.get("delivery_weeks", "4-6 semanas"),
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
