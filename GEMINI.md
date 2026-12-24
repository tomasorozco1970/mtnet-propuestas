---
description: Regla obligatoria de proyecto — consultar y actualizar memoria.md antes y después de cualquier tarea o despliegue.
---

# Regla Obligatoria de Memoria del Proyecto (`memoria.md`)

1. **Lectura obligatoria al inicio de cualquier tarea:**
   Antes de diagnosticar, planificar, editar archivos o ejecutar un despliegue en este proyecto, **DEBE leerse** [memoria.md](./memoria.md) usando `read_file` para revisar la arquitectura vigente, los procesos estándar y los errores previos que no deben repetirse.

2. **Actualización obligatoria al finalizar cualquier tarea:**
   Al terminar cualquier cambio, corrección de bug, verificación o despliegue en este repositorio, **DEBE actualizarse** [memoria.md](./memoria.md) en su sección **Bitácora de Cambios y Sesiones** (y en **Errores Cometidos y Lecciones** si apareció un problema o trampa nueva), documentando fecha, archivos tocados, pruebas ejecutadas y estado del despliegue.

3. **Reglas críticas resumidas (detalle completo en `memoria.md`):**
   - No enviar texto vacío ni sin dígitos a Gemini; mantener verificación anti-alucinación en `backend/parsers.py` y soporte profundo `.docx` (`<w:txbxContent>`, imágenes, tablas partidas).
   - No modificar la matemática ni el layout determinista del módulo **Data Center Física** (`/dc-physical`, `backend/dc_physical_engine.py`).
   - Mantener el módulo **Dell Architect** (`/dell-architect`) libre de precios visibles y con bloqueo Anti-EOL / exclusión de VxRail.
   - Para desplegar en Cloud Run, preservar la configuración del servicio `mtnet-propuestas` (`ia-mtnet`, `us-central1`, `--memory 1Gi`, `--port 8080`, `--timeout 300`, `--allow-unauthenticated`) y verificar `GET /api/health` (`HTTP 200`).
