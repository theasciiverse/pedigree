"""What fights: animations (vclips), weapons, robots and pick-ups, as the
HAM records the engine reads (vclip.h, weapon.cpp, robot.cpp,
powerup.cpp), with sprites from sprites.py.

Weapon and animation slot numbers are fixed by the engine: weapon 0 is
the player's first gun, 8 the first missile, 9 the flare, 5 our drone's
shot; animation 2 is the small explosion, 61 the warp-in, and so on.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import struct

from . import sprites as S
from . import sounds as SND
from .model import fx

N_VCLIPS = 100
N_WEAPONS = 36
N_POWERUPS = 50
NDL = 5

# Animation slots.
V_PLAYER_HIT = 1
V_SMALL_EXPL = 2
V_BIG_EXPL = 3
V_PULSE_FLASH = 11
V_DRONE_FLASH = 12
V_SPARK = 13
V_POD = 20
V_POD_SHIELD = 21
V_POD_ENERGY = 22
V_POD_MISSILE = 23
V_POD_SPRAY = 24
V_POD_SEEKER = 25
V_MINER = 26
V_POD_ION = 27
V_BIG_PLAYER_EXPL = 58
V_APPEAR = 61
V_POWERUP_GONE = 62

# Weapon slots.
W_PULSE = 0
W_DRONE = 5
W_IMPACT = 8
W_SPRAY = 12
W_ION = 13
W_SEEKER = 15
W_FLARE = 9
W_REACTOR = 6
W_WASP = 10
W_BRUTE = 24
W_SENTRY = 25
W_FOREMAN = 26

NONE8 = 0xFF


def vclip_record(frames, play_time, light=0.0, flags=0):
    n = len(frames)
    padded = list(frames) + [0] * (30 - n)
    return struct.pack("<iiiB3xBx30Hi", fx(play_time), n, fx(play_time / n),
                       flags, NONE8, *padded, fx(light))


def weapon_record(w):
    g = dict(render=1, persistent=0, model=NONE8, model_inner=NONE8,
             flash_vclip=NONE8, robot_hit_vclip=V_SPARK, wall_hit_vclip=V_SPARK,
             fire_count=1, ammo_usage=0, weapon_vclip=NONE8, destroyable=0,
             matter=0, bounce=0, homing=0, speedvar=128, flags=0, flash=0,
             afterburner_size=0, children=NONE8, energy=0.0, fire_wait=0.25,
             flash_sound=NONE8, robot_hit_sound=SND.ROBOT_HIT, wall_hit_sound=SND.S_SPARK,
             bitmap=0, blob=1.0, flash_size=1.0, impact=2.0, strength=5.0,
             speed=100.0, mass=0.2, drag=0.0, thrust=0.0, po_len=10.0, light=0.0,
             lifetime=3.0, damage_radius=0.0)
    g.update(w)

    def per_dl(v):
        return v if isinstance(v, (list, tuple)) else [v] * NDL

    out = struct.pack("<BBBxBx", g["render"], g["persistent"], g["model"], g["model_inner"])
    out += struct.pack("<BBBx", g["flash_vclip"], g["robot_hit_vclip"], g["flash_sound"])
    out += struct.pack("<Bb", g["wall_hit_vclip"], g["fire_count"])
    out += struct.pack("<Bx", g["robot_hit_sound"])
    out += struct.pack("<bB", g["ammo_usage"], g["weapon_vclip"])
    out += struct.pack("<Bx", g["wall_hit_sound"])
    out += struct.pack("<bBBbBBbbB", g["destroyable"], g["matter"], g["bounce"], g["homing"],
                       g["speedvar"], g["flags"], g["flash"], g["afterburner_size"], g["children"])
    out += struct.pack("<iiiH", fx(g["energy"]), fx(g["fire_wait"]), fx(1.0), g["bitmap"])
    out += struct.pack("<iii", fx(g["blob"]), fx(g["flash_size"]), fx(g["impact"]))
    out += struct.pack("<5i", *(fx(v) for v in per_dl(g["strength"])))
    out += struct.pack("<5i", *(fx(v) for v in per_dl(g["speed"])))
    out += struct.pack("<7i", fx(g["mass"]), fx(g["drag"]), fx(g["thrust"]), fx(g["po_len"]),
                       fx(g["light"]), fx(g["lifetime"]), fx(g["damage_radius"]))
    out += struct.pack("<HH", 0, 0)                                             # pictures
    assert len(out) == 125, len(out)
    return out


def robot_record(r):
    out = struct.pack("<i", r["model"])
    guns = list(r["guns"]) + [(0, 0, 0)] * (8 - len(r["guns"]))
    for g in guns:
        out += struct.pack("<3i", *(fx(c) for c in g))
    out += bytes(8)                                             # gun submodels
    out += struct.pack("<hhhh", r["exp1"], r["exp1_sound"], r["exp2"], r["exp2_sound"])
    cid, ccount, cprob = r.get("contains", (0, 0, 0))     # power-up it may drop
    out += struct.pack("<BBBBBbBb", r["weapon"], r.get("weapon2", NONE8), len(r["guns"]),
                       cid, ccount, cprob, 7 if ccount else 0, r.get("kamikaze", 0))
    out += struct.pack("<hbb", r["score"], r.get("badass", 0), 0)
    out += struct.pack("<iiii", fx(r["light"]), fx(r["strength"]), fx(r["mass"]), fx(r["drag"]))
    for key in ("fov", "firing_wait", "firing_wait", "turn_time", "max_speed", "circle"):
        out += struct.pack("<5i", *(fx(v) for v in r[key]))
    out += struct.pack("<5b", *r["rapidfire"]) + struct.pack("<5b", *r["evade"])
    out += struct.pack("<bb", 0, r.get("attack", 0))           # cloak, attack type
    out += bytes([r["see_sound"], NONE8, NONE8, NONE8])         # see/attack/claw/taunt
    # boss, companion, smart blobs, energy blobs, thief, pursuit, lightcast, death roll
    out += struct.pack("<8B", r.get("boss", 0), 0, 0, r.get("energy_blobs", 0), 0, 0, 0,
                       r.get("death_roll", 0))
    out += struct.pack("<B3x", 0)                               # flags
    out += struct.pack("<BBBB", r.get("deathroll_sound", NONE8), 0, r["behavior"], r["aim"])
    out += bytes(9 * 5 * 4)                                     # no joint animation
    out += struct.pack("<I", 0xABCD)
    return out


def powerup_record(vclip, size=3.0, light=0.3, sound=NONE8):
    return struct.pack("<B3xB3xii", vclip, sound, fx(size), fx(light))


def reactor_record(model, guns):
    """guns: (point, direction) pairs; up to eight."""
    pts = [g for g, _ in guns] + [(0, 0, 0)] * (8 - len(guns))
    dirs = [d for _, d in guns] + [(0, 0, 0)] * (8 - len(guns))
    out = struct.pack("<iI", model, len(guns))
    for v in pts + dirs:
        out += struct.pack("<3i", *(fx(c) for c in v))
    return out


def door_clip(frames, play_time=0.8):
    """The wall animation record (wall.cpp): frames are texture numbers,
    drawn over the wall (not WCF_TMAP1)."""
    padded = list(frames) + [0] * (50 - len(frames))
    return (struct.pack("<iH50H", fx(play_time), len(frames), *padded)
            + struct.pack("<BxBxh", SND.S_DOOR, SND.S_DOOR, 0)
            + b"door".ljust(13, b"\0") + b"\0")


REACTOR_GUNS = [((5.2 * x, 1.0, 5.2 * z), (x, 0.0, z))
                for x, z in ((1, 0), (-1, 0), (0, 1), (0, -1),
                             (0.7, 0.7), (-0.7, 0.7), (0.7, -0.7), (-0.7, -0.7))]


DRONE = dict(
    model=1, guns="nose", exp1=V_SMALL_EXPL, exp2=V_BIG_EXPL,
    exp1_sound=SND.S_EXPL_SMALL, exp2_sound=SND.S_EXPL_BIG, see_sound=SND.S_DRONE_SEE,
    weapon=W_DRONE, score=150, light=0.4, strength=16.0, mass=4.0, drag=0.12,
    fov=[0.3] * NDL,                         # cosine: sees about 72 degrees off its nose
    firing_wait=[2.4, 1.8, 1.4, 1.1, 0.8],
    turn_time=[1.2, 1.0, 0.8, 0.6, 0.5],
    max_speed=[22, 28, 34, 40, 46],
    circle=[40, 35, 30, 25, 20],
    rapidfire=[0, 0, 1, 1, 2], evade=[0, 1, 2, 3, 4],
    behavior=0x81, aim=200,                  # AIB_NORMAL; aim 255 is perfect
)


WASP = dict(DRONE,
    model=4, guns="nose", weapon=W_WASP, score=120, light=0.3,
    strength=7.0, mass=1.5, drag=0.08,
    fov=[0.0] * NDL,                         # sees 90 degrees off its nose
    firing_wait=[1.2, 0.9, 0.7, 0.55, 0.45],
    turn_time=[0.6, 0.5, 0.4, 0.35, 0.3],
    max_speed=[40, 48, 56, 64, 72],
    circle=[25, 22, 18, 15, 12],
    rapidfire=[1, 2, 2, 3, 3], evade=[2, 3, 4, 5, 6], aim=170,
)

BRUTE = dict(DRONE,
    model=5, guns="pair", weapon=W_BRUTE, score=400,
    light=0.6, strength=60.0, mass=12.0, drag=0.2,
    fov=[0.5] * NDL,
    firing_wait=[3.0, 2.5, 2.0, 1.7, 1.4],
    turn_time=[2.4, 2.0, 1.7, 1.4, 1.2],
    max_speed=[12, 14, 17, 20, 23],
    circle=[50, 45, 40, 35, 30],
    rapidfire=[0, 0, 0, 1, 1], evade=[0, 0, 1, 1, 2], aim=230,
    contains=(2, 1, 8),                      # half the time, a shield boost
)

SENTRY = dict(DRONE,
    model=6, guns="turret", weapon=W_SENTRY, score=250, light=0.5,
    strength=30.0, mass=100.0, drag=1.0,
    fov=[0.0] * NDL,
    firing_wait=[1.8, 1.4, 1.1, 0.9, 0.7],
    turn_time=[1.6, 1.3, 1.1, 0.9, 0.8],
    max_speed=[0] * NDL, circle=[0] * NDL,
    rapidfire=[1, 1, 2, 2, 3], evade=[0] * NDL, aim=220,
    behavior=0x80,                           # AIB_STILL: turns and fires, never moves
)

# The Foreman: a mining rig gone rogue, the first boss. Boss type 1 (the
# engine's simplest): it cloaks and jumps about the mine when hurt, and
# its death opens the way out like a reactor's. Three guns fire drill
# bolts. (A second weapon type, weapon2, made it fire nearly every frame:
# the engine paces weapon2 for robots whose firing animation it waits on,
# and ours have none.)
FOREMAN = dict(DRONE,
    model=12, guns="boss", weapon=W_FOREMAN, score=5000,
    light=1.0, strength=260.0, mass=40.0, drag=0.25,
    fov=[-0.3] * NDL,                        # sees nearly all round
    firing_wait=[2.4, 2.0, 1.7, 1.4, 1.2],
    turn_time=[1.6, 1.4, 1.2, 1.0, 0.9],
    max_speed=[14, 17, 20, 24, 28],
    circle=[50, 45, 40, 35, 30],
    rapidfire=[0, 0, 1, 1, 2], evade=[1, 1, 2, 2, 3], aim=200,
    boss=1, death_roll=6, deathroll_sound=SND.S_EXPL_BIG, energy_blobs=0,
)

# The Spark: a blasting charge on thrusters. It flies straight at the
# ship (the engine's kamikaze flag, twice its top speed when attacking)
# and blows up on contact; badass is the blast's damage at its centre,
# fading out to four times that distance. It spits a weak sting now and
# then: our robots have no animations, and the engine's AI only starts
# one chasing through its firing (a melee or gunless robot never moves).
SPARK = dict(DRONE,
    model=13, guns="nose", score=100, light=0.6, strength=5.0, mass=2.0, drag=0.1,
    weapon=W_WASP, fov=[0.0] * NDL, firing_wait=[3.0, 2.6, 2.2, 1.9, 1.6],
    turn_time=[0.9, 0.8, 0.7, 0.6, 0.5],
    max_speed=[16, 20, 24, 28, 32],
    circle=[0] * NDL, rapidfire=[0] * NDL, evade=[0, 0, 1, 1, 2], aim=255,
    kamikaze=1, badass=12,
)

ROBOTS = [DRONE, WASP, BRUTE, SENTRY, FOREMAN, SPARK]
# Drag sets a robot's top speed with the AI's push (speed is about push
# over drag; max_speed only caps it). Above about 0.3 they crawl.


def gun_points(style, pts):
    """Gun positions from the model's extent: at the nose, a pair at the
    front corners, or high on a turret's head."""
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    mid_y = (lo[1] + hi[1]) / 2
    if style == "pair":
        return [(-0.6 * hi[0], mid_y, 0.8 * hi[2]), (0.6 * hi[0], mid_y, 0.8 * hi[2])]
    if style == "none":
        return []
    if style == "boss":
        return [(0.0, hi[1] * 0.6, 0.9 * hi[2]),
                (-0.7 * hi[0], mid_y, 0.95 * hi[2]), (0.7 * hi[0], mid_y, 0.95 * hi[2])]
    if style == "turret":
        return [(0.0, lo[1] + 0.75 * (hi[1] - lo[1]), hi[2])]
    return [(0.0, mid_y, 0.95 * hi[2])]


def build(pig, pal6, ham, model_points):
    """Fill ham.vclips, ham.weapons, ham.robots, ham.powerups."""
    def frames(name, imgs):
        return [pig.add(f"{name}{i:02d}", S.to_idx(a, pal6), flags=1) for i, a in enumerate(imgs)]

    small = frames("exps", S.explosion(48, 8, seed=3))
    big = frames("expb", S.explosion(64, 10, seed=7))
    hit = frames("hitp", S.shrink(S.explosion(32, 5, seed=5, hot=(1, 1, 1), mid=(0.6, 0.8, 1.0),
                                              smoke=(0.3, 0.35, 0.5)), 0.3))
    spark = frames("sprk", S.explosion(16, 4, seed=9, hot=(1, 1, 0.8), mid=(1, 0.8, 0.3)))
    pflash = frames("flp", S.flash(16, 3, (0.3, 1.0, 0.6)))
    dflash = frames("fld", S.flash(16, 3, (1.0, 0.3, 0.2)))
    appear = frames("warp", S.sparkle(64, 10))
    podf = frames("pod", S.pod(16, 8))

    v = [vclip_record(small, 0.8, light=0.8)] * N_VCLIPS
    v[V_PLAYER_HIT] = vclip_record(hit, 0.4, light=0.4)
    v[V_BIG_EXPL] = vclip_record(big, 1.2, light=1.2)
    v[V_PULSE_FLASH] = vclip_record(pflash, 0.15, light=0.5)
    v[V_DRONE_FLASH] = vclip_record(dflash, 0.15, light=0.5)
    v[V_SPARK] = vclip_record(spark, 0.3, light=0.6)
    v[V_POD] = vclip_record(podf, 1.0, light=0.4)
    for slot, name, colour in ((V_POD_SHIELD, "pods", (0.3, 0.6, 1.0)),
                               (V_POD_ENERGY, "pode", (1.0, 0.85, 0.2)),
                               (V_POD_MISSILE, "podm", (1.0, 0.45, 0.1)),
                               (V_POD_SPRAY, "podw", (0.7, 1.0, 0.3)),
                               (V_POD_SEEKER, "podk", (1.0, 0.35, 0.9)),
                               (V_POD_ION, "podi", (0.35, 0.75, 1.0))):
        v[slot] = vclip_record(frames(name, S.pod(16, 8, colour)), 1.0, light=0.4)
    v[V_MINER] = vclip_record(frames("minr", S.miner(64, 8)), 1.2, light=0.3)
    v[V_BIG_PLAYER_EXPL] = vclip_record(big, 1.6, light=1.5)
    v[V_APPEAR] = vclip_record(appear, 1.0, light=0.8)
    v[V_POWERUP_GONE] = vclip_record(spark, 0.3, light=0.4)
    ham.vclips = v

    def shot(name, n, core, rim):
        return pig.add(name, S.to_idx(S.glow(n, core, rim), pal6), flags=1)

    pulse = dict(bitmap=shot("bpulse", 12, (1, 1, 1), (0.2, 1.0, 0.5)), blob=0.6,
                 flash_vclip=V_PULSE_FLASH, flash_sound=SND.LASER_FIRED, energy=0.5, fire_wait=0.22, strength=4.0,
                 speed=140.0, lifetime=2.5, light=0.6, flash_size=0.7)
    drone = dict(bitmap=shot("bdrone", 12, (1, 1, 0.8), (1.0, 0.25, 0.15)), blob=1.1,
                 flash_vclip=V_DRONE_FLASH, flash_sound=SND.S_DRONE_FIRE, strength=[3, 4, 5, 6, 7],
                 speed=[50, 60, 70, 80, 90], lifetime=4.0, light=0.5, flash_size=1.4)
    impact = dict(bitmap=shot("bimpact", 16, (1, 1, 0.7), (1.0, 0.55, 0.1)), blob=1.4,
                  flash_vclip=V_PULSE_FLASH, flash_sound=SND.S_MISSILE, matter=1, destroyable=1, ammo_usage=1,
                  fire_wait=0.6, strength=30.0, speed=90.0, lifetime=5.0, light=1.0,
                  damage_radius=18.0, impact=6.0, robot_hit_vclip=V_SMALL_EXPL,
                  wall_hit_vclip=V_SMALL_EXPL, robot_hit_sound=SND.S_EXPL_SMALL,
                  wall_hit_sound=SND.S_EXPL_SMALL)
    flare = dict(bitmap=shot("bflare", 12, (1, 1, 1), (1.0, 0.9, 0.5)), blob=1.0,
                 flash_sound=SND.S_FLARE, fire_wait=0.5, energy=1.0, strength=1.0, speed=60.0, lifetime=12.0,
                 light=2.0, persistent=0)
    w = [weapon_record(pulse)] * N_WEAPONS
    w[W_DRONE] = weapon_record(drone)
    w[W_IMPACT] = weapon_record(impact)
    w[W_FLARE] = weapon_record(flare)
    # The Spray Gun: the engine fires three of these per shot, fanned out
    # side to side and up and down in turn.
    spray = dict(bitmap=shot("bspray", 10, (1, 1, 0.9), (0.7, 1.0, 0.2)), blob=0.55,
                 flash_vclip=V_PULSE_FLASH, flash_sound=SND.S_SPRAY, energy=0.6, fire_wait=0.25,
                 strength=3.0, speed=120.0, lifetime=2.0, light=0.5, flash_size=0.7)
    w[W_SPRAY] = weapon_record(spray)
    # The Ion Gun: quick, hard-hitting bolts that drink energy.
    ion = dict(bitmap=shot("bion", 12, (1, 1, 1), (0.3, 0.7, 1.0)), blob=0.7,
               flash_vclip=V_PULSE_FLASH, flash_sound=SND.S_ION, energy=1.0, fire_wait=0.15,
               strength=8.0, speed=160.0, lifetime=2.0, light=0.7, flash_size=0.7, impact=3.0)
    w[W_ION] = weapon_record(ion)
    seeker = dict(impact, bitmap=shot("bseeker", 16, (1, 0.9, 1), (1.0, 0.3, 0.85)),
                  homing=1, strength=26.0, speed=70.0, lifetime=7.0, thrust=0.0)
    w[W_SEEKER] = weapon_record(seeker)
    reactor_shot = dict(bitmap=shot("breact", 14, (1, 1, 0.9), (1.0, 0.6, 0.1)), blob=1.6,
                        flash_vclip=V_DRONE_FLASH, flash_sound=SND.S_DRONE_FIRE,
                        strength=[4, 5, 6, 8, 10], speed=[45, 55, 65, 75, 85],
                        lifetime=5.0, light=0.8, flash_size=2.0)
    w[W_REACTOR] = weapon_record(reactor_shot)
    sting = dict(bitmap=shot("bwasp", 10, (1, 1, 0.8), (0.7, 1.0, 0.2)), blob=0.7,
                 flash_vclip=V_PULSE_FLASH, flash_sound=SND.S_DRONE_FIRE,
                 strength=[1.5, 2, 2.5, 3, 3.5], speed=[80, 90, 100, 110, 120],
                 lifetime=3.0, light=0.4, flash_size=1.0)
    heavy = dict(bitmap=shot("bbrute", 16, (1, 0.9, 1), (0.75, 0.2, 1.0)), blob=2.0,
                 flash_vclip=V_DRONE_FLASH, flash_sound=SND.S_MISSILE,
                 strength=[8, 10, 12, 14, 16], speed=[35, 40, 45, 50, 55],
                 lifetime=6.0, light=1.0, flash_size=2.4, impact=5.0, damage_radius=10.0,
                 robot_hit_vclip=V_SMALL_EXPL, wall_hit_vclip=V_SMALL_EXPL,
                 wall_hit_sound=SND.S_EXPL_SMALL)
    w[W_WASP] = weapon_record(sting)
    sentry_shot = dict(bitmap=shot("bsentry", 12, (1, 1, 0.8), (1.0, 0.6, 0.1)), blob=1.0,
                       flash_vclip=V_DRONE_FLASH, flash_sound=SND.S_DRONE_FIRE,
                       strength=[3, 4, 5, 6, 7], speed=[70, 80, 90, 100, 110],
                       lifetime=4.0, light=0.6, flash_size=1.4)
    w[W_SENTRY] = weapon_record(sentry_shot)
    w[W_BRUTE] = weapon_record(heavy)
    drill = dict(heavy, bitmap=shot("bdrill", 16, (1, 1, 0.9), (1.0, 0.25, 0.1)), blob=1.8,
                 strength=[3, 4, 5, 6, 8], speed=[50, 56, 62, 70, 78], damage_radius=0.0,
                 impact=3.0)
    w[W_FOREMAN] = weapon_record(drill)
    ham.weapons = w

    ham.robots = [robot_record(dict(r, guns=gun_points(r["guns"], model_points[r["model"]])))
                  for r in ROBOTS]
    p = [powerup_record(V_POD, sound=SND.S_PICKUP)] * N_POWERUPS
    p[1] = powerup_record(V_POD_ENERGY, sound=SND.S_PICKUP)       # energy
    p[2] = powerup_record(V_POD_SHIELD, sound=SND.S_PICKUP)       # shield boost
    p[10] = p[11] = powerup_record(V_POD_MISSILE, sound=SND.S_PICKUP)
    p[14] = powerup_record(V_POD_SPRAY, sound=SND.S_PICKUP)       # the Spray Gun
    p[15] = powerup_record(V_POD_ION, sound=SND.S_PICKUP)         # the Ion Gun
    p[18] = p[19] = powerup_record(V_POD_SEEKER, sound=SND.S_PICKUP)
    ham.powerups = p
    ham.reactors = [reactor_record(2, REACTOR_GUNS)]
    ham.powerup_vclips = {"+": V_POD_SHIELD, "%": V_POD_ENERGY, "!": V_POD_MISSILE,
                          "W": V_POD_SPRAY, "?": V_POD_SEEKER, "J": V_POD_ION,
                          "P": V_MINER}
