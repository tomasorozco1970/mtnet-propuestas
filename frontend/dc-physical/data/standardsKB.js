// MTNet Standards & Engineering Knowledge Base (Backend-ready serializable database)
// Covers ANSI/TIA-942-C, ANSI/BICSI 002-2024, ASHRAE TC 9.9, NFPA, and NOM-001-SEDE

export const STANDARDS_KB = {
  version: "2026.1",
  standards: {
    tia942c: {
      code: "ANSI/TIA-942-C",
      title: "Telecommunications Infrastructure Standard for Data Centers (Edition C)",
      published: "2024",
      authority: "Telecommunications Industry Association (TIA)",
      ratings: {
        rated1: {
          name: "Rated-1: Basic Site Infrastructure",
          redundancyElectrical: "N (Single path without redundancy)",
          redundancyMechanical: "N",
          availabilityGoalPct: 99.671,
          expectedDowntimeHrsPerYear: 28.8,
          concurrentMaintainability: false,
          faultTolerant: false
        },
        rated2: {
          name: "Rated-2: Redundant Component Site Infrastructure",
          redundancyElectrical: "N+1 (Single distribution path with redundant components)",
          redundancyMechanical: "N+1",
          availabilityGoalPct: 99.741,
          expectedDowntimeHrsPerYear: 22.7,
          concurrentMaintainability: false,
          faultTolerant: false,
          notes: "Permite mantenimiento de módulos de potencia de UPS o unidades HVAC sin cortar servicio, pero un fallo en el bus común o tablero de distribución interrumpe la carga."
        },
        rated3: {
          name: "Rated-3: Concurrently Maintainable Site Infrastructure",
          redundancyElectrical: "1 Active Path + 1 Alternate Path (e.g., 2N or N+1 with dual independent paths)",
          redundancyMechanical: "N+1 with dual piping / independent units",
          availabilityGoalPct: 99.982,
          expectedDowntimeHrsPerYear: 1.6,
          concurrentMaintainability: true,
          faultTolerant: false,
          notes: "Cualquier componente o ruta puede desconectarse para mantenimiento planificado sin interrumpir los equipos de TI."
        },
        rated4: {
          name: "Rated-4: Fault Tolerant Site Infrastructure",
          redundancyElectrical: "2N or 2(N+1) (Dual active concurrent paths fully isolated)",
          redundancyMechanical: "2N or 2(N+1)",
          availabilityGoalPct: 99.995,
          expectedDowntimeHrsPerYear: 0.4,
          concurrentMaintainability: true,
          faultTolerant: true,
          notes: "Resiste fallas no planificadas en cualquier elemento sin impacto en la carga."
        }
      },
      spatialRules: {
        aisleWidthColdMinMm: 1200, // 1.20 m recommended
        aisleWidthHotMinMm: 1000,  // 1.00 m recommended
        frontRackClearanceMm: 1200,
        rearRackClearanceMm: 1000,
        doorClearanceMinMm: { width: 1000, height: 2130 },
        cableSeparationPowerDataMm: 300 // 30 cm minimum clearance
      }
    },

    bicsi002: {
      code: "ANSI/BICSI 002-2024",
      title: "Data Center Design and Implementation Best Practices",
      published: "2024",
      authority: "BICSI",
      availabilityClasses: ["F0", "F1", "F2", "F3", "F4"],
      bestPractices: {
        cableFillRatioMaxPct: 40, // 40% initial fill, 50% max
        earthingMeshGridSpacingM: 0.6, // 600mm x 600mm mesh ground
        raisedFloorVsSlab: "En salas sin piso falso, la distribución aérea debe segregar estrictamente bandejas de telecomunicaciones (tipo malla) y fuerza eléctrica (escalerilla de acero tubular)."
      }
    },

    ashraeTC99: {
      code: "ASHRAE TC 9.9 (2021/Vigente)",
      title: "Thermal Guidelines for Data Processing Environments",
      authority: "ASHRAE Technical Committee 9.9",
      recommendedEnvelopes: {
        classA1: {
          tempDryBulbMinC: 18.0,
          tempDryBulbMaxC: 27.0,
          dewPointMaxC: 15.0,
          relativeHumidityMinPct: 8.0,
          relativeHumidityMaxPct: 60.0,
          maxElevationMeters: 3050
        }
      },
      airflowGuidelines: {
        deltaTFahrenheitContainedColdAisle: 22.0, // ~12.2°C Delta T across racks
        deltaTFahrenheitOpenRoom: 18.0,
        formulaCFM: "CFM = Sensible_BTU_hr / (1.08 * DeltaT_Fahrenheit)"
      }
    },

    nom001sede: {
      code: "NOM-001-SEDE-2012 / Edición Vigente",
      title: "Instalaciones Eléctricas (Utilización) - Centros de Cómputo (Art. 645)",
      authority: "Secretaría de Energía (SENER / México)",
      rules: {
        disconnectSwitch: "Medio de desconexión accesible para todos los equipos electrónicos y HVAC en salidas de emergencia.",
        groundingBonding: "Sistema de puesta a tierra electrostática independiente interconectado al electrodo principal del edificio.",
        ampacityDerating: "Factores de corrección por agrupamiento en charolas y temperatura ambiente superior a 30°C."
      }
    },

    nfpa70: {
      code: "NFPA 70 / NEC (National Electrical Code)",
      title: "Código Eléctrico Nacional para Centros de Procesamiento de Datos (Data Centers)",
      authority: "National Fire Protection Association (NFPA)",
      scope: "Seguridad y dimensionamiento de la distribución eléctrica, conductores, transformadores y equipos de TI",
      articles: {
        article645: "Artículo 645 (Information Technology Equipment): Regula cableado de alimentación y datos bajo piso elevado, desconexión de emergencia (EPO), ventilación forzada en salas de cómputo y circuitos derivados dedicados.",
        article250: "Artículo 250 (Puesta a Tierra y Unión Equipotencial): Malla de referencia de señal (SRG) mallada a 600x600mm para racks, charolas y tableros eliminando corrientes parásitas y voltajes de modo común.",
        article700_702: "Artículos 700, 701 y 702: Clasificación de sistemas de emergencia, generadores con conmutador de transferencia automática (ATS) y coordinación selectiva de interruptores termomagnéticos.",
        article480: "Artículo 480 (Baterías Estacionarias): Ventilación de salas de baterías UPS (hidrógeno), distanciamiento de racks de acumulación y desconexión segura."
      }
    },

    nfpa180: {
      code: "NFPA 180 / Estándares NFPA de Inspección Térmica, Rayos y Protección de Sala (NFPA 780 / NFPA 1801 / NFPA 75 / NFPA 80)",
      title: "Inspección Termográfica Infrarroja de Tableros, Protección contra Descargas y Envolvente de Sala",
      authority: "National Fire Protection Association (NFPA)",
      scope: "Inspección termográfica infrarroja, prevención de puntos calientes, blindaje atmosférico y hermeticidad de sala de servidores",
      guidelines: {
        thermographicInspection: "Monitoreo e inspección termográfica infrarroja periódica (NFPA 1801 / NFPA 70B) en bornes, barras colectoras y zapatas de interruptores en tableros principales y PDUs para detección temprana de sobrecalentamiento antes de falla eléctrica.",
        lightningGrounding: "Alineación integral con NFPA 780 (Sistemas de Protección contra Rayos): Jaula de Faraday o puntas de captación, conductores de bajada y electrodos profundos para disipar sobretensiones transitorias y proteger el equipamiento TI y UPS.",
        roomEnclosureFireRating: "Alineación con NFPA 75 y NFPA 80: Muros y puertas de acceso con resistencia certificada al fuego de 1 a 2 horas, sellado cortafuego intumescente (firestop) en penetraciones de cables en muros y techos para retención del agente limpio de extinción."
      }
    }
  }
};
