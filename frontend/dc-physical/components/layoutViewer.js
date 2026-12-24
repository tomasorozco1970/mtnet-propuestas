// Interactive Architectural 2D Layout Visualizer for Data Center Room (Plano CAD Hiperrealista)
// Losetas técnicas de 600x600mm, patrones de perforación para pasillo frío/caliente, racks detallados según fabricante,
// unidades InRow con vectores de flujo térmico, equipos eléctricos orientados al pasillo y charolas aéreas.

import { computeRoomLayout } from '../engine/roomLayout.js';

function renderElectricalCabinet2D(item, scale, kind, toX, toY) {
  const bw = item.w * scale;
  const bh = item.d * scale;
  const facing = item.facing || "+y";
  const titleText = item.shortLabel || item.label;
  const isHorizFacing = facing === "+x" || facing === "-x";
  const availTextW = Math.max(20, (isHorizFacing ? bw - 13 : bw - 6));
  const titleFont = Math.min(7.4, Math.max(4.8, availTextW / (titleText.length * 0.62)));
  const subFont = Math.min(6.4, Math.max(4.4, availTextW / (Math.max(item.line2.length, item.line3.length) * 0.62)));

  const bezelSize = 7;
  const ledColors = kind === "ups"
    ? ["#ffffff", item.ledColor || "#38bdf8", "#10b981"]
    : ["#10b981", "#38bdf8", "#fef08a"];
  const subColor = kind === "ups" ? (item.ledColor || "#38bdf8") : "#fbbf24";

  let bezelSvg = "";
  let rearSvg = "";
  let arrowSvg = "";
  let cx = bw / 2;
  let y1, y2, y3;

  if (facing === "+y") {
    // Front faces DOWN (+y) toward cold aisle / room
    bezelSvg = `
      <rect x="2" y="${bh - bezelSize - 2}" width="${bw - 4}" height="${bezelSize}" fill="${item.fillTop}" rx="1"/>
      <circle cx="${bw - 17}" cy="${bh - bezelSize / 2 - 2}" r="1.3" fill="${ledColors[0]}" opacity="0.9"/>
      <circle cx="${bw - 12}" cy="${bh - bezelSize / 2 - 2}" r="1.3" fill="${ledColors[1]}"/>
      <circle cx="${bw - 7}" cy="${bh - bezelSize / 2 - 2}" r="1.3" fill="${ledColors[2]}"/>
    `;
    rearSvg = `<line x1="4" y1="3" x2="${bw - 4}" y2="3" stroke="#475569" stroke-width="1.2" stroke-dasharray="3,2"/>`;
    arrowSvg = `<polygon points="${bw / 2 - 4},${bh + 1} ${bw / 2 + 4},${bh + 1} ${bw / 2},${bh + 5}" fill="${item.color}"/>`;
    y1 = bh * 0.29;
    y2 = bh * 0.50;
    y3 = bh * 0.70;
  } else if (facing === "-y") {
    // Front faces UP (-y) toward cold aisle / room (180 deg rotated in lower row)
    bezelSvg = `
      <rect x="2" y="2" width="${bw - 4}" height="${bezelSize}" fill="${item.fillTop}" rx="1"/>
      <circle cx="${bw - 17}" cy="${2 + bezelSize / 2}" r="1.3" fill="${ledColors[0]}" opacity="0.9"/>
      <circle cx="${bw - 12}" cy="${2 + bezelSize / 2}" r="1.3" fill="${ledColors[1]}"/>
      <circle cx="${bw - 7}" cy="${2 + bezelSize / 2}" r="1.3" fill="${ledColors[2]}"/>
    `;
    rearSvg = `<line x1="4" y1="${bh - 3}" x2="${bw - 4}" y2="${bh - 3}" stroke="#475569" stroke-width="1.2" stroke-dasharray="3,2"/>`;
    arrowSvg = `<polygon points="${bw / 2 - 4},-1 ${bw / 2 + 4},-1 ${bw / 2},-5" fill="${item.color}"/>`;
    y1 = bh * 0.43;
    y2 = bh * 0.64;
    y3 = bh * 0.84;
  } else if (facing === "+x") {
    // Left perimeter wall: front faces RIGHT (+x) into room
    bezelSvg = `
      <rect x="${bw - bezelSize - 2}" y="2" width="${bezelSize}" height="${bh - 4}" fill="${item.fillTop}" rx="1"/>
      <circle cx="${bw - bezelSize / 2 - 2}" cy="7" r="1.3" fill="${ledColors[0]}" opacity="0.9"/>
      <circle cx="${bw - bezelSize / 2 - 2}" cy="12" r="1.3" fill="${ledColors[1]}"/>
      <circle cx="${bw - bezelSize / 2 - 2}" cy="17" r="1.3" fill="${ledColors[2]}"/>
    `;
    rearSvg = `<line x1="3" y1="4" x2="3" y2="${bh - 4}" stroke="#475569" stroke-width="1.2" stroke-dasharray="3,2"/>`;
    arrowSvg = `<polygon points="${bw + 1},${bh / 2 - 4} ${bw + 1},${bh / 2 + 4} ${bw + 5},${bh / 2}" fill="${item.color}"/>`;
    cx = (bw - bezelSize - 2) / 2;
    y1 = bh * 0.34;
    y2 = bh * 0.56;
    y3 = bh * 0.78;
  } else {
    // Right perimeter wall: front faces LEFT (-x) into room
    bezelSvg = `
      <rect x="2" y="2" width="${bezelSize}" height="${bh - 4}" fill="${item.fillTop}" rx="1"/>
      <circle cx="${2 + bezelSize / 2}" cy="7" r="1.3" fill="${ledColors[0]}" opacity="0.9"/>
      <circle cx="${2 + bezelSize / 2}" cy="12" r="1.3" fill="${ledColors[1]}"/>
      <circle cx="${2 + bezelSize / 2}" cy="17" r="1.3" fill="${ledColors[2]}"/>
    `;
    rearSvg = `<line x1="${bw - 3}" y1="4" x2="${bw - 3}" y2="${bh - 4}" stroke="#475569" stroke-width="1.2" stroke-dasharray="3,2"/>`;
    arrowSvg = `<polygon points="-1,${bh / 2 - 4} -1,${bh / 2 + 4} -5,${bh / 2}" fill="${item.color}"/>`;
    cx = 2 + bezelSize + (bw - bezelSize - 2) / 2;
    y1 = bh * 0.34;
    y2 = bh * 0.56;
    y3 = bh * 0.78;
  }

  return `
    <g class="draggable-eq" data-eq="${item.id}" transform="translate(${toX(item.x)}, ${toY(item.y)})" style="cursor: grab;">
      <rect width="${bw}" height="${bh}" fill="#0f172a" stroke="${item.color}" stroke-width="1.35" rx="3"/>
      ${rearSvg}
      ${bezelSvg}
      ${arrowSvg}
      <text x="${cx}" y="${y1}" fill="#f8fafc" font-size="${titleFont.toFixed(1)}" font-weight="bold" text-anchor="middle">${titleText}</text>
      <text x="${cx}" y="${y2}" fill="${subColor}" font-size="${subFont.toFixed(1)}" text-anchor="middle">${item.line2}</text>
      <text x="${cx}" y="${y3}" fill="#94a3b8" font-size="${Math.min(6.0, subFont).toFixed(1)}" text-anchor="middle">${item.line3}</text>
      <title>Arrastra con el ratón para reubicar ${item.label}</title>
    </g>
  `;
}

export function renderRoomLayoutSVG(containerId, state) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const layout = computeRoomLayout(state);
  const {
    roomL, roomW, rackWidthM, rackDepthM, rackHeightU, kwPerRack,
    aisleWidthM, aisleY1, aisleY2,
    hasColdAisle, hasHotAisle, hasContainment,
    containmentStartX, containmentEndX, containmentLen,
    containmentBlankingPanels,
    door, inRows, racks, electrical, trays
  } = layout;

  const brand = state.racks?.brandPreference || "Schneider Electric";

  // SVG dimensions & scaling
  const svgWidth = 860;
  const svgHeight = 560;
  const padding = 55;

  const scaleX = (svgWidth - padding * 2) / roomL;
  const scaleY = (svgHeight - padding * 2) / roomW;
  const scale = Math.min(scaleX, scaleY);

  const drawL = roomL * scale;
  const drawW = roomW * scale;
  const offsetX = (svgWidth - drawL) / 2;
  const offsetY = (svgHeight - drawW) / 2 + 10;

  const toX = (x) => offsetX + x * scale;
  const toY = (y) => offsetY + y * scale;

  // Determine brand aesthetics
  let brandColor = "#00A3E0";
  let brandAccent = "#38bdf8";
  let brandName = "Schneider Electric NetShelter SX";
  let rackFill = "#0d131f";

  if (brand.toLowerCase().includes("vertiv")) {
    brandColor = "#f97316";
    brandAccent = "#fb923c";
    brandName = "Vertiv VR Rack";
    rackFill = "#141419";
  } else if (brand.toLowerCase().includes("cpi")) {
    brandColor = "#10b981";
    brandAccent = "#34d399";
    brandName = "CPI ZetaFrame";
    rackFill = "#0f1720";
  }

  let svgContent = `
    <svg viewBox="0 0 ${svgWidth} ${svgHeight}" class="w-full h-auto select-none" style="background: #020617; border-radius: 8px; font-family: 'JetBrains Mono', -apple-system, BlinkMacSystemFont, monospace;">
      <defs>
        <!-- 600x600 mm Raised Floor Grid (Losetas Técnicas) -->
        <pattern id="floorTile600" width="${scale * 0.6}" height="${scale * 0.6}" patternUnits="userSpaceOnUse">
          <rect width="${scale * 0.6}" height="${scale * 0.6}" fill="#0b1120" stroke="#172554" stroke-width="0.5"/>
          <circle cx="${scale * 0.6}" cy="${scale * 0.6}" r="1" fill="#1e3a8a"/>
        </pattern>

        <!-- Perforated Floor Tile Pattern (Airflow Plenums) -->
        <pattern id="perforatedTile" width="${scale * 0.6}" height="${scale * 0.6}" patternUnits="userSpaceOnUse">
          <rect width="${scale * 0.6}" height="${scale * 0.6}" fill="#082f49" stroke="#0284c7" stroke-width="0.6"/>
          <circle cx="${scale * 0.15}" cy="${scale * 0.15}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.30}" cy="${scale * 0.15}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.45}" cy="${scale * 0.15}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.15}" cy="${scale * 0.30}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.30}" cy="${scale * 0.30}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.45}" cy="${scale * 0.30}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.15}" cy="${scale * 0.45}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.30}" cy="${scale * 0.45}" r="1.2" fill="#38bdf8"/>
          <circle cx="${scale * 0.45}" cy="${scale * 0.45}" r="1.2" fill="#38bdf8"/>
        </pattern>

        <!-- Wall Hatch Pattern -->
        <pattern id="wallHatch" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
          <line x1="0" y1="0" x2="0" y2="8" stroke="#334155" stroke-width="1.2" />
        </pattern>

        <!-- Mesh Pattern for Rack Doors -->
        <pattern id="rackDoorMesh" width="4" height="4" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="0.8" fill="#475569"/>
        </pattern>

        <!-- Cold Aisle Airflow Gradient -->
        <linearGradient id="coldFlowGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#0284c7" stop-opacity="0.35"/>
          <stop offset="50%" stop-color="#0ea5e9" stop-opacity="0.5"/>
          <stop offset="100%" stop-color="#0284c7" stop-opacity="0.35"/>
        </linearGradient>

        <!-- Hot Aisle Airflow Gradient -->
        <linearGradient id="hotFlowGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#c2410c" stop-opacity="0.30"/>
          <stop offset="50%" stop-color="#f97316" stop-opacity="0.42"/>
          <stop offset="100%" stop-color="#c2410c" stop-opacity="0.30"/>
        </linearGradient>

        <!-- Arrow Markers for HVAC Vectors -->
        <marker id="coldArrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="4" markerHeight="4" orient="auto-start-reverse">
          <path d="M 0 1 L 9 5 L 0 9 z" fill="#38bdf8"/>
        </marker>
        <marker id="hotArrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="4" markerHeight="4" orient="auto-start-reverse">
          <path d="M 0 1 L 9 5 L 0 9 z" fill="#f97316"/>
        </marker>
      </defs>

      <!-- 1. Architectural Floor Grid (Raised Floor 600x600mm) -->
      <rect x="${toX(0)}" y="${toY(0)}" width="${drawL}" height="${drawW}" fill="url(#floorTile600)" />

      <!-- 2. Architectural Walls with Hatch Thickness -->
      <rect x="${toX(0) - 8}" y="${toY(0) - 8}" width="${drawL + 16}" height="${drawW + 16}"
            fill="none" stroke="url(#wallHatch)" stroke-width="8" />
      <rect x="${toX(0) - 8}" y="${toY(0) - 8}" width="${drawL + 16}" height="${drawW + 16}"
            fill="none" stroke="#475569" stroke-width="1" />
      <rect x="${toX(0)}" y="${toY(0)}" width="${drawL}" height="${drawW}"
            fill="none" stroke="#64748b" stroke-width="1.2" />

      <!-- 3. Architectural Dimension Lines (Cotas CAD con ticks a 45°) -->
      <g stroke="#94a3b8" stroke-width="1">
        <line x1="${toX(0)}" y1="${toY(0) - 26}" x2="${toX(roomL)}" y2="${toY(0) - 26}" />
        <line x1="${toX(0) - 4}" y1="${toY(0) - 22}" x2="${toX(0) + 4}" y2="${toY(0) - 30}" stroke="#38bdf8" stroke-width="1.5"/>
        <line x1="${toX(roomL) - 4}" y1="${toY(0) - 22}" x2="${toX(roomL) + 4}" y2="${toY(0) - 30}" stroke="#38bdf8" stroke-width="1.5"/>
        <line x1="${toX(0)}" y1="${toY(0) - 32}" x2="${toX(0)}" y2="${toY(0) - 6}" stroke-dasharray="2,2" stroke-width="0.6"/>
        <line x1="${toX(roomL)}" y1="${toY(0) - 32}" x2="${toX(roomL)}" y2="${toY(0) - 6}" stroke-dasharray="2,2" stroke-width="0.6"/>

        <line x1="${toX(roomL) + 26}" y1="${toY(0)}" x2="${toX(roomL) + 26}" y2="${toY(roomW)}" />
        <line x1="${toX(roomL) + 22}" y1="${toY(0) - 4}" x2="${toX(roomL) + 30}" y2="${toY(0) + 4}" stroke="#38bdf8" stroke-width="1.5"/>
        <line x1="${toX(roomL) + 22}" y1="${toY(roomW) - 4}" x2="${toX(roomL) + 30}" y2="${toY(roomW) + 4}" stroke="#38bdf8" stroke-width="1.5"/>
        <line x1="${toX(roomL) + 6}" y1="${toY(0)}" x2="${toX(roomL) + 32}" y2="${toY(0)}" stroke-dasharray="2,2" stroke-width="0.6"/>
        <line x1="${toX(roomL) + 6}" y1="${toY(roomW)}" x2="${toX(roomL) + 32}" y2="${toY(roomW)}" stroke-dasharray="2,2" stroke-width="0.6"/>
      </g>

      <!-- Dimension Labels in CAD Style -->
      <rect x="${toX(roomL / 2) - 45}" y="${toY(0) - 34}" width="90" height="16" fill="#020617" rx="2"/>
      <text x="${toX(roomL / 2)}" y="${toY(0) - 22}" fill="#38bdf8" font-size="10.5" font-weight="bold" text-anchor="middle" letter-spacing="0.05em">
        LARGO: ${roomL.toFixed(2)} m
      </text>

      <rect x="${toX(roomL) + 18}" y="${toY(roomW / 2) - 8}" width="90" height="16" fill="#020617" rx="2" transform="rotate(90 ${toX(roomL) + 26} ${toY(roomW / 2)})"/>
      <text x="${toX(roomL) + 26}" y="${toY(roomW / 2) + 3}" fill="#38bdf8" font-size="10.5" font-weight="bold" text-anchor="middle" transform="rotate(90 ${toX(roomL) + 26} ${toY(roomW / 2)})" letter-spacing="0.05em">
        ANCHO: ${roomW.toFixed(2)} m
      </text>

      <!-- 4. Architectural Access Door (exact doorWidthCm scale) -->
      <g>
        <rect x="${toX(0) - 9}" y="${toY(door.y)}" width="10" height="${door.widthM * scale}" fill="#020617" />
        <path d="M ${toX(door.widthM)} ${toY(door.y)} A ${door.widthM * scale} ${door.widthM * scale} 0 0 1 ${toX(0)} ${toY(door.y + door.widthM)}"
              fill="none" stroke="#f59e0b" stroke-width="1" stroke-dasharray="2,2"/>
        <line x1="${toX(0)}" y1="${toY(door.y)}" x2="${toX(door.widthM)}" y2="${toY(door.y)}" stroke="#f59e0b" stroke-width="2.5"/>
        <circle cx="${toX(door.widthM * 0.85)}" cy="${toY(door.y)}" r="2" fill="#ffffff"/>
        <rect x="${Math.max(toX(0) + 2, toX(door.widthM * 0.5) - 39)}" y="${toY(door.y + door.widthM * 0.48) - 6.5}" width="78" height="13" fill="#020617" fill-opacity="0.92" stroke="#f59e0b" stroke-width="0.6" rx="2"/>
        <text x="${Math.max(toX(0) + 41, toX(door.widthM * 0.5))}" y="${toY(door.y + door.widthM * 0.48) + 2.8}" fill="#fbbf24" font-size="7.4" font-weight="bold" text-anchor="middle">
          ACCESO (${door.widthCm} cm)
        </text>
      </g>
  `;

  // 5. Aisle Containment & Airflow Plenum (aligned strictly to containmentStartX..containmentEndX)
  if (hasContainment && layout.row2Count > 0) {
    const aisleStroke = hasColdAisle ? "#0284c7" : "#ea580c";
    const aisleAccent = hasColdAisle ? "#38bdf8" : "#fb923c";
    const aisleGrad = hasColdAisle ? "url(#coldFlowGrad)" : "url(#hotFlowGrad)";
    const aisleBaseFill = hasColdAisle ? "url(#perforatedTile)" : "#2a1205";
    const arrowMarker = hasColdAisle ? "url(#coldArrow)" : "url(#hotArrow)";
    const aislePxW = containmentLen * scale;
    const maxPillW = Math.max(54, aislePxW - 10);
    let aisleTitle = hasColdAisle
      ? `❄ PASILLO FRÍO CONFINADO (${aisleWidthM.toFixed(2)} m)`
      : `🔥 PASILLO CALIENTE CONFINADO (${aisleWidthM.toFixed(2)} m)`;
    let pillFontSize = 8.2;
    if (maxPillW < 192) {
      aisleTitle = hasColdAisle ? `❄ PASILLO FRÍO (${aisleWidthM.toFixed(2)} m)` : `🔥 PASILLO CALIENTE (${aisleWidthM.toFixed(2)} m)`;
      pillFontSize = 7.4;
    }
    if (maxPillW < 126) {
      aisleTitle = hasColdAisle ? `❄ FRÍO ${aisleWidthM.toFixed(1)}m` : `🔥 CALIENTE ${aisleWidthM.toFixed(1)}m`;
      pillFontSize = 6.8;
    }
    const pillW = Math.min(maxPillW, Math.max(54, Math.round(aisleTitle.length * (pillFontSize * 0.64) + 14)));

    const vectorFractions = containmentLen > 3.6 ? [0.10, 0.30, 0.70, 0.90] : [0.14, 0.86];
    let vectorLines = "";
    for (const frac of vectorFractions) {
      const vx = toX(containmentStartX + containmentLen * frac);
      vectorLines += `
        <line x1="${vx}" y1="${toY(aisleY1 + aisleWidthM * 0.40)}" x2="${vx}" y2="${toY(aisleY1 + 0.08)}" />
        <line x1="${vx}" y1="${toY(aisleY1 + aisleWidthM * 0.60)}" x2="${vx}" y2="${toY(aisleY2 - 0.08)}" />
      `;
    }

    let blankingSvg = "";
    for (const panel of containmentBlankingPanels) {
      const px1 = toX(panel.x1);
      const pw = Math.max(2, toX(panel.x2) - px1);
      const py = panel.row === 1 ? (toY(panel.y) - 6) : toY(panel.y);
      blankingSvg += `
        <rect x="${px1}" y="${py}" width="${pw}" height="6" fill="#0c4a6e" stroke="${aisleAccent}" stroke-width="1.1"/>
        <line x1="${px1}" y1="${py + 3}" x2="${px1 + pw}" y2="${py + 3}" stroke="${aisleAccent}" stroke-width="0.9" stroke-dasharray="3,2"/>
      `;
      if (pw >= 48) {
        const tagY = panel.row === 1 ? py - 3 : py + 13;
        blankingSvg += `
          <text x="${px1 + pw / 2}" y="${tagY}" fill="${aisleAccent}" font-size="6.0" font-weight="bold" text-anchor="middle">
            PANEL CIEGO
          </text>
        `;
      }
    }

    svgContent += `
      <rect x="${toX(containmentStartX)}" y="${toY(aisleY1)}"
            width="${aislePxW}" height="${aisleWidthM * scale}"
            fill="${aisleBaseFill}" stroke="${aisleStroke}" stroke-width="1" />
      <rect x="${toX(containmentStartX)}" y="${toY(aisleY1)}"
            width="${aislePxW}" height="${aisleWidthM * scale}"
            fill="${aisleGrad}" />
      ${blankingSvg}

      <!-- Sliding Glass End Doors at Exact Containment Boundaries -->
      <line x1="${toX(containmentStartX)}" y1="${toY(aisleY1)}" x2="${toX(containmentStartX)}" y2="${toY(aisleY2)}" stroke="${aisleAccent}" stroke-width="2.5"/>
      <circle cx="${toX(containmentStartX)}" cy="${toY(aisleY1 + aisleWidthM / 2)}" r="3" fill="#ffffff" stroke="${aisleStroke}" stroke-width="1"/>

      <line x1="${toX(containmentEndX)}" y1="${toY(aisleY1)}" x2="${toX(containmentEndX)}" y2="${toY(aisleY2)}" stroke="${aisleAccent}" stroke-width="2.5"/>
      <circle cx="${toX(containmentEndX)}" cy="${toY(aisleY1 + aisleWidthM / 2)}" r="3" fill="#ffffff" stroke="${aisleStroke}" stroke-width="1"/>

      <!-- Airflow Vectors (clear of central label pill) -->
      <g stroke="${aisleAccent}" stroke-width="1.2" marker-end="${arrowMarker}">
        ${vectorLines}
      </g>

      <!-- Containment Label -->
      <rect x="${toX(containmentStartX + containmentLen / 2) - pillW / 2}" y="${toY(aisleY1 + aisleWidthM / 2) - 9}" width="${pillW}" height="18" fill="#020617" fill-opacity="0.94" stroke="${aisleStroke}" stroke-width="0.8" rx="3"/>
      <text x="${toX(containmentStartX + containmentLen / 2)}" y="${toY(aisleY1 + aisleWidthM / 2) + 3}"
            fill="${aisleAccent}" font-size="${pillFontSize}" font-weight="bold" text-anchor="middle" letter-spacing="0.03em">
        ${aisleTitle}
      </text>
    `;
  }

  // 6. Draw InRow Units & Racks (Body first, then Overhead Trays, then Labels)
  let rackBodiesSvg = "";
  let rackLabelsSvg = "";

  for (const unit of inRows) {
    const ux = toX(unit.x);
    const uy = toY(unit.y);
    const uw = unit.w * scale;
    const ud = unit.d * scale;
    const isDown = unit.facingAisle === "+y";
    const dischargeY = isDown ? (uy + ud - 5) : uy;
    const inRowPillLen = Math.min(62, Math.max(24, ud - 4));
    const inRowText = inRowPillLen < 54 ? `InRow ${unit.row}` : unit.label;
    const inRowFont = Math.min(7.0, Math.max(5.2, (inRowPillLen - 6) / (inRowText.length * 0.58)));
    const flowTri = isDown
      ? `<polygon points="${ux + uw / 2 - 3},${uy + ud + 1} ${ux + uw / 2 + 3},${uy + ud + 1} ${ux + uw / 2},${uy + ud + 5}" fill="#38bdf8"/>`
      : `<polygon points="${ux + uw / 2 - 3},${uy - 1} ${ux + uw / 2 + 3},${uy - 1} ${ux + uw / 2},${uy - 5}" fill="#38bdf8"/>`;

    rackBodiesSvg += `
      <g>
        <rect x="${ux}" y="${uy}" width="${uw}" height="${ud}" fill="#082f49" stroke="#00A3E0" stroke-width="1.2" rx="2"/>
        <circle cx="${ux + uw / 2}" cy="${uy + ud * 0.28}" r="${uw * 0.34}" fill="#0f172a" stroke="#38bdf8" stroke-width="0.8"/>
        <circle cx="${ux + uw / 2}" cy="${uy + ud * 0.72}" r="${uw * 0.34}" fill="#0f172a" stroke="#38bdf8" stroke-width="0.8"/>
        <rect x="${ux + 2}" y="${dischargeY}" width="${uw - 4}" height="5" fill="#38bdf8"/>
        ${flowTri}
      </g>
    `;
    rackLabelsSvg += `
      <g transform="rotate(90 ${ux + uw / 2} ${uy + ud / 2})">
        <rect x="${ux + uw / 2 - inRowPillLen / 2}" y="${uy + ud / 2 - 5.5}" width="${inRowPillLen}" height="11" fill="#082f49" fill-opacity="0.92" rx="2"/>
        <text x="${ux + uw / 2}" y="${uy + ud / 2 + 2.4}" fill="#ffffff" font-size="${inRowFont.toFixed(1)}" font-weight="bold" text-anchor="middle">
          ${inRowText}
        </text>
      </g>
    `;
  }

  for (const r of racks) {
    const rx = toX(r.x);
    const ry = toY(r.y);
    const rW = r.w * scale;
    const rD = r.d * scale;
    const isFacingDown = r.facingAisle === "+y";
    const frontY = isFacingDown ? (ry + rD - 6) : ry;
    const rearY = isFacingDown ? ry : (ry + rD - 6);
    const accentLineY = isFacingDown ? (ry + rD - 8) : (ry + 8);
    const tagW = Math.max(20, rW - 4);
    const tagTitleFont = Math.min(7.6, Math.max(5.0, (tagW - 4) / 4.8));
    const tagSubFont = Math.min(6.2, Math.max(4.5, tagTitleFont * 0.82));

    rackBodiesSvg += `
      <g>
        <rect x="${rx}" y="${ry}" width="${rW}" height="${rD}" fill="${rackFill}" stroke="${brandColor}" stroke-width="1" rx="2"/>
        <rect x="${rx + 3}" y="${ry + 7}" width="${rW - 6}" height="${rD - 14}" fill="#050811" stroke="#334155" stroke-width="0.6"/>
        <rect x="${rx + 2}" y="${frontY}" width="${rW - 4}" height="6" fill="#1e293b" stroke="${brandAccent}" stroke-width="0.8"/>
        <rect x="${rx + 3}" y="${frontY + 1}" width="${rW - 6}" height="4" fill="url(#rackDoorMesh)"/>
        <rect x="${rx + 2}" y="${rearY}" width="${rW - 4}" height="6" fill="#0f172a" stroke="#64748b" stroke-width="0.8"/>
        <line x1="${rx + rW / 2}" y1="${rearY}" x2="${rx + rW / 2}" y2="${rearY + 6}" stroke="#94a3b8" stroke-width="0.8"/>
        <line x1="${rx + 4}" y1="${accentLineY}" x2="${rx + rW - 4}" y2="${accentLineY}" stroke="${brandColor}" stroke-width="1"/>
      </g>
    `;

    rackLabelsSvg += `
      <g>
        <rect x="${rx + (rW - tagW) / 2}" y="${ry + rD / 2 - 14}" width="${tagW}" height="28" fill="#050811" fill-opacity="0.88" rx="2"/>
        <text x="${rx + rW / 2}" y="${ry + rD / 2 - 4}" fill="#f8fafc" font-size="${tagTitleFont.toFixed(1)}" font-weight="bold" text-anchor="middle">
          RACK ${r.num}
        </text>
        <text x="${rx + rW / 2}" y="${ry + rD / 2 + 5}" fill="#94a3b8" font-size="${tagSubFont.toFixed(1)}" text-anchor="middle">
          ${rackHeightU}U
        </text>
        <text x="${rx + rW / 2}" y="${ry + rD / 2 + 13}" fill="#38bdf8" font-size="${tagSubFont.toFixed(1)}" text-anchor="middle">
          ${kwPerRack.toFixed(1)} kW
        </text>
      </g>
    `;
  }

  svgContent += rackBodiesSvg;

  // 7. Overhead Wire-Mesh Cable Trays (Charola Malla Superior — sin barras amarillas)
  svgContent += `<g opacity="0.58">`;
  for (const t of trays) {
    const ty = toY(t.y);
    svgContent += `
      <line x1="${toX(t.x1)}" y1="${ty}" x2="${toX(t.x2)}" y2="${ty}" stroke="#64748b" stroke-width="1.6" stroke-dasharray="3,3"/>
    `;
  }
  svgContent += `</g>`;
  svgContent += rackLabelsSvg;

  // 8. UPS & Power Distribution Equipment (Draggable, oriented toward aisle or room)
  for (const ups of electrical.ups) {
    svgContent += renderElectricalCabinet2D(ups, scale, "ups", toX, toY);
  }

  for (const pdu of electrical.pdus) {
    svgContent += renderElectricalCabinet2D(pdu, scale, "pdu", toX, toY);
  }

  // Draggable Medium Wall-Mounted Electrical Panel (Tablero General AC)
  const tab = electrical.tablero;
  if (tab) {
    const tabPxW = Math.max(10, tab.w * scale);
    const tabPxD = Math.max(10, tab.d * scale);
    const pillW = 62;
    const pillH = 13;
    let lblX = tabPxW / 2 - pillW / 2;
    let lblY = tabPxD + 5;
    if (tab.wall === "bottom") {
      lblX = tabPxW / 2 - pillW / 2;
      lblY = -pillH - 5;
    } else if (tab.wall === "left") {
      lblX = tabPxW + 6;
      lblY = tabPxD / 2 - pillH / 2;
    } else if (tab.wall === "right") {
      lblX = -pillW - 6;
      lblY = tabPxD / 2 - pillH / 2;
    }
    const isHoriz = tabPxW >= tabPxD;
    const led1 = isHoriz ? [tabPxW - 14, tabPxD / 2] : [tabPxW / 2, 6];
    const led2 = isHoriz ? [tabPxW - 8, tabPxD / 2] : [tabPxW / 2, 11];

    svgContent += `
      <g class="draggable-eq" data-eq="tableroGeneral" transform="translate(${toX(tab.x)}, ${toY(tab.y)})" style="cursor: grab;">
        <rect width="${tabPxW}" height="${tabPxD}" fill="#1e293b" stroke="#94a3b8" stroke-width="1.3" rx="2"/>
        <polygon points="0,0 ${tabPxW},${tabPxD} 0,${tabPxD}" fill="#334155" opacity="0.8"/>
        <rect x="2" y="2" width="${Math.max(4, tabPxW - 4)}" height="${Math.max(4, tabPxD - 4)}" fill="none" stroke="#ef4444" stroke-width="0.9" rx="1"/>
        <circle cx="${led1[0]}" cy="${led1[1]}" r="1.4" fill="#fef08a"/>
        <circle cx="${led2[0]}" cy="${led2[1]}" r="1.4" fill="#10b981"/>
        <rect x="${lblX}" y="${lblY}" width="${pillW}" height="${pillH}" fill="#020617" fill-opacity="0.92" stroke="#ef4444" stroke-width="0.8" rx="2"/>
        <text x="${lblX + pillW / 2}" y="${lblY + 9.2}" fill="#fca5a5" font-size="7.2" font-weight="bold" text-anchor="middle">
          TABLERO AC
        </text>
        <title>Arrastra con el ratón para mover el Tablero General AC (Muro 0.60×0.25×0.85 m)</title>
      </g>
    `;
  }

  // 9. Architectural Legend & North Compass (outside room bounds so never overlaps cabinets)
  const compassX = toX(roomL) + 12;
  const compassY = Math.max(10, toY(0) - 44);
  const legendW = 760;
  const legendX = (svgWidth - legendW) / 2;
  const legendY = Math.min(svgHeight - 32, toY(roomW) + 20);

  svgContent += `
      <g transform="translate(${compassX}, ${compassY})">
        <circle cx="16" cy="16" r="14" fill="#0f172a" stroke="#334155" stroke-width="1"/>
        <polygon points="16,4 20,16 16,13 12,16" fill="#ef4444"/>
        <polygon points="16,28 20,16 16,13 12,16" fill="#64748b"/>
        <text x="16" y="2" fill="#ef4444" font-size="8" font-weight="bold" text-anchor="middle">N</text>
      </g>

      <g transform="translate(${legendX}, ${legendY})">
        <rect width="${legendW}" height="28" fill="#090d16" stroke="#1e293b" stroke-width="0.8" rx="2"/>
        <circle cx="14" cy="14" r="4" fill="${brandColor}"/>
        <text x="24" y="17" fill="#cbd5e1" font-size="8.2">Fabricante: <strong>${brandName}</strong></text>

        <rect x="275" y="8" width="12" height="12" fill="url(#perforatedTile)"/>
        <text x="293" y="17" fill="#cbd5e1" font-size="8.2">Loseta Perforada Pasillo Frío</text>

        <line x1="510" y1="14" x2="528" y2="14" stroke="#64748b" stroke-width="2" stroke-dasharray="3,2"/>
        <text x="536" y="17" fill="#cbd5e1" font-size="8.2">Charola Malla Aérea</text>
      </g>
    </svg>
  `;

  // Slim 2D interactive drag footer (main placement & rack toggles live in #layoutQuickToolbar for both 2D & 3D)
  const dragTip = tab
    ? `<strong>Tablero General AC</strong>, <strong>UPS</strong> o <strong>PDU Piso</strong>`
    : `<strong>UPS</strong> o <strong>PDU Piso</strong>`;
  const footerHtml = `
    <div style="display: flex; gap: 0.6rem; align-items: center; justify-content: space-between; margin-top: 0.65rem; padding: 0.45rem 0.8rem; background: #0b1120; border: 1px solid #1e293b; border-radius: 6px; font-size: 0.76rem; flex-wrap: wrap;">
      <span style="color: #38bdf8;">🖐️ <em>Haz clic y arrastra libremente ${dragTip} en el plano 2D para reubicarlos dentro de la sala. Los triángulos/franjas indican el frente de enfriamiento hacia el pasillo.</em></span>
      <button id="btnResetPositions" class="btn btn-sm btn-outline" style="padding: 0.22rem 0.6rem; font-size: 0.74rem; color: #94a3b8;" title="Restablecer coordenadas automáticas">🔄 Restablecer Coordenadas</button>
    </div>
  `;

  container.innerHTML = svgContent + footerHtml;

  const notifyStateChange = () => {
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('mtnet:state-updated'));
    }
  };

  document.getElementById('btnResetPositions')?.addEventListener('click', () => {
    state.electrical.positions = {};
    notifyStateChange();
    renderRoomLayoutSVG(containerId, state);
  });

  // Map current resolved equipment bounds for drag start & clamping
  const eqMap = new Map();
  if (electrical.tablero) eqMap.set('tableroGeneral', electrical.tablero);
  for (const u of electrical.ups) eqMap.set(u.id, u);
  for (const p of electrical.pdus) eqMap.set(p.id, p);

  // Setup Interactive Drag & Drop for Equipment Cabinets
  const svgEl = container.querySelector('svg');
  if (svgEl) {
    let activeDrag = null;
    let startMouseX = 0;
    let startMouseY = 0;
    let initialEqX = 0;
    let initialEqY = 0;

    const draggables = container.querySelectorAll('.draggable-eq');
    draggables.forEach(g => {
      g.addEventListener('pointerdown', (e) => {
        const eqId = g.getAttribute('data-eq');
        if (!eqId) return;
        const eqMeta = eqMap.get(eqId) || { x: 0.4, y: 1.0, w: 0.7, d: 0.8 };

        activeDrag = { g, eqId, w: eqMeta.w, d: eqMeta.d };
        g.setPointerCapture(e.pointerId);
        g.style.cursor = 'grabbing';
        g.style.opacity = '0.85';

        initialEqX = eqMeta.x;
        initialEqY = eqMeta.y;
        startMouseX = e.clientX;
        startMouseY = e.clientY;
        e.preventDefault();
      });

      g.addEventListener('pointermove', (e) => {
        if (!activeDrag || activeDrag.g !== g) return;

        // Account for responsive SVG viewBox scaling
        const ctm = svgEl.getScreenCTM();
        const pxScale = ctm ? ctm.a : 1;
        const deltaSvgX = (e.clientX - startMouseX) / pxScale;
        const deltaSvgY = (e.clientY - startMouseY) / pxScale;

        const deltaMetersX = deltaSvgX / scale;
        const deltaMetersY = deltaSvgY / scale;

        const margin = activeDrag.eqId === 'tableroGeneral' ? 0.0 : 0.05;
        const newX = Math.max(margin, Math.min(roomL - activeDrag.w - margin, initialEqX + deltaMetersX));
        const newY = Math.max(margin, Math.min(roomW - activeDrag.d - margin, initialEqY + deltaMetersY));

        activeDrag.newX = parseFloat(newX.toFixed(2));
        activeDrag.newY = parseFloat(newY.toFixed(2));

        g.setAttribute('transform', `translate(${toX(newX)}, ${toY(newY)})`);
      });

      const endDrag = (e) => {
        if (!activeDrag || activeDrag.g !== g) return;
        g.releasePointerCapture(e.pointerId);
        g.style.cursor = 'grab';
        g.style.opacity = '1';

        const movedId = activeDrag.eqId;
        const moved = activeDrag.newX !== undefined && activeDrag.newY !== undefined;
        if (moved) {
          if (!state.electrical.positions) state.electrical.positions = {};
          state.electrical.positions[movedId] = {
            x: activeDrag.newX,
            y: activeDrag.newY
          };
          notifyStateChange();
        }
        activeDrag = null;
        if (moved) {
          renderRoomLayoutSVG(containerId, state);
        }
      };

      g.addEventListener('pointerup', endDrag);
      g.addEventListener('pointercancel', endDrag);
    });
  }
}
