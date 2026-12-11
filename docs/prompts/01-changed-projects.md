# 01: Changed-projects mode (`--since REF`)

## Context (read these first)

- `README.md` (commands, configuration, limits)
- `src/monorepo_toolkit/cli.py`
- `src/monorepo_toolkit/discover.py`
- `src/monorepo_toolkit/graph.py` (`downstream`)
- `src/monorepo_toolkit/health.py` (`last_commit` shows the git call style)
- `tests/test_cli.py, tests/test_health_score.py` (`git()` helper in conftest)
- `tests/conftest.py` (the `tree` fixture builds throwaway monorepos)

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`); every command is discover ->
analyse into plain dicts -> render.

## Goal

Add `--since REF` to `graph`, `apis`, `health`, `score` and `report`. It keeps only the
projects with files changed between `REF` and the working tree (`git diff --name-only REF`
plus untracked files), and, for every command except `apis`, also their downstream
dependents from the graph, since a change to a library can break its users. This is the
building block for "check only what changed" CI in a big monorepo.

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax; functions under flake8 complexity 10; line length 120; black.
- Write the tests first. If any committed output changes, run `make examples` and commit it.

## Acceptance criteria

- [ ] `mrt projects --since HEAD~1` lists only changed projects; `--with-dependents` adds downstream ones (make `projects` accept both flags)
- [ ] In a test repo where `lib` is used by `app`, changing `lib` makes `mrt health --since <ref>` report `lib` and `app`, not the untouched `other`
- [ ] Outside git, `--since` exits 2 with `mrt: --since needs a git checkout`
- [ ] A changed root file (no project) changes nothing and is reported on stderr as ignored
- [ ] New tests in `tests/test_changed.py` build a real repo with the `git()` helper
- [ ] `ci/run.sh` passes; the README gains a "Only what changed" section with a real example

## Out of scope

- Watching for changes, caching results between runs
- Changing what `report` draws beyond filtering its projects

## Done means

Every acceptance criterion passes, `ROADMAP.md` moves this item from Next to Now, and the
pull request description pastes the new command's real output.
