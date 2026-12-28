"""Cuts the fragmented MP4 that ffmpeg writes into pieces that play on their own. Pure: bytes in, pieces out.

ffmpeg writes: ftyp moov | moof mdat | moof mdat … and begins every moof with a key frame.
A piece is ftyp + moov + one or more moof mdat, so any single piece can be opened, also when all the others are lost.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

# Shorter pieces lose less in a cut, longer ones need fewer files. A piece ends with the first key frame after this time
SHORTEST = 2.0
# No camera sends this much between two key frames
BIGGEST = 32_000_000


@dataclass(frozen=True)
class Piece:
    start: float  # seconds on the clock of the stream
    seconds: float
    data: bytes


def boxes(data: bytes, start: int = 0, end: int | None = None):
    """(name, first byte of the content, end) of every box in this part."""
    end = len(data) if end is None else end
    while start + 8 <= end:
        size, name = struct.unpack_from(">I4s", data, start)
        head = 8
        if size == 1 and start + 16 <= end:
            size, head = struct.unpack_from(">Q", data, start + 8)[0], 16
        if size < head or start + size > end:
            raise ValueError("a box is not complete")
        yield name, start + head, start + size
        start += size


def inside(data: bytes, *path: bytes) -> tuple[int, int]:
    start, end = 0, len(data)
    for wanted in path:
        start, end = next(((a, b) for name, a, b in boxes(data, start, end) if name == wanted), (0, 0))
        if not end:
            raise ValueError(f"no {wanted.decode()}")
    return start, end


def scale(head: bytes) -> tuple[int, int]:
    """Ticks per second, and the length of a frame that says nothing about itself."""
    at, _end = inside(head, b"moov", b"trak", b"mdia", b"mdhd")
    ticks = struct.unpack_from(">I", head, at + (20 if head[at] == 1 else 12))[0]
    at, _end = inside(head, b"moov", b"mvex", b"trex")
    if not ticks:
        raise ValueError("no time scale")
    return ticks, struct.unpack_from(">I", head, at + 12)[0]


def times(moof: bytes, usual: int) -> tuple[int, int]:
    """Start and length of a fragment in ticks."""
    a, b = inside(moof, b"moof", b"traf")
    start = length = 0
    for name, at, _end in boxes(moof, a, b):
        flags = int.from_bytes(moof[at + 1:at + 4])
        if name == b"tfhd":
            place = at + 8 + (8 if flags & 0x1 else 0) + (4 if flags & 0x2 else 0)
            if flags & 0x8:
                usual = struct.unpack_from(">I", moof, place)[0]
        elif name == b"tfdt":
            start = struct.unpack_from(">Q" if moof[at] == 1 else ">I", moof, at + 4)[0]
        elif name == b"trun":
            count = struct.unpack_from(">I", moof, at + 4)[0]
            if flags & 0x100:
                place = at + 8 + (4 if flags & 0x1 else 0) + (4 if flags & 0x4 else 0)
                step = 4 * sum(bool(flags & bit) for bit in (0x100, 0x200, 0x400, 0x800))
                length += sum(struct.unpack_from(">I", moof, place + k * step)[0] for k in range(count))
            else:
                length += count * usual
    return start, length


class Cutter:
    def __init__(self) -> None:
        self._rest = bytearray()
        self._head = b""
        self._moof = b""
        self._ticks, self._usual = 0, 0
        self._parts: list[bytes] = []
        self._from, self._long = 0, 0

    def feed(self, data: bytes) -> list[Piece]:
        """ValueError: this is no video we can use."""
        self._rest += data
        done = []
        while len(self._rest) >= 8:
            size, name = struct.unpack_from(">I4s", self._rest)
            if size < 8 or size > BIGGEST:
                raise ValueError("a box with a strange size")
            if len(self._rest) < size:
                break
            box = bytes(self._rest[:size])
            del self._rest[:size]
            if name == b"ftyp":
                self._head = box
            elif name == b"moov":
                # Safari plays H.265 only under the other of its two names. The settings of the decoder are here in both cases
                self._head += box.replace(b"hev1", b"hvc1")
                self._ticks, self._usual = scale(self._head)
            elif name == b"moof":
                self._moof = box
            elif name == b"mdat" and self._moof and self._ticks:
                if piece := self._fragment(self._moof + box):
                    done.append(piece)
                self._moof = b""
        return done

    def _fragment(self, data: bytes) -> Piece | None:
        start, length = times(data, self._usual)
        if not self._parts:
            self._from, self._long = start, 0
        self._parts.append(data)
        self._long = start + length - self._from
        if self._long < SHORTEST * self._ticks and sum(map(len, self._parts)) < BIGGEST / 4:
            return None
        piece = Piece(self._from / self._ticks, self._long / self._ticks, self._head + b"".join(self._parts))
        self._parts = []
        return piece
