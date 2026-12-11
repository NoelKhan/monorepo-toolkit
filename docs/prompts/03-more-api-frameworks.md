# 03: More API frameworks

## Context (read these first)

- `README.md` (commands, configuration, limits)
- `src/monorepo_toolkit/apis.py` (`_scanner_for`, `EXPRESS`, `Endpoint`)
- `tests/test_apis.py`
- `examples/sample-monorepo/` (where a new sample service would go)
- `tests/conftest.py` (the `tree` fixture builds throwaway monorepos)

monorepo-toolkit is a stdlib-only Python 3.9+ CLI (`bin/mrt`); every command is discover ->
analyse into plain dicts -> render.

## Goal

Extend `mrt apis` with four scanners: Fastify (`fastify.get('/x')` and
`fastify.route({ method: 'GET', url: '/x' })`), NestJS controllers (`@Controller('cats')` on
the class plus `@Get(':id')` on methods, joined into `/cats/:id`), Go (`http.HandleFunc`,
`mux.HandleFunc`, chi `r.Get`, gin `r.GET`), and Spring (`@RequestMapping` on the class plus
`@GetMapping`/`@PostMapping` on methods). Each gets its own `kind` value. Regex is fine for
TypeScript, Go and Java; keep each scanner a small function.

## Constraints

- Standard library only in `src/`; no new runtime dependencies.
- Never execute a project's code or commands; read files and git metadata only.
- Python 3.9 syntax; functions under flake8 complexity 10; line length 120; black.
- Write the tests first. If any committed output changes, run `make examples` and commit it.

## Acceptance criteria

- [ ] Each framework has at least three tests: plain route, prefixed route, and a near miss that must not match (a client call such as `http.Get(url)` in Go)
- [ ] A new synthetic `services/catalog-go/` (Go, chi) in the sample monorepo shows up in `make examples` output
- [ ] `mrt apis --root examples/sample-monorepo` lists the new kinds in its summary line
- [ ] `ci/run.sh` passes; the README `apis` section and Limits are updated

## Out of scope

- Parsing request/response types
- Following routes registered in loops or via reflection

## Done means

Every acceptance criterion passes, `ROADMAP.md` moves this item from Next to Now, and the
pull request description pastes the new command's real output.
