---
version: 1
slug: "ui-main-window-py"
primary_target: "ui/main_window.py"
related_targets: ["ui/sidebar.py","ui/theme.py","ui/toggle_switch.py","ui/about_config_tab.py","ui/user_chrome_tab.py","ui/pending_changes_tab.py","ui/raw_editor_tab.py","ui/profiles_tab.py","ui/diff_dialog.py"]
---

# Surface Brief: Zen Config GUI Main Workspace

- **Scope:** Full PyQt6 UI redesign (`ui/main_window.py`, `ui/sidebar.py`, `ui/theme.py`, `ui/toggle_switch.py`, `ui/about_config_tab.py`, `ui/user_chrome_tab.py`, `ui/pending_changes_tab.py`, `ui/raw_editor_tab.py`, `ui/profiles_tab.py`, `ui/diff_dialog.py`). Zero changes to `core/`.
- **Mode:** Operate (code-led build path).
- **Audience & Job:** Linux Zen Browser users managing multiple profiles who inspect, stage, diff, back up, copy, and apply `about:config`, `chrome/userChrome.css`, and `profiles.ini` edits safely.
- **Constraints:** PyQt6 with zero extra runtime deps, no hardcoded user paths, no emojis, no nested card soup, never write `prefs.js` while a profile is running, every source file under 800 lines, keep all existing shortcuts (`Ctrl+S`, `Ctrl+R`, `Ctrl+F`) and table truncation (`120` chars).

## Direction contract

- **THESIS:** A calibrated matte-slate specification console with one persistent `264px` left rail, flat hairline setting rows, and signal amber reserved strictly for active state and staged changes. Refuses nested card boxes and crowded top toolbars.
- **OWN-WORLD:** Anodized Spec matte dark slate (`#121417` ground, `#1b1e22` rail, `#14171a` profile box, `#262b31` / `#1f242a` hairlines, `#e6e8eb` primary ink, `#f07c41` signal amber). Fixed-column hairline rows (`Info | Source chip | Control | Reset`), capsule painted toggles, hollow/tinted/solid source chips (`default` / `prefs.js` / `user.js`), and flush right-aligned tabular numeric units.
- **STORY:** Pick a profile and immediately see whether it is Stopped or Running, jump cleanly between `about:config`, `userChrome.css`, `Pending Changes`, `Raw Files`, and `Profiles (ini)`, stage edits in memory with clear source provenance, and review the unified diff before committing with an automatic backup.
- **FIRST VIEWPORT:** `264px` full-height left rail (brand mark, Active Profile box with status pill, grouped nav with active amber dot and live `Pending Changes` count, footer `Backups` / `Copy To` / `Launch` actions), right workspace header (`Layout & Borders`, subtitle, `Filter preferences... (Ctrl+F)` input), flat hairline rows, and a `64px` sticky bottom bar (`#171a1e`) holding dirty summary, `Revert`, and the sole signal-amber `Review Diff & Apply` button.
- **FORM:** Anodized Spec (`assigned`), position 4 (dealt lead) in the direction roll; `seed:b0d30f9ce77b0e19`.
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
