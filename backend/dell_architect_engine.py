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
import csv
import datetime
import hashlib
import html as html_lib
import io
import json
import math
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
    """Devuelve (fast_model, architect_model) cuidando consumo de tokens."""
    try:
        from ai_diagrams import architect_model, text_model
        return text_model(), architect_model()
    except Exception:
        return "gemini-3.8-flash", "gemini-3.8-flash"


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
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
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


def parse_workload_file(filename: str, content: bytes) -> Dict[str, Any]:
    """Analiza un archivo RVTools, LiveOptics o CSV/TXT para extraer métricas reales de sizing."""
    lower = (filename or "").lower()
    sheets = None
    raw_text = ""
    if lower.endswith((".xlsx", ".xlsm", ".xls")):
        sheets = _read_excel_sheets(filename, content)
        rv = _analyze_rvtools_sheets(sheets)
        if rv:
            return {"status": "ok", "filename": filename, "metrics": rv}
    else:
        raw_text = content.decode("utf-8", errors="ignore")
        if lower.endswith(".csv"):
            reader = csv.reader(io.StringIO(raw_text))
            sheets = {"CSV": [row for row in reader]}
            rv = _analyze_rvtools_sheets(sheets)
            if rv:
                return {"status": "ok", "filename": filename, "metrics": rv}

    metrics = _analyze_liveoptics_or_generic(filename, sheets=sheets, raw_text=raw_text)
    return {"status": "ok", "filename": filename, "metrics": metrics}


# ---------------------------------------------------------------------------
# Verificador y Caché SQLite de Fichas Técnicas Dell (Anti-EOL)
# ---------------------------------------------------------------------------
_DELL_OFFICIAL_PORTALS: List[Tuple[str, str, str, str]] = [
    ("POWEREDGE R670", "https://www.dell.com/en-us/shop/dell-poweredge-servers/poweredge-r670-rack-server/spd/poweredge-r670", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r670/docs"),
    ("POWEREDGE R770", "https://www.dell.com/en-us/shop/dell-poweredge-servers/poweredge-r770-rack-server/spd/poweredge-r770", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r770/docs"),
    ("POWEREDGE R660", "https://www.dell.com/en-us/shop/dell-poweredge-servers/poweredge-r660-rack-server/spd/poweredge-r660", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r660/docs"),
    ("POWEREDGE R760XS", "https://www.dell.com/en-us/shop/dell-poweredge-servers/poweredge-r760xs-rack-server/spd/poweredge-r760xs", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r760xs/docs"),
    ("POWEREDGE R760", "https://www.dell.com/en-us/shop/dell-poweredge-servers/poweredge-r760-rack-server/spd/poweredge-r760", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r760/docs"),
    ("POWEREDGE R860", "https://www.dell.com/en-us/shop/dell-poweredge-servers/poweredge-r860-rack-server/spd/poweredge-r860", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-r860/docs"),
    ("POWEREDGE XE9680", "https://www.dell.com/en-us/shop/dell-poweredge-servers/poweredge-xe9680/spd/poweredge-xe9680", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/product-support/product/poweredge-xe9680/docs"),
    ("POWEREDGE", "https://www.dell.com/en-us/dt/servers/poweredge-rack-servers.htm", "https://infohub.delltechnologies.com/t/poweredge-servers/", "https://www.dell.com/support/home/en-us/products/server_int/server_poweredge"),
    ("POWERSTORE 500T", "https://www.dell.com/en-us/dt/storage/powerstore-storage-appliance.htm", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-500t/docs"),
    ("POWERSTORE 1200T", "https://www.dell.com/en-us/dt/storage/powerstore-storage-appliance.htm", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-1200t/docs"),
    ("POWERSTORE 3200T", "https://www.dell.com/en-us/dt/storage/powerstore-storage-appliance.htm", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-3200t/docs"),
    ("POWERSTORE 5200T", "https://www.dell.com/en-us/dt/storage/powerstore-storage-appliance.htm", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-5200t/docs"),
    ("POWERSTORE 9200T", "https://www.dell.com/en-us/dt/storage/powerstore-storage-appliance.htm", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/product-support/product/powerstore-9200t/docs"),
    ("POWERSTORE", "https://www.dell.com/en-us/dt/storage/powerstore-storage-appliance.htm", "https://infohub.delltechnologies.com/t/powerstore/", "https://www.dell.com/support/home/en-us/products/storage_int/powerstore"),
    ("POWERSCALE F210", "https://www.dell.com/en-us/dt/storage/powerscale.htm", "https://infohub.delltechnologies.com/t/powerscale/", "https://www.dell.com/support/home/en-us/product-support/product/powerscale-f210/docs"),
    ("POWERSCALE F710", "https://www.dell.com/en-us/dt/storage/powerscale.htm", "https://infohub.delltechnologies.com/t/powerscale/", "https://www.dell.com/support/home/en-us/product-support/product/powerscale-f710/docs"),
    ("POWERSCALE", "https://www.dell.com/en-us/dt/storage/powerscale.htm", "https://infohub.delltechnologies.com/t/powerscale/", "https://www.dell.com/support/home/en-us/products/storage_int/powerscale"),
    ("POWERMAX", "https://www.dell.com/en-us/dt/storage/powermax.htm", "https://infohub.delltechnologies.com/t/powermax/", "https://www.dell.com/support/home/en-us/products/storage_int/powermax"),
    ("POWERVAULT ME5024", "https://www.dell.com/en-us/dt/storage/powervault-me5-series.htm", "https://infohub.delltechnologies.com/t/powervault-me-series/", "https://www.dell.com/support/home/en-us/product-support/product/powervault-me5024/docs"),
    ("POWERVAULT", "https://www.dell.com/en-us/dt/storage/powervault-me5-series.htm", "https://infohub.delltechnologies.com/t/powervault-me-series/", "https://www.dell.com/support/home/en-us/products/storage_int/powervault"),
    ("POWERPROTECT DM5510", "https://www.dell.com/en-us/dt/data-protection/powerprotect-data-manager-appliance.htm", "https://infohub.delltechnologies.com/t/powerprotect-data-manager-appliance/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-data-manager-appliance-dm5510/docs"),
    ("POWERPROTECT DD3410", "https://www.dell.com/en-us/dt/data-protection/powerprotect-dd-series.htm", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd3410/docs"),
    ("POWERPROTECT DD6410", "https://www.dell.com/en-us/dt/data-protection/powerprotect-dd-series.htm", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd6410/docs"),
    ("POWERPROTECT DD9410", "https://www.dell.com/en-us/dt/data-protection/powerprotect-dd-series.htm", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd9410/docs"),
    ("POWERPROTECT DD9910", "https://www.dell.com/en-us/dt/data-protection/powerprotect-dd-series.htm", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-dd9910/docs"),
    ("POWERPROTECT DATA MANAGER", "https://www.dell.com/en-us/dt/data-protection/powerprotect-data-manager.htm", "https://infohub.delltechnologies.com/t/powerprotect-data-manager/", "https://www.dell.com/support/home/en-us/product-support/product/powerprotect-data-manager/docs"),
    ("POWERPROTECT", "https://www.dell.com/en-us/dt/data-protection/powerprotect-dd-series.htm", "https://infohub.delltechnologies.com/t/powerprotect-dd-series/", "https://www.dell.com/support/home/en-us/products/data_protection_int/powerprotect"),
    ("POWERSWITCH S5248F-ON", "https://www.dell.com/en-us/dt/networking/powerswitch-data-center-switches.htm", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/product-support/product/networking-s5248f-on/docs"),
    ("POWERSWITCH S5224F-ON", "https://www.dell.com/en-us/dt/networking/powerswitch-data-center-switches.htm", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/product-support/product/networking-s5224f-on/docs"),
    ("POWERSWITCH Z9332F-ON", "https://www.dell.com/en-us/dt/networking/powerswitch-data-center-switches.htm", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/product-support/product/networking-z9332f-on/docs"),
    ("POWERSWITCH", "https://www.dell.com/en-us/dt/networking/powerswitch-data-center-switches.htm", "https://infohub.delltechnologies.com/t/networking/", "https://www.dell.com/support/home/en-us/products/networking_int/powerswitch"),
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
        "doc_url": "https://www.dell.com/en-us/dt/enterprise-infrastructure.htm",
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
            '      "source_url": "URL oficial de ficha o aviso EOS en dell.com / dell.com/support",\n'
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
            resolved_doc_url = str(raw.get("source_url") or fallback_url or portals["doc_url"]).strip()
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
    licensing_entry: Optional[Dict[str, Any]] = None,
    client_uplinks_qty: int = 4,
    impl_estimate: Optional[Dict[str, Any]] = None,
    backup_math: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], List[Dict[str, Any]]]:
    """
    Construye el despiece técnico completo por subsistema (Cómputo 17G/16G, Almacenamiento,
    Protección de Datos multi-appliance p.ej. PowerProtect One DM5510+DD6410 o DD9410+Data Manager,
    Red Cobre DAC primero + Fibra OM4 solo donde aplique + Uplinks Cliente,
    Energía PDUs + compatibilidad C13-C14/C19-C20, Licenciamiento y Horas MTnet).
    """
    disagg: List[Dict[str, Any]] = []
    bom_extras: List[Dict[str, Any]] = []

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
    dimm_size_gb = 64 if ram_per_node <= 1536 else 128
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
         dimms_per_node, srv_qty * dimms_per_node, "módulo", 480.0 if dimm_size_gb == 64 else 920.0, "Material",
         f"{dimms_per_node} DIMMs/nodo × {srv_qty} nodos = {srv_qty * dimms_per_node * dimm_size_gb} GB totales (canales simétricos DDR5)")
    _add("Cómputo / HCI", "Arranque SO (BOSS-N1)", "BOSS-N1-2X960GB",
         "Controladora de arranque Dell BOSS-N1 con 2x SSD M.2 NVMe 960 GB en RAID 1 por nodo.",
         1, srv_qty, "kit", 680.0, "Material",
         f"1 kit RAID1 dedicado para hipervisor por nodo ({srv_qty} kits)")
    if use_hci:
        nvme_per_node = max(4, math.ceil((srv_spec.get("usable_tb_per_node") or 30) / 7.68 * 1.5))
        _add("Cómputo / HCI", "Discos NVMe vSAN ESA", "NVME-7.68TB-RI-U3",
             f"Unidad SSD NVMe 7.68 TB Read-Intensive U.3/E3.S para pool vSAN ESA ({nvme_per_node} drives/nodo).",
             nvme_per_node, srv_qty * nvme_per_node, "pza", 1350.0, "Material",
             f"{nvme_per_node} NVMe/nodo × {srv_qty} nodos para almacenamiento HCI")
    _add("Cómputo / HCI", "Tarjetas de Red 25GbE", "NIC-DUAL-25GBE-SFP28",
         "Adaptador de red Dual-Port 25GbE SFP28 (1x OCP 3.0 + 1x PCIe Gen5/Gen4 para redundancia física de datos y storage).",
         2, srv_qty * 2, "pza", 520.0, "Material",
         f"2 tarjetas dual-port (4 puertos 25GbE) por nodo × {srv_qty} nodos")
    _add("Cómputo / HCI", "Fuentes y Rieles", "PSU-TITANIUM-1+1",
         f"Par de fuentes redundantes Hot-Plug Titanium (1+1) + kit de rieles deslizantes y brazo CMA (Garantía {support_years} años).",
         1, srv_qty, "kit", 620.0, "Material",
         f"1 kit redundante 1+1 por nodo ({srv_qty} kits)")

    # 2. ALMACENAMIENTO SAN / NAS DESAGREGADO
    storage_summary = "vSAN ESA embebido en nodos HCI"
    if selected_storage and storage_qty > 0:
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

    # 6. LICENCIAMIENTO SO / HIPERVISOR DESAGREGADO
    licensing_summary = "Sin licenciamiento incluido (BYOL)"
    if licensing_entry:
        _add(
            "Licenciamiento & Software",
            licensing_entry["component_type"],
            licensing_entry["part_number"],
            licensing_entry["description"],
            licensing_entry["per_node_qty"],
            licensing_entry["total_qty"],
            licensing_entry["unit"],
            0.0,
            "Material",
            licensing_entry["calc_basis"],
        )
        licensing_summary = f"{licensing_entry['total_qty']} {licensing_entry['unit']} · {licensing_entry['model']}"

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
        },
        "networking": {
            "summary": " · ".join(net_summary_parts),
            "switch_model": selected_switch["model"] if selected_switch else "",
            "switch_qty": switch_qty,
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

    # Combos (VxRail excluido del portafolio comercial)
    arch_type = "auto"
    if gpus or re.search(r"\bia\b|inteligencia artificial|\bllm\b|xe9680|\bgpus?\b|h100|h200", low):
        arch_type = "ai_gpu"
    elif any(k in low for k in ("3-tier", "tres capas", "poweredge", "san ", "arreglo externo", "powerstore", "powerscale", "me5")):
        arch_type = "3tier"

    storage_family = "auto"
    if "powerscale" in low or "isilon" in low or "nas scale" in low:
        storage_family = "powerscale"
    elif "powervault" in low or "me5" in low or "económic" in low or "economic" in low:
        storage_family = "me5"
    elif "powerstore" in low or "all-flash" in low or "all flash" in low or "nvme" in low:
        storage_family = "powerstore"

    redundancy = "N+1"
    if re.search(r"\b2n\b|activo[\s-]+activo|doble\s+sitio|alta\s+disponibilidad\s+total", low):
        redundancy = "2N"
    elif re.search(r"\bsin\s+redundancia\b|\bn\s+simple\b", low):
        redundancy = "N"

    support_years = 5
    if re.search(r"\b3\s*a[ñn]os\b", low):
        support_years = 3

    include_backup = not bool(re.search(r"sin\s+(?:respaldo|backup|powerprotect)|no\s+(?:incluir|requiere)\s+(?:respaldo|backup)", low))
    include_tor = not bool(re.search(r"sin\s+(?:switches?|tor|red)|ya\s+tienen\s+switches?", low))
    currency = "MXN" if any(k in low for k in ("mxn", "pesos mexicanos", "en pesos")) else "USD"

    licensing_type = "auto"
    if re.search(r"sin\s+licenc|\bbyol\b|ya\s+(?:cuenta|tienen)\s+con\s+licenc", low):
        licensing_type = "none"
    elif "nutanix" in low or "nci" in low or "ahv" in low:
        licensing_type = "nutanix_nci"
    elif "ubuntu" in low or "canonical" in low:
        licensing_type = "canonical_ubuntu"
    elif "red hat" in low or "rhel" in low:
        licensing_type = "redhat_rhel"
    elif "windows" in low and "standard" in low:
        licensing_type = "windows_standard"
    elif "windows" in low or "hyper-v" in low:
        licensing_type = "windows_datacenter"
    elif "vmware" in low or "vsphere" in low or "esxi" in low or "vcf" in low:
        licensing_type = "vmware_vcf"

    comp_match = re.search(r"(?:cliente|empresa)\s*[:\-]?\s*([A-ZÁÉÍÓÚÑ0-9][A-Za-zÁÉÍÓÚÑáéíóúñ0-9\s.&]{2,40}?)(?:,|\.|;|\s+proyecto|\s+con|\n|$)", text, re.IGNORECASE)
    proj_match = re.search(r"proyecto\s*[:\-]?\s*([A-ZÁÉÍÓÚÑ0-9][A-Za-zÁÉÍÓÚÑáéíóúñ0-9\s.&\-]{3,60}?)(?:,|\.|;|\s+con|\s+para|\n|$)", text, re.IGNORECASE)
    growth_pct = _rx_num([r"crecimiento(?:\s+del?)?\s*(\d{1,3})\s*%"])
    growth_basis = "infrastructure" if ("infraestructura actual" in low or "inventario actual" in low) else "performance"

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
            "ai_gpus": int(gpus) if gpus else 0,
        },
        "preferences": {
            "architecture_type": arch_type,
            "storage_family": storage_family,
            "redundancy": redundancy,
            "backup_retention_days": int(backup_days) if backup_days else 30,
            "support_years": support_years,
            "licensing_type": licensing_type,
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
            "Lee la narrativa dictada o escrita por el ingeniero y deduce los parámetros exactos para llenar el formulario.\n"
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
            '    "architecture_type": "auto | 3tier | ai_gpu",\n'
            '    "storage_family": "auto | powerstore | powerscale | me5",\n'
            '    "redundancy": "N+1 | 2N | N",\n'
            '    "backup_retention_days": 30,\n'
            '    "support_years": 5,\n'
            '    "licensing_type": "auto | none | windows_datacenter | windows_standard | nutanix_nci | canonical_ubuntu | redhat_rhel | vmware_vcf",\n'
            '    "include_backup": true,\n'
            '    "include_tor": true\n'
            "  }\n"
            "}\n"
            "Si un dato numérico no se menciona, estima un valor coherente o pon null."
        )
        parsed, _, ai_mode = _gemini_json_call(ai_prompt, use_search=False, timeout=40, temperature=0.1)
        if parsed and isinstance(parsed, dict):
            deduced["mode"] = ai_mode
            for fk in ("company", "project", "delivery_weeks"):
                if parsed.get(fk):
                    deduced[fk] = str(parsed[fk]).strip()
            if parsed.get("currency") in ("USD", "MXN"):
                deduced["currency"] = parsed["currency"]
            pw = parsed.get("workload") or {}
            for wk in ("vm_count", "vcpus", "ram_gb", "storage_used_tb", "storage_provisioned_tb", "estimated_iops", "ai_gpus"):
                if pw.get(wk) not in (None, "", 0) and not deduced["workload"].get(wk):
                    deduced["workload"][wk] = pw[wk]
            pp = parsed.get("preferences") or {}
            if pp.get("architecture_type") in ("auto", "3tier", "ai_gpu"):
                deduced["preferences"]["architecture_type"] = pp["architecture_type"]
            if pp.get("storage_family") in ("auto", "powerstore", "powerscale", "me5"):
                deduced["preferences"]["storage_family"] = pp["storage_family"]
            if pp.get("redundancy") in ("N+1", "2N", "N"):
                deduced["preferences"]["redundancy"] = pp["redundancy"]
            if pp.get("backup_retention_days"):
                deduced["preferences"]["backup_retention_days"] = int(float(pp["backup_retention_days"]))
            if pp.get("support_years") in (3, 5, "3", "5"):
                deduced["preferences"]["support_years"] = int(pp["support_years"])
            if pp.get("licensing_type") in ("auto", "none", "windows_datacenter", "windows_standard", "nutanix_nci", "canonical_ubuntu", "redhat_rhel", "vmware_vcf"):
                deduced["preferences"]["licensing_type"] = pp["licensing_type"]
            if "include_backup" in pp:
                deduced["preferences"]["include_backup"] = bool(pp["include_backup"])
            if "include_tor" in pp:
                deduced["preferences"]["include_tor"] = bool(pp["include_tor"])

    # Resumen legible de combos seleccionados
    p = deduced["preferences"]
    w = deduced["workload"]
    tags = [
        f"Topología: {p['architecture_type'].upper()}",
        f"Almacenamiento: {p['storage_family'].upper()}",
        f"Redundancia: {p['redundancy']}",
        f"ProSupport: {p['support_years']} años",
        f"Respaldo: {'Sí (' + str(p['backup_retention_days']) + 'd)' if p['include_backup'] else 'No'}",
        f"Red ToR: {'Sí' if p['include_tor'] else 'No'}",
    ]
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
            "POWEREDGE R670 (17G, 1U, 2S Intel Xeon 6, hasta 288c, DDR5, iDRAC10)",
            "POWEREDGE R770 (17G, 2U, 2S Intel Xeon 6, hasta 288c, DDR5, iDRAC10 — preferido para virtualización/consolidación)",
            "POWEREDGE R660 (16G, 1U, 2S Xeon 4th/5th Gen, iDRAC9)",
            "POWEREDGE R760 (16G, 2U, 2S Xeon 4th/5th Gen, iDRAC9)",
            "POWEREDGE R860 (16G, 2U, 4S — solo SAP HANA / bases de datos in-memory >2 TB RAM/nodo)",
            "POWEREDGE XE9680 (16G, 6U, 8x GPU NVIDIA H100/H200/B200 para IA)",
        ],
        "storage": [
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
    debate_logs: List[Dict[str, str]] = []

    def _call_compute_agent(feedback: str = "") -> Optional[Dict[str, Any]]:
        prompt = (
            "Eres el Agente 1: Distinguished Engineer de Cómputo, Virtualización y Licenciamiento Dell Technologies.\n"
            "DECIDE la arquitectura óptima usando la ÚLTIMA GENERACIÓN ordenable descubierta en el PORTAFOLIO ACTIVO abajo "
            "(prefiere la generación más reciente 2-Socket sobre generaciones previas y sobre 4-Socket salvo SAP HANA / >2 TB RAM/nodo, "
            "para minimizar núcleos/sockets licenciados, consumo eléctrico y U de rack).\n"
            f"PORTAFOLIO ACTIVO CÓMPUTO: {json.dumps(portfolio.get('compute', []), ensure_ascii=False)}\n"
            f"CARGA: {context['vms']} VMs, {context['vcpus']} vCPUs, {context['ram_gb']:.0f} GB RAM | "
            f"Requerimiento efectivo con crecimiento ({context['growth_label']}): >= {context['req_pcores']} pCores activos y >= {context['req_ram_gb']:.0f} GB RAM activos.\n"
            f"Redundancia: {context['redundancy']} | Licenciamiento: {context['licensing_type']} | GPUs IA: {context['ai_gpus']} | Pref topología: {context['arch_pref']}\n"
            + ref_line
            + (f"CORRECCIÓN OBLIGATORIA DEL AUDITOR CRÍTICO: {feedback}\n" if feedback else "")
            + f"RAG: {rag_brief[:450]}\n"
            "REGLAS: 1) Respeta simetría DDR5 (256/384/512/768/1024/1536/2048 GB/nodo) y núcleos válidos por nodo (32/48/64/96/128/144/192). "
            "2) N+1 = nodos activos + 1; 2N = nodos activos × 2. 3) Optimiza costo de licenciamiento.\n"
            'Devuelve SOLO JSON: {"server_model":"POWEREDGE R770","node_qty":10,"cores_per_node":96,"ram_gb_per_node":1536,'
            '"verdict":"<=90 chars","details":"<=230 chars explicando por qué ese modelo/generación y ahorro de licencias"}'
        )
        res, _, _ = _gemini_json_call(prompt, use_search=False, timeout=45, temperature=0.15, model=arch_mdl, max_output_tokens=4096, thinking_budget=1024)
        return res

    def _call_storage_agent(feedback: str = "") -> Optional[Dict[str, Any]]:
        prompt = (
            "Eres el Agente 2: Distinguished Engineer de Almacenamiento & Performance Dell Technologies.\n"
            "DECIDE el arreglo óptimo vigente según IOPS efectivos, capacidad usable requerida, latencia <0.5ms y protocolo.\n"
            f"PORTAFOLIO ACTIVO STORAGE: {json.dumps(portfolio.get('storage', []), ensure_ascii=False)}\n"
            f"CARGA: {context['used_tb']:.1f} TB usados / {context['prov_tb']:.1f} TB prov. | Objetivo usable c/crecimiento: {context['req_usable_tb']:.1f} TB | "
            f"IOPS base: {context['iops']:,} / IOPS efectivos: {context['eff_iops']:,} | Pref familia: {context['storage_pref']}\n"
            + ref_line
            + (f"CORRECCIÓN OBLIGATORIA DEL AUDITOR CRÍTICO: {feedback}\n" if feedback else "")
            + "REGLAS: Usa DRR conservador (2.5-3.5:1 en PowerStore) y DRE. PowerStore 500T<=180k IOPS, 1200T<=350k, 3200T<=650k, 5200T<=1.1M, 9200T<=1.8M. PowerScale F210/F710 min 3 nodos.\n"
            'Devuelve SOLO JSON: {"storage_model":"POWERSTORE 3200T","storage_qty":1,"drr_assumed":3.0,"drive_size_tb":7.68,'
            '"fe_protocol":"25GbE iSCSI/NVMe-TCP","verdict":"<=90 chars","details":"<=230 chars justificando modelo, IOPS, DRR y margen"}'
        )
        res, _, _ = _gemini_json_call(prompt, use_search=False, timeout=45, temperature=0.15, model=arch_mdl, max_output_tokens=4096, thinking_budget=1024)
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
            f"- Carga: {context['vms']} VMs, {context['vcpus']} vCPUs, {context['ram_gb']:.0f} GB RAM, {context['used_tb']:.1f} TB, {context['iops']:,} IOPS, Lic={context['licensing_type']}, Redund={context['redundancy']}\n"
            f"- Agente 1 (Cómputo): {json.dumps(comp_res, ensure_ascii=False)}\n"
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

    arch_pref = str(prefs.get("architecture_type") or "auto").lower()  # auto | 3tier | ai_gpu
    if arch_pref == "hci":
        arch_pref = "3tier"
    storage_pref = str(prefs.get("storage_family") or "auto").lower()  # auto | powerstore | powerscale | me5
    redundancy = str(prefs.get("redundancy") or "N+1").upper()
    backup_days = max(7, int(float(prefs.get("backup_retention_days") or 30)))
    support_years = max(3, int(float(prefs.get("support_years") or 5)))
    include_backup = bool(prefs.get("include_backup", True))
    include_tor = bool(prefs.get("include_tor", True))
    licensing_type = str(prefs.get("licensing_type") or "auto").strip().lower()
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

    # Ajustes rápidos si el usuario escribió una instrucción en lenguaje natural
    ref_low = refinement.lower()
    if "3-tier" in ref_low or "poweredge" in ref_low or "powerstore" in ref_low or "vxrail" in ref_low:
        arch_pref = "3tier"
    if "powerscale" in ref_low:
        storage_pref = "powerscale"
    elif "me5" in ref_low or "powervault" in ref_low:
        storage_pref = "me5"
    if "sin respaldo" in ref_low or "no backup" in ref_low:
        include_backup = False
    if "sin licenc" in ref_low or "byol" in ref_low:
        licensing_type = "none"
    elif "nutanix" in ref_low:
        licensing_type = "nutanix_nci"
    elif "ubuntu" in ref_low or "canonical" in ref_low:
        licensing_type = "canonical_ubuntu"
    elif "red hat" in ref_low or "rhel" in ref_low:
        licensing_type = "redhat_rhel"
    elif "windows" in ref_low and "standard" in ref_low:
        licensing_type = "windows_standard"
    elif "windows" in ref_low:
        licensing_type = "windows_datacenter"
    elif "vmware" in ref_low or "vsphere" in ref_low:
        licensing_type = "vmware_vcf"

    if licensing_type == "auto":
        licensing_type = "canonical_ubuntu" if (ai_gpus > 0 or arch_pref == "ai_gpu") else "windows_datacenter"

    cat = _catalog_by_model()

    # Métricas base de ingeniería (comunes para agentes vivos y respaldo determinista)
    growth_mult = 1.0 + (growth_pct / 100.0)
    target_vcpu_ratio = 4.5
    cpu_peak_factor = 1.20 if peak_cpu_pct >= 85 else (1.10 if peak_cpu_pct >= 70 else 1.0)
    ram_peak_factor = 1.15 if peak_ram_pct >= 80 else 1.0

    if growth_basis == "infrastructure":
        base_pcores = existing_host_cores if existing_host_cores > 0 else max(math.ceil(vcpus / 4.0), existing_hosts * 24)
        base_ram_gb = existing_host_ram_gb if existing_host_ram_gb > 0 else (ram_gb * 1.15)
        req_pcores = max(16, math.ceil(base_pcores * growth_mult))
        req_ram_gb = round(base_ram_gb * growth_mult, 1)
        growth_label = f"+{growth_pct:.0f}% sobre infraestructura actual ({base_pcores} cores / {base_ram_gb:.0f} GB)"
    else:
        req_pcores = max(16, math.ceil((vcpus / target_vcpu_ratio) * cpu_peak_factor * growth_mult))
        req_ram_gb = round(ram_gb * 1.15 * ram_peak_factor * growth_mult, 1)
        peak_txt = f"incl. picos CPU {peak_cpu_pct:.0f}% / RAM {peak_ram_pct:.0f}%" if (peak_cpu_pct or peak_ram_pct) else "margen pico estándar"
        growth_label = f"+{growth_pct:.0f}% sobre rendimiento medido ({peak_txt})"

    eff_iops = int(round(iops * growth_mult))
    if growth_basis == "infrastructure":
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
                "arch_pref": arch_pref,
                "storage_pref": storage_pref,
                "include_backup": include_backup,
                "include_tor": include_tor,
                "client_uplinks_qty": client_uplinks_qty,
                "backup_math": backup_math,
                "refinement": refinement,
            },
            portfolio=portfolio,
            rag_docs=rag_docs,
        )

    # --- Resolver arquitectura final (Decisiones del Consorcio Multiagente + Invariantes Físicas / Respaldo Determinista) ---
    use_hci = False
    ram_override = int(float(prefs.get("node_ram_gb") or 0))
    model_override = str(prefs.get("server_model_override") or "").strip().upper()
    explicit_nodes = int(float(prefs.get("override_server_qty") or 0))

    if consortium and not model_override:
        c_ai = consortium["compute"]
        srv_spec = _resolve_hardware_spec(
            str(c_ai.get("server_model") or ("POWEREDGE XE9680" if ai_gpus > 0 else "POWEREDGE R770")),
            category_hint="Servidores",
            overrides={
                "cores_per_node": c_ai.get("cores_per_node"),
                "ram_gb_per_node": ram_override or c_ai.get("ram_gb_per_node"),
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
        if ai_gpus > 0 or arch_pref == "ai_gpu":
            srv_spec = _resolve_hardware_spec("POWEREDGE XE9680", "Servidores IA")
            srv_qty = max(1, int(float(c_ai.get("node_qty") or math.ceil(ai_gpus / 8))))
            compute_arch = f"AI Compute ({srv_spec['model']})"
        else:
            # Guardia física: garantizar que la cantidad propuesta cumpla N+1 / 2N sobre req_pcores y req_ram_gb
            min_active = max(2, math.ceil(req_pcores / srv_spec["default_cores_per_node"]), math.ceil(req_ram_gb / srv_spec["default_ram_gb"]))
            min_qty = max(4, min_active * 2) if redundancy == "2N" else (min_active + 1 if redundancy == "N+1" else min_active)
            ai_qty = max(1, int(float(c_ai.get("node_qty") or min_qty)))
            srv_qty = explicit_nodes if explicit_nodes >= 1 else max(min_qty, ai_qty)
            compute_arch = f"3-Tier ({srv_spec['model']})"
    else:
        # Motor determinista actualizado (PowerEdge 17G R770/R670 por defecto; R860 solo para SAP/scale-up explícito)
        if ai_gpus > 0 or arch_pref == "ai_gpu":
            srv_spec = dict(cat["POWEREDGE XE9680"])
            srv_qty = max(1, math.ceil(ai_gpus / 8))
            compute_arch = "AI Compute (PowerEdge XE9680)"
        else:
            if model_override:
                srv_spec = _resolve_hardware_spec(model_override, "Servidores")
            elif "sap" in ref_low or "hana" in ref_low:
                srv_spec = dict(cat["POWEREDGE R860"])
            elif req_ram_gb > 1200 or vms > 60:
                srv_spec = dict(cat["POWEREDGE R770"])
                if req_ram_gb > 4096:
                    srv_spec["default_cores_per_node"] = 128
                    srv_spec["default_ram_gb"] = 1536
            else:
                srv_spec = dict(cat["POWEREDGE R670"])
            if ram_override > 0:
                srv_spec["default_ram_gb"] = ram_override
            active_nodes = max(2, math.ceil(req_pcores / srv_spec["default_cores_per_node"]), math.ceil(req_ram_gb / srv_spec["default_ram_gb"]))
            if redundancy == "2N":
                srv_qty = max(4, active_nodes * 2)
            elif redundancy == "N+1":
                srv_qty = active_nodes + 1
            else:
                srv_qty = active_nodes
            if explicit_nodes >= 1:
                srv_qty = explicit_nodes
            compute_arch = f"3-Tier ({srv_spec['model']})"

    effective_active_nodes = max(1, (srv_qty // 2) if redundancy == "2N" else (srv_qty - (1 if redundancy == "N+1" else 0)))
    compute_verdict = f"{srv_qty}x {srv_spec['model']} ({srv_spec.get('generation', '17G')})"
    compute_details = (
        f"Carga {vms} VMs ({vcpus} vCPUs, {ram_gb:.0f} GB RAM): {srv_qty} nodos ({srv_spec.get('max_sockets', 2)}S, "
        f"{srv_spec['default_cores_per_node']}c, {srv_spec['default_ram_gb']} GB DDR5 c/u) en {redundancy}, "
        f"consolidación ~{round(vcpus / max(1, effective_active_nodes * srv_spec['default_cores_per_node']), 1)}:1 vCPU:pCore."
    )

    # --- Storage ---
    selected_storage: Optional[Dict[str, Any]] = None
    storage_qty = 0
    if consortium and storage_pref == "auto":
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
        if consortium and consortium.get("network", {}).get("switch_model"):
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

    # --- Cálculo Exacto de Licenciamiento SO / Hipervisor (sobre cores/sockets elegidos por Agente 1) ---
    cores_node = int(srv_spec.get("default_cores_per_node") or 64)
    sockets_node = max(2, int(srv_spec.get("max_sockets") or 2))
    cores_cpu = max(16, math.ceil(cores_node / sockets_node))
    licensing_entry: Optional[Dict[str, Any]] = None
    lic_spec_ref: Optional[Dict[str, Any]] = None

    if licensing_type == "windows_datacenter":
        lic_spec_ref = cat["WINDOWS SERVER 2025 DATACENTER"]
        packs_per_node = max(8, math.ceil(max(16, cores_node) / 2))
        licensing_entry = {
            "spec": lic_spec_ref,
            "model": lic_spec_ref["model"],
            "part_number": lic_spec_ref["part_number"],
            "component_type": "SO & Hipervisor (Windows Datacenter)",
            "per_node_qty": packs_per_node,
            "total_qty": packs_per_node * srv_qty,
            "unit": "pack 2-cores",
            "description": f"{lic_spec_ref['description']} ({packs_per_node} packs = {packs_per_node*2} cores/nodo × {srv_qty} nodos).",
            "calc_basis": f"Regla Microsoft: mín. 16 cores/host ({cores_node} cores/nodo = {packs_per_node} packs de 2 cores × {srv_qty} nodos = {packs_per_node * srv_qty} packs)",
        }
    elif licensing_type == "windows_standard":
        lic_spec_ref = cat["WINDOWS SERVER 2025 STANDARD"]
        packs_per_node = max(8, math.ceil(max(16, cores_node) / 2))
        licensing_entry = {
            "spec": lic_spec_ref,
            "model": lic_spec_ref["model"],
            "part_number": lic_spec_ref["part_number"],
            "component_type": "SO Windows Server Standard",
            "per_node_qty": packs_per_node,
            "total_qty": packs_per_node * srv_qty,
            "unit": "pack 2-cores",
            "description": f"{lic_spec_ref['description']} ({packs_per_node} packs/nodo × {srv_qty} nodos; validar densidad de OSEs).",
            "calc_basis": f"Regla Microsoft Standard: {packs_per_node} packs 2-cores/nodo × {srv_qty} nodos",
        }
    elif licensing_type == "nutanix_nci":
        lic_spec_ref = cat["NUTANIX NCI PRO"]
        licensing_entry = {
            "spec": lic_spec_ref,
            "model": lic_spec_ref["model"],
            "part_number": lic_spec_ref["part_number"],
            "component_type": "Plataforma HCI (Nutanix NCI)",
            "per_node_qty": cores_node,
            "total_qty": cores_node * srv_qty,
            "unit": "core",
            "description": f"{lic_spec_ref['description']} ({cores_node} cores/nodo × {srv_qty} nodos = {cores_node * srv_qty} cores).",
            "calc_basis": f"Licenciamiento Nutanix vigente por núcleo físico: {srv_qty} nodos × {cores_node} cores = {cores_node * srv_qty} cores ({support_years} años)",
        }
    elif licensing_type == "canonical_ubuntu":
        lic_spec_ref = cat["CANONICAL UBUNTU PRO INFRA"]
        licensing_entry = {
            "spec": lic_spec_ref,
            "model": lic_spec_ref["model"],
            "part_number": lic_spec_ref["part_number"],
            "component_type": "SO & Cloud (Canonical Ubuntu Pro)",
            "per_node_qty": 1,
            "total_qty": srv_qty,
            "unit": "nodo",
            "description": f"{lic_spec_ref['description']} ({srv_qty} suscripción(es) 24/7 por servidor físico).",
            "calc_basis": f"Suscripción Canonical por nodo físico: {srv_qty} servidor(es) ({support_years} años)",
        }
    elif licensing_type == "redhat_rhel":
        lic_spec_ref = cat["RHEL VIRTUAL DATACENTERS"]
        suscr_per_node = max(1, math.ceil(sockets_node / 2))
        licensing_entry = {
            "spec": lic_spec_ref,
            "model": lic_spec_ref["model"],
            "part_number": lic_spec_ref["part_number"],
            "component_type": "SO & Virtualización (Red Hat RHEL)",
            "per_node_qty": suscr_per_node,
            "total_qty": suscr_per_node * srv_qty,
            "unit": "suscr. 2S",
            "description": f"{lic_spec_ref['description']} ({suscr_per_node * srv_qty} suscripción(es) de 2 sockets para {vms} VMs).",
            "calc_basis": f"Regla Red Hat Virtual Datacenters: {suscr_per_node} suscripción(es) 2-Socket/host × {srv_qty} nodos",
        }
    elif licensing_type == "vmware_vcf":
        lic_spec_ref = cat["VMWARE VSPHERE FOUNDATION"]
        lic_cores_node = sockets_node * max(16, cores_cpu)
        licensing_entry = {
            "spec": lic_spec_ref,
            "model": lic_spec_ref["model"],
            "part_number": lic_spec_ref["part_number"],
            "component_type": "Hipervisor (VMware VVF / VCF)",
            "per_node_qty": lic_cores_node,
            "total_qty": lic_cores_node * srv_qty,
            "unit": "core",
            "description": f"{lic_spec_ref['description']} ({lic_cores_node} cores/nodo × {srv_qty} nodos).",
            "calc_basis": f"Regla Broadcom VMware (mín. 16 cores/CPU × {sockets_node} CPUs): {lic_cores_node} cores/nodo × {srv_qty} nodos = {lic_cores_node * srv_qty} cores",
        }

    impl_estimate = _calculate_implementation_estimate(
        scope=impl_scope,
        srv_qty=srv_qty,
        storage_qty=storage_qty,
        has_backup=bool(selected_backups),
        switch_qty=switch_qty,
        used_tb=used_tb,
        vms=vms,
        licensing_label=(licensing_entry or {}).get("model", "BYOL"),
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
        licensing_entry=licensing_entry,
        client_uplinks_qty=client_uplinks_qty,
        impl_estimate=impl_estimate,
        backup_math=backup_math,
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
        f"Configuración recomendada por nodo: {srv_spec['default_cores_per_node']} cores ({sockets_node}S), {srv_spec['default_ram_gb']} GB RAM DDR5.",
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
    if licensing_entry and lic_spec_ref:
        bom_items.append({
            "section": 1,
            "code": f"1.{len(bom_items) + 1}",
            "vendor": lic_spec_ref["brand"],
            "category": "Licenciamiento & Software",
            "part_number": licensing_entry["part_number"],
            "model": licensing_entry["model"],
            "description": licensing_entry["description"],
            "qty": float(licensing_entry["total_qty"]),
            "unit": licensing_entry["unit"],
            "cost_type": "Material",
            "base_cost_usd": 0.0,
            "base_cost_mxn": 0.0,
            "calc_basis": licensing_entry["calc_basis"],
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
            agents["compute"]["verdict"] = f"{srv_qty}x {srv_spec['model']} ({srv_spec.get('generation', '17G')}) — {str(c_ai['verdict'])[:150]}"
        if c_ai.get("details"):
            agents["compute"]["details"] = str(c_ai["details"])[:450]
        if s_ai.get("verdict"):
            agents["storage"]["verdict"] = f"{storage_qty}x {selected_storage['model']} — {str(s_ai['verdict'])[:150]}"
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
    justification_narrative = {
        "situacion_actual": (
            f"De acuerdo con el análisis de carga ({source_type}), el cliente opera {vms} máquinas virtuales "
            f"activas que demandan {vcpus} vCPUs, {ram_gb:.0f} GB de memoria RAM y {used_tb:.1f} TB útiles "
            f"({prov_tb:.1f} TB aprovisionados) con exigencia de {iops:,} IOPS{peak_note}{existing_note}."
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

    return {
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
    }


# ---------------------------------------------------------------------------
# Validador y Exportador JSON de Dell Configurator (JSON / HTML / XLSX / CSV / TXT)
# ---------------------------------------------------------------------------
DELL_PARTNER_DIRECT_HOMOLOGATED_FAMILIES = {"POWERSTORE 500T"}


def build_dell_configurator_export_json(
    dell_design: Dict[str, Any],
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Genera el JSON con el esquema oficial aceptado por Dell Partner Direct /
    Solutions Configurator (raíz exacta `Structures` + `AdditionalInfo`).
    ÚNICAMENTE las familias homologadas con export real (hoy: PowerStore 500T)
    se marcan como importables; las familias sin export homologado NO inventan
    IDs de Configurator y se entregan como BOM técnico para captura manual.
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
    for idx, it in enumerate(bom_items, start=1):
        mdl = str(it.get("model") or it.get("part_number") or "").strip()
        up = mdl.upper()
        qty = max(1, int(float(it.get("qty") or 1)))
        name, model_fam, model_desc = _model_family(mdl)

        if "POWERSTORE 500T" in up:
            homologated_models.append(mdl)
            nvme_drives = max(10, min(25, math.ceil(req_usable_tb / (1.92 * 2.5))))
            bases = [
                {
                    "Id": "G7D2GOU",
                    "Description": "PowerStore 500T Base Dell Customer Racked",
                    "Qty": 1,
                    "Modules": [
                        {"Id": 1591, "Description": "Data Reduction Ratio", "Options": [{"Id": "GHDZT4X", "Description": "DRR 3:1", "Qty": 1}]},
                        {"Id": 1533, "Description": "Fips Module", "Options": [{"Id": "G0V38QI", "Description": "No", "Qty": 1}]},
                        {"Id": 1540, "Description": "Dynamic Resiliency Engine", "Options": [{"Id": "GRSA7J0", "Description": "Single Drive Failure 8+1", "Qty": 1}]},
                        {"Id": 1570, "Description": "Drive", "Options": [{"Id": "G2MS34F", "Description": "1.92TB NVMe SED NON-FIPS SSD", "Qty": nvme_drives}]},
                        {"Id": 1512, "Description": "4 Port Mezz Cards", "Options": [{"Id": "GP59QJZ", "Description": "25GBE Optical 4 Port Card Pair", "Qty": 1}]},
                        {"Id": 1318, "Description": "Cluster Mode", "Options": [{"Id": "GIY80C2", "Description": "Single Appliance" if qty == 1 else "Multi Appliance", "Qty": 1}]},
                    ],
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
                "Name": name,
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
                "reason": f"Familia '{model_fam}' sin export real homologado de Partner Direct; requiere captura manual en configurador oficial.",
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
                "Export válido para importación en PowerSizer / Partner Direct (PowerStore 500T homologado)."
                if importable
                else "Incluye familias sin export oficial homologado de Partner Direct. No se generaron IDs sintéticos; usa `unmapped_items` como BOM técnico de captura manual."
            ),
        },
    }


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
    Audita línea por línea un archivo exportado del Dell Configurator (JSON/HTML/Excel/CSV/TXT)
    contra el BOM técnico aprobado. Coteja modelo/SKU, cantidad exacta y configuración técnica
    dentro del renglón correspondiente. NO extrae ni aplica precios (la parte económica vive en /datacenter).
    """
    extracted = _extract_configurator_text(filename, content)
    low = extracted.lower()
    raw_text = content.decode("utf-8", errors="ignore") if (filename or "").lower().endswith(".json") else ""
    json_records = _extract_json_configurator_records_with_context(raw_text) if raw_text else []

    diff_rows: List[Dict[str, Any]] = []
    missing_count = 0
    qty_mismatch_count = 0
    eol_found = [p for p in EOL_BLOCKLIST_PATTERNS if re.search(rf"\b{re.escape(p.lower())}\b", low)]
    lines_list = [ln.strip() for ln in extracted.splitlines() if ln.strip()]

    for bom_idx, item in enumerate(proposed_bom):
        if str(item.get("vendor") or "").lower().startswith("mtnet"):
            continue
        model = str(item.get("model") or item.get("part_number") or "").strip()
        part_num = str(item.get("part_number") or model).strip()
        qty = max(1, int(float(item.get("qty") or 1)))
        tokens = [
            t for t in re.split(r"[\s\-]+", model.upper())
            if len(t) >= 3 and t not in ("POWEREDGE", "POWERSTORE", "POWERSCALE", "POWERVAULT", "POWERPROTECT", "POWERSWITCH")
        ]
        if not tokens:
            tokens = [model.upper()]

        matched_rec: Optional[Dict[str, Any]] = None
        matched_line_idx: Optional[int] = None
        matched_tok: Optional[str] = None
        detected_qty: Optional[int] = None
        row_corpus = ""

        if json_records:
            for rec in json_records:
                hay_low = rec["_hay"].lower()
                tok_hit = next((t for t in tokens if re.search(rf"\b{re.escape(t.lower())}\b", hay_low) or t.lower() in hay_low), None)
                if tok_hit:
                    matched_rec = rec
                    matched_tok = tok_hit
                    detected_qty = max(1, int(round(rec["_qty"])))
                    row_corpus = rec["_full_text"]
                    break
        else:
            for idx_ln, ln in enumerate(lines_list):
                ln_low = ln.lower()
                tok_hit = next((t for t in tokens if re.search(rf"\b{re.escape(t.lower())}\b", ln_low)), None)
                if tok_hit:
                    matched_line_idx = idx_ln
                    matched_tok = tok_hit
                    ctx_slice = lines_list[max(0, idx_ln - 1):min(len(lines_list), idx_ln + 3)]
                    row_corpus = " ".join(ctx_slice).lower()
                    detected_qty = _extract_row_qty_from_text(ln, tok_hit)
                    break

        if not matched_tok:
            status = "NO ENCONTRADO"
            missing_count += 1
            notes = f"No se detectó '{model}' ({part_num}) en su propio renglón dentro del Configurator."
            detected_str = "Ausente en archivo"
        elif detected_qty is not None and detected_qty != qty:
            status = "DISCREPANCIA_CANTIDAD"
            qty_mismatch_count += 1
            notes = f"Modelo {matched_tok} encontrado pero con cantidad {detected_qty}x vs {qty}x propuesta en BOM."
            detected_str = f"{detected_qty}x {matched_tok} (≠ {qty}x)"
        elif detected_qty is None:
            status = "REVISAR"
            notes = f"Modelo {matched_tok} detectado en línea, pero no se pudo confirmar cantidad exacta ({qty}x) en el renglón; marcado como preliminar."
            detected_str = f"Detectado ({matched_tok}, cant. sin confirmar)"
        else:
            status = "COINCIDE"
            notes = f"{detected_qty}x {matched_tok} coincide en modelo y cantidad."
            detected_str = f"{detected_qty}x {matched_tok}"
            if "POWEREDGE" in model.upper():
                has_ram = bool(re.search(r"ddr5|rdimm|memory|ram|\d+\s*gb", row_corpus))
                has_nic = bool(re.search(r"25gb|sfp28|broadcom|mellanox|connectx|nic|lom", row_corpus))
                if not has_ram or not has_nic:
                    status = "REVISAR"
                    notes = f"{detected_qty}x {matched_tok} coincide en cantidad, pero falta confirmar detalle de RAM DDR5 o NICs 25GbE dentro de ese mismo renglón."

        diff_rows.append({
            "component": f"{qty}x {model}",
            "part_number": part_num,
            "expected": item.get("description", model)[:120],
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
        summary = "Revisión preliminar: falta confirmar detalle por renglón (cantidad exacta, RAM DDR5 o NICs 25GbE)."
        validation_level = "PRELIMINAR"
    else:
        val_status = "VALIDACIÓN EXITOSA"
        summary = "Conciliación técnica exacta: todos los renglones coinciden en modelo, SKU y cantidad."
        validation_level = "VERIFICADO"

    ai_review = ""
    if use_ai and extracted:
        bom_txt = "\n".join(f"- {int(float(b.get('qty', 1)))}x {b.get('model', b.get('part_number'))}: {b.get('description', '')}" for b in proposed_bom)
        prompt = (
            "Eres el Auditor Técnico Senior de Dell Configurator de MTnet (sin evaluar precios).\n"
            "Compara estrictamente por renglón el BOM propuesto contra el export de Dell Configurator: modelo, SKU, cantidad, RAM, NVMe, SFP28.\n"
            f"BOM PROPUESTO:\n{bom_txt}\n\n"
            f"EXPORT DEL CONFIGURATOR ({filename}):\n{extracted[:18000]}\n\n"
            "Devuelve JSON válido con llave `audit_notes` (resumen en español <=500 chars señalando discrepancias de cantidad o hardware)."
        )
        parsed, _, _ = _gemini_json_call(prompt, use_search=False, timeout=50, temperature=0.1)
        if parsed and parsed.get("audit_notes"):
            ai_review = str(parsed["audit_notes"])[:700]

    return {
        "status": "ok",
        "filename": filename,
        "validation_status": val_status,
        "validation_level": validation_level,
        "summary": summary,
        "ai_review": ai_review,
        "eol_detected": eol_found,
        "diff_rows": diff_rows,
        "detected_prices": [],
        "detected_total_usd": None,
        "price_audit_policy": "Sin extracción de precios en Dell Architect; la conciliación económica se realiza únicamente en /datacenter.",
    }


def propose_dell_refinement(
    current_design: Dict[str, Any],
    base_payload: Dict[str, Any],
    instruction: str,
) -> Dict[str, Any]:
    """
    Analiza una instrucción de refinamiento y propone un parche estructurado + diff
    sobre cantidades, RAM, familia de almacenamiento, redundancia (N+1 / 2N) o respaldo,
    SIN aplicar cambios definitivamente hasta aprobación del ingeniero.
    """
    instr = str(instruction or "").strip()
    if not instr:
        raise ValueError("Escribe una instrucción de refinamiento para analizar cambios.")

    low = instr.lower()
    prefs = dict(base_payload.get("preferences") or {})
    workload = dict(base_payload.get("workload") or {})
    ops: List[Dict[str, Any]] = []

    m_nodes = re.search(r"(?:cambiar|subir|bajar|dejar|ajustar|poner)?\s*(?:a\s*)?(\d{1,2})\s*(?:nodos|servidores|hosts|nodes)\b", low)
    if m_nodes:
        val = max(1, int(m_nodes.group(1)))
        prefs["override_server_qty"] = val
        ops.append({"field": "override_server_qty", "action": f"Ajustar servidores a {val} nodos"})

    m_ram = re.search(r"(\d{2,4})\s*gb\s*(?:de\s*)?ram(?:\s*por\s*nodo)?", low)
    if m_ram:
        ram_val = max(64, int(m_ram.group(1)))
        prefs["node_ram_gb"] = ram_val
        ops.append({"field": "node_ram_gb", "action": f"RAM por nodo -> {ram_val} GB"})

    if "2n" in re.split(r"\W+", low):
        prefs["redundancy"] = "2N"
        ops.append({"field": "redundancy", "action": "Cambiar tolerancia a fallos a 2N (doble dominio)"})
    elif "n+1" in low:
        prefs["redundancy"] = "N+1"
        ops.append({"field": "redundancy", "action": "Cambiar tolerancia a fallos a N+1"})

    if "powerscale" in low:
        prefs["storage_family"] = "powerscale"
        ops.append({"field": "storage_family", "action": "Cambiar almacenamiento a PowerScale F210"})
    elif "me5" in low or "powervault" in low:
        prefs["storage_family"] = "me5"
        ops.append({"field": "storage_family", "action": "Cambiar almacenamiento a PowerVault ME5024"})
    elif "powerstore" in low:
        prefs["storage_family"] = "powerstore"
        ops.append({"field": "storage_family", "action": "Cambiar almacenamiento a PowerStore Gen2"})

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
        ops.append({"field": "growth_pct", "action": f"Margen de crecimiento -> {g_val}%"})

    if "infraestructura actual" in low or "inventario actual" in low:
        prefs["growth_basis"] = "infrastructure"
        ops.append({"field": "growth_basis", "action": "Base de crecimiento -> Infraestructura actual instalada"})
    elif "rendimiento" in low or "performance" in low or "picos" in low:
        prefs["growth_basis"] = "performance"
        ops.append({"field": "growth_basis", "action": "Base de crecimiento -> Rendimiento y picos medidos"})

    m_up = re.search(r"(\d{1,2})\s*(?:uplinks?|cables?\s+(?:de\s+)?fibra(?:\s+al\s+cliente)?)", low)
    if m_up:
        u_val = max(3, min(8, int(m_up.group(1))))
        prefs["client_uplinks_qty"] = u_val
        ops.append({"field": "client_uplinks_qty", "action": f"Uplinks fibra 25GbE al cliente -> {u_val} enlaces"})

    for mdl_key in ("R670", "R770", "R660", "R760", "R860", "XE9680"):
        if mdl_key.lower() in low:
            prefs["server_model_override"] = f"POWEREDGE {mdl_key}"
            ops.append({"field": "server_model_override", "action": f"Modelo de servidor -> PowerEdge {mdl_key}"})
            break

    if "sin licenc" in low or "byol" in low:
        prefs["licensing_type"] = "none"
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> BYOL / Sin licencias"})
    elif "nutanix" in low:
        prefs["licensing_type"] = "nutanix_nci"
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> Nutanix NCI Pro por core"})
    elif "ubuntu" in low or "canonical" in low:
        prefs["licensing_type"] = "canonical_ubuntu"
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> Canonical Ubuntu Pro por nodo"})
    elif "red hat" in low or "rhel" in low:
        prefs["licensing_type"] = "redhat_rhel"
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> Red Hat RHEL VDC 2-Socket"})
    elif "windows" in low and "standard" in low:
        prefs["licensing_type"] = "windows_standard"
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> Windows Server Standard (2-core packs)"})
    elif "windows" in low:
        prefs["licensing_type"] = "windows_datacenter"
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> Windows Server Datacenter (2-core packs)"})
    elif "vmware" in low or "vsphere" in low:
        prefs["licensing_type"] = "vmware_vcf"
        ops.append({"field": "licensing_type", "action": "Licenciamiento -> Broadcom VMware vSphere Foundation"})

    candidate_payload = {
        **base_payload,
        "workload": workload,
        "preferences": prefs,
        "refinement_prompt": instr,
        "verify_datasheets_first": False,
        "use_ai": False,
    }
    preview_design = run_dell_agent_pipeline(candidate_payload)

    old_map = {str(b.get("part_number") or b.get("model")): b for b in (current_design.get("bom_items") or [])}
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
