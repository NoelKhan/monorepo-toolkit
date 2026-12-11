"""Shared bits for the self-contained HTML outputs: escaping, one stylesheet, a page shell."""

from __future__ import annotations

from html import escape

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1d1d1f;--muted:#6b6b70;--line:#e2e2e0;--accent:#2f6fde;
--ok:#1f8a4c;--warn:#b7791f;--bad:#c0392b;--chip:#eef2fb}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--card:#1d1d20;--ink:#ececef;--muted:#9a9aa2;
--line:#2e2e33;--accent:#6c9cff;--ok:#4cc47f;--warn:#e0a84a;--bad:#ef6b5c;--chip:#232a3a}}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
background:var(--bg);color:var(--ink)}main{max-width:1180px;margin:0 auto;padding:24px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 10px}.muted{color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:16px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.card .v{font-size:26px;font-weight:650}.card .k{color:var(--muted);font-size:12px;text-transform:uppercase}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;
overflow:hidden}th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;color:var(--muted);text-transform:uppercase;cursor:pointer;user-select:none;white-space:nowrap}
tr:last-child td{border-bottom:0}td.n{text-align:right;font-variant-numeric:tabular-nums}
.pill{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600}
.healthy,.complete,.pass{color:var(--ok)}.warning,.partial{color:var(--warn)}.critical,.fail,.low{color:var(--bad)}
.chip{display:inline-block;background:var(--chip);border-radius:6px;padding:1px 7px;margin:2px;font-size:12px}
.m{font:600 11px ui-monospace,Menlo,monospace;padding:1px 6px;border-radius:4px;color:#fff;background:#777}
.m.GET{background:#2f6fde}.m.POST{background:#1f8a4c}.m.PUT,.m.PATCH{background:#b7791f}.m.DELETE{background:#c0392b}
.svgwrap{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:auto;padding:8px}
svg text{fill:var(--ink);font:12px -apple-system,sans-serif}svg .nb{fill:var(--card);stroke:var(--accent)}
svg .cyc{stroke:var(--bad)}svg .e{stroke:var(--muted);fill:none}svg .ec{stroke:var(--bad)}
nav a{color:var(--accent);margin-right:14px;text-decoration:none}input[type=search]{padding:6px 10px;
border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);width:260px}
code{font:12px ui-monospace,Menlo,monospace}
"""

# Click a header to sort; type in a search box with data-filter="<table id>" to filter rows.
JS = """
document.querySelectorAll('table.sort').forEach(function(t){t.querySelectorAll('th').forEach(function(th,i){
th.onclick=function(){var b=t.tBodies[0],r=[].slice.call(b.rows),d=th.dataset.d==='a'?'d':'a';th.dataset.d=d;
r.sort(function(x,y){var p=x.cells[i].dataset.s||x.cells[i].textContent,q=y.cells[i].dataset.s||y.cells[i].textContent,
a=parseFloat(p),c=parseFloat(q),v=(!isNaN(a)&&!isNaN(c))?a-c:p.localeCompare(q);return d==='a'?v:-v});
r.forEach(function(e){b.appendChild(e)})}})});
document.querySelectorAll('input[data-filter]').forEach(function(f){f.oninput=function(){var q=f.value.toLowerCase();
document.querySelectorAll('#'+f.dataset.filter+' tbody tr').forEach(function(r){
r.style.display=r.textContent.toLowerCase().indexOf(q)<0?'none':''})}});
"""


def e(value: object) -> str:
    return escape(str(value), quote=True)


def page(title: str, body: str) -> str:
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>{body}</main>"
        f"<script>{JS}</script></body></html>\n"
    )


def table(table_id: str, headers: list[str], rows: list[list[str]]) -> str:
    """Rows are lists of ready-made <td> strings (use cell())."""
    head = "".join(f"<th>{e(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(r) + "</tr>" for r in rows)
    return f'<table class="sort" id="{e(table_id)}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def cell(text: object, cls: str = "", sort: object = None, raw: bool = False) -> str:
    attrs = f' class="{e(cls)}"' if cls else ""
    if sort is not None:
        attrs += f' data-s="{e(sort)}"'
    return f"<td{attrs}>{text if raw else e(text)}</td>"


def cards(items: list[tuple[str, object]]) -> str:
    inner = "".join(f'<div class="card"><div class="k">{e(k)}</div><div class="v">{e(v)}</div></div>' for k, v in items)
    return f'<div class="cards">{inner}</div>'
