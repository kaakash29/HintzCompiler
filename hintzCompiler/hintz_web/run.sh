#!/usr/bin/env bash
set -euo pipefail

WEB_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${WEB_DIR}/../.." && pwd)"

cd "${WEB_DIR}"
export FLASK_APP=app.py
export FLASK_DEBUG="${FLASK_DEBUG:-1}"

if [[ -n "${FLASK_BIN:-}" ]]; then
  flask_bin="${FLASK_BIN}"
elif [[ -x "${REPO_ROOT}/.venv/bin/flask" ]]; then
  flask_bin="${REPO_ROOT}/.venv/bin/flask"
else
  flask_bin="flask"
fi

exec "${flask_bin}" run --host="${HOST:-127.0.0.1}" --port="${PORT:-5000}"
