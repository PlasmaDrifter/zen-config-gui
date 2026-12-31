#!/usr/bin/env bash
set -euo pipefail

BIN_DIR="${HOME}/.local/bin"

if [ -n "${XDG_DATA_HOME:-}" ] && [[ "${XDG_DATA_HOME}" == /* ]]; then
    DATA_BASE="${XDG_DATA_HOME}"
else
    DATA_BASE="${HOME}/.local/share"
fi

if [ -n "${XDG_DESKTOP_DIR:-}" ] && [[ "${XDG_DESKTOP_DIR}" == /* ]]; then
    DESKTOP_DIR="${XDG_DESKTOP_DIR}"
else
    DESKTOP_DIR="${HOME}/Desktop"
fi

APPS_DIR="${DATA_BASE}/applications"
ICON_DIR="${DATA_BASE}/icons/hicolor/scalable/apps"

rm -f "${BIN_DIR}/zen-config-gui" \
      "${APPS_DIR}/zen-config-gui.desktop" \
      "${ICON_DIR}/zen-config-gui.svg" \
      "${DESKTOP_DIR}/zen-config-gui.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi

echo "Uninstalled zen-config-gui."
