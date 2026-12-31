"""Zen Browser profiles.ini discovery, lock detection, and safe INI editing."""

from __future__ import annotations

import configparser
import io
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from core.models import ProfilesIniDocument, ProfileStatus

ZEN_EXEC_NAMES = frozenset({"zen", "zen-bin", "zen-browser"})
FLATPAK_APP_IDS: tuple[str, ...] = ("app.zen_browser.zen", "io.github.zen_browser.zen")


def discover_zen_roots(home: Path | None = None) -> tuple[Path, ...]:
    """Return existing Zen Browser root directories containing profiles.ini."""
    base = home if home is not None else Path.home()
    candidates = (
        base / ".zen",
        base / ".var" / "app" / "app.zen_browser.zen" / ".zen",
        base / ".var" / "app" / "io.github.zen_browser.zen" / ".zen",
        base / ".config" / "zen",
    )
    found: list[Path] = []
    for candidate in candidates:
        if (candidate / "profiles.ini").is_file():
            found.append(candidate)
    return tuple(found)


def _new_parser() -> configparser.RawConfigParser:
    """Create a case-preserving RawConfigParser for Mozilla profiles.ini files."""
    parser = configparser.RawConfigParser()
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    return parser


def _parse_pid_from_lock(target: str) -> int | None:
    """Extract numeric PID from a Gecko lock symlink target like '127.0.1.1:+12345'."""
    if "+" not in target:
        return None
    pid_str = target.rsplit("+", 1)[1].strip()
    if not pid_str.isdigit():
        return None
    pid = int(pid_str)
    return pid if pid > 0 else None


def _is_zen_executable_path(raw_path: str) -> bool:
    """Match Zen executables including renamed binaries launched from a zen/ install dir."""
    exe = Path(raw_path)
    if exe.name.lower() in ZEN_EXEC_NAMES:
        return True
    return any(part.lower() == "zen" for part in exe.parent.parts)


def _default_pid_alive(pid: int) -> bool:
    """Return True if pid is alive and belongs to a Zen Browser process."""
    cmdline_path = Path(f"/proc/{pid}/cmdline")
    if cmdline_path.is_file():
        try:
            raw = cmdline_path.read_bytes()
        except OSError:
            return False
        if not raw:
            return False
        argv0 = raw.split(b"\x00", 1)[0].decode("utf-8", errors="ignore")
        if argv0 and _is_zen_executable_path(argv0):
            return True
        try:
            exe_target = os.readlink(f"/proc/{pid}/exe")
            return _is_zen_executable_path(exe_target)
        except OSError:
            return False

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_lock_status(
    profile_path: Path,
    *,
    pid_checker: Callable[[int], bool] | None = None,
) -> tuple[bool, int | None]:
    """Check whether a Zen profile directory currently holds an active lock."""
    lock_path = profile_path / "lock"
    if not lock_path.is_symlink():
        return False, None
    try:
        target = os.readlink(lock_path)
    except OSError:
        return False, None
    pid = _parse_pid_from_lock(target)
    if pid is None:
        return False, None
    checker = pid_checker if pid_checker is not None else _default_pid_alive
    return (True, pid) if checker(pid) else (False, None)


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _resolve_profile_path(zen_root: Path, raw_path: str, is_relative: bool) -> Path:
    """Resolve a profiles.ini Path value, confining relative paths to zen_root."""
    if _has_control_chars(raw_path):
        raise ValueError(f"Profile path contains control characters: {raw_path!r}")
    root_resolved = zen_root.resolve()
    if is_relative:
        candidate = (root_resolved / raw_path).resolve()
        if not candidate.is_relative_to(root_resolved):
            raise ValueError(f"Relative profile path escapes {root_resolved}: {raw_path!r}")
        return candidate
    return Path(raw_path).expanduser().resolve()


def _serialize_ini(parser: configparser.RawConfigParser) -> str:
    """Serialize profiles.ini in Mozilla's compact 'Key=Value' style."""
    buf = io.StringIO()
    parser.write(buf, space_around_delimiters=False)
    return buf.getvalue().rstrip("\n") + "\n"


def _is_existing_relative_install_target(zen_root: Path, default_raw: str) -> bool:
    if not default_raw or _has_control_chars(default_raw):
        return False
    root_resolved = zen_root.resolve()
    candidate = Path(default_raw)
    resolved = (
        candidate.resolve() if candidate.is_absolute() else (root_resolved / candidate).resolve()
    )
    if not candidate.is_absolute() and not resolved.is_relative_to(root_resolved):
        return False
    return resolved.is_dir()


def parse_profiles_ini(
    zen_root: Path,
    *,
    pid_checker: Callable[[int], bool] | None = None,
) -> ProfilesIniDocument:
    """Parse profiles.ini under zen_root into an immutable document model."""
    ini_path = zen_root / "profiles.ini"
    raw_text = ini_path.read_text(encoding="utf-8", errors="replace")
    parser = _new_parser()
    parser.read_string(raw_text)

    install_defaults: list[tuple[str, str]] = []
    install_map: dict[str, list[str]] = {}
    for section in parser.sections():
        if section.startswith("Install") and parser.has_option(section, "Default"):
            default_raw = parser.get(section, "Default").strip()
            install_defaults.append((section, default_raw))
            install_map.setdefault(default_raw, []).append(section)

    profiles: list[ProfileStatus] = []
    known_raw_paths: set[str] = set()
    for section in parser.sections():
        if not section.startswith("Profile"):
            continue
        raw_path = parser.get(section, "Path", fallback="").strip()
        if not raw_path:
            continue
        name = parser.get(section, "Name", fallback=section).strip()
        is_relative = parser.get(section, "IsRelative", fallback="1").strip() != "0"
        is_default_flag = parser.get(section, "Default", fallback="0").strip() == "1"
        try:
            resolved = _resolve_profile_path(zen_root, raw_path, is_relative)
            exists = resolved.is_dir()
        except ValueError:
            resolved = (zen_root / ".invalid-profile-path").resolve()
            exists = False
        is_running, lock_pid = (
            read_lock_status(resolved, pid_checker=pid_checker) if exists else (False, None)
        )
        known_raw_paths.add(raw_path)
        profiles.append(
            ProfileStatus(
                section=section,
                name=name,
                raw_path=raw_path,
                path=resolved,
                is_relative=is_relative,
                is_default_flag=is_default_flag,
                install_keys=tuple(install_map.get(raw_path, ())),
                exists=exists,
                is_running=is_running,
                lock_pid=lock_pid,
            )
        )

    stale_installs: list[tuple[str, str]] = []
    for section, default_raw in install_defaults:
        if default_raw not in known_raw_paths and not _is_existing_relative_install_target(
            zen_root, default_raw
        ):
            stale_installs.append((section, default_raw))

    return ProfilesIniDocument(
        zen_root=zen_root,
        ini_path=ini_path,
        raw_text=raw_text,
        profiles=tuple(profiles),
        install_defaults=tuple(install_defaults),
        stale_install_defaults=tuple(stale_installs),
    )


def list_profiles(
    zen_root: Path,
    *,
    include_missing: bool = False,
    pid_checker: Callable[[int], bool] | None = None,
) -> tuple[ProfileStatus, ...]:
    """Return discovered profiles, filtering missing directories unless requested."""
    doc = parse_profiles_ini(zen_root, pid_checker=pid_checker)
    if include_missing:
        return doc.profiles
    return tuple(profile for profile in doc.profiles if profile.exists)


def _encode_path_for_ini(zen_root: Path, target_path: Path) -> tuple[str, bool]:
    """Encode target_path as relative when inside zen_root, otherwise absolute."""
    raw_str = str(target_path)
    if _has_control_chars(raw_str):
        raise ValueError("Target profile path cannot contain control characters.")
    root_resolved = zen_root.resolve()
    target_resolved = target_path.expanduser().resolve()
    resolved_str = str(target_resolved)
    if _has_control_chars(resolved_str):
        raise ValueError("Resolved profile path cannot contain control characters.")
    if target_resolved.is_relative_to(root_resolved):
        return target_resolved.relative_to(root_resolved).as_posix(), True
    return resolved_str, False


def _load_parser_for_edit(zen_root: Path) -> configparser.RawConfigParser:
    ini_path = zen_root / "profiles.ini"
    parser = _new_parser()
    parser.read_string(ini_path.read_text(encoding="utf-8", errors="replace"))
    return parser


def _require_profile_section(parser: configparser.RawConfigParser, profile_section: str) -> None:
    if not profile_section.startswith("Profile") or not parser.has_section(profile_section):
        raise ValueError(f"Profile section not found: {profile_section}")


def set_default_profile(
    zen_root: Path,
    profile_section: str,
    *,
    update_install_sections: bool = True,
    install_sections_to_update: tuple[str, ...] | None = None,
) -> str:
    """Return updated profiles.ini text marking profile_section as default."""
    parser = _load_parser_for_edit(zen_root)
    _require_profile_section(parser, profile_section)

    raw_path = parser.get(profile_section, "Path", fallback="").strip()
    is_relative = parser.get(profile_section, "IsRelative", fallback="1").strip() != "0"
    resolved = _resolve_profile_path(zen_root, raw_path, is_relative)
    if not resolved.is_dir():
        raise FileNotFoundError(f"Profile directory does not exist: {resolved}")

    for section in parser.sections():
        if section.startswith("Profile"):
            if section == profile_section:
                parser.set(section, "Default", "1")
            elif parser.has_option(section, "Default"):
                parser.remove_option(section, "Default")

    if update_install_sections:
        allowed = (
            set(install_sections_to_update) if install_sections_to_update is not None else None
        )
        for section in parser.sections():
            if not section.startswith("Install") or not parser.has_option(section, "Default"):
                continue
            if allowed is not None and section not in allowed:
                continue
            current_raw = parser.get(section, "Default").strip()
            if allowed is None and not _is_existing_relative_install_target(zen_root, current_raw):
                continue
            parser.set(section, "Default", raw_path)

    return _serialize_ini(parser)


def rename_profile(zen_root: Path, profile_section: str, new_name: str) -> str:
    """Return updated profiles.ini text with profile_section renamed."""
    cleaned = new_name.strip()
    if not cleaned:
        raise ValueError("Profile name cannot be empty")
    if _has_control_chars(cleaned):
        raise ValueError("Profile name cannot contain control characters")

    parser = _load_parser_for_edit(zen_root)
    _require_profile_section(parser, profile_section)
    parser.set(profile_section, "Name", cleaned)
    return _serialize_ini(parser)


def update_profile_path(zen_root: Path, profile_section: str, target_path: Path) -> str:
    """Return updated profiles.ini text repointing profile_section to target_path."""
    new_raw, is_relative = _encode_path_for_ini(zen_root, target_path)
    target_resolved = target_path.expanduser().resolve()
    if not target_resolved.is_dir():
        raise FileNotFoundError(f"Target profile directory does not exist: {target_resolved}")

    parser = _load_parser_for_edit(zen_root)
    _require_profile_section(parser, profile_section)

    old_raw = parser.get(profile_section, "Path", fallback="").strip()
    parser.set(profile_section, "IsRelative", "1" if is_relative else "0")
    parser.set(profile_section, "Path", new_raw)

    for section in parser.sections():
        if section.startswith("Install") and parser.get(section, "Default", fallback="") == old_raw:
            parser.set(section, "Default", new_raw)
    return _serialize_ini(parser)


def register_profile_folder(
    zen_root: Path,
    display_name: str,
    target_path: Path,
    *,
    make_default: bool = False,
) -> str:
    """Return updated profiles.ini text registering an existing profile folder."""
    cleaned = display_name.strip()
    if not cleaned:
        raise ValueError("Profile name cannot be empty")
    if _has_control_chars(cleaned):
        raise ValueError("Profile name cannot contain control characters")

    new_raw, is_relative = _encode_path_for_ini(zen_root, target_path)
    target_resolved = target_path.expanduser().resolve()
    if not target_resolved.is_dir():
        raise FileNotFoundError(f"Profile directory does not exist: {target_resolved}")

    parser = _load_parser_for_edit(zen_root)
    max_index = -1
    for section in parser.sections():
        if not section.startswith("Profile"):
            continue
        suffix = section.removeprefix("Profile")
        if suffix.isdigit():
            max_index = max(max_index, int(suffix))
        existing_raw = parser.get(section, "Path", fallback="").strip()
        existing_rel = parser.get(section, "IsRelative", fallback="1").strip() != "0"
        if not existing_raw:
            continue
        try:
            existing_resolved = _resolve_profile_path(zen_root, existing_raw, existing_rel)
        except ValueError:
            continue
        if existing_resolved == target_resolved:
            raise ValueError(f"Profile folder is already registered in {section}")

    new_section = f"Profile{max_index + 1}"
    parser.add_section(new_section)
    parser.set(new_section, "Name", cleaned)
    parser.set(new_section, "IsRelative", "1" if is_relative else "0")
    parser.set(new_section, "Path", new_raw)
    if make_default:
        for section in parser.sections():
            if section.startswith("Profile") and parser.has_option(section, "Default"):
                parser.remove_option(section, "Default")
        parser.set(new_section, "Default", "1")
    return _serialize_ini(parser)


def _installed_flatpak_id(preferred_profile_path: Path | None = None) -> str | None:
    if not shutil.which("flatpak"):
        return None
    ordered = list(FLATPAK_APP_IDS)
    if preferred_profile_path is not None:
        parts = preferred_profile_path.parts
        for app_id in FLATPAK_APP_IDS:
            if app_id in parts and app_id in ordered:
                ordered.remove(app_id)
                ordered.insert(0, app_id)
                break
    for app_id in ordered:
        result = subprocess.run(
            ["flatpak", "info", app_id],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            return app_id
    return None


def find_zen_binary(preferred_profile_path: Path | None = None) -> list[str] | None:
    """Locate a runnable Zen Browser command without hardcoded usernames."""
    for name in ("zen-browser", "zen"):
        found = shutil.which(name)
        if found:
            return [found]

    local_bin = Path.home() / ".local" / "bin" / "zen-browser"
    if local_bin.is_file() and os.access(local_bin, os.X_OK):
        return [str(local_bin)]

    flatpak_id = _installed_flatpak_id(preferred_profile_path)
    if flatpak_id is not None:
        return ["flatpak", "run", flatpak_id]
    return None


def launch_profile(profile: ProfileStatus) -> subprocess.Popen[bytes]:
    """Launch Zen Browser for the given profile using a validated argv list."""
    if not profile.exists or not profile.path.is_dir():
        raise FileNotFoundError(f"Profile directory does not exist: {profile.path}")
    if not profile.name or profile.name.startswith("-") or _has_control_chars(profile.name):
        raise ValueError(f"Unsafe or empty profile name for launch: {profile.name!r}")

    cmd_prefix = find_zen_binary(profile.path)
    if cmd_prefix is None:
        raise FileNotFoundError("Could not locate a Zen Browser executable or Flatpak.")
    cmd = [*cmd_prefix, "-P", profile.name]
    return subprocess.Popen(
        cmd,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
