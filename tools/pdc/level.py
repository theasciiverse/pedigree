"""Levels drawn as text: data/levels/*.txt into the engine's level file
(.rl2: mine data, then game data; read by load_level in
similar/main/gamesave.cpp and load_mine_data_compiled in gamemine.cpp).

A level is a stack of layers, bottom first. Each layer is a grid of
characters; every character that is not a space or '.' is an open cube,
20 units on a side, and says what its walls are made of:

    g grey rock   b brown rock   u blue rock   r red rock   o gold rock
    m metal room (panel walls, tread floor, plate ceiling)
    v green moss rock   k dark rock with red veins
    i works (pipe walls, hazard grating floor, grille ceiling)
    a a lava floor under vein rock (it glows, and burns to touch)

Upper case is the same with a lamp in the ceiling. '@' is the start: a
metal cube, facing up the page. Markers sit in a cube made like its
neighbours: '*' a drone, '^' a wasp, '#' a brute, '$' a sentry turret, 'F' the Foreman (the boss; a level with it needs no reactor), '~' a
spark (flies at you and blows up), '&' the reactor, '+' a shield boost, '%' an
energy boost, '!' four Impact missiles, 'W' the Spray Gun, 'J' the Ion Gun, '?' four Seeker
missiles, '0' to '4' scenery standing on
the floor (barrels and a big tank blow up when shot; a generator, a
relay machine and a boulder do not). '=' is a metal cube with a
sliding door on each open side (doors close again by themselves); 'L'
is the same with locked doors that open when the reactor is destroyed.
'E' is an energy station (amber walls; sitting in it tops up energy)
and 'H' a repair bay (cyan walls; it mends shields); both are metal
cubes lit by a lamp. 'P' is a miner waiting to be picked up (fly into them). 'X' is beyond the exit: flying from any other cube into an 'X' cube,
through its glowing field, ends the level. Up the page is +z, right is +x, a layer
higher is +y. Neighbouring open cubes join; every closed side gets a wall.

    name = First Light
    layer
      ggG
      g
      @
    layer
      ...

SPDX-License-Identifier: GPL-3.0-or-later
"""
import struct

import numpy as np

from . import combat

CELL = 20.0
F1 = 65536
LEVEL_VERSION = 8
REACTOR_STRENGTH = 120
GAME_VERSION = 31

THEMES = {
    "g": ("greyrock", "greyrock", "greyrock", "lamp1"),
    "b": ("brnrock", "brnrock", "brnrock", "lamp1"),
    "u": ("bluerock", "bluerock", "bluerock", "lamp2"),
    "r": ("redrock", "redrock", "redrock", "lamp1"),
    "o": ("goldrock", "goldrock", "goldrock", "lamp1"),
    "m": ("panel", "tread", "plate", "lamp2"),
    "v": ("mossrock", "mossrock", "mossrock", "lamp1"),
    "k": ("veinrock", "veinrock", "veinrock", "lamp1"),
    "i": ("pipewall", "hazgrate", "grille", "lamp2"),
    "a": ("veinrock", "lava", "veinrock", "lamp1"),
}

# Side order (Side_to_verts in common/main/cglobal.cpp): left, top, right,
# bottom, back, front; for axis-aligned cubes from the editor's corner
# layout that is -x, +y, +x, -y, +z, -z.
SIDE_DIR = [(-1, 0, 0), (0, 1, 0), (1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
SIDE_TO_VERTS = [(7, 6, 2, 3), (0, 4, 7, 3), (0, 1, 5, 4),
                 (2, 6, 5, 1), (4, 5, 6, 7), (3, 2, 1, 0)]
# Corner offsets (in cells) of the eight segment vertices, from
# med_create_new_segment: 0..3 at -z, 4..7 at +z.
CORNERS = [(1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0),
           (1, 1, 1), (1, 0, 1), (0, 0, 1), (0, 1, 1)]


def fx(v):
    return int(round(v * F1))


def vec(v):
    return struct.pack("<3i", *(fx(c) for c in v))


def parse(text):
    name, layers, cur = "Unnamed", [], None
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.lstrip().startswith("#"):
            continue
        if line.startswith("name ="):
            name = line.split("=", 1)[1].strip()
        elif line.strip() == "layer":
            cur = []
            layers.append(cur)
        elif cur is not None:
            cur.append(line)
    cells = {}
    for y, rows in enumerate(layers):
        depth = len(rows)
        for r, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in " .":
                    continue
                z = depth - 1 - r           # up the page is +z
                cells[(x, y, z)] = ch
    return name, cells


class Level:
    def __init__(self, text, walls, powerup_vclips=None, scenery=None):
        """scenery: {marker: (model, origin height, collision size, shields)}."""
        self.powerup_vclips = powerup_vclips or {}
        self.scenery = scenery or {}
        self.name, self.cells = parse(text)
        # Robot makers ('Z') make the robots named on a "makes =" line.
        self.makes = "*"
        for line in text.splitlines():
            if line.startswith("makes ="):
                self.makes = line.split("=", 1)[1].strip()
        self.walls = walls
        self.order = sorted(self.cells, key=lambda c: (c[1], -c[2], c[0]))
        self.segnum = {c: i for i, c in enumerate(self.order)}
        self.verts, self.vertnum = [], {}
        for c in self.order:
            for off in CORNERS:
                p = tuple(a + b for a, b in zip(c, off))
                if p not in self.vertnum:
                    self.vertnum[p] = len(self.verts)
                    self.verts.append(p)
        self.lamps = [np.array(c, dtype=np.float64) + (0.5, 0.95, 0.5)
                      for c in self.order if self.cells[c].isupper() and self.cells[c] not in "LXT"]
        # Lava floors glow: a weak light at floor height in each.
        self.glows = [np.array(c, dtype=np.float64) + (0.5, 0.1, 0.5)
                      for c in self.order if self.cells[c] in "aA"]
        starts = [c for c in self.order if self.cells[c] == "@"]
        if len(starts) != 1:
            raise ValueError(f"level {self.name}: needs exactly one '@'")
        self.start = starts[0]

    def theme(self, c):
        ch = self.cells[c]
        if ch in "@X=LEH":
            return THEMES["m"]
        if ch == self.MAKER:
            return THEMES["i"]
        if ch.lower() in THEMES:
            return THEMES[ch.lower()]
        # A marker ('*'): made like the neighbours.
        for d in SIDE_DIR:
            n = self.cells.get(tuple(a + b for a, b in zip(c, d)), "")
            if n.lower() in THEMES:
                return THEMES[n.lower()]
        return THEMES["g"]

    def exit_sides(self):
        """(cell, side, other cell) for each side from play into an exit."""
        out = []
        for c in self.order:
            if self.cells[c] == "X":
                continue
            for s, d in enumerate(SIDE_DIR):
                n = tuple(a + b for a, b in zip(c, d))
                if self.cells.get(n) == "X":
                    out.append((c, s, n))
        return out

    DOORS = "=L"
    MAKER, TRIGGER = "Z", "T"

    def makers(self):
        return [c for c in self.order if self.cells[c] == self.MAKER]

    def trigger_sides(self):
        """(neighbour cell, its side into the trigger cube, trigger cube,
        the trigger cube's side back) for each way into a 'T' cube."""
        out = []
        opposite = [2, 3, 0, 1, 5, 4]
        for c in self.order:
            if self.cells[c] != self.TRIGGER:
                continue
            for s, d in enumerate(SIDE_DIR):
                n = tuple(a + b for a, b in zip(c, d))
                if n in self.cells and self.cells[n] not in (self.TRIGGER, "X"):
                    out.append((n, opposite[s], c, s))
        return out
    # marker: (segment special, wall): 1 fuel (energy) centre, 2 repair centre
    STATIONS = {"E": (1, "fuelpad"), "H": (2, "mendpad")}

    def door_sides(self):
        """(door cell, side, other cell) for each door; one per pair."""
        out, seen = [], set()
        for c in self.order:
            if self.cells[c] not in self.DOORS:
                continue
            for s, d in enumerate(SIDE_DIR):
                n = tuple(a + b for a, b in zip(c, d))
                if n not in self.cells or self.cells[n] == "X":
                    continue
                key = frozenset((c, n))
                if key not in seen:
                    seen.add(key)
                    out.append((c, s, n))
        return out

    def walls_list(self):
        """Wall records: for each exit side the front (with the trigger)
        and the back, then each door's two sides. Returns (records,
        {(cell, side): (wallnum, kind)}, reactor door links)."""
        recs, at, links = [], {}, []
        opposite = [2, 3, 0, 1, 5, 4]
        for i, (c, s, n) in enumerate(self.exit_sides()):
            front, back = len(recs), len(recs) + 1
            at[(c, s)] = (front, "exit")
            at[(n, opposite[s])] = (back, "exit")
            recs.append(self.wall(c, s, back, trigger=i))
            recs.append(self.wall(n, opposite[s], front, trigger=0xFF))
        for c, s, n in self.door_sides():
            locked = self.cells[c] == "L" or self.cells[n] == "L"
            front, back = len(recs), len(recs) + 1
            at[(c, s)] = (front, "door")
            at[(n, opposite[s])] = (back, "door")
            recs.append(self.wall(c, s, back, 0xFF, kind=2, locked=locked))
            recs.append(self.wall(n, opposite[s], front, 0xFF, kind=2, locked=locked))
            if locked:
                links.append((self.segnum[c], s))
        # Open walls carrying the robot makers' trigger on every way in to
        # a trigger cube (trigger number: after the exits').
        if self.makers():
            tnum = len(self.exit_sides())
            for n, ns, c, cs in self.trigger_sides():
                if (n, ns) in at or (c, cs) in at:
                    continue
                front, back = len(recs), len(recs) + 1
                at[(n, ns)] = (front, "open")
                at[(c, cs)] = (back, "open")
                recs.append(self.wall(n, ns, back, trigger=tnum, kind=4))
                recs.append(self.wall(c, cs, front, trigger=0xFF, kind=4))
        return recs, at, links

    def wall(self, c, side, linked, trigger, kind=3, locked=False):
        """kind 3 is an illusion (the exit field), 2 a door (clip 0), 4 an
        open side that only carries a trigger."""
        if kind == 2:
            flags = 8 if locked else 16        # door_locked or door_auto
            clip = 0
        else:
            flags, clip = 0, -1
        return (struct.pack("<iB3xiHxx", self.segnum[c], side, 0, linked)
                + struct.pack("<BBBBbB", kind, flags, 0, trigger, clip, 1)
                + struct.pack("<BB", 0xFF, 0))

    @staticmethod
    def exit_trigger():
        return struct.pack("<BBBxi4x", 3, 0, 0, 0) + bytes(40)      # normal exit

    def light_at(self, p):
        """Static light at a corner, 0..1: some ambient plus each lamp."""
        q = np.asarray(p, dtype=np.float64)
        l = 0.22
        for lp in self.lamps:
            d2 = float(((q - lp) ** 2).sum())
            l += 0.9 / (1.0 + d2 / 2.5)
        for lp in self.glows:
            d2 = float(((q - lp) ** 2).sum())
            l += 0.2 / (1.0 + d2 / 1.5)
        return min(l, 1.0)

    def uv(self, side, p):
        x, y, z = p
        if side in (1, 3):              # ceiling, floor
            return x, z
        if side in (0, 2):              # walls along z
            return z if side == 0 else -z, -y
        return -x if side == 4 else x, -y

    def mine(self):
        out = bytearray(struct.pack("<Bhh", 0, len(self.verts), len(self.order)))
        for p in self.verts:
            out += vec(tuple(c * CELL for c in p))
        tex = self.walls.number
        _recs, wall_at, _links = self.walls_list()
        for c in self.order:
            children, mask = [], 0
            for s, d in enumerate(SIDE_DIR):
                n = tuple(a + b for a, b in zip(c, d))
                if n in self.segnum:
                    mask |= 1 << s
                    children.append(self.segnum[n])
            out += struct.pack("<B", mask)
            out += struct.pack(f"<{len(children)}H", *children)
            vnums = [self.vertnum[tuple(a + b for a, b in zip(c, off))] for off in CORNERS]
            out += struct.pack("<8H", *vnums)
            wmask = sum(1 << s for s in range(6) if (c, s) in wall_at)
            out += struct.pack("<B", wmask)
            for s in range(6):
                if (c, s) in wall_at:
                    out += struct.pack("<B", wall_at[(c, s)][0])
            wall, floor, ceil, lamp = self.theme(c)
            for s in range(6):
                if mask & (1 << s) and (c, s) not in wall_at:
                    continue
                kind = wall_at.get((c, s), (None, None))[1]
                over = None
                if kind == "exit":
                    base = tex("exitfld")
                elif kind == "open":
                    base = tex(wall)
                elif kind == "door":
                    base, over = tex("plate"), tex("door00")
                elif self.cells[c] in self.STATIONS and s not in (1, 3):
                    base = tex(self.STATIONS[self.cells[c]][1])
                else:
                    base = tex(floor if s == 3 else ceil if s == 1 else wall)
                    if s == 1 and self.cells[c].isupper() and self.cells[c] not in "LT":
                        over = tex(lamp)
                out += struct.pack("<H", base | (0x8000 if over is not None else 0))
                if over is not None:
                    out += struct.pack("<H", over)
                for k in SIDE_TO_VERTS[s]:
                    p = self.verts[vnums[k]]
                    u, v = self.uv(s, p)
                    l = self.light_at(p)
                    out += struct.pack("<hhH", fx(u) >> 5, fx(v) >> 5, fx(l) >> 1)
        for c in self.order:
            light = self.light_at(np.array(c) + 0.5)
            special = self.STATIONS.get(self.cells[c], (0,))[0]
            matcen = 0xFF
            if self.cells[c] == self.MAKER:
                special, matcen = 4, self.makers().index(c)        # robotmaker
            out += struct.pack("<BBBBi", special, matcen, 0xFF, 0, fx(light))
        return bytes(out)

    def player(self):
        pos = tuple((a + 0.5) * CELL for a in self.start)
        o = bytearray(struct.pack("<BBBBBBH", 4, 0, 4, 1, 1, 0, self.segnum[self.start]))
        o += vec(pos) + vec((1, 0, 0)) + vec((0, 1, 0)) + vec((0, 0, 1))
        o += struct.pack("<ii", fx(4.0), fx(100.0)) + vec(pos)
        o += struct.pack("<BBB", 0, 0, 0)               # contains nothing
        o += vec((0, 0, 0)) + vec((0, 0, 0))            # velocity, thrust
        o += struct.pack("<iii", fx(4.0), fx(0.033), 0)  # mass, drag, brakes
        o += vec((0, 0, 0)) + vec((0, 0, 0))            # rotvel, rotthrust
        o += struct.pack("<hh", 0, 0)                   # turnroll, flags
        o += struct.pack("<i", 0) + bytes(60)           # model 0, anim angles
        o += struct.pack("<ii", 0, -1)                  # subobj flags, no override
        return bytes(o)

    def facing_start(self, c):
        """Orientation (r, u, f) turning a robot level toward the start, on
        the nearest of the four flat directions, so it meets you face on."""
        dx, dz = self.start[0] - c[0], self.start[2] - c[2]
        if abs(dx) > abs(dz):
            f = (1 if dx > 0 else -1, 0, 0)
        else:
            f = (0, 0, 1 if dz > 0 else -1)
        u = (0, 1, 0)
        r = (u[1] * f[2] - u[2] * f[1], u[2] * f[0] - u[0] * f[2], u[0] * f[1] - u[1] * f[0])
        return vec(r) + vec(u) + vec(f)

    # marker: (robot id, model, size, shields, mass, drag); shields, mass
    # and drag are replaced from the robot table (combat.ROBOTS) below.
    ROBOTS = {"*": (0, 1, 3.6, 16.0, 4.0, 0.5),
              "^": (1, 4, 2.8, 7.0, 1.5, 0.35),
              "#": (2, 5, 5.5, 60.0, 12.0, 0.8),
              "$": (3, 6, 5.0, 30.0, 100.0, 1.0),
              "F": (4, 12, 9.5, 260.0, 40.0, 0.9),
              "~": (5, 13, 3.0, 5.0, 2.0, 0.1)}
    STILL = "$"                         # robots that never move (AIB_STILL)

    def robot(self, c):
        rid, model_num, size, shields, mass, drag = self.ROBOTS[self.cells[c]]
        r = combat.ROBOTS[rid]
        shields, mass, drag = r["strength"], r["mass"], r["drag"]
        pos = tuple((a + 0.5) * CELL for a in c)
        o = bytearray(struct.pack("<BBBBBBH", 2, rid, 1, 1, 1, 0, self.segnum[c]))
        o += vec(pos) + self.facing_start(c)
        o += struct.pack("<ii", fx(size), fx(shields)) + vec(pos)
        o += struct.pack("<BBB", 0, 0, 0)
        o += vec((0, 0, 0)) + vec((0, 0, 0))
        o += struct.pack("<iii", fx(mass), fx(drag), 0)
        o += vec((0, 0, 0)) + vec((0, 0, 0))
        o += struct.pack("<hh", 0, 0)
        o += struct.pack("<B", 0x80 if self.cells[c] in self.STILL else 0x81) + bytes(11)
        o += struct.pack("<hhhh", self.segnum[c], -1, 0, 0)      # hide segment, path
        o += struct.pack("<i", model_num) + bytes(60)
        o += struct.pack("<ii", 0, -1)
        return bytes(o)

    def reactor(self, c):
        pos = tuple((a + 0.5) * CELL for a in c)
        o = bytearray(struct.pack("<BBBBBBH", 9, 0, 16, 0, 1, 0, self.segnum[c]))
        o += vec(pos) + vec((1, 0, 0)) + vec((0, 1, 0)) + vec((0, 0, 1))
        o += struct.pack("<ii", fx(6.0), fx(REACTOR_STRENGTH)) + vec(pos)
        o += struct.pack("<BBB", 0, 0, 0)
        o += struct.pack("<i", 2) + bytes(60)                    # model 2, the reactor
        o += struct.pack("<ii", 0, -1)
        return bytes(o)

    def clutter(self, c):
        model_num, origin, size, shields = self.scenery[self.cells[c]]
        x, y, z = ((a + 0.5) * CELL for a in c)
        pos = (x, y - CELL / 2 + origin + 0.2, z)
        o = bytearray(struct.pack("<BBBBBBH", 11, 0, 0, 0, 1, 0, self.segnum[c]))
        o += vec(pos) + self.facing_start(c)
        o += struct.pack("<ii", fx(size), fx(shields)) + vec(pos)
        o += struct.pack("<BBB", 0, 0, 0)
        o += struct.pack("<i", model_num) + bytes(60)
        o += struct.pack("<ii", 0, -1)
        return bytes(o)

    # shield boost, energy, four Impact missiles, the Spray Gun, four Seekers
    POWERUPS = {"+": 2, "%": 1, "!": 11, "W": 14, "?": 19, "J": 15}

    def powerup(self, c, kind, vclip):
        pos = tuple((a + 0.5) * CELL for a in c)
        o = bytearray(struct.pack("<BBBBBBH", 7, kind, 13, 0, 5, 0, self.segnum[c]))
        o += vec(pos) + vec((1, 0, 0)) + vec((0, 1, 0)) + vec((0, 0, 1))
        o += struct.pack("<ii", fx(3.0), 0) + vec(pos)
        o += struct.pack("<BBB", 0, 0, 0)
        o += struct.pack("<i", 1)                                # count
        o += struct.pack("<iiB", vclip, 0, 0)
        return bytes(o)

    def miner(self, c):
        """A miner to pick up (the engine's hostage, drawn as a sprite)."""
        x, y, z = ((a + 0.5) * CELL for a in c)
        pos = (x, y - CELL / 2 + 5.2, z)
        o = bytearray(struct.pack("<BBBBBBH", 3, 0, 0, 0, 4, 0, self.segnum[c]))
        o += vec(pos) + vec((1, 0, 0)) + vec((0, 1, 0)) + vec((0, 0, 1))
        o += struct.pack("<ii", fx(5.0), fx(100.0)) + vec(pos)
        o += struct.pack("<BBB", 0, 0, 0)
        o += struct.pack("<iiB", self.powerup_vclips["P"], 0, 0)
        return bytes(o)

    def game(self, base):
        """Game data, with file offsets counted from `base`."""
        objects = [self.player()] + [self.robot(c) for c in self.order if self.cells[c] in self.ROBOTS]
        objects += [self.reactor(c) for c in self.order if self.cells[c] == "&"]
        objects += [self.clutter(c) for c in self.order if self.cells[c] in self.scenery]
        objects += [self.miner(c) for c in self.order if self.cells[c] == "P"]
        objects += [self.powerup(c, self.POWERUPS[self.cells[c]], self.powerup_vclips[self.cells[c]])
                    for c in self.order if self.cells[c] in self.POWERUPS]
        wall_recs, _at, links = self.walls_list()
        triggers = [self.exit_trigger() for _ in self.exit_sides()]
        makers = self.makers()
        if makers:
            segs = [self.segnum[c] for c in makers][:10]
            triggers.append(struct.pack("<BBBxii", 2, 0, len(segs), 0, 0)
                            + struct.pack("<10h", *(segs + [0] * (10 - len(segs))))
                            + struct.pack("<10h", *([0] * 10)))
        bits = 0
        for m in self.makes:
            bits |= 1 << self.ROBOTS[m][0]
        matcens = [struct.pack("<IIiihBx", bits, 0, 0, 0, self.segnum[c], i)
                   for i, c in enumerate(makers)]
        head = bytearray(struct.pack("<hhi", 0x6705, GAME_VERSION, 0))
        head += self.name.encode("ascii")[:14].ljust(15, b"\0")
        head += struct.pack("<i", 1)
        offsets_at = len(head)
        # (offset, count, size) entries, patched below.
        entries = [("player", 0, 0), ("object", len(objects), 264), ("walls", len(wall_recs), 24),
                   ("doors", 0, 16), ("triggers", len(triggers), 52), ("links", 0, 0),
                   ("control", 1, 42), ("matcen", len(matcens), 20), ("dl_indices", 0, 6),
                   ("delta_light", 0, 8)]
        head += struct.pack("<ii", -1, 0)               # player: offset, size
        for _name, n, size in entries[1:]:
            head += struct.pack("<iii", -1, n, size)
        head += (self.name + "\n").encode("ascii")
        head += struct.pack("<h", 0)                    # no model names
        pos = {}
        body = bytearray()
        pos["player"] = len(head)
        pos["object"] = len(head)
        body += b"".join(objects)
        pos["walls"] = len(head) + len(body)
        body += b"".join(wall_recs)
        pos["doors"] = pos["links"] = len(head) + len(body)
        pos["triggers"] = len(head) + len(body)
        body += b"".join(triggers)
        pos["control"] = len(head) + len(body)
        links = links[:10]
        segs = [sg for sg, _ in links] + [0] * (10 - len(links))
        sides = [sd for _, sd in links] + [0] * (10 - len(links))
        body += struct.pack("<H10H10H", len(links), *segs, *sides)    # opened by the reactor
        pos["matcen"] = len(head) + len(body)
        body += b"".join(matcens)
        pos["dl_indices"] = pos["delta_light"] = len(head) + len(body)
        # Patch the offsets (file-absolute).
        at = offsets_at
        struct.pack_into("<i", head, at, base + pos["player"])
        at += 8
        for name, _n, _s in entries[1:]:
            struct.pack_into("<i", head, at, base + pos[name])
            at += 12
        return bytes(head + body)

    def build(self, palette_name="groupa.256"):
        top = bytearray(b"LVLP")
        top += struct.pack("<iii", LEVEL_VERSION, 0, 0)
        top += struct.pack("<ihb", 0, 0, 0)             # unused since version 8
        top += (palette_name + "\n").encode("ascii")
        top += struct.pack("<ii", 30, REACTOR_STRENGTH)  # reactor: blast time, strength
        top += struct.pack("<i", 0)                     # no flickering lights
        top += struct.pack("<i", 0)                     # secret return segment
        for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):     # its orientation (r, f, u)
            top += vec(v)
        mine = self.mine()
        mine_at = len(top)
        game_at = mine_at + len(mine)
        struct.pack_into("<ii", top, 8, mine_at, game_at)
        return bytes(top) + mine + self.game(game_at)
