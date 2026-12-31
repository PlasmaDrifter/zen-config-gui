"""Unified diff helpers for pre-save previews."""

from __future__ import annotations

import difflib
from pathlib import Path

from core.models import FileChange


def build_unified_diff(label: str, before: str, after: str) -> str:
    """Return a unified diff string comparing before and after text."""
    before_lines = before.splitlines(keepends=True)
    after_lines = after.splitlines(keepends=True)
    diff = difflib.unified_diff(
        before_lines,
        after_lines,
        fromfile=f"a/{label}",
        tofile=f"b/{label}",
        n=3,
    )
    return "".join(diff)


def build_file_change(label: str, path: Path, after: str) -> FileChange | None:
    """Construct a FileChange if after differs from disk contents."""
    existed = path.is_file()
    before = path.read_text(encoding="utf-8", errors="replace") if existed else ""
    if existed and before == after:
        return None
    if not existed and after == "":
        return None
    diff_text = build_unified_diff(label, before, after)
    return FileChange(
        label=label,
        path=path,
        before=before,
        after=after,
        diff_text=diff_text,
        existed=existed,
    )
