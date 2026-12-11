# 07: Owners in the report

## Context (read these first)

- `README.md` (commands, configuration, limits)
- `src/monorepo_toolkit/health.py, score.py` (row dicts)
- `src/monorepo_toolkit/report.py` (tables)
- `src/monorepo_toolkit/cli.py`
- `tests/conftest.py` (the `tree` fixture builds throwaway monorepos)

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`); every command is discover ->
analyse into plain dicts -> render.

## Goal

Read `CODEOWNERS` (root, `.github/` or `docs/`), resolve the owners of each project folder
with GitHub's last-match-wins rules, and add an `owners` field to health and score rows, an
owners column to text/Markdown/HTML tables, and `--owner TEAM` to filter every command to
projects that team owns. Projects with no owner show `-` and can be listed with
`--owner none`.

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax; functions under flake8 complexity 10; line length 120; black.
- Write the tests first. If any committed output changes, run `make examples` and commit it.

## Acceptance criteria

- [ ] A test CODEOWNERS with overlapping patterns resolves owners the way GitHub documents (last match wins, `/` anchors, `**`)
- [ ] `mrt health --root <tmp> --owner @acme/payments` lists only that team's projects
- [ ] The sample monorepo gains a `CODEOWNERS`; `make examples` shows the owners column
- [ ] `ci/run.sh` passes; README Configuration section documents it

## Out of scope

- Fetching team membership from GitHub
- Owner-specific weights

## Done means

Every acceptance criterion passes, `ROADMAP.md` moves this item from Next to Now, and the
pull request description pastes the new command's real output.
