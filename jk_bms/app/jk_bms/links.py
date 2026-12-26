"""The last word on what may be sent to a BMS.

Whatever the rest of the app asks for, every byte goes through one of these
links. Neither the web page nor MQTT can get round them.
"""

from __future__ import annotations

from jkbms_native import protocol as P
from jkbms_native.monitor import NetworkLink

from .settings import Channel

READ_REQUEST_LEN = 8


class Forbidden(PermissionError):
    """A message that this connection must not carry."""


def only_reads(data: bytes) -> bool:
    """Whether this message leaves the BMS as it was.

    Reading the log takes a command, since it is not in the registers: these
    two exact messages make the board send its log and change nothing in it.
    """
    if len(data) == READ_REQUEST_LEN and data[1] == 3 and P.crc_ok(data):
        return True
    return any(data == P.command_request(data[0], name) for name in ("read_records", "read_events")) if data else False


class GuardedLink:
    def __init__(self, link, bus: bool, read_only: bool):
        self._link, self._bus, self._read_only = link, bus, read_only
        self.latency = getattr(link, "latency", 0.0)

    def read_available(self) -> bytes:
        return self._link.read_available()

    def write(self, data: bytes) -> None:
        if self._bus:
            raise Forbidden("nothing may be sent on the bus between the BMS")
        if self._read_only and not only_reads(data):
            raise Forbidden("read only mode: this message was not sent")
        self._link.write(data)

    def close(self) -> None:
        self._link.close()


def open_link(channel: Channel, read_only: bool) -> GuardedLink:
    return GuardedLink(NetworkLink(channel.url), channel.bus, read_only)
