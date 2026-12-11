"""API catalog: find HTTP and GraphQL endpoints in every project.

Sources, most reliable first:
  fastapi / flask   Python decorators, read with `ast` (router prefixes in the same file applied)
  express           `app.get('/x', ...)` / `router.post(...)` calls in .js/.ts files
  openapi           paths in openapi.json / swagger.json / openapi.yaml
  graphql           Query / Mutation / Subscription fields in .graphql / .gql files
  readme            `GET /path` lines in a README, only for projects with no code-level routes
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .discover import Project
from .fsutil import read_text, rel, walk_files

HTTP = ("get", "post", "put", "delete", "patch", "head", "options")
ROUTE_FACTORIES = {"APIRouter": "prefix", "Blueprint": "url_prefix"}
EXPRESS = re.compile(
    r"\b(?:app|router|server|\w+Router|\w+_router)\.(get|post|put|delete|patch|all)\(\s*['\"`](/[^'\"`]*)['\"`]"
)
README_ROUTE = re.compile(r"^\s*(?:[-*]\s*)?`?(GET|POST|PUT|DELETE|PATCH)\s+`?(/[^\s`|)]*)", re.M)
GQL_ROOT = re.compile(r"(?:extend\s+)?type\s+(Query|Mutation|Subscription)\s*\{(.*?)\}", re.S)


@dataclass
class Endpoint:
    project: str
    kind: str
    method: str
    path: str
    file: str
    line: int = 0
    summary: str = ""


def _const_str(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _kw(call: ast.Call, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _prefixes(tree: ast.AST) -> dict[str, str]:
    """`router = APIRouter(prefix="/v1")` and `bp = Blueprint(..., url_prefix="/x")` -> {"router": "/v1"}."""
    out: dict[str, str] = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)):
            continue
        func = node.value.func
        fname = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if fname in ROUTE_FACTORIES:
            prefix = _const_str(_kw(node.value, ROUTE_FACTORIES[fname])) or ""
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out[target.id] = prefix
    return out


def _methods_of(dec: ast.Call, attr: str) -> list[str]:
    if attr in HTTP:
        return [attr.upper()]
    methods = _kw(dec, "methods")
    if isinstance(methods, (ast.List, ast.Tuple, ast.Set)):
        found = [_const_str(m) for m in methods.elts]
        return [m.upper() for m in found if m] or ["GET"]
    return ["GET"]


def _python_routes(project: Project, path: Path, root: Path) -> list[Endpoint]:
    text = read_text(path)
    if "fastapi" not in text and "flask" not in text.lower():
        return []
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    kind = "fastapi" if "fastapi" in text else "flask"
    prefixes = _prefixes(tree)
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        doc = (ast.get_docstring(node) or "").strip().splitlines()
        for dec in node.decorator_list:
            if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
                continue
            attr = dec.func.attr
            route = _const_str(dec.args[0]) if dec.args else _const_str(_kw(dec, "path"))
            if route is None or attr not in HTTP + ("route", "api_route", "websocket"):
                continue
            owner = dec.func.value.id if isinstance(dec.func.value, ast.Name) else ""
            full = (prefixes.get(owner, "") + route) or "/"
            methods = ["WS"] if attr == "websocket" else _methods_of(dec, attr)
            for m in methods:
                out.append(Endpoint(project.id, kind, m, full, rel(path, root), dec.lineno, doc[0] if doc else ""))
    return out


def _express_routes(project: Project, path: Path, root: Path) -> list[Endpoint]:
    text = read_text(path)
    out = []
    for m in EXPRESS.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        out.append(Endpoint(project.id, "express", m.group(1).upper(), m.group(2), rel(path, root), line))
    return out


def _openapi_json(project: Project, path: Path, root: Path) -> list[Endpoint]:
    try:
        doc = json.loads(read_text(path))
    except json.JSONDecodeError:
        return []
    out = []
    paths = doc.get("paths", {}) if isinstance(doc, dict) else {}
    for route, ops in sorted(paths.items()):
        for method, op in sorted((ops or {}).items()):
            if method in HTTP:
                summary = op.get("summary", "") if isinstance(op, dict) else ""
                out.append(Endpoint(project.id, "openapi", method.upper(), route, rel(path, root), 0, summary))
    return out


def _openapi_yaml(project: Project, path: Path, root: Path) -> list[Endpoint]:
    text = read_text(path)
    block = re.search(r"^paths:\s*\n(.*?)(?=^\S|\Z)", text, re.M | re.S)
    out: list[Endpoint] = []
    if not block:
        return out
    route = None
    for line in block.group(1).splitlines():
        m = re.match(r"^  ['\"]?(/[^'\":]*)['\"]?:\s*$", line)
        if m:
            route = m.group(1)
            continue
        op = re.match(r"^    (get|post|put|delete|patch|head|options):", line)
        if op and route:
            out.append(Endpoint(project.id, "openapi", op.group(1).upper(), route, rel(path, root)))
    return out


def _graphql(project: Project, path: Path, root: Path) -> list[Endpoint]:
    text = re.sub(r"#.*", "", read_text(path))
    out = []
    for root_type, body in GQL_ROOT.findall(text):
        for field in re.findall(r"^\s*(\w+)\s*[(:]", body, re.M):
            out.append(Endpoint(project.id, "graphql", root_type.upper(), field, rel(path, root)))
    return out


def _readme_routes(project: Project, root: Path) -> list[Endpoint]:
    readme = project.path / "README.md"
    if not readme.exists():
        return []
    text = read_text(readme)
    out = []
    for m in README_ROUTE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        out.append(Endpoint(project.id, "readme", m.group(1), m.group(2).rstrip(".,"), rel(readme, root), line))
    return out


def _scanner_for(name: str):
    if name.endswith(".py"):
        return _python_routes
    if name.endswith((".js", ".ts", ".mjs", ".cjs")) and not name.endswith((".test.js", ".test.ts", ".d.ts")):
        return _express_routes
    if name in ("openapi.json", "swagger.json"):
        return _openapi_json
    if name in ("openapi.yaml", "openapi.yml", "swagger.yaml", "swagger.yml"):
        return _openapi_yaml
    if name.endswith((".graphql", ".gql")):
        return _graphql
    return None


def scan_project(project: Project, root: Path, include_readme: bool = True) -> list[Endpoint]:
    out: list[Endpoint] = []
    for path in walk_files(project.path):
        if "tests" in path.relative_to(project.path).parts:
            continue
        scanner = _scanner_for(path.name)
        if scanner:
            out.extend(scanner(project, path, root))
    if include_readme and not out:
        out = _readme_routes(project, root)
    seen = set()
    unique = []
    for ep in out:
        key = (ep.kind, ep.method, ep.path, ep.file)
        if key not in seen:
            seen.add(key)
            unique.append(ep)
    return sorted(unique, key=lambda x: (x.file, x.line, x.path, x.method))


def catalog(projects: list[Project], root: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    include_readme = cfg.get("apis", {}).get("include_readme", True)
    eps = [ep for p in projects for ep in scan_project(p, root, include_readme)]
    by_kind: dict[str, int] = {}
    services: dict[str, int] = {}
    for ep in eps:
        by_kind[ep.kind] = by_kind.get(ep.kind, 0) + 1
        services[ep.project] = services.get(ep.project, 0) + 1
    return {
        "endpoints": [asdict(ep) for ep in eps],
        "stats": {"endpoints": len(eps), "services": len(services), "by_kind": dict(sorted(by_kind.items()))},
        "services": dict(sorted(services.items())),
    }
