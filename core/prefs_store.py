"""Parser and managed-block writer for Mozilla user.js and prefs.js files."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Set
from pathlib import Path

from core.models import PrefEntry, PrefFileData, PrefType, PrefValue

USER_JS_START = "// >>> zen-config-gui:start >>>"
USER_JS_END = "// <<< zen-config-gui:end <<<"
_USER_PREF_CALL_RE = re.compile(r"\buser_pref\s*\(")
_INT_RE = re.compile(r"^-?\d+$")
# Gecko pref names allow ASCII identifier chars plus punctuation like '@', '{', '}', ':', '+'.
_PREF_KEY_RE = re.compile(r"[^\s\"'\\\x00-\x1f\x7f]+")


def _skip_ws_and_comments(text: str, pos: int) -> int:
    length = len(text)
    while pos < length:
        ch = text[pos]
        if ch.isspace():
            pos += 1
            continue
        if text.startswith("//", pos):
            nl = text.find("\n", pos + 2)
            pos = length if nl == -1 else nl + 1
            continue
        if text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            pos = length if end == -1 else end + 2
            continue
        break
    return pos


def _read_js_string(text: str, pos: int) -> tuple[str, int] | None:
    if pos >= len(text) or text[pos] not in ('"', "'"):
        return None
    quote = text[pos]
    pos += 1
    out: list[str] = []
    length = len(text)
    while pos < length:
        ch = text[pos]
        if ch == "\\":
            if pos + 1 >= length:
                return None
            nxt = text[pos + 1]
            if nxt == "u" and pos + 5 < length:
                hex_part = text[pos + 2 : pos + 6]
                try:
                    out.append(chr(int(hex_part, 16)))
                    pos += 6
                    continue
                except ValueError:
                    return None
            escape_map = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"', "'": "'"}
            out.append(escape_map.get(nxt, nxt))
            pos += 2
            continue
        if ch == quote:
            return "".join(out), pos + 1
        out.append(ch)
        pos += 1
    return None


def _parse_pref_literal(text: str, pos: int) -> tuple[PrefValue, PrefType, str, int] | None:
    start = pos
    if pos < len(text) and text[pos] in ('"', "'"):
        parsed = _read_js_string(text, pos)
        if parsed is None:
            return None
        value_str, end = parsed
        return value_str, "str", text[start:end], end

    length = len(text)
    end = pos
    while end < length and (text[end].isalnum() or text[end] in "-_"):
        end += 1
    token = text[pos:end]
    if token == "true":
        return True, "bool", token, end
    if token == "false":
        return False, "bool", token, end
    if _INT_RE.fullmatch(token):
        return int(token), "int", token, end
    return None


def _find_managed_range(text: str) -> tuple[int, int] | None:
    """Locate standalone managed-block marker comments outside strings and block comments."""
    start_pos: int | None = None
    pos = 0
    length = len(text)
    while pos < length:
        if text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            pos = length if end == -1 else end + 2
            continue
        if text[pos] in ('"', "'"):
            skipped = _read_js_string(text, pos)
            pos = skipped[1] if skipped is not None else pos + 1
            continue
        if text.startswith("//", pos):
            line_start = text.rfind("\n", 0, pos) + 1
            nl = text.find("\n", pos + 2)
            line_end = length if nl == -1 else nl
            line_text = text[pos:line_end].rstrip("\r")
            is_standalone = text[line_start:pos].strip() == ""
            if is_standalone and line_text == USER_JS_START and start_pos is None:
                start_pos = line_start
            elif is_standalone and line_text == USER_JS_END and start_pos is not None:
                end_pos = length if nl == -1 else nl + 1
                return start_pos, end_pos
            pos = length if nl == -1 else nl + 1
            continue
        pos += 1
    return None


def _parse_pref_call(text: str, start: int, managed: bool) -> tuple[PrefEntry, int] | None:
    match = _USER_PREF_CALL_RE.match(text, start)
    if not match:
        return None
    pos = _skip_ws_and_comments(text, match.end())
    key_parsed = _read_js_string(text, pos)
    if key_parsed is None:
        return None
    key, pos = key_parsed
    pos = _skip_ws_and_comments(text, pos)
    if pos >= len(text) or text[pos] != ",":
        return None
    pos = _skip_ws_and_comments(text, pos + 1)
    value_parsed = _parse_pref_literal(text, pos)
    if value_parsed is None:
        return None
    value, pref_type, raw_value, pos = value_parsed
    pos = _skip_ws_and_comments(text, pos)
    if pos >= len(text) or text[pos] != ")":
        return None
    pos = _skip_ws_and_comments(text, pos + 1)
    if pos >= len(text) or text[pos] != ";":
        return None
    end = pos + 1
    entry = PrefEntry(
        key=key,
        value=value,
        pref_type=pref_type,
        raw_value=raw_value,
        span=(start, end),
        managed=managed,
    )
    return entry, end


def parse_pref_text(text: str, path: Path, *, existed: bool = True) -> PrefFileData:
    """Parse Mozilla user_pref(...) statements while skipping comments and strings."""
    managed_range = _find_managed_range(text)
    entries: list[PrefEntry] = []
    seen_counts: dict[str, int] = {}
    pos = 0
    length = len(text)

    while pos < length:
        if text.startswith("//", pos):
            nl = text.find("\n", pos + 2)
            pos = length if nl == -1 else nl + 1
            continue
        if text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            pos = length if end == -1 else end + 2
            continue
        if text[pos] in ('"', "'"):
            skipped = _read_js_string(text, pos)
            pos = skipped[1] if skipped is not None else pos + 1
            continue
        if text.startswith("user_pref", pos):
            in_managed = managed_range is not None and managed_range[0] <= pos < managed_range[1]
            parsed = _parse_pref_call(text, pos, in_managed)
            if parsed is not None:
                entry, end = parsed
                entries.append(entry)
                seen_counts[entry.key] = seen_counts.get(entry.key, 0) + 1
                pos = end
                continue
        pos += 1

    duplicates = tuple(sorted(key for key, count in seen_counts.items() if count > 1))
    return PrefFileData(
        path=path,
        existed=existed,
        raw_text=text,
        entries=tuple(entries),
        duplicates=duplicates,
        has_managed_block=managed_range is not None,
    )


def load_pref_file(path: Path) -> PrefFileData:
    """Load and parse user.js or prefs.js from disk."""
    if not path.is_file():
        return parse_pref_text("", path, existed=False)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_pref_text(text, path, existed=True)


def validate_pref_key(key: str) -> str:
    """Validate an about:config preference key name."""
    cleaned = key.strip()
    if not cleaned or not _PREF_KEY_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid preference key: {key!r}")
    return cleaned


def is_valid_pref_key(key: str) -> bool:
    """Return True if key is safe to store in a Mozilla user_pref statement."""
    return bool(key and key == key.strip() and _PREF_KEY_RE.fullmatch(key))


def format_pref_value(value: PrefValue) -> str:
    """Serialize a Python bool, int, or str as a valid ASCII-safe Mozilla pref literal."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if not isinstance(value, str):
        raise TypeError(f"Unsupported preference value type: {type(value).__name__}")
    return json.dumps(value, ensure_ascii=True)


def parse_pref_input(raw_text: str, pref_type: PrefType) -> PrefValue:
    """Parse and validate user-entered preference text for the declared type."""
    if pref_type == "bool":
        lowered = raw_text.strip().lower()
        if lowered in ("true", "1", "yes", "on"):
            return True
        if lowered in ("false", "0", "no", "off"):
            return False
        raise ValueError(f"Expected boolean value, got: {raw_text!r}")
    if pref_type == "int":
        cleaned = raw_text.strip()
        if not _INT_RE.fullmatch(cleaned):
            raise ValueError(f"Expected integer value, got: {raw_text!r}")
        return int(cleaned)
    return raw_text


def _strip_spans(text: str, spans: list[tuple[int, int]]) -> str:
    """Remove merged non-overlapping spans, tidying pure-statement line breaks."""
    if not spans:
        return text
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))

    chunks: list[str] = []
    cursor = 0
    for start, end in merged:
        line_start = text.rfind("\n", cursor, start) + 1
        prefix_segment = text[line_start:start]
        trim_start = line_start if prefix_segment.strip() == "" else start

        trim_end = end
        probe = trim_end
        while probe < len(text) and text[probe] in (" ", "\t"):
            probe += 1
        if probe < len(text) and text[probe : probe + 2] == "\r\n" and prefix_segment.strip() == "":
            trim_end = probe + 2
        elif probe < len(text) and text[probe] == "\n" and prefix_segment.strip() == "":
            trim_end = probe + 1

        chunks.append(text[cursor:trim_start])
        cursor = trim_end
    chunks.append(text[cursor:])
    return "".join(chunks)


def _render_managed_block(values: Mapping[str, PrefValue]) -> str:
    if not values:
        return ""
    lines = [USER_JS_START]
    for key in sorted(values):
        safe_key = json.dumps(validate_pref_key(key), ensure_ascii=True)
        lines.append(f"user_pref({safe_key}, {format_pref_value(values[key])});")
    lines.append(USER_JS_END)
    return "\n".join(lines) + "\n"


def update_user_js(
    file_data: PrefFileData,
    updates: Mapping[str, PrefValue],
    removals: Set[str] = frozenset(),
    *,
    deduplicate: bool = True,
) -> str:
    """Return updated user.js text applying managed updates, removals, and optional dedup."""
    validated_updates = {validate_pref_key(k): v for k, v in updates.items()}
    removal_set = {validate_pref_key(k) for k in removals}

    # Re-validate existing managed keys so tampered/unescaped keys cannot inject directives.
    managed_values: dict[str, PrefValue] = {}
    for entry in file_data.entries:
        if entry.managed and entry.key not in removal_set and is_valid_pref_key(entry.key):
            managed_values[entry.key] = entry.value
    for key, value in validated_updates.items():
        if key not in removal_set:
            managed_values[key] = value

    spans_to_drop: list[tuple[int, int]] = []
    last_unmanaged_span: dict[str, tuple[int, int]] = {}
    unmanaged_entries = [entry for entry in file_data.entries if not entry.managed]
    for entry in unmanaged_entries:
        last_unmanaged_span[entry.key] = entry.span

    for entry in unmanaged_entries:
        should_drop = (
            entry.key in managed_values
            or entry.key in removal_set
            or (deduplicate and entry.span != last_unmanaged_span[entry.key])
        )
        if should_drop:
            spans_to_drop.append(entry.span)

    managed_range = _find_managed_range(file_data.raw_text)
    if managed_range is not None:
        spans_to_drop.append(managed_range)

    remainder = _strip_spans(file_data.raw_text, spans_to_drop)
    remainder = re.sub(r"\n{3,}", "\n\n", remainder).strip("\n")
    block = _render_managed_block(managed_values)

    if remainder and block:
        return f"{remainder}\n\n{block}"
    if block:
        return block
    return f"{remainder}\n" if remainder else ""


def remove_keys_from_prefs_js(
    prefs_data: PrefFileData,
    keys: Set[str],
    *,
    is_running: bool,
) -> str:
    """Remove keys from prefs.js only when the Zen profile is confirmed stopped."""
    if is_running:
        raise RuntimeError("Refusing to edit prefs.js while this Zen profile is running.")
    if not keys:
        return prefs_data.raw_text
    removal_set = {validate_pref_key(k) for k in keys}
    spans = [entry.span for entry in prefs_data.entries if entry.key in removal_set]
    if not spans:
        return prefs_data.raw_text
    cleaned = _strip_spans(prefs_data.raw_text, spans)
    return re.sub(r"\n{3,}", "\n\n", cleaned)
