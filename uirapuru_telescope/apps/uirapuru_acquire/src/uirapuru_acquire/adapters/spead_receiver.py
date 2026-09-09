"""uirapuru_telescope/apps/uirapuru_acquire/src/uirapuru_acquire/adapters/spead_receiver.py

Socket-based frame source (SPEAD CASPER over UDP). On the real hardware this
socket receives SPEAD packets from the SKARAB; the datagrams are forwarded
verbatim to the recording client. A full SPEAD parser can be swapped in
without touching the application layer.

# BINGO Collaboration
# @BINGO-PB
"""

import socket

from uirapuru_acquire.ports import FrameSource

_DEFAULT_BUFFER = 1 << 26  # 64 MiB receive buffer
_RECV_SIZE = 65536
_TIMEOUT = 0.2


class SocketFrameSource(FrameSource):
    """Receives raw datagrams from a UDP socket."""

    def __init__(self, buffer_size=_DEFAULT_BUFFER, logger=None):
        self._sock = None
        self._buffer_size = buffer_size

    def open(self, port):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, self._buffer_size)
        self._sock.bind(("", int(port)))
        self._sock.settimeout(_TIMEOUT)

    def receive(self, timeout):
        try:
            data, _addr = self._sock.recvfrom(_RECV_SIZE)
            return data
        except socket.timeout:
            return None

    def close(self):
        if self._sock is not None:
            self._sock.close()
            self._sock = None
