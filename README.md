# MTnet Proposal Studio — Manual de Operación Integral y Reglas de Negocio

**MTnet Proposal Studio** es la plataforma corporativa oficial de cotización, ingeniería preventa y generación documental de MTnet. Permite estructurar propuestas técnicas y comerciales de alta fidelidad, generando simultáneamente tres entregables empresariales listos para entrega al cliente en un solo clic:
1. **Plantilla de Cotización Excel (.xlsm)** con fórmulas vivas, matrices cambiarias y desglose de Gross Profit (GP) conforme al estándar `SCJ2926-A01`.
2. **Propuesta Formal en Hoja Membretada Word (.docx)** con justificación ejecutiva, alcance técnico, párrafos fluidos y diagrama de arquitectura.
3. **Presentación Ejecutiva PowerPoint (.pptx)** en formato 16:9 con diagnóstico de situación actual, pilares de solución e inversión consolidada.

---

## 1. Operación de Proyectos y Barra Superior

### ✨ Nuevo Proyecto / Limpiar Todo
* **Propósito:** Iniciar una propuesta desde cero con un lienzo 100% limpio.
* **Lo que realiza:**
  * Solicita confirmación para evitar pérdidas accidentales si ya hay datos capturados.
  * Restablece la tabla de partidas a cero elementos.
  * Limpia viáticos, horas de ingeniería y gastos adicionales.
  * Vacía los campos de texto de notas (Excel, Word y PowerPoint) y la descripción del diagrama.
  * Desvincula el diagrama de arquitectura previo para evitar mezclar imágenes entre proyectos.
  * Inicializa el folio de la cotización con la fecha actual.
* **Lo que conserva intacto:**
  * Tipo de cambio oficial del Diario Oficial de la Federación (DOF): **$18.54 MXN**.
  * Días de protección cambiaria (**90 días**) y meses proyectados (**3.0 meses**).
  * Matriz oficial de márgenes Gross Profit (GP): Material (**20%**), MT Service (**40%**), Inst. Specialized (**25%**), Inst. Conduit (**25%**), Inst. SCS (**50%**), Travel (**30%**), Additional Expenses (**20%**).

### 💾 Guardar Proyecto
* **Propósito:** Persistir en base de datos (Cloud Run o local) el estado completo de la propuesta actual.
* **Lo que guarda:**
  * Metadatos: Cliente, Proyecto, Folio, Alcance, Moneda, Plazo de crédito, Validez y Tiempo de Entrega en Semanas.
  * Tabla completa de partidas con descripciones, marcas, números de parte y costos unitarios.
  * Desglose de viáticos, multiplicadores y gastos adicionales directos.
  * Notas redactadas de Excel, Word y PowerPoint.
  * Render del diagrama de arquitectura hiperrealista (si fue generado).
  * Resumen financiero de costos, venta y porcentaje de utilidad bruta global.
* **Actualizaciones:** Si el proyecto ya fue guardado previamente, el botón actualiza el registro existente sin duplicarlo.

### 📂 Abrir Proyecto Guardado
* **Propósito:** Consultar, explorar y recuperar cualquier propuesta guardada con anterioridad.
* **Funcionalidades del panel:**
  * **Buscador interactivo en tiempo real:** Filtra instantáneamente por cliente, folio, título de proyecto o fecha.
  * **Fichas informativas:** Muestra fecha de modificación, subtotal de venta, margen GP global, número de partidas activas y un distintivo `🖼️ Con Diagrama` si ya cuenta con render.
  * **Botón Cargar:** Reconstruye instantáneamente todo el entorno de trabajo (partidas, viáticos, notas, fórmulas y diagrama).
  * **Botón Eliminar (🗑️):** Permite depurar cotizaciones de prueba u obsoletas con confirmación de seguridad.

---

## 2. Nomenclatura y Cálculo Oficial del Folio de Cotización

El folio sigue un estándar corporativo estricto compuesto por:
$$\text{[2 letras Cliente]} + \text{[1 letra Mes]} + \text{[2 dígitos Día]} + \text{[2 dígitos Año]} - \text{[1 letra Versión]} + \text{[2 dígitos Revisión]}$$

```text
       ┌── 2 letras Cliente (ej. GE = Gobierno del Estado)
       │  ┌── 1 letra Mes (A = Ene, B = Feb ... K = Nov, L = Dic)
       │  │  ┌── 2 dígitos Día (ej. 18)
       │  │  │  ┌── 2 dígitos Año (ej. 26 = 2026)
       │  │  │  │   ├── Guión obligatorio
       │  │  │  │   │ ┌── 1 letra Versión Mayor (A = Inicial, B = Cambio Mayor)
       │  │  │  │   │ │  ┌── 2 dígitos Revisión Menor (01 = Inicial, 02 = Adición)
       ▼  ▼  ▼  ▼   ▼ ▼  ▼
     [ G  E  K  18  26 - A  01 ]  ──> Total: 3 letras, 4 números, guión, 1 letra, 2 números
```

### Reglas de Deducción Automática:
1. **Letras 1 y 2 (Cliente):**
   * Se obtienen de las palabras clave del nombre del cliente, omitiendo conectores (*de, del, la, el, los, y, sa, cv*).
   * Ejemplos:
     * *Gobierno del Estado* $\rightarrow$ **GE**
     * *Poder Judicial* $\rightarrow$ **PJ**
     * *Secretaría de Finanzas* $\rightarrow$ **SF**
     * *Nidec* $\rightarrow$ **NI**
     * *Cisco Systems* $\rightarrow$ **CS**
2. **Letra 3 (Mes Corriente en Código Alfabético):**
   * Enero: **A** | Febrero: **B** | Marzo: **C** | Abril: **D** | Mayo: **E** | Junio: **F**
   * Julio: **G** | Agosto: **H** | Septiembre: **I** | Octubre: **J** | Noviembre: **K** | Diciembre: **L**
3. **Dígitos 4 al 7 (Día y Año):**
   * Dos dígitos para el día actual (`01` al `31`) seguidos de dos dígitos para el año corriente (`26` para 2026).
4. **Guión y Código de Revisión:**
   * `-A01`: Versión inicial de la propuesta.
   * `+Rev` (Revisión Menor): Si el cliente pide agregar un componente o ajustar cantidades menores sobre la misma propuesta, avanza a **`A02`**, **`A03`**, etc.
   * `+Ver` (Cambio Mayor): Si el cliente cambia la arquitectura, marca o alcance sustancial del proyecto, avanza a **`B01`**, **`C01`**, etc.

---

## 3. Pestaña 1 — Cotizador y Motor Financiero Oficial (SCJ2926-A01)

### Metadatos Comerciales y Operativos
* **Cliente, Proyecto y Alcance:** Datos institucionales de la cuenta.
* **⏱️ Tiempo de Entrega (Semanas):** Define el plazo estimado de entrega de equipos y despliegue (ej. `6 a 8 semanas`, `10 semanas`). Este campo se sincroniza automáticamente con la propuesta de Word (Tabla de Metadatos y sección Entregables) y con la presentación ejecutiva.
* **Validez y Plazo de Crédito:** Días de validez de la oferta (default `10 días`) y condiciones de crédito (default `30 días`).

### Moneda Base y Cobertura Cambiaria
* **Moneda de Cotización:** Permite cotizar en **USD** (Dólares Americanos) o **MXN** (Moneda Nacional).
* **Tipo de Cambio DOF Oficial:** Tipo de cambio oficial publicado por el Diario Oficial de la Federación (default `$18.54 MXN`).
* **Cobertura Cambiaria:** Protección financiera por volatilidad calculada mediante las fórmulas corporativas:
  $$\text{T.C. Cobertura (USD}\rightarrow\text{MXN)} = \text{DOF} \times 1.01115^{\text{Meses Proyectados}}$$
  $$\text{T.C. Cobertura (MXN}\rightarrow\text{USD)} = \text{DOF} \times 0.991^{\text{Meses Proyectados}}$$
* **Conversión Automática Bidireccional:** Si una partida se ingresa en USD y la cotización es en MXN, el sistema la convierte con la cobertura proyectada; igualmente convierte de MXN a USD si la cotización es en dólares.

### Carga y Análisis de Partidas
* **Captura Manual:** Permite agregar renglones uno a uno especificando Marca, Descripción, Número de Parte, Cantidad, Unidad, Tipo de Costo y Costo Base.
* **Analizador Inteligente de Archivos de Proveedor:**
  * Soporta archivos en formato **PDF**, **Excel (.xlsx, .xlsm)**, **CSV**, **Word (.docx)** o texto pegado.
  * Especializado en cotizaciones oficiales de **Dell Technologies** (ej. presupuestos `3000208240853.1`), **HPE**, **Cisco**, **Lenovo** y mayoristas (Ingram, CompuSoluciones, Tech Data).
  * Agrupa automáticamente componentes técnicos complejos (procesadores, memoria RAM, discos NVMe, controladoras, fuentes redundantes) y sintetiza el equipamiento en partidas limpias y profesionales con sus SKUs correctos.

### Constructor Desplegable de Viáticos y Horas de Ingeniería (S1:T14)
* **Parámetros de Comisión:** Permite configurar personas que viajan, días de estancia en sitio y tarifas por hora de ingeniería:
  * **Ingeniería MT en Sitio:** Tarifa base `$45.00 USD/hora`.
  * **Ingeniería Cloud / Especializada:** Tarifa base `$60.00 USD/hora`.
* **Conceptos Desglosados:** Hospedaje, vuelos, casetas, alimentos, fletes foráneos y fianzas con categoría de costo asignada.
* **Aplicación:** Botones para reflejar los costos calculados directamente en el **Resumen Financiero (`K2:K8`)** o sumarlos como una **Partida Nueva** en la cotización.

### Resumen Financiero y Reglas de Gross Profit (GP)
* **Márgenes Oficiales por Categoría:**
  * Material / Hardware: **20%**
  * MT Service (Servicios MTnet): **40%**
  * Instalación Especializada: **25%**
  * Instalación Conduit: **25%**
  * Instalación SCS (Cableado Estructurado): **50%**
  * Gastos de Viaje (Travel): **30%**
  * Gastos Adicionales / Fletes: **20%**
* **Cálculo de Utilidad y Venta:**
  $$\text{Precio de Venta} = \frac{\text{Costo Total}}{1 - \text{Margen GP}}$$
  $$\text{GP Global} = \frac{\text{Precio de Venta Total} - \text{Costo Total}}{\text{Precio de Venta Total}}$$
* **Indicador en Tiempo Real:** El cuadro de GP Global en la esquina superior derecha y en el resumen financiero se actualiza instantáneamente con cada cambio.

---

## 4. Pestaña 2 — Anexos Técnicos, Asistente de Voz y Deducción Inteligente

### Asistente de Voz y Chat Preventa
* **Dictado a Viva Voz:** Presiona el botón del micrófono para dictar en lenguaje natural el alcance acordado con el cliente, requerimientos especiales y observaciones preventa.
* **Agente Deductor Omnicanal:** Sintetiza conjuntamente todas las fuentes de información:
  1. Tu dictado de voz o instrucciones en el chat.
  2. Los cuadros de texto ya llenados en el formulario.
  3. El anexo técnico o pliego de licitación subido.
  4. La lista de partidas cotizadas del proveedor.

### Regla de Oro del Tono Institucional MTnet
* **Transformación de Lenguaje de Licitación:** Cuando se sube un pliego de licitación pública o RFP, el texto original suele estar redactado en tono imperativo hacia terceros (*"El licitante deberá..."*, *"El proveedor debe de..."*, *"Se deberá contar con..."*).
* **Voz de la Propuesta:** El motor transforma automáticamente estos requerimientos a un tono afirmativo, formal y en primera persona institucional de MTnet (*"Esta propuesta incluye..."*, *"MTnet suministra y garantiza..."*, *"Nuestra solución cuenta con..."*, *"Se realiza la puesta en marcha..."*).

### Importador de Anexos y Reconstrucción de Párrafos (*Paragraph Unwrapping*)
* **Eliminación de Cortes Falsos de Línea:** Las extracciones de texto desde archivos PDF o herramientas OCR suelen cortar las oraciones cada 60-80 caracteres con saltos de línea duros (`\n`), generando párrafos fragmentados ("efecto chorizo").
* **Reconstrucción Fluida:** El sistema une las líneas en oraciones y párrafos continuos, conservando intactos encabezados, subsecciones y viñetas, permitiendo que en Word el texto se justifique al 100% de margen a margen.

### Redacción para los Tres Entregables:
* **Notas de Excel:** Tiempo de entrega, supuestos técnicos y 3 hitos de facturación (40% anticipo, 40% contra entrega de material, 20% finiquito a satisfacción).
* **Detalle para Word:** Título de sección, subtítulo ejecutivo, Antecedentes, Alcance técnico llave en mano y Justificación tecnológica con retorno operativo.
* **Diapositivas PowerPoint:** Portada ejecutiva, retos de la Situación Actual y Solución Propuesta con pilares tecnológicos.

---

## 5. Pestaña 3 — Diagramas de Arquitectura y Renders Hiperrealistas 3D

### Modos de Visualización
1. **📊 Conceptual Ejecutivo:** Diagrama de bloques limpios y cajas de alto nivel orientado a Directores Generales, Finanzas y C-Level.
2. **🖼️ Hiperrealista Fotorrealista:** Renders 3D fotorrealistas con modelos de hardware real de fábrica: chasis Dell PowerEdge con biseles cromados en panal de abeja (3D Honeycomb Bezel), arreglos de almacenamiento PowerStore All-Flash, switches de red Core 100GbE y leyenda de conexiones.
3. **📐 Técnico de Ingeniería:** Blueprint esquemático con puertos (SFP28, QSFP28), enlaces LACP, buses PCIe, interfaces de administración iDRAC y cableado detallado de interconexión.

### Regla Opt-In (Generación Bajo Demanda)
* **Comportamiento Estricto:** El diagrama de arquitectura **SÓLO** se genera e inserta en las propuestas de Word y PowerPoint si el usuario presiona expresamente el botón **"Generar Render / Diagrama"** o sube una imagen manual.
* **Exportaciones Limpias:** Si el usuario no genera el diagrama (por ejemplo, en cotizaciones simples de laptops, computadoras de escritorio o consumibles), los documentos de Word y PowerPoint se descargan limpios, sin imágenes ficticias ni diapositivas vacías de arquitectura.

### Motor Dual y Fallback Garantizado
* **Modo Online con IA:** Consulta Gemini e investiga especificaciones de puertos y topologías en internet.
* **Fallback Dinámico MTnet:** Si la API externa no está disponible, no tiene cuota o presenta restricciones de directiva, el sistema activa automáticamente el motor gráfico interno de MTnet (`diagrams.py`), entregando el render fotorrealista en alta resolución sin arrojar errores.

---

## 6. Pestaña 4 — Exportación de Entregables Oficiales

### 1. Plantilla Oficial Excel (.xlsm)
* Construida a partir de la plantilla corporativa oficial **`SCJ2926-A01.xlsm`**.
* **Fórmulas 100% Vivas:** No estampa valores fijos; todas las operaciones matemáticas (`SUMA`, multiplicaciones de cantidad por costo, fórmulas del tipo de cambio DOF con meses de cobertura y porcentajes de margen GP) quedan activas en las celdas de Excel.
* Archivo macro-habilitado con formato de moneda `$#,##0.00` y estilos de color institucionales.

### 2. Propuesta Formal en Hoja Membretada Word (.docx)
* Hoja membretada oficial con logotipos de MTnet y tipografías corporativas (*Space Grotesk*, *Inter Tight Light*, *Aptos*).
* **Tabla de Resumen de Metadatos:** Encabezado con Cliente, Folio, Proyecto, Fecha de Vigencia, Alcance, Moneda, Plazo de Crédito, **Tiempo de Entrega en Semanas** y Ejecutivo responsable.
* **Justificación Tecnológica en Callout Box:** Recuadro azul ejecutivo sombreado `#F0F6FF` con borde lateral azul MTnet y viñetas estructuradas.
* **Alcance Técnico Llave en Mano:** Párrafos de prosa 100% justificados de margen a margen y especificaciones técnicas organizadas.
* **Resumen Económico y Condiciones Comerciales:** Tabla de partidas, sumatorias, términos de pago e impuestos.
* Diagrama de arquitectura integrado al centro en alta resolución (si fue generado).

### 3. Presentación Ejecutiva PowerPoint (.pptx)
* Diapositivas en formato panorámico 16:9 con paleta de color Navy `#0A1128` y Electric Blue `#0057FE`.
* **Estructura de la Presentación:**
  * Diapositiva 1: Portada institucional con Cliente, Proyecto, Folio y Fecha.
  * Diapositiva 2: Diagnóstico de la Situación Actual y Retos Operativos.
  * Diapositiva 3: Solución Integral Propuesta y Pilares Tecnológicos.
  * Diapositiva 4: Entregables, Póliza de Garantía y Condiciones de Entrega.
  * Diapositiva 5: Diagrama de Arquitectura y Topología (únicamente si fue generado).
  * Diapositiva 6: Resumen Financiero y Cronograma de Inversión.

---

## 7. Flujo Preventa Recomendado (Paso a Paso)

```text
[ 1. Iniciar Proyecto ]
      │  Presiona "✨ Nuevo Proyecto" y verifica el Folio automático (ej. GEK1826-A01).
      ▼
[ 2. Configurar Metadatos ]
      │  Escribe el Cliente, Proyecto, Alcance y el Tiempo de Entrega en Semanas.
      ▼
[ 3. Cargar Cotización ]
      │  Sube el PDF/Excel del proveedor (Dell, HPE, Cisco) en el Analizador IA.
      ▼
[ 4. Configurar Viáticos ]
      │  Despliega el cotizador de viáticos, ingresa personas/días y suma al proyecto.
      ▼
[ 5. Deducir Anexos con IA ]
      │  Dicta por voz o pega el anexo técnico. La IA redactará en tono MTnet.
      ▼
[ 6. Diagrama de Arquitectura (Opcional) ]
      │  Si la solución lo requiere, presiona "Generar Render / Diagrama".
      ▼
[ 7. Guardar y Exportar ]
      │  Guarda en Base de Datos y descarga Excel (.xlsm), Word (.docx) o PPTX (.pptx).
      ▼
[ Propuesta Lista para Entrega ]
```

---

## 8. Agentes de Inteligencia Artificial del Sistema

* **🤖 Agente de Cotizaciones:** Extrae partidas de cotizaciones complejas, desglosa componentes y detecta la moneda de origen (USD / MXN).
* **🔬 Subagente de Topología:** Investiga especificaciones técnicas en internet y deduce enlaces de red (LACP, direct-attach, clústeres, SAN).
* **🎨 Subagente de Renderizado:** Genera los renders tridimensionales y esquemas de ingeniería con acabados oficiales de hardware.
* **🔍 Subagente Auditor:** Valida visualmente que el hardware renderizado corresponda exactamente a las partidas cotizadas.
* **📄 Subagente Documental:** Redacta textos formales, justificando el valor operativo de la tecnología y manteniendo el tono institucional de MTnet.

---

## 9. Suite Unificada de 5 Módulos y Capacidades Transversales (Actualización 2026-12-09)

Además del **Módulo 1 · Cotizador TI (`/datacenter`)**, la plataforma integra otros 4 módulos conectados bajo la misma autenticación corporativa (`@mtnet.com.mx`), persistencia en **Google Cloud Storage** y **T.C. DOF automático al abrir cada módulo**:

1. **Módulo 2 · Estudio de Cableado Estructurado SCS (`/cabling`):** Calibración unificada de 2 puntos, selección y borrado universal (`Supr` / 🗑️), ruteo ortogonal TIA-568/569, interconexión automática **Backbone de Fibra MDF ↔ IDF/TE**, Consorcio Multiagente con caché de fichas técnicas (30 días), BD Vectorial Semántica (TIA/BICSI + PDFs) y panel de Fichas Técnicas Oficiales.
2. **Módulo 3 · MTNet Datacenter Infraestructura Física (`/dc-physical`):** Diseño físico TIA-942-C / BICSI 002-2024 / ASHRAE (cálculos y layout deterministas preservados) conectado a la BD Vectorial Semántica para consulta RAG y subida de PDFs técnicos.
3. **Módulo 4 · Estudio CCTV & Analítica DORI (`/cctv`):** Estudio óptico IEC/EN 62676-4 sobre planos PDF/DXF/Imagen, selección/borrado universal, presupuesto PoE+ y RAID, Consorcio Multiagente verificador de fichas, BD Vectorial de estándares y panel de Fichas Técnicas Oficiales.
4. **Módulo 5 · Dell Technologies Enterprise Solution Architect (`/dell-architect`):** Módulo exclusivo de diseño arquitectónico **sin precios ni costos visibles** (con exclusión explícita de VxRail y bloqueo Anti-EOL). Soporta dictado por voz/narrativa o RVTools/LiveOptics, Consorcio Multiagente respaldado por **Dell Technologies Info Hub** y **BD Vectorial**, despiece de **Infraestructura Desagregada**, exportación oficial de **PowerSizer JSON (`Structures` + Checksum SHA-512)**, auditoría técnica de configuraciones y puente directo hacia `/datacenter?from_dell=1` para cotización financiera.

> Para la especificación técnica completa orientada a auditoría de código, consulta [respaldos_ia/INSTRUCTIVO_Y_ESPECIFICACION_COMPLETA_MTNET.md](respaldos_ia/INSTRUCTIVO_Y_ESPECIFICACION_COMPLETA_MTNET.md).
