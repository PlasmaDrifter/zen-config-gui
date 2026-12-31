#!/usr/bin/env python3
"""Entrypoint for Zen Config GUI."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from ui.main_window import APP_NAME, MainWindow
from ui.theme import build_stylesheet

APP_DIR = Path(__file__).resolve().parent


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument(
        "--zen-dir",
        type=Path,
        default=None,
        help="Path to Zen Browser root directory containing profiles.ini",
    )
    parser.add_argument(
        "--profile",
        type=str,
        default=None,
        help="Profile display name to preselect on launch",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName("zen-config-gui")
    app.setStyleSheet(build_stylesheet())

    icon_path = APP_DIR / "assets" / "zen-config-gui.svg"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow(
        initial_zen_dir=args.zen_dir,
        initial_profile_name=args.profile,
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
