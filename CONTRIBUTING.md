# Contributing to monorepo-toolkit

Thanks for your interest! monorepo-toolkit is a stdlib-only Python CLI (`mrt`) that graphs,
catalogs, health-checks, scores and scaffolds the projects in any monorepo. Issues, ideas and
pull requests are all welcome, from first-time contributors too.

## Getting started

You need Python 3.9+. Nothing else: the toolkit has no runtime dependencies.

```bash
make demo                   # every command on examples/sample-monorepo
make ci-fast                # .venv with pytest + pyflakes, static checks, unit tests
```

## Checks

CI runs locally, so you get the same results on your machine as the maintainer:

```bash
ci/run.sh --fast            # preflight, static, unit
ci/run.sh                   # + e2e (sample outputs, scaffold round trip) + selfmade (skips outside Self-made)
```

If you change any output format, run `make examples` and commit the updated
`examples/sample-output/` files: the e2e stage fails when they drift.

## Ground rules

- Standard library only in `src/`. Test-only tools (pytest, pyflakes) live in `.venv`.
- Never run a project's own code or commands from a check; read files and git metadata.
- Keep functions small (flake8 max complexity 10, line length 120, black formatting).
- Sample data stays synthetic: no real company code, routes or personal data.
- Add or update tests for any behaviour you change; new checks need a test for "pass",
  "fail" and "does not apply".

## Good places to start

- A new API framework scanner (see `docs/prompts/03-more-api-frameworks.md`)
- CODEOWNERS support in the report
- A `--format csv` for the table commands
- Better README-quality heuristics

Issues labelled `good first issue` or `help wanted` are a good way in. If you plan something
bigger, open an issue first so we can agree on the approach. The [roadmap](ROADMAP.md) and
[`docs/prompts/`](docs/prompts/) describe the next features in detail.

## Pull requests

- Keep each pull request to one change, with a short description of what and why.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/),
  e.g. `feat: add fastify route scanner` or `fix: skip vendored lockfiles`.

How changes land: this repository is published from the maintainer's main
workspace. Accepted pull requests are applied there with your authorship kept,
then synced back here, so your PR may be closed as "merged upstream" instead of
merged with the button. Your commits and credit stay intact.

## Code of conduct

Be kind and constructive. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
