"""Atomic file writing and timestamped XDG backup management."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from core.models import BackupSnapshot

APP_DATA_NAME = "zen-config-gui"
METADATA_FILENAME = "metadata.json"
DEFAULT_MAX_SNAPSHOTS = 20
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_PRIVATE_DIR_MODE = 0o700
_PRIVATE_FILE_MODE = 0o600


def get_data_dir() -> Path:
    """Return the XDG data directory for zen-config-gui backups."""
    xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
    if xdg_data:
        candidate = Path(xdg_data)
        if candidate.is_absolute():
            return candidate / APP_DATA_NAME
    return Path.home() / ".local" / "share" / APP_DATA_NAME


def _profile_slug(base_dir: Path) -> str:
    """Build a collision-resistant, filesystem-safe identifier for a directory."""
    resolved = str(base_dir.resolve())
    digest = hashlib.sha256(resolved.encode("utf-8")).hexdigest()[:16]
    cleaned = _SAFE_NAME_RE.sub("_", base_dir.name).strip("._") or "profile"
    return f"{cleaned[:40]}-{digest}"


def backup_root_for_dir(base_dir: Path, data_dir: Path | None = None) -> Path:
    """Return the backup storage directory for a given profile or Zen root."""
    root = data_dir if data_dir is not None else get_data_dir()
    return root / "backups" / _profile_slug(base_dir)


def _mkdir_private(path: Path) -> None:
    """Create directory tree with restrictive 0o700 permissions on created leaf."""
    if path.exists():
        return
    missing: list[Path] = []
    cur = path
    while not cur.exists():
        missing.append(cur)
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    for directory in reversed(missing):
        directory.mkdir(mode=_PRIVATE_DIR_MODE, exist_ok=True)
        os.chmod(directory, _PRIVATE_DIR_MODE)


def _validate_target_within_root(path: Path, allowed_root: Path) -> Path:
    """Ensure target and its parents contain no symlink escape outside allowed_root."""
    root_resolved = allowed_root.resolve()
    if path.is_symlink():
        raise ValueError(f"Refusing to write through symlink: {path}")

    # Check every existing parent between allowed_root and path for symlinks.
    current = path.parent
    while True:
        if current.is_symlink():
            raise ValueError(f"Refusing to write through symlinked directory: {current}")
        if current.resolve() == root_resolved:
            break
        parent = current.parent
        if parent == current:
            break
        current = parent

    resolved_parent = path.parent.resolve()
    resolved_target = resolved_parent / path.name
    if resolved_target == root_resolved or not resolved_target.is_relative_to(root_resolved):
        raise ValueError(f"Target path escapes allowed root {root_resolved}: {path}")
    return resolved_target


def atomic_write_bytes(
    path: Path,
    payload: bytes,
    *,
    create_parents: bool = False,
    allowed_root: Path | None = None,
    mode: int | None = None,
) -> None:
    """Atomically write raw bytes while enforcing confinement and safe permissions."""
    if allowed_root is not None:
        _validate_target_within_root(path, allowed_root)
    elif path.is_symlink():
        raise ValueError(f"Refusing to write through symlink: {path}")

    if create_parents:
        if allowed_root is not None:
            _validate_target_within_root(path, allowed_root)
        _mkdir_private(path.parent)
    elif not path.parent.is_dir():
        raise FileNotFoundError(f"Parent directory does not exist: {path.parent}")

    target_mode = _PRIVATE_FILE_MODE
    if mode is not None:
        target_mode = mode & _PRIVATE_FILE_MODE
    elif path.exists():
        target_mode = path.stat().st_mode & _PRIVATE_FILE_MODE

    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            os.fchmod(handle.fileno(), target_mode)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def atomic_write_text(
    path: Path,
    content: str,
    *,
    create_parents: bool = False,
    allowed_root: Path | None = None,
    mode: int | None = None,
) -> None:
    """Atomically write UTF-8 text while enforcing confinement and safe permissions."""
    atomic_write_bytes(
        path,
        content.encode("utf-8"),
        create_parents=create_parents,
        allowed_root=allowed_root,
        mode=mode,
    )


def _is_canonical_relative(rel_path: str) -> bool:
    """Return True if rel_path is a normalized relative path without traversal or metadata."""
    if not rel_path or rel_path.startswith("/") or "\x00" in rel_path:
        return False
    if rel_path == METADATA_FILENAME:
        return False
    normalized = Path(rel_path).as_posix()
    parts = Path(rel_path).parts
    return normalized == rel_path and not any(part in ("..", ".", "") for part in parts)


def _resolve_within(base_dir: Path, rel_path: str) -> Path:
    """Ensure a relative backup path resolves strictly inside base_dir without symlinks."""
    if not _is_canonical_relative(rel_path):
        raise ValueError(f"Unsafe relative path rejected: {rel_path!r}")
    base_resolved = base_dir.resolve()
    candidate = base_resolved / rel_path
    _validate_target_within_root(candidate, base_resolved)
    return candidate


def _unique_snapshot_dir(backup_root: Path) -> tuple[Path, str]:
    """Generate a unique UTC timestamp directory under backup_root."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")
    candidate = backup_root / stamp
    counter = 1
    while candidate.exists():
        candidate = backup_root / f"{stamp}_{counter}"
        counter += 1
    return candidate, candidate.name


def create_backup(
    base_dir: Path,
    files: Sequence[Path],
    *,
    data_dir: Path | None = None,
    max_snapshots: int = DEFAULT_MAX_SNAPSHOTS,
) -> BackupSnapshot | None:
    """Back up existing regular files relative to base_dir into a private 0o700 snapshot."""
    existing_files: list[tuple[Path, str]] = []
    base_resolved = base_dir.resolve()
    for file_path in files:
        if file_path.is_symlink():
            raise ValueError(f"Refusing to back up symlink: {file_path}")
        if not file_path.is_file():
            continue
        _validate_target_within_root(file_path, base_resolved)
        resolved_file = file_path.resolve()
        rel = resolved_file.relative_to(base_resolved).as_posix()
        if not _is_canonical_relative(rel):
            raise ValueError(f"Unsafe backup relative path: {rel!r}")
        existing_files.append((resolved_file, rel))

    if not existing_files:
        return None

    backup_root = backup_root_for_dir(base_dir, data_dir=data_dir)
    _mkdir_private(backup_root)
    os.chmod(backup_root, _PRIVATE_DIR_MODE)

    snapshot_dir, stamp = _unique_snapshot_dir(backup_root)
    snapshot_dir.mkdir(mode=_PRIVATE_DIR_MODE, exist_ok=False)
    os.chmod(snapshot_dir, _PRIVATE_DIR_MODE)

    saved_rels: list[str] = []
    for src, rel in existing_files:
        dst = _resolve_within(snapshot_dir, rel)
        _mkdir_private(dst.parent)
        shutil.copy2(src, dst)
        os.chmod(dst, src.stat().st_mode & _PRIVATE_FILE_MODE)
        saved_rels.append(rel)

    metadata = {
        "timestamp": stamp,
        "source_dir": str(base_resolved),
        "files": saved_rels,
    }
    atomic_write_text(
        snapshot_dir / METADATA_FILENAME,
        json.dumps(metadata, indent=2) + "\n",
        allowed_root=snapshot_dir,
        mode=_PRIVATE_FILE_MODE,
    )
    _prune_snapshots(backup_root, max_snapshots)
    return BackupSnapshot(snapshot_dir=snapshot_dir, timestamp=stamp, files=tuple(saved_rels))


def _prune_snapshots(backup_root: Path, max_snapshots: int) -> None:
    """Delete oldest backup snapshots exceeding max_snapshots (ignoring symlinks)."""
    if max_snapshots < 1 or not backup_root.is_dir():
        return
    dirs = sorted(
        (entry for entry in backup_root.iterdir() if not entry.is_symlink() and entry.is_dir()),
        key=lambda p: p.name,
        reverse=True,
    )
    for stale in dirs[max_snapshots:]:
        shutil.rmtree(stale, ignore_errors=True)


def list_backups(base_dir: Path, *, data_dir: Path | None = None) -> tuple[BackupSnapshot, ...]:
    """Return available valid backup snapshots for base_dir, newest first."""
    backup_root = backup_root_for_dir(base_dir, data_dir=data_dir)
    if not backup_root.is_dir():
        return ()

    base_resolved = str(base_dir.resolve())
    snapshots: list[BackupSnapshot] = []
    for entry in sorted(backup_root.iterdir(), key=lambda p: p.name, reverse=True):
        if entry.is_symlink() or not entry.is_dir():
            continue
        meta_path = entry / METADATA_FILENAME
        if meta_path.is_symlink() or not meta_path.is_file():
            continue
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("source_dir") != base_resolved:
            continue
        files = data.get("files")
        if not isinstance(files, list) or not all(
            isinstance(item, str) and _is_canonical_relative(item) for item in files
        ):
            continue
        snapshots.append(
            BackupSnapshot(
                snapshot_dir=entry,
                timestamp=str(data.get("timestamp", entry.name)),
                files=tuple(files),
            )
        )
    return tuple(snapshots)


def snapshot_contains_file(snapshot: BackupSnapshot, rel_name: str) -> bool:
    """Return True if snapshot targets rel_name after path normalization."""
    target_norm = Path(rel_name).as_posix()
    return any(Path(item).as_posix() == target_norm for item in snapshot.files)


def restore_backup(
    base_dir: Path,
    snapshot: BackupSnapshot,
    *,
    target_files: Sequence[str] | None = None,
    data_dir: Path | None = None,
) -> list[Path]:
    """Restore raw bytes from a snapshot into base_dir after taking a safety backup."""
    meta_path = snapshot.snapshot_dir / METADATA_FILENAME
    if meta_path.is_file() and not meta_path.is_symlink():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Unreadable backup metadata: {exc}") from exc
        if meta.get("source_dir") != str(base_dir.resolve()):
            raise ValueError("Backup snapshot does not belong to the target directory.")

    selected = tuple(target_files) if target_files is not None else snapshot.files
    staged: list[tuple[Path, bytes, int]] = []
    for rel in selected:
        if rel not in snapshot.files:
            raise ValueError(f"File {rel!r} is not present in snapshot {snapshot.timestamp}")
        src = _resolve_within(snapshot.snapshot_dir, rel)
        dst = _resolve_within(base_dir, rel)
        if not src.is_file():
            raise FileNotFoundError(f"Backup file missing: {src}")
        # Stage bytes BEFORE create_backup() so rotation cannot delete the source snapshot.
        payload = src.read_bytes()
        mode = src.stat().st_mode & _PRIVATE_FILE_MODE
        staged.append((dst, payload, mode))

    create_backup(base_dir, [dst for dst, _, _ in staged], data_dir=data_dir)

    restored: list[Path] = []
    for dst, payload, mode in staged:
        atomic_write_bytes(dst, payload, create_parents=True, allowed_root=base_dir, mode=mode)
        restored.append(dst)
    return restored
