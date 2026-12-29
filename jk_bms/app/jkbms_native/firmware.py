"""JK's firmware files, and how one is handed to a board.

A ``.jkbms`` file is encrypted and compressed. The board's loader takes the
image inside in XMODEM blocks and checks each one, but never the whole: whether
the file suits the board has to be settled before.
"""

from __future__ import annotations

import struct
import time
import zlib
from dataclasses import dataclass

KEY = b"A39FF3F613F94FDD957EC22EF642ADA9"
LARGEST = 20 * 1024 * 1024
SMALLEST_IMAGE = 0x264

SOH, EOT, ACK, NAK, CAN = 0x01, 0x04, 0x06, 0x15, 0x18
BLOCK = 128


class FirmwareError(Exception):
    """Not a firmware file, or a damaged one."""


@dataclass(frozen=True)
class Firmware:
    image: bytes
    model: str
    version: str
    built: str
    expires: float | None  # time.time() after which JK's application refuses it

    @property
    def blocks(self) -> int:
        return -(-len(self.image) // BLOCK)


@dataclass(frozen=True)
class Flash:
    address: int
    firmware: Firmware
    force: bool = False


def parse_version(text: str) -> tuple[int, int] | None:
    parts = text.split(".")
    return (int(parts[0]), int(parts[1])) if len(parts) == 2 and all(map(str.isdecimal, parts)) else None


def load(data: bytes) -> Firmware:
    if not data or len(data) % 16 or len(data) > LARGEST:
        raise FirmwareError("size")
    plain = decrypt(KEY, data)
    try:
        engine = zlib.decompressobj()
        content = engine.decompress(plain[4:], LARGEST)
    except zlib.error as exc:
        raise FirmwareError(str(exc)) from exc
    if not engine.eof or len(content) != struct.unpack_from("<I", plain)[0]:
        raise FirmwareError("length")
    image = content[:-12]
    if len(image) < SMALLEST_IMAGE:
        raise FirmwareError("header")
    built_ms, hours = struct.unpack("<qi", content[-12:])

    def text(at: int) -> str:
        return image[at : at + 16].split(b"\0", 1)[0].decode("ascii", "replace").strip()

    if not parse_version(text(0x200)) or not text(0x250):
        raise FirmwareError("header")
    stack, start = struct.unpack_from("<II", image)
    if stack >> 24 != 0x20 or start >> 24 != 0x08:  # not a program for this processor
        raise FirmwareError("program")
    return Firmware(image, text(0x250), text(0x200), f"{text(0x210)} {text(0x230)}".strip(),
                    built_ms / 1000 + 3600 * hours if hours > 0 else None)


def objections(firmware: Firmware, model: str, version: str, now: float | None = None) -> list[tuple[str, bool]]:
    """Why JK's application would refuse, and whether it lets one insist."""
    found = []
    here, new = parse_version(version), parse_version(firmware.version)
    if firmware.model != model:
        found.append(("model", False))
    if here is None or here[0] != new[0]:
        found.append(("series", False))
    elif new[1] <= here[1]:
        found.append(("older", True))
    if firmware.expires is not None and (now or time.time()) > firmware.expires:
        found.append(("expired", True))
    return found


def allowed(firmware: Firmware, model: str, version: str, force: bool) -> bool:
    return all(force and waivable for _, waivable in objections(firmware, model, version))


def block(image: bytes, number: int) -> bytes:
    """Block ``number``, counted from 1; the last one carries the end marks."""
    data = image[(number - 1) * BLOCK : number * BLOCK].ljust(BLOCK, b"\xff")
    n = number & 0xFF
    last = number * BLOCK >= len(image)
    return bytes([SOH, n, n ^ 0xFF]) + data + bytes([sum(data) & 0xFF]) + bytes([EOT] * 3 * last)


# --- AES-256-CBC, decryption only, with no starting vector -------------------


def _double(a: int) -> int:
    return (a << 1 ^ (0x11B if a & 0x80 else 0)) & 0xFF


def _times(a: int, b: int) -> int:
    out = 0
    while b:
        out ^= a if b & 1 else 0
        a, b = _double(a), b >> 1
    return out


def _sbox() -> bytes:
    box, p, q = bytearray(256), 1, 1
    while True:
        p ^= _double(p)
        for shift in (1, 2, 4):
            q = (q ^ q << shift) & 0xFF
        q ^= 0x09 if q & 0x80 else 0
        turned = q | q << 8
        box[p] = (q ^ turned >> 7 ^ turned >> 6 ^ turned >> 5 ^ turned >> 4) & 0xFF ^ 0x63
        if p == 1:
            box[0] = 0x63
            return bytes(box)


def decrypt(key: bytes, data: bytes) -> bytes:
    sbox = _sbox()
    inverse = bytearray(256)
    for i, v in enumerate(sbox):
        inverse[v] = i
    words, factor = [key[i : i + 4] for i in range(0, 32, 4)], 1
    for i in range(8, 60):
        w = words[-1]
        if i % 8 == 0:
            w = bytes([sbox[w[1]] ^ factor, sbox[w[2]], sbox[w[3]], sbox[w[0]]])
            factor = _double(factor)
        elif i % 8 == 4:
            w = bytes(sbox[b] for b in w)
        words.append(bytes(a ^ b for a, b in zip(words[-8], w, strict=True)))
    keys = [b"".join(words[i : i + 4]) for i in range(0, 60, 4)]
    rows = [i - 4 * (i % 4) & 15 for i in range(16)]
    by9, by11, by13, by14 = (bytes(_times(a, n) for a in range(256)) for n in (9, 11, 13, 14))
    out, before = bytearray(), bytes(16)
    for at in range(0, len(data), 16):
        coded = data[at : at + 16]
        s = [a ^ b for a, b in zip(coded, keys[14], strict=True)]
        for turn in range(13, -1, -1):
            k = keys[turn]
            s = [inverse[s[r]] ^ k[i] for i, r in enumerate(rows)]
            if turn:
                mixed = []
                for c in (0, 4, 8, 12):
                    a, b, d, e = s[c : c + 4]
                    mixed += [by14[a] ^ by11[b] ^ by13[d] ^ by9[e], by9[a] ^ by14[b] ^ by11[d] ^ by13[e],
                              by13[a] ^ by9[b] ^ by14[d] ^ by11[e], by11[a] ^ by13[b] ^ by9[d] ^ by14[e]]
                s = mixed
        out += bytes(a ^ b for a, b in zip(s, before, strict=True))
        before = coded
    return bytes(out)
