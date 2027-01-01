# Zen Config GUI

A PyQt6 desktop application for inspecting and editing Zen Browser `about:config` preferences, `chrome/userChrome.css` customizations, and `profiles.ini` settings per profile.

## Features

- **Anodized Spec desktop workspace**: Persistent `264px` left navigation rail grouping `about:config`, `Stylesheets`, and `Workspace` alongside flat hairline setting rows, painted capsule toggles, distinct `default` / `prefs.js` / `user.js` provenance chips, a `Ctrl+F` quick filter, and one sticky bottom `Review Diff & Apply` bar (see [DESIGN.md](DESIGN.md)).
- **Profile discovery & lock detection**: Automatically finds Zen roots (`~/.zen`, Flatpak paths, or a custom directory), detects active profile locks (`Running (PID ...)` vs `Stopped`), and warns before editing running profiles.
- **Safe `about:config` editing (`user.js` + `prefs.js`)**:
  - Writes durable overrides to `user.js` (safe even while Zen is running; takes effect after restart).
  - Never modifies `prefs.js` while a profile is running. When stopped, optionally removes reset keys from `prefs.js` so resets cleanly revert to Zen defaults.
  - Detects and deduplicates repeated `user_pref(...)` lines in `user.js` while preserving unmanaged comments and entries.
  - Includes categorized controls for Stylesheets, Scrolling (including smooth scroll & `msdPhysics`), Tabs & Folders, URL Bar, Media & Icons, Layout & Borders (including `border-radius`, custom gradient colors, grey-out inactive windows, and `zen.themes.disable-all`), Compact Mode, Glance, Transparency & Performance, Animations & Misc, and Memory & Cache (with one-click preset), plus a searchable All Preferences / Custom editor.
- **Guided `userChrome.css` editing with safe rule adoption**:
  - Toolbar button color (`#RRGGBB` + optional `toolbar button` selector).
  - Settings dropdown icon picker generating properly escaped `url(file://...)` values (with Copy URL for Zen Mods and optional direct `#PanelUI-menu-button` CSS rule).
  - Tab favicon size (with cross-tab hint for `browser.tabs.remoteSVGIconDecoding = false` when >= 24px).
  - Top toolbar and window controls vertical offsets (`px`), essentials tab icon stack size, and compact tab strip vertical offset (`--zen-tabs-top-offset`).
  - Library hover download popup toggle and compact horizontal `#zen-library-panel` controls (header, close button side `order: -1` / `order: 1`, donate button, visible tabs, labels, sprite size, `--fill` / `--stroke`).
  - Extra hide toggles: Space/workspace indicator, New Tab (`+`) button, workspace switcher, sidebar media player, and sleeping tab icon.
  - Community URL Bar & Tabs card: hide container indicators, floating URL bar background blur (`px` + brightness `%`), solid URL bar background, hide tab mute/audio overlay, custom tab row height (`px`), and active Essentials highlight color (`RGBA`).
  - Automatically adopts existing unmarked rules into managed blocks without duplication while preserving unrelated custom CSS.
- **Pending Changes**: Live tab listing every staged `old -> new` edit across `about:config` and `userChrome.css` before saving.
- **Raw editors & diff confirmation**: Syntax-highlighted `user.js` and `chrome/userChrome.css` tabs, unified diff preview before every write, manual **Create Backup Now** plus automatic timestamped backups under `$XDG_DATA_HOME/zen-config-gui/backups/` (shown in the Backups dialog with an Open Folder button), atomic writes, and one-click restore.
- **Copy between profiles**: Copy managed `user.js` and/or `userChrome.css` settings to another profile with diff preview.
- **`profiles.ini` manager**: View stale `[Install*]` defaults, set default profile (with optional live `[Install*]` updates), rename display names, repoint moved folders, and register transferred profile folders.

## Screenshots

### Layout & Borders (`about:config`)
![Layout and Borders view](docs/screenshots/layout-borders.png)

### All Preferences (`about:config`)
![All Preferences searchable table](docs/screenshots/all-preferences.png)

### Library Panel (`userChrome.css`)
![userChrome.css Library Panel view](docs/screenshots/user-chrome-library.png)

### Pending Changes
![Pending Changes staged summary](docs/screenshots/pending-changes.png)

### Raw Files
![Raw Files syntax-highlighted preview](docs/screenshots/raw-files.png)

### Profiles (`profiles.ini`)
![Profiles manager view](docs/screenshots/profiles-ini.png)

## Requirements

- Python 3.11+
- PyQt6 (`python3-pyqt6` on Fedora/Nobara, or `pip install PyQt6`)

## Usage

Run directly:

```bash
./zen-config-gui.sh
```

Or specify a custom Zen root or initial profile:

```bash
./zen-config-gui.sh --zen-dir ~/.zen --profile Main
```

Install menu entry, icon, CLI symlink (and optionally a Desktop shortcut):

```bash
./install.sh --desktop
```

Uninstall:

```bash
./uninstall.sh
```

## Development Checks

```bash
pytest --cov=core --cov-report=term-missing
ruff check .
ruff format --check .
mypy core ui main.py
```
