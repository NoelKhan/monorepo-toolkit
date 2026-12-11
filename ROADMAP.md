# Roadmap

Each item is meant to be one pull request. Items marked with a prompt have a ready-to-paste
brief in [`docs/prompts/`](docs/prompts/).

## Now (0.1, shipped)

- `graph`: npm, pip, path, go and Python-import edges; cycles, layers, impact; text, JSON,
  DOT, Mermaid and HTML output; `--fail-on-cycle`.
- `apis`: FastAPI, Flask, Express, OpenAPI (JSON/YAML) and GraphQL, with README fallback.
- `health`: tests, CI, freshness, lockfile and README checks; weights, switches and custom
  rules; `--fail-under`.
- `score`: `any` / `all` / `glob` layout rules from JSON; `--fail-under`.
- `scaffold`: three built-in templates and a custom templates folder.
- `report`: one self-contained HTML dashboard.
- Worked examples: the synthetic sample (outputs checked in CI) and Self-made.

## Next

1. **Changed-projects mode** (`--since REF`): limit every command to projects touched since a
   git ref, plus their downstream dependents from the graph. The building block for "test
   only what changed" CI. Prompt: [01](docs/prompts/01-changed-projects.md).
2. **Baseline and diff** (`--baseline FILE`): save a JSON run, then report only what got
   worse (new cycle, new critical project, score drop), so a gate can be added to a messy
   repo without fixing everything first. Prompt: [02](docs/prompts/02-baseline-diff.md).
3. **More API frameworks**: Fastify `route({...})`, NestJS `@Get()` controllers, Go
   `http.HandleFunc` / chi / gin, Spring `@GetMapping`. Prompt: [03](docs/prompts/03-more-api-frameworks.md).
4. **Cross-file router prefixes** for FastAPI `include_router(prefix=...)` and Flask
   `register_blueprint(url_prefix=...)`. Prompt: [04](docs/prompts/04-cross-file-prefixes.md).
5. **SARIF / GitHub annotations output** for `health` and `score`, so findings show up on
   pull requests. Prompt: [05](docs/prompts/05-sarif-output.md).
6. **More dependency sources**: Cargo workspaces, Maven/Gradle modules, TypeScript path
   aliases and `tsconfig` project references. Prompt: [06](docs/prompts/06-more-dependency-sources.md).
7. **Owners in the report**: read CODEOWNERS and show an owner column in health and score,
   with `--owner TEAM` filtering. Prompt: [07](docs/prompts/07-codeowners.md).

## Later

- `mrt fix`: offer to create the missing files a layout rule asks for (from scaffold
  templates), one project at a time, with `--dry-run`.
- History: store each JSON run and chart health and score over time in the report.
- A `--format csv` for spreadsheets.
- Optional checks that run commands (`tests_pass`, `audit`), behind a flag and a timeout,
  for teams that want what the old `monorepo-health-dashboard` did.
- Scaffold hooks: `git init`, first commit, `npm install` after creating a project (the old
  Node scaffolder did this unconditionally).
- Package on PyPI as `monorepo-toolkit` once the CLI flags settle.
- A maintenance bot mode that opens issues for critical projects (the old dashboard had a
  sketch of this), using `gh` and the JSON output.
