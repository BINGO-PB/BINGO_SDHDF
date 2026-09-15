"""tests/acquire/test_spead_source.py

Round trip over the real SPEAD path: the SKARAB-side emitter
(:class:`SpeadStreamServer`) produces INAF heaps and the Python 3 receiver
(:class:`SpeadFrameSource`) decodes them back into ``URPU`` frames.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import socket
import time

import numpy as np
import pytest

from uirapuru_acquire.frame import pack_frame, unpack_frame
from uirapuru_acquire.receiver.spead_source import SpeadFrameSource
from uirapuru_acquire.skarab.adapters.spead_stream_server import (
    PAYLOAD_WORD_BYTES,
    TIMESTAMP_SCALE_HZ,
    SpeadStreamServer,
)

pytest.importorskip("spead2")

_NCHANNELS = 8
_SYNC_TIME = 1000
_CHUNK_FRAMES = 2


def _free_udp_port() -> int:
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])
    finally:
        probe.close()


def _pack(acc_n: int, timestamp: float, spectrum: np.ndarray) -> bytes:
    return pack_frame(acc_n, timestamp, spectrum)


def _drain(source: SpeadFrameSource, expected: int, timeout: float = 5.0) -> list[bytes]:
    frames: list[bytes] = []
    deadline = time.monotonic() + timeout
    while len(frames) < expected and time.monotonic() < deadline:
        frame = source.receive(timeout=0.05)
        if frame is not None:
            frames.append(frame)
    return frames


def test_decodes_frames_sent_over_spead() -> None:
    port = _free_udp_port()
    source = SpeadFrameSource(nchannels=_NCHANNELS, n_pols=1, payload_word_bytes=PAYLOAD_WORD_BYTES)
    source.open(port)
    server = SpeadStreamServer(nchannels=_NCHANNELS, n_pols=1, sync_time=_SYNC_TIME)
    server.open("127.0.0.1", port)
    try:
        spectra = [np.arange(_NCHANNELS, dtype="f4") + index for index in range(3)]
        for index, spectrum in enumerate(spectra):
            server.send(_pack(100 + index, _SYNC_TIME + index, spectrum))
        frames = _drain(source, len(spectra))
        stats = source.stats()
    finally:
        server.close()
        source.close()

    assert len(frames) == len(spectra)
    for index, frame in enumerate(frames):
        acc_n, timestamp, spectrum = unpack_frame(frame)
        assert acc_n == 100 + index
        assert timestamp == pytest.approx(_SYNC_TIME + index, abs=0.01)
        np.testing.assert_allclose(spectrum, spectra[index], rtol=1e-6)
    assert stats.heaps == len(spectra)
    assert stats.frames == len(spectra)
    assert stats.dropped == 0


def test_chunks_frames_in_batches() -> None:
    port = _free_udp_port()
    source = SpeadFrameSource(
        nchannels=_NCHANNELS,
        n_pols=1,
        payload_word_bytes=PAYLOAD_WORD_BYTES,
        chunk_frames=_CHUNK_FRAMES,
    )
    source.open(port)
    server = SpeadStreamServer(nchannels=_NCHANNELS, n_pols=1, sync_time=_SYNC_TIME)
    server.open("127.0.0.1", port)
    try:
        for index in range(5):
            server.send(_pack(index, _SYNC_TIME + index, np.arange(_NCHANNELS, dtype="f4")))
        frames = _drain(source, 5)
        stats = source.stats()
    finally:
        server.close()
        source.close()

    assert len(frames) == 5
    assert stats.chunks >= 3  # 5 frames with chunk_frames == 2
    assert max(stats.chunks, 1) * _CHUNK_FRAMES >= stats.frames


def test_timestamp_scale_comes_from_the_stream() -> None:
    port = _free_udp_port()
    source = SpeadFrameSource(nchannels=_NCHANNELS, n_pols=1, payload_word_bytes=PAYLOAD_WORD_BYTES)
    source.open(port)
    server = SpeadStreamServer(nchannels=_NCHANNELS, n_pols=1, sync_time=_SYNC_TIME)
    server.open("127.0.0.1", port)
    try:
        # one second after the sync epoch == TIMESTAMP_SCALE_HZ ticks
        server.send(_pack(1, _SYNC_TIME + 1.0, np.arange(_NCHANNELS, dtype="f4")))
        frames = _drain(source, 1)
    finally:
        server.close()
        source.close()

    assert len(frames) == 1
    _acc_n, timestamp, _spectrum = unpack_frame(frames[0])
    assert timestamp == pytest.approx(_SYNC_TIME + 1.0, abs=1.0 / TIMESTAMP_SCALE_HZ + 1e-6)
