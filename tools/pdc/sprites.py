"""Sprites and animations drawn by code: shots, muzzle flashes, explosions,
the warp-in sparkle and the pick-up glow. All ours.

Each function returns RGBA float arrays (h, w, 4) in 0..1; `to_idx`
turns them into palette indices with 255 for clear pixels.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import math

import numpy as np

from . import palette as P


def to_idx(rgba, pal6):
    a = np.clip(rgba, 0, 1)
    rgb6 = np.round(a[..., :3] * 63).reshape(-1, 3).astype(np.int32)
    uniq, inv = np.unique(rgb6, axis=0, return_inverse=True)
    idx = P.closest(pal6, uniq)[inv.ravel()].reshape(a.shape[:2])
    idx[a[..., 3] < 0.35] = P.TRANSPARENT
    return idx.astype(np.uint8)


def _grid(n):
    c = (n - 1) / 2
    y, x = np.mgrid[0:n, 0:n]
    return (x - c) / (n / 2), (y - c) / (n / 2)


def glow(n, core, rim, squash=1.0):
    """A round glowing blob: white-hot core fading to the rim colour."""
    x, y = _grid(n)
    r = np.sqrt(x ** 2 + (y * squash) ** 2)
    t = np.clip(1 - r, 0, 1)
    core, rim = np.array(core), np.array(rim)
    w = np.clip((t - 0.45) / 0.55, 0, 1)[..., None]
    rgb = rim * (1 - w) + core * w
    rgb *= np.clip(t * 1.6, 0, 1)[..., None] ** 0.5
    return np.dstack([rgb, (t > 0.08).astype(float)])


def explosion(n, frames, seed=1, hot=(1, 0.95, 0.6), mid=(1, 0.5, 0.1), smoke=(0.35, 0.25, 0.2)):
    """A fireball that swells, breaks up and goes to smoke."""
    rng = np.random.default_rng(seed)
    x, y = _grid(n)
    ang = np.arctan2(y, x)
    lumps = sum(rng.uniform(0.05, 0.15) * np.cos(k * ang + rng.uniform(0, 6.3))
                for k in (3, 5, 7))
    noise = rng.uniform(-0.12, 0.12, (n, n))
    out = []
    for f in range(frames):
        p = (f + 1) / frames
        radius = 0.35 + 0.6 * p ** 0.6
        r = np.sqrt(x ** 2 + y ** 2) / radius + lumps * (0.5 + p) + noise * p
        inside = r < 1
        heat = np.clip(1 - r, 0, 1) * (1.15 - p)
        hot_, mid_, smoke_ = map(np.array, (hot, mid, smoke))
        rgb = np.where((heat > 0.45)[..., None], hot_,
                       np.where((heat > 0.18)[..., None], mid_, smoke_))
        rgb = rgb * np.clip(0.55 + heat, 0, 1)[..., None]
        # Late frames thin out into holes.
        alive = inside & (noise + 0.25 > p * 0.55 - 0.1)
        out.append(np.dstack([rgb, alive.astype(float)]))
    return out


def flash(n, frames, colour):
    """Muzzle flash: a star that shrinks."""
    x, y = _grid(n)
    ang = np.arctan2(y, x)
    r = np.sqrt(x ** 2 + y ** 2)
    out = []
    for f in range(frames):
        s = 1 - f / frames
        star = 0.45 + 0.4 * np.abs(np.cos(2 * ang))
        on = r < star * s
        a = glow(n, (1, 1, 1), colour)
        a[..., 3] = on.astype(float)
        out.append(a)
    return out


def sparkle(n, frames):
    """Warp-in: the engine draws it around the player's own ship, so from
    the cockpit anything in it covers the view. It stays clear."""
    return [np.zeros((n, n, 4)) for _ in range(frames)]


def pod(n, frames, colour=(0.3, 1.0, 0.8)):
    """A pick-up: a diamond that turns (its width breathes)."""
    x, y = _grid(n)
    out = []
    for f in range(frames):
        w = 0.25 + 0.6 * abs(math.cos(math.pi * f / frames))
        d = np.abs(x) / w + np.abs(y)
        a = glow(n, (1, 1, 1), colour)
        a[..., 3] = (d < 0.9).astype(float)
        edge = (d > 0.7) & (d < 0.9)
        a[edge, :3] = np.array(colour) * 0.6
        out.append(a)
    return out


def miner(n, frames):
    """A trapped miner waving for pick-up: orange overalls, a yellow
    helmet with its lamp lit, one arm going up and down."""
    out = []
    orange, dark = np.array([0.95, 0.45, 0.1]), np.array([0.55, 0.25, 0.08])
    yellow, skin = np.array([1.0, 0.85, 0.15]), np.array([0.85, 0.65, 0.5])
    lamp, boots = np.array([1.0, 1.0, 0.8]), np.array([0.25, 0.22, 0.2])
    y, x = np.mgrid[0:n, 0:n] / n            # 0..1, y down
    for f in range(frames):
        a = np.zeros((n, n, 4))

        def paint(mask, colour):
            a[mask, :3] = colour
            a[mask, 3] = 1.0

        cx = 0.5
        paint((abs(x - cx) < 0.15) & (y > 0.38) & (y < 0.72), orange)        # body
        paint((abs(x - cx) < 0.15) & (y > 0.55) & (y < 0.58), dark)          # belt
        paint((abs(x - cx + 0.08) < 0.05) & (y >= 0.72) & (y < 0.9), dark)   # legs
        paint((abs(x - cx - 0.08) < 0.05) & (y >= 0.72) & (y < 0.9), dark)
        paint((abs(x - cx) < 0.15) & (y >= 0.9) & (y < 0.95), boots)
        paint(((x - cx) ** 2 + (y - 0.3) ** 2) < 0.11 ** 2, skin)           # head
        paint(((x - cx) ** 2 + (y - 0.26) ** 2 < 0.13 ** 2) & (y < 0.27), yellow)  # helmet
        paint(((x - cx) ** 2 + (y - 0.2) ** 2) < 0.035 ** 2, lamp)          # lamp
        paint((x > cx - 0.24) & (x < cx - 0.15) & (y > 0.4) & (y < 0.66), orange)  # left arm
        # The right arm waves: up over the head, then out to the side.
        t = 0.5 - 0.5 * math.cos(2 * math.pi * f / frames)
        ang = math.radians(-20 - 110 * t)
        for k in range(12):
            r = 0.02 * k
            px, py = cx + 0.18 + r * math.cos(ang), 0.42 + r * math.sin(ang)
            paint(((x - px) ** 2 + (y - py) ** 2) < 0.045 ** 2, orange)
        hx, hy = cx + 0.18 + 0.24 * math.cos(ang), 0.42 + 0.24 * math.sin(ang)
        paint(((x - hx) ** 2 + (y - hy) ** 2) < 0.045 ** 2, skin)
        out.append(a)
    return out


def shrink(frames, keep):
    """Draw each frame smaller in the middle of a clear picture of the
    same size: the engine sizes some animations itself (the hit flash on
    the player's own ship is five units across, right at the camera)."""
    out = []
    for a in frames:
        n = a.shape[0]
        m = max(2, int(round(n * keep)))
        idx = (np.arange(m) * n / m).astype(int)
        small = a[idx][:, idx]
        b = np.zeros_like(a)
        o = (n - m) // 2
        b[o:o + m, o:o + m] = small
        out.append(b)
    return out
