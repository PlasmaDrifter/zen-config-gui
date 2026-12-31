#!/usr/bin/env bash
set -euo pipefail

SOURCE_PATH="$(readlink -f -- "${BASH_SOURCE[0]}")"
APP_DIR="$(cd -- "$(dirname -- "${SOURCE_PATH}")" && pwd)"
exec python3 "${APP_DIR}/main.py" "$@"
