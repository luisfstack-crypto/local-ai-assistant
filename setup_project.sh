#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Instala Python y venv: sudo apt install python3 python3-venv" >&2
    exit 1
fi

if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    echo "Se requiere Python 3.10 o posterior." >&2
    exit 1
fi

if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt

if [[ ! -e .env ]]; then
    cp .env.example .env
fi

echo "Instalación completa. Activa el entorno con: source .venv/bin/activate"
echo "Consulta README.es.md para configurar Ollama, indexar y ejecutar."
