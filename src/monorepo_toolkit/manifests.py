"""Read the package manifests of a project: package.json, pyproject.toml, requirements*.txt, go.mod.

Parsing is deliberately forgiving (regex for TOML, since tomllib needs Python 3.11): the goal
is names and dependency lists, not a faithful model of each format.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .fsutil import read_text

NODE_DEP_KEYS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
_REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def norm_py(name: str) -> str:
    """PEP 503 normalisation: Foo_Bar.baz -> foo-bar-baz."""
    return re.sub(r"[-_.]+", "-", name).lower()


@dataclass
class Manifest:
    node_name: str | None = None
    node_version: str | None = None
    node_deps: dict[str, str] = field(default_factory=dict)  # name -> spec
    py_name: str | None = None
    py_deps: list[str] = field(default_factory=list)  # normalised names
    py_paths: list[str] = field(default_factory=list)  # "-e ../x" / "x @ file:../x" targets
    go_module: str | None = None
    go_requires: list[str] = field(default_factory=list)
    kinds: list[str] = field(default_factory=list)  # "node", "python", "go"


def _read_node(path: Path, m: Manifest) -> None:
    try:
        data = json.loads(read_text(path))
    except json.JSONDecodeError:
        return
    if not isinstance(data, dict):
        return
    m.kinds.append("node")
    m.node_name = data.get("name") if isinstance(data.get("name"), str) else None
    m.node_version = data.get("version") if isinstance(data.get("version"), str) else None
    for key in NODE_DEP_KEYS:
        deps = data.get(key)
        if isinstance(deps, dict):
            m.node_deps.update({str(k): str(v) for k, v in deps.items()})


def _add_requirement(line: str, m: Manifest) -> None:
    line = line.split("#", 1)[0].strip()
    if not line or line.startswith(("-r", "-c", "--")):
        return
    path_match = re.match(r"^(?:-e\s+)?(\.{1,2}/\S+)$", line) or re.search(r"@\s*file:(?://)?(\S+)", line)
    if path_match:
        m.py_paths.append(path_match.group(1))
        if not line.startswith(("-e", ".")):
            m.py_deps.append(norm_py(_REQ_NAME.match(line).group(1)))
        return
    if line.startswith("-e"):
        return
    name = _REQ_NAME.match(line)
    if name:
        m.py_deps.append(norm_py(name.group(1)))


def _read_pyproject(path: Path, m: Manifest) -> None:
    text = read_text(path)
    m.kinds.append("python")
    name = re.search(r'^\s*name\s*=\s*["\']([^"\']+)["\']', text, re.M)
    if name:
        m.py_name = norm_py(name.group(1))
    block = re.search(r"^\s*dependencies\s*=\s*\[(.*?)\]", text, re.M | re.S)
    if block:
        for item in re.findall(r'["\']([^"\']+)["\']', block.group(1)):
            _add_requirement(item, m)
    # Poetry: names under [tool.poetry.dependencies]
    poetry = re.search(r"^\[tool\.poetry\.dependencies\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
    if poetry:
        for dep in re.findall(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*=", poetry.group(1), re.M):
            if dep.lower() != "python":
                m.py_deps.append(norm_py(dep))


def _read_requirements(project: Path, m: Manifest) -> None:
    files = sorted(project.glob("requirements*.txt"))
    if files and "python" not in m.kinds:
        m.kinds.append("python")
    for req in files:
        for line in read_text(req).splitlines():
            _add_requirement(line, m)


def _read_go(path: Path, m: Manifest) -> None:
    text = read_text(path)
    m.kinds.append("go")
    mod = re.search(r"^module\s+(\S+)", text, re.M)
    m.go_module = mod.group(1) if mod else None
    m.go_requires = re.findall(r"^\s*(?:require\s+)?([\w./-]+\.[\w./-]+)\s+v[\w.+-]+", text, re.M)


def read_manifest(project: Path) -> Manifest:
    m = Manifest()
    if (project / "package.json").exists():
        _read_node(project / "package.json", m)
    if (project / "pyproject.toml").exists():
        _read_pyproject(project / "pyproject.toml", m)
    elif (project / "setup.py").exists():
        m.kinds.append("python")
    _read_requirements(project, m)
    if (project / "go.mod").exists():
        _read_go(project / "go.mod", m)
    m.py_deps = sorted(set(m.py_deps))
    return m
