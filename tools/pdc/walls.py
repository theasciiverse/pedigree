"""Wall textures: data/walls/<name>.png into the PIG, and the texture list
the HAM and the levels index.

Texture numbers are the order of data/walls/SOURCES.txt, so levels can
name walls and the compiler turns names into numbers.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import os

import numpy as np
from PIL import Image

from . import palette as P

BM_FLAG_TRANSPARENT = 1
BM_FLAG_SUPER_TRANSPARENT = 2


def load_list(walls_dir):
    out = []
    with open(os.path.join(walls_dir, "SOURCES.txt")) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                name, _src, kind, *_ = line.split()
                out.append((name, kind.rstrip(":")))
    return out


def quantize(rgba, pal6):
    """RGBA uint8 (h, w, 4) to palette indices; alpha under half is 255."""
    rgb6 = np.round(rgba[..., :3].astype(np.float64) * 63 / 255).reshape(-1, 3)
    # Few distinct colours per picture: look each one up once.
    uniq, inv = np.unique(rgb6.astype(np.int32), axis=0, return_inverse=True)
    idx = P.closest(pal6, uniq)[inv.ravel()].reshape(rgba.shape[:2])
    idx[rgba[..., 3] < 128] = P.TRANSPARENT
    return idx


class Walls:
    """Puts each wall in the PIG and keeps (bitmap index, tmap_info)."""

    LAMP_LIGHT = 0.5

    def __init__(self, walls_dir, pal6, pig):
        self.names = []
        self.textures = []
        for name, kind in load_list(walls_dir):
            rgba = np.asarray(Image.open(os.path.join(walls_dir, name + ".png")).convert("RGBA"))
            idx = quantize(rgba, pal6)
            overlay = kind == "overlay"
            flags = BM_FLAG_TRANSPARENT if (idx == P.TRANSPARENT).any() else 0
            bi = pig.add(name, idx, flags=flags)
            light = self.LAMP_LIGHT if name.startswith(("lamp", "exit")) else 0.0
            self.names.append(name)
            self.textures.append((bi, tmap_info(light=light)))

    def add(self, pig, name, idx, light=0.0):
        """A wall drawn by code (door frames); returns its number."""
        flags = 0
        if (idx == P.TRANSPARENT).any():
            flags |= BM_FLAG_TRANSPARENT
        if (idx == P.SUPER_TRANSPARENT).any():
            flags |= BM_FLAG_SUPER_TRANSPARENT
        bi = pig.add(name, idx, flags=flags)
        self.names.append(name)
        self.textures.append((bi, tmap_info(light=light)))
        return len(self.names) - 1

    def number(self, name):
        return self.names.index(name)


def tmap_info(flags=0, light=0.0, damage=0.0, eclip=-1, destroyed=0xFFFF):
    """The 20-byte tmap_info record (bm.cpp, D2 tmap_info_read)."""
    import struct
    return struct.pack("<B3xiihHhh", flags, int(light * 65536), int(damage * 65536),
                       eclip, destroyed, 0, 0)
