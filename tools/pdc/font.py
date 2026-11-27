"""Fonts (.fnt): "PSFN", a 32-bit size, the 28-byte font header, then the
data. Ours are proportional: first the widths (16-bit per character), then
the glyphs. Colour fonts hold one palette index per pixel (255 is see
through) and end with their own 6-bit palette; mono fonts hold one bit per
pixel, most significant first, each row padded to a byte.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import struct

import numpy as np

from . import palette as P

FT_COLOR, FT_PROPORTIONAL = 1, 2
HEADER = 28
ROWS = 9        # 7 above the baseline, 2 below
MINCHAR, MAXCHAR = 32, 134    # 127 to 134: the menus' radio, box and slider


def load_glyphs(path):
    glyphs, cur, rows, nogap = {}, None, [], set()
    for line in open(path, encoding="ascii"):
        line = line.rstrip("\n")
        if not line or (cur is None and line.startswith("# ")):
            continue    # the comment block sits above the first glyph
        if line.startswith("code "):
            if cur is not None:
                glyphs[cur] = rows
            parts = line.split()
            cur, rows = chr(int(parts[1])), []
            if "nogap" in parts:
                nogap.add(cur)
        elif line == "space" or (len(line) == 3 and line[0] == line[2] == "'"):
            if cur is not None:
                glyphs[cur] = rows
            cur, rows = (" " if line == "space" else line[1]), []
        else:
            rows.append(line)
    glyphs[cur] = rows
    out = {}
    for ch, rows in glyphs.items():
        w = max(len(r.rstrip(".")) or 1 for r in rows) if ch != " " else len(rows[0])
        w = max(w, max(len(r) for r in rows)) if ch not in nogap else w
        a = np.zeros((ROWS, w), dtype=bool)
        for y, r in enumerate(rows):
            for x, c in enumerate(r[:w]):
                a[y, x] = c == "#"
        out[ch] = a
    out["nogap"] = nogap
    missing = [c for c in range(MINCHAR, MAXCHAR + 1) if chr(c) not in out]
    if missing:
        raise ValueError(f"font: glyphs missing: {missing}")
    return out


def _cells(glyphs, scale, gap):
    """Per character: the ink as a bool array, gap columns on the right."""
    cells = []
    for c in range(MINCHAR, MAXCHAR + 1):
        g = glyphs[chr(c)]
        if chr(c) not in glyphs["nogap"]:
            g = np.pad(g, ((0, 0), (0, gap)))
        cells.append(np.kron(g, np.ones((scale, scale), dtype=bool)))
    return cells


def build_fnt(glyphs, scale=1, colours=None, pal6=None, gap=1):
    """colours: one RGB (0..1) per glyph row (ROWS of them) for a colour
    font, or None for a mono font."""
    cells = _cells(glyphs, scale, gap)
    h = ROWS * scale
    widths = [c.shape[1] for c in cells]
    nchars = len(cells)
    flags = FT_PROPORTIONAL | (FT_COLOR if colours else 0)
    data = bytearray(struct.pack(f"<{nchars}H", *widths))
    glyph_start = len(data)
    if colours:
        shade = P.closest(pal6, np.round(np.array(colours) * 63))
        rowcol = np.repeat(shade, scale)
        for c in cells:
            px = np.where(c, rowcol[:, None], P.TRANSPARENT).astype(np.uint8)
            data += px.tobytes()
    else:
        for c in cells:
            data += np.packbits(c, axis=1).tobytes()
    hdr = struct.pack(
        "<HHhhBBHIIII", max(widths), h, flags, 7 * scale, MINCHAR, MAXCHAR,
        0, HEADER + glyph_start, 0, HEADER + 0, 0)
    assert len(hdr) == HEADER
    blob = b"PSFN" + struct.pack("<I", HEADER + len(data)) + hdr + bytes(data)
    if colours:
        blob += np.asarray(pal6, dtype=np.uint8).tobytes()
    return blob


def gradient(top, bottom, rows=ROWS):
    t = np.linspace(0.0, 1.0, rows)[:, None]
    return (np.array(top) * (1 - t) + np.array(bottom) * t).tolist()
