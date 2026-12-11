"""Render a dependency graph as JSON, Graphviz DOT, Mermaid, an inline SVG or a full HTML page."""

from __future__ import annotations

import json
import re

from . import graph as G
from .htmlkit import cards, e, page

KIND_STYLE = {"import": "dashed", "path": "bold"}


def _cycle_edges(g: G.Graph) -> set[tuple[str, str]]:
    members = {n: i for i, c in enumerate(G.cycles(g)) for n in c}
    return {(s, d) for (s, d) in g.edges if s in members and members.get(d) == members[s]}


def to_json(g: G.Graph) -> str:
    return json.dumps(G.to_dict(g), indent=2) + "\n"


def to_dot(g: G.Graph, include_isolated: bool = True) -> str:
    cyc = _cycle_edges(g)
    keep = _visible(g, include_isolated)
    lines = ["digraph monorepo {", "  rankdir=BT;", '  node [shape=box, style="rounded", fontname="Helvetica"];']
    for n in keep:
        lines.append(f'  "{n}";')
    for (s, d), kinds in sorted(g.edges.items()):
        attrs = [f'label="{",".join(sorted(kinds))}"']
        style = next((KIND_STYLE[k] for k in sorted(kinds) if k in KIND_STYLE), None)
        if style:
            attrs.append(f"style={style}")
        if (s, d) in cyc:
            attrs.append("color=red")
        lines.append(f'  "{s}" -> "{d}" [{", ".join(attrs)}];')
    lines.append("}")
    return "\n".join(lines) + "\n"


def _mid(node: str) -> str:
    return "n_" + re.sub(r"[^A-Za-z0-9_]", "_", node)


def to_mermaid(g: G.Graph, include_isolated: bool = True) -> str:
    lines = ["graph BT"]
    for n in _visible(g, include_isolated):
        lines.append(f'  {_mid(n)}["{n}"]')
    cyc = _cycle_edges(g)
    red = []
    for i, ((s, d), kinds) in enumerate(sorted(g.edges.items())):
        arrow = "-.->" if kinds == {"import"} else "-->"
        lines.append(f"  {_mid(s)} {arrow}|{','.join(sorted(kinds))}| {_mid(d)}")
        if (s, d) in cyc:
            red.append(str(i))
    if red:
        lines.append(f"  linkStyle {','.join(red)} stroke:#c0392b,stroke-width:2px")
    return "\n".join(lines) + "\n"


def _visible(g: G.Graph, include_isolated: bool) -> list[str]:
    if include_isolated:
        return list(g.nodes)
    linked = {n for edge in g.edges for n in edge}
    return [n for n in g.nodes if n in linked]


def _positions(g: G.Graph, nodes: list[str]) -> tuple[dict[str, tuple[int, int]], int, int]:
    """Layered layout: dependencies at the bottom, rows ordered by the mean x of their dependencies."""
    lv = G.layers(g)
    rows: dict[int, list[str]] = {}
    for n in nodes:
        rows.setdefault(lv[n], []).append(n)
    w_box, gap_x, gap_y = 170, 48, 80
    pos: dict[str, tuple[int, int]] = {}
    top = max(rows, default=0)
    width = max((len(r) for r in rows.values()), default=1) * (w_box + gap_x) + gap_x
    for level in sorted(rows):
        row = rows[level]
        if level:
            row.sort(key=lambda n: sum(pos[d][0] for d in g.deps(n) if d in pos) / max(1, len(g.deps(n))))
        offset = (width - len(row) * (w_box + gap_x)) // 2
        for i, n in enumerate(row):
            pos[n] = (offset + gap_x + i * (w_box + gap_x), 40 + (top - level) * gap_y)
    return pos, width, 30 + (top + 1) * gap_y


def _edge_path(x1: int, y1: int, x2: int, y2: int) -> str:
    """Bottom-to-top curve between rows; side-to-side arcs within a row (rightward below, leftward above)."""
    if y1 != y2:
        return f"M{x1 + 85},{y1 + 30} C{x1 + 85},{y1 + 60} {x2 + 85},{y2 - 30} {x2 + 85},{y2}"
    right = x2 > x1
    sx, ex = (x1 + 170, x2) if right else (x1, x2 + 170)
    sy, bend = (y1 + 22, 34) if right else (y1 + 8, -34)
    return f"M{sx},{sy} C{sx + (20 if right else -20)},{sy + bend} {ex + (-20 if right else 20)},{sy + bend} {ex},{sy}"


def to_svg(g: G.Graph) -> str:
    nodes = _visible(g, include_isolated=False)
    if not nodes:
        return '<p class="muted">No dependencies between projects were found.</p>'
    pos, width, height = _positions(g, nodes)
    cyc = _cycle_edges(g)
    in_cycle = {n for c in G.cycles(g) for n in c}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="#888"/></marker></defs>',
    ]
    for (s, d), kinds in sorted(g.edges.items()):
        (x1, y1), (x2, y2) = pos[s], pos[d]
        cls = "e ec" if (s, d) in cyc else "e"
        dash = ' stroke-dasharray="4 3"' if kinds == {"import"} else ""
        parts.append(
            f'<path class="{cls}"{dash} marker-end="url(#ah)" d="{_edge_path(x1, y1, x2, y2)}">'
            f'<title>{e(s)} -> {e(d)} ({e(",".join(sorted(kinds)))})</title></path>'
        )
    for n in nodes:
        x, y = pos[n]
        cls = "nb cyc" if n in in_cycle else "nb"
        label = n if len(n) <= 24 else "…" + n[-23:]
        parts.append(
            f'<g><title>{e(n)}</title><rect class="{cls}" x="{x}" y="{y}" width="170" height="30" rx="7"/>'
            f'<text x="{x + 85}" y="{y + 19}" text-anchor="middle">{e(label)}</text></g>'
        )
    parts.append("</svg>")
    return "".join(parts)


def graph_section(g: G.Graph) -> str:
    data = G.to_dict(g)
    st = data["stats"]
    isolated = [n for n in g.nodes if not g.deps(n) and not g.dependents(n)]
    cyc = "".join(f"<li>{e(' -> '.join(c + [c[0]]))}</li>" for c in data["cycles"])
    chips = "".join(f'<span class="chip">{e(n)}</span>' for n in isolated)
    return (
        cards(
            [
                ("projects", st["projects"]),
                ("edges", st["edges"]),
                ("cycles", st["cycles"]),
                ("isolated", st["isolated"]),
                ("layers", st["max_layer"] + 1),
            ]
        )
        + f'<div class="svgwrap">{to_svg(g)}</div>'
        + (f"<h3>Cycles</h3><ul>{cyc}</ul>" if cyc else "")
        + (f"<h3>No internal dependencies ({len(isolated)})</h3><div>{chips}</div>" if isolated else "")
    )


def to_html(g: G.Graph, title: str = "Dependency graph") -> str:
    return page(title, f"<h1>{e(title)}</h1>" + graph_section(g))


RENDERERS = {"json": to_json, "dot": to_dot, "mermaid": to_mermaid, "html": to_html}
