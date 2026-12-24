---
name: mtnet-cctv-expert
description: >-
  Experto en Ingeniería de Seguridad Física, Videovigilancia CCTV, Almacenamiento y Redes de Campo para MTnet.
  Aplica normas IEC/EN 62676-4 (DORI), mejores prácticas Genetec Security Center y Axis Site Designer,
  cálculo de LPR/ANPR, dimensionamiento RAID (Genetec Streamvault / Dell PowerEdge), presupuestos PoE,
  conectividad de campo (UTP 90m, fibra + SFP, fibra energizada + gabinete NEMA, radio PtP, kits solares)
  y flujo consultivo de diseño automático sobre planos o croquis escaneados.
---

# Skill: Experto en Seguridad Física e Ingeniería CCTV MTnet (`mtnet-cctv-expert`)

Este *skill* establece el criterio técnico de ingeniería para diseñar, dimensionar, auditar y cotizar soluciones de videovigilancia IP en **MTnet Services**, integrándose financieramente con `mtnet-cotizador` (`SCJ2926-A01`).

---

## 1. Cuestionario Obligatorio de Descubrimiento (Paso 1)

Antes de seleccionar modelos o colocar cámaras en el plano, se deben confirmar 6 parámetros base:
1. **Tipo de proyecto:**
   * **Planta Nueva (Greenfield):** estándar MTnet recomendado: cámaras **Axis**, VMS **Genetec Security Center Omnicast** (`GSC-Om-E` + `GSC-Om-E-1C` + `GSC-1U-SMA-1Y`), almacenamiento **Dell PowerEdge** o **Genetec Streamvault**.
   * **Ampliación sobre CCTV Existente (Brownfield):** respetar marca de cámaras actual del cliente y su plataforma VMS/almacenamiento (decidir entre usar capacidad libre, expandir discos o agregar servidor dedicado).
2. **Marca de cámaras preferida/existente:** Axis, Avigilon, Dahua, Hanwha Vision, Bosch, Hikvision o **"Otro"** (activando caja de texto editable para cualquier otro fabricante).
3. **Plataforma VMS:** seleccionar **Genetec Security Center (Omnicast)**, **Axis Camera Station Pro**, **Avigilon Unity Video (ACC)**, **Dahua DSS Pro**, **Hanwha Wisenet WAVE**, **Milestone XProtect** o **"Otro"** (caja de texto editable), indicando si la plataforma es **Nueva** (incluye licencia base) o **Ya instalada** (solo licencias por canal).
   * Cuando se elija una marca o VMS **"Otro"** (o cuando se requiera validar modelos vigentes), ejecutar la **investigación web de hojas técnicas (datasheets)** y arquitectura de licenciamiento (`/api/cctv/research-brand` o checkbox `research_web`) para diseñar con parámetros ópticos reales (HFOV, resolución, IR, PoE) y citar las fuentes oficiales.
4. **Días de retención de video:** ej. 15, 30, 60, 90 o 180 días (dato crítico para el almacenamiento).
5. **Perfil de grabación y FPS:** 15 FPS estándar / 30 FPS áreas críticas; grabación 100% continua vs. por movimiento/analítica; códec (`H.265+ / Zipstream / HDSM`, `H.265`, `H.264`).
6. **Arquitectura de almacenamiento preferida:** Dell PowerEdge, Genetec Streamvault, automático por capacidad o expansión de discos en servidor existente.

---

## 2. Reglas Ópticas y Estándar IEC / EN 62676-4 (DORI)

Nunca se elige primero la cámara al azar; primero se define **qué se necesita ver** en cada zona del plano:

| Nivel DORI | Densidad mínima (PPM) | Aplicación típica en planta |
|---|---|---|
| **Identificación (ID)** | **≥ 250 px/m** | Accesos peatonales, torniquetes, recepción, cajas, casetas |
| **Reconocimiento (REC)** | **≥ 125 px/m** | Pasillos principales, andenes de carga, puertas secundarias |
| **Observación (OBS)** | **≥ 62.5 px/m** | Nave industrial, líneas de producción, estacionamientos |
| **Detección (DET)** | **≥ 25 px/m** | Perímetros exteriores, bardas, patios generales |

### Alturas, Inclinación (Tilt) y Contraluz
* **Regla de los 13° (Tilt máximo):** en puntos de **Identificación/Reconocimiento**, mantener el ángulo de inclinación vertical idealmente **≤ 13°** respecto a la horizontal para capturar rostros frontales y evitar vista cenital ("coronilla").
* **Alturas recomendadas:**
  * Accesos y puertas (ID): **2.4 m – 3.0 m**.
  * Interiores generales / pasillos: **3.0 m – 4.0 m**.
  * Perímetros / postes exteriores: **4.0 m – 6.0 m** (con protección IK10 / IP66-IP67).
  * PTZ de patio/perímetro: **5.0 m – 8.0 m**.
* **Contraluz (WDR):** en accesos con puerta hacia exterior soleado, seleccionar cámaras con **Forensic WDR** / True WDR y evitar apuntar directamente contra luminarias o cristales que reflejen el IR.
* **Zonas ciegas y obstáculos:** todo muro, columna o rack bloquea la línea de vista; el diseño debe validar cobertura libre de obstrucciones y traslape en puntos críticos.

### Reglas Específicas para LPR / ANPR (Lectura de Placas)
* **Ancho de placa en imagen:** **130 – 160 píxeles** mínimo sobre el carril.
* **Velocidad de obturación (Shutter fijo):** **1/500s – 1/1000s** (≤ 50 km/h) o **1/1000s – 1/1500s+** (> 50 km/h); nunca dejar shutter automático.
* **Ángulos máximos:** horizontal (skew) **< 15°–20°**, tilt vertical **< 5°**, roll **< 5°**.
* **Óptica e iluminación:** lente telefoto varifocal estrecho cubriendo 1 carril (máx. 2), **IR 850nm** + **High Light Suppression (HLS)** contra faros nocturnos.

---

## 3. Criterio de Selección Automática de Cámaras por Zona

Al analizar las zonas dibujadas en el plano o croquis escaneado:
* **Acceso Peatonal / Puerta Principal (ID ≥ 250 px/m):** Domo o Bullet varifocal 2–5 MP con Forensic WDR, focal ajustada al ancho de la puerta, altura 2.5–3 m.
* **Acceso Vehicular / LPR:** Bullet varifocal telefoto (ej. 6–13 mm o superior) 4–8 MP con WDR/HLS, orientada frontalmente al carril (< 20° skew).
* **Pasillo Largo / Corredor:** Cámara fija o varifocal estrecha (4–9 mm) posicionada en extremo de pasillo evitando puntos ciegos.
* **Sala Abierta / Recepción / Área Colaborativa:** Minidomo gran angular (2.8–3.1 mm, ~102°–113°) o **Fisheye 360°** (6–12 MP) en el centro de la sala.
* **Perímetro / Barda Exterior:** Bullet exterior IP66/IP67 + IK10 con IR 40–60 m (o más); considerar analítica perimetral.
* **Patio de Maniobras / Estacionamiento Amplio:** Multisensor 180°/360° o **PTZ 25x–36x** con IR 150–250 m en altura 6 m+.

---

## 4. Diseño de Almacenamiento, Red y PoE

### Almacenamiento (Genetec Archiver / Streamvault / Dell PowerEdge)
1. **Bitrate por cámara:** considerar resolución (MP), FPS, complejidad de escena (`low/medium/high`), factor de compresión (`H.265+ / Zipstream / HDSM` ~ 0.55–0.65 vs `H.265` ~ 0.68 vs `H.264` = 1.0) y porcentaje de grabación diaria.
2. **Margen operativo y RAID:**
   * Sumar **15%–20% de reserva** para sistema operativo, metadatos de analítica y picos de bitrate.
   * **RAID 6** (recomendado empresarial: soporta 2 fallos simultáneos durante reconstrucción), **RAID 5** (arreglos pequeños), **RAID 10** (máximo desempeño), más **Hot Spare** cuando el tamaño del arreglo lo amerite.
   * En sitios críticos: **Archiver Failover** en Genetec + tarjeta **microSD (Edge Recording / NAR)** en cámara para cero pérdida ante corte de red.

### Red y Presupuesto PoE
* **Presupuesto PoE por potencia PICO (no idle):** sumar consumo máximo (con IR al 100%, calefactor y PTZ) + **25% de holgura** en switch y UPS del IDF/MDF.
  * **PoE 802.3af:** ≤ 15.4 W | **PoE+ 802.3at:** ≤ 30 W | **PoE++ 802.3bt:** 60–90 W.
* **Segmentación:** VLAN dedicada de videovigilancia, uplinks **10GbE SFP+** entre switches de acceso y core/servidores.

---

## 5. Reglas de Conectividad y Energía de Campo

Seleccionar el enlace óptimo según distancia medida desde el IDF/MDF más cercano y condiciones de sitio:
1. **≤ 90 m en interior/nave:** Cableado **UTP Cat 6 / 6A** (bobinas de 305 m con 6% merma + jacks/patch + canalización Conduit/charola, categoría `Inst. SCS` e `Inst. Conduit`).
2. **> 90 m con energía eléctrica en punto remoto:** **Fibra Óptica Monomodo OS2** + par de **Transceivers SFP** + switch PoE local.
3. **> 90 m sin energía eléctrica en punto remoto (con ductería):** **Fibra Óptica Energizada híbrida** + **Gabinete NEMA 4X con Switch PoE industrial** + supresor de descargas GDT y tierra física (< 10 Ohms).
4. **Sin ductería / cruce de vialidades (con energía en sitio):** **Enlace Inalámbrico de Radio PtP** (5 GHz o 60 GHz) validando Línea de Vista y 60% de Zona Fresnel libre.
5. **Poste remoto sin acometida eléctrica ni ductería:** **Kit Celda Solar Autónoma** (dimensionado para **peor escenario invernal**, controlador **MPPT**, baterías **LiFePO4 con ≥ 72 h de autonomía** y gabinete NEMA) + **Enlace de Radio PtP**.
6. **Ampliación con red existente cercana:** aprovechar puerto PoE libre del switch existente cuando cuente con presupuesto eléctrico disponible.
