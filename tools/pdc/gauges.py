"""HUD pictures (the engine's "gauges"): our reticle and lives icon, every
other slot a blank. Slot numbers are gauges.cpp's (RETICLE_CROSS 46, ...).
Low resolution sizes fit the engine's fixed offsets from the screen
centre (cross at -4,-2, guns at -15,+6, missiles at -12,+1); the high
resolution set is the same drawn at double size.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import numpy as np

from . import palette as P

COUNT = 100
GAUGE_LIVES = 37
RETICLE_CROSS = 46
RETICLE_PRIMARY = 48
RETICLE_SECONDARY = 51

T = P.TRANSPARENT


def _canvas(w, h):
    return np.full((h, w), T, dtype=np.uint8)


def _colours(pal6):
    def c(r, g, b):
        return int(P.closest(pal6, [[r * 63, g * 63, b * 63]])[0])
    return dict(on=c(0.45, 1.0, 0.45), off=c(0.2, 0.45, 0.25),
                hull=c(0.6, 0.7, 0.85), glass=c(0.35, 0.75, 0.95))


def cross(col):
    a = _canvas(9, 5)
    a[2, 0:3] = col
    a[2, 6:9] = col
    a[0:2, 4] = col
    a[3:5, 4] = col
    return a


def primary(cols, n):
    """Gun pips under the cross: dim when not ready, two or four lit."""
    a = _canvas(31, 3)
    lit = cols["on"] if n else cols["off"]
    for x in (0, 1, 29, 30):
        a[1, x] = lit
    if n == 2:
        for x in (4, 26):
            a[1, x] = lit
    return a


def secondary(cols, n):
    """Missile ticks: 0 none ready, 1 left, 2 right, 3/4 the centre gun."""
    a = _canvas(25, 4)
    off, on = cols["off"], cols["on"]
    left = on if n == 1 else off
    right = on if n == 2 else off
    a[0:3, 1] = left
    a[3, 1:4] = left
    a[0:3, 23] = right
    a[3, 21:24] = right
    if n >= 3:
        a[3, 11:14] = on if n == 4 else off
    return a


def ship_icon(cols):
    rows = ["...X...",
            "..XGX..",
            ".XXXXX.",
            "XXX.XXX",
            "X.....X"]
    a = _canvas(7, len(rows))
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch == "X":
                a[y, x] = cols["hull"]
            elif ch == "G":
                a[y, x] = cols["glass"]
    return a


def double(a):
    return np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)


def add(pig, pal6):
    """Put the gauges in the PIG; returns (low list, high list) of indices."""
    cols = _colours(pal6)
    blank = pig.add("gblank", _canvas(1, 1), flags=1)
    pics = {RETICLE_CROSS: cross(cols["off"]), RETICLE_CROSS + 1: cross(cols["on"]),
            GAUGE_LIVES: ship_icon(cols)}
    for n in range(3):
        pics[RETICLE_PRIMARY + n] = primary(cols, n)
    for n in range(5):
        pics[RETICLE_SECONDARY + n] = secondary(cols, n)
    lo, hi = [blank] * COUNT, [blank] * COUNT
    for slot, a in sorted(pics.items()):
        lo[slot] = pig.add(f"gau{slot:03d}", a, flags=1)
        hi[slot] = pig.add(f"gau{slot:03d}h", double(a), flags=1)
    return lo, hi
