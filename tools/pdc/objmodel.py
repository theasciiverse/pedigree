"""Free 3D models (Wavefront OBJ with MTL colours) into the engine's
polygon models.

The engine draws a model without a depth buffer: in the order its
bytecode lists the faces, skipping faces turned away. A convex shape
needs nothing more, but most real models are not convex, so the faces
are arranged in a BSP tree, written as OP_SORTNORM nodes: at each node
the side of a plane facing away from the viewer is drawn first.

Steps: read OBJ and MTL (each face takes its material's colour), turn
and scale the model, reduce it to a face budget by vertex clustering,
merge flat neighbours, build the tree, write the bytecode.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import math
import os
import struct

import numpy as np

from .model import OP_DEFPOINTS, OP_EOF, OP_FLATPOLY, fx, rgb15, vec

OP_SORTNORM = 4
EPS = 1e-4
MAX_POINTS = 1000           # the interpreter's point list (polygon_model_points)


def load_obj(path, linear=False, tints=None):
    """Returns (vertices (N, 3), faces [(vertex indices, rgb)]); `tints`
    repaints materials by name."""
    base = os.path.dirname(path)
    colours, cur = {}, (0.7, 0.7, 0.7)
    verts, faces = [], []
    with open(path) as f:
        lines = f.read().splitlines()
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "mtllib":
            colours.update(load_mtl(os.path.join(base, " ".join(parts[1:])), linear))
            colours.update(tints or {})
        elif parts[0] == "v":
            verts.append([float(x) for x in parts[1:4]])
        elif parts[0] == "usemtl":
            cur = colours.get(" ".join(parts[1:]), (0.7, 0.7, 0.7))
        elif parts[0] == "f":
            idx = []
            for p in parts[1:]:
                i = int(p.split("/")[0])
                idx.append(i - 1 if i > 0 else len(verts) + i)
            faces.append((idx, cur))
    return np.array(verts, dtype=np.float64), faces


def load_mtl(path, linear):
    out, name = {}, None
    with open(path) as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            if parts[0] == "newmtl":
                name = " ".join(parts[1:])
            elif parts[0] == "Kd" and name:
                rgb = [float(x) for x in parts[1:4]]
                if linear:                      # Blender's linear colours to screen colours
                    rgb = [min(1.0, c ** (1 / 2.2)) for c in rgb]
                out[name] = tuple(rgb)
    return out


def place(verts, radius, yaw=0.0, pitch=0.0, centre=True):
    """Turn (degrees about y, then x) and scale so the farthest point
    from the centre is `radius` units out. OBJ is y up, like the engine;
    the engine's forward is +z."""
    v = verts.copy()
    if centre:
        v -= (v.min(axis=0) + v.max(axis=0)) / 2
    a, b = math.radians(yaw), math.radians(pitch)
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    v = v @ ry.T @ rx.T
    return v * (radius / np.linalg.norm(v, axis=1).max())


def triangulate(faces):
    out = []
    for idx, col in faces:
        for k in range(1, len(idx) - 1):
            out.append(((idx[0], idx[k], idx[k + 1]), col))
    return out


def cluster(verts, tris, cell):
    """Vertex clustering: snap to a grid of `cell`, merge, drop what
    collapsed. Each cluster sits at the mean of its vertices."""
    keys = np.floor(verts / cell).astype(np.int64)
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    sums = np.zeros((n, 3))
    np.add.at(sums, inv, verts)
    counts = np.bincount(inv, minlength=n)[:, None]
    new = sums / counts
    out, seen = [], set()
    for (a, b, c), col in tris:
        t = (inv[a], inv[b], inv[c])
        if len(set(t)) < 3:
            continue
        key = tuple(sorted(t))
        if key in seen:
            continue
        nrm = np.cross(new[t[1]] - new[t[0]], new[t[2]] - new[t[0]])
        if np.linalg.norm(nrm) < 1e-9:
            continue
        seen.add(key)
        out.append((t, col))
    return new, out


def reduce(verts, tris, budget):
    if len(tris) <= budget:
        return verts, tris
    diag = np.linalg.norm(verts.max(axis=0) - verts.min(axis=0))
    cell = diag / 400
    while True:
        v2, t2 = cluster(verts, tris, cell)
        if len(t2) <= budget:
            return v2, t2
        cell *= 1.15


def to_polygons(verts, tris):
    """Each triangle as (points (k, 3), rgb, unit normal); then flat,
    same-coloured neighbours sharing an edge merge while the result stays
    convex."""
    polys = []
    for (a, b, c), col in tris:
        p = verts[[a, b, c]]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            continue
        polys.append([p, col, n / ln])
    return merge_flat(polys)


def _convex(pts, n):
    k = len(pts)
    for i in range(k):
        e1 = pts[(i + 1) % k] - pts[i]
        e2 = pts[(i + 2) % k] - pts[(i + 1) % k]
        if np.dot(np.cross(e1, e2), n) < -1e-7:
            return False
    return True


def merge_flat(polys, max_points=8):
    changed = True
    while changed:
        changed = False
        for i in range(len(polys)):
            if polys[i] is None:
                continue
            pi, ci, ni = polys[i]
            for j in range(i + 1, len(polys)):
                if polys[j] is None:
                    continue
                pj, cj, nj = polys[j]
                if cj != ci or np.dot(ni, nj) < 1 - 1e-6 or abs(np.dot(ni, pj[0] - pi[0])) > EPS:
                    continue
                merged = _join(pi, pj)
                if merged is None or len(merged) > max_points or not _convex(merged, ni):
                    continue
                polys[i] = [merged, ci, ni]
                polys[j] = None
                pi = merged
                changed = True
    return [p for p in polys if p is not None]


def _join(a, b):
    """Join two polygons sharing exactly one edge (a's edge u->v is b's v->u)."""
    def same(p, q):
        return np.linalg.norm(p - q) < 1e-6
    ka, kb = len(a), len(b)
    for i in range(ka):
        u, v = a[i], a[(i + 1) % ka]
        for j in range(kb):
            if same(b[j], v) and same(b[(j + 1) % kb], u):
                # a from v round to u, then b's points between u and v
                out = [a[(i + 1 + t) % ka] for t in range(ka)]
                out += [b[(j + 2 + t) % kb] for t in range(kb - 2)]
                return np.array(out)
    return None


def _side(poly_pts, n, d):
    s = poly_pts @ n - d
    return s


def split(poly, n, d):
    """Split a polygon by the plane n.x = d into (front, back) parts."""
    pts, col, pn = poly
    s = pts @ n - d
    if (s >= -EPS).all():
        return poly, None
    if (s <= EPS).all():
        return None, poly
    front, back = [], []
    k = len(pts)
    for i in range(k):
        p, q = pts[i], pts[(i + 1) % k]
        sp, sq = s[i], s[(i + 1) % k]
        if sp >= -EPS:
            front.append(p)
        if sp <= EPS:
            back.append(p)
        if (sp > EPS and sq < -EPS) or (sp < -EPS and sq > EPS):
            t = sp / (sp - sq)
            x = p + t * (q - p)
            front.append(x)
            back.append(x)
    f = [np.array(front), col, pn] if len(front) >= 3 else None
    b = [np.array(back), col, pn] if len(back) >= 3 else None
    return f, b


def is_convex_set(polys):
    """True if back-face culling alone draws these right: every polygon
    lies behind every other polygon's plane."""
    for i, (pi, _ci, ni) in enumerate(polys):
        d = ni @ pi[0]
        for j, (pj, _cj, _nj) in enumerate(polys):
            if i != j and (pj @ ni - d > EPS).any():
                return False
    return True


def build_bsp(polys):
    """A tree: None, ('leaf', polys) or ('node', n, point, front, back,
    on_front, on_back)."""
    if not polys:
        return None
    if is_convex_set(polys):
        return ("leaf", polys)
    best = None
    step = max(1, len(polys) // 24)
    for cand in polys[::step]:
        n, d = cand[2], cand[2] @ cand[0][0]
        splits = fr = bk = 0
        for p in polys:
            s = p[0] @ n - d
            if (s >= -EPS).all() and (s <= EPS).all():
                continue
            if (s >= -EPS).all():
                fr += 1
            elif (s <= EPS).all():
                bk += 1
            else:
                splits += 1
        score = splits * 4 + abs(fr - bk)
        if best is None or score < best[0]:
            best = (score, n, d, cand[0][0])
    _, n, d, point = best
    front, back, on_f, on_b = [], [], [], []
    for p in polys:
        s = p[0] @ n - d
        if (np.abs(s) <= EPS).all():
            (on_f if np.dot(p[2], n) > 0 else on_b).append(p)
            continue
        f, b = split(p, n, d)
        if f:
            front.append(f)
        if b:
            back.append(b)
    return ("node", n, point, build_bsp(front), build_bsp(back), on_f, on_b)


class BSPModel:
    """A polygon model drawn through a BSP tree (see the module notes)."""

    def __init__(self, polys):
        self.polys = polys
        self.tree = build_bsp(polys)
        self.points, self.index = [], {}
        self._collect(self.tree)
        if len(self.points) > MAX_POINTS:
            raise ValueError(f"model has {len(self.points)} points, the engine takes {MAX_POINTS}")

    def _pt(self, p):
        key = tuple(np.round(p, 5))
        if key not in self.index:
            self.index[key] = len(self.points)
            self.points.append(np.array(p))
        return self.index[key]

    def _collect(self, t):
        if t is None:
            return
        if t[0] == "leaf":
            polys = t[1]
        else:
            polys = t[5] + t[6]
            self._collect(t[3])
            self._collect(t[4])
        for p in polys:
            p.append([self._pt(x) for x in p[0]])

    @staticmethod
    def _poly(p):
        pts, col, n, idx = p
        nv = len(idx)
        out = struct.pack("<HH", OP_FLATPOLY, nv) + vec(pts.mean(axis=0)) + vec(n)
        out += struct.pack("<H", rgb15(*col))
        pad = list(idx) + [0] * (((nv & ~1) + 1) - nv)
        return out + struct.pack(f"<{len(pad)}H", *pad)

    EOF = struct.pack("<HH", OP_EOF, 0)

    def _block(self, polys, sub):
        """Polygons on a plane first, then the subtree, then EOF."""
        return b"".join(self._poly(p) for p in polys) + self._emit(sub) + self.EOF

    def _emit(self, t):
        if t is None:
            return b""
        if t[0] == "leaf":
            return b"".join(self._poly(p) for p in t[1])
        _, n, point, front, back, on_f, on_b = t
        fb = self._block(on_f, front)
        bb = self._block(on_b, back)
        head_len = 32 + len(self.EOF)
        node = struct.pack("<HH", OP_SORTNORM, 0) + vec(n) + vec(point)
        node += struct.pack("<HH", head_len, head_len + len(fb))
        if head_len + len(fb) > 0xFFFF:
            raise ValueError("model too large for 16-bit offsets")
        return node + self.EOF + fb + bb

    def data(self):
        out = bytearray(struct.pack("<HH", OP_DEFPOINTS, len(self.points)))
        for p in self.points:
            out += vec(p)
        out += self._emit(self.tree) + self.EOF
        return bytes(out)

    def record(self, data_size):
        from .model import Model
        m = Model.__new__(Model)
        m.points = np.array(self.points)
        return Model.record(m, data_size)


def convert(path, radius, budget=300, yaw=0.0, pitch=0.0, linear=False, tints=None,
            floor=None, scenery=False):
    """`floor`: if given, the model is lifted so its lowest point sits at
    this height (a cube's floor is -10 from its centre).

    `scenery`: the engine gives clutter one collision sphere around the
    object's origin. Sized to reach the model's sides, a sphere around the
    middle of a low, wide model stands well above its top, an invisible
    bump. So the origin is lowered until the sphere's top meets the
    model's top (never below 0.3 above the model's foot, to stay inside
    the cube), and the model gets `scenery` = (origin height above its
    foot, sphere radius)."""
    verts, faces = load_obj(path, linear=linear, tints=tints)
    verts = place(verts, radius, yaw, pitch)
    if floor is not None:
        verts[:, 1] += floor - verts[:, 1].min()
    if scenery:
        size = 0.85 * float(np.linalg.norm(verts, axis=1).max())
        height = float(verts[:, 1].max() - verts[:, 1].min())
        origin = max(height - size, 0.3)
        verts[:, 1] -= verts[:, 1].min() + origin
    v, t = reduce(verts, triangulate(faces), budget)
    m = BSPModel(to_polygons(v, t))
    if scenery:
        m.scenery = (origin, size)
    return m


def load_manifest(path):
    """data/models/MODELS.txt: {slot: model}."""
    base = os.path.dirname(path)
    out = {}
    with open(path) as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            slot, file, radius, budget, *opts = line.split()
            kw, tints = {}, {}
            for o in opts:
                k, v = o.split("=", 1)
                if k == "tint":
                    name, rgb = v.split(":")
                    tints[name] = tuple(float(c) for c in rgb.split(","))
                elif k == "floor":
                    kw["floor"] = -9.7
                elif k in ("yaw", "pitch"):
                    kw[k] = float(v)
                elif k == "linear":
                    kw["linear"] = v == "1"
                elif k == "scenery":
                    kw["scenery"] = v == "1"
            out[int(slot)] = convert(os.path.join(base, file), float(radius), int(budget),
                                     tints=tints, **kw)
    return out
