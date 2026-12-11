from monorepo_toolkit import graph as G
from monorepo_toolkit import render_graph as RG
from monorepo_toolkit.config import DEFAULTS
from monorepo_toolkit.discover import discover
from monorepo_toolkit.manifests import norm_py, read_manifest


def build(root, cfg=DEFAULTS):
    return G.build(discover(root, cfg), cfg)


def edges(g):
    return {(s, d): sorted(k) for (s, d), k in g.edges.items()}


def test_norm_py():
    assert norm_py("Acme_Core.utils") == "acme-core-utils"


def test_manifest_reads_requirements_and_pyproject(tree):
    root = tree(
        {
            "p/pyproject.toml": '[project]\nname = "Acme_Core"\ndependencies = ["requests>=2", "acme-util==1.0"]\n',
            "p/requirements-dev.txt": "pytest==8.0 # test\n-e ../lib\n-r other.txt\nlocal @ file:../other\n",
        }
    )
    m = read_manifest(root / "p")
    assert m.py_name == "acme-core"
    assert m.py_deps == ["acme-util", "local", "pytest", "requests"]
    assert m.py_paths == ["../lib", "../other"]


def test_manifest_poetry_and_go(tree):
    root = tree(
        {
            "p/pyproject.toml": '[tool.poetry]\nname = "x"\n[tool.poetry.dependencies]\npython = "^3.9"\nhttpx = "*"\n',
            "g/go.mod": "module example.com/g\n\nrequire (\n\texample.com/h v1.2.3\n)\n",
        }
    )
    assert read_manifest(root / "p").py_deps == ["httpx"]
    gm = read_manifest(root / "g")
    assert gm.go_module == "example.com/g" and gm.go_requires == ["example.com/h"]


def test_npm_pip_path_go_and_import_edges(tree):
    root = tree(
        {
            "ui/package.json": {"name": "@x/ui"},
            "web/package.json": {"name": "web", "dependencies": {"@x/ui": "*", "react": "^18"}},
            "tool/package.json": {"name": "tool", "devDependencies": {"local": "file:../web"}},
            "core/pyproject.toml": '[project]\nname = "x-core"\n',
            "svc/requirements.txt": "x-core==1\n-e ../lib\n",
            "lib/x_lib/__init__.py": "",
            "job/main.py": "import x_lib.sub\nfrom os import path\n",
            "h/go.mod": "module example.com/h\n",
            "g/go.mod": "module example.com/g\nrequire example.com/h v1.0.0\n",
        }
    )
    assert edges(build(root)) == {
        ("g", "h"): ["go"],
        ("job", "lib"): ["import"],
        ("svc", "core"): ["pip"],
        ("svc", "lib"): ["path"],
        ("tool", "web"): ["path"],
        ("web", "ui"): ["npm"],
    }


def test_generic_and_shared_module_names_do_not_link(tree):
    root = tree(
        {
            "a/app/__init__.py": "",
            "b/app/__init__.py": "",
            "c/utils/__init__.py": "",
            "d/main.py": "import app\nimport utils\n",
        }
    )
    assert build(root).edges == {}


def test_imports_can_be_switched_off(tree):
    root = tree({"lib/x_lib/__init__.py": "", "job/main.py": "import x_lib\n"})
    cfg = {**DEFAULTS, "graph": {**DEFAULTS["graph"], "imports": False}}
    assert build(root, cfg).edges == {}


def test_syntax_errors_are_skipped(tree):
    root = tree({"lib/x_lib/__init__.py": "", "job/bad.py": "def (:\n", "job/ok.py": "import x_lib\n"})
    assert ("job", "lib") in build(root).edges


def chain():
    g = G.Graph(nodes=["a", "b", "c", "d", "e"])
    for s, d in [("a", "b"), ("b", "c"), ("c", "b"), ("d", "a"), ("e", "c")]:
        g.add(s, d, "npm")
    return g


def test_cycles_layers_downstream_and_impact():
    g = chain()
    assert G.cycles(g) == [["b", "c"]]
    assert G.layers(g) == {"b": 0, "c": 0, "a": 1, "e": 1, "d": 2}
    assert G.downstream(g, "c") == ["a", "b", "d", "e"]
    imp = G.impact(g, "c")
    assert imp["direct_dependents"] == ["b", "e"] and imp["risk"] == "medium"
    assert G.impact(g, "d")["risk"] == "low"


def test_self_loops_are_ignored():
    g = G.Graph(nodes=["a"])
    g.add("a", "a", "import")
    assert g.edges == {}


def test_deep_chain_does_not_recurse():
    n = 3000
    g = G.Graph(nodes=[f"p{i}" for i in range(n)])
    for i in range(n - 1):
        g.add(f"p{i}", f"p{i + 1}", "npm")
    assert G.layers(g)["p0"] == n - 1
    assert G.cycles(g) == []


def test_to_dict_stats():
    d = G.to_dict(chain())
    assert d["stats"] == {"projects": 5, "edges": 5, "cycles": 1, "isolated": 0, "max_layer": 2}
    assert d["edges"][0] == {"from": "a", "to": "b", "kinds": ["npm"]}


def test_dot_and_mermaid():
    g = chain()
    g.nodes.append("lonely")
    dot = RG.to_dot(g)
    assert '"b" -> "c" [label="npm", color=red];' in dot and '"lonely";' in dot
    assert '"lonely"' not in RG.to_dot(g, include_isolated=False)
    mer = RG.to_mermaid(g)
    assert mer.startswith("graph BT") and "n_a -->|npm| n_b" in mer and "linkStyle" in mer


def test_mermaid_ids_are_safe():
    g = G.Graph(nodes=["packages/core-lib", "@x/y"])
    g.add("@x/y", "packages/core-lib", "import")
    assert "n__x_y -.->|import| n_packages_core_lib" in RG.to_mermaid(g)


def test_svg_and_html_are_self_contained():
    html = RG.to_html(chain())
    assert html.startswith("<!DOCTYPE html>") and "<svg" in html
    assert "http://" not in html.replace("http://www.w3.org/2000/svg", "")
    assert "https://" not in html
    assert "No dependencies" in RG.to_svg(G.Graph(nodes=["a"]))
