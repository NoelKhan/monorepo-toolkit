import json
import shutil
import subprocess
import sys

import pytest

from monorepo_toolkit.config import DEFAULTS, merge
from monorepo_toolkit.discover import discover
from monorepo_toolkit.health import health_all
from monorepo_toolkit.scaffold import ScaffoldError, list_templates, render, scaffold
from monorepo_toolkit.score import score_all

BUILTINS = ["fastapi-service", "node-library", "python-package"]


def test_builtin_templates_listed(tmp_path):
    assert sorted(list_templates(DEFAULTS, tmp_path)) == BUILTINS


@pytest.mark.parametrize("template", BUILTINS)
def test_each_template_renders_cleanly_and_scores_well(tmp_path, template):
    created = scaffold(template, "demo-thing", tmp_path, DEFAULTS, into="packages", extra={"author": "Ada"})
    assert created and all(p.startswith("packages/demo-thing/") for p in created)
    for rel in created:
        text = (tmp_path / rel).read_text()
        assert "{{" not in text and "__package__" not in rel and not rel.endswith(".tmpl")
    assert "Ada" in (tmp_path / "packages/demo-thing/LICENSE").read_text()
    assert (tmp_path / "packages/demo-thing/ci/run.sh").stat().st_mode & 0o111
    cfg = merge(DEFAULTS, {"projects": ["packages/*"]})
    projects = discover(tmp_path, cfg)
    assert score_all(projects, cfg)["projects"][0]["score"] >= 80
    health = health_all(projects, tmp_path, cfg, use_git=False)["projects"][0]
    assert health["status"] == "healthy", health


def test_fastapi_template_pins_patched_starlette(tmp_path):
    scaffold("fastapi-service", "svc", tmp_path, DEFAULTS, into="services")
    lines = (tmp_path / "services/svc/requirements.txt").read_text().split()
    pins = dict(line.split("==") for line in lines)
    assert set(pins) >= {"fastapi", "starlette", "uvicorn"}
    # starlette < 1.3.1 carries GHSA-82w8-qh3p-5jfq and six older advisories.
    assert tuple(int(x) for x in pins["starlette"].split(".")) >= (1, 3, 1)
    assert "sys.version_info < (3, 10)" in (tmp_path / "services/svc/ci/run.sh").read_text()


def test_python_package_template_tests_pass(tmp_path):
    scaffold("python-package", "demo-pkg", tmp_path, DEFAULTS)
    proj = tmp_path / "demo-pkg"
    out = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=proj,
        env={"PYTHONPATH": str(proj / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stderr
    assert (proj / "src/demo_pkg/__init__.py").exists()


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_node_library_template_tests_pass(tmp_path):
    scaffold("node-library", "demo-lib", tmp_path, DEFAULTS, extra={"scope": "@acme/"})
    proj = tmp_path / "demo-lib"
    assert json.loads((proj / "package.json").read_text())["name"] == "@acme/demo-lib"
    out = subprocess.run(["node", "--test"], cwd=proj, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr


def test_dry_run_writes_nothing(tmp_path):
    created = scaffold("python-package", "x", tmp_path, DEFAULTS, dry_run=True)
    assert "x/pyproject.toml" in created and not (tmp_path / "x").exists()


@pytest.mark.parametrize("name", ["Bad", "-x", "a b", "a/b", ""])
def test_bad_names(tmp_path, name):
    with pytest.raises(ScaffoldError, match="lower-case"):
        scaffold("python-package", name, tmp_path, DEFAULTS)


def test_refuses_non_empty_target(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "keep").write_text("")
    with pytest.raises(ScaffoldError, match="not empty"):
        scaffold("python-package", "x", tmp_path, DEFAULTS)


def test_unknown_template(tmp_path):
    with pytest.raises(ScaffoldError, match="unknown template 'nope'"):
        scaffold("nope", "x", tmp_path, DEFAULTS)


def test_missing_variable_is_named():
    with pytest.raises(ScaffoldError, match="--var team="):
        render("owner: {{team}}", {})


def test_custom_templates_dir_wins(tmp_path):
    tdir = tmp_path / "tpl" / "python-package"
    tdir.mkdir(parents=True)
    (tdir / "template.json").write_text('{"description": "house style", "variables": {"team": "core"}}')
    (tdir / "OWNERS.tmpl").write_text("{{team}} owns {{name}}\n")
    cfg = merge(DEFAULTS, {"scaffold": {"templates_dir": "tpl"}})
    assert list_templates(cfg, tmp_path)["python-package"] == "house style"
    scaffold("python-package", "svc", tmp_path, cfg, extra={"team": "infra"})
    assert (tmp_path / "svc" / "OWNERS").read_text() == "infra owns svc\n"
