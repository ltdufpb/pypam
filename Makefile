.PHONY: help setup image run test

help:
	@echo "make setup   prepares Python and Podman for the current user"
	@echo "make image   builds the images that run the programs; again after changing sandbox/requirements.txt"
	@echo "make run     starts PyPAM at http://localhost:8000"
	@echo "make test    runs all the tests"

setup:
	test -d .venv || python3 -m venv .venv
	.venv/bin/pip install --quiet -r requirements.txt
	systemctl --user enable --now podman.socket

image:
	./build-images.sh

run:
	.venv/bin/python -m pypam

test:
	.venv/bin/pytest -n 6 --dist worksteal tests/
