# Memoria Técnica y Bitácora del Proyecto — MTnet Engineering Suite

> **REGLA OBLIGATORIA DE USO DE ESTA MEMORIA**
> 1. **ANTES de iniciar cualquier tarea, cambio, diagnóstico o despliegue**, el agente DEBE leer este archivo `memoria.md` para revisar arquitectura, reglas de negocio, errores pasados y convenciones verificadas.
> 2. **DESPUÉS de completar cualquier tarea o despliegue**, el agente DEBE actualizar la sección de **Bitácora de Cambios** (y la de **Errores Cometidos y Lecciones**, si surgió algún bug o trampa nueva) con fecha, archivos modificados, pruebas ejecutadas y estado final.
> 3. Las reglas raíz [GEMINI.md](./GEMINI.md) y [AGENTS.md](./AGENTS.md) se cargan automáticamente en cada sesión para hacer obligatorio este flujo y preservar las convenciones del repositorio.

---

## 1. Identidad y Despliegue en Producción (Google Cloud Run)

- **Repositorio / Workspace:** `/Users/tomasorozco/Documents/MTNET PROPUESTAS` (rama `main`, remoto privado GitHub `origin`: `https://github.com/tomasorozco1970/mtnet-propuestas.git`).
- **Carpeta complementaria en Google Drive (docs, plantillas y anexos):**
  - `proyectos de desarrollo`: `https://drive.google.com/drive/folders/1eoMXW-cPh2rlr8_CNnFIqsip0QOJ2cYT`
  - `MTNET PROPUESTAS`: `https://drive.google.com/drive/folders/1OV635-0f74K3IxfxgdJruS6MMw-voGuo`
    - `Documentacion_y_Respaldos`: `1nPoL-FO2utAelPUmcrwXr6pPafZpIyU-`
    - `Plantillas`: `1c6yAwFwRK4fe_ylfH7DMbs2C3afAPtQw`
    - `Ejemplos_de_Salida`: `108VlEa8_ykZLrU2a6Nn5y8bP4mplnyYM`
    - `Cotizaciones_y_Anexos_Cliente`: `19N5P4D6Z2AVFfrSHymiL4_asC8GIgfZY`
- **Plataforma:** MTnet Proposal Studio / MTnet Engineering Suite (FastAPI + HTML/JS vanilla).
- **Servicio Cloud Run:** `mtnet-propuestas`
- **Proyecto GCP:** `ia-mtnet`
- **Región:** `us-central1`
- **URL pública vigente:** `https://mtnet-propuestas-725323529075.us-central1.run.app` (alias `.a.run.app`: `https://mtnet-propuestas-rlmcotnh7q-uc.a.run.app`)
- **Última revisión desplegada:** `mtnet-propuestas-00112-hv2` (2026-12-23, 100% del tráfico, `/api/health` -> `HTTP 200`).
- **Recursos del contenedor:** `1Gi` RAM, `1000m` CPU, puerto `8080`, `timeoutSeconds: 300`, `--allow-unauthenticated`.
- **Persistencia:** SQLite local (`projects.db`, ignorado en `.dockerignore` / `.gitignore`) sincronizado con Google Cloud Storage en el bucket `mtnet-propuestas-data-ia-mtnet`.
- **Autenticación y RBAC (`backend/auth.py`, `backend/main.py`):**
  - Middleware `enforce_auth_and_headers` protege todas las rutas `/api/*` excepto `/api/health` y `/api/auth/*`.
  - Flujo OAuth 2.0 server-side (`/api/auth/login` → `/api/auth/callback`, normalizando host alias Cloud Run para evitar `redirect_uri_mismatch`) + cookie firmada `mtnet_session` (`HMAC-SHA256`, `HttpOnly`, `SameSite=Lax`, TTL 14 días).
  - Restringido a dominio `@mtnet.com.mx` con lista blanca explícita en GCS (`auth/allowed_users.json` en `mtnet-propuestas-data-ia-mtnet`, admin `torozco@mtnet.com.mx`, `AUTH_REQUIRED=true`, `AUTH_REQUIRE_EXPLICIT_ALLOWLIST=true`).
- **Límites de seguridad y ejecución (`backend/main.py`):**
  - `MAX_UPLOAD_BYTES = 25 MB`, `MAX_RAW_TEXT_CHARS = 250,000` (`HTTP 413`), evaluación aritmética segura por AST (`_safe_eval_arithmetic`, prohibido `eval()`), `_validate_office_zip_safety` contra ZIP bombs, `_DIAGRAM_SEMAPHORE` (máx. 3 renders concurrentes) y `run_in_threadpool` para parseos pesados.
- **Reglas financieras oficiales (`backend/pricing_engine.py`, detalle en `.agents/skills/mtnet-cotizador/SKILL.md`):**
  - Cobertura cambiaria USD→MXN: `DOF * 1.01115^meses`; MXN→USD: `DOF * 0.991^meses`.
  - Gross Profit default por categoría: Material `20%`, MT Service `40%`, Inst. Specialized `25%`, Inst. Conduit `25%`, Inst. SCS `50%`, Travel Expenses `30%`, Additional Expenses `20%`. Venta por margen sobre precio final: `ROUND((1 - Disc) * Costo / (1 - GP - gp_var), 2)`.
- **Variables de entorno y secretos:**
  - En local viven en `.env` (y referencia en `env.yaml`), excluidos del build por `.dockerignore`.
  - En Cloud Run se encuentran configuradas directamente en el servicio (`GEMINI_API_KEY`, `GEMINI_TEXT_MODEL=gemini-3.8-flash`, `GEMINI_IMAGE_MODEL`, `GEMINI_VERIFY=1`, `GCS_PROJECTS_BUCKET`, `AUTH_*`, `GOOGLE_CLIENT_*`, `SESSION_SECRET`).

---

## 2. Arquitectura de Módulos y Mapa de Archivos

1. **Módulo 1 · Cotizador TI & Cómputo (`/datacenter`)**
   - Frontend: `frontend/index.html`, `frontend/app.js`, `frontend/styles.css`, `frontend/exec_approval.js`, `frontend/project_rename.js`, `frontend/table_resize.js`
   - Backend: `backend/pricing_engine.py` (cálculos `SCJ2926-A01`, cobertura cambiaria DOF USD↔MXN, márgenes GP), `backend/parsers.py` (analizador multi-archivo de cotizaciones, anexos técnicos, asistente de voz/4 salidas), `backend/generators.py` (`.xlsm`, `.docx`, `.pptx`), `backend/validator.py`, `backend/diagrams.py`, `backend/ai_diagrams.py`.
2. **Módulo 2 · Cableado Estructurado SCS (`/cabling`)**
   - Frontend: `frontend/cabling.html`, `frontend/cabling.js`
   - Backend: `backend/scs_engine.py`, `backend/engineering_agents.py`
3. **Módulo 3 · Videovigilancia CCTV & DORI (`/cctv`)**
   - Frontend: `frontend/cctv.html`, `frontend/cctv.js`
   - Backend: `backend/cctv_engine.py`
4. **Módulo 4 · Data Center Física (`/dc-physical`)**
   - Frontend: `frontend/dc-physical/`
   - Backend: `backend/dc_physical_engine.py`
   - **Regla estricta:** NO modificar la matemática determinista, layout 2D/3D ni lógica propia de cálculo de Data Center Física.
5. **Módulo 5 · Arquitecto Empresarial Dell (`/dell-architect`)**
   - Frontend: `frontend/dell_architect.html`, `frontend/dell_architect.js`
   - Backend: `backend/dell_architect_engine.py`
   - **Reglas estrictas:** Sin precios/costos visibles en este módulo (la parte económica vive en `/datacenter?from_dell=1`), regla Anti-EOL y exclusión explícita de VxRail.
6. **Transversal e Infraestructura**
   - API principal: `backend/main.py`
   - BD / GCS / revisiones: `backend/db.py`
   - RAG / Vector store: `backend/vector_store.py`
   - Portal y Auth JS: `frontend/portal.html`, `frontend/auth.js`
   - Plantillas oficiales: `backend/templates/SCJ2926-A01_Corregido.xlsm`, `backend/templates/plantilla_word.docx`, `backend/templates/plantilla_presentacion.pptx`
   - Skills del workspace: `.agents/skills/mtnet-cotizador/SKILL.md`, `.agents/skills/mtnet-cctv-expert/SKILL.md`
   - Entorno Docker: `Dockerfile` (`python:3.12-slim`, solo copia `backend/` y `frontend/`, instala `requirements.txt` incluyendo `python-docx`, `openpyxl`, `xlrd`, `pypdf`, `pypdfium2`, `pillow`, `ezdxf`, `numpy`, `requests`, `fastapi==0.116.1`, `uvicorn[standard]==0.35.0`). No hay LibreOffice ni `soffice` en el contenedor.

---

## 3. Errores Cometidos, Causas Raíz y Reglas para No Repetirlos

### Error 1 — Alucinación de Gemini (`Dell PowerEdge R660xs`, `210-BNYH`, `$7,659.19`) al analizar `.docx`
- **Qué pasó:** Al subir `QUO-28130560-D9M2P4-1.docx` (cotización de licencias Omnissa Horizon por `$103,307.46 USD`), el analizador devolvió `1.1 | Dell | Servidor PowerEdge R660xs - Chasis de 2.5" con hasta 8 unidades | 210-BNYH | 1 | pza | $7,659.19` bajo `Motor IA Gemini (USD)`.
- **Causas raíz combinadas:**
  1. `parse_supplier_quote_file` en `backend/parsers.py` solo leía `doc.tables` y `doc.paragraphs` de primer nivel (`python-docx`). Ignoraba tablas y párrafos dentro de cuadros de texto (`<w:txbxContent>`), controles (`<w:sdt>`), tablas anidadas (`1x1` wrapper), encabezados/pies e imágenes embebidas (`word/media/*`), típicos de `.docx` exportados desde PDF/CRM.
  2. Al quedar vacío o sin precios el texto extraído, `parse_supplier_quote_text` llamaba igual a `_call_gemini_json` sin guardia de texto vacío/sin dígitos, y el `system_instruction` tenía ejemplos literales con `'210-BNYH'` y `'Dell'`. Con entrada vacía y `responseMimeType: application/json`, Gemini inventó un servidor Dell usando el SKU de ejemplo del propio prompt.
  3. No existía verificación posterior contra el texto fuente (`grounding`) para detectar respuestas inventadas por la IA.
- **Regla preventiva:**
  - Nunca enviar texto vacío o sin dígitos numéricos a `_call_gemini_json` (`_call_gemini_json` y `parse_supplier_quote_text` ya tienen guardias explícitas).
  - Nunca incluir SKUs o modelos reales de hardware como ejemplos en prompts de extracción (pueden contaminar o provocar alucinaciones cuando hay poca señal).
  - Mantener `_verify_ai_quote_items_grounded` en `parse_supplier_quote_text` y la protección de SKU en `_refine_quote_items_with_ai` para no sobrescribir un SKU real por uno no respaldado.
  - Para `.docx`, usar siempre `_extract_docx_quote_content` y respaldo de imágenes `_extract_docx_media_parts`; para `.pdf` sin texto o con fallback grueso de subtotal, usar respaldo visual `_render_pdf_media_parts` con `pypdfium2`.

### Error 2 — Tablas estrechas con texto partido y `Precio de lista` pisando a `Precio unitario`
- **Qué pasó:** En tablas exportadas de 16 columnas (como Omnissa/Broadcom/Salesforce):
  - Los encabezados se parten entre líneas (`Can\ntida\nd`, `Preci\no\nde\nlista\nUSD`, `Preci\no\nunita\nrio\nUSD`), al igual que los SKUs (`HAH\n-\nCRC\nUB-1...`) y cifras (`17,16\n0.66`, `12,01\n2.46`).
  - `_parse_tabular_rows` usaba `col_map.setdefault` en orden izquierda→derecha, tomando `Precio de lista USD` (`$17,160.66`) en vez de `Precio unitario USD` (`$12,012.46`), inflando ~43% el costo real al ignorar el 30% de descuento MSRP.
  - Filas combinadas de título (`"Productos"`) o tablas divididas entre páginas sin repetir cabecera rompían el parser.
- **Regla preventiva:**
  - Usar `_match_quote_table_headers` con normalización compacta (sin saltos intra-palabra), exigencia de `>=2` celdas distintas, exclusión de columnas de descuento/margen y puntuación explícita para preferir **Precio Unitario / Neto** sobre **Precio de Lista / MSRP** y **Precio Extendido Neto** sobre **Valor del contrato / Público**.
  - Normalizar números partidos (`_clean_cell_number`), SKUs partidos (`_clean_wrapped_sku`) y descripciones envueltas (`_clean_wrapped_cell_desc`).

### Error 3 — Rotura sutil al limpiar saltos en fechas y etiquetas partidas (detectado en pruebas)
- **Qué pasó:** En el primer intento del test unitario de filas `Comentarios:`, `"Comme\nntarios\n:"` quedó como `"Comme ntarios :"` (no coincidió con `^comentarios?:?$`) y `"START 02-\nFeb-2027"` quedó como `"START 02- Feb-2027"` al reemplazar `\n` por espacio.
- **Regla preventiva:**
  - Al comparar etiquetas de texto proveniente de celdas estrechas de Word/PDF, quitar espacios/saltos con `re.sub(r"\s+", "", s)` antes del regex.
  - Al unir líneas de fechas/códigos con guión partido (`02-\nFeb-2027`), colapsar `(\d)-\s+([A-Za-z0-9])` a `\1-\2`.
  - Siempre probar con casos reales que tengan `\n` *dentro* de palabras, números, SKUs y fechas.

### Error 4 — XML `<mc:AlternateContent>` en `.docx` duplica cuadros de texto si no se filtra `<mc:Fallback>`
- **Qué pasó / trampa conocida:** Word guarda simultáneamente la versión DrawingML en `<mc:Choice>` y la versión legacy VML en `<mc:Fallback>`. Recorrer ciegamente todos los `<w:txbxContent>` duplica cada partida.
- **Regla preventiva:** En `_walk_wml_container`, `_extract_wml_paragraph_text` y `_extract_wml_cell_text`, cuando exista `<mc:Choice>` dentro de `<mc:AlternateContent>`, ignorar `<mc:Fallback>`. Además, en pruebas con `docx.oxml.ns.nsdecls`, recordar que `'mc'` y `'v'` no están en `nsmap` por defecto y deben declararse como `xmlns:mc=...` y `xmlns:v=...`.

### Error 5 — Pérdida de partidas en UI si un archivo falla al "Reemplazar"
- **Qué pasó:** En `frontend/app.js` (`importSupplierFile`), al seleccionar *"Analizar Archivo(s) y Reemplazar"*, `appState.items = incoming` sobrescribía toda la tabla incluso si `incoming` venía vacío (`[]`) por fallo de lectura.
- **Regla preventiva:** Solo reemplazar `appState.items` cuando `incoming.length > 0`; si viene vacío, conservar las partidas previas y mostrar el error/aviso en el resumen y toast.

### Error 6 — Despliegue Cloud Run y variables de entorno
- **Trampa conocida:** `deploy_gcp.sh` usa `gcloud run deploy "${SERVICE_NAME}" --source . ...`, mientras `cloudbuild.yaml` existe como referencia histórica pero `.dockerignore` excluye `.env`, `env.yaml` y `projects.db`. El servicio en vivo tiene `timeoutSeconds: 300`, `memory: 1Gi` y 12 variables de entorno críticas (incluyendo `GEMINI_API_KEY`, `AUTH_*`, `SESSION_SECRET`).
- **Regla preventiva:**
  - Antes de desplegar o cambiar configuración en GCP, inspeccionar el servicio activo con `gcloud run services describe mtnet-propuestas --region us-central1 --project ia-mtnet` (o `cloudrun` MCP `get_service`).
  - No usar `deploy_local_folder` del MCP de `cloudrun` a ciegas porque no expone `--memory 1Gi`, `--allow-unauthenticated` ni `--timeout 300`. Usar:
    ```bash
    gcloud run deploy mtnet-propuestas --source . --project ia-mtnet --region us-central1 --platform managed --allow-unauthenticated --memory 1Gi --port 8080 --timeout 300
    ```
  - Verificar siempre `https://mtnet-propuestas-725323529075.us-central1.run.app/api/health` tras cada despliegue esperando `HTTP 200`.
  - Recordar las reglas del sandbox de terminal en Antigravity: intentar primero en sandbox estándar (`BypassSandbox: false`) y solo reintentar `gcloud` / `curl` externo con `BypassSandbox: true` manteniendo exactamente el mismo `toolSummary`.

---

### Hallazgos de auditoría 2026-12-24 — pendientes de corregir
- **Trazabilidad y aprobación:** `compute_proposal_snapshot_hash` omite costos manuales, viáticos dinámicos, arrendamiento y parte del control cambiario. Prueba sintética: sumar $500 de costo cambió GP de 20% a -20% sin cambiar SHA-256; activar arrendamiento tampoco cambió el hash. El servidor acepta el hash aportado por el cliente y no exige una aprobación de servidor ligada a revisión. Canonicalizar todos los insumos, recalcular en servidor y documentar aprobación auditable de la revisión.
- **Validación financiera/comercial:** con pago y entrega definidos, se aceptaron cantidades negativas, tipo de cambio negativo, DOF sin evidencia, H200 respaldado solo por H100, "Solo suministro" con una partida de instalación y un hito de pago pendiente. El GP de 100% bloquea exportación pero muestra un cálculo previo artificial usando denominador 0.01. Validar dominios, cantidades, monedas, tasas y alcance; no modificar las fórmulas oficiales SCJ2926-A01.
- **Extracción con IA:** el chequeo de grounding acepta SKU correcto aun con cantidad y precio erróneos. Reproducción aislada: SKU sintético DEMO-ABC con cantidad 1 y precio 100 MXN aceptó cantidad 99 y precio 99,999. Conciliar SKU, fila, cantidad, precio neto, moneda, extensión y subtotal; pedir revisión humana ante diferencias y no inventar partidas.
- **Salida al cliente:** el ZIP marcado cliente incluye XLSM con costos, márgenes y variaciones. Separar la plantilla interna de una salida comercial sanitizada; no ocultar solamente columnas. Proteger campos de texto de fórmulas involuntarias y regenerar fórmulas financieras a partir de números validados.
- **Permisos y concurrencia:** la ruta de actualización de permisos SQLite retorna None con mock y el bloque SQL queda fuera de la función efectiva; `rename_project` aparece dos veces. Renombrar/cambiar permisos GCS carece de precondición de generación; el fallo del historial GCS puede aun devolver éxito. Unificar funciones y aplicar CAS a todas las mutaciones, conservar historial y recuperar errores sin sobrescrituras.
- **RBAC y trabajos IA:** el mapa de rutas omite cálculo, parsers, consultas vectoriales y diagramas. Los trabajos de diagramas viven en memoria por instancia sin verificación de propietario; añadir permisos exhaustivos, vínculo usuario/proyecto y cola persistente que soporte reinicio y escalado. Limitar tamaño agregado y cantidad de archivos por lote. No probar con usuarios o datos ajenos en producción.
- **Operación:** `deploy_gcp.sh` omite proyecto y timeout de 300 s prescritos en AGENTS.md. No hay pruebas automatizadas ni CI rastreados en el commit revisado. Los archivos de ejemplo siguen rastreados aunque estén ignorados; verificar ausencia de documentos de clientes/costos. Versionar pruebas sintéticas, fijar dependencias reproducibles y adoptar despliegue con verificación y rollback.

---

## 4. Procesos Operativos Estándar

### A. Verificación local antes de desplegar
1. Compilación Python: `python3 -m py_compile backend/parsers.py backend/main.py` (y archivos modificados).
2. Sintaxis JS (si `node` está disponible): `node --check frontend/app.js` (y scripts modificados).
3. Pruebas unitarias y de endpoint con `fastapi.testclient.TestClient(app)` y mocks offline de `_call_gemini_json` cuando se prueben parsers IA (evita consumo innecesario de cuota y funciona dentro del sandbox sin red).
4. Arranque local si se requiere probar en vivo: `./start_local.sh` (`uvicorn main:app --host 0.0.0.0 --port 8080 --reload` desde `backend/`).

### B. Despliegue a Producción (Cloud Run)
1. Confirmar que el código compiló y pasó pruebas.
2. Inspeccionar estado previo del servicio `mtnet-propuestas` (`ia-mtnet`, `us-central1`).
3. Ejecutar `gcloud run deploy mtnet-propuestas --source . --project ia-mtnet --region us-central1 --platform managed --allow-unauthenticated --memory 1Gi --port 8080 --timeout 300`.
4. Confirmar revisión nueva con 100% de tráfico y probar `GET /api/health` (`HTTP 200`, `storage.backend == "gcs"`, `templates` en `true`).

---

## 5. Bitácora de Cambios y Sesiones

### 2026-12-23 / 2026-12-24 — Corrección Analizador `.docx`/`.pdf` Anti-Alucinación, Despliegue y Memoria Persistente
- **Contexto:** El usuario reportó que al subir `QUO-28130560-D9M2P4-1.docx` (cotización Omnissa Horizon VDI de 2 partidas por `$103,307.46 USD`), la app mostraba `Dell | Servidor PowerEdge R660xs | 210-BNYH | $7,659.19 | Motor IA Gemini (USD)`.
- **Archivos modificados:**
  - `backend/parsers.py`:
    - Añadido extractor XML profundo `_extract_docx_quote_content` (`_walk_wml_container`, `_extract_wml_table_rows`, `_extract_wml_cell_text`, `_extract_wml_paragraph_text`) cubriendo cuadros de texto `<w:txbxContent>` (sin duplicar `<mc:Fallback>`), SDTs, tablas anidadas y headers/footers; reutilizado también en `_extract_raw_annex_paragraphs`.
    - Añadida fusión de tablas partidas entre páginas en `.docx`.
    - Añadido respaldo multimodal compartido `_extract_quote_from_media_parts` + `_extract_docx_media_parts` (`word/media/*`) + `_render_pdf_media_parts` (`pypdfium2`).
    - Mejorado `_parse_tabular_rows` con `_match_quote_table_headers` (prioridad Unitario/Neto > Lista/MSRP, tolerancia a palabras partidas), `_clean_cell_number`, `_clean_wrapped_sku`, `_clean_wrapped_cell_desc`, `_infer_vendor_from_text` (incluyendo `Omnissa`, `Broadcom`, etc.) y preservación de filas `Comentarios: START ... END ...`.
    - Añadidos bloqueos anti-alucinación en `_call_gemini_json`, `parse_supplier_quote_text` (guardia sin texto/dígitos, limpieza de `'210-BNYH'` del prompt, `_verify_ai_quote_items_grounded`), `_refine_quote_items_with_ai` y reporte de error en `parse_multiple_supplier_quote_files` cuando un archivo no produce partidas.
  - `frontend/app.js`:
    - En `importSupplierFile`, protegido `appState.items` cuando `incoming.length === 0`.
  - `memoria.md`, `GEMINI.md` y `AGENTS.md`:
    - Creada memoria técnica viva (`memoria.md`, enriquecida también con detalles de Auth OAuth, límites de `main.py` y fórmulas `SCJ2926-A01`), regla raíz de Antigravity (`GEMINI.md`) y guía operativa estándar entre agentes (`AGENTS.md`).
  - `.gitignore` y limpieza de repositorio (Opción B — preparación GitHub privado + Drive para docs/respaldos):
    - Añadidos `salidas_ejemplo/`, `scratch/` y `test_pptx_pic.pptx` a `.gitignore`, y desvinculados del índice Git (sin borrarlos de disco) `.DS_Store`, `backend/.DS_Store` y 4 `.pyc` en `backend/__pycache__/`.
    - Verificado que no existen secretos (`.env`, `env.yaml`, `projects.db`) rastreados ni dentro del código fuente.
    - Creada estructura en Google Drive (`proyectos de desarrollo / MTNET PROPUESTAS`, ID `1OV635-0f74K3IxfxgdJruS6MMw-voGuo`) con subcarpetas `Documentacion_y_Respaldos`, `Plantillas`, `Ejemplos_de_Salida` y `Cotizaciones_y_Anexos_Cliente`, y enlazada en `AGENTS.md` y `memoria.md`.
- **Pruebas ejecutadas:**
  - `py_compile` sobre `backend/parsers.py` y `backend/main.py` OK; `node --check frontend/app.js` OK.
  - 10 pruebas de parser/endpoint (`/api/parse-quotes-batch` con `TestClient` y `_call_gemini_json` mockeado) + 3 pruebas de casos borde (prioridad `Precio unitario` genérico vs `Precio de lista USD`, verificación grounded válida y protección de SKU en refinamiento) — todas en verde.
- **Despliegue:**
  - Desplegado en Cloud Run servicio `mtnet-propuestas` (`ia-mtnet`, `us-central1`), revisión `mtnet-propuestas-00112-hv2` sirviendo 100% del tráfico en `https://mtnet-propuestas-725323529075.us-central1.run.app`.
  - Health check `GET /api/health` verificado en `HTTP 200`.
- **Estado de repositorio:** Historial consolidado y sincronizado en rama `main` → `origin/main` (`https://github.com/tomasorozco1970/mtnet-propuestas.git`, 623 objetos subidos en `2026-12-24`) con `.DS_Store`, `.pyc`, secretos (`.env`, `env.yaml`, `projects.db`) y temporales fuera del seguimiento de Git.

### 2026-12-24 — Auditoría técnica del código y guía (solo revisión)
- **Base:** rama main, commit 7f0eb9a; repositorio local limpio y coincidencia con origin/main al inspeccionarlo; leídos AGENTS.md y memoria.md.
- **Pruebas:** 15 módulos Python compilaron en memoria y los JavaScript de primer nivel pasaron node --check. Casos sintéticos reprodujeron los hallazgos financieros, de alcance y trazabilidad; AST de la función de grounding y mock de permisos SQLite confirmaron sus defectos. No se ejecutó suite FastAPI ni generación integral: intérprete local sin openpyxl y sin suite versionada visible. No confundir sintaxis con validación funcional.
- **Prioridad:** P0 separar exportación cliente y aprobación/hash, endurecer validación financiera y extracción por fila; P1 permisos/concurrencia/historial, cola de IA, límites de lote, CI y despliegue verificado; P2 refactor incremental. Preservar motor físico, fórmulas SCJ2926 y restricciones Dell.
- **Estado final:** solo se actualiza esta memoria; código y producción intactos, sin cambios a datos de cliente ni credenciales. Las mejoras requieren plan y pruebas previas: no se declara ninguna implementada.
