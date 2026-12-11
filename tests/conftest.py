import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "sample-monorepo"


def write_tree(base: Path, files: dict) -> Path:
    """Create files from {relative path: text or dict (written as JSON)}."""
    for rel, content in files.items():
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
            continue
        path.write_text(json.dumps(content) if isinstance(content, dict) else content, encoding="utf-8")
    return base


@pytest.fixture
def tree(tmp_path):
    def make(files: dict) -> Path:
        return write_tree(tmp_path, files)

    return make


def git(root: Path, *args: str, env: dict = None) -> str:
    base = {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
    }
    base.update(env or {})
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=base, check=True)
    return out.stdout
