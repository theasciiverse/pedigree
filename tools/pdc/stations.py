"""Station walls drawn by code: the energy station (amber grille, it tops
up energy while you sit in its cube) and the repair bay (a cyan cross,
it mends shields). Both glow, so the cube is lit by its own walls.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import numpy as np

from . import palette as P


def _rgb(pal6, r, g, b):
    return int(P.closest(pal6, [[r * 63, g * 63, b * 63]])[0])


def _frame(pal6, rng):
    """A dark steel frame with rivets, the field inside left at 0."""
    n = 64
    steel = [_rgb(pal6, v, v, v * 1.06) for v in (0.22, 0.27, 0.32)]
    img = np.array(steel, dtype=np.uint8)[rng.integers(0, 3, (n, n))]
    dark = _rgb(pal6, 0.1, 0.1, 0.12)
    img[[0, 1, n - 2, n - 1], :] = dark
    img[:, [0, 1, n - 2, n - 1]] = dark
    rivet = _rgb(pal6, 0.55, 0.55, 0.6)
    for y in (4, n - 5):
        for x in (4, n - 5):
            img[y - 1:y + 1, x - 1:x + 1] = rivet
    return img


def energy(pal6):
    rng = np.random.default_rng(41)
    img = _frame(pal6, rng)
    hot = _rgb(pal6, 1.0, 0.85, 0.3)
    warm = _rgb(pal6, 0.95, 0.6, 0.1)
    deep = _rgb(pal6, 0.45, 0.22, 0.03)
    img[9:55, 9:55] = deep
    # Horizontal glowing bars, brightest in the middle of each.
    for y0 in range(11, 53, 6):
        img[y0:y0 + 3, 11:53] = warm
        img[y0 + 1, 13:51] = hot
    # A lightning bolt in the middle, the station's sign: a parallelogram
    # down to the left, a step right, another down to the left.
    white = _rgb(pal6, 1.0, 1.0, 0.9)
    for y in range(18, 33):
        x = 42 - (y - 18) * 10 // 14
        img[y, x - 4:x + 2] = white
    img[31:34, 26:40] = white
    for y in range(33, 47):
        x = 38 - (y - 33) * 12 // 13
        img[y, x - 3:x + 2] = white
    return img


def repair(pal6):
    rng = np.random.default_rng(43)
    img = _frame(pal6, rng)
    deep = _rgb(pal6, 0.03, 0.2, 0.3)
    glow = _rgb(pal6, 0.3, 0.85, 1.0)
    core = _rgb(pal6, 0.8, 1.0, 1.0)
    img[9:55, 9:55] = deep
    for k in range(9, 55, 4):                    # a fine grid
        img[k, 9:55] = _rgb(pal6, 0.06, 0.32, 0.42)
        img[9:55, k] = _rgb(pal6, 0.06, 0.32, 0.42)
    img[18:46, 27:37] = glow
    img[27:37, 18:46] = glow
    img[20:44, 29:35] = core
    img[29:35, 20:44] = core
    return img
