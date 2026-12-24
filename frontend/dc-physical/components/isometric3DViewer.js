// Hyperrealistic Centered Isometric 3D Data Center Engine (MTNet Engineering)
// Exact 1:1 coordinate mapping from computeRoomLayout (shared with 2D CAD viewer),
// auto-centered viewport projection, topological back-to-front Z-sorting (Painter's Algorithm),
// extended aisle containment over aligned UPS/PDU, face-to-face airflow orientation, and collision-free labels.

import { computeRoomLayout } from '../engine/roomLayout.js';

export function renderRoomIsometric(containerId, state, options = {}) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const {
    showRoofContainment = true,
    showOverheadTrays = true,
    viewAngle = "iso_front"
  } = options;

  const layout = computeRoomLayout(state);
  const {
    roomL, roomW, roomH,
    rackHeightM, aisleWidthM, aisleY1, aisleY2,
    coolingStrategy, hasColdAisle, hasHotAisle, hasContainment,
    upsRedundancy, isUpsInRow, isPduInRow, confineInRowPower,
    hasAlignedPowerInContainment, floorPduType, upsKw,
    containmentStartX, containmentEndX, containmentLen,
    containmentBlankingPanels, row2Count,
    door, inRows, racks, electrical, trays
  } = layout;

  // Viewport dimensions
  const width = 960;
  const height = 640;

  // View angle projection parameters (all preserve (+x, +y, +z) camera octant)
  let axDeg = 30;
  let ayDeg = 30;
  let tilt = 0.78;
  let zFactor = 1.0;

  if (viewAngle === "iso_top") {
    axDeg = 45;
    ayDeg = 45;
    tilt = 0.94;
    zFactor = 0.70;
  } else if (viewAngle === "iso_side") {
    axDeg = 20;
    ayDeg = 42;
    tilt = 0.74;
    zFactor = 1.0;
  }

  const radX = (axDeg * Math.PI) / 180;
  const radY = (ayDeg * Math.PI) / 180;
  const cosX = Math.cos(radX);
  const sinX = Math.sin(radX);
  const cosY = Math.cos(radY);
  const sinY = Math.sin(radY);

  const rawX = (x, y) => x * cosX - y * cosY;
  const rawY = (x, y, z) => (x * sinX + y * sinY) * tilt - z * zFactor;

  // Auto-fit & auto-center the entire room bounding box inside safe viewport margins
  let minRX = Infinity, maxRX = -Infinity, minRY = Infinity, maxRY = -Infinity;
  const bboxCorners = [
    [0, 0, 0], [roomL, 0, 0], [0, roomW, 0], [roomL, roomW, 0],
    [0, 0, roomH], [roomL, 0, roomH], [0, roomW, roomH], [roomL, roomW, roomH]
  ];
  for (const [cx, cy, cz] of bboxCorners) {
    const rx = rawX(cx, cy);
    const ry = rawY(cx, cy, cz);
    if (rx < minRX) minRX = rx;
    if (rx > maxRX) maxRX = rx;
    if (ry < minRY) minRY = ry;
    if (ry > maxRY) maxRY = ry;
  }

  const padLeft = 80;
  const padRight = 80;
  const padTop = 84;
  const padBottom = 86;
  const availW = width - padLeft - padRight;
  const availH = height - padTop - padBottom;
  const scale = Math.min(availW / Math.max(1, maxRX - minRX), availH / Math.max(1, maxRY - minRY));
  const originX = padLeft + (availW - (maxRX - minRX) * scale) / 2 - minRX * scale;
  const originY = padTop + (availH - (maxRY - minRY) * scale) / 2 - minRY * scale;

  function project(x, y, z) {
    const px = originX + rawX(x, y) * scale;
    const py = originY + rawY(x, y, z) * scale;
    return [Math.round(px * 10) / 10, Math.round(py * 10) / 10];
  }

  function poly(pts) {
    return pts.map(([x, y, z]) => {
      const [px, py] = project(x, y, z);
      return `${px},${py}`;
    }).join(" ");
  }

  // Helper: Draw a subtle cold-front chevron + bezel trim on the top face pointing in `facing` direction
  function renderTopOrientationIndicator(x, y, w, d, h, facing, accentColor) {
    const cx = x + w / 2;
    const cy = y + d / 2;
    let frontStrip = "";
    let rearStrip = "";
    let chevron = "";

    if (facing === "+y") {
      frontStrip = poly([[x + 0.04, y + d - 0.09, h], [x + w - 0.04, y + d - 0.09, h], [x + w - 0.04, y + d - 0.02, h], [x + 0.04, y + d - 0.02, h]]);
      rearStrip = poly([[x + 0.06, y + 0.02, h], [x + w - 0.06, y + 0.02, h], [x + w - 0.06, y + 0.06, h], [x + 0.06, y + 0.06, h]]);
      chevron = poly([[cx - 0.09, y + d - 0.22, h], [cx + 0.09, y + d - 0.22, h], [cx, y + d - 0.11, h]]);
    } else if (facing === "-y") {
      frontStrip = poly([[x + 0.04, y + 0.02, h], [x + w - 0.04, y + 0.02, h], [x + w - 0.04, y + 0.09, h], [x + 0.04, y + 0.09, h]]);
      rearStrip = poly([[x + 0.06, y + d - 0.06, h], [x + w - 0.06, y + d - 0.06, h], [x + w - 0.06, y + d - 0.02, h], [x + 0.06, y + d - 0.02, h]]);
      chevron = poly([[cx - 0.09, y + 0.22, h], [cx + 0.09, y + 0.22, h], [cx, y + 0.11, h]]);
    } else if (facing === "+x") {
      frontStrip = poly([[x + w - 0.09, y + 0.04, h], [x + w - 0.02, y + 0.04, h], [x + w - 0.02, y + d - 0.04, h], [x + w - 0.09, y + d - 0.04, h]]);
      rearStrip = poly([[x + 0.02, y + 0.06, h], [x + 0.06, y + 0.06, h], [x + 0.06, y + d - 0.06, h], [x + 0.02, y + d - 0.06, h]]);
      chevron = poly([[x + w - 0.22, cy - 0.09, h], [x + w - 0.22, cy + 0.09, h], [x + w - 0.11, cy, h]]);
    } else {
      frontStrip = poly([[x + 0.02, y + 0.04, h], [x + 0.09, y + 0.04, h], [x + 0.09, y + d - 0.04, h], [x + 0.02, y + d - 0.04, h]]);
      rearStrip = poly([[x + w - 0.06, y + 0.06, h], [x + w - 0.02, y + 0.06, h], [x + w - 0.02, y + d - 0.06, h], [x + w - 0.06, y + d - 0.06, h]]);
      chevron = poly([[x + 0.22, cy - 0.09, h], [x + 0.22, cy + 0.09, h], [x + 0.11, cy, h]]);
    }

    return `
      <polygon points="${rearStrip}" fill="#475569" opacity="0.7"/>
      <polygon points="${frontStrip}" fill="${accentColor}" opacity="0.9"/>
      <polygon points="${chevron}" fill="#38bdf8" filter="url(#isoGlow)"/>
    `;
  }

  // Helper: Render UPS or Floor PDU cabinet in 3D with accurate front/rear orientation
  function renderPowerCabinet3D(item, kind) {
    const facing = item.facing || "+y";
    const isUps = kind === "ups";
    const shadow = `<polygon points="${poly([
      [item.x, item.y, 0], [item.x + item.w, item.y, 0],
      [item.x + item.w + 0.14, item.y + item.d + 0.14, 0], [item.x, item.y + item.d + 0.14, 0]
    ])}" fill="#000000" opacity="0.48"/>`;

    const topPts = poly([[item.x, item.y, item.h], [item.x + item.w, item.y, item.h], [item.x + item.w, item.y + item.d, item.h], [item.x, item.y + item.d, item.h]]);
    const rightPts = poly([[item.x + item.w, item.y, 0], [item.x + item.w, item.y + item.d, 0], [item.x + item.w, item.y + item.d, item.h], [item.x + item.w, item.y, item.h]]);
    const frontPts = poly([[item.x, item.y + item.d, 0], [item.x + item.w, item.y + item.d, 0], [item.x + item.w, item.y + item.d, item.h], [item.x, item.y + item.d, item.h]]);

    const rightBaseFill = isUps ? "#0a0f1d" : "#0b1329";
    const frontBaseFill = isUps ? "#0f172a" : "#111c38";
    const rearBaseFill = isUps ? "#090e1a" : "#0a1226";

    let faceDetails = "";
    let frontFill = frontBaseFill;
    let rightFill = rightBaseFill;

    if (facing === "+y") {
      // Visible +y face is the FRONT (Row 1 or top perimeter wall)
      const lcdPos = project(item.x + item.w * 0.5, item.y + item.d, item.h * 0.76);
      const ledA = project(item.x + item.w * 0.26, item.y + item.d, item.h * 0.64);
      const ledB = project(item.x + item.w * 0.50, item.y + item.d, item.h * 0.64);
      const ledC = project(item.x + item.w * 0.74, item.y + item.d, item.h * 0.64);
      const grillePts = poly([
        [item.x + 0.08, item.y + item.d, 0.12],
        [item.x + item.w - 0.08, item.y + item.d, 0.12],
        [item.x + item.w - 0.08, item.y + item.d, item.h * 0.34],
        [item.x + 0.08, item.y + item.d, item.h * 0.34]
      ]);
      const bay1a = project(item.x + item.w * 0.18, item.y + item.d, item.h * 0.52);
      const bay1b = project(item.x + item.w * 0.82, item.y + item.d, item.h * 0.52);
      const bay2a = project(item.x + item.w * 0.18, item.y + item.d, item.h * 0.42);
      const bay2b = project(item.x + item.w * 0.82, item.y + item.d, item.h * 0.42);

      faceDetails = `
        <polygon points="${grillePts}" fill="#020617" stroke="#1e293b" stroke-width="0.7"/>
        <circle cx="${lcdPos[0]}" cy="${lcdPos[1]}" r="${isUps ? 3.2 : 3.5}" fill="${item.color}" filter="url(#isoGlow)"/>
        <circle cx="${ledA[0]}" cy="${ledA[1]}" r="1.4" fill="#10b981"/>
        <circle cx="${ledB[0]}" cy="${ledB[1]}" r="1.4" fill="#38bdf8"/>
        <circle cx="${ledC[0]}" cy="${ledC[1]}" r="1.4" fill="${isUps ? (item.ledColor || '#38bdf8') : '#fef08a'}"/>
        <line x1="${bay1a[0]}" y1="${bay1a[1]}" x2="${bay1b[0]}" y2="${bay1b[1]}" stroke="${isUps ? (item.ledColor || item.color) : item.color}" stroke-width="1.4" stroke-opacity="0.75"/>
        <line x1="${bay2a[0]}" y1="${bay2a[1]}" x2="${bay2b[0]}" y2="${bay2b[1]}" stroke="#475569" stroke-width="1.1" stroke-opacity="0.75"/>
      `;
    } else if (facing === "-y") {
      // Rotated 180° (Row 2 or bottom wall): visible +y face is the REAR exhaust/service side!
      frontFill = rearBaseFill;
      const seamTop = project(item.x + item.w * 0.5, item.y + item.d, item.h * 0.92);
      const seamBot = project(item.x + item.w * 0.5, item.y + item.d, item.h * 0.08);
      const exhaustPoly = poly([
        [item.x + 0.08, item.y + item.d, 0.14],
        [item.x + item.w - 0.08, item.y + item.d, 0.14],
        [item.x + item.w - 0.08, item.y + item.d, item.h * 0.78],
        [item.x + 0.08, item.y + item.d, item.h * 0.78]
      ]);
      let louverLines = "";
      for (let lz = 0.24; lz <= item.h * 0.70; lz += 0.16) {
        const la = project(item.x + 0.12, item.y + item.d, lz);
        const lb = project(item.x + item.w - 0.12, item.y + item.d, lz);
        louverLines += `<line x1="${la[0]}" y1="${la[1]}" x2="${lb[0]}" y2="${lb[1]}" stroke="#334155" stroke-width="0.9"/>`;
      }
      const rearLed = project(item.x + item.w * 0.25, item.y + item.d, item.h * 0.86);
      faceDetails = `
        <polygon points="${exhaustPoly}" fill="#050811" stroke="#334155" stroke-width="0.7"/>
        ${louverLines}
        <line x1="${seamTop[0]}" y1="${seamTop[1]}" x2="${seamBot[0]}" y2="${seamBot[1]}" stroke="#475569" stroke-width="1.1"/>
        <circle cx="${rearLed[0]}" cy="${rearLed[1]}" r="1.3" fill="${item.color}" opacity="0.75"/>
      `;
    } else if (facing === "+x") {
      // Left perimeter wall: visible +x face is the FRONT facing into the room!
      rightFill = frontBaseFill;
      const lcdPos = project(item.x + item.w, item.y + item.d * 0.5, item.h * 0.76);
      const ledA = project(item.x + item.w, item.y + item.d * 0.30, item.h * 0.62);
      const ledB = project(item.x + item.w, item.y + item.d * 0.50, item.h * 0.62);
      const ledC = project(item.x + item.w, item.y + item.d * 0.70, item.h * 0.62);
      const bayA = project(item.x + item.w, item.y + item.d * 0.20, item.h * 0.46);
      const bayB = project(item.x + item.w, item.y + item.d * 0.80, item.h * 0.46);
      const grillePts = poly([
        [item.x + item.w, item.y + 0.08, 0.12],
        [item.x + item.w, item.y + item.d - 0.08, 0.12],
        [item.x + item.w, item.y + item.d - 0.08, item.h * 0.32],
        [item.x + item.w, item.y + 0.08, item.h * 0.32]
      ]);
      faceDetails = `
        <polygon points="${grillePts}" fill="#020617" stroke="#1e293b" stroke-width="0.7"/>
        <circle cx="${lcdPos[0]}" cy="${lcdPos[1]}" r="${isUps ? 3.2 : 3.5}" fill="${item.color}" filter="url(#isoGlow)"/>
        <circle cx="${ledA[0]}" cy="${ledA[1]}" r="1.4" fill="#10b981"/>
        <circle cx="${ledB[0]}" cy="${ledB[1]}" r="1.4" fill="#38bdf8"/>
        <circle cx="${ledC[0]}" cy="${ledC[1]}" r="1.4" fill="${isUps ? (item.ledColor || '#38bdf8') : '#fef08a'}"/>
        <line x1="${bayA[0]}" y1="${bayA[1]}" x2="${bayB[0]}" y2="${bayB[1]}" stroke="${item.color}" stroke-width="1.3" stroke-opacity="0.75"/>
      `;
    } else {
      // Right perimeter wall (-x): visible +x face is the REAR exhaust door
      rightFill = rearBaseFill;
      const seamTop = project(item.x + item.w, item.y + item.d * 0.5, item.h * 0.92);
      const seamBot = project(item.x + item.w, item.y + item.d * 0.5, item.h * 0.08);
      const exhaustPoly = poly([
        [item.x + item.w, item.y + 0.08, 0.14],
        [item.x + item.w, item.y + item.d - 0.08, 0.14],
        [item.x + item.w, item.y + item.d - 0.08, item.h * 0.78],
        [item.x + item.w, item.y + 0.08, item.h * 0.78]
      ]);
      faceDetails = `
        <polygon points="${exhaustPoly}" fill="#050811" stroke="#334155" stroke-width="0.7"/>
        <line x1="${seamTop[0]}" y1="${seamTop[1]}" x2="${seamBot[0]}" y2="${seamBot[1]}" stroke="#475569" stroke-width="1.1"/>
      `;
    }

    // Optional top containment blanking header if aligned in-row and cabinet is shorter than rackHeightM
    let topBaffleSvg = "";
    if (hasContainment && confineInRowPower && item.isInRowAligned && item.h < rackHeightM - 0.02) {
      const baffleY = item.row === 1 ? (item.y + item.d) : item.y;
      const bafflePoly = poly([
        [item.x, baffleY, item.h],
        [item.x + item.w, baffleY, item.h],
        [item.x + item.w, baffleY, rackHeightM],
        [item.x, baffleY, rackHeightM]
      ]);
      topBaffleSvg = `<polygon points="${bafflePoly}" fill="#0c4a6e" fill-opacity="0.65" stroke="#38bdf8" stroke-width="0.9"/>`;
    }

    const topIndicator = renderTopOrientationIndicator(item.x, item.y, item.w, item.d, item.h, facing, item.color);

    return `
      ${shadow}
      <g>
        <polygon points="${rightPts}" fill="${rightFill}" stroke="${item.color}" stroke-width="0.9"/>
        <polygon points="${frontPts}" fill="${frontFill}" stroke="${item.color}" stroke-width="1.1"/>
        <polygon points="${topPts}" fill="#1e293b" stroke="${item.color}" stroke-width="0.9"/>
        ${topIndicator}
        ${faceDetails}
        ${topBaffleSvg}
      </g>
    `;
  }

  // Brand aesthetics
  const brandPref = state.racks?.brandPreference || "";
  let brandName = "Schneider Electric NetShelter SX";
  let brandColor = "#00A3E0";
  let brandAccent = "#38bdf8";
  let chassisTop = "#1e293b";
  let chassisSide = "#0d131f";
  let chassisFront = "#050811";
  let chassisRear = "#0a101d";

  if (brandPref.toLowerCase().includes("vertiv")) {
    brandName = "Vertiv VR Rack & Liebert InRow";
    brandColor = "#f97316";
    brandAccent = "#fb923c";
    chassisTop = "#27272a";
    chassisSide = "#18181b";
    chassisFront = "#09090b";
    chassisRear = "#121217";
  } else if (brandPref.toLowerCase().includes("cpi")) {
    brandName = "CPI Chatsworth ZetaFrame";
    brandColor = "#10b981";
    brandAccent = "#34d399";
    chassisTop = "#1f2937";
    chassisSide = "#111827";
    chassisFront = "#030712";
    chassisRear = "#0b1220";
  }

  const defs = `
    <defs>
      <filter id="isoGlow" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="2.0" result="blur"/>
        <feMerge>
          <feMergeNode in="blur"/>
          <feMergeNode in="SourceGraphic"/>
        </feMerge>
      </filter>

      <filter id="aisleVolumetric" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="6" result="blur"/>
        <feMerge>
          <feMergeNode in="blur"/>
          <feMergeNode in="SourceGraphic"/>
        </feMerge>
      </filter>

      <linearGradient id="polycarbRoofCold" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.38"/>
        <stop offset="35%" stop-color="#e0f2fe" stop-opacity="0.18"/>
        <stop offset="70%" stop-color="#0284c7" stop-opacity="0.28"/>
        <stop offset="100%" stop-color="#38bdf8" stop-opacity="0.42"/>
      </linearGradient>

      <linearGradient id="polycarbRoofHot" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#fb923c" stop-opacity="0.38"/>
        <stop offset="50%" stop-color="#fed7aa" stop-opacity="0.18"/>
        <stop offset="100%" stop-color="#ea580c" stop-opacity="0.38"/>
      </linearGradient>

      <linearGradient id="floorTileShine" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#141c2e"/>
        <stop offset="100%" stop-color="#090e1a"/>
      </linearGradient>
    </defs>
  `;

  const backgroundElements = [];

  // 1. Back Architectural Walls (y = 0 back-right wall, x = 0 back-left wall)
  backgroundElements.push(`
    <polygon points="${poly([[0, 0, 0], [roomL, 0, 0], [roomL, 0, roomH], [0, 0, roomH]])}"
             fill="#0a101d" stroke="#1e293b" stroke-width="1.2"/>
    <polygon points="${poly([[0, 0, 0], [0, roomW, 0], [0, roomW, roomH], [0, 0, roomH]])}"
             fill="#060b14" stroke="#1e293b" stroke-width="1.2"/>
  `);

  // Ceiling LED Troffers (5000K) on back-right wall
  for (let lx = 1.4; lx < roomL - 1.0; lx += 2.2) {
    const segEnd = Math.min(lx + 1.2, roomL - 0.3);
    const p1 = project(lx, 0, roomH - 0.18);
    const p2 = project(segEnd, 0, roomH - 0.18);
    backgroundElements.push(`
      <line x1="${p1[0]}" y1="${p1[1]}" x2="${p2[0]}" y2="${p2[1]}" stroke="#f8fafc" stroke-width="2.4" stroke-linecap="round" filter="url(#isoGlow)"/>
      <line x1="${p1[0]}" y1="${p1[1]}" x2="${p2[0]}" y2="${p2[1]}" stroke="#38bdf8" stroke-width="6" stroke-opacity="0.22" stroke-linecap="round"/>
    `);
  }

  // Architectural Access Door Opening on Back-Left Wall (x = 0)
  const dY1 = door.y;
  const dY2 = door.y + door.widthM;
  const dH = door.heightM;
  backgroundElements.push(`
    <g class="iso-access-door-opening">
      <polygon points="${poly([[0, dY1, 0], [0, dY2, 0], [0, dY2, dH], [0, dY1, dH]])}"
               fill="#020617" stroke="#f59e0b" stroke-width="1.5"/>
      <polyline points="${poly([[0, dY1, 0], [0, dY1, dH], [0, dY2, dH], [0, dY2, 0]])}"
                fill="none" stroke="#fbbf24" stroke-width="1.8"/>
    </g>
  `);

  // 2. 600x600mm Raised Floor Grid + Containment Plenum Overlay
  const tileStep = 0.6;
  let floorSvg = `<g class="iso-floor-grid">`;
  for (let x = 0; x < roomL - 0.02; x += tileStep) {
    for (let y = 0; y < roomW - 0.02; y += tileStep) {
      const x2 = Math.min(x + tileStep, roomL);
      const y2 = Math.min(y + tileStep, roomW);
      floorSvg += `
        <polygon points="${poly([[x, y, 0], [x2, y, 0], [x2, y2, 0], [x, y2, 0]])}"
                 fill="url(#floorTileShine)" stroke="#172554" stroke-width="0.55"/>
      `;
    }
  }

  // Containment Floor Plenum aligned 1:1 with containmentStartX..containmentEndX and aisleY1..aisleY2
  if (hasContainment && row2Count > 0) {
    const aisleBase = hasColdAisle ? "#082f49" : "#2a1205";
    const aisleEdge = hasColdAisle ? "#0284c7" : "#ea580c";
    const aisleDot = hasColdAisle ? "#38bdf8" : "#fb923c";
    floorSvg += `
      <polygon points="${poly([
        [containmentStartX, aisleY1, 0],
        [containmentEndX, aisleY1, 0],
        [containmentEndX, aisleY2, 0],
        [containmentStartX, aisleY2, 0]
      ])}" fill="${aisleBase}" fill-opacity="0.88" stroke="${aisleEdge}" stroke-width="1.1"/>
      <polygon points="${poly([
        [containmentStartX, aisleY1, 0],
        [containmentEndX, aisleY1, 0],
        [containmentEndX, aisleY2, 0],
        [containmentStartX, aisleY2, 0]
      ])}" fill="${aisleEdge}" opacity="0.18" filter="url(#aisleVolumetric)"/>
    `;
    // Perforated vent dot matrix inside exact containment bounds
    for (let px = containmentStartX + 0.25; px < containmentEndX - 0.1; px += 0.45) {
      for (let py = aisleY1 + 0.25; py < aisleY2 - 0.1; py += 0.45) {
        const dot = project(px, py, 0);
        floorSvg += `<circle cx="${dot[0]}" cy="${dot[1]}" r="1.4" fill="${aisleDot}" opacity="0.85"/>`;
      }
    }
    // Cold/Hot floor directional arrows pointing toward Row 1 and Row 2 fronts across full containment span
    const midY = (aisleY1 + aisleY2) / 2;
    const arrowFracs = containmentLen > 3.6 ? [0.18, 0.48, 0.78, 0.92] : [0.22, 0.55, 0.85];
    for (const frac of arrowFracs) {
      const ax = containmentStartX + containmentLen * frac;
      const a1s = project(ax, midY - 0.12, 0.01);
      const a1e = project(ax, aisleY1 + 0.12, 0.01);
      const a2s = project(ax, midY + 0.12, 0.01);
      const a2e = project(ax, aisleY2 - 0.12, 0.01);
      floorSvg += `
        <line x1="${a1s[0]}" y1="${a1s[1]}" x2="${a1e[0]}" y2="${a1e[1]}" stroke="${aisleDot}" stroke-width="1.3" stroke-opacity="0.85"/>
        <circle cx="${a1e[0]}" cy="${a1e[1]}" r="1.8" fill="${aisleDot}"/>
        <line x1="${a2s[0]}" y1="${a2s[1]}" x2="${a2e[0]}" y2="${a2e[1]}" stroke="${aisleDot}" stroke-width="1.3" stroke-opacity="0.85"/>
        <circle cx="${a2e[0]}" cy="${a2e[1]}" r="1.8" fill="${aisleDot}"/>
      `;
    }
  }

  // Floor shadow for elevated wall-mounted Tablero AC (drawn on floor layer so it never occludes anything)
  const tab = electrical.tablero;
  if (tab) {
    floorSvg += `
      <polygon points="${poly([
        [tab.x, tab.y, 0], [tab.x + tab.w + 0.08, tab.y, 0],
        [tab.x + tab.w + 0.08, tab.y + tab.d + 0.08, 0], [tab.x, tab.y + tab.d + 0.08, 0]
      ])}" fill="#000000" opacity="0.22"/>
    `;
  }

  // Door swing arc on floor (matching 2D quarter-circle from open leaf [door.widthM, dY1] to [0, dY2])
  const swingPts = [];
  for (let s = 0; s <= 10; s++) {
    const theta = (s / 10) * (Math.PI / 2);
    const sx = Math.cos(theta) * door.widthM;
    const sy = dY1 + Math.sin(theta) * door.widthM;
    swingPts.push(project(sx, sy, 0.01));
  }
  floorSvg += `
    <polyline points="${swingPts.map(p => `${p[0]},${p[1]}`).join(' ')}"
              fill="none" stroke="#f59e0b" stroke-width="1.1" stroke-dasharray="3,3" opacity="0.85"/>
  `;

  // Room dimension ticks along front edges
  const dimFrontRight1 = project(0, roomW, 0);
  const dimFrontRight2 = project(roomL, roomW, 0);
  const dimFrontLeft1 = project(roomL, 0, 0);
  const dimFrontLeft2 = project(roomL, roomW, 0);
  floorSvg += `
    <line x1="${dimFrontRight1[0]}" y1="${dimFrontRight1[1] + 8}" x2="${dimFrontRight2[0]}" y2="${dimFrontRight2[1] + 8}" stroke="#334155" stroke-width="1" stroke-dasharray="3,2"/>
    <line x1="${dimFrontLeft1[0] + 8}" y1="${dimFrontLeft1[1]}" x2="${dimFrontLeft2[0] + 8}" y2="${dimFrontLeft2[1]}" stroke="#334155" stroke-width="1" stroke-dasharray="3,2"/>
  </g>`;
  backgroundElements.push(floorSvg);

  // 3. Collect Solid/Translucent 3D Drawables & Screen Obstacles for Topological Depth Sort & Label Avoidance
  const drawables = [];
  const labelRequests = [];
  const cabinetObstacles = [];
  const trayObstacles = [];

  function addProjectedBoxObstacle(list, x1, x2, y1, y2, z1, z2, pad = 2) {
    const pts = [
      project(x1, y1, z1), project(x2, y1, z1), project(x2, y2, z1), project(x1, y2, z1),
      project(x1, y1, z2), project(x2, y1, z2), project(x2, y2, z2), project(x1, y2, z2)
    ];
    list.push({
      x1: Math.min(...pts.map(p => p[0])) - pad,
      y1: Math.min(...pts.map(p => p[1])) - pad,
      x2: Math.max(...pts.map(p => p[0])) + pad,
      y2: Math.max(...pts.map(p => p[1])) + pad
    });
  }

  // Open Door Leaf (at y = dY1, extending inward 0..door.widthM)
  drawables.push({
    x1: 0, x2: door.widthM, y1: dY1, y2: dY1 + 0.04, z1: 0, z2: dH,
    render: () => {
      const leafFront = poly([[0, dY1 + 0.04, 0], [door.widthM, dY1 + 0.04, 0], [door.widthM, dY1 + 0.04, dH], [0, dY1 + 0.04, dH]]);
      const leafEdge = poly([[door.widthM, dY1, 0], [door.widthM, dY1 + 0.04, 0], [door.widthM, dY1 + 0.04, dH], [door.widthM, dY1, dH]]);
      const leafTop = poly([[0, dY1, dH], [door.widthM, dY1, dH], [door.widthM, dY1 + 0.04, dH], [0, dY1 + 0.04, dH]]);
      const handle = project(door.widthM * 0.85, dY1 + 0.04, dH * 0.48);
      return `
        <g class="iso-access-door-leaf">
          <polygon points="${leafEdge}" fill="#b45309" stroke="#fbbf24" stroke-width="0.8"/>
          <polygon points="${leafFront}" fill="#78350f" fill-opacity="0.88" stroke="#f59e0b" stroke-width="1.1"/>
          <polygon points="${leafTop}" fill="#d97706" stroke="#fbbf24" stroke-width="0.7"/>
          <circle cx="${handle[0]}" cy="${handle[1]}" r="2" fill="#f8fafc"/>
        </g>
      `;
    }
  });
  addProjectedBoxObstacle(cabinetObstacles, 0, door.widthM, dY1, dY1 + 0.04, 0, dH, 2);

  labelRequests.push({
    anchor: project(0, (dY1 + dY2) / 2, dH),
    dx: -24, dy: -22,
    text: `ACCESO (${door.widthCm} cm)`,
    borderColor: "#f59e0b",
    textColor: "#fbbf24",
    priority: 1
  });

  // Tablero General AC (Medium wall-mounted panelboard: ~0.60m W x 0.25m D x 0.85m H, elevated at z1 = 1.05m)
  if (tab) {
    const tabZ1 = tab.z1 ?? 1.05;
    const tabZ2 = tabZ1 + tab.h;
    const isHorizFace = tab.wall === "top" || tab.wall === "bottom" || tab.w >= tab.d;

    // Wall-mounted EMT conduit riser above panel (drawn on wall layer behind cabinets)
    if (tabZ2 < roomH - 0.12) {
      const cX = tab.wall === "left" ? tab.x + 0.08 : (tab.wall === "right" ? tab.x + tab.w - 0.08 : tab.x + tab.w * 0.5);
      const cY = tab.wall === "top" ? tab.y + 0.08 : (tab.wall === "bottom" ? tab.y + tab.d - 0.08 : tab.y + tab.d * 0.5);
      const cBot = project(cX, cY, tabZ2);
      const cTop = project(cX, cY, roomH - 0.08);
      backgroundElements.push(`
        <line x1="${cBot[0]}" y1="${cBot[1]}" x2="${cTop[0]}" y2="${cTop[1]}" stroke="#64748b" stroke-width="2.4" stroke-linecap="round"/>
        <line x1="${cBot[0]}" y1="${cBot[1]}" x2="${cTop[0]}" y2="${cTop[1]}" stroke="#94a3b8" stroke-width="0.9" stroke-linecap="round"/>
      `);
    }

    drawables.push({
      x1: tab.x, x2: tab.x + tab.w, y1: tab.y, y2: tab.y + tab.d, z1: tabZ1, z2: tabZ2,
      render: () => {
        const topPts = poly([[tab.x, tab.y, tabZ2], [tab.x + tab.w, tab.y, tabZ2], [tab.x + tab.w, tab.y + tab.d, tabZ2], [tab.x, tab.y + tab.d, tabZ2]]);
        const rightPts = poly([[tab.x + tab.w, tab.y, tabZ1], [tab.x + tab.w, tab.y + tab.d, tabZ1], [tab.x + tab.w, tab.y + tab.d, tabZ2], [tab.x + tab.w, tab.y, tabZ2]]);
        const frontPts = poly([[tab.x, tab.y + tab.d, tabZ1], [tab.x + tab.w, tab.y + tab.d, tabZ1], [tab.x + tab.w, tab.y + tab.d, tabZ2], [tab.x, tab.y + tab.d, tabZ2]]);

        let detailSvg = "";
        if (isHorizFace) {
          const doorPoly = poly([
            [tab.x + 0.06, tab.y + tab.d, tabZ1 + 0.07],
            [tab.x + tab.w - 0.06, tab.y + tab.d, tabZ1 + 0.07],
            [tab.x + tab.w - 0.06, tab.y + tab.d, tabZ2 - 0.07],
            [tab.x + 0.06, tab.y + tab.d, tabZ2 - 0.07]
          ]);
          const busPoly = poly([
            [tab.x + 0.14, tab.y + tab.d, tabZ1 + 0.16],
            [tab.x + 0.40, tab.y + tab.d, tabZ1 + 0.16],
            [tab.x + 0.40, tab.y + tab.d, tabZ2 - 0.20],
            [tab.x + 0.14, tab.y + tab.d, tabZ2 - 0.20]
          ]);
          const h1 = project(tab.x + tab.w - 0.11, tab.y + tab.d, tabZ1 + tab.h * 0.72);
          const h2 = project(tab.x + tab.w - 0.11, tab.y + tab.d, tabZ1 + tab.h * 0.84);
          const warnPos = project(tab.x + tab.w - 0.11, tab.y + tab.d, tabZ1 + tab.h * 0.48);
          const led1 = project(tab.x + 0.15, tab.y + tab.d, tabZ2 - 0.12);
          const led2 = project(tab.x + 0.23, tab.y + tab.d, tabZ2 - 0.12);
          const led3 = project(tab.x + 0.31, tab.y + tab.d, tabZ2 - 0.12);
          let breakerTicks = "";
          for (let bz = tabZ1 + 0.22; bz <= tabZ2 - 0.24; bz += 0.10) {
            const pA = project(tab.x + 0.17, tab.y + tab.d, bz);
            const pB = project(tab.x + 0.25, tab.y + tab.d, bz);
            const pC = project(tab.x + 0.29, tab.y + tab.d, bz);
            const pD = project(tab.x + 0.37, tab.y + tab.d, bz);
            breakerTicks += `<line x1="${pA[0]}" y1="${pA[1]}" x2="${pB[0]}" y2="${pB[1]}" stroke="#64748b" stroke-width="1"/>`;
            breakerTicks += `<line x1="${pC[0]}" y1="${pC[1]}" x2="${pD[0]}" y2="${pD[1]}" stroke="#64748b" stroke-width="1"/>`;
          }
          detailSvg = `
            <polygon points="${doorPoly}" fill="#0f172a" stroke="#64748b" stroke-width="0.9"/>
            <polygon points="${busPoly}" fill="#020617" stroke="#334155" stroke-width="0.7"/>
            ${breakerTicks}
            <line x1="${h1[0]}" y1="${h1[1]}" x2="${h2[0]}" y2="${h2[1]}" stroke="#ef4444" stroke-width="2.2" stroke-linecap="round"/>
            <rect x="${warnPos[0] - 2.5}" y="${warnPos[1] - 2.5}" width="5" height="5" fill="#f59e0b" stroke="#020617" stroke-width="0.5"/>
            <circle cx="${led1[0]}" cy="${led1[1]}" r="1.4" fill="#ef4444"/>
            <circle cx="${led2[0]}" cy="${led2[1]}" r="1.4" fill="#fef08a"/>
            <circle cx="${led3[0]}" cy="${led3[1]}" r="1.4" fill="#10b981"/>
          `;
        } else {
          const doorPoly = poly([
            [tab.x + tab.w, tab.y + 0.06, tabZ1 + 0.07],
            [tab.x + tab.w, tab.y + tab.d - 0.06, tabZ1 + 0.07],
            [tab.x + tab.w, tab.y + tab.d - 0.06, tabZ2 - 0.07],
            [tab.x + tab.w, tab.y + 0.06, tabZ2 - 0.07]
          ]);
          const busPoly = poly([
            [tab.x + tab.w, tab.y + 0.14, tabZ1 + 0.16],
            [tab.x + tab.w, tab.y + 0.40, tabZ1 + 0.16],
            [tab.x + tab.w, tab.y + 0.40, tabZ2 - 0.20],
            [tab.x + tab.w, tab.y + 0.14, tabZ2 - 0.20]
          ]);
          const h1 = project(tab.x + tab.w, tab.y + tab.d - 0.11, tabZ1 + tab.h * 0.72);
          const h2 = project(tab.x + tab.w, tab.y + tab.d - 0.11, tabZ1 + tab.h * 0.84);
          const warnPos = project(tab.x + tab.w, tab.y + tab.d - 0.11, tabZ1 + tab.h * 0.48);
          const led1 = project(tab.x + tab.w, tab.y + 0.15, tabZ2 - 0.12);
          const led2 = project(tab.x + tab.w, tab.y + 0.23, tabZ2 - 0.12);
          const led3 = project(tab.x + tab.w, tab.y + 0.31, tabZ2 - 0.12);
          let breakerTicks = "";
          for (let bz = tabZ1 + 0.22; bz <= tabZ2 - 0.24; bz += 0.10) {
            const pA = project(tab.x + tab.w, tab.y + 0.17, bz);
            const pB = project(tab.x + tab.w, tab.y + 0.25, bz);
            const pC = project(tab.x + tab.w, tab.y + 0.29, bz);
            const pD = project(tab.x + tab.w, tab.y + 0.37, bz);
            breakerTicks += `<line x1="${pA[0]}" y1="${pA[1]}" x2="${pB[0]}" y2="${pB[1]}" stroke="#64748b" stroke-width="1"/>`;
            breakerTicks += `<line x1="${pC[0]}" y1="${pC[1]}" x2="${pD[0]}" y2="${pD[1]}" stroke="#64748b" stroke-width="1"/>`;
          }
          detailSvg = `
            <polygon points="${doorPoly}" fill="#0f172a" stroke="#64748b" stroke-width="0.9"/>
            <polygon points="${busPoly}" fill="#020617" stroke="#334155" stroke-width="0.7"/>
            ${breakerTicks}
            <line x1="${h1[0]}" y1="${h1[1]}" x2="${h2[0]}" y2="${h2[1]}" stroke="#ef4444" stroke-width="2.2" stroke-linecap="round"/>
            <rect x="${warnPos[0] - 2.5}" y="${warnPos[1] - 2.5}" width="5" height="5" fill="#f59e0b" stroke="#020617" stroke-width="0.5"/>
            <circle cx="${led1[0]}" cy="${led1[1]}" r="1.4" fill="#ef4444"/>
            <circle cx="${led2[0]}" cy="${led2[1]}" r="1.4" fill="#fef08a"/>
            <circle cx="${led3[0]}" cy="${led3[1]}" r="1.4" fill="#10b981"/>
          `;
        }

        return `
          <g class="iso-tablero-ac">
            <polygon points="${rightPts}" fill="#1e293b" stroke="#94a3b8" stroke-width="0.9"/>
            <polygon points="${frontPts}" fill="#334155" stroke="#94a3b8" stroke-width="1.0"/>
            <polygon points="${topPts}" fill="#475569" stroke="#cbd5e1" stroke-width="0.8"/>
            ${detailSvg}
          </g>
        `;
      }
    });
    addProjectedBoxObstacle(cabinetObstacles, tab.x, tab.x + tab.w, tab.y, tab.y + tab.d, tabZ1, tabZ2, 3);

    labelRequests.push({
      anchor: project(tab.x + tab.w / 2, tab.y + tab.d / 2, tabZ2),
      dx: 6, dy: -28,
      text: "TABLERO AC",
      borderColor: "#ef4444",
      textColor: "#fca5a5",
      priority: 1
    });
  }

  // Helper for power label anchor/offset based on aligned row vs perimeter wall
  function pushPowerLabel(item, text, textColor) {
    if (item.isInRowAligned) {
      if (item.row === 1) {
        labelRequests.push({
          anchor: project(item.x + item.w / 2, item.y, item.h),
          dx: 16,
          dy: showOverheadTrays ? -68 : -34,
          text,
          borderColor: item.color,
          textColor,
          priority: 1
        });
      } else {
        labelRequests.push({
          anchor: project(item.x + item.w / 2, item.y + item.d, 0),
          dx: 14,
          dy: 28,
          text,
          borderColor: item.color,
          textColor,
          priority: 1
        });
      }
      return;
    }

    const f = item.facing || "+x";
    if (f === "+x") {
      labelRequests.push({
        anchor: project(item.x, item.y + item.d / 2, item.h),
        dx: -54, dy: -20,
        text, borderColor: item.color, textColor, priority: 1
      });
    } else if (f === "-x") {
      labelRequests.push({
        anchor: project(item.x + item.w, item.y + item.d / 2, item.h),
        dx: 54, dy: -16,
        text, borderColor: item.color, textColor, priority: 1
      });
    } else if (f === "+y") {
      labelRequests.push({
        anchor: project(item.x + item.w / 2, item.y, item.h),
        dx: 10, dy: -34,
        text, borderColor: item.color, textColor, priority: 1
      });
    } else {
      labelRequests.push({
        anchor: project(item.x + item.w / 2, item.y + item.d, 0),
        dx: 10, dy: 28,
        text, borderColor: item.color, textColor, priority: 1
      });
    }
  }

  // UPS Cabinets
  for (const u of electrical.ups) {
    drawables.push({
      x1: u.x, x2: u.x + u.w, y1: u.y, y2: u.y + u.d, z1: 0, z2: u.h,
      render: () => renderPowerCabinet3D(u, "ups")
    });
    addProjectedBoxObstacle(cabinetObstacles, u.x, u.x + u.w, u.y, u.y + u.d, 0, u.h, 2);
    pushPowerLabel(u, `${u.label} • ${upsKw}kW`, "#f8fafc");
  }

  // Floor PDUs
  for (const p of electrical.pdus) {
    drawables.push({
      x1: p.x, x2: p.x + p.w, y1: p.y, y2: p.y + p.d, z1: 0, z2: p.h,
      render: () => renderPowerCabinet3D(p, "pdu")
    });
    addProjectedBoxObstacle(cabinetObstacles, p.x, p.x + p.w, p.y, p.y + p.d, 0, p.h, 2);
    pushPowerLabel(p, p.label, "#fde68a");
  }

  // InRow Cooling Units (Row 1 front +y into aisle; Row 2 front -y into aisle, rear +y exhaust)
  for (const u of inRows) {
    const isRow1 = u.facingAisle === "+y";
    drawables.push({
      x1: u.x, x2: u.x + u.w, y1: u.y, y2: u.y + u.d, z1: 0, z2: u.h,
      render: () => {
        const shadow = `<polygon points="${poly([
          [u.x - 0.02, u.y - 0.02, 0], [u.x + u.w + 0.06, u.y - 0.02, 0],
          [u.x + u.w + 0.1, u.y + u.d + 0.1, 0], [u.x - 0.02, u.y + u.d + 0.1, 0]
        ])}" fill="#000000" opacity="0.5"/>`;
        const topPts = poly([[u.x, u.y, u.h], [u.x + u.w, u.y, u.h], [u.x + u.w, u.y + u.d, u.h], [u.x, u.y + u.d, u.h]]);
        const rightPts = poly([[u.x + u.w, u.y, 0], [u.x + u.w, u.y + u.d, 0], [u.x + u.w, u.y + u.d, u.h], [u.x + u.w, u.y, u.h]]);
        const frontPts = poly([[u.x, u.y + u.d, 0], [u.x + u.w, u.y + u.d, 0], [u.x + u.w, u.y + u.d, u.h], [u.x, u.y + u.d, u.h]]);
        const topInd = renderTopOrientationIndicator(u.x, u.y, u.w, u.d, u.h, u.facingAisle, "#38bdf8");

        let faceSvg = "";
        if (isRow1) {
          const fan1 = project(u.x + u.w / 2, u.y + u.d, u.h * 0.46);
          const fan2 = project(u.x + u.w / 2, u.y + u.d, u.h * 0.23);
          const fanR = Math.max(3, Math.min(6, u.w * scale * 0.24));
          faceSvg = `
            <polygon points="${poly([
              [u.x + 0.05, u.y + u.d, u.h * 0.78],
              [u.x + u.w - 0.05, u.y + u.d, u.h * 0.78],
              [u.x + u.w - 0.05, u.y + u.d, u.h * 0.68],
              [u.x + 0.05, u.y + u.d, u.h * 0.68]
            ])}" fill="#0284c7" stroke="#38bdf8" stroke-width="0.7" filter="url(#isoGlow)"/>
            <ellipse cx="${fan1[0]}" cy="${fan1[1]}" rx="${fanR * 0.85}" ry="${fanR}" fill="#082f49" stroke="#0284c7" stroke-width="0.8"/>
            <ellipse cx="${fan2[0]}" cy="${fan2[1]}" rx="${fanR * 0.85}" ry="${fanR}" fill="#082f49" stroke="#0284c7" stroke-width="0.8"/>
          `;
        } else {
          // Row 2 rear return intake grille on +y face (front faces -y into cold aisle)
          const seamTop = project(u.x + u.w / 2, u.y + u.d, u.h * 0.92);
          const seamBot = project(u.x + u.w / 2, u.y + u.d, u.h * 0.08);
          let louvers = "";
          for (let lz = 0.20; lz <= u.h * 0.82; lz += 0.16) {
            const la = project(u.x + 0.05, u.y + u.d, lz);
            const lb = project(u.x + u.w - 0.05, u.y + u.d, lz);
            louvers += `<line x1="${la[0]}" y1="${la[1]}" x2="${lb[0]}" y2="${lb[1]}" stroke="#1e293b" stroke-width="1"/>`;
          }
          faceSvg = `
            ${louvers}
            <line x1="${seamTop[0]}" y1="${seamTop[1]}" x2="${seamBot[0]}" y2="${seamBot[1]}" stroke="#334155" stroke-width="0.9"/>
          `;
        }

        return `
          ${shadow}
          <g class="inrow-unit">
            <polygon points="${rightPts}" fill="#082f49" stroke="#00A3E0" stroke-width="0.8"/>
            <polygon points="${frontPts}" fill="${isRow1 ? '#0f172a' : '#09111e'}" stroke="#00A3E0" stroke-width="1"/>
            <polygon points="${topPts}" fill="#1e293b" stroke="#00A3E0" stroke-width="0.8"/>
            ${topInd}
            ${faceSvg}
          </g>
        `;
      }
    });
    addProjectedBoxObstacle(cabinetObstacles, u.x, u.x + u.w, u.y, u.y + u.d, 0, u.h, 2);

    if (u.row === 1) {
      labelRequests.push({
        anchor: project(u.x + u.w / 2, u.y, u.h),
        dx: -28, dy: showOverheadTrays ? -72 : -36,
        text: `${u.label} • 21.8°C`,
        borderColor: "#38bdf8",
        textColor: "#e0f2fe",
        priority: 1
      });
    } else {
      labelRequests.push({
        anchor: project(u.x + u.w / 2, u.y + u.d, 0),
        dx: -46, dy: 24,
        text: `${u.label} • 21.8°C`,
        borderColor: "#38bdf8",
        textColor: "#e0f2fe",
        priority: 1
      });
    }
  }

  // Server Racks
  racks.forEach((r) => {
    const isRow1 = (r.row === 1);
    drawables.push({
      x1: r.x, x2: r.x + r.w, y1: r.y, y2: r.y + r.d, z1: 0, z2: r.h,
      render: () => {
        const shadow = `<polygon points="${poly([
          [r.x - 0.03, r.y - 0.03, 0], [r.x + r.w + 0.06, r.y - 0.03, 0],
          [r.x + r.w + 0.1, r.y + r.d + 0.1, 0], [r.x - 0.03, r.y + r.d + 0.1, 0]
        ])}" fill="#000000" opacity="0.55"/>`;
        const topPts = poly([[r.x, r.y, r.h], [r.x + r.w, r.y, r.h], [r.x + r.w, r.y + r.d, r.h], [r.x, r.y + r.d, r.h]]);
        const rightPts = poly([[r.x + r.w, r.y, 0], [r.x + r.w, r.y + r.d, 0], [r.x + r.w, r.y + r.d, r.h], [r.x + r.w, r.y, r.h]]);
        const frontPts = poly([[r.x, r.y + r.d, 0], [r.x + r.w, r.y + r.d, 0], [r.x + r.w, r.y + r.d, r.h], [r.x, r.y + r.d, r.h]]);

        let faceDetails = "";
        if (isRow1) {
          const pduTop = project(r.x + 0.06, r.y + r.d, r.h * 0.85);
          const pduBot = project(r.x + 0.06, r.y + r.d, r.h * 0.15);
          let ledsSvg = "";
          for (let u = 0.35; u < r.h - 0.25; u += 0.22) {
            const p = project(r.x + r.w * 0.42, r.y + r.d, u);
            const isGreen = Math.sin(u * 12 + r.num) > 0;
            ledsSvg += `<circle cx="${p[0]}" cy="${p[1]}" r="1.1" fill="${isGreen ? '#10b981' : '#38bdf8'}" filter="url(#isoGlow)"/>`;
          }
          faceDetails = `
            <g>${ledsSvg}</g>
            <line x1="${pduTop[0]}" y1="${pduTop[1]}" x2="${pduBot[0]}" y2="${pduBot[1]}" stroke="#00A3E0" stroke-width="1.4" filter="url(#isoGlow)"/>
          `;
        } else {
          const seamTop = project(r.x + r.w / 2, r.y + r.d, r.h * 0.94);
          const seamBot = project(r.x + r.w / 2, r.y + r.d, r.h * 0.06);
          const pduTop = project(r.x + r.w - 0.07, r.y + r.d, r.h * 0.85);
          const pduBot = project(r.x + r.w - 0.07, r.y + r.d, r.h * 0.15);
          let rearLeds = "";
          for (let u = 0.4; u < r.h - 0.3; u += 0.28) {
            const p = project(r.x + r.w * 0.3, r.y + r.d, u);
            rearLeds += `<circle cx="${p[0]}" cy="${p[1]}" r="1.0" fill="#10b981" opacity="0.8"/>`;
          }
          faceDetails = `
            <line x1="${seamTop[0]}" y1="${seamTop[1]}" x2="${seamBot[0]}" y2="${seamBot[1]}" stroke="#334155" stroke-width="1"/>
            <line x1="${pduTop[0]}" y1="${pduTop[1]}" x2="${pduBot[0]}" y2="${pduBot[1]}" stroke="#10b981" stroke-width="1.4" filter="url(#isoGlow)"/>
            <g>${rearLeds}</g>
          `;
        }

        return `
          ${shadow}
          <g class="rack-unit">
            <polygon points="${rightPts}" fill="${chassisSide}" stroke="#334155" stroke-width="0.8"/>
            <polygon points="${frontPts}" fill="${isRow1 ? chassisFront : chassisRear}" stroke="${brandColor}" stroke-width="1.1"/>
            <polygon points="${topPts}" fill="${chassisTop}" stroke="${brandColor}" stroke-width="1"/>
            ${faceDetails}
          </g>
        `;
      }
    });
    addProjectedBoxObstacle(cabinetObstacles, r.x, r.x + r.w, r.y, r.y + r.d, 0, r.h, 2);

    const numStr = r.num < 10 ? `0${r.num}` : `${r.num}`;
    if (isRow1) {
      const idxInRow = r.num - 1;
      const isHighTier = (idxInRow % 2 === 0);
      labelRequests.push({
        anchor: project(r.x + r.w / 2, r.y, r.h),
        dx: isHighTier ? -6 : 10,
        dy: showOverheadTrays ? (isHighTier ? -88 : -64) : (isHighTier ? -48 : -26),
        text: `RACK ${numStr}`,
        borderColor: brandColor,
        textColor: "#f8fafc",
        priority: 2
      });
    } else {
      const idxInRow = r.num - layout.row1Count - 1;
      const isLowTier = (idxInRow % 2 === 0);
      labelRequests.push({
        anchor: project(r.x + r.w / 2, r.y + r.d, 0),
        dx: isLowTier ? -6 : 6,
        dy: isLowTier ? 22 : 44,
        text: `RACK ${numStr}`,
        borderColor: brandColor,
        textColor: "#f8fafc",
        priority: 2
      });
    }
  });

  // 4. Cold/Hot Aisle Containment Sliding End Doors, Blanking Panels & Translucent Roof
  if (hasContainment && row2Count > 0) {
    const doorFill = hasColdAisle ? "#0284c7" : "#ea580c";
    const doorStroke = hasColdAisle ? "#38bdf8" : "#fb923c";
    const roofGrad = hasColdAisle ? "url(#polycarbRoofCold)" : "url(#polycarbRoofHot)";

    const renderEndDoor = (xPos) => {
      const midY = (aisleY1 + aisleY2) / 2;
      const doorPoly = poly([
        [xPos, aisleY1, 0], [xPos, aisleY2, 0],
        [xPos, aisleY2, rackHeightM], [xPos, aisleY1, rackHeightM]
      ]);
      const splitTop = project(xPos, midY, rackHeightM);
      const splitBot = project(xPos, midY, 0);
      const h1a = project(xPos, midY - 0.06, rackHeightM * 0.55);
      const h1b = project(xPos, midY - 0.06, rackHeightM * 0.35);
      const h2a = project(xPos, midY + 0.06, rackHeightM * 0.55);
      const h2b = project(xPos, midY + 0.06, rackHeightM * 0.35);
      return `
        <g class="iso-containment-door">
          <polygon points="${doorPoly}" fill="${doorFill}" fill-opacity="0.20" stroke="${doorStroke}" stroke-width="1.3"/>
          <line x1="${splitTop[0]}" y1="${splitTop[1]}" x2="${splitBot[0]}" y2="${splitBot[1]}" stroke="${doorStroke}" stroke-width="1"/>
          <line x1="${h1a[0]}" y1="${h1a[1]}" x2="${h1b[0]}" y2="${h1b[1]}" stroke="#f8fafc" stroke-width="1.6" stroke-linecap="round"/>
          <line x1="${h2a[0]}" y1="${h2a[1]}" x2="${h2b[0]}" y2="${h2b[1]}" stroke="#f8fafc" stroke-width="1.6" stroke-linecap="round"/>
        </g>
      `;
    };

    // Sealed Side Blanking Panels (e.g. N+1 single-sided UPS/PDU or odd rack bay closure)
    for (const panel of containmentBlankingPanels) {
      const y1Box = panel.row === 1 ? panel.y - 0.02 : panel.y;
      const y2Box = panel.row === 1 ? panel.y : panel.y + 0.02;
      drawables.push({
        x1: panel.x1, x2: panel.x2,
        y1: y1Box, y2: y2Box,
        z1: 0, z2: panel.h - 0.02,
        render: () => {
          const wallPoly = poly([
            [panel.x1, panel.y, 0], [panel.x2, panel.y, 0],
            [panel.x2, panel.y, panel.h], [panel.x1, panel.y, panel.h]
          ]);
          const midX = (panel.x1 + panel.x2) / 2;
          const midTop = project(midX, panel.y, panel.h);
          const midBot = project(midX, panel.y, 0);
          return `
            <g class="iso-containment-blanking">
              <polygon points="${wallPoly}" fill="${doorFill}" fill-opacity="0.28" stroke="${doorStroke}" stroke-width="1.2"/>
              <line x1="${midTop[0]}" y1="${midTop[1]}" x2="${midBot[0]}" y2="${midBot[1]}" stroke="#bae6fd" stroke-width="0.9" stroke-opacity="0.6"/>
            </g>
          `;
        }
      });
      addProjectedBoxObstacle(cabinetObstacles, panel.x1, panel.x2, y1Box, y2Box, 0, panel.h, 1);
    }

    // Back-Left Sliding Door
    drawables.push({
      x1: containmentStartX - 0.01, x2: containmentStartX + 0.01,
      y1: aisleY1, y2: aisleY2, z1: 0, z2: rackHeightM - 0.02,
      render: () => renderEndDoor(containmentStartX)
    });
    addProjectedBoxObstacle(cabinetObstacles, containmentStartX - 0.01, containmentStartX + 0.01, aisleY1, aisleY2, 0, rackHeightM, 1);

    // Front-Right Sliding Door
    drawables.push({
      x1: containmentEndX - 0.01, x2: containmentEndX + 0.01,
      y1: aisleY1, y2: aisleY2, z1: 0, z2: rackHeightM - 0.02,
      render: () => renderEndDoor(containmentEndX)
    });
    addProjectedBoxObstacle(cabinetObstacles, containmentEndX - 0.01, containmentEndX + 0.01, aisleY1, aisleY2, 0, rackHeightM, 1);

    if (showRoofContainment) {
      drawables.push({
        x1: containmentStartX, x2: containmentEndX,
        y1: aisleY1, y2: aisleY2, z1: rackHeightM - 0.02, z2: rackHeightM,
        render: () => {
          const roofPts = poly([
            [containmentStartX, aisleY1, rackHeightM],
            [containmentEndX, aisleY1, rackHeightM],
            [containmentEndX, aisleY2, rackHeightM],
            [containmentStartX, aisleY2, rackHeightM]
          ]);
          // Extruded aluminum mullions aligned with every rack bay AND aligned confined electrical bays
          const mullionXs = new Set();
          for (const r of racks.filter(item => item.row === 1)) {
            mullionXs.add(parseFloat(r.x.toFixed(3)));
          }
          for (const eq of [...electrical.ups, ...electrical.pdus]) {
            if (eq.isInRowAligned && confineInRowPower) {
              mullionXs.add(parseFloat(eq.x.toFixed(3)));
            }
          }
          let mullions = "";
          for (const mx of mullionXs) {
            if (mx <= containmentStartX + 0.02 || mx >= containmentEndX - 0.02) continue;
            const m1 = project(mx, aisleY1, rackHeightM);
            const m2 = project(mx, aisleY2, rackHeightM);
            mullions += `<line x1="${m1[0]}" y1="${m1[1]}" x2="${m2[0]}" y2="${m2[1]}" stroke="#bae6fd" stroke-width="0.9" stroke-opacity="0.58"/>`;
          }
          return `
            <g class="iso-containment-roof">
              <polygon points="${roofPts}" fill="${roofGrad}" stroke="${doorStroke}" stroke-width="1.3"/>
              ${mullions}
            </g>
          `;
        }
      });

      const roofSlices = 6;
      for (let s = 0; s < roofSlices; s++) {
        const sx1 = containmentStartX + (containmentEndX - containmentStartX) * (s / roofSlices);
        const sx2 = containmentStartX + (containmentEndX - containmentStartX) * ((s + 1) / roofSlices);
        addProjectedBoxObstacle(cabinetObstacles, sx1, sx2, aisleY1, aisleY2, rackHeightM - 0.02, rackHeightM, 2);
      }

      labelRequests.push({
        anchor: project(containmentEndX, (aisleY1 + aisleY2) / 2, rackHeightM * 0.55),
        dx: 92, dy: 8,
        text: hasColdAisle ? `❄ PASILLO FRÍO (${aisleWidthM.toFixed(2)} m)` : `🔥 PASILLO CALIENTE (${aisleWidthM.toFixed(2)} m)`,
        borderColor: doorStroke,
        textColor: doorStroke,
        priority: 2
      });
    }
  }

  // Sort floor-standing drawables strictly back-to-front using topological AABB occlusion ordering
  function sortDrawablesBackToFront(items) {
    const n = items.length;
    const eps = 0.005;
    const adj = Array.from({ length: n }, () => []);
    const indeg = new Array(n).fill(0);
    const keys = items.map(it => ((it.x1 + it.x2) + (it.y1 + it.y2) + (it.z1 + it.z2)) * 0.5);

    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const A = items[i], B = items[j];
        const aBeforeB_X = A.x2 <= B.x1 + eps;
        const aBeforeB_Y = A.y2 <= B.y1 + eps;
        const aBeforeB_Z = A.z2 <= B.z1 + eps;
        const bBeforeA_X = B.x2 <= A.x1 + eps;
        const bBeforeA_Y = B.y2 <= A.y1 + eps;
        const bBeforeA_Z = B.z2 <= A.z1 + eps;

        const bCanOccludeA = !(bBeforeA_X || bBeforeA_Y || bBeforeA_Z) && (aBeforeB_X || aBeforeB_Y || aBeforeB_Z);
        const aCanOccludeB = !(aBeforeB_X || aBeforeB_Y || aBeforeB_Z) && (bBeforeA_X || bBeforeA_Y || bBeforeA_Z);

        if (bCanOccludeA && !aCanOccludeB) {
          adj[i].push(j);
          indeg[j]++;
        } else if (aCanOccludeB && !bCanOccludeA) {
          adj[j].push(i);
          indeg[i]++;
        }
      }
    }

    const visited = new Array(n).fill(false);
    const ordered = [];
    for (let step = 0; step < n; step++) {
      let best = -1;
      for (let i = 0; i < n; i++) {
        if (!visited[i] && indeg[i] === 0 && (best === -1 || keys[i] < keys[best])) {
          best = i;
        }
      }
      if (best === -1) {
        for (let i = 0; i < n; i++) {
          if (!visited[i] && (best === -1 || keys[i] < keys[best])) best = i;
        }
      }
      visited[best] = true;
      ordered.push(items[best]);
      for (const nxt of adj[best]) indeg[nxt]--;
    }
    return ordered;
  }

  const sortedCabinetElements = sortDrawablesBackToFront(drawables).map(d => d.render());

  // 5. Suspended Overhead Wire-Mesh Cable Trays (BOTH Row 1 and Row 2, metallic slate only — no yellow bars)
  const trayElements = [];
  if (showOverheadTrays) {
    const trayH = Math.min(roomH - 0.22, rackHeightM + 0.42);
    const sortedTrays = [...trays].sort((a, b) => a.y - b.y);
    for (const t of sortedTrays) {
      const rodXs = [t.x1 + 0.20, (t.x1 + t.x2) / 2, t.x2 - 0.20];
      let rodsSvg = "";
      for (const rx of rodXs) {
        const rTop = project(rx, t.y, roomH);
        const rBot = project(rx, t.y, trayH);
        rodsSvg += `<line x1="${rTop[0]}" y1="${rTop[1]}" x2="${rBot[0]}" y2="${rBot[1]}" stroke="#64748b" stroke-width="0.9" stroke-dasharray="2,2"/>`;
        const rodSlices = 3;
        for (let rs = 0; rs < rodSlices; rs++) {
          const rz1 = trayH + (roomH - trayH) * (rs / rodSlices);
          const rz2 = trayH + (roomH - trayH) * ((rs + 1) / rodSlices);
          addProjectedBoxObstacle(trayObstacles, rx - 0.03, rx + 0.03, t.y - 0.03, t.y + 0.03, rz1, rz2, 2);
        }
      }

      const bY1 = t.y - 0.14;
      const bY2 = t.y + 0.14;
      const bZ1 = trayH;
      const bZ2 = trayH + 0.05;
      const basketTop = poly([[t.x1, bY1, bZ2], [t.x2, bY1, bZ2], [t.x2, bY2, bZ2], [t.x1, bY2, bZ2]]);
      const basketFront = poly([[t.x1, bY2, bZ1], [t.x2, bY2, bZ1], [t.x2, bY2, bZ2], [t.x1, bY2, bZ2]]);
      const basketEnd = poly([[t.x2, bY1, bZ1], [t.x2, bY2, bZ1], [t.x2, bY2, bZ2], [t.x2, bY1, bZ2]]);

      let meshRungs = "";
      for (let mx = t.x1 + 0.25; mx < t.x2 - 0.10; mx += 0.35) {
        const mA = project(mx, bY1, bZ2);
        const mB = project(mx, bY2, bZ2);
        meshRungs += `<line x1="${mA[0]}" y1="${mA[1]}" x2="${mB[0]}" y2="${mB[1]}" stroke="#475569" stroke-width="0.7" stroke-opacity="0.75"/>`;
      }

      const traySlices = 8;
      for (let ts = 0; ts < traySlices; ts++) {
        const tx1 = t.x1 + (t.x2 - t.x1) * (ts / traySlices);
        const tx2 = t.x1 + (t.x2 - t.x1) * ((ts + 1) / traySlices);
        addProjectedBoxObstacle(trayObstacles, tx1, tx2, bY1, bY2, bZ1, bZ2, 4);
      }

      trayElements.push(`
        <g class="iso-overhead-tray" data-row="${t.row}">
          ${rodsSvg}
          <polygon points="${basketEnd}" fill="#0f172a" stroke="#64748b" stroke-width="0.8"/>
          <polygon points="${basketFront}" fill="#1e293b" stroke="#94a3b8" stroke-width="0.8"/>
          <polygon points="${basketTop}" fill="#0f172a" stroke="#94a3b8" stroke-width="0.9" stroke-dasharray="3,2"/>
          ${meshRungs}
        </g>
      `);
    }
  }

  // 6. Topmost Screen-Space Collision-Free & Obstacle-Aware Labels Overlay
  const placedRects = [
    { x1: 20, y1: 20, x2: 315, y2: 78 },
    { x1: width - 418, y1: height - 72, x2: width - 18, y2: height - 12 }
  ];

  const overlapArea = (a, b) => {
    const ox = Math.max(0, Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1));
    const oy = Math.max(0, Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1));
    return ox * oy;
  };

  const segIntersectsRect = (x1, y1, x2, y2, r) => {
    const steps = 6;
    for (let k = 1; k < steps; k++) {
      const t = k / steps;
      const sx = x1 + (x2 - x1) * t;
      const sy = y1 + (y2 - y1) * t;
      if (sx >= r.x1 && sx <= r.x2 && sy >= r.y1 && sy <= r.y2) return true;
    }
    return false;
  };

  const candidateOffsets = [[0, 0]];
  const rings = [20, 38, 56, 78, 102, 128, 158];
  const dirs = [
    [0, -1], [0, 1], [1, 0], [-1, 0],
    [0.86, -0.5], [-0.86, -0.5], [0.86, 0.5], [-0.86, 0.5],
    [0.5, -0.86], [-0.5, -0.86], [0.5, 0.86], [-0.5, 0.86]
  ];
  for (const rad of rings) {
    for (const [ux, uy] of dirs) {
      candidateOffsets.push([Math.round(ux * rad), Math.round(uy * rad)]);
    }
  }

  const sortedLabels = [...labelRequests].sort((a, b) => a.priority - b.priority);
  const labelElements = [];

  for (const lbl of sortedLabels) {
    const pillW = Math.max(44, Math.round(lbl.text.length * 5.2 + 14));
    const pillH = 14;
    const baseX = lbl.anchor[0] + lbl.dx;
    const baseY = lbl.anchor[1] + lbl.dy;
    const pad = 5;

    let bestChoice = null;

    const evaluateCandidate = (cx, cy) => {
      const rect = {
        x1: cx - pillW / 2 - pad,
        y1: cy - pillH / 2 - pad,
        x2: cx + pillW / 2 + pad,
        y2: cy + pillH / 2 + pad
      };
      const collidesLabel = placedRects.some(r =>
        rect.x1 < r.x2 && rect.x2 > r.x1 && rect.y1 < r.y2 && rect.y2 > r.y1
      );
      if (collidesLabel) return null;

      let trayPenalty = 0;
      for (const tr of trayObstacles) trayPenalty += overlapArea(rect, tr);

      let cabPenalty = 0;
      for (const cb of cabinetObstacles) cabPenalty += overlapArea(rect, cb);

      let crossCount = 0;
      for (const r of placedRects) {
        if (segIntersectsRect(lbl.anchor[0], lbl.anchor[1], cx, cy, r)) crossCount++;
      }

      const distFromPreferred = Math.hypot(cx - baseX, cy - baseY);
      const score = distFromPreferred + trayPenalty * 800 + cabPenalty * 180 + crossCount * 35;
      return { cx, cy, rect, score };
    };

    for (const [ox, oy] of candidateOffsets) {
      const cx = Math.max(pillW / 2 + 10, Math.min(width - pillW / 2 - 10, baseX + ox));
      const cy = Math.max(pillH / 2 + 10, Math.min(height - pillH / 2 - 10, baseY + oy));
      const cand = evaluateCandidate(cx, cy);
      if (cand && (!bestChoice || cand.score < bestChoice.score)) {
        bestChoice = cand;
        if (cand.score < 0.1) break;
      }
    }

    if (!bestChoice) {
      for (let gy = pillH / 2 + 14; gy <= height - pillH / 2 - 14; gy += 18) {
        for (let gx = pillW / 2 + 14; gx <= width - pillW / 2 - 14; gx += 28) {
          const cand = evaluateCandidate(gx, gy);
          if (cand && (!bestChoice || cand.score < bestChoice.score)) {
            bestChoice = cand;
          }
        }
      }
    }

    const chosenX = bestChoice ? bestChoice.cx : Math.max(pillW / 2 + 10, Math.min(width - pillW / 2 - 10, baseX));
    const chosenY = bestChoice ? bestChoice.cy : Math.max(pillH / 2 + 10, Math.min(height - pillH / 2 - 10, baseY));
    const finalRect = bestChoice ? bestChoice.rect : {
      x1: chosenX - pillW / 2 - pad, y1: chosenY - pillH / 2 - pad,
      x2: chosenX + pillW / 2 + pad, y2: chosenY + pillH / 2 + pad
    };
    placedRects.push(finalRect);

    labelElements.push(`
      <g class="iso-callout-label">
        <line x1="${lbl.anchor[0]}" y1="${lbl.anchor[1]}" x2="${chosenX}" y2="${chosenY}"
              stroke="${lbl.borderColor}" stroke-width="0.9" stroke-opacity="0.78"/>
        <circle cx="${lbl.anchor[0]}" cy="${lbl.anchor[1]}" r="2.1" fill="${lbl.borderColor}"/>
        <rect x="${chosenX - pillW / 2}" y="${chosenY - pillH / 2}" width="${pillW}" height="${pillH}"
              fill="#020617" fill-opacity="0.92" stroke="${lbl.borderColor}" stroke-width="0.9" rx="3"/>
        <text x="${chosenX}" y="${chosenY + 2.8}" fill="${lbl.textColor}" font-size="7.2" font-weight="bold" text-anchor="middle">${lbl.text}</text>
      </g>
    `);
  }

  // 7. Studio Watermark & Dynamic Technical Legend Stamp
  const containmentBadge = hasColdAisle ? "Pasillo Frío" : (hasHotAisle ? "Pasillo Caliente" : "Pasillo Abierto");
  const upsAlignedAny = electrical.ups.some(u => u.isInRowAligned);
  const pduAlignedAny = electrical.pdus.some(p => p.isInRowAligned);
  const upsPlacementTag = upsAlignedAny ? (confineInRowPower && hasContainment ? "In-Row Confinado" : "In-Row") : "Perimetral";
  const pduPlacementTag = pduAlignedAny ? (confineInRowPower && hasContainment ? "In-Row Confinado" : "In-Row") : "Perimetral";
  const legendDetails = `${containmentBadge} • UPS ${upsRedundancy} (${upsKw}kW ${upsPlacementTag})${floorPduType !== 'none' ? ` • PDU ${pduPlacementTag}` : ''}${tab ? ' • Tablero AC' : ''} • ${coolingStrategy}`;
  const headerStamp = `
    <g transform="translate(25, 25)">
      <rect width="285" height="46" fill="#030712" fill-opacity="0.88" stroke="#1e293b" stroke-width="1" rx="4"/>
      <text x="14" y="20" fill="#ffffff" font-size="12" font-weight="900">MT<tspan fill="#00A3E0">Net</tspan> <tspan fill="#f59e0b" font-size="10">3D ISOMÉTRICO HIPERREALISTA</tspan></text>
      <text x="14" y="35" fill="#94a3b8" font-size="8">${state.project?.client || "Cliente MTNet"} • ${brandName}</text>
    </g>

    <g transform="translate(${width - 413}, ${height - 65})">
      <rect width="390" height="50" fill="#030712" fill-opacity="0.92" stroke="#334155" stroke-width="1" rx="4"/>
      <circle cx="15" cy="18" r="4" fill="${brandColor}"/>
      <text x="26" y="21" fill="#f8fafc" font-size="8.5" font-weight="bold">${brandName}</text>
      <text x="26" y="36" fill="#94a3b8" font-size="6.8">${legendDetails}</text>
    </g>
  `;

  container.innerHTML = `
    <div style="position: relative; width: 100%; border-radius: 8px; overflow: hidden; background: radial-gradient(circle at 50% 30%, #0d1527 0%, #020617 100%);">
      <div id="isoSvgViewport">
        <svg id="isoHyperSvg" viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none font-sans">
          ${defs}
          ${backgroundElements.join("\n")}
          ${sortedCabinetElements.join("\n")}
          ${trayElements.join("\n")}
          <g class="iso-labels-layer">${labelElements.join("\n")}</g>
          ${headerStamp}
        </svg>
      </div>

      <div id="nanoBananaRenderOverlay" style="display: none; position: relative; width: 100%; text-align: center;">
        <img id="nanoBananaRenderImg" src="" style="width: 100%; max-height: 640px; object-fit: contain; border-radius: 8px;" alt="MTNet Nano Banana Render">
      </div>

      <div id="nanoBananaPromptDrawer" style="display: none; background: rgba(3, 7, 18, 0.95); border-top: 1px solid #334155; padding: 1rem; font-size: 0.8rem; color: #cbd5e1;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;">
          <strong style="color: #fbbf24;">🍌 Prompt Enviado a Nano Banana:</strong>
          <button id="btnClosePromptDrawer" style="background: none; border: none; color: #94a3b8; cursor: pointer;">✕ Cerrar</button>
        </div>
        <pre id="txtNanoBananaPrompt" style="white-space: pre-wrap; font-family: monospace; font-size: 0.75rem; background: #0f172a; padding: 0.75rem; border-radius: 4px; border: 1px solid #1e293b; max-height: 140px; overflow-y: auto; color: #94a3b8;"></pre>
      </div>
    </div>
  `;
}
