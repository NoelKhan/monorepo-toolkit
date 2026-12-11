#!/usr/bin/env python3
"""Regenerate (or --check) the committed outputs for examples/sample-monorepo.

The sample is copied to a temporary folder outside git, and every command runs with --no-git
and a fixed --generated stamp, so the outputs are byte-for-byte reproducible.

    python3 scripts/build_examples.py           rewrite examples/sample-output/
    python3 scripts/build_examples.py --check   exit 1 if anything would change
"""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from monorepo_toolkit.cli import main  # noqa: E402

SAMPLE = ROOT / "examples" / "sample-monorepo"
OUTPUT = ROOT / "examples" / "sample-output"

# (output file, mrt arguments). The root is appended to each.
RUNS = [
    ("projects.txt", ["projects"]),
    ("graph.txt", ["graph"]),
    ("graph.json", ["graph", "-f", "json"]),
    ("graph.dot", ["graph", "-f", "dot"]),
    ("graph.mmd", ["graph", "-f", "mermaid"]),
    ("graph.html", ["graph", "-f", "html"]),
    ("impact-core-lib.json", ["graph", "--impact", "packages/core-lib"]),
    ("apis.md", ["apis", "-f", "md"]),
    ("apis.json", ["apis", "-f", "json"]),
    ("health.txt", ["health", "--no-git"]),
    ("health.md", ["health", "--no-git", "-f", "md"]),
    ("health.json", ["health", "--no-git", "-f", "json"]),
    ("score.md", ["score", "-f", "md"]),
    ("score.json", ["score", "-f", "json"]),
    ("report.html", ["report", "--no-git", "--generated", "2026-12-07 (sample)"]),
]


def capture(args: list[str]) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        main(args)
    return buf.getvalue()


def build() -> dict[str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "sample-monorepo"
        shutil.copytree(SAMPLE, root, ignore=shutil.ignore_patterns("__pycache__"))
        outputs = {}
        for name, args in RUNS:
            if name == "report.html":
                target = Path(tmp) / "report.html"
                main(args + ["--out", str(target), "--root", str(root)])
                outputs[name] = target.read_text(encoding="utf-8")
            else:
                outputs[name] = capture(args + ["--root", str(root)])
        return outputs


def main_cli(argv: list[str]) -> int:
    outputs = build()
    if "--check" in argv:
        stale = [n for n, text in outputs.items() if not (OUTPUT / n).exists() or (OUTPUT / n).read_text() != text]
        extra = sorted(p.name for p in OUTPUT.glob("*") if p.name not in outputs and p.name != "README.md")
        for name in stale:
            print(f"out of date: examples/sample-output/{name}")
        for name in extra:
            print(f"not produced any more: examples/sample-output/{name}")
        if stale or extra:
            print("run: python3 scripts/build_examples.py")
            return 1
        print(f"examples/sample-output: {len(outputs)} files up to date")
        return 0
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, text in outputs.items():
        (OUTPUT / name).write_text(text, encoding="utf-8")
    print(f"wrote {len(outputs)} files to examples/sample-output/")
    return 0


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv[1:]))
