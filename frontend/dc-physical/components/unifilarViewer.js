// Dynamic Single-Line Diagram Viewer (Diagrama Unifilar Interactivo de Precisión CAD)
// Trazos ultrafinos (1.0px - 1.2px), simbología eléctrica IEEE/ANSI y topología reactiva (2N, N+1, N)

export function renderUnifilarSVG(containerId, state) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const redundancy = (state.electrical.upsRedundancy || "2N").toUpperCase();
  const gridV = state.electrical.gridVoltageNominal || 220;
  const pduV = state.electrical.rackPduVoltage || 208;
  const upsKw = state.electrical.upsCapacityKw || 40;
  const genKw = state.electrical.generatorExistingKw || 50;
  const rackCount = state.racks.count || 8;
  const includeMainPanel = state.electrical?.includeMainPanel !== false;

  let diagramTitle = "";
  let badgeWarning = "";
  let topologySummary = "";
  let middleSvg = "";

  if (redundancy === "N+1") {
    diagramTitle = "DIAGRAMA UNIFILAR DE POTENCIA CRÍTICA — TOPOLOGÍA N+1 MODULAR";
    badgeWarning = "ℹ ARQUITECTURA N+1: Módulos redundantes en bus común. Camino único de distribución.";
    topologySummary = `
      <text x="20" y="42" fill="#cbd5e1" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Respaldo UPS: Topología N+1 modular con módulos de potencia hot-swap (ej. 4x10kW activos + 1x10kW redundante).</text>
      <text x="20" y="58" fill="#cbd5e1" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Distribución a Racks: Tablero PDU general alimentando PDUs de rack a ${pduV}/120V 3Ph (soporta Rack ATS para cargas mono-fuente).</text>
      <text x="20" y="74" fill="#f59e0b" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Alineación TIA-942-C: Rated-2. Mantenimiento del tablero de distribución requiere libranza programada de sala.</text>
    `;

    middleSvg = `
      <!-- Line from Switchboard to Modular N+1 UPS -->
      <line x1="340" y1="160" x2="410" y2="160" stroke="#94a3b8" stroke-width="1.2"/>
      <!-- Circuit Breaker -->
      <rect x="365" y="154" width="12" height="12" fill="#0f172a" stroke="#38bdf8" stroke-width="1"/>
      <line x1="365" y1="166" x2="377" y2="154" stroke="#38bdf8" stroke-width="1.2"/>

      <!-- 5. UPS Modular N+1 System -->
      <g transform="translate(410, 105)">
        <rect width="140" height="110" fill="#0b1329" stroke="#818cf8" stroke-width="1" rx="3"/>
        <line x1="0" y1="24" x2="140" y2="24" stroke="#818cf8" stroke-width="0.75" stroke-dasharray="2,2"/>
        <text x="70" y="17" fill="#c7d2fe" font-size="10" font-weight="bold" font-family="'JetBrains Mono', monospace" text-anchor="middle">UPS N+1 MODULAR</text>
        <text x="70" y="38" fill="#94a3b8" font-size="8.5" font-family="'JetBrains Mono', monospace" text-anchor="middle">Capacidad: ${upsKw} kW (N+1)</text>

        <!-- Internal Power Modules -->
        <g transform="translate(14, 46)">
          <rect x="0" y="0" width="32" height="22" fill="#1e1b4b" stroke="#818cf8" stroke-width="0.75" rx="2"/>
          <text x="16" y="14" fill="#cbd5e1" font-size="7.5" font-family="monospace" text-anchor="middle">M1 10k</text>

          <rect x="38" y="0" width="32" height="22" fill="#1e1b4b" stroke="#818cf8" stroke-width="0.75" rx="2"/>
          <text x="54" y="14" fill="#cbd5e1" font-size="7.5" font-family="monospace" text-anchor="middle">M2 10k</text>

          <rect x="76" y="0" width="32" height="22" fill="#1e1b4b" stroke="#818cf8" stroke-width="0.75" rx="2"/>
          <text x="92" y="14" fill="#cbd5e1" font-size="7.5" font-family="monospace" text-anchor="middle">M3 10k</text>

          <rect x="0" y="27" width="32" height="22" fill="#1e1b4b" stroke="#818cf8" stroke-width="0.75" rx="2"/>
          <text x="16" y="41" fill="#cbd5e1" font-size="7.5" font-family="monospace" text-anchor="middle">M4 10k</text>

          <!-- Redundant +1 Module -->
          <rect x="38" y="27" width="70" height="22" fill="#022c22" stroke="#10b981" stroke-width="0.9" rx="2"/>
          <text x="73" y="41" fill="#6ee7b7" font-size="8" font-weight="bold" font-family="monospace" text-anchor="middle">+1 RES (10kW)</text>
        </g>
      </g>

      <!-- Feeder line to Output Distribution Panel -->
      <line x1="550" y1="160" x2="620" y2="160" stroke="#38bdf8" stroke-width="1.2"/>
      <rect x="575" y="154" width="12" height="12" fill="#0f172a" stroke="#38bdf8" stroke-width="1"/>
      <line x1="575" y1="166" x2="587" y2="154" stroke="#38bdf8" stroke-width="1.2"/>

      <!-- 6. Main Distribution Panel / PDU de Piso -->
      <g transform="translate(620, 120)">
        <rect width="45" height="80" fill="#082f49" stroke="#0284c7" stroke-width="1" rx="2"/>
        <line x1="0" y1="20" x2="45" y2="20" stroke="#0284c7" stroke-width="0.75"/>
        <text x="22" y="14" fill="#38bdf8" font-size="8" font-weight="bold" font-family="monospace" text-anchor="middle">RPP</text>
        <text x="22" y="52" fill="#ffffff" font-size="8.5" font-family="monospace" text-anchor="middle" transform="rotate(-90 22 52)">PDU PISO</text>
      </g>

      <!-- Lines to Racks -->
      <line x1="665" y1="160" x2="720" y2="160" stroke="#38bdf8" stroke-width="1.2"/>

      <!-- 7. IT Rack with PDU -->
      <g transform="translate(720, 115)">
        <rect width="115" height="90" fill="#0f172a" stroke="#38bdf8" stroke-width="1" rx="3"/>
        <rect x="0" y="0" width="115" height="20" fill="#1e293b" stroke="#38bdf8" stroke-width="0.75" rx="3"/>
        <text x="57" y="14" fill="#f8fafc" font-size="8.5" font-weight="bold" font-family="monospace" text-anchor="middle">RACKS TI (${rackCount}x)</text>

        <!-- PDU in Rack -->
        <rect x="15" y="30" width="85" height="20" fill="#1e3a5f" stroke="#0284c7" stroke-width="0.75" rx="2"/>
        <text x="57" y="43" fill="#bae6fd" font-size="8" font-family="monospace" text-anchor="middle">PDU Rack (${pduV}V)</text>

        <!-- Dual Cord Server Box -->
        <rect x="15" y="58" width="85" height="22" fill="#020617" stroke="#475569" stroke-width="0.75" rx="2"/>
        <text x="57" y="72" fill="#cbd5e1" font-size="8" font-family="monospace" text-anchor="middle">Servidores TI</text>
        <line x1="57" y1="50" x2="57" y2="58" stroke="#38bdf8" stroke-width="1"/>
      </g>
    `;

  } else if (redundancy === "N") {
    diagramTitle = "DIAGRAMA UNIFILAR DE POTENCIA CRÍTICA — TOPOLOGÍA N DIRECTA";
    badgeWarning = "⚠ TOPOLOGÍA N SIMPLE: Sin redundancia en UPS. Suministro en punto único de falla.";
    topologySummary = `
      <text x="20" y="42" fill="#cbd5e1" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Respaldo UPS: Topología N con un único módulo dimensionado a ${upsKw} kW sin unidad de reserva.</text>
      <text x="20" y="58" fill="#cbd5e1" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Confiabilidad: Cumple Rated-1 (TIA-942-C). Cualquier mantenimiento o anomalía en el UPS deja a la sala sin protección.</text>
      <text x="20" y="74" fill="#ef4444" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Riesgo Operativo: Para libranzas se requiere transferir la carga crítica a bypass de red no acondicionada.</text>
    `;

    middleSvg = `
      <!-- Line to Single UPS -->
      <line x1="340" y1="160" x2="430" y2="160" stroke="#94a3b8" stroke-width="1.2"/>
      <rect x="375" y="154" width="12" height="12" fill="#0f172a" stroke="#94a3b8" stroke-width="1"/>
      <line x1="375" y1="166" x2="387" y2="154" stroke="#94a3b8" stroke-width="1.2"/>

      <!-- Single UPS N -->
      <g transform="translate(430, 115)">
        <rect width="110" height="90" fill="#0f172a" stroke="#64748b" stroke-width="1" rx="3"/>
        <line x1="0" y1="22" x2="110" y2="22" stroke="#64748b" stroke-width="0.75" stroke-dasharray="2,2"/>
        <text x="55" y="15" fill="#f8fafc" font-size="9.5" font-weight="bold" font-family="monospace" text-anchor="middle">UPS (N)</text>
        <text x="55" y="45" fill="#94a3b8" font-size="8.5" font-family="monospace" text-anchor="middle">${upsKw} kW Monolítico</text>
        <text x="55" y="65" fill="#64748b" font-size="8" font-family="monospace" text-anchor="middle">Sin Redundancia</text>
      </g>

      <!-- Line to Dist Panel -->
      <line x1="540" y1="160" x2="630" y2="160" stroke="#94a3b8" stroke-width="1.2"/>

      <!-- Dist Panel -->
      <g transform="translate(630, 125)">
        <rect width="40" height="70" fill="#1e293b" stroke="#475569" stroke-width="1" rx="2"/>
        <text x="20" y="40" fill="#ffffff" font-size="8.5" font-family="monospace" text-anchor="middle" transform="rotate(-90 20 40)">TABLERO TI</text>
      </g>

      <!-- Line to Racks -->
      <line x1="670" y1="160" x2="720" y2="160" stroke="#94a3b8" stroke-width="1.2"/>

      <!-- IT Racks Single PDU -->
      <g transform="translate(720, 120)">
        <rect width="110" height="80" fill="#020617" stroke="#475569" stroke-width="1" rx="3"/>
        <text x="55" y="25" fill="#cbd5e1" font-size="9" font-weight="bold" font-family="monospace" text-anchor="middle">GABINETES (${rackCount}x)</text>
        <rect x="15" y="38" width="80" height="24" fill="#0f172a" stroke="#334155" stroke-width="0.75" rx="2"/>
        <text x="55" y="53" fill="#94a3b8" font-size="8" font-family="monospace" text-anchor="middle">PDU Simple Monorruta</text>
      </g>
    `;

  } else {
    // Default 2N Architecture (Ultra-Clean CAD)
    diagramTitle = "DIAGRAMA UNIFILAR DE POTENCIA CRÍTICA — TOPOLOGÍA 2N AISLADA";
    badgeWarning = includeMainPanel
      ? "⚠ NOTA DE CONTINUIDAD: Fuentes CFE/Planta son comunes; topología 2N inicia aguas abajo del Tablero General"
      : "⚠ NOTA DE CONTINUIDAD: Fuentes CFE/Planta son comunes; topología 2N inicia aguas abajo del ATS (Alimentación Externa)";
    topologySummary = `
      <text x="20" y="42" fill="#cbd5e1" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Respaldo UPS: Arquitectura 2N con rutas físicas y lógicas A y B totalmente independientes desde las UPS.</text>
      <text x="20" y="58" fill="#cbd5e1" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Distribución a Racks: Doble barra balanceada ${pduV}/120V 3Ph (PDU-A y PDU-B) alimentando fuentes redundantes de servidor.</text>
      <text x="20" y="74" fill="#38bdf8" font-size="9.5" font-family="'JetBrains Mono', Consolas, monospace">• Alineación TIA-942-C: Cumple con los criterios de redundancia y mantenimiento concurrente (Rated-3 / Rated-4 en UPS).</text>
    `;

    middleSvg = `
      <!-- Dual Feeders to Path A (Cyan) & Path B (Emerald) -->
      <!-- Branch breaker Path A -->
      <path d="M 340 135 L 390 135 L 390 95 L 440 95" fill="none" stroke="#00A3E0" stroke-width="1.2"/>
      <rect x="360" y="129" width="12" height="12" fill="#0f172a" stroke="#00A3E0" stroke-width="1"/>
      <line x1="360" y1="141" x2="372" y2="129" stroke="#00A3E0" stroke-width="1.2"/>

      <!-- Branch breaker Path B -->
      <path d="M 340 185 L 390 185 L 390 225 L 440 225" fill="none" stroke="#10b981" stroke-width="1.2"/>
      <rect x="360" y="179" width="12" height="12" fill="#0f172a" stroke="#10b981" stroke-width="1"/>
      <line x1="360" y1="191" x2="372" y2="179" stroke="#10b981" stroke-width="1.2"/>

      <!-- Circuit Labels -->
      <text x="395" y="85" fill="#38bdf8" font-size="8.5" font-family="'JetBrains Mono', monospace" font-weight="bold">CIRCUITO A (208V)</text>
      <text x="395" y="245" fill="#34d399" font-size="8.5" font-family="'JetBrains Mono', monospace" font-weight="bold">CIRCUITO B (208V)</text>

      <!-- 5. UPS A -->
      <g transform="translate(440, 60)">
        <rect width="105" height="70" fill="#0b172a" stroke="#00A3E0" stroke-width="1" rx="3"/>
        <line x1="0" y1="20" x2="105" y2="20" stroke="#00A3E0" stroke-width="0.75" stroke-dasharray="2,2"/>
        <text x="52" y="14" fill="#38bdf8" font-size="9" font-weight="bold" font-family="'JetBrains Mono', monospace" text-anchor="middle">UPS RAMAL A</text>
        <text x="52" y="38" fill="#e2e8f0" font-size="9" font-family="'JetBrains Mono', monospace" text-anchor="middle">${upsKw} kW (2N)</text>
        <text x="52" y="55" fill="#64748b" font-size="7.5" font-family="'JetBrains Mono', monospace" text-anchor="middle">Doble Conversión</text>
      </g>

      <!-- 6. UPS B -->
      <g transform="translate(440, 190)">
        <rect width="105" height="70" fill="#06201b" stroke="#10b981" stroke-width="1" rx="3"/>
        <line x1="0" y1="20" x2="105" y2="20" stroke="#10b981" stroke-width="0.75" stroke-dasharray="2,2"/>
        <text x="52" y="14" fill="#34d399" font-size="9" font-weight="bold" font-family="'JetBrains Mono', monospace" text-anchor="middle">UPS RAMAL B</text>
        <text x="52" y="38" fill="#e2e8f0" font-size="9" font-family="'JetBrains Mono', monospace" text-anchor="middle">${upsKw} kW (2N)</text>
        <text x="52" y="55" fill="#64748b" font-size="7.5" font-family="'JetBrains Mono', monospace" text-anchor="middle">Doble Conversión</text>
      </g>

      <!-- Output Breakers & Feeders to Floor PDUs -->
      <line x1="545" y1="95" x2="615" y2="95" stroke="#00A3E0" stroke-width="1.2"/>
      <rect x="565" y="89" width="12" height="12" fill="#0f172a" stroke="#00A3E0" stroke-width="1"/>
      <line x1="565" y1="101" x2="577" y2="89" stroke="#00A3E0" stroke-width="1.2"/>

      <line x1="545" y1="225" x2="615" y2="225" stroke="#10b981" stroke-width="1.2"/>
      <rect x="565" y="219" width="12" height="12" fill="#0f172a" stroke="#10b981" stroke-width="1"/>
      <line x1="565" y1="231" x2="577" y2="219" stroke="#10b981" stroke-width="1.2"/>

      <!-- 7. Tableros / RPP Distribución A y B -->
      <g transform="translate(615, 70)">
        <rect width="42" height="50" fill="#032b43" stroke="#00A3E0" stroke-width="1" rx="2"/>
        <line x1="0" y1="16" x2="42" y2="16" stroke="#00A3E0" stroke-width="0.75"/>
        <text x="21" y="11" fill="#38bdf8" font-size="7.5" font-weight="bold" font-family="monospace" text-anchor="middle">RPP A</text>
        <text x="21" y="36" fill="#e2e8f0" font-size="8" font-family="monospace" text-anchor="middle">PDU-A</text>
      </g>

      <g transform="translate(615, 200)">
        <rect width="42" height="50" fill="#063228" stroke="#10b981" stroke-width="1" rx="2"/>
        <line x1="0" y1="16" x2="42" y2="16" stroke="#10b981" stroke-width="0.75"/>
        <text x="21" y="11" fill="#34d399" font-size="7.5" font-weight="bold" font-family="monospace" text-anchor="middle">RPP B</text>
        <text x="21" y="36" fill="#e2e8f0" font-size="8" font-family="monospace" text-anchor="middle">PDU-B</text>
      </g>

      <!-- Feeder conduits to Racks -->
      <path d="M 657 95 L 710 95 L 710 135" fill="none" stroke="#00A3E0" stroke-width="1.2"/>
      <path d="M 657 225 L 710 225 L 710 185" fill="none" stroke="#10b981" stroke-width="1.2"/>

      <!-- 8. IT Rack & Dual Corded Architecture -->
      <g transform="translate(685, 115)">
        <rect width="135" height="90" fill="#0b1120" stroke="#475569" stroke-width="1" rx="3"/>
        <rect x="0" y="0" width="135" height="18" fill="#1e293b" stroke="#475569" stroke-width="0.75" rx="3"/>
        <text x="67" y="13" fill="#f8fafc" font-size="8.5" font-weight="bold" font-family="'JetBrains Mono', monospace" text-anchor="middle">GABINETES TI (${rackCount}x)</text>

        <!-- PDU A vertical strip representation -->
        <rect x="8" y="26" width="38" height="18" fill="#082f49" stroke="#00A3E0" stroke-width="0.75" rx="2"/>
        <text x="27" y="38" fill="#38bdf8" font-size="7.5" font-family="monospace" text-anchor="middle">PDU A</text>

        <!-- PDU B vertical strip representation -->
        <rect x="89" y="26" width="38" height="18" fill="#052e24" stroke="#10b981" stroke-width="0.75" rx="2"/>
        <text x="108" y="38" fill="#34d399" font-size="7.5" font-family="monospace" text-anchor="middle">PDU B</text>

        <!-- Dual Cord Server Box -->
        <rect x="18" y="52" width="99" height="28" fill="#020617" stroke="#334155" stroke-width="0.75" rx="2"/>
        <text x="67" y="65" fill="#f1f5f9" font-size="8" font-weight="bold" font-family="monospace" text-anchor="middle">Servidor Crítico</text>
        <text x="67" y="75" fill="#94a3b8" font-size="7" font-family="monospace" text-anchor="middle">PSU 1 (A) + PSU 2 (B)</text>

        <!-- Power Cords (thin) -->
        <path d="M 27 44 L 27 52" stroke="#00A3E0" stroke-width="1"/>
        <path d="M 108 44 L 108 52" stroke="#10b981" stroke-width="1"/>
      </g>
    `;
  }

  const svg = `
    <svg viewBox="0 0 850 470" class="w-full h-auto select-none" style="background: #020617; border-radius: 8px; font-family: 'JetBrains Mono', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, monospace;">
      <defs>
        <!-- Fine CAD Grid Pattern -->
        <pattern id="cadGrid" width="20" height="20" patternUnits="userSpaceOnUse">
          <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#1e293b" stroke-width="0.4"/>
        </pattern>
      </defs>

      <!-- CAD Grid Background -->
      <rect width="850" height="470" fill="url(#cadGrid)" />

      <!-- Title & Legend -->
      <text x="25" y="26" fill="#f8fafc" font-size="12" font-weight="bold" letter-spacing="0.05em">${diagramTitle}</text>
      <text x="25" y="42" fill="#64748b" font-size="8.5">MTNet Ingeniería Eléctrica • Simbología ANSI/IEEE Std 141 • Líneas de trazo fino CAD (1.0 mm equiv.)</text>

      <!-- Warning / Architecture Badge -->
      <g transform="translate(390, 14)">
        <rect width="435" height="30" rx="3" fill="#1e1808" stroke="#ca8a04" stroke-width="0.9"/>
        <text x="12" y="19" fill="#fef08a" font-size="8.5" font-weight="bold">
          ${badgeWarning}
        </text>
      </g>

      <!-- 1. CFE / Grid Source (IEEE Standard Utility Circle) -->
      <g transform="translate(40, 80)">
        <circle cx="25" cy="25" r="20" fill="#041f38" stroke="#00A3E0" stroke-width="1.2"/>
        <!-- AC Sine Wave -->
        <path d="M 17 25 Q 21 17 25 25 T 33 25" fill="none" stroke="#38bdf8" stroke-width="1.2"/>
        <text x="25" y="58" fill="#38bdf8" font-size="9" font-weight="bold" text-anchor="middle">CFE RED</text>
        <text x="25" y="70" fill="#94a3b8" font-size="7.5" text-anchor="middle">${gridV}V 3Ph 60Hz</text>
      </g>

      <!-- 2. Generator Source (IEEE Circle G) -->
      <g transform="translate(40, 195)">
        <circle cx="25" cy="25" r="20" fill="#241403" stroke="#f59e0b" stroke-width="1.2"/>
        <text x="25" y="30" fill="#fbbf24" font-size="12" font-weight="bold" text-anchor="middle">G</text>
        <text x="25" y="58" fill="#fbbf24" font-size="9" font-weight="bold" text-anchor="middle">GENSET</text>
        <text x="25" y="70" fill="#94a3b8" font-size="7.5" text-anchor="middle">${genKw} kW Diésel</text>
      </g>

      <!-- Utility Breaker & Feeder to ATS -->
      <path d="M 85 105 L 175 105 L 175 145" fill="none" stroke="#00A3E0" stroke-width="1.2"/>
      <rect x="115" y="99" width="12" height="12" fill="#0f172a" stroke="#00A3E0" stroke-width="1"/>
      <line x1="115" y1="111" x2="127" y2="99" stroke="#00A3E0" stroke-width="1.2"/>
      <text x="121" y="94" fill="#64748b" font-size="7" text-anchor="middle">CB-CFE</text>

      <!-- Gen Breaker & Feeder to ATS -->
      <path d="M 85 220 L 175 220 L 175 175" fill="none" stroke="#f59e0b" stroke-width="1.2"/>
      <rect x="115" y="214" width="12" height="12" fill="#0f172a" stroke="#f59e0b" stroke-width="1"/>
      <line x1="115" y1="226" x2="127" y2="214" stroke="#f59e0b" stroke-width="1.2"/>
      <text x="121" y="209" fill="#64748b" font-size="7" text-anchor="middle">CB-GEN</text>

      <!-- 3. ATS (Automatic Transfer Switch - IEEE Interlock) -->
      <g transform="translate(150, 135)">
        <rect x="0" y="0" width="50" height="50" fill="#0f172a" stroke="#e2e8f0" stroke-width="1.2" rx="3"/>
        <text x="25" y="24" fill="#ffffff" font-size="9" font-weight="bold" text-anchor="middle">ATS</text>
        <line x1="8" y1="36" x2="42" y2="36" stroke="#94a3b8" stroke-width="0.75"/>
        <text x="25" y="44" fill="#94a3b8" font-size="7" text-anchor="middle">&lt; 16ms</text>
      </g>

      <!-- Line from ATS to Main Switchboard or Direct External Feeder -->
      <line x1="200" y1="160" x2="265" y2="160" stroke="#f8fafc" stroke-width="1.2"/>
      <rect x="225" y="154" width="12" height="12" fill="#0f172a" stroke="#f8fafc" stroke-width="1"/>
      <line x1="225" y1="166" x2="237" y2="154" stroke="#f8fafc" stroke-width="1.2"/>

      ${includeMainPanel ? `
      <!-- 4. Tablero de Emergencia General (Main Switchboard MSB) -->
      <g transform="translate(265, 110)">
        <rect width="45" height="100" fill="#1e1b2e" stroke="#ef4444" stroke-width="1" rx="2"/>
        <line x1="0" y1="20" x2="45" y2="20" stroke="#ef4444" stroke-width="0.75"/>
        <text x="22" y="14" fill="#fca5a5" font-size="7.5" font-weight="bold" text-anchor="middle">MSB</text>
        <text x="22" y="65" fill="#f8fafc" font-size="8" font-weight="bold" text-anchor="middle" transform="rotate(-90 22 65)">TABLERO GRAL</text>
      </g>
      <line x1="310" y1="160" x2="340" y2="160" stroke="#f8fafc" stroke-width="1.2"/>
      ` : `
      <!-- Direct External Feeder (Sin Tablero General AC en Sala) -->
      <line x1="265" y1="160" x2="340" y2="160" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="4,2"/>
      <g transform="translate(252, 118)">
        <rect width="74" height="24" fill="#0f172a" stroke="#475569" stroke-width="0.8" rx="3"/>
        <text x="37" y="10" fill="#cbd5e1" font-size="6.5" font-weight="bold" text-anchor="middle">ALIMENTACIÓN</text>
        <text x="37" y="19" fill="#64748b" font-size="6" text-anchor="middle">Sin Tablero Sala</text>
      </g>
      `}

      <!-- DYNAMIC MIDDLE ARCHITECTURE (2N vs N+1 vs N) -->
      ${middleSvg}

      <!-- Technical Summary Footer (CAD Title Block) -->
      <g transform="translate(25, 365)">
        <rect width="800" height="90" fill="#090e1a" rx="3" stroke="#1e293b" stroke-width="1"/>
        <line x1="0" y1="25" x2="800" y2="25" stroke="#1e293b" stroke-width="0.75"/>
        <text x="18" y="17" fill="#38bdf8" font-size="9.5" font-weight="bold">TOPOLOGÍA DE DISTRIBUCIÓN CRÍTICA [ESQUEMA ${redundancy}]:</text>
        ${topologySummary}
      </g>
    </svg>
  `;

  container.innerHTML = svg;
}
