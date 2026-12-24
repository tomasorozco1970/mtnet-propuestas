// MTNet Nano Banana 3D Hyperrealistic Data Center Rendering Engine
// Genera renders fotorrealistas de salas de centros de datos según el fabricante seleccionado (Schneider, Vertiv, CPI),
// contención térmica de pasillo, piso técnico reflejante, charolas de cableado e iluminación LED de estudio.

export function renderNanoBananaView(viewportId, state) {
  const container = document.getElementById(viewportId);
  if (!container) return;

  const brand = state.racks.brandPreference || "Schneider Electric";
  const rackCount = state.racks.count || 8;
  const upsKw = state.electrical.upsCapacityKw || 40;
  const aisleType = state.cooling.aisleContainment || "cold";
  const clientName = state.project.client || "Corporativo MTNet";
  const projectName = state.project.name || "Data Center Principal";

  let brandTitle = "Schneider Electric NetShelter SX";
  let brandColor = "#00A3E0";
  let brandAccent = "#38bdf8";
  let rackBaseColor = "#0b0f19";
  let rackHighlight = "#1e293b";

  if (brand.toLowerCase().includes("vertiv")) {
    brandTitle = "Vertiv VR Rack & Liebert InRow";
    brandColor = "#f97316";
    brandAccent = "#fb923c";
    rackBaseColor = "#121318";
    rackHighlight = "#27272a";
  } else if (brand.toLowerCase().includes("cpi")) {
    brandTitle = "CPI (Chatsworth) ZetaFrame";
    brandColor = "#10b981";
    brandAccent = "#34d399";
    rackBaseColor = "#0a131a";
    rackHighlight = "#1e2c38";
  }

  // Update label in UI
  const brandLabel = document.getElementById('nbBrandLabel');
  if (brandLabel) brandLabel.textContent = brandTitle;

  const svg = `
    <svg id="nanoBananaSvg" viewBox="0 0 1000 600" width="100%" height="100%" class="w-full h-auto select-none" style="background: radial-gradient(circle at 50% 30%, #0d1527 0%, #030712 100%); font-family: 'JetBrains Mono', -apple-system, sans-serif;">
      <defs>
        <!-- Linear Reflections & Metallic Gradients -->
        <linearGradient id="wallBackdrop" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#0a0f1d"/>
          <stop offset="100%" stop-color="#020617"/>
        </linearGradient>

        <linearGradient id="floorReflectionGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#0b1329" stop-opacity="0.95"/>
          <stop offset="50%" stop-color="#020617" stop-opacity="0.98"/>
          <stop offset="100%" stop-color="#000000"/>
        </linearGradient>

        <!-- Floor Grid Perspective Pattern -->
        <linearGradient id="tileGleam" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#1e293b" stop-opacity="0.6"/>
          <stop offset="100%" stop-color="#090d16" stop-opacity="0.9"/>
        </linearGradient>

        <!-- Glass Polycarbonate Containment Gradient -->
        <linearGradient id="glassRoof" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.35"/>
          <stop offset="25%" stop-color="#bae6fd" stop-opacity="0.15"/>
          <stop offset="70%" stop-color="#0284c7" stop-opacity="0.25"/>
          <stop offset="100%" stop-color="#38bdf8" stop-opacity="0.4"/>
        </linearGradient>

        <!-- Server LED Glow -->
        <filter id="ledGlow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="2.5" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>

        <filter id="ambientNeon" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="8" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>

        <!-- Perforated Door Mesh -->
        <pattern id="doorMesh" width="4" height="4" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="0.9" fill="#334155"/>
        </pattern>
      </defs>

      <!-- 1. Background Architectural Wall & Ceiling -->
      <rect width="1000" height="380" fill="url(#wallBackdrop)"/>

      <!-- Ceiling Grid & Linear LED Lighting Fixtures (5000K) -->
      <g stroke="#1e293b" stroke-width="0.8">
        <line x1="0" y1="80" x2="1000" y2="80"/>
        <line x1="0" y1="130" x2="1000" y2="130"/>
        <line x1="200" y1="0" x2="150" y2="150"/>
        <line x1="500" y1="0" x2="500" y2="150"/>
        <line x1="800" y1="0" x2="850" y2="150"/>
      </g>

      <!-- Overhead LED Troffers (Cool White 5000K Lighting) -->
      <g filter="url(#ledGlow)">
        <line x1="180" y1="65" x2="380" y2="65" stroke="#f8fafc" stroke-width="3" stroke-linecap="round"/>
        <line x1="180" y1="65" x2="380" y2="65" stroke="#38bdf8" stroke-width="7" stroke-opacity="0.25" stroke-linecap="round"/>

        <line x1="620" y1="65" x2="820" y2="65" stroke="#f8fafc" stroke-width="3" stroke-linecap="round"/>
        <line x1="620" y1="65" x2="820" y2="65" stroke="#38bdf8" stroke-width="7" stroke-opacity="0.25" stroke-linecap="round"/>
      </g>

      <!-- Overhead Cable Trays (FiberRunner Yellow + Basket Wire Mesh) -->
      <g transform="translate(0, 110)">
        <!-- Yellow Fiber Duct -->
        <rect x="120" y="0" width="760" height="14" fill="#eab308" stroke="#ca8a04" stroke-width="1" rx="2"/>
        <line x1="120" y1="7" x2="880" y2="7" stroke="#fef08a" stroke-width="1.2"/>
        <!-- Steel Wire Mesh Runway below -->
        <rect x="100" y="16" width="800" height="10" fill="#0f172a" stroke="#64748b" stroke-width="0.8"/>
        <line x1="100" y1="21" x2="900" y2="21" stroke="#94a3b8" stroke-width="0.8" stroke-dasharray="3,3"/>
      </g>

      <!-- 2. High-Gloss Raised Floor with Isometric Perspective -->
      <!-- Horizon at y = 350 -->
      <polygon points="0,350 1000,350 1000,600 0,600" fill="url(#floorReflectionGrad)"/>

      <!-- Perspective Floor Grid Tiles (600x600mm) -->
      <g stroke="#1e293b" stroke-width="0.75" opacity="0.6">
        <!-- Radial perspective lines from vanishing point (500, 320) -->
        <line x1="500" y1="320" x2="-200" y2="600"/>
        <line x1="500" y1="320" x2="50" y2="600"/>
        <line x1="500" y1="320" x2="250" y2="600"/>
        <line x1="500" y1="320" x2="420" y2="600"/>
        <line x1="500" y1="320" x2="580" y2="600"/>
        <line x1="500" y1="320" x2="750" y2="600"/>
        <line x1="500" y1="320" x2="950" y2="600"/>
        <line x1="500" y1="320" x2="1200" y2="600"/>

        <!-- Transverse floor tile seams -->
        <line x1="0" y1="370" x2="1000" y2="370"/>
        <line x1="0" y1="400" x2="1000" y2="400"/>
        <line x1="0" y1="440" x2="1000" y2="440"/>
        <line x1="0" y1="490" x2="1000" y2="490"/>
        <line x1="0" y1="550" x2="1000" y2="550"/>
      </g>

      <!-- Floor Air Vent Perforated Tiles in Front of Aisle -->
      <g opacity="0.7">
        <polygon points="340,430 460,430 450,470 320,470" fill="#082f49" stroke="#0284c7" stroke-width="1"/>
        <polygon points="540,430 660,430 680,470 550,470" fill="#082f49" stroke="#0284c7" stroke-width="1"/>
      </g>

      <!-- 3. RACKS: ROW A (LEFT) & ROW B (RIGHT) IN 3D PERSPECTIVE -->
      
      <!-- LEFT ROW (Racks 1 to 4 + InRow 1) -->
      <!-- Rack 1 (Foreground Left) -->
      <g transform="translate(140, 160)">
        <!-- Shadow -->
        <polygon points="0,290 120,290 150,330 20,330" fill="#000000" opacity="0.6"/>

        <!-- Cabinet Side Face -->
        <polygon points="0,20 35,0 35,280 0,290" fill="#060911" stroke="#1e293b" stroke-width="1"/>
        <!-- Side louver slots -->
        <line x1="10" y1="50" x2="28" y2="40" stroke="#1e293b" stroke-width="1"/>
        <line x1="10" y1="90" x2="28" y2="80" stroke="#1e293b" stroke-width="1"/>
        <line x1="10" y1="130" x2="28" y2="120" stroke="#1e293b" stroke-width="1"/>

        <!-- Front Door Face (facing aisle) -->
        <polygon points="35,0 135,0 135,280 35,280" fill="${rackBaseColor}" stroke="${brandColor}" stroke-width="1.2"/>

        <!-- Front Perforated Mesh Window -->
        <rect x="43" y="15" width="84" height="250" fill="url(#doorMesh)" stroke="#334155" stroke-width="0.8"/>

        <!-- Brand Emblem / Badge -->
        <rect x="65" y="6" width="40" height="6" fill="#0f172a" stroke="${brandColor}" stroke-width="0.6" rx="1"/>
        <text x="85" y="11" fill="${brandAccent}" font-size="5" font-weight="bold" text-anchor="middle">${brand.split(' ')[0].toUpperCase()}</text>

        <!-- Internal Server Units & Blinking Status LEDs -->
        <g filter="url(#ledGlow)">
          <circle cx="50" cy="40" r="1.5" fill="#10b981"/>
          <circle cx="55" cy="40" r="1" fill="#38bdf8"/>
          <circle cx="50" cy="70" r="1.5" fill="#10b981"/>
          <circle cx="50" cy="110" r="1.5" fill="#10b981"/>
          <circle cx="55" cy="110" r="1" fill="#f59e0b"/>
          <circle cx="50" cy="160" r="1.5" fill="#10b981"/>
          <circle cx="50" cy="210" r="1.5" fill="#10b981"/>
          <circle cx="55" cy="210" r="1" fill="#38bdf8"/>
        </g>

        <!-- Vertical PDU Strip Indicator (Cyan Neon) -->
        <line x1="125" y1="20" x2="125" y2="260" stroke="#00A3E0" stroke-width="1.5" stroke-opacity="0.8" filter="url(#ledGlow)"/>

        <!-- Rack Label Tag -->
        <rect x="60" y="270" width="50" height="12" fill="#090d16" stroke="#334155" stroke-width="0.6" rx="2"/>
        <text x="85" y="279" fill="#f8fafc" font-size="7" font-weight="bold" text-anchor="middle">RACK 01 [42U]</text>
      </g>

      <!-- Rack 2 & 3 (Deeper in row) -->
      <g transform="translate(250, 150) scale(0.92)">
        <polygon points="35,0 135,0 135,280 35,280" fill="${rackBaseColor}" stroke="${brandColor}" stroke-width="1"/>
        <rect x="43" y="15" width="84" height="250" fill="url(#doorMesh)" stroke="#334155" stroke-width="0.6"/>
        <line x1="125" y1="20" x2="125" y2="260" stroke="#00A3E0" stroke-width="1.5" stroke-opacity="0.7" filter="url(#ledGlow)"/>
        <text x="85" y="279" fill="#cbd5e1" font-size="7" text-anchor="middle">RACK 02</text>
      </g>

      <!-- InRow Cooling Unit 1 (Left Row End) -->
      <g transform="translate(345, 142) scale(0.85)">
        <rect x="0" y="0" width="50" height="280" fill="#082f49" stroke="#00A3E0" stroke-width="1.2" rx="2"/>
        <!-- Digital Display Screen -->
        <rect x="8" y="25" width="34" height="20" fill="#020617" stroke="#38bdf8" stroke-width="0.8" rx="1"/>
        <text x="25" y="38" fill="#38bdf8" font-size="7" font-weight="bold" text-anchor="middle" filter="url(#ledGlow)">21.8°C</text>
        <!-- InRow Fans View -->
        <circle cx="25" cy="90" r="16" fill="#0f172a" stroke="#0284c7" stroke-width="1"/>
        <circle cx="25" cy="150" r="16" fill="#0f172a" stroke="#0284c7" stroke-width="1"/>
        <circle cx="25" cy="210" r="16" fill="#0f172a" stroke="#0284c7" stroke-width="1"/>
        <text x="25" y="260" fill="#38bdf8" font-size="7" font-weight="bold" text-anchor="middle">InRow 1</text>
      </g>


      <!-- RIGHT ROW (Racks 5 to 8 + InRow 2) -->
      <!-- InRow Cooling Unit 2 (Right Row Background) -->
      <g transform="translate(565, 142) scale(0.85)">
        <rect x="0" y="0" width="50" height="280" fill="#082f49" stroke="#00A3E0" stroke-width="1.2" rx="2"/>
        <rect x="8" y="25" width="34" height="20" fill="#020617" stroke="#38bdf8" stroke-width="0.8" rx="1"/>
        <text x="25" y="38" fill="#38bdf8" font-size="7" font-weight="bold" text-anchor="middle" filter="url(#ledGlow)">21.8°C</text>
        <circle cx="25" cy="90" r="16" fill="#0f172a" stroke="#0284c7" stroke-width="1"/>
        <circle cx="25" cy="150" r="16" fill="#0f172a" stroke="#0284c7" stroke-width="1"/>
        <circle cx="25" cy="210" r="16" fill="#0f172a" stroke="#0284c7" stroke-width="1"/>
        <text x="25" y="260" fill="#38bdf8" font-size="7" font-weight="bold" text-anchor="middle">InRow 2</text>
      </g>

      <!-- Rack 6 & 7 (Right Row Middle) -->
      <g transform="translate(625, 150) scale(0.92)">
        <polygon points="0,0 100,0 100,280 0,280" fill="${rackBaseColor}" stroke="${brandColor}" stroke-width="1"/>
        <rect x="8" y="15" width="84" height="250" fill="url(#doorMesh)" stroke="#334155" stroke-width="0.6"/>
        <line x1="8" y1="20" x2="8" y2="260" stroke="#10b981" stroke-width="1.5" stroke-opacity="0.7" filter="url(#ledGlow)"/>
        <text x="50" y="279" fill="#cbd5e1" font-size="7" text-anchor="middle">RACK 06</text>
      </g>

      <!-- Rack 8 (Foreground Right) -->
      <g transform="translate(730, 160)">
        <!-- Shadow -->
        <polygon points="0,290 120,290 150,330 20,330" fill="#000000" opacity="0.6"/>

        <!-- Front Door Face -->
        <polygon points="0,0 100,0 100,280 0,280" fill="${rackBaseColor}" stroke="${brandColor}" stroke-width="1.2"/>
        <rect x="8" y="15" width="84" height="250" fill="url(#doorMesh)" stroke="#334155" stroke-width="0.8"/>

        <!-- Right Side Face -->
        <polygon points="100,0 135,20 135,290 100,280" fill="#060911" stroke="#1e293b" stroke-width="1"/>
        <line x1="108" y1="40" x2="128" y2="50" stroke="#1e293b" stroke-width="1"/>
        <line x1="108" y1="80" x2="128" y2="90" stroke="#1e293b" stroke-width="1"/>
        <line x1="108" y1="120" x2="128" y2="130" stroke="#1e293b" stroke-width="1"/>

        <!-- Brand Emblem -->
        <rect x="30" y="6" width="40" height="6" fill="#0f172a" stroke="${brandColor}" stroke-width="0.6" rx="1"/>
        <text x="50" y="11" fill="${brandAccent}" font-size="5" font-weight="bold" text-anchor="middle">${brand.split(' ')[0].toUpperCase()}</text>

        <!-- Internal Server LEDs (Emerald Route B) -->
        <g filter="url(#ledGlow)">
          <circle cx="85" cy="40" r="1.5" fill="#10b981"/>
          <circle cx="90" cy="40" r="1" fill="#38bdf8"/>
          <circle cx="85" cy="70" r="1.5" fill="#10b981"/>
          <circle cx="85" cy="120" r="1.5" fill="#10b981"/>
          <circle cx="85" cy="170" r="1.5" fill="#10b981"/>
          <circle cx="90" cy="170" r="1" fill="#f59e0b"/>
          <circle cx="85" cy="220" r="1.5" fill="#10b981"/>
        </g>

        <!-- PDU B Vertical Strip Indicator (Emerald Neon) -->
        <line x1="8" y1="20" x2="8" y2="260" stroke="#10b981" stroke-width="1.5" stroke-opacity="0.8" filter="url(#ledGlow)"/>

        <!-- Rack Label Tag -->
        <rect x="25" y="270" width="50" height="12" fill="#090d16" stroke="#334155" stroke-width="0.6" rx="2"/>
        <text x="50" y="279" fill="#f8fafc" font-size="7" font-weight="bold" text-anchor="middle">RACK 08 [42U]</text>
      </g>

      <!-- 4. COLD AISLE CONTAINMENT CEILING & SLIDING END DOORS (CENTER AISLE) -->
      <!-- Ceiling Containment Glass Panels -->
      <polygon points="275,160 730,160 690,140 310,140" fill="url(#glassRoof)" stroke="#38bdf8" stroke-width="1.5"/>
      <line x1="480" y1="160" x2="490" y2="140" stroke="#bae6fd" stroke-width="1.2"/>
      <line x1="530" y1="160" x2="540" y2="140" stroke="#bae6fd" stroke-width="1.2"/>

      <!-- Ambient Cold Aisle Blue Glow -->
      <polygon points="275,160 730,160 730,440 275,440" fill="#0284c7" opacity="0.08" filter="url(#ambientNeon)"/>

      <!-- Center Cold Aisle Floor Reflection Gleam -->
      <polygon points="380,440 620,440 650,560 350,560" fill="url(#glassRoof)" opacity="0.15"/>

      <!-- Sliding Glass Doors (End of Row Containment) -->
      <g transform="translate(420, 180)">
        <!-- Door Frame -->
        <rect x="0" y="0" width="160" height="260" fill="none" stroke="#00A3E0" stroke-width="2" rx="3"/>
        <rect x="5" y="5" width="72" height="250" fill="#0284c7" fill-opacity="0.15" stroke="#38bdf8" stroke-width="1"/>
        <rect x="83" y="5" width="72" height="250" fill="#0284c7" fill-opacity="0.15" stroke="#38bdf8" stroke-width="1"/>
        <!-- Stainless Steel Handles -->
        <line x1="72" y1="120" x2="72" y2="160" stroke="#f8fafc" stroke-width="2.5" stroke-linecap="round"/>
        <line x1="88" y1="120" x2="88" y2="160" stroke="#f8fafc" stroke-width="2.5" stroke-linecap="round"/>
        <!-- Containment Sign -->
        <rect x="35" y="15" width="90" height="18" fill="#020617" stroke="#38bdf8" stroke-width="0.8" rx="2"/>
        <text x="80" y="27" fill="#38bdf8" font-size="8" font-weight="bold" text-anchor="middle">❄ PASILLO FRÍO</text>
      </g>

      <!-- 5. PHOTOREALISTIC OVERLAYS, WATERMARK & MTNET STUDIO BANNER -->
      <!-- MTNet Top Left Studio Stamp -->
      <g transform="translate(25, 25)">
        <rect width="260" height="48" fill="#030712" fill-opacity="0.85" stroke="#1e293b" stroke-width="1" rx="4"/>
        <text x="14" y="20" fill="#ffffff" font-size="12" font-weight="900">MT<tspan fill="#00A3E0">Net</tspan> <tspan fill="#f59e0b" font-size="10">STUDIO 3D</tspan></text>
        <text x="14" y="36" fill="#94a3b8" font-size="8">${clientName} • ${projectName}</text>
      </g>

      <!-- Specification Watermark Badge Bottom Right -->
      <g transform="translate(710, 520)">
        <rect width="265" height="55" fill="#030712" fill-opacity="0.9" stroke="#334155" stroke-width="1" rx="4"/>
        <text x="14" y="18" fill="#f8fafc" font-size="9" font-weight="bold">RENDER NANO BANANA v2.5</text>
        <text x="14" y="32" fill="#38bdf8" font-size="8">Equipamiento: ${brandTitle}</text>
        <text x="14" y="45" fill="#94a3b8" font-size="7.5">Contención ${aisleType === 'cold' ? 'Pasillo Frío' : 'Pasillo Caliente'} • 2N (${upsKw}kW)</text>
      </g>
    </svg>
  `;

  container.innerHTML = svg;

  // Enable download button
  const btnDownload = document.getElementById('btnDownloadRender');
  if (btnDownload) {
    btnDownload.style.display = 'inline-block';
    btnDownload.onclick = () => {
      const svgElement = document.getElementById('nanoBananaSvg');
      if (!svgElement) return;
      const svgData = new XMLSerializer().serializeToString(svgElement);
      const canvas = document.createElement('canvas');
      canvas.width = 1600;
      canvas.height = 960;
      const ctx = canvas.getContext('2d');
      const img = new Image();
      img.onload = () => {
        ctx.drawImage(img, 0, 0, 1600, 960);
        const a = document.createElement('a');
        a.download = `MTNet_Render_3D_${brand.replace(/\s+/g, '_')}.png`;
        a.href = canvas.toDataURL('image/png');
        a.click();
      };
      img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svgData)));
    };
  }
}
