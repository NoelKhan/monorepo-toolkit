"""Health per project: tests present, CI present, fresh (not stale), lockfile, README quality.

Every check returns a credit from 0 to 1, or None when it does not apply (a lockfile check on a
folder with no package manifest, freshness outside git). The health score is the weighted
mean of the checks that apply. Rules can be switched off or re-weighted in the config, and
`health.custom` adds layout-style rules (same shape as `score.rules`).
"""

from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Optional

from .discover import Project
from .fsutil import read_text, rel, walk_files
from .manifests import read_manifest
from .score import rule_fraction

TEST_FILE = re.compile(r"(^test_.*\.py$|_test\.py$|_test\.go$|\.(test|spec)\.[cm]?[jt]sx?$|Test\.java$|_spec\.rb$)")
NODE_LOCKS = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock", "npm-shrinkwrap.json")
PY_LOCKS = ("poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock", "requirements.lock")
CI_FILES = ("ci/run.sh", ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml", ".circleci/config.yml")
README_SECTIONS = re.compile(r"^#+\s*(install|setup|getting started|quick ?start|usage|run|how to)", re.I | re.M)

Check = Callable[["Context", Project], "tuple[Optional[float], str]"]


class Context:
    """What the checks share: the root, config, the current time and root CI workflow text."""

    def __init__(self, root: Path, cfg: dict[str, Any], now: float | None = None, use_git: bool = True):
        self.root = root
        self.cfg = cfg
        self.hcfg = cfg.get("health", {})
        self.now = now if now is not None else time.time()
        self.in_git = use_git and _is_git(root)
        wf = root / ".github" / "workflows"
        self.root_workflows = {p.name: read_text(p) for p in sorted(wf.glob("*.y*ml"))} if wf.is_dir() else {}
        self.root_locks = [n for n in NODE_LOCKS + PY_LOCKS if (root / n).exists()]


def _is_git(root: Path) -> bool:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return out.returncode == 0 and out.stdout.strip() == "true"


def last_commit(root: Path, path: Path) -> float | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%ct", "--", rel(path, root)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    stamp = out.stdout.strip()
    return float(stamp) if out.returncode == 0 and stamp.isdigit() else None


def check_tests(ctx: Context, p: Project) -> tuple[float | None, str]:
    files = [f for f in walk_files(p.path, limit=5000) if TEST_FILE.search(f.name)]
    if files:
        return 1.0, f"{len(files)} test file(s)"
    return 0.0, "no test files found"


def _makefile_targets(p: Project) -> set[str]:
    return set(re.findall(r"^([A-Za-z][\w-]*):", read_text(p.path / "Makefile"), re.M))


def check_ci(ctx: Context, p: Project) -> tuple[float | None, str]:
    own = [f for f in CI_FILES if (p.path / f).exists()]
    wf = p.path / ".github" / "workflows"
    if wf.is_dir() and any(wf.glob("*.y*ml")):
        own.append(".github/workflows")
    if own:
        return 1.0, "own CI: " + ", ".join(own)
    needle = re.compile(r"(^|[\s'\"/])" + re.escape(p.id) + r"(/|['\"\s]|$)", re.M)
    hits = [name for name, text in ctx.root_workflows.items() if needle.search(text)]
    if hits:
        return 1.0, "root workflow: " + ", ".join(hits)
    if _makefile_targets(p) & {"ci", "check"}:
        return 0.5, "Makefile ci/check target only"
    return 0.0, "no CI found"


def check_fresh(ctx: Context, p: Project) -> tuple[float | None, str]:
    if not ctx.in_git:
        return None, "not a git checkout"
    stamp = last_commit(ctx.root, p.path)
    if stamp is None:
        return 0.0, "never committed"
    days = int((ctx.now - stamp) // 86400)
    limit = int(ctx.hcfg.get("stale_days", 180))
    return (1.0 if days <= limit else 0.0), f"last commit {days} day(s) ago (stale after {limit})"


def _pinned(p: Project) -> bool:
    lines = []
    for req in p.path.glob("requirements*.txt"):
        lines += [ln.split("#")[0].strip() for ln in read_text(req).splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith(("-", "."))]
    return bool(lines) and all("==" in ln for ln in lines)


def check_lockfile(ctx: Context, p: Project) -> tuple[float | None, str]:
    m = read_manifest(p.path)
    if not m.kinds:
        return None, "no package manifest"
    missing = []
    if "node" in m.kinds and m.node_deps and not _has(p, ctx, NODE_LOCKS):
        missing.append("npm lockfile")
    if "python" in m.kinds and m.py_deps and not (_has(p, ctx, PY_LOCKS) or _pinned(p)):
        missing.append("Python lock or == pins")
    if "go" in m.kinds and m.go_requires and not (p.path / "go.sum").exists():
        missing.append("go.sum")
    if missing:
        return 0.0, "missing " + ", ".join(missing)
    return 1.0, "dependencies locked" if (m.node_deps or m.py_deps or m.go_requires) else "no dependencies"


def _has(p: Project, ctx: Context, names: tuple[str, ...]) -> bool:
    return any((p.path / n).exists() for n in names) or any(n in ctx.root_locks for n in names)


def check_readme(ctx: Context, p: Project) -> tuple[float | None, str]:
    readme = next(
        (p.path / n for n in ("README.md", "README.rst", "readme.md", "README") if (p.path / n).exists()), None
    )
    if readme is None:
        return 0.0, "no README"
    text = read_text(readme)
    words = len(re.findall(r"\w+", text))
    min_words = int(ctx.hcfg.get("readme_min_words", 80))
    checks = {
        f"{min_words}+ words": words >= min_words,
        "headings": bool(re.search(r"^#{1,3} ", text, re.M)),
        "code example": "```" in text,
        "setup/usage section": bool(README_SECTIONS.search(text)),
    }
    got = [k for k, ok in checks.items() if ok]
    miss = [k for k, ok in checks.items() if not ok]
    detail = f"{words} words" + (f"; missing {', '.join(miss)}" if miss else "")
    return len(got) / len(checks), detail


CHECKS: dict[str, Check] = {
    "tests": check_tests,
    "ci": check_ci,
    "fresh": check_fresh,
    "lockfile": check_lockfile,
    "readme": check_readme,
}


def _status(score: float, hcfg: dict[str, Any]) -> str:
    if score >= float(hcfg.get("healthy_at", 80)):
        return "healthy"
    return "warning" if score >= float(hcfg.get("warning_at", 50)) else "critical"


def project_health(ctx: Context, p: Project) -> dict[str, Any]:
    rules = ctx.hcfg.get("rules", {})
    results = {}
    for name, fn in CHECKS.items():
        rule = rules.get(name, {})
        if rule.get("enabled", True):
            credit, detail = fn(ctx, p)
            results[name] = {"credit": credit, "weight": float(rule.get("weight", 1)), "detail": detail}
    for rule in ctx.hcfg.get("custom", []):
        credit, missing = rule_fraction(p.path, rule)
        detail = "ok" if not missing else "missing " + ", ".join(missing)
        results[rule["name"]] = {"credit": credit, "weight": float(rule.get("weight", 1)), "detail": detail}
    applied = [r for r in results.values() if r["credit"] is not None]
    total = sum(r["weight"] for r in applied)
    score = round(100 * sum(r["weight"] * r["credit"] for r in applied) / total, 1) if total else 0.0
    return {"project": p.id, "score": score, "status": _status(score, ctx.hcfg), "checks": results}


def health_all(projects: list[Project], root: Path, cfg: dict[str, Any], **kw: Any) -> dict[str, Any]:
    ctx = Context(root, cfg, **kw)
    rows = sorted((project_health(ctx, p) for p in projects), key=lambda r: (r["score"], r["project"]))
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("healthy", "warning", "critical")}
    avg = round(sum(r["score"] for r in rows) / len(rows), 1) if rows else 0.0
    return {"projects": rows, "stats": {"projects": len(rows), "average": avg, **counts}, "git": ctx.in_git}
