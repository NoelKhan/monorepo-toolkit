"""`mrt`: the monorepo-toolkit command line.

  mrt projects                     list the projects it found
  mrt graph   [--format ...]       dependency graph (text, json, dot, mermaid, html)
  mrt apis    [--format ...]       API catalog
  mrt health  [--format ...]       health per project
  mrt score   [--format ...]       layout score against config rules
  mrt scaffold TEMPLATE NAME       new project from a template
  mrt report  [--out FILE]         one self-contained HTML dashboard

Exit codes: 0 ok, 1 a --fail-* gate tripped, 2 bad usage or config.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from pathlib import Path
from typing import Any, Callable

from . import __version__, apis, health, report, scaffold, score
from . import graph as G
from . import render_graph as RG
from .config import ConfigError, load
from .discover import discover

TEXT_FORMATS = ["text", "md", "json", "html"]


def _common(p: argparse.ArgumentParser, formats: list[str] | None = None) -> None:
    p.add_argument("--root", default=".", help="monorepo root (default: current folder)")
    p.add_argument("--config", help="JSON config (default: <root>/monorepo-toolkit.json if present)")
    p.add_argument("--out", help="write to this file instead of stdout")
    if formats:
        p.add_argument("--format", "-f", choices=formats, default=formats[0])


def _time_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--now", help="pretend today is YYYY-MM-DD (reproducible freshness)")
    p.add_argument("--no-git", action="store_true", help="skip git: freshness becomes n/a")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="mrt", description="Graph, APIs, health, layout score and scaffolding for any monorepo."
    )
    ap.add_argument("--version", action="version", version=f"mrt {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    _common(sub.add_parser("projects", help="list discovered projects"))

    p = sub.add_parser("graph", help="project dependency graph")
    _common(p, ["text", "json", "dot", "mermaid", "html"])
    p.add_argument("--impact", metavar="PROJECT", help="show what depends on PROJECT, directly or not")
    p.add_argument("--hide-isolated", action="store_true", help="leave out projects with no edges (dot/mermaid)")
    p.add_argument("--fail-on-cycle", action="store_true", help="exit 1 when there is a dependency cycle")

    _common(sub.add_parser("apis", help="catalog HTTP and GraphQL endpoints"), TEXT_FORMATS)

    p = sub.add_parser("health", help="health checks per project")
    _common(p, TEXT_FORMATS)
    _time_args(p)
    p.add_argument("--fail-under", type=float, metavar="N", help="exit 1 when any project scores below N")

    p = sub.add_parser("score", help="score projects against layout rules")
    _common(p, TEXT_FORMATS)
    p.add_argument("--fail-under", type=float, metavar="N", help="exit 1 when any project scores below N")

    p = sub.add_parser("scaffold", help="create a project from a template")
    p.add_argument("template", nargs="?", help="template name (see --list)")
    p.add_argument("name", nargs="?", help="new project folder name, e.g. billing-api")
    p.add_argument("--root", default=".")
    p.add_argument("--config")
    p.add_argument("--into", default="", help="parent folder under the root, e.g. packages")
    p.add_argument("--var", action="append", default=[], metavar="KEY=VALUE", help="template variable (repeatable)")
    p.add_argument("--list", action="store_true", help="list templates")
    p.add_argument("--dry-run", action="store_true", help="print what would be created")

    p = sub.add_parser("report", help="one self-contained HTML dashboard")
    _common(p)
    _time_args(p)
    p.add_argument("--title", default="", help="page title (default: '<root folder> monorepo report')")
    p.add_argument("--generated", help="timestamp to print (default: now); fix it for reproducible output")
    return ap


def _emit(text: str, out: str | None) -> None:
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text, encoding="utf-8")
        print(f"wrote {out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def _now(args: argparse.Namespace) -> dict[str, Any]:
    kw: dict[str, Any] = {"use_git": not args.no_git}
    if args.now:
        kw["now"] = dt.datetime.strptime(args.now, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
    return kw


def _render(fmt: str, data: dict, text_fn: Callable, html_fn: Callable, title: str) -> str:
    if fmt == "json":
        return report.to_json(data)
    if fmt == "html":
        return report.standalone(title, html_fn(data))
    return text_fn(data, markdown=fmt == "md")


def cmd_projects(args, root, cfg, projects) -> int:
    _emit("".join(p.id + "\n" for p in projects), args.out)
    return 0


def cmd_graph(args, root, cfg, projects) -> int:
    g = G.build(projects, cfg)
    if args.impact:
        if args.impact not in g.nodes:
            print(f"mrt: unknown project '{args.impact}'", file=sys.stderr)
            return 2
        _emit(report.to_json(G.impact(g, args.impact)), args.out)
    elif args.format == "text":
        _emit(_graph_text(g), args.out)
    elif args.format in ("dot", "mermaid"):
        _emit(RG.RENDERERS[args.format](g, include_isolated=not args.hide_isolated), args.out)
    else:
        _emit(RG.RENDERERS[args.format](g), args.out)
    return 1 if args.fail_on_cycle and G.cycles(g) else 0


def _graph_text(g: G.Graph) -> str:
    d = G.to_dict(g)
    st = d["stats"]
    lines = [
        f"{st['projects']} projects, {st['edges']} dependencies, {st['cycles']} cycle(s), {st['isolated']} isolated"
    ]
    for p in d["projects"]:
        if p["depends_on"] or p["dependents"]:
            lines.append(f"  [{p['layer']}] {p['id']} -> {', '.join(p['depends_on']) or '-'}")
    for c in d["cycles"]:
        lines.append("  cycle: " + " -> ".join(c + [c[0]]))
    return "\n".join(lines) + "\n"


def cmd_apis(args, root, cfg, projects) -> int:
    data = apis.catalog(projects, root, cfg)
    _emit(_render(args.format, data, report.apis_text, report.apis_html_section, "API catalog"), args.out)
    return 0


def cmd_health(args, root, cfg, projects) -> int:
    data = health.health_all(projects, root, cfg, **_now(args))
    _emit(_render(args.format, data, report.health_text, report.health_html_section, "Project health"), args.out)
    return _gate(data, args.fail_under)


def cmd_score(args, root, cfg, projects) -> int:
    data = score.score_all(projects, cfg)
    _emit(_render(args.format, data, report.score_text, report.score_html_section, "Layout score"), args.out)
    return _gate(data, args.fail_under)


def _gate(data: dict, floor: float | None) -> int:
    if floor is None:
        return 0
    low = [r["project"] for r in data["projects"] if r["score"] < floor]
    if low:
        print(f"mrt: {len(low)} project(s) below {floor:g}: {', '.join(low)}", file=sys.stderr)
        return 1
    return 0


def cmd_report(args, root, cfg, projects) -> int:
    g = G.build(projects, cfg)
    h = health.health_all(projects, root, cfg, **_now(args))
    s = score.score_all(projects, cfg)
    a = apis.catalog(projects, root, cfg)
    generated = args.generated or dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    title = args.title or f"{root.name} monorepo report"
    _emit(report.dashboard(title, g, h, s, a, generated), args.out or "monorepo-report.html")
    return 0


def cmd_scaffold(args, root, cfg) -> int:
    if args.list or not args.template:
        for name, desc in scaffold.list_templates(cfg, root).items():
            print(f"{name:18} {desc}")
        return 0
    if not args.name:
        print("mrt scaffold: give a project name after the template", file=sys.stderr)
        return 2
    extra = dict(v.split("=", 1) for v in args.var if "=" in v)
    created = scaffold.scaffold(args.template, args.name, root, cfg, args.into, extra, args.dry_run)
    verb = "would create" if args.dry_run else "created"
    print(f"{verb} {len(created)} files:")
    for path in created:
        print("  " + path)
    return 0


COMMANDS = {
    "projects": cmd_projects,
    "graph": cmd_graph,
    "apis": cmd_apis,
    "health": cmd_health,
    "score": cmd_score,
    "report": cmd_report,
}


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"mrt: no such folder: {args.root}", file=sys.stderr)
        return 2
    try:
        cfg = load(root, args.config)
        if args.cmd == "scaffold":
            return cmd_scaffold(args, root, cfg)
        return COMMANDS[args.cmd](args, root, cfg, discover(root, cfg))
    except (ConfigError, scaffold.ScaffoldError) as exc:
        print(f"mrt: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:  # `mrt ... | head` closed the pipe early: not an error worth a traceback
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
