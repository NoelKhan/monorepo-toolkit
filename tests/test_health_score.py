import datetime as dt

from conftest import git

from monorepo_toolkit.config import DEFAULTS, merge
from monorepo_toolkit.discover import Project, discover
from monorepo_toolkit.health import Context, check_ci, check_lockfile, check_readme, check_tests, health_all
from monorepo_toolkit.score import rule_fraction, score_all, score_project

GOOD_README = "# X\n\n" + "word " * 90 + "\n\n## Quick start\n\n```bash\nmake\n```\n"


def ctx(root, cfg=None, **kw):
    return Context(root, merge(DEFAULTS, cfg or {}), use_git=False, **kw)


def proj(root, name="p"):
    return Project(name, root / name)


def test_tests_check(tree):
    root = tree({"a/tests/test_x.py": "", "b/src/x.spec.ts": "", "c/pkg/thing_test.go": "", "d/src/x.py": ""})
    c = ctx(root)
    assert [check_tests(c, proj(root, n))[0] for n in "abcd"] == [1.0, 1.0, 1.0, 0.0]


def test_ci_check_sources(tree):
    root = tree(
        {
            "a/ci/run.sh": "",
            "b/.github/workflows/x.yml": "",
            "c/Makefile": "ci:\n\ttrue\n",
            "d/README.md": "",
            "e/x": "",
            "ef/x": "",
            ".github/workflows/e.yml": "on:\n  push:\n    paths: ['e/**']\n",
        }
    )
    c = ctx(root)
    results = {n: check_ci(c, proj(root, n)) for n in ("a", "b", "c", "d", "e", "ef")}
    assert results["a"] == (1.0, "own CI: ci/run.sh")
    assert results["b"] == (1.0, "own CI: .github/workflows")
    assert results["c"][0] == 0.5
    assert results["d"][0] == 0.0
    assert results["e"] == (1.0, "root workflow: e.yml")
    assert results["ef"][0] == 0.0  # 'e/**' must not match project 'ef'


def test_lockfile_check(tree):
    root = tree(
        {
            "none/README.md": "",
            "npm/package.json": {"dependencies": {"x": "1"}},
            "npm-locked/package.json": {"dependencies": {"x": "1"}},
            "npm-locked/package-lock.json": "{}",
            "npm-nodeps/package.json": {"name": "y"},
            "py-pinned/requirements.txt": "a==1\nb==2 # c\n",
            "py-loose/requirements.txt": "a>=1\n",
            "py-poetry/pyproject.toml": '[project]\nname="z"\ndependencies=["a"]\n',
            "py-poetry/poetry.lock": "",
            "go/go.mod": "module m\nrequire x.io/y v1.0.0\n",
        }
    )
    c = ctx(root)
    got = {n: check_lockfile(c, proj(root, n))[0] for n in [p.name for p in root.iterdir()]}
    assert got == {
        "none": None,
        "npm": 0.0,
        "npm-locked": 1.0,
        "npm-nodeps": 1.0,
        "py-pinned": 1.0,
        "py-loose": 0.0,
        "py-poetry": 1.0,
        "go": 0.0,
    }


def test_root_lockfile_counts_for_workspaces(tree):
    root = tree({"package-lock.json": "{}", "w/package.json": {"dependencies": {"x": "1"}}})
    assert check_lockfile(ctx(root), proj(root, "w"))[0] == 1.0


def test_readme_quality(tree):
    root = tree({"good/README.md": GOOD_README, "thin/README.md": "# T\n\nshort\n", "none/x": ""})
    c = ctx(root)
    assert check_readme(c, proj(root, "good")) == (1.0, "95 words")
    credit, detail = check_readme(c, proj(root, "thin"))
    assert credit == 0.25 and "code example" in detail
    assert check_readme(c, proj(root, "none")) == (0.0, "no README")
    assert check_readme(ctx(root, {"health": {"readme_min_words": 500}}), proj(root, "good"))[0] == 0.75


def test_freshness_from_git(tree):
    root = tree({"old/x": "1", "new/x": "1", "never/x": ""})
    git(root, "init", "-q")
    git(root, "add", "old")
    old = "2026-01-01T00:00:00+00:00"
    git(root, "commit", "-qm", "old", env={"GIT_AUTHOR_DATE": old, "GIT_COMMITTER_DATE": old})
    git(root, "add", "new")
    new = "2026-11-30T00:00:00+00:00"
    git(root, "commit", "-qm", "new", env={"GIT_AUTHOR_DATE": new, "GIT_COMMITTER_DATE": new})
    now = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc).timestamp()
    data = health_all(discover(root, DEFAULTS), root, DEFAULTS, now=now)
    fresh = {r["project"]: r["checks"]["fresh"] for r in data["projects"]}
    assert data["git"] is True
    assert fresh["new"]["credit"] == 1.0 and "7 day(s)" in fresh["new"]["detail"]
    assert fresh["old"]["credit"] == 0.0 and "340 day(s)" in fresh["old"]["detail"]
    assert fresh["never"] == {"credit": 0.0, "weight": 15.0, "detail": "never committed"}


def test_rules_can_be_disabled_reweighted_and_extended(tree):
    root = tree({"p/README.md": GOOD_README, "p/OWNERS": ""})
    cfg = merge(
        DEFAULTS,
        {
            "health": {
                "rules": {"tests": {"enabled": False}, "ci": {"weight": 0}, "lockfile": {"enabled": False}},
                "custom": [{"name": "owners", "any": ["OWNERS"], "weight": 10}],
            }
        },
    )
    row = health_all(discover(root, cfg), root, cfg, use_git=False)["projects"][0]
    assert set(row["checks"]) == {"ci", "fresh", "readme", "owners"}
    assert row["score"] == 100.0 and row["status"] == "healthy"


def test_health_status_thresholds(tree):
    root = tree({"bad/x": "", "ok/README.md": GOOD_README, "ok/tests/test_a.py": "", "ok/ci/run.sh": ""})
    data = health_all(discover(root, DEFAULTS), root, DEFAULTS, use_git=False)
    assert [(r["project"], r["status"]) for r in data["projects"]] == [("bad", "critical"), ("ok", "healthy")]
    assert data["stats"]["critical"] == 1 and data["git"] is False


def test_rule_fraction_kinds(tree):
    root = tree({"p/README.md": "", "p/tests/": "", "p/verify_x.py": "", "p/deep/a/b.cfg": "", "p/file-not-dir": ""})
    base = root / "p"
    assert rule_fraction(base, {"any": ["README.rst", "README.md"]}) == (1.0, [])
    assert rule_fraction(base, {"any": ["file-not-dir/"]}) == (0.0, ["file-not-dir/"])
    assert rule_fraction(base, {"all": ["tests/", "docs/", "README.md", "x"]}) == (0.5, ["docs/", "x"])
    assert rule_fraction(base, {"glob": "verify_*.py"})[0] == 1.0
    assert rule_fraction(base, {"glob": "**/*.cfg"})[0] == 1.0
    assert rule_fraction(base, {"glob": "*.cfg"})[0] == 0.0


def test_score_weights_and_summary(tree):
    root = tree({"a/README.md": "", "a/tests/": "", "b/README.md": ""})
    rules = [{"name": "readme", "any": ["README.md"], "weight": 3}, {"name": "tests", "any": ["tests/"], "weight": 1}]
    assert score_project(proj(root, "b"), rules)["score"] == 75.0
    data = score_all(discover(root, DEFAULTS), {"score": {"rules": rules, "complete_at": 80}})
    assert [(r["project"], r["score"], r["status"]) for r in data["projects"]] == [
        ("a", 100.0, "complete"),
        ("b", 75.0, "partial"),
    ]
    assert data["stats"]["most_missed"] == [("tests", 1)]
