# Product

<!-- impeccable:product-schema 1 -->

## Platform

Linux desktop (PyQt6)

## Stack

Python 3.11+ with PyQt6 (zero extra runtime dependencies).

## Users

Primary user is a Linux Zen Browser power user managing multiple Zen profiles (`JMC`, `Qbittorrent`, `zen-YT`, `reddit`, etc.). Secondary audience is public GitHub Zen Browser users who want a safer GUI alternative to editing `about:config`, `user.js`, `prefs.js`, `chrome/userChrome.css`, and `profiles.ini` by hand.

## Product Purpose

Let users inspect, stage, review, back up, copy, and safely apply Zen Browser `about:config` preferences, `chrome/userChrome.css` customizations, and `profiles.ini` entries per profile — without risking overwritten `prefs.js` edits while Zen is running or duplicating existing CSS/JS rules. Success means editing across profiles is fast, readable, reversible, and trustworthy.

## Positioning

Unlike hand-editing `user.js` or `userChrome.css` or flipping raw `about:config` flags blindly, `zen-config-gui` is lock-aware (detects live Zen processes including renamed tarball binaries), adopts existing unmarked CSS and `user.js` entries into managed blocks without duplication, stages every edit in memory with a **Pending Changes** summary and unified diff preview before writing, and stores private `0o700`/`0o600` timestamped backups automatically with manual snapshot creation and restore.

## Operating Context

- Desktop Linux (KDE Wayland / Nobara and general Linux desktops), launched from a `.desktop` shortcut or terminal (`zen-config-gui`).
- Used alongside Zen Browser (often with multiple profiles running simultaneously).
- Existing companion repositories handle full profile backups (`zen-backup`) and browser updates (`Zen.updater.gui`); this app manages config files only (`user.js`, `prefs.js`, `chrome/userChrome.css`, `profiles.ini`).

## Capabilities and Constraints

- Confirmed functionality:
  - Auto-discover `~/.zen`, Flatpak, and custom Zen root directories; detect running vs stopped profiles.
  - Guided `about:config` editing across 11 categories (Stylesheets, Scrolling, Tabs & Folders, URL Bar, Media & Icons, Layout & Borders, Compact Mode, Glance, Transparency & Performance, Animations & Misc, Memory & Cache with preset) plus a searchable **All Preferences / Custom** table (truncates long JSON values to prevent UI freezes).
  - Guided `userChrome.css` editing (toolbar color, custom `url(file://...)` dropdown icon helper, favicon size, offsets, essentials stack, compact horizontal Library panel, extra hide toggles, and community URL Bar & Tabs card) with clean rule adoption.
  - **Pending Changes** summary tab (`old -> new` staged edits with live count badge).
  - Syntax-highlighted **Raw Files** editor (`user.js` and `chrome/userChrome.css`) with explicit override mode.
  - **Profiles (`profiles.ini`)** manager (set default, rename, repoint moved folder, register transferred folder, stale `[Install*]` warnings).
  - Manual **Create Backup Now**, automatic backups, restore dialog with backup folder location, and copy settings between profiles.
- Hard constraints:
  - Keep PyQt6 on Linux with zero extra runtime dependencies.
  - Never write to `prefs.js` while the selected profile is running.
  - Never hardcode user paths (`/home/<user>`, etc.); resolve dynamically via `Path.home()` and XDG env vars.
  - Never use emojis anywhere in UI, code, docs, or commits.
  - Keep source modules focused and under 800 lines.
  - Never generate fake AI mockup illustrations or misleading schematic browser drawings presented as real browser previews.

## Brand Commitments

- Name: **Zen Config GUI** (repo: `PlasmaDrifter/zen-config-gui`, current release `v0.1.1`).
- Minimal 2D vector icon (`assets/zen-config-gui.svg`).
- Public GitHub README includes 5 real PyQt6 screenshots under `docs/screenshots/`.

## Evidence on Hand

- Existing working codebase under `core/`, `ui/`, `tests/` (39 passing tests, 88% core coverage).
- Five committed real PyQt6 screenshots in `docs/screenshots/` (`tab-about-config-guided.png`, `tab-about-config-all.png`, `tab-user-chrome.png`, `tab-raw-files.png`, `tab-profiles.png`).

## Product Principles

1. **Stage first, write explicitly**: Nothing modifies disk or Zen until the user reviews pending changes and approves the diff.
2. **Respect live profiles**: Make running vs stopped status unmistakable and never silently risk `prefs.js` data loss.
3. **Preserve existing work**: Adopt existing CSS and `user.js` entries cleanly without duplicating or erasing unrelated user customizations.
4. **Honesty over theatrics**: Never pretend a schematic Qt widget is a live Gecko rendering of Zen Browser.
5. **Fast and readable at real scale**: Handle 500+ prefs and 9 KB+ JSON strings instantaneously with comfortable, scan-friendly layout.

## Accessibility & Inclusion

- Readable dark-mode contrast and comfortable font sizing (current UI was bumped to `14px` after feedback).
- Keyboard shortcuts (`Ctrl+S` review & apply, `Ctrl+R` reload, `Ctrl+F` search prefs) and clear plain-text labels without relying solely on color.
