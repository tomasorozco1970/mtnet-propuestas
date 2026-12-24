/**
 * MTnet Proposal Studio — Frontend Application Logic (app.js)
 * Incluye:
 * - Formato de moneda con signo $ y comas ($359,006.15) en todos los campos de costo
 * - Rubros editables directos en Resumen Financiero derecho (MT Service, Inst. Specialized, Conduit, SCS, Travel y Gastos Adicionales)
 * - Encabezado superior con Cuadro Azul de GP Global + Nombre del Proyecto
 * - Control de Moneda y DOF en la columna derecha (debajo de General Costs)
 * - Asistente de Voz (Dictado a Viva Voz) + Chat y Auto-Deducción Técnica en Anexos
 */

const API_BASE = window.location.protocol.startsWith("http")
  ? ""
  : "http://127.0.0.1:8080";

let openSubCostRows = {};
let speechRec = null;
let isRecordingVoice = false;
let isProjectDirty = false;

function markProjectDirty() {
  isProjectDirty = true;
}

function defaultTravelRows() {
  return [];
}

function defaultManualCategoryCosts() {
  return {
    "MT Service": 0.0,
    "Inst. Specialized": 0.0,
    "Inst. Conduit": 0.0,
    "Inst. SCS": 0.0,
    "Travel Expenses": 0.0,
    "Additional Expenses": 0.0,
  };
}

const DEFAULT_LEASING_FACTORS = { "36": 0.031, "48": 0.025, "60": 0.021 };

function defaultLeasingConfig() {
  return {
    enabled: false,
    term_months: 36,
    factor: 0.031,
    factors_by_term: { ...DEFAULT_LEASING_FACTORS },
    buyout_usd: 1.0,
  };
}

function normalizeLeasingConfig(raw) {
  const base = defaultLeasingConfig();
  const src = raw && typeof raw === "object" ? raw : {};
  const fbt = { ...base.factors_by_term, ...(src.factors_by_term && typeof src.factors_by_term === "object" ? src.factors_by_term : {}) };
  const rawTerm = parseInt(src.term_months || 36, 10);
  const term = [36, 48, 60].includes(rawTerm) ? rawTerm : 36;
  const parsedFactor = parseFloat(src.factor);
  const factor = Number.isFinite(parsedFactor) && parsedFactor >= 0 ? parsedFactor : (parseFloat(fbt[String(term)]) || DEFAULT_LEASING_FACTORS[String(term)]);
  return {
    enabled: Boolean(src.enabled),
    term_months: term,
    factor,
    factors_by_term: fbt,
    buyout_usd: Number.isFinite(parseFloat(src.buyout_usd)) ? parseFloat(src.buyout_usd) : 1.0,
  };
}

const PRESETS = {
  chiapas: {
    metadata: {
      quote_id: "SCJ2926-A01",
      company: "Gobierno de Chiapas",
      project: "Equipos de cómputo",
      scope: "Solo suministro",
      created_by: "Tomas Orozco",
      author_email: "torozco@mtnet.com.mx",
      language: "Español",
      currency: "USD",
      validity_days: 10,
      credit_days: 30,
      delivery_weeks: "3 a 4 semanas",
    },
    currency_control: {
      dof_rate: 18.54,
      protection_days: 90,
      projected_months: 3.0,
    },
    gp_config: {
      Material: 0.20,
      "MT Service": 0.40,
      "Inst. Specialized": 0.25,
      "Inst. Conduit": 0.25,
      "Inst. SCS": 0.50,
      "Travel Expenses": 0.30,
      "Additional Expenses": 0.20,
      general_discount: 0.0,
      mt_service_rate_usd: 45.0,
      mt_cloud_rate_usd: 60.0,
    },
    leasing: defaultLeasingConfig(),
    manual_category_costs: defaultManualCategoryCosts(),
    travel_table: {
      include_in_summary: false,
      personas: 1,
      dias: 8,
      rows: defaultTravelRows(),
    },
    items: [
      {
        section: 1,
        code: "1.1",
        vendor: "HP",
        description: "IMP LASERJET ENTERPRISE M611DN 65PPM WIFI USB B/N",
        part_number: "C6300CZ",
        qty: 0,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 18687.09,
        sub_costs_mxn: [{ label: "Impresora HP M611DN", amount: 18687.09 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.2",
        vendor: "Zebra",
        description: "IMP. ZEBRA ZD421t, TRANSFERENCIA TERMICA, 203 DPI, USB",
        part_number: "92902OV",
        qty: 0,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 6578.55,
        sub_costs_mxn: [{ label: "Impresora Zebra ZD421t", amount: 6578.55 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.3",
        vendor: "Canon",
        description: "MULTIFUNCIONAL CANON D1620, LASER MONO 45 PPM, CAMA LEGAL/ADF, WIFI, USB/LAN",
        part_number: "591018P",
        qty: 0,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 8227.35,
        sub_costs_mxn: [{ label: "Multifuncional Canon D1620", amount: 8227.35 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.4",
        vendor: "Dell",
        description:
          "Modelo: Servidor Dell PowerEdge T560 Torre\n- Procesadores: 2 Intel Xeon Gold 6526Y de 5ª gen (16 núcleos, 2.8 GHz, 195 W).\n- Memoria RAM: 64 GB DDR5 ECC RDIMM (2 x 32 GB).\n- Almacenamiento: 4 discos SAS ISE de 1.2 TB 10K RPM (4.8 TB brutos) en RAID 5 PERC H965i.\n- Energía: 2 fuentes 1100 W Titanium redundantes 1+1; iDRAC9 Express 16G.\n- Garantía: 3 años ProSupport Next Business Day On-Site.",
        part_number: "T560",
        qty: 4,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 359006.15,
        sub_costs_mxn: [{ label: "Servidor PowerEdge T560", amount: 359006.15 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.5",
        vendor: "Dell",
        description:
          "Modelo: Computadora de Escritorio Dell Pro Tower Plus QBT1250\n- Procesador: Intel Core Ultra 5 235 (14 núcleos, hasta 5.0 GHz y NPU de 13 TOPS).\n- Memoria RAM: 16 GB DDR5; Almacenamiento: SSD 1 TB.\n- Monitor incluido: Dell Pro P2426H de 23.8 pulgadas IPS Full HD 120 Hz + Teclado KB216 y Mouse MS116.\n- Sistema operativo: Windows 11 Pro; Garantía: 3 años Basic Onsite.",
        part_number: "QBT1250",
        qty: 1000,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 33354.71,
        base_cost_mxn_formula: "=30262.44+3092.27",
        sub_costs_mxn: [
          { label: "CPU Dell Pro Tower Plus QBT1250", amount: 30262.44 },
          { label: "Monitor Dell P2426H 23.8\"", amount: 3092.27 },
        ],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.6",
        vendor: "Dell",
        description:
          "Modelo: Estación de Trabajo Portátil Dell Pro Precision 5 14 PW514261\n- Procesador: Intel Core Ultra 7 366H vPro (16 núcleos, hasta 4.8 GHz).\n- Memoria: 16 GB LPCAMM2 8533 MT/s; SSD 512 GB Gen 4.\n- Gráficos: NVIDIA RTX PRO 500 Blackwell 6 GB GDDR7; Pantalla 14\" FHD+ 400 nits + Mochila EcoLoop.\n- Windows 11 Pro Copilot+ PC; 3 años Basic Onsite.",
        part_number: "PW514261",
        qty: 416,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 73120.33,
        base_cost_mxn_formula: "=72647.76+472.57",
        sub_costs_mxn: [
          { label: "Workstation Dell Precision PW514261", amount: 72647.76 },
          { label: "Mochila Dell EcoLoop CP3724", amount: 472.57 },
        ],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.7",
        vendor: "Dell",
        description:
          "Modelo: Laptop Dell Pro 14 PC14255\n- Procesador: AMD Ryzen 5 PRO 230 (6 núcleos, 12 hilos, hasta 4.9 GHz y NPU 16 TOPS).\n- Memoria: 16 GB DDR5 5600 MT/s; SSD 512 GB; Pantalla 14\" FHD+ IPS 400 nits.\n- Incluye Mochila Dell EcoLoop 14-16; Windows 11 Pro; 3 años servicio en sitio.",
        part_number: "PC14255",
        qty: 500,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 22095.91,
        base_cost_mxn_formula: "=21623.34+472.57",
        sub_costs_mxn: [
          { label: "Laptop Dell Pro 14 PC14255", amount: 21623.34 },
          { label: "Mochila Dell EcoLoop 14-16", amount: 472.57 },
        ],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.8",
        vendor: "Zebra",
        description: "LECTOR ZEBRA DS4608-SR, 1D/2D, USB, IP52, KIT CON BASE",
        part_number: "9290248",
        qty: 0,
        unit: "pza",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 2952.36,
        sub_costs_mxn: [{ label: "Lector Zebra DS4608-SR", amount: 2952.36 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
    ],
    annexes: {
      excel_notes: {
        delivery_time: "6-8 semanas",
        technical_assumptions:
          "Favor de revisar y validar infraestructura y requerimientos (energía/UPS, red, cableado y licencias). Solo se suministrará lo descrito en la cotización; lo no especificado queda fuera de alcance y se cotiza aparte. Entrega y existencia sujetas a fabricante, pueden variar por inventario/logística.",
        payment_terms_1: "Facturación del monto total del anticipo (40%) a la recepción de la orden de compra",
        payment_terms_2: "Facturación del 40% contra entrega de material.",
        payment_terms_3: "Facturación del 20% al término de los trabajos.",
      },
      word_details: {
        section_title: "ANTECEDENTES",
        subtitle:
          "Suministro y renovación de infraestructura de cómputo institucional, estaciones de trabajo móviles y servidores de procesamiento central",
        antecedentes:
          "El marco de modernización tecnológica institucional tiene como propósito consolidar el uso y aprovechamiento de las tecnologías de la información y comunicación (TIC) en la administración pública, impulsando políticas transversales que homogenicen los procesos tecnológicos e incrementen la eficiencia operativa mediante equipamiento con soporte garantizado de 3 años en sitio.",
        alcance_tecnico:
          "El alcance contempla el suministro de 4 servidores Dell PowerEdge T560 con doble procesador Intel Xeon Gold de 5ª generación, 1,000 computadoras de escritorio Dell Pro Tower Plus QBT1250 con monitor FHD de 23.8 pulgadas, 416 estaciones de trabajo móviles Dell Pro Precision con gráficos NVIDIA RTX PRO Blackwell y 500 laptops empresariales Dell Pro 14 con NPU integrada.",
        entregables:
          "1. Suministro en sitio de la totalidad de equipos nuevos en empaque cerrado de fabricante.\n2. Registro de garantías empresariales por 3 años en sitio (ProSupport / Basic Onsite).\n3. Relación de números de serie (Service Tags) y actas de entrega-recepción.",
      },
      pptx_details: {
        cover_title: "GOBIERNO DE CHIAPAS | EQUIPOS DE CÓMPUTO",
        cover_subtitle: "Cómputo empresarial, servidores y estaciones de trabajo de alto desempeño",
        summary_headline: "Renovación tecnológica con desempeño, seguridad y soporte empresarial por 3 años",
        pillar_1_title: "01  Cómputo de Usuario Final y Movilidad",
        pillar_1_desc:
          "1,000 equipos Dell Pro Tower Plus QBT1250, 416 workstations Precision PW514261 con GPU RTX PRO y 500 laptops Dell Pro 14.",
        pillar_2_title: "02  Procesamiento Central y Servidores",
        pillar_2_desc:
          "4 servidores Dell PowerEdge T560 con doble procesador Intel Xeon Gold 6526Y, 64 GB DDR5 ECC y arreglo SAS RAID 5.",
        current_situation: [
          "Requerimiento de renovación de parque informático y servidores departamentales.",
          "Demanda de capacidades de IA local (NPU) y gráficos dedicados en estaciones móviles.",
          "Necesidad de estandarizar soporte en sitio por 3 años directo de fabricante.",
        ],
        proposed_solution: [
          "4 Servidores Dell PowerEdge T560 con redundancia Titanium 1+1 y ProSupport.",
          "1,000 Desktops Dell Pro Tower Plus QBT1250 con monitor FHD IPS de 23.8 pulgadas.",
          "916 Equipos portátiles (416 Workstations Precision + 500 Laptops Ryzen PRO).",
        ],
      },
    },
  },

  nidec: {
    metadata: {
      quote_id: "NID2026-A01",
      company: "Nidec",
      project: "Evolución de Infraestructura y Replicación",
      scope: "Cómputo, alta disponibilidad y protección de datos",
      created_by: "Tomas Orozco",
      author_email: "torozco@mtnet.com.mx",
      language: "Español",
      currency: "MXN",
      validity_days: 15,
      credit_days: 30,
    },
    currency_control: {
      dof_rate: 18.54,
      protection_days: 90,
      projected_months: 3.0,
    },
    gp_config: {
      Material: 0.20,
      "MT Service": 0.40,
      "Inst. Specialized": 0.25,
      "Inst. Conduit": 0.25,
      "Inst. SCS": 0.50,
      "Travel Expenses": 0.30,
      "Additional Expenses": 0.20,
      general_discount: 0.0,
      mt_service_rate_usd: 45.0,
      mt_cloud_rate_usd: 60.0,
    },
    leasing: defaultLeasingConfig(),
    manual_category_costs: defaultManualCategoryCosts(),
    travel_table: {
      include_in_summary: false,
      personas: 2,
      dias: 5,
      rows: defaultTravelRows(),
    },
    items: [
      {
        section: 1,
        code: "1.1",
        vendor: "Dell",
        description:
          "Nodo de cómputo Dell PowerEdge R470 · Procesador Intel Xeon 6730P (32 núcleos) · 1,024 GB RAM · BOSS-N1 2×480 GB M.2 RAID 1 · 4 puertos 25 GbE + 4 cables DAC SFP28 de 2 m",
        part_number: "PE-R470",
        qty: 1,
        unit: "srv",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 2574237.60,
        sub_costs_mxn: [{ label: "Servidor Dell PowerEdge R470", amount: 2574237.60 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.2",
        vendor: "VMware",
        description: "Suscripción VMware vSphere Foundation · 72 cores · 1 año para integración de clúster",
        part_number: "VVF-72C-1Y",
        qty: 1,
        unit: "lic",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 406179.07,
        sub_costs_mxn: [{ label: "Licencia VMware vSphere Foundation 72c", amount: 406179.07 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.3",
        vendor: "Dell",
        description:
          "Solución de respaldo y replicación Dell PowerProtect DM5510 (Sitio B Contingencia) + DD6410 (36 TB licenciados locales, 8×10/25 GbE y Cloud Tier 80 TB opcional)",
        part_number: "DM5510-DD6410",
        qty: 1,
        unit: "sis",
        cost_type: "Material",
        base_cost_usd: 0.0,
        base_cost_mxn: 4562231.54,
        sub_costs_mxn: [{ label: "Appliance PowerProtect DM5510 + DD6410", amount: 4562231.54 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
      {
        section: 1,
        code: "1.4",
        vendor: "MTnet",
        description: "Servicios profesionales MTnet · Puesta a punto de replicación unidireccional MFR Sitio A (DM5500) → Sitio B (DM5510)",
        part_number: "MT-SVC-REP",
        qty: 1,
        unit: "srv",
        cost_type: "MT Service",
        base_cost_usd: 0.0,
        base_cost_mxn: 67922.26,
        sub_costs_mxn: [{ label: "Ingeniería puesta a punto replicación", amount: 67922.26 }],
        gp_var: 0.0,
        cost_var: 0.0,
      },
    ],
    annexes: {
      excel_notes: {
        delivery_time: "4-6 semanas",
        technical_assumptions:
          "La equivalencia de capacidad y compatibilidad de versiones ESXi/vSphere, EVC y almacenamiento PowerStore T500 deben validarse en el levantamiento técnico. La velocidad de réplica depende del ancho de banda WAN/VPN entre Sitio A y Sitio B.",
        payment_terms_1: "Facturación del monto total del anticipo (40%) a la recepción de la orden de compra",
        payment_terms_2: "Facturación del 40% contra entrega de equipamiento.",
        payment_terms_3: "Facturación del 20% al término de la puesta a punto.",
      },
      word_details: {
        section_title: "ANTECEDENTES Y ARQUITECTURA DE EVOLUCIÓN",
        subtitle: "Ampliación del clúster de virtualización con tercer nodo Dell PowerEdge R470 y replicación de respaldos entre sitios con Dell PowerProtect",
        antecedentes:
          "Nidec opera actualmente un clúster de virtualización conformado por 2 servidores Dell PowerEdge R450 conectados a un almacenamiento compartido Dell PowerStore T500 mediante 2 switches Dell EMC S5212F-ON, además de un appliance Dell PowerProtect DM5500 en el Sitio A para respaldo local.",
        alcance_tecnico:
          "La propuesta contempla dos frentes estratégicos: (1) Incorporar un tercer nodo Dell PowerEdge R470 con procesador Intel Xeon 6730P de 32 núcleos y 1,024 GB RAM junto con licenciamiento VMware vSphere Foundation (72 cores); y (2) Implementar la replicación unidireccional MFR desde el DM5500 del Sitio A hacia la nueva infraestructura PowerProtect DM5510 / DD6410 en el Sitio B de contingencia.",
        entregables:
          "1. Servidor Dell PowerEdge R470 integrado al clúster existente y almacenamiento PowerStore T500.\n2. Suscripción VMware vSphere Foundation por 72 cores (1 año).\n3. Infraestructura Dell PowerProtect DM5510 y servicio de puesta a punto de replicación A → B.",
      },
      pptx_details: {
        cover_title: "NIDEC | EVOLUCIÓN DE INFRAESTRUCTURA",
        cover_subtitle: "Cómputo, alta disponibilidad y protección de datos",
        summary_headline: "Capacidad y protección hoy; ruta de evolución de infraestructura para el futuro",
        pillar_1_title: "01  Capacidad y disponibilidad",
        pillar_1_desc: "Incorporación de un tercer nodo Dell PowerEdge R470 al clúster existente, conservando PowerStore T500 y la red de switches.",
        pillar_2_title: "02  Protección entre sitios",
        pillar_2_desc: "Replicación unidireccional desde el DM5500 del Sitio A hacia la nueva infraestructura de respaldo del Sitio B.",
        current_situation: [
          "2 servidores Dell PowerEdge R450 conforman el clúster actual.",
          "Almacenamiento compartido Dell PowerStore T500.",
          "2 switches Dell EMC S5212F-ON y respaldo local en DM5500.",
        ],
        proposed_solution: [
          "Agregar un Dell PowerEdge R470 (32 núcleos, 1,024 GB RAM) como tercer nodo.",
          "Fortalecer la tolerancia a fallas sujeto a configuración de alta disponibilidad (HA).",
          "Habilitar replicación MFR unidireccional A → B hacia nuevo DM5510 / DD6410.",
        ],
      },
    },
  },
};

function generateProjectUid() {
  return "PRJ-" + Date.now().toString(36).toUpperCase() + "-" + Math.random().toString(36).slice(2, 7).toUpperCase();
}

const DEFAULT_COMMERCIAL_TERMS_ES = [
  "• Términos de pago y facturación (Crédito {CREDITO} días): {HITOS_PAGO}",
  "• Impuestos y vigencia: Los precios están expresados en {MONEDA} y no incluyen el 16% de IVA. Los precios podrán cambiar después de la fecha de caducidad ({CADUCIDAD}) o si las partidas son adquiridas por separado.",
  "• Algunos productos son vendidos sin posibilidad de cancelación o devolución. En caso de que MTnet acepte una cancelación o devolución de un pedido de productos, se hará un cargo del 15% sobre el monto total de los productos cancelados o devueltos. Cualquier recomendación de producto ofrecida por MTnet es brindada como cortesía, sin ninguna garantía con respecto a su precisión o a la idoneidad para su propósito.",
  "• MTnet transfiere y adjudica todas las garantías transferibles obtenidas de los fabricantes de los productos, así como cualquier indemnidad de propiedad intelectual del fabricante de dichos productos. MTnet no confiere ninguna garantía más allá de la proporcionada por dicha transferencia y adjudicación.",
  "• El tiempo de entrega que se indica es estimado, el plazo de entrega se confirmará una vez que MTnet acepte por escrito su orden de compra. A menos que se indique lo contrario, todos los servicios se realizarán en el horario de 8:00 a.m. - 5:00 p.m. hora local, de lunes a viernes, excluyendo los días festivos oficiales.",
  "• Al ordenar los productos o servicios incluidos en esta cotización, está aceptando que las condiciones anteriores aplican a su compra, y que ningún otro término o condición (incluyendo cualquier término o condición incluido en su orden de compra) aplicará a los mismos.",
  "• Todos los pedidos están sujetos a la aprobación y aceptación de MTnet.",
].join("\n");

const DEFAULT_COMMERCIAL_TERMS_EN = [
  "• Payment & billing terms (Net {CREDITO} days): {HITOS_PAGO}",
  "• Taxes & validity: All prices are expressed in {MONEDA} and exclude 16% VAT (IVA). Prices are subject to change after the expiration date ({CADUCIDAD}) or if items are purchased separately.",
  "• Certain products are sold on a non-cancelable, non-returnable basis. Should MTnet accept a cancellation or return of a product order, a 15% restocking fee will apply to the total amount of the canceled or returned products. Any product recommendation offered by MTnet is provided as a courtesy, without any warranty regarding accuracy or fitness for a particular purpose.",
  "• MTnet transfers and assigns all transferable warranties obtained from the product manufacturers, as well as any manufacturer intellectual property indemnities. MTnet grants no warranties beyond those provided by such transfer and assignment.",
  "• Indicated delivery lead times are estimates; exact delivery dates will be confirmed once MTnet accepts your purchase order in writing. Unless otherwise stated, all services will be performed Monday through Friday, 8:00 a.m. - 5:00 p.m. local time, excluding official holidays.",
  "• By ordering the products or services included in this quotation, you agree that the foregoing terms and conditions apply to your purchase, and that no other terms or conditions (including any terms or conditions on your purchase order) shall apply.",
  "• All orders are subject to approval and acceptance by MTnet.",
].join("\n");

function resolveCommercialTermsLines(rawTerms, meta, payDisplay, isEn) {
  let tpl = String(rawTerms || "").trim();
  if (!tpl) {
    tpl = isEn ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
  } else if (!isEn && tpl === DEFAULT_COMMERCIAL_TERMS_EN) {
    tpl = DEFAULT_COMMERCIAL_TERMS_ES;
  } else if (isEn && tpl === DEFAULT_COMMERCIAL_TERMS_ES) {
    tpl = DEFAULT_COMMERCIAL_TERMS_EN;
  }
  const validityDays = parseInt(meta.validity_days || 10, 10);
  const expDateObj = new Date();
  expDateObj.setDate(expDateObj.getDate() + (isNaN(validityDays) ? 10 : validityDays));
  const expiresStr = meta.expires_date || expDateObj.toISOString().slice(0, 10);
  const resolved = tpl
    .replaceAll("{CREDITO}", String(meta.credit_days ?? 30))
    .replaceAll("{HITOS_PAGO}", String(payDisplay || (isEn ? "To be confirmed" : "Por definir")))
    .replaceAll("{MONEDA}", String(meta.currency || "USD"))
    .replaceAll("{CADUCIDAD}", expiresStr);
  return resolved.split("\n").map((s) => s.trim()).filter(Boolean);
}

const CLEAN_PROPOSAL_STATE = {
  project_uid: "",
  project_version: 1,
  alias: "",
  metadata: {
    quote_id: "SCJ2926-A01",
    company: "",
    contact: "",
    email: "",
    project: "",
    scope: "Solo suministro",
    created_by: "Tomas Orozco",
    author_email: "torozco@mtnet.com.mx",
    language: "Español",
    currency: "USD",
    validity_days: 10,
    credit_days: 30,
    delivery_weeks: "Por definir",
  },
  currency_control: {
    dof_rate: 18.54,
    protection_days: 90,
    projected_months: 3.0,
  },
  gp_config: {
    Material: 0.20,
    "MT Service": 0.40,
    "Inst. Specialized": 0.25,
    "Inst. Conduit": 0.25,
    "Inst. SCS": 0.50,
    "Travel Expenses": 0.30,
    "Additional Expenses": 0.20,
    general_discount: 0.0,
    mt_service_rate_usd: 45.0,
    mt_cloud_rate_usd: 60.0,
  },
  leasing: defaultLeasingConfig(),
  manual_category_costs: defaultManualCategoryCosts(),
  travel_table: {
    include_in_summary: false,
    personas: 0,
    dias: 0,
    avion: 0.0,
    comidas: 0.0,
    hotel: 0.0,
    taxis: 0.0,
    otros: 0.0,
    rows: [],
  },
  items: [],
  sections: [
    { section_id: "1", title: "Equipamiento de Cómputo e Infraestructura" }
  ],
  annexes: {
    architecture_image: "",
    diagram_description: "",
    excel_notes: {
      delivery_time: "Por definir",
      technical_assumptions: "",
      payment_terms_1: "",
      payment_terms_2: "",
      payment_terms_3: "",
    },
    word_details: {
      section_title: "",
      subtitle: "",
      antecedentes: "",
      justificacion_tecnica: "",
      justificacion: "",
      alcance_tecnico: "",
      entregables: "",
      bundle_narrative: "",
    },
    commercial_terms: DEFAULT_COMMERCIAL_TERMS_ES,
    pptx_details: {
      cover_title: "",
      cover_subtitle: "",
      cover_client_date: "",
      summary_headline: "",
      pillar_1_title: "",
      pillar_1_desc: "",
      pillar_2_title: "",
      pillar_2_desc: "",
      pillar_3_title: "",
      pillar_3_desc: "",
      pillar_4_title: "",
      pillar_4_desc: "",
      current_situation: [],
      proposed_solution: [],
      sequence_title: "",
      steps: [],
      sequence_footer: "",
    }
  }
};

let appState = JSON.parse(JSON.stringify(CLEAN_PROPOSAL_STATE));
appState.project_uid = generateProjectUid();
let lastCalculated = null;
let lastValidationResult = null;
let validatedVersion = null;
let isSuppressingTouch = false;

function ensureProjectIdentity() {
  if (!appState.project_uid) appState.project_uid = generateProjectUid();
  if (!appState.project_version || appState.project_version < 1) appState.project_version = 1;
}

function renderVersionStatusBadge() {
  ensureProjectIdentity();
  const ver = appState.project_version || 1;
  const folio = (appState.metadata && appState.metadata.quote_id) || "S/N";
  const badge = document.getElementById("tab3-version-status");
  if (badge) {
    const outdated = validatedVersion !== null && validatedVersion !== ver;
    if (outdated) {
      badge.textContent = `Folio ${folio} · Versión v${ver} · Cambios pendientes de re-validar`;
      badge.style.background = "#FEF3C7";
      badge.style.color = "#92400E";
      badge.style.borderColor = "#FCD34D";
    } else if (lastValidationResult && validatedVersion === ver) {
      if (lastValidationResult.ready_for_client) {
        badge.textContent = `Folio ${folio} · Versión v${ver} · Validado (${lastValidationResult.warnings.length} advertencia(s))`;
        badge.style.background = "#ECFDF5";
        badge.style.color = "#065F46";
        badge.style.borderColor = "#A7F3D0";
      } else {
        badge.textContent = `Folio ${folio} · Versión v${ver} · Bloqueado para cliente (${lastValidationResult.blocking_errors.length} error(es))`;
        badge.style.background = "#FEF2F2";
        badge.style.color = "#991B1B";
        badge.style.borderColor = "#FECACA";
      }
    } else {
      badge.textContent = `Folio ${folio} · Versión v${ver} · Sin validar`;
      badge.style.background = "#F1F5F9";
      badge.style.color = "#334155";
      badge.style.borderColor = "#CBD5E1";
    }
  }
}

function touchProjectVersion(reason) {
  if (isSuppressingTouch) return;
  ensureProjectIdentity();
  appState.project_version = Number(appState.project_version || 1) + 1;
  renderVersionStatusBadge();
  const prevBanner = document.getElementById("tab3-outdated-banner");
  if (prevBanner) {
    prevBanner.style.display = "block";
    prevBanner.textContent = `Vista previa actualizada a Versión v${appState.project_version} (${reason || "edición"}). Ejecuta "Validar Consistencia" antes de exportar como Listo para cliente.`;
  }
}

function clearTransientProjectInputs() {
  const textIds = [
    "chat-voice-input",
    "annex-raw-input",
    "supplier-file-input",
    "annex-file-input",
    "tab3-diag-upload",
    "tab3-diag-description",
  ];
  textIds.forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "";
  });
  const reply = document.getElementById("chat-assistant-reply");
  if (reply) {
    reply.innerHTML = "";
    reply.style.display = "none";
  }
  const warn = document.getElementById("tab3-diagram-ai-warning");
  if (warn) {
    warn.innerHTML = "";
    warn.style.display = "none";
  }
  const sum = document.getElementById("tab3-diagram-summary");
  if (sum) {
    sum.innerHTML = "";
    sum.style.display = "none";
  }
  const prog = document.getElementById("tab3-diagram-progress");
  if (prog) prog.style.display = "none";
  const supBadge = document.getElementById("badge-detected-supplier-curr");
  if (supBadge) supBadge.textContent = "Detección Automática USD / MXN";
  lastValidationResult = null;
  validatedVersion = null;
  const valPanel = document.getElementById("tab3-validation-panel");
  if (valPanel) {
    valPanel.style.display = "none";
    valPanel.innerHTML = "";
  }
  const outBanner = document.getElementById("tab3-outdated-banner");
  if (outBanner) outBanner.style.display = "none";
}

function fmtMoney(val) {
  const num = Number(val || 0);
  return "$" + num.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function parseFormattedMoney(str) {
  if (typeof str === "number") return str;
  const cleaned = String(str || "").replace(/[^0-9.\-]/g, "");
  const v = parseFloat(cleaned);
  return isNaN(v) ? 0.0 : v;
}

function excelRound(val, digits = 2) {
  const factor = Math.pow(10, digits);
  return val >= 0
    ? Math.floor(val * factor + 0.5) / factor
    : Math.ceil(val * factor - 0.5) / factor;
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.style.display = "block";
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    el.style.display = "none";
  }, 3600);
}

function switchTab(tabId, btnEl) {
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
  document.getElementById(tabId).classList.add("active");
  if (btnEl) btnEl.classList.add("active");
  updateLivePreviews();
}

function toggleImporterPanel() {
  const p = document.getElementById("importer-panel");
  p.style.display = p.style.display === "none" ? "block" : "none";
}

function onProtectionDaysChange() {
  const days = parseFloat(document.getElementById("ctrl-prot-days").value || "0");
  const months = Math.round((days / 30.0) * 100) / 100;
  document.getElementById("ctrl-proj-months").value = months;
  onCurrencyOrDofChange();
}

function onProjectedMonthsChange() {
  const months = parseFloat(document.getElementById("ctrl-proj-months").value || "0");
  const days = Math.round(months * 30);
  document.getElementById("ctrl-prot-days").value = days;
  onCurrencyOrDofChange();
}

function onCurrencyOrDofChange() {
  syncStateFromUI();
}

function evaluateTravelRow(r) {
  const unit = parseFloat(r.unit_cost || 0);
  const personas = parseFloat(r.personas || 1);
  const dias = parseFloat(r.dias || 1);
  const mode = r.formula_mode || "per_person_day";
  if (mode === "per_person_day") return unit * personas * dias;
  if (mode === "per_day") return unit * dias;
  if (mode === "per_person") return unit * personas;
  return unit;
}

/**
 * Motor matemático idéntico al Excel SCJ2926-A01.xlsm + Rubros Editables Directos
 */
function calculateLocal(state) {
  const currency = (state.metadata.currency || "USD").toUpperCase();
  const dofRate = parseFloat(state.currency_control.dof_rate || 18.54);
  const projMonths = parseFloat(state.currency_control.projected_months ?? 3.0);

  // N11: DLLS-MXN = N9 * POWER(1.01115, N10)
  const tcDllsMxn = dofRate * Math.pow(1.01115, projMonths);
  // N12: MXN-DLLS = N9 * POWER(0.991, N10)
  const tcMxnDlls = dofRate * Math.pow(0.991, projMonths);

  const gpMap = {
    Material: parseFloat(state.gp_config["Material"] ?? 0.20),
    "MT Service": parseFloat(state.gp_config["MT Service"] ?? 0.40),
    "Inst. Specialized": parseFloat(state.gp_config["Inst. Specialized"] ?? 0.25),
    "Inst. Conduit": parseFloat(state.gp_config["Inst. Conduit"] ?? 0.25),
    "Inst. SCS": parseFloat(state.gp_config["Inst. SCS"] ?? 0.50),
    "Travel Expenses": parseFloat(state.gp_config["Travel Expenses"] ?? 0.30),
    "Additional Expenses": parseFloat(state.gp_config["Additional Expenses"] ?? 0.20),
  };
  const disc = parseFloat(state.gp_config.general_discount || 0);

  const itemCatCosts = {
    Material: 0,
    "MT Service": 0,
    "Inst. Specialized": 0,
    "Inst. Conduit": 0,
    "Inst. SCS": 0,
    "Travel Expenses": 0,
    "Additional Expenses": 0,
  };

  let subtotalSale = 0;
  const calcItems = state.items.map((it, i) => {
    const qty = parseFloat(it.qty || 0);
    const subMxn = it.sub_costs_mxn || [];
    let baseMxn = parseFloat(it.base_cost_mxn || 0);
    let mxnFormula = it.base_cost_mxn_formula || null;

    if (subMxn.length > 1) {
      baseMxn = subMxn.reduce((acc, sc) => acc + parseFloat(sc.amount || 0), 0);
      const nonZero = subMxn.filter((sc) => parseFloat(sc.amount || 0) !== 0).map((sc) => parseFloat(sc.amount).toFixed(2));
      mxnFormula = nonZero.length > 1 ? "=" + nonZero.join("+") : null;
    }

    const subUsd = it.sub_costs_usd || [];
    let baseUsd = parseFloat(it.base_cost_usd || 0);
    let usdFormula = it.base_cost_usd_formula || null;

    if (subUsd.length > 1) {
      baseUsd = subUsd.reduce((acc, sc) => acc + parseFloat(sc.amount || 0), 0);
      const nonZeroU = subUsd.filter((sc) => parseFloat(sc.amount || 0) !== 0).map((sc) => parseFloat(sc.amount).toFixed(2));
      usdFormula = nonZeroU.length > 1 ? "=" + nonZeroU.join("+") : null;
    }

    const gpVar = parseFloat(it.gp_var || 0);
    const costVar = parseFloat(it.cost_var || 0);
    const cType = gpMap[it.cost_type] !== undefined ? it.cost_type : "Material";

    const unitCostUsd = (baseUsd + (tcMxnDlls ? baseMxn / tcMxnDlls : 0)) * (1 + costVar);
    const unitCostMxn = (baseUsd * tcDllsMxn + baseMxn) * (1 + costVar);
    const unitCost = currency === "USD" ? unitCostUsd : unitCostMxn;

    const totalCost = unitCost * qty;
    let denom = 1.0 - gpMap[cType] - gpVar;
    if (denom <= 0.0001) denom = 0.01;

    const unitPrice = excelRound(((1.0 - disc) * unitCost) / denom, 2);
    const amount = Math.round(qty * unitPrice * 100) / 100;
    const realGp = amount > 0 ? (amount - totalCost) / amount : 0;

    itemCatCosts[cType] = (itemCatCosts[cType] || 0) + totalCost;
    subtotalSale += amount;

    return {
      ...it,
      code: `1.${i + 1}`,
      qty,
      cost_type: cType,
      base_cost_usd: Math.round(baseUsd * 100) / 100,
      base_cost_usd_formula: usdFormula,
      base_cost_mxn: Math.round(baseMxn * 100) / 100,
      base_cost_mxn_formula: mxnFormula,
      gp_var: gpVar,
      cost_var: costVar,
      base_total_cost_usd: Math.round(baseUsd * (1 + costVar) * qty * 100) / 100,
      base_total_cost_mxn: Math.round(baseMxn * (1 + costVar) * qty * 100) / 100,
      unit_cost: unitCost,
      total_unit_cost_usd: Math.round(unitCostUsd * 100) / 100,
      total_unit_cost_mxn: Math.round(unitCostMxn * 100) / 100,
      total_cost_usd: Math.round(unitCostUsd * qty * 100) / 100,
      total_cost_mxn: Math.round(unitCostMxn * qty * 100) / 100,
      total_cost: Math.round(totalCost * 100) / 100,
      unit_price: unitPrice,
      amount,
      real_gp: realGp,
    };
  });

  // Calcular Renglones Dinámicos de Viáticos y Gastos Adicionales
  const trvRows = (state.travel_table && state.travel_table.rows) || [];
  const reflectTop = Boolean(state.travel_table && state.travel_table.include_in_summary);

  let totalViaticosMxn = 0;
  let totalViaticosPropCost = 0;
  let totalViaticosPropSale = 0;

  const calcTravelRows = trvRows.map((r) => {
    const rowOrig = evaluateTravelRow(r);
    const rCurr = (r.currency || "MXN").toUpperCase();
    const cType = gpMap[r.cost_type] !== undefined ? r.cost_type : "Travel Expenses";

    const rowMxn = rCurr === "MXN" ? rowOrig : rowOrig * tcDllsMxn;
    const rowPropCost =
      currency === "USD"
        ? rCurr === "USD"
          ? rowOrig
          : tcMxnDlls
          ? rowOrig / tcMxnDlls
          : 0
        : rCurr === "USD"
        ? rowOrig * tcDllsMxn
        : rowOrig;

    const cGp = gpMap[cType] ?? 0.30;
    const denom = Math.max(0.01, 1.0 - cGp);
    const rowPropSale = excelRound(((1.0 - disc) * rowPropCost) / denom, 2);

    totalViaticosMxn += rowMxn;
    totalViaticosPropCost += rowPropCost;
    totalViaticosPropSale += rowPropSale;

    if (reflectTop) {
      itemCatCosts[cType] = (itemCatCosts[cType] || 0) + rowPropCost;
    }

    return {
      ...r,
      row_total_orig: rowOrig,
      row_total_mxn: rowMxn,
      row_prop_cost: rowPropCost,
      row_prop_sale: rowPropSale,
    };
  });

  // Los montos manuales del Resumen Financiero derecho y el reflejo de viáticos actúan como costos directos
  // absorbidos por el proyecto: incrementan el Costo Total (K8), bajan la Utilidad (K10) y bajan el GP Global (K11).
  const manualCat = state.manual_category_costs || defaultManualCategoryCosts();
  const catCosts = { ...itemCatCosts };

  Object.keys(manualCat).forEach((k) => {
    const mVal = parseFloat(manualCat[k] || 0);
    if (mVal > 0) {
      catCosts[k] = (catCosts[k] || 0) + mVal;
    }
  });

  subtotalSale = Math.round(subtotalSale * 100) / 100;
  const totalCost = Object.values(catCosts).reduce((a, b) => a + b, 0);
  const profit = subtotalSale - totalCost;
  const globalGp = subtotalSale > 0 ? profit / subtotalSale : 0;
  const leaseCfg = normalizeLeasingConfig(state.leasing);
  const monthlyRent = leaseCfg.enabled ? Math.round(subtotalSale * leaseCfg.factor * 100) / 100 : 0;
  const monthlyRentIva = leaseCfg.enabled ? Math.round(monthlyRent * 1.16 * 100) / 100 : 0;

  return {
    tcDllsMxn,
    tcMxnDlls,
    pctDllsMxn: (Math.pow(1.01115, projMonths) - 1) * 100,
    pctMxnDlls: (1 / Math.pow(0.991, projMonths) - 1) * 100,
    itemCatCosts,
    catCosts,
    totalCost,
    subtotalSale,
    profit,
    globalGp,
    iva: subtotalSale * 0.16,
    totalWithIva: subtotalSale * 1.16,
    leasing: {
      ...leaseCfg,
      term_years: Math.round(leaseCfg.term_months / 12),
      monthly_rent: monthlyRent,
      monthly_rent_with_iva: monthlyRentIva,
    },
    totalViaticosMxn,
    totalViaticosPropCost,
    totalViaticosPropSale,
    travelRows: calcTravelRows,
    items: calcItems,
  };
}

function populateUIFromState() {
  isSuppressingTouch = true;
  try {
    ensureProjectIdentity();
    if (!appState.manual_category_costs) {
      appState.manual_category_costs = defaultManualCategoryCosts();
    }
    const m = appState.metadata;
    document.getElementById("ctrl-currency").value = m.currency || "USD";
    document.getElementById("ctrl-dof-rate").value = appState.currency_control.dof_rate || 18.54;
    document.getElementById("ctrl-prot-days").value = appState.currency_control.protection_days ?? 90;
    document.getElementById("ctrl-proj-months").value = appState.currency_control.projected_months ?? 3;

    document.getElementById("meta-quote-id").value = m.quote_id || "";
    document.getElementById("meta-company").value = m.company || "";
    document.getElementById("meta-project").value = m.project || "";
    if (!appState._manualAlias && window.MTnetProjects) {
      appState.alias = window.MTnetProjects.composeSaveName(m.quote_id, m.project);
    }
    const aliasInput = document.getElementById("meta-alias");
    if (aliasInput) {
      aliasInput.value = appState.alias || (window.MTnetProjects ? window.MTnetProjects.composeSaveName(m.quote_id, m.project) : "");
    }
    document.getElementById("meta-scope").value = m.scope || "";
    document.getElementById("meta-validity").value = m.validity_days ?? 10;
    document.getElementById("meta-credit").value = m.credit_days ?? 30;
    const isEn = String(m.language || "Español").toLowerCase().startsWith("ingl") || String(m.language || "").toLowerCase().startsWith("en");
    const tbdStr = isEn ? "To be confirmed" : "Por definir";
    const delivVal = m.delivery_weeks || (appState.annexes && appState.annexes.excel_notes && appState.annexes.excel_notes.delivery_time) || tbdStr;
    const delivInput = document.getElementById("meta-delivery-weeks");
    if (delivInput) delivInput.value = delivVal;
    const trvDelivInput = document.getElementById("trv-delivery-weeks");
    if (trvDelivInput) trvDelivInput.value = delivVal;
    document.getElementById("meta-lang").value = m.language || "Español";
    document.getElementById("meta-author").value = m.created_by || "Tomas Orozco";
    if (document.getElementById("meta-email")) {
      document.getElementById("meta-email").value = m.author_email || "info@mtnet.com.mx";
    }

    const g = appState.gp_config;
    document.getElementById("gp-mat").value = Math.round((g["Material"] ?? 0.2) * 100);
    document.getElementById("gp-serv").value = Math.round((g["MT Service"] ?? 0.4) * 100);
    document.getElementById("gp-spec").value = Math.round((g["Inst. Specialized"] ?? 0.25) * 100);
    document.getElementById("gp-cond").value = Math.round((g["Inst. Conduit"] ?? 0.25) * 100);
    document.getElementById("gp-scs").value = Math.round((g["Inst. SCS"] ?? 0.5) * 100);
    document.getElementById("gp-trav").value = Math.round((g["Travel Expenses"] ?? 0.3) * 100);
    document.getElementById("gp-add").value = Math.round((g["Additional Expenses"] ?? 0.2) * 100);
    document.getElementById("gp-disc").value = Math.round((g.general_discount ?? 0) * 100);
    document.getElementById("rate-mt-serv").value = g.mt_service_rate_usd ?? 45;
    document.getElementById("rate-mt-cloud").value = g.mt_cloud_rate_usd ?? 60;

    const t = appState.travel_table;
    document.getElementById("chk-reflect-travel-top").checked = Boolean(t.include_in_summary);
    document.getElementById("trv-global-personas").value = t.personas ?? 0;
    document.getElementById("trv-global-dias").value = t.dias ?? 0;

    appState.leasing = normalizeLeasingConfig(appState.leasing);
    const ls = appState.leasing;
    const chkLease = document.getElementById("chk-lease-enabled");
    const termLease = document.getElementById("lease-term-months");
    const facLease = document.getElementById("lease-factor");
    const inlineLease = document.getElementById("lease-inline-controls");
    if (chkLease) chkLease.checked = Boolean(ls.enabled);
    if (termLease) termLease.value = String(ls.term_months || 36);
    if (facLease) facLease.value = String(ls.factor ?? 0.031);
    if (inlineLease) inlineLease.style.display = ls.enabled ? "flex" : "none";

    const ax = appState.annexes || {};
    const xl = ax.excel_notes || {};
    const wd = ax.word_details || {};
    const pt = ax.pptx_details || {};
    const voiceEl = document.getElementById("chat-voice-input");
    if (voiceEl && typeof ax.user_prompt === "string" && ax.user_prompt.trim()) {
      voiceEl.value = ax.user_prompt;
    }
    document.getElementById("anx-xl-delivery").value = xl.delivery_time || "";
    document.getElementById("anx-xl-assumptions").value = xl.technical_assumptions || "";
    document.getElementById("anx-xl-pay1").value = xl.payment_terms_1 || "";
    document.getElementById("anx-xl-pay2").value = xl.payment_terms_2 || "";
    document.getElementById("anx-xl-pay3").value = xl.payment_terms_3 || "";

    document.getElementById("anx-w-title").value = wd.section_title || "";
    document.getElementById("anx-w-subtitle").value = wd.subtitle || "";
    document.getElementById("anx-w-antecedentes").value = wd.antecedentes || "";
    const justEl = document.getElementById("anx-w-justificacion");
    if (justEl) justEl.value = wd.justificacion_tecnica || wd.justificacion || "";
    document.getElementById("anx-w-alcance").value = wd.alcance_tecnico || "";
    document.getElementById("anx-w-entregables").value = wd.entregables || "";
    const isEnLangPop = String((appState.metadata && appState.metadata.language) || "Español").toLowerCase().startsWith("ingl");
    const defaultTermsForLang = isEnLangPop ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
    if (!appState.annexes) appState.annexes = {};
    if (!String(ax.commercial_terms || "").trim()) {
      appState.annexes.commercial_terms = defaultTermsForLang;
    }
    const termsEditorEl = document.getElementById("commercial-terms-editor");
    if (termsEditorEl) {
      termsEditorEl.value = appState.annexes.commercial_terms || defaultTermsForLang;
    }
    const diagDescInput = document.getElementById("tab3-diag-description");
    if (diagDescInput) diagDescInput.value = ax.diagram_description || "";

    document.getElementById("anx-p-cover-title").value = pt.cover_title || "";
    document.getElementById("anx-p-cover-sub").value = pt.cover_subtitle || "";
    document.getElementById("anx-p-headline").value = pt.summary_headline || "";
    document.getElementById("anx-p-p1-title").value = pt.pillar_1_title || "";
    document.getElementById("anx-p-p1-desc").value = pt.pillar_1_desc || "";
    document.getElementById("anx-p-p2-title").value = pt.pillar_2_title || "";
    document.getElementById("anx-p-p2-desc").value = pt.pillar_2_desc || "";
    document.getElementById("anx-p-current").value = (pt.current_situation || []).join("\n");
    document.getElementById("anx-p-proposed").value = (pt.proposed_solution || []).join("\n");
    const seqTitleEl = document.getElementById("anx-p-seq-title");
    if (seqTitleEl) seqTitleEl.value = pt.sequence_title || "";
    const stepsEl = document.getElementById("anx-p-steps");
    if (stepsEl) {
      stepsEl.value = (pt.steps || [])
        .map((st) => (Array.isArray(st) ? `${st[0] || ""} | ${st[1] || ""}` : `${st.title || ""} | ${st.desc || ""}`))
        .filter((s) => s.replace("|", "").trim())
        .join("\n");
    }
    const seqFooterEl = document.getElementById("anx-p-seq-footer");
    if (seqFooterEl) seqFooterEl.value = pt.sequence_footer || "";

    if (ax.architecture_image) {
      applyDiagramImage(ax.architecture_image);
      setDiagramBadges("✓ Diagrama Listo para Word y PPTX", "#10B981");
    } else {
      resetDiagramPreviewUI();
    }

    recalculateAndRender();
    renderVersionStatusBadge();
  } finally {
    isSuppressingTouch = false;
  }
}

function syncStateFromUI() {
  appState.metadata.currency = document.getElementById("ctrl-currency").value;
  appState.currency_control.dof_rate = parseFloat(document.getElementById("ctrl-dof-rate").value || 18.54);
  appState.currency_control.protection_days = parseInt(document.getElementById("ctrl-prot-days").value || 90, 10);
  appState.currency_control.projected_months = parseFloat(document.getElementById("ctrl-proj-months").value || 3);

  appState.metadata.quote_id = document.getElementById("meta-quote-id").value;
  appState.metadata.company = document.getElementById("meta-company").value;
  appState.metadata.project = document.getElementById("meta-project").value;
  const aliasInputEl = document.getElementById("meta-alias");
  if (aliasInputEl) {
    appState.alias = aliasInputEl.value;
  }
  appState.metadata.scope = document.getElementById("meta-scope").value;
  appState.metadata.validity_days = parseInt(document.getElementById("meta-validity").value || 10, 10);
  appState.metadata.credit_days = parseInt(document.getElementById("meta-credit").value || 30, 10);
  const delivInput = document.getElementById("meta-delivery-weeks");
  if (delivInput) {
    const isEnLang = String(document.getElementById("meta-lang").value || "Español").toLowerCase().startsWith("ingl");
    const dVal = delivInput.value.trim() || (isEnLang ? "To be confirmed" : "Por definir");
    appState.metadata.delivery_weeks = dVal;
    if (!appState.annexes) appState.annexes = {};
    if (!appState.annexes.excel_notes) appState.annexes.excel_notes = {};
    appState.annexes.excel_notes.delivery_time = dVal;
  }
  const prevLang = appState.metadata.language || "Español";
  const newLang = document.getElementById("meta-lang").value;
  appState.metadata.language = newLang;
  appState.metadata.created_by = document.getElementById("meta-author").value;
  if (document.getElementById("meta-email")) {
    appState.metadata.author_email = document.getElementById("meta-email").value;
  }
  if (prevLang !== newLang) {
    const isNewEn = String(newLang || "").toLowerCase().startsWith("ingl");
    const curTerms = String((appState.annexes && appState.annexes.commercial_terms) || "").trim();
    if (!curTerms || curTerms === DEFAULT_COMMERCIAL_TERMS_ES || curTerms === DEFAULT_COMMERCIAL_TERMS_EN) {
      if (!appState.annexes) appState.annexes = {};
      appState.annexes.commercial_terms = isNewEn ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
      const termsEditorEl = document.getElementById("commercial-terms-editor");
      if (termsEditorEl) termsEditorEl.value = appState.annexes.commercial_terms;
    }
    setTimeout(() => {
      const hasVoice = document.getElementById("chat-voice-input") && document.getElementById("chat-voice-input").value.trim().length > 0;
      autoDeduceAnnexes(hasVoice);
    }, 30);
  }

  appState.gp_config["Material"] = parseFloat(document.getElementById("gp-mat").value || 20) / 100.0;
  appState.gp_config["MT Service"] = parseFloat(document.getElementById("gp-serv").value || 40) / 100.0;
  appState.gp_config["Inst. Specialized"] = parseFloat(document.getElementById("gp-spec").value || 25) / 100.0;
  appState.gp_config["Inst. Conduit"] = parseFloat(document.getElementById("gp-cond").value || 25) / 100.0;
  appState.gp_config["Inst. SCS"] = parseFloat(document.getElementById("gp-scs").value || 50) / 100.0;
  appState.gp_config["Travel Expenses"] = parseFloat(document.getElementById("gp-trav").value || 30) / 100.0;
  appState.gp_config["Additional Expenses"] = parseFloat(document.getElementById("gp-add").value || 20) / 100.0;
  appState.gp_config.general_discount = parseFloat(document.getElementById("gp-disc").value || 0) / 100.0;
  appState.gp_config.mt_service_rate_usd = parseFloat(document.getElementById("rate-mt-serv").value || 45);
  appState.gp_config.mt_cloud_rate_usd = parseFloat(document.getElementById("rate-mt-cloud").value || 60);

  appState.leasing = normalizeLeasingConfig(appState.leasing);
  const chkLease = document.getElementById("chk-lease-enabled");
  const termLease = document.getElementById("lease-term-months");
  const facLease = document.getElementById("lease-factor");
  if (chkLease) appState.leasing.enabled = Boolean(chkLease.checked);
  if (termLease) {
    const tVal = parseInt(termLease.value || "36", 10);
    appState.leasing.term_months = [36, 48, 60].includes(tVal) ? tVal : 36;
  }
  if (facLease) {
    const fVal = parseFloat(facLease.value);
    if (Number.isFinite(fVal) && fVal >= 0) {
      appState.leasing.factor = fVal;
      appState.leasing.factors_by_term[String(appState.leasing.term_months)] = fVal;
    }
  }
  const inlineLease = document.getElementById("lease-inline-controls");
  if (inlineLease) inlineLease.style.display = appState.leasing.enabled ? "flex" : "none";

  const termsEditorEl = document.getElementById("commercial-terms-editor");
  if (termsEditorEl) {
    if (!appState.annexes) appState.annexes = {};
    appState.annexes.commercial_terms = termsEditorEl.value;
  }
  recalculateAndRender();
}

function syncCommercialTermsFromUI() {
  if (!appState.annexes) appState.annexes = {};
  const el = document.getElementById("commercial-terms-editor");
  if (el) {
    appState.annexes.commercial_terms = el.value;
    markProjectDirty();
    refreshLivePreviews();
  }
}

function resetDefaultCommercialTerms() {
  const isEn = String((appState.metadata && appState.metadata.language) || "Español").toLowerCase().startsWith("ingl");
  const defTerms = isEn ? DEFAULT_COMMERCIAL_TERMS_EN : DEFAULT_COMMERCIAL_TERMS_ES;
  if (!appState.annexes) appState.annexes = {};
  appState.annexes.commercial_terms = defTerms;
  const el = document.getElementById("commercial-terms-editor");
  if (el) el.value = defTerms;
  markProjectDirty();
  refreshLivePreviews();
  showToast("↺ Términos y condiciones comerciales restablecidos por defecto.");
}

function _stripAutoLeasingText(txt) {
  let out = String(txt || "");
  out = out.replace(/\n{0,2}(?:Esta propuesta contempla un esquema de Arrendamiento Puro|This proposal incorporates a \d+-month|Esquema de Arrendamiento Puro a|Pure Operating Lease \()[\s\S]*?(?=\n{2}|$)/gi, "");
  return out.trim();
}

function onLeaseToggle() {
  appState.leasing = normalizeLeasingConfig(appState.leasing);
  const chk = document.getElementById("chk-lease-enabled");
  const enabled = Boolean(chk && chk.checked);
  appState.leasing.enabled = enabled;
  const inline = document.getElementById("lease-inline-controls");
  if (inline) inline.style.display = enabled ? "flex" : "none";
  if (!enabled) {
    const pay1El = document.getElementById("anx-xl-pay1");
    if (pay1El && /^(?:Esquema de Arrendamiento Puro|Pure Operating Lease)/i.test(pay1El.value.trim())) {
      const isEn = String(appState.metadata?.language || "").toLowerCase().startsWith("ingl") || String(appState.metadata?.language || "").toLowerCase().startsWith("en");
      pay1El.value = isEn ? "To be confirmed" : "Por definir";
    }
    const assumpEl = document.getElementById("anx-xl-assumptions");
    if (assumpEl && /Arrendamiento Puro|Operating Lease/i.test(assumpEl.value)) {
      assumpEl.value = _stripAutoLeasingText(assumpEl.value);
    }
    const justEl = document.getElementById("anx-w-justificacion");
    if (justEl && /Arrendamiento Puro|Operating Lease/i.test(justEl.value)) {
      justEl.value = _stripAutoLeasingText(justEl.value);
    }
    if (typeof syncAnnexFromUI === "function") syncAnnexFromUI();
  }
  recalculateAndRender();
  if (enabled) {
    const ls = appState.leasing;
    showToast(`🏦 Arrendamiento Puro activado (${ls.term_months}m · factor ${ls.factor}). Se incluirá comparativa OPEX 100% deducible en Word y PPTX.`);
  } else {
    showToast("ℹ️ Arrendamiento Puro desactivado: la propuesta vuelve a modalidad de compra tradicional sin comparativa OPEX.");
  }
}

function onLeaseTermChange() {
  appState.leasing = normalizeLeasingConfig(appState.leasing);
  const sel = document.getElementById("lease-term-months");
  const term = parseInt((sel && sel.value) || "36", 10);
  const validTerm = [36, 48, 60].includes(term) ? term : 36;
  appState.leasing.term_months = validTerm;
  const presetFactor = parseFloat(appState.leasing.factors_by_term[String(validTerm)] ?? DEFAULT_LEASING_FACTORS[String(validTerm)]);
  appState.leasing.factor = Number.isFinite(presetFactor) ? presetFactor : DEFAULT_LEASING_FACTORS[String(validTerm)];
  const facInp = document.getElementById("lease-factor");
  if (facInp) facInp.value = String(appState.leasing.factor);
  recalculateAndRender();
}

function onLeaseFactorChange() {
  appState.leasing = normalizeLeasingConfig(appState.leasing);
  const facInp = document.getElementById("lease-factor");
  const fVal = parseFloat((facInp && facInp.value) || "0");
  appState.leasing.factor = Number.isFinite(fVal) && fVal >= 0 ? fVal : 0;
  appState.leasing.factors_by_term[String(appState.leasing.term_months)] = appState.leasing.factor;
  recalculateAndRender();
}

function unformatCatInput(el, catKey) {
  const mVal = parseFloat((appState.manual_category_costs && appState.manual_category_costs[catKey]) || 0);
  el.value = mVal > 0 ? String(mVal) : "";
  el.select();
}

function commitCatInput(el, catKey) {
  if (!appState.manual_category_costs) appState.manual_category_costs = defaultManualCategoryCosts();
  const num = parseFormattedMoney(el.value);
  appState.manual_category_costs[catKey] = Math.max(0, num);
  recalculateAndRender();
}

function unformatMoneyInput(el, rawVal) {
  const num = parseFloat(rawVal || 0);
  el.value = num !== 0 ? String(num) : "";
  el.select();
}

function syncAnnexFromUI(sourceTag) {
  const xlDeliv = document.getElementById("anx-xl-delivery").value;
  appState.annexes.excel_notes = {
    delivery_time: xlDeliv,
    technical_assumptions: document.getElementById("anx-xl-assumptions").value,
    payment_terms_1: document.getElementById("anx-xl-pay1").value,
    payment_terms_2: document.getElementById("anx-xl-pay2").value,
    payment_terms_3: document.getElementById("anx-xl-pay3").value,
  };
  if (xlDeliv !== undefined) {
    const trimmedDeliv = String(xlDeliv || "").trim();
    if (trimmedDeliv) {
      appState.metadata.delivery_weeks = trimmedDeliv;
      const mDelivEl = document.getElementById("meta-delivery-weeks");
      if (mDelivEl && mDelivEl.value !== trimmedDeliv) mDelivEl.value = trimmedDeliv;
      const tDelivEl = document.getElementById("trv-delivery-weeks");
      if (tDelivEl && tDelivEl.value !== trimmedDeliv) tDelivEl.value = trimmedDeliv;
    }
  }
  const justVal = document.getElementById("anx-w-justificacion") ? document.getElementById("anx-w-justificacion").value : "";
  const diagDescEl = document.getElementById("tab3-diag-description");
  if (diagDescEl) appState.annexes.diagram_description = diagDescEl.value;
  appState.annexes.word_details = {
    ...(appState.annexes.word_details || {}),
    section_title: document.getElementById("anx-w-title").value,
    subtitle: document.getElementById("anx-w-subtitle").value,
    antecedentes: document.getElementById("anx-w-antecedentes").value,
    justificacion_tecnica: justVal,
    justificacion: justVal,
    alcance_tecnico: document.getElementById("anx-w-alcance").value,
    entregables: document.getElementById("anx-w-entregables").value,
  };
  const seqTitleEl = document.getElementById("anx-p-seq-title");
  const seqFooterEl = document.getElementById("anx-p-seq-footer");
  const stepsEl = document.getElementById("anx-p-steps");
  const parsedSteps = stepsEl
    ? stepsEl.value
        .split("\n")
        .map((ln) => ln.trim())
        .filter(Boolean)
        .map((ln) => {
          const pipeIdx = ln.indexOf("|");
          return pipeIdx >= 0
            ? [ln.slice(0, pipeIdx).trim(), ln.slice(pipeIdx + 1).trim()]
            : [ln, ""];
        })
    : undefined;

  appState.annexes.pptx_details = {
    ...(appState.annexes.pptx_details || {}),
    cover_title: document.getElementById("anx-p-cover-title").value,
    cover_subtitle: document.getElementById("anx-p-cover-sub").value,
    summary_headline: document.getElementById("anx-p-headline").value,
    pillar_1_title: document.getElementById("anx-p-p1-title").value,
    pillar_1_desc: document.getElementById("anx-p-p1-desc").value,
    pillar_2_title: document.getElementById("anx-p-p2-title").value,
    pillar_2_desc: document.getElementById("anx-p-p2-desc").value,
    current_situation: document.getElementById("anx-p-current").value.split("\n").filter((x) => x.trim()),
    proposed_solution: document.getElementById("anx-p-proposed").value.split("\n").filter((x) => x.trim()),
    ...(seqTitleEl ? { sequence_title: seqTitleEl.value.trim() } : {}),
    ...(seqFooterEl ? { sequence_footer: seqFooterEl.value.trim() } : {}),
    ...(parsedSteps !== undefined ? { steps: parsedSteps } : {}),
    ...(sourceTag === "justification" ? { justification_bullets: [], justification_footer: "" } : {}),
  };
  touchProjectVersion("anexos");
  updateLivePreviews();
}

function recalculateAndRender() {
  lastCalculated = calculateLocal(appState);
  if (!isSuppressingTouch) {
    touchProjectVersion("cotización");
  } else {
    renderVersionStatusBadge();
  }
  const curr = appState.metadata.currency || "USD";
  const m = appState.metadata;
  const isEn = String(m.language || "Español").toLowerCase().startsWith("ingl") || String(m.language || "").toLowerCase().startsWith("en");

  // 1. Actualizar Encabezado Superior (Cuadro Azul de GP Global + Nombre del Proyecto)
  const gpStr = (lastCalculated.globalGp * 100).toFixed(1) + "%";
  document.getElementById("hdr-gp-pct").textContent = gpStr;
  document.getElementById("hdr-subtotal-pill").textContent = `${fmtMoney(lastCalculated.subtotalSale)} ${curr}`;
  document.getElementById("hdr-quote-folio").textContent = `FOLIO ${m.quote_id || "S/N"} · ${(m.scope || "PROPUESTA").toUpperCase()}`;
  document.getElementById("hdr-project-title").textContent = `${m.company || "Cliente"} — ${m.project || "Proyecto"}`;
  document.getElementById("hdr-project-meta").textContent =
    `Utilidad: ${fmtMoney(lastCalculated.profit)} ${curr} · Costo Total: ${fmtMoney(lastCalculated.totalCost)} ${curr} · T.C. DOF: $${Number(appState.currency_control.dof_rate || 18.54).toFixed(2)}`;

  // 2. Actualizar Control Cambiario en la Columna Derecha
  document.getElementById("lbl-tc-dlls-mxn").textContent = "$" + lastCalculated.tcDllsMxn.toFixed(4);
  document.getElementById("lbl-tc-mxn-dlls").textContent = "$" + lastCalculated.tcMxnDlls.toFixed(4);
  document.getElementById("lbl-pct-dlls-mxn").textContent = `(+${lastCalculated.pctDllsMxn.toFixed(2)}%)`;
  document.getElementById("lbl-pct-mxn-dlls").textContent = `(+${lastCalculated.pctMxnDlls.toFixed(2)}% prot.)`;
  const activeDirEl = document.getElementById("lbl-active-direction");
  if (activeDirEl) {
    activeDirEl.textContent = curr === "MXN" ? "Activa N11: USD → MXN" : "Activa N12: MXN → USD";
  }

  // 3. Actualizar Resumen Financiero en la Columna Derecha (J1:K11)
  document.getElementById("badge-curr-summary").textContent = curr;
  document.getElementById("sum-mat").textContent = fmtMoney(lastCalculated.catCosts["Material"]);

  const editableCats = [
    { key: "MT Service", inputId: "man-cat-serv", subId: "sub-lbl-serv" },
    { key: "Inst. Specialized", inputId: "man-cat-spec", subId: "sub-lbl-spec" },
    { key: "Inst. Conduit", inputId: "man-cat-cond", subId: "sub-lbl-cond" },
    { key: "Inst. SCS", inputId: "man-cat-scs", subId: "sub-lbl-scs" },
    { key: "Travel Expenses", inputId: "man-cat-trav", subId: "sub-lbl-trav" },
    { key: "Additional Expenses", inputId: "man-cat-add", subId: "sub-lbl-add" },
  ];

  editableCats.forEach((c) => {
    const inp = document.getElementById(c.inputId);
    const subEl = document.getElementById(c.subId);
    const fromItems = lastCalculated.itemCatCosts[c.key] || 0;
    const totalCat = lastCalculated.catCosts[c.key] || 0;
    if (subEl && c.key !== "Additional Expenses") {
      subEl.textContent = fromItems > 0 ? `Partidas: ${fmtMoney(fromItems)}` : `Directo / Manual`;
    }
    if (inp && document.activeElement !== inp) {
      inp.value = fmtMoney(totalCat);
    }
  });

  document.getElementById("sum-total-cost").textContent = fmtMoney(lastCalculated.totalCost);
  document.getElementById("sum-sale").textContent = fmtMoney(lastCalculated.subtotalSale);
  document.getElementById("sum-profit").textContent = fmtMoney(lastCalculated.profit);
  document.getElementById("sum-iva").textContent = fmtMoney(lastCalculated.iva);
  document.getElementById("sum-total-iva").textContent = fmtMoney(lastCalculated.totalWithIva);
  document.getElementById("sum-gp-pct").textContent = gpStr;

  const lsCalc = lastCalculated.leasing || {};
  const lblLeaseMo = document.getElementById("lbl-lease-monthly");
  if (lblLeaseMo) lblLeaseMo.textContent = `${fmtMoney(lsCalc.monthly_rent || 0)} ${curr}/mes`;
  const kpiLeaseRow = document.getElementById("kpi-row-lease");
  if (kpiLeaseRow) {
    kpiLeaseRow.style.display = lsCalc.enabled ? "flex" : "none";
    const sTerm = document.getElementById("sum-lease-term");
    const sFac = document.getElementById("sum-lease-factor");
    const sRent = document.getElementById("sum-lease-rent");
    if (sTerm) sTerm.textContent = `${lsCalc.term_months || 36}m`;
    if (sFac) sFac.textContent = Number(lsCalc.factor || 0).toFixed(4);
    if (sRent) sRent.textContent = `${fmtMoney(lsCalc.monthly_rent || 0)} /mes`;
  }

  document.getElementById("lbl-subtotal-bar-title").textContent = isEn ? `Subtotal (${curr})` : `Subtotal (${curr})`;
  document.getElementById("lbl-subtotal-bar-amount").textContent = fmtMoney(lastCalculated.subtotalSale);

  // 4. Actualizar Encabezados Dinámicos de la Tabla de Partidas según Moneda e Idioma
  const thPrice = document.getElementById("th-col-price");
  if (thPrice) thPrice.textContent = isEn ? `Unit Price (${curr})` : `P. Unit. (${curr})`;
  const thAmt = document.getElementById("th-col-amount");
  if (thAmt) thAmt.textContent = isEn ? `Amount (${curr})` : `Monto (${curr})`;
  if (document.getElementById("th-col-vendor")) document.getElementById("th-col-vendor").textContent = isEn ? "Brand" : "Marca";
  if (document.getElementById("th-col-desc")) document.getElementById("th-col-desc").textContent = isEn ? "Description / Specifications" : "Descripción / Especificaciones";
  if (document.getElementById("th-col-sku")) document.getElementById("th-col-sku").textContent = isEn ? "Part Number" : "Núm. Parte";
  if (document.getElementById("th-col-qty")) document.getElementById("th-col-qty").textContent = isEn ? "Qty" : "Cant.";
  if (document.getElementById("th-col-unit")) document.getElementById("th-col-unit").textContent = isEn ? "Unit" : "Unid.";
  if (document.getElementById("th-col-ctype")) document.getElementById("th-col-ctype").textContent = isEn ? "Cost Type (J)" : "Tipo Costo (J)";
  if (document.getElementById("th-col-cusd")) document.getElementById("th-col-cusd").textContent = isEn ? "Unit Cost USD + ∑" : "Costo Unit. USD + ∑";
  if (document.getElementById("th-col-tot-usd")) document.getElementById("th-col-tot-usd").textContent = isEn ? "Total Cost USD" : "Costo Total USD";
  if (document.getElementById("th-col-cmxn")) document.getElementById("th-col-cmxn").textContent = isEn ? "Unit Cost MXN + ∑" : "Costo Unit. MXN + ∑";
  if (document.getElementById("th-col-tot-mxn")) document.getElementById("th-col-tot-mxn").textContent = isEn ? "Total Cost MXN" : "Costo Total MXN";
  if (document.getElementById("th-col-tot-prop")) document.getElementById("th-col-tot-prop").textContent = isEn ? `Total Cost (${curr})` : `Costo Total (${curr})`;
  if (document.getElementById("th-col-gp")) document.getElementById("th-col-gp").textContent = isEn ? "GP (K)" : "GP (K)";

  document.getElementById("lbl-total-viaticos").textContent = `${fmtMoney(lastCalculated.totalViaticosMxn)} MXN`;
  document.getElementById("lbl-viaticos-prop-cost").textContent = `${fmtMoney(lastCalculated.totalViaticosPropCost)} ${curr}`;
  document.getElementById("lbl-viaticos-prop-sale").textContent = `${fmtMoney(lastCalculated.totalViaticosPropSale)} ${curr}`;

  renderTargetItemSelector();
  renderItemsTable();
  renderTravelRowsTable();
  updateLivePreviews();
}

function renderTargetItemSelector() {
  const sel = document.getElementById("sel-target-item-for-extras");
  if (!sel || !lastCalculated) return;
  const prevVal = sel.value;
  sel.innerHTML = lastCalculated.items
    .map((it, idx) => {
      const shortDesc = String(it.description || "").split("\n")[0].replace("Modelo:", "").trim().slice(0, 26);
      return `<option value="${idx}">Partida ${it.code} · ${escapeHtml(it.vendor)} ${escapeHtml(shortDesc)}</option>`;
    })
    .join("");
  if (prevVal && sel.querySelector(`option[value="${prevVal}"]`)) {
    sel.value = prevVal;
  } else if (lastCalculated.items.length >= 4) {
    sel.value = "3";
  }
}

function renderItemsTable() {
  const tbody = document.getElementById("items-tbody");
  const hideZero = document.getElementById("chk-hide-zero").checked;
  tbody.innerHTML = "";

  const costTypes = [
    "Material",
    "MT Service",
    "Inst. Specialized",
    "Inst. Conduit",
    "Inst. SCS",
    "Travel Expenses",
    "Additional Expenses",
  ];

  const curr = appState.metadata.currency || "USD";
  lastCalculated.items.forEach((it, idx) => {
    if (hideZero && it.qty <= 0) return;

    const tr = document.createElement("tr");
    if (it.qty <= 0) tr.className = "zero-qty-row";

    const optsHtml = costTypes
      .map((ct) => `<option value="${ct}" ${it.cost_type === ct ? "selected" : ""}>${ct}</option>`)
      .join("");

    const subMxnCount = (it.sub_costs_mxn || []).filter((sc) => parseFloat(sc.amount || 0) > 0).length || (it.sub_costs_mxn || []).length;
    const subMxnFormula = it.base_cost_mxn_formula || "";
    const subMxnBadgeText =
      subMxnCount > 1 && subMxnFormula
        ? (subMxnFormula.length <= 34 ? `∑ ${subMxnCount} costos (${subMxnFormula})` : `∑ ${subMxnCount} componentes`)
        : `+ Sub-costo / Adic.`;

    const subUsdCount = (it.sub_costs_usd || []).filter((sc) => parseFloat(sc.amount || 0) > 0).length || (it.sub_costs_usd || []).length;
    const subUsdFormula = it.base_cost_usd_formula || "";
    const subUsdBadgeText =
      subUsdCount > 1 && subUsdFormula
        ? (subUsdFormula.length <= 34 ? `∑ ${subUsdCount} costos (${subUsdFormula})` : `∑ ${subUsdCount} componentes`)
        : `+ Sub-costo / Adic.`;

    tr.innerHTML = `
      <td style="font-weight:700;text-align:center;">${it.code}</td>
      <td><input type="text" value="${escapeHtml(it.vendor)}" onchange="updateItemField(${idx}, 'vendor', this.value)" /></td>
      <td><textarea rows="1" onchange="updateItemField(${idx}, 'description', this.value)">${escapeHtml(it.description)}</textarea></td>
      <td><input type="text" value="${escapeHtml(it.part_number)}" onchange="updateItemField(${idx}, 'part_number', this.value)" /></td>
      <td><input type="number" min="0" step="any" style="width:100%;min-width:80px;text-align:center;font-weight:700;" value="${it.qty}" onchange="updateItemField(${idx}, 'qty', parseFloat(this.value || 0))" onkeydown="if(event.key==='Enter'){this.blur();}" /></td>
      <td>
        <input type="text" style="text-align:center;" value="${escapeHtml(it.unit)}" onchange="updateItemField(${idx}, 'unit', this.value)" />
        <input type="text" placeholder="Entrega opc." value="${escapeHtml(it.delivery_time || '')}" onchange="updateItemField(${idx}, 'delivery_time', this.value)" title="Tiempo de entrega opcional para esta partida (habilita columna Entrega en Word)" style="margin-top:4px;font-size:10px;text-align:center;color:#0F766E;background:#F0FDFA;border-color:#CCFBF1;padding:2px 4px;" />
      </td>
      <td class="cell-computed cell-price">${fmtMoney(it.unit_price)}</td>
      <td class="cell-computed cell-amount">${fmtMoney(it.amount)}</td>
      <td style="background:#F8FAFC;">
        <select onchange="updateItemField(${idx}, 'cost_type', this.value)">${optsHtml}</select>
      </td>
      <td style="background:#F8FAFC;">
        <input type="text" class="money-input" value="${fmtMoney(it.base_cost_usd)}"
          onfocus="unformatMoneyInput(this, ${it.base_cost_usd})"
          onblur="updateBaseCostUsdDirect(${idx}, parseFormattedMoney(this.value))" />
        <div style="text-align:right;">
          <span class="subcost-pill" onclick="toggleSubCostDrawer(${idx}, 'USD')" title="Sumar costos adicionales o componentes en USD (Columna O del Excel)">
            ${escapeHtml(subUsdBadgeText)}
          </span>
        </div>
      </td>
      <td class="cell-computed cell-cost" style="background:#F8FAFC;" title="Costo Total USD = Costo Unit. USD (${fmtMoney(it.base_cost_usd)}) × Cant. (${it.qty})">${fmtMoney(it.base_total_cost_usd)}</td>
      <td style="background:#F8FAFC;">
        <input type="text" class="money-input" value="${fmtMoney(it.base_cost_mxn)}"
          onfocus="unformatMoneyInput(this, ${it.base_cost_mxn})"
          onblur="updateBaseCostMxnDirect(${idx}, parseFormattedMoney(this.value))" />
        <div style="text-align:right;">
          <span class="subcost-pill" onclick="toggleSubCostDrawer(${idx}, 'MXN')" title="Sumar costos adicionales o componentes en MXN (Columna P del Excel)">
            ${escapeHtml(subMxnBadgeText)}
          </span>
        </div>
      </td>
      <td class="cell-computed cell-cost" style="background:#F8FAFC;" title="Costo Total MXN = Costo Unit. MXN (${fmtMoney(it.base_cost_mxn)}) × Cant. (${it.qty})">${fmtMoney(it.base_total_cost_mxn)}</td>
      <td class="cell-computed cell-cost" style="background:#EFF6FF;font-weight:700;" title="Costo Total Combinado en ${curr} = suma de Costo Total USD y Costo Total MXN convertidos (Unitario: ${fmtMoney(it.unit_cost)} ${curr})">${fmtMoney(it.total_cost)}</td>
      <td class="cell-computed" style="background:#F8FAFC;color:${it.qty > 0 ? "#002781" : "#94A3B8"};font-weight:700;">${(it.real_gp * 100).toFixed(1)}%</td>
      <td style="text-align:center;background:#F8FAFC;">
        <button class="btn btn-danger-ghost" onclick="removeItem(${idx})" title="Eliminar partida">✕</button>
      </td>
    `;
    tbody.appendChild(tr);

    const activeDrawerCurr = openSubCostRows[idx];
    if (activeDrawerCurr) {
      const isUsdDrawer = activeDrawerCurr === "USD";
      const listField = isUsdDrawer ? "sub_costs_usd" : "sub_costs_mxn";
      const baseVal = isUsdDrawer ? it.base_cost_usd : it.base_cost_mxn;
      const formulaVal = isUsdDrawer ? it.base_cost_usd_formula : it.base_cost_mxn_formula;
      const colLetter = isUsdDrawer ? "O" : "P";

      const subTr = document.createElement("tr");
      const subList = appState.items[idx][listField] || [{ label: "Costo Principal", amount: baseVal }];
      const subRowsHtml = subList
        .map(
          (sc, scIdx) => `
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:5px;">
            <span style="font-size:11.5px;font-weight:700;color:var(--mt-blue);">#${scIdx + 1}</span>
            <input type="text" class="form-control" style="max-width:260px;padding:3px 7px;font-size:11.5px;" value="${escapeHtml(sc.label)}" placeholder="Concepto (ej. Monitor, Mochila, Flete)" onchange="updateSubCost(${idx}, ${scIdx}, 'label', this.value, '${activeDrawerCurr}')" />
            <input type="text" class="form-control money-input" style="max-width:135px;padding:3px 7px;font-size:11.5px;" value="${fmtMoney(sc.amount)}"
              onfocus="unformatMoneyInput(this, ${sc.amount})"
              onblur="updateSubCost(${idx}, ${scIdx}, 'amount', parseFormattedMoney(this.value), '${activeDrawerCurr}')" />
            <span style="font-size:11px;font-weight:700;color:var(--mt-deep-blue);">${activeDrawerCurr}</span>
            <button class="btn btn-danger-ghost btn-xs" onclick="removeSubCost(${idx}, ${scIdx}, '${activeDrawerCurr}')">Eliminar</button>
          </div>
        `
        )
        .join("");

      subTr.innerHTML = `
        <td colspan="16" style="background:#F0F6FF;padding:8px 14px;">
          <div class="subcost-drawer">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <strong style="font-size:12px;color:var(--mt-deep-blue);">
                ∑ Desglose de Sumatoria de Costos en ${activeDrawerCurr} para Partida ${it.code} (Total: ${fmtMoney(baseVal)} ${activeDrawerCurr} · Celda ${colLetter} Excel: <code>${formulaVal || "=" + baseVal}</code>)
              </strong>
              <div style="display:flex;gap:6px;">
                <button class="btn btn-primary btn-xs" onclick="addSubCost(${idx}, '${activeDrawerCurr}')">+ Sumar Componente / Gasto (${activeDrawerCurr})</button>
                <button class="btn btn-secondary btn-xs" onclick="toggleSubCostDrawer(${idx}, '${activeDrawerCurr}')">Cerrar</button>
              </div>
            </div>
            ${subRowsHtml}
          </div>
        </td>
      `;
      tbody.appendChild(subTr);
    }
  });
}

function toggleSubCostDrawer(idx, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[idx][listField] || !appState.items[idx][listField].length) {
    appState.items[idx][listField] = [
      { label: "Costo Base Equipo", amount: parseFloat(appState.items[idx][baseField] || 0) },
    ];
  }
  openSubCostRows[idx] = openSubCostRows[idx] === c ? null : c;
  renderItemsTable();
}

function addSubCost(idx, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[idx][listField]) {
    appState.items[idx][listField] = [
      { label: "Costo Base", amount: parseFloat(appState.items[idx][baseField] || 0) },
    ];
  }
  appState.items[idx][listField].push({
    label: "Accesorio / Costo adicional",
    amount: c === "USD" ? 50.0 : 500.0,
  });
  const total = appState.items[idx][listField].reduce((a, b) => a + parseFloat(b.amount || 0), 0);
  appState.items[idx][baseField] = Math.round(total * 100) / 100;
  recalculateAndRender();
}

function updateSubCost(itemIdx, scIdx, field, val, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[itemIdx] || !appState.items[itemIdx][listField] || !appState.items[itemIdx][listField][scIdx]) return;
  appState.items[itemIdx][listField][scIdx][field] = val;
  const total = appState.items[itemIdx][listField].reduce((a, b) => a + parseFloat(b.amount || 0), 0);
  appState.items[itemIdx][baseField] = Math.round(total * 100) / 100;
  recalculateAndRender();
}

function removeSubCost(itemIdx, scIdx, curr = "MXN") {
  const c = curr === "USD" ? "USD" : "MXN";
  const listField = c === "USD" ? "sub_costs_usd" : "sub_costs_mxn";
  const baseField = c === "USD" ? "base_cost_usd" : "base_cost_mxn";

  if (!appState.items[itemIdx] || !appState.items[itemIdx][listField]) return;
  appState.items[itemIdx][listField].splice(scIdx, 1);
  const total = appState.items[itemIdx][listField].reduce((a, b) => a + parseFloat(b.amount || 0), 0);
  appState.items[itemIdx][baseField] = Math.round(total * 100) / 100;
  recalculateAndRender();
}

function updateBaseCostUsdDirect(idx, val) {
  appState.items[idx].base_cost_usd = val;
  appState.items[idx].sub_costs_usd = [{ label: "Costo Base USD", amount: val }];
  appState.items[idx].base_cost_usd_formula = null;
  recalculateAndRender();
}

function updateBaseCostMxnDirect(idx, val) {
  appState.items[idx].base_cost_mxn = val;
  appState.items[idx].sub_costs_mxn = [{ label: "Costo Base MXN", amount: val }];
  appState.items[idx].base_cost_mxn_formula = null;
  recalculateAndRender();
}

/**
 * Renderiza la Tabla Dinámica Desplegable de Viáticos, Horas de Ingeniería y Gastos Adicionales
 */
function renderTravelRowsTable() {
  const tbody = document.getElementById("travel-rows-tbody");
  if (!tbody) return;
  tbody.innerHTML = "";

  const curr = appState.metadata.currency || "USD";
  const rateMtLabel = appState.gp_config?.mt_service_rate_usd ?? 45;
  const rateCloudLabel = appState.gp_config?.mt_cloud_rate_usd ?? 60;
  const categoryOptions = [
    { val: "Avión", label: "✈️ Avión / Vuelos" },
    { val: "Comidas", label: "🍽️ Comidas / Alimentos" },
    { val: "Hotel", label: "🏨 Hotel / Hospedaje" },
    { val: "Taxis", label: "🚕 Taxis / Uber / Traslados" },
    { val: "Auto / Gasolina", label: "🚗 Renta Auto / Casetas / Gasolina" },
    { val: "Otros", label: "🧳 Otros Viáticos" },
    { val: "Horas Ing. MT Service", label: `👷 Horas Ing. MT Service ($${rateMtLabel} USD)` },
    { val: "Horas Ing. MT Cloud", label: `☁️ Horas Ing. MT Cloud ($${rateCloudLabel} USD)` },
    { val: "Instalación Especializada", label: "🔧 Instalación Especializada" },
    { val: "Instalación Conduit", label: "🔌 Instalación Tubería Conduit" },
    { val: "Instalación Cableado SCS", label: "🌐 Instalación Cableado SCS" },
    { val: "Gasto Adicional", label: "📦 Gasto Adicional / Flete / Póliza" },
  ];

  const summaryCostTypes = [
    "Travel Expenses",
    "MT Service",
    "Material",
    "Inst. Specialized",
    "Inst. Conduit",
    "Inst. SCS",
    "Additional Expenses",
  ];
  const formulaModes = [
    { val: "per_person_day", label: "× Personas × Días" },
    { val: "per_day", label: "× Días / Horas" },
    { val: "per_person", label: "× Personas / Cant." },
    { val: "fixed", label: "Monto Fijo Único" },
  ];

  lastCalculated.travelRows.forEach((r, idx) => {
    const tr = document.createElement("tr");

    const catSelectHtml = categoryOptions
      .map((o) => `<option value="${o.val}" ${r.category === o.val ? "selected" : ""}>${o.label}</option>`)
      .join("");

    const costTypeHtml = summaryCostTypes
      .map((ct) => `<option value="${ct}" ${r.cost_type === ct ? "selected" : ""}>${ct}</option>`)
      .join("");

    const modeHtml = formulaModes
      .map((m) => `<option value="${m.val}" ${r.formula_mode === m.val ? "selected" : ""}>${m.label}</option>`)
      .join("");

    tr.innerHTML = `
      <td>
        <select onchange="onTravelCategorySelect(${idx}, this.value)" style="font-weight:600;">
          ${catSelectHtml}
        </select>
      </td>
      <td>
        <input type="text" value="${escapeHtml(r.description)}" onchange="updateTravelRowField(${idx}, 'description', this.value)" />
      </td>
      <td>
        <select onchange="updateTravelRowField(${idx}, 'cost_type', this.value)">
          ${costTypeHtml}
        </select>
      </td>
      <td>
        <input type="text" class="money-input" value="${fmtMoney(r.unit_cost)}"
          onfocus="unformatMoneyInput(this, ${r.unit_cost})"
          onblur="updateTravelRowField(${idx}, 'unit_cost', parseFormattedMoney(this.value))" />
      </td>
      <td>
        <select onchange="updateTravelRowField(${idx}, 'currency', this.value)">
          <option value="MXN" ${r.currency === "MXN" ? "selected" : ""}>MXN</option>
          <option value="USD" ${r.currency === "USD" ? "selected" : ""}>USD</option>
        </select>
      </td>
      <td>
        <input type="number" min="1" step="1" style="text-align:center;font-weight:700;" value="${r.personas}" oninput="updateTravelRowField(${idx}, 'personas', parseFloat(this.value || 1))" />
      </td>
      <td>
        <input type="number" min="1" step="1" style="text-align:center;font-weight:700;" value="${r.dias}" oninput="updateTravelRowField(${idx}, 'dias', parseFloat(this.value || 1))" />
      </td>
      <td>
        <select onchange="updateTravelRowField(${idx}, 'formula_mode', this.value)">
          ${modeHtml}
        </select>
      </td>
      <td class="cell-computed" style="color:var(--mt-navy);">${fmtMoney(r.row_total_mxn)}</td>
      <td class="cell-computed cell-cost">${fmtMoney(r.row_prop_cost)} ${curr}</td>
      <td class="cell-computed cell-amount">${fmtMoney(r.row_prop_sale)} ${curr}</td>
      <td style="text-align:center;">
        <button class="btn btn-danger-ghost" onclick="removeTravelRow(${idx})" title="Eliminar renglón">✕</button>
      </td>
    `;
    tbody.appendChild(tr);
  });
}

function onTravelCategorySelect(idx, newCat) {
  const r = appState.travel_table.rows[idx];
  if (!r) return;
  r.category = newCat;
  const globalP = parseFloat(document.getElementById("trv-global-personas").value || 1);
  const globalD = parseFloat(document.getElementById("trv-global-dias").value || 8);

  if (newCat === "Avión") {
    r.description = "Vuelos redondos a sitio";
    r.unit_cost = 8000;
    r.currency = "MXN";
    r.personas = globalP;
    r.dias = 1;
    r.formula_mode = "per_person";
    r.cost_type = "Travel Expenses";
  } else if (newCat === "Comidas") {
    r.description = "Alimentación diaria por persona";
    r.unit_cost = 1500;
    r.currency = "MXN";
    r.personas = globalP;
    r.dias = globalD;
    r.formula_mode = "per_person_day";
    r.cost_type = "Travel Expenses";
  } else if (newCat === "Hotel") {
    r.description = "Hospedaje por noche";
    r.unit_cost = 2000;
    r.currency = "MXN";
    r.personas = globalP;
    r.dias = globalD;
    r.formula_mode = "per_person_day";
    r.cost_type = "Travel Expenses";
  } else if (newCat === "Taxis") {
    r.description = "Traslados locales Uber / Taxi";
    r.unit_cost = 500;
    r.currency = "MXN";
    r.personas = 1;
    r.dias = globalD;
    r.formula_mode = "per_day";
    r.cost_type = "Travel Expenses";
  } else if (newCat === "Auto / Gasolina") {
    r.description = "Renta de auto, gasolina y casetas";
    r.unit_cost = 1200;
    r.currency = "MXN";
    r.personas = 1;
    r.dias = globalD;
    r.formula_mode = "per_day";
    r.cost_type = "Travel Expenses";
  } else if (newCat === "Horas Ing. MT Service") {
    r.description = "Horas de Ingeniería Especializada MTnet (Ref. T2)";
    r.unit_cost = appState.gp_config.mt_service_rate_usd || 45;
    r.currency = "USD";
    r.personas = 1;
    r.dias = 16;
    r.formula_mode = "per_person_day";
    r.cost_type = "MT Service";
  } else if (newCat === "Horas Ing. MT Cloud") {
    r.description = "Horas de Ingeniería Cloud MTnet (Ref. T3)";
    r.unit_cost = appState.gp_config.mt_cloud_rate_usd || 60;
    r.currency = "USD";
    r.personas = 1;
    r.dias = 8;
    r.formula_mode = "per_person_day";
    r.cost_type = "MT Service";
  } else if (newCat === "Instalación Especializada") {
    r.description = "Cuadrilla de instalación especializada";
    r.unit_cost = 15000;
    r.currency = "MXN";
    r.personas = 1;
    r.dias = 1;
    r.formula_mode = "fixed";
    r.cost_type = "Inst. Specialized";
  } else if (newCat === "Instalación Conduit") {
    r.description = "Instalación de tubería y canalización";
    r.unit_cost = 12000;
    r.currency = "MXN";
    r.personas = 1;
    r.dias = 1;
    r.formula_mode = "fixed";
    r.cost_type = "Inst. Conduit";
  } else if (newCat === "Instalación Cableado SCS") {
    r.description = "Instalación de cableado estructurado SCS";
    r.unit_cost = 18000;
    r.currency = "MXN";
    r.personas = 1;
    r.dias = 1;
    r.formula_mode = "fixed";
    r.cost_type = "Inst. SCS";
  } else if (newCat === "Gasto Adicional") {
    r.description = "Flete, maniobras, seguro o gasto adicional del proyecto";
    r.unit_cost = 10000;
    r.currency = "MXN";
    r.personas = 1;
    r.dias = 1;
    r.formula_mode = "fixed";
    r.cost_type = "Additional Expenses";
  }
  recalculateAndRender();
}

function updateTravelRowField(idx, field, val) {
  if (!appState.travel_table.rows[idx]) return;
  appState.travel_table.rows[idx][field] = val;
  recalculateAndRender();
}

function addTravelRow() {
  const globalP = parseFloat(document.getElementById("trv-global-personas").value || 1);
  const globalD = parseFloat(document.getElementById("trv-global-dias").value || 8);
  appState.travel_table.rows.push({
    id: "tr_" + Date.now(),
    category: "Hotel",
    description: "Concepto adicional de viáticos o gasto",
    unit_cost: 1500,
    currency: "MXN",
    personas: globalP,
    dias: globalD,
    formula_mode: "per_person_day",
    cost_type: "Travel Expenses",
  });
  recalculateAndRender();
}

function addQuickExtraRow(type) {
  if (type === "MT Service") {
    appState.travel_table.rows.push({
      id: "tr_" + Date.now(),
      category: "Horas Ing. MT Service",
      description: "Ingeniería de implementación y puesta a punto MTnet",
      unit_cost: appState.gp_config.mt_service_rate_usd || 45,
      currency: "USD",
      personas: 1,
      dias: 24,
      formula_mode: "per_person_day",
      cost_type: "MT Service",
    });
  } else if (type === "MT Cloud") {
    appState.travel_table.rows.push({
      id: "tr_" + Date.now(),
      category: "Horas Ing. MT Cloud",
      description: "Ingeniería de arquitectura Cloud MTnet",
      unit_cost: appState.gp_config.mt_cloud_rate_usd || 60,
      currency: "USD",
      personas: 1,
      dias: 16,
      formula_mode: "per_person_day",
      cost_type: "MT Service",
    });
  } else {
    appState.travel_table.rows.push({
      id: "tr_" + Date.now(),
      category: "Gasto Adicional",
      description: "Gasto adicional (Flete / Maniobras / Fianza)",
      unit_cost: 12500,
      currency: "MXN",
      personas: 1,
      dias: 1,
      formula_mode: "fixed",
      cost_type: "Additional Expenses",
    });
  }
  document.getElementById("chk-reflect-travel-top").checked = true;
  appState.travel_table.include_in_summary = true;
  recalculateAndRender();
  const tbody = document.getElementById("travel-rows-tbody");
  if (tbody && tbody.lastElementChild) {
    tbody.lastElementChild.classList.add("flash-added-row");
    tbody.lastElementChild.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  showToast(`Renglón "${type}" agregado abajo en la tabla y reflejado en el Resumen Financiero.`);
}

function sumExtrasIntoSelectedItem() {
  if (!lastCalculated || !lastCalculated.travelRows.length) {
    showToast("No hay renglones en el constructor para sumar.");
    return;
  }
  const sel = document.getElementById("sel-target-item-for-extras");
  const targetIdx = sel ? parseInt(sel.value || "0", 10) : 0;
  const item = appState.items[targetIdx];
  if (!item) return;

  if (!item.sub_costs_mxn || !item.sub_costs_mxn.length) {
    item.sub_costs_mxn = [{ label: "Costo Base Equipo", amount: parseFloat(item.base_cost_mxn || 0) }];
  }

  const qty = Math.max(1, parseFloat(item.qty || 1));
  const totalExtraMxn = lastCalculated.totalViaticosMxn;
  const perUnitExtraMxn = Math.round((totalExtraMxn / qty) * 100) / 100;

  item.sub_costs_mxn.push({
    label: qty > 1
      ? `Viáticos/Extras prorrateados (${fmtMoney(totalExtraMxn)} / ${qty} u.)`
      : `Viáticos y Costos Adicionales sumarizados`,
    amount: perUnitExtraMxn,
  });

  const newTotal = item.sub_costs_mxn.reduce((a, b) => a + parseFloat(b.amount || 0), 0);
  item.base_cost_mxn = Math.round(newTotal * 100) / 100;

  openSubCostRows[targetIdx] = "MXN";
  document.getElementById("chk-reflect-travel-top").checked = false;
  appState.travel_table.include_in_summary = false;

  recalculateAndRender();
  showToast(`Sumados ${fmtMoney(totalExtraMxn)} MXN dentro del costo de la Partida 1.${targetIdx + 1}.`);
}

function removeTravelRow(idx) {
  appState.travel_table.rows.splice(idx, 1);
  recalculateAndRender();
}

function applyGlobalPersonasDias() {
  const p = parseFloat(document.getElementById("trv-global-personas").value || 1);
  const d = parseFloat(document.getElementById("trv-global-dias").value || 1);
  appState.travel_table.personas = p;
  appState.travel_table.dias = d;

  (appState.travel_table.rows || []).forEach((r) => {
    if (r.cost_type === "Travel Expenses") {
      if (r.formula_mode === "per_person_day") {
        r.personas = p;
        r.dias = d;
      } else if (r.formula_mode === "per_person") {
        r.personas = p;
      } else if (r.formula_mode === "per_day") {
        r.dias = d;
      }
    }
  });
  recalculateAndRender();
}

function toggleReflectTravelInTop() {
  appState.travel_table.include_in_summary = document.getElementById("chk-reflect-travel-top").checked;
  recalculateAndRender();
  if (appState.travel_table.include_in_summary) {
    showToast("Viáticos y gastos adicionales reflejados en Resumen Financiero (K2:K8).");
  } else {
    showToast("Desactivado el reflejo automático en el Resumen Financiero.");
  }
}

function pushTravelRowsToMainItems() {
  if (!lastCalculated || !lastCalculated.travelRows.length) return;
  const groups = {};
  lastCalculated.travelRows.forEach((r) => {
    const ct = r.cost_type || "Travel Expenses";
    if (!groups[ct]) {
      groups[ct] = { totalMxn: 0, details: [], subCosts: [] };
    }
    groups[ct].totalMxn += r.row_total_mxn;
    groups[ct].details.push(`${r.category}: ${r.description} (${r.personas}p × ${r.dias}d)`);
    groups[ct].subCosts.push({ label: `${r.category} - ${r.description}`, amount: Math.round(r.row_total_mxn * 100) / 100 });
  });

  Object.keys(groups).forEach((ct) => {
    const g = groups[ct];
    if (g.totalMxn > 0) {
      appState.items.push({
        section: 1,
        code: `1.${appState.items.length + 1}`,
        vendor: "MTnet",
        description: `${ct === "Travel Expenses" ? "Viáticos y gastos de viaje" : "Servicios e ingeniería"}: ` + g.details.join(" | "),
        part_number: ct === "Travel Expenses" ? "MT-VIATICOS" : "MT-EXTRA",
        qty: 1,
        unit: "lote",
        cost_type: ct,
        base_cost_usd: 0.0,
        base_cost_mxn: Math.round(g.totalMxn * 100) / 100,
        sub_costs_mxn: g.subCosts,
        gp_var: 0.0,
        cost_var: 0.0,
      });
    }
  });

  document.getElementById("chk-reflect-travel-top").checked = false;
  appState.travel_table.include_in_summary = false;
  recalculateAndRender();
  showToast("Se creó la partida consolidada con desglose de sub-costos en la tabla principal.");
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function updateItemField(idx, field, val) {
  if (!appState.items[idx]) return;
  appState.items[idx][field] = val;
  recalculateAndRender();
}

function addNewItem() {
  appState.items.push({
    section: 1,
    code: `1.${appState.items.length + 1}`,
    vendor: "Dell",
    description: "Nueva partida / equipo o servicio por especificar",
    part_number: `SKU-0${appState.items.length + 1}`,
    qty: 1,
    unit: "pza",
    cost_type: "Material",
    base_cost_usd: 0.0,
    base_cost_mxn: 15000.0,
    sub_costs_mxn: [{ label: "Costo Base", amount: 15000.0 }],
    gp_var: 0.0,
    cost_var: 0.0,
  });
  recalculateAndRender();
  showToast("Partida agregada al cotizador.");
}

function removeItem(idx) {
  appState.items.splice(idx, 1);
  recalculateAndRender();
}

function clearAllItems() {
  appState.items = [];
  if (appState.travel_table) {
    appState.travel_table.include_in_summary = false;
    appState.travel_table.personas = 0;
    appState.travel_table.dias = 0;
    appState.travel_table.avion = 0;
    appState.travel_table.comidas = 0;
    appState.travel_table.hotel = 0;
    appState.travel_table.taxis = 0;
    appState.travel_table.otros = 0;
    appState.travel_table.rows = [];
  }
  appState.manual_category_costs = defaultManualCategoryCosts();
  openSubCostRows = {};
  populateUIFromState();
  recalculateAndRender();
  showToast("Se limpiaron las partidas, viáticos y gastos adicionales. Parámetros y márgenes listos.");
}

function loadPreset(presetName) {
  if (!PRESETS[presetName]) return;
  openSubCostRows = {};
  clearTransientProjectInputs();
  appState = JSON.parse(JSON.stringify(PRESETS[presetName]));
  appState._manualAlias = false;
  appState.project_uid = generateProjectUid();
  appState.project_version = 1;
  if (window.MTnetProjects) {
    appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company || "");
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
  }
  populateUIFromState();
  showToast(`Plantilla cargada: ${appState.metadata.company} (${appState.metadata.quote_id})`);
}

async function fetchLiveDof(silent = false) {
  if (!silent) showToast("Consultando Tipo de Cambio FIX en el Diario Oficial de la Federación...");
  try {
    const resp = await fetch(`${API_BASE}/api/dof`);
    if (resp.ok) {
      const data = await resp.json();
      const rateVal = parseFloat(data.rate ?? data.dof_rate);
      if (Number.isFinite(rateVal) && rateVal > 0) {
        const prevDirty = isProjectDirty;
        appState.currency_control.dof_rate = rateVal;
        appState.currency_control.dof_published_date = data.published_date || "";
        appState.currency_control.is_official_dof = data.is_official_dof !== false;
        appState.currency_control.dof_source = data.source || "DOF";
        const inp = document.getElementById("ctrl-dof-rate");
        if (inp) inp.value = rateVal;
        const srcTxtEl = document.getElementById("lbl-dof-source-text");
        const srcText = `${data.source || "DOF"}${data.published_date ? ` · Pub: ${data.published_date}` : ""} (${data.updated_at || "hoy"})`;
        if (srcTxtEl) {
          srcTxtEl.textContent = srcText;
        } else {
          const srcEl = document.getElementById("lbl-dof-source");
          if (srcEl) {
            const dirSpan = document.getElementById("lbl-active-direction");
            const dirHtml = dirSpan ? dirSpan.outerHTML : '<span id="lbl-active-direction">Activa N12</span>';
            srcEl.innerHTML = `${escapeHtml(srcText)} · ${dirHtml}`;
          }
        }
        syncStateFromUI();
        isProjectDirty = prevDirty;
        if (!silent) showToast(`Tipo de cambio actualizado: $${rateVal.toFixed(4)} MXN/USD`);
        return;
      }
    } else if (!silent) {
      let msg = "No se pudo consultar el DOF.";
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      showToast(msg);
    }
  } catch (e) {
    if (!silent) showToast("Error de conexión al consultar DOF.");
  }
  if (!silent) showToast(`Tipo de cambio DOF verificado: $${Number(appState.currency_control.dof_rate || 18.54).toFixed(4)} MXN/USD`);
}

async function importSupplierFile(replaceExisting) {
  const fileEl = document.getElementById("supplier-file-input");
  const files = fileEl?.files;
  if (!files || !files.length) {
    showToast("Selecciona uno o varios archivos (.pdf, .xlsx, .xls, .csv, .docx o imágenes).");
    return;
  }
  const sumEl = document.getElementById("supplier-batch-summary");
  if (sumEl) {
    sumEl.style.display = "block";
    sumEl.innerHTML = `⏳ Analizando y consolidando <strong>${files.length}</strong> archivo(s) en paralelo...`;
  }
  showToast(`Analizando ${files.length} archivo(s) y detectando moneda de origen...`);

  const fd = new FormData();
  for (let i = 0; i < files.length; i++) {
    fd.append("files", files[i]);
  }
  fd.append("default_currency", "AUTO");
  fd.append("language", appState.metadata.language || "Español");
  const oscDisc = parseFloat(document.getElementById("supplier-osc-discount")?.value || "0") || 0;
  fd.append("osc_discount_pct", String(oscDisc));

  try {
    const resp = await fetch(`${API_BASE}/api/parse-quotes-batch`, { method: "POST", body: fd });
    if (resp.ok) {
      const data = await resp.json();
      const detCurr = data.detected_currency || "MXN";
      const badgeEl = document.getElementById("badge-detected-supplier-curr");
      if (badgeEl) {
        badgeEl.textContent = `Moneda Detectada: ${detCurr}`;
      }
      if (data.metadata) {
        if (data.metadata.company) appState.metadata.company = data.metadata.company;
        if (data.metadata.project) appState.metadata.project = data.metadata.project;
        if (data.metadata.quote_id) {
          appState.metadata.quote_id = data.metadata.quote_id;
          appState.metadata._manualFolio = true;
        } else if (data.metadata.company && !appState.metadata._manualFolio && window.MTnetProjects) {
          const rev = window.MTnetProjects.parseFolioRevision(appState.metadata.quote_id);
          appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company, rev.major, rev.minor);
        }
      }
      const incoming = data.items || [];
      if (incoming.length > 0) {
        if (replaceExisting) {
          appState.items = incoming;
        } else {
          appState.items = [...appState.items, ...incoming];
        }
        appState.items.forEach((it, idx) => { it.code = `1.${idx + 1}`; });
      }
      if (sumEl && Array.isArray(data.file_summaries)) {
        const discTxt = Number(data.applied_discount_pct || 0) > 0 ? ` · Desc. extra aplicado: -${data.applied_discount_pct}%` : "";
        const badges = data.file_summaries.map((s) =>
          s.status === "ok"
            ? `<span style="display:inline-block;background:#EFF6FF;border:1px solid #BFDBFE;border-radius:5px;padding:2px 7px;margin:2px 4px 2px 0;">📄 <strong>${escapeHtml(s.filename)}</strong>: ${s.items_count} partidas · ${escapeHtml(s.source_type || s.detected_currency)}</span>`
            : `<span style="display:inline-block;background:#FEF2F2;border:1px solid #FCA5A5;color:#991B1B;border-radius:5px;padding:2px 7px;margin:2px 4px 2px 0;">⚠ <strong>${escapeHtml(s.filename)}</strong>: ${escapeHtml(s.error || "Error")}</span>`
        ).join("");
        const aiNoticeHtml = data.ai_notice
          ? `<div style="margin-top:5px;padding:4px 8px;border-radius:5px;background:#FFFBEB;border:1px solid #FCD34D;color:#92400E;font-size:10.5px;">⚠ ${escapeHtml(data.ai_notice)}</div>`
          : "";
        sumEl.innerHTML = `<strong>Consolidado (${incoming.length} partidas totales${escapeHtml(discTxt)}):</strong><br>${badges}${aiNoticeHtml}`;
      }
      if (incoming.length > 0) {
        populateUIFromState();
        recalculateAndRender();
        touchProjectVersion("importar cotizaciones");
        showToast(`Importadas ${incoming.length} partidas (${detCurr}) desde ${data.files_processed || files.length} archivo(s).`);
      } else {
        showToast("No se detectaron partidas legibles en los archivos seleccionados.");
      }
    } else {
      let msg = "Error al procesar los archivos en el servidor.";
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      if (sumEl) sumEl.innerHTML = `<span style="color:#DC2626;">❌ ${escapeHtml(msg)}</span>`;
      showToast(msg);
    }
  } catch (err) {
    if (sumEl) sumEl.innerHTML = `<span style="color:#DC2626;">❌ Error de conexión al consolidar archivos.</span>`;
    showToast("Error de conexión al importar cotización. Verifica que el servidor esté activo.");
  }
}

async function importSupplierText(replaceExisting) {
  const rawEl = document.getElementById("supplier-raw-text");
  const raw = rawEl ? rawEl.value.trim() : "";
  if (!raw) {
    showToast("Pega primero las líneas o tabla de cotización del proveedor.");
    return;
  }

  try {
    const fd = new FormData();
    fd.append("raw_text", raw);
    fd.append("default_currency", "AUTO");
    fd.append("language", appState.metadata.language || "Español");
    const resp = await fetch(`${API_BASE}/api/parse-quote`, { method: "POST", body: fd });
    if (resp.ok) {
      const data = await resp.json();
      const detCurr = data.detected_currency || "MXN";
      const badgeEl = document.getElementById("badge-detected-supplier-curr");
      if (badgeEl) {
        badgeEl.textContent = `Moneda Origen Detectada: ${detCurr}`;
      }
      appState.items = replaceExisting ? data.items : [...appState.items, ...data.items];
      recalculateAndRender();
      showToast(`Se cargaron ${data.items.length} partidas de proveedor (${detCurr}).`);
      return;
    } else {
      let msg = "Error al procesar el texto de cotización.";
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      showToast(msg);
    }
  } catch (e) {
    showToast("Error de conexión al procesar texto.");
  }
}

/**
 * ASISTENTE DE VOZ (DICTADO A VIVA VOZ) Y AUTO-DEDUCCIÓN TÉCNICA EN PESTAÑA 2
 */
function toggleVoiceDictation() {
  const btn = document.getElementById("btn-voice-mic");
  const txtArea = document.getElementById("chat-voice-input");
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  if (!SpeechRecognition) {
    showToast("Tu navegador no soporta dictado por voz directo; escribe en el recuadro de chat.");
    return;
  }

  if (isRecordingVoice && speechRec) {
    speechRec.stop();
    return;
  }

  speechRec = new SpeechRecognition();
  const isEnVoice = String(appState.metadata.language || "").toLowerCase().startsWith("ingl") || String(appState.metadata.language || "").toLowerCase().startsWith("en");
  speechRec.lang = isEnVoice ? "en-US" : "es-MX";
  speechRec.continuous = true;
  speechRec.interimResults = true;

  const initialText = txtArea.value ? txtArea.value.trim() + " " : "";

  speechRec.onstart = () => {
    isRecordingVoice = true;
    btn.classList.add("recording");
    btn.textContent = "⏹️ Detener Dictado (Escuchando...)";
    showToast("Micrófono activo: platícame de qué trata la propuesta...");
  };

  speechRec.onresult = (event) => {
    const chunks = [];
    for (let i = 0; i < event.results.length; i++) {
      const part = String(event.results[i][0].transcript || "").trim();
      if (part) chunks.push(part);
    }
    txtArea.value = (initialText + chunks.join(" ")).trim();
  };

  speechRec.onerror = () => {
    isRecordingVoice = false;
    btn.classList.remove("recording");
    btn.textContent = "🎙️ Hablar / Dictar a Viva Voz";
  };

  speechRec.onend = () => {
    isRecordingVoice = false;
    btn.classList.remove("recording");
    btn.textContent = "🎙️ Hablar / Dictar a Viva Voz";
    if (txtArea.value.trim()) {
      autoDeduceAnnexes(true);
    }
  };

  speechRec.start();
}

function _setAiStatusBadge(text, bg, color, border) {
  ["ai-deduce-status", "ai-deduce-status-inline"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    el.style.background = bg;
    el.style.color = color;
    el.style.borderColor = border;
    el.style.display = "inline-block";
  });
}

async function autoDeduceAnnexes(useVoicePrompt) {
  syncStateFromUI();
  const promptEl = document.getElementById("chat-voice-input");
  const btnAuto = document.getElementById("btn-ai-deduce-auto");
  const btn4 = document.getElementById("btn-ai-deduce-4");
  const userPrompt = useVoicePrompt && promptEl ? promptEl.value.trim() : "";

  _setAiStatusBadge("⏳ Procesando...", "#FEF3C7", "#92400E", "#FCD34D");
  if (btnAuto) btnAuto.disabled = true;
  if (btn4) btn4.disabled = true;
  showToast("⏳ Procesando con IA (4 salidas)...");

  try {
    const resp = await fetch(`${API_BASE}/api/deduce-annex`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        proposal: { ...appState, module: "datacenter" },
        module: "datacenter",
        user_prompt: userPrompt,
      }),
    });
    if (resp.ok) {
      const data = await resp.json();
      if (data.metadata) {
        if (data.metadata.company) appState.metadata.company = data.metadata.company;
        if (data.metadata.project) appState.metadata.project = data.metadata.project;
        if (data.metadata.scope) appState.metadata.scope = data.metadata.scope;
        if (data.metadata.company && !appState.metadata._manualFolio && window.MTnetProjects) {
          const rev = window.MTnetProjects.parseFolioRevision(appState.metadata.quote_id);
          appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company, rev.major, rev.minor);
        }
      }
      if (data.annexes) {
        const prevAx = appState.annexes || {};
        appState.annexes = {
          ...prevAx,
          ...data.annexes,
          excel_notes: { ...(prevAx.excel_notes || {}), ...(data.annexes.excel_notes || {}) },
          word_details: { ...(prevAx.word_details || {}), ...(data.annexes.word_details || {}) },
          pptx_details: { ...(prevAx.pptx_details || {}), ...(data.annexes.pptx_details || {}) },
        };
      }
      if (Array.isArray(data.item_delivery_times)) {
        applyItemDeliveryTimes(data.item_delivery_times, true);
      }
      populateUIFromState();
      touchProjectVersion("redacción IA");
      _setAiStatusBadge("✅ Finalizado (4 salidas)", "#DCFCE7", "#166534", "#86EFAC");
      showToast("✅ Finalizado: se redactaron las 4 salidas (Excel, Word, Presentación y Resumen Ejecutivo).");
      return;
    } else {
      let msg = "Error al procesar el texto de cotización.";
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      _setAiStatusBadge("⚠️ Error al procesar", "#FEE2E2", "#991B1B", "#FCA5A5");
      showToast(msg);
    }
  } catch (e) {
    _setAiStatusBadge("⚠️ Error de conexión", "#FEE2E2", "#991B1B", "#FCA5A5");
    showToast("Error de conexión al procesar texto.");
  } finally {
    if (btnAuto) btnAuto.disabled = false;
    if (btn4) btn4.disabled = false;
  }
}

function buildCompactAnnexItemsJson() {
  return JSON.stringify(
    (appState.items || []).slice(0, 30).map((it) => ({
      code: it.code || "",
      vendor: it.vendor || "",
      part_number: it.part_number || "",
      description: String(it.description || "").slice(0, 180),
      qty: it.qty || 0,
      unit: it.unit || "pza",
      cost_type: it.cost_type || "Material",
    }))
  );
}

function applyItemDeliveryTimes(itemDeliveryTimes, allowClear) {
  if (!Array.isArray(appState.items)) return;
  if (!Array.isArray(itemDeliveryTimes) || itemDeliveryTimes.length === 0) {
    if (allowClear) {
      appState.items.forEach((it) => {
        if (it && "delivery_time" in it) delete it.delivery_time;
      });
    }
    return;
  }
  const normalizedEntries = itemDeliveryTimes.map((entry) => ({
    code: String((entry && entry.code) || "").trim().toLowerCase(),
    pn: String((entry && entry.part_number) || "").trim().toLowerCase(),
    dt: String((entry && entry.delivery_time) || "").trim(),
  }));
  const usedEntries = new Set();

  appState.items.forEach((it, idx) => {
    const itCode = String(it.code || "").trim().toLowerCase();
    const itShort = String(idx + 1);
    const itPn = String(it.part_number || "").trim().toLowerCase();

    let matchIdx = -1;
    if (itCode) {
      matchIdx = normalizedEntries.findIndex((e, i) => !usedEntries.has(i) && e.code && e.code === itCode && e.dt && !isTbdLabelValue(e.dt));
    }
    if (matchIdx < 0) {
      matchIdx = normalizedEntries.findIndex((e, i) => !usedEntries.has(i) && e.code && e.code === itShort && e.dt && !isTbdLabelValue(e.dt));
    }
    if (matchIdx < 0 && itPn) {
      // Buscar el primer SKU coincidente no consumido (permite múltiples filas con el mismo SKU y distintos tiempos)
      matchIdx = normalizedEntries.findIndex((e, i) => !usedEntries.has(i) && e.pn && e.pn === itPn && e.dt && !isTbdLabelValue(e.dt));
    }
    if (matchIdx < 0 && normalizedEntries[idx] && !usedEntries.has(idx) && normalizedEntries[idx].dt && !isTbdLabelValue(normalizedEntries[idx].dt)) {
      matchIdx = idx;
    }

    if (matchIdx >= 0) {
      usedEntries.add(matchIdx);
      it.delivery_time = normalizedEntries[matchIdx].dt;
    } else if (allowClear && "delivery_time" in it) {
      delete it.delivery_time;
    }
  });
}

function isTbdLabelValue(val) {
  const s = String(val || "").trim().toLowerCase();
  return !s || s === "por definir" || s === "to be confirmed" || s === "tbd" || s === "n/a";
}

async function uploadAnnexFile() {
  const fileEl = document.getElementById("annex-file-input");
  const scope = document.getElementById("annex-target-scope").value;
  const files = fileEl?.files;
  if (!files || !files.length) {
    showToast("Selecciona uno o varios archivos de anexo (.pdf, .docx, .pptx, .xlsx, .txt o imágenes).");
    return;
  }
  showToast(`Procesando ${files.length} documento(s) de anexo técnico con IA...`);
  const fd = new FormData();
  for (let i = 0; i < files.length; i++) {
    fd.append("files", files[i]);
  }
  fd.append("target_scope", scope);
  fd.append("language", appState.metadata.language || "Español");
  fd.append("items_json", buildCompactAnnexItemsJson());

  try {
    const resp = await fetch(`${API_BASE}/api/parse-annexes-batch`, { method: "POST", body: fd });
    if (resp.ok) {
      const data = await resp.json();
      applyParsedAnnex(data, scope);
      touchProjectVersion("anexo técnico");
      showToast(`${files.length} documento(s) de anexo fusionado(s) y clasificado(s) en las secciones.`);
    } else {
      let msg = `Error HTTP ${resp.status} procesando anexo.`;
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      showToast(msg);
    }
  } catch (e) {
    showToast("Error procesando anexo en backend.");
  }
}

async function processAnnexText() {
  const raw = document.getElementById("annex-raw-input").value.trim();
  const scope = document.getElementById("annex-target-scope").value;
  if (!raw) {
    showToast("Pega primero el texto del anexo técnico.");
    return;
  }
  try {
    const fd = new FormData();
    fd.append("raw_text", raw);
    fd.append("target_scope", scope);
    fd.append("language", appState.metadata.language || "Español");
    fd.append("items_json", buildCompactAnnexItemsJson());
    const resp = await fetch(`${API_BASE}/api/parse-annex`, { method: "POST", body: fd });
    if (resp.ok) {
      const data = await resp.json();
      applyParsedAnnex(data, scope);
      touchProjectVersion("fragmento anexo");
      showToast("Texto del anexo distribuido en las salidas.");
      return;
    } else {
      let msg = "Error al procesar el texto de cotización.";
      try {
        const errJson = await resp.json();
        if (errJson && errJson.detail) msg = errJson.detail;
      } catch (_) {}
      showToast(msg);
    }
  } catch (e) {
    showToast("Error de conexión al procesar texto.");
  }
}

function applyParsedAnnex(data, scope) {
  if (!appState.annexes) appState.annexes = {};
  if (data.raw_text) {
    appState.annexes.raw_text = data.raw_text;
  }
  if ((scope === "all" || scope === "excel") && data.excel_notes) {
    const prevXl = appState.annexes.excel_notes || {};
    const nextXl = { ...prevXl };
    Object.entries(data.excel_notes).forEach(([k, v]) => {
      const vStr = String(v || "").trim();
      if (!vStr) return;
      if (["delivery_time", "payment_terms_1", "payment_terms_2", "payment_terms_3"].includes(k)) {
        if (!isTbdLabelValue(prevXl[k]) && isTbdLabelValue(vStr)) return;
      }
      nextXl[k] = vStr;
    });
    appState.annexes.excel_notes = nextXl;
    if (nextXl.delivery_time && !isTbdLabelValue(nextXl.delivery_time)) {
      appState.metadata.delivery_weeks = nextXl.delivery_time;
    }
  }
  if ((scope === "all" || scope === "word") && data.word_details) {
    appState.annexes.word_details = { ...(appState.annexes.word_details || {}), ...data.word_details };
  }
  if ((scope === "all" || scope === "pptx") && data.pptx_details) {
    appState.annexes.pptx_details = { ...(appState.annexes.pptx_details || {}), ...data.pptx_details };
  }
  if (Array.isArray(data.item_delivery_times)) {
    applyItemDeliveryTimes(data.item_delivery_times, scope === "all");
  }
  populateUIFromState();
}

// ======================================================================
// DIAGRAMA CON IA: cotización + anexo/descripción -> investigación en internet -> imagen
// ======================================================================
const DIAGRAM_PANELS = ["tab3-diagram"]; // Panel único en Selector de Salida (Tab 3)
const DIAGRAM_MODE_LABELS = {
  conceptual: "📊 Conceptual Ejecutivo",
  hyperrealistic: "🖼️ Hiperrealista Fotorrealista",
  technical: "📐 Técnico de Ingeniería",
  block: "📐 Técnico de Ingeniería",
};
let diagramJobRunning = false;

function diagramEl(prefix, suffix) {
  return document.getElementById(`${prefix}-${suffix}`);
}

function setDiagramBadges(text, color) {
  const b3 = document.getElementById("tab3-diagram-badge");
  if (b3) {
    b3.textContent = text;
    b3.style.background = color;
  }
}

function showDiagramWarning(message) {
  DIAGRAM_PANELS.forEach((p) => {
    const el = diagramEl(p, "ai-warning");
    if (!el) return;
    el.innerHTML = message || "";
    el.style.display = message ? "block" : "none";
  });
}

function renderDiagramProgress(job) {
  DIAGRAM_PANELS.forEach((p) => {
    const box = diagramEl(p, "progress");
    if (!box) return;
    box.style.display = "block";
    const pct = Math.max(0, Math.min(100, Math.round(job.progress || 0)));
    const bar = diagramEl(p, "progress-bar");
    const msg = diagramEl(p, "progress-msg");
    const pctEl = diagramEl(p, "progress-pct");
    const steps = diagramEl(p, "progress-steps");
    const spin = diagramEl(p, "progress-spin");
    if (bar) bar.style.width = pct + "%";
    if (msg) msg.textContent = job.message || "Procesando…";
    if (pctEl) pctEl.textContent = pct + "%" + (job.elapsed ? ` · ${Math.round(job.elapsed)} s` : "");
    if (spin) spin.style.display = job.status === "running" ? "inline-block" : "none";
    if (steps) {
      steps.innerHTML = (job.steps || [])
        .map((s) => `<li>${escapeHtml(s.message)}</li>`)
        .join("");
    }
  });
}

function hideDiagramProgress() {
  DIAGRAM_PANELS.forEach((p) => {
    const box = diagramEl(p, "progress");
    if (box) box.style.display = "none";
  });
}

function renderDiagramSummary(summary) {
  DIAGRAM_PANELS.forEach((p) => {
    const el = diagramEl(p, "summary");
    if (!el) return;
    if (!summary) {
      el.style.display = "none";
      el.innerHTML = "";
      return;
    }
    const comps = (summary.components || [])
      .map((c) => {
        const name = [c.brand, c.model].filter(Boolean).join(" ") || c.label;
        return `<li><strong>${c.qty}×</strong> ${escapeHtml(name)} <span style="color:#64748B;">(${escapeHtml(c.type)})</span></li>`;
      })
      .join("");
    const conns = (summary.connections || [])
      .map(
        (c) =>
          `<li>${escapeHtml(c.from)} ⇄ ${escapeHtml(c.to)}: <strong>${c.cable_count}</strong> cable(s) <em>${escapeHtml(c.color)}</em> · ${escapeHtml(c.medium || "")} ${escapeHtml(c.speed || "")}</li>`
      )
      .join("");
    const assumptions = (summary.assumptions || []).map((a) => `<li>${escapeHtml(a)}</li>`).join("");
    const sources = (summary.sources || [])
      .map((s) => {
        const u = String(s.uri || "");
        const safeUrl = /^https?:\/\//i.test(u) ? escapeHtml(u) : "#";
        return `<li><a href="${safeUrl}" target="_blank" rel="noopener">${escapeHtml(s.title)}</a></li>`;
      })
      .join("");
    const v = summary.verification || {};
    const vLine =
      v.ok === true
        ? "✅ La IA verificó la imagen contra el proyecto."
        : v.corrected
        ? `🔧 La IA detectó y corrigió ${(v.issues || []).length} detalle(s).`
        : v.ok === false
        ? `⚠️ Detalles pendientes: ${escapeHtml((v.issues || []).join("; "))}`
        : "ℹ️ Imagen sin verificación automática.";
    const warns = (summary.warnings || []).map((w) => `<li>${escapeHtml(w)}</li>`).join("");
    el.innerHTML = `
      <summary style="cursor:pointer;font-weight:700;">🔎 Lo que la IA entendió del proyecto: ${escapeHtml(summary.pattern || summary.title || "")}</summary>
      <div style="margin-top:6px;">${escapeHtml(summary.summary || "")}</div>
      <div style="margin-top:6px;"><strong>Componentes:</strong><ul style="margin:2px 0 0;padding-left:18px;">${comps}</ul></div>
      <div style="margin-top:6px;"><strong>Conexiones:</strong><ul style="margin:2px 0 0;padding-left:18px;">${conns || "<li>Sin conexiones definidas</li>"}</ul></div>
      ${assumptions ? `<div style="margin-top:6px;"><strong>Deducido por buenas prácticas (no estaba en el texto):</strong><ul style="margin:2px 0 0;padding-left:18px;">${assumptions}</ul></div>` : ""}
      ${sources ? `<div style="margin-top:6px;"><strong>Fuentes consultadas:</strong><ul style="margin:2px 0 0;padding-left:18px;">${sources}</ul></div>` : ""}
      ${warns ? `<div style="margin-top:6px;color:#92400E;"><strong>Avisos:</strong><ul style="margin:2px 0 0;padding-left:18px;">${warns}</ul></div>` : ""}
      <div style="margin-top:6px;color:#475569;">${vLine} <span style="color:#94A3B8;">(texto: ${escapeHtml((summary.models || {}).text || "")} · imagen: ${escapeHtml((summary.models || {}).image || "")})</span></div>`;
    el.style.display = "block";
  });
}

function applyDiagramImage(dataUrl) {
  appState.annexes.architecture_image = dataUrl;
  const t3 = document.getElementById("tab3-diagram-img");
  const t3p = document.getElementById("tab3-diagram-preview");
  const t3x = document.getElementById("btn-tab3-clear-diagram");
  if (t3) {
    t3.src = dataUrl;
    t3.style.display = "inline-block";
  }
  if (t3p) t3p.style.display = "block";
  if (t3x) t3x.style.display = "inline-flex";
}

async function refreshAiStatus() {
  try {
    const resp = await fetch(`${API_BASE}/api/ai-status`);
    if (!resp.ok) return null;
    const st = await resp.json();
    if (!st.configured) {
      showDiagramWarning(
        "⚠️ <strong>Falta configurar la API de Gemini.</strong> Crea el archivo <code>.env</code> en la carpeta del proyecto con <code>GEMINI_API_KEY=tu_clave</code> (hay un ejemplo en <code>.env.example</code>). No hace falta reiniciar. Sin la clave no se puede generar el diagrama con IA."
      );
    } else if (!diagramJobRunning) {
      showDiagramWarning("");
    }
    return st;
  } catch (e) {
    return null;
  }
}

/**
 * Ejecuta el trabajo de IA en el servidor y muestra el progreso real por etapas.
 * Devuelve el job terminado ({image_data_url, summary}) o lanza Error con el motivo.
 */
async function runDiagramJob(mode) {
  if (diagramJobRunning) throw new Error("Ya hay un diagrama generándose. Espera a que termine.");
  diagramJobRunning = true;
  const buttons = ["btn-tab3-gen-diagram"].map((id) => document.getElementById(id)).filter(Boolean);
  const originals = buttons.map((b) => b.innerHTML);
  buttons.forEach((b) => {
    b.disabled = true;
    b.innerHTML = `<span class="spinner-border spinner-border-sm"></span> Generando con IA…`;
  });
  const label = DIAGRAM_MODE_LABELS[mode] || "Diagrama";
  setDiagramBadges(`Generando ${label} con IA…`, "#D97706");
  showDiagramWarning("");
  renderDiagramSummary(null);

  try {
    syncStateFromUI();
    syncAnnexFromUI();
    const payload = JSON.parse(JSON.stringify(appState));
    if (payload.annexes) delete payload.annexes.architecture_image; // no enviar la imagen anterior

    renderDiagramProgress({ status: "running", progress: 1, message: "Enviando el proyecto a la IA…", steps: [] });
    const start = await fetch(`${API_BASE}/api/diagram-jobs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ payload, mode }),
    });
    const startData = await start.json().catch(() => ({}));
    if (!start.ok) throw new Error(startData.detail || `Error en servidor (${start.status})`);

    const jobId = startData.job_id;
    const t0 = Date.now();
    while (true) {
      await new Promise((r) => setTimeout(r, 1500));
      const r = await fetch(`${API_BASE}/api/diagram-jobs/${jobId}`);
      if (!r.ok) throw new Error(`Se perdió el seguimiento del trabajo (${r.status}).`);
      const job = await r.json();
      renderDiagramProgress(job);
      if (job.summary && job.status === "running") renderDiagramSummary(job.summary);
      if (job.status === "error") throw new Error(job.error || "La IA no pudo generar el diagrama.");
      if (job.status === "done") {
        applyDiagramImage(job.image_data_url);
        renderDiagramSummary(job.summary);
        const sumObj = job.summary || {};
        const usedImg = (sumObj.models || {}).image || "IA";
        const isFallback = sumObj.engine === "fallback";
        setDiagramBadges(
          isFallback ? `${label} listo (Respaldo gráfico MTnet)` : `${label} listo (${usedImg})`,
          isFallback ? "#D97706" : "#10B981"
        );
        if (isFallback && sumObj.fallback_reason) {
          showDiagramWarning(`⚠️ <strong>Aviso:</strong> IA no disponible momentáneamente (${escapeHtml(sumObj.fallback_reason)}). Se generó el diagrama con el motor gráfico local de MTnet.`);
        }
        showToast(isFallback ? `Diagrama generado con el motor gráfico local MTnet.` : `¡${label} generado a partir de tu cotización y contexto!`);
        markProjectDirty();
        updateLivePreviews();
        return job;
      }
      if (Date.now() - t0 > 6 * 60 * 1000) throw new Error("La generación tardó más de 6 minutos. Intenta de nuevo.");
    }
  } catch (err) {
    console.error(err);
    setDiagramBadges("Error al generar", "#EF4444");
    showDiagramWarning(`❌ <strong>No se generó el diagrama:</strong> ${escapeHtml(err.message)}`);
    throw err;
  } finally {
    diagramJobRunning = false;
    buttons.forEach((b, i) => {
      b.disabled = false;
      b.innerHTML = originals[i];
    });
    setTimeout(hideDiagramProgress, 2500);
  }
}

async function generateDiagramFromTab3() {
  const modeEl = document.querySelector('input[name="tab3-diag-mode"]:checked');
  const mode = modeEl ? modeEl.value : "hyperrealistic";
  try {
    await runDiagramJob(mode);
  } catch (err) {
    showToast(`No se pudo procesar el diagrama: ${err.message}`);
  }
}

function handleCustomDiagramUpload(input) {
  if (!input.files || !input.files[0]) return;
  const file = input.files[0];
  const reader = new FileReader();
  reader.onload = function (e) {
    const dataUrl = e.target.result;
    applyDiagramImage(dataUrl);
    setDiagramBadges("📁 Imagen Personalizada Lista", "#10B981");
    showToast("Imagen de arquitectura cargada correctamente.");
    updateLivePreviews();
  };
  reader.readAsDataURL(file);
}

function clearArchitectureImage() {
  appState.annexes.architecture_image = null;
  resetDiagramPreviewUI();
  showToast("Imagen de arquitectura eliminada (no se incluirá diagrama).");
  updateLivePreviews();
}

function selectPreviewMode(mode, cardEl) {
  document.querySelectorAll(".output-card").forEach((c) => c.classList.remove("selected"));
  if (cardEl) cardEl.classList.add("selected");
  if (mode === "pptx") {
    showPreviewSub("pptx");
  } else if (mode === "excel") {
    showPreviewSub("excel");
  } else {
    showPreviewSub("word");
  }
}

function showPreviewSub(which) {
  const bExcel = document.getElementById("preview-box-excel");
  const bWord = document.getElementById("preview-box-word");
  const bPptx = document.getElementById("preview-box-pptx");
  if (bExcel) bExcel.style.display = which === "excel" ? "block" : "none";
  if (bWord) bWord.style.display = which === "word" ? "block" : "none";
  if (bPptx) bPptx.style.display = which === "pptx" ? "flex" : "none";

  const btnExcel = document.getElementById("btn-prev-excel");
  const btnWord = document.getElementById("btn-prev-word");
  const btnPptx = document.getElementById("btn-prev-pptx");
  if (btnExcel) btnExcel.className = which === "excel" ? "btn btn-primary btn-xs" : "btn btn-secondary btn-xs";
  if (btnWord) btnWord.className = which === "word" ? "btn btn-primary btn-xs" : "btn btn-secondary btn-xs";
  if (btnPptx) btnPptx.className = which === "pptx" ? "btn btn-primary btn-xs" : "btn btn-secondary btn-xs";
}

function computeHasServicesScope(items, meta) {
  const scopeStr = String((meta && meta.scope) || "").toLowerCase();
  const active = (items || []).filter((it) => Number(it.qty || 0) > 0);
  const serviceCats = new Set(["MT Service", "Inst. Specialized", "Inst. Conduit", "Inst. SCS"]);
  if (active.some((it) => serviceCats.has(it.cost_type))) return true;
  if (scopeStr.includes("solo suministro") || scopeStr.includes("supply only")) return false;
  if (/llave en mano|turnkey|instalaci|implementaci|configuraci|puesta en marcha|servicio/i.test(scopeStr)) return true;
  return active.some((it) =>
    /instalaci|implementaci|configuraci|puesta en marcha|mano de obra|cableado/i.test(String(it.description || "").toLowerCase())
  );
}

function smartTruncateWordPreview(txt, maxLen = 72) {
  const s = String(txt || "").trim();
  if (s.length <= maxLen) return s.replace(/[\s,;:-]+$/, "");
  let cut = s.slice(0, maxLen);
  const lastSpace = cut.lastIndexOf(" ");
  if (lastSpace > Math.floor(maxLen / 2)) cut = cut.slice(0, lastSpace);
  return cut.replace(/[\s,;:-]+$/, "");
}

function buildDynamicExecutiveSummary(items, meta, isEn) {
  const active = (items || []).filter((it) => Number(it.qty || 0) > 0);
  const client = (meta && meta.company) || (isEn ? "Client" : "Cliente");
  const hasServices = computeHasServicesScope(active, meta);
  if (!active.length) {
    return isEn
      ? `Commercial proposal for ${client} (${(meta && meta.project) || "Active project"}): no active line items configured yet.`
      : `Propuesta comercial para ${client} (${(meta && meta.project) || "Proyecto activo"}): aún no hay partidas activas registradas.`;
  }
  const summaryParts = active.slice(0, 4).map((it) => {
    const firstLine = smartTruncateWordPreview(
      String(it.description || "").split("\n")[0].replace(/^Modelo:\s*/i, "").trim(),
      68
    );
    return `${it.qty} ${it.unit || "pza"} ${it.vendor || ""} ${firstLine}`.trim();
  });
  const extraCount = active.length > 4 ? ` (+${active.length - 4} ${isEn ? "additional items" : "partidas adicionales"})` : "";
  const scopeLabel = hasServices
    ? (isEn ? "Technical & commercial solution" : "Solución técnica y comercial")
    : (isEn ? "Equipment & supply proposal" : "Propuesta de suministro de equipamiento");
  return `${scopeLabel} ${isEn ? "for" : "para"} ${client}: ${summaryParts.join("; ")}${extraCount}.`;
}

function updateLivePreviews() {
  if (!lastCalculated) return;
  const m = appState.metadata;
  const curr = m.currency || "USD";
  const isEn = String(m.language || "Español").toLowerCase().startsWith("ingl") || String(m.language || "").toLowerCase().startsWith("en");
  const tbdStr = isEn ? "To be confirmed" : "Por definir";
  const w = appState.annexes.word_details || {};
  const xl = appState.annexes.excel_notes || {};
  const activeItems = lastCalculated.items.filter((it) => it.qty > 0);
  const itemsToShow = activeItems.length ? activeItems : lastCalculated.items;
  const hasServices = computeHasServicesScope(itemsToShow, m);
  const showItemDelivery = itemsToShow.some((it) => it.delivery_time && !isTbdLabelValue(it.delivery_time));

  const rowsHtml = itemsToShow
    .map(
      (it) => `
      <tr style="border-bottom:1px solid #E2E8F0;">
        <td style="padding:6px;text-align:center;font-weight:700;">${it.code}</td>
        <td style="padding:6px;text-align:center;">${escapeHtml(it.vendor)}</td>
        <td style="padding:6px;font-size:11.5px;">${escapeHtml(it.description).replace(/\n/g, "<br>")}</td>
        <td style="padding:6px;text-align:center;">${escapeHtml(it.part_number)}</td>
        <td style="padding:6px;text-align:center;">${it.qty}</td>
        ${showItemDelivery ? `<td style="padding:6px;text-align:center;font-weight:600;color:#162139;">${escapeHtml(it.delivery_time || tbdStr)}</td>` : ""}
        <td style="padding:6px;text-align:right;">${fmtMoney(it.unit_price)}</td>
        <td style="padding:6px;text-align:right;font-weight:700;">${fmtMoney(it.amount)}</td>
      </tr>`
    )
    .join("");

  const execSummaryText =
    (w.bundle_narrative && w.bundle_narrative.trim()) ||
    (w.resumen_ejecutivo && w.resumen_ejecutivo.trim()) ||
    buildDynamicExecutiveSummary(itemsToShow, m, isEn);

  const delivDisplay = (xl.delivery_time && xl.delivery_time.trim()) || (m.delivery_weeks && m.delivery_weeks.trim()) || tbdStr;
  const payDisplay = [xl.payment_terms_1, xl.payment_terms_2, xl.payment_terms_3].filter((x) => x && String(x).trim()).join(" | ") || tbdStr;
  const termsLines = resolveCommercialTermsLines(
    appState.annexes && appState.annexes.commercial_terms,
    m,
    payDisplay,
    isEn
  );
  const termsPreviewHtml = termsLines
    .map((ln, i) => `<div style="font-size:11px;color:${i === 0 ? "#162139" : "#637083"};margin-bottom:4px;">${escapeHtml(ln.startsWith("•") ? ln : "• " + ln)}</div>`)
    .join("");

  document.getElementById("word-preview-content").innerHTML = `
    <div style="margin-bottom:14px;">
      <div style="font-family:'Helvetica Neue',sans-serif;color:#162139;font-weight:400;font-size:20px;">
        ${escapeHtml(m.company || (isEn ? "Client to define" : "Cliente por definir"))} – ${escapeHtml(m.project || (isEn ? "Project to define" : "Proyecto por definir"))}
      </div>
      <div style="color:#0057FE;font-weight:400;font-size:11.5px;margin-top:2px;">
        ${isEn ? "TECHNICAL & COMMERCIAL PROPOSAL" : "PROPUESTA TÉCNICA Y ECONÓMICA"} · ${escapeHtml(m.quote_id)} · v${appState.project_version || 1}
      </div>
    </div>

    <div style="font-size:12.5px;font-weight:700;color:#162139;margin-top:12px;">
      ${escapeHtml(w.section_title || (isEn ? "BACKGROUND" : "ANTECEDENTES"))}
    </div>
    <div style="font-size:12.5px;font-weight:700;color:#162139;margin:4px 0 8px;">
      ${escapeHtml(w.subtitle || "")}
    </div>
    <p style="font-size:12px;text-align:justify;margin-bottom:10px;white-space:pre-line;">
      ${escapeHtml(w.antecedentes || tbdStr)}
    </p>

    ${(w.justificacion_tecnica || w.justificacion) ? `
      <div style="font-family:var(--font-heading);font-size:12.5px;font-weight:700;color:#0057FE;margin:12px 0 4px;">
        ${isEn ? "TECHNOLOGICAL JUSTIFICATION & OPERATIONAL VALUE" : "JUSTIFICACIÓN TECNOLÓGICA Y RETORNO OPERATIVO"}
      </div>
      <p style="font-size:12px;text-align:justify;margin-bottom:12px;white-space:pre-line;color:#162139;">
        ${escapeHtml(w.justificacion_tecnica || w.justificacion)}
      </p>
    ` : ""}

    ${(lastCalculated.leasing && lastCalculated.leasing.enabled) ? `
      <div style="background:#EFF6FF;border:1px solid #93C5FD;border-left:4px solid #0057FE;padding:10px 14px;border-radius:6px;margin:10px 0 12px;">
        <div style="font-family:var(--font-heading);font-size:12px;font-weight:700;color:#0057FE;margin-bottom:4px;">
          ★ ${isEn ? "OPERATING LEASE ADVANTAGES (OPEX · 100% DEDUCTIBLE vs. CAPEX)" : "VENTAJAS DEL ARRENDAMIENTO PURO (OPEX · 100% DEDUCIBLE vs. CAPEX)"}
        </div>
        <div style="font-size:11.5px;color:#162139;line-height:1.45;">
          ${isEn
            ? `Pure Operating Lease at ${lastCalculated.leasing.term_months} months (${lastCalculated.leasing.term_years} years), factor ${Number(lastCalculated.leasing.factor).toFixed(4)}: estimated rent <strong>${fmtMoney(lastCalculated.leasing.monthly_rent)} ${curr}/mo + VAT</strong> with <strong>$1.00 USD</strong> buyout option. 100% tax-deductible as an operating service expense (OPEX) vs. multi-year fixed-asset depreciation (CAPEX), preserving cash flow and credit lines.`
            : `Arrendamiento Puro a ${lastCalculated.leasing.term_months} meses (${lastCalculated.leasing.term_years} años), factor ${Number(lastCalculated.leasing.factor).toFixed(4)}: renta mensual estimada de <strong>${fmtMoney(lastCalculated.leasing.monthly_rent)} ${curr}/mes + IVA</strong> con opción de adquisición a <strong>$1.00 USD</strong>. 100% deducible como servicio/gasto operativo (OPEX) frente a la depreciación gradual de la compra física (CAPEX), sin descapitalizar el flujo de efectivo.`
          }
        </div>
      </div>
    ` : ""}

    <div style="font-family:var(--font-heading);font-size:12.5px;font-weight:700;color:#0057FE;margin:12px 0 4px;">
      ${isEn ? "TECHNICAL SOLUTION SCOPE" : "ALCANCE TÉCNICO DE LA SOLUCIÓN"}
    </div>
    <p style="font-size:12px;text-align:justify;margin-bottom:12px;white-space:pre-line;">
      ${escapeHtml(w.alcance_tecnico || tbdStr)}
    </p>

    ${appState.annexes.architecture_image ? `
      <div style="text-align:center;margin:14px 0;background:#0B1120;padding:10px;border-radius:8px;">
        <img src="${appState.annexes.architecture_image}" style="max-width:100%;max-height:260px;border-radius:6px;box-shadow:0 4px 14px rgba(0,0,0,0.25);" />
        <div style="font-size:11px;color:#94A3B8;margin-top:6px;font-style:italic;">
          ${isEn ? "Figure 1: Proposed Architecture Diagram" : "Figura 1: Diagrama de Arquitectura Propuesta"}
        </div>
      </div>
    ` : ""}

    <div style="font-family:var(--font-heading);font-size:12.5px;font-weight:700;color:#0057FE;margin:14px 0 6px;">
      ${isEn ? `TECHNICAL & COMMERCIAL SOLUTION SCOPE (${curr})` : `ALCANCE TÉCNICO Y ECONÓMICO DE LA SOLUCIÓN (${curr})`}
    </div>
    <div style="background:#F0F4FA;border:1px solid #D6E3F8;border-left:4px solid #0057FE;padding:10px 14px;border-radius:6px;margin:8px 0 10px;">
      <div style="font-family:var(--font-heading);font-size:11.5px;font-weight:700;color:#0057FE;margin-bottom:4px;">
        ${hasServices ? (isEn ? "EXECUTIVE SOLUTION SUMMARY" : "RESUMEN EJECUTIVO DE LA SOLUCIÓN") : (isEn ? "EXECUTIVE PROPOSAL SUMMARY" : "RESUMEN EJECUTIVO DE LA PROPUESTA")}
      </div>
      <div style="font-size:11.5px;text-align:justify;color:#162139;line-height:1.45;">
        ${escapeHtml(execSummaryText)}
      </div>
    </div>
    <table style="width:100%;border-collapse:collapse;font-size:12px;margin-bottom:14px;">
      <thead>
        <tr style="background:#0057FE;color:#FFFFFF;font-family:var(--font-heading);">
          <th style="padding:7px;">${isEn ? "Item" : "Partida"}</th>
          <th style="padding:7px;">${isEn ? "Brand" : "Marca"}</th>
          <th style="padding:7px;text-align:left;">${isEn ? "Description" : "Descripción"}</th>
          <th style="padding:7px;">${isEn ? "Part Number" : "Núm. Parte"}</th>
          <th style="padding:7px;">${isEn ? "Qty" : "Cant."}</th>
          ${showItemDelivery ? `<th style="padding:7px;">${isEn ? "Lead Time" : "Entrega"}</th>` : ""}
          <th style="padding:7px;text-align:right;">${isEn ? "Unit Price" : "P. Unitario"}</th>
          <th style="padding:7px;text-align:right;">${isEn ? `Extended (${curr})` : `Monto (${curr})`}</th>
        </tr>
      </thead>
      <tbody>${rowsHtml}</tbody>
      <tfoot>
        <tr style="background:#0056FF;color:#FFFFFF;font-weight:700;">
          <td colspan="${showItemDelivery ? 7 : 6}" style="padding:8px;text-align:right;font-family:var(--font-heading);">Subtotal (${curr})</td>
          <td style="padding:8px;text-align:right;">${fmtMoney(lastCalculated.subtotalSale)}</td>
        </tr>
        ${(lastCalculated.leasing && lastCalculated.leasing.enabled) ? `
        <tr style="background:#EFF6FF;color:#162139;font-weight:700;">
          <td colspan="${showItemDelivery ? 7 : 6}" style="padding:7px 8px;text-align:right;font-family:var(--font-heading);font-size:11.5px;">
            ${isEn
              ? `Est. Operating Lease (${lastCalculated.leasing.term_months}m · factor ${Number(lastCalculated.leasing.factor).toFixed(4)} · $1.00 USD buyout)`
              : `Renta Mensual Arrendamiento Puro (${lastCalculated.leasing.term_months}m · factor ${Number(lastCalculated.leasing.factor).toFixed(4)} · compra $1.00 USD)`}
          </td>
          <td style="padding:7px 8px;text-align:right;color:#0057FE;">${fmtMoney(lastCalculated.leasing.monthly_rent)} /mes</td>
        </tr>` : ""}
      </tfoot>
    </table>

    <div style="margin-top:12px;">
      <div style="font-family:'Helvetica Neue',sans-serif;font-size:13px;color:#162139;margin-bottom:6px;">
        ${isEn ? "Commercial terms & conditions" : "Términos y condiciones comerciales"}
      </div>
      ${termsPreviewHtml}
    </div>
  `;

  // 1. Vista Previa en Vivo de Hoja Excel SCJ2926
  const excelBox = document.getElementById("excel-preview-content");
  if (excelBox) {
    const xlRowsHtml = itemsToShow
      .map(
        (it) => `
        <tr style="border-bottom:1px solid #CBD5E1;">
          <td style="padding:6px 7px;text-align:center;font-weight:700;">${it.code}</td>
          <td style="padding:6px 7px;text-align:center;">${escapeHtml(it.vendor)}</td>
          <td style="padding:6px 7px;font-size:11px;">${escapeHtml(it.description).replace(/\n/g, "<br>")}</td>
          <td style="padding:6px 7px;text-align:center;font-size:10.5px;">${escapeHtml(it.part_number)}</td>
          <td style="padding:6px 7px;text-align:center;font-weight:700;">${it.qty}</td>
          <td style="padding:6px 7px;text-align:center;">${escapeHtml(it.unit)}</td>
          <td style="padding:6px 7px;text-align:right;">${fmtMoney(it.unit_price)}</td>
          <td style="padding:6px 7px;text-align:right;font-weight:700;">${fmtMoney(it.amount)}</td>
          <td style="padding:6px 7px;text-align:center;background:#F8FAFC;">${escapeHtml(it.cost_type)}</td>
          <td style="padding:6px 7px;text-align:right;background:#F8FAFC;">${fmtMoney(it.base_cost_usd)}</td>
          <td style="padding:6px 7px;text-align:right;background:#F8FAFC;">${fmtMoney(it.base_cost_mxn)}</td>
          <td style="padding:6px 7px;text-align:right;background:#F8FAFC;font-weight:700;color:var(--mt-deep-blue);">${(it.real_gp * 100).toFixed(1)}%</td>
        </tr>`
      )
      .join("");

    excelBox.innerHTML = `
      <div style="background:#FFFFFF;border:1px solid #CBD5E1;border-radius:6px;box-shadow:0 2px 8px rgba(0,0,0,0.06);padding:16px;overflow-x:auto;">
        <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid var(--mt-blue);padding-bottom:10px;margin-bottom:12px;gap:12px;flex-wrap:wrap;">
          <div>
            <div style="font-family:var(--font-heading);font-size:18px;font-weight:700;color:var(--mt-deep-blue);">
              MTnet ≈ Plantilla de Cotización SCJ2926 (${curr})
            </div>
            <div style="font-size:11.5px;color:var(--mt-slate);margin-top:2px;">
              ${escapeHtml(m.company || tbdStr)} · ${escapeHtml(m.project || tbdStr)} · Folio: <strong>${escapeHtml(m.quote_id)}</strong> · v${appState.project_version || 1}
            </div>
          </div>
          <div style="text-align:right;font-size:11px;background:#F0F6FF;padding:6px 12px;border-radius:6px;border:1px solid #BFDBFE;">
            <div><strong>T.C. DOF:</strong> $${Number(appState.currency_control.dof_rate || 18.54).toFixed(2)}</div>
            <div><strong>N11 (USD→MXN):</strong> $${lastCalculated.tcDllsMxn.toFixed(4)} · <strong>N12 (MXN→USD):</strong> $${lastCalculated.tcMxnDlls.toFixed(4)}</div>
          </div>
        </div>

        <table style="width:100%;border-collapse:collapse;font-size:11px;margin-bottom:12px;">
          <thead>
            <tr style="background:#0057FE;color:#FFFFFF;font-family:var(--font-heading);font-size:10.5px;">
              <th style="padding:6px 7px;">#</th>
              <th style="padding:6px 7px;">${isEn ? "Vendor" : "Proveedor"}</th>
              <th style="padding:6px 7px;text-align:left;">${isEn ? "Description / Specifications" : "Descripción / Especificaciones"}</th>
              <th style="padding:6px 7px;">${isEn ? "Part No." : "Núm. Parte"}</th>
              <th style="padding:6px 7px;">${isEn ? "Qty" : "Cant"}</th>
              <th style="padding:6px 7px;">${isEn ? "Unit" : "Unid"}</th>
              <th style="padding:6px 7px;text-align:right;">${isEn ? `Unit Price (${curr})` : `P. Unitario (${curr})`}</th>
              <th style="padding:6px 7px;text-align:right;">${isEn ? `Extended (${curr})` : `Monto (${curr})`}</th>
              <th style="padding:6px 7px;background:#002781;">${isEn ? "Cost Type" : "Tipo Costo"}</th>
              <th style="padding:6px 7px;background:#002781;text-align:right;">Costo USD (O)</th>
              <th style="padding:6px 7px;background:#002781;text-align:right;">Costo MXN (P)</th>
              <th style="padding:6px 7px;background:#002781;text-align:right;">GP (K)</th>
            </tr>
          </thead>
          <tbody>${xlRowsHtml}</tbody>
          <tfoot>
            <tr style="background:#F1F5F9;font-weight:700;border-top:2px solid #0057FE;">
              <td colspan="7" style="padding:7px;text-align:right;">${isEn ? "Subtotal Sale" : "Subtotal Venta"} (${curr}):</td>
              <td style="padding:7px;text-align:right;color:var(--mt-blue);">${fmtMoney(lastCalculated.subtotalSale)}</td>
              <td colspan="3" style="padding:7px;text-align:right;">${isEn ? "Global Gross Profit:" : "Margen Global GP:"}</td>
              <td style="padding:7px;text-align:right;color:#002781;">${(lastCalculated.globalGp * 100).toFixed(1)}%</td>
            </tr>
          </tfoot>
        </table>

        <div style="display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;background:#F8FAFC;padding:10px 14px;border-radius:6px;font-size:11px;border:1px solid #E2E8F0;">
          <div>
            <strong>${isEn ? "Lead Time:" : "Tiempo de Entrega:"}</strong> ${escapeHtml(delivDisplay)}<br>
            <strong>${isEn ? "Payment Terms:" : "Condiciones de Pago:"}</strong> ${escapeHtml(payDisplay)}
          </div>
          <div style="text-align:right;">
            <strong>${isEn ? "Total Direct Cost:" : "Costo Total:"}</strong> ${fmtMoney(lastCalculated.totalCost)} ${curr} · 
            <strong>${isEn ? "Total Profit:" : "Utilidad Neta:"}</strong> ${fmtMoney(lastCalculated.profit)} ${curr}
          </div>
        </div>
      </div>
    `;
  }

  // 2. Vista Previa en Vivo de Presentación PPTX
  const pptTitleEl = document.getElementById("ppt-prev-title");
  if (pptTitleEl) {
    pptTitleEl.textContent = isEn ? "Consolidated Investment" : "Inversión consolidada";
  }
  const pptHdrConcept = document.getElementById("ppt-prev-hdr-concept");
  if (pptHdrConcept) {
    pptHdrConcept.textContent = isEn ? "CONCEPT / LINE ITEM" : "CONCEPTO / PARTIDA";
  }

  const hasArch = Boolean(appState.annexes && appState.annexes.architecture_image);
  document.getElementById("ppt-prev-kicker").textContent = isEn
    ? `COMMERCIAL PROPOSAL SCHEDULE · ${curr} (QUOTE ${m.quote_id}) · ${hasArch ? "Slide 8" : "Slide 7"} · v${appState.project_version || 1}`
    : `IMPORTES DE LA PROPUESTA COMERCIAL · ${curr} (FOLIO ${m.quote_id}) · ${hasArch ? "Diapositiva 8" : "Diapositiva 7"} · v${appState.project_version || 1}`;
  document.getElementById("ppt-prev-col-curr").textContent = isEn ? `AMOUNT (${curr})` : `IMPORTE (${curr})`;
  document.getElementById("ppt-prev-total-lbl").textContent = isEn ? `CONSOLIDATED SUBTOTAL (${curr})` : `SUBTOTAL CONSOLIDADO (${curr})`;
  document.getElementById("ppt-prev-total-val").textContent = fmtMoney(lastCalculated.subtotalSale);

  const pptRowsContainer = document.getElementById("ppt-prev-rows");
  const top4 = itemsToShow.slice(0, 4);
  pptRowsContainer.innerHTML = top4
    .map((it) => {
      const firstLine = String(it.description || "").split("\n")[0].replace("Modelo:", "").trim();
      return `
        <div class="pptx-inv-row">
          <span><strong>${escapeHtml(it.vendor)}</strong> · ${escapeHtml(firstLine.slice(0, 62))} (${it.qty} ${escapeHtml(it.unit)})</span>
          <strong>${fmtMoney(it.amount)}</strong>
        </div>
      `;
    })
    .join("");

  const valDaysStr = Number(m.validity_days || 0) > 0 ? `${m.validity_days} ${isEn ? "days" : "días"}` : tbdStr;
  const credDaysStr = Number(m.credit_days || 0) > 0 ? `${isEn ? "Net " : ""}${m.credit_days} ${isEn ? "days" : "días"}` : tbdStr;
  const scopeFoot = hasServices
    ? (isEn ? "Includes services/engineering as itemized." : "Incluye servicios/instalación según partidas activas.")
    : (isEn ? "Supply only (excludes installation/configuration unless itemized)." : "Solo suministro (no incluye instalación ni puesta en marcha salvo partida expresa).");
  const lsPrev = lastCalculated.leasing || {};
  const leaseFootNote = lsPrev.enabled
    ? (isEn
        ? ` | Operating Lease (${lsPrev.term_months}m, factor ${Number(lsPrev.factor).toFixed(4)}): ${fmtMoney(lsPrev.monthly_rent)} ${curr}/mo + VAT · $1.00 USD buyout.`
        : ` | Arrendamiento Puro (${lsPrev.term_months}m, factor ${Number(lsPrev.factor).toFixed(4)}): ${fmtMoney(lsPrev.monthly_rent)} ${curr}/mes + IVA · Opción compra $1.00 USD.`)
    : "";
  document.getElementById("ppt-prev-footnote").textContent = isEn
    ? `Total active line items in ${curr} before 16% VAT. Validity: ${valDaysStr}. Credit: ${credDaysStr}. Lead time: ${delivDisplay}. ${scopeFoot}${leaseFootNote}`
    : `Total aritmético de las partidas activas en ${curr} antes de IVA (16%). Vigencia: ${valDaysStr}. Crédito: ${credDaysStr}. Entrega: ${delivDisplay}. ${scopeFoot}${leaseFootNote}`;

  renderVersionStatusBadge();
}

function renderValidationPanel(result) {
  const panel = document.getElementById("tab3-validation-panel");
  if (!panel) return;
  if (!result) {
    panel.style.display = "none";
    panel.innerHTML = "";
    return;
  }
  const errors = result.blocking_errors || [];
  const warnings = result.warnings || [];
  const status = result.status || "ready";
  const borderCol = status === "blocked" ? "#EF4444" : (status === "warning" ? "#F59E0B" : "#10B981");
  const bgCol = status === "blocked" ? "#FEF2F2" : (status === "warning" ? "#FFFBEB" : "#ECFDF5");
  const titleCol = status === "blocked" ? "#991B1B" : (status === "warning" ? "#92400E" : "#065F46");
  const icon = status === "blocked" ? "⛔" : (status === "warning" ? "⚠️" : "✅");
  const headline = status === "blocked"
    ? `Exportación "Listo para cliente" bloqueada (${errors.length} error(es) bloqueante(s), ${warnings.length} advertencia(s))`
    : (status === "warning"
      ? `Listo para cliente con ${warnings.length} advertencia(s) por revisar`
      : `Validación exitosa · Versión v${appState.project_version || 1} lista para cliente`);

  const renderList = (items, badgeBg, badgeFg, label) => {
    if (!items.length) return "";
    return items.map((it) => `
      <li style="margin-bottom:6px;">
        <span style="display:inline-block;padding:1px 6px;border-radius:4px;font-size:10.5px;font-weight:700;background:${badgeBg};color:${badgeFg};margin-right:6px;">${escapeHtml(label)} · ${escapeHtml(it.document || "Proyecto")} / ${escapeHtml(it.section || "General")}</span>
        <span style="color:#0F172A;">${escapeHtml(it.message || "")}</span>
        ${it.claim ? `<div style="font-size:11px;color:#475569;margin-top:2px;">Detalle detectado: <code>${escapeHtml(it.claim)}</code></div>` : ""}
      </li>
    `).join("");
  };

  panel.style.display = "block";
  panel.style.border = `1px solid ${borderCol}`;
  panel.style.borderLeft = `5px solid ${borderCol}`;
  panel.style.background = bgCol;
  panel.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
      <div style="font-weight:700;color:${titleCol};font-size:13px;">${icon} ${escapeHtml(headline)}</div>
      <div style="font-size:11px;color:#475569;">Folio: <strong>${escapeHtml((appState.metadata && appState.metadata.quote_id) || "S/N")}</strong> · Versión: <strong>v${appState.project_version || 1}</strong></div>
    </div>
    ${(errors.length || warnings.length) ? `
      <ul style="margin:8px 0 0;padding-left:18px;font-size:12px;">
        ${renderList(errors, "#FEE2E2", "#991B1B", "BLOQUEANTE")}
        ${renderList(warnings, "#FEF3C7", "#92400E", "ADVERTENCIA")}
      </ul>
    ` : `<div style="font-size:12px;color:#065F46;margin-top:4px;">Sin contradicciones detectadas entre partidas, alcance, condiciones y anexos.</div>`}
  `;
}

async function runProposalValidation(silent = false) {
  syncStateFromUI();
  syncAnnexFromUI();
  ensureProjectIdentity();
  if (!silent) showToast("Validando consistencia del proyecto activo...");
  try {
    const resp = await fetch(`${API_BASE}/api/validate-proposal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(appState),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    lastValidationResult = data;
    validatedVersion = appState.project_version || 1;
    renderValidationPanel(data);
    renderVersionStatusBadge();
    const outBanner = document.getElementById("tab3-outdated-banner");
    if (outBanner) outBanner.style.display = "none";
    if (!silent) {
      if (!data.ready_for_client) {
        showToast(`⚠️ Validación detectó ${(data.blocking_errors || []).length} error(es) bloqueante(s). Revisa el detalle antes de enviar al cliente.`);
      } else if ((data.warnings || []).length > 0) {
        showToast(`Validación completada con ${data.warnings.length} advertencia(s).`);
      } else {
        showToast("✅ Validación exitosa: paquete listo para cliente.");
      }
    }
    return data;
  } catch (err) {
    showToast(`Error al validar propuesta: ${err.message}`);
    return null;
  }
}

async function exportDocument(format, exportMode = "draft") {
  const val = await runProposalValidation(true);
  if (exportMode === "client" && (!val || !val.ready_for_client)) {
    showToast(
      !val
        ? "⛔ No se pudo completar la validación previa; verifica tu conexión o descarga como Borrador para revisión."
        : "⛔ Exportación bloqueada: corrige los errores críticos o descarga como Borrador para revisión."
    );
    const panel = document.getElementById("tab3-validation-panel");
    if (panel) panel.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }

  const labels = {
    excel: "Excel (.xlsm)",
    word: "Word Hoja Membretada (.docx)",
    pptx: "Presentación Ejecutiva (.pptx)",
    all: exportMode === "client" ? "Paquete Listo para Cliente 3 en 1 (.zip)" : "Paquete Borrador para Revisión (.zip)",
  };
  showToast(`Generando ${labels[format] || format} (v${appState.project_version || 1})...`);

  try {
    const payloadToSend = { ...appState, _export_mode: exportMode };
    if (exportMode === "client" && !isProjectDirty && appState._id && appState._revision) {
      payloadToSend.approved_revision = appState._revision;
    }
    const resp = await fetch(`${API_BASE}/api/generate/${format}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payloadToSend),
    });
    if (resp.status === 422) {
      const errData = await resp.json().catch(() => ({}));
      const serverVal = errData && errData.detail && errData.detail.validation;
      if (serverVal) {
        lastValidationResult = serverVal;
        validatedVersion = appState.project_version || 1;
        renderValidationPanel(serverVal);
        renderVersionStatusBadge();
      }
      showToast("⛔ El servidor bloqueó la descarga Listo para cliente por inconsistencias.");
      return;
    }
    if (!resp.ok) {
      const errData = await resp.json().catch(() => ({}));
      const detailMsg =
        (errData && errData.detail && (errData.detail.message || (typeof errData.detail === "string" ? errData.detail : ""))) ||
        `HTTP ${resp.status}`;
      throw new Error(detailMsg);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const qid = (appState.metadata.quote_id || "SCJ2926-A01").replace(/[^a-zA-Z0-9_-]/g, "");
    const draftPrefix = (exportMode === "draft" && val && !val.ready_for_client) ? "BORRADOR_" : "";
    const extMap = {
      excel: `${draftPrefix}${qid}.xlsm`,
      word: `${draftPrefix}${qid}_Propuesta_Formal.docx`,
      pptx: `${draftPrefix}${qid}_Presentacion_Ejecutiva.pptx`,
      all: `${draftPrefix}${qid}_Paquete_Propuesta_MTnet.zip`,
    };
    a.href = url;
    a.download = extMap[format] || `${qid}.bin`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    const modeTag = exportMode === "client" ? "Listo para cliente" : (val && !val.ready_for_client ? "Borrador para revisión" : "Generado");
    showToast(`${modeTag} (v${appState.project_version || 1}): ${extMap[format]}`);
  } catch (err) {
    console.error("[exportDocument]", err);
    showToast(`Error al descargar archivo desde el servidor: ${err.message || "Error desconocido"}`);
  }
}

/**
 * ---------------------------------------------------------------------------
 * CÁLCULO OFICIAL DE FOLIO DE COTIZACIÓN MTNET
 * Formato: 3 letras + 4 números + guión + 1 letra + 2 números
 * Ej. GEK1826-A01 (Gobierno del Estado, Noviembre [K], 18 día, 26 año, Ver A, Rev 01)
 * ---------------------------------------------------------------------------
 */
function extractClientPrefix(company) {
  return window.MTnetProjects ? window.MTnetProjects.extractClientPrefix(company) : "MT";
}

function calculateQuoteFolio(company, major = "A", minor = 1, date = new Date()) {
  return window.MTnetProjects ? window.MTnetProjects.calculateFolio(company, major, minor, date) : "MT010126-A01";
}

function autoComposeProjectSaveName(force = false) {
  const quoteVal = (document.getElementById("meta-quote-id")?.value ?? appState.metadata.quote_id ?? "").trim();
  const projVal = (document.getElementById("meta-project")?.value ?? appState.metadata.project ?? "").trim();
  const aliasEl = document.getElementById("meta-alias");
  if (!force && appState._manualAlias) return;
  const composed = window.MTnetProjects ? window.MTnetProjects.composeSaveName(quoteVal, projVal) : (quoteVal && projVal ? `${quoteVal} - ${projVal}` : quoteVal || projVal);
  if (force) appState._manualAlias = false;
  appState.alias = composed;
  if (aliasEl) aliasEl.value = composed;
  if (force) showToast(`⚡ Nombre del proyecto: ${composed}`);
}

function handleManualAliasChange() {
  const aliasEl = document.getElementById("meta-alias");
  const curVal = aliasEl ? aliasEl.value : "";
  const quoteVal = (document.getElementById("meta-quote-id")?.value ?? appState.metadata.quote_id ?? "").trim();
  const projVal = (document.getElementById("meta-project")?.value ?? appState.metadata.project ?? "").trim();
  appState.alias = curVal;
  appState._manualAlias = window.MTnetProjects ? !window.MTnetProjects.isAutoSaveName(curVal, quoteVal, projVal, false) : Boolean(curVal.trim());
}

function handleProjectDescChange() {
  syncStateFromUI();
  autoComposeProjectSaveName(false);
}

function autoCalculateQuoteId(force = false) {
  const companyInput = document.getElementById("meta-company");
  const quoteInput = document.getElementById("meta-quote-id");
  const comp = companyInput ? companyInput.value.trim() : (appState.metadata.company || "");
  const curr = quoteInput ? quoteInput.value.trim() : (appState.metadata.quote_id || "");
  const rev = window.MTnetProjects ? window.MTnetProjects.parseFolioRevision(curr) : { major: "A", minor: 1 };
  const newFolio = calculateQuoteFolio(comp, rev.major, rev.minor);
  if (force && appState.metadata) appState.metadata._manualFolio = false;
  if (quoteInput) quoteInput.value = newFolio;
  appState.metadata.quote_id = newFolio;
  syncStateFromUI();
  autoComposeProjectSaveName(false);
  if (force) {
    showToast(`⚡ Folio calculado: ${newFolio}`);
  }
}

function bumpQuoteRevision(type = "minor") {
  const quoteInput = document.getElementById("meta-quote-id");
  const comp = (document.getElementById("meta-company")?.value || appState.metadata.company || "").trim();
  const curr = quoteInput ? quoteInput.value.trim() : (appState.metadata.quote_id || "");
  const bumped = window.MTnetProjects
    ? window.MTnetProjects.bumpFolio(curr, comp, type)
    : { folio: calculateQuoteFolio(comp, "A", 2), major: "A", minor: 2 };

  if (type === "minor") {
    showToast(`Revisión menor incrementada a ${bumped.major}${String(bumped.minor).padStart(2, "0")}`);
  } else if (type === "major") {
    showToast(`Versión mayor incrementada a ${bumped.major}01`);
  }
  if (quoteInput) quoteInput.value = bumped.folio;
  appState.metadata.quote_id = bumped.folio;
  syncStateFromUI();
  autoComposeProjectSaveName(false);
}

function handleCompanyChange() {
  syncStateFromUI();
  const quoteInput = document.getElementById("meta-quote-id");
  const curr = quoteInput ? quoteInput.value.trim() : "";
  const canAuto = window.MTnetProjects
    ? window.MTnetProjects.isAutoReplaceableFolio(curr, Boolean(appState.metadata?._manualFolio))
    : (!curr || !appState.metadata._manualFolio);
  if (canAuto) {
    autoCalculateQuoteId(false);
  }
}

function handleDeliveryWeeksChange(val) {
  const v = String(val || "").trim();
  const mEl = document.getElementById("meta-delivery-weeks");
  const tEl = document.getElementById("trv-delivery-weeks");
  if (mEl && mEl.value !== v) mEl.value = v;
  if (tEl && tEl.value !== v) tEl.value = v;
  appState.metadata.delivery_weeks = v;
  if (!appState.annexes) appState.annexes = {};
  if (!appState.annexes.excel_notes) appState.annexes.excel_notes = {};
  appState.annexes.excel_notes.delivery_time = v;
  const anxEl = document.getElementById("anx-xl-delivery");
  if (anxEl && anxEl.value !== v) anxEl.value = v;
  touchProjectVersion("entrega");
  updateLivePreviews();
}

function handleManualQuoteIdChange() {
  if (appState && appState.metadata) appState.metadata._manualFolio = true;
  syncStateFromUI();
  autoComposeProjectSaveName(false);
}

/**
 * MODAL DE AYUDA / README IN-APP
 */
function openReadmeModal() {
  const modal = document.getElementById("modal-readme");
  if (modal) modal.style.display = "flex";
}

function closeReadmeModal() {
  const modal = document.getElementById("modal-readme");
  if (modal) modal.style.display = "none";
}

function confirmNewProject() {
  if (appState.items.length > 0 || (appState.metadata.company && appState.metadata.company !== "Cliente")) {
    if (!confirm("¿Deseas iniciar un proyecto nuevo y limpiar todos los datos actuales? Te sugerimos guardar tu proyecto actual primero.")) {
      return;
    }
  }
  createNewProjectClean();
}

function resetDiagramPreviewUI() {
  const t3 = document.getElementById("tab3-diagram-img");
  const t3p = document.getElementById("tab3-diagram-preview");
  const t3x = document.getElementById("btn-tab3-clear-diagram");
  const sum = document.getElementById("tab3-diagram-summary");
  if (t3) {
    t3.src = "";
    t3.style.display = "none";
  }
  if (t3p) t3p.style.display = "none";
  if (t3x) t3x.style.display = "none";
  if (sum) sum.style.display = "none";
  setDiagramBadges("Sin Diagrama (Opcional)", "rgba(255,255,255,0.2)");
}

function createNewProjectClean() {
  appState = JSON.parse(JSON.stringify(CLEAN_PROPOSAL_STATE));
  appState.project_uid = generateProjectUid();
  appState.project_version = 1;
  appState._manualAlias = false;
  appState.metadata._manualFolio = false;
  if (window.MTnetProjects) {
    appState.metadata.quote_id = window.MTnetProjects.calculateFolio("");
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
  }
  openSubCostRows = {};
  delete appState._id;
  clearTransientProjectInputs();
  resetDiagramPreviewUI();
  populateUIFromState();
  isProjectDirty = false;
  showToast(`✨ Proyecto nuevo iniciado. Folio asignado: ${appState.metadata.quote_id}`);
}

async function saveCurrentProject(forceOverwrite = false) {
  syncStateFromUI();
  syncAnnexFromUI();
  if (!String(appState.alias || "").trim() && window.MTnetProjects) {
    appState.alias = window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
    const aliasEl = document.getElementById("meta-alias");
    if (aliasEl) aliasEl.value = appState.alias;
  }
  showToast("💾 Guardando proyecto en la base de datos...");
  try {
    const resp = await fetch(`${API_BASE}/api/projects`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        payload: appState,
        id: appState._id,
        expected_revision: forceOverwrite ? null : (appState._revision ?? null),
        expected_generation: forceOverwrite ? null : (appState._generation ?? null),
        force_overwrite: forceOverwrite,
      }),
    });
    if (resp.status === 409) {
      const cdata = await resp.json().catch(() => ({}));
      const cf = cdata.conflict || {};
      const msg =
        `⚠️ CONFLICTO DE EDICIÓN:\n` +
        `Otro usuario (${cf.current_updated_by || "equipo"}) ya guardó la revisión v${cf.current_revision || "?"}.\n` +
        `Total actual en servidor: ${cf.current_subtotal_sale ?? "?"} · Tu total: ${cf.incoming_subtotal_sale ?? "?"} (Δ ${cf.subtotal_delta ?? 0}).\n\n` +
        `Aceptar = Guardar como COPIA NUEVA para no perder tus cambios.\n` +
        `Cancelar = Detener y recargar el proyecto desde Abrir.`;
      if (confirm(msg)) {
        appState._id = null;
        appState._revision = null;
        appState._generation = null;
        if (appState.project_uid) appState.project_uid = "";
        return saveCurrentProject(false);
      }
      showToast("⚠️ Guardado detenido por conflicto de revisión. Abre el proyecto más reciente.");
      return;
    }
    if (!resp.ok) {
      const ed = await resp.json().catch(() => ({}));
      throw new Error(ed.detail || `HTTP ${resp.status}`);
    }
    const data = await resp.json();
    appState._id = data.id;
    appState._revision = data.revision || 1;
    appState._generation = data.generation ?? null;
    appState.snapshot_hash = data.snapshot_hash || "";
    if (typeof data.alias === "string") appState.alias = data.alias;
    isProjectDirty = false;
    const aliasTag = appState.alias ? ` · "${appState.alias}"` : "";
    showToast(`✅ Guardado v${appState._revision}. Folio: ${data.quote_id}${aliasTag} (${data.company})`);
  } catch (err) {
    showToast(`Error al guardar proyecto: ${err.message}`);
  }
}

let cachedSavedProjects = [];

async function openSavedProjectsModal() {
  const modal = document.getElementById("modal-projects");
  if (modal) {
    modal.style.display = "flex";
    await fetchAndRenderSavedProjects();
  }
}

function closeSavedProjectsModal() {
  const modal = document.getElementById("modal-projects");
  if (modal) modal.style.display = "none";
}

async function fetchAndRenderSavedProjects(search = "") {
  const listEl = document.getElementById("list-saved-projects");
  const countEl = document.getElementById("lbl-projects-count");
  if (listEl) listEl.innerHTML = '<div style="text-align:center;padding:20px;color:#64748B;">Cargando proyectos...</div>';
  try {
    const q = search ? `?q=${encodeURIComponent(search)}` : "";
    const resp = await fetch(`${API_BASE}/api/projects${q}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    cachedSavedProjects = data.projects || [];
    renderSavedProjectsList(cachedSavedProjects);
    if (countEl) countEl.textContent = `${cachedSavedProjects.length} proyecto(s) guardado(s)`;
  } catch (err) {
    if (listEl) listEl.innerHTML = `<div style="text-align:center;padding:20px;color:#EF4444;">No se pudieron cargar los proyectos: ${escapeHtml(err.message)}</div>`;
  }
}

function filterSavedProjects(val) {
  const q = (val || "").toLowerCase().trim();
  if (!q) {
    renderSavedProjectsList(cachedSavedProjects);
    return;
  }
  const filtered = cachedSavedProjects.filter(p =>
    window.MTnetProjects
      ? window.MTnetProjects.matchesSearch(p, q)
      : (p.alias || "").toLowerCase().includes(q) ||
        (p.quote_id || "").toLowerCase().includes(q) ||
        (p.company || "").toLowerCase().includes(q) ||
        (p.project || "").toLowerCase().includes(q)
  );
  renderSavedProjectsList(filtered);
}

window._onMtProjectRenamed = function (pid, res) {
  cachedSavedProjects = cachedSavedProjects.map((item) =>
    item.id === pid
      ? {
          ...item,
          alias: res.alias ?? item.alias ?? "",
          project: res.project || item.project,
          updated_at: res.updated_at || item.updated_at,
        }
      : item
  );
  if (appState._id === pid) {
    appState.alias = res.alias || "";
    const aliasInputEl = document.getElementById("meta-alias");
    if (aliasInputEl) aliasInputEl.value = appState.alias;
    appState._manualAlias = window.MTnetProjects
      ? !window.MTnetProjects.isAutoSaveName(appState.alias, appState.metadata?.quote_id, res.project || appState.metadata?.project, false)
      : Boolean(appState.alias);
    if (res.project && appState.metadata) {
      appState.metadata.project = res.project;
      const metaProjEl = document.getElementById("meta-project");
      if (metaProjEl) metaProjEl.value = res.project;
      if (typeof renderSummary === "function") renderSummary();
    }
  }
  const q = document.getElementById("input-search-projects")?.value || "";
  filterSavedProjects(q);
  showToast(`✏️ Referencia actualizada${res.alias ? `: "${res.alias}"` : "."}`);
};

function renderSavedProjectsList(projects) {
  const listEl = document.getElementById("list-saved-projects");
  if (!listEl) return;
  if (!projects.length) {
    listEl.innerHTML = '<div style="text-align:center;padding:32px;color:#94A3B8;">No hay proyectos guardados aún. Guarda el proyecto actual con el botón 💾 Guardar.</div>';
    return;
  }
  listEl.innerHTML = projects.map(p => {
    const dateStr = p.updated_at ? new Date(p.updated_at).toLocaleString("es-MX", { dateStyle: "short", timeStyle: "short" }) : "";
    const amtStr = fmtMoney(p.subtotal_sale || 0) + " " + (p.currency || "USD");
    const gpStr = ((p.global_gp || 0) * 100).toFixed(1) + "%";
    const aliasBadge = window.MTnetProjects ? window.MTnetProjects.buildAliasBadgeHtml(p) : "";
    const renameBtn = window.MTnetProjects ? window.MTnetProjects.buildRenameButtonHtml(p.id) : "";
    const renameEditor = window.MTnetProjects ? window.MTnetProjects.buildRenameEditorHtml(p, "_onMtProjectRenamed") : "";
    return `
      <div style="background:#FFFFFF;border:1px solid #E2E8F0;border-radius:8px;padding:12px 16px;transition:box-shadow .2s ease;" onmouseover="this.style.boxShadow='0 4px 12px rgba(0,0,0,0.06)'" onmouseout="this.style.boxShadow='none'">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;">
          <div style="flex:1;min-width:0;">
            ${aliasBadge}
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:3px;flex-wrap:wrap;">
              <span style="font-family:var(--font-heading);font-weight:700;color:var(--mt-deep-blue);font-size:13px;">${escapeHtml(p.quote_id || 'S/F')}</span>
              <span style="background:#EFF6FF;color:#1D4ED8;font-size:10.5px;font-weight:700;padding:2px 6px;border-radius:4px;">v${p.revision || 1}</span>
              <span style="background:#EEF2F6;color:#334155;font-size:11px;font-weight:600;padding:2px 8px;border-radius:4px;">${escapeHtml(p.company || 'Sin cliente')}</span>
              ${p.has_diagram ? '<span style="background:#ECFDF5;color:#059669;font-size:10.5px;font-weight:700;padding:2px 6px;border-radius:4px;">🖼️ Con Diagrama</span>' : ''}
              <span style="color:#94A3B8;font-size:11px;margin-left:auto;">${dateStr}</span>
            </div>
            <div style="font-size:12px;color:#475569;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
              ${escapeHtml(p.project || 'Sin título')} · <strong style="color:var(--mt-navy);">${amtStr}</strong> (GP ${gpStr}) · ${p.items_count || 0} partidas
            </div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            ${renameBtn}
            <button class="btn btn-primary btn-xs" style="padding:6px 14px;font-weight:600;" onclick="loadSavedProject('${p.id}')">
              📂 Cargar
            </button>
            <button class="btn btn-outline-danger btn-xs" style="padding:6px 10px;" onclick="deleteSavedProject('${p.id}', event)" title="Eliminar proyecto">
              🗑️
            </button>
          </div>
        </div>
        ${renameEditor}
      </div>
    `;
  }).join("");
}

async function loadSavedProject(id) {
  showToast("Cargando proyecto...");
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${id}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    if (data.project && data.project.payload) {
      clearTransientProjectInputs();
      appState = data.project.payload;
      appState._id = data.project.id;
      appState.alias = data.project.alias || appState.alias || "";
      appState._manualAlias = window.MTnetProjects
        ? !window.MTnetProjects.isAutoSaveName(appState.alias, appState.metadata?.quote_id, appState.metadata?.project, false)
        : Boolean(appState.alias);
      if (!appState.alias && window.MTnetProjects) {
        appState.alias = window.MTnetProjects.composeSaveName(appState.metadata?.quote_id, appState.metadata?.project);
      }
      appState._revision = data.project.revision || appState.revision || 1;
      appState._generation = data.project.generation ?? null;
      ensureProjectIdentity();
      openSubCostRows = {};
      populateUIFromState();
      if (appState.annexes && appState.annexes.architecture_image) {
        applyDiagramImage(appState.annexes.architecture_image);
        setDiagramBadges("✓ Diagrama Guardado Listo", "#10B981");
      } else {
        resetDiagramPreviewUI();
      }
      closeSavedProjectsModal();
      isProjectDirty = false;
      showToast(`¡Proyecto ${escapeHtml(appState.metadata.quote_id)} (${escapeHtml(appState.metadata.company)}) cargado con éxito!`);
    }
  } catch (err) {
    showToast(`Error al cargar proyecto: ${err.message}`);
  }
}

async function deleteSavedProject(id, event) {
  if (event) event.stopPropagation();
  if (!confirm("¿Seguro que deseas eliminar este proyecto guardado? Esta acción no se puede deshacer.")) return;
  try {
    const resp = await fetch(`${API_BASE}/api/projects/${id}`, { method: "DELETE" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    showToast("Proyecto eliminado.");
    await fetchAndRenderSavedProjects();
  } catch (err) {
    showToast(`Error al eliminar: ${err.message}`);
  }
}

window.addEventListener("DOMContentLoaded", () => {
  const urlParams = new URLSearchParams(window.location.search);
  const handoffRaw = urlParams.get("from_dell") === "1" ? localStorage.getItem("mtnet_dell_handoff_proposal") : null;
  if (handoffRaw) {
    try {
      const imported = JSON.parse(handoffRaw);
      localStorage.removeItem("mtnet_dell_handoff_proposal");
      const baseState = JSON.parse(JSON.stringify(CLEAN_PROPOSAL_STATE));
      appState = {
        ...baseState,
        project_uid: generateProjectUid(),
        project_version: 1,
        metadata: { ...baseState.metadata, ...(imported.metadata || {}) },
        currency_control: { ...(baseState.currency_control || {}), ...(imported.currency_control || {}) },
        items: Array.isArray(imported.items) ? imported.items : [],
        annexes: {
          ...baseState.annexes,
          ...(imported.annexes || {}),
          excel_notes: { ...(baseState.annexes?.excel_notes || {}), ...(imported.annexes?.excel_notes || {}) },
          word_details: { ...(baseState.annexes?.word_details || {}), ...(imported.annexes?.word_details || {}) },
          pptx_slides: { ...(baseState.annexes?.pptx_slides || {}), ...(imported.annexes?.pptx_slides || {}) },
        },
      };
      if (window.MTnetProjects) {
        if (!appState.metadata.quote_id || /^(DELL-A01|SCJ2926-A01)$/i.test(appState.metadata.quote_id)) {
          appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company || "");
        }
        appState.alias = imported.alias || window.MTnetProjects.composeSaveName(appState.metadata.quote_id, appState.metadata.project);
      }
      populateUIFromState();
      if (imported.voice_context) {
        const voiceEl = document.getElementById("chat-voice-input");
        if (voiceEl) voiceEl.value = imported.voice_context;
      }
      if (appState.annexes?.architecture_image) {
        applyDiagramImage(appState.annexes.architecture_image);
        setDiagramBadges("✓ Diagrama Dell Importado", "#10B981");
      }
      recalculateAndRender();
      isProjectDirty = true;
      window.history.replaceState({}, "", "/datacenter");
      const nItems = (appState.items || []).length;
      const hs = imported.handoff_summary || {};
      showToast(
        nItems
          ? `✅ Diseño Dell cargado (${nItems} partida(s)${hs.priced_from_osc ? ` · precios OSC ${hs.currency || ""}` : ""}), volumetría, diagrama y anexos completos.`
          : "✅ Contexto y volumetría Dell cargados en el Asistente IA. Agrega partidas o sube tu cotización."
      );
    } catch (e) {
      if (window.MTnetProjects && (!appState.metadata.quote_id || /^SCJ/i.test(appState.metadata.quote_id))) {
        appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company || "");
      }
      populateUIFromState();
    }
  } else {
    if (window.MTnetProjects && (!appState.metadata.quote_id || /^SCJ/i.test(appState.metadata.quote_id))) {
      appState.metadata.quote_id = window.MTnetProjects.calculateFolio(appState.metadata.company || "");
    }
    populateUIFromState();
  }
  if (window.__mtnetAuthPromise && typeof window.__mtnetAuthPromise.then === "function") {
    window.__mtnetAuthPromise.then(() => { refreshAiStatus(); fetchLiveDof(true); });
  } else {
    refreshAiStatus();
    fetchLiveDof(true);
  }
  window.addEventListener("mtnet-auth-ready", () => {
    refreshAiStatus();
    fetchLiveDof(true);
  });
  isProjectDirty = false;
  document.addEventListener("input", (ev) => {
    if (ev.target && !ev.target.closest("#modal-projects") && !ev.target.closest("#modal-readme")) {
      isProjectDirty = true;
    }
  });
  document.addEventListener("change", (ev) => {
    if (ev.target && !ev.target.closest("#modal-projects") && !ev.target.closest("#modal-readme")) {
      isProjectDirty = true;
    }
  });
});

window.addEventListener("beforeunload", (ev) => {
  if (isProjectDirty && (appState.items.length > 0 || (appState.metadata && appState.metadata.project))) {
    ev.preventDefault();
    ev.returnValue = "";
  }
});
