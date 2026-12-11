# 04: Cross-file router prefixes

## Context (read these first)

- `README.md` (commands, configuration, limits)
- `src/monorepo_toolkit/apis.py` (`_prefixes`, `_python_routes`, `scan_project`)
- `examples/sample-monorepo/services/billing-api/billing_api/main.py`
- `tests/test_apis.py`
- `tests/conftest.py` (the `tree` fixture builds throwaway monorepos)

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`); every command is discover ->
analyse into plain dicts -> render.

## Goal

Today a FastAPI `APIRouter(prefix=...)` or Flask `Blueprint(url_prefix=...)` prefix is
applied only when routes and router live in one file. Real services define routers in
`routers/users.py` and mount them in `main.py` with `app.include_router(users.router,
prefix="/v1")` or `app.register_blueprint(bp, url_prefix="/admin")`. Do a two-pass scan per
project: first collect routers and where they are mounted (resolving `from .routers import
users` style imports inside the same project), then emit routes with the full prefix chain.

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax; functions under flake8 complexity 10; line length 120; black.
- Write the tests first. If any committed output changes, run `make examples` and commit it.

## Acceptance criteria

- [ ] A test project with `main.py` mounting `routers/users.py` under `/v1` (router prefix `/users`) reports `GET /v1/users/{id}`
- [ ] Nested routers (router included into router) chain prefixes
- [ ] A router mounted twice yields both paths; an unmounted router keeps its own prefix
- [ ] The sample's billing-api moves its invoice router to its own file and the committed outputs stay identical apart from the `where` column
- [ ] `ci/run.sh` passes; the Limits section of the README is updated

## Out of scope

- Prefixes computed at run time (f-strings, settings)
- Cross-project mounting

## Done means

Every acceptance criterion passes, `ROADMAP.md` moves this item from Next to Now, and the
pull request description pastes the new command's real output.
