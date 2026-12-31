#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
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
INSTALL_DESKTOP=false

for arg in "$@"; do
    case "${arg}" in
        --desktop)
            INSTALL_DESKTOP=true
            ;;
        --help|-h)
            echo "Usage: ./install.sh [--desktop]"
            echo "  --desktop   Also install a launcher .desktop file on your Desktop"
            exit 0
            ;;
        *)
            echo "Unknown option: ${arg}" >&2
            exit 1
            ;;
    esac
done

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is required." >&2
    exit 1
fi

if ! python3 -c "import PyQt6" >/dev/null 2>&1; then
    echo "Warning: PyQt6 was not detected for python3. Install python3-pyqt6 or PyQt6." >&2
fi

mkdir -p "${BIN_DIR}" "${APPS_DIR}" "${ICON_DIR}"
chmod 755 "${REPO_DIR}/zen-config-gui.sh"

ln -sfn "${REPO_DIR}/zen-config-gui.sh" "${BIN_DIR}/zen-config-gui"
install -m 644 "${REPO_DIR}/assets/zen-config-gui.svg" "${ICON_DIR}/zen-config-gui.svg"
install -m 644 "${REPO_DIR}/zen-config-gui.desktop" "${APPS_DIR}/zen-config-gui.desktop"

if [ "${INSTALL_DESKTOP}" = true ] && [ -d "${DESKTOP_DIR}" ]; then
    install -m 755 "${REPO_DIR}/zen-config-gui.desktop" "${DESKTOP_DIR}/zen-config-gui.desktop"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -q -t "${DATA_BASE}/icons/hicolor" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi

echo "Installed zen-config-gui:"
echo "  Launcher: ${BIN_DIR}/zen-config-gui"
echo "  Menu entry: ${APPS_DIR}/zen-config-gui.desktop"
if [ "${INSTALL_DESKTOP}" = true ]; then
    echo "  Desktop entry: ${DESKTOP_DIR}/zen-config-gui.desktop"
fi
