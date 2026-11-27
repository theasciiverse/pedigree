"""8-bit PCX pictures (version 5, RLE, 256-colour palette at the end).

SPDX-License-Identifier: GPL-3.0-or-later
"""
import struct

import numpy as np


def _rle_row(row):
    out, i, n = bytearray(), 0, len(row)
    while i < n:
        v, run = row[i], 1
        while i + run < n and row[i + run] == v and run < 63:
            run += 1
        if run > 1 or v >= 0xC0:
            out += bytes((0xC0 | run, v))
        else:
            out.append(v)
        i += run
    return out


def build_pcx(idx, pal8):
    """idx: HxW uint8 palette indices; pal8: 256x3 uint8 RGB."""
    idx = np.asarray(idx, dtype=np.uint8)
    h, w = idx.shape
    bpl = w + (w & 1)
    hdr = struct.pack("<BBBBhhhhhh", 10, 5, 1, 8, 0, 0, w - 1, h - 1, 72, 72)
    hdr += bytes(48) + struct.pack("<BBhh", 0, 1, bpl, 1) + bytes(58)
    assert len(hdr) == 128
    body = bytearray()
    for row in idx:
        if bpl != w:
            row = np.append(row, row[-1])
        body += _rle_row(row.tolist())
    return hdr + bytes(body) + b"\x0c" + np.asarray(pal8, dtype=np.uint8).tobytes()
