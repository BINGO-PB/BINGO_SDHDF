"""uirapuru_telescope/apps/uirapuru_acquire/src/uirapuru_acquire/application/factory.py

Composition root for the acquisition controller: builds the ``(controller,
frame source, stream server)`` pipeline by dependency injection from the
resolved configuration, so different backends (BRAM or SPEAD) and transports
(UDP or Unix socket) are selected without changing the use case.

# BINGO Collaboration
# @BINGO-PB
"""

from uirapuru_acquire.adapters.bram_source import BramFrameSource
from uirapuru_acquire.adapters.casperfpga_adapter import CasperfpgaSkarabController
from uirapuru_acquire.adapters.fake_skarab import FakeFrameSource, FakeSkarabController
from uirapuru_acquire.adapters.spead_receiver import SocketFrameSource
from uirapuru_acquire.adapters.udp_stream_server import UdpStreamServer
from uirapuru_acquire.adapters.unix_stream_server import UnixStreamServer


def build_pipeline(cfg):
    """Return ``(controller, source, stream)`` for a resolved config dict.

    ``cfg`` keys used: ``simulate``, ``skarab_host``, ``bitstream``,
    ``nchannels``, ``rate_hz``, ``mode`` (``bram`` or ``spead``) and
    ``transport`` (``udp`` or ``unix``).
    """
    simulate = cfg.get("simulate", False)
    nchannels = cfg.get("nchannels", 1024)

    if simulate:
        controller = FakeSkarabController(
            host=cfg.get("skarab_host", "fake-skarab"), nchannels=nchannels
        )
    else:
        controller = CasperfpgaSkarabController(
            cfg.get("skarab_host", "10.0.0.3"), bitstream=cfg.get("bitstream") or None
        )

    mode = cfg.get("mode", "spead")
    if mode == "bram":
        source = BramFrameSource(controller, nchannels=nchannels)
    elif mode == "spead":
        if simulate:
            source = FakeFrameSource(controller, rate_hz=cfg.get("rate_hz", 20.0))
        else:
            source = SocketFrameSource()
    else:
        raise ValueError("unknown acquisition mode %r (use 'bram' or 'spead')" % (mode,))

    transport = cfg.get("transport", "udp")
    if transport == "unix":
        stream = UnixStreamServer()
    elif transport == "udp":
        stream = UdpStreamServer()
    else:
        raise ValueError("unknown transport %r (use 'udp' or 'unix')" % (transport,))

    return controller, source, stream
