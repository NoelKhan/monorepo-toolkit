import json

import pytest

from monorepo_toolkit.config import DEFAULTS, ConfigError, load, merge
from monorepo_toolkit.discover import discover


def test_merge_is_deep_and_lists_replace():
    base = {"a": {"b": 1, "c": [1, 2]}, "d": 1}
    out = merge(base, {"a": {"c": [9]}, "e": 2})
    assert out == {"a": {"b": 1, "c": [9]}, "d": 1, "e": 2}
    assert base["a"]["c"] == [1, 2]


def test_load_without_file_gives_defaults(tmp_path):
    assert load(tmp_path) == DEFAULTS


def test_load_merges_file(tree):
    root = tree({"monorepo-toolkit.json": {"health": {"stale_days": 7}}})
    cfg = load(root)
    assert cfg["health"]["stale_days"] == 7
    assert cfg["health"]["readme_min_words"] == DEFAULTS["health"]["readme_min_words"]


@pytest.mark.parametrize(
    "data, msg",
    [
        ({"projects": "packages/*"}, "list"),
        ({"score": {"rules": [{"weight": 1}]}}, "name"),
        ({"score": {"rules": [{"name": "x"}]}}, "any"),
        ({"score": {"rules": {}}}, "must be a list"),
    ],
)
def test_bad_config_is_reported(tree, data, msg):
    root = tree({"monorepo-toolkit.json": data})
    with pytest.raises(ConfigError, match=msg):
        load(root)


def test_named_config_must_exist(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load(tmp_path, str(tmp_path / "nope.json"))


def test_invalid_json(tree):
    root = tree({"monorepo-toolkit.json": "{nope"})
    with pytest.raises(ConfigError, match="cannot read"):
        load(root)


def ids(root, cfg=None):
    return [p.id for p in discover(root, merge(DEFAULTS, cfg or {}))]


def test_top_level_folders_by_default(tree):
    root = tree(
        {"a/x": "", "b/x": "", ".hidden/x": "", "_archive/x": "", "node_modules/x": "", "docs/x": "", "f.txt": ""}
    )
    assert ids(root) == ["a", "b"]


def test_globs_from_config_and_negation(tree):
    root = tree({"packages/a/x": "", "packages/b/x": "", "apps/web/x": "", "other/x": ""})
    assert ids(root, {"projects": ["packages/*", "apps/*", "!packages/b"]}) == ["apps/web", "packages/a"]


def test_npm_workspaces(tree):
    root = tree({"package.json": {"workspaces": ["libs/*"]}, "libs/one/x": "", "apps/two/x": ""})
    assert ids(root) == ["libs/one"]


def test_yarn_workspaces_object(tree):
    root = tree({"package.json": {"workspaces": {"packages": ["libs/*"]}}, "libs/one/x": ""})
    assert ids(root) == ["libs/one"]


def test_pnpm_workspace(tree):
    root = tree(
        {"pnpm-workspace.yaml": "packages:\n  - 'pkgs/*'\n  - \"tools/cli\"\n", "pkgs/a/x": "", "tools/cli/x": ""}
    )
    assert ids(root) == ["pkgs/a", "tools/cli"]


def test_exclude_patterns(tree):
    root = tree({"a/x": "", "legacy-1/x": "", "legacy-2/x": ""})
    assert ids(root, {"exclude": ["legacy-*"]}) == ["a"]


def test_broken_package_json_falls_back(tree):
    root = tree({"package.json": "{broken", "a/x": ""})
    assert ids(root) == ["a"]
    assert json  # keep import used
