"""uirapuru_telescope/apps/uirapuru_acquire/src/uirapuru_acquire/adapters/fake_skarab.py

Simulated SKARAB controller and frame source (no hardware required). Used
with ``--simulate`` to exercise the full acquisition path in software.

# BINGO Collaboration
# @BINGO-PB
"""

import time

import numpy

from uirapuru_acquire.frame import pack_frame
from uirapuru_acquire.ports import FrameSource, SkarabController


class FakeSkarabController(SkarabController):
    """A scripted SKARAB board producing synthetic spectra."""

    def __init__(self, host="fake-skarab", nchannels=1024):
        self.host = host
        self.nchannels = nchannels
        self._acc_n = 0
        self._fpg = None
        self._running = False
        self._status = {"acc_cnt": 0, "running": False, "sync_cnt": 0}
        self._properties = {
            "host": host,
            "fpga": "skarab-40gbe",
            "adc_clk_mhz": 3000.0,
            "nchannels": nchannels,
            "bitstream": None,
        }

    def connect(self):
        return True

    def load_fpg(self, bitstream):
        self._fpg = bitstream
        self._properties["bitstream"] = bitstream
        self._status["bitstream"] = bitstream

    def set_initial_values(self, **kwargs):
        for key, value in kwargs.items():
            self._status[key] = value
            self._properties[key] = value

    def read_status(self):
        return dict(self._status)

    def read_properties(self):
        return dict(self._properties)

    def read_bram_frame(self, nchannels):
        """Simulated BRAM read: advance the accumulation and return a frame."""
        return self.next_spectrum()

    def start(self):
        self._running = True
        self._status["running"] = True

    def stop(self):
        self._running = False
        self._status["running"] = False

    def next_spectrum(self):
        """Advance the accumulation and return ``(acc_n, spectrum)``."""
        n = self.nchannels
        x = numpy.arange(n, dtype="f4")
        spectrum = numpy.sin(2.0 * numpy.pi * 12.0 * x / n) + 5.0
        self._acc_n += 1
        self._status["acc_cnt"] = self._acc_n
        return self._acc_n, spectrum


class FakeFrameSource(FrameSource):
    """Emits packed frames from a :class:`FakeSkarabController` at a rate."""

    def __init__(self, controller, rate_hz=20.0):
        self._controller = controller
        self._period = 1.0 / rate_hz
        self._next = 0.0

    def open(self, port):
        self._next = time.time()

    def receive(self, timeout):
        if not self._controller._running:
            return None
        now = time.time()
        if now < self._next:
            return None
        self._next = now + self._period
        acc_n, spectrum = self._controller.next_spectrum()
        return pack_frame(acc_n, now, spectrum)

    def close(self):
        pass
