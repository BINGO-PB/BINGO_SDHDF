# Makefile — development environment tooling for BINGO_SDHDF.
#
# The main SDHDF engine runs in the project venv (.venv); the telescope
# control/acquisition applications (and their conda Python 2.7 field runtime)
# live in the separate UIRAPURU project. This Makefile additionally builds an
# optional MPI-enabled h5py environment for parallel writes and the bitshuffle
# filter (see tools/build_parallel_h5py.sh).

.PHONY: env-mpi test lint

## env-mpi — build a conda env with parallel h5py (mpio) + bitshuffle filter.
env-mpi:
	bash tools/build_parallel_h5py.sh

## test — run the test suite with the project venv.
test:
	.venv/bin/python -m pytest -q

## lint — run the quality gates (ruff + mypy).
lint:
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .
	.venv/bin/mypy src
