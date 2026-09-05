#!/usr/bin/env python
"""uirapuru_orchestrator/uirapuru_orchestrator.py

Uirapuru acquisition orchestrator CLI.

Starts ``uirapuru_record`` and ``uirapuru_acquire`` as separate processes on
the same machine and coordinates their lifecycle (acquire streams UDP to the
recorder; on stop the recorder finalizes the SDHDF file and registers the
product).

Usage:
    python uirapuru_orchestrator.py --output obs.hdf --metadata observation_metadata.json \
        --db-url sqlite:///catalog.db --duration 10 --simulate

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import argparse
import signal
import sys
import threading
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from uirapuru_orchestrator.orchestrator import Orchestrator

_REPO_ROOT = Path(__file__).resolve().parents[1]
_ACQUIRE = _REPO_ROOT / "uirapuru_acquire" / "uirapuru_acquire.py"
_RECORD = _REPO_ROOT / "uirapuru_record" / "uirapuru_record.py"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uirapuru_orchestrator",
        description="Starts/stops the Uirapuru acquire + record processes.",
    )
    parser.add_argument("--output", required=True, help="Output SDHDF file path")
    parser.add_argument("--metadata", required=True, help="Observation-metadata JSON template")
    parser.add_argument("--bind-port", type=int, default=9000, help="UDP port for the data stream")
    parser.add_argument("--db-url", help="Database URL for catalog registration")
    parser.add_argument("--no-register", action="store_true", help="Do not register in the catalog")
    parser.add_argument(
        "--duration", type=float, default=10.0, help="Acquisition duration in seconds"
    )
    parser.add_argument(
        "--simulate", action="store_true", help="Use the simulated SKARAB controller"
    )
    parser.add_argument(
        "--acquire-python",
        default=sys.executable,
        help="Python interpreter for uirapuru_acquire (e.g. conda py2.7)",
    )
    parser.add_argument(
        "--record-python", default=sys.executable, help="Python interpreter for uirapuru_record"
    )
    parser.add_argument("--nchannels", type=int, default=1024, help="Number of spectrum channels")
    parser.add_argument(
        "--mode",
        choices=["bram", "spead"],
        default="spead",
        help="Acquisition data source: BRAM registers or SPEAD",
    )
    parser.add_argument(
        "--transport",
        choices=["udp", "unix"],
        default="udp",
        help="Stream transport to the recording client",
    )
    parser.add_argument("--unix-socket", default="", help="Unix socket path (--transport unix)")
    parser.add_argument(
        "--flush-interval",
        type=int,
        default=None,
        help="Record: flush + history line every N frames",
    )
    parser.add_argument("--compression", default=None, help="SDHDF data filter, e.g. gzip")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    record_cmd = [
        args.record_python,
        str(_RECORD),
        "--bind-port",
        str(args.bind_port),
        "--output",
        args.output,
        "--metadata",
        args.metadata,
        # the recorder stays up slightly longer so it never stops before the
        # controller finishes streaming
        "--duration",
        str(args.duration + 2.0),
        "--nchannels",
        str(args.nchannels),
    ]
    if args.transport == "unix":
        record_cmd += ["--transport", "unix", "--unix-socket", args.unix_socket]
    if args.flush_interval:
        record_cmd += ["--flush-interval", str(args.flush_interval)]
    if args.compression:
        record_cmd += ["--compression", args.compression]
    if args.db_url and not args.no_register:
        record_cmd += ["--db-url", args.db_url]

    acquire_cmd = [
        args.acquire_python,
        str(_ACQUIRE),
        "--output-host",
        "127.0.0.1",
        "--output-port",
        str(args.bind_port),
        "--duration",
        str(args.duration),
        "--nchannels",
        str(args.nchannels),
    ]
    if args.mode != "spead":
        acquire_cmd += ["--mode", args.mode]
    if args.transport == "unix":
        acquire_cmd += ["--transport", "unix", "--unix-socket", args.unix_socket]
    if args.simulate:
        acquire_cmd += ["--simulate"]

    stop_event = threading.Event()

    def on_signal(signum, frame):
        stop_event.set()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    orchestrator = Orchestrator(record_cmd, acquire_cmd)
    return orchestrator.run(duration=args.duration + 2.0, stop_event=stop_event)


if __name__ == "__main__":
    sys.exit(main())
