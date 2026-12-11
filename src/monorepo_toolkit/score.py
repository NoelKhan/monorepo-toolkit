"""Layout score: how closely each project matches a standard layout described in the config.

A rule is one of:
  {"name": "README", "any": ["README.md", "README.rst"], "weight": 20}
      full credit when any path exists. A trailing "/" means "must be a folder".
  {"name": "tiers", "all": ["01-beginner/", "02-intermediate/"], "weight": 30}
      partial credit: the share of paths that exist.
  {"name": "verify script", "glob": "verify_*.py", "weight": 15}
      full credit when the glob matches anything ("**/" globs search below the project).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .discover import Project


def _exists(base: Path, pattern: str) -> bool:
    want_dir = pattern.endswith("/")
    clean = pattern.rstrip("/")
    if any(ch in clean for ch in "*?["):
        return any((p.is_dir() if want_dir else True) for p in base.glob(clean))
    target = base / clean
    return target.is_dir() if want_dir else target.exists()


def rule_fraction(base: Path, rule: dict[str, Any]) -> tuple[float, list[str]]:
    """(credit 0..1, the paths that were missing)."""
    if "all" in rule:
        paths = list(rule["all"])
        missing = [p for p in paths if not _exists(base, p)]
        return (len(paths) - len(missing)) / max(1, len(paths)), missing
    paths = list(rule.get("any", [])) + ([rule["glob"]] if "glob" in rule else [])
    hit = any(_exists(base, p) for p in paths)
    return (1.0 if hit else 0.0), ([] if hit else paths)


def score_project(project: Project, rules: list[dict[str, Any]]) -> dict[str, Any]:
    total = sum(float(r.get("weight", 1)) for r in rules) or 1.0
    points = 0.0
    results = []
    for rule in rules:
        weight = float(rule.get("weight", 1))
        frac, missing = rule_fraction(project.path, rule)
        points += weight * frac
        results.append({"name": rule["name"], "credit": round(frac, 3), "weight": weight, "missing": missing})
    return {"project": project.id, "score": round(100 * points / total, 1), "rules": results}


def score_all(projects: list[Project], cfg: dict[str, Any]) -> dict[str, Any]:
    scfg = cfg.get("score", {})
    rules = scfg.get("rules", [])
    complete_at = float(scfg.get("complete_at", 80))
    rows = [score_project(p, rules) for p in projects]
    for row in rows:
        row["status"] = "complete" if row["score"] >= complete_at else "partial" if row["score"] >= 50 else "low"
    rows.sort(key=lambda r: (-r["score"], r["project"]))
    avg = round(sum(r["score"] for r in rows) / len(rows), 1) if rows else 0.0
    gaps: dict[str, int] = {}
    for row in rows:
        for res in row["rules"]:
            if res["credit"] < 1:
                gaps[res["name"]] = gaps.get(res["name"], 0) + 1
    return {
        "projects": rows,
        "rules": [{"name": r["name"], "weight": r.get("weight", 1)} for r in rules],
        "stats": {
            "projects": len(rows),
            "average": avg,
            "complete": sum(1 for r in rows if r["status"] == "complete"),
            "most_missed": sorted(gaps.items(), key=lambda kv: (-kv[1], kv[0]))[:5],
        },
    }
