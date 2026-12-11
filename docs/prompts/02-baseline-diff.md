# 02: Baseline and diff (`--baseline FILE`)

## Context (read these first)

- `README.md` (commands, configuration, limits)
- `src/monorepo_toolkit/cli.py` (`_gate`)
- `src/monorepo_toolkit/health.py, score.py, graph.py` (`to_dict`)
- `examples/sample-output/health.json and graph.json` (the JSON shapes to compare)
- `tests/conftest.py` (the `tree` fixture builds throwaway monorepos)

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`); every command is discover ->
analyse into plain dicts -> render.

## Goal

Let a team add a gate to a messy monorepo without fixing everything first. `mrt health
--baseline base.json` compares the current run to a saved `-f json` run and reports only
regressions: a project whose score dropped by more than `--tolerance` points (default 0), a
new project below the floor, or a status that got worse. `mrt graph --baseline` reports new
edges and new cycles. With `--fail-on-regression` the command exits 1 when anything got
worse. Removed projects are listed but never fail.

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax; functions under flake8 complexity 10; line length 120; black.
- Write the tests first. If any committed output changes, run `make examples` and commit it.

## Acceptance criteria

- [ ] `mrt health --root examples/sample-monorepo --no-git -f json > base.json` then the same command with `--baseline base.json --fail-on-regression` exits 0 and prints `no regressions`
- [ ] After deleting `packages/core-lib/tests` in a temp copy, the same check exits 1 and names `packages/core-lib` with old and new score
- [ ] `mrt graph --baseline` on a copy with one extra npm dependency prints the new edge
- [ ] Malformed or wrong-kind baseline files exit 2 with a clear message
- [ ] Tests in `tests/test_baseline.py`; `ci/run.sh` passes; README documents the CI recipe

## Out of scope

- Storing history of many runs (that is the later "History" item)
- HTML rendering of the diff

## Done means

Every acceptance criterion passes, `ROADMAP.md` moves this item from Next to Now, and the
pull request description pastes the new command's real output.
