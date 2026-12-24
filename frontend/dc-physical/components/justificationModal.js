// Technical Justification Engine for MTNet System Proposal
// Generates detailed engineering rationale connecting site conditions, standards, and equipment selection

import { STANDARDS_KB } from '../data/standardsKB.js';

export function getSystemJustificationData(state, metrics) {
  const redundancy = (state.electrical.upsRedundancy || "2N").toUpperCase();
  const targetKw = metrics.itCapacity.itTargetKw || 35;
  const rackCount = metrics.itCapacity.rackCount || 8;
  const area = (state.room.lengthM || 6) * (state.room.widthM || 4);

  return {
    overview: `Justificación de Ingeniería para Centro de Datos MTNet (${targetKw} kW TI | ${rackCount} Racks | ${redundancy})`,
    sections: [
      {
        id: "ups",
        title: "⚡ 1. Justificación de Potencia y UPS (" + redundancy + ")",
        selectedModel: state.electrical.brandPreference === "Vertiv" 
          ? "Vertiv Liebert APM 45kW Modular" 
          : "Schneider Electric Symmetra PX 40kW All-in-One",
        rationale: [
          `• Criterio de Potencia: La carga crítica de TI proyectada al año horizonte es de ${targetKw} kW. Con un margen de seguridad del 15% para picos transitorios (${(targetKw * 1.15).toFixed(1)} kW), una capacidad de 40 kW / 40 kVA a FP 1.0 cubre perfectamente el 100% de la demanda en plena carga.`,
          `• Topología Seleccionada (${redundancy}): ${
            redundancy === "2N" 
              ? "Se proponen dos UPS independientes (Ruta A y Ruta B) garantizando tolerancia a fallas en distribución crítica (Rated-3/Rated-4 TIA-942-C). Cada camino puede sostener por sí solo la totalidad de la sala."
              : (redundancy === "N+1" 
                  ? "Se propone un sistema modular N+1 en un solo bastidor compacto All-in-One (4x 10kW activos + 1x 10kW reserva modular). Permite mantenimiento en caliente de módulos sin cortar la carga, optimizando el costo de inversión inicial en ~40% respecto a un 2N completo."
                  : "Se propone capacidad N directa para optimizar el gasto de capital inicial, asumiendo ventana de mantenimiento programada para bypass.")
          }`,
          `• Huella Física en Sala de ${area.toFixed(1)} m²: Se seleccionó el bastidor compacto All-in-One (ancho 600 mm) en lugar del bastidor sobredimensionado de 100 kW. Esto ahorra valioso espacio de pasillo de servicio exigido por TIA-942-C (${STANDARDS_KB.standards.tia942c.spatialRules.aisleWidthColdMinMm / 1000} m mínimo).`,
          `• Interfaz de Tensión (CFE 220V vs Racks 208/120V): La entrada del rectificador opera con 220V trifásicos estándar de CFE en México, mientras que la salida se acondiciona a 208/120V trifásicos para alimentar las PDUs verticales de rack con tomas C13/C19 balanceadas.`,
          `• Cumplimiento NFPA 70 (NEC Art. 645 & Art. 250): Dimensionamiento al 125% para cargas continuas de servidores y UPS, coordinación selectiva de protecciones termomagnéticas y red de tierra equipotencial de referencia (SRG) para inmunidad ante ruido electromagnético.`
        ]
      },
      {
        id: "cooling",
        title: "❄️ 2. Justificación de Climatización InRow DX (N+1) & Contención",
        selectedModel: "Unidades InRow Expansión Directa DX (" + (state.cooling.unitCapacityKw || 20) + " kW c/u)",
        rationale: [
          `• Sala Sin Piso Falso (Slab): Al no contar con pleno bajo piso, las unidades perimetrales tradicionales pierden eficiencia y generan turbulencias térmicas. La tecnología InRow inyecta aire frío horizontalmente directo al pasillo confinado a escasos centímetros de los servidores.`,
          `• Cumplimiento ASHRAE TC 9.9 Clase A1: Con pasillo frío confinado se logra un diferencial térmico ΔT de ${STANDARDS_KB.standards.ashraeTC99.airflowGuidelines.deltaTFahrenheitContainedColdAisle}°F (~12.2°C), reduciendo el caudal de aire a ${metrics.thermal.airflowCfmRequired.toLocaleString()} CFM y evitando puntos calientes en los racks superiores.`,
          `• Redundancia N+1: La carga térmica total calculada es de ${metrics.thermal.totalHeatLoadKw} kWt (${metrics.thermal.totalHeatLoadTr} TR). Con ${metrics.thermal.unitsRequiredN} unidades de ${state.cooling.unitCapacityKw || 20} kW se cubre el 100% de la carga; la unidad adicional garantiza operación continua ante mantenimiento o falla de compresor/ventilador EC.`,
          `• Rechazo de Calor a Azotea: Condensadoras exteriores modulares con refrigerante ecológico R410A dimensionadas para la temperatura extrema de verano de Chihuahua (${metrics.environmental.tempMax}°C).`
        ]
      },
      {
        id: "generator",
        title: "⚡ 3. Diagnóstico Técnico de Planta de Emergencia Existente",
        selectedModel: `Planta Diésel Existente: ${metrics.electrical.existingGenRatingKw} kW vs. Demanda Total: ${metrics.electrical.totalDataCenterPeakElectricalKw} kW`,
        rationale: [
          `• Demanda Pico Total del Sitio: La carga al año horizonte no es solo los ${targetKw} kW de TI, sino que suma pérdidas de UPS (${metrics.electrical.upsLossesKw} kW), climatización eléctrica (${metrics.electrical.hvacElectricalPowerKw} kW), recarga de baterías (${metrics.electrical.batteryRechargeAllowanceKw} kW) e iluminación/auxiliares (${metrics.electrical.lightingAndAuxKw} kW), totalizando ${metrics.electrical.totalDataCenterPeakElectricalKw} kW (${metrics.electrical.totalDataCenterPeakKva} kVA).`,
          `• Derating por Altitud y Clima de Chihuahua: A ${metrics.environmental.altitude} msnm y ${metrics.environmental.tempMax}°C, el generador sufre una degradación de potencia de -${((1 - metrics.environmental.totalGenDerateFactor) * 100).toFixed(1)}%, entregando únicamente ${metrics.electrical.existingGenNetUsefulKw} kW útiles.`,
          `• Dictamen Técnico: ${
            metrics.electrical.isExistingGenSufficient 
              ? "La planta existente cubre la demanda calculada."
              : `DÉFICIT CRÍTICO de ${metrics.electrical.genDeficitKw} kW. La planta de 50 kW operará en sobrecarga al alcanzar los ${targetKw} kW de TI. Se justifica técnicamente incorporar en la propuesta la partida opcional de un nuevo generador de ${metrics.electrical.recommendedGenKw} kW (100 kVA).`
          }`
        ]
      },
      {
        id: "cabling",
        title: "🗄️ 4. Justificación de Gabinetes, Contención y Rutas CPI",
        selectedModel: "CPI Chatsworth (ZetaFrame 42U / Canastilla OnTrac / Escalerilla Runway)",
        rationale: [
          `• Segregación Física Aérea (TIA-942-C & BICSI 002): Al no haber piso falso, los alimentadores eléctricos de fuerza 208V corren por escalerilla de acero tubular negra (CPI Runway 300mm), mientras que el cableado estructurado Cat6A y fibra óptica corre por canastilla de malla de alambre cincado (CPI OnTrac 300x100mm), manteniendo una separación vertical mínima de ${STANDARDS_KB.standards.tia942c.spatialRules.cableSeparationPowerDataMm} mm para evitar interferencias electromagnéticas (EMI).`,
          `• Contención de Pasillo Frío: Techo modular translúcido de policarbonato auto-extinguible con puertas corredizas en ambos extremos. El confinamiento previene la recirculación de aire caliente, aumentando la eficiencia del chiller/InRow en más de un 25%.`,
          `• Cumplimiento NFPA 180 / NFPA 780 & NFPA 75: Protocolo de inspección termográfica infrarroja preventiva en tableros y PDUs para detección temprana de sobrecalentamiento, sistema integral de apantallamiento contra descargas atmosféricas (rayos) y sellado intumescente cortafuego en pasos de muros y losas.`
        ]
      }
    ]
  };
}

export function openJustificationModal(state, metrics) {
  let modal = document.getElementById('justificationModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'justificationModal';
    modal.className = 'agent-modal-backdrop';
    document.body.appendChild(modal);
  }

  const data = getSystemJustificationData(state, metrics);

  modal.innerHTML = `
    <div class="agent-modal-window" style="max-width: 880px;">
      <div class="agent-modal-header" style="background: #002D62; border-bottom: 2px solid #00A3E0;">
        <div style="display: flex; align-items: center; gap: 0.75rem;">
          <div style="font-size: 1.5rem;">💡</div>
          <div>
            <h3 style="margin: 0; color: #ffffff; font-size: 1.15rem; font-weight: bold;">
              MEMORIA DE JUSTIFICACIÓN TÉCNICA DEL SISTEMA PROPUESTO
            </h3>
            <p style="margin: 0; font-size: 0.75rem; color: #94a3b8;">
              ${data.overview} | Basado en ANSI/TIA-942-C & ASHRAE TC 9.9
            </p>
          </div>
        </div>
        <button id="btnCloseJustificationModal" class="btn btn-outline btn-sm" style="border-color: #64748b; color: #cbd5e1;">✕ Cerrar</button>
      </div>

      <div style="padding: 1.5rem; overflow-y: auto; max-height: 70vh; display: flex; flex-direction: column; gap: 1.25rem; background: #0b1120;">
        ${data.sections.map(sec => `
          <div style="background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 1.2rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.6rem; border-bottom: 1px solid #334155; padding-bottom: 0.5rem;">
              <h4 style="margin: 0; color: #38bdf8; font-size: 1rem; font-weight: 700;">${sec.title}</h4>
              <span class="brand-badge" style="background: #0284c7; color: #ffffff; font-size: 0.75rem;">${sec.selectedModel}</span>
            </div>
            <div style="display: flex; flex-direction: column; gap: 0.45rem; font-size: 0.85rem; color: #cbd5e1; line-height: 1.5;">
              ${sec.rationale.map(r => `<div>${r}</div>`).join('')}
            </div>
          </div>
        `).join('')}
      </div>

      <div style="padding: 1rem 1.5rem; background: #1e293b; border-top: 1px solid #334155; display: flex; justify-content: flex-end;">
        <button id="btnCloseJustificationBottom" class="btn btn-primary btn-sm" style="background: #00A3E0; border: none; font-weight: bold;">
          ✓ Entendido y Validado
        </button>
      </div>
    </div>
  `;

  modal.style.display = 'flex';

  const closeModal = () => { modal.style.display = 'none'; };
  document.getElementById('btnCloseJustificationModal')?.addEventListener('click', closeModal);
  document.getElementById('btnCloseJustificationBottom')?.addEventListener('click', closeModal);
}
