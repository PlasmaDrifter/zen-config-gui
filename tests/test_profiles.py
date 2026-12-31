"""Tests for core.profiles."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.profiles import (
    discover_zen_roots,
    list_profiles,
    parse_profiles_ini,
    read_lock_status,
    register_profile_folder,
    rename_profile,
    set_default_profile,
    update_profile_path,
)

SAMPLE_INI = """[General]
StartWithLastProfile=1
Version=2

[InstallAAA]
Default=p1.Default
Locked=1

[InstallBBB]
Default=stale.Twilight
Locked=1

[Profile0]
Name=Main
IsRelative=1
Path=p1.Default
Default=1

[Profile1]
Name=Work
IsRelative=0
Path={abs_path}

[Profile2]
Name=Ghost
IsRelative=1
Path=missing.Profile
"""


def _setup_zen_root(tmp_path: Path) -> tuple[Path, Path, Path]:
    zen_root = tmp_path / ".zen"
    zen_root.mkdir()
    p1 = zen_root / "p1.Default"
    p1.mkdir()
    p2 = tmp_path / "external_work"
    p2.mkdir()
    (zen_root / "profiles.ini").write_text(SAMPLE_INI.format(abs_path=p2), encoding="utf-8")
    return zen_root, p1, p2


def test_discover_zen_roots_finds_only_valid_roots(tmp_path: Path) -> None:
    zen_root, _, _ = _setup_zen_root(tmp_path)
    (tmp_path / ".config" / "zen").mkdir(parents=True)
    roots = discover_zen_roots(home=tmp_path)
    assert roots == (zen_root,)


def test_parse_profiles_ini_handles_relative_absolute_and_stale(tmp_path: Path) -> None:
    zen_root, p1, p2 = _setup_zen_root(tmp_path)
    (p1 / "lock").symlink_to("127.0.1.1:+4242")
    (p2 / "lock").symlink_to("127.0.1.1:+9999")

    doc = parse_profiles_ini(zen_root, pid_checker=lambda pid: pid == 4242)
    assert len(doc.profiles) == 3
    assert doc.stale_install_defaults == (("InstallBBB", "stale.Twilight"),)

    main, work, ghost = doc.profiles
    assert main.is_running is True
    assert main.lock_pid == 4242
    assert main.is_default_flag is True
    assert main.install_keys == ("InstallAAA",)
    assert work.is_running is False
    assert work.is_relative is False
    assert work.path == p2.resolve()
    assert ghost.exists is False

    visible = list_profiles(zen_root, pid_checker=lambda pid: pid == 4242)
    assert [p.name for p in visible] == ["Main", "Work"]


def test_read_lock_status_ignores_invalid_targets(tmp_path: Path) -> None:
    profile = tmp_path / "p"
    profile.mkdir()
    assert read_lock_status(profile) == (False, None)
    (profile / "lock").symlink_to("weird-target")
    assert read_lock_status(profile) == (False, None)


def test_set_default_profile_updates_only_live_installs_by_default(tmp_path: Path) -> None:
    zen_root, _, p2 = _setup_zen_root(tmp_path)
    updated = set_default_profile(zen_root, "Profile1")
    (zen_root / "profiles.ini").write_text(updated, encoding="utf-8")

    doc = parse_profiles_ini(zen_root, pid_checker=lambda _: False)
    by_section = {p.section: p for p in doc.profiles}
    assert by_section["Profile0"].is_default_flag is False
    assert by_section["Profile1"].is_default_flag is True
    installs = dict(doc.install_defaults)
    assert installs["InstallAAA"] == str(p2.resolve())
    assert installs["InstallBBB"] == "stale.Twilight"


def test_set_default_profile_rejects_missing_dir(tmp_path: Path) -> None:
    zen_root, _, _ = _setup_zen_root(tmp_path)
    with pytest.raises(FileNotFoundError):
        set_default_profile(zen_root, "Profile2")


def test_rename_update_and_register_profile(tmp_path: Path) -> None:
    zen_root, _, _ = _setup_zen_root(tmp_path)
    moved = zen_root / "moved.Work"
    moved.mkdir()

    renamed = rename_profile(zen_root, "Profile1", "Office")
    (zen_root / "profiles.ini").write_text(renamed, encoding="utf-8")
    repointed = update_profile_path(zen_root, "Profile1", moved)
    (zen_root / "profiles.ini").write_text(repointed, encoding="utf-8")

    extra = zen_root / "new.Extra"
    extra.mkdir()
    registered = register_profile_folder(zen_root, "Extra", extra, make_default=True)
    (zen_root / "profiles.ini").write_text(registered, encoding="utf-8")

    doc = parse_profiles_ini(zen_root, pid_checker=lambda _: False)
    by_name = {p.name: p for p in doc.profiles}
    assert by_name["Office"].is_relative is True
    assert by_name["Office"].raw_path == "moved.Work"
    assert by_name["Extra"].section == "Profile3"
    assert by_name["Extra"].is_default_flag is True

    with pytest.raises(ValueError, match="already registered"):
        register_profile_folder(zen_root, "Dup", extra)


def test_profile_validation_errors(tmp_path: Path) -> None:
    zen_root, _, _ = _setup_zen_root(tmp_path)
    with pytest.raises(ValueError, match="empty"):
        rename_profile(zen_root, "Profile0", "   ")
    with pytest.raises(ValueError, match="control characters"):
        rename_profile(zen_root, "Profile0", "bad\nname")
    with pytest.raises(ValueError, match="not found"):
        rename_profile(zen_root, "Profile99", "Nope")
    with pytest.raises(ValueError, match="not found"):
        set_default_profile(zen_root, "Profile99")
    with pytest.raises(FileNotFoundError):
        update_profile_path(zen_root, "Profile0", tmp_path / "does-not-exist")
    with pytest.raises(FileNotFoundError):
        register_profile_folder(zen_root, "Ghost", tmp_path / "does-not-exist")
    with pytest.raises(ValueError, match="empty"):
        register_profile_folder(zen_root, "", zen_root / "p1.Default")


def test_read_lock_status_uses_default_proc_check(tmp_path: Path) -> None:
    profile = tmp_path / "p"
    profile.mkdir()
    (profile / "lock").symlink_to("127.0.1.1:+999999999")
    assert read_lock_status(profile) == (False, None)


def test_relative_path_escape_is_blocked(tmp_path: Path) -> None:
    zen_root = tmp_path / ".zen"
    zen_root.mkdir()
    (zen_root / "profiles.ini").write_text(
        "[Profile0]\nName=Escape\nIsRelative=1\nPath=../../etc\n",
        encoding="utf-8",
    )
    doc = parse_profiles_ini(zen_root, pid_checker=lambda _: False)
    assert doc.profiles[0].exists is False


def test_section_prefix_and_launch_validation(tmp_path: Path) -> None:
    from core.models import ProfileStatus
    from core.profiles import launch_profile

    zen_root, _, _ = _setup_zen_root(tmp_path)
    with pytest.raises(ValueError, match="not found"):
        set_default_profile(zen_root, "General")
    with pytest.raises(ValueError, match="not found"):
        rename_profile(zen_root, "InstallAAA", "Bad")

    bad_profile = ProfileStatus(
        section="Profile0",
        name="--evil",
        raw_path="p1.Default",
        path=zen_root / "p1.Default",
        is_relative=True,
        is_default_flag=False,
        install_keys=(),
        exists=True,
        is_running=False,
        lock_pid=None,
    )
    with pytest.raises(ValueError, match="Unsafe"):
        launch_profile(bad_profile)


def test_is_zen_executable_path_matches_renamed_tarball_and_rejects_noise() -> None:
    from core.profiles import _is_zen_executable_path

    assert _is_zen_executable_path("/usr/bin/zen-browser") is True
    assert _is_zen_executable_path("/opt/zen/qbittorrent-webui") is True
    assert _is_zen_executable_path("/tmp/install/zen/zen-youtube") is True
    assert _is_zen_executable_path("/usr/bin/zenity") is False
    assert _is_zen_executable_path("/usr/bin/python3") is False
