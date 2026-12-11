import json

import pytest

from monorepo_toolkit.cli import main

FASTAPI = 'from fastapi import FastAPI\napp = FastAPI()\n\n\n@app.get("/ping")\ndef ping():\n    pass\n'


@pytest.fixture
def repo(tree):
    return tree(
        {
            "a/package.json": {"name": "a", "dependencies": {"b": "1"}},
            "b/package.json": {"name": "b", "dependencies": {"a": "1"}},
            "c/main.py": FASTAPI,
            "c/README.md": "# c\n",
        }
    )


def run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_projects(capsys, repo):
    assert run(capsys, "projects", "--root", str(repo)) == (0, "a\nb\nc\n", "")


@pytest.mark.parametrize(
    "fmt, needle",
    [("text", "1 cycle"), ("json", '"cycles"'), ("dot", "digraph"), ("mermaid", "graph BT"), ("html", "<svg")],
)
def test_graph_formats(capsys, repo, fmt, needle):
    code, out, _ = run(capsys, "graph", "--root", str(repo), "-f", fmt)
    assert code == 0 and needle in out


def test_graph_gate_and_impact(capsys, repo):
    assert run(capsys, "graph", "--root", str(repo), "--fail-on-cycle")[0] == 1
    code, out, _ = run(capsys, "graph", "--root", str(repo), "--impact", "a")
    assert code == 0 and json.loads(out)["downstream"] == ["b"]
    code, _, err = run(capsys, "graph", "--root", str(repo), "--impact", "zz")
    assert code == 2 and "unknown project" in err


def test_hide_isolated(capsys, repo):
    _, out, _ = run(capsys, "graph", "--root", str(repo), "-f", "dot", "--hide-isolated")
    assert '"c";' not in out


@pytest.mark.parametrize("cmd", ["apis", "health", "score"])
@pytest.mark.parametrize("fmt", ["text", "md", "json", "html"])
def test_table_commands(capsys, repo, cmd, fmt):
    extra = ["--no-git"] if cmd == "health" else []
    code, out, _ = run(capsys, cmd, "--root", str(repo), "-f", fmt, *extra)
    assert code == 0
    if fmt == "json":
        json.loads(out)
    if fmt == "md":
        assert "|---|" in out
    if fmt == "html":
        assert out.startswith("<!DOCTYPE html>")


def test_apis_text(capsys, repo):
    _, out, _ = run(capsys, "apis", "--root", str(repo))
    assert out.startswith("1 endpoints in 1 projects (fastapi 1)") and "/ping" in out


def test_fail_under(capsys, repo):
    code, _, err = run(capsys, "score", "--root", str(repo), "--fail-under", "90")
    assert code == 1 and "below 90" in err
    assert run(capsys, "score", "--root", str(repo), "--fail-under", "0")[0] == 0
    assert run(capsys, "health", "--root", str(repo), "--no-git", "--fail-under", "99")[0] == 1


def test_health_now_flag(capsys, repo):
    assert run(capsys, "health", "--root", str(repo), "--now", "2026-12-07", "-f", "json")[0] == 0


def test_report_writes_dashboard(capsys, repo, tmp_path):
    out = tmp_path / "out" / "r.html"
    code, _, err = run(capsys, "report", "--root", str(repo), "--no-git", "--out", str(out), "--generated", "X")
    html = out.read_text()
    assert code == 0 and "wrote" in err
    for section in ('id="graph"', 'id="health"', 'id="score"', 'id="apis"', "Generated X"):
        assert section in html


def test_scaffold_cli(capsys, tmp_path):
    code, out, _ = run(capsys, "scaffold", "--list", "--root", str(tmp_path))
    assert code == 0 and "python-package" in out
    code, out, _ = run(
        capsys, "scaffold", "python-package", "svc", "--root", str(tmp_path), "--into", "pkgs", "--var", "author=Ada"
    )
    assert code == 0 and "created" in out and (tmp_path / "pkgs/svc/pyproject.toml").exists()
    assert run(capsys, "scaffold", "python-package", "--root", str(tmp_path))[0] == 2
    code, _, err = run(capsys, "scaffold", "python-package", "svc", "--root", str(tmp_path), "--into", "pkgs")
    assert code == 2 and "not empty" in err


def test_bad_root_and_config(capsys, tmp_path):
    assert run(capsys, "projects", "--root", str(tmp_path / "nope"))[0] == 2
    (tmp_path / "monorepo-toolkit.json").write_text("[]")
    code, _, err = run(capsys, "projects", "--root", str(tmp_path))
    assert code == 2 and "JSON object" in err


def test_out_file(capsys, repo, tmp_path):
    target = tmp_path / "g.mmd"
    assert run(capsys, "graph", "--root", str(repo), "-f", "mermaid", "--out", str(target))[0] == 0
    assert target.read_text().startswith("graph BT")
