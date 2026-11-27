"""Polygon models: the engine's model bytecode (similar/3d/interp.cpp) and
the polymodel record the HAM carries (polyobj.cpp, 734 bytes).

One sub-model, flat-shaded convex shapes for now: every face is drawn
only when it faces the viewer, so a convex shape needs no sorting.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import struct

import numpy as np

F1 = 65536
OP_EOF, OP_DEFPOINTS, OP_FLATPOLY = 0, 1, 2


def fx(v):
    return int(round(v * F1))


def vec(v):
    return struct.pack("<3i", *(fx(c) for c in v))


def rgb15(r, g, b):
    """0..1 floats to the engine's packed r5g5b5."""
    q = [max(0, min(31, int(round(c * 31)))) for c in (r, g, b)]
    return (q[0] << 10) | (q[1] << 5) | q[2]


class Model:
    def __init__(self, points, faces):
        """points: list of (x, y, z); faces: list of (vertex indices, rgb),
        vertices counter-clockwise seen from outside."""
        self.points = np.asarray(points, dtype=np.float64)
        self.faces = faces

    def data(self):
        p = self.points
        out = bytearray(struct.pack("<HH", OP_DEFPOINTS, len(p)))
        for v in p:
            out += vec(v)
        centre = p.mean(axis=0)
        for verts, colour in self.faces:
            q = p[list(verts)]
            c = q.mean(axis=0)
            n = np.cross(q[1] - q[0], q[2] - q[1])
            n /= np.linalg.norm(n)
            # The engine wants outward normals; keep ours honest.
            if np.dot(n, c - centre) < 0:
                n = -n
                verts = list(reversed(verts))
            nv = len(verts)
            out += struct.pack("<HH", OP_FLATPOLY, nv) + vec(c) + vec(n)
            out += struct.pack("<H", rgb15(*colour))
            idx = list(verts) + [0] * (((nv & ~1) + 1) - nv)
            out += struct.pack(f"<{len(idx)}H", *idx)
        out += struct.pack("<HH", OP_EOF, 0)
        return bytes(out)

    def record(self, data_size):
        """The polymodel header the HAM stores before all model data."""
        p = self.points
        mins, maxs = p.min(axis=0), p.max(axis=0)
        rad = float(np.linalg.norm(p, axis=1).max())
        zero = (0.0, 0.0, 0.0)
        out = struct.pack("<B3xI4x", 1, data_size)
        out += struct.pack("<10i", *([0] * 10))                 # submodel_ptrs
        out += b"".join(vec(zero) for _ in range(10))           # offsets
        out += b"".join(vec(zero) for _ in range(10))           # norms
        out += b"".join(vec(zero) for _ in range(10))           # pnts
        out += struct.pack("<10i", fx(rad), *([0] * 9))         # rads
        out += bytes([0xFF] + [0] * 9)                          # parents
        out += vec(mins) + b"".join(vec(zero) for _ in range(9))
        out += vec(maxs) + b"".join(vec(zero) for _ in range(9))
        out += vec(mins) + vec(maxs) + struct.pack("<i", fx(rad))
        out += struct.pack("<BHB", 0, 0, 0)     # n_textures, first_texture, simpler
        assert len(out) == 734, len(out)
        return out


def hull_faces(points):
    """Faces of the convex hull of a few points (brute force). Points
    sharing a face plane become one polygon, in order around the face."""
    p = np.asarray(points, dtype=np.float64)
    n = len(p)
    planes = {}
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                nrm = np.cross(p[j] - p[i], p[k] - p[i])
                ln = np.linalg.norm(nrm)
                if ln < 1e-9:
                    continue
                nrm = nrm / ln
                d = (p - p[i]) @ nrm
                if (d >= -1e-6).all():
                    nrm = -nrm          # make it point outward
                elif not (d <= 1e-6).all():
                    continue
                key = tuple(np.round(np.append(nrm, nrm @ p[i]), 4))
                planes.setdefault(key, set()).update((i, j, k))
    faces = []
    for key, idx in planes.items():
        nrm = np.array(key[:3])
        idx = list(idx)
        c = p[idx].mean(axis=0)
        u = p[idx[0]] - c
        u /= np.linalg.norm(u)
        v = np.cross(nrm, u)
        ang = [np.arctan2((p[i] - c) @ v, (p[i] - c) @ u) for i in idx]
        faces.append(tuple(i for _, i in sorted(zip(ang, idx))))
    return faces


def player_ship():
    """A dart: nose, swept wings, canopy, belly and tail. Forward is +z."""
    pts = [
        (0.0, 0.0, 4.5),        # nose
        (-3.2, 0.0, -2.5),      # left wing tip
        (3.2, 0.0, -2.5),       # right wing tip
        (0.0, 1.2, -1.5),       # canopy top
        (0.0, -0.9, -1.8),      # belly
        (0.0, 0.2, -3.0),       # tail
    ]
    p = np.asarray(pts)
    faces = []
    for f in hull_faces(pts):
        q = p[list(f)]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n /= np.linalg.norm(n)
        if n[2] < -0.5:
            colour = (1.0, 0.55, 0.15)      # engines at the back
        elif n[1] > 0:
            colour = (0.3, 0.7, 0.9) if f[0] == 0 and 3 in f else (0.55, 0.6, 0.7)
        else:
            colour = (0.3, 0.33, 0.4)
        faces.append((f, colour))
    return Model(pts, faces)


def drone():
    """Our first robot: a squat diamond with a glowing eye. Forward is +z."""
    pts = [
        (0.0, 0.0, 3.6),        # nose (the gun)
        (0.0, 0.0, -2.6),       # tail
        (-3.0, 0.0, 0.0),       # left
        (3.0, 0.0, 0.0),        # right
        (0.0, 2.2, 0.3),        # top
        (0.0, -2.2, 0.3),       # bottom
        (-1.6, 1.2, -1.8),      # back fins
        (1.6, 1.2, -1.8),
        (-1.6, -1.2, -1.8),
        (1.6, -1.2, -1.8),
    ]
    p = np.asarray(pts)
    faces = []
    for f in hull_faces(pts):
        q = p[list(f)]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n /= np.linalg.norm(n)
        if 0 in f and n[2] > 0.3:
            colour = (1.0, 0.85, 0.2) if n[1] > 0 else (0.9, 0.35, 0.1)   # the eye
        elif n[1] > 0.2:
            colour = (0.75, 0.2, 0.15)
        elif n[1] < -0.2:
            colour = (0.35, 0.1, 0.1)
        else:
            colour = (0.55, 0.15, 0.12)
        faces.append((f, colour))
    return Model(pts, faces)


def _ring(n, r, y, phase=0.0):
    import math
    return [(r * math.cos(2 * math.pi * (i + phase) / n), y, r * math.sin(2 * math.pi * (i + phase) / n))
            for i in range(n)]


def reactor():
    """The reactor: an eight-sided core, wide at the waist, with a hot band."""
    pts = _ring(8, 3.0, -4.5) + _ring(8, 5.2, -0.8, 0.5) + _ring(8, 5.2, 1.2, 0.5) + _ring(8, 2.6, 4.5)
    p = np.asarray(pts)
    faces = []
    for f in hull_faces(pts):
        q = p[list(f)]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n /= np.linalg.norm(n)
        ys = q[:, 1]
        if abs(n[1]) < 0.3 and ys.min() > -1 and ys.max() < 1.5:
            colour = (1.0, 0.55, 0.1)       # the glowing band
        elif n[1] > 0.6:
            colour = (0.45, 0.5, 0.55)
        elif n[1] < -0.6:
            colour = (0.2, 0.22, 0.25)
        else:
            colour = (0.32, 0.36, 0.42)
        faces.append((f, colour))
    return Model(pts, faces)


def reactor_wreck():
    """What is left: a low, dark, broken stump."""
    pts = _ring(7, 3.4, -4.5) + _ring(7, 4.0, -2.0, 0.3) + [(0.8, -0.6, 0.5), (-1.0, -1.0, -0.6)]
    faces = [(f, (0.18, 0.15, 0.14)) for f in hull_faces(pts)]
    return Model(pts, faces)


def _shade(pts, faces_colour):
    p = np.asarray(pts)
    faces = []
    for f in hull_faces(pts):
        q = p[list(f)]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n /= np.linalg.norm(n)
        faces.append((f, faces_colour(f, n)))
    return Model(pts, faces)


def wasp():
    """Small and quick: a long dart with a stinger and swept vanes."""
    pts = [(0.0, 0.0, 2.8), (0.0, 0.0, -2.0), (-2.2, 0.2, -1.2), (2.2, 0.2, -1.2),
           (0.0, 0.9, -0.6), (0.0, -0.7, -0.2), (-0.6, 0.0, 1.0), (0.6, 0.0, 1.0)]

    def colour(f, n):
        if 0 in f:
            return (0.95, 0.9, 0.25)            # the stinger
        if n[1] > 0.3:
            return (0.35, 0.7, 0.2)
        if n[1] < -0.3:
            return (0.12, 0.25, 0.08)
        return (0.22, 0.45, 0.12)
    return _shade(pts, colour)


def brute():
    """Big and slow: a heavy block with a sloped brow and two gun pods."""
    pts = [(-4.0, -3.0, -4.0), (4.0, -3.0, -4.0), (-4.0, -3.0, 3.0), (4.0, -3.0, 3.0),
           (-3.2, 2.6, -3.5), (3.2, 2.6, -3.5), (-2.4, 1.6, 4.2), (2.4, 1.6, 4.2),
           (-4.6, -0.6, 2.0), (4.6, -0.6, 2.0), (0.0, -1.0, 5.0)]

    def colour(f, n):
        if n[2] > 0.5 and n[1] > 0.2:
            return (0.85, 0.3, 0.9)             # the visor
        if n[2] > 0.5:
            return (0.35, 0.2, 0.45)
        if n[1] > 0.4:
            return (0.45, 0.42, 0.5)
        if n[1] < -0.4:
            return (0.15, 0.13, 0.18)
        return (0.3, 0.28, 0.36)
    return _shade(pts, colour)
