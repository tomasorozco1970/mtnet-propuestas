// Engineering Calculation Engine for Data Center Physical Infrastructure
// Implements TIA-942-C, BICSI 002-2024, ASHRAE TC 9.9, and manufacturer derating guidelines

export function calculateDataCenterMetrics(params) {
  const {
    location,
    room,
    itLoad,
    electrical,
    cooling,
    racks
  } = params;

  // 1. Environmental & Site Derating
  const altitude = location.altitude || 0; // meters
  const tempMax = location.tempSummerMax || 35; // °C

  // Generator altitude derating: ~1.15% per 100m above 1000m
  const altDeratePct = altitude > 1000 ? ((altitude - 1000) / 100) * 1.15 : 0;
  // Generator temp derating: ~1.0% per 5°C above 40°C
  const tempDeratePct = tempMax > 40 ? ((tempMax - 40) / 5) * 1.0 : 0;
  const totalGenDerateFactor = Math.max(0.60, 1 - (altDeratePct + tempDeratePct) / 100);

  // 2. Room & Geometry
  const roomAreaM2 = (room.lengthM || 6.0) * (room.widthM || 4.0);
  const roomVolumeM3 = roomAreaM2 * (room.heightM || 3.0);
  
  // Door clearance check
  const doorWidthM = (room.doorWidthCm || 90) / 100;
  const doorHeightM = (room.doorHeightCm || 210) / 100;
  const rackWidthM = (racks.widthMm || 600) / 1000;
  const rackHeightM = (racks.heightMm || 2000) / 1000;
  const doorPassClearanceOk = doorWidthM >= (rackWidthM + 0.15) && doorHeightM >= (rackHeightM + 0.10);

  // 3. IT Load & Growth Horizon
  const itInitialKw = itLoad.initialKw || 5;
  const itTargetKw = itLoad.targetKw || 35;
  const growthYears = itLoad.growthYears || 4;
  const rackCount = racks.count || 8;
  const kwPerRackAvgFuture = rackCount > 0 ? itTargetKw / rackCount : 0;

  // Growth curve (linear if not custom specified)
  const growthCurve = [];
  for (let year = 1; year <= growthYears; year++) {
    const kw = itInitialKw + ((itTargetKw - itInitialKw) / (growthYears - 1 || 1)) * (year - 1);
    growthCurve.push({
      year,
      itKw: parseFloat(kw.toFixed(2)),
      btuHour: Math.round(kw * 3412.14)
    });
  }

  // 4. Heat Dissipation & Cooling Requirements (Future Target Stage)
  const btuPerKw = 3412.142;
  const itBtuHr = itTargetKw * btuPerKw;

  // UPS efficiency losses (at typical 95% efficiency)
  const upsEfficiency = electrical.upsEfficiency || 0.95;
  const upsLossesKw = itTargetKw * ((1 - upsEfficiency) / upsEfficiency);
  const upsBtuHr = upsLossesKw * btuPerKw;

  // Distribution, lighting, and auxiliary heat
  const lightingAndAuxKw = (roomAreaM2 * 0.015) + 0.5; // 15 W/m2 lighting + 500W aux
  const lightingBtuHr = lightingAndAuxKw * btuPerKw;

  // Total Sensible Heat
  const totalSensibleKw = itTargetKw + upsLossesKw + lightingAndAuxKw;
  const totalSensibleBtuHr = totalSensibleKw * btuPerKw;

  // Latent heat allowance (5% in contained aisle data centers)
  const totalHeatLoadKw = totalSensibleKw * 1.05;
  const totalHeatLoadBtuHr = totalHeatLoadKw * btuPerKw;
  const totalHeatLoadTr = totalHeatLoadBtuHr / 12000; // 1 TR = 12,000 BTU/h

  // Airflow CFM required: CFM = Sensible BTU/hr / (1.08 * DeltaT_Fahrenheit)
  // Cold aisle containment typically maintains 22°F DeltaT (approx 12.2°C)
  const deltaTFahrenheit = cooling.aisleContainment === "cold" ? 22 : 18;
  const airflowCfmRequired = Math.round(totalSensibleBtuHr / (1.08 * deltaTFahrenheit));

  // HVAC N+1 Sizing
  const coolingUnitKwNominal = cooling.unitCapacityKw || 20; // e.g. 20kW per InRow unit
  const unitsRequiredN = Math.ceil(totalHeatLoadKw / coolingUnitKwNominal);
  const unitsTotalNPlus1 = unitsRequiredN + 1; // N+1 redundancy
  const totalInstalledCoolingKw = unitsTotalNPlus1 * coolingUnitKwNominal;
  const totalInstalledCoolingTr = (totalInstalledCoolingKw * btuPerKw) / 12000;

  // 5. Electrical Power Balance & UPS Sizing
  // 2N Architecture requires Path A and Path B, each capable of 100% of target load
  const upsPowerFactor = electrical.upsPowerFactor || 1.0;
  const minUpsKwRequiredPerPath = itTargetKw * 1.15; // 15% safety/future surge margin
  const minUpsKvaRequiredPerPath = minUpsKwRequiredPerPath / upsPowerFactor;

  // 6. HVAC Electrical Power Consumption (for Generator sizing)
  // Typical DX InRow / CRV has a seasonal COP (Coefficient of Performance) of ~2.8 to 3.2
  const hvacCop = 3.0;
  const hvacElectricalPowerKw = totalHeatLoadKw / hvacCop;

  // UPS battery recharge allowance during generator operation (approx 15% of UPS rating)
  const batteryRechargeAllowanceKw = itTargetKw * 0.15;

  // 7. Generator Sizing & Existing Generator Verification
  const totalDataCenterPeakElectricalKw = 
    itTargetKw + 
    upsLossesKw + 
    hvacElectricalPowerKw + 
    lightingAndAuxKw + 
    batteryRechargeAllowanceKw;

  const totalDataCenterPeakKva = totalDataCenterPeakElectricalKw / 0.8; // Gen typical 0.8 PF

  // Generator evaluation
  const existingGenRatingKw = electrical.generatorExistingKw || 0;
  const hasExistingGen = electrical.hasExistingGenerator && existingGenRatingKw > 0;
  const existingGenNetUsefulKw = existingGenRatingKw * totalGenDerateFactor;

  const isExistingGenSufficient = hasExistingGen && (existingGenNetUsefulKw >= totalDataCenterPeakElectricalKw);
  const genDeficitKw = Math.max(0, totalDataCenterPeakElectricalKw - existingGenNetUsefulKw);

  // Recommended new/replacement Generator size (standard commercial step: 60, 80, 100, 125, 150 kW)
  const standardGenSizesKw = [40, 50, 60, 80, 100, 125, 150, 200, 250];
  const requiredGenGrossKw = totalDataCenterPeakElectricalKw / totalGenDerateFactor * 1.25; // 25% sizing step margin
  const recommendedGenKw = standardGenSizesKw.find(sz => sz >= requiredGenGrossKw) || Math.ceil(requiredGenGrossKw / 50) * 50;

  // 8. Voltage & Compatibility Analysis
  const gridVoltage = electrical.gridVoltageNominal || 220;
  const rackPduVoltage = electrical.rackPduVoltage || 208;
  const voltageMismatch = Math.abs(gridVoltage - rackPduVoltage) > 5;

  // 9. Warnings & Alerts List
  const alerts = [];

  if (hasExistingGen && !isExistingGenSufficient) {
    alerts.push({
      type: "danger",
      title: "Generador Existente Insuficiente para Carga Futura",
      description: `El generador actual reportado de ${existingGenRatingKw} kW, tras el derating por altitud (${altitude} m) y temperatura (${tempMax}°C), entrega solo ~${existingGenNetUsefulKw.toFixed(1)} kW útiles, frente a una demanda pico total requerida de ${totalDataCenterPeakElectricalKw.toFixed(1)} kW (TI + Enfriamiento + Pérdidas + Recarga). Faltan ${genDeficitKw.toFixed(1)} kW.`
    });
  }

  if (voltageMismatch) {
    alerts.push({
      type: "warning",
      title: `Discrepancia de Tensión: Entrada ${gridVoltage}V vs. PDU ${rackPduVoltage}V`,
      description: `La acometida general es ${gridVoltage}V 3Ph, mientras que las PDU de rack están seleccionadas a ${rackPduVoltage}V 3Ph. Se requiere validar si el UPS incluye transformador interno, si opera con amplio rango de entrada o si se requiere un autotransformador de aislamiento.`
    });
  }

  if (!doorPassClearanceOk) {
    alerts.push({
      type: "warning",
      title: "Claro de Puerta de Acceso Crítico",
      description: `Las dimensiones registradas de la puerta (${room.doorWidthCm || 90} × ${room.doorHeightCm || 210} cm) son justas o insuficientes para el paso seguro de gabinetes de 42U/48U y módulos UPS empaquetados. Se recomienda claro mínimo de 100 × 215 cm libre.`
    });
  }

  if (!room.hasRaisedFloor) {
    alerts.push({
      type: "info",
      title: "Sala Sin Piso Falso (Slab)",
      description: "El diseño requiere distribución eléctrica y de telecomunicaciones 100% por charola aérea superior (malla y escalerilla), garantizando separación física de 30 cm entre fuerza y datos según TIA-942-C."
    });
  }

  return {
    environmental: {
      altitude,
      tempMax,
      altDeratePct: parseFloat(altDeratePct.toFixed(1)),
      tempDeratePct: parseFloat(tempDeratePct.toFixed(1)),
      totalGenDerateFactor: parseFloat(totalGenDerateFactor.toFixed(3))
    },
    room: {
      roomAreaM2: parseFloat(roomAreaM2.toFixed(1)),
      roomVolumeM3: parseFloat(roomVolumeM3.toFixed(1)),
      doorPassClearanceOk
    },
    itCapacity: {
      itInitialKw,
      itTargetKw,
      growthYears,
      rackCount,
      kwPerRackAvgFuture: parseFloat(kwPerRackAvgFuture.toFixed(2)),
      growthCurve
    },
    thermal: {
      totalSensibleKw: parseFloat(totalSensibleKw.toFixed(2)),
      totalSensibleBtuHr: Math.round(totalSensibleBtuHr),
      totalHeatLoadKw: parseFloat(totalHeatLoadKw.toFixed(2)),
      totalHeatLoadBtuHr: Math.round(totalHeatLoadBtuHr),
      totalHeatLoadTr: parseFloat(totalHeatLoadTr.toFixed(2)),
      airflowCfmRequired,
      unitsRequiredN,
      unitsTotalNPlus1,
      totalInstalledCoolingKw,
      totalInstalledCoolingTr: parseFloat(totalInstalledCoolingTr.toFixed(2))
    },
    electrical: {
      minUpsKwRequiredPerPath: parseFloat(minUpsKwRequiredPerPath.toFixed(1)),
      minUpsKvaRequiredPerPath: parseFloat(minUpsKvaRequiredPerPath.toFixed(1)),
      upsLossesKw: parseFloat(upsLossesKw.toFixed(2)),
      hvacElectricalPowerKw: parseFloat(hvacElectricalPowerKw.toFixed(2)),
      lightingAndAuxKw: parseFloat(lightingAndAuxKw.toFixed(2)),
      batteryRechargeAllowanceKw: parseFloat(batteryRechargeAllowanceKw.toFixed(2)),
      totalDataCenterPeakElectricalKw: parseFloat(totalDataCenterPeakElectricalKw.toFixed(1)),
      totalDataCenterPeakKva: parseFloat(totalDataCenterPeakKva.toFixed(1)),
      existingGenRatingKw,
      existingGenNetUsefulKw: parseFloat(existingGenNetUsefulKw.toFixed(1)),
      isExistingGenSufficient,
      genDeficitKw: parseFloat(genDeficitKw.toFixed(1)),
      recommendedGenKw
    },
    alerts
  };
}
