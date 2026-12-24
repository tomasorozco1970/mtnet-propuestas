// Real manufacturer catalog with official datasheets, part families, and technical specifications
export const CATALOG = {
  ups: [
    // Schneider Electric
    {
      id: "se-symm-px-40-aio",
      brand: "Schneider Electric",
      family: "Symmetra PX",
      model: "Symmetra PX 40kW All-in-One (Frame Fijo con Baterías y Bypass Integrado)",
      powerKw: 40,
      powerKva: 40,
      powerFactor: 1.0,
      topology: "Doble Conversión Modular Hot-Swappable N+1 interno (Módulos 10kW)",
      voltageInputOptions: [208, 220, 480],
      voltageOutputOptions: [208, 120],
      efficiency: 0.95,
      dimensionsMm: { width: 600, depth: 1070, height: 1991 },
      weightKg: 460,
      batteryType: "VRLA Modular Hot-Swap Internas",
      runtimeAtFullLoadMin: 5,
      docUrl: "https://www.se.com/us/en/product-range/61909-symmetra-px/",
      datasheetRef: "Schneider Symmetra PX 40kW All-In-One Technical Sheet SY40K40F",
      region: ["México", "Estados Unidos"],
      notes: "Solución en un solo gabinete (600mm) para 40kW fijos. No requiere bastidor de 100kW, ahorrando espacio en salas de 24m²."
    },
    {
      id: "se-symm-px-40",
      brand: "Schneider Electric",
      family: "Symmetra PX",
      model: "Symmetra PX 40kW Escalable hasta 100kW en bastidor modular",
      powerKw: 40,
      powerKva: 40,
      powerFactor: 1.0,
      topology: "Doble Conversión Modular Hot-Swappable N+1 interno",
      voltageInputOptions: [208, 220, 480],
      voltageOutputOptions: [208, 120],
      efficiency: 0.95, // 95% a carga típica
      dimensionsMm: { width: 600, depth: 1070, height: 1991 },
      weightKg: 495,
      batteryType: "VRLA Modular / Compatible Litio",
      runtimeAtFullLoadMin: 5,
      docUrl: "https://www.se.com/us/en/product-range/61909-symmetra-px/",
      datasheetRef: "Schneider Symmetra PX Technical Specifications Doc 990-2158",
      region: ["México", "Estados Unidos"],
      notes: "Modular en bloques de 10kW/16kW. Ideal para 2N y crecimiento escalable."
    },
    {
      id: "se-galaxy-vs-40",
      brand: "Schneider Electric",
      family: "Galaxy VS",
      model: "Galaxy VS 40kW 208V/480V con baterías modulares",
      powerKw: 40,
      powerKva: 40,
      powerFactor: 1.0,
      topology: "Doble Conversión de Alta Eficiencia (ECOnversion hasta 99%)",
      voltageInputOptions: [208, 480],
      voltageOutputOptions: [208, 120],
      efficiency: 0.965,
      dimensionsMm: { width: 550, depth: 847, height: 1485 },
      weightKg: 250,
      batteryType: "Baterías Inteligentes VRLA / Li-Ion",
      runtimeAtFullLoadMin: 7,
      docUrl: "https://www.se.com/us/en/product-range/65738-galaxy-vs/",
      datasheetRef: "Galaxy VS Specification Sheet GVSUPS40KB4FS",
      region: ["México", "Estados Unidos"],
      notes: "Huella compacta, muy alta eficiencia para salas con espacio limitado."
    },
    // Vertiv
    {
      id: "vertiv-liebert-apm-45",
      brand: "Vertiv",
      family: "Liebert APM",
      model: "Liebert APM 45kW (Escalable hasta 90kW o 150kW en frame 208V)",
      powerKw: 45,
      powerKva: 45,
      powerFactor: 1.0,
      topology: "Modular Online Sin Transformador",
      voltageInputOptions: [208, 220, 480],
      voltageOutputOptions: [208, 120],
      efficiency: 0.955,
      dimensionsMm: { width: 600, depth: 1100, height: 2000 },
      weightKg: 420,
      batteryType: "Módulos de Batería Internos / Gabinetes externos",
      runtimeAtFullLoadMin: 6,
      docUrl: "https://www.vertiv.com/en-us/products-catalog/critical-power/uninterruptible-power-supplies-ups/liebert-apm-ups-15-90kw/",
      datasheetRef: "Vertiv Liebert APM Technical Data Sheet SL-25650",
      region: ["México", "Estados Unidos"],
      notes: "Módulos de potencia FlexPower de 15kW reemplazables en caliente."
    },
    {
      id: "vertiv-liebert-exs-40",
      brand: "Vertiv",
      family: "Liebert EXS",
      model: "Liebert EXS 40kVA/40kW Monolítico Integrado",
      powerKw: 40,
      powerKva: 40,
      powerFactor: 1.0,
      topology: "Online Doble Conversión Compacto",
      voltageInputOptions: [208, 220],
      voltageOutputOptions: [208, 120],
      efficiency: 0.94,
      dimensionsMm: { width: 500, depth: 840, height: 1600 },
      weightKg: 380,
      batteryType: "Baterías internas integradas",
      runtimeAtFullLoadMin: 5,
      docUrl: "https://www.vertiv.com/en-us/products-catalog/critical-power/uninterruptible-power-supplies-ups/liebert-exs-ups-10-40kva/",
      datasheetRef: "Liebert EXS Technical Specification Manual",
      region: ["México", "Estados Unidos"],
      notes: "Monolítico con bypass de mantenimiento integrado y huella reducida."
    }
  ],

  cooling: [
    // Schneider Electric InRow
    {
      id: "se-inrow-rd-300",
      brand: "Schneider Electric",
      family: "InRow Direct Expansion (DX)",
      model: "InRow RD 300mm Expansión Directa por Aire (ACRD300)",
      type: "InRow DX",
      capacityKwNominal: 10.0, // kW a condiciones estándar
      capacityKwMax: 12.5,
      capacityTr: 2.85,
      airFlowCfm: 1400,
      refrigerant: "R410A con compresor scroll de velocidad variable",
      dimensionsMm: { width: 300, depth: 1070, height: 1991 },
      weightKg: 175,
      condenserType: "Rechazo exterior por condensadora remota en azotea",
      docUrl: "https://www.se.com/us/en/product-range/61794-inrow-direct-expansion/",
      datasheetRef: "Schneider Electric InRow RD ACRD300 Technical Brochure",
      notes: "Ancho ultra compacto de 300 mm. Ideal para pasillo frío confinado."
    },
    {
      id: "se-inrow-rd-600",
      brand: "Schneider Electric",
      family: "InRow Direct Expansion (DX)",
      model: "InRow RD 600mm Expansión Directa por Aire (ACRD600)",
      type: "InRow DX",
      capacityKwNominal: 29.0,
      capacityKwMax: 35.0,
      capacityTr: 8.25,
      airFlowCfm: 3100,
      refrigerant: "R410A / Ventiladores EC",
      dimensionsMm: { width: 600, depth: 1070, height: 1991 },
      weightKg: 320,
      condenserType: "Condensadora remota de bajo ruido para azotea",
      docUrl: "https://www.se.com/us/en/product-range/61794-inrow-direct-expansion/",
      datasheetRef: "Schneider Electric InRow RD ACRD600 Datasheet",
      notes: "Alta capacidad para clústeres densos o configuraciones N+1 con 2 unidades."
    },
    // Vertiv InRow & Perimetral
    {
      id: "vertiv-liebert-crv-300",
      brand: "Vertiv",
      family: "Liebert CRV",
      model: "Liebert CRV 300mm InRow DX (CRV 10-20kW)",
      type: "InRow DX",
      capacityKwNominal: 19.5,
      capacityKwMax: 21.0,
      capacityTr: 5.5,
      airFlowCfm: 2100,
      refrigerant: "R410A con compresor digital scroll",
      dimensionsMm: { width: 300, depth: 1100, height: 2000 },
      weightKg: 210,
      condenserType: "Condensadora exterior Liebert MC microcanal",
      docUrl: "https://www.vertiv.com/en-us/products-catalog/thermal-management/in-row-cooling/liebert-crv-row-based-cooling-system-10-60kw/",
      datasheetRef: "Liebert CRV Product Specification Sheet SL-11985",
      notes: "Control inteligente iCOM, deflectores ajustables de aire para pasillo frío."
    },
    {
      id: "vertiv-liebert-pex-perimetral",
      brand: "Vertiv",
      family: "Liebert PEX",
      model: "Liebert PEX Unidad Perimetral Downflow/Upflow 35kW",
      type: "Perimetral (Room/Floor)",
      capacityKwNominal: 35.0,
      capacityKwMax: 38.0,
      capacityTr: 9.9,
      airFlowCfm: 5200,
      refrigerant: "R410A / Ventiladores EC",
      dimensionsMm: { width: 1200, depth: 890, height: 1980 },
      weightKg: 490,
      condenserType: "Condensadora remota exterior",
      docUrl: "https://www.vertiv.com/en-us/products-catalog/thermal-management/room-cooling/",
      datasheetRef: "Vertiv Liebert PEX System Manual",
      notes: "Unidad perimetral. En salas sin piso falso requiere ductería superior o descarga frontal."
    }
  ],

  racks: [
    // Schneider Electric
    {
      id: "se-netshelter-sx-42u-600",
      brand: "Schneider Electric",
      family: "NetShelter SX",
      model: "NetShelter SX 42U 600mm Ancho x 1200mm Fondo (AR3107)",
      heightU: 42,
      widthMm: 600,
      depthMm: 1200,
      heightMm: 1991,
      staticLoadKg: 1360,
      dynamicLoadKg: 1020,
      doorPerforationPct: 69,
      color: "Negro",
      docUrl: "https://www.se.com/us/en/product/AR3107/netshelter-sx-42u-600mm-x-1200mm-deep-enclosure-with-sides-black/",
      datasheetRef: "Schneider NetShelter SX AR3107 Technical Specification"
    },
    {
      id: "se-netshelter-sx-48u-600",
      brand: "Schneider Electric",
      family: "NetShelter SX",
      model: "NetShelter SX 48U 600mm Ancho x 1200mm Fondo (AR3107X610)",
      heightU: 48,
      widthMm: 600,
      depthMm: 1200,
      heightMm: 2258,
      staticLoadKg: 1700,
      dynamicLoadKg: 1020,
      doorPerforationPct: 69,
      color: "Negro",
      docUrl: "https://www.se.com/us/en/product-range/61825-netshelter-sx/",
      datasheetRef: "Schneider NetShelter SX 48U Specification"
    },
    // Vertiv
    {
      id: "vertiv-vr-42u-600",
      brand: "Vertiv",
      family: "Vertiv VR",
      model: "Vertiv VR Rack 42U 600mm Ancho x 1200mm Fondo (VR3107)",
      heightU: 42,
      widthMm: 600,
      depthMm: 1200,
      heightMm: 2000,
      staticLoadKg: 1360,
      dynamicLoadKg: 1022,
      doorPerforationPct: 77,
      color: "Negro",
      docUrl: "https://www.vertiv.com/en-us/products-catalog/facilities-enclosures-racks/racks-and-containment/vertiv-vr-rack/",
      datasheetRef: "Vertiv VR Rack Datasheet SL-11300"
    },
    // CPI (Chatsworth Products)
    {
      id: "cpi-zetaframe-42u-600",
      brand: "CPI (Chatsworth)",
      family: "ZetaFrame",
      model: "CPI ZetaFrame Cabinet 42U 600mm Ancho x 1200mm Fondo",
      heightU: 42,
      widthMm: 600,
      depthMm: 1200,
      heightMm: 2012,
      staticLoadKg: 1814, // 4,000 lbs líder en la industria
      dynamicLoadKg: 1360,
      doorPerforationPct: 78,
      color: "Negro Glaciar / Blanco",
      docUrl: "https://www.chatsworth.com/en-us/products/cabinets-enclosures-containment/server-network-cabinets/zetaframe-cabinet-system",
      datasheetRef: "CPI ZetaFrame Cabinet System Technical Specifications",
      notes: "Capacidad de carga extrema y rieles de montaje con gestión de flujo integrada."
    },
    {
      id: "cpi-f-series-teraframe-42u-700",
      brand: "CPI (Chatsworth)",
      family: "F-Series TeraFrame",
      model: "CPI F-Series TeraFrame Gen 3 42U 700mm Ancho x 1200mm Fondo",
      heightU: 42,
      widthMm: 700,
      depthMm: 1200,
      heightMm: 2012,
      staticLoadKg: 1360,
      dynamicLoadKg: 1134,
      doorPerforationPct: 78,
      color: "Negro",
      docUrl: "https://www.chatsworth.com/en-us/products/cabinets-enclosures-containment/server-network-cabinets/f-series-teraframe-gen-3-cabinet-system",
      datasheetRef: "CPI F-Series TeraFrame Specification Sheet",
      notes: "700mm de ancho proporciona canales laterales amplios para cableado vertical de alta densidad."
    }
  ],

  pdus: [
    // Schneider Electric Rack PDU
    {
      id: "se-ap8865-pdu",
      brand: "Schneider Electric",
      family: "Rack PDU 2G Metered",
      model: "APC Metered Rack PDU 8.6kW 3Ph 208V (AP8865)",
      type: "Vertical 0U para Rack",
      phases: 3,
      inputVoltage: 208,
      inputAmps: 24, // 30A derated
      plugType: "NEMA L21-30P",
      outlets: "(21) C13 y (6) C19",
      monitoring: "Monitoreo por fase y por banco en display LCD y red Ethernet",
      dimensionsMm: { width: 56, depth: 44, height: 1829 },
      docUrl: "https://www.se.com/us/en/product/AP8865/rack-pdu-2g-metered-zerou-8-6kw-208v-21-c13-6-c19/",
      datasheetRef: "APC AP8865 Technical Specification Sheet"
    },
    // Vertiv Geist rPDU
    {
      id: "vertiv-geist-vp8959-pdu",
      brand: "Vertiv",
      family: "Geist Monitored rPDU",
      model: "Vertiv Geist VP8959EU Monitored 3Ph 208V 30A (8.6kW)",
      type: "Vertical 0U para Rack",
      phases: 3,
      inputVoltage: 208,
      inputAmps: 24,
      plugType: "NEMA L21-30P",
      outlets: "(24) Combination C13/C19 C-X outlets",
      monitoring: "Monitoreo de corriente, potencia, energía y puertos ambientales",
      dimensionsMm: { width: 51, depth: 53, height: 1683 },
      docUrl: "https://www.vertiv.com/en-us/products-catalog/critical-power/power-distribution/rack-power-distribution-units-rpdus/",
      datasheetRef: "Vertiv Geist rPDU Specification Sheet"
    },
    // CPI eConnect
    {
      id: "cpi-econnect-pdu",
      brand: "CPI (Chatsworth)",
      family: "eConnect PDU",
      model: "CPI eConnect Monitored Vertical PDU 8.6kW 3Ph 208V L21-30P",
      type: "Vertical 0U para Rack",
      phases: 3,
      inputVoltage: 208,
      inputAmps: 24,
      plugType: "NEMA L21-30P",
      outlets: "(24) C13 y (6) C19 con SecureLock",
      monitoring: "Monitoreo Gigabit Ethernet, soporte hasta 65°C ambiente",
      dimensionsMm: { width: 56, depth: 56, height: 1778 },
      docUrl: "https://www.chatsworth.com/en-us/products/power-management/power-distribution-units/monitored-pdus",
      datasheetRef: "CPI eConnect PDU Product Data Sheet"
    }
  ],

  cablePathway: [
    {
      id: "cpi-ontrac-wire-mesh",
      brand: "CPI (Chatsworth)",
      family: "OnTrac Wire Mesh Tray",
      model: "OnTrac Canastilla de Malla Electrosoldada 300mm x 100mm (12\"W x 4\"D)",
      type: "Ruta Superior Aérea Suspendida",
      material: "Acero electrozincado / Pintura epóxica negra",
      capacityCat6A: 480, // cables al 40% fill
      docUrl: "https://www.chatsworth.com/en-us/products/cable-pathway/wire-mesh-cable-trays",
      datasheetRef: "CPI OnTrac Technical Specifications"
    },
    {
      id: "cpi-runway-escalerilla",
      brand: "CPI (Chatsworth)",
      family: "Universal Cable Runway",
      model: "Escalerilla Portacables 12\" (300mm) y 18\" (450mm) de ancho",
      type: "Ruta de Potencia y Alimentadores Superiores",
      material: "Acero tubular estructural soldado",
      docUrl: "https://www.chatsworth.com/en-us/products/cable-pathway/cable-runway",
      datasheetRef: "CPI Cable Runway Product Guide"
    }
  ]
};
