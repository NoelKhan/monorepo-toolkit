"""Text and HTML renderers for health, score and API results, and the one-page dashboard."""

from __future__ import annotations

import json
from typing import Any

from . import graph as G
from .htmlkit import cards, cell, e, page, table
from .render_graph import graph_section

CHECK_ORDER = ("tests", "ci", "fresh", "lockfile", "readme")


def _mark(credit: float | None) -> str:
    if credit is None:
        return "n/a"
    return "yes" if credit >= 1 else "no" if credit == 0 else f"{round(credit * 100)}%"


# ---------------------------------------------------------------- health


def _check_names(data: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for row in data["projects"]:
        names += [n for n in row["checks"] if n not in names]
    return sorted(names, key=lambda n: (CHECK_ORDER.index(n) if n in CHECK_ORDER else 99, n))


def health_text(data: dict[str, Any], markdown: bool = False) -> str:
    names = _check_names(data)
    st = data["stats"]
    head = (
        f"{st['projects']} projects, average health {st['average']}: "
        f"{st['healthy']} healthy, {st['warning']} warning, {st['critical']} critical"
    )
    rows = [["project", "score", "status"] + names]
    for r in data["projects"]:
        rows.append(
            [r["project"], f"{r['score']:.0f}", r["status"]]
            + [_mark(r["checks"].get(n, {}).get("credit")) for n in names]
        )
    return head + "\n\n" + _grid(rows, markdown)


def health_html_section(data: dict[str, Any]) -> str:
    names = _check_names(data)
    st = data["stats"]
    rows = []
    for r in data["projects"]:
        tds = [cell(r["project"]), cell(f"{r['score']:.0f}", "n", r["score"]), cell(r["status"], r["status"])]
        for n in names:
            c = r["checks"].get(n)
            if c is None:
                tds.append(cell("off", "muted"))
                continue
            cls = (
                "muted"
                if c["credit"] is None
                else "pass" if c["credit"] >= 1 else "fail" if c["credit"] == 0 else "warning"
            )
            tds.append(f'<td class="{cls}" title="{e(c["detail"])}">{e(_mark(c["credit"]))}</td>')
        rows.append(tds)
    note = "" if data.get("git") else '<p class="muted">Not a git checkout: freshness was not checked.</p>'
    return cards(
        [
            ("average health", st["average"]),
            ("healthy", st["healthy"]),
            ("warning", st["warning"]),
            ("critical", st["critical"]),
        ]
    ) + note + '<p><input type="search" placeholder="filter projects" data-filter="health"> ' '<span class="muted">hover a cell for detail, click a header to sort</span></p>' + table(
        "health", ["project", "score", "status"] + names, rows
    )


# ---------------------------------------------------------------- score


def score_text(data: dict[str, Any], markdown: bool = False) -> str:
    names = [r["name"] for r in data["rules"]]
    st = data["stats"]
    head = f"{st['projects']} projects, average layout score {st['average']}, {st['complete']} complete"
    if st["most_missed"]:
        head += "\nmost missed: " + ", ".join(f"{n} ({c})" for n, c in st["most_missed"])
    rows = [["project", "score"] + names]
    for r in data["projects"]:
        rows.append([r["project"], f"{r['score']:.0f}"] + [_mark(x["credit"]) for x in r["rules"]])
    return head + "\n\n" + _grid(rows, markdown)


def score_html_section(data: dict[str, Any]) -> str:
    names = [r["name"] for r in data["rules"]]
    st = data["stats"]
    rows = []
    for r in data["projects"]:
        tds = [cell(r["project"]), cell(f"{r['score']:.0f}", "n " + r["status"], r["score"])]
        for x in r["rules"]:
            cls = "pass" if x["credit"] >= 1 else "fail" if x["credit"] == 0 else "warning"
            tip = "missing " + ", ".join(x["missing"]) if x["missing"] else "ok"
            tds.append(f'<td class="{cls}" title="{e(tip)}">{e(_mark(x["credit"]))}</td>')
        rows.append(tds)
    missed = ", ".join(f"{n} ({c})" for n, c in st["most_missed"]) or "nothing"
    return (
        cards([("average score", st["average"]), ("complete", st["complete"]), ("projects", st["projects"])])
        + f'<p class="muted">Most often missing: {e(missed)}</p>'
        + '<p><input type="search" placeholder="filter projects" data-filter="score"></p>'
        + table("score", ["project", "score"] + names, rows)
    )


# ---------------------------------------------------------------- apis


def apis_text(data: dict[str, Any], markdown: bool = False) -> str:
    st = data["stats"]
    kinds = ", ".join(f"{k} {v}" for k, v in st["by_kind"].items()) or "none"
    head = f"{st['endpoints']} endpoints in {st['services']} projects ({kinds})"
    rows = [["project", "kind", "method", "path", "where"]]
    for ep in data["endpoints"]:
        where = ep["file"] + (f":{ep['line']}" if ep["line"] else "")
        rows.append([ep["project"], ep["kind"], ep["method"], ep["path"], where])
    return head + "\n\n" + _grid(rows, markdown)


def apis_html_section(data: dict[str, Any]) -> str:
    st = data["stats"]
    rows = []
    for ep in data["endpoints"]:
        where = ep["file"] + (f":{ep['line']}" if ep["line"] else "")
        rows.append(
            [
                cell(ep["project"]),
                cell(ep["kind"]),
                cell(f'<span class="m {e(ep["method"])}">{e(ep["method"])}</span>', raw=True, sort=ep["method"]),
                cell(f"<code>{e(ep['path'])}</code>", raw=True, sort=ep["path"]),
                cell(ep["summary"], "muted"),
                cell(where, "muted"),
            ]
        )
    by_kind = [(k, v) for k, v in st["by_kind"].items()]
    return (
        cards([("endpoints", st["endpoints"]), ("services", st["services"])] + by_kind)
        + '<p><input type="search" placeholder="filter endpoints" data-filter="apis"></p>'
        + table("apis", ["project", "kind", "method", "path", "summary", "where"], rows)
    )


# ---------------------------------------------------------------- shared


def _grid(rows: list[list[str]], markdown: bool) -> str:
    if markdown:
        out = ["| " + " | ".join(rows[0]) + " |", "|" + "|".join("---" for _ in rows[0]) + "|"]
        out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
        return "\n".join(out) + "\n"
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows) + "\n"


def to_json(data: Any) -> str:
    return json.dumps(data, indent=2) + "\n"


def dashboard(title: str, g: G.Graph, health: dict, score: dict, apis: dict, generated: str) -> str:
    """One self-contained page: summary cards, then graph, health, layout and API sections."""
    hs, ss, gs = health["stats"], score["stats"], G.to_dict(g)["stats"]
    body = (
        f"<h1>{e(title)}</h1><p class='muted'>Generated {e(generated)} by monorepo-toolkit.</p>"
        '<nav><a href="#graph">Graph</a><a href="#health">Health</a><a href="#score">Layout</a>'
        '<a href="#apis">APIs</a></nav>'
        + cards(
            [
                ("projects", gs["projects"]),
                ("average health", hs["average"]),
                ("critical", hs["critical"]),
                ("layout score", ss["average"]),
                ("dependencies", gs["edges"]),
                ("cycles", gs["cycles"]),
                ("endpoints", apis["stats"]["endpoints"]),
            ]
        )
        + '<h2 id="graph">Dependency graph</h2>'
        + graph_section(g)
        + '<h2 id="health">Health</h2>'
        + health_html_section(health)
        + '<h2 id="score">Layout score</h2>'
        + score_html_section(score)
        + '<h2 id="apis">API catalog</h2>'
        + apis_html_section(apis)
    )
    return page(title, body)


def standalone(title: str, section: str) -> str:
    return page(title, f"<h1>{e(title)}</h1>{section}")
