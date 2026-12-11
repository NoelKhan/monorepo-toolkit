# monorepo-toolkit

One small command-line tool, `mrt`, that answers the questions you keep asking about a monorepo:

- **What depends on what?** `mrt graph` builds the project dependency graph from package
  manifests and Python imports, then finds cycles, layers and the blast radius of a change.
  It writes text, JSON, Graphviz DOT, Mermaid or a self-contained HTML page.
- **What APIs do we have?** `mrt apis` catalogs FastAPI, Flask, Express, OpenAPI and GraphQL
  endpoints, with file and line, and falls back to `GET /path` lines in a README.
- **Which projects are healthy?** `mrt health` checks tests, CI, staleness, lockfiles and
  README quality per project, with weights and extra rules from a config file.
- **Does each project follow our standard layout?** `mrt score` scores projects against
  layout rules you write in JSON.
- **How do I start a new one the right way?** `mrt scaffold` creates a project from a
  template (three built in, or your own).
- **Can I see it all at once?** `mrt report` writes one HTML dashboard with no external
  assets, so you can attach it to a ticket or open it offline.

It needs only the Python 3.9+ standard library: no pip install, no server, no database.
It reads files and, for staleness, runs `git log`. It never runs your builds or tests.

## Quick start

```bash
git clone https://github.com/NoelKhan/monorepo-toolkit && cd monorepo-toolkit
bin/mrt report --root examples/sample-monorepo --no-git --out report.html   # open report.html
bin/mrt health --root /path/to/your/monorepo
make demo                                                                 # every command on the sample
```

Or install it so `mrt` is on your PATH: `python3 -m pip install .` (still zero dependencies).

`--root` is the monorepo root (default: the current folder). Every command except
`scaffold` takes `--config FILE` (default: `<root>/monorepo-toolkit.json` when present) and
`--out FILE` (default: stdout). Exit codes: `0` ok, `1` a `--fail-*` gate tripped,
`2` bad usage or config.

## Examples with real output

Everything below is real output from [`examples/sample-monorepo/`](examples/sample-monorepo/),
a small synthetic monorepo (Python packages, FastAPI and Flask services, a GraphQL gateway,
a Node web app) with planted problems. All the outputs are committed in
[`examples/sample-output/`](examples/sample-output/), and CI checks that they still match
byte for byte. Open [`report.html`](examples/sample-output/report.html) for the dashboard.

### graph

```text
$ mrt graph --root examples/sample-monorepo
7 projects, 4 dependencies, 1 cycle(s), 2 isolated
  [1] apps/web -> packages/design-system
  [0] packages/core-lib -> -
  [0] packages/design-system -> -
  [1] services/billing-api -> packages/core-lib, services/notify-worker
  [1] services/notify-worker -> services/billing-api
  cycle: services/billing-api -> services/notify-worker -> services/billing-api
```

The number in brackets is the layer: 0 depends on nothing inside the repo, and each project
sits one above its highest dependency (members of a cycle share a layer). Each edge records
how it was found: `npm` (package.json), `pip` (pyproject/requirements), `path` (`file:` or
`-e ../x`), `go` (go.mod) or `import` (a Python import of another project's package).

```text
$ mrt graph --root examples/sample-monorepo -f mermaid
graph BT
  ...
  n_apps_web -->|npm| n_packages_design_system
  n_services_billing_api -->|import,path| n_packages_core_lib
  n_services_billing_api -.->|import| n_services_notify_worker
  n_services_notify_worker -.->|import| n_services_billing_api
  linkStyle 2,3 stroke:#c0392b,stroke-width:2px
```

Paste that into any Markdown that renders Mermaid (GitHub does). `-f dot` gives Graphviz
(`dot -Tsvg graph.dot > graph.svg`), and `-f html` a page with an inline SVG drawing, cycle
edges in red. `--hide-isolated` leaves out projects with no edges.

What breaks if I change `core-lib`?

```text
$ mrt graph --root examples/sample-monorepo --impact packages/core-lib
{
  "project": "packages/core-lib",
  "direct_dependencies": [],
  "direct_dependents": ["services/billing-api"],
  "downstream": ["services/billing-api", "services/notify-worker"],
  "impact_score": 2,
  "risk": "low"
}
```

`risk` is `low` up to 3 downstream projects, `medium` up to 10, then `high`.
In CI, `mrt graph --fail-on-cycle` exits 1 while a cycle exists.

### apis

```text
$ mrt apis --root examples/sample-monorepo
16 endpoints in 5 projects (express 3, fastapi 3, flask 3, graphql 3, openapi 2, readme 2)

project                   kind     method    path                       where
apps/legacy-admin         readme   GET       /admin/users               apps/legacy-admin/README.md:4
apps/web                  openapi  POST      /api/checkout              apps/web/openapi.yaml
apps/web                  express  GET       /api/session               apps/web/server.js:7
services/billing-api      fastapi  GET       /invoices/{invoice_id}     services/billing-api/billing_api/main.py:17
services/billing-api      fastapi  POST      /invoices                  services/billing-api/billing_api/main.py:23
services/graphql-gateway  graphql  MUTATION  payInvoice                 services/graphql-gateway/schema.graphql
services/notify-worker    flask    DELETE    /jobs/<int:job_id>         services/notify-worker/notify_worker/app.py:14
...
```

Python routes are read with `ast`, so `APIRouter(prefix="/invoices")` and Flask
`Blueprint(url_prefix=...)` prefixes declared in the same file are applied, and the first
docstring line becomes the summary (in JSON and HTML output). Files under `tests/` are skipped.

### health

```text
$ mrt health --root examples/sample-monorepo --no-git
7 projects, average health 57.7: 3 healthy, 1 warning, 3 critical

project                   score  status    tests  ci   fresh  lockfile  readme  owner file
services/notify-worker    7      critical  no     no   n/a    no        25%     no
apps/legacy-admin         8      critical  no     no   n/a    n/a       25%     no
services/graphql-gateway  28     critical  no     no   n/a    no        yes     no
apps/web                  72     warning   yes    no   n/a    yes       yes     no
packages/design-system    94     healthy   yes    yes  n/a    yes       yes     no
services/billing-api      94     healthy   yes    yes  n/a    yes       yes     no
packages/core-lib         100    healthy   yes    yes  n/a    yes       yes     yes
```

| check      | passes when                                                                                                                                                                         |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tests`    | test files exist (`test_*.py`, `*_test.go`, `*.test.ts`, `*.spec.js`, `*Test.java`, ...)                                                                                            |
| `ci`       | the project has `ci/run.sh`, its own workflows, GitLab/Jenkins/Azure/Circle config, or a root workflow names its folder; a Makefile `ci`/`check` target alone is half credit        |
| `fresh`    | the last commit touching the folder is within `stale_days` (n/a outside git or with `--no-git`; `--now` fixes "today")                                                              |
| `lockfile` | every manifest with dependencies is locked: npm/yarn/pnpm/bun lockfile (here or at the root), poetry/uv/Pipfile/pdm lock or all-`==` requirements, `go.sum`; n/a without a manifest |
| `readme`   | a quarter each for: `readme_min_words` words, headings, a fenced code block, an install/usage/quick-start section                                                                   |

The score is the weighted mean of the checks that apply; `healthy_at` and `warning_at` set
the status bands. `--fail-under N` exits 1 if any project scores below N. The sample's
config adds a custom `owner file` rule and lowers `readme_min_words`; see
[Configuration](#configuration).

### score

```text
$ mrt score --root examples/sample-monorepo
7 projects, average layout score 58.6, 2 complete
most missed: contributing guide (6), gitignore (5), license (5), local CI (4), tests folder (4)

project                   score  README  license  tests folder  build manifest  task runner  local CI  gitignore  contributing guide
packages/core-lib         100    yes     yes      yes           yes             yes          yes       yes        yes
packages/design-system    95     yes     yes      yes           yes             yes          yes       yes        no
...
```

The default rules describe a generic well-kept project. Real teams write their own: see
[`examples/self-made/monorepo-toolkit.json`](examples/self-made/monorepo-toolkit.json) (the
"publish-ready" layout used in Self-made) and
[`examples/configs/mastery-module.json`](examples/configs/mastery-module.json) (partial credit
for four tier folders).

### scaffold

```text
$ mrt scaffold --list
fastapi-service    FastAPI service with a health route, pinned requirements and tests
node-library       Node ES module library tested with node:test, no dependencies
python-package     Python package with src/ layout, unittest tests and ci/run.sh

$ mrt scaffold python-package billing-core --into packages --var author="Ada Lovelace"
created 9 files:
  packages/billing-core/.gitignore
  packages/billing-core/LICENSE
  packages/billing-core/Makefile
  packages/billing-core/README.md
  packages/billing-core/ci/run.sh
  packages/billing-core/pyproject.toml
  packages/billing-core/src/billing_core/__init__.py
  packages/billing-core/src/billing_core/cli.py
  packages/billing-core/tests/test_billing_core.py
```

Every built-in template scores 100 on `health` and at least 80 on `score` the moment it is
created, and its own `ci/run.sh` passes (both are tested). `--dry-run` prints the plan
without writing. It refuses to write into a non-empty folder.

A template is a folder with `template.json` and files ending in `.tmpl` (so linters in your
monorepo leave the placeholders alone). `{{var}}` is replaced in contents and `__var__` in
paths. Built-in variables: `name`, `package` (name as an identifier), `title`, `year`;
defaults come from `template.json` and `--var key=value` overrides them. Point
`scaffold.templates_dir` at your own folder of templates; same-named ones win.

### report

```bash
mrt report --root . --out monorepo-report.html
```

One page: summary cards, the graph drawing, then sortable, filterable health, layout and API
tables. Hover a health or layout cell for the detail. Light and dark mode follow the system.

## The first real user: Self-made

This toolkit lives in (and was built from five older tools in) Self-made, a personal monorepo
of about 170 projects. [`examples/self-made/`](examples/self-made/) holds a dated snapshot of
`mrt` run on it with [its own config](examples/self-made/monorepo-toolkit.json);
`scripts/snapshot-self-made.sh` refreshes it. What it showed (2026-12-07):

- **0 dependencies between 168 projects.** The graph is empty, and that is the finding:
  every project is self-contained and is published as its own repo. A `--fail-on-cycle`
  or "new edge" gate keeps it that way.
- **Health averages about 53**: 24 healthy, 61 warning, 83 critical. Most critical projects
  are study modules with no tests, no CI and no lockfile.
- **Layout score averages about 22** against the publish-ready standard (README, LICENSE,
  ROADMAP, prompts, local CI, tests, examples, contributing files, issue templates). The most
  missed items are prompts, contributing files and ROADMAP, which is exactly the work list
  for making the next project public.
- **446 endpoints in 28 projects**, mostly Express tutorials in study modules, plus the
  FastAPI and OpenAPI services of the real apps.

## Configuration

`monorepo-toolkit.json` at the root (or `--config FILE`) is deep-merged over the defaults:
objects merge, lists and values replace.

```json
{
  "projects": ["packages/*", "services/*", "apps/*", "!services/legacy-*"],
  "exclude": ["docs", "scripts", "tools"],
  "graph": { "imports": true, "ignore_imports": ["app", "src", "utils"] },
  "apis": { "include_readme": true },
  "health": {
    "stale_days": 180,
    "readme_min_words": 80,
    "healthy_at": 80,
    "warning_at": 50,
    "rules": { "tests": { "weight": 25 }, "lockfile": { "enabled": false } },
    "custom": [{ "name": "owner file", "any": ["OWNERS", "CODEOWNERS"], "weight": 5 }]
  },
  "score": {
    "complete_at": 80,
    "rules": [
      { "name": "README", "any": ["README.md", "README.rst"], "weight": 20 },
      { "name": "tests", "any": ["tests/"], "weight": 20 },
      { "name": "tiers", "all": ["01-beginner/", "02-intermediate/"], "weight": 30 },
      { "name": "verify script", "glob": "verify_*.py", "weight": 15 }
    ]
  },
  "scaffold": { "templates_dir": "tools/templates" }
}
```

- **projects**: globs for project folders, with `!` to drop matches. When empty the tool
  uses package.json `workspaces`, then `pnpm-workspace.yaml`, then every top-level folder.
  Hidden folders, `_`-prefixed folders and `node_modules`-style folders are never projects.
- **graph.ignore_imports**: module names too generic to link projects. A Python package
  name links two projects only when exactly one project owns it.
- **Layout rules**: `any` = full credit if any path exists; `all` = partial credit per path;
  `glob` = any match (`**/` searches deeper). A trailing `/` means "must be a folder".
  `health.custom` takes the same rule shape.

More: [`examples/configs/strict-health.json`](examples/configs/strict-health.json).

## Architecture

```text
src/monorepo_toolkit/
  cli.py           argparse entry point; one cmd_* function per command
  config.py        defaults, JSON loading, deep merge, validation
  discover.py      which folders are projects (globs, workspaces, pnpm, top level)
  fsutil.py        pruned os.walk (skips node_modules, .venv, dist, ...) and safe reads
  manifests.py     package.json, pyproject.toml, requirements*.txt, go.mod -> names and deps
  graph.py         edges, Tarjan cycles (iterative), layers, downstream impact
  render_graph.py  JSON / DOT / Mermaid / SVG / HTML
  apis.py          endpoint scanners (ast for Python, regex for the rest)
  health.py        the five checks + custom rules, git freshness
  score.py         layout rules (any / all / glob)
  scaffold.py      template discovery and rendering
  report.py        text, Markdown and HTML tables; the dashboard
  htmlkit.py       one stylesheet, a tiny sort/filter script, escaping
  templates/       built-in scaffold templates
```

Every command is discover -> analyse (plain dicts) -> render, so JSON output is the
same data the HTML is drawn from, and a new output format is just a renderer.

## Limits

- Static analysis only. Imports built at run time, re-exported routers or routes registered
  in loops are not seen; `app.include_router(router, prefix=...)` prefixes in another file
  are not applied.
- Express detection is a regex over `app|router|server|*Router` calls; other frameworks
  (Fastify `route({...})`, NestJS decorators, Spring, Go `http.HandleFunc`) are not yet
  covered (see the [roadmap](ROADMAP.md)).
- TOML is parsed with regexes (Python 3.9 has no `tomllib`), which covers `[project]`
  and Poetry dependency tables but not every TOML trick.
- `health` checks that tests and CI exist, not that they pass. Running them is your CI's job.
- The SVG layout is a simple layered drawing; for hundreds of edges use `-f dot` and Graphviz.

## Where it came from

It replaces five thin tools that each covered one slice for Self-made only:
`dependency-graph-analyzer` (graph, cycles, impact; it shipped a FastAPI server and a
Next.js front end), `api-catalog-generator` (regex route scan, HTML portal),
`monorepo-health-dashboard` (Postgres-backed dashboard that ran `npm test` and audits in
every project), `project-scaffolding-system` (a Node CLI with React/API/Python templates)
and `portfolio-analytics` (completeness scores for study modules, kept as
`examples/configs/mastery-module.json`). The ideas carried over; the servers, databases and
dependencies did not.

## Development

```bash
make ci          # ci/run.sh: preflight, static, unit, e2e, selfmade
make ci-fast     # preflight, static, unit
make examples    # regenerate examples/sample-output after changing output
```

CI runs locally (`ci/run.sh`), with a `.venv` holding only pytest and pyflakes. The
`selfmade` stage runs the toolkit on the Self-made checkout it lives in and prints `SKIP:`
anywhere else. Growing the project with Claude: see [`docs/prompts/`](docs/prompts/) and
the [roadmap](ROADMAP.md).

## Contributing

Issues and pull requests are welcome, from first-time contributors too. See
[CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE) © 2026 Noel Khan
