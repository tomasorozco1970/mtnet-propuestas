#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR/backend"

echo "========================================================"
echo "  MTnet Proposal Studio — Backend + Frontend"
echo "  URL Local: http://localhost:8080"
echo "========================================================"
python3 -m uvicorn main:app --host 0.0.0.0 --port 8080 --reload
