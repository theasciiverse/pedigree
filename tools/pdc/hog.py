"""HOG archive: "DHF", then per file a 13-byte NUL-padded name, a
little-endian 32-bit size and the bytes.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import struct


def build_hog(files):
    """files: iterable of (name, bytes). Names are 8.3, at most 12 chars."""
    out = bytearray(b"DHF")
    seen = set()
    for name, data in files:
        key = name.lower()
        if key in seen:
            raise ValueError(f"hog: {name} twice")
        seen.add(key)
        raw = name.encode("ascii")
        if len(raw) > 12:
            raise ValueError(f"hog: name too long: {name}")
        out += raw.ljust(13, b"\0") + struct.pack("<I", len(data)) + data
    return bytes(out)


def read_hog(blob):
    if blob[:3] != b"DHF":
        raise ValueError("not a hog")
    pos, files = 3, {}
    while pos < len(blob):
        name = blob[pos:pos + 13].split(b"\0")[0].decode("ascii")
        (size,) = struct.unpack_from("<I", blob, pos + 13)
        pos += 17
        files[name] = blob[pos:pos + size]
        pos += size
    return files
