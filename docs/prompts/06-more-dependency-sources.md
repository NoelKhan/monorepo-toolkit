# 06: More dependency sources

## Context (read these first)

- `README.md` (commands, configuration, limits)
- `src/monorepo_toolkit/manifests.py`
- `src/monorepo_toolkit/graph.py` (`_Index`, `build`)
- `tests/test_graph.py`
- `tests/conftest.py` (the `tree` fixture builds throwaway monorepos)

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`); every command is discover ->
analyse into plain dicts -> render.

## Goal

Teach `graph` three more ecosystems. Cargo: `Cargo.toml` package name and `[dependencies]`
entries with `path = "../x"` or a name matching another crate (edge kind `cargo`). Maven and
Gradle: `pom.xml` artifactId and `<dependency>` artifactIds, Gradle `project(':x')`
references (edge kind `jvm`). TypeScript: `tsconfig.json` `references` paths and `paths`
aliases that point into another project (edge kind `ts`). Parse with the standard library
(`xml.etree` for Maven, regex for TOML and Gradle).

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax; functions under flake8 complexity 10; line length 120; black.
- Write the tests first. If any committed output changes, run `make examples` and commit it.

## Acceptance criteria

- [ ] Each ecosystem has tests for a positive edge, a third-party dependency that must not link, and a malformed file that is skipped
- [ ] `mrt graph -f json` lists the new `kinds`; DOT and Mermaid labels show them
- [ ] `health`'s lockfile check treats `Cargo.lock` as the Rust lock (and Maven/Gradle as n/a)
- [ ] `ci/run.sh` passes; README edge-kind list updated

## Out of scope

- Version-range resolution
- Running cargo, mvn, gradle or tsc

## Done means

Every acceptance criterion passes, `ROADMAP.md` moves this item from Next to Now, and the
pull request description pastes the new command's real output.
