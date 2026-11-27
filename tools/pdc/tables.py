"""The game tables (descent2.ham), the bitmap store (groupa.pig) and the
sound store (descent2.s22 and .s11).

The HAM is read in order by bm_read_all (similar/main/bm.cpp); every list
starts with its 32-bit count. This writer starts with empty lists and grows
as our content arrives.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import struct

import numpy as np

HAM_ID = b"HAM!"
HAM_VERSION = 3
PIG_ID = b"PPIG"
PIG_VERSION = 2
SND_ID = b"DSND"
SND_VERSION = 1
N_PLAYER_GUNS = 8
MAX_BITMAP_FILES = 2620
F1 = 65536


def fix(x):
    return int(round(x * F1))


def i32(*v):
    return struct.pack(f"<{len(v)}i", *v)


class Ham:
    def __init__(self):
        self.textures = []          # (bitmap index, tmap_info bytes)
        self.sounds = []            # (sound, alt sound) byte pairs
        self.player_ship = dict(model=-1, expl_vclip=-1, mass=4.0, drag=0.033,
                                max_thrust=7.8, wiggle=0.5, max_rotthrust=0.14,
                                gun_points=[(0, 0, 0)] * N_PLAYER_GUNS)
        self.models = []            # model.Model
        self.gauges = ([], [])      # low and high resolution bitmap indices
        self.vclips = []            # packed records (combat.py)
        self.weapons = []
        self.robots = []
        self.powerups = []
        self.wall_anims = []        # packed wclip records
        self.eclips = []            # packed effect clip records (animated walls)
        self.reactors = []          # packed reactor records
        self.dead_models = {}       # model -> its wreck
        self.first_multi_bitmap = 0
        self.marker_model = -1

    def build(self):
        out = bytearray(HAM_ID + i32(HAM_VERSION))
        out += i32(len(self.textures))
        out += b"".join(struct.pack("<H", bi) for bi, _ in self.textures)
        out += b"".join(ti for _, ti in self.textures)
        out += i32(len(self.sounds))
        out += bytes(s for s, _ in self.sounds) + bytes(a for _, a in self.sounds)
        out += i32(len(self.vclips)) + b"".join(self.vclips)
        out += i32(len(self.eclips)) + b"".join(self.eclips)
        out += i32(len(self.wall_anims)) + b"".join(self.wall_anims)
        out += i32(len(self.robots)) + b"".join(self.robots)
        out += i32(0)               # robot joints
        out += i32(len(self.weapons)) + b"".join(self.weapons)
        out += i32(len(self.powerups)) + b"".join(self.powerups)
        out += i32(len(self.models))  # polygon models
        datas = [m.data() for m in self.models]
        for m, d in zip(self.models, datas):
            out += m.record(len(d))
        out += b"".join(datas)
        out += i32(*([-1] * len(self.models))) if self.models else b""  # dying
        out += i32(*(self.dead_models.get(i, -1) for i in range(len(self.models)))) if self.models else b""  # dead
        lo, hi = self.gauges
        out += i32(len(lo))         # gauges, low then high resolution
        out += struct.pack(f"<{len(lo)}H", *lo) + struct.pack(f"<{len(hi)}H", *hi)
        out += i32(0)               # object bitmaps (and their pointers)
        ps = self.player_ship
        out += i32(ps["model"], ps["expl_vclip"], fix(ps["mass"]), fix(ps["drag"]),
                   fix(ps["max_thrust"]), 0, 0, fix(ps["wiggle"]),
                   fix(ps["max_rotthrust"]))
        for v in ps["gun_points"]:
            out += i32(*(fix(c) for c in v))
        out += i32(0)               # cockpits
        out += i32(self.first_multi_bitmap)
        out += i32(len(self.reactors)) + b"".join(self.reactors)
        out += i32(self.marker_model)
        # GameBitmapXlat: the engine reads one entry per bitmap slot.
        out += struct.pack(f"<{MAX_BITMAP_FILES}h", *range(MAX_BITMAP_FILES))
        return bytes(out)


class Pig:
    """Bitmaps by name; index 0 is the engine's own "bogus" bitmap, so ours
    count from 1 in the order added."""

    def __init__(self):
        self.bitmaps = []           # (name, frame or None, idx array, flags)

    def add(self, name, idx, flags=0, frame=None):
        if len(name) > 8:
            raise ValueError(f"pig: name too long: {name}")
        self.bitmaps.append((name, frame, np.asarray(idx, dtype=np.uint8), flags))
        return len(self.bitmaps)    # bitmap index

    def build(self):
        head, data = bytearray(), bytearray()
        for name, frame, idx, flags in self.bitmaps:
            h, w = idx.shape
            assert w < 4096 and h < 4096
            dflags = 0 if frame is None else 0x40 + frame
            opaque = idx[(idx != 254) & (idx != 255)]
            avg = int(np.bincount(opaque).argmax()) if opaque.size else 0
            head += name.encode("ascii").ljust(8, b"\0") + struct.pack(
                "<BBBBBBi", dflags, w & 0xFF, h & 0xFF,
                ((w >> 8) & 0x0F) | ((h >> 4) & 0xF0), flags, avg, len(data))
            data += idx.tobytes()
        return PIG_ID + i32(PIG_VERSION, len(self.bitmaps)) + bytes(head) + bytes(data)


class Sounds:
    """8-bit unsigned mono samples, by name."""

    def __init__(self):
        self.sounds = []

    def add(self, name, samples):
        if len(name) > 8:
            raise ValueError(f"sound: name too long: {name}")
        self.sounds.append((name, bytes(samples)))
        return len(self.sounds) - 1

    def build(self):
        head, data = bytearray(), bytearray()
        for name, s in self.sounds:
            head += name.encode("ascii").ljust(8, b"\0") + i32(len(s), len(s), len(data))
            data += s
        return SND_ID + i32(SND_VERSION, len(self.sounds)) + bytes(head) + bytes(data)
