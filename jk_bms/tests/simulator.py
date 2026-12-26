"""A network converter with invented BMS behind it, for the tests: no real battery is ever involved.

Alone, ``python3 simulator.py 0.0.0.0 4196`` serves a direct channel for each of two boards on 4196 and 4197,
and the bus between them on 4198.
"""

from __future__ import annotations

import select
import socket
import sys
import threading
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / "app")]

from demo import DemoBus, DemoLink, DemoPack


class Converter:
    """Passes the bytes between any number of TCP clients and the boards."""

    def __init__(self, board, address: str = "127.0.0.1", port: int = 0):
        self.board, self.received, self.clients = board, b"", []
        self.server = socket.create_server((address, port))
        self.port = self.server.getsockname()[1]
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self) -> None:
        while not self.done.is_set():
            for ready in select.select([self.server, *self.clients], [], [], 0.005)[0]:
                if ready is self.server:
                    self.clients.append(ready.accept()[0])
                    continue
                try:
                    data = ready.recv(4096)
                except OSError:
                    data = b""
                if data:
                    self.received += data
                    self.board.write(data)
                else:
                    self.clients.remove(ready)
                    ready.close()
            out = self.board.read_available()
            for client in list(self.clients):
                try:
                    client.sendall(out)
                except OSError:
                    self.clients.remove(client)

    def close(self) -> None:
        self.done.set()
        self.thread.join()
        for each in (self.server, *self.clients):
            each.close()


def packs() -> list[DemoPack]:
    return [DemoPack(0, 304, 241.7, -18.4, seed=7), DemoPack(1, 310, 250.2, -14.9, seed=11)]


def installation(address: str = "127.0.0.1", ports: tuple[int, int, int] = (0, 0, 0), every: float = 15.0):
    """The two boards on their own channel, then the bus between them."""
    both = packs()
    return [Converter(DemoLink([both[0]]), address, ports[0]), Converter(DemoLink([both[1]]), address, ports[1]),
            Converter(DemoBus(both, every), address, ports[2])]


if __name__ == "__main__":
    first = int(sys.argv[2])
    running = installation(sys.argv[1], (first, first + 1, first + 2))
    while True:
        time.sleep(60)
