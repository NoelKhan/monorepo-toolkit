"""Create a project from a template folder.

A template is a folder with a `template.json` ({"description": ..., "variables": {...defaults}})
and files ending in `.tmpl`. Rendering copies every file, drops the `.tmpl` suffix, and
replaces `{{var}}` in contents and `__var__` in paths. Built-in variables:

  name     the new folder's name           (billing-api)
  package  name as a Python identifier     (billing_api)
  title    name in title case              (Billing Api)
  year     the current year

Templates are looked up in the config's `scaffold.templates_dir` first, then the built-ins.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

BUILTIN = Path(__file__).parent / "templates"
NAME_OK = re.compile(r"^[a-z0-9][a-z0-9-]*$")
VAR = re.compile(r"\{\{\s*(\w+)\s*\}\}")


class ScaffoldError(ValueError):
    pass


def template_dirs(cfg: dict[str, Any], root: Path) -> list[Path]:
    custom = cfg.get("scaffold", {}).get("templates_dir") or ""
    dirs = [(root / custom).resolve()] if custom else []
    return [d for d in dirs if d.is_dir()] + [BUILTIN]


def list_templates(cfg: dict[str, Any], root: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    for base in template_dirs(cfg, root):
        for t in sorted(base.iterdir()):
            meta = t / "template.json"
            if meta.exists() and t.name not in found:
                found[t.name] = json.loads(meta.read_text(encoding="utf-8")).get("description", "")
    return found


def _find(template: str, cfg: dict[str, Any], root: Path) -> Path:
    for base in template_dirs(cfg, root):
        if (base / template / "template.json").exists():
            return base / template
    raise ScaffoldError(f"unknown template '{template}' (have: {', '.join(list_templates(cfg, root))})")


def variables(name: str, meta: dict[str, Any], extra: dict[str, str]) -> dict[str, str]:
    out = {str(k): str(v) for k, v in (meta.get("variables") or {}).items()}
    out.update(
        name=name,
        package=name.replace("-", "_"),
        title=" ".join(w.capitalize() for w in name.split("-")),
        year=str(dt.date.today().year),
    )
    out.update(extra)
    return out


def render(text: str, values: dict[str, str]) -> str:
    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key not in values:
            raise ScaffoldError(f"template uses {{{{{key}}}}} but no value was given (pass --var {key}=...)")
        return values[key]

    return VAR.sub(sub, text)


def plan(template_dir: Path, dest: Path, values: dict[str, str]) -> list[tuple[Path, Path]]:
    pairs = []
    for src in sorted(template_dir.rglob("*.tmpl")):
        relpath = src.relative_to(template_dir).as_posix()[: -len(".tmpl")]
        for key, val in values.items():
            relpath = relpath.replace(f"__{key}__", val)
        pairs.append((src, dest / relpath))
    return pairs


def scaffold(
    template: str,
    name: str,
    root: Path,
    cfg: dict[str, Any],
    into: str = "",
    extra: dict[str, str] | None = None,
    dry_run: bool = False,
) -> list[str]:
    """Create root/into/name from the template; returns the created paths (relative to root)."""
    if not NAME_OK.match(name):
        raise ScaffoldError(f"project name '{name}' must be lower-case letters, digits and dashes")
    tdir = _find(template, cfg, root)
    meta = json.loads((tdir / "template.json").read_text(encoding="utf-8"))
    dest = (root / into / name).resolve()
    if dest.exists() and any(dest.iterdir()):
        raise ScaffoldError(f"{dest} already exists and is not empty")
    values = variables(name, meta, extra or {})
    pairs = plan(tdir, dest, values)
    rendered = [(out, render(src.read_text(encoding="utf-8"), values)) for src, out in pairs]
    created = []
    for out, text in rendered:
        created.append(out.relative_to(root.resolve()).as_posix())
        if dry_run:
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        if out.suffix == ".sh" or out.name == "run.sh":
            out.chmod(0o755)
    return created
