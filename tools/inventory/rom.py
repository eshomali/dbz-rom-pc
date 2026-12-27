"""Exact revision selection and bounded access to the three local files."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import struct

BUS = 0x08000000
SIZE = 8 * 1024 * 1024
HEADER = 0xC0

# Public compatibility fingerprints, not a security or authenticity check.
# See docs/INVENTORY.md for the pinned sources and verification scope.
KNOWN = {
    "a3c8c76742f11fc6a3f6e3fcca20992458cac0b5": "legacy1",
    "18e0715dec419f3501c301511530d2edcd590f8b": "legacy2",
    "f1c4b07554d2a3b1ad2f325307051e775ce68087": "buu",
    "e65738e9d67688309f09811a54f495523ec9aada": "buu",
}
CODES = {b"ALGE": "legacy1", b"ALFE": "legacy2", b"BG3E": "buu"}
COLLECTIONS = {b"BLFE", b"BUFE"}


class Invalid(ValueError):
    """An error safe to display, without paths or source content."""


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


@dataclass(frozen=True)
class Image:
    data: bytes

    def span(self, pos, length):
        require(0 <= pos <= len(self.data) and 0 <= length <= len(self.data) - pos,
                "record outside image")
        return pos

    def byte(self, pos):
        return self.data[self.span(pos, 1)]

    def half(self, pos):
        return struct.unpack_from("<H", self.data, self.span(pos, 2))[0]

    def word(self, pos):
        return struct.unpack_from("<I", self.data, self.span(pos, 4))[0]

    def pointer(self, pos, width=1):
        return self.span(self.word(pos) - BUS, width)

    def records(self, pos, count, stride):
        require(0 <= count <= 65536 and stride > 0, "invalid table length")
        last = pos + count * stride
        self.span(pos, count * stride)
        return range(pos, last, stride)

    def indirect(self, pos, count, stride):
        if count == 0:
            return range(0)
        return self.records(self.pointer(pos), count, stride)

    def text_ref(self, pos):
        # Validate only the terminator. Do not decode or print any text.
        start = self.pointer(pos)
        require(self.data.find(b"\0", start, start + 4096) >= 0, "unterminated string")


def read_image(path: Path):
    try:
        with path.open("rb") as stream:
            head = stream.read(HEADER)
            require(len(head) == HEADER, "incomplete GBA header")
            code = head[0xAC:0xB0]
            require(code not in COLLECTIONS, "compilation cartridge, use the standalone US release")
            require(head[0xB2] == 0x96 and (sum(head[0xA0:0xBE]) + 25) % 256 == 0,
                    "invalid GBA header")
            data = head + stream.read(SIZE - HEADER + 1)
    except OSError:
        raise Invalid("input is missing or unreadable") from None
    require(len(data) == SIZE, "expected an 8 MiB standalone image")
    digest = hashlib.sha1(data, usedforsecurity=False).hexdigest()
    if digest not in KNOWN:
        raise Invalid("unsupported revision or edited image" if code in CODES else "unsupported game")
    title = KNOWN[digest]
    # The upstream Buu fingerprint is also accepted by wf-rom. Its header is
    # deliberately not inferred from the separately verified BG3E cartridge.
    if digest != "e65738e9d67688309f09811a54f495523ec9aada":
        require(CODES.get(code) == title and head[0xBC] == 0, "inconsistent revision")
    return title, digest, Image(data)
