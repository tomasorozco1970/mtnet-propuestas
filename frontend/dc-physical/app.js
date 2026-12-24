// MTNet Data Center Physical Infrastructure Designer - Main Application Controller
import { LOCATIONS } from './data/locations.js';
import { CATALOG } from './data/catalog.js';
import { calculateDataCenterMetrics } from './engine/calculator.js';
import { renderRoomLayoutSVG } from './components/layoutViewer.js';
import { renderUnifilarSVG } from './components/unifilarViewer.js';
import { renderRoomIsometric } from './components/isometric3DViewer.js';
import { renderNanoBananaView } from './components/nanoBananaRenderer.js';
import { AgentOrchestrator } from './engine/agentEngine.js';
import { openJustificationModal } from './components/justificationModal.js';
import { STANDARDS_KB } from './data/standardsKB.js';
import {
  DEFAULT_COMMERCIAL_CONFIG,
  generateBOMItems,
  calculateBOMTotals,
  generateExcelCSV,
  generateExcelXLS
} from './components/bomExporter.js';

// Clean Initial State (Starts empty, without pre-filled assumptions)
const INITIAL_STATE = {
  project: {
    client: "",
    name: "",
    date: new Date().toISOString().split('T')[0],
    isExisting: false,
    purpose: "Sala de Servidores Crítica Empresarial",
    standardAlignment: "TIA-942-C / BICSI 002-2024 (Alineado, sin certificación formal)"
  },
  location: {
    country: "",
    region: "",
    altitude: 0,
    tempSummerMax: 35,
    tempWinterMin: 0,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220
  },
  room: {
    lengthM: 0,
    widthM: 0,
    heightM: 0,
    hasRaisedFloor: false,
    raisedFloorHeightCm: 0,
    hasWindow: false,
    doorWidthCm: 0,
    doorHeightCm: 0,
    notes: ""
  },
  itLoad: {
    initialKw: 0,
    targetKw: 0,
    growthYears: 4,
    powerFactor: 0.95
  },
  racks: {
    count: 0,
    widthMm: 600,
    depthMm: 1200,
    heightU: 42,
    brandPreference: "Sin preferencia"
  },
  electrical: {
    brandPreference: "Sin preferencia",
    gridVoltageNominal: 220,
    upsCapacityKw: 0,
    upsRedundancy: "2N",
    upsRuntimeMin: 5,
    upsEfficiency: 0.95,
    upsPowerFactor: 1.0,
    hasExistingGenerator: false,
    generatorExistingKw: 0,
    generatorFuel: "Diésel",
    rackPduVoltage: 208,
    rackPduPhases: 3,
    feedersPerRack: 2,
    floorPduType: "none",
    upsLayout: "perimeter",
    confineInRowPower: true,
    includeMainPanel: true,
    positions: {}
  },
  cooling: {
    brandPreference: "Sin preferencia",
    strategy: "InRow DX",
    redundancy: "N+1",
    aisleContainment: "cold",
    unitCapacityKw: 20.0
  },
  engineering: {
    pipingDistanceM: "pending",
    batteryAutonomy: "10_vrla",
    generatorAutonomyHrs: "pending",
    ceilingType: "pending",
    singleCordLoadPct: "pending",
    substationDedicated: "pending"
  },
  siteVisit: {
    checklist: [
      { id: 1, item: "Medir claro libre real de puerta (ancho x alto)", status: "pending", notes: "Validar en visita física" },
      { id: 2, item: "Verificar capacidad y placa del generador diésel (kW vs kVA)", status: "pending", notes: "Confirmar placa en sitio y condición operativa" },
      { id: 3, item: "Comprobar tensión de acometida CFE (220V vs 208V)", status: "pending", notes: "Revisar medición en tablero principal" },
      { id: 4, item: "Inspeccionar azotea para condensadoras y paso de tuberías", status: "pending", notes: "Evaluar capacidad de carga estructural y distancias" },
      { id: 5, item: "Confirmar ausencia de tuberías de agua ajenas sobre el cuarto", status: "pending", notes: "Norma TIA-942 prohíbe tuberías ajenas sobre equipos" },
      { id: 6, item: "Verificar ruta de acarreo de gabinetes y UPS desde descarga", status: "pending", notes: "Medir pasillos, giros y elevadores" }
    ],
    photos: []
  }
};

// Benchmark Project (Chihuahua Case Reference)
const DEMO_CHIHUAHUA_STATE = {
  project: {
    client: "Cliente Corporativo Chihuahua",
    name: "Data Center Principal MTNet",
    date: new Date().toISOString().split('T')[0],
    isExisting: false,
    purpose: "Sala de Servidores Crítica Empresarial",
    standardAlignment: "TIA-942-C / BICSI 002-2024"
  },
  location: {
    country: "México",
    region: "Chihuahua, Chih.",
    altitude: 1435,
    tempSummerMax: 39,
    tempWinterMin: -6,
    gridStandard: "220/127V 3Ph 60Hz",
    voltageNominal: 220
  },
  room: {
    lengthM: 6.0,
    widthM: 4.0,
    heightM: 3.0,
    hasRaisedFloor: false,
    raisedFloorHeightCm: 0,
    hasWindow: true,
    doorWidthCm: 90,
    doorHeightCm: 210,
    notes: "Ventana hacia el exterior en muro largo; requiere sellado ciego."
  },
  itLoad: {
    initialKw: 5.0,
    targetKw: 35.0,
    growthYears: 4,
    powerFactor: 0.95
  },
  racks: {
    count: 8,
    widthMm: 600,
    depthMm: 1200,
    heightU: 42,
    brandPreference: "Sin preferencia"
  },
  electrical: {
    brandPreference: "Schneider Electric",
    gridVoltageNominal: 220,
    upsCapacityKw: 40,
    upsRedundancy: "2N",
    upsRuntimeMin: 5,
    upsEfficiency: 0.95,
    upsPowerFactor: 1.0,
    hasExistingGenerator: true,
    generatorExistingKw: 50,
    generatorFuel: "Diésel",
    rackPduVoltage: 208,
    rackPduPhases: 3,
    feedersPerRack: 2,
    floorPduType: "none",
    upsLayout: "perimeter",
    confineInRowPower: true,
    includeMainPanel: true,
    positions: {}
  },
  cooling: {
    brandPreference: "Schneider Electric",
    strategy: "InRow DX",
    redundancy: "N+1",
    aisleContainment: "cold",
    unitCapacityKw: 20.0
  },
  engineering: {
    pipingDistanceM: "pending",
    batteryAutonomy: "10_vrla",
    generatorAutonomyHrs: "pending",
    ceilingType: "pending",
    singleCordLoadPct: "pending",
    substationDedicated: "pending"
  },
  siteVisit: { ...INITIAL_STATE.siteVisit }
};

class MTNetApp {
  constructor() {
    this.state = this.loadState() || JSON.parse(JSON.stringify(INITIAL_STATE));
    this.currentTab = 'wizard';
    this.layoutMode = '2d'; // '2d' or '3d'
    this.options3D = {
      showRoofContainment: true,
      showOverheadTrays: true,
      viewAngle: 'iso_front'
    };
    this.commercialConfig = { ...DEFAULT_COMMERCIAL_CONFIG };

    this.init();
  }

  init() {
    this.populateLocations();
    this.populateCoolingCapacities();
    this.bindEvents();
    this.initGeminiControls();
    this.syncFormValues();
    this.updateHints();
    this.updateAllViews();
    this.fetchLiveExchangeRate();
  }

  async fetchLiveExchangeRate() {
    try {
      const resp = await fetch('/api/dof');
      if (!resp.ok) return;
      const data = await resp.json();
      const rate = parseFloat(data.rate ?? data.dof_rate);
      if (Number.isFinite(rate) && rate > 0) {
        this.commercialConfig.exchangeRate = rate;
        const inp = document.getElementById('inpExchangeRate');
        if (inp) inp.value = rate;
        if (this.currentTab === 'bom') this.renderBOM();
      }
    } catch (_) {}
  }

  loadState() {
    try {
      const saved = localStorage.getItem('mtnet_dc_project_state');
      if (!saved) return null;
      const parsed = JSON.parse(saved);
      if (parsed?.electrical) {
        if (parsed.electrical.includeMainPanel === undefined) {
          parsed.electrical.includeMainPanel = true;
        }
        if (parsed.electrical.confineInRowPower === undefined) {
          parsed.electrical.confineInRowPower = true;
        }
      }
      return parsed;
    } catch (e) {
      console.warn("Could not load saved state from localStorage:", e);
      return null;
    }
  }

  saveState() {
    try {
      localStorage.setItem('mtnet_dc_project_state', JSON.stringify(this.state));
    } catch (e) {
      console.warn("Could not save state to localStorage:", e);
    }
  }

  populateLocations() {
    const select = document.getElementById('locationSelect');
    if (!select) return;

    select.innerHTML = '<option value="">-- Seleccionar Ciudad / Ubicación --</option>';
    let selectedIdx = "";
    LOCATIONS.forEach((loc, idx) => {
      const opt = document.createElement('option');
      opt.value = idx;
      opt.textContent = `${loc.country} - ${loc.region} (${loc.altitude} msnm, máx ${loc.tempSummerMax}°C)`;
      if (this.state.location.region && loc.region === this.state.location.region) {
        selectedIdx = idx;
      }
      select.appendChild(opt);
    });

    if (selectedIdx !== "") {
      select.value = selectedIdx;
    }

    select.addEventListener('change', (e) => {
      const loc = LOCATIONS[e.target.value];
      if (loc) {
        this.state.location.country = loc.country;
        this.state.location.region = loc.region;
        this.state.location.altitude = loc.altitude;
        this.state.location.tempSummerMax = loc.tempSummerMax;
        this.state.location.tempWinterMin = loc.tempWinterMin;
        this.state.location.gridStandard = loc.gridStandard;
        this.state.location.voltageNominal = loc.voltageNominal;
        this.state.electrical.gridVoltageNominal = loc.voltageNominal;

        this.syncFormValues();
        this.updateHints();
        this.updateAllViews();
        this.saveState();
      }
    });
  }

  populateCoolingCapacities() {
    const sel = document.getElementById('selCoolingCapacity');
    if (!sel) return;

    const brand = this.state.cooling.brandPreference || "Sin preferencia";
    const strategy = this.state.cooling.strategy || "InRow DX";

    let options = [];
    if (strategy === "InRow DX") {
      if (brand.includes("Vertiv")) {
        options = [
          { val: 10, label: "10 kW (~2.8 TR) - Liebert CRV 300mm Compacto" },
          { val: 20, label: "20 kW (~5.7 TR) - Liebert CR020 600mm Estándar" },
          { val: 35, label: "35 kW (~10 TR) - Liebert CR035 Alta Capacidad" }
        ];
      } else if (brand.includes("Schneider")) {
        options = [
          { val: 10, label: "10 kW (~2.8 TR) - InRow RD 300mm Compacto (ACRD300)" },
          { val: 20, label: "20 kW (~5.7 TR) - InRow RD 600mm Estándar (ACRD600)" },
          { val: 30, label: "30 kW (~8.5 TR) - Uniflair InRow Direct Expansion" }
        ];
      } else {
        options = [
          { val: 10, label: "10 kW (~2.8 TR) - InRow 300mm Compacto (Multimarca)" },
          { val: 20, label: "20 kW (~5.7 TR) - InRow 600mm Estándar (Recomendado)" },
          { val: 35, label: "35 kW (~10 TR) - InRow Alta Capacidad (Vertiv/Schneider)" }
        ];
      }
    } else if (strategy === "Perimetral DX") {
      if (brand.includes("Vertiv")) {
        options = [
          { val: 25, label: "25 kW (~7.1 TR) - Liebert PDX Perimetral Compacto" },
          { val: 35, label: "35 kW (~10 TR) - Liebert DS / PDX Perimetral" },
          { val: 50, label: "50 kW (~14.2 TR) - Liebert DS Perimetral Alta Capacidad" }
        ];
      } else {
        options = [
          { val: 20, label: "20 kW (~5.7 TR) - Uniflair Room Perimeter DX" },
          { val: 35, label: "35 kW (~10 TR) - Uniflair LE / Amico Perimetral" },
          { val: 50, label: "50 kW (~14.2 TR) - Uniflair Downflow/Upflow Alta Capacidad" }
        ];
      }
    } else if (strategy === "Direct-to-Chip") {
      options = [
        { val: 40, label: "40 kW (~11.4 TR) - CDU Modular Direct-to-Chip (Líquido/Líquido)" },
        { val: 80, label: "80 kW (~22.8 TR) - CDU Alta Densidad AI Clúster" }
      ];
    }

    sel.innerHTML = options.map(o => `
      <option value="${o.val}" ${this.state.cooling.unitCapacityKw == o.val ? 'selected' : ''}>${o.label}</option>
    `).join('');

    if (!options.some(o => o.val == this.state.cooling.unitCapacityKw)) {
      this.state.cooling.unitCapacityKw = options[0].val;
    }
  }

  updateHints() {
    const hintUps = document.getElementById('hintUpsCapacity');
    const hintCooling = document.getElementById('hintCoolingCapacity');
    const targetKw = this.state.itLoad.targetKw || 0;
    const upsBrand = this.state.electrical.brandPreference || "Sin preferencia";
    const coolingBrand = this.state.cooling.brandPreference || "Sin preferencia";
    const coolingStrategy = this.state.cooling.strategy || "InRow DX";

    if (hintUps) {
      if (targetKw > 0) {
        const minUps = Math.ceil(targetKw * 1.15);
        const standardUps = minUps <= 40 ? (upsBrand.includes("Vertiv") ? 45 : 40) : (minUps <= 60 ? 60 : (minUps <= 80 ? 80 : 100));
        hintUps.innerHTML = `💡 Sugerencia del Agente: Para tu meta de ${targetKw} kW TI (${upsBrand}), recomendamos <strong>${standardUps} kW</strong> (mínimo ${(targetKw * 1.15).toFixed(1)} kW a FP 1.0). Puedes elegir 60, 80 o 100 kW si proyectas crecimiento.`;
      } else {
        hintUps.innerHTML = `💡 Sugerencia del Agente: Define la carga TI en el Bloque C para obtener la recomendación de capacidad.`;
      }
    }

    if (hintCooling) {
      if (targetKw > 0) {
        const estTr = ((targetKw * 1.05 + targetKw * 0.05 + 1.0) * 3412.14) / 12000;
        hintCooling.innerHTML = `💡 Sugerencia del Agente: Para ${targetKw} kW TI (~${estTr.toFixed(1)} TR) con ${coolingStrategy} (${coolingBrand}), la recomendación ASHRAE es módulos de 20 kW con contención de pasillo frío (N+1).`;
      } else {
        hintCooling.innerHTML = `💡 Sugerencia del Agente: Se sugerirá capacidad y caudal CFM al ingresar la carga TI.`;
      }
    }
  }

  bindEvents() {
    // Navigation Tabs
    document.querySelectorAll('.nav-tab').forEach(tab => {
      tab.addEventListener('click', () => {
        this.switchTab(tab.dataset.tab);
      });
    });

    // Reactive Form Input Binding (data-bind attributes)
    document.querySelectorAll('[data-bind]').forEach(input => {
      const eventType = input.type === 'checkbox' || input.tagName === 'SELECT' ? 'change' : 'input';
      input.addEventListener(eventType, (e) => {
        this.handleInputChange(e.target);
      });
    });

    // Unified Power Placement & Confinement Selector (Wizard + Shared 2D/3D Toolbar)
    document.getElementById('selPowerPlacementMode')?.addEventListener('change', (e) => {
      this.applyPowerPlacementMode(e.target.value);
    });

    document.getElementById('btnRemoveRack')?.addEventListener('click', () => {
      const cur = this.state.racks.count || 8;
      if (cur > 2) {
        this.state.racks.count = cur - 1;
        this.saveState();
        this.syncFormValues();
        this.updateHints();
        this.updateAllViews();
      }
    });

    document.getElementById('btnAddRack')?.addEventListener('click', () => {
      const cur = this.state.racks.count || 8;
      if (cur < 30) {
        this.state.racks.count = cur + 1;
        this.saveState();
        this.syncFormValues();
        this.updateHints();
        this.updateAllViews();
      }
    });

    const setUpsMode = (mode) => {
      this.state.electrical.upsLayout = mode;
      if (mode === 'inrow') {
        this.state.electrical.confineInRowPower = true;
      }
      if (this.state.electrical.positions) {
        delete this.state.electrical.positions.upsA;
        delete this.state.electrical.positions.upsB;
        delete this.state.electrical.positions.upsModular;
      }
      this.saveState();
      this.syncFormValues();
      this.updateHints();
      this.updateAllViews();
    };

    document.getElementById('btnUpsInRow')?.addEventListener('click', () => setUpsMode('inrow'));
    document.getElementById('btnUpsPerimeter')?.addEventListener('click', () => setUpsMode('perimeter'));

    const setFloorPduMode = (mode) => {
      this.state.electrical.floorPduType = mode;
      if (mode === 'inrow') {
        this.state.electrical.confineInRowPower = true;
      }
      if (this.state.electrical.positions) {
        delete this.state.electrical.positions.floorPdu;
        delete this.state.electrical.positions.floorPduA;
        delete this.state.electrical.positions.floorPduB;
      }
      this.saveState();
      this.syncFormValues();
      this.updateHints();
      this.updateAllViews();
    };

    document.getElementById('btnToggleFloorPduInRow')?.addEventListener('click', () => setFloorPduMode('inrow'));
    document.getElementById('btnToggleFloorPduWall')?.addEventListener('click', () => setFloorPduMode('perimeter'));
    document.getElementById('btnToggleFloorPduNone')?.addEventListener('click', () => setFloorPduMode('none'));

    window.addEventListener('mtnet:state-updated', () => {
      this.saveState();
    });

    // Reset Project Button
    document.getElementById('btnResetProject')?.addEventListener('click', () => {
      if (confirm("¿Deseas iniciar un nuevo cuestionario en blanco?")) {
        this.state = JSON.parse(JSON.stringify(INITIAL_STATE));
        this.saveState();
        this.syncFormValues();
        this.updateAllViews();
        this.switchTab('wizard');
      }
    });

    // Quick Fill Demo Button
    document.getElementById('btnQuickFillChihuahua')?.addEventListener('click', () => {
      this.state = JSON.parse(JSON.stringify(DEMO_CHIHUAHUA_STATE));
      this.saveState();
      this.syncFormValues();
      this.updateAllViews();
      alert("✓ Cuestionario poblado con el caso de referencia (Chihuahua 35kW / 8 Racks / 2N / InRow). Ya puedes hacer clic en 'Procesar con Agentes MTNet'.");
    });

    // Trigger Agent Modal Buttons
    const openAgentModal = () => {
      const modal = document.getElementById('agentModal');
      if (modal) {
        modal.style.display = 'flex';
        // Auto start agent pipeline
        this.startAgentPipeline();
      }
    };

    document.getElementById('btnTriggerAgentsHeader')?.addEventListener('click', openAgentModal);
    document.getElementById('btnRunAgentsBottom')?.addEventListener('click', openAgentModal);

    document.getElementById('btnCloseAgentModal')?.addEventListener('click', () => {
      const modal = document.getElementById('agentModal');
      if (modal) modal.style.display = 'none';
    });

    document.getElementById('btnRunAgentProcess')?.addEventListener('click', () => {
      this.startAgentPipeline();
    });

    document.getElementById('btnViewAgentResults')?.addEventListener('click', () => {
      const modal = document.getElementById('agentModal');
      if (modal) modal.style.display = 'none';
      this.switchTab('layout'); // Go directly to validated 2D / 3D Layout
    });

    // 2D and 3D Isometric Layout Mode Buttons
    const btn2D = document.getElementById('btnView2D');
    const btn3D = document.getElementById('btnView3D');
    const controls3DBar = document.getElementById('controls3DBar');
    const layoutCanvas = document.getElementById('layoutCanvasContainer');

    btn2D?.addEventListener('click', () => {
      this.layoutMode = '2d';
      btn2D.className = "btn btn-sm btn-primary";
      if (btn3D) btn3D.className = "btn btn-sm btn-outline";
      if (controls3DBar) controls3DBar.style.display = 'none';
      if (layoutCanvas) layoutCanvas.style.display = 'block';
      this.renderCurrentLayout();
    });

    btn3D?.addEventListener('click', () => {
      this.layoutMode = '3d';
      btn3D.className = "btn btn-sm btn-primary";
      if (btn2D) btn2D.className = "btn btn-sm btn-outline";
      if (controls3DBar) controls3DBar.style.display = 'flex';
      if (layoutCanvas) layoutCanvas.style.display = 'block';
      this.renderCurrentLayout();
    });

    // 3D Controls
    document.getElementById('chkRoofContainment')?.addEventListener('change', (e) => {
      this.options3D.showRoofContainment = e.target.checked;
      this.renderCurrentLayout();
    });

    document.getElementById('chkOverheadTrays')?.addEventListener('change', (e) => {
      this.options3D.showOverheadTrays = e.target.checked;
      this.renderCurrentLayout();
    });

    document.getElementById('sel3DViewAngle')?.addEventListener('change', (e) => {
      this.options3D.viewAngle = e.target.value;
      this.renderCurrentLayout();
    });

    // Trigger Nano Banana AI Render
    const btnNanoBanana = document.getElementById('btnTriggerNanoBanana3D');
    btnNanoBanana?.addEventListener('click', async () => {
      const overlay = document.getElementById('nanoBananaRenderOverlay');
      const img = document.getElementById('nanoBananaRenderImg');
      const svgView = document.getElementById('isoSvgViewport');
      const drawer = document.getElementById('nanoBananaPromptDrawer');
      const txtPrompt = document.getElementById('txtNanoBananaPrompt');

      btnNanoBanana.disabled = true;
      const originalText = btnNanoBanana.textContent;
      btnNanoBanana.textContent = "⏳ Procesando con Nano Banana...";

      try {
        const res = await fetch('/api/nanobanana-render', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ state: this.state })
        });
        const data = await res.json();

        if (drawer && txtPrompt && data.prompt) {
          txtPrompt.textContent = data.prompt;
          drawer.style.display = 'block';
        }

        if (data.imageUrl && img && overlay && svgView) {
          img.src = data.imageUrl;
          overlay.style.display = 'block';
          svgView.style.display = 'none';
        }
      } catch (err) {
        console.error('[NanoBanana Error]:', err);
      } finally {
        btnNanoBanana.disabled = false;
        btnNanoBanana.textContent = originalText;
      }
    });

    document.getElementById('btnClosePromptDrawer')?.addEventListener('click', () => {
      const drawer = document.getElementById('nanoBananaPromptDrawer');
      if (drawer) drawer.style.display = 'none';
    });

    // Download PNG from 3D Viewport
    document.getElementById('btnDownload3DImage')?.addEventListener('click', () => {
      const svgElement = document.getElementById('isoHyperSvg');
      if (!svgElement) return;
      const svgData = new XMLSerializer().serializeToString(svgElement);
      const canvas = document.createElement('canvas');
      canvas.width = 1920;
      canvas.height = 1280;
      const ctx = canvas.getContext('2d');
      const img = new Image();
      img.onload = () => {
        ctx.drawImage(img, 0, 0, 1920, 1280);
        const a = document.createElement('a');
        const b = (this.state.racks.brandPreference || 'Schneider').replace(/\s+/g, '_');
        a.download = `MTNet_3D_Isometric_${b}.png`;
        a.href = canvas.toDataURL('image/png');
        a.click();
      };
      img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svgData)));
    });
  }

  initGeminiControls() {
    // Seguridad: retirar cualquier API key residual del navegador; las credenciales solo viven en el servidor.
    try { localStorage.removeItem('mtnet_gemini_api_key'); } catch (_) {}

    this.geminiConfig = {
      serverManaged: true,
      model: localStorage.getItem('mtnet_gemini_model') || 'gemini-2.0-flash',
      enabled: localStorage.getItem('mtnet_gemini_enabled') !== 'false'
    };

    const modal = document.getElementById('geminiConfigModal');
    const btnOpen = document.getElementById('btnOpenGeminiModal');
    const btnClose = document.getElementById('btnCloseGeminiModal');
    const btnCancel = document.getElementById('btnCancelGeminiModal');
    const btnSave = document.getElementById('btnSaveGeminiConfig');
    const btnTest = document.getElementById('btnTestGeminiKey');
    const selModel = document.getElementById('selGeminiModel');
    const chkEnable = document.getElementById('chkEnableGemini');
    const feedback = document.getElementById('geminiTestFeedback');
    const dot = document.getElementById('geminiStatusDot');

    const updateStatusDot = () => {
      if (!dot) return;
      if (this.geminiConfig.enabled) {
        dot.style.background = '#10b981'; // Green
        dot.title = `Conectado vía Servidor Seguro (${this.geminiConfig.model} + RAG)`;
        if (btnOpen) {
          btnOpen.style.borderColor = '#10b981';
          btnOpen.style.color = '#34d399';
        }
      } else {
        dot.style.background = '#64748b'; // Gray
        dot.title = 'Modo Local (Sin Gemini)';
        if (btnOpen) {
          btnOpen.style.borderColor = '#6366f1';
          btnOpen.style.color = '#a5b4fc';
        }
      }
    };

    updateStatusDot();

    // Populate inputs
    if (selModel) selModel.value = this.geminiConfig.model;
    if (chkEnable) chkEnable.checked = this.geminiConfig.enabled;

    btnOpen?.addEventListener('click', () => {
      if (selModel) selModel.value = this.geminiConfig.model;
      if (chkEnable) chkEnable.checked = this.geminiConfig.enabled;
      if (feedback) feedback.textContent = 'Credencial administrada en servidor (Secret Manager)';
      if (modal) modal.style.display = 'flex';
    });

    const closeModal = () => {
      if (modal) modal.style.display = 'none';
    };

    btnClose?.addEventListener('click', closeModal);
    btnCancel?.addEventListener('click', closeModal);

    btnTest?.addEventListener('click', async () => {
      const model = selModel?.value;
      if (feedback) {
        feedback.style.color = '#38bdf8';
        feedback.textContent = '⏳ Probando conexión segura desde el servidor...';
      }
      try {
        const resp = await fetch('/api/test-gemini', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model: model })
        });
        const data = await resp.json();
        if (resp.ok && data.success) {
          feedback.style.color = '#34d399';
          feedback.textContent = `✓ Conexión exitosa vía servidor (${model})`;
        } else {
          feedback.style.color = '#f87171';
          feedback.textContent = `✗ ${data.message || 'Error de autenticación en servidor'}`;
        }
      } catch (e) {
        feedback.style.color = '#f87171';
        feedback.textContent = `✗ Error de red: ${e.message}`;
      }
    });

    btnSave?.addEventListener('click', () => {
      const model = selModel?.value || 'gemini-2.0-flash';
      const enabled = chkEnable?.checked || false;

      this.geminiConfig = { serverManaged: true, model: model, enabled: enabled };
      localStorage.setItem('mtnet_gemini_model', model);
      localStorage.setItem('mtnet_gemini_enabled', enabled ? 'true' : 'false');

      updateStatusDot();
      closeModal();
      alert(`✓ Configuración guardada: Modo ${enabled ? 'Nube Segura (' + model + ' + RAG Vectorial)' : 'Local'}`);
    });
  }

  startAgentPipeline() {
    const terminal = document.getElementById('agentTerminal');
    const statusText = document.getElementById('agentProgressStatus');
    const btnRun = document.getElementById('btnRunAgentProcess');
    const btnResults = document.getElementById('btnViewAgentResults');

    if (!terminal) return;
    terminal.innerHTML = "";
    if (btnRun) {
      btnRun.style.display = 'none';
      btnRun.disabled = true;
    }
    if (btnResults) btnResults.style.display = 'none';
    if (statusText) statusText.innerHTML = "⏳ Ejecutando análisis multidisciplinario con agentes...";

    // Reset card statuses
    ['cardAgentArch', 'cardAgentHvac', 'cardAgentElec', 'cardAgentCpi', 'cardAgentChief'].forEach(id => {
      const el = document.getElementById(id);
      if (el) {
        el.className = 'agent-mini-card';
        const msg = el.querySelector('.agent-msg');
        if (msg) msg.textContent = 'En espera...';
      }
    });

    const logCallback = (msg, type = "system") => {
      const line = document.createElement('div');
      line.className = `terminal-line line-${type}`;
      line.textContent = `[${new Date().toLocaleTimeString()}] ${msg}`;
      terminal.appendChild(line);
      terminal.scrollTop = terminal.scrollHeight;
    };

    const statusCallback = (agentKey, status, message) => {
      const map = {
        arch: 'cardAgentArch',
        hvac: 'cardAgentHvac',
        elec: 'cardAgentElec',
        cpi: 'cardAgentCpi',
        chief: 'cardAgentChief'
      };
      const card = document.getElementById(map[agentKey]);
      if (card) {
        card.className = `agent-mini-card ${status}`;
        const msg = card.querySelector('.agent-msg');
        if (msg) msg.textContent = message;
      }
    };

    const orchestrator = new AgentOrchestrator(this.state, logCallback, statusCallback);

    // If Gemini Cloud Mode is enabled (server resolves credentials via Secret Manager / env)
    if (this.geminiConfig?.enabled) {
      logCallback(`[Sistema] Iniciando Modo Nube Segura: Google Gemini (${this.geminiConfig.model}) con RAG Vectorial...`, "system");
      logCallback(`[VectorStore] Consultando base de conocimientos vectorial (22 fragmentos: TIA-942-C, BICSI, ASHRAE, NOM)...`, "system");

      statusCallback('arch', 'running', 'Consultando RAG y razonando con Gemini...');
      statusCallback('hvac', 'running', 'Consultando RAG y razonando con Gemini...');
      statusCallback('elec', 'running', 'Consultando RAG y razonando con Gemini...');
      statusCallback('cpi', 'running', 'Consultando RAG y razonando con Gemini...');
      statusCallback('chief', 'running', 'Esperando evaluaciones...');

      fetch('/api/agent-pipeline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: this.geminiConfig.model,
          state: this.state
        })
      })
      .then(r => {
        if (!r.ok) return r.json().then(e => Promise.reject(new Error(e.error || `HTTP ${r.status}`)));
        return r.json();
      })
      .then(res => {
        const evalData = res.data?.evaluation || {};

        logCallback(`[VectorStore] Fragmentos normativos recuperados y contextualizados en el prompt.`, "system");

        if (evalData.arch) {
          statusCallback('arch', (evalData.arch.status || 'approved').toLowerCase(), evalData.arch.verdict);
          logCallback(`[Arq. Civil] ${evalData.arch.verdict}: ${evalData.arch.details}`, "arch");
        }

        if (evalData.hvac) {
          statusCallback('hvac', (evalData.hvac.status || 'approved').toLowerCase(), evalData.hvac.verdict);
          logCallback(`[Termodinámica] ${evalData.hvac.verdict}: ${evalData.hvac.details}`, "hvac");
        }

        if (evalData.elec) {
          statusCallback('elec', (evalData.elec.status || 'approved').toLowerCase(), evalData.elec.verdict);
          logCallback(`[Potencia Crítica] ${evalData.elec.verdict}: ${evalData.elec.details}`, "elec");
          if (evalData.elec.upsCapacityKw && !this.state.electrical.upsCapacityKw) {
            this.state.electrical.upsCapacityKw = evalData.elec.upsCapacityKw;
          }
        }

        if (evalData.cpi) {
          statusCallback('cpi', (evalData.cpi.status || 'approved').toLowerCase(), evalData.cpi.verdict);
          logCallback(`[Racks & Canalización] ${evalData.cpi.verdict}: ${evalData.cpi.details}`, "cpi");
        }

        if (evalData.chief) {
          statusCallback('chief', 'approved', evalData.chief.summary);
          logCallback(`[Director Técnico MTNet] Dictamen: ${evalData.chief.finalVerdict}. ${evalData.chief.summary}`, "chief");
        }

        logCallback(`✅ PROCESAMIENTO AGÉNTICO EN NUBE COMPLETADO (Gemini ${this.geminiConfig.model} + RAG Vectorial).`, "system");

        if (btnRun) {
          btnRun.style.display = 'inline-block';
          btnRun.disabled = false;
          btnRun.innerHTML = '↺ Re-ejecutar';
        }
        if (btnResults) {
          btnResults.style.display = 'inline-block';
        }
        if (statusText) {
          statusText.innerHTML = `✓ <strong>Dictamen Gemini RAG:</strong> ${evalData.chief?.finalVerdict || 'APROBADO'} (${evalData.elec?.selectedUpsModel || 'UPS 40kW'} | ${evalData.hvac?.recommendedUnits || 3}x InRow)`;
        }

        this.saveState();
        this.syncFormValues();
        this.updateAllViews();
      })
      .catch(err => {
        logCallback(`Fallo al consultar Gemini en Nube: ${err.message}. Pasando a motor agéntico local...`, "arch");
        this.runLocalAgentPipeline(orchestrator, logCallback, statusCallback, btnRun, btnResults, statusText);
      });

      return;
    }

    // Default: Run built-in engineering agent pipeline
    this.runLocalAgentPipeline(orchestrator, logCallback, statusCallback, btnRun, btnResults, statusText);
  }

  runLocalAgentPipeline(orchestrator, logCallback, statusCallback, btnRun, btnResults, statusText) {
    orchestrator.runFullDesignPipeline().then((synthesis) => {
      if (btnRun) {
        btnRun.style.display = 'inline-block';
        btnRun.disabled = false;
        btnRun.innerHTML = '↺ Re-ejecutar';
      }
      if (btnResults) {
        btnResults.style.display = 'inline-block';
      }
      if (statusText) {
        statusText.innerHTML = `✓ <strong>Dictamen Emitido:</strong> ${synthesis.verdict} (${synthesis.elec.selectedUps.model} | ${synthesis.hvac.recommendedUnits}x InRow)`;
      }

      // Update state if values were chosen or refined by agents
      if (!this.state.electrical.upsCapacityKw && synthesis.elec.selectedUps) {
        this.state.electrical.upsCapacityKw = synthesis.elec.selectedUps.powerKw;
      }
      this.saveState();
      this.syncFormValues();
      this.updateAllViews();
    }).catch(err => {
      logCallback(`Error crítico en orquestación agéntica: ${err.message}`, "arch");
      if (btnRun) {
        btnRun.style.display = 'inline-block';
        btnRun.disabled = false;
        btnRun.innerHTML = '↺ Reintentar Análisis';
      }
    });
  }

  handleInputChange(element) {
    const path = element.dataset.bind;
    let val;

    if (element.type === 'checkbox') {
      val = element.checked;
    } else if (element.type === 'number') {
      val = parseFloat(element.value);
      if (isNaN(val)) val = 0;
    } else {
      val = element.value;
      if (val === 'true') val = true;
      if (val === 'false') val = false;
    }

    this.setDeepValue(this.state, path, val);

    // Keep multiple bound controls for the same path (e.g. Wizard + Layout toggle) in sync
    document.querySelectorAll(`[data-bind="${path}"]`).forEach(other => {
      if (other !== element) {
        if (other.type === 'checkbox') other.checked = !!val;
        else other.value = val === 0 ? '' : val;
      }
    });

    if (path === 'electrical.upsLayout' || path === 'electrical.upsRedundancy') {
      if (path === 'electrical.upsLayout' && val === 'inrow') {
        this.state.electrical.confineInRowPower = true;
      }
      if (this.state.electrical.positions) {
        delete this.state.electrical.positions.upsA;
        delete this.state.electrical.positions.upsB;
        delete this.state.electrical.positions.upsModular;
      }
    }
    if (path === 'electrical.floorPduType' || path === 'electrical.upsRedundancy') {
      if (path === 'electrical.floorPduType' && val === 'inrow') {
        this.state.electrical.confineInRowPower = true;
      }
      if (this.state.electrical.positions) {
        delete this.state.electrical.positions.floorPdu;
        delete this.state.electrical.positions.floorPduA;
        delete this.state.electrical.positions.floorPduB;
      }
    }

    if (path === 'cooling.brandPreference' || path === 'cooling.strategy') {
      this.populateCoolingCapacities();
    }
    
    this.syncLayoutToolbarUI();
    this.updateHints();
    this.saveState();
    this.updateAllViews();
  }

  applyPowerPlacementMode(mode) {
    if (mode === 'custom') return;
    const isInRow = mode === 'inrow_confined' || mode === 'inrow_outside';
    const isConfined = mode === 'inrow_confined';
    this.state.electrical.upsLayout = isInRow ? 'inrow' : 'perimeter';
    this.state.electrical.confineInRowPower = mode === 'inrow_outside' ? false : true;
    if (isInRow && this.state.electrical.floorPduType === 'perimeter') {
      this.state.electrical.floorPduType = 'inrow';
    } else if (!isInRow && this.state.electrical.floorPduType === 'inrow') {
      this.state.electrical.floorPduType = 'perimeter';
    }

    if (this.state.electrical.positions) {
      delete this.state.electrical.positions.upsA;
      delete this.state.electrical.positions.upsB;
      delete this.state.electrical.positions.upsModular;
      delete this.state.electrical.positions.floorPdu;
      delete this.state.electrical.positions.floorPduA;
      delete this.state.electrical.positions.floorPduB;
    }

    this.saveState();
    this.syncFormValues();
    this.updateHints();
    this.updateAllViews();
  }

  syncLayoutToolbarUI() {
    const elec = this.state.electrical || {};
    const upsLayout = elec.upsLayout || 'perimeter';
    const floorPduType = elec.floorPduType || 'none';
    const confined = elec.confineInRowPower !== false;
    const hasAnyInRow = upsLayout === 'inrow' || floorPduType === 'inrow';

    const selPowerMode = document.getElementById('selPowerPlacementMode');
    if (selPowerMode) {
      if (upsLayout === 'inrow' && (floorPduType === 'inrow' || floorPduType === 'none')) {
        selPowerMode.value = confined ? 'inrow_confined' : 'inrow_outside';
      } else if (upsLayout === 'perimeter' && (floorPduType === 'perimeter' || floorPduType === 'none')) {
        selPowerMode.value = 'perimeter';
      } else {
        selPowerMode.value = 'custom';
      }
    }

    const lblRack = document.getElementById('lblRackCount');
    if (lblRack) {
      lblRack.textContent = `${this.state.racks?.count || 8} Racks`;
    }

    const btnUpsInRow = document.getElementById('btnUpsInRow');
    const btnUpsPerim = document.getElementById('btnUpsPerimeter');
    if (btnUpsInRow && btnUpsPerim) {
      btnUpsInRow.className = `btn btn-sm ${upsLayout === 'inrow' ? 'btn-primary' : 'btn-outline'}`;
      btnUpsPerim.className = `btn btn-sm ${upsLayout !== 'inrow' ? 'btn-primary' : 'btn-outline'}`;
    }

    const btnPduInRow = document.getElementById('btnToggleFloorPduInRow');
    const btnPduWall = document.getElementById('btnToggleFloorPduWall');
    const btnPduNone = document.getElementById('btnToggleFloorPduNone');
    if (btnPduInRow && btnPduWall && btnPduNone) {
      btnPduInRow.className = `btn btn-sm ${floorPduType === 'inrow' ? 'btn-primary' : 'btn-outline'}`;
      btnPduWall.className = `btn btn-sm ${floorPduType === 'perimeter' ? 'btn-primary' : 'btn-outline'}`;
      btnPduNone.className = `btn btn-sm ${floorPduType === 'none' ? 'btn-primary' : 'btn-outline'}`;
    }

    const lblConfine = document.getElementById('lblConfineInRowPower');
    const chkConfine = document.getElementById('chkConfineInRowPower');
    if (chkConfine) {
      chkConfine.checked = confined;
      chkConfine.disabled = !hasAnyInRow;
    }
    if (lblConfine) {
      lblConfine.style.opacity = hasAnyInRow ? '1' : '0.45';
      lblConfine.style.borderColor = (hasAnyInRow && confined) ? '#0284c7' : '#334155';
    }
  }

  getDeepValue(obj, path) {
    return path.split('.').reduce((acc, part) => acc && acc[part], obj);
  }

  setDeepValue(obj, path, value) {
    const parts = path.split('.');
    const last = parts.pop();
    const target = parts.reduce((acc, part) => {
      if (!acc[part]) acc[part] = {};
      return acc[part];
    }, obj);
    target[last] = value;
  }

  syncFormValues() {
    document.querySelectorAll('[data-bind]').forEach(input => {
      const val = this.getDeepValue(this.state, input.dataset.bind);
      if (val !== undefined && val !== null) {
        if (input.type === 'checkbox') input.checked = !!val;
        else input.value = val === 0 ? '' : val;
      }
    });

    const locSelect = document.getElementById('locationSelect');
    if (locSelect) {
      if (this.state.location?.region) {
        const matchIdx = LOCATIONS.findIndex(l => l.region === this.state.location.region);
        if (matchIdx !== -1) {
          locSelect.value = matchIdx;
        }
      } else {
        locSelect.value = "";
      }
    }

    this.syncLayoutToolbarUI();
  }

  switchTab(tabId) {
    this.currentTab = tabId;
    document.querySelectorAll('.nav-tab').forEach(b => b.classList.toggle('active', b.dataset.tab === tabId));
    document.querySelectorAll('.tab-pane').forEach(p => p.classList.toggle('hidden', p.id !== `tab-${tabId}`));

    if (tabId === 'layout') this.renderCurrentLayout();
    if (tabId === 'unifilar') renderUnifilarSVG('unifilarCanvasContainer', this.state);
    if (tabId === 'catalog') this.renderCatalog();
    if (tabId === 'standards') this.renderStandards();
    if (tabId === 'memory') this.renderEngineeringMemory();
    if (tabId === 'bom') this.renderBOM();
    if (tabId === 'site-visit') this.renderSiteVisitChecklist();
  }

  renderCurrentLayout() {
    this.syncLayoutToolbarUI();
    const controls3DBar = document.getElementById('controls3DBar');
    const layoutCanvas = document.getElementById('layoutCanvasContainer');

    if (this.layoutMode === '2d') {
      if (controls3DBar) controls3DBar.style.display = 'none';
      if (layoutCanvas) layoutCanvas.style.display = 'block';
      renderRoomLayoutSVG('layoutCanvasContainer', this.state);
    } else {
      if (controls3DBar) controls3DBar.style.display = 'flex';
      if (layoutCanvas) layoutCanvas.style.display = 'block';
      renderRoomIsometric('layoutCanvasContainer', this.state, this.options3D);
    }
  }

  updateAllViews() {
    const metrics = calculateDataCenterMetrics(this.state);
    this.renderMetricsStrip(metrics);
    this.renderAlerts(metrics.alerts);

    if (this.currentTab === 'layout') this.renderCurrentLayout();
    if (this.currentTab === 'unifilar') renderUnifilarSVG('unifilarCanvasContainer', this.state);
    if (this.currentTab === 'memory') this.renderEngineeringMemory(metrics);
    if (this.currentTab === 'bom') this.renderBOM(metrics);
  }

  renderMetricsStrip(metrics) {
    const container = document.getElementById('metricsStrip');
    if (!container) return;

    const itKw = metrics.itCapacity.itTargetKw || 0;
    const racks = metrics.itCapacity.rackCount || 0;

    container.innerHTML = `
      <div class="metric-card">
        <div class="metric-label">Carga TI Futura</div>
        <div class="metric-value">${itKw} kW</div>
        <div class="metric-sub">${racks} Racks (~${metrics.itCapacity.kwPerRackAvgFuture.toFixed(1)} kW/u)</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Calor Total / Clima</div>
        <div class="metric-value">${metrics.thermal.totalHeatLoadTr} TR</div>
        <div class="metric-sub">${metrics.thermal.totalHeatLoadKw} kWt | ${metrics.thermal.airflowCfmRequired.toLocaleString()} CFM</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">HVAC Recomendado</div>
        <div class="metric-value">${metrics.thermal.unitsTotalNPlus1} Unidades</div>
        <div class="metric-sub">Esquema N+1 (${metrics.thermal.totalInstalledCoolingKw} kW totales)</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">UPS 2N por Ruta</div>
        <div class="metric-value">${this.state.electrical.upsCapacityKw || (itKw > 0 ? Math.ceil(itKw * 1.15) : 0)} kW</div>
        <div class="metric-sub">Ruta A + Ruta B (${this.state.electrical.upsRuntimeMin || 5} min VRLA)</div>
      </div>
      <div class="metric-card" style="${!metrics.electrical.isExistingGenSufficient && this.state.electrical.hasExistingGenerator ? 'border-color: #ef4444;' : ''}">
        <div class="metric-label">Generador Diésel</div>
        <div class="metric-value">${this.state.electrical.generatorExistingKw || 0} kW</div>
        <div class="metric-sub" style="color: ${metrics.electrical.isExistingGenSufficient ? '#34d399' : '#f87171'}">
          ${metrics.electrical.isExistingGenSufficient ? '✓ Suficiente' : `⚠ Sugerido: ${metrics.electrical.recommendedGenKw} kW`}
        </div>
      </div>
    `;
  }

  renderAlerts(alerts) {
    const container = document.getElementById('alertsContainer');
    if (!container) return;

    if (!alerts || alerts.length === 0) {
      container.innerHTML = `
        <div class="alert-box alert-info">
          ℹ <strong>Cuestionario de Diseño:</strong> Ingresa los parámetros de la sala o presiona <em>'⚡ Procesar con Agentes MTNet'</em> para iniciar la investigación automática.
        </div>
      `;
      return;
    }

    container.innerHTML = alerts.map(a => `
      <div class="alert-box alert-${a.type}">
        <strong>${a.title}:</strong> ${a.description}
      </div>
    `).join('');
  }

  renderCatalog() {
    const container = document.getElementById('catalogListContainer');
    if (!container) return;

    container.innerHTML = `
      <div style="display: flex; flex-direction: column; gap: 1.5rem;">
        <div style="display: flex; justify-content: space-between; align-items: center; background: #1e293b; padding: 1rem 1.25rem; border-radius: 8px; border: 1px solid #334155; flex-wrap: wrap; gap: 1rem;">
          <div>
            <h3 style="margin: 0; color: #ffffff; font-size: 1.1rem;">Catálogo de Equipos Validados (Schneider · Vertiv · CPI)</h3>
            <p style="margin: 0.2rem 0 0 0; font-size: 0.8rem; color: #94a3b8;">Fichas técnicas oficiales y compatibilidad regional con México (220V/60Hz)</p>
          </div>
          <button id="btnOpenJustificationTop" class="btn btn-primary btn-sm" style="background: linear-gradient(135deg, #0284c7 0%, #002D62 100%); border: none; font-weight: bold; box-shadow: 0 0 12px rgba(2, 132, 199, 0.4);">
            💡 Justificación Técnica de la Propuesta
          </button>
        </div>

        <!-- UPS Systems -->
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">⚡ Sistemas UPS de Potencia Crítica (Schneider Electric & Vertiv)</h3>
          </div>
          <div class="grid-2">
            ${CATALOG.ups.map(u => `
              <div style="background: #0f172a; padding: 1rem; border-radius: 6px; border: 1px solid #334155;">
                <div style="display: flex; justify-content: space-between; align-items: start;">
                  <span class="brand-badge">${u.brand}</span>
                  <span class="status-badge status-confirmed">${u.powerKw} kW / ${u.powerKva} kVA</span>
                </div>
                <h4 style="color: #ffffff; margin-top: 0.5rem; font-size: 1rem;">${u.model}</h4>
                <p style="font-size: 0.8rem; color: #94a3b8; margin: 0.4rem 0;">${u.topology}</p>
                <div style="font-size: 0.75rem; color: #cbd5e1; line-height: 1.4;">
                  <div>• Eficiencia: <strong>${(u.efficiency * 100).toFixed(1)}%</strong></div>
                  <div>• Dimensiones: <strong>${u.dimensionsMm.width} x ${u.dimensionsMm.depth} x ${u.dimensionsMm.height} mm</strong> (${u.weightKg} kg)</div>
                  <div>• Autonomía típica: <strong>${u.runtimeAtFullLoadMin} min</strong> (${u.batteryType})</div>
                </div>
                <div style="margin-top: 0.8rem; display: flex; gap: 0.5rem; flex-wrap: wrap;">
                  <a href="${u.docUrl}" target="_blank" rel="noopener" class="btn btn-outline btn-sm">
                    ↗ Ficha Oficial
                  </a>
                  <button class="btn btn-outline btn-sm btn-item-justification" style="border-color: #00A3E0; color: #38bdf8;">
                    💡 Justificación Técnica
                  </button>
                </div>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- Cooling Solutions -->
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">❄ Climatización InRow y Perimetral (Schneider & Vertiv)</h3>
          </div>
          <div class="grid-2">
            ${CATALOG.cooling.map(c => `
              <div style="background: #0f172a; padding: 1rem; border-radius: 6px; border: 1px solid #334155;">
                <div style="display: flex; justify-content: space-between; align-items: start;">
                  <span class="brand-badge">${c.brand}</span>
                  <span class="status-badge status-confirmed">${c.capacityKw} kW (~${c.capacityTr} TR)</span>
                </div>
                <h4 style="color: #ffffff; margin-top: 0.5rem; font-size: 1rem;">${c.model}</h4>
                <p style="font-size: 0.8rem; color: #94a3b8; margin: 0.4rem 0;">${c.type} | Flujo: ${c.airflowCfm} CFM</p>
                <div style="font-size: 0.75rem; color: #cbd5e1; line-height: 1.4;">
                  <div>• Factor Sensible: <strong>${(c.sensibleRatio * 100).toFixed(0)}%</strong></div>
                  <div>• Dimensiones: <strong>${c.widthMm} mm ancho (${c.heightMm} mm alto)</strong></div>
                  <div>• Conexión: <strong>${c.voltageNominal}V 3Ph 60Hz</strong></div>
                </div>
                <div style="margin-top: 0.8rem; display: flex; gap: 0.5rem; flex-wrap: wrap;">
                  <a href="${c.docUrl}" target="_blank" rel="noopener" class="btn btn-outline btn-sm">
                    ↗ Ficha Oficial
                  </a>
                  <button class="btn btn-outline btn-sm btn-item-justification" style="border-color: #00A3E0; color: #38bdf8;">
                    💡 Justificación Técnica
                  </button>
                </div>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- Racks & Containment -->
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">🗄 Gabinetes de TI & Contención (CPI, Schneider, Vertiv)</h3>
          </div>
          <div class="grid-3">
            ${CATALOG.racks.map(r => `
              <div style="background: #0f172a; padding: 0.9rem; border-radius: 6px; border: 1px solid #334155;">
                <div style="display: flex; justify-content: space-between; align-items: start;">
                  <span class="brand-badge">${r.brand}</span>
                  <span class="status-badge status-confirmed">${r.heightU}U</span>
                </div>
                <h4 style="color: #ffffff; margin-top: 0.4rem; font-size: 0.9rem;">${r.model}</h4>
                <div style="font-size: 0.75rem; color: #cbd5e1; margin-top: 0.4rem; line-height: 1.4;">
                  <div>• Ancho x Fondo: <strong>${r.widthMm} x ${r.depthMm} mm</strong></div>
                  <div>• Carga Estática: <strong>${r.staticLoadKg} kg</strong></div>
                  <div>• Perforación Puertas: <strong>${r.doorPerforationPct}%</strong></div>
                </div>
                <div style="margin-top: 0.7rem; display: flex; gap: 0.5rem; flex-wrap: wrap;">
                  <a href="${r.docUrl}" target="_blank" rel="noopener" class="btn btn-outline btn-sm">
                    ↗ Especificación Oficial
                  </a>
                  <button class="btn btn-outline btn-sm btn-item-justification" style="border-color: #00A3E0; color: #38bdf8;">
                    💡 Justificación
                  </button>
                </div>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    `;

    // Bind justification modal buttons
    const triggerJustification = () => {
      const metrics = calculateDataCenterMetrics(this.state);
      openJustificationModal(this.state, metrics);
    };

    document.getElementById('btnOpenJustificationTop')?.addEventListener('click', triggerJustification);
    container.querySelectorAll('.btn-item-justification').forEach(b => {
      b.addEventListener('click', triggerJustification);
    });
  }

  renderStandards() {
    const container = document.getElementById('standardsContainer');
    if (!container) return;

    const tia = STANDARDS_KB.standards.tia942c;
    const ash = STANDARDS_KB.standards.ashraeTC99;
    const bicsi = STANDARDS_KB.standards.bicsi002;
    const nom = STANDARDS_KB.standards.nom001sede;

    container.innerHTML = `
      <div style="display: flex; flex-direction: column; gap: 1.5rem;">
        <div style="display: flex; justify-content: space-between; align-items: center; background: #1e293b; padding: 1rem 1.25rem; border-radius: 8px; border: 1px solid #334155; flex-wrap: wrap; gap: 1rem;">
          <div>
            <h3 style="margin: 0; color: #ffffff; font-size: 1.1rem;">Base de Conocimiento Vectorial &amp; Estándares Oficiales</h3>
            <p style="margin: 0.2rem 0 0 0; font-size: 0.8rem; color: #94a3b8;">Estándares internacionales/nacionales (TIA-942-C, ASHRAE TC 9.9, BICSI 002, NOM-001-SEDE, NFPA) respaldados en BD Vectorial + GCS</p>
          </div>
          <div style="display: flex; gap: 0.6rem; flex-wrap: wrap; align-items: center;">
            <span id="dcStandardsVectorBadge" style="font-size: 0.75rem; font-weight: 700; padding: 0.3rem 0.7rem; border-radius: 999px; background: rgba(16,185,129,0.2); color: #34d399;">🧠 BD Vectorial: —</span>
            <button id="btnRefreshDcStandards" class="btn btn-outline btn-sm" style="border-color: #34d399; color: #34d399; font-weight: bold;">
              🔄 Actualizar Estándares Oficiales
            </button>
            <button id="btnOpenJustificationStandards" class="btn btn-primary btn-sm" style="background: linear-gradient(135deg, #0284c7 0%, #002D62 100%); border: none; font-weight: bold;">
              💡 Ver Justificación de la Solución Propuesta
            </button>
          </div>
        </div>
        <div style="display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap; background: #0f172a; border: 1px dashed #38bdf8; border-radius: 8px; padding: 0.75rem 1rem;">
          <span style="font-size: 0.8rem; font-weight: 700; color: #38bdf8;">📥 Indexar PDF/Guía Técnica (TIA / ASHRAE / Schneider / Vertiv) a BD Vectorial:</span>
          <input type="file" id="dcVectorDocFile" accept=".pdf,.txt,.md,.html,.htm" style="flex: 1; min-width: 200px; font-size: 0.8rem; color: #cbd5e1;" />
          <button id="btnUploadDcVectorDoc" class="btn btn-primary btn-sm" style="background: #0284c7; border: none; font-weight: bold;">🧠 Indexar PDF</button>
          <span id="dcVectorStatusMsg" style="font-size: 0.78rem; color: #94a3b8;"></span>
        </div>

        <div class="grid-2">
          <!-- TIA-942-C -->
          <div class="card">
            <div class="card-header">
              <h4 class="card-title">📐 ${tia.code}</h4>
              <span class="brand-badge">Edición ${tia.published}</span>
            </div>
            <p style="font-size: 0.8rem; color: #94a3b8; margin: 0 0 0.8rem 0;">${tia.title}</p>
            <div style="font-size: 0.8rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 0.5rem;">
              <div>• <strong>Claros Espaciales:</strong> Pasillo frío mínimo de ${tia.spatialRules.aisleWidthColdMinMm}mm (${tia.spatialRules.aisleWidthColdMinMm/1000}m); pasillo caliente ${tia.spatialRules.aisleWidthHotMinMm}mm.</div>
              <div>• <strong>Segregación Aérea:</strong> Distancia mínima de ${tia.spatialRules.cableSeparationPowerDataMm}mm entre charolas de datos y fuerza eléctrica.</div>
              <div>• <strong>Rated-2 (N+1):</strong> Componentes redundantes en bus común. Disponibilidad 99.741%.</div>
              <div>• <strong>Rated-3/4 (2N):</strong> Rutas físicamente independientes de distribución activa. Mantenibilidad concurrente. Disponibilidad 99.982%+.</div>
            </div>
          </div>

          <!-- ASHRAE TC 9.9 -->
          <div class="card">
            <div class="card-header">
              <h4 class="card-title">❄️ ${ash.code}</h4>
              <span class="brand-badge">Térmica</span>
            </div>
            <p style="font-size: 0.8rem; color: #94a3b8; margin: 0 0 0.8rem 0;">${ash.title}</p>
            <div style="font-size: 0.8rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 0.5rem;">
              <div>• <strong>Envolvente Recomendada Clase A1:</strong> Bulbo seco de ${ash.recommendedEnvelopes.classA1.tempDryBulbMinC}°C a ${ash.recommendedEnvelopes.classA1.tempDryBulbMaxC}°C (punto de rocío máx ${ash.recommendedEnvelopes.classA1.dewPointMaxC}°C).</div>
              <div>• <strong>Diferencial Térmico (ΔT):</strong> Con pasillo frío confinado se diseña a ${ash.airflowGuidelines.deltaTFahrenheitContainedColdAisle}°F (~12.2°C).</div>
              <div>• <strong>Fórmula de Caudal de Aire:</strong> <code>${ash.airflowGuidelines.formulaCFM}</code>.</div>
            </div>
          </div>

          <!-- BICSI 002-2024 -->
          <div class="card">
            <div class="card-header">
              <h4 class="card-title">🌐 ${bicsi.code}</h4>
              <span class="brand-badge">Diseño 2024</span>
            </div>
            <p style="font-size: 0.8rem; color: #94a3b8; margin: 0 0 0.8rem 0;">${bicsi.title}</p>
            <div style="font-size: 0.8rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 0.5rem;">
              <div>• <strong>Llenado de Canalizaciones:</strong> Factor de llenado inicial no mayor al ${bicsi.bestPractices.cableFillRatioMaxPct}% de la sección útil.</div>
              <div>• <strong>Malla de Puesta a Tierra:</strong> Cuadrícula de referencia de ${bicsi.bestPractices.earthingMeshGridSpacingM}m x ${bicsi.bestPractices.earthingMeshGridSpacingM}m bajo o sobre racks.</div>
              <div>• <strong>Distribución en Losa Sólida:</strong> ${bicsi.bestPractices.raisedFloorVsSlab}</div>
            </div>
          </div>

          <!-- NOM-001-SEDE -->
          <div class="card">
            <div class="card-header">
              <h4 class="card-title">⚡ ${nom.code}</h4>
              <span class="brand-badge">SENER México</span>
            </div>
            <p style="font-size: 0.8rem; color: #94a3b8; margin: 0 0 0.8rem 0;">${nom.title}</p>
            <div style="font-size: 0.8rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 0.5rem;">
              <div>• <strong>Artículo 645:</strong> Desconexión de emergencia accesible para el equipo de cómputo y sistemas HVAC.</div>
              <div>• <strong>Acometidas y Tierras:</strong> Puesta a tierra de baja impedancia para supresión de transitorios (TVSS).</div>
              <div>• <strong>Ampacidad y Agrupamiento:</strong> Factores de derating en conductores para temperaturas de verano superiores a 30°C.</div>
            </div>
          </div>

          <!-- NFPA 70 (NEC) -->
          <div class="card">
            <div class="card-header">
              <h4 class="card-title">⚡ ${STANDARDS_KB.standards.nfpa70.code}</h4>
              <span class="brand-badge" style="background: #1e1b4b; color: #a5b4fc; border-color: #6366f1;">NFPA / Eléctrica</span>
            </div>
            <p style="font-size: 0.8rem; color: #94a3b8; margin: 0 0 0.8rem 0;">${STANDARDS_KB.standards.nfpa70.title}</p>
            <div style="font-size: 0.8rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 0.5rem;">
              <div>• <strong>Artículo 645 (Salas de Cómputo TI):</strong> Disyuntores dimensionados al 125% para cargas continuas de servidores y UPS; reglas de cableado de potencia en piso falso y desconexión de emergencia.</div>
              <div>• <strong>Artículo 250 (Puesta a Tierra y SRG):</strong> Malla equipotencial de referencia de señal a 600x600mm para mitigación de ruido electromagnético de alta frecuencia en racks y PDUs.</div>
              <div>• <strong>Artículos 700 / 702 & 480:</strong> Coordinación selectiva para transferencias por ATS y ventilación adecuada de gases en salas de baterías UPS.</div>
            </div>
          </div>

          <!-- NFPA 180 / 780 / 1801 -->
          <div class="card">
            <div class="card-header">
              <h4 class="card-title">🛡️ NFPA 180 / 780 / 1801</h4>
              <span class="brand-badge" style="background: #2e1065; color: #d8b4fe; border-color: #a855f7;">NFPA / Seguridad & Térmica</span>
            </div>
            <p style="font-size: 0.8rem; color: #94a3b8; margin: 0 0 0.8rem 0;">${STANDARDS_KB.standards.nfpa180.title}</p>
            <div style="font-size: 0.8rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 0.5rem;">
              <div>• <strong>Inspección Termográfica Infrarroja (NFPA 1801 / 70B):</strong> Monitoreo térmico periódico en zapatas de interruptores, bornes y barras de distribución para detección temprana de puntos calientes antes de fallas.</div>
              <div>• <strong>Protección contra Rayos y Transitorios (NFPA 780):</strong> Sistema integral de apantallamiento atmosférico, bajantes equipotenciales y supresores de sobretensiones (SPD) en acometidas.</div>
              <div>• <strong>Barrera y Resistencia al Fuego (NFPA 75 / 80):</strong> Muros y puertas con resistencia certificada al fuego de 1 a 2 horas y sellos intumescentes herméticos en pasos de charolas.</div>
            </div>
          </div>
        </div>
      </div>
    `;

    document.getElementById('btnOpenJustificationStandards')?.addEventListener('click', () => {
      const metrics = calculateDataCenterMetrics(this.state);
      openJustificationModal(this.state, metrics);
    });

    const syncDcVecBadges = (stats) => {
      const total = Number(stats?.total_vectors || 0);
      const mdl = Array.isArray(stats?.embedding_models) && stats.embedding_models.length ? stats.embedding_models[0] : 'local';
      const txt = `🧠 BD Vectorial: ${total} vectores (${mdl})`;
      const b1 = document.getElementById('dcStandardsVectorBadge');
      const b2 = document.getElementById('dcVectorStatsBadge');
      if (b1) b1.textContent = txt;
      if (b2) b2.textContent = `${total} Vectores (${mdl})`;
    };

    fetch('/api/knowledge/vectors/stats?domain=dc_physical')
      .then((r) => (r.ok ? r.json() : null))
      .then((s) => { if (s) syncDcVecBadges(s); })
      .catch(() => {});

    document.getElementById('btnRefreshDcStandards')?.addEventListener('click', async () => {
      const msgEl = document.getElementById('dcVectorStatusMsg');
      if (msgEl) {
        msgEl.style.color = '#38bdf8';
        msgEl.textContent = '⏳ Consultando TIA-942-C / ASHRAE / BICSI / NOM / NFPA y actualizando BD Vectorial...';
      }
      try {
        const resp = await fetch('/api/knowledge/vectors/refresh-standards', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ domain: 'dc_physical', force_web: true }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || 'Error actualizando estándares');
        if (data.vector_stats) syncDcVecBadges(data.vector_stats);
        if (msgEl) {
          msgEl.style.color = '#34d399';
          msgEl.textContent = `✅ ${data.message}`;
        }
      } catch (err) {
        if (msgEl) {
          msgEl.style.color = '#f87171';
          msgEl.textContent = `❌ ${err.message}`;
        }
      }
    });

    document.getElementById('btnUploadDcVectorDoc')?.addEventListener('click', async () => {
      const input = document.getElementById('dcVectorDocFile');
      const msgEl = document.getElementById('dcVectorStatusMsg');
      if (!input?.files?.length) {
        alert('Selecciona un PDF o guía oficial para indexar en Data Center Física.');
        return;
      }
      const fd = new FormData();
      fd.append('file', input.files[0]);
      fd.append('domain', 'dc_physical');
      if (msgEl) {
        msgEl.style.color = '#38bdf8';
        msgEl.textContent = '⏳ Indexando documento en BD Vectorial...';
      }
      try {
        const resp = await fetch('/api/knowledge/vectors/upload-doc', { method: 'POST', body: fd });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || 'Error indexando documento');
        if (data.vector_stats) syncDcVecBadges(data.vector_stats);
        if (msgEl) {
          msgEl.style.color = '#34d399';
          msgEl.textContent = `✅ ${data.filename}: ${data.chunks_created || 0} chunks indexados en BD Vectorial.`;
        }
      } catch (err) {
        if (msgEl) {
          msgEl.style.color = '#f87171';
          msgEl.textContent = `❌ ${err.message}`;
        }
      }
    });
  }

  renderSiteVisitChecklist() {
    const container = document.getElementById('checklistContainer');
    if (!container) return;

    container.innerHTML = `
      <div style="display: flex; flex-direction: column; gap: 1rem;">
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <p style="font-size: 0.875rem; color: #94a3b8;">
            Checklist para el técnico/ingeniero en campo desde el teléfono móvil:
          </p>
          <button id="btnAddChecklistItem" class="btn btn-outline btn-sm">+ Agregar Observación</button>
        </div>

        <div style="display: flex; flex-direction: column; gap: 0.75rem;">
          ${this.state.siteVisit.checklist.map((item, idx) => `
            <div style="background: #0f172a; padding: 0.85rem; border-radius: 6px; border: 1px solid #334155; display: flex; flex-direction: column; gap: 0.5rem;">
              <div style="display: flex; justify-content: space-between; align-items: center;">
                <span style="font-weight: 600; font-size: 0.9rem; color: #ffffff;">${idx + 1}. ${item.item}</span>
                <select class="checklist-status-select" data-idx="${idx}" style="width: auto; padding: 0.25rem 0.6rem; font-size: 0.8rem;">
                  <option value="pending" ${item.status === 'pending' ? 'selected' : ''}>⏳ Pendiente Visita</option>
                  <option value="confirmed" ${item.status === 'confirmed' ? 'selected' : ''}>✓ Confirmado en Sitio</option>
                  <option value="needs_correction" ${item.status === 'needs_correction' ? 'selected' : ''}>⚠ Requiere Corrección</option>
                </select>
              </div>
              <input type="text" class="checklist-notes-input" data-idx="${idx}" value="${item.notes || ''}" placeholder="Notas y mediciones en campo..." style="font-size: 0.8rem; padding: 0.4rem 0.6rem;">
            </div>
          `).join('')}
        </div>
      </div>
    `;

    // Bind checklist status change
    container.querySelectorAll('.checklist-status-select').forEach(sel => {
      sel.addEventListener('change', (e) => {
        const idx = parseInt(e.target.dataset.idx);
        this.state.siteVisit.checklist[idx].status = e.target.value;
        this.saveState();
      });
    });

    // Bind checklist notes
    container.querySelectorAll('.checklist-notes-input').forEach(inp => {
      inp.addEventListener('change', (e) => {
        const idx = parseInt(e.target.dataset.idx);
        this.state.siteVisit.checklist[idx].notes = e.target.value;
        this.saveState();
      });
    });
  }

  renderEngineeringMemory(metrics) {
    const container = document.getElementById('memoryContainer');
    if (!container) return;
    metrics = metrics || calculateDataCenterMetrics(this.state);

    container.innerHTML = `
      <div style="display: flex; flex-direction: column; gap: 1.25rem;">
        <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #334155; padding-bottom: 0.75rem;">
          <div>
            <h2 style="color: #ffffff; font-size: 1.25rem;">MEMORIA DE CÁLCULO PRELIMINAR - MTNet</h2>
            <p style="color: #94a3b8; font-size: 0.8rem;">Proyecto: ${this.state.project.name || 'Sin título'} | Cliente: ${this.state.project.client || 'Sin cliente'} | Fecha: ${this.state.project.date}</p>
          </div>
          <button class="btn btn-outline btn-sm no-print" onclick="window.print()">🖨 Imprimir / Guardar PDF</button>
        </div>

        <div class="grid-2">
          <!-- Balance Térmico -->
          <div class="card">
            <h4 class="card-title">1. Balance Térmico y Carga de Climatización</h4>
            <table style="width: 100%; font-size: 0.85rem; color: #cbd5e1; margin-top: 0.5rem; border-collapse: collapse;">
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Carga TI Futura (Año ${metrics.itCapacity.growthYears}):</td><td style="text-align: right; font-weight: bold; color: #38bdf8;">${metrics.itCapacity.itTargetKw} kW (${Math.round(metrics.itCapacity.itTargetKw * 3412.14).toLocaleString()} BTU/h)</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Pérdidas Térmicas UPS (Eficiencia ${(this.state.electrical.upsEfficiency * 100).toFixed(0)}%):</td><td style="text-align: right;">${metrics.electrical.upsLossesKw} kW</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Iluminación y Servicios Auxiliares:</td><td style="text-align: right;">${metrics.electrical.lightingAndAuxKw} kW</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Factor de Calor Latente (Infiltración 5%):</td><td style="text-align: right;">+5%</td></tr>
              <tr style="border-bottom: 2px solid #00A3E0; font-weight: bold;"><td style="padding: 0.4rem 0; color: #ffffff;">Carga Térmica Total de Diseño:</td><td style="text-align: right; color: #ffffff;">${metrics.thermal.totalHeatLoadKw} kW (${metrics.thermal.totalHeatLoadTr} TR)</td></tr>
              <tr><td style="padding: 0.3rem 0;">Flujo de Aire Requerido (CFM a ΔT 22°F):</td><td style="text-align: right; color: #38bdf8; font-weight: bold;">${metrics.thermal.airflowCfmRequired.toLocaleString()} CFM</td></tr>
              <tr><td style="padding: 0.3rem 0;">Configuración de Equipos HVAC Recomendada:</td><td style="text-align: right; color: #34d399; font-weight: bold;">${metrics.thermal.unitsTotalNPlus1} Unidades InRow (${metrics.thermal.unitsRequiredN} N + 1 Redundante)</td></tr>
            </table>
          </div>

          <!-- Balance Eléctrico & Generador -->
          <div class="card">
            <h4 class="card-title">2. Balance Eléctrico y Respaldo de Emergencia</h4>
            <table style="width: 100%; font-size: 0.85rem; color: #cbd5e1; margin-top: 0.5rem; border-collapse: collapse;">
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Topología de Respaldo UPS:</td><td style="text-align: right; font-weight: bold; color: #818cf8;">${(this.state.electrical.upsRedundancy || '2N') === '2N' ? '2N (Ruta A y Ruta B independientes)' : ((this.state.electrical.upsRedundancy || '2N') === 'N+1' ? 'N+1 Modular (Bus común redundante)' : 'N Simple (Capacidad directa)')}</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Tablero Eléctrico General AC:</td><td style="text-align: right;">${this.state.electrical?.includeMainPanel !== false ? 'Incluido en muro (0.60×0.25×0.85 m a +1.05 m)' : 'No requerido (Alimentación directa externa)'}</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Capacidad Mínima por Camino UPS:</td><td style="text-align: right;">${metrics.electrical.minUpsKwRequiredPerPath} kW (${metrics.electrical.minUpsKvaRequiredPerPath} kVA)</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Consumo Eléctrico de Enfriamiento (COP 3.0):</td><td style="text-align: right;">${metrics.electrical.hvacElectricalPowerKw} kW</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Recarga de Baterías de UPS en Planta:</td><td style="text-align: right;">${metrics.electrical.batteryRechargeAllowanceKw} kW</td></tr>
              <tr style="border-bottom: 2px solid #00A3E0; font-weight: bold;"><td style="padding: 0.4rem 0; color: #ffffff;">Demanda Pico Total del Data Center:</td><td style="text-align: right; color: #ffffff;">${metrics.electrical.totalDataCenterPeakElectricalKw} kW (${metrics.electrical.totalDataCenterPeakKva} kVA)</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Generador Existente Reportado:</td><td style="text-align: right;">${metrics.electrical.existingGenRatingKw} kW</td></tr>
              <tr style="border-bottom: 1px solid #334155;"><td style="padding: 0.3rem 0;">Derating por Sitio (${metrics.environmental.altitude}m, ${metrics.environmental.tempMax}°C):</td><td style="text-align: right; color: #f59e0b;">-${((1 - metrics.environmental.totalGenDerateFactor) * 100).toFixed(1)}% (Útil: ${metrics.electrical.existingGenNetUsefulKw} kW)</td></tr>
              <tr><td style="padding: 0.3rem 0;">Diagnóstico de Planta de Emergencia:</td><td style="text-align: right; font-weight: bold; color: ${metrics.electrical.isExistingGenSufficient ? '#34d399' : '#ef4444'}">${metrics.electrical.isExistingGenSufficient ? 'SUFICIENTE' : `INSUFICIENTE (-${metrics.electrical.genDeficitKw} kW)`}</td></tr>
            </table>
          </div>
        </div>

        <!-- Matriz de Validación de Sitio & Supuestos de Ingeniería (Alineado TIA-942-C & NFPA) -->
        <div class="card" style="margin-top: 0.5rem;">
          <h4 class="card-title">3. Matriz de Requisitos, Supuestos y Pendientes de Visita en Sitio</h4>
          <p style="font-size: 0.8rem; color: #94a3b8; margin: 0 0 0.75rem 0;">
            Alineación con ANSI/TIA-942-C, NFPA 70 y NFPA 180: Los datos marcados como pendientes adoptan supuestos conservadores para no frenar la propuesta comercial.
          </p>
          <table style="width: 100%; font-size: 0.82rem; color: #cbd5e1; border-collapse: collapse;">
            <thead>
              <tr style="border-bottom: 2px solid #334155; text-align: left; color: #94a3b8; font-size: 0.75rem;">
                <th style="padding: 0.4rem 0;">Parámetro Crítico</th>
                <th style="padding: 0.4rem;">Estado</th>
                <th style="padding: 0.4rem;">Criterio / Supuesto Adoptado</th>
                <th style="padding: 0.4rem; text-align: right;">Acción de Validación en Sitio</th>
              </tr>
            </thead>
            <tbody>
              <tr style="border-bottom: 1px solid #1e293b;">
                <td style="padding: 0.5rem 0; font-weight: bold;">Ruta Frigorífica (Azotea)</td>
                <td style="padding: 0.5rem;">
                  <span class="badge" style="${(this.state.engineering?.pipingDistanceM || 'pending') === 'pending' ? 'background: #451a03; color: #fde68a;' : 'background: #064e3b; color: #a7f3d0;'}">
                    ${(this.state.engineering?.pipingDistanceM || 'pending') === 'pending' ? '⚠️ Pendiente Sitio' : '✓ Confirmado'}
                  </span>
                </td>
                <td style="padding: 0.5rem;">${this.state.engineering?.pipingDistanceM === 'extreme' ? 'Distancia extrema > 45m (Requiere Chilled Water)' : 'Se asume distancia estándar < 25m y desnivel < 10m InRow DX con refrigerante R410A'}</td>
                <td style="padding: 0.5rem; text-align: right; color: #94a3b8;">Medir tiro vertical y capacidad en azotea</td>
              </tr>
              <tr style="border-bottom: 1px solid #1e293b;">
                <td style="padding: 0.5rem 0; font-weight: bold;">Autonomía Baterías UPS</td>
                <td style="padding: 0.5rem;">
                  <span class="badge" style="${(this.state.engineering?.batteryAutonomy || '10_vrla') === 'pending' ? 'background: #451a03; color: #fde68a;' : 'background: #064e3b; color: #a7f3d0;'}">
                    ${(this.state.engineering?.batteryAutonomy || '10_vrla') === 'pending' ? '⚠️ Por Definir' : '✓ Seleccionado'}
                  </span>
                </td>
                <td style="padding: 0.5rem;">${this.state.engineering?.batteryAutonomy === '10_lithium' ? '10 min plena carga en Litio LiFePO4 (NFPA 855)' : (this.state.engineering?.batteryAutonomy === '15_vrla' ? '15 min plena carga VRLA' : '10 min plena carga en VRLA Plomo-Ácido')}</td>
                <td style="padding: 0.5rem; text-align: right; color: #94a3b8;">Confirmar SLA y reemplazo con cliente</td>
              </tr>
              <tr style="border-bottom: 1px solid #1e293b;">
                <td style="padding: 0.5rem 0; font-weight: bold;">Autonomía Generador</td>
                <td style="padding: 0.5rem;">
                  <span class="badge" style="${(this.state.engineering?.generatorAutonomyHrs || 'pending') === 'pending' ? 'background: #451a03; color: #fde68a;' : 'background: #064e3b; color: #a7f3d0;'}">
                    ${(this.state.engineering?.generatorAutonomyHrs || 'pending') === 'pending' ? '⚠️ Pendiente Sitio' : '✓ Seleccionado'}
                  </span>
                </td>
                <td style="padding: 0.5rem;">${this.state.engineering?.generatorAutonomyHrs === '24' ? '24 horas continuas (Rated-3 TIA-942)' : (this.state.engineering?.generatorAutonomyHrs === '48' ? '48 horas con tanque nodriza (Rated-4)' : '8 a 12 horas en tanque base integrado (Rated-2)')}</td>
                <td style="padding: 0.5rem; text-align: right; color: #94a3b8;">Inspeccionar tanque y suministro diésel</td>
              </tr>
              <tr style="border-bottom: 1px solid #1e293b;">
                <td style="padding: 0.5rem 0; font-weight: bold;">Hermeticidad Sala (NFPA 75/2001)</td>
                <td style="padding: 0.5rem;">
                  <span class="badge" style="${(this.state.engineering?.ceilingType || 'pending') === 'pending' ? 'background: #451a03; color: #fde68a;' : 'background: #064e3b; color: #a7f3d0;'}">
                    ${(this.state.engineering?.ceilingType || 'pending') === 'pending' ? '⚠️ Pendiente Sitio' : '✓ Confirmado'}
                  </span>
                </td>
                <td style="padding: 0.5rem;">${this.state.engineering?.ceilingType === 'drop_ceiling_unsealed' ? 'Plafón sin sellar: Requiere compuertas de alivio y sellado' : 'Losa de concreto o plafón asegurado mecánicamente'}</td>
                <td style="padding: 0.5rem; text-align: right; color: #94a3b8;">Door Fan Test y sellos intumescentes</td>
              </tr>
              <tr style="border-bottom: 1px solid #1e293b;">
                <td style="padding: 0.5rem 0; font-weight: bold;">Cargas Monofuente (Single-Cord)</td>
                <td style="padding: 0.5rem;">
                  <span class="badge" style="${(this.state.engineering?.singleCordLoadPct || 'pending') === 'pending' ? 'background: #451a03; color: #fde68a;' : 'background: #064e3b; color: #a7f3d0;'}">
                    ${(this.state.engineering?.singleCordLoadPct || 'pending') === 'pending' ? '⚠️ Pendiente Inventario' : '✓ Confirmado'}
                  </span>
                </td>
                <td style="padding: 0.5rem;">${this.state.engineering?.singleCordLoadPct === '0' ? '100% doble fuente: No requiere Rack ATS' : 'Se integran Rack ATS estáticos (<10ms) para proteger cargas monofuente'}</td>
                <td style="padding: 0.5rem; text-align: right; color: #94a3b8;">Inventario de fuentes de servidores/switches</td>
              </tr>
              <tr>
                <td style="padding: 0.5rem 0; font-weight: bold;">Subestación & Red (NFPA 70 / 780)</td>
                <td style="padding: 0.5rem;">
                  <span class="badge" style="${(this.state.engineering?.substationDedicated || 'pending') === 'pending' ? 'background: #451a03; color: #fde68a;' : 'background: #064e3b; color: #a7f3d0;'}">
                    ${(this.state.engineering?.substationDedicated || 'pending') === 'pending' ? '⚠️ Pendiente CFE' : '✓ Confirmado'}
                  </span>
                </td>
                <td style="padding: 0.5rem;">${this.state.engineering?.substationDedicated === 'dedicated' ? 'Subestación dedicada exclusiva para el Data Center' : 'Transformador compartido: Se integran supresores TVSS/SPD Tipo 1/2 y filtro de armónicos'}</td>
                <td style="padding: 0.5rem; text-align: right; color: #94a3b8;">Medir calidad de energía y pozo a tierra (<5Ω)</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  renderBOM(metrics) {
    const container = document.getElementById('bomContainer');
    if (!container) return;
    metrics = metrics || calculateDataCenterMetrics(this.state);

    const bomItems = generateBOMItems(this.state, metrics, this.commercialConfig);
    const totals = calculateBOMTotals(bomItems, this.commercialConfig);
    const isMXN = this.commercialConfig.currency === "MXN";
    const curSymbol = isMXN ? "$ MXN" : "$ USD";

    container.innerHTML = `
      <div style="display: flex; flex-direction: column; gap: 1.25rem;">
        
        <!-- Header & Action Buttons -->
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; border-bottom: 1px solid #334155; padding-bottom: 0.75rem;">
          <div>
            <h3 style="color: #ffffff; font-size: 1.2rem; margin: 0;">BOM & Cotización Comercial MTNet</h3>
            <p style="color: #94a3b8; font-size: 0.8rem; margin: 0.2rem 0 0 0;">
              Infraestructura física validada con márgenes comerciales, conversión de divisas y partidas oficiales.
            </p>
          </div>
          <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
            <button id="btnOpenJustificationBOM" class="btn btn-outline btn-sm" style="border-color: #00A3E0; color: #38bdf8; font-weight: bold;">
              💡 Justificación Técnica
            </button>
            <button id="btnExportExcelXLS" class="btn btn-primary btn-sm">
              📥 Descargar Excel MTNet (.xls)
            </button>
            <button id="btnExportExcelCSV" class="btn btn-outline btn-sm">
              📄 Descargar CSV UTF-8
            </button>
          </div>
        </div>

        <!-- Commercial Parameter Controls -->
        <div style="background: #0f172a; border: 1px solid #334155; border-radius: 6px; padding: 0.9rem; display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 0.75rem; align-items: end;">
          <div class="form-group" style="margin: 0;">
            <label style="font-size: 0.75rem; color: #94a3b8;">Moneda</label>
            <select id="selCurrency" style="font-size: 0.85rem; padding: 0.35rem 0.5rem;">
              <option value="USD" ${!isMXN ? 'selected' : ''}>USD ($ Dólares)</option>
              <option value="MXN" ${isMXN ? 'selected' : ''}>MXN ($ Pesos Mex)</option>
            </select>
          </div>
          <div class="form-group" style="margin: 0;">
            <label style="font-size: 0.75rem; color: #94a3b8;">Tipo de Cambio (MXN/USD)</label>
            <input type="number" id="inpExchangeRate" value="${this.commercialConfig.exchangeRate}" step="0.1" min="10" max="35" style="font-size: 0.85rem; padding: 0.35rem 0.5rem;">
          </div>
          <div class="form-group" style="margin: 0;">
            <label style="font-size: 0.75rem; color: #94a3b8;">Margen Hardware (%)</label>
            <input type="number" id="inpMarginHW" value="${this.commercialConfig.hardwareMarginPct}" step="0.5" min="5" max="50" style="font-size: 0.85rem; padding: 0.35rem 0.5rem;">
          </div>
          <div class="form-group" style="margin: 0;">
            <label style="font-size: 0.75rem; color: #94a3b8;">Margen Canalización (%)</label>
            <input type="number" id="inpMarginCabling" value="${this.commercialConfig.cablingMarginPct}" step="0.5" min="5" max="50" style="font-size: 0.85rem; padding: 0.35rem 0.5rem;">
          </div>
          <div class="form-group" style="margin: 0;">
            <label style="font-size: 0.75rem; color: #94a3b8;">Margen Servicios MTNet (%)</label>
            <input type="number" id="inpMarginServices" value="${this.commercialConfig.servicesMarginPct}" step="0.5" min="5" max="60" style="font-size: 0.85rem; padding: 0.35rem 0.5rem;">
          </div>
        </div>

        <!-- Financial Summary Cards -->
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 0.75rem;">
          <div class="metric-card" style="border-color: #334155;">
            <div class="metric-label">Subtotal Venta (${this.commercialConfig.currency})</div>
            <div class="metric-value" style="font-size: 1.3rem;">
              ${curSymbol} ${totals.subtotalPrice.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div class="metric-sub">Margen ponderado: ${totals.overallMarginPct.toFixed(1)}%</div>
          </div>
          <div class="metric-card" style="border-color: #334155;">
            <div class="metric-label">Utilidad Bruta MTNet</div>
            <div class="metric-value" style="font-size: 1.3rem; color: #34d399;">
              ${curSymbol} ${(totals.profitUSD * totals.rate).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div class="metric-sub">Ganancia estimada antes de impuestos</div>
          </div>
          <div class="metric-card" style="border-color: #334155;">
            <div class="metric-label">I.V.A. (${this.commercialConfig.taxRatePct}%)</div>
            <div class="metric-value" style="font-size: 1.3rem; color: #94a3b8;">
              ${curSymbol} ${totals.ivaAmount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div class="metric-sub">Impuesto al valor agregado</div>
          </div>
          <div class="metric-card" style="border-color: #00A3E0; background: rgba(0, 163, 224, 0.08);">
            <div class="metric-label" style="color: #38bdf8; font-weight: bold;">TOTAL PROPUESTA</div>
            <div class="metric-value" style="font-size: 1.4rem; color: #ffffff;">
              ${curSymbol} ${totals.totalPriceWithTax.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div class="metric-sub" style="color: #38bdf8;">Propuesta llave en mano MTNet</div>
          </div>
        </div>

        <!-- Detailed Itemized Table -->
        <div style="overflow-x: auto;">
          <table style="width: 100%; border-collapse: collapse; font-size: 0.85rem; color: #cbd5e1;">
            <thead>
              <tr style="background: #1e293b; color: #f8fafc; text-align: left; border-bottom: 2px solid #00A3E0;">
                <th style="padding: 0.6rem 0.4rem; text-align: center;">Part.</th>
                <th style="padding: 0.6rem 0.4rem;">Subsistema</th>
                <th style="padding: 0.6rem 0.4rem;">No. Parte</th>
                <th style="padding: 0.6rem 0.4rem;">Descripción Técnica</th>
                <th style="padding: 0.6rem 0.4rem;">Fabricante</th>
                <th style="padding: 0.6rem 0.4rem; text-align: center;">Cant.</th>
                <th style="padding: 0.6rem 0.4rem; text-align: center;">Ud.</th>
                <th style="padding: 0.6rem 0.4rem; text-align: right;">P. Unit (${curSymbol})</th>
                <th style="padding: 0.6rem 0.4rem; text-align: right;">Importe (${curSymbol})</th>
              </tr>
            </thead>
            <tbody>
              ${bomItems.map((item) => `
                <tr style="border-bottom: 1px solid #334155;">
                  <td style="padding: 0.6rem 0.4rem; font-weight: bold; color: #38bdf8; text-align: center;">${item.index}</td>
                  <td style="padding: 0.6rem 0.4rem; font-weight: 600; color: #e2e8f0;">${item.subsystem}</td>
                  <td style="padding: 0.6rem 0.4rem; font-family: monospace; font-size: 0.75rem; color: #94a3b8;">${item.partNumber}</td>
                  <td style="padding: 0.6rem 0.4rem; max-width: 300px;">${item.description}</td>
                  <td style="padding: 0.6rem 0.4rem; color: #cbd5e1;">${item.brand}</td>
                  <td style="padding: 0.6rem 0.4rem; text-align: center; font-weight: bold; color: #ffffff;">${item.qty}</td>
                  <td style="padding: 0.6rem 0.4rem; text-align: center; font-size: 0.75rem;">${item.unit}</td>
                  <td style="padding: 0.6rem 0.4rem; text-align: right;">${item.unitPrice.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                  <td style="padding: 0.6rem 0.4rem; text-align: right; font-weight: bold; color: #ffffff;">${item.totalPrice.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                </tr>
              `).join('')}
            </tbody>
            <tfoot>
              <tr style="border-top: 2px solid #334155; background: #0f172a; font-weight: 600;">
                <td colspan="7" style="padding: 0.6rem; text-align: right;">SUBTOTAL:</td>
                <td colspan="2" style="padding: 0.6rem; text-align: right; color: #ffffff;">${curSymbol} ${totals.subtotalPrice.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
              </tr>
              <tr style="background: #0f172a;">
                <td colspan="7" style="padding: 0.4rem 0.6rem; text-align: right; color: #94a3b8;">I.V.A. (16%):</td>
                <td colspan="2" style="padding: 0.4rem 0.6rem; text-align: right; color: #94a3b8;">${curSymbol} ${totals.ivaAmount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
              </tr>
              <tr style="background: #1e293b; font-weight: bold; font-size: 0.95rem; border-top: 2px solid #00A3E0;">
                <td colspan="7" style="padding: 0.75rem 0.6rem; text-align: right; color: #38bdf8;">TOTAL PROPUESTA MTNET:</td>
                <td colspan="2" style="padding: 0.75rem 0.6rem; text-align: right; color: #ffffff;">${curSymbol} ${totals.totalPriceWithTax.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    `;

    // Bind BOM commercial controls
    document.getElementById('selCurrency')?.addEventListener('change', (e) => {
      this.commercialConfig.currency = e.target.value;
      this.renderBOM();
    });

    document.getElementById('inpExchangeRate')?.addEventListener('change', (e) => {
      this.commercialConfig.exchangeRate = parseFloat(e.target.value) || 18.5;
      this.renderBOM();
    });

    document.getElementById('inpMarginHW')?.addEventListener('change', (e) => {
      this.commercialConfig.hardwareMarginPct = parseFloat(e.target.value) || 18.0;
      this.renderBOM();
    });

    document.getElementById('inpMarginCabling')?.addEventListener('change', (e) => {
      this.commercialConfig.cablingMarginPct = parseFloat(e.target.value) || 22.0;
      this.renderBOM();
    });

    document.getElementById('inpMarginServices')?.addEventListener('change', (e) => {
      this.commercialConfig.servicesMarginPct = parseFloat(e.target.value) || 30.0;
      this.renderBOM();
    });

    document.getElementById('btnOpenJustificationBOM')?.addEventListener('click', () => {
      const metrics = calculateDataCenterMetrics(this.state);
      openJustificationModal(this.state, metrics);
    });

    // Bind Excel exports
    document.getElementById('btnExportExcelCSV')?.addEventListener('click', () => {
      const csvStr = generateExcelCSV(this.state, bomItems, totals, this.commercialConfig);
      const blob = new Blob([csvStr], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `MTNet_BOM_${(this.state.project.name || 'DataCenter').replace(/\s+/g, '_')}_${this.commercialConfig.currency}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    });

    document.getElementById('btnExportExcelXLS')?.addEventListener('click', () => {
      const xlsHtml = generateExcelXLS(this.state, bomItems, totals, this.commercialConfig);
      const blob = new Blob([xlsHtml], { type: "application/vnd.ms-excel;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `MTNet_Cotizacion_${(this.state.project.name || 'DataCenter').replace(/\s+/g, '_')}_${this.commercialConfig.currency}.xls`;
      a.click();
      URL.revokeObjectURL(url);
    });
  }
}

// Instantiate on DOM load
window.addEventListener('DOMContentLoaded', () => {
  window.app = new MTNetApp();
});
