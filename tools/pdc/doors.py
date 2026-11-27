"""Sliding doors drawn by code: two metal halves with hazard edges that
part to the sides. The gap is colour 254, which cuts through both the
door and the wall behind it, so you see into the next cube.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import numpy as np

from . import palette as P

FRAMES = 8


def _rgb(pal6, r, g, b):
    return int(P.closest(pal6, [[r * 63, g * 63, b * 63]])[0])


def frames(pal6):
    n = 64
    rng = np.random.default_rng(31)
    steel = [_rgb(pal6, v, v, v * 1.05) for v in (0.30, 0.36, 0.42, 0.48)]
    dark = _rgb(pal6, 0.16, 0.16, 0.18)
    yellow = _rgb(pal6, 0.95, 0.75, 0.1)
    black = _rgb(pal6, 0.08, 0.08, 0.08)
    light = _rgb(pal6, 0.4, 0.9, 1.0)
    # One half, 32 wide: brushed steel, a rim, a hazard edge on the inside.
    half = np.array(steel, dtype=np.uint8)[rng.integers(0, 4, (n, 32))]
    for x in range(32):
        half[:, x] = np.where(rng.random(n) < 0.15, half[:, x], half[:, x][0])
    half[[0, 1, n - 2, n - 1], :] = dark
    half[:, [0, 1]] = dark
    for y in range(n):
        for x in range(26, 32):
            half[y, x] = yellow if ((x + y) // 4) % 2 == 0 else black
    half[28:36, 10:16] = light                      # the lamp that says "door"
    half[29:35, 11:15] = _rgb(pal6, 0.75, 1.0, 1.0)
    out = []
    for f in range(FRAMES):
        shift = int(round(32 * f / (FRAMES - 1)))
        img = np.full((n, n), P.SUPER_TRANSPARENT, dtype=np.uint8)
        left = half[:, shift:]
        img[:, :32 - shift] = left
        right = half[:, ::-1][:, :32 - shift]
        img[:, 32 + shift:] = right
        out.append(img)
    return out
