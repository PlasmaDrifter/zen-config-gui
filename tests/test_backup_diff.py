"""Tests for core.backup and core.diffing."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.backup import atomic_write_text, create_backup, list_backups, restore_backup
from core.diffing import build_file_change, build_unified_diff
from core.models import BackupSnapshot


def test_atomic_write_creates_and_preserves_mode(tmp_path: Path) -> None:
    target = tmp_path / "chrome" / "userChrome.css"
    atomic_write_text(target, "/* initial */\n", create_parents=True)
    assert target.read_text(encoding="utf-8") == "/* initial */\n"
    assert (target.stat().st_mode & 0o777) == 0o600

    target.chmod(0o644)
    atomic_write_text(target, "/* updated */\n")
    assert target.read_text(encoding="utf-8") == "/* updated */\n"
    assert (target.stat().st_mode & 0o777) == 0o600


def test_atomic_write_rejects_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "profile"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "chrome").symlink_to(outside)
    with pytest.raises(ValueError, match="symlink"):
        atomic_write_text(
            root / "chrome" / "userChrome.css",
            "x",
            create_parents=True,
            allowed_root=root,
        )


def test_restore_oldest_snapshot_at_limit_and_binary_bytes(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    data_dir = tmp_path / "data"
    target = profile / "user.js"
    profile.mkdir()
    raw_v1 = b"\xff\xfeinitial-bytes\n"
    target.write_bytes(raw_v1)
    snap1 = create_backup(profile, [target], data_dir=data_dir, max_snapshots=2)
    assert snap1 is not None
    assert (snap1.snapshot_dir.stat().st_mode & 0o777) == 0o700

    target.write_bytes(b"v2\n")
    snap2 = create_backup(profile, [target], data_dir=data_dir, max_snapshots=2)
    assert snap2 is not None

    # Restoring snap1 when already at max_snapshots=2 must NOT prune snap1 before reading it.
    restored = restore_backup(profile, snap1, data_dir=data_dir)
    assert restored == [target.resolve()]
    assert target.read_bytes() == raw_v1


def test_snapshot_contains_file_normalizes() -> None:
    from core.backup import snapshot_contains_file

    snap = BackupSnapshot(snapshot_dir=Path("/tmp"), timestamp="t", files=("./prefs.js",))
    assert snapshot_contains_file(snap, "prefs.js") is True


def test_atomic_write_fails_when_parent_missing_without_flag(tmp_path: Path) -> None:
    target = tmp_path / "missing" / "user.js"
    with pytest.raises(FileNotFoundError):
        atomic_write_text(target, "x")


def test_backup_create_list_restore_and_prune(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    data_dir = tmp_path / "data"
    user_js = profile / "user.js"
    css = profile / "chrome" / "userChrome.css"
    atomic_write_text(user_js, 'user_pref("a", 1);\n', create_parents=True)
    atomic_write_text(css, "body { color: red; }\n", create_parents=True)

    snap1 = create_backup(profile, [user_js, css], data_dir=data_dir, max_snapshots=2)
    assert snap1 is not None
    assert set(snap1.files) == {"user.js", "chrome/userChrome.css"}

    atomic_write_text(user_js, 'user_pref("a", 2);\n')
    snap2 = create_backup(profile, [user_js], data_dir=data_dir, max_snapshots=2)
    assert snap2 is not None

    atomic_write_text(user_js, 'user_pref("a", 3);\n')
    snap3 = create_backup(profile, [user_js], data_dir=data_dir, max_snapshots=2)
    assert snap3 is not None

    listed = list_backups(profile, data_dir=data_dir)
    assert len(listed) == 2
    assert listed[0].timestamp == snap3.timestamp

    restored = restore_backup(profile, snap2, data_dir=data_dir)
    assert restored == [user_js.resolve()]
    assert user_js.read_text(encoding="utf-8") == 'user_pref("a", 2);\n'


def test_backup_rejects_outside_file(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()
    outside = tmp_path / "other.js"
    outside.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="outside"):
        create_backup(profile, [outside], data_dir=tmp_path / "data")


def test_restore_rejects_traversal(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()
    snap_dir = tmp_path / "snap"
    snap_dir.mkdir()
    bad = BackupSnapshot(snapshot_dir=snap_dir, timestamp="t", files=("../escape.js",))
    with pytest.raises(ValueError, match="Unsafe"):
        restore_backup(profile, bad, data_dir=tmp_path / "data")


def test_build_unified_diff_and_file_change(tmp_path: Path) -> None:
    target = tmp_path / "user.js"
    target.write_text("line1\nline2\n", encoding="utf-8")
    assert build_file_change("user.js", target, "line1\nline2\n") is None

    change = build_file_change("user.js", target, "line1\nline3\n")
    assert change is not None
    assert change.existed is True
    assert "-line2" in change.diff_text
    assert "+line3" in change.diff_text

    missing = tmp_path / "new.css"
    assert build_file_change("chrome/userChrome.css", missing, "") is None
    new_change = build_file_change("chrome/userChrome.css", missing, "a{}\n")
    assert new_change is not None
    assert new_change.existed is False
    assert build_unified_diff("x", "a\n", "b\n").startswith("--- a/x")
