"""uirapuru_telescope/apps/uirapuru_control/src/uirapuru_control/adapters/local_launcher.py

Local subprocess launchers implementing :class:`ProcessLauncherPort`: spawn
the acquisition software on the same machine from an :class:`AcquisitionSpec`.
:class:`LocalProcessLauncher` spawns ``uirapuru_record`` alone (Fase 5) and
:class:`OrchestratorLocalLauncher` spawns ``uirapuru_orchestrator`` — the AS
that coordinates ``uirapuru_acquire`` + ``uirapuru_record`` — used by the
Fase 6 E2E/composition root in loopback. Both expose
:meth:`LocalProcessLauncher.spawn_command` so tests/other callers can spawn
arbitrary argv (used to validate the stop/poll lifecycle without a full
observation).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import socket
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from uirapuru_control.application.launch import (
    ORCHESTRATOR_SCRIPT_REL,
    RECORD_SCRIPT_REL,
    build_orchestrator_args,
    build_record_args,
    write_metadata,
)
from uirapuru_control.domain.models import AcquisitionSpec


def _free_udp_port() -> int:
    """Pick a free ephemeral UDP port for the data stream."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _default_apps_root() -> Path:
    """Locate the directory that holds the Uirapuru app entry scripts.

    After the S2 move of this package into the ``uirapuru_telescope``
    workspace, ``parents[3]`` is no longer the repo root. Walk up until the
    ``uirapuru_orchestrator`` entry point is found (in the current layout it
    still lives at the repository root; once apps move into the workspace in
    S3/S4 this marker moves with them and the same walk keeps working).
    """
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ORCHESTRATOR_SCRIPT_REL).is_file():
            return parent
    return here.parents[3]  # pragma: no cover - defensive fallback


class LocalProcess:
    """Handle over a :class:`subprocess.Popen` process."""

    def __init__(self, process: subprocess.Popen[str]) -> None:
        self._process = process

    def stop(self, timeout_s: float) -> None:
        """Terminate gracefully; force-kill if it does not exit in time."""
        self._process.terminate()
        try:
            self._process.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()

    def kill(self) -> None:
        """Force-kill the process."""
        self._process.kill()

    def poll(self) -> int | None:
        """Return the exit code, or ``None`` while the process is running."""
        return self._process.poll()


class LocalProcessLauncher:
    """Spawns the acquisition software as a local subprocess."""

    def __init__(
        self,
        *,
        python: str | None = None,
        repo_root: Path | None = None,
    ) -> None:
        self._python = python or sys.executable
        self._repo_root = repo_root or _default_apps_root()

    def _record_script(self) -> Path:
        return self._repo_root / RECORD_SCRIPT_REL

    def spawn_command(self, argv: Sequence[str]) -> LocalProcess:
        """Spawn an arbitrary command and return a :class:`LocalProcess`."""
        process = subprocess.Popen(
            list(argv),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return LocalProcess(process)

    def spawn(self, spec: AcquisitionSpec) -> LocalProcess:
        """Spawn ``uirapuru_record`` for ``spec`` (metadata written on disk)."""
        metadata_path = write_metadata(spec, Path(spec.output_path))
        argv = build_record_args(
            spec,
            python=self._python,
            script=self._record_script(),
            metadata_path=metadata_path,
        )
        return self.spawn_command(argv)


class OrchestratorLocalLauncher(LocalProcessLauncher):
    """Spawns ``uirapuru_orchestrator`` (simulate) as the acquisition process.

    The orchestrator starts ``uirapuru_acquire`` + ``uirapuru_record`` and
    stops them in the correct order (controller first, recorder finalizes the
    SDHDF file); used by the Fase 6 E2E and the CLI composition root in
    loopback (no hardware).
    """

    def __init__(
        self,
        *,
        python: str | None = None,
        repo_root: Path | None = None,
        acquire_python: str | None = None,
        record_python: str | None = None,
        db_url: str | None = None,
        bind_port: int | None = None,
        simulate: bool = True,
    ) -> None:
        super().__init__(python=python, repo_root=repo_root)
        self._acquire_python = acquire_python
        self._record_python = record_python
        self._db_url = db_url
        self._bind_port = bind_port
        self._simulate = simulate

    def _orchestrator_script(self) -> Path:
        return self._repo_root / ORCHESTRATOR_SCRIPT_REL

    def spawn(self, spec: AcquisitionSpec) -> LocalProcess:
        """Spawn ``uirapuru_orchestrator`` for ``spec`` (metadata on disk).

        When no data port was configured, a free ephemeral UDP port is
        picked for the acquire/record data stream.
        """
        metadata_path = write_metadata(spec, Path(spec.output_path))
        bind_port = self._bind_port if self._bind_port is not None else _free_udp_port()
        argv = build_orchestrator_args(
            spec,
            python=self._python,
            script=self._orchestrator_script(),
            metadata_path=metadata_path,
            db_url=self._db_url,
            simulate=self._simulate,
            acquire_python=self._acquire_python,
            record_python=self._record_python,
            bind_port=bind_port,
        )
        return self.spawn_command(argv)
