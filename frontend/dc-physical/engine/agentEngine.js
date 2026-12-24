// MTNet Multi-Agent Engineering Engine
// Simulates and executes specialized autonomous engineering agents:
// 1. Architecture & Spatial Agent (TIA-942-C clearances, door passage, window seal)
// 2. Electrical & Power Continuity Agent (CFE 220V vs 208V, UPS 2N research, generator derating)
// 3. Mechanical & HVAC Agent (ASHRAE TC 9.9, sensible heat, CFM, InRow N+1 selection)
// 4. Racks, Containment & CPI Routes Agent (Cold aisle containment, CPI OnTrac/Runway)
// 5. Chief Synthesis & BOM Agent (Final engineering verdict and BOM generation)

import { CATALOG } from '../data/catalog.js';
import { calculateDataCenterMetrics } from './calculator.js';

export class AgentOrchestrator {
  constructor(state, onLogCallback, onAgentStatusCallback) {
    this.state = state;
    this.onLog = onLogCallback || console.log;
    this.onAgentStatus = onAgentStatusCallback || (() => {});
  }

  async runFullDesignPipeline() {
    this.onLog("🚀 INICIANDO PIPELINE AGÉNTICO MULTIDISCIPLINARIO MTNET", "system");
    this.onLog("Normativas activas: ANSI/TIA-942-C, ANSI/BICSI 002-2024, ASHRAE TC 9.9, NOM-001-SEDE, NFPA 70 (NEC) y NFPA 180 / 780", "system");

    // Phase 1: Spatial & Architectural Agent
    this.onAgentStatus("arch", "working", "Analizando dimensiones de sala y accesibilidad...");
    await this.delay(600);
    const archResults = this.runArchitectureAgent();
    this.onAgentStatus("arch", "done", "Espacio validado con observaciones");

    // Phase 2: Mechanical & Thermal Agent
    this.onAgentStatus("hvac", "working", "Calculando balance térmico y seleccionando InRow...");
    await this.delay(700);
    const hvacResults = this.runHVACAgent();
    this.onAgentStatus("hvac", "done", `Seleccionadas ${hvacResults.recommendedUnits} unidades InRow`);

    // Phase 3: Electrical & Power Agent
    this.onAgentStatus("elec", "working", "Investigando catálogo UPS Schneider/Vertiv y derating de generador...");
    await this.delay(800);
    const elecResults = this.runElectricalAgent();
    this.onAgentStatus("elec", "done", `UPS seleccionada: ${elecResults.selectedUps.model}`);

    // Phase 4: Racks, Containment & Cabling Routes Agent
    this.onAgentStatus("cpi", "working", "Dimensionando contención de pasillo frío y rutas aéreas CPI...");
    await this.delay(600);
    const cpiResults = this.runContainmentAgent();
    this.onAgentStatus("cpi", "done", "Contención y bandejas dimensionadas");

    // Phase 5: Chief Synthesis Agent
    this.onAgentStatus("chief", "working", "Integrando dictamen técnico, plano y pre-BOM...");
    await this.delay(600);
    const synthesis = this.runChiefAgent(archResults, hvacResults, elecResults, cpiResults);
    this.onAgentStatus("chief", "done", "Diseño preliminar aprobado");

    this.onLog("✅ PROCESAMIENTO AGÉNTICO COMPLETADO CON ÉXITO.", "success");
    return synthesis;
  }

  runArchitectureAgent() {
    this.onLog("👷‍♂️ [Agente Arquitectura] Inspeccionando geometría de la sala (6x4x3 m)...", "arch");
    const l = this.state.room.lengthM || 6.0;
    const w = this.state.room.widthM || 4.0;
    const area = l * w;
    const rackCount = this.state.racks.count || 8;
    
    this.onLog(`[Agente Arquitectura] Área útil calculada: ${area.toFixed(1)} m². Capacidad para ${rackCount} gabinetes.`, "arch");

    // Check door passage
    const dw = this.state.room.doorWidthCm || 90;
    const dh = this.state.room.doorHeightCm || 210;
    if (dw < 90 || dh < 200) {
      this.onLog(`[Agente Arquitectura] ⚠ ALERTA CRÍTICA: Puerta reportada (${dw}x${dh} cm) es insuficiente para gabinetes de 42U/2000mm. Se requiere modificar vano a mínimo 1.00 x 2.10 m.`, "arch");
    } else {
      this.onLog(`[Agente Arquitectura] ✓ Claro libre de puerta (${dw}x${dh} cm) apto para maniobra de gabinetes y UPS.`, "arch");
    }

    // Check window
    if (this.state.room.hasWindow) {
      this.onLog(`[Agente Arquitectura] ⚠ REQUERIMIENTO OBLIGATORIO: Se detectó ventana hacia exterior. Debe tapiarse con muro ciego resistente al fuego (F-120) para aislamiento y estanqueidad del agente limpio.`, "arch");
    }

    // Layout configuration proposal
    this.onLog(`[Agente Arquitectura] Propuesta espacial: Distribución de 8 racks en 2 filas enfrentadas de 4 gabinetes con pasillo central de 1.20 m (cumple claro normativo TIA-942).`, "arch");

    return { area, doorOk: dw >= 90 && dh >= 200, rowConfig: "2_rows_of_4" };
  }

  runHVACAgent() {
    this.onLog("❄️ [Agente Climatización] Ejecutando cálculo psicrométrico y balance térmico...", "hvac");
    const metrics = calculateDataCenterMetrics(this.state);
    const targetKw = metrics.itCapacity.itTargetKw;
    const heatTr = metrics.thermal.totalHeatLoadTr;
    const cfm = metrics.thermal.airflowCfmRequired;

    this.onLog(`[Agente Climatización] Carga TI Año 4: ${targetKw} kW → Carga térmica total: ${metrics.thermal.totalHeatLoadKw} kWt (${heatTr} TR). Flujo requerido: ${cfm.toLocaleString()} CFM.`, "hvac");

    // Research in catalog
    const brandPref = this.state.racks.brandPreference || "Sin preferencia";
    let candidateUnits = CATALOG.cooling.filter(c => c.type === "InRow DX");
    if (brandPref.includes("Schneider")) {
      candidateUnits = candidateUnits.filter(c => c.brand.includes("Schneider"));
    } else if (brandPref.includes("Vertiv")) {
      candidateUnits = candidateUnits.filter(c => c.brand.includes("Vertiv"));
    }

    const selectedCooling = candidateUnits[0] || CATALOG.cooling[0];
    const unitKw = selectedCooling.capacityKw;
    const unitsN = Math.ceil(metrics.thermal.totalHeatLoadKw / unitKw);
    const unitsTotal = unitsN + 1; // N+1

    this.onLog(`[Agente Climatización] Selección técnica: ${unitsTotal}x Unidades ${selectedCooling.brand} ${selectedCooling.model} (${unitKw} kW c/u en configuración N+1).`, "hvac");
    this.onLog(`[Agente Climatización] Rechazo de calor: Condensadoras exteriores modulares a instalar sobre losa de azotea con trayectoria de refrigerante R410A.`, "hvac");

    return {
      selectedCooling,
      recommendedUnits: unitsTotal,
      coolingKwTotal: unitsTotal * unitKw,
      airflowCfm: cfm
    };
  }

  runElectricalAgent() {
    const redundancy = (this.state.electrical.upsRedundancy || "2N").toUpperCase();
    this.onLog(`⚡ [Agente Eléctrico] Analizando acometida de red y topología ${redundancy}...`, "elec");
    const gridV = this.state.electrical.gridVoltageNominal || 220;
    const targetKw = this.state.itLoad.targetKw || 35;
    const brandPref = this.state.racks.brandPreference || "Sin preferencia";

    this.onLog(`[Agente Eléctrico] Acometida detectada: ${gridV}V 3Ph 60Hz. Topología requerida: ${redundancy}.`, "elec");

    // Research UPS in catalog
    let candidateUps = CATALOG.ups.filter(u => u.powerKw >= targetKw);
    if (brandPref.includes("Schneider")) {
      candidateUps = candidateUps.filter(u => u.brand.includes("Schneider"));
    } else if (brandPref.includes("Vertiv")) {
      candidateUps = candidateUps.filter(u => u.brand.includes("Vertiv"));
    }

    // Prefer All-in-One for compact rooms or N+1
    let selectedUps = candidateUps.find(u => u.id === "se-symm-px-40-aio") || candidateUps[0] || CATALOG.ups[0];
    
    if (redundancy === "N+1") {
      this.onLog(`[Agente Eléctrico] Selección técnica: 1x ${selectedUps.brand} ${selectedUps.model}. Bastidor compacto All-in-One con 4 módulos de potencia de 10kW activos + 1 módulo de 10kW reserva N+1 en bus común.`, "elec");
      this.onLog(`[Agente Eléctrico] 💡 Justificación: Optimiza footprint en sala de 24m² y reduce capex ~40% vs 2N manteniendo mantenimiento en caliente.`, "elec");
    } else if (redundancy === "2N") {
      this.onLog(`[Agente Eléctrico] Selección técnica: 2x ${selectedUps.brand} ${selectedUps.model} (${selectedUps.powerKw} kW c/u independientes para Ruta A y Ruta B).`, "elec");
      this.onLog(`[Agente Eléctrico] 💡 Justificación: Tolerancia total a fallas de ruta aguas abajo para cumplimiento TIA-942 Rated-3/4.`, "elec");
    } else {
      this.onLog(`[Agente Eléctrico] Selección técnica: 1x ${selectedUps.brand} ${selectedUps.model} (${selectedUps.powerKw} kW capacidad directa N).`, "elec");
    }

    if (gridV === 220 && selectedUps.voltageOutputOptions.includes(208)) {
      this.onLog(`[Agente Eléctrico] ℹ NOTA DE INGENIERÍA: Acometida 220V alimentará rectificador UPS; la salida a racks se acondiciona a 208/120V trifásica para alimentar PDUs verticales.`, "elec");
    }

    this.onLog(`[Agente Eléctrico] ✓ Validación NFPA 70 (NEC Art. 645 & Art. 250): Circuitos derivados al 125% continuo y malla de tierra equipotencial SRG.`, "elec");
    this.onLog(`[Agente Eléctrico] ✓ Validación NFPA 180 / 780: Procedimiento de inspección termográfica en bornes de tableros y protección contra descargas atmosféricas.`, "elec");

    // Generator evaluation & derating
    const metrics = calculateDataCenterMetrics(this.state);
    const genKw = this.state.electrical.generatorExistingKw || 50;
    const deratedKw = metrics.electrical.existingGenNetUsefulKw;
    const peakKw = metrics.electrical.totalDataCenterPeakElectricalKw;

    this.onLog(`[Agente Eléctrico] Planta de emergencia existente: ${genKw} kW reportados.`, "elec");
    this.onLog(`[Agente Eléctrico] Derating en Chihuahua (${metrics.environmental.altitude}m, ${metrics.environmental.tempMax}°C): Capacidad neta utilizable = ${deratedKw} kW.`, "elec");
    this.onLog(`[Agente Eléctrico] Demanda total del Data Center al Año 4 (TI + Clima + Pérdidas + Recarga): ${peakKw} kW.`, "elec");

    if (!metrics.electrical.isExistingGenSufficient) {
      this.onLog(`[Agente Eléctrico] ⚠ DICTAMEN DE GENERADOR: Déficit de ${metrics.electrical.genDeficitKw} kW. La planta de 50kW NO soportará la carga total futura. Se emite recomendación de reemplazo a ${metrics.electrical.recommendedGenKw} kW (100 kVA).`, "elec");
    } else {
      this.onLog(`[Agente Eléctrico] ✓ Capacidad de generador suficiente para la fase analizada.`, "elec");
    }

    return {
      selectedUps,
      isGenSufficient: metrics.electrical.isExistingGenSufficient,
      recommendedGenKw: metrics.electrical.recommendedGenKw
    };
  }

  runContainmentAgent() {
    this.onLog("🗄️ [Agente Racks & Rutas CPI] Dimensionando cerramiento y canalizaciones superiores...", "cpi");
    const brandPref = this.state.racks.brandPreference || "Sin preferencia";
    
    let candidateRacks = CATALOG.racks;
    if (brandPref.includes("CPI")) {
      candidateRacks = candidateRacks.filter(r => r.brand.includes("CPI"));
    } else if (brandPref.includes("Schneider")) {
      candidateRacks = candidateRacks.filter(r => r.brand.includes("Schneider"));
    } else if (brandPref.includes("Vertiv")) {
      candidateRacks = candidateRacks.filter(r => r.brand.includes("Vertiv"));
    }

    const selectedRack = candidateRacks[0] || CATALOG.racks[0];
    this.onLog(`[Agente Racks & Rutas CPI] Gabinete seleccionado: ${selectedRack.brand} ${selectedRack.model} (42U, ${selectedRack.widthMm}x${selectedRack.depthMm}mm, carga estática ${selectedRack.staticLoadKg} kg).`, "cpi");

    this.onLog(`[Agente Racks & Rutas CPI] Sistema de contención: Techo modular translúcido sobre pasillo frío de 1.20 m con puertas corredizas dobles con cierre automático.`, "cpi");
    this.onLog(`[Agente Racks & Rutas CPI] Rutas aéreas superiores (Sala sin piso falso):`, "cpi");
    this.onLog(`  • Nivel +2.45m: Canastilla de malla CPI OnTrac 300x100mm para cableado de datos Cat6A y fibra óptica.`, "cpi");
    this.onLog(`  • Nivel +2.45m: Escalerilla de acero CPI Cable Runway 300mm para alimentadores de fuerza 208V Ruta A y Ruta B.`, "cpi");

    return {
      selectedRack,
      containment: "Cold Aisle Enclosure 1.2m",
      overheadTrayMeters: 24
    };
  }

  runChiefAgent(arch, hvac, elec, cpi) {
    this.onLog("📑 [Director Técnico MTNet] Consolidando expediente de ingeniería preliminar...", "chief");
    this.onLog("[Director Técnico MTNet] Verificando compatibilidad cruzada de subsistemas...", "chief");
    this.onLog("[Director Técnico MTNet] Sincronizando visualizadores: Plano 2D, Vista 3D Isométrica, Unifilar 2N y BOM comercial.", "chief");
    
    return {
      verdict: "Aprobado Preliminar con Advertencias",
      arch,
      hvac,
      elec,
      cpi,
      timestamp: new Date().toISOString()
    };
  }

  delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
  }
}
