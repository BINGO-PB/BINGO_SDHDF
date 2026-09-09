"""uirapuru_telescope/apps/uirapuru_orchestrator/src/uirapuru_orchestrator/orchestrator.py

Spawns the recording client (``uirapuru_record``) and the acquisition
controller (``uirapuru_acquire``) as subprocesses, then stops them in the
right order (controller first, then the recorder finalizes the SDHDF file).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import signal
import subprocess
import time
from dataclasses import dataclass
from threading import Event


@dataclass
class Orchestrator:
    """Coordinates the acquire/record subprocess lifecycle."""

    record_cmd: list[str]
    acquire_cmd: list[str]
    settle: float = 0.5
    log = None

    def run(self, duration: float | None = None, stop_event: Event | None = None) -> int:
        """Start both processes and return the acquire exit code."""
        if self.log is not None:
            self.log.info("starting recorder: %s", " ".join(self.record_cmd))
        record = subprocess.Popen(self.record_cmd)
        time.sleep(self.settle)  # let the recorder bind its UDP socket

        if self.log is not None:
            self.log.info("starting acquire: %s", " ".join(self.acquire_cmd))
        acquire = subprocess.Popen(self.acquire_cmd)

        deadline = time.time() + duration if duration else None
        try:
            while True:
                if stop_event is not None and stop_event.is_set():
                    break
                if deadline is not None and time.time() >= deadline:
                    break
                if acquire.poll() is not None:
                    break
                time.sleep(0.2)
        finally:
            self.stop(acquire, record)
        return acquire.returncode if acquire.returncode is not None else 0

    def stop(self, acquire: subprocess.Popen, record: subprocess.Popen) -> None:
        """Stop the controller first, then let the recorder finalize."""
        if self.log is not None:
            self.log.info("stopping acquire")
        self._terminate(acquire)
        if self.log is not None:
            self.log.info("stopping recorder")
        self._terminate(record)

    @staticmethod
    def _terminate(process: subprocess.Popen) -> None:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
