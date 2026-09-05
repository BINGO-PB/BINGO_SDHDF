#!/usr/bin/env python
"""uirapuru_acquire/uirapuru_acquire.py

Uirapuru acquisition controller CLI.

Connects to a SKARAB board (real ``casperfpga`` or ``--simulate``), loads the
FPG, applies initial register values, reports status/properties with ANSI
colors, then streams data frames over UDP to the recording client
(``uirapuru_record``). Parameters come from a TOML file and/or the CLI;
``--daemon`` detaches into the background and logs go to ``/var/log/uirapuru``.

Usage:
    python uirapuru_acquire.py --simulate --output-host 127.0.0.1 --output-port 9000 --duration 10
    python uirapuru_acquire.py --config uirapuru.toml --daemon

# BINGO Collaboration
# @BINGO-PB
"""

import argparse
import os
import signal
import sys
import threading

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from uirapuru_acquire import daemon
from uirapuru_acquire import logger as uirapuru_logger
from uirapuru_acquire.application.acquire import AcquisitionFlow
from uirapuru_acquire.application.factory import build_pipeline
from uirapuru_acquire.config import load_config, merge_sections

DEFAULTS = {
    "acquire": {
        "skarab_host": "10.0.0.3",
        "bitstream": "",
        "source_port": 9999,
        "output_host": "127.0.0.1",
        "output_port": 9000,
        "duration": 0.0,
        "nchannels": 1024,
        "rate_hz": 20.0,
        "daemon": False,
        "simulate": False,
        "mode": "spead",
        "transport": "udp",
        "unix_socket": "",
        "log_dir": "/var/log/uirapuru",
        "color": True,
    },
    "skarab": {
        "init": {},
    },
}


def build_parser():
    parser = argparse.ArgumentParser(
        prog="uirapuru_acquire",
        description="Uirapuru acquisition controller (SKARAB + UDP stream).",
    )
    parser.add_argument("--config", help="TOML configuration file")
    parser.add_argument("--skarab-host", help="SKARAB IP or hostname")
    parser.add_argument("--fpg", "--bitstream", dest="bitstream",
                        help="FPG bitstream file to load")
    parser.add_argument("--source-port", type=int,
                        help="UDP port for SPEAD packets from the SKARAB")
    parser.add_argument("--output-host", help="Recording client host")
    parser.add_argument("--output-port", type=int,
                        help="Recording client UDP port")
    parser.add_argument("--mode", choices=["bram", "spead"],
                        help="Acquisition data source: BRAM registers or SPEAD")
    parser.add_argument("--transport", choices=["udp", "unix"],
                        help="Stream transport to the recording client")
    parser.add_argument("--unix-socket", help="Unix socket path (--transport unix)")
    parser.add_argument("--duration", type=float,
                        help="Acquisition duration in seconds (0 = until stopped)")
    parser.add_argument("--nchannels", type=int,
                        help="Number of spectrum channels")
    parser.add_argument("--rate-hz", type=float,
                        help="Frame production rate (simulate mode)")
    parser.add_argument("--init", metavar="KEY=VALUE", action="append",
                        help="Initial register value (repeatable)")
    parser.add_argument("--daemon", action="store_true",
                        help="Run in the background")
    parser.add_argument("--simulate", action="store_true",
                        help="Use a simulated SKARAB (no hardware)")
    parser.add_argument("--log-dir", help="Log directory (default /var/log/uirapuru)")
    parser.add_argument("--no-color", action="store_true",
                        help="Disable ANSI colors in status output")
    return parser


def _parse_init(entries):
    """Turn ``['KEY=VALUE', ...]`` into a dict with numeric coercion."""
    init = {}
    for entry in entries or ():
        key, _, value = entry.partition("=")
        key = key.strip()
        text = value.strip()
        if text.lstrip("-").isdigit():
            parsed = int(text)
        else:
            try:
                parsed = float(text)
            except ValueError:
                parsed = text
        init[key] = parsed
    return init


def main(argv=None):
    args = build_parser().parse_args(argv)

    file_cfg = {}
    if args.config:
        file_cfg = load_config(args.config)

    cli_values = {}
    for name in ("skarab_host", "bitstream", "source_port", "output_host",
                 "output_port", "duration", "nchannels", "rate_hz",
                 "daemon", "simulate", "mode", "transport", "unix_socket",
                 "log_dir"):
        value = getattr(args, name)
        if value is not None:
            cli_values[name] = value
    if args.no_color:
        cli_values["color"] = False

    cfg = merge_sections(DEFAULTS, file_cfg, {"acquire": cli_values})["acquire"]
    init_values = _parse_init(args.init)
    init_values.update((file_cfg.get("skarab", {}) or {}).get("init", {}) or {})

    log = uirapuru_logger.build_logger("uirapuru_acquire", log_dir=cfg["log_dir"])
    if cfg["daemon"]:
        daemon.daemonize()

    controller, source, stream = build_pipeline(cfg)
    stop_event = threading.Event()

    def on_signal(signum, frame):
        stop_event.set()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    # the unix transport addresses the client by socket path instead of
    # host:port; the stream server interprets ``target_host`` as the path
    target_host = cfg["unix_socket"] or cfg["output_host"]
    target_port = 0 if cfg["transport"] == "unix" else cfg["output_port"]

    flow = AcquisitionFlow(controller, source, stream, log,
                           bitstream=cfg["bitstream"],
                           init_values=init_values,
                           color=cfg["color"])
    flow.run(source_port=cfg["source_port"],
             target_host=target_host,
             target_port=target_port,
             duration=cfg["duration"] or None,
             stop_event=stop_event)
    return 0


if __name__ == "__main__":
    sys.exit(main())
