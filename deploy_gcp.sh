#!/usr/bin/env bash
set -euo pipefail

SERVICE_NAME="${1:-mtnet-proposal-studio}"
REGION="${2:-us-central1}"

echo "=== Desplegando ${SERVICE_NAME} en Google Cloud Run (${REGION}) ==="
gcloud run deploy "${SERVICE_NAME}" \
  --source . \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --memory 1Gi \
  --port 8080
