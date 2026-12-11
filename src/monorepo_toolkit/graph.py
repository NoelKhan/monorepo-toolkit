"""Project dependency graph: edges from manifests and Python imports, then cycles, layers and impact.

An edge A -> B means "A depends on B". Each edge records the evidence kinds that produced
it: `npm` (package.json dependency), `pip` (pyproject/requirements), `path` (a file:/-e path
dependency), `go` (go.mod require) and `import` (a Python import of B's package).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .discover import Project
from .fsutil import read_text, walk_files
from .manifests import Manifest, norm_py, read_manifest


@dataclass
class Graph:
    nodes: list[str]
    edges: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    meta: dict[str, dict[str, Any]] = field(default_factory=dict)

    def add(self, src: str, dst: str, kind: str) -> None:
        if src != dst:
            self.edges.setdefault((src, dst), set()).add(kind)

    def deps(self, node: str) -> list[str]:
        return sorted(d for (s, d) in self.edges if s == node)

    def dependents(self, node: str) -> list[str]:
        return sorted(s for (s, d) in self.edges if d == node)


def _python_packages(path: Path) -> set[str]:
    names = {path.name.replace("-", "_").lower()}
    for base in (path, path / "src"):
        if base.is_dir():
            for child in base.iterdir():
                if child.is_dir() and (child / "__init__.py").exists():
                    names.add(child.name.lower())
    return names


def _imports(path: Path, limit: int = 2000) -> set[str]:
    found: set[str] = set()
    for py in walk_files(path, (".py",), limit=limit):
        try:
            tree = ast.parse(read_text(py), filename=str(py))
        except (SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(alias.name.split(".")[0].lower() for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                found.add(node.module.split(".")[0].lower())
    return found


class _Index:
    """Lookup tables from package names, module names and paths to project ids."""

    def __init__(self, projects: list[Project], manifests: dict[str, Manifest], ignore: set[str]):
        self.node: dict[str, str] = {}
        self.py: dict[str, str] = {}
        self.go: dict[str, str] = {}
        self.paths = {p.path.resolve(): p.id for p in projects}
        owners: dict[str, set[str]] = {}
        for p in projects:
            m = manifests[p.id]
            if m.node_name:
                self.node[m.node_name] = p.id
            self.py[norm_py(p.path.name)] = p.id
            if m.py_name:
                self.py[m.py_name] = p.id
            if m.go_module:
                self.go[m.go_module] = p.id
            for mod in _python_packages(p.path):
                owners.setdefault(mod, set()).add(p.id)
        # A module name links projects only when exactly one project owns it.
        self.modules = {mod: next(iter(ids)) for mod, ids in owners.items() if len(ids) == 1 and mod not in ignore}

    def by_path(self, base: Path, target: str) -> str | None:
        resolved = (base / target).resolve()
        for path, pid in self.paths.items():
            if resolved == path or path in resolved.parents:
                return pid
        return None


def _node_edges(g: Graph, p: Project, m: Manifest, idx: _Index) -> None:
    for name, spec in m.node_deps.items():
        if name in idx.node:
            g.add(p.id, idx.node[name], "npm")
        elif spec.startswith(("file:", "link:")):
            target = idx.by_path(p.path, spec.split(":", 1)[1])
            if target:
                g.add(p.id, target, "path")


def _py_edges(g: Graph, p: Project, m: Manifest, idx: _Index, imports: bool) -> None:
    for dep in m.py_deps:
        if dep in idx.py:
            g.add(p.id, idx.py[dep], "pip")
    for target in m.py_paths:
        pid = idx.by_path(p.path, target)
        if pid:
            g.add(p.id, pid, "path")
    if imports:
        for mod in _imports(p.path):
            if mod in idx.modules:
                g.add(p.id, idx.modules[mod], "import")


def _go_edges(g: Graph, p: Project, m: Manifest, idx: _Index) -> None:
    for req in m.go_requires:
        if req in idx.go:
            g.add(p.id, idx.go[req], "go")


def build(projects: list[Project], cfg: dict[str, Any]) -> Graph:
    gcfg = cfg.get("graph", {})
    ignore = {s.lower() for s in gcfg.get("ignore_imports", [])}
    scan_imports = gcfg.get("imports", True)
    manifests = {p.id: read_manifest(p.path) for p in projects}
    idx = _Index(projects, manifests, ignore)
    g = Graph(nodes=[p.id for p in projects])
    for p in projects:
        m = manifests[p.id]
        g.meta[p.id] = {"kinds": m.kinds, "version": m.node_version, "package": m.node_name or m.py_name}
        _node_edges(g, p, m, idx)
        _py_edges(g, p, m, idx, scan_imports)
        _go_edges(g, p, m, idx)
    return g


# ---------------------------------------------------------------- analysis


class _Tarjan:
    """Tarjan's strongly connected components, iterative so deep graphs don't hit the recursion limit."""

    def __init__(self, g: Graph):
        self.adj = {n: g.deps(n) for n in g.nodes}
        self.index: dict[str, int] = {}
        self.low: dict[str, int] = {}
        self.on_stack: set[str] = set()
        self.stack: list[str] = []
        self.out: list[list[str]] = []

    def run(self, nodes: list[str]) -> list[list[str]]:
        for start in nodes:
            if start not in self.index:
                self._visit(start)
        return self.out

    def _enter(self, node: str) -> None:
        self.index[node] = self.low[node] = len(self.index)
        self.stack.append(node)
        self.on_stack.add(node)

    def _next_child(self, node: str, i: int) -> tuple[int, str | None]:
        """Advance past visited children (updating low); return (next position, unvisited child or None)."""
        children = self.adj[node]
        while i < len(children):
            nxt = children[i]
            i += 1
            if nxt not in self.index:
                return i, nxt
            if nxt in self.on_stack:
                self.low[node] = min(self.low[node], self.index[nxt])
        return i, None

    def _close(self, node: str) -> None:
        if self.low[node] != self.index[node]:
            return
        comp = []
        while True:
            w = self.stack.pop()
            self.on_stack.discard(w)
            comp.append(w)
            if w == node:
                break
        self.out.append(sorted(comp))

    def _visit(self, start: str) -> None:
        self._enter(start)
        work = [(start, 0)]
        while work:
            node, i = work.pop()
            i, child = self._next_child(node, i)
            if child is not None:
                work.append((node, i))
                self._enter(child)
                work.append((child, 0))
                continue
            self._close(node)
            if work:
                parent = work[-1][0]
                self.low[parent] = min(self.low[parent], self.low[node])


def strongly_connected(g: Graph) -> list[list[str]]:
    """Components in reverse topological order: each comes after every component it depends on."""
    return _Tarjan(g).run(g.nodes)


def cycles(g: Graph) -> list[list[str]]:
    return sorted(c for c in strongly_connected(g) if len(c) > 1)


def layers(g: Graph) -> dict[str, int]:
    """Layer 0 = depends on nothing inside the repo; each node sits one above its highest dependency.

    Members of a cycle share a layer.
    """
    comp_of: dict[str, tuple] = {}
    level: dict[tuple, int] = {}
    # Tarjan emits a component only after every component it depends on.
    for comp in strongly_connected(g):
        key = tuple(comp)
        for n in comp:
            comp_of[n] = key
        deps = {comp_of[d] for n in comp for d in g.deps(n)} - {key}
        level[key] = 1 + max((level[d] for d in deps), default=-1)
    return {n: level[comp_of[n]] for n in g.nodes}


def downstream(g: Graph, node: str) -> list[str]:
    """Every project that depends on `node`, directly or through others: what a change can break."""
    seen: set[str] = set()
    todo = [node]
    while todo:
        cur = todo.pop()
        for dep in g.dependents(cur):
            if dep not in seen and dep != node:
                seen.add(dep)
                todo.append(dep)
    return sorted(seen)


def impact(g: Graph, node: str) -> dict[str, Any]:
    down = downstream(g, node)
    risk = "high" if len(down) > 10 else "medium" if len(down) > 3 else "low"
    return {
        "project": node,
        "direct_dependencies": g.deps(node),
        "direct_dependents": g.dependents(node),
        "downstream": down,
        "impact_score": len(down),
        "risk": risk,
    }


def to_dict(g: Graph) -> dict[str, Any]:
    lv = layers(g)
    return {
        "projects": [
            {
                "id": n,
                "layer": lv[n],
                "depends_on": g.deps(n),
                "dependents": g.dependents(n),
                "downstream_count": len(downstream(g, n)),
                **g.meta.get(n, {}),
            }
            for n in g.nodes
        ],
        "edges": [{"from": s, "to": d, "kinds": sorted(k)} for (s, d), k in sorted(g.edges.items())],
        "cycles": cycles(g),
        "stats": {
            "projects": len(g.nodes),
            "edges": len(g.edges),
            "cycles": len(cycles(g)),
            "isolated": sum(1 for n in g.nodes if not g.deps(n) and not g.dependents(n)),
            "max_layer": max(lv.values(), default=0),
        },
    }
