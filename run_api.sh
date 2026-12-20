#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
port="$(.venv/bin/python -c 'from app.config import API_PORT; print(API_PORT)')"
exec .venv/bin/python -m uvicorn app.api:app --host 127.0.0.1 --port "$port" --no-access-log
