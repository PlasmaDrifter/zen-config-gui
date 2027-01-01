---
name: Zen Config GUI
description: Calibrated matte-slate specification console for managing Zen Browser about:config, userChrome.css, and profiles.ini per profile.
colors:
  workspace-ground: "#121417"
  sidebar-rail: "#1b1e22"
  bottom-bar: "#171a1e"
  profile-surface: "#14171a"
  control-surface: "#191d22"
  search-surface: "#181b1f"
  button-surface: "#20242a"
  active-nav: "#262b31"
  hairline-row: "#1f242a"
  hairline-section: "#23282e"
  border-panel: "#2b3036"
  border-control: "#343a42"
  border-hover: "#464e59"
  switch-off: "#31373f"
  switch-knob: "#f8fafc"
  ink-primary: "#e6e8eb"
  ink-bright: "#f3f4f6"
  ink-row-title: "#eef0f2"
  ink-nav: "#b5bcc4"
  ink-muted: "#949ca6"
  ink-section: "#9aa3ad"
  ink-dim: "#858e98"
  ink-disabled: "#525a63"
  signal-amber: "#f07c41"
  signal-amber-hover: "#f58e59"
  signal-amber-pressed: "#d86931"
  amber-soft-bg: "#2b1d16"
  amber-soft-fg: "#f7a97e"
  amber-soft-border: "#7c4123"
  prefs-blue-bg: "#1f2a36"
  prefs-blue-fg: "#9bc3e8"
  prefs-blue-border: "#31485f"
  stopped-green-bg: "#17271d"
  stopped-green-fg: "#8bd4a3"
  stopped-green-border: "#3f6a4d"
  drift-red-bg: "#311a1b"
  drift-red-fg: "#f5a3a6"
  drift-red-border: "#783437"
typography:
  page-title:
    fontFamily: "Inter, Cantarell, Noto Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 600
    lineHeight: 1.2
  brand-name:
    fontFamily: "Inter, Cantarell, Noto Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.2
  body:
    fontFamily: "Inter, Cantarell, Noto Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.35
  subtitle:
    fontFamily: "Inter, Cantarell, Noto Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.4
  section-label:
    fontFamily: "Inter, Cantarell, Noto Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.05em"
  mono-key:
    fontFamily: "JetBrains Mono, DejaVu Sans Mono, Liberation Mono, monospace"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.3
  mono-chip:
    fontFamily: "JetBrains Mono, DejaVu Sans Mono, Liberation Mono, monospace"
    fontSize: "11px"
    fontWeight: 600
    lineHeight: 1.2
rounded:
  chip: "4px"
  reset: "5px"
  control: "6px"
  box: "8px"
  pill: "10px"
  full: "9999px"
spacing:
  row-y: "14px"
  rail-pad-x: "14px"
  content-pad-x: "36px"
  action-bar-h: "64px"
  rail-w: "264px"
components:
  button-primary:
    backgroundColor: "{colors.signal-amber}"
    textColor: "{colors.workspace-ground}"
    rounded: "{rounded.control}"
    padding: "7px 16px"
  button-primary-hover:
    backgroundColor: "{colors.signal-amber-hover}"
  button-secondary:
    backgroundColor: "{colors.button-surface}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.control}"
    padding: "7px 14px"
  button-secondary-accent:
    backgroundColor: "{colors.amber-soft-bg}"
    textColor: "{colors.amber-soft-fg}"
    rounded: "{rounded.control}"
    padding: "7px 14px"
  button-reset:
    backgroundColor: "transparent"
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.reset}"
    padding: "5px 8px"
  nav-item-active:
    backgroundColor: "{colors.active-nav}"
    textColor: "{colors.ink-bright}"
    rounded: "{rounded.control}"
    height: "27px"
  chip-default:
    backgroundColor: "transparent"
    textColor: "{colors.ink-muted}"
    typography: "{typography.mono-chip}"
    rounded: "{rounded.chip}"
    padding: "3px 10px"
  chip-prefs:
    backgroundColor: "{colors.prefs-blue-bg}"
    textColor: "{colors.prefs-blue-fg}"
    typography: "{typography.mono-chip}"
    rounded: "{rounded.chip}"
    padding: "3px 10px"
  chip-user:
    backgroundColor: "{colors.signal-amber}"
    textColor: "{colors.workspace-ground}"
    typography: "{typography.mono-chip}"
    rounded: "{rounded.chip}"
    padding: "3px 10px"
  status-pill-stopped:
    backgroundColor: "{colors.stopped-green-bg}"
    textColor: "{colors.stopped-green-fg}"
    rounded: "{rounded.pill}"
    padding: "2px 8px"
  status-pill-running:
    backgroundColor: "{colors.amber-soft-bg}"
    textColor: "{colors.amber-soft-fg}"
    rounded: "{rounded.pill}"
    padding: "2px 8px"
  input-control:
    backgroundColor: "{colors.control-surface}"
    textColor: "{colors.ink-row-title}"
    rounded: "{rounded.control}"
    padding: "6px 10px"
---

# Design System: Zen Config GUI

## Overview
**Creative North Star: "Anodized Spec"**

Zen Config GUI behaves like a calibrated dark-anodized desktop instrument rather than a stack of web cards or nested tab dialogs. A persistent charcoal navigation rail anchors profile state and view switching on the left, while the main matte-slate workspace renders every preference and CSS rule as a single-column hairline row aligned to shared vertical columns.

Visual energy stays deliberately restrained so signal amber always carries operational meaning: active navigation dots, live pending change counts, `user.js`-enforced entries, enabled capsule switches, and the sole `Review Diff & Apply` commit button in the sticky bottom bar. Nested bordered cards, decorative blurs, gradients, and emoji glyphs are intentionally absent.

**Key Characteristics:**
- Persistent `264px` matte charcoal rail grouping `about:config`, `Stylesheets`, and `Workspace` with zero vertical scroll needed at `1440x900`.
- Single-column hairline setting rows (`Info | Source chip | Control | Reset`) instead of nested card boxes.
- Distinct hollow (`default`), tinted blue (`prefs.js`), and solid amber (`user.js`) source chips readable without relying on color alone.
- Flush right-aligned tabular monospace units (`px`, `ms`, `%`, `KB`, `vh`) with custom vector chevrons and checkmarks.
- One sticky `64px` bottom action bar owning the sole solid amber commit button (`Review Diff & Apply`).

## Colors
Neutral dark slate surfaces carry the workspace so a single signal-amber accent directs attention only to active state, overrides, and staged changes.

### Primary
- **Signal Amber** (`#f07c41`): Active navigation indicator dot, live pending count badge, solid `user.js` chip, enabled toggle track, checkbox fill, and the sole primary `Review Diff & Apply` button.
- **Signal Amber Hover / Pressed** (`#f58e59` / `#d86931`): Interactive states for the primary button and hovered checked toggle switch.

### Secondary
- **Prefs Steel Blue** (`#1f2a36` fill / `#31485f` border / `#9bc3e8` text): Identifies runtime `prefs.js` source chips, info banners, and syntax keywords.
- **Stopped Moss Green** (`#17271d` fill / `#3f6a4d` border / `#8bd4a3` text): Indicates a safe stopped profile, added diff lines, and quoted string literals.
- **Drift Crimson** (`#311a1b` fill / `#783437` border / `#f5a3a6` text): Flags `drift (user.js != prefs.js)`, pending resets, missing profile folders, and removed diff lines.

### Neutral
- **Workspace Ground** (`#121417`): Main canvas behind setting rows, headers, and data tables.
- **Sidebar Rail** (`#1b1e22`): Full-height left navigation surface separated by a crisp `#2b3036` right hairline.
- **Bottom Action Bar** (`#171a1e`): Sticky `64px` footer hosting dirty summary, `Revert`, and `Review Diff & Apply`.
- **Profile Box Surface** (`#14171a`): Single recessed container inside the left rail holding profile selection, root selector, and live status pill.
- **Control Surface** (`#191d22`): Inputs, spinboxes, combo boxes, list widgets, and raw monospace editors.
- **Hairline Dividers** (`#1f242a` rows, `#23282e` section headers, `#262b31` workspace header, `#2b3036` structural edges): Replace boxed containers throughout the workspace.
- **Primary / Secondary / Disabled Ink** (`#e6e8eb`, `#f3f4f6`, `#949ca6`, `#858e98`, `#525a63`): Sized for >= 4.5:1 contrast on `#121417` and `#1b1e22` for all readable labels.

### Named Rules
**The One Commit Button Rule.** Reserve solid Signal Amber button fill strictly for `Review Diff & Apply` in the sticky bottom bar; secondary primary actions inside individual tabs (such as `Set as Default` on `Profiles (ini)`) use the outlined `SecondaryAccentButton` treatment so two solid amber buttons never compete on screen.

**The Provenance Shape Rule.** Encode preference origin using three visually distinct treatments (hollow outline for `default`, tinted steel blue for `prefs.js`, solid amber fill for `user.js`) plus explicit text so state never depends on hue alone.

## Typography
Clean system UI sans handles hierarchy and readable descriptions, paired with monospace strictly for code, preference keys, CSS selectors, numeric controls, source chips, and diff views.

### Hierarchy
- **Page Title** (`600`, `24px`, `1.2`): Workspace view heading inside the `WorkspaceHeader` without eyebrows or kickers above it.
- **Brand Name** (`600`, `15px`, `1.2`): Left-rail application title beside the `24x24` vector mark.
- **Row Title** (`500`, `14px`, `1.35`): Setting label in guided rows with redundant unit suffixes stripped when shown inside the spinbox.
- **Subtitle & Body** (`400`, `13px`, `1.4`): One-line workspace descriptions and control labels.
- **Section Label** (`600`, `11px`, `0.05em` tracking, uppercase): Flat hairline group headers inside the left rail and setting lists.
- **Mono Key & Value** (`400`, `12px`, `1.3`): Preference keys, CSS hints, raw editors, table values, and right-aligned spinbox units.
- **Mono Chip** (`600` for overrides, `11px`, `1.2`): Uniform centered provenance chips (`min-width: 68px`).

## Layout
- **Shell:** Horizontal split with a fixed `264px` full-height left rail and a flexible right column (`min 1100x680`, default `1360x860`).
- **Workspace Header:** `36px` horizontal inset, `22px` top padding, `16px` bottom padding with a single `1px solid #262b31` rule separating the title/subtitle and right-aligned `290px` quick-search input (`Ctrl+F`).
- **Guided Rows:** Single vertical column with fixed control columns: flexible info column, `154px` centered source chip column, `174px` control column, and `68px` `Reset` column, spaced with `14px` vertical padding and `16px` column gap.
- **Rail Density:** `27px` nav row height, `8px` inter-group gap, and compact Active Profile box so all 16 destinations fit inside `900px` height with zero scrollbar.
- **Bottom Action Bar:** Fixed `64px` height, `36px` horizontal inset, `8x8` status dot + dirty summary on the left, `Revert` + `Review Diff & Apply` on the right.

## Elevation & Depth
Flat tonal layering with zero drop shadows and zero decorative blur or glow. Separation comes strictly from slight value shifts (`#121417` ground, `#1b1e22` rail, `#171a1e` bar, `#14171a` profile box) and `1px` crisp hairlines.

**The Hairline Over Boxes Rule.** Never nest bordered cards inside scrollable workspace views; stack rows flat with bottom `#1f242a` hairlines so alignment columns carry the structure.

## Shapes
- Small rectangular radii (`4px` chips, `5px` Reset button, `6px` buttons/inputs/nav active highlight, `8px` profile box and banners).
- Full capsule rounding for painted `36x20` toggle switches and status pills (`Stopped` / `Running`).
- Minimal 2D vector SVGs (`assets/check-dark.svg`, `assets/chevron-down.svg`, `assets/chevron-up.svg`, `assets/zen-config-gui.svg`) instead of Unicode glyphs or emojis.

## Components
- **Primary Button (`button-primary`):** Solid `#f07c41` fill, `#121417` semibold text, `6px` radius, `7px 16px` padding. Hover brightens to `#f58e59`; disabled drops to `#20242a` fill with `#525a63` ink.
- **Secondary & Secondary Accent Buttons:** `#20242a` fill with `#343a42` border for neutral actions; `#2b1d16` fill with `#7c4123` border and `#f7a97e` text for `Set as Default`.
- **Reset Button:** Transparent `5px`-radius button (`#949ca6` ink, `#2b3036` border). Disabled drops sharply to `#525a63` ink and `#1c2026` border so resettable rows scan immediately.
- **Capsule Toggle Switch (`ToggleSwitch`):** Custom-painted `36x20` capsule (`#31373f` off / `#f07c41` on, `#f8fafc` `14px` knob) with right-aligned `On` / `Off` label and crisp focus ring.
- **Navigation Rail (`SidebarRail`):** `264px` rail hosting `Zen Config GUI` brand row, recessed Active Profile box (status pill, profile combo, abbreviated root combo, browse, `Refresh`, `Open Folder`), 3 grouped nav lists with painted `6x6` amber active dot or tabular amber count badge for `Pending Changes`, and 3-column footer (`Backups`, `Copy To`, `Launch`).
- **Source Chips:** Fixed `min-width: 68px` centered monospace labels (`ChipDefault`, `ChipPrefs`, `ChipUser`, `ChipUserPrefs`, `ChipPending`, `ChipDrift`).
- **Inputs & Spinboxes:** `#191d22` ground, `#343a42` border, `#667382` focus border (keeping amber reserved for active state), custom vector chevrons on combo down-arrows and spinbox steppers, right-aligned monospace numbers with unit suffixes.
- **Data Tables (`All Preferences`, `Pending Changes`, `Profiles`):** Borderless grid (`setShowGrid(False)`), hidden vertical headers, alternating `#121417`/`#16191d` rows, `#1f242a` bottom hairlines, uppercase `11px` headers, `120`-character truncation for giant JSON strings.

## Do's and Don'ts
### Do:
- **Do** keep every setting row flat on `#121417` separated only by `1px solid #1f242a` bottom hairlines.
- **Do** keep all 16 sidebar destinations visible at `1440x900` without triggering a rail scrollbar.
- **Do** render preference keys, CSS selectors, spinbox numbers, and table values in monospace with unit suffixes right-aligned.
- **Do** show explicit vector SVGs (`check-dark.svg`, `chevron-down.svg`, `chevron-up.svg`) inside styled Qt checkboxes, dropdowns, and spinboxes.
- **Do** clear initial widget focus on startup so the profile dropdown does not display a stray focus border at launch.

### Don't:
- **Don't** place nested bordered cards inside scrollable setting pages or tabs.
- **Don't** add eyebrow or kicker labels above `24px` workspace page titles.
- **Don't** place a second solid `#f07c41` primary button on any screen that already displays the sticky `Review Diff & Apply` bar.
- **Don't** use Unicode symbols or emojis in place of painted dots or SVG icons.
- **Don't** revert to `ResizeToContents` on the `All Preferences` table or remove `120`-character display truncation.
