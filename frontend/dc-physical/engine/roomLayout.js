// Shared Room Layout Geometry Solver for 2D CAD & 3D Isometric Viewers
// Ensures exact 1:1 coordinate parity (x, y, width, depth, height) and collision-free placement.

function mergeIntervals(intervals) {
  if (!intervals.length) return [];
  const sorted = [...intervals].sort((a, b) => a[0] - b[0]);
  const merged = [[sorted[0][0], sorted[0][1]]];
  for (let i = 1; i < sorted.length; i++) {
    const prev = merged[merged.length - 1];
    const [s, e] = sorted[i];
    if (s <= prev[1] + 0.02) {
      prev[1] = Math.max(prev[1], e);
    } else {
      merged.push([s, e]);
    }
  }
  return merged;
}

function computeUncoveredSpans(startX, endX, intervals, minGap = 0.08) {
  const merged = mergeIntervals(
    intervals
      .map(([a, b]) => [Math.max(startX, a), Math.min(endX, b)])
      .filter(([a, b]) => b > a)
  );
  const gaps = [];
  let cursor = startX;
  for (const [s, e] of merged) {
    if (s - cursor > minGap) {
      gaps.push([parseFloat(cursor.toFixed(3)), parseFloat(s.toFixed(3))]);
    }
    cursor = Math.max(cursor, e);
  }
  if (endX - cursor > minGap) {
    gaps.push([parseFloat(cursor.toFixed(3)), parseFloat(endX.toFixed(3))]);
  }
  return gaps;
}

/**
 * Computes physical 3D/2D coordinates (in meters) for all room elements.
 * @param {object} state Application state
 * @returns {object} Resolved room layout geometry
 */
export function computeRoomLayout(state) {
  const room = state?.room || {};
  const racksCfg = state?.racks || {};
  const elecCfg = state?.electrical || {};
  const coolCfg = state?.cooling || {};

  const roomL = Math.max(3.5, Number(room.lengthM) || 8.0);
  const roomW = Math.max(3.0, Number(room.widthM) || 6.0);
  const roomH = Math.max(2.4, Number(room.heightM) || 3.2);

  const doorWidthCm = Number(room.doorWidthCm) || 90;
  const doorWidthM = Math.max(0.5, Math.min(2.5, doorWidthCm / 100));
  const doorHeightM = Math.min(roomH - 0.15, Math.max(1.8, (Number(room.doorHeightCm) || 210) / 100));

  const rackCount = Math.max(1, Number(racksCfg.count) || 8);
  const rackWidthM = (Number(racksCfg.widthMm) || 600) / 1000;
  const rackDepthM = (Number(racksCfg.depthMm) || 1200) / 1000;
  const rackHeightU = Number(racksCfg.heightU) || 42;
  const rackHeightM = rackHeightU === 48 ? 2.25 : (rackHeightU === 45 ? 2.12 : 2.0);
  const targetKw = Number(state?.itLoad?.targetKw) || (rackCount * 5.0);
  const kwPerRack = targetKw / rackCount;

  const coolingStrategy = coolCfg.strategy || "InRow DX";
  const isPerimetral = coolingStrategy === "Perimetral DX";
  const coolingRedundancy = coolCfg.redundancy || "N+1";
  const aisleContainment = coolCfg.aisleContainment || "cold";
  const hasColdAisle = aisleContainment === "cold";
  const hasHotAisle = aisleContainment === "hot";
  const hasContainment = hasColdAisle || hasHotAisle;
  const aisleWidthM = 1.2;

  const upsRedundancy = (elecCfg.upsRedundancy || "2N").toUpperCase();
  const is2N = upsRedundancy === "2N";
  const isUpsInRow = elecCfg.upsLayout === "inrow";
  const floorPduType = elecCfg.floorPduType || "none";
  const isPduInRow = floorPduType === "inrow";
  const confineInRowPower = elecCfg.confineInRowPower !== false;
  const includeMainPanel = elecCfg.includeMainPanel !== false;
  const upsKw = Number(elecCfg.upsCapacityKw) || 40;
  const pos = elecCfg.positions || {};

  const row1Count = Math.ceil(rackCount / 2);
  const row2Count = rackCount - row1Count;

  const inRowW = 0.30;
  const inRowGap = 0.06;
  const rackGap = 0.05;
  const racksOffset = isPerimetral ? 0 : (inRowW + inRowGap);

  const row1Len = racksOffset + (row1Count > 0 ? row1Count * rackWidthM + (row1Count - 1) * rackGap : 0);
  const row2Len = racksOffset + (row2Count > 0 ? row2Count * rackWidthM + (row2Count - 1) * rackGap : 0);
  const racksSpanLen = Math.max(row1Len, row2Len);

  // Electrical cabinet dimensions
  const upsW = 0.75;
  const upsD = 0.80;
  const upsHPerim = 1.90;
  const upsHInRow = Math.min(rackHeightM, 2.0);
  const pduW = 0.65;
  const pduD = 0.80;
  const pduHPerim = 1.90;
  const pduHInRow = Math.min(rackHeightM, 2.0);
  // Tight baying gap matching rackGap (0.05m) so aligned in-row equipment sits flush in continuity with racks
  const inRowEqGap = 0.05;
  const pairEqGap = 0.05;

  // Compute extra right-side length needed by in-row electrical equipment
  const row1HasUps = isUpsInRow;
  const row1HasPdu = isPduInRow && (is2N || !isUpsInRow || row2Count === 0);
  const row2HasUps = isUpsInRow && is2N && row2Count > 0;
  const row2HasPdu = isPduInRow && (is2N || (isUpsInRow && row2Count > 0));

  const row1Extra = (row1HasUps ? inRowEqGap + upsW : 0) + (row1HasPdu ? (row1HasUps ? pairEqGap : inRowEqGap) + pduW : 0);
  const row2Extra = (row2HasUps ? inRowEqGap + upsW : 0) + (row2HasPdu ? (row2HasUps ? pairEqGap : inRowEqGap) + pduW : 0);
  const rightExtra = Math.max(row1Extra, row2Extra);

  // Start X leaves ~1.8m clearance on left unless room length requires shifting left
  let startX = 1.80;
  if (startX + racksSpanLen + rightExtra > roomL - 0.20) {
    const minDoorClearX = Math.min(doorWidthM + 0.15, Math.max(0.45, roomL - 0.20 - racksSpanLen));
    startX = Math.max(0.90, minDoorClearX, roomL - 0.20 - racksSpanLen - rightExtra);
    startX = Math.min(startX, Math.max(0.45, roomL - 0.20 - racksSpanLen));
  }
  const containmentStartX = startX;
  const racksContainmentEndX = parseFloat((startX + racksSpanLen).toFixed(3));

  // Vertical row centering
  const bandDepth = row2Count > 0 ? (rackDepthM * 2 + aisleWidthM) : rackDepthM;
  const row1Y = Math.max(0.25, (roomW - bandDepth) / 2);
  const aisleY1 = row1Y + rackDepthM;
  const aisleY2 = aisleY1 + aisleWidthM;
  const row2Y = row2Count > 0 ? aisleY2 : row1Y;

  // Access door on left wall (bottom-left)
  const doorY = Math.max(0.20, Math.min(roomW - doorWidthM - 0.15, roomW - 1.20));
  const door = {
    x: 0,
    y: doorY,
    widthM: doorWidthM,
    widthCm: doorWidthCm,
    heightM: doorHeightM
  };

  // InRow & Server Rack placement
  const inRows = [];
  const racks = [];

  if (!isPerimetral) {
    inRows.push({
      id: "inrow1",
      row: 1,
      label: "InRow 1",
      x: startX,
      y: row1Y,
      w: inRowW,
      d: rackDepthM,
      h: rackHeightM,
      facingAisle: "+y"
    });
  }
  for (let i = 0; i < row1Count; i++) {
    racks.push({
      num: i + 1,
      row: 1,
      x: startX + racksOffset + i * (rackWidthM + rackGap),
      y: row1Y,
      w: rackWidthM,
      d: rackDepthM,
      h: rackHeightM,
      facingAisle: "+y"
    });
  }

  if (row2Count > 0) {
    if (!isPerimetral) {
      inRows.push({
        id: "inrow2",
        row: 2,
        label: `InRow 2 (${coolingRedundancy})`,
        x: startX,
        y: row2Y,
        w: inRowW,
        d: rackDepthM,
        h: rackHeightM,
        facingAisle: "-y"
      });
    }
    for (let i = 0; i < row2Count; i++) {
      racks.push({
        num: row1Count + i + 1,
        row: 2,
        x: startX + racksOffset + i * (rackWidthM + rackGap),
        y: row2Y,
        w: rackWidthM,
        d: rackDepthM,
        h: rackHeightM,
        facingAisle: "-y"
      });
    }
  }

  const clampEq = (x, y, w, d) => ({
    x: parseFloat(Math.max(0.05, Math.min(roomL - w - 0.05, x)).toFixed(3)),
    y: parseFloat(Math.max(0.05, Math.min(roomW - d - 0.05, y)).toFixed(3))
  });

  // Base occupied 2D rectangles (exact cabinet footprints + door swing)
  const occupied = [
    ...inRows.map(u => ({ x1: u.x, y1: u.y, x2: u.x + u.w, y2: u.y + u.d })),
    ...racks.map(r => ({ x1: r.x, y1: r.y, x2: r.x + r.w, y2: r.y + r.d })),
    { x1: 0, y1: door.y - 0.16, x2: door.widthM + 0.22, y2: door.y + door.widthM + 0.16 }
  ];

  const overlapsList = (list, x, y, w, d, pad = 0.04) => {
    const x1 = x - pad;
    const y1 = y - pad;
    const x2 = x + w + pad;
    const y2 = y + d + pad;
    return list.some(o => x1 < o.x2 && x2 > o.x1 && y1 < o.y2 && y2 > o.y1);
  };

  // Track requested electrical cabinets
  // Row 1 aligned cabinets align flush on aisleY1 (defY = aisleY1 - d, facing = "+y")
  // Row 2 aligned cabinets align flush on aisleY2 (defY = aisleY2, facing = "-y")
  const eqSpecs = [];
  if (is2N) {
    eqSpecs.push({
      target: "ups",
      key: "upsA",
      defX: racksContainmentEndX + inRowEqGap,
      defY: isUpsInRow ? (row2Count > 0 ? aisleY1 - upsD : row1Y) : 0.30,
      row: isUpsInRow ? 1 : null,
      defFacing: "+y",
      w: upsW, d: upsD,
      isPerimeter: !isUpsInRow,
      meta: {
        id: "upsA", label: "UPS A (2N)", line2: `${upsKw} kW`,
        line3: isUpsInRow ? (hasContainment && confineInRowPower ? "In-Row Confinado" : "In-Row") : "Perimetral",
        color: "#00A3E0", fillTop: "#0284c7", ledColor: "#38bdf8",
        h: isUpsInRow ? upsHInRow : upsHPerim
      }
    });
    eqSpecs.push({
      target: "ups",
      key: "upsB",
      defX: racksContainmentEndX + inRowEqGap,
      defY: isUpsInRow ? (row2Count > 0 ? aisleY2 : row1Y + upsD + 0.18) : 1.30,
      row: isUpsInRow && row2Count > 0 ? 2 : null,
      defFacing: isUpsInRow && row2Count > 0 ? "-y" : "+y",
      w: upsW, d: upsD,
      isPerimeter: !isUpsInRow,
      meta: {
        id: "upsB", label: "UPS B (2N)", line2: `${upsKw} kW`,
        line3: isUpsInRow ? (hasContainment && confineInRowPower ? "In-Row Confinado" : "In-Row") : "Perimetral",
        color: "#10b981", fillTop: "#059669", ledColor: "#34d399",
        h: isUpsInRow ? upsHInRow : upsHPerim
      }
    });
    if (floorPduType !== "none") {
      const pduIsPerim = !isPduInRow;
      const inRowPduX = isUpsInRow ? (racksContainmentEndX + inRowEqGap + upsW + pairEqGap) : (racksContainmentEndX + inRowEqGap);
      eqSpecs.push({
        target: "pdu",
        key: "floorPduA",
        defX: pduIsPerim ? 0.30 : inRowPduX,
        defY: pduIsPerim ? 2.35 : (row2Count > 0 ? aisleY1 - pduD : row1Y),
        row: !pduIsPerim ? 1 : null,
        defFacing: "+y",
        w: pduW, d: pduD,
        isPerimeter: pduIsPerim,
        meta: {
          id: "floorPduA", label: "PDU PISO A", line2: "RPP-A 84P",
          line3: !pduIsPerim ? (hasContainment && confineInRowPower ? "Ruta A Confinada" : "Ruta A In-Row") : "Ruta A (Muro)",
          color: "#00A3E0", fillTop: "#0284c7",
          h: !pduIsPerim ? pduHInRow : pduHPerim
        }
      });
      eqSpecs.push({
        target: "pdu",
        key: "floorPduB",
        defX: pduIsPerim ? 0.30 : inRowPduX,
        defY: pduIsPerim ? 3.35 : (row2Count > 0 ? aisleY2 : row1Y + pduD + 0.18),
        row: !pduIsPerim && row2Count > 0 ? 2 : null,
        defFacing: !pduIsPerim && row2Count > 0 ? "-y" : "+y",
        w: pduW, d: pduD,
        isPerimeter: pduIsPerim,
        meta: {
          id: "floorPduB", label: "PDU PISO B", line2: "RPP-B 84P",
          line3: !pduIsPerim ? (hasContainment && confineInRowPower ? "Ruta B Confinada" : "Ruta B In-Row") : "Ruta B (Muro)",
          color: "#10b981", fillTop: "#059669",
          h: !pduIsPerim ? pduHInRow : pduHPerim
        }
      });
    }
  } else {
    eqSpecs.push({
      target: "ups",
      key: "upsModular",
      defX: racksContainmentEndX + inRowEqGap,
      defY: isUpsInRow ? (row2Count > 0 ? aisleY1 - upsD : row1Y) : 0.45,
      row: isUpsInRow ? 1 : null,
      defFacing: "+y",
      w: upsW, d: upsD,
      isPerimeter: !isUpsInRow,
      meta: {
        id: "upsModular", label: `UPS MODULAR (${upsRedundancy})`, shortLabel: "UPS MODULAR",
        line2: `${upsKw} kW (${upsRedundancy})`,
        line3: isUpsInRow ? (hasContainment && confineInRowPower ? "In-Row Confinado" : "In-Row") : "Perimetral",
        color: "#a855f7", fillTop: "#9333ea", ledColor: "#c084fc",
        h: isUpsInRow ? upsHInRow : upsHPerim
      }
    });
    if (floorPduType !== "none") {
      const pduIsPerim = !isPduInRow;
      let defPduX = 0.30;
      let defPduY = 1.65;
      let pduRow = null;
      let pduFacing = "+y";
      if (!pduIsPerim) {
        if (isUpsInRow && row2Count > 0) {
          defPduX = racksContainmentEndX + inRowEqGap;
          defPduY = aisleY2;
          pduRow = 2;
          pduFacing = "-y";
        } else if (!isUpsInRow) {
          defPduX = racksContainmentEndX + inRowEqGap;
          defPduY = row2Count > 0 ? (aisleY1 - pduD) : row1Y;
          pduRow = 1;
          pduFacing = "+y";
        } else {
          defPduX = racksContainmentEndX + inRowEqGap + upsW + pairEqGap;
          defPduY = row1Y;
          pduRow = 1;
          pduFacing = "+y";
        }
      }
      eqSpecs.push({
        target: "pdu",
        key: "floorPdu",
        defX: defPduX, defY: defPduY,
        row: pduRow,
        defFacing: pduFacing,
        w: pduW, d: pduD,
        isPerimeter: pduIsPerim,
        meta: {
          id: "floorPdu", label: `PDU PISO (${upsRedundancy})`, shortLabel: "PDU PISO",
          line2: "RPP 84P",
          line3: !pduIsPerim ? (hasContainment && confineInRowPower ? "Confinado en Fila" : `In-Row (${upsRedundancy})`) : `Muro (${upsRedundancy})`,
          color: "#f59e0b", fillTop: "#d97706",
          h: !pduIsPerim ? pduHInRow : pduHPerim
        }
      });
    }
  }

  const resolvedMap = new Map();
  const deferredPerimeter = [];

  // Pass 1: Resolve explicitly dragged equipment & valid In-Row placements
  for (const spec of eqSpecs) {
    if (pos[spec.key]) {
      const clamped = clampEq(pos[spec.key].x, pos[spec.key].y, spec.w, spec.d);
      occupied.push({ x1: clamped.x, y1: clamped.y, x2: clamped.x + spec.w, y2: clamped.y + spec.d });
      // Detect whether dragged coordinates align with Row 1 or Row 2
      let alignedRow = null;
      let isInRowAligned = false;
      if (row2Count > 0 && clamped.x >= containmentStartX - 0.15) {
        if (Math.abs((clamped.y + spec.d) - aisleY1) <= 0.30 || (clamped.y >= row1Y - 0.15 && clamped.y + spec.d <= aisleY1 + 0.15)) {
          alignedRow = 1;
          isInRowAligned = !spec.isPerimeter;
        } else if (Math.abs(clamped.y - aisleY2) <= 0.30 || (clamped.y >= aisleY2 - 0.15 && clamped.y + spec.d <= row2Y + rackDepthM + 0.15)) {
          alignedRow = 2;
          isInRowAligned = !spec.isPerimeter;
        }
      }
      resolvedMap.set(spec.key, { ...clamped, row: alignedRow, isInRowAligned });
    } else if (!spec.isPerimeter) {
      const inBoundsX = spec.defX >= 0.05 && (spec.defX + spec.w) <= (roomL - 0.05);
      const inBoundsY = spec.defY >= 0.05 && (spec.defY + spec.d) <= (roomW - 0.05);
      const rowClearOfAisle = row2Count === 0 || (spec.row === 1 ? (spec.defY + spec.d <= aisleY1 + 0.002) : (spec.defY >= aisleY2 - 0.002));
      if (inBoundsX && inBoundsY && rowClearOfAisle && !overlapsList(occupied, spec.defX, spec.defY, spec.w, spec.d, 0.03)) {
        const clamped = { x: parseFloat(spec.defX.toFixed(3)), y: parseFloat(spec.defY.toFixed(3)) };
        occupied.push({ x1: clamped.x, y1: clamped.y, x2: clamped.x + spec.w, y2: clamped.y + spec.d });
        resolvedMap.set(spec.key, { ...clamped, row: spec.row, isInRowAligned: true });
      } else {
        deferredPerimeter.push(spec);
      }
    } else {
      deferredPerimeter.push(spec);
    }
  }

  // Compute actual containment end X:
  // If confined with aligned in-row electrical equipment, extend containment from InRow to the rightmost aligned UPS/PDU.
  // If perimeter mode (or no aligned in-row power), containment ends at racksContainmentEndX (InRow + Racks only).
  let maxAlignedPowerEndX = racksContainmentEndX;
  let hasAlignedPowerInContainment = false;
  if (hasContainment && row2Count > 0 && confineInRowPower) {
    for (const spec of eqSpecs) {
      const r = resolvedMap.get(spec.key);
      if (r && r.isInRowAligned && (r.row === 1 || r.row === 2)) {
        maxAlignedPowerEndX = Math.max(maxAlignedPowerEndX, r.x + spec.w);
        hasAlignedPowerInContainment = true;
      }
    }
  }
  const containmentEndX = parseFloat(maxAlignedPowerEndX.toFixed(3));
  const containmentLen = parseFloat((containmentEndX - containmentStartX).toFixed(3));

  // Reserve containment corridor & sliding end-door clearance as soft buffers so Pass 2/3 avoid blocking aisle entry
  const softBuffers = [];
  if (hasContainment && row2Count > 0) {
    softBuffers.push({
      x1: Math.max(0, containmentStartX - 0.50),
      y1: aisleY1 - 0.04,
      x2: Math.min(roomL, containmentEndX + 0.50),
      y2: aisleY2 + 0.04
    });
  }

  // Pass 2: Tablero General AC (medium wall-mounted panel: ~0.60m W x 0.25m D x 0.85m H, elevated at z1 = 1.05m)
  let tablero = null;
  if (includeMainPanel) {
    const tabFaceW = 0.60;
    const tabDepthD = 0.25;
    const tabH = 0.85;
    const tabZ1 = 1.05;

    let tabX = 0;
    let tabY = 0;
    let tabW = tabFaceW;
    let tabD = tabDepthD;
    let tabWall = "top";

    if (pos.tableroGeneral) {
      const px = Number(pos.tableroGeneral.x) || 0;
      const py = Number(pos.tableroGeneral.y) || 0;
      if (py <= 0.12) {
        tabWall = "top";
        tabW = tabFaceW; tabD = tabDepthD;
        tabX = parseFloat(Math.max(0.05, Math.min(roomL - tabW - 0.05, px)).toFixed(3));
        tabY = 0;
      } else if (py >= roomW - tabDepthD - 0.12) {
        tabWall = "bottom";
        tabW = tabFaceW; tabD = tabDepthD;
        tabX = parseFloat(Math.max(0.05, Math.min(roomL - tabW - 0.05, px)).toFixed(3));
        tabY = parseFloat((roomW - tabD).toFixed(3));
      } else if (px <= 0.18) {
        tabWall = "left";
        tabW = tabDepthD; tabD = tabFaceW;
        tabX = 0;
        tabY = parseFloat(Math.max(0.05, Math.min(roomW - tabD - 0.05, py)).toFixed(3));
      } else if (px >= roomL - tabDepthD - 0.18) {
        tabWall = "right";
        tabW = tabDepthD; tabD = tabFaceW;
        tabX = parseFloat((roomL - tabW).toFixed(3));
        tabY = parseFloat(Math.max(0.05, Math.min(roomW - tabD - 0.05, py)).toFixed(3));
      } else {
        tabWall = "top";
        tabW = tabFaceW; tabD = tabDepthD;
        tabX = parseFloat(Math.max(0, Math.min(roomL - tabW, px)).toFixed(3));
        tabY = parseFloat(Math.max(0, Math.min(roomW - tabD, py)).toFixed(3));
      }
    } else {
      const rightTopX = Math.min(roomL - tabFaceW - 0.20, Math.max(containmentEndX + 0.35, roomL - 1.05));
      const leftGapTopX = Math.max(0.25, Math.min(startX - tabFaceW - 0.15, 1.05));
      const rightMidCandidate = { wall: "right", x: roomL - tabDepthD, y: Math.max(0.25, aisleY1 + (aisleWidthM - tabFaceW) / 2), w: tabDepthD, d: tabFaceW };
      const preferLeftOrMid = deferredPerimeter.length > 2 && (roomL - containmentEndX < 1.8);
      const candidates = preferLeftOrMid
        ? [
            { wall: "top", x: leftGapTopX, y: 0, w: tabFaceW, d: tabDepthD },
            rightMidCandidate,
            { wall: "left", x: 0, y: Math.max(0.25, door.y - tabFaceW - 0.35), w: tabDepthD, d: tabFaceW },
            { wall: "top", x: rightTopX, y: 0, w: tabFaceW, d: tabDepthD },
            { wall: "left", x: 0, y: 0.25, w: tabDepthD, d: tabFaceW }
          ]
        : [
            { wall: "top", x: rightTopX, y: 0, w: tabFaceW, d: tabDepthD },
            { wall: "top", x: leftGapTopX, y: 0, w: tabFaceW, d: tabDepthD },
            { wall: "left", x: 0, y: Math.max(0.25, door.y - tabFaceW - 0.35), w: tabDepthD, d: tabFaceW },
            rightMidCandidate,
            { wall: "left", x: 0, y: 0.25, w: tabDepthD, d: tabFaceW }
          ];
      let chosen = candidates[0];
      for (const c of candidates) {
        if (c.x < 0 || c.y < 0 || c.x + c.w > roomL || c.y + c.d > roomW) continue;
        const checkX = c.wall === "right" ? c.x - 0.40 : c.x;
        const checkW = (c.wall === "left" || c.wall === "right") ? c.w + 0.40 : c.w;
        const checkD = c.wall === "top" ? c.d + 0.40 : c.d;
        if (!overlapsList(occupied, checkX, c.y, checkW, checkD, 0.06) && !overlapsList(softBuffers, checkX, c.y, checkW, checkD, 0.04)) {
          chosen = c;
          break;
        }
      }
      tabWall = chosen.wall;
      tabX = parseFloat(chosen.x.toFixed(3));
      tabY = parseFloat(chosen.y.toFixed(3));
      tabW = chosen.w;
      tabD = chosen.d;
    }

    tablero = {
      id: "tableroGeneral",
      label: "TABLERO GENERAL AC",
      shortLabel: "TABLERO AC",
      wall: tabWall,
      x: tabX,
      y: tabY,
      w: tabW,
      d: tabD,
      h: tabH,
      z1: tabZ1
    };

    if (tabWall === "top") {
      occupied.push({
        x1: Math.max(0, tabX - 0.12),
        y1: 0,
        x2: Math.min(roomL, tabX + tabW + 0.12),
        y2: Math.min(roomW, tabY + tabD + 0.48)
      });
    } else if (tabWall === "left") {
      occupied.push({
        x1: 0,
        y1: Math.max(0, tabY - 0.12),
        x2: Math.min(roomL, tabX + tabW + 0.48),
        y2: Math.min(roomW, tabY + tabD + 0.12)
      });
    } else if (tabWall === "right") {
      occupied.push({
        x1: Math.max(0, tabX - 0.48),
        y1: Math.max(0, tabY - 0.12),
        x2: roomL,
        y2: Math.min(roomW, tabY + tabD + 0.12)
      });
    } else {
      occupied.push({
        x1: Math.max(0, tabX - 0.12),
        y1: Math.max(0, tabY - 0.25),
        x2: Math.min(roomL, tabX + tabW + 0.12),
        y2: Math.min(roomW, tabY + tabD + 0.25)
      });
    }
  }

  // Pass 3: Resolve Perimeter equipment (along left, right, top, or bottom walls outside containment)
  function placePerimeterSlot(w, d, preferredY = 0.30) {
    const candidates = [];
    // Primary left perimeter wall column (close to x=0 wall, clear of rack rows)
    const leftX = Math.min(0.26, Math.max(0.14, startX - w - 0.25));
    if (leftX + w <= startX - 0.12) {
      for (let y = preferredY; y <= roomW - d - 0.12; y += 0.10) {
        candidates.push({ x: leftX, y });
      }
      for (let y = 0.15; y < preferredY; y += 0.10) {
        candidates.push({ x: leftX, y });
      }
    }
    // Right perimeter wall zone (hugging right wall, outside containment corridor)
    const rightWallX = parseFloat((roomL - w - 0.14).toFixed(3));
    if (rightWallX >= containmentEndX + 0.25) {
      for (let y = 0.15; y <= roomW - d - 0.12; y += 0.10) {
        candidates.push({ x: rightWallX, y });
      }
    }
    // Top & bottom perimeter walls (if wide enough room)
    for (let x = 0.20; x <= roomL - w - 0.14; x += 0.22) {
      candidates.push({ x, y: 0.12 });
      candidates.push({ x, y: Math.max(0.12, roomW - d - 0.12) });
    }
    // Secondary interior sweep if cramped
    for (let x = 0.14; x <= roomL - w - 0.14; x += 0.24) {
      for (let y = 0.14; y <= roomW - d - 0.12; y += 0.22) {
        candidates.push({ x, y });
      }
    }

    for (const padTry of [0.10, 0.04, 0.01]) {
      for (const c of candidates) {
        const clamped = clampEq(c.x, c.y, w, d);
        if (!overlapsList(occupied, clamped.x, clamped.y, w, d, padTry) && !overlapsList(softBuffers, clamped.x, clamped.y, w, d, padTry)) {
          occupied.push({ x1: clamped.x, y1: clamped.y, x2: clamped.x + w, y2: clamped.y + d });
          return clamped;
        }
      }
    }
    // Second pass: clear all solid cabinets/doors/panels strictly even if encroaching slightly on aisle approach margin
    for (const padTry of [0.04, 0.01]) {
      for (const c of candidates) {
        const clamped = clampEq(c.x, c.y, w, d);
        if (!overlapsList(occupied, clamped.x, clamped.y, w, d, padTry)) {
          occupied.push({ x1: clamped.x, y1: clamped.y, x2: clamped.x + w, y2: clamped.y + d });
          return clamped;
        }
      }
    }
    // Emergency fallback: avoid access door and minimize overlap against all solid items
    let bestFallback = clampEq(leftX, Math.min(preferredY, Math.max(0.14, door.y - d - 0.10)), w, d);
    let bestPenalty = Infinity;
    for (const c of candidates) {
      const clamped = clampEq(c.x, c.y, w, d);
      let pen = 0;
      for (let i = 0; i < occupied.length; i++) {
        const o = occupied[i];
        const ox = Math.max(0, Math.min(clamped.x + w, o.x2) - Math.max(clamped.x, o.x1));
        const oy = Math.max(0, Math.min(clamped.y + d, o.y2) - Math.max(clamped.y, o.y1));
        pen += ox * oy * 1000;
      }
      for (const b of softBuffers) {
        const ox = Math.max(0, Math.min(clamped.x + w, b.x2) - Math.max(clamped.x, b.x1));
        const oy = Math.max(0, Math.min(clamped.y + d, b.y2) - Math.max(clamped.y, b.y1));
        pen += ox * oy * 10;
      }
      if (pen < bestPenalty) {
        bestPenalty = pen;
        bestFallback = clamped;
      }
    }
    occupied.push({ x1: bestFallback.x, y1: bestFallback.y, x2: bestFallback.x + w, y2: bestFallback.y + d });
    return bestFallback;
  }

  for (const spec of deferredPerimeter) {
    const c = placePerimeterSlot(spec.w, spec.d, spec.defY);
    resolvedMap.set(spec.key, { ...c, row: null, isInRowAligned: false });
  }

  // Determine exact front-facing orientation for every electrical cabinet
  const resolveFacing = (c, spec) => {
    if (c.isInRowAligned && c.row === 1) return "+y";
    if (c.isInRowAligned && c.row === 2) return "-y";
    if (c.row === 1) return "+y";
    if (c.row === 2) return "-y";
    // Perimeter orientation: face into the center of the room from whichever wall is closest
    const distLeft = c.x;
    const distRight = roomL - (c.x + spec.w);
    const distTop = c.y;
    const distBottom = roomW - (c.y + spec.d);
    const minDist = Math.min(distLeft, distRight, distTop, distBottom);
    if (minDist === distTop && c.y < row1Y) return "+y";
    if (minDist === distBottom && c.y + spec.d > row2Y + rackDepthM - 0.15) return "-y";
    if (minDist === distLeft) return "+x";
    if (minDist === distRight) return "-x";
    return c.y + spec.d / 2 <= roomW / 2 ? "+y" : "-y";
  };

  const upsList = [];
  const pduList = [];
  for (const spec of eqSpecs) {
    const c = resolvedMap.get(spec.key);
    const facing = resolveFacing(c, spec);
    const aligned = !!c.isInRowAligned;
    const isConfinedAligned = aligned && hasContainment && row2Count > 0 && confineInRowPower;
    let resolvedLine3 = spec.meta.line3;
    if (spec.target === "ups") {
      resolvedLine3 = aligned ? (isConfinedAligned ? "In-Row Confinado" : "In-Row") : "Perimetral (Muro)";
    } else {
      const routeTag = spec.key === "floorPduA" ? "Ruta A" : (spec.key === "floorPduB" ? "Ruta B" : upsRedundancy);
      resolvedLine3 = aligned
        ? (isConfinedAligned ? `${routeTag} Confinada` : `${routeTag} In-Row`)
        : `${routeTag} (Muro)`;
    }
    const entry = {
      ...spec.meta,
      line3: resolvedLine3,
      x: c.x,
      y: c.y,
      w: spec.w,
      d: spec.d,
      row: c.row,
      isInRowAligned: aligned,
      facing
    };
    if (spec.target === "ups") upsList.push(entry);
    else pduList.push(entry);
  }

  // Compute sealed blanking containment panels for exposed aisle segments > 0.08m
  // (e.g., N+1 single-sided UPS/PDU or odd rack counts)
  const containmentBlankingPanels = [];
  if (hasContainment && row2Count > 0) {
    const allPower = [...upsList, ...pduList];
    const row1Intervals = [
      ...inRows.filter(u => u.row === 1).map(u => [u.x, u.x + u.w]),
      ...racks.filter(r => r.row === 1).map(r => [r.x, r.x + r.w]),
      ...allPower.filter(e => e.isInRowAligned && e.row === 1).map(e => [e.x, e.x + e.w])
    ];
    const row2Intervals = [
      ...inRows.filter(u => u.row === 2).map(u => [u.x, u.x + u.w]),
      ...racks.filter(r => r.row === 2).map(r => [r.x, r.x + r.w]),
      ...allPower.filter(e => e.isInRowAligned && e.row === 2).map(e => [e.x, e.x + e.w])
    ];
    for (const [x1, x2] of computeUncoveredSpans(containmentStartX, containmentEndX, row1Intervals, 0.08)) {
      containmentBlankingPanels.push({ row: 1, x1, x2, y: aisleY1, h: rackHeightM });
    }
    for (const [x1, x2] of computeUncoveredSpans(containmentStartX, containmentEndX, row2Intervals, 0.08)) {
      containmentBlankingPanels.push({ row: 2, x1, x2, y: aisleY2, h: rackHeightM });
    }
  }

  // Overhead cable trays (Row 1 and Row 2, extending over any in-row aligned electrical cabinets on that row)
  const allAligned = [...upsList, ...pduList].filter(e => e.isInRowAligned);
  const row1MaxX = Math.max(
    startX + row1Len,
    hasContainment ? racksContainmentEndX : 0,
    ...allAligned.filter(e => e.row === 1).map(e => e.x + e.w)
  );
  const trays = [
    {
      row: 1,
      x1: containmentStartX,
      x2: parseFloat(row1MaxX.toFixed(3)),
      y: row1Y + rackDepthM / 2
    }
  ];
  if (row2Count > 0) {
    const row2MaxX = Math.max(
      startX + row2Len,
      hasContainment ? racksContainmentEndX : 0,
      ...allAligned.filter(e => e.row === 2).map(e => e.x + e.w)
    );
    trays.push({
      row: 2,
      x1: containmentStartX,
      x2: parseFloat(row2MaxX.toFixed(3)),
      y: row2Y + rackDepthM / 2
    });
  }

  return {
    roomL,
    roomW,
    roomH,
    rackCount,
    rackWidthM,
    rackDepthM,
    rackHeightM,
    rackHeightU,
    kwPerRack,
    aisleWidthM,
    aisleY1,
    aisleY2,
    coolingStrategy,
    coolingRedundancy,
    aisleContainment,
    hasColdAisle,
    hasHotAisle,
    hasContainment,
    isPerimetral,
    upsRedundancy,
    is2N,
    isUpsInRow,
    isPduInRow,
    confineInRowPower,
    hasAlignedPowerInContainment,
    floorPduType,
    includeMainPanel,
    upsKw,
    startX,
    containmentStartX,
    racksContainmentEndX,
    containmentEndX,
    containmentLen,
    containmentBlankingPanels,
    row1Y,
    row2Y,
    row1Count,
    row2Count,
    door,
    inRows,
    racks,
    electrical: {
      tablero,
      ups: upsList,
      pdus: pduList
    },
    trays
  };
}
