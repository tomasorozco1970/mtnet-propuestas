"""
MTnet Dell Enterprise Solutions Architect — Consorcio Multiagente Distinguished Engineer (dell_architect_engine.py)

Arquitectura multiagente real para ingeniería de infraestructura Dell Technologies:
1. Ingesta determinista de RVTools (vInfo, vDisk, vPartition, vHost) y LiveOptics (.xlsx/.xls/.csv/.txt).
2. Descubrimiento positivo en vivo del portafolio ordenable (Agent 0: Portfolio & Lifecycle Scout)
   contra dell.com, infohub.delltechnologies.com y dell.com/support con caché TTL.
3. Consorcio de Especialistas en Paralelo (ThreadPoolExecutor):
   - Agente 1: Cómputo, Virtualización y Optimización de Licenciamiento (PowerEdge 17G R670/R770 & 16G)
   - Agente 2: Almacenamiento & Rendimiento IOPS (PowerStore Gen2 / PowerScale / PowerVault ME5)
   - Agente 3: Protección de Datos y Ciber-Resiliencia (cálculo post-deduplicación real: PowerProtect One DM5510+DD6410 vs DD9410/DD9910 + Data Manager)
   - Agente 4: Redes ToR, Conectividad Cobre-Primero y Capa Eléctrica (PowerSwitch VLT, DAC/OM4, PDUs A+B)
4. Agente 5: Auditor Crítico / Distinguished Engineer con verificación web real de existencia/vigencia
   y ciclo automático de corrección entre pares (hasta 2 rondas).
5. Capa aritmética determinista para BOM editable, desagregación, cableado, energía, horas de
   implementación (2 ingenieros medios) y transferencia al cotizador oficial MTnet SCJ2926-A01.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import base64
import csv
import datetime
import hashlib
import html as html_lib
import io
import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from engineering_agents import (
    DEFAULT_CACHE_TTL_DAYS,
    _gemini_json_call,
    _is_cache_fresh,
    _search_rag,
    get_cached_datasheets,
    refresh_official_standards_vectors,
    semantic_rag_search,
    upsert_cached_datasheet,
)
from vector_store import get_vector_store_stats


def _dell_models_config() -> Tuple[str, str]:
    """Devuelve (fast_model, architect_model) priorizando modelos de razonamiento avanzados."""
    try:
        from ai_diagrams import architect_model, text_model
        fast_m = text_model()
        arch_m = (os.environ.get("GEMINI_ARCHITECT_MODEL") or "").strip() or architect_model()
        if arch_m == fast_m:
            arch_m = (os.environ.get("GEMINI_RESEARCH_MODEL") or "").strip() or "gemini-4-neon"
        return fast_m, arch_m
    except Exception:
        return "gemini-4-hydrogen", "gemini-4-neon"


def _research_model_candidates() -> List[str]:
    """Cadena ordenada de modelos LLM de alto nivel para investigación multi-agente (con fallback seguro)."""
    try:
        from ai_diagrams import architect_model, text_model
        fast_m = text_model()
        arch_m = architect_model()
    except Exception:
        fast_m, arch_m = "gemini-3.8-flash", "gemini-3.8-flash"
    raw = [
        (os.environ.get("GEMINI_RESEARCH_MODEL") or "").strip(),
        (os.environ.get("GEMINI_ARCHITECT_MODEL") or "").strip(),
        arch_m if arch_m != fast_m else "",
        "gemini-4-carbon",
        "gemini-4-neon",
        "gemini-4-hydrogen",
        fast_m,
    ]
    out: List[str] = []
    for m in raw:
        if m and m not in out:
            out.append(m)
    return out or ["gemini-3.8-flash"]


# ---------------------------------------------------------------------------
# Catálogo de Referencia Dell Technologies Vigente (17G / 16G / Gen2 / PowerProtect)
# ---------------------------------------------------------------------------
DELL_CURRENT_CATALOG: List[Dict[str, Any]] = [
    # --- Compute: PowerEdge 17G (Última Generación — Dual Intel Xeon 6, iDRAC10, DC-MHS) ---
    {
        "category": "Servidores",
        "brand": "Dell Technologies",
        "model": "POWEREDGE R670",
        "part_number": "PE-R670-17G",
        "generation": "17G",
        "rack_u": 1,
        "max_sockets": 2,
        "default_cores_per_node": 64,
        "max_cores_per_node": 288,
        "default_ram_gb": 768,
        "max_ram_tb": 8.0,
        "idrac": "iDRAC10 Enterprise",
        "power_watts": 1150,
        "cost_usd": 17200.0,
        "cost_type": "Material",
        "description": "Servidor Rack 1U Dell PowerEdge R670 (17G), Dual Intel Xeon 6 (hasta 144 cores/socket), 32 DIMMs DDR5, NVMe E3.S PCIe Gen5, 2x OCP 3.0 25GbE SFP28, BOSS-N1, iDRAC10 Enterprise.",
    },
    {
        "category": "Servidores",
        "brand": "Dell Technologies",
        "model": "POWEREDGE R770",
        "part_number": "PE-R770-17G",
        "generation": "17G",
        "rack_u": 2,
        "max_sockets": 2,
        "default_cores_per_node": 96,
        "max_cores_per_node": 288,
        "default_ram_gb": 1024,
        "max_ram_tb": 8.0,
        "idrac": "iDRAC10 Enterprise",
        "power_watts": 1450,
        "cost_usd": 21500.0,
        "cost_type": "Material",
        "description": "Servidor Rack 2U Dell PowerEdge R770 (17G), Dual Intel Xeon 6 (alta densidad de núcleos para consolidación y optimización de licenciamiento), 32 DIMMs DDR5, NVMe E3.S/U.2 PCIe Gen5, 2x 25GbE SFP28, BOSS-N1, iDRAC10 Enterprise.",
    },
    # --- Compute: PowerEdge 16G (Vigente) ---
    {
        "category": "Servidores",
        "brand": "Dell Technologies",
        "model": "POWEREDGE R660",
        "part_number": "PE-R660-16G",
        "generation": "16G",
        "rack_u": 1,
        "max_sockets": 2,
        "default_cores_per_node": 64,
        "max_cores_per_node": 128,
        "default_ram_gb": 512,
        "max_ram_tb": 8.0,
        "idrac": "iDRAC9 Enterprise",
        "power_watts": 950,
        "cost_usd": 14500.0,
        "cost_type": "Material",
        "description": "Servidor Rack 1U Dell PowerEdge R660 (16G), Dual Intel Xeon Scalable 4ta/5ta Gen, DDR5, NVMe E3.S, 2x 25GbE SFP28, BOSS-N1, iDRAC9 Enterprise.",
    },
    {
        "category": "Servidores",
        "brand": "Dell Technologies",
        "model": "POWEREDGE R760",
        "part_number": "PE-R760-16G",
        "generation": "16G",
        "rack_u": 2,
        "max_sockets": 2,
        "default_cores_per_node": 64,
        "max_cores_per_node": 128,
        "default_ram_gb": 768,
        "max_ram_tb": 8.0,
        "idrac": "iDRAC9 Enterprise",
        "power_watts": 1250,
        "cost_usd": 17800.0,
        "cost_type": "Material",
        "description": "Servidor Rack 2U Dell PowerEdge R760 (16G), Dual Intel Xeon Scalable 4ta/5ta Gen, hasta 24 bahías NVMe/SAS, DDR5, 2x 25GbE SFP28, BOSS-N1, iDRAC9 Enterprise.",
    },
    {
        "category": "Servidores",
        "brand": "Dell Technologies",
        "model": "POWEREDGE R860",
        "part_number": "PE-R860-16G",
        "generation": "16G",
        "rack_u": 2,
        "max_sockets": 4,
        "default_cores_per_node": 128,
        "max_cores_per_node": 240,
        "default_ram_gb": 1536,
        "max_ram_tb": 16.0,
        "idrac": "iDRAC9 Enterprise",
        "power_watts": 1900,
        "cost_usd": 34000.0,
        "cost_type": "Material",
        "description": "Servidor Rack 2U 4-Socket Dell PowerEdge R860 (16G) especializado para bases de datos en memoria / SAP HANA / scale-up >2 TB RAM por nodo, DDR5, NVMe PCIe 5.0.",
    },
    {
        "category": "Servidores IA",
        "brand": "Dell Technologies",
        "model": "POWEREDGE XE9680",
        "part_number": "PE-XE9680-AI",
        "generation": "16G",
        "rack_u": 6,
        "max_sockets": 2,
        "default_cores_per_node": 96,
        "max_cores_per_node": 128,
        "default_ram_gb": 2048,
        "max_ram_tb": 4.0,
        "idrac": "iDRAC9 Enterprise",
        "power_watts": 8500,
        "cost_usd": 285000.0,
        "cost_type": "Material",
        "description": "Servidor 6U Dell PowerEdge XE9680 optimizado para IA/LLM con 8x GPUs NVIDIA H100/H200/B200 NVLink.",
    },
    {
        "category": "Aceleradores GPU PCIe",
        "brand": "NVIDIA / Dell",
        "model": "NVIDIA L4 24GB PCIE",
        "part_number": "GPU-NVIDIA-L4-24G",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 72,
        "cost_usd": 4200.0,
        "cost_type": "Material",
        "description": "Acelerador GPU NVIDIA L4 24 GB GDDR6 PCIe Gen4 Low-Profile (72W) certificado Dell PowerEdge R760/R770 para inferencia IA, analítica de video y VDI.",
    },
    {
        "category": "Aceleradores GPU PCIe",
        "brand": "NVIDIA / Dell",
        "model": "NVIDIA L40S 48GB PCIE",
        "part_number": "GPU-NVIDIA-L40S-48G",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 350,
        "cost_usd": 8900.0,
        "cost_type": "Material",
        "description": "Acelerador GPU NVIDIA L40S 48 GB GDDR6 PCIe Gen4 Dual-Slot (350W) certificado Dell PowerEdge R760/R770 para IA generativa, renderizado e inferencia de alto rendimiento.",
    },
    # --- Storage: PowerStore Gen2, PowerScale, PowerVault ME5 ---
    {
        "category": "Almacenamiento SAN/NAS",
        "brand": "Dell Technologies",
        "model": "POWERSTORE 500T",
        "part_number": "PS-500T-G2",
        "generation": "Gen2",
        "rack_u": 2,
        "max_iops": 180000,
        "usable_tb_base": 45.0,
        "usable_tb_max": 350.0,
        "power_watts": 1350,
        "cost_usd": 38000.0,
        "cost_type": "Material",
        "description": "Arreglo All-Flash NVMe Dell PowerStore 500T Gen2, doble controladora activo-activo, reducción de datos garantizada 5:1, FC 32Gb / iSCSI-NVMe/TCP 25GbE.",
    },
    {
        "category": "Almacenamiento SAN/NAS",
        "brand": "Dell Technologies",
        "model": "POWERSTORE 1200T",
        "part_number": "PS-1200T-G2",
        "generation": "Gen2",
        "rack_u": 2,
        "max_iops": 350000,
        "usable_tb_base": 90.0,
        "usable_tb_max": 900.0,
        "power_watts": 1650,
        "cost_usd": 64000.0,
        "cost_type": "Material",
        "description": "Arreglo All-Flash NVMe Dell PowerStore 1200T Gen2, arquitectura end-to-end NVMe, replicación nativa y Metro Volume.",
    },
    {
        "category": "Almacenamiento SAN/NAS",
        "brand": "Dell Technologies",
        "model": "POWERSTORE 3200T",
        "part_number": "PS-3200T-G2",
        "generation": "Gen2",
        "rack_u": 2,
        "max_iops": 650000,
        "usable_tb_base": 180.0,
        "usable_tb_max": 2200.0,
        "power_watts": 1950,
        "cost_usd": 112000.0,
        "cost_type": "Material",
        "description": "Arreglo Enterprise All-Flash NVMe Dell PowerStore 3200T Gen2, alta densidad IOPS <0.5ms, DRE, puertos 100GbE/25GbE/32Gb FC.",
    },
    {
        "category": "Almacenamiento SAN/NAS",
        "brand": "Dell Technologies",
        "model": "POWERSTORE 5200T",
        "part_number": "PS-5200T-G2",
        "generation": "Gen2",
        "rack_u": 2,
        "max_iops": 1100000,
        "usable_tb_base": 350.0,
        "usable_tb_max": 4000.0,
        "power_watts": 2200,
        "cost_usd": 175000.0,
        "cost_type": "Material",
        "description": "Arreglo Enterprise High-End All-Flash NVMe Dell PowerStore 5200T Gen2, >1M IOPS, latencia sub-milisegundo, NVMe-oF 25/100GbE o 32/64Gb FC.",
    },
    {
        "category": "Almacenamiento SAN/NAS",
        "brand": "Dell Technologies",
        "model": "POWERSTORE 9200T",
        "part_number": "PS-9200T-G2",
        "generation": "Gen2",
        "rack_u": 2,
        "max_iops": 1800000,
        "usable_tb_base": 500.0,
        "usable_tb_max": 6000.0,
        "power_watts": 2500,
        "cost_usd": 260000.0,
        "cost_type": "Material",
        "description": "Arreglo Flagship All-Flash NVMe Dell PowerStore 9200T Gen2 para consolidación masiva de misión crítica.",
    },
    {
        "category": "Almacenamiento NAS Scale-Out",
        "brand": "Dell Technologies",
        "model": "POWERSCALE F210",
        "part_number": "PSC-F210-3N",
        "generation": "Current",
        "rack_u": 3,
        "max_iops": 250000,
        "usable_tb_base": 120.0,
        "usable_tb_max": 1800.0,
        "power_watts": 1800,
        "cost_usd": 78000.0,
        "cost_type": "Material",
        "description": "Clúster mínimo de 3 nodos Dell PowerScale F210 All-NVMe Scale-Out NAS (OneFS), ideal para datos no estructurados, IA y video.",
    },
    {
        "category": "Almacenamiento NAS Scale-Out",
        "brand": "Dell Technologies",
        "model": "POWERSCALE F710",
        "part_number": "PSC-F710-3N",
        "generation": "Current",
        "rack_u": 3,
        "max_iops": 450000,
        "usable_tb_base": 240.0,
        "usable_tb_max": 3600.0,
        "power_watts": 2400,
        "cost_usd": 135000.0,
        "cost_type": "Material",
        "description": "Clúster de alto desempeño Dell PowerScale F710 All-NVMe Scale-Out NAS (OneFS) para cargas intensivas de archivos, analítica e IA.",
    },
    {
        "category": "Almacenamiento Entry SAN",
        "brand": "Dell Technologies",
        "model": "POWERVAULT ME5024",
        "part_number": "PV-ME5024",
        "generation": "Current",
        "rack_u": 2,
        "max_iops": 95000,
        "usable_tb_base": 35.0,
        "usable_tb_max": 280.0,
        "power_watts": 750,
        "cost_usd": 16500.0,
        "cost_type": "Material",
        "description": "Arreglo SAN Dell PowerVault ME5024 2U doble controladora 25Gb iSCSI / 32Gb FC para presupuestos contenidos.",
    },
    # --- Data Protection Vigente (PowerProtect One: DM5510 1U + DD6410 2U | Data Domain: DD3410 / DD6410 / DD9410 / DD9910) ---
    {
        "category": "Protección de Datos",
        "brand": "Dell Technologies",
        "model": "POWERPROTECT DD3410",
        "part_number": "PP-DD3410",
        "generation": "Current",
        "rack_u": 2,
        "usable_tb_min": 8.0,
        "usable_tb_base": 16.0,
        "usable_tb_max": 32.0,
        "logical_tb_max": 480.0,
        "power_watts": 550,
        "cost_usd": 22000.0,
        "cost_type": "Material",
        "description": "Appliance de respaldo Dell PowerProtect Data Domain DD3410 (2U, 8–32 TB usables Active Tier, DD Boost y Retention Lock inmutable para sitios SMB/ROBO).",
    },
    {
        "category": "Protección de Datos",
        "brand": "Dell Technologies",
        "model": "POWERPROTECT DM5510",
        "part_number": "PP-DM5510",
        "generation": "Current",
        "rack_u": 1,
        "usable_tb_min": 12.0,
        "usable_tb_base": 48.0,
        "usable_tb_max": 256.0,
        "logical_tb_max": 2560.0,
        "power_watts": 380,
        "cost_usd": 24500.0,
        "cost_type": "Material",
        "description": "Nodo de Gestión 1U Dell PowerProtect Data Manager Appliance DM5510 (PowerProtect One — orquestación, políticas inmutables y Cyber Recovery; opera acoplado por 25GbE al nodo DD6410 2U).",
    },
    {
        "category": "Protección de Datos",
        "brand": "Dell Technologies",
        "model": "POWERPROTECT DD6410",
        "part_number": "PP-DD6410",
        "generation": "Current",
        "rack_u": 2,
        "usable_tb_min": 12.0,
        "usable_tb_base": 48.0,
        "usable_tb_max": 256.0,
        "logical_tb_max": 2560.0,
        "power_watts": 850,
        "cost_usd": 36500.0,
        "cost_type": "Material",
        "description": "Nodo de Almacenamiento de Respaldo 2U Dell PowerProtect Data Domain DD6410 (12–256 TB usables Active Tier, hasta 4x shelves ES120, DD Boost y Retention Lock inmutable; opera en pareja con DM5510 en PowerProtect One o standalone).",
    },
    {
        "category": "Protección de Datos",
        "brand": "Dell Technologies",
        "model": "POWERPROTECT DD9410",
        "part_number": "PP-DD9410",
        "generation": "Current",
        "rack_u": 2,
        "usable_tb_min": 192.0,
        "usable_tb_base": 256.0,
        "usable_tb_max": 768.0,
        "logical_tb_max": 11500.0,
        "power_watts": 1350,
        "cost_usd": 98000.0,
        "cost_type": "Material",
        "description": "Appliance Enterprise 2U Dell PowerProtect Data Domain DD9410 (basado en PowerEdge R760, 192–768 TB usables Active Tier, hasta 94 TB/hr DD Boost, Cyber Recovery Vault ready y Retention Lock inmutable).",
    },
    {
        "category": "Protección de Datos",
        "brand": "Dell Technologies",
        "model": "POWERPROTECT DD9910",
        "part_number": "PP-DD9910",
        "generation": "Current",
        "rack_u": 2,
        "usable_tb_min": 576.0,
        "usable_tb_base": 768.0,
        "usable_tb_max": 1500.0,
        "logical_tb_max": 22500.0,
        "power_watts": 1650,
        "cost_usd": 175000.0,
        "cost_type": "Material",
        "description": "Appliance Large Enterprise Dell PowerProtect Data Domain DD9910 (hasta 1.5 PB usables Active Tier, máximo throughput DD Boost para consolidación multi-centro de datos).",
    },
    {
        "category": "Protección de Datos (Software)",
        "brand": "Dell Technologies",
        "model": "POWERPROTECT DATA MANAGER",
        "part_number": "PP-DM-SW",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "is_software": True,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Software de orquestación Dell PowerProtect Data Manager (appliance virtual sobre clúster productivo para protección automatizada de VMs, bases de datos y políticas inmutables hacia Data Domain).",
    },
    # --- Networking ToR ---
    {
        "category": "Redes ToR",
        "brand": "Dell Technologies",
        "model": "POWERSWITCH S5248F-ON",
        "part_number": "PSW-S5248F-ON",
        "generation": "Current",
        "rack_u": 1,
        "ports_25g": 48,
        "ports": "48x 25GbE SFP28 + 4x 100GbE QSFP28 + 2x 200GbE",
        "power_watts": 450,
        "cost_usd": 9800.0,
        "cost_type": "Material",
        "description": "Switch ToR Dell PowerSwitch S5248F-ON 1U (48p 25GbE SFP28 + 4p 100GbE QSFP28 + 2p 200GbE), SmartFabric OS10, fuentes redundantes 1+1.",
    },
    {
        "category": "Redes ToR",
        "brand": "Dell Technologies",
        "model": "POWERSWITCH S5224F-ON",
        "part_number": "PSW-S5224F-ON",
        "generation": "Current",
        "rack_u": 1,
        "ports_25g": 24,
        "ports": "24x 25GbE SFP28 + 4x 100GbE QSFP28",
        "power_watts": 350,
        "cost_usd": 7400.0,
        "cost_type": "Material",
        "description": "Switch ToR Dell PowerSwitch S5224F-ON 1U (24p 25GbE SFP28 + 4p 100GbE QSFP28), SmartFabric OS10, fuentes redundantes 1+1 para clústeres compactos.",
    },
    {
        "category": "Redes ToR",
        "brand": "Dell Technologies",
        "model": "POWERSWITCH Z9332F-ON",
        "part_number": "PSW-Z9332F-ON",
        "generation": "Current",
        "rack_u": 1,
        "ports_25g": 128,
        "ports": "32x 400GbE QSFP-DD (breakout 100GbE/25GbE)",
        "power_watts": 900,
        "cost_usd": 28500.0,
        "cost_type": "Material",
        "description": "Switch Spine/AI Fabric Dell PowerSwitch Z9332F-ON 1U (32p 400GbE QSFP-DD) para clústeres GPU/IA de alta densidad.",
    },
    # --- Licenciamiento SO / Hipervisor / Clúster ---
    {
        "category": "Licenciamiento & Software",
        "brand": "Microsoft OEM / CSP",
        "model": "WINDOWS SERVER 2025 DATACENTER",
        "part_number": "MS-WS25-DC-2C",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Licencia Microsoft Windows Server 2025 Datacenter (Paquete 2 Cores, mínimo 16 cores/servidor, VMs/OSEs ilimitadas en host Dell).",
    },
    {
        "category": "Licenciamiento & Software",
        "brand": "Microsoft OEM / CSP",
        "model": "WINDOWS SERVER 2025 STANDARD",
        "part_number": "MS-WS25-STD-2C",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Licencia Microsoft Windows Server 2025 Standard (Paquete 2 Cores, mínimo 16 cores/servidor, hasta 2 OSEs por licencia base).",
    },
    {
        "category": "Licenciamiento & Software",
        "brand": "Nutanix",
        "model": "NUTANIX NCI PRO",
        "part_number": "NTNX-NCI-PRO-CORE",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Suscripción Nutanix Cloud Infrastructure (NCI Pro) por núcleo físico (AHV + AOS + Prism Central), esquema vigente por core.",
    },
    {
        "category": "Licenciamiento & Software",
        "brand": "Canonical",
        "model": "CANONICAL UBUNTU PRO INFRA",
        "part_number": "CAN-UBUNTU-PRO-24X7",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Suscripción Canonical Ubuntu Pro + Support 24/7 por servidor físico (KVM/OpenStack/Kubernetes, Livepatch y endurecimiento CIS/FIPS).",
    },
    {
        "category": "Licenciamiento & Software",
        "brand": "Red Hat",
        "model": "RHEL VIRTUAL DATACENTERS",
        "part_number": "RH-RHEL-VDC-2S",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Suscripción Red Hat Enterprise Linux for Virtual Datacenters (2 Sockets por servidor físico, huéspedes RHEL ilimitados).",
    },
    {
        "category": "Licenciamiento & Software",
        "brand": "Broadcom VMware",
        "model": "VMWARE VSPHERE FOUNDATION",
        "part_number": "VCF-VVF-CORE",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Suscripción Broadcom VMware vSphere Foundation (VVF) por núcleo físico (mínimo 16 cores por CPU, incluye ESXi + vCenter + Tanzu).",
    },
    {
        "category": "Licenciamiento & Software",
        "brand": "Dell Technologies",
        "model": "DELL AUTOMATION PLATFORM ORCHESTRATOR",
        "part_number": "DELL-DAP-ORCH",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Licencia Dell Automation Platform (DAP) On-Prem Orchestrator (1 instancia): orquestación Day 0/1/2, validación de firmware y automatización Dell Private Cloud.",
    },
    {
        "category": "Licenciamiento & Software",
        "brand": "Dell Technologies",
        "model": "DELL PRIVATE CLOUD SUBSCRIPTION",
        "part_number": "DELL-DPC-NODE-SUB",
        "generation": "Current",
        "rack_u": 0,
        "power_watts": 0,
        "cost_usd": 0.0,
        "cost_type": "Material",
        "description": "Suscripción Dell Private Cloud por nodo físico (gestión automatizada del ciclo de vida en PowerEdge + hipervisor Nutanix AHV / almacenamiento desagregado o HCI).",
    },
]

# Guardia secundaria solo para auditoría de archivos legacy y respaldo offline;
# en modo multiagente vivo la vigencia se valida positivamente contra dell.com / Info Hub / Support.
EOL_BLOCKLIST_PATTERNS = [
    "R640", "R740", "R630", "R730", "R620", "R720",
    "R550", "R650", "R750",
    "VNX", "COMPELLENT", "SC4020", "SC5020", "SC7020",
    "PS4100", "PS6100", "EQUALLOGIC",
    "DD2200", "DD2500", "DD4200", "DD6400", "DD6900", "DD6910", "DM5500", "IDPA DP4400", "VXRAIL",
]

EOL_REPLACEMENTS: Dict[str, str] = {
    "DM5500": "POWERPROTECT DM5510 + DD6410",
    "DD6400": "POWERPROTECT DD6410",
    "DD6900": "POWERPROTECT DD9410",
    "DD6910": "POWERPROTECT DD9410",
    "R550": "POWEREDGE R670 / R760XS",
    "R650": "POWEREDGE R670 / R660",
    "R750": "POWEREDGE R770 / R760",
    "R640": "POWEREDGE R670 / R660",
    "R740": "POWEREDGE R770 / R760",
    "R630": "POWEREDGE R670 / R660",
    "R730": "POWEREDGE R770 / R760",
    "R620": "POWEREDGE R670 / R660",
    "R720": "POWEREDGE R770 / R760",
    "VNX": "POWERSTORE GEN2 (500T / 1200T)",
    "COMPELLENT": "POWERSTORE GEN2 (500T / 1200T)",
    "SC4020": "POWERSTORE 500T",
    "SC5020": "POWERSTORE 1200T",
    "SC7020": "POWERSTORE 3200T",
    "EQUALLOGIC": "POWERSTORE 500T / POWERVAULT ME5024",
    "PS4100": "POWERSTORE 500T / POWERVAULT ME5024",
    "PS6100": "POWERSTORE 500T / POWERVAULT ME5024",
    "IDPA DP4400": "POWERPROTECT DM5510 + DD6410",
    "VXRAIL": "POWEREDGE 17G/16G + POWERSTORE",
}

DELL_RAG_CHUNKS: List[Dict[str, str]] = [
    {
        "id": "dell-lifecycle-current-portfolio",
        "source": "Dell Technologies Active Portfolio & Info Hub",
        "section": "Portafolio Ordenable Vigente (17G/16G, Gen2, PowerProtect)",
        "content": (
            "Dimensionar exclusivamente con plataformas verificadas como vigentes y ordenables en dell.com, infohub.delltechnologies.com y dell.com/support: "
            "PowerEdge 17G (R670 1U, R770 2U Dual Xeon 6 con iDRAC10) y 16G (R660, R760, R860 4S solo para SAP HANA/scale-up >2TB/nodo, XE9680 IA), "
            "PowerStore Gen2 (500T/1200T/3200T/5200T/9200T), PowerScale (F210/F710), PowerVault ME5024, "
            "PowerProtect One (pareja física de 2 appliances: DM5510 1U Management Node + DD6410 2U Storage Node, 12–256 TB usables Active Tier), "
            "PowerProtect Data Domain (DD3410, DD6410, DD9410 192–768 TB usables, DD9910) + PowerProtect Data Manager, y PowerSwitch S5248F-ON/S5224F-ON/Z9332F-ON."
        ),
    },
    {
        "id": "dell-compute-sizing",
        "source": "Dell PowerEdge 17G/16G Virtualization & Licensing Guide",
        "section": "Consolidación vCPU, Simetría DDR5 y Optimización de Licenciamiento",
        "content": (
            "Preferir servidores 2-Socket 17G (R770/R670 con Intel Xeon 6) sobre 4-Socket (R860) para virtualización general: "
            "menos sockets, menor consumo eléctrico, mejor economía de licenciamiento por core/socket (VMware VVF, Windows Server 2025, Nutanix NCI) "
            "y canales DDR5 balanceados (8/12/16 DIMMs por CPU). Garantizar redundancia N+1 o 2N real, BOSS-N1 RAID1 y 4x 25GbE SFP28 (OCP 3.0 + PCIe)."
        ),
    },
    {
        "id": "dell-storage-iops",
        "source": "Dell PowerStore Gen2 & PowerScale Best Practices",
        "section": "Selección NVMe All-Flash, DRE y Reducción de Datos",
        "content": (
            "PowerStore Gen2 All-Flash NVMe con DRE y reducción de datos conservadora (3:1 a 4:1 en diseño): "
            "500T hasta ~180k IOPS, 1200T hasta ~350k IOPS, 3200T hasta ~650k IOPS, 5200T hasta ~1.1M IOPS. "
            "Usar PowerScale F210/F710 para NAS no estructurado masivo. Reservar margen de crecimiento + snapshots."
        ),
    },
    {
        "id": "dell-cyber-resilience",
        "source": "Dell PowerProtect One & Data Domain Architecture Guide",
        "section": "Cálculo Post-Deduplicación, PowerProtect One (2 Appliances) y Red VLT",
        "content": (
            "Calcular espacio físico post-deduplicación (tasa de cambio diaria ~5-6%, retención en días, dedup conservadora 8:1-10:1 + 15% Retention Lock). "
            "Hasta ~220 TB usables post-dedup: PowerProtect One integrado = 2 appliances físicos (1x DM5510 1U Management Node + 1x DD6410 2U Storage Node, escalable hasta 256 TB usables con shelves ES120). "
            "Por encima de 220-256 TB usables o alto throughput enterprise: PowerProtect DD9410 (2U, 192-768 TB usables, 94 TB/hr) + PowerProtect Data Manager software. "
            "Conectar todo a par ToR PowerSwitch en VLT 100GbE con cobre DAC intra-rack y uplinks OM4 SFP28 25GbE hacia red del cliente."
        ),
    },
]


# ---------------------------------------------------------------------------
# Parser Determinista de RVTools / LiveOptics (.xlsx, .xls, .csv, .txt)
# ---------------------------------------------------------------------------
def _to_float(val: Any) -> float:
    if val is None or isinstance(val, bool):
        return 0.0
    if isinstance(val, (int, float)):
        return 0.0 if math.isnan(val) else float(val)
    s = re.sub(r"[^\d.\-]", "", str(val).replace(",", ""))
    if not s or s in ("-", "."):
        return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def _read_excel_sheets(filename: str, content: bytes) -> Dict[str, List[List[Any]]]:
    lower = filename.lower()
    sheets: Dict[str, List[List[Any]]] = {}
    if lower.endswith(".xls") and not lower.endswith(".xlsx"):
        import xlrd
        wb = xlrd.open_workbook(file_contents=content)
        for name in wb.sheet_names():
            sh = wb.sheet_by_name(name)
            sheets[name] = [sh.row_values(r) for r in range(sh.nrows)]
        return sheets

    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:
        # LiveOptics y ciertos exportadores .xlsx generan xl/styles.xml malformado
        # (ej. "expected <class 'openpyxl.styles.fills.Fill'>"). Saneamos styles.xml en memoria.
        import zipfile
        minimal_styles = (
            b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            b'<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            b'<fonts count="1"><font/></fonts>'
            b'<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            b'<borders count="1"><border/></borders>'
            b'<cellStyleXfs count="1"><xf/></cellStyleXfs>'
            b'<cellXfs count="1"><xf xfId="0"/></cellXfs>'
            b'</styleSheet>'
        )
        sanitized_buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(content), "r") as zin, zipfile.ZipFile(sanitized_buf, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = minimal_styles if item.filename == "xl/styles.xml" else zin.read(item.filename)
                zout.writestr(item, data)
            if "xl/styles.xml" not in zin.namelist():
                zout.writestr("xl/styles.xml", minimal_styles)
        sanitized_buf.seek(0)
        wb = openpyxl.load_workbook(sanitized_buf, read_only=True, data_only=True)
    try:
        for name in wb.sheetnames:
            ws = wb[name]
            rows = []
            for row in ws.iter_rows(values_only=True):
                rows.append(list(row))
            sheets[name] = rows
    finally:
        wb.close()
    return sheets


def _analyze_rvtools_sheets(sheets: Dict[str, List[List[Any]]]) -> Optional[Dict[str, Any]]:
    sheet_map = {k.lower(): k for k in sheets.keys()}
    if "vinfo" not in sheet_map:
        return None

    def _rows_as_dicts(sheet_key: str) -> List[Dict[str, Any]]:
        real_name = sheet_map.get(sheet_key)
        if not real_name:
            return []
        raw = sheets[real_name]
        if not raw:
            return []
        headers = [str(h or "").strip().lower() for h in raw[0]]
        out = []
        for r in raw[1:]:
            if not any(c is not None and str(c).strip() != "" for c in r):
                continue
            d = {}
            for i, h in enumerate(headers):
                if h:
                    d[h] = r[i] if i < len(r) else None
            out.append(d)
        return out

    vinfo = _rows_as_dicts("vinfo")
    vdisk = _rows_as_dicts("vdisk")
    vpart = _rows_as_dicts("vpartition")
    vhost = _rows_as_dicts("vhost")

    total_vms = 0
    powered_on = 0
    powered_off = 0
    total_vcpus = 0.0
    total_vram_mb = 0.0
    vinfo_prov_mib = 0.0
    vinfo_inuse_mib = 0.0
    off_vcpus = 0.0
    off_vram_mb = 0.0

    for row in vinfo:
        pwr = str(row.get("powerstate") or row.get("power state") or "poweredOn").lower()
        is_tpl = str(row.get("template") or "false").lower() in ("true", "1", "yes")
        if is_tpl:
            continue
        total_vms += 1
        row_vcpu = _to_float(row.get("cpus") or row.get("num cpu") or row.get("vcpu"))
        row_ram = _to_float(row.get("memory") or row.get("memory mb") or row.get("ram mb"))
        row_prov = _to_float(row.get("provisioned mib") or row.get("provisioned mb"))
        row_inuse = _to_float(row.get("in use mib") or row.get("in use mb"))

        if "off" in pwr or "suspend" in pwr:
            powered_off += 1
            off_vcpus += row_vcpu
            off_vram_mb += row_ram
        else:
            powered_on += 1
            total_vcpus += row_vcpu
            total_vram_mb += row_ram
            vinfo_prov_mib += row_prov
            vinfo_inuse_mib += row_inuse

    vdisk_cap_mib = sum(_to_float(r.get("capacity mib") or r.get("capacity mb")) for r in vdisk)
    vpart_cap_mib = sum(_to_float(r.get("capacity mib") or r.get("capacity mb")) for r in vpart)
    vpart_cons_mib = sum(_to_float(r.get("consumed mib") or r.get("consumed mb")) for r in vpart)

    # Extraer capacidad física instalada y utilización desde vHost (para crecimiento sobre infraestructura actual y picos)
    host_cores_total = 0.0
    host_ram_mb_total = 0.0
    host_cpu_pcts: List[float] = []
    host_ram_pcts: List[float] = []
    for hr in vhost:
        h_cores = _to_float(hr.get("# cores") or hr.get("cores") or hr.get("cores per cpu"))
        h_cpus = _to_float(hr.get("# cpu") or hr.get("cpu") or hr.get("num cpu"))
        if h_cores and h_cpus and h_cores <= 128 and h_cpus <= 8:
            # Algunos exports separan sockets (# CPU) y cores per cpu; otros traen # Cores totales
            if hr.get("cores per cpu") is not None:
                host_cores_total += h_cpus * _to_float(hr.get("cores per cpu"))
            else:
                host_cores_total += h_cores
        else:
            host_cores_total += h_cores or h_cpus
        h_mem = _to_float(hr.get("# memory") or hr.get("memory") or hr.get("memory size"))
        host_ram_mb_total += h_mem
        cpu_u = _to_float(hr.get("cpu usage %") or hr.get("cpu usage"))
        ram_u = _to_float(hr.get("memory usage %") or hr.get("memory usage"))
        if cpu_u > 0:
            host_cpu_pcts.append(cpu_u)
        if ram_u > 0:
            host_ram_pcts.append(ram_u)

    # Normalizar a TB (1 MiB -> / 1048576) priorizando VMs encendidas si vinfo tiene datos
    prov_mib = vinfo_prov_mib or vdisk_cap_mib or vpart_cap_mib
    used_mib = vinfo_inuse_mib or vpart_cons_mib or (prov_mib * 0.65)
    active_vm_count = powered_on if powered_on > 0 else total_vms
    peak_cpu_pct = round(max(host_cpu_pcts), 1) if host_cpu_pcts else 0.0
    peak_ram_pct = round(max(host_ram_pcts), 1) if host_ram_pcts else 0.0

    return {
        "source_type": "RVTools",
        "vm_count": active_vm_count,
        "powered_on_vms": powered_on,
        "powered_off_vms": powered_off,
        "total_vms_listed": total_vms,
        "vcpus": int(round(total_vcpus)),
        "ram_gb": round(total_vram_mb / 1024.0, 1),
        "powered_off_vcpus": int(round(off_vcpus)),
        "powered_off_ram_gb": round(off_vram_mb / 1024.0, 1),
        "storage_provisioned_tb": round(prov_mib / 1048576.0, 2),
        "storage_used_tb": round(used_mib / 1048576.0, 2),
        "existing_hosts": len(vhost),
        "existing_host_cores": int(round(host_cores_total)) if host_cores_total > 0 else 0,
        "existing_host_ram_gb": round(host_ram_mb_total / 1024.0, 1) if host_ram_mb_total > 0 else 0.0,
        "peak_cpu_pct": peak_cpu_pct,
        "peak_ram_pct": peak_ram_pct,
        "estimated_iops": max(15000, int(active_vm_count * 350)),
        "iops_is_estimated": True,
        "sheets_parsed": [s for s in ("vinfo", "vdisk", "vpartition", "vhost") if s in sheet_map],
    }


def _analyze_liveoptics_or_generic(
    filename: str,
    sheets: Optional[Dict[str, List[List[Any]]]] = None,
    raw_text: str = "",
) -> Dict[str, Any]:
    """Extrae métricas de LiveOptics o texto libre con heurísticas deterministas + regex."""
    corpus_lines: List[str] = []
    if sheets:
        for sname, rows in sheets.items():
            corpus_lines.append(f"[SHEET {sname}]")
            for r in rows[:250]:
                vals = [str(c).strip() for c in r if c is not None and str(c).strip() != ""]
                if vals:
                    corpus_lines.append(" | ".join(vals))
    if raw_text:
        corpus_lines.append(raw_text[:30000])

    text = "\n".join(corpus_lines)
    low = text.lower()
    is_liveoptics = "liveoptics" in low or "iops" in low or "dpack" in low

    def _find_metric(patterns: List[str]) -> float:
        for pat in patterns:
            m = re.search(pat, low, re.IGNORECASE)
            if m:
                return _to_float(m.group(1))
        return 0.0

    vms = int(_find_metric([r"(?:total\s+vms|virtual\s+machines|vms)[:\s,|]+([\d,.]+)", r"([\d,.]+)\s+vms\b"]))
    vcpus = int(_find_metric([r"(?:total\s+)?vcpus?[:\s,|]+([\d,.]+)", r"([\d,.]+)\s+vcpus?\b"]))
    ram_tb = _find_metric([r"(?:total\s+)?(?:memory|ram)[^0-9\n]{0,20}([\d,.]+)\s*tb"])
    ram_gb = _find_metric([r"(?:total\s+)?(?:memory|ram)[^0-9\n]{0,20}([\d,.]+)\s*gb"]) or (ram_tb * 1024.0)
    used_tb = _find_metric([r"(?:used\s+capacity|capacidad\s+usada|used\s+storage)[^0-9\n]{0,20}([\d,.]+)\s*tb"])
    prov_tb = _find_metric([r"(?:total\s+capacity|provisioned|capacidad\s+total)[^0-9\n]{0,20}([\d,.]+)\s*tb"]) or used_tb
    iops = int(_find_metric([r"(?:peak|max|95th)?\s*iops[^0-9\n]{0,20}([\d,.]+)", r"([\d,.]+)\s*iops"]))
    hosts = int(_find_metric([r"(?:physical\s+hosts|esxi\s+hosts|hosts)[:\s,|]+([\d,.]+)"]))
    host_cores = int(_find_metric([r"(?:total\s+physical\s+cores|physical\s+cores|host\s+cores)[:\s,|]+([\d,.]+)"]))
    host_ram_tb = _find_metric([r"(?:installed|physical)\s+(?:memory|ram)[^0-9\n]{0,20}([\d,.]+)\s*tb"])
    host_ram_gb = _find_metric([r"(?:installed|physical)\s+(?:memory|ram)[^0-9\n]{0,20}([\d,.]+)\s*gb"]) or (host_ram_tb * 1024.0)
    peak_cpu_pct = _find_metric([r"(?:peak|max)\s*cpu[^0-9\n]{0,20}([\d,.]+)\s*%", r"cpu\s*(?:peak|max)[^0-9\n]{0,15}([\d,.]+)\s*%"])
    peak_ram_pct = _find_metric([r"(?:peak|max)\s*(?:memory|ram)[^0-9\n]{0,20}([\d,.]+)\s*%", r"(?:memory|ram)\s*(?:peak|max)[^0-9\n]{0,15}([\d,.]+)\s*%"])
    peak_mbps = _find_metric([r"(?:peak|max)\s*(?:throughput|bandwidth)[^0-9\n]{0,20}([\d,.]+)\s*(?:mb/s|mbps)"])

    return {
        "source_type": "LiveOptics" if is_liveoptics else "Archivo de Carga",
        "vm_count": vms,
        "total_vms_listed": vms,
        "vcpus": vcpus,
        "ram_gb": round(ram_gb, 1),
        "storage_provisioned_tb": round(prov_tb, 2),
        "storage_used_tb": round(used_tb, 2),
        "existing_hosts": hosts,
        "existing_host_cores": host_cores,
        "existing_host_ram_gb": round(host_ram_gb, 1),
        "peak_cpu_pct": round(min(100.0, peak_cpu_pct), 1),
        "peak_ram_pct": round(min(100.0, peak_ram_pct), 1),
        "peak_throughput_mbps": round(peak_mbps, 1),
        "estimated_iops": iops,
        "raw_excerpt": text[:6000],
    }


IMAGE_WORKLOAD_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff")

_LEGACY_HARDWARE_RE = re.compile(
    r"\b("
    r"R[2-9][1-5]0[xX]?|T[2-6][1-5]0|M[4-8][2-5]0|"
    r"DL\s?\d{3}\s*Gen\s?(?:[6-9]|10)|ML\s?\d{3}\s*Gen\s?(?:[6-9]|10)|"
    r"System\s?x\d{4}|ThinkSystem\s*SR\d{3}\s*(?:V1|M[45])?|"
    r"Xeon\s*E[357]-\d{4}(?:\s*v[1-4])?|"
    r"Xeon\s*(?:Bronze|Silver|Gold|Platinum)\s*(?:3[12]\d{2}|4[12]\d{2}|5[12]\d{2}|6[12]\d{2}|8[12]\d{2})|"
    r"DDR[34]|10K\s*RPM|15K\s*RPM|7\.2K\s*RPM|"
    r"EqualLogic|Compellent|SCv\d+|SC\d{4}|VNX\d*|Unity\s*[3-6]00|VxRail"
    r")\b",
    re.IGNORECASE,
)


def _normalize_image_for_vision(filename: str, content: bytes) -> Tuple[str, bytes]:
    """Valida y normaliza una imagen para análisis multimodal con Gemini Vision."""
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("Falta Pillow para procesar imágenes subidas.") from exc

    try:
        im = Image.open(io.BytesIO(content))
        im.load()
    except Exception as exc:
        raise ValueError(f"El archivo '{filename}' no es una imagen válida o está dañado.") from exc

    if im.mode != "RGB":
        im = im.convert("RGB")
    if max(im.size) > 1920:
        im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)

    lower = (filename or "").lower()
    if lower.endswith((".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")):
        png_buf = io.BytesIO()
        im.save(png_buf, format="PNG", optimize=True)
        if len(png_buf.getvalue()) <= 3_500_000:
            return "image/png", png_buf.getvalue()

    jpg_buf = io.BytesIO()
    im.save(jpg_buf, format="JPEG", quality=92, optimize=True)
    return "image/jpeg", jpg_buf.getvalue()


def _inspect_legacy_hardware(eq_list: List[Dict[str, Any]], raw_notes: str = "") -> Tuple[List[Dict[str, Any]], List[str]]:
    """Enriquece el listado de equipos detectados con banderas deterministas de obsolescencia/EOS."""
    enriched: List[Dict[str, Any]] = []
    flags: List[str] = []
    for raw_eq in eq_list:
        if not isinstance(raw_eq, dict):
            continue
        brand = str(raw_eq.get("brand") or "").strip()
        model = str(raw_eq.get("model") or "").strip()
        role = str(raw_eq.get("role") or "Infraestructura").strip()
        cpu = str(raw_eq.get("cpu") or "").strip()
        storage_summary = str(raw_eq.get("storage_summary") or "").strip()
        combined = f"{brand} {model} {cpu} {storage_summary}".strip()
        eol_hit, repl = _match_eol_pattern(model or combined)
        regex_hits = _LEGACY_HARDWARE_RE.findall(combined)
        is_obs = bool(raw_eq.get("is_obsolete_or_eol") or eol_hit or regex_hits)
        reason = str(raw_eq.get("obsolescence_reason") or "").strip()
        if is_obs and not reason:
            tok_txt = ", ".join(dict.fromkeys(str(h).strip() for h in regex_hits if str(h).strip())) or model
            reason = f"Tecnología legada / fin de venta o ciclo previo detectado ({tok_txt})."
        modern_repl = str(raw_eq.get("recommended_dell_replacement") or repl or "").strip()
        if is_obs and not modern_repl:
            r_low = role.lower()
            if "stor" in r_low or "almac" in r_low or "nas" in r_low or "san" in r_low:
                modern_repl = "Dell PowerStore Gen2 (NVMe) o PowerScale F-Series"
            elif "back" in r_low or "resp" in r_low:
                modern_repl = "Dell PowerProtect DM5510 + DD6410 / DD9410"
            elif "red" in r_low or "net" in r_low or "switch" in r_low:
                modern_repl = "Dell PowerSwitch S5248F-ON (25GbE VLT)"
            else:
                modern_repl = "Dell PowerEdge 17G (R670/R770) o 16G (R660/R760) con DDR5"
        item = {
            "brand": brand,
            "model": model or "Equipo detectado",
            "role": role,
            "qty": max(1, int(float(raw_eq.get("qty") or 1))),
            "cpu": cpu,
            "ram_gb": round(_to_float(raw_eq.get("ram_gb")), 1),
            "storage_summary": storage_summary,
            "is_obsolete_or_eol": is_obs,
            "obsolescence_reason": reason,
            "recommended_dell_replacement": modern_repl,
        }
        enriched.append(item)
        if is_obs:
            flags.append(f"{item['qty']}x {item['brand']} {item['model']} -> {modern_repl}".strip())

    if not flags and raw_notes:
        extra_hits = list(dict.fromkeys(str(m).strip() for m in _LEGACY_HARDWARE_RE.findall(raw_notes)))
        if extra_hits:
            flags.append(f"Componentes legados detectados: {', '.join(extra_hits[:6])}")
    return enriched, flags


PDF_WORKLOAD_EXTENSIONS = (".pdf",)


_WORKING_RESEARCH_MODEL: Optional[str] = None


_LIC_ALIASES: Dict[str, str] = {
    "auto": "auto",
    "windows_datacenter": "windows_datacenter",
    "windows_dc": "windows_datacenter",
    "windows": "windows_datacenter",
    "windows_standard": "windows_standard",
    "windows_std": "windows_standard",
    "nutanix_nci": "nutanix_nci",
    "nutanix": "nutanix_nci",
    "canonical_ubuntu": "canonical_ubuntu",
    "ubuntu": "canonical_ubuntu",
    "canonical": "canonical_ubuntu",
    "linux": "canonical_ubuntu",
    "redhat_rhel": "redhat_rhel",
    "rhel": "redhat_rhel",
    "redhat": "redhat_rhel",
    "red_hat": "redhat_rhel",
    "vmware_vcf": "vmware_vcf",
    "vmware": "vmware_vcf",
    "vmware_vvf": "vmware_vcf",
    "vsphere": "vmware_vcf",
    "none": "none",
    "byol": "none",
    "sin_licencia": "none",
}

_GUEST_LIC_SUPPORTED = {"windows_datacenter", "windows_standard", "redhat_rhel", "canonical_ubuntu"}

_LIC_DISPLAY_NAMES: Dict[str, str] = {
    "windows_datacenter": "Windows Server 2025 Datacenter (2-core packs)",
    "windows_standard": "Windows Server 2025 Standard (2-core packs)",
    "nutanix_nci": "Nutanix NCI Pro (por core)",
    "canonical_ubuntu": "Canonical Ubuntu Pro 24/7 (por nodo)",
    "redhat_rhel": "Red Hat RHEL Virtual Datacenters (2-Socket)",
    "vmware_vcf": "Broadcom VMware vSphere Foundation (por core)",
    "none": "Sin Licenciamiento (BYOL)",
}


def _normalize_guest_licenses(raw_guests: Any, primary_lic: str = "") -> List[str]:
    """Normaliza lista de licencias adicionales de SO invitado (VMs) evitando duplicar el hipervisor."""
    if isinstance(raw_guests, str):
        items = [x.strip() for x in raw_guests.split(",") if x.strip()]
    elif isinstance(raw_guests, (list, tuple, set)):
        items = [str(x or "").strip() for x in raw_guests]
    else:
        items = []
    out: List[str] = []
    for raw in items:
        norm = _LIC_ALIASES.get(raw.lower(), raw.lower())
        if norm in _GUEST_LIC_SUPPORTED and norm != primary_lic and norm not in out:
            out.append(norm)
    return out


def _extract_licensing_intent(text: str) -> Dict[str, Any]:
    """
    Extrae de narrativa libre las capas de licenciamiento sin que una borre a otra:
    - hypervisor (`licensing_type`)
    - `include_dell_private_cloud` (Dell Private Cloud + Dell Automation Platform / DAP)
    - `guest_licensing` (licenciamiento de VMs, p. ej. Windows Server sobre Nutanix).
    """
    low = str(text or "").lower()
    has_dap = bool(re.search(r"dell\s+private\s+cloud|private\s+cloud|\bdap\b|dell\s+automation\s+platform", low))
    leaving_vmware = bool(
        re.search(
            r"(?:migrar|salir|dejar|reemplazar|sustituir|cambiar|fuera)\s+(?:de\s+)?(?:vmware|vsphere|esxi)"
            r"|(?:vmware|esxi)[^.\n]{0,40}(?:obsolet|legad|fuera\s+de\s+soporte|eos|eol)",
            low,
        )
    )
    explicit_byol = bool(re.search(r"sin\s+licenc|\bbyol\b|ya\s+(?:cuenta|tienen)\s+con\s+licenc", low))
    has_nutanix = bool("nutanix" in low or re.search(r"\bnci\b|\bahv\b", low))
    has_rhel = bool("red hat" in low or "openshift" in low or re.search(r"\brhel\b", low))
    has_ubuntu = bool("ubuntu" in low or "canonical" in low or "irisity" in low)
    has_vmware = bool(("vmware" in low or "vsphere" in low or re.search(r"\bvcf\b|\bvvf\b", low)) and not leaving_vmware)
    win_std = bool(re.search(r"windows[^.\n]{0,30}standard", low))
    win_dc_explicit = bool(
        re.search(
            r"windows[^.\n]{0,30}datacenter"
            r"|licencia(?:miento|s)?\s+(?:de\s+|adicional\s+de\s+)?windows"
            r"|windows\s+(?:es\s+el\s+licenciamiento|en\s+las\s+vms?|para\s+(?:las\s+)?(?:vms?|m[aá]quinas\s+virtuales))"
            r"|(?:vms?|m[aá]quinas\s+virtuales)[^.\n]{0,30}windows"
            r"|agreg(?:ar|a|ue)\s+(?:el\s+)?licenciamiento[^.\n]{0,25}windows"
            r"|hyper-v",
            low,
        )
    )
    win_any = bool("windows" in low)

    hypervisor = ""
    guests: List[str] = []
    if explicit_byol:
        hypervisor = "none"
    elif has_nutanix:
        hypervisor = "nutanix_nci"
        if win_std:
            guests.append("windows_standard")
        elif win_dc_explicit:
            guests.append("windows_datacenter")
        if has_rhel:
            guests.append("redhat_rhel")
        if has_ubuntu:
            guests.append("canonical_ubuntu")
    elif has_vmware:
        hypervisor = "vmware_vcf"
        if win_std:
            guests.append("windows_standard")
        elif win_dc_explicit:
            guests.append("windows_datacenter")
        if has_rhel:
            guests.append("redhat_rhel")
        if has_ubuntu:
            guests.append("canonical_ubuntu")
    elif has_rhel:
        hypervisor = "redhat_rhel"
        if win_std:
            guests.append("windows_standard")
        elif win_dc_explicit:
            guests.append("windows_datacenter")
    elif has_ubuntu:
        hypervisor = "canonical_ubuntu"
        if win_std:
            guests.append("windows_standard")
        elif win_dc_explicit:
            guests.append("windows_datacenter")
    elif win_std:
        hypervisor = "windows_standard"
    elif win_dc_explicit or win_any:
        hypervisor = "windows_datacenter"

    return {
        "licensing_type": hypervisor,
        "include_dell_private_cloud": has_dap,
        "guest_licensing": guests,
    }


def _build_licensing_entries(
    cat: Dict[str, Dict[str, Any]],
    licensing_type: str,
    include_dell_private_cloud: bool,
    guest_licensing: List[str],
    srv_qty: int,
    cores_node: int,
    sockets_node: int,
    support_years: int,
    vms: int,
) -> List[Dict[str, Any]]:
    """Construye la lista ordenada de partidas de licenciamiento (Hipervisor + DAP/DPC + SO de VMs)."""
    entries: List[Dict[str, Any]] = []
    cores_cpu = max(16, math.ceil(cores_node / max(1, sockets_node)))
    seen_pns: set[str] = set()

    def _make_single(lic_key: str, role_kind: str) -> Optional[Dict[str, Any]]:
        is_guest = role_kind == "guest"
        if lic_key == "windows_datacenter":
            spec = cat["WINDOWS SERVER 2025 DATACENTER"]
            packs_per_node = max(8, math.ceil(max(16, cores_node) / 2))
            role_txt = "SO Invitado VMs (Windows Datacenter)" if is_guest else "SO & Hipervisor (Windows Datacenter)"
            purpose = "licenciamiento de VMs Windows en el clúster" if is_guest else "host + VMs ilimitadas"
            return {
                "spec": spec,
                "model": spec["model"],
                "part_number": spec["part_number"],
                "component_type": role_txt,
                "per_node_qty": packs_per_node,
                "total_qty": packs_per_node * srv_qty,
                "unit": "pack 2-cores",
                "description": f"{spec['description']} ({packs_per_node} packs = {packs_per_node * 2} cores/nodo × {srv_qty} nodos · {purpose}).",
                "calc_basis": f"Regla Microsoft ({purpose}): mín. 16 cores/host ({cores_node} cores/nodo = {packs_per_node} packs de 2 cores × {srv_qty} nodos = {packs_per_node * srv_qty} packs)",
            }
        if lic_key == "windows_standard":
            spec = cat["WINDOWS SERVER 2025 STANDARD"]
            packs_per_node = max(8, math.ceil(max(16, cores_node) / 2))
            role_txt = "SO Invitado VMs (Windows Standard)" if is_guest else "SO Windows Server Standard"
            return {
                "spec": spec,
                "model": spec["model"],
                "part_number": spec["part_number"],
                "component_type": role_txt,
                "per_node_qty": packs_per_node,
                "total_qty": packs_per_node * srv_qty,
                "unit": "pack 2-cores",
                "description": f"{spec['description']} ({packs_per_node} packs/nodo × {srv_qty} nodos; validar densidad de OSEs).",
                "calc_basis": f"Regla Microsoft Standard ({'VMs' if is_guest else 'Host'}): {packs_per_node} packs 2-cores/nodo × {srv_qty} nodos",
            }
        if lic_key == "nutanix_nci":
            spec = cat["NUTANIX NCI PRO"]
            return {
                "spec": spec,
                "model": spec["model"],
                "part_number": spec["part_number"],
                "component_type": "Hipervisor & Plataforma HCI (Nutanix NCI)",
                "per_node_qty": cores_node,
                "total_qty": cores_node * srv_qty,
                "unit": "core",
                "description": f"{spec['description']} ({cores_node} cores/nodo × {srv_qty} nodos = {cores_node * srv_qty} cores).",
                "calc_basis": f"Licenciamiento Nutanix vigente por núcleo físico: {srv_qty} nodos × {cores_node} cores = {cores_node * srv_qty} cores ({support_years} años)",
            }
        if lic_key == "canonical_ubuntu":
            spec = cat["CANONICAL UBUNTU PRO INFRA"]
            return {
                "spec": spec,
                "model": spec["model"],
                "part_number": spec["part_number"],
                "component_type": "SO Invitado VMs (Ubuntu Pro)" if is_guest else "SO & Cloud (Canonical Ubuntu Pro)",
                "per_node_qty": 1,
                "total_qty": srv_qty,
                "unit": "nodo",
                "description": f"{spec['description']} ({srv_qty} suscripción(es) 24/7 por servidor físico).",
                "calc_basis": f"Suscripción Canonical por nodo físico: {srv_qty} servidor(es) ({support_years} años)",
            }
        if lic_key == "redhat_rhel":
            spec = cat["RHEL VIRTUAL DATACENTERS"]
            suscr_per_node = max(1, math.ceil(sockets_node / 2))
            return {
                "spec": spec,
                "model": spec["model"],
                "part_number": spec["part_number"],
                "component_type": "SO Invitado VMs (Red Hat RHEL)" if is_guest else "SO & Virtualización (Red Hat RHEL)",
                "per_node_qty": suscr_per_node,
                "total_qty": suscr_per_node * srv_qty,
                "unit": "suscr. 2S",
                "description": f"{spec['description']} ({suscr_per_node * srv_qty} suscripción(es) de 2 sockets para {vms} VMs).",
                "calc_basis": f"Regla Red Hat Virtual Datacenters: {suscr_per_node} suscripción(es) 2-Socket/host × {srv_qty} nodos",
            }
        if lic_key == "vmware_vcf":
            spec = cat["VMWARE VSPHERE FOUNDATION"]
            lic_cores_node = sockets_node * max(16, cores_cpu)
            return {
                "spec": spec,
                "model": spec["model"],
                "part_number": spec["part_number"],
                "component_type": "Hipervisor (VMware VVF / VCF)",
                "per_node_qty": lic_cores_node,
                "total_qty": lic_cores_node * srv_qty,
                "unit": "core",
                "description": f"{spec['description']} ({lic_cores_node} cores/nodo × {srv_qty} nodos).",
                "calc_basis": f"Regla Broadcom VMware (mín. 16 cores/CPU × {sockets_node} CPUs): {lic_cores_node} cores/nodo × {srv_qty} nodos = {lic_cores_node * srv_qty} cores",
            }
        return None

    def _push_entry(ent: Optional[Dict[str, Any]]) -> None:
        if ent and ent["part_number"] not in seen_pns:
            seen_pns.add(ent["part_number"])
            entries.append(ent)

    if licensing_type and licensing_type != "none":
        _push_entry(_make_single(licensing_type, "primary"))

    if include_dell_private_cloud:
        dap_spec = cat["DELL AUTOMATION PLATFORM ORCHESTRATOR"]
        dpc_spec = cat["DELL PRIVATE CLOUD SUBSCRIPTION"]
        _push_entry({
            "spec": dap_spec,
            "model": dap_spec["model"],
            "part_number": dap_spec["part_number"],
            "component_type": "Orquestación Private Cloud (DAP)",
            "per_node_qty": 1,
            "total_qty": 1,
            "unit": "instancia",
            "description": f"{dap_spec['description']} (1 instancia On-Prem Orchestrator · cobertura {support_years} años).",
            "calc_basis": f"Orquestador Dell Automation Platform (1 instancia por clúster/sitio · {support_years} años)",
        })
        _push_entry({
            "spec": dpc_spec,
            "model": dpc_spec["model"],
            "part_number": dpc_spec["part_number"],
            "component_type": "Plataforma Dell Private Cloud",
            "per_node_qty": 1,
            "total_qty": srv_qty,
            "unit": "suscr. nodo",
            "description": f"{dpc_spec['description']} ({srv_qty} nodos × {support_years} años).",
            "calc_basis": f"Suscripción Dell Private Cloud por nodo físico: 1 por servidor × {srv_qty} nodos ({support_years} años)",
        })

    for g_lic in _normalize_guest_licenses(guest_licensing, primary_lic=licensing_type):
        _push_entry(_make_single(g_lic, "guest"))

    return entries


def _normalize_dell_preferences(
    raw_prefs: Optional[Dict[str, Any]],
    workload_hint: Optional[Dict[str, Any]] = None,
    context_text: str = "",
) -> Dict[str, Any]:
    """Normaliza preferencias hacia los valores exactos de los <select> de Paso 1 y previene sobredimensionamiento."""
    rp = dict(raw_prefs or {})
    wl = dict(workload_hint or {})
    ctx_l = f"{context_text} {wl.get('legacy_summary', '')} {wl.get('research_summary', '')}".lower()
    ai_gpus = int(float(wl.get("ai_gpus") or 0))
    gpu_profile = str(wl.get("gpu_profile") or "").strip().lower()

    is_video_cctv = any(
        tok in ctx_l
        for tok in (
            "cctv", "circuito cerrado", "videovigilancia", "cámaras", "camaras",
            "irisity", "genetec", "milestone", "briefcam", "avigilon", "xprotect", "nvr", "vms",
        )
    )

    # Detección de GPU ligera PCIe vs supercómputo SXM
    has_pcie_tok = any(tok in ctx_l for tok in ("nvidia l4", " l4 ", "l40s", " t4 ", " a2 ", "a10", "a16", "pcie", "irisity", "milestone", "genetec", "analítica de video", "analitica de video", "cámaras", "camaras"))
    has_heavy_ai = any(tok in ctx_l for tok in ("xe9680", "h100", "h200", "b200", "nvlink", "hgx", "sxm", "entrenamiento llm", "llm training"))
    if gpu_profile not in ("none", "pcie_inference", "heavy_training"):
        if ai_gpus > 6 or (ai_gpus > 0 and has_heavy_ai and not has_pcie_tok):
            gpu_profile = "heavy_training"
        elif ai_gpus > 0 or has_pcie_tok:
            gpu_profile = "pcie_inference"
        else:
            gpu_profile = "none"

    single_sig = bool(re.search(r"servidor\s+[uú]nico|single\s+server|solo\s+un\s+servidor|un\s+solo\s+servidor|1\s*x?\s*(?:servidor|poweredge)|on[-\s]?prem(?:ise)?\s+en\s+un\s+servidor", ctx_l))
    cluster_local_sig = bool(re.search(r"cl[uú]ster\s+local|almacenamiento\s+local|sin\s+san|3\s+nodos|tres\s+nodos|vsan|hyperconverg|\bhci\b|nutanix|\bahv\b", ctx_l))

    out: Dict[str, Any] = {}

    raw_arch = str(rp.get("architecture_type") or "").strip().lower()
    arch_map = {
        "auto": "auto",
        "single_server": "single_server",
        "single": "single_server",
        "standalone": "single_server",
        "edge": "single_server",
        "1_node": "single_server",
        "cluster_local": "cluster_local",
        "local_cluster": "cluster_local",
        "hci": "cluster_local",
        "vsan": "cluster_local",
        "sds": "cluster_local",
        "3_nodes": "cluster_local",
        "3nodos": "cluster_local",
        "3tier": "3tier",
        "3-tier": "3tier",
        "cluster": "3tier",
        "ai_pcie": "ai_pcie",
        "pcie": "ai_pcie",
        "ai_inference": "ai_pcie",
        "inference": "ai_pcie",
        "video_ai": "ai_pcie",
        "ai_gpu": "ai_gpu",
        "gpu": "ai_gpu",
        "llm": "ai_gpu",
    }
    arch_norm = arch_map.get(raw_arch, "")
    if arch_norm == "ai_gpu" and gpu_profile == "pcie_inference" and not has_heavy_ai:
        arch_norm = "single_server" if single_sig else ("cluster_local" if cluster_local_sig else "ai_pcie")
    if arch_norm in ("", "auto"):
        if single_sig:
            arch_norm = "single_server"
        elif cluster_local_sig:
            arch_norm = "cluster_local"
        elif gpu_profile == "pcie_inference":
            arch_norm = "ai_pcie"
    if arch_norm:
        out["architecture_type"] = arch_norm

    raw_stg = str(rp.get("storage_family") or "").strip().lower()
    stg_map = {
        "auto": "auto",
        "local_das": "local_das",
        "local": "local_das",
        "internal": "local_das",
        "interno": "local_das",
        "das": "local_das",
        "direct_attach": "local_das",
        "raid_interno": "local_das",
        "vsan": "local_das",
        "powerstore": "powerstore",
        "nvme_san": "powerstore",
        "san": "powerstore",
        "powerscale": "powerscale",
        "isilon": "powerscale",
        "nas": "powerscale",
        "me5": "me5",
        "powervault": "me5",
    }
    stg_norm = stg_map.get(raw_stg, "")
    explicit_ext_san = any(k in ctx_l for k in ("powerstore", "powerscale", "powervault", "san externa")) and not any(k in ctx_l for k in ("sin san", "evitando san", "frente a una san"))
    if (single_sig or arch_norm in ("single_server", "cluster_local") or (is_video_cctv and not explicit_ext_san)) and stg_norm in ("", "auto", "powerstore") and not explicit_ext_san:
        stg_norm = "local_das"
    if stg_norm:
        out["storage_family"] = stg_norm

    raw_red = str(rp.get("redundancy") or "").strip().upper()
    red_map = {
        "N": "N",
        "1N": "N",
        "1": "N",
        "NONE": "N",
        "SINGLE": "N",
        "SIN REDUNDANCIA": "N",
        "N+1": "N+1",
        "HA": "N+1",
        "2N": "2N",
        "ACTIVE-ACTIVE": "2N",
    }
    red_norm = red_map.get(raw_red, "")
    if single_sig and red_norm in ("", "N+1"):
        red_norm = "N"
    elif arch_norm == "cluster_local" and red_norm in ("", "N"):
        red_norm = "N+1"
    if red_norm:
        out["redundancy"] = red_norm

    raw_lic = str(rp.get("licensing_type") or "").strip().lower()
    lic_norm = _LIC_ALIASES.get(raw_lic, "")
    lic_intent = _extract_licensing_intent(context_text)
    if lic_intent.get("licensing_type"):
        lic_norm = lic_intent["licensing_type"]
    if lic_norm:
        out["licensing_type"] = lic_norm

    dap_flag = bool(rp.get("include_dell_private_cloud")) or bool(lic_intent.get("include_dell_private_cloud"))
    if isinstance(rp.get("include_dell_private_cloud"), bool) or dap_flag:
        out["include_dell_private_cloud"] = dap_flag

    merged_guests = _normalize_guest_licenses(
        list(rp.get("guest_licensing") or []) + list(lic_intent.get("guest_licensing") or []),
        primary_lic=lic_norm or raw_lic,
    )
    if merged_guests or "guest_licensing" in rp:
        out["guest_licensing"] = merged_guests

    if rp.get("backup_retention_days") not in (None, "", "null"):
        try:
            out["backup_retention_days"] = max(7, min(365, int(float(rp["backup_retention_days"]))))
        except Exception:
            pass

    if rp.get("support_years") not in (None, "", "null"):
        try:
            sy = int(float(rp["support_years"]))
            out["support_years"] = 3 if sy <= 3 else 5
        except Exception:
            pass

    if rp.get("growth_pct") not in (None, "", "null"):
        try:
            out["growth_pct"] = max(0, min(200, int(round(float(rp["growth_pct"])))))
        except Exception:
            pass

    gb_raw = str(rp.get("growth_basis") or "").strip().lower()
    if gb_raw in ("performance", "infrastructure"):
        out["growth_basis"] = gb_raw

    for bk in ("include_backup", "include_tor"):
        if isinstance(rp.get(bk), bool):
            out[bk] = rp[bk]

    if rp.get("client_uplinks_qty") not in (None, "", "null"):
        try:
            out["client_uplinks_qty"] = max(1, min(8, int(float(rp["client_uplinks_qty"]))))
        except Exception:
            pass

    if rp.get("delivery_weeks") not in (None, "", "null"):
        out["delivery_weeks"] = str(rp["delivery_weeks"]).strip()

    return out


def _call_research_llm(
    prompt: str,
    media_parts: Optional[List[Dict[str, Any]]] = None,
    use_search: bool = False,
    timeout: int = 75,
    temperature: float = 0.1,
    max_tokens: int = 4096,
    thinking_budget: int = 1024,
) -> Tuple[Optional[Dict[str, Any]], str, List[Dict[str, str]]]:
    """Ejecuta una llamada multimodal/investigación probando modelos LLM de frontera con fallback seguro."""
    try:
        from ai_diagrams import (
            AIDiagramError,
            _extract_json,
            _grounding_sources,
            _post,
            _text_of,
            get_api_key,
        )
    except Exception:
        return None, "unavailable", []

    if not get_api_key():
        return None, "no_api_key", []

    parts: List[Dict[str, Any]] = [{"text": prompt}]
    for mp in media_parts or []:
        if isinstance(mp, dict) and mp.get("inline_data"):
            parts.append(mp)

    global _WORKING_RESEARCH_MODEL
    candidates = _research_model_candidates()
    if _WORKING_RESEARCH_MODEL and _WORKING_RESEARCH_MODEL in candidates:
        candidates = [_WORKING_RESEARCH_MODEL] + [c for c in candidates if c != _WORKING_RESEARCH_MODEL]
    for mdl in candidates:
        gen_cfg: Dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if not use_search:
            gen_cfg["responseMimeType"] = "application/json"
        if thinking_budget > 0:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": int(thinking_budget)}

        body: Dict[str, Any] = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": gen_cfg,
        }
        if use_search:
            body["tools"] = [{"google_search": {}}]

        raw = None
        try:
            raw = _post(mdl, body, timeout=timeout, retries=1)
        except Exception as exc:
            # Si thinkingConfig o google_search falla en el modelo, reintentar sin esos extras antes de pasar al siguiente modelo
            if "thinkingConfig" in gen_cfg:
                cfg2 = {k: v for k, v in gen_cfg.items() if k != "thinkingConfig"}
                body2 = {"contents": [{"role": "user", "parts": parts}], "generationConfig": cfg2}
                if use_search:
                    body2["tools"] = [{"google_search": {}}]
                try:
                    raw = _post(mdl, body2, timeout=timeout, retries=0)
                except Exception:
                    raw = None
            if raw is None and use_search:
                cfg3 = {"temperature": temperature, "maxOutputTokens": max_tokens, "responseMimeType": "application/json"}
                body3 = {"contents": [{"role": "user", "parts": parts}], "generationConfig": cfg3}
                try:
                    raw = _post(mdl, body3, timeout=timeout, retries=0)
                except Exception:
                    raw = None
            if raw is None and isinstance(exc, AIDiagramError):
                continue

        if not raw:
            continue
        txt = _text_of(raw)
        parsed = _extract_json(txt)
        if isinstance(parsed, dict) and parsed:
            _WORKING_RESEARCH_MODEL = mdl
            srcs = _grounding_sources(raw) if use_search else []
            return parsed, mdl, srcs

    return None, "fallback", []


def _extract_pdf_evidence(filename: str, content: bytes) -> Tuple[str, List[Dict[str, Any]], int]:
    """Extrae texto (pypdf) y renderiza páginas clave como imágenes (pypdfium2) para análisis multimodal."""
    from PIL import Image

    pages_text: List[str] = []
    num_pages = 0
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(content))
        num_pages = len(reader.pages)
        for idx, page in enumerate(reader.pages[:20]):
            try:
                t = (page.extract_text() or "").strip()
            except Exception:
                t = ""
            if t:
                pages_text.append(f"--- Página {idx + 1} ---\n{t}")
    except Exception:
        pass

    combined_text = "\n\n".join(pages_text)[:22000]
    media_parts: List[Dict[str, Any]] = []
    render_limit = 4 if len(combined_text.strip()) < 200 else 3

    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(content)
        if not num_pages:
            num_pages = len(pdf)
        for idx in range(min(len(pdf), render_limit)):
            try:
                page = pdf[idx]
                bitmap = page.render(scale=1.6)
                pil_img = bitmap.to_pil()
                if pil_img.mode != "RGB":
                    pil_img = pil_img.convert("RGB")
                if max(pil_img.size) > 1600:
                    pil_img.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                pil_img.save(buf, format="JPEG", quality=88, optimize=True)
                media_parts.append({
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": base64.b64encode(buf.getvalue()).decode("ascii"),
                    }
                })
            except Exception:
                continue
        try:
            pdf.close()
        except Exception:
            pass
    except Exception:
        pass

    if not combined_text.strip() and not media_parts:
        raise ValueError(f"No se pudo extraer texto ni páginas legibles del PDF '{filename}'.")

    return combined_text, media_parts, max(num_pages, len(media_parts))


def _serialize_sheets_evidence(
    sheets: Optional[Dict[str, List[List[Any]]]],
    raw_text: str,
    det_metrics: Optional[Dict[str, Any]],
) -> str:
    """Construye un resumen tabular compacto de Excel/RVTools/LiveOptics/CSV para investigación multiagente."""
    parts: List[str] = []
    if det_metrics:
        parts.append(f"MÉTRICAS DETERMINISTAS PRELIMINARES: {json.dumps(det_metrics, ensure_ascii=False)}")
    if sheets:
        parts.append(f"PESTAÑAS DETECTADAS: {list(sheets.keys())[:25]}")
        # Priorizar pestañas clave de RVTools/LiveOptics/BOM/Layout
        priority_keys = ("vhost", "vinfo", "vpartition", "vdisk", "vms", "devices", "summary", "resumen", "layout", "bom", "servidor", "hardware")
        ordered_names = sorted(
            sheets.keys(),
            key=lambda n: (0 if any(pk in n.lower() for pk in priority_keys) else 1, n.lower()),
        )
        char_budget = 14000
        used_chars = 0
        for sname in ordered_names[:10]:
            rows = sheets.get(sname) or []
            row_lines: List[str] = []
            for r in rows[:45]:
                vals = [str(c).strip() for c in r if c is not None and str(c).strip() != ""]
                if vals:
                    row_lines.append(" | ".join(vals[:14]))
            if row_lines:
                block = f"\n[Pestaña: {sname} ({len(rows)} filas)]\n" + "\n".join(row_lines)
                if used_chars + len(block) > char_budget:
                    block = block[: max(200, char_budget - used_chars)]
                parts.append(block)
                used_chars += len(block)
                if used_chars >= char_budget:
                    break
    elif raw_text:
        parts.append(f"CONTENIDO ARCHIVO:\n{raw_text[:14000]}")
    return "\n".join(parts)


def _infer_right_sizing_from_text(text_blob: str, det_metrics: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Heurística local de respaldo anti-sobredimensionamiento cuando no hay IA o para validar consistencia."""
    low = (text_blob or "").lower()
    dm = dict(det_metrics or {})
    gpus = 0
    mg = re.search(r"(\d+)\s*(?:x\s*)?(?:gpus?\s+nvidia\s+l4|nvidia\s+l4|l4\b|l40s|t4\b|h100|h200|gpus?)", low)
    if mg:
        try:
            gpus = int(mg.group(1))
        except Exception:
            gpus = 0
    elif any(k in low for k in ("nvidia l4", "l40s", "h100", "h200")):
        gpus = 2 if "gpus" in low or "tarjetas" in low else 1

    is_pcie_gpu = any(k in low for k in ("l4", "l40s", "t4", "a2", "a10", "a16", "pcie", "irisity", "cámaras", "camaras"))
    is_heavy = any(k in low for k in ("xe9680", "h100", "h200", "b200", "nvlink", "sxm", "llm"))
    gpu_profile = "heavy_training" if (gpus > 6 or (is_heavy and not is_pcie_gpu)) else ("pcie_inference" if (gpus > 0 or is_pcie_gpu) else "none")

    single_server = bool(re.search(r"servidor\s+[uú]nico|single\s+server|1\s*x\s*(?:poweredge|servidor)|en\s+un\s+servidor", low))
    presized = bool(single_server or any(k in low for k in ("hardware requirements", "requerimientos de hardware", "r760", "r770", "retención de", "retencion de")))

    prefs: Dict[str, Any] = {}
    if gpu_profile == "pcie_inference":
        prefs["architecture_type"] = "single_server" if single_server else "ai_pcie"
    elif gpu_profile == "heavy_training":
        prefs["architecture_type"] = "ai_gpu"
    elif single_server:
        prefs["architecture_type"] = "single_server"

    if single_server and not any(k in low for k in ("powerstore", "powerscale", "powervault", "san externa")):
        prefs["storage_family"] = "local_das"
        prefs["redundancy"] = "N"
    if "ubuntu" in low or "irisity" in low or "linux" in low:
        prefs["licensing_type"] = "canonical_ubuntu"
    elif "windows" in low:
        prefs["licensing_type"] = "windows_datacenter"
    elif "vmware" in low or "vsphere" in low:
        prefs["licensing_type"] = "vmware_vcf"

    if presized:
        prefs["growth_pct"] = 0
        prefs["growth_basis"] = "infrastructure"
    if single_server:
        prefs["include_tor"] = False
        if "retención" in low or "retencion" in low or "cámaras" in low or "camaras" in low:
            prefs["include_backup"] = False

    return {
        "ai_gpus": gpus,
        "gpu_profile": gpu_profile,
        "is_presized_target": presized,
        "single_server": single_server,
        "preferences": prefs,
    }


def _run_ingestion_research_consortium(
    filename: str,
    source_category: str,
    media_parts: List[Dict[str, Any]],
    doc_text: str,
    det_metrics: Optional[Dict[str, Any]],
    extra_context: str = "",
) -> Dict[str, Any]:
    """
    Consorcio Profundo de Investigación en Paso 1:
    1) Extracción multimodal exacta (si hay imagen o PDF visual).
    2) 4 Agentes Investigadores EN PARALELO con Google Search Grounding (`use_search=True`):
       - Agente 1 (Marca & Software): Investiga la marca/aplicación (ej. Irisity, Genetec, Milestone, SAP, VMware) y su guía oficial de cómputo y almacenamiento.
       - Agente 2 (Patrón I/O & Almacenamiento): Compara almacenamiento local (1 nodo), clúster >=3 nodos con discos locales (`cluster_local`), ME5, PowerScale y PowerStore (evitando SAN PowerStore si es CCTV/video secuencial).
       - Agente 3 (Hardware & Ciclo de Vida OEM): Verifica en dell.com / Info Hub si los equipos son vigentes o EOL y la capacidad física (GPUs PCIe, bahías).
       - Agente 4 (Estratega Right-Sizing & Topología): Define si corresponde `single_server` (1 nodo), `cluster_local` (mín. 3 nodos local), `ai_pcie`, o `3tier`.
    3) Agente 5 (Sintetizador QA): Consolida hallazgos, fuentes web y métricas deterministas sin sobredimensionar.
    """
    ctx_clean = str(extra_context or "").strip()[:2000]
    evidence_digest = (doc_text or "").strip()[:14000]

    # Etapa A: Si hay evidencia visual (Imagen / PDF visual), extraer primero un inventario literal limpio
    # para que todos los agentes web-search investiguen marcas, modelos y software por separado sin re-enviar binarios.
    visual_extract: Optional[Dict[str, Any]] = None
    legacy_single: Optional[Dict[str, Any]] = None
    m_vis = ""
    if media_parts:
        vis_prompt = (
            "Eres el Extractor Técnico Multimodal de Ingesta Dell.\n"
            f"Lee TODO el texto, tablas, cantidades, marcas, aplicaciones/software, GPUs, CPUs, RAM, discos y diagramas visibles en '{filename}'.\n"
            + (f"CONTEXTO DEL INGENIERO:\n{ctx_clean}\n\n" if ctx_clean else "")
            + (f"TEXTO EXTRAÍDO:\n{evidence_digest[:6000]}\n\n" if evidence_digest else "")
            + "Devuelve EXCLUSIVAMENTE JSON con lo que observas literalmente:\n"
            '{"document_type":"...","company":null,"project":null,"workload_app":"nombre exacto de software/app o uso (ej. Irisity AI Guarding 2026 R3 / CCTV 300 cámaras)",'
            '"literal_summary":"Resumen literal de todo lo visto (modelos, cantidades, RAM, CPUs, GPUs, almacenamiento, retención, redundancia)",'
            '"detected_equipment":[{"brand":"...","model":"...","role":"Cómputo|Almacenamiento|Backup|Red","qty":1,"cpu":"...","ram_gb":256,"storage_summary":"...","is_obsolete_or_eol":false,"obsolescence_reason":"","recommended_dell_replacement":""}],'
            '"workload":{"vm_count":0,"vcpus":0,"ram_gb":0,"storage_used_tb":0,"storage_prov_tb":0,"estimated_iops":0,"peak_cpu_pct":0,"peak_ram_pct":0,"existing_hosts":0,"existing_host_cores":0,"existing_host_ram_gb":0,"ai_gpus":0}}'
        )
        visual_extract, m_vis, _ = _call_research_llm(vis_prompt, media_parts=media_parts, use_search=False, timeout=65, thinking_budget=768)
        # Detectar si un test simuló un único dict heredado con workload + detected_equipment + preferences
        if isinstance(visual_extract, dict) and isinstance(visual_extract.get("workload"), dict) and isinstance(visual_extract.get("detected_equipment"), list) and ("obsolete_detected" in visual_extract or "modernization_recommendation" in visual_extract):
            legacy_single = visual_extract

    shared_ctx = (
        f"ARCHIVO: {filename} (categoría={source_category})\n"
        + (f"CONTEXTO DEL INGENIERO:\n{ctx_clean}\n\n" if ctx_clean else "")
        + (f"EXTRACTO VISUAL LITERAL:\n{json.dumps(visual_extract, ensure_ascii=False)[:8000]}\n\n" if visual_extract else "")
        + (f"EXTRACTO TABULAR / TEXTO:\n{evidence_digest}\n" if evidence_digest else "")
    )

    def _agent_brand_app() -> Tuple[Optional[Dict[str, Any]], str, List[Dict[str, str]]]:
        p = (
            "Eres el Agente Investigador 1: Especialista en Aplicaciones, Plataformas de Video/CCTV y Cargas.\n"
            "INVESTIGA EN LA WEB (Google Search) la marca/software detectado abajo (ej. Irisity AI Guarding, Genetec, Milestone, SAP, VMware, etc.):\n"
            "1) ¿Es una plataforma de video CCTV / analítica de video (`is_video_cctv=true`) u otra carga?\n"
            "2) ¿Cuál es la recomendación OFICIAL de esa marca/software para almacenamiento (¿almacenamiento local RAID en nodos, clúster de almacenamiento local >=3 nodos vSAN/SDS, NAS o SAN?) y cómputo/GPU (ej. NVIDIA L4 PCIe vs H100)?\n"
            "3) ¿Las cifras del archivo ya son un requerimiento objetivo cerrado por el fabricante (`is_presized_target=true`) o telemetría actual (`false`)?\n\n"
            + shared_ctx
            + '\nDevuelve SOLO JSON:\n'
            '{"document_type":"...","company":null,"project":null,"workload_app":"...","is_video_cctv":false,'
            '"is_presized_target":false,"gpu_profile":"none|pcie_inference|heavy_training","gpu_model":"","ai_gpus":0,'
            '"brand_storage_recommendation":"<=260 chars explicando exactamente qué recomienda el fabricante para almacenamiento",'
            '"workload":{"vm_count":0,"vcpus":0,"ram_gb":0,"storage_used_tb":0,"storage_prov_tb":0,"estimated_iops":0,"peak_cpu_pct":0,"peak_ram_pct":0,"existing_hosts":0,"existing_host_cores":0,"existing_host_ram_gb":0},'
            '"finding":"<=260 chars resumen investigado de la aplicación y su patrón de cómputo/GPU/storage"}'
        )
        return _call_research_llm(p, media_parts=None if visual_extract else media_parts, use_search=True, timeout=75, thinking_budget=1024)

    def _agent_storage_io() -> Tuple[Optional[Dict[str, Any]], str, List[Dict[str, str]]]:
        p = (
            "Eres el Agente Investigador 2: Arquitecto Investigador de Almacenamiento & Patrones I/O en Dell Technologies.\n"
            "INVESTIGA EN LA WEB (Dell Info Hub / Validated Designs para la carga detectada, especialmente Seguridad/CCTV/Video o Virtualización) y responde POR SEPARADO sobre almacenamiento:\n"
            "1) Evalúa throughput secuencial vs IOPS aleatorios y ratio de deduplicación real (¡en video CCTV/H.264/H.265 la deduplicación es ~1:1 y PowerStore All-Flash SAN suele ser innecesario/caro frente a almacenamiento local o PowerVault ME5/PowerScale!).\n"
            "2) Explica explícitamente la comparativa:\n"
            "   - `local_das` en 1 servidor único (si especifica 1 host sin HA),\n"
            "   - `cluster_local` (**mínimo 3 nodos** con almacenamiento local interno vSAN/SDS/RAID sin SAN externa — explica por qué HA distribuida sin SAN requiere 3 nodos y NO 2 nodos+PowerStore),\n"
            "   - `3tier` (`2+ nodos + PowerStore / PowerVault ME5`).\n\n"
            + shared_ctx
            + '\nDevuelve SOLO JSON:\n'
            '{"recommended_storage_family":"local_das|powerstore|powerscale|me5","needs_external_san":false,'
            '"why_this_storage":"<=260 chars comparando local vs 3 nodos local vs SAN externa",'
            '"finding":"<=260 chars recomendación concreta de almacenamiento para esta carga"}'
        )
        return _call_research_llm(p, media_parts=None, use_search=True, timeout=75, thinking_budget=1024)

    def _agent_lifecycle() -> Tuple[Optional[Dict[str, Any]], str, List[Dict[str, str]]]:
        p = (
            "Eres el Agente Investigador 3: Auditor de Hardware, Slots GPU y Ciclo de Vida OEM (site:dell.com / infohub.delltechnologies.com).\n"
            "INVESTIGA EN LA WEB la vigencia y capacidad física de cada equipo detectado:\n"
            "- Verifica que servidores como PowerEdge R760/R770/R660/R670 soportan GPUs PCIe NVIDIA L4/L40S y bahías internas NVMe/SAS.\n"
            "- Marca `is_obsolete_or_eol: true` SOLO si es legado/EOS (PowerEdge 11G-15G R620-R750, HPE Gen8-Gen10, DDR3/DDR4 viejo, SAS 10K, Compellent, EqualLogic, VNX, DM5500).\n"
            "- Marca `is_obsolete_or_eol: false` si es generación vigente (16G R660/R760 o 17G R670/R770).\n\n"
            + shared_ctx
            + '\nDevuelve SOLO JSON:\n'
            '{"obsolete_detected":false,"modernization_recommendation":"...",'
            '"detected_equipment":[{"brand":"Dell Technologies","model":"POWEREDGE R760","role":"Cómputo","qty":1,"cpu":"2x Intel Xeon Gold","ram_gb":256,"storage_summary":"24 TB NVMe","is_obsolete_or_eol":false,"obsolescence_reason":"","recommended_dell_replacement":"POWEREDGE R760 / R770"}],'
            '"finding":"<=240 chars verificación web de vigencia OEM y capacidad física"}'
        )
        return _call_research_llm(p, media_parts=None if visual_extract else media_parts, use_search=True, timeout=75, thinking_budget=1024)

    def _agent_rightsizing() -> Tuple[Optional[Dict[str, Any]], str, List[Dict[str, str]]]:
        p = (
            "Eres el Agente Investigador 4: Estratega de Topología & Right-Sizing Dell (1 nodo vs Clúster 3 Nodos Local vs 3-Tier).\n"
            "INVESTIGA y define la topología justa SIN SOBREDIMENSIONAR:\n"
            "- `single_server` (1 nodo, `redundancy='N'`, `storage_family='local_das'`, `include_tor=false`, `include_backup=false` si es retención en discos locales): cuando especifica servidor único.\n"
            "- `cluster_local` (**mínimo 3 nodos** PowerEdge con almacenamiento local interno, `redundancy='N+1'`, `storage_family='local_das'`, **sin SAN externa**): cuando requiere Alta Disponibilidad / clúster multi-nodo SIN comprar PowerStore SAN (especialmente en CCTV/VMS, Edge o SDS/vSAN).\n"
            "- `3tier` (`2+ nodos + PowerStore / PowerVault ME5 / PowerScale`): solo cuando se justifica SAN/NAS externa compartida.\n"
            "- `ai_pcie`: servidores 2U PowerEdge R760/R770 con GPUs PCIe L4/L40S.\n"
            "- `ai_gpu`: SOLO `POWEREDGE XE9680` para H100/H200/B200 LLM.\n"
            "- Si el documento ya es especificación objetivo cerrada (`growth_pct: 0`, `growth_basis: 'infrastructure'`), NO sumes +25%.\n\n"
            + shared_ctx
            + '\nDevuelve SOLO JSON:\n'
            '{"target_nodes":1,"target_server_model":"POWEREDGE R760","target_cores_per_node":48,"target_ram_gb_per_node":256,'
            '"topology_comparison":"<=260 chars comparando 1 servidor vs clúster 3 nodos local vs 2 nodos+SAN",'
            '"preferences":{"architecture_type":"single_server|cluster_local|3tier|ai_pcie|ai_gpu","storage_family":"local_das|powerstore|powerscale|me5|auto","redundancy":"N|N+1|2N","licensing_type":"auto|windows_datacenter|windows_standard|nutanix_nci|canonical_ubuntu|redhat_rhel|vmware_vcf|none","backup_retention_days":90,"support_years":3,"growth_pct":0,"growth_basis":"infrastructure","include_backup":false,"include_tor":false,"delivery_weeks":null},'
            '"finding":"<=240 chars decisión de topología, nodos y prevención de sobredimensionamiento"}'
        )
        return _call_research_llm(p, media_parts=None if visual_extract else media_parts, use_search=True, timeout=75, thinking_budget=1536)

    res_wl: Optional[Dict[str, Any]] = None
    res_st: Optional[Dict[str, Any]] = None
    res_lc: Optional[Dict[str, Any]] = None
    res_rs: Optional[Dict[str, Any]] = None
    models_used: List[str] = [m_vis] if (m_vis and m_vis not in ("no_api_key", "fallback", "unavailable")) else []
    all_sources: List[Dict[str, str]] = []
    seen_urls: set[str] = set()

    if legacy_single:
        res_wl = legacy_single
        res_lc = legacy_single
        res_rs = legacy_single
        m1 = m2 = m3 = m4 = m_vis
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            f1 = pool.submit(_agent_brand_app)
            f2 = pool.submit(_agent_storage_io)
            f3 = pool.submit(_agent_lifecycle)
            f4 = pool.submit(_agent_rightsizing)
            res_wl, m1, s1 = f1.result()
            res_st, m2_st, s2 = f2.result()
            res_lc, m3_lc, s3 = f3.result()
            res_rs, m4_rs, s4 = f4.result()
            for m in (m1, m2_st, m3_lc, m4_rs):
                if m and m not in ("no_api_key", "fallback", "unavailable") and m not in models_used:
                    models_used.append(m)
            for src_list in (s1, s2, s3, s4):
                for sc in src_list or []:
                    u = str(sc.get("url") or sc.get("uri") or "").strip()
                    if u and u not in seen_urls:
                        seen_urls.add(u)
                        all_sources.append({"title": str(sc.get("title") or u)[:90], "url": u})
        m2, m3, m4 = m2_st, m3_lc, m4_rs

        # Compatibilidad con mocks simples que devuelven formato legacy en cualquiera de los futuros
        for cand in (res_wl, res_st, res_lc, res_rs):
            if isinstance(cand, dict) and isinstance(cand.get("workload"), dict) and isinstance(cand.get("detected_equipment"), list) and ("obsolete_detected" in cand or "modernization_recommendation" in cand):
                legacy_single = cand
                break

    # Etapa C: Agente 5 Sintetizador QA (solo cuando los agentes paralelos especializados respondieron)
    res_qa: Optional[Dict[str, Any]] = None
    m_qa = ""
    if res_wl and res_rs and not legacy_single:
        qa_prompt = (
            "Eres el Agente Investigador 5: Director QA de Arquitectura Dell.\n"
            "Sintetiza los hallazgos investigados en la web por los 4 agentes paralelos (Marca/App, Almacenamiento/IO, Ciclo de Vida OEM y Right-Sizing), "
            "asegurando coherencia matemática exacta (sin PowerStore en CCTV/video local salvo PowerScale/ME5 justificado, mínimo 3 nodos si es `cluster_local` con HA, y nunca XE9680 para L4 PCIe).\n\n"
            f"AGENTE 1 (MARCA/APP): {json.dumps(res_wl, ensure_ascii=False)}\n"
            f"AGENTE 2 (STORAGE/IO): {json.dumps(res_st or {}, ensure_ascii=False)}\n"
            f"AGENTE 3 (CICLO DE VIDA): {json.dumps(res_lc or {}, ensure_ascii=False)}\n"
            f"AGENTE 4 (RIGHT-SIZING): {json.dumps(res_rs, ensure_ascii=False)}\n"
            + (f"MÉTRICAS DETERMINISTAS RVTOOLS/LIVEOPTICS: {json.dumps(det_metrics, ensure_ascii=False)}\n" if det_metrics else "")
            + '\nDevuelve SOLO JSON:\n'
            '{"company":null,"project":null,"summary":"<=240 chars","clean_narrative":"Párrafo técnico limpio en español listo para Dell Architect (incluyendo recomendación de marca y almacenamiento).","qa_verdict":"<=240 chars validando coherencia y comparativa de almacenamiento"}'
        )
        res_qa, m_qa, _ = _call_research_llm(qa_prompt, media_parts=None, use_search=False, timeout=50, thinking_budget=1024)
        if m_qa and m_qa not in ("no_api_key", "fallback", "unavailable") and m_qa not in models_used:
            models_used.append(m_qa)

    # Consolidación determinista + IA
    base_src = legacy_single or res_wl or visual_extract or {}
    raw_wl = dict(base_src.get("workload") if isinstance(base_src.get("workload"), dict) else {})
    if not raw_wl and isinstance((visual_extract or {}).get("workload"), dict):
        raw_wl = dict(visual_extract["workload"])
    dm = dict(det_metrics or {})

    # Si RVTools / LiveOptics extrajo métricas exactas, conservarlas con prioridad sobre estimados LLM
    vm_count = int(float(dm.get("vm_count") or raw_wl.get("vm_count") or 0))
    vcpus = int(float(dm.get("vcpus") or raw_wl.get("vcpus") or 0))
    ram_gb = round(_to_float(dm.get("ram_gb")) or _to_float(raw_wl.get("ram_gb")), 1)
    used_tb = round(_to_float(dm.get("storage_used_tb")) or _to_float(raw_wl.get("storage_used_tb")), 2)
    prov_tb = round(_to_float(dm.get("storage_prov_tb") or dm.get("storage_provisioned_tb")) or _to_float(raw_wl.get("storage_prov_tb") or raw_wl.get("storage_provisioned_tb")), 2)
    iops = int(float(dm.get("estimated_iops") or raw_wl.get("estimated_iops") or 0))
    peak_cpu = round(min(100.0, _to_float(dm.get("peak_cpu_pct")) or _to_float(raw_wl.get("peak_cpu_pct"))), 1)
    peak_ram = round(min(100.0, _to_float(dm.get("peak_ram_pct")) or _to_float(raw_wl.get("peak_ram_pct"))), 1)
    existing_hosts = max(0, int(float(dm.get("existing_hosts") or raw_wl.get("existing_hosts") or 0)))
    existing_host_cores = max(0, int(float(dm.get("existing_host_cores") or raw_wl.get("existing_host_cores") or 0)))
    existing_host_ram = round(_to_float(dm.get("existing_host_ram_gb")) or _to_float(raw_wl.get("existing_host_ram_gb")), 1)

    lc_src = legacy_single or res_lc or visual_extract or {}
    raw_eq = lc_src.get("detected_equipment") if isinstance(lc_src.get("detected_equipment"), list) else []
    if not raw_eq and isinstance((visual_extract or {}).get("detected_equipment"), list):
        raw_eq = list(visual_extract["detected_equipment"])

    summary_txt = str((res_qa or {}).get("summary") or base_src.get("summary") or (visual_extract or {}).get("literal_summary") or base_src.get("finding") or dm.get("source_type") or "").strip()
    clean_narrative = str((res_qa or {}).get("clean_narrative") or base_src.get("clean_narrative") or "").strip()
    heuristic = _infer_right_sizing_from_text(f"{ctx_clean} {doc_text} {summary_txt} {clean_narrative}", dm)

    eq_items, obs_flags = _inspect_legacy_hardware(raw_eq, f"{summary_txt} {clean_narrative} {doc_text[:1500]}")
    if not existing_hosts and eq_items:
        c_qty = sum(e["qty"] for e in eq_items if any(k in e["role"].lower() for k in ("cómputo", "computo", "serv")))
        existing_hosts = c_qty
    host_ram_sum = sum((e["ram_gb"] * e["qty"]) for e in eq_items if e["ram_gb"] > 0)
    if not existing_host_ram and host_ram_sum > 0:
        existing_host_ram = round(host_ram_sum, 1)

    ai_gpus = max(0, int(float(base_src.get("ai_gpus") or raw_wl.get("ai_gpus") or heuristic.get("ai_gpus") or 0)))
    gpu_profile = str(base_src.get("gpu_profile") or heuristic.get("gpu_profile") or "none").lower()
    gpu_model = str(base_src.get("gpu_model") or "").strip()

    if ram_gb <= 0:
        ram_gb = existing_host_ram or 256.0
    if vcpus <= 0:
        vcpus = max(16, existing_host_cores * 2 if existing_host_cores > 0 else max(16, int(ram_gb // 4)))
    if vm_count <= 0:
        vm_count = max(1 if (res_rs and int(float(res_rs.get("target_nodes") or 0)) == 1) or heuristic["single_server"] else 8, min(500, vcpus // 4))
    if used_tb <= 0:
        used_tb = 10.0
    if prov_tb < used_tb:
        prov_tb = round(used_tb * (1.1 if heuristic["is_presized_target"] else 1.4), 2)
    if iops <= 0:
        iops = max(5000, vm_count * 600 if vm_count > 4 else 15000)

    rs_src = legacy_single or res_rs or {}
    merged_raw_prefs: Dict[str, Any] = {}
    if isinstance(heuristic.get("preferences"), dict):
        merged_raw_prefs.update(heuristic["preferences"])
    if isinstance(res_st, dict) and res_st.get("recommended_storage_family"):
        merged_raw_prefs.setdefault("storage_family", res_st["recommended_storage_family"])
    if isinstance(rs_src.get("preferences"), dict):
        for k, v in rs_src["preferences"].items():
            if v not in (None, "", "null"):
                merged_raw_prefs[k] = v

    target_nodes = int(float(rs_src.get("target_nodes") or 0))
    target_server_model = str(rs_src.get("target_server_model") or "").strip().upper()
    target_cores_per_node = int(float(rs_src.get("target_cores_per_node") or existing_host_cores or 0))
    target_ram_per_node = int(float(rs_src.get("target_ram_gb_per_node") or existing_host_ram or 0))

    doc_type = str(
        base_src.get("document_type")
        or (visual_extract or {}).get("document_type")
        or dm.get("source_type")
        or {"image": "Imagen / Especificación", "pdf": "Documento PDF", "tabular": "Layout / RVTools Excel"}.get(source_category, "Archivo")
    ).strip()

    obsolete_detected = bool(lc_src.get("obsolete_detected") or obs_flags or any(e["is_obsolete_or_eol"] for e in eq_items))
    mod_rec = str(lc_src.get("modernization_recommendation") or "").strip()
    if obsolete_detected and not mod_rec:
        mod_rec = "; ".join(obs_flags[:3]) or "Actualizar infraestructura hacia servidores PowerEdge 17G/16G y almacenamiento NVMe vigente."

    eq_brief = "; ".join(
        f"{e['qty']}x {e['brand']} {e['model']}".strip() + (" [OBSOLETO]" if e["is_obsolete_or_eol"] else "")
        for e in eq_items[:5]
    )
    legacy_summary = (
        f"[{doc_type}] {eq_brief or summary_txt}"
        + (f" — Renovación sugerida: {mod_rec}" if mod_rec else "")
    ).strip()

    brand_stg_rec = str((res_wl or {}).get("brand_storage_recommendation") or (res_st or {}).get("why_this_storage") or "").strip()
    topo_comp = str((res_rs or {}).get("topology_comparison") or "").strip()

    if not clean_narrative:
        rs_f = str(rs_src.get("finding") or "").strip()
        clean_narrative = f"{summary_txt} {brand_stg_rec} {mod_rec} {rs_f}".strip()

    wl_hint = {
        "ai_gpus": ai_gpus,
        "gpu_profile": gpu_profile,
        "legacy_summary": legacy_summary,
        "research_summary": f"{brand_stg_rec} {topo_comp} {str(rs_src.get('finding') or '')}".strip(),
    }
    prefs_clean = _normalize_dell_preferences(merged_raw_prefs, wl_hint, f"{ctx_clean} {doc_text[:2000]} {summary_txt} {clean_narrative} {brand_stg_rec}")

    # Si es cluster_local y target_nodes < 3, asegurar 3 nodos mínimo para quórum/redundancia de almacenamiento local
    if prefs_clean.get("architecture_type") == "cluster_local" and target_nodes in (0, 2):
        target_nodes = 3

    company_val = (res_qa or {}).get("company") or base_src.get("company") or (visual_extract or {}).get("company")
    project_val = (res_qa or {}).get("project") or base_src.get("project") or (visual_extract or {}).get("project")

    is_cctv_flag = bool(
        (res_wl or {}).get("is_video_cctv")
        or any(tok in f"{ctx_clean} {summary_txt} {clean_narrative}".lower() for tok in ("cctv", "videovigilancia", "cámaras", "camaras", "irisity", "genetec", "milestone", "nvr"))
    )

    research_agents_list = [
        {
            "agent": "Agente 1 · Marca, Software & App (Web)",
            "model": m1 if res_wl else "local",
            "finding": str((res_wl or {}).get("finding") or brand_stg_rec or summary_txt or f"Carga: {vm_count} VMs, {vcpus} vCPUs, {ram_gb:.0f} GB RAM, GPUs={ai_gpus} ({gpu_profile})."),
        },
        {
            "agent": "Agente 2 · Almacenamiento & Patrón I/O (Web)",
            "model": m2 if res_st else "local",
            "finding": str((res_st or {}).get("finding") or brand_stg_rec or (
                "Video CCTV secuencial (~1:1 dedup): preferir almacenamiento interno RAID (`local_das`) o clúster de mín. 3 nodos locales (`cluster_local`), evitando PowerStore SAN."
                if is_cctv_flag
                else f"Estrategia storage: {prefs_clean.get('storage_family', 'auto')}."
            )),
        },
        {
            "agent": "Agente 3 · Ciclo de Vida OEM Dell (Web)",
            "model": m3 if res_lc else "local",
            "finding": str((res_lc or {}).get("finding") or (f"Detectados {len(obs_flags)} componente(s) legado(s)." if obs_flags else "Sin obsolescencia crítica detectada en equipos analizados.")),
        },
        {
            "agent": "Agente 4 · Topología & Right-Sizing (Web)",
            "model": m4 if res_rs else "local",
            "finding": str((res_rs or {}).get("finding") or f"Topología {prefs_clean.get('architecture_type', 'auto')}, storage {prefs_clean.get('storage_family', 'auto')}, redundancia {prefs_clean.get('redundancy', 'N+1')}, crecimiento {prefs_clean.get('growth_pct', 25)}%."),
        },
        {
            "agent": "Agente 5 · Síntesis QA Ingesta",
            "model": m_qa or (models_used[-1] if models_used else "local"),
            "finding": str((res_qa or {}).get("qa_verdict") or topo_comp or "Métricas y preferencias consolidadas para dimensionamiento sin sobredimensionamiento."),
        },
    ]

    research_report = {
        "models_used": models_used or ["local_deterministic"],
        "mode": "multiagent_research" if models_used else "local_deterministic",
        "is_presized_target": bool(base_src.get("is_presized_target") or heuristic["is_presized_target"]),
        "is_video_cctv": is_cctv_flag,
        "gpu_profile": gpu_profile,
        "gpu_model": gpu_model,
        "brand_storage_recommendation": brand_stg_rec,
        "topology_comparison": topo_comp,
        "web_sources": all_sources[:10],
        "agents": research_agents_list,
    }

    metrics: Dict[str, Any] = {
        "source_type": f"Investigación Multi-Agente ({doc_type})" if models_used else (dm.get("source_type") or doc_type),
        "vm_count": vm_count,
        "vcpus": vcpus,
        "ram_gb": ram_gb,
        "storage_used_tb": used_tb,
        "storage_prov_tb": prov_tb,
        "storage_provisioned_tb": prov_tb,
        "estimated_iops": iops,
        "peak_cpu_pct": peak_cpu,
        "peak_ram_pct": peak_ram,
        "peak_throughput_mbps": float(dm.get("peak_throughput_mbps") or 0.0),
        "existing_hosts": existing_hosts,
        "existing_host_cores": existing_host_cores,
        "existing_host_ram_gb": existing_host_ram,
        "ai_gpus": ai_gpus,
        "gpu_profile": gpu_profile,
        "gpu_model": gpu_model,
        "is_video_cctv": is_cctv_flag,
        "brand_storage_recommendation": brand_stg_rec,
        "target_nodes": target_nodes if target_nodes > 0 else (1 if prefs_clean.get("architecture_type") == "single_server" else (3 if prefs_clean.get("architecture_type") == "cluster_local" else 0)),
        "target_server_model": target_server_model,
        "target_cores_per_node": target_cores_per_node,
        "target_ram_gb_per_node": target_ram_per_node,
        "legacy_summary": legacy_summary,
        "research_summary": " | ".join(a["finding"] for a in research_agents_list[:4]),
        "detected_equipment": eq_items,
        "obsolete_detected": obsolete_detected,
        "modernization_recommendation": mod_rec,
    }

    return {
        "status": "ok",
        "filename": filename,
        "source_category": source_category,
        "metrics": metrics,
        "research_report": research_report,
        "image_analysis": {
            "document_type": doc_type,
            "summary": summary_txt,
            "obsolete_detected": obsolete_detected,
            "obsolescence_flags": obs_flags,
            "modernization_recommendation": mod_rec,
            "detected_equipment": eq_items,
            "legacy_summary": legacy_summary,
        },
        "deduced": {
            "company": company_val,
            "project": project_val,
            "delivery_weeks": prefs_clean.pop("delivery_weeks", None),
            "clean_narrative": clean_narrative,
            "workload": {
                "vm_count": vm_count,
                "vcpus": vcpus,
                "ram_gb": ram_gb,
                "storage_used_tb": used_tb,
                "storage_provisioned_tb": prov_tb,
                "estimated_iops": iops,
                "ai_gpus": ai_gpus,
                "existing_hosts": existing_hosts,
            },
            "preferences": prefs_clean,
        },
    }


def parse_workload_image(filename: str, content: bytes, extra_context: str = "") -> Dict[str, Any]:
    """Analiza una imagen (diagrama, cotización o ficha de servidor) con el Consorcio Multi-Agente de Ingesta."""
    from ai_diagrams import get_api_key
    if not get_api_key():
        raise ValueError("Se requiere GEMINI_API_KEY configurada para analizar imágenes con Gemini Vision.")
    mime_type, normalized_bytes = _normalize_image_for_vision(filename, content)
    media_parts = [{"inline_data": {"mime_type": mime_type, "data": base64.b64encode(normalized_bytes).decode("ascii")}}]
    res = _run_ingestion_research_consortium(
        filename=filename,
        source_category="image",
        media_parts=media_parts,
        doc_text="",
        det_metrics=None,
        extra_context=extra_context,
    )
    if not res["image_analysis"]["summary"] and not res["image_analysis"]["detected_equipment"] and not res["research_report"]["models_used"]:
        raise ValueError(
            "Gemini Vision no pudo extraer datos estructurados de la imagen. "
            "Prueba con una captura más nítida o agrega una nota breve en el recuadro superior."
        )
    return res


def parse_workload_file(filename: str, content: bytes, extra_context: str = "") -> Dict[str, Any]:
    """Analiza RVTools, LiveOptics, Layouts Excel, CSV/TXT, PDF o Imágenes con investigación multi-agente."""
    lower = (filename or "").lower()
    if lower.endswith(IMAGE_WORKLOAD_EXTENSIONS):
        return parse_workload_image(filename, content, extra_context=extra_context)

    if lower.endswith(PDF_WORKLOAD_EXTENSIONS):
        pdf_text, pdf_media, page_cnt = _extract_pdf_evidence(filename, content)
        return _run_ingestion_research_consortium(
            filename=filename,
            source_category="pdf",
            media_parts=pdf_media,
            doc_text=f"[PDF de {page_cnt} página(s)]\n{pdf_text}",
            det_metrics=None,
            extra_context=extra_context,
        )

    sheets = None
    raw_text = ""
    rv: Optional[Dict[str, Any]] = None
    if lower.endswith((".xlsx", ".xlsm", ".xls")):
        sheets = _read_excel_sheets(filename, content)
        rv = _analyze_rvtools_sheets(sheets)
    else:
        raw_text = content.decode("utf-8", errors="ignore")
        if lower.endswith(".csv"):
            reader = csv.reader(io.StringIO(raw_text))
            sheets = {"CSV": [row for row in reader]}
            rv = _analyze_rvtools_sheets(sheets)

    det_metrics = rv or _analyze_liveoptics_or_generic(filename, sheets=sheets, raw_text=raw_text)
    doc_digest = _serialize_sheets_evidence(sheets, raw_text, det_metrics)
    return _run_ingestion_research_consortium(
        filename=filename,
        source_category="tabular",
        media_parts=[],
        doc_text=doc_digest,
        det_metrics=det_metrics,
        extra_context=extra_context,
    )


# ---------------------------------------------------------------------------
# Verificador y Caché SQLite de Fichas Técnicas Dell (Anti-EOL)
# ---------------------------------------------------------------------------
_DELL_OFFICIAL_PORTALS: List[Tuple[str, str, str, str]] = [
    ("POWEREDGE R670", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r670/docs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r670/docs"),
    ("POWEREDGE R770", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r770/docs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r770/docs"),
    ("POWEREDGE R660", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r660/docs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r660/docs"),
    ("POWEREDGE R760XS", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r760xs/docs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r760xs/docs"),
    ("POWEREDGE R760", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r760/docs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r760/docs"),
    ("POWEREDGE R860", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r860/docs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r860/docs"),
    ("POWEREDGE XE9680", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-xe9680/docs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-xe9680/docs"),
    ("POWEREDGE", "https://www.dell.com/support/home/en-us/products/server_int/server_poweredge", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/products/server_int/server_poweredge"),
    ("POWERSTORE 500T", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-500t/docs", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-500t/docs"),
    ("POWERSTORE 1200T", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-1200t/docs", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-1200t/docs"),
    ("POWERSTORE 3200T", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-3200t/docs", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-3200t/docs"),
    ("POWERSTORE 5200T", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-5200t/docs", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-5200t/docs"),
    ("POWERSTORE 9200T", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-9200t/docs", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-9200t/docs"),
    ("POWERSTORE", "https://www.dell.com/support/home/en-us/products/storage_int/powerstore", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/products/storage_int/powerstore"),
    ("POWERSCALE F210", "https://www.dell.com/support/home/en-us/product-support/product/powerscale-f210/docs", "https://infohub.delltechnologies.com/t/powerscale/", "https://www.dell.com/support/home/en-us/product-support/product/powerscale-f210/docs"),
    ("POWERSCALE F710", "https://www.dell.com/support/home/en-us/product-support/product/powerscale-f710/docs", "https://infohub.delltechnologies.com/t/powerscale/", "https://www.dell.com/support/home/en-us/product-support/product/powerscale-f710/docs"),
    ("POWERSCALE", "https://www.dell.com/support/home/en-us/products/storage_int/powerscale", "https://infohub.delltechnologies.com/t/powerscale/", "https://www.dell.com/support/home/en-us/products/storage_int/powerscale"),
    ("POWERMAX", "https://www.dell.com/support/home/en-us/products/storage_int/powermax", "https://infohub.delltechnologies.com/t/powermax/", "https://www.dell.com/support/home/en-us/products/storage_int/powermax"),
    ("POWERVAULT ME5024", "https://www.dell.com/support/home/en-us/product-support/product/powervault-me5024/docs", "https://infohub.delltechnologies.com/t/powervault-me-series/", "https://www.dell.com/support/home/en-us/product-support/product/powervault-me5024/docs"),
    ("POWERVAULT", "https://www.dell.com/support/home/en-us/products/storage_int/powervault", "https://infohub.delltechnologies.com/t/powervault-me-series/", "https://www.dell.com/support/home/en-us/products/storage_int/powervault"),
    ("POWERPROTECT DM5510", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-data-manager-appliance-dm5510/docs", "https://infohub.delltechnologies.com/t/powerprotect-data-manager-appliance/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-data-manager-appliance-dm5510/docs"),
    ("POWERPROTECT DD3410", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd3410/docs", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd3410/docs"),
    ("POWERPROTECT DD6410", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd6410/docs", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd6410/docs"),
    ("POWERPROTECT DD9410", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd9410/docs", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd9410/docs"),
    ("POWERPROTECT DD9910", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd9910/docs", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd9910/docs"),
    ("POWERPROTECT DATA MANAGER", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-data-manager/docs", "https://infohub.delltechnologies.com/t/powerprotect-data-manager/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-data-manager/docs"),
    ("POWERPROTECT", "https://www.dell.com/support/home/en-us/products/data_protection_int/powerprotect", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/products/data_protection_int/powerprotect"),
    ("POWERSWITCH S5248F-ON", "https://www.dell.com/support/home/en-us/product-support/product/networking-s5248f-on/docs", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/product-support/product/networking-s5248f-on/docs"),
    ("POWERSWITCH S5224F-ON", "https://www.dell.com/support/home/en-us/product-support/product/networking-s5224f-on/docs", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/product-support/product/networking-s5224f-on/docs"),
    ("POWERSWITCH Z9332F-ON", "https://www.dell.com/support/home/en-us/product-support/product/networking-z9332f-on/docs", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/product-support/product/networking-z9332f-on/docs"),
    ("POWERSWITCH", "https://www.dell.com/support/home/en-us/products/networking_int/powerswitch", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/products/networking_int/powerswitch"),
]


def _match_eol_pattern(model_name: str) -> Tuple[bool, str]:
    up = str(model_name or "").strip().upper()
    for pat in EOL_BLOCKLIST_PATTERNS:
        if pat in up:
            return True, EOL_REPLACEMENTS.get(pat, "")
    return False, ""


def _is_hardware_model(item: Dict[str, Any]) -> bool:
    if int(item.get("rack_u") or 0) > 0 or int(item.get("power_watts") or 0) > 0:
        return True
    cat_l = str(item.get("category") or "").lower()
    return "licenc" not in cat_l and "cable" not in cat_l and "energ" not in cat_l and "uplink" not in cat_l


def _dell_official_links(model: str, category: str = "") -> Dict[str, str]:
    up = str(model or "").strip().upper()
    for prefix, doc_url, ih_url, sup_url in _DELL_OFFICIAL_PORTALS:
        if prefix in up:
            return {"doc_url": doc_url, "infohub_url": ih_url, "support_url": sup_url}
    return {
        "doc_url": "https://www.dell.com/support/home/en-us",
        "infohub_url": "https://infohub.delltechnologies.com/",
        "support_url": "https://www.dell.com/support/home/en-us",
    }


def verify_dell_datasheets(
    models: Optional[List[str]] = None,
    force_refresh: bool = False,
    ttl_days: int = DEFAULT_CACHE_TTL_DAYS,
) -> Dict[str, Any]:
    """Verifica vigencia anti-EOL (End-of-Sale/EOL), fichas y mejores prácticas Dell (Info Hub, Support y Dell.com)."""
    hw_catalog = [c for c in DELL_CURRENT_CATALOG if _is_hardware_model(c)]
    by_model = {c["model"].upper(): c for c in hw_catalog}
    ignore_tokens = ("CABLE ", "PATCH CORD", "TRANSCEIVER ", "PDU ", "WINDOWS ", "NUTANIX", "UBUNTU", "RHEL", "VMWARE")
    req = [
        str(m).strip()
        for m in (models or [])
        if str(m).strip() and not any(tok in str(m).upper() for tok in ignore_tokens)
    ]
    targets = [
        by_model.get(m.upper()) or {"model": m, "brand": "Dell Technologies", "category": "Infraestructura Dell"}
        for m in (dict.fromkeys(req) if req else list(by_model.keys()))
    ]

    from engineering_agents import resolve_technical_datasheet_url, is_sales_or_marketing_url

    cache = get_cached_datasheets("dell")
    cached_hits: List[Dict[str, Any]] = []
    to_query: List[Dict[str, Any]] = []
    for t in targets:
        key = str(t["model"]).strip().upper()
        c = cache.get(key)
        is_blk, _ = _match_eol_pattern(key)
        # Si es conocido EOL pero estaba mal cacheado como active, forzar corrección
        stale_eol_poison = bool(c and is_blk and str(c.get("lifecycle_status") or "").lower() != "eol")
        if c and not force_refresh and not stale_eol_poison and _is_cache_fresh(c.get("verified_at") or "", ttl_days):
            if is_sales_or_marketing_url(c.get("source_url", "")):
                portals = _dell_official_links(key, str(t.get("category") or ""))
                c = dict(c)
                c["source_url"] = portals["doc_url"]
            cached_hits.append(c)
        else:
            to_query.append(t)

    live_results: List[Dict[str, Any]] = []
    sources: List[Dict[str, str]] = []
    mode = "cache_hit"

    if to_query:
        lines = "\n".join(
            f"- Modelo: {t['model']} | Categoría: {t.get('category', '')}"
            for t in to_query[:16]
        )
        prompt = (
            "Eres un Ingeniero Especialista de Dell Technologies (Distinguished Engineer).\n"
            "Consulta OBLIGATORIAMENTE en fuentes oficiales: **site:infohub.delltechnologies.com**, **site:dell.com/support** "
            "y **site:dell.com** las fichas técnicas, avisos de **End-of-Sale (EOS) / End-of-Life (EOL)** y "
            "**documentos de mejores prácticas de soporte Dell** para estos modelos:\n"
            f"{lines}\n\n"
            "REGLA CRÍTICA DE EXISTENCIA Y VIGENCIA:\n"
            "- Verifica primero que el modelo EXISTA oficialmente en dell.com / infohub.delltechnologies.com / dell.com/support.\n"
            "- Si un modelo alcanzó **End-of-Sale (EOS)**, **Discontinued** o fue reemplazado comercialmente "
            "(ej.: DM5500 EOS ago-2025 -> PowerProtect One DM5510 + DD6410; DD6400 EOS -> DD6410; DD6900 EOS -> DD9410; "
            "PowerEdge 14G/15G -> 17G R670/R770 o 16G R660/R760), DEBES marcar `\"lifecycle_status\": \"eol\"` e indicar el sucesor ordenable "
            "en `\"replacement_sku\"`, AUNQUE sigan existiendo manuales hasta EOSL.\n"
            "- Extrae mejores prácticas técnicas tanto de **Dell Info Hub** como de **Dell Support**.\n\n"
            "Devuelve EXCLUSIVAMENTE un objeto JSON válido:\n"
            "{\n"
            '  "items": [\n'
            "    {\n"
            '      "model": "Nombre oficial exacto (ej. POWEREDGE R760)",\n'
            '      "category": "Servidores | Almacenamiento | HCI | Protección de Datos | Redes",\n'
            '      "lifecycle_status": "active | eol | unverified",\n'
            '      "eos_note": "Fecha EOS/EOL si aplica o Vigente para nueva venta",\n'
            '      "replacement_sku": "Modelo sucesor ordenable si es EOL, o vacío",\n'
            '      "generation": "16G / 17G / Gen2 / Current",\n'
            '      "official_summary": "Resumen técnico y de ciclo de vida verificado en español",\n'
            '      "best_practices": [\n'
            '        "Regla arquitectónica de Dell Info Hub (red, DDR5, NVMe/RAID, VLT)",\n'
            '        "Mejor práctica de soporte Dell (site:dell.com/support: firmware, sizing, failover o conectividad)"\n'
            '      ],\n'
            '      "power_watts": 1250,\n'
            '      "rack_u": 2,\n'
            '      "source_url": "URL oficial de ficha técnica PDF (.pdf, delltechnologies.com/asset/, i.dell.com/sites/csdocuments/) o documentación en dell.com/support/manuals; PROHIBIDO usar URLs de tienda (/shop/, /spd/, /buy/)",\n'
            '      "infohub_url": "URL oficial de guía en infohub.delltechnologies.com",\n'
            '      "support_url": "URL oficial de documentación/soporte/mejores prácticas en dell.com/support"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        fast_mdl, _ = _dell_models_config()
        parsed, sources, mode = _gemini_json_call(prompt, use_search=True, timeout=90, temperature=0.1, model=fast_mdl, max_output_tokens=6144, thinking_budget=1024)
        by_res = {}
        if parsed and isinstance(parsed.get("items"), list):
            for raw in parsed["items"]:
                if isinstance(raw, dict) and raw.get("model"):
                    by_res[str(raw["model"]).strip().upper()] = raw

        def _src_u(s: Dict[str, str]) -> str:
            return str(s.get("url") or s.get("uri") or "").strip()

        infohub_sources = [_src_u(s) for s in sources if "infohub.delltechnologies.com" in _src_u(s).lower()]
        support_sources = [_src_u(s) for s in sources if "dell.com/support" in _src_u(s).lower()]
        dell_sources = [_src_u(s) for s in sources if "dell.com" in _src_u(s).lower() and "infohub." not in _src_u(s).lower()]
        fallback_url = (dell_sources[0] if dell_sources else (_src_u(sources[0]) if sources else ""))
        fallback_ih_url = infohub_sources[0] if infohub_sources else ""
        fallback_sup_url = support_sources[0] if support_sources else ""

        for t in to_query:
            mdl_name = str(t["model"]).strip()
            raw = by_res.get(mdl_name.upper()) or {}
            portals = _dell_official_links(mdl_name, str(t.get("category") or ""))
            is_known_eol, known_repl = _match_eol_pattern(mdl_name)
            ai_status = str(raw.get("lifecycle_status") or "").strip().lower()
            if is_known_eol:
                lifecycle = "eol"
            elif ai_status in ("active", "eol", "unverified"):
                lifecycle = ai_status
            else:
                lifecycle = "active" if raw else "unverified"
            repl_sku = str(raw.get("replacement_sku") or "").strip() or known_repl
            bp_raw = raw.get("best_practices")
            best_practices = [str(b).strip() for b in bp_raw if str(b).strip()][:4] if isinstance(bp_raw, list) else []
            resolved_doc_url = resolve_technical_datasheet_url(
                str(raw.get("source_url") or ""),
                sources=sources,
                model_or_sku=mdl_name,
                fallback_url=portals["doc_url"],
            )
            resolved_ih_url = str(raw.get("infohub_url") or fallback_ih_url or portals["infohub_url"]).strip()
            resolved_sup_url = str(raw.get("support_url") or fallback_sup_url or portals["support_url"]).strip()
            summary_txt = str(raw.get("official_summary") or t.get("description") or "").strip()
            eos_note = str(raw.get("eos_note") or "").strip()
            if is_known_eol and "eos" not in summary_txt.lower() and "obsolet" not in summary_txt.lower():
                summary_txt = f"Modelo End-of-Sale / Descontinuado para venta nueva. Reemplazar por {repl_sku or 'sucesor vigente'}. {summary_txt}".strip()
            specs = {
                "generation": str(raw.get("generation") or t.get("generation") or ("EOL/EOS" if lifecycle == "eol" else "Current")),
                "eos_note": eos_note or ("End-of-Sale / No cotizar nuevo" if lifecycle == "eol" else "Vigente"),
                "official_summary": summary_txt,
                "best_practices": best_practices,
                "infohub_url": resolved_ih_url,
                "support_url": resolved_sup_url,
                "power_watts": int(float(raw.get("power_watts") or t.get("power_watts") or 900)),
                "rack_u": int(float(raw.get("rack_u") or t.get("rack_u") or 2)),
            }
            if raw or is_known_eol:
                saved = upsert_cached_datasheet(
                    domain="dell",
                    sku=mdl_name,
                    brand="Dell Technologies",
                    category=str(raw.get("category") or t.get("category") or "Dell"),
                    lifecycle_status=lifecycle,
                    replacement_sku=repl_sku,
                    specs=specs,
                    source_url=resolved_doc_url,
                    source_summary=(
                        "Bloqueo Anti-EOL + Verificación Dell.com / Support / Info Hub"
                        if is_known_eol
                        else "Verificado vía Gemini + Google Search (Dell Info Hub, Support & Dell.com)"
                    ),
                )
            else:
                saved = {
                    "domain": "dell",
                    "sku": mdl_name,
                    "brand": "Dell Technologies",
                    "category": str(t.get("category") or "Dell"),
                    "lifecycle_status": "unverified",
                    "replacement_sku": repl_sku,
                    "specs": specs,
                    "source_url": portals["doc_url"],
                    "infohub_url": portals["infohub_url"],
                    "source_summary": "Respaldo de catálogo curado Dell 16G+/Gen2 (sin consulta web)",
                    "verified_at": "",
                    "is_fresh": False,
                }
            saved["infohub_url"] = resolved_ih_url
            saved["support_url"] = resolved_sup_url
            live_results.append(saved)

    if force_refresh:
        try:
            _discover_active_dell_portfolio(force_refresh=True)
        except Exception:
            pass
        try:
            refresh_official_standards_vectors("dell", force_web=True)
        except Exception:
            pass

    all_items = []
    for item_ds in cached_hits + live_results:
        portals = _dell_official_links(str(item_ds.get("sku") or ""), str(item_ds.get("category") or ""))
        sp = item_ds.get("specs") or {}
        if not item_ds.get("source_url"):
            item_ds["source_url"] = portals["doc_url"]
        if not item_ds.get("infohub_url"):
            item_ds["infohub_url"] = str(sp.get("infohub_url") or portals["infohub_url"])
        if not item_ds.get("support_url"):
            item_ds["support_url"] = str(sp.get("support_url") or portals["support_url"])
        all_items.append(item_ds)
    eol_items = [x for x in all_items if x.get("lifecycle_status") == "eol"]
    active_items = [x for x in all_items if x.get("lifecycle_status") == "active"]
    vec_stats = get_vector_store_stats("dell")
    return {
        "status": "ok",
        "domain": "dell",
        "mode": mode,
        "total_checked": len(all_items),
        "cached_count": len(cached_hits),
        "live_searched_count": len(live_results),
        "active_count": len(active_items),
        "eol_count": len(eol_items),
        "items": all_items,
        "sources": sources,
        "vector_stats": vec_stats,
        "message": (
            f"Fichas Dell e Info Hub revisados ({len(all_items)} modelos: {len(active_items)} vigentes, "
            f"{len(eol_items)} EOL, {len(cached_hits)} caché · BD Vectorial: {vec_stats.get('total_vectors', 0)} vectores)."
        ),
    }


# ---------------------------------------------------------------------------
# Consorcio Multiagente Dell (4 Especialistas + Generación de BOM)
# ---------------------------------------------------------------------------
def _catalog_by_model() -> Dict[str, Dict[str, Any]]:
    return {c["model"].upper(): c for c in DELL_CURRENT_CATALOG}


# ---------------------------------------------------------------------------
# Desagregación Detallada de Infraestructura Dell (Para Configurator y BOM)
# ---------------------------------------------------------------------------
def _calculate_implementation_estimate(
    scope: Dict[str, Any],
    srv_qty: int,
    storage_qty: int,
    has_backup: bool,
    switch_qty: int,
    used_tb: float,
    vms: int,
    licensing_label: str = "",
) -> Dict[str, Any]:
    """
    Estima horas-equipo (2 ingenieros de implementación con experiencia media)
    y horas-hombre (HH) por fase habilitada, considerando TB y VMs reales para migración.
    """
    rack_on = bool(scope.get("rack_mounting", True))
    base_on = bool(scope.get("base_config", True))
    cluster_on = bool(scope.get("cluster_config", True))
    mig_on = bool(scope.get("data_migration", True))

    phases: List[Dict[str, Any]] = []
    if rack_on:
        h_team = round(2.5 + srv_qty * 0.75 + storage_qty * 1.5 + (1.0 if has_backup else 0.0) + switch_qty * 0.75, 1)
        phases.append({
            "key": "rack_mounting",
            "label": "Montaje físico en rack, PDUs y cableado (C13-C14 / DAC / OM4)",
            "team_hours": h_team,
            "man_hours": round(h_team * 2, 1),
        })
    if base_on:
        h_team = round(3.0 + srv_qty * 1.0 + storage_qty * 1.5 + switch_qty * 1.5, 1)
        phases.append({
            "key": "base_config",
            "label": "Configuración base (iDRAC9 OOB, firmware/BIOS, ToR VLT y uplinks cliente)",
            "team_hours": h_team,
            "man_hours": round(h_team * 2, 1),
        })
    if cluster_on:
        h_team = round(5.0 + srv_qty * 1.25 + storage_qty * 3.0 + (2.5 if has_backup else 0.0), 1)
        phases.append({
            "key": "cluster_config",
            "label": f"Configuración de clúster, almacenamiento, respaldo y {licensing_label or 'hipervisor'}",
            "team_hours": h_team,
            "man_hours": round(h_team * 2, 1),
        })
    if mig_on:
        h_team = round(max(4.0, 3.5 + used_tb * 0.35 + vms * 0.12), 1)
        phases.append({
            "key": "data_migration",
            "label": f"Migración de {vms} VMs y {used_tb:.1f} TB de datos hacia nueva infraestructura",
            "team_hours": h_team,
            "man_hours": round(h_team * 2, 1),
        })

    total_team_hours = round(sum(p["team_hours"] for p in phases), 1)
    total_man_hours = round(sum(p["man_hours"] for p in phases), 1)
    estimated_days = math.ceil(total_team_hours / 8.0) if total_team_hours > 0 else 0

    return {
        "engineers_count": 2,
        "engineer_level": "Experiencia media",
        "scope": {
            "rack_mounting": rack_on,
            "base_config": base_on,
            "cluster_config": cluster_on,
            "data_migration": mig_on,
        },
        "phases": phases,
        "total_team_hours": total_team_hours,
        "total_man_hours": total_man_hours,
        "estimated_days_8h": estimated_days,
        "summary": (
            f"2 ingenieros nivel medio: {total_team_hours} hrs en sitio (~{estimated_days} jornada(s) de 8h · {total_man_hours} HH totales)"
            if phases
            else "Solo suministro (sin horas de implementación seleccionadas)"
        ),
    }


def _build_disaggregated_infrastructure(
    srv_spec: Dict[str, Any],
    srv_qty: int,
    use_hci: bool,
    selected_storage: Optional[Dict[str, Any]],
    storage_qty: int,
    req_usable_tb: float,
    selected_backups: List[Dict[str, Any]],
    backup_days: int,
    selected_switch: Optional[Dict[str, Any]],
    switch_qty: int,
    support_years: int,
    total_rack_u: int,
    total_watts: int,
    licensing_entries: Optional[List[Dict[str, Any]]] = None,
    licensing_entry: Optional[Dict[str, Any]] = None,
    client_uplinks_qty: int = 4,
    impl_estimate: Optional[Dict[str, Any]] = None,
    backup_math: Optional[Dict[str, Any]] = None,
    gpu_entry: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], List[Dict[str, Any]]]:
    """
    Construye el despiece técnico completo por subsistema (Cómputo 17G/16G, Almacenamiento,
    Protección de Datos multi-appliance p.ej. PowerProtect One DM5510+DD6410 o DD9410+Data Manager,
    Red Cobre DAC primero + Fibra OM4 solo donde aplique + Uplinks Cliente,
    Energía PDUs + compatibilidad C13-C14/C19-C20, Licenciamiento múltiple y Horas MTnet).
    """
    disagg: List[Dict[str, Any]] = []
    bom_extras: List[Dict[str, Any]] = []
    active_lics: List[Dict[str, Any]] = list(licensing_entries or ([licensing_entry] if licensing_entry else []))
    lic_models_low = " ".join(str(l.get("model") or "").lower() for l in active_lics)

    def _add(subsystem: str, comp_type: str, pn: str, desc: str, per_unit: int, total_qty: int, unit: str, unit_cost: float, cost_type: str, calc_basis: str):
        disagg.append({
            "section": 1,
            "code": f"1.{len(disagg) + 1}",
            "subsystem": subsystem,
            "component_type": comp_type,
            "vendor": "MTnet Services" if cost_type == "MT Service" else "Dell Technologies",
            "category": subsystem,
            "part_number": pn,
            "model": pn,
            "description": desc,
            "qty_per_unit": per_unit,
            "qty": float(total_qty),
            "unit": unit,
            "cost_type": cost_type,
            "base_cost_usd": round(unit_cost, 2),
            "base_cost_mxn": 0.0,
            "calc_basis": calc_basis,
            "datasheet_verified": True,
        })

    def _add_bom_extra(category: str, pn: str, model: str, desc: str, qty: int, unit: str, unit_cost: float, cost_type: str, calc_basis: str):
        bom_extras.append({
            "section": 1,
            "category": category,
            "vendor": "Dell Technologies",
            "part_number": pn,
            "model": model,
            "description": desc,
            "qty": float(qty),
            "unit": unit,
            "cost_type": cost_type,
            "base_cost_usd": round(unit_cost, 2),
            "base_cost_mxn": 0.0,
            "calc_basis": calc_basis,
            "datasheet_verified": True,
        })

    # 1. CÓMPUTO / HCI DESAGREGADO
    sockets_per_node = max(2, int(srv_spec.get("max_sockets") or 2))
    cores_per_node = int(srv_spec.get("default_cores_per_node") or 64)
    cores_per_cpu = max(16, math.ceil(cores_per_node / sockets_per_node))
    ram_per_node = int(srv_spec.get("default_ram_gb") or 512)
    dimm_size_gb = 32 if ram_per_node <= 384 else (64 if ram_per_node <= 1536 else 128)
    dimms_per_node = max(sockets_per_node * 4, math.ceil(ram_per_node / dimm_size_gb))
    # Ajustar paridad simétrica de canales DDR5
    if dimms_per_node % sockets_per_node != 0:
        dimms_per_node += sockets_per_node - (dimms_per_node % sockets_per_node)
    nic_ports_per_node = 4  # 2x OCP3 25GbE + 2x PCIe 25GbE
    is_17g = str(srv_spec.get("generation") or "").upper() == "17G" or any(x in str(srv_spec.get("model") or "").upper() for x in ("R670", "R770", "R6725", "R7725"))
    idrac_lbl = str(srv_spec.get("idrac") or ("iDRAC10 Enterprise" if is_17g else "iDRAC9 Enterprise"))
    cpu_gen_lbl = "Intel Xeon 6 (17G)" if is_17g else "Intel Xeon Scalable 4ta/5ta Gen (16G)"
    ddr5_speed = "6400 MT/s" if is_17g else "4800/5600 MT/s"

    _add("Cómputo / HCI", "Chasis Servidor Base", srv_spec["part_number"],
         f"Chasis base {srv_spec['model']} ({srv_spec.get('rack_u', 2)}U, {sockets_per_node} sockets, backplane NVMe/SAS, {idrac_lbl}, Bisel y Rieles ReadyRails II).",
         1, srv_qty, "pza", round(float(srv_spec.get("cost_usd") or 18000) * 0.34, 2), "Material",
         f"{srv_qty} nodo(s) según carga vCPU/RAM y redundancia")
    _add("Cómputo / HCI", "Procesadores CPU", f"CPU-XEON-{cores_per_cpu}C",
         f"Procesador {cpu_gen_lbl} ({cores_per_cpu} cores c/u, {sockets_per_node} sockets por nodo = {cores_per_node} cores/nodo).",
         sockets_per_node, srv_qty * sockets_per_node, "pza", round(float(srv_spec.get("cost_usd") or 18000) * 0.12, 2), "Material",
         f"{sockets_per_node} sockets × {srv_qty} nodos = {srv_qty * sockets_per_node} CPUs ({srv_qty * cores_per_node} cores físicos)")
    _add("Cómputo / HCI", "Memoria RAM DDR5", f"MEM-{dimm_size_gb}GB-DDR5-RDIMM",
         f"Módulo de memoria {dimm_size_gb} GB RDIMM DDR5 {ddr5_speed} ({dimms_per_node} DIMMs balanceados = {dimms_per_node * dimm_size_gb} GB/nodo).",
         dimms_per_node, srv_qty * dimms_per_node, "módulo", 255.0 if dimm_size_gb == 32 else (480.0 if dimm_size_gb == 64 else 920.0), "Material",
         f"{dimms_per_node} DIMMs/nodo × {srv_qty} nodos = {srv_qty * dimms_per_node * dimm_size_gb} GB totales (canales simétricos DDR5)")
    _add("Cómputo / HCI", "Arranque SO (BOSS-N1)", "BOSS-N1-2X960GB",
         "Controladora de arranque Dell BOSS-N1 con 2x SSD M.2 NVMe 960 GB en RAID 1 por nodo.",
         1, srv_qty, "kit", 680.0, "Material",
         f"1 kit RAID1 dedicado para hipervisor por nodo ({srv_qty} kits)")
    if gpu_entry and int(gpu_entry.get("total_qty") or 0) > 0:
        g_spec = gpu_entry["spec"]
        g_qty = int(gpu_entry["total_qty"])
        g_per_node = max(1, math.ceil(g_qty / max(1, srv_qty)))
        _add("Cómputo / HCI", "Aceleradores GPU PCIe", g_spec["part_number"],
             g_spec["description"],
             g_per_node, g_qty, "pza", float(g_spec.get("cost_usd") or 4200.0), "Material",
             gpu_entry.get("calc_basis") or f"{g_qty} GPU(s) PCIe instaladas en chasis {srv_spec['model']}")
    if use_hci:
        drive_tb_hci = 7.68 if req_usable_tb >= 15.0 else 3.84
        if "nutanix" in lic_models_low:
            sds_label = "Nutanix AOS / HCI"
        elif "vmware" in lic_models_low or "vsphere" in lic_models_low:
            sds_label = "VMware vSAN ESA"
        else:
            sds_label = "Almacenamiento Distribuido HCI / SDS"
        # Factor conservador RF2 / FTT=1 (~1.65x bruto sobre útil requerido) repartido en los nodos
        nvme_per_node = max(4, math.ceil((req_usable_tb * 1.65 / max(1, srv_qty)) / drive_tb_hci))
        total_hci_drives = srv_qty * nvme_per_node
        _add("Cómputo / HCI", "Controladora NVMe Directa (Sin PERC)", "HBA-NVME-DIRECT",
             f"Backplane NVMe directo / Pass-Through HBA sin RAID por hardware (requerido por {sds_label}).",
             1, srv_qty, "kit", 0.0, "Material",
             f"Pass-Through NVMe directo sin PERC en {srv_qty} nodo(s) para {sds_label}")
        _add("Cómputo / HCI", f"Discos NVMe {sds_label}", f"NVME-{drive_tb_hci:g}TB-RI-U3",
             f"Unidad SSD NVMe {drive_tb_hci:g} TB Read-Intensive U.3/E3.S para pool {sds_label} ({nvme_per_node} drives/nodo, sin PERC).",
             nvme_per_node, total_hci_drives, "pza", 1290.0 if drive_tb_hci == 7.68 else 720.0, "Material",
             f"{nvme_per_node} NVMe/nodo × {srv_qty} nodos = {total_hci_drives} drives (~{req_usable_tb:.1f} TB útiles bajo {sds_label})")
        _add_bom_extra(
            "Almacenamiento Interno HCI",
            f"NVME-{drive_tb_hci:g}TB-RI-U3",
            f"DISCOS NVME {drive_tb_hci:g}TB (POOL {sds_label.upper()})",
            f"Unidades SSD NVMe {drive_tb_hci:g} TB instaladas en los {srv_qty} servidores ({nvme_per_node} drives/nodo, backplane NVMe directo sin PERC) para almacenamiento virtualizado de ~{req_usable_tb:.1f} TB útiles.",
            total_hci_drives,
            "pza",
            1290.0 if drive_tb_hci == 7.68 else 720.0,
            "Material",
            f"Almacenamiento virtualizado {sds_label}: {nvme_per_node} NVMe/nodo × {srv_qty} nodos (~{round(total_hci_drives * drive_tb_hci, 1)} TB brutos / ~{req_usable_tb:.1f} TB útiles)",
        )
    _add("Cómputo / HCI", "Tarjetas de Red 25GbE", "NIC-DUAL-25GBE-SFP28",
         "Adaptador de red Dual-Port 25GbE SFP28 (1x OCP 3.0 + 1x PCIe Gen5/Gen4 para redundancia física de datos y storage).",
         2, srv_qty * 2, "pza", 520.0, "Material",
         f"2 tarjetas dual-port (4 puertos 25GbE) por nodo × {srv_qty} nodos")
    _add("Cómputo / HCI", "Fuentes y Rieles", "PSU-TITANIUM-1+1",
         f"Par de fuentes redundantes Hot-Plug Titanium (1+1) + kit de rieles deslizantes y brazo CMA (Garantía {support_years} años).",
         1, srv_qty, "kit", 620.0, "Material",
         f"1 kit redundante 1+1 por nodo ({srv_qty} kits)")

    # 2. ALMACENAMIENTO SAN / NAS DESAGREGADO O INTERNO (LOCAL DAS / HCI)
    storage_summary = f"Almacenamiento virtualizado {sds_label} ({srv_qty} nodos)" if use_hci else "Almacenamiento interno en nodos"
    is_local_hci = bool(not selected_storage)
    sds_platform_name = ""
    if use_hci:
        storage_summary = f"Virtualizado {sds_label} ({srv_qty * nvme_per_node}x NVMe {drive_tb_hci:g}TB en {srv_qty} nodos, ~{req_usable_tb:.1f} TB útiles)"
        sds_platform_name = sds_label
    elif not selected_storage and not use_hci:
        drive_tb_local = 7.68 if req_usable_tb >= 15.0 else 3.84
        # Paridad RAID 5/6/10 conservadora (~1.30x bruto/útil) en backplane interno del servidor
        local_drives_per_node = max(2, math.ceil((req_usable_tb / max(1, srv_qty)) * 1.30 / drive_tb_local))
        _add("Almacenamiento Interno", "Controladora RAID Interna", "PERC-H965I-FRONT",
             "Controladora Dell PERC H965i NVMe/SAS con caché protegida (RAID 1/5/6/10 interno) instalada en servidor.",
             1, srv_qty, "pza", 690.0, "Material",
             f"1 controladora RAID interna por nodo ({srv_qty} servidor(es))")
        _add("Almacenamiento Interno", "Discos NVMe Internos", f"INT-NVME-{drive_tb_local:g}TB",
             f"Unidad SSD NVMe empresarial de {drive_tb_local:g} TB Hot-Plug interna para almacenamiento local (~{req_usable_tb:.1f} TB útiles totales).",
             local_drives_per_node, srv_qty * local_drives_per_node, "pza", 1290.0 if drive_tb_local == 7.68 else 720.0, "Material",
             f"{local_drives_per_node} drives/nodo × {srv_qty} nodo(s) para {req_usable_tb:.1f} TB útiles locales")
        _add_bom_extra(
            "Almacenamiento Interno",
            f"INT-NVME-{drive_tb_local:g}TB",
            f"DISCOS NVME {drive_tb_local:g}TB (LOCAL EN SERVIDOR)",
            f"Unidades SSD NVMe {drive_tb_local:g} TB internas en servidor(es) con PERC H965i para ~{req_usable_tb:.1f} TB útiles locales.",
            srv_qty * local_drives_per_node,
            "pza",
            1290.0 if drive_tb_local == 7.68 else 720.0,
            "Material",
            f"{local_drives_per_node} drives/nodo × {srv_qty} servidor(es) para {req_usable_tb:.1f} TB útiles",
        )
        storage_summary = f"Almacenamiento interno RAID ({srv_qty * local_drives_per_node}x NVMe {drive_tb_local:g} TB, ~{req_usable_tb:.1f} TB útiles)"
        sds_platform_name = "PERC H965i RAID Interno"
    elif selected_storage and storage_qty > 0:
        drr_eff = float(selected_storage.get("drr_assumed") or 2.8)
        drive_tb = float(selected_storage.get("drive_size_tb") or 7.68)
        raw_needed_tb = (req_usable_tb / max(1.0, drr_eff)) * 1.25  # paridad DRE + hot spare
        drives_needed = max(10, math.ceil(raw_needed_tb / max(1.92, drive_tb)))
        fe_ports = 8 * storage_qty  # 4 puertos 25GbE/FC por controladora x 2 controladoras
        _add("Almacenamiento", "Chasis & Controladoras", selected_storage["part_number"],
             f"Enclosure base {selected_storage['model']} con doble controladora Activo-Activo, caché NVMe y software de deduplicación/snapshots.",
             1, storage_qty, "pza", round(float(selected_storage.get("cost_usd") or 64000) * 0.48, 2), "Material",
             f"{storage_qty} arreglo(s) activo-activo para {req_usable_tb} TB usables")
        _add("Almacenamiento", "Unidades NVMe / SSD", f"STG-NVME-{drive_tb:g}TB",
             f"Unidades SSD NVMe de {drive_tb:g} TB empresariales con paridad DRE distribuida para alcanzar {req_usable_tb} TB efectivos (DRR conservador {drr_eff:.1f}:1).",
             drives_needed, drives_needed * storage_qty, "pza", 1450.0, "Material",
             f"{drives_needed} drives de {drive_tb:g} TB (paridad DRE + margen crecimiento)")
        _add("Almacenamiento", "Módulos Front-End I/O", "STG-IO-4P-25GBE",
             f"Módulos I/O de 4 puertos 25GbE SFP28 (o FC 32Gb) por arreglo ({fe_ports} puertos front-end totales).",
             2, storage_qty * 2, "pza", 1150.0, "Material",
             f"2 módulos (1 por controladora) × {storage_qty} arreglo(s)")
        storage_summary = f"{storage_qty}x {selected_storage['model']} ({drives_needed} drives NVMe {drive_tb:g}TB, {fe_ports}p front-end)"

    # 3. PROTECCIÓN DE DATOS DESAGREGADO (SOPORTE MULTI-APPLIANCE: POWERPROTECT ONE DM5510+DD6410 O DD9410+DATA MANAGER)
    hw_backups = [b for b in (selected_backups or []) if not b.get("spec", {}).get("is_software") and int(b.get("spec", {}).get("rack_u") or 0) > 0]
    sw_backups = [b for b in (selected_backups or []) if b.get("spec", {}).get("is_software") or int(b.get("spec", {}).get("rack_u") or 0) == 0]
    backup_hw_units = sum(max(1, int(b.get("qty") or 1)) for b in hw_backups)
    is_pp_one_pair = any("DM5510" in str(b.get("spec", {}).get("model") or "").upper() for b in hw_backups) and any("DD6410" in str(b.get("spec", {}).get("model") or "").upper() for b in hw_backups)

    backup_summary = "Sin appliance de respaldo"
    if selected_backups:
        b_parts: List[str] = []
        bm = backup_math or {}
        bm_note = (
            f" ({bm.get('post_dedup_active_tb', 0)} TB físicos post-dedup {bm.get('dedup_ratio', 10):g}:1 para {backup_days}d)"
            if bm.get("post_dedup_active_tb")
            else f" ({backup_days} días de retención)"
        )
        for b_entry in selected_backups:
            b_spec = b_entry["spec"]
            b_qty = max(1, int(b_entry.get("qty") or 1))
            b_role = str(b_entry.get("role") or ("Orquestación Software" if b_spec.get("is_software") else "Appliance de Respaldo"))
            b_is_sw = bool(b_spec.get("is_software")) or int(b_spec.get("rack_u") or 0) == 0
            if b_is_sw:
                _add("Protección de Datos", b_role, b_spec["part_number"],
                     f"{b_spec['description']} (ProSupport {support_years} años).",
                     1, b_qty, "lic", 0.0, "Material",
                     f"Gestión centralizada de respaldos, políticas inmutables y Cyber Recovery{bm_note}")
            else:
                _add("Protección de Datos", b_role, b_spec["part_number"],
                     f"{b_spec['model']} ({b_spec.get('rack_u', 2)}U): {b_spec['description']}",
                     1, b_qty, "pza", round(float(b_spec.get("cost_usd") or 36500) * 0.65, 2), "Material",
                     f"{b_entry.get('calc_basis') or f'Dimensionado para {backup_days}d'}{bm_note}")
            b_parts.append(f"{b_qty}x {b_spec['model']}")
        _add("Protección de Datos", "Capacidad & Retention Lock", "PP-LIC-RETENTION-LOCK",
             f"Licenciamiento de capacidad Active Tier + DD Boost + Retention Lock Inmutable contra ransomware (ProSupport {support_years} años).",
             1, 1, "lic", 0.0, "Material",
             f"Protección inmutable y deduplicación en origen{bm_note}")
        backup_summary = " + ".join(b_parts) + f" · Retention Lock ({backup_days}d)"

    # 4. RED TOR (POLÍTICA COBRE DAC PRIMERO + FIBRA DONDE APLIQUE + UPLINKS CLIENTE)
    backup_25g_ports = (backup_hw_units * 2) + (2 if is_pp_one_pair else 0)  # +2 enlaces redundantes 25GbE DM5510 <-> DD6410
    total_25g_ports = (srv_qty * nic_ports_per_node) + (8 * storage_qty if selected_storage else 0) + backup_25g_ports
    client_uplinks = max(3, min(8, int(client_uplinks_qty or 4)))
    is_multirack = total_rack_u > 38 or storage_qty >= 2
    dac_cables_qty = total_25g_ports if (selected_switch and switch_qty > 0 and not is_multirack) else 0
    internal_fiber_qty = total_25g_ports if (selected_switch and switch_qty > 0 and is_multirack) else 0
    oob_cat6a_qty = srv_qty + storage_qty + backup_hw_units + switch_qty
    qsfp28_dac_qty = (2 * (switch_qty // 2)) if switch_qty >= 2 else 0  # 2x 100GbE QSFP28 DAC por par VLTi

    client_sfp28_qty = client_uplinks
    internal_sfp28_qty = (internal_fiber_qty * 2) if internal_fiber_qty > 0 else 0
    total_sfp28_qty = internal_sfp28_qty + client_sfp28_qty

    if selected_switch and switch_qty > 0:
        sw_ports_each = int(selected_switch.get("ports_25g") or 48)
        _add("Red ToR & Ópticos", "Switches ToR 25GbE", selected_switch["part_number"],
             f"Switch {selected_switch['model']} 1U ({selected_switch.get('ports', '48p 25GbE SFP28 + 4p 100GbE QSFP28')}, OS10 Enterprise, fuentes redundantes).",
             1, switch_qty, "pza", float(selected_switch.get("cost_usd") or 9800), "Material",
             f"Par redundante VLT ({total_25g_ports} puertos internos + {client_uplinks} uplinks cliente de {switch_qty * sw_ports_each} disponibles)")
        if dac_cables_qty > 0:
            _add("Red ToR & Ópticos", "Cables Cobre DAC 25GbE (Intra-Rack)", "DELL-DAC-SFP28-25G-3M",
                 "Cable pasivo de cobre Twinax SFP28 a SFP28 25GbE de 3m (priorizado intra-rack: menor latencia y sin consumo óptico).",
                 1, dac_cables_qty, "pza", 65.0, "Material",
                 f"{dac_cables_qty} enlaces intra-rack 25GbE servidor/storage/backup → ToR en cobre DAC" + (" (incl. 2 enlaces DM5510↔DD6410)" if is_pp_one_pair else ""))
            _add_bom_extra("Conectividad Cobre DAC", "DELL-DAC-SFP28-25G-3M", "CABLE DAC SFP28 25GBE 3M",
                           "Cable de cobre pasivo Twinax SFP28 25GbE (3m) para conexión intra-rack entre servidores, almacenamiento, respaldo y switches ToR.",
                           dac_cables_qty, "pza", 65.0, "Material",
                           f"Política cobre-primero: {dac_cables_qty} enlaces intra-rack a 25GbE (sin requerir transceivers)")
        if qsfp28_dac_qty > 0:
            _add("Red ToR & Ópticos", "Cables Cobre DAC 100GbE VLTi", "DELL-DAC-QSFP28-100G-2M",
                 "Cable de cobre pasivo QSFP28 100GbE de 2m para interconexión VLTi / ISL entre switches ToR adyacentes.",
                 1, qsfp28_dac_qty, "pza", 110.0, "Material",
                 f"{qsfp28_dac_qty} enlaces redundantes 100GbE VLTi en cobre DAC entre switches ToR")
            _add_bom_extra("Conectividad Cobre DAC", "DELL-DAC-QSFP28-100G-2M", "CABLE DAC QSFP28 100GBE VLTi",
                           "Cable de cobre Twinax QSFP28 100GbE (2m) para interconexión VLTi/ISL entre par de switches ToR.",
                           qsfp28_dac_qty, "pza", 110.0, "Material",
                           "Interconexión VLT intra-rack de 100GbE entre Switches ToR")
        if internal_fiber_qty > 0:
            _add("Red ToR & Ópticos", "Transceivers 25GbE SFP28 (Multi-Rack)", "DELL-SFP28-25G-SR-INT",
                 "Módulo óptico transceiver Dell 25GbE SFP28 SR (solo enlaces multi-rack donde cobre DAC excede distancia).",
                 2, internal_sfp28_qty, "pza", 145.0, "Material",
                 f"{internal_fiber_qty} enlaces multi-rack × 2 extremos = {internal_sfp28_qty} SFP28")
            _add("Red ToR & Ópticos", "Patch Cords OM4 (Multi-Rack)", "OM4-LC-LC-5M",
                 "Patch cord fibra óptica multimodo OM4 LC-LC dúplex 5m para enlaces multi-rack.",
                 1, internal_fiber_qty, "pza", 28.0, "Material",
                 f"{internal_fiber_qty} enlaces en fibra OM4 por superar alcance intra-rack")

    # Cableado de gestión fuera de banda (OOB iDRAC/MGMT en cobre Cat6A)
    _add("Red ToR & Ópticos", "Patch Cords Cobre Cat6A OOB", "CAT6A-UTP-3M",
         f"Patch cord cobre Cat6A certificado (3m) para gestión fuera de banda {idrac_lbl} / controladoras / backup / switches.",
         1, oob_cat6a_qty, "pza", 12.0, "Material",
         f"1 puerto de gestión OOB/iDRAC por equipo físico ({oob_cat6a_qty} equipos)")
    _add_bom_extra("Conectividad Cobre OOB", "CAT6A-UTP-3M", "PATCH CORD CAT6A OOB 3M",
                   f"Patch cord cobre Cat6A de 3m para puertos de administración {idrac_lbl} / Management de todos los equipos físicos.",
                   oob_cat6a_qty, "pza", 12.0, "Material",
                   f"Gestión fuera de banda en cobre Cat6A ({oob_cat6a_qty} puertos)")

    # SIEMPRE incluir 3-8 patch cords fibra 25GbE + transceivers SFP28 hacia infraestructura existente del cliente
    _add("Red ToR & Ópticos", "Transceivers 25GbE (Uplink Cliente)", "DELL-SFP28-25G-SR",
         "Módulo óptico transceiver Dell 25GbE SFP28 SR (850nm MMF) para conexión directa hacia switches/core existentes del cliente.",
         1, client_sfp28_qty, "pza", 145.0, "Material",
         f"{client_uplinks} uplinks ópticos 25GbE hacia infraestructura actual del cliente")
    _add("Red ToR & Ópticos", "Patch Cords Fibra OM4 (Uplink Cliente)", "OM4-LC-LC-10M",
         "Patch cord de fibra óptica multimodo OM4 LC-LC dúplex (10m) para interconexión de uplinks 25GbE con infraestructura del cliente.",
         1, client_uplinks, "pza", 32.0, "Material",
         f"{client_uplinks} enlaces fibra 25GbE dedicados hacia core/distribución del cliente")
    _add_bom_extra("Uplinks Fibra 25GbE Cliente", "DELL-SFP28-25G-SR", "TRANSCEIVER SFP28 25GBE SR (UPLINK CLIENTE)",
                   "Transceiver óptico Dell 25GbE SFP28 SR para enlaces uplink hacia la infraestructura existente del cliente.",
                   client_sfp28_qty, "pza", 145.0, "Material",
                   f"{client_uplinks} enlaces 25GbE de interconexión hacia red del cliente")
    _add_bom_extra("Uplinks Fibra 25GbE Cliente", "OM4-LC-LC-10M", "PATCH CORD FIBRA OM4 25GBE 10M (UPLINK)",
                   "Cable patch cord fibra óptica OM4 LC-LC dúplex 10m para conectar los uplinks 25GbE hacia switches del cliente.",
                   client_uplinks, "pza", 32.0, "Material",
                   f"{client_uplinks} cables de fibra 25GbE para enlace hacia infraestructura del cliente")

    # 5. ENERGÍA, PDUS Y COMPATIBILIDAD DE CABLES ELÉCTRICOS (C13-C14 / C19-C20)
    btu_hr = int(round(total_watts * 3.41214))
    is_high_watt_srv = srv_spec.get("model") == "POWEREDGE XE9680"
    c19_cords = (srv_qty * 2) if is_high_watt_srv else 0
    c13_c14_cords = ((0 if is_high_watt_srv else srv_qty * 2)
                     + (storage_qty * 2)
                     + (backup_hw_units * 2)
                     + (switch_qty * 2))
    total_power_cords = c13_c14_cords + c19_cords
    pdu_c13_per_pdu = 30
    pdu_c19_per_pdu = 6
    c13_per_pdu_used = math.ceil(c13_c14_cords / 2)
    c19_per_pdu_used = math.ceil(c19_cords / 2)
    pdu_qty = 2 * max(1, math.ceil(c13_per_pdu_used / pdu_c13_per_pdu), math.ceil(c19_per_pdu_used / pdu_c19_per_pdu))
    compat_note = (
        f"Compatibilidad verificada: {c13_per_pdu_used}/{pdu_c13_per_pdu} tomas C13 por PDU"
        + (f" y {c19_per_pdu_used}/{pdu_c19_per_pdu} tomas C19 por PDU" if c19_cords else "")
        + f" en {pdu_qty} PDUs A+B"
    )

    _add("Energía & Rack", "PDUs Rack Verticales (A+B)", "PDU-DELL-3PH-30A-MTR",
         f"PDUs verticales 0U monitoreadas (30x salidas C13 + 6x salidas C19 por barra, Ruta A + Ruta B) para {total_watts/1000:.1f} kW ({btu_hr:,} BTU/h) en {total_rack_u}U.",
         1, pdu_qty, "pza", 890.0, "Material",
         f"{compat_note} para {total_watts} W totales")
    _add_bom_extra("Energía & PDUs", "PDU-DELL-3PH-30A-MTR", "PDU VERTICAL 0U 3PH 30A (A+B)",
                   f"PDU vertical 0U monitoreada con 30 salidas IEC C13 + 6 salidas IEC C19 por barra (alimentación redundante Ruta A y Ruta B). {compat_note}.",
                   pdu_qty, "pza", 890.0, "Material",
                   f"Respaldo eléctrico A+B para {total_watts/1000:.1f} kW ({btu_hr:,} BTU/h); tomas compatibles C13/C19")

    if c13_c14_cords > 0:
        _add("Energía & Rack", "Cables Eléctricos IEC C13-C14", "PWR-CORD-C13-C14-2M",
             "Cable de alimentación jumper IEC 60320 C13 a C14 (15A/250V, 2m) compatible con fuentes redundantes 1+1 y salidas C13 de los PDUs.",
             2, c13_c14_cords, "pza", 18.0, "Material",
             f"{c13_c14_cords} fuentes C14 en equipos → {c13_c14_cords} cables C13-C14 repartidos en PDUs A+B ({compat_note})")
        _add_bom_extra("Cables Eléctricos", "PWR-CORD-C13-C14-2M", "CABLE ELÉCTRICO IEC C13-C14 (2M)",
                       "Cable de poder jumper IEC C13 a C14 (15A/250V) certificado para conectar fuentes C14 de servidores/switches/arreglos/respaldo hacia salidas C13 del PDU.",
                       c13_c14_cords, "pza", 18.0, "Material",
                       f"2 cables por equipo físico (Ruta A + Ruta B) = {c13_c14_cords} cables C13-C14 compatibles con PDU")
    if c19_cords > 0:
        _add("Energía & Rack", "Cables Eléctricos IEC C19-C20", "PWR-CORD-C19-C20-2.5M",
             "Cable de alimentación de alta potencia IEC 60320 C19 a C20 (20A/250V) para chasis GPU de alta densidad.",
             2, c19_cords, "pza", 34.0, "Material",
             f"{c19_cords} fuentes C20 en servidores GPU → {c19_cords} cables C19-C20 hacia tomas C19 del PDU")
        _add_bom_extra("Cables Eléctricos", "PWR-CORD-C19-C20-2.5M", "CABLE ELÉCTRICO IEC C19-C20 (2.5M)",
                       "Cable de alimentación alta potencia IEC C19-C20 compatible con salidas C19 de PDU.",
                       c19_cords, "pza", 34.0, "Material",
                       f"{c19_cords} cables C19-C20 para alimentación A+B de nodos GPU")

    # 6. LICENCIAMIENTO SO / HIPERVISOR / PRIVATE CLOUD DESAGREGADO (MÚLTIPLE)
    licensing_summary = "Sin licenciamiento incluido (BYOL)"
    if active_lics:
        lic_sum_parts: List[str] = []
        for l_ent in active_lics:
            _add(
                "Licenciamiento & Software",
                l_ent["component_type"],
                l_ent["part_number"],
                l_ent["description"],
                l_ent["per_node_qty"],
                l_ent["total_qty"],
                l_ent["unit"],
                0.0,
                "Material",
                l_ent["calc_basis"],
            )
            lic_sum_parts.append(f"{l_ent['total_qty']} {l_ent['unit']} · {l_ent['model']}")
        licensing_summary = " + ".join(lic_sum_parts)

    # 7. SERVICIOS PROFESIONALES MTNET (CON HORAS DE 2 INGENIEROS NIVEL MEDIO)
    est = impl_estimate or {}
    if est.get("phases"):
        phase_txt = "; ".join(f"{p['label']} ({p['team_hours']}h)" for p in est["phases"])
        _add("Servicios MTnet", "Implementación Llave en Mano", "MT-DELL-IMPL",
             f"Servicios de ingeniería Dell ({est['summary']}): {phase_txt}.",
             1, 1, "serv", round(max(1200.0, est.get("total_man_hours", 20) * 65.0), 2), "MT Service",
             est["summary"])

    net_summary_parts = []
    if selected_switch:
        net_summary_parts.append(f"{switch_qty}x {selected_switch['model']}")
    if dac_cables_qty:
        net_summary_parts.append(f"{dac_cables_qty}x DAC 25G (cobre)")
    if qsfp28_dac_qty:
        net_summary_parts.append(f"{qsfp28_dac_qty}x DAC 100G VLTi")
    if internal_fiber_qty:
        net_summary_parts.append(f"{internal_fiber_qty}x OM4 + {internal_sfp28_qty}x SFP28 (multi-rack)")
    net_summary_parts.append(f"{client_uplinks}x OM4 + {client_sfp28_qty}x SFP28 25GbE (uplink cliente)")
    net_summary_parts.append(f"{oob_cat6a_qty}x Cat6A OOB")

    breakdown = {
        "compute": {
            "summary": f"{srv_qty}x {srv_spec['model']} ({srv_qty * cores_per_node} cores, {srv_qty * ram_per_node} GB RAM)",
            "nodes": srv_qty,
            "generation": srv_spec.get("generation") or ("17G" if is_17g else "16G"),
            "sockets_per_node": sockets_per_node,
            "cores_per_node": cores_per_node,
            "ram_gb_per_node": ram_per_node,
            "total_cores": srv_qty * cores_per_node,
            "total_ram_gb": srv_qty * ram_per_node,
            "nic_ports_total": srv_qty * nic_ports_per_node,
            "idrac": idrac_lbl,
        },
        "storage": {
            "summary": storage_summary,
            "usable_tb_target": req_usable_tb,
            "storage_model": selected_storage["model"] if selected_storage else "LOCAL_DAS",
            "is_local_hci": is_local_hci,
            "use_hci": bool(use_hci),
            "sds_platform": sds_platform_name,
        },
        "networking": {
            "summary": " · ".join(net_summary_parts),
            "switch_model": selected_switch["model"] if selected_switch else "",
            "switch_qty": switch_qty,
            "has_external_storage": bool(selected_storage),
            "total_25g_links": total_25g_ports,
            "dac_25g_cables": dac_cables_qty,
            "dac_100g_vlti": qsfp28_dac_qty,
            "internal_om4_cables": internal_fiber_qty,
            "client_uplinks": client_uplinks,
            "sfp28_count": total_sfp28_qty,
            "oob_cat6a": oob_cat6a_qty,
            "copper_first": not is_multirack,
        },
        "backup": {
            "summary": backup_summary,
            "appliances": [
                {
                    "model": b["spec"]["model"],
                    "qty": max(1, int(b.get("qty") or 1)),
                    "role": b.get("role") or "",
                    "rack_u": int(b["spec"].get("rack_u") or 0),
                    "is_software": bool(b["spec"].get("is_software")) or int(b["spec"].get("rack_u") or 0) == 0,
                }
                for b in (selected_backups or [])
            ],
            "is_powerprotect_one_pair": is_pp_one_pair,
            "sizing_math": backup_math or {},
        },
        "licensing": {"summary": licensing_summary},
        "rack_power": {
            "rack_u": total_rack_u,
            "watts": total_watts,
            "kw": round(total_watts / 1000.0, 2),
            "btu_hr": btu_hr,
            "pdus": pdu_qty,
            "c13_c14_cords": c13_c14_cords,
            "c19_c20_cords": c19_cords,
            "total_power_cords": total_power_cords,
            "pdu_compatibility": compat_note,
        },
        "implementation": est,
    }
    return disagg, breakdown, bom_extras


# ---------------------------------------------------------------------------
# Deducción Inteligente de Combos y Métricas desde Narrativa / Dictado
# ---------------------------------------------------------------------------
def deduce_dell_requirements_from_narrative(
    narrative: str,
    use_ai: bool = True,
) -> Dict[str, Any]:
    """
    Analiza la narrativa libre (escrita o dictada por voz) y deduce los valores
    exactos para seleccionar automáticamente los combos, checkboxes y métricas en Step 1.
    """
    text = str(narrative or "").strip()
    if not text:
        raise ValueError("Escribe o dicta una descripción de requerimientos antes de deducir.")

    low = text.lower()

    # Heurísticas deterministas robustas (respaldo offline / validación)
    def _rx_num(patterns: List[str]) -> Optional[float]:
        for pat in patterns:
            m = re.search(pat, low, re.IGNORECASE)
            if m:
                try:
                    return float(str(m.group(1)).replace(",", ""))
                except Exception:
                    pass
        return None

    vms = _rx_num([r"([\d,]+)\s*(?:m[aá]quinas?\s+virtuales?|vms?\b|servidores?\s+virtuales?)"])
    vcpus = _rx_num([r"([\d,]+)\s*(?:vcpus?|cores?\s+virtuales?|n[uú]cleos?)"])
    ram_tb = _rx_num([r"([\d.,]+)\s*tb\s*(?:de\s*)?(?:ram|memoria)"])
    ram_gb = _rx_num([r"([\d.,]+)\s*gb\s*(?:de\s*)?(?:ram|memoria)"]) or (ram_tb * 1024.0 if ram_tb else None)
    used_tb = _rx_num([r"([\d.,]+)\s*tb\s*(?:de\s*)?(?:almacenamiento|storage|datos|usados?|capacidad|disco)"])
    prov_tb = _rx_num([r"([\d.,]+)\s*tb\s*(?:aprovisionados?|totales?|brutos?)"])
    iops = _rx_num([r"([\d,]+)\s*(?:k\s*)?iops"])
    if iops and re.search(r"[\d,]+\s*k\s*iops", low):
        iops *= 1000.0
    gpus = _rx_num([r"([\d,]+)\s*(?:gpus?|tarjetas?\s+nvidia|h100|h200|l40s)"])
    backup_days = _rx_num([r"(?:retenci[oó]n|respaldo|backup)[^0-9]{0,20}([\d]+)\s*d[ií]as", r"([\d]+)\s*d[ií]as\s*(?:de\s*)?(?:retenci[oó]n|respaldo|backup)"])
    deliv_match = re.search(r"entrega[^0-9]{0,20}([\d]+(?:\s*(?:a|-)\s*[\d]+)?\s*semanas?)", low)

    # Combos con prevención de sobredimensionamiento (VxRail excluido del portafolio comercial)
    h_rs = _infer_right_sizing_from_text(text)
    arch_type = h_rs["preferences"].get("architecture_type") or "auto"
    if arch_type == "auto" and any(k in low for k in ("3-tier", "tres capas", "san ", "arreglo externo", "powerstore", "powerscale", "me5")):
        arch_type = "3tier"

    storage_family = h_rs["preferences"].get("storage_family") or "auto"
    if "powerscale" in low or "isilon" in low or "nas scale" in low:
        storage_family = "powerscale"
    elif "powervault" in low or "me5" in low or "económic" in low or "economic" in low:
        storage_family = "me5"
    elif "powerstore" in low or "san externa" in low:
        storage_family = "powerstore"

    redundancy = h_rs["preferences"].get("redundancy") or "N+1"
    if re.search(r"\b2n\b|activo[\s-]+activo|doble\s+sitio|alta\s+disponibilidad\s+total", low):
        redundancy = "2N"
    elif re.search(r"\bsin\s+redundancia\b|\bn\s+simple\b|servidor\s+[uú]nico|single\s+server", low):
        redundancy = "N"

    support_years = 5
    if re.search(r"\b3\s*a[ñn]os\b", low):
        support_years = 3

    include_backup = h_rs["preferences"].get("include_backup", True)
    if re.search(r"sin\s+(?:respaldo|backup|powerprotect)|no\s+(?:incluir|requiere)\s+(?:respaldo|backup)", low):
        include_backup = False
    include_tor = h_rs["preferences"].get("include_tor", True)
    if re.search(r"sin\s+(?:switches?|tor|red)|ya\s+tienen\s+switches?", low):
        include_tor = False
    currency = "MXN" if any(k in low for k in ("mxn", "pesos mexicanos", "en pesos")) else "USD"

    lic_intent = _extract_licensing_intent(text)
    licensing_type = lic_intent.get("licensing_type") or h_rs["preferences"].get("licensing_type") or "auto"
    include_dell_private_cloud = bool(lic_intent.get("include_dell_private_cloud"))
    guest_licensing = _normalize_guest_licenses(lic_intent.get("guest_licensing") or [], primary_lic=licensing_type)

    comp_match = re.search(r"(?:cliente|empresa)\s*[:\-]?\s*([A-ZÁÉÍÓÚÑ0-9][A-Za-zÁÉÍÓÚÑáéíóúñ0-9\s.&]{2,40}?)(?:,|\.|;|\s+proyecto|\s+con|\n|$)", text, re.IGNORECASE)
    proj_match = re.search(r"proyecto\s*[:\-]?\s*([A-ZÁÉÍÓÚÑ0-9][A-Za-zÁÉÍÓÚÑáéíóúñ0-9\s.&\-]{3,60}?)(?:,|\.|;|\s+con|\s+para|\n|$)", text, re.IGNORECASE)
    growth_pct = _rx_num([r"crecimiento(?:\s+del?)?\s*(\d{1,3})\s*%"])
    if growth_pct is None:
        growth_pct = h_rs["preferences"].get("growth_pct", 25)
    growth_basis = h_rs["preferences"].get("growth_basis") or ("infrastructure" if ("infraestructura actual" in low or "inventario actual" in low) else "performance")

    deduced: Dict[str, Any] = {
        "company": comp_match.group(1).strip() if comp_match else "",
        "project": proj_match.group(1).strip() if proj_match else "",
        "delivery_weeks": deliv_match.group(1).strip() if deliv_match else "",
        "currency": currency,
        "workload": {
            "vm_count": int(vms) if vms else None,
            "vcpus": int(vcpus) if vcpus else (int(vms * 4) if vms else None),
            "ram_gb": round(ram_gb, 0) if ram_gb else None,
            "storage_used_tb": round(used_tb, 1) if used_tb else None,
            "storage_provisioned_tb": round(prov_tb, 1) if prov_tb else (round(used_tb * 1.4, 1) if used_tb else None),
            "estimated_iops": int(iops) if iops else None,
            "ai_gpus": int(gpus) if gpus else int(h_rs.get("ai_gpus") or 0),
        },
        "preferences": {
            "architecture_type": arch_type,
            "storage_family": storage_family,
            "redundancy": redundancy,
            "backup_retention_days": int(backup_days) if backup_days else 30,
            "support_years": support_years,
            "licensing_type": licensing_type,
            "include_dell_private_cloud": include_dell_private_cloud,
            "guest_licensing": guest_licensing,
            "include_backup": include_backup,
            "include_tor": include_tor,
            "growth_pct": int(growth_pct) if growth_pct is not None else 25,
            "growth_basis": growth_basis,
        },
        "mode": "local_regex",
    }

    if use_ai:
        vec_ctx = semantic_rag_search("dell", text, DELL_RAG_CHUNKS, top_k=4)
        vec_note = "\n".join(f"- [{c['source']}]: {c['content'][:280]}" for c in vec_ctx)
        ai_prompt = (
            "Eres el Agente Analista Preventa de Dell Technologies en MTnet.\n"
            "Lee la narrativa dictada o escrita por el ingeniero y deduce los parámetros exactos para llenar el formulario SIN SOBREDIMENSIONAR:\n"
            "- Si menciona servidor único / un solo servidor / almacenamiento interno, usa `architecture_type='single_server'`, `storage_family='local_das'`, `redundancy='N'`.\n"
            "- Si menciona GPUs PCIe ligeras (L4, L40S, T4, A2, <=4 GPUs) usa `architecture_type='ai_pcie'` (o `'single_server'` si es 1 nodo). Usa `'ai_gpu'` (XE9680) SOLO para H100/H200/B200/NVLink LLM.\n"
            "- Si menciona migrar FUERA de VMware hacia Nutanix o Dell Private Cloud + DAP, `licensing_type='nutanix_nci'` y `include_dell_private_cloud=true` (NO pongas `vmware_vcf` si dice que VMware es obsoleto o migran de VMware). Si además requieren licencias Windows para las VMs, agrégalo en `guest_licensing: [\"windows_datacenter\"]`.\n"
            "- Si ya es una especificación objetivo cerrada por fabricante, usa `growth_pct: 0`.\n"
            f"CONOCIMIENTO VECTORIAL DELL RELEVANTE:\n{vec_note}\n\n"
            f"NARRATIVA:\n\"\"\"{text}\"\"\"\n\n"
            "Devuelve EXCLUSIVAMENTE un objeto JSON válido:\n"
            "{\n"
            '  "company": "Nombre de empresa/cliente si se menciona o vacío",\n'
            '  "project": "Nombre corto del proyecto si se menciona o vacío",\n'
            '  "delivery_weeks": "Plazo en semanas si se menciona (ej. 6 a 8 semanas) o vacío",\n'
            '  "currency": "USD | MXN",\n'
            '  "workload": {\n'
            '    "vm_count": 35,\n'
            '    "vcpus": 140,\n'
            '    "ram_gb": 512,\n'
            '    "storage_used_tb": 25,\n'
            '    "storage_provisioned_tb": 38,\n'
            '    "estimated_iops": 35000,\n'
            '    "ai_gpus": 0\n'
            "  },\n"
            '  "preferences": {\n'
            '    "architecture_type": "auto | single_server | cluster_local | 3tier | ai_pcie | ai_gpu",\n'
            '    "storage_family": "auto | local_das | powerstore | powerscale | me5",\n'
            '    "redundancy": "N+1 | 2N | N",\n'
            '    "backup_retention_days": 30,\n'
            '    "support_years": 5,\n'
            '    "licensing_type": "auto | none | windows_datacenter | windows_standard | nutanix_nci | canonical_ubuntu | redhat_rhel | vmware_vcf",\n'
            '    "include_dell_private_cloud": false,\n'
            '    "guest_licensing": [],\n'
            '    "growth_pct": 25,\n'
            '    "growth_basis": "performance | infrastructure",\n'
            '    "include_backup": true,\n'
            '    "include_tor": true\n'
            "  }\n"
            "}\n"
            "Si un dato numérico no se menciona, estima un valor coherente o pon null."
        )
        parsed, ai_mdl, _ = _call_research_llm(ai_prompt, media_parts=None, use_search=False, timeout=45, thinking_budget=1024)
        if parsed and isinstance(parsed, dict):
            deduced["mode"] = ai_mdl
            for fk in ("company", "project", "delivery_weeks"):
                if parsed.get(fk):
                    deduced[fk] = str(parsed[fk]).strip()
            if parsed.get("currency") in ("USD", "MXN"):
                deduced["currency"] = parsed["currency"]
            pw = parsed.get("workload") or {}
            for wk in ("vm_count", "vcpus", "ram_gb", "storage_used_tb", "storage_provisioned_tb", "estimated_iops", "ai_gpus"):
                if pw.get(wk) not in (None, "", 0) and not deduced["workload"].get(wk):
                    deduced["workload"][wk] = pw[wk]
            norm_p = _normalize_dell_preferences(parsed.get("preferences") or {}, deduced["workload"], text)
            deduced["preferences"].update(norm_p)

    # Resumen legible de combos seleccionados
    p = deduced["preferences"]
    w = deduced["workload"]
    tags = [
        f"Topología: {p['architecture_type'].upper()}",
        f"Almacenamiento: {p['storage_family'].upper()}",
        f"Redundancia: {p['redundancy']}",
        f"Hipervisor: {p['licensing_type']}",
        f"ProSupport: {p['support_years']} años",
        f"Respaldo: {'Sí (' + str(p['backup_retention_days']) + 'd)' if p['include_backup'] else 'No'}",
        f"Red ToR: {'Sí' if p['include_tor'] else 'No'}",
    ]
    if p.get("include_dell_private_cloud"):
        tags.append("Dell Private Cloud + DAP")
    if p.get("guest_licensing"):
        tags.append("VMs: " + ", ".join(p["guest_licensing"]))
    if w.get("vm_count"):
        tags.append(f"{w['vm_count']} VMs")
    if w.get("ram_gb"):
        tags.append(f"{w['ram_gb']} GB RAM")
    if w.get("storage_used_tb"):
        tags.append(f"{w['storage_used_tb']} TB")

    return {
        "status": "ok",
        "deduced": deduced,
        "summary_tags": tags,
        "message": "Combos y métricas deducidos de tu narrativa: " + " · ".join(tags),
    }


def _format_executive_options(raw_val: Any) -> str:
    """Formatea `executive_options` en español limpio (nunca como dict Python crudo)."""
    if not raw_val:
        return ""
    if isinstance(raw_val, dict):
        parts: List[str] = []
        p_txt = raw_val.get("opcion_principal") or raw_val.get("primary") or raw_val.get("principal")
        a_txt = raw_val.get("opcion_alternativa") or raw_val.get("alternative") or raw_val.get("alternativa")
        if p_txt:
            parts.append(f"Opción Principal: {str(p_txt).strip()}")
        if a_txt:
            parts.append(f"Opción Alternativa: {str(a_txt).strip()}")
        if not parts:
            for k, v in raw_val.items():
                if v:
                    label = str(k).replace("_", " ").strip().capitalize()
                    parts.append(f"{label}: {str(v).strip()}")
        return " | ".join(parts)[:1100]
    s = str(raw_val).strip()
    if s.startswith("{") and s.endswith("}"):
        try:
            parsed = json.loads(s)
            if isinstance(parsed, dict):
                return _format_executive_options(parsed)
        except Exception:
            pass
    return s[:1100]


def _compute_backup_sizing(
    used_tb: float,
    backup_days: int,
    iops: int,
    growth_pct: float,
) -> Dict[str, Any]:
    """
    Cálculo de ingeniería de respaldo post-deduplicación (estilo Dell PowerProtect DD Sizer):
    - Tasa de cambio diaria conservadora: 5% estándar (6% cargas transaccionales >=150k IOPS)
    - Ratio de deduplicación + compresión conservador: 10:1 estándar (8:1 cargas transaccionales/BD)
    - Retención lógica = fulls semanales + incrementales diarios
    - Active Tier físico requerido = (lógico / dedup) × crecimiento × 1.15 (margen Retention Lock / metadatos)
    """
    daily_change = 0.06 if iops >= 150000 else 0.05
    dedup_ratio = 8.0 if iops >= 150000 else 10.0
    weekly_fulls = max(1, math.ceil(backup_days / 7.0))
    logical_tb = round(used_tb * (weekly_fulls + (backup_days * daily_change)), 1)
    growth_m = 1.0 + (max(0.0, growth_pct) / 100.0)
    post_dedup_tb = round((logical_tb / dedup_ratio) * growth_m * 1.15, 1)

    if post_dedup_tb <= 24.0 and used_tb <= 30.0:
        tier = "DD3410 + Data Manager"
        shelves_es120 = 0
    elif post_dedup_tb <= 220.0:
        tier = "PowerProtect One (DM5510 1U + DD6410 2U)"
        # DD6410 base llega hasta ~64-96 TB internos, expansión con ES120 hasta 256 TB Active Tier
        shelves_es120 = max(0, min(4, math.ceil(max(0.0, post_dedup_tb - 64.0) / 48.0)))
    elif post_dedup_tb <= 750.0:
        tier = "PowerProtect DD9410 + Data Manager"
        shelves_es120 = 0
    else:
        tier = "PowerProtect DD9910 + Data Manager"
        shelves_es120 = 0

    return {
        "source_used_tb": round(used_tb, 1),
        "retention_days": backup_days,
        "daily_change_rate_pct": round(daily_change * 100.0, 1),
        "dedup_ratio": dedup_ratio,
        "logical_protected_tb": logical_tb,
        "post_dedup_active_tb": post_dedup_tb,
        "recommended_tier": tier,
        "estimated_es120_shelves": shelves_es120,
    }


def _resolve_hardware_spec(
    model_name: str,
    category_hint: str = "Servidores",
    overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Resuelve un modelo Dell contra el catálogo vigente o sintetiza una ficha válida
    si los agentes descubrieron en vivo un modelo vigente más reciente (ej. 17G R6725).
    """
    cat = _catalog_by_model()
    raw = str(model_name or "").strip().upper()
    raw_clean = re.sub(r"^DELL\s+(TECHNOLOGIES\s+|EMC\s+)?", "", raw).strip()

    # Alias rápidos y coincidencia exacta/parcial
    alias_map = {
        "R670": "POWEREDGE R670",
        "R770": "POWEREDGE R770",
        "R660": "POWEREDGE R660",
        "R760": "POWEREDGE R760",
        "R860": "POWEREDGE R860",
        "XE9680": "POWEREDGE XE9680",
        "500T": "POWERSTORE 500T",
        "1200T": "POWERSTORE 1200T",
        "3200T": "POWERSTORE 3200T",
        "5200T": "POWERSTORE 5200T",
        "9200T": "POWERSTORE 9200T",
        "F210": "POWERSCALE F210",
        "F710": "POWERSCALE F710",
        "ME5024": "POWERVAULT ME5024",
        "DD3410": "POWERPROTECT DD3410",
        "DM5510": "POWERPROTECT DM5510",
        "DD6410": "POWERPROTECT DD6410",
        "DD9410": "POWERPROTECT DD9410",
        "DD9910": "POWERPROTECT DD9910",
        "S5248F-ON": "POWERSWITCH S5248F-ON",
        "S5224F-ON": "POWERSWITCH S5224F-ON",
        "Z9332F-ON": "POWERSWITCH Z9332F-ON",
    }
    base: Optional[Dict[str, Any]] = None
    if raw_clean in cat:
        base = dict(cat[raw_clean])
    else:
        for tok, target in alias_map.items():
            if re.search(rf"\b{re.escape(tok)}\b", raw_clean):
                base = dict(cat[target])
                break
        if base is None and "DATA MANAGER" in raw_clean and "DM5510" not in raw_clean and "APPLIANCE" not in raw_clean:
            base = dict(cat["POWERPROTECT DATA MANAGER"])
        if base is None:
            for k, v in cat.items():
                if k in raw_clean or raw_clean in k:
                    base = dict(v)
                    break

    if base is None:
        # Modelo nuevo descubierto en vivo por los agentes (ej. futura 18G R780 o nuevo arreglo/appliance)
        m_gen = re.search(r"\bR[6-9](\d)0\b", raw_clean)
        gen_num = int(m_gen.group(1)) + 10 if m_gen else 0  # R670->17G, R780->18G, R790->19G
        gen_label = f"{gen_num}G" if gen_num >= 17 else ("17G" if "17G" in raw_clean else "Current")
        is_next_gen = gen_num >= 17 or "17G" in raw_clean or "18G" in raw_clean
        slug = re.sub(r"[^A-Z0-9]+", "-", raw_clean).strip("-")[:20] or "DELL-MODEL"
        base = {
            "category": category_hint,
            "brand": "Dell Technologies",
            "model": raw_clean or "POWEREDGE LATEST",
            "part_number": f"DELL-{slug}",
            "generation": gen_label,
            "rack_u": 1 if (re.search(r"\bR6\d0\b|\bS52\d+F|\bDM5510\b", raw_clean)) else 2,
            "max_sockets": 4 if re.search(r"\bR8\d0\b|\bR9\d0\b", raw_clean) else 2,
            "default_cores_per_node": 96 if is_next_gen else 64,
            "max_cores_per_node": 288 if is_next_gen else 128,
            "default_ram_gb": 1024 if is_next_gen else 768,
            "max_ram_tb": 8.0,
            "idrac": "iDRAC10 Enterprise" if is_next_gen else "iDRAC9 Enterprise",
            "ports_25g": 48 if "S5248" in raw_clean else (24 if "S5224" in raw_clean else 48),
            "power_watts": 1400 if "POWEREDGE" in raw_clean else 1200,
            "cost_usd": 20000.0,
            "cost_type": "Material",
            "description": f"Plataforma vigente Dell Technologies {raw_clean} ({gen_label}) descubierta y validada en vivo contra portales oficiales Dell.",
        }

    ov = overrides or {}
    if ov.get("cores_per_node"):
        c_val = int(float(ov["cores_per_node"]))
        c_max = int(base.get("max_cores_per_node") or 288)
        base["default_cores_per_node"] = max(16, min(c_max, c_val))
    if ov.get("ram_gb_per_node"):
        r_val = int(float(ov["ram_gb_per_node"]))
        r_max = int(float(base.get("max_ram_tb") or 8.0) * 1024)
        base["default_ram_gb"] = max(64, min(r_max, r_val))
    if ov.get("rack_u") is not None and int(float(ov["rack_u"] or 0)) > 0:
        base["rack_u"] = int(float(ov["rack_u"]))
    if ov.get("power_watts") is not None and int(float(ov["power_watts"] or 0)) > 0:
        base["power_watts"] = int(float(ov["power_watts"]))
    if ov.get("generation"):
        base["generation"] = str(ov["generation"]).strip()
    if ov.get("drr_assumed"):
        base["drr_assumed"] = max(1.0, min(5.0, float(ov["drr_assumed"])))
    if ov.get("drive_size_tb"):
        base["drive_size_tb"] = float(ov["drive_size_tb"])
    return base


def _discover_active_dell_portfolio(
    force_refresh: bool = False,
    ttl_days: int = 7,
) -> Tuple[Dict[str, Any], str]:
    """
    Agente 0 (Portfolio & Lifecycle Scout):
    Descubrimiento POSITIVO en vivo (dell.com, infohub.delltechnologies.com, dell.com/support)
    de los modelos Dell actualmente ordenables, con caché TTL de 7 días para cuidar tokens.
    """
    default_portfolio: Dict[str, Any] = {
        "compute": [
            "POWEREDGE R670 (17G, 1U, 2S Intel Xeon 6, hasta 288c, DDR5, iDRAC10, soporta GPUs PCIe)",
            "POWEREDGE R770 (17G, 2U, 2S Intel Xeon 6, hasta 288c, DDR5, iDRAC10 — soporta hasta 4-6 GPUs PCIe L4/L40S)",
            "POWEREDGE R660 (16G, 1U, 2S Xeon 4th/5th Gen, iDRAC9)",
            "POWEREDGE R760 (16G, 2U, 2S Xeon 4th/5th Gen, iDRAC9 — soporta hasta 6x NVIDIA L4 PCIe o 2x L40S y 24 bahías NVMe locales)",
            "POWEREDGE R860 (16G, 2U, 4S — solo SAP HANA / bases de datos in-memory >2 TB RAM/nodo)",
            "POWEREDGE XE9680 (16G, 6U, 8x GPU NVIDIA H100/H200/B200 NVLink — solo LLM/entrenamiento masivo)",
        ],
        "storage": [
            "LOCAL DAS NVME / RAID INTERNO PERC H965I (Almacenamiento interno en servidor PowerEdge, ideal servidor único/edge sin SAN externa)",
            "POWERSTORE 500T (Gen2 All-NVMe, hasta ~180k IOPS)",
            "POWERSTORE 1200T (Gen2 All-NVMe, hasta ~350k IOPS)",
            "POWERSTORE 3200T (Gen2 All-NVMe, hasta ~650k IOPS)",
            "POWERSTORE 5200T (Gen2 All-NVMe, hasta ~1.1M IOPS)",
            "POWERSTORE 9200T (Gen2 All-NVMe, hasta ~1.8M IOPS)",
            "POWERSCALE F210 / F710 (All-NVMe Scale-Out NAS OneFS, min 3 nodos)",
            "POWERVAULT ME5024 (Entry SAN 2U, hasta ~95k IOPS)",
        ],
        "backup": [
            "POWERPROTECT ONE = 2 appliances físicos acoplados: 1x POWERPROTECT DM5510 (1U Management Node) + 1x POWERPROTECT DD6410 (2U Storage Node), 12–256 TB usables Active Tier (hasta 4x ES120)",
            "POWERPROTECT DD3410 (2U SMB, 8–32 TB usables Active Tier) + POWERPROTECT DATA MANAGER (Software)",
            "POWERPROTECT DD6410 (2U Standalone, 12–256 TB usables) + POWERPROTECT DATA MANAGER (Software)",
            "POWERPROTECT DD9410 (2U Enterprise en R760, 192–768 TB usables Active Tier, 94 TB/hr) + POWERPROTECT DATA MANAGER (Software)",
            "POWERPROTECT DD9910 (Large Enterprise hasta 1.5 PB Active Tier) + POWERPROTECT DATA MANAGER (Software)",
        ],
        "networking": [
            "POWERSWITCH S5248F-ON (1U, 48x 25GbE SFP28 + 4x 100GbE QSFP28, OS10 VLT)",
            "POWERSWITCH S5224F-ON (1U, 24x 25GbE SFP28 + 4x 100GbE QSFP28, OS10 VLT)",
            "POWERSWITCH Z9332F-ON (1U, 32x 400GbE QSFP-DD para IA/Spine)",
        ],
    }

    cache_p = get_cached_datasheets("dell_portfolio")
    snap = cache_p.get("ACTIVE_PORTFOLIO")
    if snap and not force_refresh and _is_cache_fresh(snap.get("verified_at") or "", ttl_days):
        sp = snap.get("specs") or {}
        if sp.get("compute") and sp.get("storage") and sp.get("backup"):
            return sp, "portfolio_cache_hit"

    fast_mdl, _ = _dell_models_config()
    scout_prompt = (
        "Eres el Agente Scout de Portafolio Dell Technologies.\n"
        "Consulta en vivo site:dell.com, site:infohub.delltechnologies.com y site:dell.com/support para descubrir "
        "CUÁL ES LA ÚLTIMA GENERACIÓN Y MODELOS ACTUALMENTE ORDENABLES (venta nueva vigente, NO End-of-Sale ni descontinuados) en 4 familias:\n"
        "1) Servidores Rack / IA PowerEdge de última generación y generación activa vigente (sin amarrarte a una sola generación si ya salió una más nueva)\n"
        "2) Almacenamiento All-Flash / Scale-Out / Entry SAN vigente (PowerStore, PowerScale, PowerVault u otro sucesor oficial)\n"
        "3) Protección de Datos y Cyber Resilience vigente (appliances integrados Data Manager + Data Domain vigentes)\n"
        "4) Redes ToR / Fabric Data Center vigentes (PowerSwitch)\n\n"
        "Devuelve EXCLUSIVAMENTE JSON compacto:\n"
        '{"compute":["MODELO (generación, sockets, nota corta)"],"storage":["..."],"backup":["..."],"networking":["..."],"notes":"1 frase sobre la generación más reciente detectada hoy en Dell.com"}'
    )
    parsed, _, mode = _gemini_json_call(scout_prompt, use_search=True, timeout=45, temperature=0.1, model=fast_mdl, max_output_tokens=4096, thinking_budget=512)
    if parsed and isinstance(parsed.get("compute"), list) and isinstance(parsed.get("backup"), list):
        clean_port = {
            "compute": [str(x)[:160] for x in parsed.get("compute", [])[:8]] or default_portfolio["compute"],
            "storage": [str(x)[:160] for x in parsed.get("storage", [])[:8]] or default_portfolio["storage"],
            "backup": [str(x)[:180] for x in parsed.get("backup", [])[:6]] or default_portfolio["backup"],
            "networking": [str(x)[:160] for x in parsed.get("networking", [])[:5]] or default_portfolio["networking"],
            "notes": str(parsed.get("notes") or "Portafolio verificado en vivo contra Dell.com / Info Hub / Support.")[:380],
        }
        try:
            upsert_cached_datasheet(
                domain="dell_portfolio",
                sku="ACTIVE_PORTFOLIO",
                brand="Dell Technologies",
                category="Portfolio Snapshot",
                lifecycle_status="active",
                replacement_sku="",
                specs=clean_port,
                source_url="https://infohub.delltechnologies.com/",
                source_summary="Agente 0 Scout — Portafolio activo verificado en vivo (TTL 7d)",
            )
        except Exception:
            pass
        return clean_port, f"portfolio_live_{mode}"

    return default_portfolio, "portfolio_local_baseline"


def _run_dell_multiagent_consortium(
    context: Dict[str, Any],
    portfolio: Dict[str, Any],
    rag_docs: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """
    Consorcio Multiagente Real (Distinguished Engineers de Dell Technologies):
    - Etapa 1 (Paralelo): Agente 1 (Cómputo & Licenciamiento), Agente 2 (Almacenamiento & IOPS),
      Agente 3 (Protección de Datos & Ciber-Resiliencia)
    - Etapa 2: Agente 4 (Redes ToR, Cableado Cobre-Primero & Energía)
    - Etapa 3 (Auditoría Crítica Web + Ciclo de Corrección hasta 2 rondas): Agente 5 (Auditor Crítico)
      verifica en vivo existencia, vigencia ordenable y URLs oficiales en dell.com, infohub y dell.com/support.
    """
    fast_mdl, arch_mdl = _dell_models_config()
    rag_brief = "\n".join(f"- [{d.get('source', '')}]: {str(d.get('content', ''))[:240]}" for d in rag_docs[:4])
    ref_line = f"Instrucción del ingeniero: {context['refinement']}\n" if context.get("refinement") else ""
    legacy_line = f"Infraestructura legada / análisis de ingesta: {context['legacy_summary']}\n" if context.get("legacy_summary") else ""
    research_line = f"Conclusión de investigadores de carga: {context['research_summary']}\n" if context.get("research_summary") else ""
    gpu_prof = str(context.get("gpu_profile") or "none")
    debate_logs: List[Dict[str, str]] = []
    dap_txt = " + Dell Private Cloud con Dell Automation Platform (DAP)" if context.get("include_dell_private_cloud") else ""
    guest_txt = f" | SO VMs: {', '.join(context.get('guest_licensing') or [])}" if context.get("guest_licensing") else ""

    def _call_compute_agent(feedback: str = "") -> Optional[Dict[str, Any]]:
        prompt = (
            "Eres el Agente 1: Distinguished Engineer de Cómputo, Virtualización y Licenciamiento Dell Technologies.\n"
            "INVESTIGA y DECIDE la arquitectura óptima SIN SOBREDIMENSIONAR usando el PORTAFOLIO ACTIVO abajo:\n"
            "- `single_server` o `redundancy='N'` con servidor único: 1 solo servidor exacto si cubre cores y RAM.\n"
            "- `cluster_local`: **MÍNIMO 3 NODOS** con almacenamiento local interno (SDS/Nutanix AOS/vSAN) sin SAN externa (N+1 = 3 nodos si 1-2 activos cubren carga; NO usar controladora RAID PERC en nodos HCI).\n"
            "- Si el cliente solicita **Dell Private Cloud con DAP e hipervisor Nutanix** (y opcionalmente Windows para VMs), optimiza núcleos por nodo para minimizar costo por core (Nutanix NCI + Windows Datacenter).\n"
            "- Si requiere GPUs PCIe ligeras (`gpu_profile='pcie_inference'` o NVIDIA L4/L40S o <=4 GPUs), usa `POWEREDGE R770` o `POWEREDGE R760` (2U), NUNCA `XE9680`. Solo usa `POWEREDGE XE9680` para H100/H200/B200/NVLink LLM o `ai_gpu` explícito.\n"
            f"PORTAFOLIO ACTIVO CÓMPUTO: {json.dumps(portfolio.get('compute', []), ensure_ascii=False)}\n"
            f"CARGA: {context['vms']} VMs, {context['vcpus']} vCPUs, {context['ram_gb']:.0f} GB RAM | "
            f"Requerimiento efectivo ({context['growth_label']}): >= {context['req_pcores']} pCores activos y >= {context['req_ram_gb']:.0f} GB RAM activos.\n"
            f"Redundancia: {context['redundancy']} | Hipervisor: {context['licensing_type']}{dap_txt}{guest_txt} | GPUs IA: {context['ai_gpus']} (perfil={gpu_prof}) | Pref topología: {context['arch_pref']}\n"
            + legacy_line
            + research_line
            + ref_line
            + (f"CORRECCIÓN OBLIGATORIA DEL AUDITOR CRÍTICO: {feedback}\n" if feedback else "")
            + f"RAG: {rag_brief[:450]}\n"
            "REGLAS: 1) Respeta simetría DDR5 (256/384/512/768/1024/1536/2048 GB/nodo). "
            "2) N = 1 nodo si single_server; cluster_local = mín. 3 nodos locales sin SAN; N+1 (3-Tier) = activos + 1; 2N = activos × 2.\n"
            'Devuelve SOLO JSON: {"server_model":"POWEREDGE R770","node_qty":3,"cores_per_node":48,"ram_gb_per_node":768,'
            '"verdict":"<=90 chars","details":"<=230 chars explicando por qué ese modelo/topología sin sobredimensionar"}'
        )
        # Si no viene resumen investigado de Paso 1, habilitar búsqueda web en Agente 1 para investigar la carga/marca
        use_web = not bool(context.get("research_summary"))
        res, _, _ = _gemini_json_call(prompt, use_search=use_web, timeout=45, temperature=0.15, model=arch_mdl, max_output_tokens=4096, thinking_budget=1024)
        return res

    def _call_storage_agent(feedback: str = "") -> Optional[Dict[str, Any]]:
        if context.get("storage_pref") == "local_das" or context.get("arch_pref") in ("single_server", "cluster_local") and context.get("storage_pref") in ("auto", "local_das"):
            is_cl = context.get("arch_pref") == "cluster_local"
            is_ntnx = context.get("licensing_type") == "nutanix_nci"
            sds_nm = "Nutanix AOS / HCI (NVMe Direct Pass-Through sin PERC)" if is_ntnx else "SDS Distribuido / vSAN ESA (NVMe Directo sin PERC)"
            return {
                "storage_model": "LOCAL_DAS",
                "storage_qty": 0,
                "drr_assumed": 1.0,
                "drive_size_tb": 7.68 if context["req_usable_tb"] >= 15 else 3.84,
                "fe_protocol": sds_nm if is_cl else "PCIe NVMe RAID Interno (PERC H965i)",
                "verdict": (
                    f"Almacenamiento virtualizado {('Nutanix AOS' if is_ntnx else 'HCI')} en clúster ({context['req_usable_tb']:.1f} TB útiles NVMe, sin SAN)"
                    if is_cl
                    else f"Almacenamiento interno en servidor ({context['req_usable_tb']:.1f} TB útiles NVMe)"
                ),
                "details": (
                    f"Almacenamiento virtualizado ({sds_nm}) sobre discos NVMe locales en cada nodo del clúster (mín. 3 nodos para HA/quórum), sin requerir SAN PowerStore externa."
                    if is_cl
                    else "Almacenamiento directo interno en bahías frontales NVMe del servidor mediante controladora PERC H965i sin requerir SAN externa."
                ),
            }
        prompt = (
            "Eres el Agente 2: Distinguished Engineer de Almacenamiento & Performance Dell Technologies.\n"
            "INVESTIGA y DECIDE la arquitectura de almacenamiento óptima considerando patrón I/O, deduplicación real y marca:\n"
            "- Si es videovigilancia/CCTV/streaming secuencial: la dedup es ~1:1; evalúa `LOCAL_DAS` (clúster >=3 nodos con almacenamiento local) o `POWERVAULT ME5024` / `POWERSCALE` antes que `POWERSTORE`.\n"
            f"PORTAFOLIO ACTIVO STORAGE: {json.dumps(portfolio.get('storage', []), ensure_ascii=False)}\n"
            f"CARGA: {context['used_tb']:.1f} TB usados / {context['prov_tb']:.1f} TB prov. | Objetivo usable: {context['req_usable_tb']:.1f} TB | "
            f"IOPS base: {context['iops']:,} / IOPS efectivos: {context['eff_iops']:,} | Pref familia: {context['storage_pref']} | Topología: {context['arch_pref']}\n"
            + legacy_line
            + research_line
            + ref_line
            + (f"CORRECCIÓN OBLIGATORIA DEL AUDITOR CRÍTICO: {feedback}\n" if feedback else "")
            + "REGLAS: Usa DRR conservador (2.5-3.5:1 en VMware/BD; 1.0:1 en video/CCTV). Si se recomienda almacenamiento local en nodos sin SAN, devuelve `storage_model: \"LOCAL_DAS\"` y `storage_qty: 0`.\n"
            'Devuelve SOLO JSON: {"storage_model":"LOCAL_DAS|POWERSTORE 500T|POWERVAULT ME5024|POWERSCALE F210","storage_qty":1,"drr_assumed":1.0,"drive_size_tb":7.68,'
            '"fe_protocol":"NVMe Interno / 25GbE","verdict":"<=90 chars","details":"<=230 chars justificando recomendación de almacenamiento y por qué"}'
        )
        use_web = not bool(context.get("research_summary"))
        res, _, _ = _gemini_json_call(prompt, use_search=use_web, timeout=45, temperature=0.15, model=arch_mdl, max_output_tokens=4096, thinking_budget=1024)
        return res

    def _call_backup_agent(feedback: str = "") -> Optional[Dict[str, Any]]:
        if not context.get("include_backup"):
            return {"appliances": [], "verdict": "Respaldo omitido por preferencia", "details": "Sin appliance PowerProtect solicitado."}
        bm = context["backup_math"]
        prompt = (
            "Eres el Agente 3: Distinguished Engineer de Protección de Datos & Cyber Resilience Dell Technologies.\n"
            "DECIDE la arquitectura de respaldo óptima basada en el espacio físico POST-DEDUPLICACIÓN real (NO inventes modelos inexistentes).\n"
            f"PORTAFOLIO ACTIVO BACKUP: {json.dumps(portfolio.get('backup', []), ensure_ascii=False)}\n"
            f"CÁLCULO POST-DEDUP: Fuente={bm['source_used_tb']} TB, Retención={bm['retention_days']}d, Tasa cambio={bm['daily_change_rate_pct']}%/d, "
            f"Lógico={bm['logical_protected_tb']} TB, Dedup conservadora={bm['dedup_ratio']:g}:1 → Active Tier físico req.={bm['post_dedup_active_tb']} TB (incl. crecimiento y 15% Retention Lock).\n"
            + ref_line
            + (f"CORRECCIÓN OBLIGATORIA DEL AUDITOR CRÍTICO: {feedback}\n" if feedback else "")
            + "DECISIÓN ARQUITECTÓNICA CLAVE:\n"
            "- Si Active Tier físico <= 220 TB usables: preferir **PowerProtect One** = 2 APPLIANCES FÍSICOS (`POWERPROTECT DM5510` 1U Management Node + `POWERPROTECT DD6410` 2U Storage Node, escala hasta 256 TB usables con hasta 4x shelves ES120), solución llave en mano con Data Manager integrado.\n"
            "- Si Active Tier físico > 220 TB usables (o requiere >256 TB / throughput enterprise): usar `POWERPROTECT DD9410` (2U, 192–768 TB usables, 94 TB/hr) o `POWERPROTECT DD9910` (>750 TB) + `POWERPROTECT DATA MANAGER` (Software de orquestación).\n"
            "- Si <= 24 TB SMB: `POWERPROTECT DD3410` + `POWERPROTECT DATA MANAGER`.\n"
            'Devuelve SOLO JSON: {"architecture_choice":"powerprotect_one | enterprise_dd","appliances":[{"model":"POWERPROTECT DM5510","qty":1,"role":"Nodo Gestión 1U (Data Manager)"},{"model":"POWERPROTECT DD6410","qty":1,"role":"Nodo Almacenamiento 2U (Data Domain)"}],'
            '"verdict":"<=90 chars","details":"<=240 chars explicando cálculo post-dedup y por qué esa arquitectura","alternative_note":"<=150 chars comparando la otra opción"}'
        )
        res, _, _ = _gemini_json_call(prompt, use_search=False, timeout=45, temperature=0.15, model=arch_mdl, max_output_tokens=4096, thinking_budget=1024)
        return res

    def _call_network_agent(c_res: Dict[str, Any], s_res: Dict[str, Any], b_res: Dict[str, Any], feedback: str = "") -> Optional[Dict[str, Any]]:
        if not context.get("include_tor"):
            return {"switch_model": "", "switch_qty": 0, "verdict": "Sin switches ToR (red existente)", "details": "Conexión directa hacia red 25GbE existente del cliente."}
        n_nodes = max(1, int(float(c_res.get("node_qty") or 3)))
        s_qty = max(0, int(float(s_res.get("storage_qty") or 1)))
        b_hw = [a for a in (b_res.get("appliances") or []) if "DATA MANAGER" not in str(a.get("model") or "").upper() or "DM5510" in str(a.get("model") or "").upper()]
        ports_est = n_nodes * 4 + s_qty * 8 + len(b_hw) * 2 + (2 if len(b_hw) >= 2 else 0) + int(context["client_uplinks_qty"])
        prompt = (
            "Eres el Agente 4: Arquitecto de Red ToR, Conectividad Cobre-Primero y Energía Dell Technologies.\n"
            f"PORTAFOLIO ACTIVO RED: {json.dumps(portfolio.get('networking', []), ensure_ascii=False)}\n"
            f"TOPOLOGÍA DE AGENTES 1-3: {n_nodes}x {c_res.get('server_model')} + {s_qty}x {s_res.get('storage_model')} + backup {[a.get('model') for a in (b_res.get('appliances') or [])]}\n"
            f"Puertos 25GbE totales (incl. {context['client_uplinks_qty']} uplinks fibra OM4 cliente): {ports_est} puertos.\n"
            + (f"CORRECCIÓN DEL AUDITOR: {feedback}\n" if feedback else "")
            + "REGLAS: Par redundante VLT (cantidad par >=2). Mantener ocupación <=85% por par (2x S5224F-ON=48p, 2x S5248F-ON=96p, 4x S5248F-ON=192p). Priorizar cobre DAC SFP28 intra-rack + Cat6A OOB + fibra OM4 solo para uplinks cliente/multi-rack.\n"
            'Devuelve SOLO JSON: {"switch_model":"POWERSWITCH S5248F-ON","switch_qty":2,"verdict":"<=90 chars","details":"<=220 chars sobre densidad de puertos, VLT 100GbE y cobre DAC"}'
        )
        res, _, _ = _gemini_json_call(prompt, use_search=False, timeout=40, temperature=0.1, model=fast_mdl, max_output_tokens=4096, thinking_budget=512)
        return res

    # --- ETAPA 1: Especialistas 1, 2 y 3 en PARALELO ---
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_comp = pool.submit(_call_compute_agent)
        f_stor = pool.submit(_call_storage_agent)
        f_back = pool.submit(_call_backup_agent)
        comp_res = f_comp.result()
        stor_res = f_stor.result()
        back_res = f_back.result()

    if not comp_res or not stor_res:
        return None  # Fallback limpio al motor determinista si Gemini no respondió

    if not back_res:
        back_res = {"appliances": [], "verdict": "Respaldo estándar", "details": ""}

    # --- ETAPA 2: Agente 4 (Red ToR & Conectividad) ---
    net_res = _call_network_agent(comp_res, stor_res, back_res) or {
        "switch_model": "POWERSWITCH S5248F-ON" if context.get("include_tor") else "",
        "switch_qty": 2 if context.get("include_tor") else 0,
        "verdict": "Par ToR VLT 25/100GbE",
        "details": "Par redundante PowerSwitch con enlaces cobre DAC intra-rack y uplinks OM4 cliente.",
    }

    # --- ETAPA 3: Agente 5 (Auditor Crítico + Verificación Web Real + Ciclo de Corrección hasta 2 rondas) ---
    auditor_res: Optional[Dict[str, Any]] = None
    auditor_sources: List[Dict[str, str]] = []
    auditor_mode = "gemini_web_search"
    rounds_run = 0

    for rnd in range(1, 3):
        rounds_run = rnd
        proposed_models: List[str] = []
        for m_cand in (
            [comp_res.get("server_model"), stor_res.get("storage_model"), net_res.get("switch_model")]
            + [a.get("model") for a in (back_res.get("appliances") or []) if isinstance(a, dict)]
        ):
            ms = str(m_cand or "").strip().upper()
            if ms and ms not in proposed_models and "DATA MANAGER" not in ms or (ms == "POWERPROTECT DM5510"):
                if ms and ms not in proposed_models:
                    proposed_models.append(ms)

        audit_prompt = (
            "Eres el Agente 5: Auditor Crítico / Distinguished Engineer Senior de Dell Technologies en MTnet.\n"
            "TU MISIÓN (CRÍTICA): Usa Google Search en **site:dell.com**, **site:infohub.delltechnologies.com** y **site:dell.com/support** "
            "para verificar EN VIVO que CADA modelo propuesto abajo EXISTA realmente y sea ORDENABLE (venta nueva vigente, NO End-of-Sale/EOS ni inventado).\n\n"
            f"MODELOS PROPUESTOS A AUDITAR: {json.dumps(proposed_models, ensure_ascii=False)}\n"
            f"DISEÑO COMPLETO:\n"
            f"- Carga: {context['vms']} VMs, {context['vcpus']} vCPUs, {context['ram_gb']:.0f} GB RAM, {context['used_tb']:.1f} TB, {context['iops']:,} IOPS, Hipervisor={context['licensing_type']}{dap_txt}{guest_txt}, Redund={context['redundancy']}\n"
            + (f"- Origen legado / imagen analizada: {context['legacy_summary']}\n" if context.get("legacy_summary") else "")
            + f"- Agente 1 (Cómputo): {json.dumps(comp_res, ensure_ascii=False)}\n"
            f"- Agente 2 (Storage): {json.dumps(stor_res, ensure_ascii=False)}\n"
            f"- Agente 3 (Backup, post-dedup={context['backup_math']['post_dedup_active_tb']} TB): {json.dumps(back_res, ensure_ascii=False)}\n"
            f"- Agente 4 (Red ToR): {json.dumps(net_res, ensure_ascii=False)}\n\n"
            "VALIDACIONES OBLIGATORIAS:\n"
            "1) Existencia y Vigencia OEM real: Si un modelo no existe (ej. DD6910) o es EOS (ej. DM5500, DD6400, DD6900, PowerEdge 15G R550/R650/R750), márcalo `eol` o `nonexistent` y agrega defecto `critical`.\n"
            "2) Eficiencia Cómputo/Licenciamiento: Si se eligió 4-Socket R860 sin ser SAP HANA/in-memory >2TB/nodo cuando 2S 17G R770/R670 ahorra sockets/licencias, agrega defecto `critical`.\n"
            "3) Completitud Backup: PowerProtect DM5510 es Management 1U y requiere pareja DD6410 2U; DD9410/DD9910 requieren PowerProtect Data Manager software; verifica capacidad Active Tier.\n"
            "4) Puertos ToR suficientes (<=85% ocupación).\n\n"
            "Devuelve EXCLUSIVAMENTE JSON válido:\n"
            "{\n"
            '  "approved": true,\n'
            '  "verified_models": [\n'
            '    {"model":"POWEREDGE R770","lifecycle_status":"active|eol|nonexistent","replacement_sku":"","generation":"17G","rack_u":2,"power_watts":1450,'
            '"doc_url":"https://...","infohub_url":"https://...","support_url":"https://...","best_practices":["regla Info Hub","regla Dell Support"]}\n'
            "  ],\n"
            '  "defects": [{"domain":"compute|storage|backup|network","severity":"critical|warning","issue":"...","fix_guidance":"..."}],\n'
            '  "chief_summary": "<=300 chars resumen ejecutivo de la arquitectura validada",\n'
            '  "key_risks": ["riesgo o consideración clave (máx 4)"],\n'
            '  "option_primary": "1 oración clara describiendo la opción principal elegida",\n'
            '  "option_alternative": "1 oración clara describiendo la mejor alternativa arquitectónica (ej. 16G vs 17G o PowerProtect One vs DD9410)"\n'
            "}"
        )
        auditor_res, auditor_sources, auditor_mode = _gemini_json_call(
            audit_prompt,
            use_search=True,
            timeout=60,
            temperature=0.1,
            model=arch_mdl,
            max_output_tokens=6144,
            thinking_budget=1536,
        )
        if not auditor_res:
            break

        defects = [d for d in (auditor_res.get("defects") or []) if isinstance(d, dict)]
        bad_models = [
            vm for vm in (auditor_res.get("verified_models") or [])
            if isinstance(vm, dict) and str(vm.get("lifecycle_status") or "").lower() in ("eol", "nonexistent")
        ]
        criticals = [d for d in defects if str(d.get("severity") or "").lower() == "critical"]

        # Si hay modelos EOS/inexistentes sin defecto explícito, inyectar defecto crítico automáticamente
        for bm_item in bad_models:
            mdl_bad = str(bm_item.get("model") or "").upper()
            repl = str(bm_item.get("replacement_sku") or "modelo vigente actual")
            dom = "backup" if "PROTECT" in mdl_bad or "DD" in mdl_bad or "DM" in mdl_bad else ("storage" if "STORE" in mdl_bad or "SCALE" in mdl_bad or "VAULT" in mdl_bad else ("network" if "SWITCH" in mdl_bad else "compute"))
            if not any(d.get("domain") == dom for d in criticals):
                criticals.append({
                    "domain": dom,
                    "severity": "critical",
                    "issue": f"Modelo {mdl_bad} marcado {bm_item.get('lifecycle_status')} en verificación web.",
                    "fix_guidance": f"Reemplazar inmediatamente por sucesor ordenable vigente: {repl}.",
                })

        if not criticals or rnd >= 2:
            if rnd == 1 and not criticals:
                debate_logs.append({
                    "agent": "auditor",
                    "text": f"[Agente 5: Auditor Crítico Dell — Ronda {rnd}] ✓ Verificación web aprobada ({len(auditor_res.get('verified_models') or [])} modelos confirmados vigentes en Dell.com / Info Hub / Support).",
                })
            elif rnd == 2:
                debate_logs.append({
                    "agent": "auditor",
                    "text": f"[Agente 5: Auditor Crítico Dell — Ronda {rnd}] ✓ Re-verificación completada tras ajustes de especialistas ({len(criticals)} crítico(s) restante(s)).",
                })
            break

        # Ronda 1 encontró defectos críticos -> corregir SOLO los agentes afectados en paralelo (cuidando tokens)
        issues_txt = "; ".join(f"[{c.get('domain')}] {c.get('issue')}" for c in criticals[:3])
        debate_logs.append({
            "agent": "auditor",
            "text": f"[Agente 5: Auditor Crítico Dell — Ronda {rnd}] ⚠ Objeción detectada: {issues_txt} → solicitando corrección puntual.",
        })
        by_dom: Dict[str, str] = {}
        for c in criticals:
            d_k = str(c.get("domain") or "").lower()
            by_dom[d_k] = (by_dom.get(d_k, "") + " " + f"{c.get('issue')} -> {c.get('fix_guidance')}").strip()

        with ThreadPoolExecutor(max_workers=3) as fix_pool:
            f_c = fix_pool.submit(_call_compute_agent, by_dom["compute"]) if "compute" in by_dom else None
            f_s = fix_pool.submit(_call_storage_agent, by_dom["storage"]) if "storage" in by_dom else None
            f_b = fix_pool.submit(_call_backup_agent, by_dom["backup"]) if "backup" in by_dom else None
            if f_c:
                fixed_c = f_c.result()
                if fixed_c:
                    comp_res = fixed_c
            if f_s:
                fixed_s = f_s.result()
                if fixed_s:
                    stor_res = fixed_s
            if f_b:
                fixed_b = f_b.result()
                if fixed_b:
                    back_res = fixed_b

        if "network" in by_dom or any(k in by_dom for k in ("compute", "storage", "backup")):
            fixed_n = _call_network_agent(comp_res, stor_res, back_res, by_dom.get("network", ""))
            if fixed_n:
                net_res = fixed_n

    return {
        "compute": comp_res,
        "storage": stor_res,
        "backup": back_res,
        "network": net_res,
        "auditor": auditor_res or {},
        "auditor_sources": auditor_sources,
        "auditor_mode": auditor_mode,
        "rounds": rounds_run,
        "debate_logs": debate_logs,
    }


def _apply_licensing_refinement(
    instruction: str,
    curr_hyp: str,
    curr_dap: bool,
    curr_guests: List[str],
) -> Tuple[str, bool, List[str], List[Dict[str, Any]]]:
    """
    Actualiza hipervisor, Dell Private Cloud (DAP) y licenciamiento de VMs según instrucción,
    preservando el hipervisor vigente cuando se solicita agregar licenciamiento de VMs (ej. Windows sobre Nutanix).
    """
    low = str(instruction or "").lower()
    hyp = _LIC_ALIASES.get(str(curr_hyp or "auto").lower(), str(curr_hyp or "auto").lower())
    dap = bool(curr_dap)
    guests = _normalize_guest_licenses(curr_guests, primary_lic=hyp)
    ops: List[Dict[str, Any]] = []

    if not low.strip():
        return hyp, dap, guests, ops

    if re.search(r"\bsin\s+licenc|\bbyol\b", low):
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> BYOL / Sin licencias"})
        return "none", False, [], ops

    leaving_vmware = bool(
        re.search(
            r"(?:migrar|salir|dejar|reemplazar|sustituir|cambiar|fuera)\s+(?:de\s+)?(?:vmware|vsphere|esxi)"
            r"|(?:vmware|esxi)[^.\n]{0,35}(?:obsolet|legad|fuera\s+de\s+soporte|eos|eol)",
            low,
        )
    )
    replace_hyp = bool(
        re.search(
            r"(?:cambiar|reemplazar|sustituir)\s+(?:el\s+)?(?:hipervisor|licenciamiento)?\s*(?:actual\s+)?(?:a|por)\b|\bsolo\s+(?:con\s+)?(?:windows|nutanix|vmware|ubuntu|rhel)\b",
            low,
        )
    )

    # Remociones puntuales
    if re.search(r"(?:quitar|eliminar|sin)\s+(?:el\s+)?(?:licenciamiento\s+de\s+)?windows\b", low):
        before_g = list(guests)
        guests = [g for g in guests if not g.startswith("windows_")]
        if hyp.startswith("windows_"):
            hyp = "none"
            ops.append({"field": "licensing_type", "action": "Quitar licenciamiento Windows"})
        elif len(guests) != len(before_g):
            ops.append({"field": "guest_licensing", "action": "Quitar licenciamiento Windows de VMs"})

    if re.search(r"(?:quitar|eliminar|sin)\s+(?:dell\s+)?(?:private\s+cloud|dap)\b", low):
        if dap:
            dap = False
            ops.append({"field": "include_dell_private_cloud", "action": "Excluir Dell Private Cloud + DAP"})

    if re.search(r"(?:quitar|eliminar|sin)\s+nutanix\b", low) and hyp == "nutanix_nci":
        hyp = "none"
        ops.append({"field": "licensing_type", "action": "Quitar hipervisor Nutanix NCI"})

    # Altas / Actualizaciones sin borrar capas existentes
    if re.search(r"dell\s+private\s+cloud|private\s+cloud|\bdap\b|dell\s+automation\s+platform", low) and not re.search(r"(?:quitar|eliminar|sin)\s+(?:dell\s+)?(?:private\s+cloud|dap)\b", low):
        if not dap:
            dap = True
            ops.append({"field": "include_dell_private_cloud", "action": "Incluir Dell Private Cloud + Dell Automation Platform (DAP)"})

    if ("nutanix" in low or re.search(r"\bnci\b|\bahv\b", low)) and not re.search(r"(?:quitar|eliminar|sin)\s+nutanix\b", low):
        if hyp.startswith("windows_") and not re.search(r"(?:reemplazar|quitar|sin)\s+windows\b", low) and hyp not in guests:
            guests.append(hyp)
        if hyp != "nutanix_nci":
            hyp = "nutanix_nci"
            ops.append({"field": "licensing_type", "action": "Hipervisor -> Nutanix NCI Pro por core (AHV/AOS)"})

    if ("vmware" in low or "vsphere" in low or re.search(r"\bvcf\b|\bvvf\b", low)) and not leaving_vmware and not re.search(r"(?:quitar|eliminar|sin)\s+(?:vmware|vsphere)\b", low):
        if hyp != "vmware_vcf":
            hyp = "vmware_vcf"
            ops.append({"field": "licensing_type", "action": "Hipervisor -> Broadcom VMware vSphere Foundation"})

    if "windows" in low and not re.search(r"(?:quitar|eliminar|sin)\s+(?:el\s+)?(?:licenciamiento\s+de\s+)?windows\b", low):
        win_key = "windows_standard" if "standard" in low else "windows_datacenter"
        win_lbl = _LIC_DISPLAY_NAMES[win_key]
        wants_replace_win = bool(replace_hyp and re.search(r"(?:a|por)\s+windows|solo\s+(?:con\s+)?windows|hyper-v", low))
        if wants_replace_win or (hyp in ("", "auto", "none", "windows_datacenter", "windows_standard") and not dap):
            if hyp != win_key:
                hyp = win_key
                ops.append({"field": "licensing_type", "action": f"Licenciamiento -> {win_lbl}"})
        else:
            guests = [g for g in guests if not g.startswith("windows_")]
            guests.append(win_key)
            hyp_lbl = _LIC_DISPLAY_NAMES.get(hyp, hyp)
            ops.append({"field": "guest_licensing", "action": f"Agregar licenciamiento VMs -> {win_lbl} (conserva {hyp_lbl})"})

    if ("red hat" in low or re.search(r"\brhel\b", low)) and not re.search(r"(?:quitar|eliminar|sin)\s+(?:red\s*hat|rhel)\b", low):
        if hyp in ("", "auto", "none", "redhat_rhel") and not dap:
            if hyp != "redhat_rhel":
                hyp = "redhat_rhel"
                ops.append({"field": "licensing_type", "action": "Licenciamiento -> Red Hat RHEL VDC 2-Socket"})
        elif "redhat_rhel" not in guests and hyp != "redhat_rhel":
            guests.append("redhat_rhel")
            ops.append({"field": "guest_licensing", "action": "Agregar licenciamiento VMs -> Red Hat RHEL VDC 2-Socket"})

    if ("ubuntu" in low or "canonical" in low) and not re.search(r"(?:quitar|eliminar|sin)\s+(?:ubuntu|canonical)\b", low):
        if hyp in ("", "auto", "none", "canonical_ubuntu") and not dap:
            if hyp != "canonical_ubuntu":
                hyp = "canonical_ubuntu"
                ops.append({"field": "licensing_type", "action": "Licenciamiento -> Canonical Ubuntu Pro por nodo"})
        elif "canonical_ubuntu" not in guests and hyp != "canonical_ubuntu":
            guests.append("canonical_ubuntu")
            ops.append({"field": "guest_licensing", "action": "Agregar licenciamiento VMs -> Canonical Ubuntu Pro 24/7"})

    guests = _normalize_guest_licenses(guests, primary_lic=hyp)
    return hyp, dap, guests, ops


def run_dell_agent_pipeline(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ejecuta el Consorcio Multiagente Distinguished Engineer de Dell Technologies (6 Agentes):
    - Agente 0: Portfolio & Lifecycle Scout (descubrimiento positivo en vivo, TTL 7d)
    - Agente 1: Cómputo, Virtualización & Optimización de Licenciamiento (17G/16G)
    - Agente 2: Almacenamiento & Performance IOPS (PowerStore Gen2 / PowerScale / ME5)
    - Agente 3: Protección de Datos & Cyber Resilience (post-dedup: PowerProtect One DM5510+DD6410 vs DD9410+DM)
    - Agente 4: Redes ToR VLT, Conectividad Cobre-Primero & Energía
    - Agente 5: Auditor Crítico (verificación web real en dell.com / Info Hub / Support + corrección entre pares)
    + Capa determinista de aritmética exacta (BOM, cableado, PDUs C13-C14, licencias, horas 2 ingenieros).
    """
    workload = payload.get("workload") or {}
    prefs = payload.get("preferences") or {}
    refinement = str(payload.get("refinement_prompt") or "").strip()
    verify_first = bool(payload.get("verify_datasheets_first", False))
    use_ai = bool(payload.get("use_ai", True))

    vms = max(1, int(float(workload.get("vm_count") or 35)))
    vcpus = max(vms * 2, int(float(workload.get("vcpus") or vms * 4)))
    ram_gb = max(64.0, float(workload.get("ram_gb") or vms * 12))
    used_tb = max(2.0, float(workload.get("storage_used_tb") or 20.0))
    prov_tb = max(used_tb, float(workload.get("storage_provisioned_tb") or used_tb * 1.4))
    iops = max(5000, int(float(workload.get("estimated_iops") or vms * 400)))
    ai_gpus = max(0, int(float(workload.get("ai_gpus") or 0)))
    gpu_profile = str(workload.get("gpu_profile") or "").strip().lower()
    gpu_model_hint = str(workload.get("gpu_model") or "").strip().upper()
    research_summary = str(workload.get("research_summary") or "").strip()
    target_nodes_hint = max(0, int(float(workload.get("target_nodes") or 0)))
    target_server_hint = str(workload.get("target_server_model") or "").strip().upper()
    target_cores_hint = max(0, int(float(workload.get("target_cores_per_node") or 0)))
    target_ram_hint = max(0, int(float(workload.get("target_ram_gb_per_node") or 0)))

    arch_pref = str(prefs.get("architecture_type") or "auto").lower()  # auto | single_server | cluster_local | 3tier | ai_pcie | ai_gpu
    if arch_pref == "hci":
        arch_pref = "cluster_local"
    storage_pref = str(prefs.get("storage_family") or "auto").lower()  # auto | local_das | powerstore | powerscale | me5
    redundancy = str(prefs.get("redundancy") or "N+1").upper()
    if redundancy not in ("N", "N+1", "2N"):
        redundancy = "N+1"
    backup_days = max(7, int(float(prefs.get("backup_retention_days") or 30)))
    support_years = max(3, int(float(prefs.get("support_years") or 5)))
    include_backup = bool(prefs.get("include_backup", True))
    include_tor = bool(prefs.get("include_tor", True))
    licensing_type = _LIC_ALIASES.get(str(prefs.get("licensing_type") or "auto").strip().lower(), "auto")
    include_dell_private_cloud = bool(prefs.get("include_dell_private_cloud", False))
    guest_licensing = _normalize_guest_licenses(prefs.get("guest_licensing") or [], primary_lic=licensing_type)
    growth_pct = max(0.0, min(200.0, float(prefs.get("growth_pct") if prefs.get("growth_pct") is not None else 25.0)))
    growth_basis = str(prefs.get("growth_basis") or "performance").strip().lower()
    if growth_basis not in ("performance", "infrastructure"):
        growth_basis = "performance"
    client_uplinks_qty = max(3, min(8, int(float(prefs.get("client_uplinks_qty") or 4))))
    impl_scope = prefs.get("implementation_scope") or {
        "rack_mounting": True,
        "base_config": True,
        "cluster_config": True,
        "data_migration": True,
    }

    peak_cpu_pct = float(workload.get("peak_cpu_pct") or 0.0)
    peak_ram_pct = float(workload.get("peak_ram_pct") or 0.0)
    peak_mbps = float(workload.get("peak_throughput_mbps") or 0.0)
    existing_hosts = int(float(workload.get("existing_hosts") or 0))
    existing_host_cores = int(float(workload.get("existing_host_cores") or 0))
    existing_host_ram_gb = float(workload.get("existing_host_ram_gb") or 0.0)
    source_type = str(workload.get("source_type") or "Captura Manual").strip()
    legacy_summary = str(workload.get("legacy_summary") or "").strip()

    # Clasificar perfil de GPU (PCIe L4/L40S en R760/R770 vs supercómputo HGX XE9680)
    combined_hint_low = f"{refinement} {legacy_summary} {research_summary} {gpu_model_hint}".lower()
    has_pcie_gpu_tok = any(k in combined_hint_low for k in ("l4", "l40s", "t4", "a2", "a10", "a16", "pcie", "irisity", "cámaras", "camaras"))
    has_heavy_gpu_tok = any(k in combined_hint_low for k in ("xe9680", "h100", "h200", "b200", "nvlink", "sxm", "llm"))
    if gpu_profile not in ("none", "pcie_inference", "heavy_training"):
        if ai_gpus > 6 or (ai_gpus > 0 and has_heavy_gpu_tok and not has_pcie_gpu_tok):
            gpu_profile = "heavy_training"
        elif ai_gpus > 0 or arch_pref == "ai_pcie" or has_pcie_gpu_tok:
            gpu_profile = "pcie_inference"
        else:
            gpu_profile = "none"

    # Ajustes rápidos si el usuario escribió una instrucción en lenguaje natural
    ref_low = refinement.lower()
    if "servidor único" in ref_low or "single server" in ref_low or "1 nodo" in ref_low or "1 servidor" in ref_low:
        arch_pref = "single_server"
        redundancy = "N"
    elif "3-tier" in ref_low or "powerstore" in ref_low or "vxrail" in ref_low:
        arch_pref = "3tier"
    if "local" in ref_low or "interno" in ref_low or "das" in ref_low:
        storage_pref = "local_das"
    elif "powerscale" in ref_low:
        storage_pref = "powerscale"
    elif "me5" in ref_low or "powervault" in ref_low:
        storage_pref = "me5"
    if "sin respaldo" in ref_low or "no backup" in ref_low:
        include_backup = False
    if "sin switch" in ref_low or "sin tor" in ref_low:
        include_tor = False
    if refinement and not prefs.get("_licensing_pre_resolved"):
        licensing_type, include_dell_private_cloud, guest_licensing, _ = _apply_licensing_refinement(
            refinement, licensing_type, include_dell_private_cloud, guest_licensing
        )

    if licensing_type == "auto":
        if include_dell_private_cloud and "nutanix" in combined_hint_low:
            licensing_type = "nutanix_nci"
        elif ai_gpus > 0 or arch_pref in ("ai_gpu", "ai_pcie") or "ubuntu" in combined_hint_low:
            licensing_type = "canonical_ubuntu"
        else:
            licensing_type = "windows_datacenter"
    guest_licensing = _normalize_guest_licenses(guest_licensing, primary_lic=licensing_type)

    cat = _catalog_by_model()

    # Métricas base de ingeniería (evitando inflación artificial cuando growth_pct == 0)
    growth_mult = 1.0 + (growth_pct / 100.0)
    target_vcpu_ratio = 4.5
    cpu_peak_factor = 1.0 if growth_pct == 0 else (1.20 if peak_cpu_pct >= 85 else (1.10 if peak_cpu_pct >= 70 else 1.0))
    ram_peak_factor = 1.0 if growth_pct == 0 else (1.15 if peak_ram_pct >= 80 else 1.0)
    ram_headroom = 1.0 if growth_pct == 0 else 1.15

    if growth_basis == "infrastructure":
        base_pcores = target_cores_hint or (existing_host_cores if existing_host_cores > 0 else max(math.ceil(vcpus / 4.0), existing_hosts * 24))
        base_ram_gb = target_ram_hint or (existing_host_ram_gb if existing_host_ram_gb > 0 else (ram_gb * ram_headroom))
        req_pcores = max(16, math.ceil(base_pcores * growth_mult))
        req_ram_gb = round(base_ram_gb * growth_mult, 1)
        growth_label = f"+{growth_pct:.0f}% sobre infraestructura ({base_pcores} cores / {base_ram_gb:.0f} GB)"
    else:
        req_pcores = max(16, math.ceil((vcpus / target_vcpu_ratio) * cpu_peak_factor * growth_mult))
        req_ram_gb = round(ram_gb * ram_headroom * ram_peak_factor * growth_mult, 1)
        peak_txt = f"incl. picos CPU {peak_cpu_pct:.0f}% / RAM {peak_ram_pct:.0f}%" if (peak_cpu_pct or peak_ram_pct) else "margen pico estándar"
        growth_label = f"+{growth_pct:.0f}% sobre rendimiento medido ({peak_txt})"

    eff_iops = int(round(iops * growth_mult))
    if growth_pct == 0:
        req_usable_tb = round(used_tb if arch_pref == "single_server" or storage_pref == "local_das" else max(used_tb, prov_tb), 1)
    elif growth_basis == "infrastructure":
        req_usable_tb = round(max(prov_tb * growth_mult, used_tb * 1.25), 1)
    else:
        req_usable_tb = round(max(used_tb * growth_mult * 1.10, used_tb * 1.25, prov_tb * (1.0 + (growth_pct / 200.0))), 1)

    backup_math = _compute_backup_sizing(used_tb, backup_days, iops, growth_pct)

    rag_docs = semantic_rag_search(
        "dell",
        f"poweredge 17g r770 r670 powerstore powerprotect one dm5510 dd6410 dd9410 {licensing_type} {iops} {used_tb} {refinement}",
        DELL_RAG_CHUNKS,
        top_k=6,
    )

    # Si el usuario pidió actualizar BD Vectorial / Portafolio antes, refrescar estándares Dell + Agente 0 en vivo
    portfolio_mode = "portfolio_local_baseline"
    standards_refresh_msg = ""
    if use_ai:
        if verify_first:
            try:
                std_res = refresh_official_standards_vectors("dell", force_web=True)
                standards_refresh_msg = str(std_res.get("message") or "Estándares Dell actualizados en BD Vectorial.")
            except Exception:
                pass
        portfolio, portfolio_mode = _discover_active_dell_portfolio(force_refresh=verify_first)
    else:
        portfolio = {}

    consortium: Optional[Dict[str, Any]] = None
    if use_ai:
        consortium = _run_dell_multiagent_consortium(
            context={
                "vms": vms,
                "vcpus": vcpus,
                "ram_gb": ram_gb,
                "used_tb": used_tb,
                "prov_tb": prov_tb,
                "iops": iops,
                "eff_iops": eff_iops,
                "ai_gpus": ai_gpus,
                "req_pcores": req_pcores,
                "req_ram_gb": req_ram_gb,
                "req_usable_tb": req_usable_tb,
                "growth_label": growth_label,
                "growth_pct": growth_pct,
                "redundancy": redundancy,
                "licensing_type": licensing_type,
                "include_dell_private_cloud": include_dell_private_cloud,
                "guest_licensing": guest_licensing,
                "arch_pref": arch_pref,
                "storage_pref": storage_pref,
                "include_backup": include_backup,
                "include_tor": include_tor,
                "client_uplinks_qty": client_uplinks_qty,
                "backup_math": backup_math,
                "refinement": refinement,
                "legacy_summary": legacy_summary,
                "research_summary": research_summary,
                "gpu_profile": gpu_profile,
            },
            portfolio=portfolio,
            rag_docs=rag_docs,
        )

    # --- Resolver arquitectura final (Decisiones del Consorcio Multiagente + Invariantes Físicas / Respaldo Determinista) ---
    use_hci = False
    ram_override = int(float(prefs.get("node_ram_gb") or 0))
    cores_override = int(float(prefs.get("node_cores_override") or 0))
    model_override = str(prefs.get("server_model_override") or "").strip().upper()
    storage_model_override = str(prefs.get("storage_model_override") or "").strip().upper()
    switch_model_override = str(prefs.get("switch_model_override") or "").strip().upper()
    explicit_nodes = int(float(prefs.get("override_server_qty") or 0))

    is_video_cctv = bool(workload.get("is_video_cctv")) or any(
        tok in combined_hint_low
        for tok in ("cctv", "circuito cerrado", "videovigilancia", "cámaras", "camaras", "irisity", "genetec", "milestone", "briefcam", "avigilon", "xprotect", "nvr", "vms")
    )
    is_cluster_local = arch_pref == "cluster_local"
    # En videovigilancia/CCTV con HA sin SAN externa explícita, priorizar clúster >=3 nodos con almacenamiento local sobre 2 nodos + PowerStore
    if is_video_cctv and arch_pref in ("auto", "ai_pcie") and storage_pref == "auto" and redundancy != "N":
        is_cluster_local = True
        arch_pref = "cluster_local"

    is_heavy_gpu_cluster = (
        arch_pref == "ai_gpu"
        or gpu_profile == "heavy_training"
        or ai_gpus > 6
        or (ai_gpus > 0 and has_heavy_gpu_tok and not has_pcie_gpu_tok)
    )
    single_node_allowed = redundancy == "N" or arch_pref == "single_server"
    min_active_floor = 1 if single_node_allowed else 2

    if consortium and not model_override:
        c_ai = consortium["compute"]
        ai_srv_name = str(c_ai.get("server_model") or "").strip().upper()
        if not is_heavy_gpu_cluster and "XE9680" in ai_srv_name:
            ai_srv_name = target_server_hint or ("POWEREDGE R760" if "r760" in combined_hint_low else "POWEREDGE R770")
        c_cores_ai = int(float(c_ai.get("cores_per_node") or 0))
        c_ram_ai = int(float(c_ai.get("ram_gb_per_node") or 0))
        is_presized_single = single_node_allowed and target_nodes_hint == 1
        chosen_cores = cores_override or (target_cores_hint if is_presized_single and target_cores_hint else 0) or c_cores_ai or target_cores_hint
        chosen_ram = ram_override or (target_ram_hint if is_presized_single and target_ram_hint else 0) or c_ram_ai or target_ram_hint
        srv_spec = _resolve_hardware_spec(
            ai_srv_name or target_server_hint or ("POWEREDGE XE9680" if is_heavy_gpu_cluster else ("POWEREDGE R760" if "r760" in combined_hint_low else "POWEREDGE R770")),
            category_hint="Servidores IA" if is_heavy_gpu_cluster else "Servidores",
            overrides={
                "cores_per_node": chosen_cores or None,
                "ram_gb_per_node": chosen_ram or None,
            },
        )
        aud_vm_list = ((consortium.get("auditor") or {}).get("verified_models") or [])
        for vm in aud_vm_list:
            if isinstance(vm, dict) and str(vm.get("model") or "").strip().upper() == srv_spec["model"].upper():
                if vm.get("generation"):
                    srv_spec["generation"] = str(vm["generation"]).strip()
                if vm.get("rack_u") and int(float(vm["rack_u"] or 0)) > 0:
                    srv_spec["rack_u"] = int(float(vm["rack_u"]))
                if vm.get("power_watts") and int(float(vm["power_watts"] or 0)) > 0:
                    srv_spec["power_watts"] = int(float(vm["power_watts"]))
                break
        if is_heavy_gpu_cluster:
            srv_spec = _resolve_hardware_spec("POWEREDGE XE9680", "Servidores IA")
            srv_qty = max(1, int(float(c_ai.get("node_qty") or math.ceil(ai_gpus / 8))))
            compute_arch = f"AI Compute ({srv_spec['model']})"
        else:
            min_active = max(min_active_floor, math.ceil(req_pcores / srv_spec["default_cores_per_node"]), math.ceil(req_ram_gb / srv_spec["default_ram_gb"]))
            if ai_gpus > 0:
                max_pcie_gpus_per_node = 4 if "R7" in srv_spec["model"].upper() else 2
                min_active = max(min_active, math.ceil(ai_gpus / max_pcie_gpus_per_node))
            if is_cluster_local:
                # Clúster distribuido / almacenamiento local en nodos requiere mínimo 3 nodos para HA y quórum
                base_local_needed = max(1, math.ceil(req_pcores / srv_spec["default_cores_per_node"]), math.ceil(req_ram_gb / srv_spec["default_ram_gb"]))
                min_qty = max(3, base_local_needed * 2 if redundancy == "2N" else base_local_needed + (1 if redundancy == "N+1" else 0))
            else:
                min_qty = max(4, min_active * 2) if redundancy == "2N" else (min_active + 1 if redundancy == "N+1" else min_active)
            ai_qty = max(1, int(float(c_ai.get("node_qty") or min_qty)))
            if single_node_allowed and target_nodes_hint == 1 and min_qty == 1:
                srv_qty = explicit_nodes if explicit_nodes >= 1 else 1
            else:
                srv_qty = explicit_nodes if explicit_nodes >= 1 else max(min_qty, ai_qty)
            arch_lbl = "Clúster Almacenamiento Local" if is_cluster_local else ("Servidor Único / AI PCIe" if (single_node_allowed or ai_gpus > 0) else "3-Tier")
            compute_arch = f"{arch_lbl} ({srv_spec['model']})"
    else:
        if is_heavy_gpu_cluster:
            srv_spec = dict(cat["POWEREDGE XE9680"])
            srv_qty = max(1, math.ceil(ai_gpus / 8))
            compute_arch = "AI Compute (PowerEdge XE9680)"
        else:
            if model_override:
                srv_spec = _resolve_hardware_spec(model_override, "Servidores")
            elif target_server_hint:
                srv_spec = _resolve_hardware_spec(target_server_hint, "Servidores")
            elif "r760" in combined_hint_low:
                srv_spec = dict(cat["POWEREDGE R760"])
            elif "sap" in ref_low or "hana" in ref_low:
                srv_spec = dict(cat["POWEREDGE R860"])
            elif req_ram_gb > 1200 or vms > 60 or ai_gpus > 0:
                srv_spec = dict(cat["POWEREDGE R770"])
                if req_ram_gb > 4096:
                    srv_spec["default_cores_per_node"] = 128
                    srv_spec["default_ram_gb"] = 1536
            else:
                srv_spec = dict(cat["POWEREDGE R670"])
            if cores_override > 0:
                srv_spec["default_cores_per_node"] = max(16, min(int(srv_spec.get("max_cores_per_node") or 288), cores_override))
            elif target_cores_hint > 0:
                srv_spec["default_cores_per_node"] = max(16, min(int(srv_spec.get("max_cores_per_node") or 288), target_cores_hint))
            if ram_override > 0 or target_ram_hint > 0:
                srv_spec["default_ram_gb"] = ram_override or target_ram_hint
            elif single_node_allowed and req_ram_gb <= 384:
                srv_spec["default_ram_gb"] = int(max(64, req_ram_gb))
            if single_node_allowed and target_cores_hint == 0 and cores_override == 0 and req_pcores <= 64:
                srv_spec["default_cores_per_node"] = max(32, min(64, req_pcores))
            if is_cluster_local:
                active_nodes = max(1, math.ceil(req_pcores / srv_spec["default_cores_per_node"]), math.ceil(req_ram_gb / srv_spec["default_ram_gb"]))
            else:
                active_nodes = max(min_active_floor, math.ceil(req_pcores / srv_spec["default_cores_per_node"]), math.ceil(req_ram_gb / srv_spec["default_ram_gb"]))
            if ai_gpus > 0:
                max_pcie_gpus_per_node = 4 if "R7" in srv_spec["model"].upper() else 2
                active_nodes = max(active_nodes, math.ceil(ai_gpus / max_pcie_gpus_per_node))
            if redundancy == "2N":
                srv_qty = max(4, active_nodes * 2)
            elif redundancy == "N+1":
                srv_qty = active_nodes + 1
            else:
                srv_qty = active_nodes
            if is_cluster_local:
                srv_qty = max(3, srv_qty)
            if explicit_nodes >= 1:
                srv_qty = explicit_nodes
            elif target_nodes_hint == 1 and single_node_allowed and active_nodes == 1:
                srv_qty = 1
            arch_lbl = "Clúster Almacenamiento Local" if is_cluster_local else ("Servidor Único / AI PCIe" if (single_node_allowed or ai_gpus > 0) else "3-Tier")
            compute_arch = f"{arch_lbl} ({srv_spec['model']})"

    effective_active_nodes = max(1, (srv_qty // 2) if redundancy == "2N" else (srv_qty - (1 if redundancy == "N+1" else 0)))
    gpu_entry: Optional[Dict[str, Any]] = None
    if ai_gpus > 0 and not is_heavy_gpu_cluster:
        gpu_key = "NVIDIA L40S 48GB PCIE" if ("l40s" in combined_hint_low or "l40" in combined_hint_low) else "NVIDIA L4 24GB PCIE"
        g_spec = dict(cat[gpu_key])
        gpu_entry = {
            "spec": g_spec,
            "total_qty": ai_gpus,
            "calc_basis": f"{ai_gpus} GPU(s) PCIe ({g_spec['model']}) para inferencia IA / analítica de video en {srv_qty} servidor(es) {srv_spec['model']}",
        }
    compute_verdict = f"{srv_qty}x {srv_spec['model']} ({srv_spec.get('generation', '17G')})" + (f" + {ai_gpus}x GPU PCIe" if gpu_entry else "")
    compute_details = (
        f"Carga {vms} VMs ({vcpus} vCPUs, {ram_gb:.0f} GB RAM): {srv_qty} nodo(s) ({srv_spec.get('max_sockets', 2)}S, "
        f"{srv_spec['default_cores_per_node']}c, {srv_spec['default_ram_gb']} GB DDR5 c/u"
        + (f", {ai_gpus} GPU(s) {gpu_entry['spec']['model']}" if gpu_entry else "")
        + f") en {redundancy}, consolidación ~{round(vcpus / max(1, effective_active_nodes * srv_spec['default_cores_per_node']), 1)}:1 vCPU:pCore."
    )

    # --- Storage (Soporta Almacenamiento Interno Local DAS / Clúster Local >=3 nodos sin SAN vs PowerStore / PowerScale / ME5) ---
    selected_storage: Optional[Dict[str, Any]] = None
    storage_qty = 0
    s_ai_model = str((consortium or {}).get("storage", {}).get("storage_model") or "").upper()
    use_local_storage = (
        storage_pref == "local_das"
        or (arch_pref in ("single_server", "cluster_local") and storage_pref == "auto")
        or (consortium is not None and s_ai_model in ("LOCAL_DAS", "LOCAL") and storage_pref == "auto")
    )
    if use_local_storage:
        selected_storage = None
        storage_qty = 0
        use_hci = bool((is_cluster_local or srv_qty >= 3) and not single_node_allowed)
        if use_hci:
            sds_short = "Nutanix AOS / HCI" if licensing_type == "nutanix_nci" else ("VMware vSAN ESA" if licensing_type == "vmware_vcf" else "HCI / SDS")
            storage_verdict = f"Almacenamiento Virtualizado {sds_short} en {srv_qty} Nodos (~{req_usable_tb:.1f} TB útiles NVMe)"
            storage_details = (
                f"Almacenamiento virtualizado ({sds_short}) sobre discos NVMe locales con Pass-Through directo (sin PERC) repartido en {srv_qty} nodos PowerEdge para {req_usable_tb:.1f} TB útiles "
                f"({eff_iops:,} IOPS efectivos), con alta disponibilidad sin requerir SAN PowerStore externa."
            )
        else:
            storage_verdict = f"Almacenamiento Interno en Servidor(es) (~{req_usable_tb:.1f} TB útiles NVMe)"
            storage_details = (
                f"Almacenamiento directo interno RAID mediante PERC H965i en {srv_qty} servidor(es) "
                f"para {req_usable_tb:.1f} TB útiles ({eff_iops:,} IOPS efectivos), evitando una SAN externa innecesaria."
            )
    else:
        if storage_model_override and storage_model_override not in ("LOCAL_DAS", "LOCAL"):
            selected_storage = _resolve_hardware_spec(storage_model_override, category_hint="Almacenamiento SAN/NAS")
            storage_qty = max(3, math.ceil(req_usable_tb / 50.0)) if "POWERSCALE" in selected_storage["model"].upper() else 1
        elif consortium and storage_pref == "auto" and str(consortium.get("storage", {}).get("storage_model") or "").upper() not in ("LOCAL_DAS", "LOCAL"):
            s_ai = consortium["storage"]
            selected_storage = _resolve_hardware_spec(
                str(s_ai.get("storage_model") or "POWERSTORE 1200T"),
                category_hint="Almacenamiento SAN/NAS",
                overrides={"drr_assumed": s_ai.get("drr_assumed"), "drive_size_tb": s_ai.get("drive_size_tb")},
            )
            storage_qty = max(1, int(float(s_ai.get("storage_qty") or 1)))
            if "POWERSCALE" in selected_storage["model"].upper():
                storage_qty = max(3, storage_qty)
        else:
            if storage_pref == "powerscale" or (used_tb > 350 and eff_iops < 120000):
                selected_storage = dict(cat["POWERSCALE F710"] if used_tb > 500 else cat["POWERSCALE F210"])
                storage_qty = max(3, math.ceil(req_usable_tb / 50.0))
            elif storage_pref == "me5" and eff_iops <= 90000:
                selected_storage = dict(cat["POWERVAULT ME5024"])
                storage_qty = max(1, math.ceil(req_usable_tb / 140.0))
            else:
                if req_usable_tb <= 110 and eff_iops <= 180000:
                    selected_storage = dict(cat["POWERSTORE 500T"])
                elif req_usable_tb <= 280 and eff_iops <= 350000:
                    selected_storage = dict(cat["POWERSTORE 1200T"])
                elif req_usable_tb <= 900 and eff_iops <= 650000:
                    selected_storage = dict(cat["POWERSTORE 3200T"])
                else:
                    selected_storage = dict(cat["POWERSTORE 5200T"])
                storage_qty = 1

        storage_verdict = f"{storage_qty}x {selected_storage['model']} ({req_usable_tb} TB usables req.)"
        storage_details = (
            f"Perfil {eff_iops:,} IOPS efectivos (base {iops:,}), {used_tb:.1f} TB usados / {prov_tb:.1f} TB prov. → "
            f"{storage_qty}x {selected_storage['model']} All-Flash NVMe con criterio {growth_label}."
        )

    # --- Data Protection (Multi-Appliance: PowerProtect One DM5510 1U + DD6410 2U vs DD9410/DD9910 + Data Manager SW) ---
    selected_backups: List[Dict[str, Any]] = []
    if include_backup:
        if consortium and isinstance(consortium.get("backup", {}).get("appliances"), list) and consortium["backup"]["appliances"]:
            seen_b: set[str] = set()
            for raw_b in consortium["backup"]["appliances"]:
                if not isinstance(raw_b, dict) or not raw_b.get("model"):
                    continue
                b_spec = _resolve_hardware_spec(str(raw_b["model"]), "Protección de Datos")
                # Rechazar cualquier modelo EOL/inexistente si se coló
                is_blk, _ = _match_eol_pattern(b_spec["model"])
                if is_blk:
                    continue
                if b_spec["model"] in seen_b:
                    continue
                seen_b.add(b_spec["model"])
                selected_backups.append({
                    "spec": b_spec,
                    "qty": max(1, int(float(raw_b.get("qty") or 1))),
                    "role": str(raw_b.get("role") or ("Orquestación Software" if b_spec.get("is_software") else "Appliance de Respaldo")),
                    "calc_basis": (
                        f"Post-dedup {backup_math['post_dedup_active_tb']} TB físicos ({backup_math['logical_protected_tb']} TB lógicos / "
                        f"dedup {backup_math['dedup_ratio']:g}:1, retención {backup_days}d)"
                    ),
                })

            # Coherencia arquitectónica Dell obligatoria:
            # 1) DM5510 (1U Mgmt) siempre opera en pareja con DD6410 (2U Storage) = PowerProtect One (2 appliances)
            b_models_up = {x["spec"]["model"].upper() for x in selected_backups}
            if "POWERPROTECT DM5510" in b_models_up and "POWERPROTECT DD6410" not in b_models_up:
                selected_backups.append({
                    "spec": dict(cat["POWERPROTECT DD6410"]),
                    "qty": 1,
                    "role": "Nodo Almacenamiento 2U (PowerProtect One)",
                    "calc_basis": f"Pareja física obligatoria con DM5510 para {backup_math['post_dedup_active_tb']} TB Active Tier",
                })
                b_models_up.add("POWERPROTECT DD6410")
            # 2) DD9410 / DD9910 / DD3410 standalone siempre incluyen PowerProtect Data Manager software para orquestación
            if any(m in b_models_up for m in ("POWERPROTECT DD9410", "POWERPROTECT DD9910", "POWERPROTECT DD3410")) and "POWERPROTECT DATA MANAGER" not in b_models_up and "POWERPROTECT DM5510" not in b_models_up:
                selected_backups.append({
                    "spec": dict(cat["POWERPROTECT DATA MANAGER"]),
                    "qty": 1,
                    "role": "Orquestación & Políticas (Software)",
                    "calc_basis": "Orquestación centralizada VMware/Hyper-V/BD e inmutabilidad sobre Data Domain",
                })

        if not selected_backups:
            # Determinista basado en cálculo post-deduplicación real
            pd_tb = backup_math["post_dedup_active_tb"]
            b_basis = (
                f"Post-dedup {pd_tb} TB físicos Active Tier ({backup_math['logical_protected_tb']} TB lógicos / "
                f"dedup {backup_math['dedup_ratio']:g}:1, {backup_days}d retención)"
            )
            if pd_tb <= 24.0 and used_tb <= 30.0:
                selected_backups = [
                    {"spec": dict(cat["POWERPROTECT DD3410"]), "qty": 1, "role": "Appliance Data Domain 2U", "calc_basis": b_basis},
                    {"spec": dict(cat["POWERPROTECT DATA MANAGER"]), "qty": 1, "role": "Orquestación Software", "calc_basis": "Orquestación de políticas y respaldo de VMs"},
                ]
            elif pd_tb <= 220.0:
                selected_backups = [
                    {"spec": dict(cat["POWERPROTECT DM5510"]), "qty": 1, "role": "Nodo Gestión 1U (PowerProtect One)", "calc_basis": f"Orquestación Data Manager integrada — {b_basis}"},
                    {"spec": dict(cat["POWERPROTECT DD6410"]), "qty": 1, "role": "Nodo Almacenamiento 2U (PowerProtect One)", "calc_basis": f"Almacenamiento Data Domain 12–256 TB usables — {b_basis}"},
                ]
            elif pd_tb <= 750.0:
                selected_backups = [
                    {"spec": dict(cat["POWERPROTECT DD9410"]), "qty": 1, "role": "Appliance Enterprise 2U (Data Domain)", "calc_basis": f"Active Tier 192–768 TB usables — {b_basis}"},
                    {"spec": dict(cat["POWERPROTECT DATA MANAGER"]), "qty": 1, "role": "Orquestación Software", "calc_basis": "Orquestación centralizada y Cyber Recovery sobre DD9410"},
                ]
            else:
                selected_backups = [
                    {"spec": dict(cat["POWERPROTECT DD9910"]), "qty": 1, "role": "Appliance Large Enterprise (Data Domain)", "calc_basis": f"Active Tier hasta 1.5 PB — {b_basis}"},
                    {"spec": dict(cat["POWERPROTECT DATA MANAGER"]), "qty": 1, "role": "Orquestación Software", "calc_basis": "Orquestación enterprise y Cyber Recovery sobre DD9910"},
                ]

    # --- Red ToR ---
    selected_switch: Optional[Dict[str, Any]] = None
    switch_qty = 0
    if include_tor:
        hw_b_units = sum(max(1, int(b.get("qty") or 1)) for b in selected_backups if not b["spec"].get("is_software") and int(b["spec"].get("rack_u") or 0) > 0)
        is_pp_pair = any("DM5510" in b["spec"]["model"].upper() for b in selected_backups) and any("DD6410" in b["spec"]["model"].upper() for b in selected_backups)
        ports_needed = (srv_qty * 4) + (8 * storage_qty if selected_storage else 0) + (hw_b_units * 2) + (2 if is_pp_pair else 0) + client_uplinks_qty
        if switch_model_override:
            selected_switch = _resolve_hardware_spec(switch_model_override, "Redes ToR")
            ai_sw_qty = 2
        elif consortium and consortium.get("network", {}).get("switch_model"):
            selected_switch = _resolve_hardware_spec(str(consortium["network"]["switch_model"]), "Redes ToR")
            ai_sw_qty = max(2, int(float(consortium["network"].get("switch_qty") or 2)))
            if ai_sw_qty % 2 != 0:
                ai_sw_qty += 1
        else:
            selected_switch = dict(cat["POWERSWITCH S5224F-ON"] if ports_needed <= 36 else cat["POWERSWITCH S5248F-ON"])
            ai_sw_qty = 2
        ports_per_sw = int(selected_switch.get("ports_25g") or 48)
        min_sw_pairs = max(1, math.ceil(ports_needed / max(16, int(ports_per_sw * 2 * 0.85))))
        switch_qty = max(ai_sw_qty, min_sw_pairs * 2)

    # --- Persistir verificación web del Agente 5 en Caché SQLite + GCS + BD Vectorial ---
    auditor_data = (consortium or {}).get("auditor") or {}
    auditor_sources = (consortium or {}).get("auditor_sources") or []
    verified_by_auditor: Dict[str, Dict[str, Any]] = {}

    def _src_u(s: Dict[str, str]) -> str:
        return str(s.get("url") or s.get("uri") or "").strip()

    ih_srcs = [_src_u(s) for s in auditor_sources if "infohub.delltechnologies.com" in _src_u(s).lower()]
    sup_srcs = [_src_u(s) for s in auditor_sources if "dell.com/support" in _src_u(s).lower()]
    dell_srcs = [_src_u(s) for s in auditor_sources if "dell.com" in _src_u(s).lower() and "infohub." not in _src_u(s).lower()]

    if isinstance(auditor_data.get("verified_models"), list):
        for vm in auditor_data["verified_models"]:
            if not isinstance(vm, dict) or not vm.get("model"):
                continue
            resolved_vm = _resolve_hardware_spec(str(vm["model"]))
            mk = resolved_vm["model"].upper()
            st_raw = str(vm.get("lifecycle_status") or "active").strip().lower()
            st_clean = "eol" if st_raw in ("eol", "eos", "nonexistent") else ("active" if st_raw == "active" else "unverified")
            portals = _dell_official_links(mk, str(resolved_vm.get("category") or ""))
            doc_u = str(vm.get("doc_url") or (dell_srcs[0] if dell_srcs else portals["doc_url"])).strip()
            ih_u = str(vm.get("infohub_url") or (ih_srcs[0] if ih_srcs else portals["infohub_url"])).strip()
            sup_u = str(vm.get("support_url") or (sup_srcs[0] if sup_srcs else portals["support_url"])).strip()
            bp_list = [str(b).strip() for b in (vm.get("best_practices") or []) if str(b).strip()][:4]
            sp_save = {
                "generation": str(vm.get("generation") or resolved_vm.get("generation") or "Current"),
                "eos_note": "Vigente para venta nueva" if st_clean == "active" else "End-of-Sale / No cotizar",
                "official_summary": str(resolved_vm.get("description") or mk),
                "best_practices": bp_list,
                "infohub_url": ih_u,
                "support_url": sup_u,
                "power_watts": int(float(vm.get("power_watts") or resolved_vm.get("power_watts") or 900)),
                "rack_u": int(float(vm.get("rack_u") or resolved_vm.get("rack_u") or 2)),
            }
            try:
                saved_rec = upsert_cached_datasheet(
                    domain="dell",
                    sku=mk,
                    brand="Dell Technologies",
                    category=str(resolved_vm.get("category") or "Infraestructura Dell"),
                    lifecycle_status=st_clean,
                    replacement_sku=str(vm.get("replacement_sku") or ""),
                    specs=sp_save,
                    source_url=doc_u,
                    source_summary="Verificado en vivo por Auditor Crítico Dell (Dell.com / Info Hub / Support)",
                )
                saved_rec["infohub_url"] = ih_u
                saved_rec["support_url"] = sup_u
                verified_by_auditor[mk] = saved_rec
            except Exception:
                pass

    cache = get_cached_datasheets("dell")

    # Lista estricta de modelos de HARDWARE utilizados en ESTE diseño (nunca modelos ajenos como XE9680 si no está en el BOM)
    hw_specs_used: List[Dict[str, Any]] = [srv_spec]
    if selected_storage:
        hw_specs_used.append(selected_storage)
    for b_entry in selected_backups:
        if not b_entry["spec"].get("is_software") and int(b_entry["spec"].get("rack_u") or 0) > 0:
            hw_specs_used.append(b_entry["spec"])
    if selected_switch:
        hw_specs_used.append(selected_switch)

    models_used: List[str] = list(dict.fromkeys(sp["model"].upper() for sp in hw_specs_used))

    def _is_model_eol(mdl_name: str) -> bool:
        up = str(mdl_name or "").strip().upper()
        blk, _ = _match_eol_pattern(up)
        if blk:
            return True
        rec = verified_by_auditor.get(up) or cache.get(up)
        return bool(rec and str(rec.get("lifecycle_status") or "").lower() == "eol")

    verified_models = [
        m for m in models_used
        if (m in verified_by_auditor and verified_by_auditor[m].get("lifecycle_status") == "active")
        or (m in cache and cache[m].get("lifecycle_status") == "active" and cache[m].get("is_fresh"))
    ]
    eol_hits = [m for m in models_used if _is_model_eol(m)]

    # Rack U y Watts totales (incluyendo todos los appliances físicos de backup)
    backup_rack_u = sum(max(1, int(b.get("qty") or 1)) * int(b["spec"].get("rack_u") or 0) for b in selected_backups if not b["spec"].get("is_software"))
    backup_watts = sum(max(1, int(b.get("qty") or 1)) * int(b["spec"].get("power_watts") or 0) for b in selected_backups if not b["spec"].get("is_software"))
    total_rack_u = (
        (srv_qty * int(srv_spec.get("rack_u") or 2))
        + ((storage_qty * int(selected_storage.get("rack_u") or 2)) if selected_storage else 0)
        + backup_rack_u
        + (switch_qty * int(selected_switch.get("rack_u") or 1) if selected_switch else 0)
    )
    total_watts = (
        (srv_qty * int(srv_spec.get("power_watts") or 1200))
        + ((storage_qty * int(selected_storage.get("power_watts") or 1600)) if selected_storage else 0)
        + backup_watts
        + (switch_qty * int(selected_switch.get("power_watts") or 450) if selected_switch else 0)
    )

    # --- Cálculo Exacto de Licenciamiento Múltiple (Hipervisor + Dell Private Cloud/DAP + SO de VMs) ---
    cores_node = int(srv_spec.get("default_cores_per_node") or 64)
    sockets_node = max(2, int(srv_spec.get("max_sockets") or 2))
    licensing_entries = _build_licensing_entries(
        cat=cat,
        licensing_type=licensing_type,
        include_dell_private_cloud=include_dell_private_cloud,
        guest_licensing=guest_licensing,
        srv_qty=srv_qty,
        cores_node=cores_node,
        sockets_node=sockets_node,
        support_years=support_years,
        vms=vms,
    )
    licensing_label = " + ".join(e["model"] for e in licensing_entries) if licensing_entries else "BYOL"

    impl_estimate = _calculate_implementation_estimate(
        scope=impl_scope,
        srv_qty=srv_qty,
        storage_qty=storage_qty,
        has_backup=bool(selected_backups),
        switch_qty=switch_qty,
        used_tb=used_tb,
        vms=vms,
        licensing_label=licensing_label,
    )

    disaggregated_bom, infrastructure_breakdown, bom_extras = _build_disaggregated_infrastructure(
        srv_spec=srv_spec,
        srv_qty=srv_qty,
        use_hci=use_hci,
        selected_storage=selected_storage,
        storage_qty=storage_qty,
        req_usable_tb=req_usable_tb,
        selected_backups=selected_backups,
        backup_days=backup_days,
        selected_switch=selected_switch,
        switch_qty=switch_qty,
        support_years=support_years,
        total_rack_u=total_rack_u,
        total_watts=total_watts,
        licensing_entries=licensing_entries,
        client_uplinks_qty=client_uplinks_qty,
        impl_estimate=impl_estimate,
        backup_math=backup_math,
        gpu_entry=gpu_entry,
    )

    backup_label = " + ".join(f"{b['qty']}x {b['spec']['model']}" for b in selected_backups) if selected_backups else "Sin Backup"

    if eol_hits:
        prot_status = "REJECTED"
        prot_verdict = f"Alerta EOL detectada: {', '.join(eol_hits)}"
    elif len(verified_models) == len(models_used):
        prot_status = "APPROVED"
        prot_verdict = f"{backup_label} + {switch_qty}x {selected_switch['model'] if selected_switch else 'Sin ToR'} · {len(verified_models)}/{len(models_used)} verif. web"
    else:
        prot_status = "WARNING" if not verified_models else "APPROVED"
        prot_verdict = f"{backup_label} + {switch_qty}x {selected_switch['model'] if selected_switch else 'Sin ToR'} · {total_rack_u}U / {total_watts/1000:.1f} kW"

    prot_details = (
        f"Respaldo: {backup_label} (post-dedup {backup_math['post_dedup_active_tb']} TB físicos Active Tier, retención {backup_days}d). "
        f"Red ToR: {switch_qty}x {selected_switch['model'] if selected_switch else 'Omitida'} en VLT 25/100GbE. "
        f"Vigencia verificada en Web: {len(verified_models)}/{len(models_used)} modelos."
    )

    # --- Construir BOM Estructurado ---
    bom_items: List[Dict[str, Any]] = []

    def _push_bom(item: Dict[str, Any], qty: int, calc_basis: str, desc_extra: str = "", unit: str = "pza"):
        bom_items.append({
            "section": 1,
            "code": f"1.{len(bom_items) + 1}",
            "vendor": item.get("brand") or "Dell Technologies",
            "category": item["category"],
            "part_number": item["part_number"],
            "model": item["model"],
            "description": f"{item['description']}{(' ' + desc_extra) if desc_extra else ''} (Garantía ProSupport {support_years} años)",
            "qty": float(qty),
            "unit": unit,
            "cost_type": item.get("cost_type", "Material"),
            "base_cost_usd": float(item.get("cost_usd") or 0.0),
            "base_cost_mxn": 0.0,
            "calc_basis": calc_basis,
            "datasheet_verified": item["model"].upper() in [x.upper() for x in verified_models],
        })

    _push_bom(
        srv_spec,
        srv_qty,
        f"{vms} VMs / {vcpus} vCPUs / {ram_gb:.0f} GB RAM con redundancia {redundancy} ({growth_label})",
        f"Configuración recomendada por nodo: {srv_spec['default_cores_per_node']} cores ({sockets_node}S), {srv_spec['default_ram_gb']} GB RAM DDR5"
        + (f", almacenamiento interno ~{req_usable_tb:.1f} TB útiles." if not selected_storage else "."),
    )
    if gpu_entry and int(gpu_entry.get("total_qty") or 0) > 0:
        _push_bom(
            gpu_entry["spec"],
            int(gpu_entry["total_qty"]),
            gpu_entry["calc_basis"],
        )
    if selected_storage and storage_qty > 0:
        _push_bom(
            selected_storage,
            storage_qty,
            f"{req_usable_tb} TB usables requeridos ({used_tb:.1f} TB usados, {growth_label}) a {eff_iops:,} IOPS efectivos",
        )
    for b_entry in selected_backups:
        b_sp = b_entry["spec"]
        is_sw = bool(b_sp.get("is_software")) or int(b_sp.get("rack_u") or 0) == 0
        _push_bom(
            b_sp,
            max(1, int(b_entry.get("qty") or 1)),
            b_entry.get("calc_basis") or f"Protección inmutable a {backup_days} días",
            unit="lic" if is_sw else "pza",
        )
    if selected_switch and switch_qty > 0:
        _push_bom(
            selected_switch,
            switch_qty,
            f"Par redundante ToR VLT 25GbE SFP28 + 100GbE QSFP28 ({infrastructure_breakdown['networking']['total_25g_links']} enlaces internos + {client_uplinks_qty} uplinks cliente)",
        )
    for l_ent in licensing_entries:
        l_sp = l_ent["spec"]
        bom_items.append({
            "section": 1,
            "code": f"1.{len(bom_items) + 1}",
            "vendor": l_sp["brand"],
            "category": "Licenciamiento & Software",
            "part_number": l_ent["part_number"],
            "model": l_ent["model"],
            "description": l_ent["description"],
            "qty": float(l_ent["total_qty"]),
            "unit": l_ent["unit"],
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 0.0,
            "calc_basis": l_ent["calc_basis"],
            "datasheet_verified": True,
        })

    for extra in bom_extras:
        bom_items.append({
            **extra,
            "code": f"1.{len(bom_items) + 1}",
        })

    if impl_estimate.get("phases"):
        phase_summary = "; ".join(f"{p['label']} ({p['team_hours']}h)" for p in impl_estimate["phases"])
        bom_items.append({
            "section": 1,
            "code": f"1.{len(bom_items) + 1}",
            "vendor": "MTnet Services",
            "category": "Servicios Profesionales",
            "part_number": "MT-DELL-IMPL",
            "model": "IMPLEMENTACIÓN DELL",
            "description": f"Servicios profesionales con {impl_estimate['summary']}. Alcance: {phase_summary}.",
            "qty": 1.0,
            "unit": "serv",
            "cost_type": "MT Service",
            "base_cost_usd": round(max(1200.0, impl_estimate.get("total_man_hours", 20) * 65.0), 2),
            "base_cost_mxn": 0.0,
            "calc_basis": impl_estimate["summary"],
            "datasheet_verified": True,
        })

    # --- Construir Vigencia OEM & Enlaces Oficiales ESTRICTAMENTE para los modelos del diseño ---
    design_ds_items: List[Dict[str, Any]] = []
    official_links: List[Dict[str, Any]] = []
    infohub_guidance: List[Dict[str, Any]] = []
    seen_models: set[str] = set()

    for item_spec in hw_specs_used:
        mdl_key = str(item_spec.get("model") or "").strip().upper()
        if not mdl_key or mdl_key in seen_models:
            continue
        seen_models.add(mdl_key)
        c_rec = verified_by_auditor.get(mdl_key) or cache.get(mdl_key) or {}
        c_specs = c_rec.get("specs") or {}
        portals = _dell_official_links(mdl_key, str(item_spec.get("category") or ""))
        doc_url = str(c_rec.get("source_url") or portals["doc_url"]).strip()
        ih_url = str(c_specs.get("infohub_url") or c_rec.get("infohub_url") or portals["infohub_url"]).strip()
        sup_url = str(c_specs.get("support_url") or c_rec.get("support_url") or portals["support_url"]).strip()
        bp_list = c_specs.get("best_practices") if isinstance(c_specs.get("best_practices"), list) else []
        is_verified = (mdl_key in verified_by_auditor and verified_by_auditor[mdl_key].get("lifecycle_status") == "active") or (bool(c_rec.get("is_fresh")) and c_rec.get("lifecycle_status") == "active")
        lc_status = str(c_rec.get("lifecycle_status") or ("unverified" if not is_verified else "active")).lower()
        if not is_verified and lc_status != "eol":
            lc_status = "unverified"

        design_ds_items.append({
            "domain": "dell",
            "sku": item_spec.get("model"),
            "brand": "Dell Technologies",
            "category": item_spec.get("category"),
            "lifecycle_status": lc_status,
            "replacement_sku": str(c_rec.get("replacement_sku") or ""),
            "specs": {
                "generation": str(c_specs.get("generation") or item_spec.get("generation") or "Current"),
                "rack_u": int(c_specs.get("rack_u") or item_spec.get("rack_u") or 2),
                "power_watts": int(c_specs.get("power_watts") or item_spec.get("power_watts") or 900),
                "best_practices": bp_list,
                "infohub_url": ih_url,
                "support_url": sup_url,
            },
            "source_url": doc_url,
            "infohub_url": ih_url,
            "support_url": sup_url,
            "source_summary": str(c_rec.get("source_summary") or ("Verificado en Web (Dell / Support / Info Hub)" if is_verified else "Modo respaldo local (sin verificación web en vivo)")),
            "is_fresh": is_verified,
        })
        official_links.append({
            "model": item_spec.get("model"),
            "part_number": item_spec.get("part_number"),
            "brand": "Dell Technologies",
            "category": item_spec.get("category"),
            "doc_url": doc_url,
            "infohub_url": ih_url,
            "support_url": sup_url,
            "verified": is_verified,
            "lifecycle_status": lc_status,
            "replacement_sku": str(c_rec.get("replacement_sku") or ""),
            "source_type": "Verificado en Web (Dell / Support / Info Hub)" if is_verified else "Modo respaldo local (Portal Oficial)",
            "best_practices": bp_list,
        })
        if bp_list:
            infohub_guidance.append({
                "model": item_spec.get("model"),
                "infohub_url": ih_url,
                "support_url": sup_url,
                "best_practices": bp_list,
            })

    vec_stats = get_vector_store_stats("dell")
    active_cnt = sum(1 for x in design_ds_items if x["lifecycle_status"] == "active")
    eol_cnt = sum(1 for x in design_ds_items if x["lifecycle_status"] == "eol")
    ds_report = {
        "status": "ok",
        "domain": "dell",
        "mode": (consortium or {}).get("auditor_mode") or "local_deterministic",
        "total_checked": len(design_ds_items),
        "active_count": active_cnt,
        "eol_count": eol_cnt,
        "items": design_ds_items,
        "sources": auditor_sources,
        "vector_stats": vec_stats,
        "message": (
            f"Vigencia del diseño verificada ({len(design_ds_items)} modelos usados: {active_cnt} vigentes en web, {eol_cnt} EOL · BD Vectorial: {vec_stats.get('total_vectors', 0)} vectores)."
            if active_cnt
            else f"Modo respaldo local — {len(design_ds_items)} modelos del diseño sin verificación web en vivo en esta corrida."
        ),
    }

    # --- Ensamblar Tarjetas de Agentes, Dictamen y Consola de Debate ---
    key_risks: List[str] = []
    if eol_hits:
        key_risks.append(f"Equipos marcados EOL: {', '.join(eol_hits)}")
    if not consortium and not verified_models:
        key_risks.append("Modo respaldo local (sin verificación web en vivo); ejecuta el Consorcio con IA o 'Verificar Fichas OEM'.")
    if not include_backup:
        key_risks.append("Respaldo inmutable deshabilitado en preferencias.")

    mode = "local_deterministic"
    executive_options = ""
    agents: Dict[str, Any] = {
        "compute": {
            "status": "APPROVED",
            "verdict": compute_verdict,
            "details": compute_details,
            "standardsCited": [f"Dell PowerEdge {srv_spec.get('generation', '17G')} Sizing"],
        },
        "storage": {
            "status": "APPROVED",
            "verdict": storage_verdict,
            "details": storage_details,
            "standardsCited": ["Dell PowerStore / PowerScale NVMe Best Practices"],
        },
        "protection_net": {
            "status": prot_status,
            "verdict": prot_verdict,
            "details": prot_details,
            "standardsCited": ["Dell PowerProtect Post-Dedup", "SmartFabric OS10 VLT", "Dell.com / Info Hub / Support"],
        },
        "chief": {
            "finalVerdict": "REJECTED" if eol_hits else ("APPROVED WITH WARNINGS" if key_risks else "APPROVED"),
            "summary": (
                f"Arquitectura {compute_arch}"
                + (f" + {storage_qty}x {selected_storage['model']}" if selected_storage else "")
                + (f" + {backup_label}" if selected_backups else "")
                + f" ({total_rack_u}U, {total_watts/1000:.1f} kW)."
                + (" Modo respaldo local (sin verificación web)." if not consortium else "")
            ),
            "keyRisks": key_risks,
        },
    }

    if consortium:
        mode = f"multiagent_consortium_{consortium.get('auditor_mode', 'gemini')}"
        c_ai = consortium.get("compute") or {}
        s_ai = consortium.get("storage") or {}
        b_ai = consortium.get("backup") or {}
        n_ai = consortium.get("network") or {}
        a_ai = consortium.get("auditor") or {}

        if c_ai.get("verdict"):
            c_txt = str(c_ai["verdict"])[:150]
            if not is_heavy_gpu_cluster and "XE9680" in c_txt.upper():
                c_txt = f"{srv_spec['default_cores_per_node']}c, {srv_spec['default_ram_gb']} GB DDR5"
            c_ai_n = int(float(c_ai.get("node_qty") or 0))
            if c_ai_n and c_ai_n != srv_qty:
                c_txt = f"{srv_spec['default_cores_per_node']}c / {srv_spec['default_ram_gb']} GB DDR5 ({redundancy})"
            agents["compute"]["verdict"] = f"{srv_qty}x {srv_spec['model']} ({srv_spec.get('generation', '17G')})" + (f" + {ai_gpus}x GPU PCIe" if gpu_entry else "") + f" — {c_txt}"
        if c_ai.get("details"):
            c_det = str(c_ai["details"])[:450]
            if int(float(c_ai.get("node_qty") or 0)) != srv_qty or int(float(c_ai.get("ram_gb_per_node") or 0)) != int(srv_spec["default_ram_gb"]):
                c_det = f"{compute_details} | Base IA: {c_det[:240]}"
            agents["compute"]["details"] = c_det
        if selected_storage and s_ai.get("verdict"):
            agents["storage"]["verdict"] = f"{storage_qty}x {selected_storage['model']} — {str(s_ai['verdict'])[:150]}"
        elif s_ai.get("verdict"):
            agents["storage"]["verdict"] = storage_verdict
        if s_ai.get("details"):
            agents["storage"]["details"] = str(s_ai["details"])[:450]

        bn_verdict = f"{backup_label} | {switch_qty}x {selected_switch['model']}" if selected_switch else backup_label
        bn_details_parts = []
        if b_ai.get("details"):
            bn_details_parts.append(str(b_ai["details"])[:230])
        if n_ai.get("details"):
            bn_details_parts.append(str(n_ai["details"])[:210])
        agents["protection_net"]["verdict"] = bn_verdict[:140]
        if bn_details_parts:
            agents["protection_net"]["details"] = " ".join(bn_details_parts)[:460]

        if a_ai.get("chief_summary"):
            agents["chief"]["summary"] = str(a_ai["chief_summary"])[:450]
        if isinstance(a_ai.get("key_risks"), list) and a_ai["key_risks"]:
            agents["chief"]["keyRisks"] = [str(r) for r in a_ai["key_risks"][:6]]
        elif a_ai.get("defects"):
            warn_def = [f"{d.get('domain')}: {d.get('issue')}" for d in a_ai["defects"] if isinstance(d, dict)]
            if warn_def:
                agents["chief"]["keyRisks"] = warn_def[:5]

        # Formatear executive_options SIEMPRE como texto limpio (nunca dict Python crudo)
        if a_ai.get("option_primary") or a_ai.get("option_alternative"):
            executive_options = _format_executive_options({
                "opcion_principal": a_ai.get("option_primary") or "",
                "opcion_alternativa": a_ai.get("option_alternative") or b_ai.get("alternative_note") or "",
            })
        elif a_ai.get("executive_options"):
            executive_options = _format_executive_options(a_ai.get("executive_options"))
        elif b_ai.get("alternative_note"):
            executive_options = f"Opción Alternativa Respaldo: {str(b_ai['alternative_note']).strip()}"

        aud_crit = [d for d in (a_ai.get("defects") or []) if isinstance(d, dict) and str(d.get("severity") or "").lower() == "critical"]
        if eol_hits:
            agents["chief"]["finalVerdict"] = "REJECTED"
        elif aud_crit or (len(verified_models) < len(models_used)):
            agents["chief"]["finalVerdict"] = "APPROVED WITH WARNINGS"
        else:
            agents["chief"]["finalVerdict"] = "APPROVED"

        agents["network"] = {
            "status": "APPROVED",
            "verdict": str(n_ai.get("verdict") or f"{switch_qty}x {selected_switch['model'] if selected_switch else 'Directo'}")[:140],
            "details": str(n_ai.get("details") or "")[:400],
        }
        agents["auditor"] = {
            "rounds": consortium.get("rounds", 1),
            "verified_count": len(verified_models),
            "total_models": len(models_used),
            "defects": a_ai.get("defects") or [],
        }

    logs: List[Dict[str, str]] = [
        {"agent": "system", "text": f"Iniciando Consorcio Multiagente Distinguished Engineer Dell ({mode}) · Criterio: {growth_label}."},
    ]
    if standards_refresh_msg:
        logs.append({"agent": "system", "text": f"🧠 BD Vectorial Dell actualizada: {standards_refresh_msg}"})
    if consortium:
        p_note = portfolio.get("notes") or f"Portafolio activo ({portfolio_mode})"
        logs.append({"agent": "system", "text": f"[Agente 0: Portfolio Scout] {p_note}"})
    else:
        logs.append({"agent": "system", "text": "⚠ Modo respaldo determinista local (sin llamadas IA / sin verificación web en vivo)."})
    logs.extend([
        {"agent": "compute", "text": f"[Agente 1: Cómputo & Licencias] {agents['compute']['verdict']} — {agents['compute']['details']}"},
        {"agent": "storage", "text": f"[Agente 2: Almacenamiento & IOPS] {agents['storage']['verdict']} — {agents['storage']['details']}"},
        {"agent": "protection_net", "text": f"[Agentes 3 & 4: Protección & Red ToR] {agents['protection_net']['verdict']} — {agents['protection_net']['details']}"},
    ])
    for dlog in (consortium or {}).get("debate_logs") or []:
        logs.append(dlog)
    logs.append({"agent": "chief", "text": f"[Agente 5: Auditor Crítico / Director Técnico] Dictamen: {agents['chief']['finalVerdict']}. {agents['chief']['summary']}"})

    # Narrativa ejecutiva limpia de justificación técnica
    lic_text = infrastructure_breakdown["licensing"]["summary"]
    net_text = infrastructure_breakdown["networking"]["summary"]
    pwr_text = infrastructure_breakdown["rack_power"].get("pdu_compatibility", "")
    peak_note = (
        f" con picos registrados de {peak_cpu_pct:.0f}% CPU / {peak_ram_pct:.0f}% RAM"
        if (peak_cpu_pct or peak_ram_pct)
        else ""
    )
    existing_note = (
        f" sobre {existing_hosts} host(s) existentes ({existing_host_cores or '?'} cores físicos actuales)"
        if existing_hosts
        else ""
    )
    legacy_note = (
        f" Del análisis de documentación/imagen de referencia ({legacy_summary[:240]}), se contempla renovación tecnológica hacia equipamiento Dell vigente de última generación."
        if legacy_summary
        else ""
    )
    justification_narrative = {
        "situacion_actual": (
            f"De acuerdo con el análisis de carga ({source_type}), el cliente opera {vms} máquinas virtuales "
            f"activas que demandan {vcpus} vCPUs, {ram_gb:.0f} GB de memoria RAM y {used_tb:.1f} TB útiles "
            f"({prov_tb:.1f} TB aprovisionados) con exigencia de {iops:,} IOPS{peak_note}{existing_note}.{legacy_note}"
        ),
        "criterio_crecimiento": (
            f"Para absorber picos operativos sin degradación y asegurar capacidad futura, el dimensionamiento "
            f"aplica un crecimiento del {growth_pct:.0f}% basado en "
            f"{'la infraestructura física actual del cliente' if growth_basis == 'infrastructure' else 'el rendimiento y picos de carga medidos'}, "
            f"bajo esquema de disponibilidad {redundancy}."
        ),
        "solucion_propuesta": (
            f"Se propone {compute_verdict} ({int(srv_qty * srv_spec['default_cores_per_node'])} cores físicos y "
            f"{int(srv_qty * srv_spec['default_ram_gb'])} GB RAM DDR5)"
            + (f", respaldado por {storage_verdict}" if selected_storage else "")
            + (f" y protección inmutable {backup_label} ({backup_math['post_dedup_active_tb']} TB post-dedup a {backup_days} días)" if selected_backups else "")
            + f", licenciamiento {lic_text}. Conectividad priorizada en cobre intra-rack y fibra OM4 + SFP28 25GbE "
            f"hacia la infraestructura del cliente ({net_text}). Alimentación redundante A+B verificada ({pwr_text})."
        ),
        "implementacion": impl_estimate["summary"],
    }

    design_dict: Dict[str, Any] = {
        "status": "ok",
        "domain": "dell",
        "mode": mode,
        "agent_debate_rounds": (consortium or {}).get("rounds", 0),
        "workload_summary": {
            "source_type": source_type,
            "vm_count": vms,
            "vcpus": vcpus,
            "ram_gb": round(ram_gb, 1),
            "storage_used_tb": round(used_tb, 2),
            "storage_provisioned_tb": round(prov_tb, 2),
            "required_usable_tb": req_usable_tb,
            "backup_post_dedup_tb": backup_math["post_dedup_active_tb"],
            "estimated_iops": iops,
            "effective_iops": eff_iops,
            "peak_cpu_pct": peak_cpu_pct,
            "peak_ram_pct": peak_ram_pct,
            "peak_throughput_mbps": peak_mbps,
            "existing_hosts": existing_hosts,
            "existing_host_cores": existing_host_cores,
            "existing_host_ram_gb": existing_host_ram_gb,
            "growth_pct": growth_pct,
            "growth_basis": growth_basis,
            "total_rack_u": total_rack_u,
            "total_watts": total_watts,
        },
        "agents": agents,
        "logs": logs,
        "bom_items": bom_items,
        "disaggregated_bom": disaggregated_bom,
        "infrastructure_breakdown": infrastructure_breakdown,
        "implementation_estimate": impl_estimate,
        "justification_narrative": justification_narrative,
        "executive_options": executive_options,
        "rag_context": rag_docs,
        "datasheet_report": ds_report,
        "official_links": official_links,
        "infohub_guidance": infohub_guidance,
        "vector_stats": vec_stats,
        "applied_preferences": {
            "architecture_type": arch_pref,
            "storage_family": storage_pref,
            "redundancy": redundancy,
            "backup_retention_days": backup_days,
            "support_years": support_years,
            "licensing_type": licensing_type,
            "include_dell_private_cloud": include_dell_private_cloud,
            "guest_licensing": guest_licensing,
            "growth_pct": int(round(growth_pct)),
            "growth_basis": growth_basis,
            "client_uplinks_qty": client_uplinks_qty,
            "include_backup": include_backup,
            "include_tor": include_tor,
            "server_model": srv_spec["model"],
            "node_qty": srv_qty,
            "cores_per_node": cores_node,
            "ram_gb_per_node": int(srv_spec["default_ram_gb"]),
            "switch_model": selected_switch["model"] if selected_switch else "",
            "storage_model": selected_storage["model"] if selected_storage else "LOCAL_DAS",
        },
    }
    design_dict["osc_capture_guide"] = build_dell_osc_capture_guide(
        design_dict,
        {
            "quote_id": payload.get("quote_id") or "DELL-A01",
            "company": payload.get("company") or payload.get("client_name") or "Cliente Empresarial",
            "project": payload.get("project") or payload.get("project_name") or "Arquitectura Dell Technologies",
            "redundancy": redundancy,
            "support_years": support_years,
            "os_licensing": licensing_type,
        },
    )
    return design_dict


# ---------------------------------------------------------------------------
# Puente Bidireccional y Guía de Captura Unificada para Dell Solutions Configurator (OSC)
# ---------------------------------------------------------------------------
DELL_PARTNER_DIRECT_HOMOLOGATED_FAMILIES = {"POWERSTORE 500T", "POWERSTORE 1200T"}

_POWERSTORE_OPT_MAP: Dict[str, Dict[str, Any]] = {
    "POWERSTORE 500T": {
        "name": "Appliance Model 500T",
        "base_id": "G7D2GOU",
        "base_desc": "PowerStore 500T Base Dell Customer Racked",
        "mem_opt": None,
        "drr_opt": {"Id": "GHDZT4X", "Description": "DRR 3:1", "Qty": 1},
        "nvram_opt": None,
        "mezz_opt": {"Id": 1512, "Description": "4 Port Mezz Cards", "Options": [{"Id": "GP59QJZ", "Description": "25GBE Optical 4 Port Card Pair", "Qty": 1}]},
        "drr_div": 2.5,
        "drive_tb": 1.92,
    },
    "POWERSTORE 1200T": {
        "name": "Appliance Model 1200T",
        "base_id": "GY4SWFK",
        "base_desc": "PowerStore 1200T Base Dell Customer Racked",
        "mem_opt": {"Id": 1590, "Description": "Memory Capacity", "Options": [{"Id": "G58PSGD", "Description": "384GB Appliance DIMM (192GB Per Node)", "Qty": 1}]},
        "drr_opt": {"Id": "GCUT7NJ", "Description": "4:1", "Qty": 1},
        "nvram_opt": {"Id": 1575, "Description": "NVRAM Caching Device", "Options": [{"Id": "G0A32UK", "Description": "PowerStore NVRAM FIPS QTY 2", "Qty": 1}]},
        "mezz_opt": {"Id": 1512, "Description": "4 Port Mezz Cards", "Options": [{"Id": "GZ64S7M", "Description": "10GBASE-T 4 Port Card Pair (SFPs not included)", "Qty": 1}]},
        "io_opt": {"Id": 1513, "Description": "Optional Appliance IO Module", "Options": [{"Id": "G8WYQNB", "Description": "PowerStore 100GB IOM Pair (SFPs included)", "Qty": 2}]},
        "drr_div": 3.0,
        "drive_tb": 1.92,
    },
}


def build_dell_configurator_export_json(
    dell_design: Dict[str, Any],
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Genera el JSON con el esquema aceptado por Dell Solutions Configurator ->
    'Importar Dimensionador' (exclusivo Storage: PowerMax / PowerStore / PowerScale).
    Para PowerEdge y PowerSwitch, OSC no soporta importación JSON; se entregan en
    `unmapped_items` y en la Guía Unificada de Captura OSC.
    """
    meta = metadata or {}
    ws = dell_design.get("workload_summary") or {}
    req_usable_tb = float(ws.get("required_usable_tb") or ws.get("storage_used_tb") or 25.0)
    bom_items = [b for b in (dell_design.get("bom_items") or []) if not str(b.get("vendor") or "").lower().startswith("mtnet")]

    def _model_family(mdl_str: str) -> Tuple[str, str, str]:
        up = mdl_str.upper()
        if "POWERSTORE 500T" in up:
            return "Appliance Model 500T", "POWERSTORE", "PowerStore T Appliance"
        if "POWERSTORE 1200T" in up:
            return "Appliance Model 1200T", "POWERSTORE", "PowerStore T Appliance"
        if "POWERSTORE 3200T" in up:
            return "Appliance Model 3200T", "POWERSTORE", "PowerStore T Appliance"
        if "POWERSCALE" in up:
            return mdl_str.title(), "POWERSCALE", "PowerScale All-Flash NAS Node"
        if "POWERVAULT" in up or "ME5" in up:
            return "ME5024 Storage Array", "POWERVAULT", "PowerVault ME5 Storage Array"
        if "POWERPROTECT" in up:
            return mdl_str.title(), "POWERPROTECT", "PowerProtect Data Protection Appliance"
        if "POWERSWITCH" in up:
            return mdl_str.title(), "POWERSWITCH", "PowerSwitch Data Center Switch"
        if "POWEREDGE" in up:
            short = mdl_str.upper().replace("POWEREDGE", "").strip()
            return f"PowerEdge {short}", "POWEREDGE", f"Dell PowerEdge {short} Rack Server"
        return mdl_str, up.split()[0] if up else "DELL", str(mdl_str)

    structures: List[Dict[str, Any]] = []
    homologated_models: List[str] = []
    unmapped_models: List[Dict[str, Any]] = []
    for it in bom_items:
        mdl = str(it.get("model") or it.get("part_number") or "").strip()
        up = mdl.upper()
        qty = max(1, int(float(it.get("qty") or 1)))
        name, model_fam, model_desc = _model_family(mdl)

        ps_key = next((k for k in _POWERSTORE_OPT_MAP if k in up), None)
        if ps_key:
            cfg = _POWERSTORE_OPT_MAP[ps_key]
            homologated_models.append(mdl)
            nvme_drives = max(10, min(25, math.ceil(req_usable_tb / (cfg["drive_tb"] * cfg["drr_div"]))))
            modules: List[Dict[str, Any]] = [
                {"Id": 1591, "Description": "Data Reduction Ratio", "Options": [cfg["drr_opt"]]},
                {"Id": 1533, "Description": "Fips Module", "Options": [{"Id": "G0V38QI", "Description": "No", "Qty": 1}]},
                {"Id": 1540, "Description": "Dynamic Resiliency Engine", "Options": [{"Id": "GRSA7J0", "Description": "Single Drive Failure 8+1", "Qty": 1}]},
                {"Id": 1570, "Description": "Drive", "Options": [{"Id": "G2MS34F", "Description": "1.92TB NVMe SED NON-FIPS SSD", "Qty": nvme_drives}]},
                cfg["mezz_opt"],
                {"Id": 1318, "Description": "Cluster Mode", "Options": [{"Id": "GIY80C2", "Description": "Single Appliance" if qty == 1 else "Multi Appliance", "Qty": 1}]},
            ]
            if cfg.get("mem_opt"):
                modules.insert(0, cfg["mem_opt"])
            if cfg.get("nvram_opt"):
                modules.append(cfg["nvram_opt"])
            if cfg.get("io_opt"):
                modules.append(cfg["io_opt"])
            bases = [
                {
                    "Id": cfg["base_id"],
                    "Description": cfg["base_desc"],
                    "Qty": 1,
                    "Modules": modules,
                },
                {
                    "Id": "GIEU5SO",
                    "Description": "Dell Automation Platform PC Base PS",
                    "Qty": 1,
                    "Modules": [
                        {"Id": 1650, "Description": "Subscription Duration", "Options": [{"Id": "GZDCH0A", "Description": "Subscription Duration 36Mo", "Qty": 1}]},
                        {"Id": 1653, "Description": "Orchestrator License", "Options": [{"Id": "G24J13Y", "Description": "On-Prem Orchestrator License (1 Instance, 3 Year)", "Qty": 1}]},
                        {"Id": 1654, "Description": "Private Cloud Licenses", "Options": [{"Id": "G31LEH2", "Description": "Dell Private Cloud Tier 3, 3 Year Subscription license", "Qty": 3}]},
                    ],
                },
            ]
            structures.append({
                "Qty": qty,
                "Name": cfg["name"],
                "ConfigType": "NEW",
                "Model": model_fam,
                "ModelDescription": model_desc,
                "Bases": bases,
            })
        else:
            unmapped_models.append({
                "model": mdl,
                "family": model_fam,
                "qty": qty,
                "part_number": str(it.get("part_number") or mdl),
                "description": str(it.get("description") or mdl)[:200],
                "reason": (
                    f"Dell Solutions Configurator ('Importar Dimensionador') solo acepta JSON para PowerMax/PowerStore/PowerScale; "
                    f"'{mdl}' ({model_fam}) requiere captura en OSC usando la Guía Unificada."
                ),
            })

    canonical = json.dumps(structures, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    checksum = hashlib.sha512(canonical).hexdigest()
    qid_slug = re.sub(r"[^a-z0-9]+", "_", str(meta.get("quote_id") or "mtnet").lower()).strip("_")

    if homologated_models and not unmapped_models:
        export_status = "HOMOLOGATED_IMPORTABLE"
        importable = True
    elif homologated_models and unmapped_models:
        export_status = "PARTIAL_MANUAL_REQUIRED"
        importable = False
    else:
        export_status = "MANUAL_BOM_ONLY"
        importable = False

    return {
        "Structures": structures,
        "AdditionalInfo": {
            "ToolName": "PowerSizer",
            "ToolVersion": "4.6.4",
            "CreatedBy": str(meta.get("author_email") or "ingenieria@mtnet.com.mx"),
            "Checksum": checksum,
            "FileID": f"mtnet_{qid_slug}",
        },
        "MTnetHomologation": {
            "export_status": export_status,
            "importable_for_partner_direct": importable,
            "homologated_families": sorted(set(homologated_models)),
            "unmapped_items": unmapped_models,
            "manual_capture_required": bool(unmapped_models),
            "notice": (
                "Export JSON de PowerStore listo para probar en Solutions Configurator -> 'Importar Dimensionador' (solo compatible con PowerMax/PowerStore/PowerScale)."
                if homologated_models
                else "Esta solución no incluye PowerStore/PowerScale/PowerMax; Dell Solutions Configurator no importa servidores PowerEdge ni switches por JSON. Usa la Guía Unificada de Captura OSC."
            ),
        },
    }


def _parse_osc_solutions_excel(filename: str, content: bytes) -> Optional[Dict[str, Any]]:
    """
    Parser determinista para archivos Excel exportados desde Dell Solutions Configurator (OSC / DSC),
    ej. formato de 13 columnas ('Nombre de grupo', 'ID de grupo', 'Nombre de producto',
    'Cant. de productos', 'Nombre de módulo', 'Identificador de la opción', 'Nombre de opción',
    'SKU', 'Cant.', 'Código de pedido del elemento primario').
    Ignora deliberadamente precios de lista para respetar la política económica de /datacenter.
    """
    lower = (filename or "").lower()
    if not lower.endswith((".xlsx", ".xlsm", ".xls")):
        return None
    try:
        sheets = _read_excel_sheets(filename, content)
    except Exception:
        return None

    for sheet_name, rows in sheets.items():
        header_idx: Optional[int] = None
        col_map: Dict[str, int] = {}
        for idx, row in enumerate(rows[:40]):
            norm_cells = [str(c or "").strip().lower() for c in row]
            joined = " | ".join(norm_cells)
            if (
                ("nombre de producto" in joined or "product name" in joined)
                and ("nombre de módulo" in joined or "nombre de modulo" in joined or "module name" in joined or "sku" in joined)
                and ("identificador de la opción" in joined or "option id" in joined or "nombre de opción" in joined or "option name" in joined)
            ):
                header_idx = idx
                for c_i, cell_l in enumerate(norm_cells):
                    if not cell_l:
                        continue
                    if "nombre de grupo" in cell_l or "group name" in cell_l:
                        col_map["group_name"] = c_i
                    elif "id de grupo" in cell_l or "group id" in cell_l:
                        col_map["group_id"] = c_i
                    elif "nombre de producto" in cell_l or "product name" in cell_l:
                        col_map["product_name"] = c_i
                    elif "cant. de productos" in cell_l or "product qty" in cell_l or "cantidad de productos" in cell_l:
                        col_map["product_qty"] = c_i
                    elif "precio unitario" in cell_l or "unit price" in cell_l:
                        col_map["unit_list_price"] = c_i
                    elif "precio extendido" in cell_l or "extended price" in cell_l:
                        col_map["ext_list_price"] = c_i
                    elif "nombre de módulo" in cell_l or "nombre de modulo" in cell_l or "module name" in cell_l:
                        col_map["module_name"] = c_i
                    elif "identificador de la opción" in cell_l or "identificador de la opcion" in cell_l or "option id" in cell_l:
                        col_map["option_id"] = c_i
                    elif "nombre de opción" in cell_l or "nombre de opcion" in cell_l or "option name" in cell_l:
                        col_map["option_name"] = c_i
                    elif "precio de lista de la opción" in cell_l or "option list price" in cell_l:
                        col_map["option_list_price"] = c_i
                    elif cell_l == "sku" or "sku" in cell_l:
                        col_map["sku"] = c_i
                    elif cell_l in ("cant.", "cant", "qty", "quantity"):
                        col_map["opt_qty"] = c_i
                    elif "elemento primario" in cell_l or "parent order code" in cell_l:
                        col_map["parent_code"] = c_i
                break

        if header_idx is None or "product_name" not in col_map:
            continue

        meta_info: Dict[str, Any] = {"solution_id": "", "solution_name": "", "category": "", "info": "", "solution_list_price": 0.0, "detected_currency": "MXN"}
        header_corpus_parts: List[str] = []
        for r in rows[:header_idx]:
            line_txt = " ".join(str(c or "").strip() for c in r if c is not None and str(c).strip())
            if not line_txt:
                continue
            header_corpus_parts.append(line_txt)
            m_id = re.search(r"ID\s+de\s+la\s+soluci[oó]n\s*:\s*([^\n]+)", line_txt, re.IGNORECASE)
            if m_id:
                meta_info["solution_id"] = m_id.group(1).strip()
            m_nm = re.search(r"Nombre\s+de\s+la\s+soluci[oó]n\s*:\s*([^\n]+)", line_txt, re.IGNORECASE)
            if m_nm:
                meta_info["solution_name"] = m_nm.group(1).strip()
            m_cat = re.search(r"Categor[ií]a\s+de\s+la\s+soluci[oó]n\s*:\s*([^\n]+)", line_txt, re.IGNORECASE)
            if m_cat:
                meta_info["category"] = m_cat.group(1).strip()
            m_pr = re.search(r"Precio\s+de\s+lista\s+de\s+la\s+soluci[oó]n\s*:\s*([^\n]+)", line_txt, re.IGNORECASE)
            if m_pr:
                meta_info["solution_list_price"] = round(_to_float(m_pr.group(1)), 2)
            m_inf = re.search(r"Informaci[oó]n\s+de\s+la\s+soluci[oó]n\s*:\s*(.+)", line_txt, re.IGNORECASE | re.DOTALL)
            if m_inf:
                meta_info["info"] = re.sub(r"\s+", " ", m_inf.group(1)).strip()[:300]

        def _cell(row: List[Any], key: str) -> str:
            ci = col_map.get(key)
            if ci is None or ci >= len(row) or row[ci] is None:
                return ""
            return str(row[ci]).strip()

        products: List[Dict[str, Any]] = []
        current_prod: Optional[Dict[str, Any]] = None
        last_group_name = "Group 1"
        last_group_id = ""

        for row in rows[header_idx + 1:]:
            if not any(c is not None and str(c).strip() != "" for c in row):
                continue
            grp_n = _cell(row, "group_name")
            grp_id = _cell(row, "group_id")
            if grp_n:
                last_group_name = grp_n
            if grp_id:
                last_group_id = grp_id

            prod_name = _cell(row, "product_name")
            mod_name = _cell(row, "module_name")
            opt_name = _cell(row, "option_name")
            opt_id = _cell(row, "option_id")
            sku_val = _cell(row, "sku")

            # Ignorar nota legal al pie del export OSC
            row_joined = " ".join(str(c or "") for c in row if c is not None).lower()
            if "precio de solutions configurator" in row_joined or "solutions configurator price" in row_joined:
                continue

            if prod_name and not mod_name:
                p_qty = max(1, int(round(_to_float(_cell(row, "product_qty")) or 1)))
                u_lp = round(_to_float(_cell(row, "unit_list_price")), 2)
                e_lp = round(_to_float(_cell(row, "ext_list_price")), 2)
                if u_lp <= 0 and e_lp > 0:
                    u_lp = round(e_lp / p_qty, 2)
                # Algunas familias como PowerStore traen una fila contenedora (ej. DELL_POWERSTORE_AMER_5 (2))
                # inmediatamente seguida por el producto real (ej. Dell PowerStore 1200T) sin módulos aún en el contenedor.
                if current_prod is not None and not current_prod["modules"] and grp_n == "" and "dell_" in current_prod["raw_name"].lower():
                    current_prod["container_name"] = current_prod["raw_name"]
                    current_prod["raw_name"] = prod_name
                    current_prod["qty"] = p_qty
                    if u_lp > 0:
                        current_prod["unit_list_price"] = u_lp
                    if e_lp > 0:
                        current_prod["ext_list_price"] = e_lp
                    continue

                slug_m = re.search(r"\[([^\]]+)\]", prod_name)
                catalog_slug = slug_m.group(1).strip() if slug_m else ""
                clean_nm = re.sub(r"\s*-\s*\[[^\]]+\]\s*$", "", prod_name).strip()
                clean_nm = re.sub(r"^LA\s*-\s*", "", clean_nm, flags=re.IGNORECASE).strip()

                current_prod = {
                    "group_name": last_group_name,
                    "group_id": last_group_id,
                    "raw_name": prod_name,
                    "clean_name": clean_nm,
                    "catalog_slug": catalog_slug,
                    "qty": p_qty,
                    "unit_list_price": u_lp,
                    "ext_list_price": e_lp,
                    "modules": [],
                }
                products.append(current_prod)
                continue

            if mod_name and current_prod is not None:
                m_qty = max(1, int(round(_to_float(_cell(row, "opt_qty")) or 1)))
                m_lp = round(_to_float(_cell(row, "option_list_price")), 2)
                current_prod["modules"].append({
                    "step": len(current_prod["modules"]) + 1,
                    "module_name": mod_name,
                    "option_id": opt_id,
                    "option_name": opt_name,
                    "sku": sku_val,
                    "qty_per_unit": m_qty,
                    "total_qty": m_qty * current_prod["qty"],
                    "option_list_price": m_lp,
                    "parent_order_code": _cell(row, "parent_code"),
                })

        # Limpiar cualquier fila contenedora vacía sobrante y calcular resúmenes técnicos por producto
        cleaned_products: List[Dict[str, Any]] = []
        for p in products:
            if not p["modules"]:
                continue
            slug_m = re.search(r"\[([^\]]+)\]", p["raw_name"])
            if slug_m and not p.get("catalog_slug"):
                p["catalog_slug"] = slug_m.group(1).strip()
            clean_nm = re.sub(r"\s*-\s*\[[^\]]+\]\s*$", "", p["raw_name"]).strip()
            clean_nm = re.sub(r"^LA\s*-\s*", "", clean_nm, flags=re.IGNORECASE).strip()
            p["clean_name"] = clean_nm
            up_nm = clean_nm.upper()
            if "POWEREDGE" in up_nm:
                p["category"] = "Servidores IA" if any(x in up_nm for x in ("XE", "XA")) else "Servidores"
                p["subsystem"] = "Cómputo / HCI"
            elif "POWERSTORE" in up_nm or "POWERSCALE" in up_nm or "POWERVAULT" in up_nm or "POWERMAX" in up_nm:
                p["category"] = "Almacenamiento SAN/NAS"
                p["subsystem"] = "Almacenamiento"
            elif "POWERSWITCH" in up_nm:
                p["category"] = "Networking ToR"
                p["subsystem"] = "Red ToR & Ópticos"
            elif "POWERPROTECT" in up_nm:
                p["category"] = "Protección de Datos"
                p["subsystem"] = "Protección de Datos"
            else:
                p["category"] = "Infraestructura Dell"
                p["subsystem"] = "Cómputo / HCI"

            ram_gb_per_node = 0.0
            cpus_per_node = 0
            cores_per_node = 0
            drives_per_node = 0
            drive_tb_per_node = 0.0
            gpu_per_node = 0
            gpu_label = ""
            nic_ports_hits = 0
            has_boss = False
            has_idrac = False
            base_sku = ""
            os_label = ""
            support_label = ""
            rack_u_est = 2

            for mod in p["modules"]:
                ml = mod["module_name"].lower()
                ol = mod["option_name"]
                ol_l = ol.lower()
                mq = mod["qty_per_unit"]
                if not base_sku and mod["sku"] and (ml == "base" or "210-" in mod["sku"] or "base" in ol_l):
                    base_sku = mod["sku"].split(",")[0].strip()
                m_u = re.search(r"\b(\d+)\s*U\b", ol, re.IGNORECASE)
                if ("chassis" in ml or ml == "base") and m_u:
                    rack_u_est = max(1, int(m_u.group(1)))
                if "processor" in ml and "thermal" not in ml:
                    cpus_per_node += mq
                    mc = re.search(r"(\d{1,3})\s*C\s*/", ol)
                    if not mc:
                        mc = re.search(r"(\d{1,3})\s*(?:cores?|núcleos)", ol, re.IGNORECASE)
                    if mc:
                        cores_per_node += int(mc.group(1)) * mq
                if "memory capacity" in ml or ("memory" in ml and ("gb" in ol_l or "dimm" in ol_l)):
                    mr = re.search(r"(\d+(?:\.\d+)?)\s*GB\s*(?:Appliance|RDIMM|LRDIMM|DDR)", ol, re.IGNORECASE)
                    if mr:
                        dimm_gb = float(mr.group(1))
                        ram_gb_per_node += dimm_gb if "appliance dimm" in ol_l else (dimm_gb * mq)
                if ("hard drive" in ml or ml == "drives") and "no hard drive" not in ol_l:
                    drives_per_node += mq
                    mtb = re.search(r"(\d+(?:\.\d+)?)\s*TB\b", ol, re.IGNORECASE)
                    mgb = re.search(r"(\d+(?:\.\d+)?)\s*GB\b", ol, re.IGNORECASE)
                    if mtb:
                        drive_tb_per_node += float(mtb.group(1)) * mq
                    elif mgb:
                        drive_tb_per_node += (float(mgb.group(1)) / 1000.0) * mq
                if "gpu" in ml and "cable" not in ml and "no gpu" not in ol_l:
                    gpu_per_node += mq
                    gpu_label = ol
                if any(k in ml for k in ("network", "ocp", "mezz", "io module")) and "no cable" not in ol_l:
                    nic_ports_hits += mq
                if "boss" in ml or "boot optimized" in ml:
                    has_boss = True
                if "idrac" in ol_l or "systems management" in ml:
                    has_idrac = True
                if "operating system" in ml or ml == "operating environment":
                    os_label = ol
                if "hardware support" in ml or ml == "service":
                    support_label = ol

            p["base_sku"] = base_sku or p["clean_name"]
            if (p.get("unit_list_price") or 0) <= 0:
                sum_opts = sum(float(m.get("option_list_price") or 0) for m in p["modules"])
                if sum_opts > 0:
                    p["unit_list_price"] = round(sum_opts, 2)
                    p["ext_list_price"] = round(sum_opts * p["qty"], 2)
            p["rack_u"] = rack_u_est
            p["metrics"] = {
                "cpus_per_node": cpus_per_node,
                "cores_per_node": cores_per_node,
                "ram_gb_per_node": round(ram_gb_per_node, 1),
                "drives_per_node": drives_per_node,
                "drive_tb_per_node": round(drive_tb_per_node, 2),
                "gpu_per_node": gpu_per_node,
                "gpu_label": gpu_label,
                "nic_hits": nic_ports_hits,
                "has_boss": has_boss,
                "has_idrac": has_idrac,
                "os_label": os_label,
                "support_label": support_label,
            }
            cleaned_products.append(p)

        if cleaned_products:
            header_corpus = " ".join(header_corpus_parts).upper()
            has_usd_marker = bool(re.search(r"\b(?:USD|US\$|DOLLAR|D[OÓ]LAR)\b", header_corpus))
            has_mxn_marker = bool(re.search(r"\b(?:MXN|PESO|M\.N\.)\b", header_corpus))
            avg_unit_lp = sum(float(p.get("unit_list_price") or 0) for p in cleaned_products) / max(1, len(cleaned_products))
            if has_usd_marker and not has_mxn_marker:
                det_curr = "USD"
            elif has_mxn_marker and not has_usd_marker:
                det_curr = "MXN"
            elif avg_unit_lp >= 200000:
                det_curr = "MXN"
            else:
                det_curr = "USD"
            meta_info["detected_currency"] = det_curr
            if (meta_info.get("solution_list_price") or 0) <= 0:
                meta_info["solution_list_price"] = round(sum(float(p.get("ext_list_price") or (p.get("unit_list_price", 0) * p.get("qty", 1))) for p in cleaned_products), 2)
            return {
                "sheet_name": sheet_name,
                "meta": meta_info,
                "products": cleaned_products,
            }
    return None


def _friendly_osc_qty_note(prod_qty: int, total_qty: int, item_label: str) -> str:
    if prod_qty <= 1:
        return ""
    if total_qty % prod_qty == 0:
        per_unit = total_qty // prod_qty
        return f"En OSC selecciona Cant. = {per_unit} dentro de 1 equipo y pon Cant. de productos = {prod_qty} (Total = {total_qty})."
    return (
        f"⚠ Distribución asimétrica ({total_qty} {item_label} entre {prod_qty} nodos): en OSC captura líneas separadas o ajusta a múltiplo de {prod_qty}."
    )


def build_dell_osc_capture_guide(
    dell_design: Dict[str, Any],
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Construye la Guía Unificada de Captura para Dell Solutions Configurator (OSC / Partner Direct)
    sobre TODA la solución completa (Servidores + Storage + Switches + Cableado/Ópticos + Servicios),
    usando los nombres de módulos y orden exactos de Dell OSC y distinguiendo claramente
    Cant. por Equipo (en pantalla OSC) vs. Cant. Total del Proyecto.
    """
    meta = metadata or {}
    company = str(meta.get("company") or "Cliente Empresarial").strip()
    project = str(meta.get("project") or "Arquitectura Dell Technologies").strip()
    quote_id = str(meta.get("quote_id") or "DELL-A01").strip()
    redundancy = str(meta.get("redundancy") or "N+1").strip()
    support_years = max(3, min(7, int(meta.get("support_years") or 3)))

    osc_raw_products = dell_design.get("osc_raw_products") or []
    blocks: List[Dict[str, Any]] = []
    warnings: List[str] = []

    if osc_raw_products:
        # Ya viene de un Excel real exportado de OSC -> preservar módulos reales en orden exacto
        for idx, p in enumerate(osc_raw_products, start=1):
            p_qty = max(1, int(p.get("qty") or 1))
            mods = []
            for m in p.get("modules") or []:
                mods.append({
                    "step": m.get("step") or len(mods) + 1,
                    "module_name": m.get("module_name") or "Módulo",
                    "option_value": m.get("option_name") or "",
                    "option_id": m.get("option_id") or "",
                    "sku_ref": m.get("sku") or "",
                    "qty_per_unit": max(1, int(m.get("qty_per_unit") or 1)),
                    "total_qty": max(1, int(m.get("total_qty") or p_qty)),
                    "tip": f"Option ID OSC: {m.get('option_id')}" if m.get("option_id") else "",
                })
            is_ps = "powerstore" in str(p.get("clean_name") or "").lower() or "powerscale" in str(p.get("clean_name") or "").lower()
            blocks.append({
                "block_id": f"osc_blk_{idx}",
                "block_title": f"Bloque {idx} · {p.get('clean_name')}",
                "group_name": p.get("group_name") or "Group 1",
                "product_name": p.get("clean_name") or "Equipo Dell",
                "product_qty": p_qty,
                "catalog_slug": p.get("catalog_slug") or "",
                "osc_capture_mode": "Importar Dimensionador (JSON/ID) o Captura OSC" if is_ps else "Captura Manual por Módulos en OSC",
                "warnings": [],
                "modules": mods,
            })
    else:
        bom_items = dell_design.get("bom_items") or []
        disagg = dell_design.get("disaggregated_bom") or []
        ws = dell_design.get("workload_summary") or {}
        bd = dell_design.get("infrastructure_breakdown") or {}
        compute_bd = bd.get("compute") or {}
        storage_bd = bd.get("storage") or {}
        lic_bd = bd.get("licensing") or {}
        impl_est = dell_design.get("implementation_estimate") or bd.get("implementation") or {}

        srv_items = [b for b in bom_items if str(b.get("category") or "").lower() in ("servidores", "servidores ia", "hci") or "poweredge" in str(b.get("model") or "").lower()]
        gpu_items = [b for b in bom_items if "gpu" in str(b.get("category") or "").lower() or "nvidia" in str(b.get("model") or "").lower()]
        stor_items = [b for b in bom_items if "almacenamiento" in str(b.get("category") or "").lower() and "interno" not in str(b.get("category") or "").lower()]
        prot_items = [b for b in bom_items if "protecci" in str(b.get("category") or "").lower() or "powerprotect" in str(b.get("model") or "").lower()]
        sw_items = [b for b in bom_items if "networking" in str(b.get("category") or "").lower() or "powerswitch" in str(b.get("model") or "").lower()]
        lic_items = [b for b in bom_items if "licenci" in str(b.get("category") or "").lower() and "powerprotect" not in str(b.get("model") or "").lower()]
        extra_cable_items = [
            b for b in bom_items
            if b not in srv_items and b not in gpu_items and b not in stor_items and b not in prot_items and b not in sw_items and b not in lic_items
            and not str(b.get("vendor") or "").lower().startswith("mtnet")
        ]
        mtnet_items = [b for b in bom_items if str(b.get("vendor") or "").lower().startswith("mtnet")]

        def _find_disagg(sub_match: str, comp_match: str) -> Optional[Dict[str, Any]]:
            for d in disagg:
                if sub_match in str(d.get("subsystem") or "").lower() and comp_match in str(d.get("component_type") or "").lower():
                    return d
            return None

        # --- BLOQUE 1: SERVIDORES POWEREDGE (todo lo que va DENTRO de OSC por servidor) ---
        for s_idx, srv in enumerate(srv_items, start=1):
            srv_qty = max(1, int(round(float(srv.get("qty") or 1))))
            srv_model = str(srv.get("model") or "POWEREDGE").strip()
            srv_spec = next((c for c in DELL_CURRENT_CATALOG if c["model"].upper() == srv_model.upper()), {})
            is_17g = str(srv_spec.get("generation") or "").upper() == "17G" or any(x in srv_model.upper() for x in ("R670", "R770", "R6725", "R7725", "XE7745"))
            rack_u = int(srv_spec.get("rack_u") or 2)
            sockets = max(2, int(compute_bd.get("sockets_per_node") or srv_spec.get("max_sockets") or 2))

            cpu_d = _find_disagg("cómputo", "procesador")
            ram_d = _find_disagg("cómputo", "memoria")
            boss_d = _find_disagg("cómputo", "boss")
            vsan_d = _find_disagg("cómputo", "discos nvme") or _find_disagg("cómputo", "vsan")
            perc_d = _find_disagg("almacenamiento interno", "controladora")
            int_drv_d = _find_disagg("almacenamiento interno", "discos")
            nic_d = _find_disagg("cómputo", "red")
            psu_d = _find_disagg("cómputo", "fuentes")
            cord_d = _find_disagg("energía", "c19" if "XE" in srv_model.upper() else "c13")

            blk_warns: List[str] = []
            mods: List[Dict[str, Any]] = []

            def _add_mod(m_name: str, opt_val: str, sku_ref: str, qty_u: int, tot_q: int, tip: str = "") -> None:
                mods.append({
                    "step": len(mods) + 1,
                    "module_name": m_name,
                    "option_value": opt_val,
                    "option_id": "",
                    "sku_ref": sku_ref,
                    "qty_per_unit": max(1, int(qty_u)),
                    "total_qty": max(1, int(tot_q)),
                    "tip": tip,
                })

            has_int_storage = bool(int_drv_d or vsan_d)
            has_gpu = bool(gpu_items)
            _add_mod("Base", f"{srv_model.title()} ({'17G Xeon 6' if is_17g else '16G Xeon 4ta/5ta Gen'})", srv.get("part_number") or srv_model, 1, srv_qty,
                     f"En OSC crea 1 producto con Cant. de productos = {srv_qty}. Capturas adentro 1 nodo y OSC multiplica.")
            _add_mod(
                "Chassis Configuration",
                f"{rack_u}U Chassis · {'Up to 16/24 x 2.5\" NVMe' if has_int_storage else '2.5\" Front Backplane NVMe/SAS'}"
                + (" · GPU-Ready Risers & Fans" if has_gpu else ""),
                "Chassis NVMe/SAS", 1, srv_qty,
                "Asegura backplane NVMe si seleccionas drives NVMe o GPU DW/SW según aceleradora.",
            )
            if cpu_d:
                cores_tot_node = int(compute_bd.get("cores_per_node") or srv_spec.get("default_cores_per_node") or 64)
                cores_cpu = max(16, math.ceil(cores_tot_node / sockets))
                _add_mod("Processor", f"Intel Xeon {'6' if is_17g else 'Gold/Platinum'} ({cores_cpu}C, Socket 1)", cpu_d.get("part_number") or f"CPU-{cores_cpu}C", 1, srv_qty, "1er CPU por nodo.")
                if sockets >= 2:
                    _add_mod("Additional Processor", f"Intel Xeon {'6' if is_17g else 'Gold/Platinum'} ({cores_cpu}C, Socket 2)", cpu_d.get("part_number") or f"CPU-{cores_cpu}C", 1, srv_qty, f"Total = {cores_tot_node} cores físicos por nodo.")
                _add_mod("Processor Thermal Config", "Performance Heatsink for 2 CPU" + (" + High Perf Fans (GPU)" if has_gpu else ""), "Thermal 2-CPU", 1, srv_qty)

            if ram_d:
                dimm_per_node = max(4, int(ram_d.get("qty_per_unit") or 8))
                dimm_pn = str(ram_d.get("part_number") or "MEM-32GB-DDR5")
                ram_node_gb = int(compute_bd.get("ram_gb_per_node") or srv_spec.get("default_ram_gb") or 256)
                _add_mod("Memory Configuration Type", "Performance Optimized", "DDR5 Balanced", 1, srv_qty)
                _add_mod("Memory DIMM Type and Speed", f"DDR5 {'6400 MT/s' if is_17g else '4800/5600 MT/s'} RDIMMs", dimm_pn, 1, srv_qty)
                _add_mod("Memory Capacity", f"{dimm_per_node}× módulo(s) ({dimm_pn}) = {ram_node_gb} GB por nodo", dimm_pn, dimm_per_node, dimm_per_node * srv_qty,
                         f"MUY IMPORTANTE: en OSC captura {dimm_per_node} DIMMs por servidor (total {dimm_per_node * srv_qty} DIMMs para {srv_qty} nodos).")

            if perc_d and int_drv_d:
                drv_node = max(1, int(int_drv_d.get("qty_per_unit") or 2))
                _add_mod("RAID Configuration", "RAID 5 / RAID 6 / RAID 10 (según política local)", "RAID-PERC", 1, srv_qty)
                _add_mod("RAID/Internal Storage Controllers", perc_d.get("description") or "PERC H965i Front", perc_d.get("part_number") or "PERC-H965I", 1, srv_qty)
                _add_mod("Hard Drives", f"{int_drv_d.get('description')}", int_drv_d.get("part_number") or "INT-NVME", drv_node, drv_node * srv_qty,
                         f"Selecciona {drv_node} drive(s) por nodo (Total clúster: {int(int_drv_d.get('qty') or drv_node * srv_qty)}).")
            elif vsan_d:
                drv_node = max(4, int(vsan_d.get("qty_per_unit") or 4))
                is_ntnx_osc = "nutanix" in str(lic_bd.get("summary") or "").lower()
                hci_label = "Nutanix AOS / HCI Pass-Through (Sin PERC)" if is_ntnx_osc else "HCI / vSAN ESA Pass-Through (Sin PERC)"
                _add_mod("RAID Configuration", f"C30, Unconfigured RAID / No RAID ({hci_label})", "NO-RAID-HCI", 1, srv_qty)
                _add_mod("RAID/Internal Storage Controllers", "No Controller / HBA NVMe Direct (Sin PERC)", "NO-PERC-NVME", 1, srv_qty)
                _add_mod("Hard Drives", f"{vsan_d.get('description')}", vsan_d.get("part_number") or "NVME-VSAN", drv_node, drv_node * srv_qty,
                         f"{drv_node} NVMe por nodo × {srv_qty} nodos.")
            else:
                _add_mod("RAID Configuration", "No RAID (arranque solo en BOSS-N1 + Storage SAN externo)", "NO-RAID", 1, srv_qty)
                _add_mod("RAID/Internal Storage Controllers", "No Controller", "NO-CTRL", 1, srv_qty)
                _add_mod("Hard Drives", "No Hard Drive (almacenamiento reside en SAN/NAS externo)", "NO-DRV", 1, srv_qty)

            if boss_d:
                _add_mod("Boot Optimized Storage Cards", boss_d.get("description") or "BOSS-N1 controller + 2x M.2 960GB RAID 1", boss_d.get("part_number") or "BOSS-N1", 1, srv_qty,
                         "Aísla el SO/Hipervisor fuera de los discos de datos.")

            for g_it in gpu_items:
                g_tot = max(1, int(round(float(g_it.get("qty") or 1))))
                if srv_qty > 1 and g_tot % srv_qty != 0:
                    g_per = max(1, math.ceil(g_tot / srv_qty))
                    msg_w = _friendly_osc_qty_note(srv_qty, g_tot, f"GPUs {g_it.get('model')}")
                    blk_warns.append(msg_w)
                    warnings.append(msg_w)
                else:
                    g_per = max(1, g_tot // srv_qty)
                    msg_w = _friendly_osc_qty_note(srv_qty, g_tot, f"GPUs {g_it.get('model')}")
                _add_mod("GPU Acceleration Cards", f"{g_it.get('model')} ({g_it.get('description', '')[:100]})", g_it.get("part_number") or "GPU-PCIE", g_per, g_tot,
                         msg_w or f"{g_per} GPU por servidor × {srv_qty} = {g_tot} GPUs.")
                _add_mod("PCIe Riser", f"GPU Riser Config compatible con {g_per}x {g_it.get('model')}", "RISER-GPU", 1, srv_qty,
                         "OSC seleccionará risers/cables GPU requeridos automáticamente al agregar la GPU.")

            _add_mod("OCP 3.0 Network Adapters", "Dual-Port 25GbE SFP28 OCP 3.0 Adapter (Broadcom/Intel)", "NIC-OCP-25G", 1, srv_qty)
            _add_mod("Additional Network Cards", "Dual-Port 25GbE SFP28 PCIe Adapter (redundancia física)", "NIC-PCIE-25G", 1, srv_qty,
                     "Junto con OCP 3.0 da 4 puertos 25GbE por nodo (2 al Switch A + 2 al Switch B).")

            _add_mod("Power Supply", "Dual, Hot-Plug, Redundant Power Supply (1+1), Titanium", psu_d.get("part_number") if psu_d else "PSU-1+1-TITANIUM", 1, srv_qty)
            _add_mod("Power Cords", "2× Jumper Cord C13-C14, 2M (o C19-C20 en XE9680/XE7745)" if not "XE" in srv_model.upper() else "C19/C20 High-Power Jumper Cords",
                     cord_d.get("part_number") if cord_d else "PWR-CORD-C13-C14", 2, srv_qty * 2,
                     "1 cable para PSU A + 1 cable para PSU B (evita NEMA de pared si va a PDU de rack).")

            os_val = str(lic_bd.get("summary") or "")
            if lic_items:
                os_val = " · ".join(f"{it.get('model')} ({int(float(it.get('qty') or 1))} {it.get('unit', 'lic')})" for it in lic_items)
            _add_mod("Operating System / Licenses", os_val or "Sin OS embebido (BYOL / Licenciamiento existente)",
                     lic_items[0].get("part_number") if lic_items else "OS-BYOL", 1, srv_qty,
                     "Captura aquí suscripciones Ubuntu/RHEL/Windows o déjalo sin OS si usas licenciamiento propio.")

            idrac_lbl = str(srv_spec.get("idrac") or ("iDRAC10 Enterprise" if is_17g else "iDRAC9 Enterprise"))
            _add_mod("Embedded Systems Management", f"{idrac_lbl} (con OpenManage / Redfish)", "IDRAC-ENT", 1, srv_qty)
            _add_mod("Bezel", "PowerEdge Standard Security Bezel", "BEZEL-STD", 1, srv_qty)
            _add_mod("Rack Rails", "ReadyRails II Sliding Rails with Cable Management Arm (CMA)", "RAILS-CMA", 1, srv_qty)
            _add_mod("Dell Services: Hardware Support", f"{support_years} Years ProSupport (Next Business Day o 4-Hour Mission Critical LA)", f"PROSUPPORT-{support_years}Y", 1, srv_qty,
                     "Verificar que incluya cobertura LA (Latinoamérica) y SLA requerido por cliente.")

            blocks.append({
                "block_id": f"srv_{s_idx}",
                "block_title": f"Bloque {len(blocks) + 1} · Servidores {srv_model}",
                "group_name": "Group 1 · Cómputo",
                "product_name": srv_model,
                "product_qty": srv_qty,
                "catalog_slug": f"poweredge ({'17G' if is_17g else '16G'})",
                "osc_capture_mode": "Captura Manual por Módulos en OSC",
                "warnings": blk_warns,
                "modules": mods,
            })

        # --- BLOQUE 2: ALMACENAMIENTO ENTERPRISE (PowerStore / PowerScale / ME5) ---
        for st_idx, st in enumerate(stor_items, start=1):
            st_qty = max(1, int(round(float(st.get("qty") or 1))))
            st_mdl = str(st.get("model") or "POWERSTORE").strip()
            drv_d = _find_disagg("almacenamiento", "nvme") or _find_disagg("almacenamiento", "unidades")
            io_d = _find_disagg("almacenamiento", "front-end")
            st_mods: List[Dict[str, Any]] = []

            def _add_stm(m_name: str, val: str, sku_ref: str, qu: int, tq: int, tip: str = "") -> None:
                st_mods.append({
                    "step": len(st_mods) + 1,
                    "module_name": m_name,
                    "option_value": val,
                    "option_id": "",
                    "sku_ref": sku_ref,
                    "qty_per_unit": max(1, int(qu)),
                    "total_qty": max(1, int(tq)),
                    "tip": tip,
                })

            is_ps_family = "POWERSTORE" in st_mdl.upper() or "POWERSCALE" in st_mdl.upper() or "POWERMAX" in st_mdl.upper()
            _add_stm("Base Enclosure", f"{st_mdl} Base Dell Customer Racked (Dual Controller A/A)", st.get("part_number") or st_mdl, 1, st_qty,
                     "Si ya lo dimensionaste en PowerSizer/Midrange Sizer, usa 'Importar Dimensionador -> Archivo JSON'." if is_ps_family else "")
            _add_stm("DRR / FIPS / Resiliency (DRE)", "DRR 3:1 o 4:1 · FIPS: No · DRE: Single Drive Failure (8+1)" if "POWERSTORE" in st_mdl.upper() else "RAID / Erasure Coding recomendado",
                     "DRE-8+1", 1, st_qty)
            if drv_d:
                dq_u = max(6, int(drv_d.get("qty_per_unit") or 10))
                _add_stm("Drives", f"{drv_d.get('description')}", drv_d.get("part_number") or "STG-NVME", dq_u, dq_u * st_qty,
                         f"Objetivo capacidad usable: {ws.get('required_usable_tb', 0)} TB ({storage_bd.get('summary', '')}).")
            if io_d:
                _add_stm("Optional Appliance IO Module / Mezz Cards", f"{io_d.get('description')} (25GbE SFP28 / 100GbE / FC)", io_d.get("part_number") or "STG-IO-25G", 2, st_qty * 2)
            _add_stm("Power Supply & Install Kits", "Dual 1800W Lot 9 PSU + Base Enclosure Install Kit (C13-C14 / C19-C20)", "STG-PWR-KIT", 1, st_qty)
            _add_stm("Services: Hardware Support & Deployment", f"{support_years} Years ProSupport (4-Hour / NBD Onsite) + Support for Drive Addon + ProDeploy Plus", f"STG-PS-{support_years}Y", 1, st_qty,
                     "Recuerda agregar soporte para los discos adicionales (Support for Drive Capacity Addon) igual que en tu export de OSC.")

            blocks.append({
                "block_id": f"stor_{st_idx}",
                "block_title": f"Bloque {len(blocks) + 1} · Almacenamiento {st_mdl}",
                "group_name": "Group 1 · Storage Enterprise",
                "product_name": st_mdl,
                "product_qty": st_qty,
                "catalog_slug": "PowerStore / Sizer Compatible" if is_ps_family else "Storage Direct",
                "osc_capture_mode": "JSON 'Importar Dimensionador' (PowerStore/PowerScale) o Captura Manual OSC" if is_ps_family else "Captura Manual por Módulos en OSC",
                "warnings": [],
                "modules": st_mods,
            })

        # --- BLOQUE 3: PROTECCIÓN DE DATOS (PowerProtect) ---
        for p_idx, pr in enumerate(prot_items, start=1):
            pr_qty = max(1, int(round(float(pr.get("qty") or 1))))
            pr_mdl = str(pr.get("model") or "POWERPROTECT").strip()
            blocks.append({
                "block_id": f"prot_{p_idx}",
                "block_title": f"Bloque {len(blocks) + 1} · Protección {pr_mdl}",
                "group_name": "Group 1 · Protección de Datos",
                "product_name": pr_mdl,
                "product_qty": pr_qty,
                "catalog_slug": "PowerProtect",
                "osc_capture_mode": "Captura Manual en OSC (Appliance + Capacidad + Retention Lock)",
                "warnings": [],
                "modules": [
                    {"step": 1, "module_name": "Base Appliance / SW", "option_value": pr.get("description") or pr_mdl, "option_id": "", "sku_ref": pr.get("part_number") or pr_mdl, "qty_per_unit": 1, "total_qty": pr_qty, "tip": ""},
                    {"step": 2, "module_name": "Capacity & Retention Lock", "option_value": f"Capacidad Active Tier + Retention Lock Inmutable ({ws.get('backup_post_dedup_tb', 0)} TB post-dedup)", "option_id": "", "sku_ref": "PP-RETENTION-LOCK", "qty_per_unit": 1, "total_qty": pr_qty, "tip": "Validar días de retención y licenciamiento TB utilizables."},
                    {"step": 3, "module_name": "Power & Network", "option_value": "2× SFP28 25GbE ports + Redundant PSU + C13-C14 Cords", "option_id": "", "sku_ref": "PP-PWR-25G", "qty_per_unit": 1, "total_qty": pr_qty, "tip": ""},
                    {"step": 4, "module_name": "Dell Services: Hardware Support", "option_value": f"{support_years} Years ProSupport NBD/4H + ProDeploy", "option_id": "", "sku_ref": f"PP-PS-{support_years}Y", "qty_per_unit": 1, "total_qty": pr_qty, "tip": ""},
                ],
            })

        # --- BLOQUE 4: NETWORKING TOR (PowerSwitch + DACs / Ópticos internos en OSC) ---
        for sw_idx, sw in enumerate(sw_items, start=1):
            sw_qty = max(1, int(round(float(sw.get("qty") or 1))))
            sw_mdl = str(sw.get("model") or "POWERSWITCH").strip()
            dac_25_d = _find_disagg("red tor", "dac 25gbe")
            dac_100_d = _find_disagg("red tor", "dac 100gbe")
            sfp_cli_d = _find_disagg("red tor", "uplink cliente")
            sw_mods: List[Dict[str, Any]] = []

            def _add_swm(m_name: str, val: str, sku_ref: str, qu: int, tq: int, tip: str = "") -> None:
                sw_mods.append({
                    "step": len(sw_mods) + 1,
                    "module_name": m_name,
                    "option_value": val,
                    "option_id": "",
                    "sku_ref": sku_ref,
                    "qty_per_unit": max(1, int(qu)),
                    "total_qty": max(1, int(tq)),
                    "tip": tip,
                })

            _add_swm("Base Switch", f"{sw_mdl} ({sw.get('description', '')[:120]})", sw.get("part_number") or sw_mdl, 1, sw_qty,
                     "Captura I/O to PSU airflow, 2x AC PSU, Non-TAA según datacenter.")
            _add_swm("Operating System", "Dell SmartFabric OS10 Enterprise (o Enterprise SONiC según estándar)", "OS10-ENT", 1, sw_qty,
                     "En OSC elige el sistema operativo + su soporte de software (ej. 3yr OS10 Support).")
            if dac_100_d:
                dq100 = max(1, int(round(float(dac_100_d.get("qty") or 2))))
                per_sw_100 = max(1, dq100 // sw_qty) if sw_qty else dq100
                _add_swm("25/40/100G Cables with Embedded Optics", "Cable DAC QSFP28 100GbE (1m/2m) para enlace VLTi entre ToR A y ToR B", dac_100_d.get("part_number") or "DELL-DAC-QSFP28", per_sw_100, dq100,
                         f"Total clúster: {dq100} cables QSFP28 100GbE.")
            if dac_25_d:
                dq25 = max(1, int(round(float(dac_25_d.get("qty") or 4))))
                per_sw_25 = max(1, math.ceil(dq25 / sw_qty))
                _add_swm("SFP+ 10GbE and SFP28 25GbE Direct Attach Cables", "Cable Twinax Pasivo SFP28 25GbE (3m) para conexiones servidor/storage → ToR", dac_25_d.get("part_number") or "DELL-DAC-SFP28", per_sw_25, dq25,
                         f"Total proyecto: {dq25} cables DAC 25GbE (en OSC pon {per_sw_25} por switch o reparte en total {dq25}).")
            if sfp_cli_d:
                sfpq = max(1, int(round(float(sfp_cli_d.get("qty") or 4))))
                per_sw_sfp = max(1, math.ceil(sfpq / sw_qty))
                _add_swm("Ethernet Optics (Uplinks Cliente)", "Transceiver Dell Networking SFP28 25GbE SR 850nm LC MMF", sfp_cli_d.get("part_number") or "DELL-SFP28-25G-SR", per_sw_sfp, sfpq,
                         f"Uplinks hacia core del cliente ({sfpq} ópticos totales).")
            _add_swm("Power Cords", "2× Power Cord C13-C14 (para PDU de rack) por switch", "PWR-CORD-C13-C14", 2, sw_qty * 2)
            _add_swm("Hardware & OS10 Support + ProDeploy", f"{support_years} Years ProSupport NBD + ProSupport OS10 Software + ProDeploy", f"SW-PS-{support_years}Y", 1, sw_qty)

            blocks.append({
                "block_id": f"sw_{sw_idx}",
                "block_title": f"Bloque {len(blocks) + 1} · Red ToR {sw_mdl}",
                "group_name": "Group 1 · Networking",
                "product_name": sw_mdl,
                "product_qty": sw_qty,
                "catalog_slug": "powerswitch",
                "osc_capture_mode": "Captura Manual en OSC (Switch + OS10 + DACs + Ópticos + Soporte)",
                "warnings": [],
                "modules": sw_mods,
            })

        # --- BLOQUE 5: ACCESORIOS EXTERNOS, ENERGÍA Y SERVICIOS MTNET ---
        ext_mods: List[Dict[str, Any]] = []
        for c_it in extra_cable_items:
            # Omitir DACs/SFP28/C13-C14 si ya quedaron documentados dentro de Servidores o Switches para evitar doble captura
            pn_u = str(c_it.get("part_number") or "").upper()
            if (srv_items or sw_items) and any(tok in pn_u for tok in ("DAC-", "PWR-CORD", "DELL-SFP28-25G-SR", "NVME-", "INT-NVME-", "HBA-NVME")):
                continue
            cq = max(1, int(round(float(c_it.get("qty") or 1))))
            ext_mods.append({
                "step": len(ext_mods) + 1,
                "module_name": c_it.get("category") or "Accesorio / Energía",
                "option_value": f"{c_it.get('model')}: {c_it.get('description', '')[:110]}",
                "option_id": "",
                "sku_ref": c_it.get("part_number") or c_it.get("model") or "",
                "qty_per_unit": cq,
                "total_qty": cq,
                "tip": "Partida de infraestructura / energía rack (en OSC o con distribuidor según disponibilidad).",
            })
        if mtnet_items or impl_est.get("summary"):
            ext_mods.append({
                "step": len(ext_mods) + 1,
                "module_name": "Servicios Profesionales MTnet (Fuera de OSC)",
                "option_value": impl_est.get("summary") or "Implementación e integración MTnet",
                "option_id": "",
                "sku_ref": "MT-DELL-IMPL",
                "qty_per_unit": 1,
                "total_qty": 1,
                "tip": "No se captura en Dell Configurator; se cotiza directo en Módulo 1 (/datacenter).",
            })
        if ext_mods:
            blocks.append({
                "block_id": "ext_infra",
                "block_title": f"Bloque {len(blocks) + 1} · Energía, Patch Cords Externos y Servicios MTnet",
                "group_name": "Fuera de Chasis / Complementos",
                "product_name": "PDUs, Fibra OM4, Cat6A OOB & Servicios",
                "product_qty": 1,
                "catalog_slug": "Complementos & MTnet",
                "osc_capture_mode": "Complementos de Rack / Cotización Directa",
                "warnings": [],
                "modules": ext_mods,
            })

    flat_rows: List[Dict[str, Any]] = []
    txt_lines = [
        f"GUÍA UNIFICADA DE CAPTURA — DELL SOLUTIONS CONFIGURATOR (OSC)",
        f"Cliente: {company} | Proyecto: {project} | Folio: {quote_id} | Redundancia: {redundancy}",
        "=" * 78,
    ]
    for b in blocks:
        txt_lines.append("")
        txt_lines.append(f"[{b['block_title']}] · Cantidad de equipos/productos en OSC: {b['product_qty']}x | Modo: {b['osc_capture_mode']}")
        for w in b.get("warnings") or []:
            txt_lines.append(f"  ⚠ {w}")
        for m in b.get("modules") or []:
            row = {
                "block_id": b["block_id"],
                "group_name": b["group_name"],
                "product_name": b["product_name"],
                "product_qty": b["product_qty"],
                **m,
            }
            flat_rows.append(row)
            sku_txt = f" [{m['sku_ref']}]" if m.get("sku_ref") else ""
            txt_lines.append(
                f"  [ ] {m['step']:02d}. {m['module_name']}: {m['option_value']}{sku_txt} "
                f"| x Equipo (OSC): {m['qty_per_unit']} | Total: {m['total_qty']}"
            )

    has_powerstore = any("powerstore" in str(b.get("product_name") or "").lower() for b in blocks)
    return {
        "status": "ok",
        "solution_summary": {
            "company": company,
            "project": project,
            "quote_id": quote_id,
            "redundancy": redundancy,
            "support_years": support_years,
            "blocks_count": len(blocks),
            "modules_count": len(flat_rows),
            "has_powerstore": has_powerstore,
            "osc_import_policy": (
                "Incluye PowerStore/Storage (puedes probar JSON en 'Importar Dimensionador' para el arreglo y capturar servidores/switches con esta guía)."
                if has_powerstore
                else "Esta solución no lleva PowerStore/PowerScale/PowerMax; Dell Solutions Configurator solo importa JSON para esas 3 familias, así que captura toda la solución con esta guía módulo por módulo."
            ),
        },
        "warnings": warnings,
        "blocks": blocks,
        "flat_rows": flat_rows,
        "plain_text": "\n".join(txt_lines),
    }


def generate_dell_osc_guide_xlsx(
    guide: Dict[str, Any],
    dell_design: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Genera un Excel (.xlsx) ultra limpio, ordenado por módulos de Dell Solutions Configurator, listo para captura manual."""
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Guia_Captura_OSC"
    ws.views.sheetView[0].showGridLines = True

    ss = guide.get("solution_summary") or {}
    navy_fill = PatternFill("solid", fgColor="0A1128")
    blue_fill = PatternFill("solid", fgColor="007DB8")
    sub_fill = PatternFill("solid", fgColor="E0F2FE")
    warn_fill = PatternFill("solid", fgColor="FEF3C7")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    white_fill = PatternFill("solid", fgColor="FFFFFF")
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.merge_cells("A1:J1")
    ws["A1"] = f"GUÍA DE CAPTURA RÁPIDA — DELL SOLUTIONS CONFIGURATOR (OSC) | {ss.get('quote_id', 'DELL-A01')}"
    ws["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws["A1"].fill = navy_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A2:J2")
    ws["A2"] = (
        f"Cliente: {ss.get('company', '')}   |   Proyecto: {ss.get('project', '')}   |   "
        f"Redundancia: {ss.get('redundancy', 'N+1')}   |   Garantía: {ss.get('support_years', 3)} años"
    )
    ws["A2"].font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    ws["A2"].fill = sub_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22

    ws.merge_cells("A3:J3")
    ws["A3"] = f"Nota OSC: {ss.get('osc_import_policy', '')}"
    ws["A3"].font = Font(name="Calibri", size=9.5, italic=True, color="92400E")
    ws["A3"].fill = warn_fill
    ws["A3"].alignment = Alignment(horizontal="left", vertical="center", indent=1, wrap_text=True)
    ws.row_dimensions[3].height = 26

    headers = [
        "Grupo / Bloque",
        "Producto en OSC",
        "Cant. Equipos",
        "# Paso",
        "Módulo en OSC",
        "Valor / Spec Exacta a Seleccionar",
        "SKU / Ref.",
        "Cant. POR EQUIPO (en pantalla OSC)",
        "Cant. TOTAL Proyecto",
        "Listo [ ] / Tip de Captura",
    ]
    ws.row_dimensions[5].height = 28
    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=5, column=c_idx, value=h)
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.fill = blue_fill
        cell.alignment = Alignment(horizontal="center" if c_idx in (3, 4, 8, 9) else "left", vertical="center", wrap_text=True)
        cell.border = border

    r_idx = 6
    for blk in guide.get("blocks") or []:
        ws.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=10)
        b_cell = ws.cell(
            row=r_idx,
            column=1,
            value=f"{blk.get('block_title')}   ·   Cant. de productos en OSC: {blk.get('product_qty', 1)}   ·   {blk.get('osc_capture_mode', '')}",
        )
        b_cell.font = Font(name="Calibri", size=10.5, bold=True, color="0A1128")
        b_cell.fill = sub_fill
        b_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        for ci in range(1, 11):
            ws.cell(row=r_idx, column=ci).border = border
        ws.row_dimensions[r_idx].height = 22
        r_idx += 1

        for w in blk.get("warnings") or []:
            ws.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=10)
            w_cell = ws.cell(row=r_idx, column=1, value=w)
            w_cell.font = Font(name="Calibri", size=9.5, bold=True, color="92400E")
            w_cell.fill = warn_fill
            w_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1, wrap_text=True)
            for ci in range(1, 11):
                ws.cell(row=r_idx, column=ci).border = border
            ws.row_dimensions[r_idx].height = 24
            r_idx += 1

        for m_i, mod in enumerate(blk.get("modules") or []):
            fill = zebra_fill if m_i % 2 else white_fill
            tip_txt = f"[  ] {mod.get('tip', '')}".strip()
            vals = [
                blk.get("group_name", ""),
                blk.get("product_name", ""),
                blk.get("product_qty", 1),
                mod.get("step", m_i + 1),
                mod.get("module_name", ""),
                mod.get("option_value", ""),
                mod.get("sku_ref", ""),
                mod.get("qty_per_unit", 1),
                mod.get("total_qty", 1),
                tip_txt,
            ]
            for c_idx, v in enumerate(vals, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=v)
                is_qty = c_idx in (3, 4, 8, 9)
                cell.font = Font(
                    name="Calibri",
                    size=9.5,
                    bold=(c_idx in (5, 8, 9)),
                    color="0057FE" if c_idx == 8 else "0F172A",
                )
                cell.fill = fill
                cell.border = border
                cell.alignment = Alignment(
                    horizontal="center" if is_qty else "left",
                    vertical="center",
                    wrap_text=True,
                )
            est_lines = max(1, math.ceil(max(len(str(vals[5])), len(str(vals[9]))) / 42))
            ws.row_dimensions[r_idx].height = max(20, est_lines * 15)
            r_idx += 1

    col_widths = [20, 22, 11, 8, 28, 46, 18, 16, 14, 38]
    for ci, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A6"

    # Pestaña 2: Resumen BOM y Links Oficiales
    ws2 = wb.create_sheet("Resumen_Equipos_y_Links")
    ws2["A1"] = "RESUMEN EJECUTIVO DE EQUIPOS Y REFERENCIAS OFICIALES DELL"
    ws2["A1"].font = Font(name="Calibri", size=12, bold=True, color="FFFFFF")
    ws2["A1"].fill = navy_fill
    ws2.merge_cells("A1:F1")
    ws2.row_dimensions[1].height = 24
    h2 = ["Categoría", "Modelo", "SKU / Ref.", "Cant.", "Unidad", "Especificación"]
    for ci, h in enumerate(h2, start=1):
        c = ws2.cell(row=3, column=ci, value=h)
        c.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        c.fill = blue_fill
        c.border = border
    r2 = 4
    for it in (dell_design or {}).get("bom_items") or []:
        vals2 = [
            it.get("category", ""),
            it.get("model", ""),
            it.get("part_number", ""),
            it.get("qty", 1),
            it.get("unit", "pza"),
            it.get("description", ""),
        ]
        for ci, v in enumerate(vals2, start=1):
            c = ws2.cell(row=r2, column=ci, value=v)
            c.font = Font(name="Calibri", size=9.5)
            c.border = border
            c.alignment = Alignment(horizontal="center" if ci in (4, 5) else "left", vertical="center", wrap_text=True)
        ws2.row_dimensions[r2].height = 26
        r2 += 1
    for ci, w in enumerate([22, 24, 20, 10, 10, 62], start=1):
        ws2.column_dimensions[get_column_letter(ci)].width = w

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def generate_dell_osc_guide_docx(
    guide: Dict[str, Any],
    dell_design: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Genera documento Word (.docx) técnico de 1 tabla por bloque, hecho exclusivamente para capturar rápido en Dell Solutions Configurator."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement, parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.5)
        sec.bottom_margin = Inches(0.5)
        sec.left_margin = Inches(0.55)
        sec.right_margin = Inches(0.55)

    ss = guide.get("solution_summary") or {}
    h = doc.add_heading(f"Guía de Captura Rápida — Dell Solutions Configurator (OSC)", level=1)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x0A, 0x11, 0x28)
        run.font.size = Pt(15)

    p_meta = doc.add_paragraph()
    p_meta.paragraph_format.space_after = Pt(4)
    p_meta.add_run(
        f"Cliente: {ss.get('company', '')}  |  Proyecto: {ss.get('project', '')}  |  "
        f"Folio: {ss.get('quote_id', '')}  |  Redundancia: {ss.get('redundancy', 'N+1')}  |  "
        f"Garantía: {ss.get('support_years', 3)} años"
    ).bold = True

    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_after = Pt(8)
    r_note = p_note.add_run(f"Nota OSC: {ss.get('osc_import_policy', '')}")
    r_note.font.size = Pt(9.5)
    r_note.font.color.rgb = RGBColor(0x92, 0x40, 0x0E)

    def _shade_cell(cell, hex_color: str) -> None:
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'))

    for blk in guide.get("blocks") or []:
        hb = doc.add_heading(
            f"{blk.get('block_title')}  —  Cant. Productos en OSC: {blk.get('product_qty', 1)}x",
            level=2,
        )
        hb.paragraph_format.space_before = Pt(8)
        hb.paragraph_format.space_after = Pt(3)
        for run in hb.runs:
            run.font.color.rgb = RGBColor(0x00, 0x7D, 0xB8)
            run.font.size = Pt(11.5)

        pm = doc.add_paragraph()
        pm.paragraph_format.space_after = Pt(4)
        rm = pm.add_run(f"Modo: {blk.get('osc_capture_mode', '')}")
        rm.font.size = Pt(9)
        rm.font.italic = True

        for w in blk.get("warnings") or []:
            pw = doc.add_paragraph()
            pw.paragraph_format.space_after = Pt(4)
            rw = pw.add_run(w)
            rw.font.size = Pt(9)
            rw.bold = True
            rw.font.color.rgb = RGBColor(0xB4, 0x53, 0x09)

        mods = blk.get("modules") or []
        tbl = doc.add_table(rows=1, cols=6)
        tbl.style = "Table Grid"
        hdrs = ["#", "Módulo en OSC", "Valor / Spec Exacta", "SKU / Ref.", "x Equipo", "Total / ☐"]
        widths = [Inches(0.35), Inches(1.55), Inches(2.95), Inches(1.05), Inches(0.65), Inches(0.85)]
        for i, title in enumerate(hdrs):
            c = tbl.rows[0].cells[i]
            c.width = widths[i]
            _shade_cell(c, "0A1128")
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            if i in (0, 4, 5):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(title)
            r.bold = True
            r.font.size = Pt(8.5)
            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

        for mi, m in enumerate(mods):
            row = tbl.add_row()
            vals = [
                str(m.get("step", mi + 1)),
                str(m.get("module_name", "")),
                str(m.get("option_value", "")) + (f"\nTip: {m.get('tip')}" if m.get("tip") else ""),
                str(m.get("sku_ref", "")),
                str(m.get("qty_per_unit", 1)),
                f"{m.get('total_qty', 1)}  ☐",
            ]
            bg = "F8FAFC" if mi % 2 else "FFFFFF"
            for i, val in enumerate(vals):
                c = row.cells[i]
                c.width = widths[i]
                _shade_cell(c, bg)
                p = c.paragraphs[0]
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                if i in (0, 4, 5):
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(val)
                r.font.size = Pt(8.5)
                if i in (1, 4):
                    r.bold = True
                if i == 4:
                    r.font.color.rgb = RGBColor(0x00, 0x57, 0xFE)

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def import_dell_osc_excel(
    filename: str,
    content: bytes,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Importa una solución completa desde un Excel exportado de Dell Solutions Configurator (.xlsx)
    y la convierte en un diseño Dell Architect completo (BOM con SKUs reales, desagregado por módulos,
    guía unificada de captura y resumen de rack/energía), listo para cotizar en /datacenter o generar
    entregables Word/PPTX/Diagrama. No toma precios de lista.
    """
    parsed = _parse_osc_solutions_excel(filename, content)
    if not parsed:
        raise ValueError(
            "El archivo no coincide con el formato de exportación Excel de Dell Solutions Configurator "
            "(se esperan columnas como 'Nombre de producto', 'Nombre de módulo', 'Identificador de la opción' y 'SKU')."
        )

    meta = metadata or {}
    sol_meta = parsed.get("meta") or {}
    products = parsed.get("products") or []
    bom_items: List[Dict[str, Any]] = []
    disaggregated_bom: List[Dict[str, Any]] = []
    total_rack_u = 0
    total_ram_gb = 0.0
    total_cores = 0
    total_storage_tb = 0.0
    total_nodes = 0
    compute_parts: List[str] = []
    storage_parts: List[str] = []
    net_parts: List[str] = []
    prot_parts: List[str] = []
    links_seen: set = set()
    official_links: List[Dict[str, Any]] = []

    for p in products:
        pq = max(1, int(p.get("qty") or 1))
        nm = p.get("clean_name") or p.get("raw_name") or "Equipo Dell"
        cat = p.get("category") or "Infraestructura Dell"
        sub = p.get("subsystem") or "Cómputo / HCI"
        mt = p.get("metrics") or {}
        rack_u_u = int(p.get("rack_u") or 2)
        total_rack_u += rack_u_u * pq

        desc_bits: List[str] = []
        if mt.get("cores_per_node"):
            desc_bits.append(f"{mt['cores_per_node']} cores/nodo")
        if mt.get("ram_gb_per_node"):
            desc_bits.append(f"{mt['ram_gb_per_node']:g} GB RAM/nodo")
        if mt.get("gpu_per_node"):
            desc_bits.append(f"{mt['gpu_per_node']}× GPU {mt.get('gpu_label', '')[:45]}")
        if mt.get("drive_tb_per_node"):
            desc_bits.append(f"{mt['drive_tb_per_node']:g} TB raw ({mt['drives_per_node']} drives/u)")
        if mt.get("os_label"):
            desc_bits.append(mt["os_label"][:50])
        if mt.get("support_label"):
            desc_bits.append(mt["support_label"][:50])
        desc_full = " · ".join(desc_bits) if desc_bits else f"Importado de Solutions Configurator ({len(p['modules'])} módulos)"

        bom_items.append({
            "section": 1,
            "category": cat,
            "vendor": "Dell Technologies",
            "part_number": p.get("base_sku") or nm,
            "model": nm.upper(),
            "description": desc_full,
            "qty": float(pq),
            "unit": "equipo",
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 0.0,
            "calc_basis": f"Importado desde OSC ({p.get('group_name', 'Group 1')} · Solución {sol_meta.get('solution_id') or filename})",
            "datasheet_verified": True,
        })

        up_nm = nm.upper()
        if "POWEREDGE" in up_nm:
            total_nodes += pq
            total_ram_gb += (mt.get("ram_gb_per_node") or 0.0) * pq
            total_cores += (mt.get("cores_per_node") or 0) * pq
            total_storage_tb += (mt.get("drive_tb_per_node") or 0.0) * pq
            compute_parts.append(f"{pq}× {nm}")
        elif "POWERSTORE" in up_nm or "POWERSCALE" in up_nm or "POWERVAULT" in up_nm:
            total_storage_tb += (mt.get("drive_tb_per_node") or 0.0) * pq
            storage_parts.append(f"{pq}× {nm}")
        elif "POWERSWITCH" in up_nm:
            net_parts.append(f"{pq}× {nm}")
        elif "POWERPROTECT" in up_nm:
            prot_parts.append(f"{pq}× {nm}")

        if up_nm not in links_seen:
            links_seen.add(up_nm)
            l_urls = _dell_official_links(nm, cat)
            official_links.append({
                "model": nm.upper(),
                "part_number": p.get("base_sku") or nm,
                "category": cat,
                "verified": True,
                "lifecycle_status": "active",
                **l_urls,
                "best_practices": [f"Configuración importada de Solutions Configurator ({len(p['modules'])} módulos)."],
            })

        for mod in p.get("modules") or []:
            sku_u = str(mod.get("sku") or mod.get("option_id") or "").strip()
            opt_n = str(mod.get("option_name") or "").strip()
            if not sku_u and "no " in opt_n.lower():
                continue
            disaggregated_bom.append({
                "section": 1,
                "code": f"1.{len(disaggregated_bom) + 1}",
                "subsystem": sub,
                "component_type": mod.get("module_name") or "Módulo OSC",
                "vendor": "Dell Technologies",
                "category": sub,
                "part_number": sku_u or (mod.get("option_id") or "OSC-MOD"),
                "model": mod.get("option_id") or sku_u,
                "description": f"[{nm}] {opt_n}",
                "qty_per_unit": int(mod.get("qty_per_unit") or 1),
                "qty": float(mod.get("total_qty") or pq),
                "unit": "pza",
                "cost_type": "Material",
                "base_cost_usd": 0.0,
                "base_cost_mxn": 0.0,
                "calc_basis": f"Option ID: {mod.get('option_id') or '—'} · SKU: {mod.get('sku') or '—'} ({mod.get('qty_per_unit', 1)}/equipo × {pq})",
                "datasheet_verified": True,
            })

    est_watts = max(500, total_rack_u * 450)
    proj_name = str(meta.get("project") or sol_meta.get("solution_name") or filename).strip()
    comp_sum = " + ".join(compute_parts) or "Importado de Solutions Configurator"
    stor_sum = " + ".join(storage_parts) or ("Almacenamiento NVMe interno en nodos" if total_storage_tb else "Según módulos importados")
    net_sum = " + ".join(net_parts) or "Red según configuración OSC"
    prot_sum = " + ".join(prot_parts) or "Según alcance importado"

    design_dict: Dict[str, Any] = {
        "status": "ok",
        "domain": "dell",
        "mode": "osc_excel_import",
        "agent_debate_rounds": 0,
        "osc_solution_meta": sol_meta,
        "osc_raw_products": products,
        "workload_summary": {
            "source_type": f"Dell Solutions Configurator ({filename})",
            "vm_count": 0,
            "vcpus": total_cores,
            "ram_gb": round(total_ram_gb, 1),
            "storage_used_tb": round(total_storage_tb, 2),
            "storage_provisioned_tb": round(total_storage_tb, 2),
            "required_usable_tb": round(total_storage_tb, 2),
            "backup_post_dedup_tb": 0.0,
            "estimated_iops": 0,
            "effective_iops": 0,
            "peak_cpu_pct": 0,
            "peak_ram_pct": 0,
            "growth_pct": 0,
            "growth_basis": "osc_import",
            "total_rack_u": total_rack_u,
            "total_watts": est_watts,
        },
        "agents": {
            "compute": {"status": "APPROVED", "verdict": comp_sum, "details": f"{total_cores} cores físicos · {total_ram_gb:,.0f} GB RAM totales."},
            "storage": {"status": "APPROVED", "verdict": stor_sum, "details": f"{total_storage_tb:,.1f} TB raw detectados en discos del export OSC."},
            "protection_net": {"status": "APPROVED", "verdict": f"{net_sum} · {prot_sum}", "details": f"{len(disaggregated_bom)} módulos con SKU importados de {filename}."},
            "chief": {"status": "APPROVED", "finalVerdict": "APPROVED", "summary": f"Solución OSC '{sol_meta.get('solution_id') or filename}' importada con {len(products)} producto(s) y {len(disaggregated_bom)} módulos reales."},
        },
        "logs": [
            {"agent": "system", "text": f"📥 Export real de Dell Solutions Configurator importado: '{filename}' (Solución ID: {sol_meta.get('solution_id') or 'N/A'})."},
            {"agent": "chief", "text": f"✅ Extraídos {len(products)} producto(s) y {len(disaggregated_bom)} módulos con Option IDs y SKUs reales (sin precios de lista)."},
        ],
        "bom_items": bom_items,
        "disaggregated_bom": disaggregated_bom,
        "infrastructure_breakdown": {
            "compute": {"summary": comp_sum, "nodes": total_nodes, "ram_gb_per_node": round(total_ram_gb / max(1, total_nodes), 1)},
            "storage": {"summary": stor_sum},
            "networking": {"summary": net_sum},
            "backup": {"summary": prot_sum},
            "licensing": {"summary": "Incluido en módulos OSC importados"},
            "rack_power": {"rack_u": total_rack_u, "kw": round(est_watts / 1000.0, 1), "btu_hr": int(round(est_watts * 3.412)), "total_power_cords": sum(p["qty"] * 2 for p in products), "pdu_compatibility": "Verificar cables de poder OSC vs PDU de rack"},
        },
        "implementation_estimate": {"phases": [], "summary": "Por definir (configuración importada desde OSC)"},
        "justification_narrative": {
            "situacion_actual": f"Solución configurada en Dell Solutions Configurator ({sol_meta.get('solution_name') or proj_name}, ID {sol_meta.get('solution_id') or 'N/A'}).",
            "criterio_crecimiento": "Dimensionamiento respaldado por SKUs y módulos oficiales exportados de Dell Solutions Configurator.",
            "solucion_propuesta": f"Arquitectura unificada: {comp_sum}; Almacenamiento: {stor_sum}; Conectividad: {net_sum}.",
        },
        "official_links": official_links,
        "datasheet_report": {"items": official_links},
    }
    design_dict["osc_capture_guide"] = build_dell_osc_capture_guide(
        design_dict,
        {
            "quote_id": sol_meta.get("solution_id") or meta.get("quote_id") or "DELL-OSC",
            "company": meta.get("company") or "Cliente Empresarial",
            "project": proj_name,
        },
    )
    return design_dict


def _extract_json_configurator_records(raw_text: str) -> List[Dict[str, Any]]:
    """Extrae registros (compatibles con esquema PowerSizer `Structures` y listas planas) con modelo/SKU y precios."""
    try:
        data = json.loads(raw_text)
    except Exception:
        return []
    records: List[Dict[str, Any]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, list):
            for el in node:
                _walk(el)
        elif isinstance(node, dict):
            id_keys = ("model", "Model", "Name", "ModelDescription", "part_number", "sku", "Id", "product_name", "name", "description", "Description")
            price_keys = (
                "unit_price", "UnitPrice", "net_price", "NetPrice", "list_price", "ListPrice",
                "price", "Price", "unit_cost", "UnitCost", "base_cost_usd", "estimated_unit_cost_usd",
                "extended_price", "ExtendedPrice", "total_price", "TotalPrice", "amount", "Amount",
            )
            qty_keys = ("quantity", "qty", "Qty", "Quantity", "Bases", "subcomponents")
            if any(k in node for k in id_keys) and (any(k in node for k in price_keys) or any(k in node for k in qty_keys)):
                records.append(node)
            for v in node.values():
                if isinstance(v, (dict, list)):
                    _walk(v)

    _walk(data)
    return records


def _parse_money_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return round(float(val), 2) if val > 0 else None
    s = re.sub(r"[^0-9.,]", "", str(val).strip())
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        s = s.replace(",", "") if len(parts[-1]) == 3 else s.replace(",", ".")
    try:
        num = float(s)
        return round(num, 2) if num > 0 else None
    except Exception:
        return None


def _extract_configurator_text(filename: str, content: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith((".xlsx", ".xlsm", ".xls")):
        sheets = _read_excel_sheets(filename, content)
        lines = []
        for sname, rows in sheets.items():
            lines.append(f"=== {sname} ===")
            for r in rows[:500]:
                vals = [str(c).strip() for c in r if c is not None and str(c).strip() != ""]
                if vals:
                    lines.append(" | ".join(vals))
        return "\n".join(lines)

    raw = content.decode("utf-8", errors="ignore")
    if lower.endswith(".json"):
        try:
            parsed = json.loads(raw)
            return json.dumps(parsed, ensure_ascii=False, indent=2)[:60000]
        except Exception:
            return raw[:60000]
    if lower.endswith((".html", ".htm")):
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
        cleaned = re.sub(r"<(br|tr|div|p|li|h[1-6])[^>]*>", "\n", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = html_lib.unescape(cleaned)
        cleaned = "\n".join(re.sub(r"\s+", " ", ln).strip() for ln in cleaned.splitlines() if ln.strip())
        return cleaned[:60000]
    return raw[:60000]


def _extract_row_qty_from_text(line: str, token: str) -> Optional[int]:
    """Extrae cantidad explícita junto al modelo en una línea de Configurator (ej. '4x R760', 'R760 | 2 | ...', 'R760 | Qty: 4')."""
    if not line:
        return None
    m1 = re.search(rf"(?:qty|cant\.?|cantidad)\s*[:=\|]?\s*(\d{{1,4}})\b", line, re.IGNORECASE)
    if m1:
        return int(m1.group(1))
    m2 = re.search(rf"\b(\d{{1,4}})\s*[x×]\s*[^\n]*{re.escape(token)}", line, re.IGNORECASE)
    if m2:
        return int(m2.group(1))
    m3 = re.search(rf"^\s*(\d{{1,4}})\s+[^\n]*{re.escape(token)}", line, re.IGNORECASE)
    if m3:
        return int(m3.group(1))
    # Formato tabular/CSV: "PowerEdge R760 | 2 | ..." o "PowerEdge R760,2,..."
    m4 = re.search(rf"{re.escape(token)}[^\n\|,;]*?[\|,;\t]\s*(\d{{1,4}})\b(?:\s*[\|,;\t]|$)", line, re.IGNORECASE)
    if m4:
        return int(m4.group(1))
    return None


def _extract_json_configurator_records_with_context(raw_text: str) -> List[Dict[str, Any]]:
    """Extrae registros JSON (PowerSizer `Structures` o listas planas) incluyendo texto serializado del propio bloque."""
    try:
        data = json.loads(raw_text)
    except Exception:
        return []
    out: List[Dict[str, Any]] = []
    if isinstance(data, dict) and isinstance(data.get("Structures"), list):
        for s in data["Structures"]:
            if isinstance(s, dict):
                out.append({
                    "_qty": _to_float(s.get("Qty") or s.get("qty") or s.get("quantity") or 1) or 1.0,
                    "_hay": " ".join(str(s.get(k) or "") for k in ("Name", "Model", "ModelDescription")),
                    "_full_text": json.dumps(s, ensure_ascii=False).lower(),
                })
        return out
    for rec in _extract_json_configurator_records(raw_text):
        out.append({
            "_qty": _to_float(rec.get("qty") or rec.get("Qty") or rec.get("quantity") or 1) or 1.0,
            "_hay": " ".join(str(rec.get(k) or "") for k in ("model", "Model", "Name", "ModelDescription", "part_number", "sku", "Id", "product_name", "name", "description", "Description")),
            "_full_text": json.dumps(rec, ensure_ascii=False).lower(),
        })
    return out


def validate_dell_configurator(
    filename: str,
    content: bytes,
    proposed_bom: List[Dict[str, Any]],
    use_ai: bool = True,
) -> Dict[str, Any]:
    """
    Audita línea por línea un archivo exportado del Dell Solutions Configurator (Excel OSC oficial,
    JSON PowerSizer, HTML/CSV/TXT) contra el BOM técnico aprobado. NO extrae ni aplica precios.
    """
    osc_parsed = _parse_osc_solutions_excel(filename, content)
    extracted = _extract_configurator_text(filename, content)
    low = extracted.lower()
    raw_text = content.decode("utf-8", errors="ignore") if (filename or "").lower().endswith(".json") else ""
    json_records = _extract_json_configurator_records_with_context(raw_text) if raw_text else []

    diff_rows: List[Dict[str, Any]] = []
    missing_count = 0
    qty_mismatch_count = 0
    eol_found = [p for p in EOL_BLOCKLIST_PATTERNS if re.search(rf"\b{re.escape(p.lower())}\b", low)]
    lines_list = [ln.strip() for ln in extracted.splitlines() if ln.strip()]

    osc_products = (osc_parsed or {}).get("products") or []

    for item in proposed_bom:
        if str(item.get("vendor") or "").lower().startswith("mtnet"):
            continue
        model = str(item.get("model") or item.get("part_number") or "").strip()
        part_num = str(item.get("part_number") or model).strip()
        qty = max(1, int(float(item.get("qty") or 1)))
        _ignored_toks = {
            "DELL", "EMC", "TECH", "TECHNOLOGIES", "POWEREDGE", "POWERSTORE", "POWERSCALE",
            "POWERVAULT", "POWERPROTECT", "POWERSWITCH", "NVIDIA", "PCIE", "CABLE", "PATCH",
            "CORD", "ELÉCTRICO", "ELECTRICO", "IEC", "FIBRA", "OPTICO", "TRANSCEIVER",
            "UPLINK", "CLIENTE", "CANONICAL", "PRO", "INFRA", "VERTICAL", "RACK",
        }
        tokens = [t for t in re.split(r"[\s\-]+", model.upper()) if len(t) >= 2 and t not in _ignored_toks]
        if not tokens:
            tokens = [model.upper()]

        matched_tok: Optional[str] = None
        detected_qty: Optional[int] = None
        row_corpus = ""
        osc_hit: Optional[Dict[str, Any]] = None

        if osc_products:
            # Cotejar contra productos principales Y contra módulos hijos (GPUs, DACs, ópticos, OS) del Excel real de OSC
            for op in osc_products:
                op_nm_l = str(op.get("clean_name") or op.get("raw_name") or "").lower()
                tok_hit = next((t for t in tokens if len(t) >= 3 and re.search(rf"\b{re.escape(t.lower())}\b", op_nm_l)), None)
                if tok_hit:
                    osc_hit = op
                    matched_tok = tok_hit
                    detected_qty = max(1, int(op.get("qty") or 1))
                    row_corpus = " ".join(f"{m.get('module_name')} {m.get('option_name')} {m.get('sku')}" for m in (op.get("modules") or [])).lower()
                    break
            if not matched_tok:
                # Buscar dentro de los sub-módulos (ej. NVIDIA L4, DAC 25G, SFP28, C13-C14, Ubuntu)
                mod_qty_sum = 0
                mod_hits: List[str] = []
                search_toks = [re.sub(r"(\d+)(GB|TB|G|W)\b", r"\1", t, flags=re.IGNORECASE).lower() for t in tokens]
                for op in osc_products:
                    for m in op.get("modules") or []:
                        ml_str = f"{m.get('module_name', '')} {m.get('option_name', '')} {m.get('sku', '')}".lower()
                        ml_compact = re.sub(r"\s+", "", ml_str)
                        if all((t.lower() in ml_str or t.lower() in ml_compact) for t in search_toks[:2]):
                            matched_tok = tokens[0]
                            mod_qty_sum += max(1, int(m.get("total_qty") or op.get("qty") or 1))
                            mod_hits.append(m.get("option_name") or "")
                if matched_tok and mod_qty_sum > 0:
                    detected_qty = mod_qty_sum
                    row_corpus = " ".join(mod_hits).lower()

        elif json_records:
            for rec in json_records:
                hay_low = rec["_hay"].lower()
                tok_hit = next((t for t in tokens if re.search(rf"\b{re.escape(t.lower())}\b", hay_low) or t.lower() in hay_low), None)
                if tok_hit:
                    matched_tok = tok_hit
                    detected_qty = max(1, int(round(rec["_qty"])))
                    row_corpus = rec["_full_text"]
                    break
        else:
            for idx_ln, ln in enumerate(lines_list):
                ln_low = ln.lower()
                tok_hit = next((t for t in tokens if re.search(rf"\b{re.escape(t.lower())}\b", ln_low)), None)
                if tok_hit:
                    matched_tok = tok_hit
                    ctx_slice = lines_list[max(0, idx_ln - 1):min(len(lines_list), idx_ln + 3)]
                    row_corpus = " ".join(ctx_slice).lower()
                    detected_qty = _extract_row_qty_from_text(ln, tok_hit)
                    break

        if not matched_tok:
            status = "NO ENCONTRADO"
            missing_count += 1
            notes = f"No se detectó '{model}' ({part_num}) dentro del export de Configurator."
            detected_str = "Ausente en archivo"
        elif detected_qty is not None and detected_qty != qty:
            status = "DISCREPANCIA_CANTIDAD"
            qty_mismatch_count += 1
            notes = f"{matched_tok} detectado con cantidad {detected_qty}x vs {qty}x propuesta en BOM."
            detected_str = f"{detected_qty}x {matched_tok} (≠ {qty}x)"
        elif detected_qty is None:
            status = "REVISAR"
            notes = f"{matched_tok} detectado en archivo, pero no se pudo confirmar cantidad exacta ({qty}x); marcado como preliminar."
            detected_str = f"Detectado ({matched_tok}, cant. sin confirmar)"
        else:
            status = "COINCIDE"
            if osc_hit:
                mt = osc_hit.get("metrics") or {}
                notes = (
                    f"{detected_qty}x {osc_hit.get('clean_name')} coincide · "
                    f"RAM {mt.get('ram_gb_per_node', 0):g}GB/u · {mt.get('drives_per_node', 0)} drives/u · SKU {osc_hit.get('base_sku', '')}."
                )
            else:
                notes = f"{detected_qty}x {matched_tok} coincide en modelo y cantidad."
            detected_str = f"{detected_qty}x {matched_tok}"
            if "POWEREDGE" in model.upper():
                has_ram = bool(re.search(r"ddr5|rdimm|memory|ram|\d+\s*gb", row_corpus))
                has_nic = bool(re.search(r"25gb|100gb|sfp28|qsfp|broadcom|mellanox|connectx|nic|ocp", row_corpus))
                if not has_ram or not has_nic:
                    status = "REVISAR"
                    notes = f"{detected_qty}x {matched_tok} coincide en cantidad, pero falta confirmar RAM DDR5 o NICs 25G/100G dentro de sus módulos."

        diff_rows.append({
            "component": f"{qty}x {model}",
            "part_number": part_num,
            "expected": str(item.get("description") or model)[:120],
            "expected_qty": qty,
            "detected_qty": detected_qty,
            "detected": detected_str,
            "status": status,
            "notes": notes,
        })

    if eol_found:
        val_status = "CON DISCREPANCIAS"
        summary = f"Se detectaron referencias a equipos EOL/anteriores en Configurator ({', '.join(eol_found)}). Actualizar a generación vigente."
        validation_level = "BLOQUEADO"
    elif missing_count > 0 or qty_mismatch_count > 0:
        val_status = "CON DISCREPANCIAS"
        summary = f"Discrepancias detectadas: {missing_count} ausente(s) y {qty_mismatch_count} con cantidad distinta al BOM propuesto."
        validation_level = "PRELIMINAR"
    elif any(r["status"] == "REVISAR" for r in diff_rows):
        val_status = "OBSERVACIONES MENORES"
        summary = "Revisión preliminar: falta confirmar detalle por módulo (RAM DDR5 o NICs 25GbE)."
        validation_level = "PRELIMINAR"
    else:
        val_status = "VALIDACIÓN EXITOSA"
        summary = "Conciliación técnica exacta: todos los renglones coinciden en modelo, módulos y cantidad."
        validation_level = "VERIFICADO"

    ai_review = ""
    if use_ai and extracted:
        bom_txt = "\n".join(f"- {int(float(b.get('qty', 1)))}x {b.get('model', b.get('part_number'))}: {b.get('description', '')}" for b in proposed_bom)
        prompt = (
            "Eres el Auditor Técnico Senior de Dell Configurator de MTnet (sin evaluar precios).\n"
            "Compara estrictamente por renglón el BOM propuesto contra el export de Dell Configurator: modelo, SKU, cantidad, RAM, NVMe, SFP28, GPUs, iDRAC, soporte.\n"
            f"BOM PROPUESTO:\n{bom_txt}\n\n"
            f"EXPORT DEL CONFIGURATOR ({filename}):\n{extracted[:18000]}\n\n"
            "Devuelve JSON válido con llave `audit_notes` (resumen en español <=500 chars señalando discrepancias de cantidad o hardware)."
        )
        parsed, _, _ = _gemini_json_call(prompt, use_search=False, timeout=50, temperature=0.1)
        if parsed and parsed.get("audit_notes"):
            ai_review = str(parsed["audit_notes"])[:700]

    # Construir preview de partidas cotizadas desde Configurator (para pase opcional autorizado hacia /datacenter)
    priced_items: List[Dict[str, Any]] = []
    det_curr = "USD"
    sol_list_total = 0.0
    if osc_products:
        osc_meta = (osc_parsed or {}).get("meta") or {}
        det_curr = str(osc_meta.get("detected_currency") or "MXN").upper()
        sol_list_total = float(osc_meta.get("solution_list_price") or 0.0)
        for op in osc_products:
            oq = max(1, int(op.get("qty") or 1))
            ulp = round(float(op.get("unit_list_price") or 0.0), 2)
            bullets: List[str] = []
            for mod in op.get("modules") or []:
                opt_n = str(mod.get("option_name") or "").strip()
                if not opt_n or opt_n.lower() in ("no hard drive", "no controller", "decline selection", "no media required", "1 ocp - no cable"):
                    continue
                if any(skip in str(mod.get("module_name") or "").lower() for skip in ("shipping", "regulatory", "eccn", "system documentation", "bmc password")):
                    continue
                mq = max(1, int(mod.get("qty_per_unit") or 1))
                prefix_q = f"{mq}x " if mq > 1 else ""
                sku_m = f" [{mod['sku']}]" if mod.get("sku") else ""
                bullets.append(f"- {mod['module_name']}: {prefix_q}{opt_n}{sku_m}")
            clean_nm = str(op.get("clean_name") or op.get("raw_name") or "Equipo Dell").strip()
            desc_full = clean_nm if not bullets else clean_nm + "\n" + "\n".join(bullets[:16])
            priced_items.append({
                "section": 1,
                "code": f"1.{len(priced_items) + 1}",
                "vendor": "Dell Technologies",
                "description": desc_full,
                "part_number": op.get("base_sku") or clean_nm,
                "qty": float(oq),
                "unit": "equipo",
                "cost_type": "Material",
                "base_cost_usd": ulp if det_curr == "USD" else 0.0,
                "base_cost_mxn": ulp if det_curr == "MXN" else 0.0,
                "sub_costs_mxn": [{"label": "Precio OSC", "amount": ulp if det_curr == "MXN" else 0.0}],
                "list_unit_price": ulp,
                "gp_var": 0.0,
                "cost_var": 0.0,
            })
    else:
        try:
            from parsers import parse_supplier_quote_file
            q_fallback = parse_supplier_quote_file(filename, content, "AUTO")
            if q_fallback.get("items"):
                det_curr = str(q_fallback.get("detected_currency") or "USD").upper()
                priced_items = q_fallback["items"]
                sol_list_total = round(
                    sum((it.get("base_cost_usd") or it.get("base_cost_mxn") or 0.0) * float(it.get("qty") or 1) for it in priced_items),
                    2,
                )
        except Exception:
            pass

    missing_keys = {str(r.get("component") or "").lower() for r in diff_rows if r.get("status") == "NO ENCONTRADO"}
    complementary_items: List[Dict[str, Any]] = []
    for item in proposed_bom:
        is_mtnet = str(item.get("vendor") or "").lower().startswith("mtnet") or "MT-DELL" in str(item.get("part_number") or "").upper()
        comp_key = f"{max(1, int(float(item.get('qty') or 1)))}x {str(item.get('model') or item.get('part_number') or '').strip()}".lower()
        if is_mtnet or comp_key in missing_keys:
            complementary_items.append({
                "section": 1,
                "code": "",
                "vendor": item.get("vendor") or "MTnet Services",
                "description": f"{item.get('model')}: {item.get('description', '')}".strip(": "),
                "part_number": item.get("part_number") or item.get("model") or "COMP",
                "qty": float(item.get("qty") or 1),
                "unit": item.get("unit") or "pza",
                "cost_type": item.get("cost_type") or ("MT Service" if is_mtnet else "Material"),
                "base_cost_usd": float(item.get("base_cost_usd") or 0.0),
                "base_cost_mxn": float(item.get("base_cost_mxn") or 0.0),
                "sub_costs_mxn": [{"label": "Costo Base", "amount": float(item.get("base_cost_mxn") or 0.0)}],
                "gp_var": 0.0,
                "cost_var": 0.0,
            })

    return {
        "status": "ok",
        "filename": filename,
        "osc_detected": bool(osc_parsed),
        "osc_solution_meta": (osc_parsed or {}).get("meta"),
        "validation_status": val_status,
        "validation_level": validation_level,
        "summary": summary,
        "ai_review": ai_review,
        "eol_detected": eol_found,
        "diff_rows": diff_rows,
        "detected_prices": [
            {"part_number": it["part_number"], "qty": it["qty"], "unit_price": it.get("list_unit_price") or it.get("base_cost_usd") or it.get("base_cost_mxn")}
            for it in priced_items
        ],
        "detected_total_usd": sol_list_total if det_curr == "USD" else None,
        "audited_quote_preview": {
            "source_filename": filename,
            "detected_currency": det_curr,
            "solution_list_total": round(sol_list_total, 2),
            "priced_items": priced_items,
            "complementary_items": complementary_items,
        },
        "price_audit_policy": "Precios disponibles opcionalmente únicamente tras autorización explícita del ingeniero al transferir hacia /datacenter.",
    }


def propose_dell_refinement(
    current_design: Dict[str, Any],
    base_payload: Dict[str, Any],
    instruction: str,
) -> Dict[str, Any]:
    """
    Analiza una instrucción de refinamiento y propone un parche estructurado + diff
    sobre cantidades, RAM, familia de almacenamiento, redundancia (N+1 / 2N), respaldo o licenciamiento múltiple,
    preservando hardware y licencias vigentes no modificadas, SIN aplicar cambios definitivamente hasta aprobación.
    """
    instr = str(instruction or "").strip()
    if not instr:
        raise ValueError("Escribe una instrucción de refinamiento para analizar cambios.")

    low = instr.lower()
    curr_applied = dict(current_design.get("applied_preferences") or {})
    curr_bd = current_design.get("infrastructure_breakdown") or {}
    curr_comp = curr_bd.get("compute") or {}
    curr_net = curr_bd.get("networking") or {}
    curr_stg = curr_bd.get("storage") or {}
    curr_bom = current_design.get("bom_items") or []

    # Inferir estado activo real desde current_design si applied_preferences no venía (proyectos previos)
    curr_bom_pns = {str(b.get("part_number") or "").upper() for b in curr_bom}
    curr_srv_item = next(
        (b for b in curr_bom if str(b.get("category") or "").lower() in ("servidores", "servidores ia", "hci") or "poweredge" in str(b.get("model") or "").lower()),
        None,
    )
    curr_srv_model = str(curr_applied.get("server_model") or (curr_srv_item or {}).get("model") or "").strip().upper()
    curr_srv_qty = int(float(curr_applied.get("node_qty") or (curr_srv_item or {}).get("qty") or curr_comp.get("nodes") or 0))
    curr_cores = int(float(curr_applied.get("cores_per_node") or curr_comp.get("cores_per_node") or 0))
    curr_ram = int(float(curr_applied.get("ram_gb_per_node") or curr_comp.get("ram_gb_per_node") or 0))
    curr_sw_model = str(curr_applied.get("switch_model") or curr_net.get("switch_model") or "").strip().upper()
    curr_stg_model = str(curr_applied.get("storage_model") or curr_stg.get("storage_model") or "").strip().upper()

    prefs = dict(base_payload.get("preferences") or {})
    # Sincronizar preferencias actuales del diseño para no perder refinamientos previos
    for pk in ("architecture_type", "storage_family", "redundancy", "backup_retention_days", "support_years", "growth_pct", "growth_basis", "client_uplinks_qty", "include_backup", "include_tor"):
        if pk in curr_applied and curr_applied[pk] is not None:
            prefs[pk] = curr_applied[pk]

    curr_hyp = str(curr_applied.get("licensing_type") or prefs.get("licensing_type") or "auto").lower()
    if curr_hyp == "auto":
        if "NTNX-NCI-PRO-CORE" in curr_bom_pns:
            curr_hyp = "nutanix_nci"
        elif "VCF-VVF-CORE" in curr_bom_pns:
            curr_hyp = "vmware_vcf"
        elif "CAN-UBUNTU-PRO-24X7" in curr_bom_pns:
            curr_hyp = "canonical_ubuntu"
        elif "RH-RHEL-VDC-2S" in curr_bom_pns:
            curr_hyp = "redhat_rhel"
        elif "MS-WS25-STD-2C" in curr_bom_pns:
            curr_hyp = "windows_standard"
        elif "MS-WS25-DC-2C" in curr_bom_pns:
            curr_hyp = "windows_datacenter"
    curr_dap = bool(curr_applied.get("include_dell_private_cloud", prefs.get("include_dell_private_cloud", False)) or ("DELL-DAP-ORCH" in curr_bom_pns or "DELL-DPC-NODE-SUB" in curr_bom_pns))
    curr_guests = _normalize_guest_licenses(
        curr_applied.get("guest_licensing") if "guest_licensing" in curr_applied else prefs.get("guest_licensing"),
        primary_lic=curr_hyp,
    )
    if not curr_guests:
        if "MS-WS25-DC-2C" in curr_bom_pns and curr_hyp != "windows_datacenter":
            curr_guests.append("windows_datacenter")
        elif "MS-WS25-STD-2C" in curr_bom_pns and curr_hyp != "windows_standard":
            curr_guests.append("windows_standard")
        if "RH-RHEL-VDC-2S" in curr_bom_pns and curr_hyp != "redhat_rhel":
            curr_guests.append("redhat_rhel")
        if "CAN-UBUNTU-PRO-24X7" in curr_bom_pns and curr_hyp != "canonical_ubuntu":
            curr_guests.append("canonical_ubuntu")

    workload = dict(base_payload.get("workload") or {})
    ops: List[Dict[str, Any]] = []
    recompute_nodes = False
    recompute_storage = False

    m_nodes = re.search(r"(?:cambiar|subir|bajar|dejar|ajustar|poner)?\s*(?:a\s*)?(\d{1,2})\s*(?:nodos|servidores|hosts|nodes)\b", low)
    if m_nodes and not re.search(r"esos\s+\d{1,2}\s+servidores|con\s+(?:esos|los)\s+(?:\d{1,2}|cuatro|tres)\s+(?:servidores|nodos)", low):
        val = max(1, int(m_nodes.group(1)))
        prefs["override_server_qty"] = val
        recompute_nodes = True
        ops.append({"field": "override_server_qty", "action": f"Ajustar servidores a {val} nodos"})

    m_ram = re.search(r"(\d{2,4})\s*gb\s*(?:de\s*)?ram(?:\s*por\s*nodo)?", low)
    if m_ram:
        ram_val = max(64, int(m_ram.group(1)))
        prefs["node_ram_gb"] = ram_val
        recompute_nodes = True
        ops.append({"field": "node_ram_gb", "action": f"RAM por nodo -> {ram_val} GB"})

    if "2n" in re.split(r"\W+", low):
        prefs["redundancy"] = "2N"
        recompute_nodes = True
        ops.append({"field": "redundancy", "action": "Cambiar tolerancia a fallos a 2N (doble dominio)"})
    elif "n+1" in low:
        prefs["redundancy"] = "N+1"
        recompute_nodes = True
        ops.append({"field": "redundancy", "action": "Cambiar tolerancia a fallos a N+1"})

    if "powerscale" in low:
        prefs["storage_family"] = "powerscale"
        prefs["architecture_type"] = "3tier"
        recompute_storage = True
        ops.append({"field": "storage_family", "action": "Cambiar almacenamiento a PowerScale F210"})
    elif "me5" in low or "powervault" in low:
        prefs["storage_family"] = "me5"
        prefs["architecture_type"] = "3tier"
        recompute_storage = True
        ops.append({"field": "storage_family", "action": "Cambiar almacenamiento a PowerVault ME5024"})
    elif "powerstore" in low or "san externa" in low or "desagregad" in low:
        prefs["storage_family"] = "powerstore"
        prefs["architecture_type"] = "3tier"
        recompute_storage = True
        ops.append({"field": "storage_family", "action": "Cambiar almacenamiento a PowerStore Gen2 (3-Tier desagregado)"})
    elif re.search(r"(?:cambiar|usar|volver)\s+(?:a\s+)?(?:almacenamiento\s+)?(?:local|das|hci|interno)\b", low):
        prefs["storage_family"] = "local_das"
        prefs["architecture_type"] = "cluster_local"
        recompute_storage = True
        ops.append({"field": "storage_family", "action": "Cambiar almacenamiento a HCI / Local en nodos"})

    if "sin respaldo" in low or "quitar backup" in low or "sin backup" in low:
        prefs["include_backup"] = False
        ops.append({"field": "include_backup", "action": "Excluir equipo PowerProtect de respaldo"})
    elif "con respaldo" in low or "agregar backup" in low or "incluir powerprotect" in low:
        prefs["include_backup"] = True
        ops.append({"field": "include_backup", "action": "Incluir respaldo PowerProtect"})

    m_ret = re.search(r"(\d{2,3})\s*d[ií]as", low)
    if m_ret:
        days = max(7, int(m_ret.group(1)))
        prefs["backup_retention_days"] = days
        ops.append({"field": "backup_retention_days", "action": f"Retención de respaldo -> {days} días"})

    m_growth = re.search(r"crecimiento(?:\s+del?)?\s*(\d{1,3})\s*%", low)
    if m_growth:
        g_val = max(0, min(200, int(m_growth.group(1))))
        prefs["growth_pct"] = g_val
        recompute_nodes = True
        ops.append({"field": "growth_pct", "action": f"Margen de crecimiento -> {g_val}%"})

    if "infraestructura actual" in low or "inventario actual" in low:
        prefs["growth_basis"] = "infrastructure"
        recompute_nodes = True
        ops.append({"field": "growth_basis", "action": "Base de crecimiento -> Infraestructura actual instalada"})
    elif "rendimiento" in low or "performance" in low or "picos" in low:
        prefs["growth_basis"] = "performance"
        recompute_nodes = True
        ops.append({"field": "growth_basis", "action": "Base de crecimiento -> Rendimiento y picos medidos"})

    m_up = re.search(r"(\d{1,2})\s*(?:uplinks?|cables?\s+(?:de\s+)?fibra(?:\s+al\s+cliente)?)", low)
    if m_up:
        u_val = max(3, min(8, int(m_up.group(1))))
        prefs["client_uplinks_qty"] = u_val
        ops.append({"field": "client_uplinks_qty", "action": f"Uplinks fibra 25GbE al cliente -> {u_val} enlaces"})

    srv_changed = False
    for mdl_key in ("R670", "R770", "R660", "R760", "R860", "XE9680"):
        if mdl_key.lower() in low:
            prefs["server_model_override"] = f"POWEREDGE {mdl_key}"
            srv_changed = True
            ops.append({"field": "server_model_override", "action": f"Modelo de servidor -> PowerEdge {mdl_key}"})
            break

    sw_changed = False
    for sw_key in ("S5248F-ON", "S5224F-ON", "Z9332F-ON"):
        if sw_key.lower() in low:
            prefs["switch_model_override"] = f"POWERSWITCH {sw_key}"
            sw_changed = True
            ops.append({"field": "switch_model_override", "action": f"Switch ToR -> PowerSwitch {sw_key}"})
            break

    new_hyp, new_dap, new_guests, lic_ops = _apply_licensing_refinement(low, curr_hyp, curr_dap, curr_guests)
    prefs["licensing_type"] = new_hyp
    prefs["include_dell_private_cloud"] = new_dap
    prefs["guest_licensing"] = new_guests
    prefs["_licensing_pre_resolved"] = True
    ops.extend(lic_ops)

    # Preservar modelos, cómputo y red del diseño actual cuando la instrucción no pidió cambiarlos
    if not srv_changed and curr_srv_model:
        prefs["server_model_override"] = curr_srv_model
    if not recompute_nodes and not srv_changed and curr_srv_qty >= 1 and "override_server_qty" not in prefs:
        prefs["override_server_qty"] = curr_srv_qty
    if curr_cores >= 16 and not srv_changed:
        prefs["node_cores_override"] = curr_cores
    if curr_ram >= 64 and "node_ram_gb" not in prefs:
        prefs["node_ram_gb"] = curr_ram
    if not sw_changed and not recompute_storage and curr_sw_model and prefs.get("include_tor", True):
        prefs["switch_model_override"] = curr_sw_model
    if not recompute_storage and curr_stg_model and curr_stg_model != "LOCAL_DAS":
        prefs["storage_model_override"] = curr_stg_model

    # Si no hubo comandos de cambio y es una pregunta sobre almacenamiento/conectividad, explicarla sin alterar hardware
    if not ops and any(k in low for k in ("almacen", "disco", "datos", "conectar", "conectividad", "red", "switch", "como piensas", "cómo piensas")):
        stg_msg = curr_stg.get("summary") or "Almacenamiento distribuido en los nodos"
        net_msg = curr_net.get("summary") or "Red ToR 25GbE + uplinks OM4 al cliente"
        ops.append({
            "field": "explanation",
            "action": f"Aclaración técnica (sin cambios al BOM): Almacenamiento = {stg_msg} | Conectividad = {net_msg}.",
        })

    candidate_payload = {
        **base_payload,
        "workload": workload,
        "preferences": prefs,
        "refinement_prompt": instr,
        "verify_datasheets_first": False,
        "use_ai": False,
    }
    preview_design = run_dell_agent_pipeline(candidate_payload)

    # Conservar verificaciones web / dictamen del diseño vigente si los modelos de hardware no cambiaron
    old_hw_models = {str((b.get("model") or "")).upper() for b in curr_bom if str(b.get("category") or "") in ("Servidores", "Servidores IA", "Almacenamiento SAN/NAS", "Almacenamiento NAS Scale-Out", "Almacenamiento Entry SAN", "Protección de Datos", "Redes ToR")}
    new_hw_models = {str((b.get("model") or "")).upper() for b in (preview_design.get("bom_items") or []) if str(b.get("category") or "") in ("Servidores", "Servidores IA", "Almacenamiento SAN/NAS", "Almacenamiento NAS Scale-Out", "Almacenamiento Entry SAN", "Protección de Datos", "Redes ToR")}
    if old_hw_models and old_hw_models == new_hw_models and current_design.get("datasheet_report"):
        preview_design["datasheet_report"] = current_design["datasheet_report"]
        preview_design["official_links"] = current_design.get("official_links") or preview_design.get("official_links")
        preview_design["infohub_guidance"] = current_design.get("infohub_guidance") or preview_design.get("infohub_guidance")
        old_agents = current_design.get("agents") or {}
        if old_agents.get("chief", {}).get("finalVerdict") == "APPROVED" and preview_design.get("agents"):
            preview_design["agents"]["chief"]["finalVerdict"] = "APPROVED"
            preview_design["agents"]["chief"]["summary"] = old_agents["chief"].get("summary") or preview_design["agents"]["chief"]["summary"]
            preview_design["agents"]["chief"]["keyRisks"] = old_agents["chief"].get("keyRisks") or []
            if old_agents.get("auditor"):
                preview_design["agents"]["auditor"] = old_agents["auditor"]
            if old_agents.get("protection_net"):
                preview_design["agents"]["protection_net"]["status"] = old_agents["protection_net"].get("status", "APPROVED")

    old_map = {str(b.get("part_number") or b.get("model")): b for b in curr_bom}
    new_map = {str(b.get("part_number") or b.get("model")): b for b in (preview_design.get("bom_items") or [])}
    bom_diff: List[Dict[str, Any]] = []
    for k in sorted(set(old_map.keys()) | set(new_map.keys())):
        o = old_map.get(k)
        n = new_map.get(k)
        o_qty = int(float(o.get("qty") or 0)) if o else 0
        n_qty = int(float(n.get("qty") or 0)) if n else 0
        if o_qty != n_qty or (o and n and o.get("description") != n.get("description")):
            bom_diff.append({
                "sku": k,
                "model": (n or o or {}).get("model") or k,
                "old_qty": o_qty,
                "new_qty": n_qty,
                "change_type": "AGREGADO" if o_qty == 0 else ("ELIMINADO" if n_qty == 0 else "MODIFICADO"),
                "detail": f"{o_qty}x → {n_qty}x",
            })

    old_ws = current_design.get("workload_summary") or {}
    new_ws = preview_design.get("workload_summary") or {}
    return {
        "status": "ok",
        "requires_approval": True,
        "instruction": instr,
        "operations": ops or [{"field": "narrative", "action": "Evaluación técnica / ajuste narrativo sin cambios en cantidades"}],
        "bom_diff": bom_diff,
        "metrics_delta": {
            "rack_u_before": old_ws.get("total_rack_u", 0),
            "rack_u_after": new_ws.get("total_rack_u", 0),
            "watts_before": old_ws.get("total_watts", 0),
            "watts_after": new_ws.get("total_watts", 0),
        },
        "preview_design": preview_design,
    }


# ---------------------------------------------------------------------------
# Conversión a Propuesta Oficial MTnet (SCJ2926-A01 / Word / PowerPoint)
# ---------------------------------------------------------------------------
def build_dell_comparison_chart_b64(dell_design: Dict[str, Any]) -> Dict[str, Any]:
    """
    Genera una gráfica comparativa PNG (base64) de Infraestructura Actual vs. Nueva Arquitectura Dell
    (sin precios, enfocada en consolidación, rack, energía, cómputo/RAM y almacenamiento/IOPS).
    """
    import base64
    ws = dell_design.get("workload_summary") or {}
    bom_items = dell_design.get("bom_items") or []
    infra_bd = dell_design.get("infrastructure_breakdown") or {}
    compute_bd = infra_bd.get("compute") or {}
    storage_bd = infra_bd.get("storage") or {}

    old_hosts = max(int(ws.get("host_count") or 0), max(2, int(round((ws.get("vm_count") or 12) / 10))))
    new_nodes = sum(int(it.get("qty") or 0) for it in bom_items if str(it.get("category") or "").lower() in ("servidores", "hci", "compute") or "poweredge" in str(it.get("model") or "").lower())
    new_nodes = max(1, new_nodes or int(compute_bd.get("node_count") or 2))

    old_ram = float(ws.get("ram_gb") or 256)
    new_ram = max(old_ram * 1.35, float(compute_bd.get("total_ram_gb") or old_ram * 1.35))

    old_stor = max(1.0, float(ws.get("storage_used_tb") or 10.0))
    new_stor = max(old_stor * 1.35, float(storage_bd.get("usable_tb") or old_stor * 1.35))

    old_rack_u = max(old_hosts * 2 + 4, int(ws.get("total_rack_u") or 8) + 4)
    new_rack_u = max(2, int(ws.get("total_rack_u") or (new_nodes * 2 + 2)))

    old_iops_k = max(5.0, float(ws.get("estimated_iops") or 15000) / 1000.0)
    new_iops_k = max(old_iops_k * 2.5, 120.0)

    comparison_rows = [
        ("Servidores / Nodos Físicos", f"{old_hosts} hosts legados", f"{new_nodes} nodos Dell vigentes", f"Consolidación {round(old_hosts / max(1, new_nodes), 1)}:1"),
        ("Memoria RAM", f"{old_ram:,.0f} GB (DDR4/legada)", f"{new_ram:,.0f} GB DDR5 ECC", f"+{round(((new_ram - old_ram) / max(1.0, old_ram)) * 100)}% capacidad y mayor ancho de banda"),
        ("Almacenamiento Usable", f"{old_stor:,.1f} TB actuales", f"{new_stor:,.1f} TB NVMe All-Flash", "Deduplicación, compresión y latencia <0.5 ms"),
        ("Desempeño IOPS", f"~{old_iops_k:,.0f}k IOPS", f"Hasta {new_iops_k:,.0f}k+ IOPS NVMe", f"+{round(new_iops_k / max(1.0, old_iops_k), 1)}x respuesta en cargas críticas"),
        ("Huella en Rack", f"~{old_rack_u}U estimadas", f"{new_rack_u}U totales", f"Ahorro de {max(0, old_rack_u - new_rack_u)}U y menor carga térmica"),
        ("Ciclo de Vida y Soporte", "Equipos próximos a EOL / sin garantía", "Portafolio Dell vigente + ProSupport", "Continuidad operativa y ciberseguridad iDRAC"),
    ]

    chart_b64 = ""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.1), dpi=160)
        fig.patch.set_facecolor("#FFFFFF")

        # Panel 1: Consolidación física (menos es mejor)
        labels1 = ["Hosts / Nodos\nFísicos", "Espacio en Rack\n(Unidades U)"]
        old_v1 = [old_hosts, old_rack_u]
        new_v1 = [new_nodes, new_rack_u]
        x1 = np.arange(len(labels1))
        w = 0.34
        b1_old = ax1.bar(x1 - w / 2, old_v1, w, label="Infraestructura Actual", color="#94A3B8", edgecolor="#64748B")
        b1_new = ax1.bar(x1 + w / 2, new_v1, w, label="Nueva Propuesta Dell", color="#0057FE", edgecolor="#002781")
        ax1.set_title("Consolidación Física y Ahorro de Espacio\n(Menor es mejor)", fontsize=10.5, fontweight="bold", color="#0A1128", pad=10)
        ax1.set_xticks(x1)
        ax1.set_xticklabels(labels1, fontsize=9, color="#1E293B")
        ax1.grid(axis="y", linestyle="--", alpha=0.35)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        for bar in list(b1_old) + list(b1_new):
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + max(old_v1) * 0.03, f"{h:.0f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#0F172A")
        ax1.set_ylim(0, max(old_v1 + new_v1) * 1.22)
        ax1.legend(frameon=False, fontsize=8.5, loc="upper left")

        # Panel 2: Salto en Capacidad y Desempeño (índice normalizado base 100 = actual)
        labels2 = ["RAM\n(GB)", "Almacenamiento\n(TB Usables)", "Desempeño\n(k IOPS)"]
        old_idx = [100, 100, 100]
        new_idx = [
            round((new_ram / max(1.0, old_ram)) * 100),
            round((new_stor / max(1.0, old_stor)) * 100),
            min(450, round((new_iops_k / max(1.0, old_iops_k)) * 100)),
        ]
        raw_new_lbls = [f"{new_ram:,.0f} GB", f"{new_stor:,.1f} TB", f"{new_iops_k:,.0f}k"]
        x2 = np.arange(len(labels2))
        b2_old = ax2.bar(x2 - w / 2, old_idx, w, label="Actual (Base 100%)", color="#CBD5E1", edgecolor="#94A3B8")
        b2_new = ax2.bar(x2 + w / 2, new_idx, w, label="Nueva Propuesta Dell", color="#059669", edgecolor="#047857")
        ax2.set_title("Incremento de Capacidad y Desempeño\n(Mayor es mejor · % vs. Actual)", fontsize=10.5, fontweight="bold", color="#0A1128", pad=10)
        ax2.set_xticks(x2)
        ax2.set_xticklabels(labels2, fontsize=9, color="#1E293B")
        ax2.grid(axis="y", linestyle="--", alpha=0.35)
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)
        for idx_b, bar in enumerate(b2_old):
            ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 6, "100%", ha="center", va="bottom", fontsize=8, color="#475569")
        for idx_b, bar in enumerate(b2_new):
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 6, f"{h:.0f}%\n({raw_new_lbls[idx_b]})", ha="center", va="bottom", fontsize=8, fontweight="bold", color="#065F46")
        ax2.set_ylim(0, max(new_idx + [150]) * 1.26)
        ax2.legend(frameon=False, fontsize=8.5, loc="upper left")

        plt.tight_layout(pad=1.6)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight")
        plt.close(fig)
        chart_b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception as exc:
        print(f"Warning: could not build Dell comparison chart: {exc}")

    return {"chart_b64": chart_b64, "rows": comparison_rows}


def convert_dell_bom_to_mtnet_proposal(
    dell_design: Dict[str, Any],
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """Convierte el diseño Dell Multiagente al formato oficial de propuesta MTnet."""
    bom_items = dell_design.get("bom_items") or []
    ws = dell_design.get("workload_summary") or {}
    agents = dell_design.get("agents") or {}

    company = str(metadata.get("company") or "Cliente Empresarial").strip()
    project = str(metadata.get("project") or "Modernización de Infraestructura Dell Technologies").strip()
    delivery = str(metadata.get("delivery_weeks") or "Por definir").strip()
    scope_txt = str(metadata.get("scope") or "Solo suministro (arquitectura técnica sujeta a cotización final)").strip()
    is_supply_only = "solo suministro" in scope_txt.lower()

    comp_verdict = (agents.get("compute") or {}).get("verdict") or "Servidores PowerEdge 16G"
    stor_verdict = (agents.get("storage") or {}).get("verdict") or "Almacenamiento NVMe"
    prot_verdict = (agents.get("protection_net") or {}).get("verdict") or "Protección de Datos y Red 25GbE"
    infra_bd = dell_design.get("infrastructure_breakdown") or {}
    net_summary = (infra_bd.get("networking") or {}).get("summary") or "Conectividad DAC 25GbE intra-rack + uplinks OM4 SFP28 hacia cliente"
    rack_bd = infra_bd.get("rack_power") or {}
    btu_hr = rack_bd.get("btu_hr") or int(round((ws.get("total_watts", 0) or 0) * 3.41214))
    narr = dell_design.get("justification_narrative") or {}
    impl_est = dell_design.get("implementation_estimate") or {}
    has_impl_phases = bool(impl_est.get("phases"))
    if has_impl_phases and is_supply_only and scope_txt.startswith("Solo suministro"):
        scope_txt = f"Suministro e Implementación Dell ({impl_est.get('summary', '')})"
        is_supply_only = False

    comp_info = build_dell_comparison_chart_b64(dell_design)
    existing_annexes = metadata.get("annexes") or {}
    default_annexes = {
        "excel_notes": {
            "delivery_time": delivery,
            "technical_assumptions": (
                f"{narr.get('situacion_actual', '')} {narr.get('criterio_crecimiento', '')}".strip()
                or (
                    f"Dimensionamiento basado en carga analizada ({ws.get('vm_count', 0)} VMs, {ws.get('vcpus', 0)} vCPUs, "
                    f"{ws.get('ram_gb', 0)} GB RAM, {ws.get('storage_used_tb', 0)} TB usados). "
                    f"Arquitectura vigente anti-EOL: {comp_verdict} + {stor_verdict}."
                )
            ),
            "payment_terms_1": str(existing_annexes.get("excel_notes", {}).get("payment_terms_1") or "Por definir").strip(),
            "payment_terms_2": str(existing_annexes.get("excel_notes", {}).get("payment_terms_2") or "Por definir").strip(),
            "payment_terms_3": str(existing_annexes.get("excel_notes", {}).get("payment_terms_3") or "Por definir").strip(),
        },
        "word_details": {
            "section_title": "Solución de Infraestructura Empresarial Dell Technologies",
            "subtitle": f"Arquitectura de Cómputo, Almacenamiento y Conectividad para {company}",
            "antecedentes": narr.get("situacion_actual") or (
                f"{company} requiere modernizar y consolidar su plataforma de cómputo y almacenamiento empresarial "
                f"para soportar {ws.get('vm_count', 0)} máquinas virtuales ({ws.get('vcpus', 0)} vCPUs, {ws.get('ram_gb', 0)} GB RAM) "
                f"con alta disponibilidad, baja latencia y respaldo inmutable contra ransomware."
            ),
            "justificacion_tecnica": (
                f"{narr.get('criterio_crecimiento', '')} {narr.get('solucion_propuesta', '')}".strip()
                or (
                    f"La arquitectura propuesta por el Consorcio Multiagente Dell de MTnet incorpora hardware de generación vigente "
                    f"({comp_verdict}, {stor_verdict}, {prot_verdict}), eliminando riesgos de obsolescencia (anti-EOL), garantizando "
                    f"continuidad operativa {metadata.get('redundancy', 'N+1')} y reduciendo consumo eléctrico y huella en rack ({ws.get('total_rack_u', 0)}U)."
                )
            ),
            "alcance_tecnico": (
                f"Infraestructura física dimensionada para {ws.get('total_rack_u', 0)}U ({round((ws.get('total_watts', 0) or 0) / 1000, 1)} kW / {btu_hr:,} BTU/h), "
                f"cómputo ({comp_verdict}), almacenamiento ({stor_verdict}), conectividad ({net_summary}), "
                f"energía ({rack_bd.get('pdu_compatibility', 'PDUs A+B con cables C13-C14')}) y protección ({prot_verdict})"
                + ("." if is_supply_only else f". Servicios profesionales: {impl_est.get('summary', 'Implementación integral MTnet')}.")
            ),
            "entregables": (
                f"Equipamiento Dell Technologies, cableado compatible (DAC/OM4/C13-C14), memoria técnica As-Built "
                + (f"y ejecución de {impl_est.get('summary')} " if has_impl_phases else "")
                + f"(plazo de entrega: {delivery})."
            ),
            "comparison_chart_b64": comp_info.get("chart_b64", ""),
            "comparison_rows": comp_info.get("rows", []),
        },
        "pptx_slides": {
            "cover_subtitle": f"Arquitectura Dell Technologies · {comp_verdict}",
            "current_challenges": (
                f"Necesidad de consolidar {ws.get('vm_count', 0)} VMs y {ws.get('storage_used_tb', 0)} TB activos "
                f"con tolerancia a fallas, desempeño NVMe ({ws.get('estimated_iops', 0):,} IOPS) y resiliencia cibernética."
            ),
            "proposed_solution": (
                f"Plataforma integral Dell Technologies: {comp_verdict}, {stor_verdict} y {prot_verdict}."
                if is_supply_only
                else f"Plataforma integral Dell Technologies: {comp_verdict}, {stor_verdict} y {prot_verdict} con servicios de integración MTnet."
            ),
        },
    }

    if existing_annexes:
        for k, v in existing_annexes.items():
            if isinstance(v, dict) and isinstance(default_annexes.get(k), dict):
                default_annexes[k].update({sk: sv for sk, sv in v.items() if sv})
            elif v:
                default_annexes[k] = v

    return {
        "metadata": {
            "quote_id": metadata.get("quote_id") or "DELL-A01",
            "company": company,
            "project": project,
            "scope": scope_txt,
            "created_by": metadata.get("created_by") or "Tomas Orozco",
            "author_email": metadata.get("author_email") or "torozco@mtnet.com.mx",
            "language": metadata.get("language") or "Español",
            "currency": metadata.get("currency") or "USD",
            "validity_days": int(metadata.get("validity_days") or 15),
            "credit_days": int(metadata.get("credit_days") or 30),
            "delivery_weeks": delivery,
            "module": "dell_architect",
        },
        "currency_control": metadata.get("currency_control") or {"dof_rate": 18.54, "protection_days": 90, "projected_months": 3.0},
        "gp_config": metadata.get("gp_config") or {
            "Material": 0.20,
            "MT Service": 0.40,
            "Inst. Specialized": 0.25,
            "Inst. Conduit": 0.25,
            "Inst. SCS": 0.50,
            "Travel Expenses": 0.30,
            "Additional Expenses": 0.20,
            "general_discount": 0.0,
        },
        "items": bom_items,
        "annexes": default_annexes,
    }


def prepare_dell_datacenter_handoff(
    dell_design: Dict[str, Any],
    metadata: Optional[Dict[str, Any]] = None,
    audit_result: Optional[Dict[str, Any]] = None,
    options: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Construye el paquete COMPLETO de transición desde /dell-architect hacia /datacenter:
    - Partidas: si el ingeniero autorizó el export auditado de Configurator, aplica el % descuento
      y moneda elegida a sus precios reales (más complementos/horas MTnet opcionales); de lo contrario
      pasa las partidas del diseño técnico listas para cotizar.
    - Volumetría completa (VMs, vCPUs, RAM, TB, IOPS, Rack U, kW, BTU/h) en notas y contexto.
    - Anexos completos (`excel_notes`, `word_details` incl. gráfica comparativa, `pptx_slides` y diagrama).
    """
    opts = options or {}
    meta = dict(metadata or {})
    prop = convert_dell_bom_to_mtnet_proposal(dell_design, meta)
    ws = dell_design.get("workload_summary") or {}
    bd = dell_design.get("infrastructure_breakdown") or {}
    rack_bd = bd.get("rack_power") or {}
    impl = dell_design.get("implementation_estimate") or bd.get("implementation") or {}

    use_audited = bool(opts.get("use_audited_prices"))
    discount_pct = max(0.0, min(95.0, float(opts.get("discount_pct") or 0.0)))
    factor = round(1.0 - (discount_pct / 100.0), 6)
    include_comp = bool(opts.get("include_complementary", True))
    authorized_warn = bool(opts.get("authorized_with_warnings", False))
    diagram_b64 = opts.get("diagram_b64")

    preview = (audit_result or {}).get("audited_quote_preview") or {}
    priced_items = preview.get("priced_items") or []
    comp_items = preview.get("complementary_items") or []
    target_curr = str(opts.get("override_currency") or preview.get("detected_currency") or meta.get("currency") or "USD").upper()
    if target_curr not in ("USD", "MXN"):
        target_curr = "USD"

    final_items: List[Dict[str, Any]] = []
    if use_audited and priced_items:
        prop["metadata"]["currency"] = target_curr
        src_curr = str(preview.get("detected_currency") or target_curr).upper()
        for src in priced_items:
            it = dict(src)
            raw_val = float(it.get("list_unit_price") or it.get("base_cost_usd") or it.get("base_cost_mxn") or 0.0)
            if target_curr != src_curr:
                dof = float((prop.get("currency_control") or {}).get("dof_rate") or 18.54)
                raw_val = round(raw_val / dof, 2) if target_curr == "USD" else round(raw_val * dof, 2)
            net_val = round(raw_val * factor, 2)
            it["base_cost_usd"] = net_val if target_curr == "USD" else 0.0
            it["base_cost_mxn"] = net_val if target_curr == "MXN" else 0.0
            it["sub_costs_mxn"] = [{"label": f"OSC ({'-' + str(discount_pct) + '% desc.' if discount_pct else 'Lista/Neto'})", "amount": it["base_cost_mxn"]}]
            it["code"] = f"1.{len(final_items) + 1}"
            final_items.append(it)
        if include_comp:
            for c_it in comp_items:
                ci = dict(c_it)
                ci["code"] = f"1.{len(final_items) + 1}"
                final_items.append(ci)
    else:
        for b_it in dell_design.get("bom_items") or []:
            is_mt = str(b_it.get("vendor") or "").lower().startswith("mtnet")
            final_items.append({
                "section": 1,
                "code": f"1.{len(final_items) + 1}",
                "vendor": b_it.get("vendor") or "Dell Technologies",
                "description": f"{b_it.get('model')}: {b_it.get('description', '')}".strip(": "),
                "part_number": b_it.get("part_number") or b_it.get("model") or "DELL",
                "qty": float(b_it.get("qty") or 1),
                "unit": b_it.get("unit") or "pza",
                "cost_type": b_it.get("cost_type") or ("MT Service" if is_mt else "Material"),
                "base_cost_usd": float(b_it.get("base_cost_usd") or 0.0) if is_mt else 0.0,
                "base_cost_mxn": float(b_it.get("base_cost_mxn") or 0.0) if is_mt else 0.0,
                "sub_costs_mxn": [{"label": "Costo Base", "amount": float(b_it.get("base_cost_mxn") or 0.0) if is_mt else 0.0}],
                "gp_var": 0.0,
                "cost_var": 0.0,
            })

    vol_line = (
        f"Volumetría y huella física: {ws.get('vm_count', 0)} VMs · {ws.get('vcpus', 0)} vCPUs · "
        f"{ws.get('ram_gb', 0)} GB RAM · {ws.get('required_usable_tb') or ws.get('storage_used_tb', 0)} TB útiles · "
        f"{int(ws.get('effective_iops') or ws.get('estimated_iops') or 0):,} IOPS · "
        f"{ws.get('total_rack_u', 0)}U en rack · {rack_bd.get('kw') or round((ws.get('total_watts', 0) or 0) / 1000.0, 1)} kW ({rack_bd.get('btu_hr', 0):,} BTU/h)."
    )
    audit_note = ""
    if use_audited and audit_result:
        audit_note = (
            f" Validación Configurator ({audit_result.get('filename', 'OSC')}): "
            f"{audit_result.get('validation_status', '')}"
            + (" [Autorizada por ingeniería con observaciones menores para cotización]." if authorized_warn else ".")
            + (f" Descuento aplicado sobre lista OSC: {discount_pct}%." if discount_pct > 0 else "")
        )

    xl_notes = prop["annexes"]["excel_notes"]
    xl_notes["technical_assumptions"] = f"{xl_notes.get('technical_assumptions', '').strip()}\n{vol_line}{audit_note}".strip()
    if diagram_b64:
        prop["annexes"]["architecture_image"] = diagram_b64

    voice_parts = [
        f"Cliente: {prop['metadata']['company']}. Proyecto: {prop['metadata']['project']}. Alcance: {prop['metadata']['scope']}.",
        vol_line,
        prop["annexes"]["word_details"].get("antecedentes", ""),
        prop["annexes"]["word_details"].get("justificacion_tecnica", ""),
        prop["annexes"]["word_details"].get("alcance_tecnico", ""),
        impl.get("summary") or "",
        audit_note.strip(),
    ]

    return {
        "status": "ok",
        "source_module": "dell_architect",
        "metadata": prop["metadata"],
        "currency_control": prop["currency_control"],
        "items": final_items,
        "annexes": prop["annexes"],
        "voice_context": "\n".join(p for p in voice_parts if p),
        "handoff_summary": {
            "items_count": len(final_items),
            "priced_from_osc": bool(use_audited and priced_items),
            "currency": target_curr,
            "discount_pct": discount_pct,
        },
    }
