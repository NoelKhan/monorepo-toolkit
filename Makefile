# Bytecode goes to .data/pycache so nothing lands in the source tree or ~/Library/Caches.
export PYTHONPYCACHEPREFIX := $(CURDIR)/.data/pycache
export PIP_CACHE_DIR := $(CURDIR)/.data/pip-cache
SAMPLE := examples/sample-monorepo

.PHONY: ci ci-fast test demo examples snapshot
ci:
	ci/run.sh
ci-fast:
	ci/run.sh --fast
test:
	.venv/bin/python -m pytest -q -p no:cacheprovider
demo:
	bin/mrt projects --root $(SAMPLE)
	bin/mrt graph --root $(SAMPLE)
	bin/mrt graph --root $(SAMPLE) --impact packages/core-lib
	bin/mrt apis --root $(SAMPLE)
	bin/mrt health --root $(SAMPLE) --no-git
	bin/mrt score --root $(SAMPLE)
	bin/mrt scaffold --list
	bin/mrt report --root $(SAMPLE) --no-git --out .data/demo/report.html
	@echo "open .data/demo/report.html"
examples:
	python3 scripts/build_examples.py
snapshot:
	scripts/snapshot-self-made.sh
