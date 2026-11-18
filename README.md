# MTnet Proposal Studio — Manual de Operación y Guía Oficial

**MTnet Proposal Studio** es el motor agéntico oficial de cotización, ingeniería preventa y generación documental de MTnet. Permite estructurar propuestas técnicas y comerciales completas generando simultáneamente tres entregables empresariales en un solo clic:
1. **Plantilla de Cotización Excel (.xlsm)** con fórmulas vivas, matrices cambiarias y desglose de Gross Profit (GP).
2. **Propuesta Formal en Hoja Membretada Word (.docx)** con justificación ejecutiva, alcance técnico y diagrama de arquitectura.
3. **Presentación Ejecutiva PowerPoint (.pptx)** con diapositivas de resumen, pilares de solución e inversión consolidada.

---

## 1. Operación de Proyectos (Barra Superior)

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
* **Propósito:** Persistir en base de datos el estado completo de la propuesta actual.
* **Lo que guarda:**
  * Metadatos: Cliente, Proyecto, Folio, Alcance, Moneda, Plazo de crédito y Validez.
  * Tabla completa de partidas con descripciones, marcas, números de parte y costos unitarios.
  * Desglose de viáticos, multiplicadores y gastos adicionales directos.
  * Notas redactadas de Excel, Word y PowerPoint.
  * Render del diagrama de arquitectura hiperrealista generado por la IA.
* **Actualizaciones:** Si el proyecto ya fue guardado previamente, el botón actualiza el registro existente sin duplicarlo.

### 📂 Abrir Proyecto Guardado
* **Propósito:** Consultar, explorar y recuperar cualquier propuesta guardada con anterioridad.
* **Funcionalidades del panel:**
  * **Buscador interactivo en tiempo real:** Filtra por cliente, folio, título de proyecto o autor.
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

## 3. Arquitectura Agéntica de Inteligencia Artificial

La aplicación divide el trabajo cognitivo entre agentes especializados coordinados:

1. **🤖 Agente de Cotizaciones:**
   * Analiza archivos de proveedores en PDF, Excel (.xlsx, .xlsm), CSV o texto plano.
   * Detecta la moneda de origen (USD / MXN), separa números de parte de descripciones y filtra ruido de correos.
2. **🔬 Subagente de Topología e Interconexiones:**
   * Conectado a Gemini con investigación web activa.
   * Investiga las especificaciones reales de los equipos cotizados (puertos SFP+, QSFP, bahías, factor de forma 1U/2U/4U).
   * Deduce la conectividad física de ingeniería: clústeres de cómputo, direct-attach, enlaces ToR LACP, fabrics de GPUs o redes SAN.
3. **🎨 Subagente de Arte (Nano Banana Pro):**
   * Construye el render fotorrealista 16:9 con bandas horizontales en tonos pastel (*Red, Cómputo, Almacenamiento*), biseles auténticos de hardware y recuadro superior derecho de **Leyenda de Conexiones**.
4. **🔍 Subagente Auditor (Gemini Vision):**
   * Examina la imagen renderizada contra las partidas del proyecto para verificar que los componentes y el número de cables coincidan antes de dar el visto bueno.
5. **📄 Subagente Documental:**
   * Redacta con tono ejecutivo formal los antecedentes, la justificación tecnológica, el alcance técnico y las notas comerciales para cada formato de entrega.

---

## 4. Despliegue en la Nube y Variables de Entorno

La solución está empaquetada en un contenedor Docker optimizado para **Google Cloud Run**:
* **URL de Producción:** `https://mtnet-propuestas-rlmcotnh7q-uc.a.run.app`
* **Variables requeridas en `.env`:**
  * `GEMINI_API_KEY`: Clave de Google AI Studio con facturación activa.
  * `GEMINI_TEXT_MODEL`: `gemini-3.8-flash` (deducción y búsqueda web).
  * `GEMINI_IMAGE_MODEL`: `nano-banana-pro-preview,gemini-nano-banana-2.1,gemini-3-pro-image-preview`.
  * `GEMINI_VERIFY`: `1` (auditoría visual automática).
