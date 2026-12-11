# Prompts for growing monorepo-toolkit with Claude

Each `NN-<feature>.md` file is a complete brief for one roadmap item, written so you can
paste it into a fresh Claude Code session (or hand it to any contributor) and get one
reviewable pull request back.

## How to use one

1. Open a new session at the repository root (`monorepo-toolkit/`).
2. Paste the whole prompt file. It names the files to read first, so the session starts
   with the right context instead of exploring.
3. Let it work test-first. It is done when every command under **Acceptance criteria**
   passes; ask it to show you that output.
4. Review the diff against **Out of scope**: anything listed there should not have changed.
5. Tick the item off in [`ROADMAP.md`](../../ROADMAP.md) in the same pull request.

## Writing a new one

Copy [`_template.md`](_template.md), keep every heading, and be concrete: exact file paths,
exact commands, exact expected output where you know it. A prompt that names its tests is a
prompt that finishes. Number new prompts after the last one and link them from the roadmap.

## The prompts

| prompt                                                      | roadmap item                                              |
| ----------------------------------------------------------- | --------------------------------------------------------- |
| [01-changed-projects](01-changed-projects.md)               | `--since REF`: only changed projects and their dependents |
| [02-baseline-diff](02-baseline-diff.md)                     | `--baseline FILE`: report only regressions                |
| [03-more-api-frameworks](03-more-api-frameworks.md)         | Fastify, NestJS, Go, Spring scanners                      |
| [04-cross-file-prefixes](04-cross-file-prefixes.md)         | `include_router` / `register_blueprint` prefixes          |
| [05-sarif-output](05-sarif-output.md)                       | SARIF output for code-scanning annotations                |
| [06-more-dependency-sources](06-more-dependency-sources.md) | Cargo, Maven/Gradle, tsconfig references                  |
| [07-codeowners](07-codeowners.md)                           | owners column and `--owner` filter                        |
