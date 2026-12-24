# AGENTS.md — Guía Operativa de Ingeniería (MTnet Engineering Suite)

Este archivo define las reglas de arquitectura, seguridad, pruebas y despliegue para cualquier agente de desarrollo que trabaje en `/Users/tomasorozco/Documents/MTNET PROPUESTAS`.

## 1. Protocolo Obligatorio de Memoria, Drive y Skills

1. **Memoria del proyecto ([memoria.md](./memoria.md)):**
   - **Antes** de diagnosticar, editar código o desplegar, leer `memoria.md` completo para revisar arquitectura, historial de fallas y lecciones previas.
   - **Después** de completar cualquier cambio, prueba o despliegue, actualizar la sección **Bitácora de Cambios y Sesiones** (y **Errores Cometidos** si apareció una falla o trampa nueva).
2. **Almacén de documentos y archivos de prueba en Google Drive:**
   - Carpeta raíz del proyecto en Drive: `proyectos de desarrollo / MTNET PROPUESTAS` (`https://drive.google.com/drive/folders/1OV635-0f74K3IxfxgdJruS6MMw-voGuo`)
   - Subcarpeta de cotizaciones/anexos de cliente: `Cotizaciones_y_Anexos_Cliente` (`https://drive.google.com/drive/folders/19N5P4D6Z2AVFfrSHymiL4_asC8GIgfZY`)
   - **Regla estricta:** Google Drive almacena únicamente documentación, plantillas, ejemplos de salida y archivos de cliente; el código fuente y la memoria viva se versionan en Git/GitHub (nunca subir `.env`, `env.yaml`, `projects.db` ni `.git` a Drive).
3. **Skills locales del repositorio (cargar cuando aplique la tarea):**
   - `.agents/skills/mtnet-cotizador/SKILL.md`: Fórmulas financieras `SCJ2926-A01`, cobertura cambiaria DOF USD↔MXN, márgenes GP, tipografías (`Space Grotesk`, `Inter Tight Light`, `Aptos`) y paleta MTnet.
   - `.agents/skills/mtnet-cctv-expert/SKILL.md`: Reglas IEC/EN 62676-4 (DORI), LPR/ANPR, RAID, PoE+ y conectividad de campo para `/cctv`.

---

## 2. Reglas por Módulo y Límites Estrictos

- **Cotizador TI (`/datacenter` — `frontend/index.html`, `frontend/app.js`, `backend/pricing_engine.py`, `backend/parsers.py`, `backend/generators.py`, `backend/validator.py`):**
  - **No alterar fórmulas financieras `SCJ2926-A01`** sin solicitud expresa:
    - Cobertura USD→MXN: `DOF * 1.01115 ** meses`
    - Cobertura MXN→USD: `DOF * 0.991 ** meses`
    - Venta por GP sobre precio de venta: `(1 - desc) * costo / (1 - GP - gp_var)`
  - **Parser de cotizaciones (`backend/parsers.py`):**
    - Nunca enviar texto vacío o sin dígitos a `_call_gemini_json`.
    - Mantener extracción profunda `.docx` (`_extract_docx_quote_content`, `<w:txbxContent>` sin duplicar `<mc:Fallback>`, tablas anidadas y respaldo `word/media/*`), respaldo visual `.pdf` (`pypdfium2`), prioridad de **Precio Unitario/Neto** sobre **Precio de Lista/MSRP**, y verificación anti-alucinación `_verify_ai_quote_items_grounded`.
    - Nunca poner SKUs reales de hardware como ejemplos dentro de prompts de extracción.
  - **UI (`frontend/app.js`):** No vaciar `appState.items` al "Reemplazar" si el parser devuelve `0` partidas.
- **Cableado Estructurado SCS (`/cabling` — `frontend/cabling.*`, `backend/scs_engine.py`, `backend/engineering_agents.py`):**
  - Respetar ruteo ortogonal TIA-568/569/607, enlace Backbone MDF↔IDF/TE y separación de análisis vs BOM sin inventar precios.
- **Videovigilancia CCTV (`/cctv` — `frontend/cctv.*`, `backend/cctv_engine.py`):**
  - Mantener cálculos ópticos DORI, presupuesto PoE+ y almacenamiento RAID consistentes con `mtnet-cctv-expert`.
- **Data Center Física (`/dc-physical` — `frontend/dc-physical/`, `backend/dc_physical_engine.py`):**
  - **Prohibido modificar** su matemática determinista, layout 2D/3D o motor de cálculo físico. Solo lectura/RAG en `vector_store.py` (`domain="dc_physical"`).
- **Dell Enterprise Architect (`/dell-architect` — `frontend/dell_architect.*`, `backend/dell_architect_engine.py`):**
  - **Prohibido mostrar precios o costos** en este módulo (toda cotización financiera va en `/datacenter?from_dell=1`).
  - Mantener bloqueo **Anti-EOL** y exclusión explícita de **VxRail**.

---

## 3. Seguridad, Datos y Convenciones de Código

- **Autenticación y RBAC (`backend/auth.py`, `backend/main.py`):**
  - Mantener `enforce_auth_and_headers` en `/api/*` (salvo `/api/health` y `/api/auth/*`), dominio `@mtnet.com.mx` y allowlist explícita fail-closed en Cloud Run.
- **Secretos e Ignorados:**
  - Nunca subir, copiar al contenedor ni exponer en frontend `.env`, `env.yaml`, `projects.db`, llaves API o secretos OAuth (`.gitignore` y `.dockerignore` los excluyen).
- **Seguridad en Backend/Frontend:**
  - Nunca usar `eval()` (solo `_safe_eval_arithmetic` en `parsers.py`).
  - Preservar validación ZIP contra ZIP-bombs (`_validate_office_zip_safety`), límites `MAX_UPLOAD_BYTES` (25 MB) y `MAX_RAW_TEXT_CHARS` (250,000), cierre seguro de SQLite (`_open_db()`) y `escapeHtml` al renderizar texto externo en UI.
  - No existe LibreOffice/`soffice` en el contenedor Docker (`python:3.12-slim`); cualquier procesamiento documental debe funcionar con librerías de `requirements.txt`.
- **Higiene Git:** El repositorio puede contener cambios locales previos en curso; revisar `git status` antes de editar o limpiar archivos para no revertir trabajo previo.

---

## 4. Verificación y Despliegue (Cloud Run)

1. **Verificación previa obligatoria:**
   - Python: `python3 -m py_compile` sobre los archivos modificados en `backend/`.
   - Frontend JS: `node --check` sobre los archivos modificados en `frontend/` (cuando `node` esté disponible).
   - Pruebas con `fastapi.testclient.TestClient(app)` mockeando `_call_gemini_json` para probar parsers sin consumir cuota ni requerir red en sandbox.
2. **Despliegue estándar a producción:**
   - Inspeccionar primero el servicio vivo para no perder variables ni límites:
     `gcloud run services describe mtnet-propuestas --region us-central1 --project ia-mtnet`
   - Desplegar preservando configuración oficial:
     `gcloud run deploy mtnet-propuestas --source . --project ia-mtnet --region us-central1 --platform managed --allow-unauthenticated --memory 1Gi --port 8080 --timeout 300`
   - No usar `deploy_local_folder` del MCP de `cloudrun` si no preserva `--memory 1Gi`, `--allow-unauthenticated` y `--timeout 300`.
3. **Verificación post-despliegue:**
   - Confirmar que la nueva revisión sirve el 100% del tráfico y que `GET https://mtnet-propuestas-725323529075.us-central1.run.app/api/health` responde `HTTP 200` (`status: "ok"`, `storage.backend: "gcs"`, plantillas en `true`).
