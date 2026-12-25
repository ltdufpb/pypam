# PyPAM 2: a static site where Python runs in the browser.
PYTHON ?= python3
PORT ?= 8000
VENV = .venv/bin

.PHONY: help setup site run test native codemirror

help:
	@echo "make setup       tools for the tests (only once)"
	@echo "make site        create site/, which is what gets published"
	@echo "make run         open PyPAM 2 on this computer: http://localhost:$(PORT)"
	@echo "make test        run all the tests"
	@echo "make native      compile native/blit.c again (needs clang and lld)"
	@echo "make codemirror  build the editor again (needs npm)"

setup:
	test -d .venv || $(PYTHON) -m venv .venv
	$(VENV)/pip install -q -r tests/requirements.txt

site:
	$(PYTHON) build.py

run: site
	$(PYTHON) serve.py $(PORT)

test: site
	$(VENV)/pytest -q -n 6 tests

native:
	clang --target=wasm32 -O3 -msimd128 -nostdlib -ffreestanding -Wall -Werror \
		-Wl,--no-entry,--import-memory,--export=__stack_pointer,-z,stack-size=1024,--strip-all -o web/blit.wasm native/blit.c
	chmod 644 web/blit.wasm
	$(PYTHON) native/check.py web/blit.wasm

codemirror:
	./build-codemirror.sh
