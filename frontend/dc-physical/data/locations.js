// Database of locations with engineering environmental parameters
export const LOCATIONS = [
  // México
  {
    country: "México",
    region: "Chihuahua, Chih.",
    altitude: 1435, // msnm
    tempSummerMax: 39, // °C ASHRAE 0.4% DB
    tempWinterMin: -6, // °C
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "México",
    region: "Querétaro, Qro. (Hub Datacenters)",
    altitude: 1820,
    tempSummerMax: 34,
    tempWinterMin: 2,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "México",
    region: "Ciudad de México (CDMX)",
    altitude: 2240,
    tempSummerMax: 31,
    tempWinterMin: 4,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "México",
    region: "Monterrey, N.L.",
    altitude: 540,
    tempSummerMax: 41,
    tempWinterMin: 2,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "México",
    region: "Guadalajara, Jal.",
    altitude: 1560,
    tempSummerMax: 35,
    tempWinterMin: 5,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "México",
    region: "Ciudad Juárez, Chih.",
    altitude: 1120,
    tempSummerMax: 40,
    tempWinterMin: -7,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "México",
    region: "Tijuana, B.C.",
    altitude: 20,
    tempSummerMax: 33,
    tempWinterMin: 6,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "México",
    region: "Mérida / Cancún",
    altitude: 10,
    tempSummerMax: 38,
    tempWinterMin: 14,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220,
    regulatoryCode: "NOM-001-SEDE-2012 / TIA-942-C / BICSI 002-2024"
  },
  // Estados Unidos
  {
    country: "Estados Unidos",
    region: "Northern Virginia / Ashburn (Data Center Alley)",
    altitude: 90,
    tempSummerMax: 36,
    tempWinterMin: -8,
    gridStandard: "480/277V o 208/120V 3Ph 60Hz",
    voltageNominal: 208,
    regulatoryCode: "NEC (NFPA 70) / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "Estados Unidos",
    region: "Dallas / Fort Worth, TX",
    altitude: 160,
    tempSummerMax: 41,
    tempWinterMin: -2,
    gridStandard: "480/277V o 208/120V 3Ph 60Hz",
    voltageNominal: 208,
    regulatoryCode: "NEC (NFPA 70) / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "Estados Unidos",
    region: "Phoenix, AZ",
    altitude: 330,
    tempSummerMax: 46,
    tempWinterMin: 4,
    gridStandard: "480/277V o 208/120V 3Ph 60Hz",
    voltageNominal: 208,
    regulatoryCode: "NEC (NFPA 70) / TIA-942-C / BICSI 002-2024"
  },
  {
    country: "Estados Unidos",
    region: "Silicon Valley / San José, CA",
    altitude: 25,
    tempSummerMax: 33,
    tempWinterMin: 3,
    gridStandard: "480/277V o 208/120V 3Ph 60Hz",
    voltageNominal: 208,
    regulatoryCode: "NEC (NFPA 70) / California Title 24 / TIA-942-C"
  },
  {
    country: "Estados Unidos",
    region: "El Paso, TX (Frontera)",
    altitude: 1140,
    tempSummerMax: 39,
    tempWinterMin: -5,
    gridStandard: "480/277V o 208/120V 3Ph 60Hz",
    voltageNominal: 208,
    regulatoryCode: "NEC (NFPA 70) / TIA-942-C / BICSI 002-2024"
  },
  // Personalizado
  {
    country: "Otro / Personalizado",
    region: "Manual (Ingresar altitud y temperaturas)",
    altitude: 0,
    tempSummerMax: 35,
    tempWinterMin: 5,
    gridStandard: "Definido por el usuario",
    voltageNominal: 220,
    regulatoryCode: "TIA-942-C / BICSI 002-2024 / Código local"
  }
];
