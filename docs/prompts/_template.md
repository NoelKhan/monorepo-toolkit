# NN: <feature name>

## Context (read these first)

- `README.md` (what the toolkit does, configuration, limits)
- `src/monorepo_toolkit/<module>.py` (where the change goes)
- `tests/test_<module>.py` (the style of tests to follow)
- <any other file the change touches>

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`). Every command is
discover -> analyse into plain dicts -> render. Tests use pytest with the `tree` fixture in
`tests/conftest.py` to build throwaway monorepos.

## Goal

<One paragraph: what a user can do after this change that they cannot do today, and why it
matters.>

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax (`from __future__ import annotations` is fine; no `match`).
- Functions stay under flake8 complexity 10; line length 120; black formatting.
- Keep existing output stable unless this prompt says otherwise; if it changes, run
  `make examples` and commit the new `examples/sample-output/`.
- Write the tests first.

## Acceptance criteria

- [ ] `<exact command>` prints / exits <exact expectation>
- [ ] New tests in `tests/test_<x>.py` cover: <cases>
- [ ] `ci/run.sh` passes (all stages)
- [ ] README section <name> documents the feature with a real example

## Out of scope

- <things a reasonable person might add that should wait>

## Done means

All acceptance criteria pass, `ROADMAP.md` moves the item from Next to Now, and the pull
request description shows the new command's output.
