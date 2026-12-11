"""Find the projects of a monorepo.

Order of precedence: the config's `projects` globs, then package.json `workspaces`, then
`pnpm-workspace.yaml`, then every top-level folder. Hidden folders, `_`-prefixed folders,
pruned folders (node_modules, ...) and the config's `exclude` list are never projects.
"""

from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .fsutil import PRUNE, read_text, rel


@dataclass(frozen=True)
class Project:
    id: str  # path relative to the root, POSIX style ("packages/core-lib")
    path: Path

    @property
    def name(self) -> str:
        return self.path.name


def _workspace_globs(root: Path) -> list[str]:
    pkg = root / "package.json"
    if pkg.exists():
        try:
            data = json.loads(read_text(pkg))
        except json.JSONDecodeError:
            data = {}
        ws = data.get("workspaces") if isinstance(data, dict) else None
        if isinstance(ws, dict):  # yarn's {"packages": [...]} form
            ws = ws.get("packages")
        if isinstance(ws, list) and ws:
            return [str(w) for w in ws]
    pnpm = root / "pnpm-workspace.yaml"
    if pnpm.exists():
        globs = re.findall(r"^\s*-\s*['\"]?([^'\"\n#]+?)['\"]?\s*$", read_text(pnpm), re.M)
        if globs:
            return globs
    return []


def _skip(path: Path, root: Path, exclude: list[str]) -> bool:
    name = path.name
    if name.startswith((".", "_")) or name in PRUNE:
        return True
    rid = rel(path, root)
    return any(fnmatch.fnmatch(rid, pat) or fnmatch.fnmatch(name, pat) for pat in exclude)


def discover(root: Path, cfg: dict[str, Any]) -> list[Project]:
    """Projects under root, sorted by id."""
    root = root.resolve()
    globs = list(cfg.get("projects") or []) or _workspace_globs(root) or ["*"]
    exclude = list(cfg.get("exclude") or [])
    negated = [g[1:] for g in globs if g.startswith("!")]
    found: dict[str, Project] = {}
    for pattern in globs:
        if pattern.startswith("!"):
            continue
        for path in sorted(root.glob(pattern.rstrip("/"))):
            if not path.is_dir() or _skip(path, root, exclude + negated):
                continue
            rid = rel(path, root)
            found[rid] = Project(rid, path)
    return [found[k] for k in sorted(found)]
