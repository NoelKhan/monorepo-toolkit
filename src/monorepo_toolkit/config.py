"""Configuration: built-in defaults, deep-merged with an optional JSON file.

The file is `monorepo-toolkit.json` at the monorepo root unless `--config` names another.
JSON keeps the toolkit stdlib-only on Python 3.9 (tomllib arrived in 3.11).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

CONFIG_NAME = "monorepo-toolkit.json"

DEFAULT_SCORE_RULES = [
    {"name": "README", "any": ["README.md", "README.rst", "README.txt", "readme.md"], "weight": 20},
    {"name": "license", "any": ["LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"], "weight": 10},
    {"name": "tests folder", "any": ["tests/", "test/", "__tests__/", "spec/", "src/test/"], "weight": 20},
    {
        "name": "build manifest",
        "any": [
            "pyproject.toml",
            "setup.py",
            "requirements.txt",
            "package.json",
            "go.mod",
            "Cargo.toml",
            "pom.xml",
            "build.gradle",
        ],
        "weight": 15,
    },
    {"name": "task runner", "any": ["Makefile", "justfile", "Taskfile.yml", "package.json"], "weight": 10},
    {"name": "local CI", "any": ["ci/run.sh", ".github/workflows/", ".gitlab-ci.yml", "Jenkinsfile"], "weight": 15},
    {"name": "gitignore", "any": [".gitignore"], "weight": 5},
    {"name": "contributing guide", "any": ["CONTRIBUTING.md", ".github/CONTRIBUTING.md"], "weight": 5},
]

DEFAULTS: dict[str, Any] = {
    # Glob patterns (relative to the root) whose matching folders are projects. Empty = auto:
    # package.json workspaces, then pnpm-workspace.yaml, then every top-level folder.
    "projects": [],
    "exclude": ["docs", "scripts", "tools"],
    "graph": {
        # Import names too generic to link one project to another.
        "ignore_imports": [
            "app",
            "api",
            "src",
            "lib",
            "main",
            "core",
            "common",
            "utils",
            "config",
            "models",
            "server",
            "client",
            "tests",
            "test",
            "scripts",
            "backend",
            "frontend",
            "shared",
            "settings",
        ],
    },
    "apis": {"include_readme": True},
    "health": {
        "stale_days": 180,
        "readme_min_words": 80,
        "rules": {
            "tests": {"enabled": True, "weight": 25},
            "ci": {"enabled": True, "weight": 20},
            "fresh": {"enabled": True, "weight": 15},
            "lockfile": {"enabled": True, "weight": 15},
            "readme": {"enabled": True, "weight": 25},
        },
        # Status thresholds on the 0-100 health score.
        "healthy_at": 80,
        "warning_at": 50,
    },
    "score": {"rules": DEFAULT_SCORE_RULES, "complete_at": 80},
    "scaffold": {"templates_dir": ""},
}


class ConfigError(ValueError):
    """The config file is missing, unreadable or has the wrong shape."""


def merge(base: Any, override: Any) -> Any:
    """Deep-merge dicts; any other value in `override` (lists included) replaces the base."""
    if isinstance(base, dict) and isinstance(override, dict):
        out = dict(base)
        for key, value in override.items():
            out[key] = merge(base.get(key), value) if key in base else copy.deepcopy(value)
        return out
    return copy.deepcopy(override)


def load(root: Path, path: str | None = None) -> dict[str, Any]:
    """Defaults merged with the config file. A named file must exist; the default one is optional."""
    cfg_path = Path(path) if path else root / CONFIG_NAME
    if not cfg_path.exists():
        if path:
            raise ConfigError(f"config file not found: {path}")
        return copy.deepcopy(DEFAULTS)
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read {cfg_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{cfg_path}: top level must be a JSON object")
    validate(data)
    return merge(DEFAULTS, data)


def validate(data: dict[str, Any]) -> None:
    """Catch the mistakes that would otherwise surface as confusing tracebacks."""
    for key in ("projects", "exclude"):
        if key in data and not isinstance(data[key], list):
            raise ConfigError(f"'{key}' must be a list of strings")
    rules = data.get("score", {}).get("rules")
    if rules is None:
        return
    if not isinstance(rules, list):
        raise ConfigError("'score.rules' must be a list")
    for i, rule in enumerate(rules):
        if not isinstance(rule, dict) or "name" not in rule:
            raise ConfigError(f"score.rules[{i}] needs a 'name'")
        if not any(k in rule for k in ("any", "all", "glob")):
            raise ConfigError(f"score.rules[{i}] ({rule['name']}) needs 'any', 'all' or 'glob'")
