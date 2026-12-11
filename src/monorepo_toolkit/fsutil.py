"""Filesystem helpers: a pruned walk (never descends into node_modules and friends) and safe reads."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Iterator

# Folders that are never part of a project's own source.
PRUNE = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".next",
    ".expo",
    ".turbo",
    "dist",
    "build",
    "target",
    ".data",
    "coverage",
    ".gradle",
    "Pods",
    "vendor",
}

MAX_READ = 512 * 1024


def walk_files(root: Path, suffixes: Iterable[str] | None = None, limit: int = 20000) -> Iterator[Path]:
    """Yield files under root, skipping PRUNE folders and hidden folders (except .github).

    Stops after `limit` files so one huge project cannot stall a scan.
    """
    wanted = tuple(suffixes) if suffixes else None
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in PRUNE and (not d.startswith(".") or d == ".github"))
        for name in sorted(filenames):
            if wanted and not name.endswith(wanted):
                continue
            yield Path(dirpath) / name
            count += 1
            if count >= limit:
                return


def read_text(path: Path, limit: int = MAX_READ) -> str:
    """Read up to `limit` bytes as UTF-8, replacing bad bytes; '' when unreadable."""
    try:
        with open(path, "rb") as fh:
            return fh.read(limit).decode("utf-8", errors="replace")
    except OSError:
        return ""


def rel(path: Path, root: Path) -> str:
    """POSIX path of `path` relative to `root` (or the path itself when outside it)."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()
