# 05: SARIF output

## Context (read these first)

- `README.md` (commands, configuration, limits)
- `src/monorepo_toolkit/report.py`
- `src/monorepo_toolkit/cli.py` (`TEXT_FORMATS`, `_render`)
- `examples/sample-output/health.json, score.json`
- `tests/conftest.py` (the `tree` fixture builds throwaway monorepos)

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`); every command is discover ->
analyse into plain dicts -> render.

## Goal

Add `-f sarif` to `health` and `score`. Each failed or partial check becomes one SARIF
2.1.0 result: `ruleId` is the check or rule name, `level` is `error` for critical projects
and `warning` otherwise, the message carries the check detail, and the location points at
the project folder (or the missing file's expected path for layout rules). This lets GitHub
code scanning, or any SARIF viewer, show findings on pull requests.

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax; functions under flake8 complexity 10; line length 120; black.
- Write the tests first. If any committed output changes, run `make examples` and commit it.

## Acceptance criteria

- [ ] `mrt health --root examples/sample-monorepo --no-git -f sarif` is valid JSON with `version` `2.1.0` and one run whose `tool.driver.rules` lists every check
- [ ] A test validates the structure against the required SARIF fields (hand-written checks; no jsonschema dependency)
- [ ] Passing checks produce no results; `n/a` checks produce none
- [ ] `make examples` adds `health.sarif` to `examples/sample-output/`
- [ ] `ci/run.sh` passes; README shows how to upload it with `github/codeql-action/upload-sarif`

## Out of scope

- Adding a GitHub workflow to this repository
- SARIF for `graph` or `apis`

## Done means

Every acceptance criterion passes, `ROADMAP.md` moves this item from Next to Now, and the
pull request description pastes the new command's real output.
