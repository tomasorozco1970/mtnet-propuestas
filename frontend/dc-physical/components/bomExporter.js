// MTNet Commercial BOM Generator and Excel Exporter
// Calculates Hardware, Software, Cabling, and Professional Services with custom margins & currency conversion

export const DEFAULT_COMMERCIAL_CONFIG = {
  currency: "USD", // "USD" or "MXN"
  exchangeRate: 18.50, // MXN per USD
  hardwareMarginPct: 18.0, // 18% margin on critical hardware
  cablingMarginPct: 22.0, // 22% margin on structured cabling and containment
  servicesMarginPct: 30.0, // 30% margin on engineering, installation and commissioning
  taxRatePct: 16.0 // 16% IVA Mexico
};

export function generateBOMItems(state, metrics, config = DEFAULT_COMMERCIAL_CONFIG) {
  const rackCount = state.racks.count || 8;
  const coolingUnits = metrics.thermal.unitsTotalNPlus1 || 3;
  const unitKw = state.cooling.unitCapacityKw || 20;

  // Items with manufacturer list prices and estimated costs in USD
  const items = [
    // 1. GABINETES Y CONTENCION
    {
      subsystem: "Gabinetes & Contención",
      partNumber: state.racks.brandPreference.includes("CPI") ? "ZF-42U-600-1200" : (state.racks.brandPreference.includes("Vertiv") ? "VR3100" : "AR3100"),
      description: `Gabinete de Servidor ${state.racks.heightU || 42}U (${state.racks.widthMm || 600}mm ancho x ${state.racks.depthMm || 1200}mm fondo) con puertas perforadas 80%, cerraduras y organizadores verticales`,
      brand: state.racks.brandPreference === "Sin preferencia" ? "Schneider / CPI / Vertiv" : state.racks.brandPreference,
      qty: rackCount,
      unit: "PZA",
      unitCostUSD: 1650.00,
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    },
    {
      subsystem: "Gabinetes & Contención",
      partNumber: "CAC-MOD-1200-8R",
      description: `Sistema modular de contención de pasillo frío (1.2m ancho de pasillo) para ${rackCount} racks${(state.electrical?.upsLayout === "inrow" || state.electrical?.floorPduType === "inrow") && state.electrical?.confineInRowPower !== false ? " extendido hasta UPS/PDU alineados en fila (incluye paneles ciegos de cierre hermético)" : " (InRow + Racks)"} con techo translúcido y puertas dobles corredizas`,
      brand: "CPI / Schneider",
      qty: 1,
      unit: "KIT",
      unitCostUSD: 4800.00,
      marginPct: config.cablingMarginPct,
      category: "hardware"
    },

    // 1.5 TABLERO ELECTRICO GENERAL AC DE MURO (OPCIONAL SEGUN PROYECTO)
    ...(state.electrical?.includeMainPanel !== false ? [{
      subsystem: "Distribución Eléctrica Principal AC",
      partNumber: "NQ-42-225A-NEMA1",
      description: `Tablero Eléctrico General AC mediano montado en pared (0.60×0.25×0.85 m, NEMA 1) 225A 3F ${state.electrical?.gridVoltageNominal || 220}V con interruptor principal termomagnético, zapatas y barra de tierra`,
      brand: (state.electrical?.brandPreference || "").includes("Vertiv") ? "Schneider Square D / Siemens" : "Schneider Electric Square D",
      qty: 1,
      unit: "PZA",
      unitCostUSD: 2150.00,
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    }] : []),

    // 2. ENERGIA CRITICA UPS (2N vs N+1 vs N)
    {
      subsystem: `Energía Ininterrumpida (UPS ${state.electrical.upsRedundancy || "2N"})`,
      partNumber: (state.electrical.upsRedundancy === "2N") ? "SY40K40F-2N / APM-40K-2N" : "SY40K40F-AIO / APM-40K-AIO",
      description: (state.electrical.upsRedundancy === "N+1")
        ? `Sistema UPS Modular 40kW All-in-One con bypass de mantenimiento integrado, tarjetas SNMP y redundancia N+1 interna mediante módulos de potencia hot-swap (1 bastidor compacto 600mm)`
        : ((state.electrical.upsRedundancy === "N")
            ? `Sistema UPS 40kW capacidad N simple con bypass de mantenimiento integrado (1 bastidor)`
            : `Sistema UPS Modular 40kW / 40kVA con bypass de mantenimiento integrado y baterías VRLA (2 unidades independientes para Ruta A y Ruta B 2N)`),
      brand: state.racks.brandPreference.includes("Vertiv") ? "Vertiv Liebert APM" : "Schneider Electric Symmetra PX",
      qty: (state.electrical.upsRedundancy === "2N") ? 2 : 1,
      unit: "PZA",
      unitCostUSD: (state.electrical.upsRedundancy === "N+1") ? 21000.00 : ((state.electrical.upsRedundancy === "N") ? 16000.00 : 18500.00),
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    },

    // 2.5 DISTRIBUCION DE PISO / REMOTE POWER PANEL (RPP)
    ...(state.electrical.floorPduType && state.electrical.floorPduType !== "none" ? [{
      subsystem: `Distribución de Potencia de Piso (Floor PDU / RPP)`,
      partNumber: (state.electrical.floorPduType === "inrow") ? "RPP-MOD-84P-INROW" : "FPDU-84P-STANDALONE",
      description: (state.electrical.floorPduType === "inrow")
        ? `Tablero de Distribución Remota de Piso (RPP) modular 600mm formato In-Row de 84 polos con Branch Circuit Monitoring (BCM), pantalla táctil LCD y doble entrada A+B para confinamiento en fila`
        : `Unidad de Distribución de Potencia de Piso (Floor PDU) formato perimetral de 84 polos con monitoreo de circuitos ramales (BCM) y doble alimentación A+B`,
      brand: state.racks.brandPreference.includes("Vertiv") ? "Vertiv Liebert FPC / PPC" : "Schneider Electric Modular RPP",
      qty: (state.electrical.upsRedundancy === "2N") ? 2 : 1,
      unit: "PZA",
      unitCostUSD: (state.electrical.floorPduType === "inrow") ? 9800.00 : 8500.00,
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    }] : []),

    // 3. DISTRIBUCION ELECTRICA DE RACK
    {
      subsystem: "Distribución de Potencia en Racks",
      partNumber: "EPDU-3PH-208V-C13C19",
      description: (state.electrical.upsRedundancy === "2N")
        ? `PDU de Rack Vertical 0U Monitoreada trifásica 208/120V con medición de corriente por fase, 24 tomas C13 + 6 tomas C19 (2 PDUs por gabinete para redundancia 2N)`
        : `PDU de Rack Vertical 0U Monitoreada trifásica 208/120V con medición por fase (2 PDUs por gabinete en bus sincronizado / Rack ATS)`,
      brand: "Schneider NetShelter / Vertiv Geist / CPI eConnect",
      qty: rackCount * 2,
      unit: "PZA",
      unitCostUSD: 720.00,
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    },

    // 4. CLIMATIZACION DE PRECISION INROW (N+1)
    {
      subsystem: "Climatización de Precisión (N+1)",
      partNumber: `ACRD-${unitKw}KW-DX`,
      description: `Unidad de Climatización InRow de Expansión Directa (DX) de ${unitKw}kW nominales con ventiladores EC de velocidad variable y unidad condensadora exterior para azotea`,
      brand: "Schneider InRow RD / Vertiv Liebert CRV",
      qty: coolingUnits,
      unit: "PZA",
      unitCostUSD: 14200.00,
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    },

    // 5. CANALIZACIONES AEREAS
    {
      subsystem: "Rutas Aéreas & Soportaría",
      partNumber: "CPI-ONTRAC-300-100",
      description: `Canastilla de malla electrosoldada superior de 300mm x 100mm para cableado de datos Cat6A / Fibra, con trapecios y bajantes tipo cascada`,
      brand: "CPI Chatsworth OnTrac",
      qty: 24,
      unit: "METROS",
      unitCostUSD: 45.00,
      marginPct: config.cablingMarginPct,
      category: "hardware"
    },
    {
      subsystem: "Rutas Aéreas & Soportaría",
      partNumber: "CPI-RUNWAY-300",
      description: `Escalerilla de acero tubular de 300mm (Runway) para alimentadores de fuerza 208V/220V Ruta A y Ruta B, aislada de datos`,
      brand: "CPI Cable Runway",
      qty: 24,
      unit: "METROS",
      unitCostUSD: 52.00,
      marginPct: config.cablingMarginPct,
      category: "hardware"
    },

    // 6. DETECCION Y SEGURIDAD
    {
      subsystem: "Seguridad & Monitoreo Ambiental",
      partNumber: "VESDA-E-VEP",
      description: `Sistema de detección temprana de humo por aspiración (VESDA) con tubería perforada sobre racks y pasillo frío, interfaz a panel central`,
      brand: "Xtralis / Honeywell",
      qty: 1,
      unit: "LOTE",
      unitCostUSD: 3600.00,
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    },
    {
      subsystem: "Seguridad & Monitoreo Ambiental",
      partNumber: "NBPD0165",
      description: `Sistema de monitoreo ambiental centralizado con sensores de temperatura/humedad en pasillo frío y detección de fuga de líquidos perimetral`,
      brand: "Schneider NetBotz / Vertiv RDU",
      qty: 1,
      unit: "LOTE",
      unitCostUSD: 2400.00,
      marginPct: config.hardwareMarginPct,
      category: "hardware"
    },

    // 7. SERVICIOS PROFESIONALES MTNET
    {
      subsystem: "Servicios Profesionales MTNet",
      partNumber: "MTN-ING-DIS",
      description: `Ingeniería de detalle, planos constructivos, memorias de cálculo definitivas y coordinación de obra`,
      brand: "MTNet Telecom",
      qty: 1,
      unit: "SRV",
      unitCostUSD: 4500.00,
      marginPct: config.servicesMarginPct,
      category: "services"
    },
    {
      subsystem: "Servicios Profesionales MTNet",
      partNumber: "MTN-INST-FIS",
      description: `Instalación física y anclaje antisísmico de gabinetes, sistema de contención, canalizaciones superiores y tendido eléctrico`,
      brand: "MTNet Telecom",
      qty: 1,
      unit: "SRV",
      unitCostUSD: 7800.00,
      marginPct: config.servicesMarginPct,
      category: "services"
    },
    {
      subsystem: "Servicios Profesionales MTNet",
      partNumber: "MTN-PUESTA-MARCHA",
      description: `Puesta en marcha, configuración de parámetros de UPS, prueba de comisionamiento térmico con banco de carga resistiva y entrega de memorias de prueba`,
      brand: "MTNet Telecom",
      qty: 1,
      unit: "SRV",
      unitCostUSD: 3900.00,
      marginPct: config.servicesMarginPct,
      category: "services"
    }
  ];

  // Process item calculations
  return items.map((item, idx) => {
    const marginMultiplier = 1 / (1 - (item.marginPct / 100));
    const unitPriceUSD = item.unitCostUSD * marginMultiplier;
    const totalPriceUSD = unitPriceUSD * item.qty;
    const totalCostUSD = item.unitCostUSD * item.qty;

    const unitPrice = config.currency === "MXN" ? unitPriceUSD * config.exchangeRate : unitPriceUSD;
    const totalPrice = config.currency === "MXN" ? totalPriceUSD * config.exchangeRate : totalPriceUSD;
    const totalCost = config.currency === "MXN" ? totalCostUSD * config.exchangeRate : totalCostUSD;

    return {
      index: idx + 1,
      ...item,
      unitPriceUSD,
      totalPriceUSD,
      totalCostUSD,
      unitPrice,
      totalPrice,
      totalCost,
      grossProfitUSD: totalPriceUSD - totalCostUSD,
      grossProfit: totalPrice - totalCost
    };
  });
}

export function calculateBOMTotals(bomItems, config = DEFAULT_COMMERCIAL_CONFIG) {
  const subtotalCostUSD = bomItems.reduce((acc, i) => acc + i.totalCostUSD, 0);
  const subtotalPriceUSD = bomItems.reduce((acc, i) => acc + i.totalPriceUSD, 0);
  const profitUSD = subtotalPriceUSD - subtotalCostUSD;
  const overallMarginPct = subtotalPriceUSD > 0 ? (profitUSD / subtotalPriceUSD) * 100 : 0;

  const isMXN = config.currency === "MXN";
  const rate = isMXN ? config.exchangeRate : 1.0;

  const subtotalPrice = subtotalPriceUSD * rate;
  const ivaAmount = subtotalPrice * (config.taxRatePct / 100);
  const totalPriceWithTax = subtotalPrice + ivaAmount;

  return {
    subtotalCostUSD,
    subtotalPriceUSD,
    profitUSD,
    overallMarginPct,
    subtotalPrice,
    ivaAmount,
    totalPriceWithTax,
    currency: config.currency,
    rate
  };
}

// Generate CSV string for Excel download
export function generateExcelCSV(state, bomItems, totals, config) {
  const symbol = config.currency;
  const rows = [
    ["MTNET TELECOM - PROPUESTA ECONOMICA DE INFRAESTRUCTURA FISICA"],
    [`Proyecto:`, state.project.name, `Cliente:`, state.project.client],
    [`Fecha:`, state.project.date, `Moneda:`, config.currency, `Tipo de Cambio:`, config.exchangeRate.toFixed(2)],
    [],
    [
      "Partida",
      "Subsistema",
      "No. Parte",
      "Descripción Técnica",
      "Fabricante",
      "Cantidad",
      "Unidad",
      `Costo Unit (${symbol})`,
      "Margen %",
      `Precio Unit (${symbol})`,
      `Importe Total (${symbol})`
    ]
  ];

  bomItems.forEach(item => {
    rows.push([
      item.index,
      `"${item.subsystem}"`,
      `"${item.partNumber}"`,
      `"${item.description.replace(/"/g, '""')}"`,
      `"${item.brand}"`,
      item.qty,
      item.unit,
      (item.unitCost * (config.currency === "MXN" ? config.exchangeRate : 1)).toFixed(2),
      item.marginPct.toFixed(1) + "%",
      item.unitPrice.toFixed(2),
      item.totalPrice.toFixed(2)
    ]);
  });

  rows.push([]);
  rows.push(["", "", "", "", "", "", "", "", "", "SUBTOTAL:", totals.subtotalPrice.toFixed(2)]);
  rows.push(["", "", "", "", "", "", "", "", "", `IVA (${config.taxRatePct}%):`, totals.ivaAmount.toFixed(2)]);
  rows.push(["", "", "", "", "", "", "", "", "", "TOTAL PROYECTO:", totals.totalPriceWithTax.toFixed(2)]);

  // Join as CSV with CRLF and UTF-8 BOM
  return "\uFEFF" + rows.map(r => r.join(",")).join("\r\n");
}

// Generate HTML-based .XLS spreadsheet compatible with Microsoft Excel
export function generateExcelXLS(state, bomItems, totals, config) {
  const isMXN = config.currency === "MXN";
  const curSymbol = isMXN ? "$ MXN" : "$ USD";

  return `
    <html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel" xmlns="http://www.w3.org/TR/REC-html40">
    <head>
      <meta charset="utf-8">
      <!--[if gte mso 9]>
      <xml>
        <x:ExcelWorkbook>
          <x:ExcelWorksheets>
            <x:ExcelWorksheet>
              <x:Name>Propuesta MTNet</x:Name>
              <x:WorksheetOptions>
                <x:DisplayGridlines/>
              </x:WorksheetOptions>
            </x:ExcelWorksheet>
          </x:ExcelWorksheets>
        </x:ExcelWorkbook>
      </xml>
      <![endif]-->
      <style>
        body { font-family: Calibri, Arial, sans-serif; }
        .header { background-color: #0f172a; color: #ffffff; font-weight: bold; font-size: 14pt; padding: 10px; }
        .meta-label { font-weight: bold; color: #475569; }
        .th { background-color: #00A3E0; color: #ffffff; font-weight: bold; text-align: center; border: 1px solid #cbd5e1; }
        .td { border: 1px solid #cbd5e1; padding: 5px; }
        .td-num { border: 1px solid #cbd5e1; padding: 5px; text-align: right; }
        .total-row { background-color: #f1f5f9; font-weight: bold; }
        .grand-total { background-color: #0f172a; color: #ffffff; font-weight: bold; font-size: 12pt; }
      </style>
    </head>
    <body>
      <table>
        <tr>
          <td colspan="10" class="header">MTNET - PROPUESTA ECONÓMICA DE INFRAESTRUCTURA DE CENTRO DE DATOS</td>
        </tr>
        <tr>
          <td class="meta-label">Cliente:</td><td>${state.project.client}</td>
          <td class="meta-label">Proyecto:</td><td colspan="2">${state.project.name}</td>
          <td class="meta-label">Fecha:</td><td>${state.project.date}</td>
          <td class="meta-label">Moneda:</td><td>${config.currency} (TC: $${config.exchangeRate.toFixed(2)})</td>
        </tr>
        <tr></tr>
        <tr>
          <th class="th">Part.</th>
          <th class="th">Subsistema</th>
          <th class="th">No. Parte</th>
          <th class="th">Descripción Técnica</th>
          <th class="th">Fabricante</th>
          <th class="th">Cant.</th>
          <th class="th">Unidad</th>
          <th class="th">Margen %</th>
          <th class="th">Precio Unitario (${curSymbol})</th>
          <th class="th">Importe Total (${curSymbol})</th>
        </tr>
        ${bomItems.map(item => `
          <tr>
            <td class="td" style="text-align: center;">${item.index}</td>
            <td class="td">${item.subsystem}</td>
            <td class="td">${item.partNumber}</td>
            <td class="td">${item.description}</td>
            <td class="td">${item.brand}</td>
            <td class="td" style="text-align: center;">${item.qty}</td>
            <td class="td" style="text-align: center;">${item.unit}</td>
            <td class="td-num">${item.marginPct.toFixed(1)}%</td>
            <td class="td-num">${item.unitPrice.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
            <td class="td-num">${item.totalPrice.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
          </tr>
        `).join('')}
        <tr>
          <td colspan="8"></td>
          <td class="total-row td">SUBTOTAL:</td>
          <td class="total-row td-num">${totals.subtotalPrice.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
        </tr>
        <tr>
          <td colspan="8"></td>
          <td class="total-row td">I.V.A. (${config.taxRatePct}%):</td>
          <td class="total-row td-num">${totals.ivaAmount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
        </tr>
        <tr>
          <td colspan="8"></td>
          <td class="grand-total td">TOTAL GENERAL:</td>
          <td class="grand-total td-num">${totals.totalPriceWithTax.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
        </tr>
      </table>
    </body>
    </html>
  `;
}
