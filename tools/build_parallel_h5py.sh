#!/usr/bin/env bash
# tools/build_parallel_h5py.sh
#
# Build a conda environment with a parallel (MPI) h5py plus the bitshuffle
# filter plugin, so bingo_sdhdf can use parallel writes (mpio) and bitshuffle
# compression. Uses conda/miniforge.
#
# Usage:
#   bash tools/build_parallel_h5py.sh [env-name]
#   PY_VERSION=3.12 bash tools/build_parallel_h5py.sh bingo-sdhdf-mpi
set -euo pipefail

ENV_NAME="${1:-bingo-sdhdf-mpi}"
PY_VERSION="${PY_VERSION:-3.12}"

CONDA="${CONDA_EXE:-$(command -v conda || true)}"
if [[ -z "${CONDA}" ]]; then
  echo "conda not found (set CONDA_EXE)." >&2
  exit 1
fi

echo "==> Creating conda env '${ENV_NAME}' (python ${PY_VERSION})"
"${CONDA}" create -y -n "${ENV_NAME}" "python=${PY_VERSION}" \
  "hdf5=*=*mpi*" openmpi mpi4py

echo "==> Building h5py from source with MPI support"
"${CONDA}" run -n "${ENV_NAME}" pip install --no-binary=h5py "h5py[mpi]"

echo "==> Installing hdf5plugin (bitshuffle filter)"
"${CONDA}" run -n "${ENV_NAME}" pip install hdf5plugin

echo "==> Verifying"
"${CONDA}" run -n "${ENV_NAME}" python - <<'PY'
import h5py
import hdf5plugin
from mpi4py import MPI

print("h5py:", h5py.version.info)
print("mpi rank:", MPI.COMM_WORLD.rank)
print("hdf5plugin:", hdf5plugin.version)
with h5py.File("mpi_test.h5", "w", driver="mpio", comm=MPI.COMM_WORLD) as f:
    f.create_dataset("x", data=[MPI.COMM_WORLD.rank])
print("parallel h5py write OK")
PY
rm -f mpi_test.h5

echo "==> Done. Activate with: conda activate ${ENV_NAME}"
