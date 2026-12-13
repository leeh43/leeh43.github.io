# Commands for the site (docs/SPEC.md section 2). `make` alone lists them.
#
# The virtual environment is used when it exists. CI installs into its own Python instead.
PY = $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

# DRAFTS=1 includes posts marked draft: true. It works with build, serve, check and shots,
# which all build first: a draft can be read, validated and screenshotted before it is published.
DRAFTS ?=
# make post title="..." reads the title from the environment, so quotes in it are safe.
export title

.DEFAULT_GOAL := help
.PHONY: help setup build serve check shots post clean test

help:
	@echo 'make setup             create .venv and install requirements.txt'
	@echo 'make build             build the site into dist/'
	@echo 'make serve             build, then serve dist/ at http://localhost:8000'
	@echo 'make check             build, then run the quality gates on dist/'
	@echo 'make shots             build, then screenshot key pages at 1440, 820 and 390 px into .shots/'
	@echo 'make post title="..."  scaffold a new draft post'
	@echo 'make test              build the fixture site and test the engine'
	@echo 'make clean             remove dist/ and .shots/'
	@echo ''
	@echo 'DRAFTS=1 with build, serve, check or shots includes the draft posts.'

setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt

build:
	$(PY) tools/build.py $(if $(filter-out 0 no false,$(DRAFTS)),--drafts)

serve: build
	$(PY) tools/serve.py dist --port 8000

check: build
	$(PY) tools/check.py dist

# With DRAFTS=1 the build holds the drafts, and shots.py adds one set of images per draft.
shots: build
	$(PY) tools/shots.py --dist dist --out .shots

post:
	@test -n "$$title" || { echo 'usage: make post title="Post title"' >&2; exit 2; }
	@$(PY) tools/build.py --new-post "$$title"

clean:
	rm -rf dist .shots

# Builds the fictional site in tools/fixtures/ into a temporary directory, runs the quality
# gates on it, then runs the engine's own tests. Never touches content/ or dist/.
test:
	@tmp="$$(mktemp -d)" && trap 'rm -rf "$$tmp"' EXIT && \
	$(PY) tools/build.py --content tools/fixtures/content --out "$$tmp/site" && \
	$(PY) tools/check.py "$$tmp/site" && \
	$(PY) -m unittest discover -s tools -p 'test_*.py'
