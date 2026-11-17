# MTnet Proposal Studio — Generador Agéntico de Propuestas (Excel · Word · Presentación)

Aplicación **Backend (FastAPI) + Frontend Web** diseñada para **MTnet Services**, lista para ejecución local y despliegue serverless en **Google Cloud Run**.

---

## 1. Estructura del Proyecto

- [.agents/skills/mtnet-cotizador/SKILL.md](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/.agents/skills/mtnet-cotizador/SKILL.md): *Skill* oficial con todas las fórmulas matemáticas, cobertura cambiaria DOF, márgenes Gross Profit (GP) por categoría y guía de estilo visual (`Space Grotesk`, `Inter Tight Light`, `Aptos` y paleta `#0057FE`, `#075AFF`, `#002781`, `#162239`).
- [backend/](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/backend):
  - [main.py](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/backend/main.py): API REST FastAPI (`/api/dof`, `/api/calculate`, `/api/parse-quote`, `/api/parse-annex`, `/api/generate/{excel|word|pptx|all}`) + servidor del frontend.
  - [pricing_engine.py](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/backend/pricing_engine.py): Motor de cálculo exacto de `SCJ2926-A01.xlsm` + consulta en vivo del Tipo de Cambio del Diario Oficial de la Federación (DOF / Banxico).
  - [parsers.py](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/backend/parsers.py): Importador de cotizaciones de proveedor (`.xlsx`, `.xlsm`, `.csv`, `.docx`, texto) y clasificador de anexos técnicos hacia Excel, Word y Presentación.
  - [generators.py](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/backend/generators.py): Generador de las 3 salidas oficiales respetando plantillas, tipografías y colores.
  - `templates/`: Plantillas maestras (`SCJ2926-A01_Corregido.xlsm`, `plantilla_word.docx`, `plantilla_presentacion.pptx`).
- [frontend/](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/frontend):
  - [index.html](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/frontend/index.html), [styles.css](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/frontend/styles.css), [app.js](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/frontend/app.js): Interfaz corporativa MTnet con cálculo en tiempo real y vistas previas en vivo.
- [Dockerfile](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/Dockerfile), [cloudbuild.yaml](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/cloudbuild.yaml), [deploy_gcp.sh](file:///Users/tomasorozco/Documents/MTNET%20PROPUESTAS/deploy_gcp.sh): Configuración lista para **Google Cloud Run**.

---

## 2. Ejecución Local

```bash
cd "/Users/tomasorozco/Documents/MTNET PROPUESTAS/backend"
uvicorn main:app --host 0.0.0.0 --port 8080 --reload
```
Abre en tu navegador: `http://localhost:8080`

---

## 3. Despliegue en Google Cloud Run

```bash
cd "/Users/tomasorozco/Documents/MTNET PROPUESTAS"
sh deploy_gcp.sh mtnet-proposal-studio us-central1
```
