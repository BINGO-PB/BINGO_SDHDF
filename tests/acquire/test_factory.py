"""tests/acquire/test_factory.py

The DI composition root: builds the (controller, frame source, stream)
pipeline for every backend (BRAM/SPEAD) and transport (UDP/Unix) pairing.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import pytest
from uirapuru_acquire.adapters.bram_source import BramFrameSource
from uirapuru_acquire.adapters.casperfpga_adapter import CasperfpgaSkarabController
from uirapuru_acquire.adapters.fake_skarab import FakeFrameSource, FakeSkarabController
from uirapuru_acquire.adapters.spead_receiver import SocketFrameSource
from uirapuru_acquire.adapters.udp_stream_server import UdpStreamServer
from uirapuru_acquire.adapters.unix_stream_server import UnixStreamServer
from uirapuru_acquire.application.factory import build_pipeline


def test_factory_simulate_spead_udp_defaults() -> None:
    controller, source, stream = build_pipeline({"simulate": True, "nchannels": 512})
    assert isinstance(controller, FakeSkarabController)
    assert isinstance(source, FakeFrameSource)
    assert isinstance(stream, UdpStreamServer)


def test_factory_simulate_bram_unix() -> None:
    controller, source, stream = build_pipeline(
        {"simulate": True, "mode": "bram", "transport": "unix", "nchannels": 512}
    )
    assert isinstance(controller, FakeSkarabController)
    assert isinstance(source, BramFrameSource)
    assert isinstance(stream, UnixStreamServer)


def test_factory_simulate_bram_udp() -> None:
    controller, source, stream = build_pipeline(
        {"simulate": True, "mode": "bram", "transport": "udp", "nchannels": 256}
    )
    assert isinstance(controller, FakeSkarabController)
    assert isinstance(source, BramFrameSource)
    assert isinstance(stream, UdpStreamServer)


def test_factory_real_spead_udp() -> None:
    controller, source, stream = build_pipeline({"simulate": False, "skarab_host": "10.0.0.3"})
    assert isinstance(controller, CasperfpgaSkarabController)
    assert isinstance(source, SocketFrameSource)
    assert isinstance(stream, UdpStreamServer)


def test_factory_real_spead_unix() -> None:
    controller, source, stream = build_pipeline({"simulate": False, "transport": "unix"})
    assert isinstance(controller, CasperfpgaSkarabController)
    assert isinstance(source, SocketFrameSource)
    assert isinstance(stream, UnixStreamServer)


def test_factory_unknown_mode_raises() -> None:
    with pytest.raises(ValueError):
        build_pipeline({"simulate": True, "mode": "unknown"})


def test_factory_unknown_transport_raises() -> None:
    with pytest.raises(ValueError):
        build_pipeline({"simulate": True, "transport": "unknown"})
