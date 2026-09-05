"""src/uirapuru_control/adapters/local_launcher.py

Local subprocess launcher implementing :class:`ProcessLauncherPort`: spawns
``uirapuru_record`` on the same machine from an :class:`AcquisitionSpec`.
Exposes :meth:`LocalProcessLauncher.spawn_command` so tests/other callers can
spawn arbitrary argv (used to validate the stop/poll lifecycle without a full
observation).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from uirapuru_control.application.launch import RECORD_SCRIPT_REL, build_record_args, write_metadata
from uirapuru_control.domain.models import AcquisitionSpec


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
        self._repo_root = repo_root or Path(__file__).resolve().parents[3]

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
