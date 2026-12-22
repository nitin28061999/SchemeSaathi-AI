#!/usr/bin/env bash
set -euo pipefail

uvicorn app.main:app --host 127.0.0.1 --port 8000 &
API_PID=$!

cleanup() {
    kill "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT

streamlit run frontend/streamlit_app.py \
    --server.address 0.0.0.0 \
    --server.port "${PORT:-10000}" \
    --server.headless true &
UI_PID=$!

wait -n "$API_PID" "$UI_PID"
