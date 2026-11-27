"""Sound effects synthesised in code (all ours), and the table that maps
the engine's sound slots (common/main/sounds.h) to them.

Samples are written at 22050 Hz for descent2.s22 and resampled to
11025 Hz for descent2.s11; both are 8-bit unsigned mono.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import numpy as np

RATE = 22050
MAX_SOUNDS = 254
NONE = 0xFF

# Engine slots (sounds.h) and slots of our own for our weapons and robot.
LASER_FIRED = 10
BADASS_EXPLOSION = 11
ROBOT_HIT_PLAYER = 17
ROBOT_HIT = 20
VOLATILE_WALL_HIT = 21
WEAPON_HIT_DOOR = 27
LASER_HIT_CLUTTER = 30
EXPLODING_WALL = 31
PLAYER_HIT_WALL = 70
PLAYER_GOT_HIT = 71
HUD_MESSAGE = 117
HUD_KILL = 118
HOMING_WARNING = 122
GOOD_PRIMARY = 153
GOOD_SECONDARY = 154
ALREADY_SELECTED = 155
BAD_SELECTION = 156
ROBOT_SEE_DEFAULT = 170
ROBOT_ATTACK_DEFAULT = 171
DROP_WEAPON = 39

S_DRONE_FIRE = 2
S_MISSILE = 3
S_FLARE = 4
S_EXPL_SMALL = 5
S_EXPL_BIG = 6
S_SPARK = 7
S_DRONE_SEE = 8
S_PICKUP = 9
S_DOOR = 12
S_SPRAY = 13
S_ION = 14
SIREN = 32
REFUEL = 62
HOSTAGE_RESCUED = 91


def _t(sec):
    return np.arange(int(RATE * sec)) / RATE


def _env(n, attack=0.005, decay=None, curve=3.0):
    t = np.arange(n) / RATE
    a = np.clip(t / attack, 0, 1) if attack else np.ones(n)
    d = (1 - np.arange(n) / n) ** curve if decay is None else np.exp(-t / decay)
    return a * d


def _sweep(f0, f1, sec, wave="saw"):
    t = _t(sec)
    f = f0 * (f1 / f0) ** (t / sec)
    ph = np.cumsum(f) / RATE
    if wave == "saw":
        return 2 * (ph % 1) - 1
    if wave == "square":
        return np.sign(np.sin(2 * np.pi * ph))
    return np.sin(2 * np.pi * ph)


def _noise(sec, seed):
    return np.random.default_rng(seed).uniform(-1, 1, len(_t(sec)))


def _lowpass(x, alpha):
    """One-pole low pass; alpha may be an array (a sweeping filter)."""
    al = np.broadcast_to(np.asarray(alpha, dtype=np.float64), x.shape).tolist()
    y = [0.0] * len(x)
    acc = 0.0
    for i, v in enumerate(x.tolist()):
        acc += al[i] * (v - acc)
        y[i] = acc
    return np.array(y)


def pulse():
    x = 0.6 * _sweep(1600, 420, 0.13, "square") + 0.4 * _sweep(1610, 430, 0.13)
    return x * _env(len(x), curve=2.0)


def spray():
    """Three quick chirps on top of each other: the Spray Gun."""
    x = sum(_sweep(f, f * 0.3, 0.12, "square") for f in (1300, 1700, 2100)) / 3
    return 0.8 * x * _env(len(x), curve=2.5)


def ion():
    """A short electric crack: the Ion Gun."""
    t = _t(0.1)
    buzz = np.sign(np.sin(2 * np.pi * 95 * t)) * 0.4
    zap = _sweep(2400, 600, 0.1, "saw") * 0.5
    n = _noise(0.1, 14) * 0.3
    return (buzz + zap + n) * _env(len(t), attack=0.001, curve=2.2)


def drone_fire():
    x = _sweep(520, 190, 0.2, "saw") * (0.7 + 0.3 * _sweep(40, 40, 0.2, "square"))
    return 0.9 * x * _env(len(x), curve=1.6)


def missile():
    n = _noise(0.55, 3)
    sweep = np.linspace(0.05, 0.35, len(n))
    whoosh = _lowpass(n, sweep)
    rumble = _sweep(70, 110, 0.55, "sine")
    x = 2.2 * whoosh + 0.5 * rumble
    return x * _env(len(x), attack=0.03, curve=1.4)


def flare():
    n = _noise(0.35, 4)
    x = _lowpass(n, 0.5) - _lowpass(n, 0.08)
    return 1.4 * x * _env(len(x), attack=0.02, curve=1.2)


def explosion(sec, seed, deep):
    n = _noise(sec, seed)
    cut = np.linspace(0.35, 0.02, len(n)) * deep
    x = _lowpass(n, cut) * 3.0
    thump = _sweep(90 * deep, 35, sec, "sine") * _env(len(n), decay=0.12)
    return np.clip(x + 0.8 * thump, -1, 1) * _env(len(n), attack=0.002, curve=1.8)


def spark():
    n = _noise(0.07, 7)
    x = n - _lowpass(n, 0.3)
    return 1.2 * x * _env(len(x), attack=0.001, curve=3)


def clank():
    t = _t(0.25)
    x = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((523, 0.5), (1371, 0.35), (2217, 0.25), (3329, 0.15)))
    return x * _env(len(t), attack=0.001, decay=0.06)


def thud(sec=0.25, seed=11):
    n = _lowpass(_noise(sec, seed), 0.15) * 2.5
    body = _sweep(120, 45, sec, "sine")
    return np.clip(n + body, -1, 1) * _env(len(n), attack=0.001, decay=sec / 4)


def beep(freqs, each=0.06, wave="square", level=0.5):
    parts = [level * _sweep(f, f, each, wave) * _env(int(RATE * each), attack=0.003, curve=1.2)
             for f in freqs]
    return np.concatenate(parts)


def chirp():
    x = _sweep(900, 1500, 0.09, "sine")
    y = _sweep(1500, 700, 0.12, "sine")
    z = np.concatenate([x, y])
    return 0.7 * z * (0.6 + 0.4 * _sweep(30, 30, len(z) / RATE, "square"))


def door():
    n = _noise(0.6, 21)
    hiss = (n - _lowpass(n, 0.2)) * 0.5 * _env(len(n), attack=0.05, curve=1.0)
    hum = 0.35 * _sweep(70, 95, 0.6, "saw") * _env(len(n), attack=0.02, curve=0.8)
    clunk = np.zeros(len(n))
    c = thud(0.12, 22)
    clunk[-len(c):] = c * 0.8
    return hiss + hum + clunk


def pickup():
    return beep([523, 659, 784, 1046], 0.035, "sine", 0.7)


def siren():
    t = _t(1.0)
    f = 500 + 350 * (0.5 - 0.5 * np.cos(2 * np.pi * t))
    ph = np.cumsum(f) / RATE
    x = 0.55 * np.sign(np.sin(2 * np.pi * ph)) + 0.3 * np.sin(4 * np.pi * ph)
    return x * np.clip(t / 0.02, 0, 1) * np.clip((1 - t) / 0.02, 0, 1)


def refuel():
    """A short rising hum, played four times a second while a station gives."""
    t = _t(0.22)
    f = 220 + 160 * t / 0.22
    ph = np.cumsum(f) / RATE
    x = 0.4 * np.sin(2 * np.pi * ph) + 0.2 * np.sin(4 * np.pi * ph) + 0.1 * np.sin(6 * np.pi * ph)
    return x * np.clip(t / 0.02, 0, 1) * np.clip((0.22 - t) / 0.05, 0, 1)


def to_u8(x, rate=RATE):
    x = np.asarray(x, dtype=np.float64)
    if rate != RATE:
        x = x[: len(x) - len(x) % 2].reshape(-1, 2).mean(axis=1)
    return (np.clip(x, -1, 1) * 120 + 128).astype(np.uint8)


def build():
    """Returns (samples by name in file order, Sounds table)."""
    effects = [
        ("pulse", pulse(), [LASER_FIRED]),
        ("spray", spray(), [S_SPRAY]),
        ("ion", ion(), [S_ION]),
        ("dronefir", drone_fire(), [S_DRONE_FIRE]),
        ("missile", missile(), [S_MISSILE, DROP_WEAPON]),
        ("flare", flare(), [S_FLARE]),
        ("explsm", explosion(0.7, 5, 1.0), [S_EXPL_SMALL, BADASS_EXPLOSION, VOLATILE_WALL_HIT]),
        ("explbig", explosion(1.4, 6, 0.7), [S_EXPL_BIG, EXPLODING_WALL]),
        ("spark", spark(), [S_SPARK, LASER_HIT_CLUTTER, WEAPON_HIT_DOOR]),
        ("clank", clank(), [ROBOT_HIT]),
        ("hurt", thud(0.3, 12), [PLAYER_GOT_HIT, ROBOT_HIT_PLAYER]),
        ("bump", thud(0.12, 13) * 0.6, [PLAYER_HIT_WALL]),
        ("hudmsg", beep([880, 1320]), [HUD_MESSAGE]),
        ("kill", beep([660, 880, 1320], 0.05), [HUD_KILL]),
        ("select", beep([1046], 0.05, "sine", 0.6), [GOOD_PRIMARY, GOOD_SECONDARY]),
        ("already", beep([784], 0.04, "sine", 0.4), [ALREADY_SELECTED]),
        ("bad", beep([196, 147], 0.08, "square", 0.4), [BAD_SELECTION]),
        ("homing", beep([1760], 0.05, "square", 0.45), [HOMING_WARNING]),
        ("dronesee", chirp(), [S_DRONE_SEE, ROBOT_SEE_DEFAULT]),
        ("pickup", pickup(), [S_PICKUP]),
        ("door", door(), [S_DOOR]),
        ("siren", siren(), [SIREN]),
        ("refuel", refuel(), [REFUEL]),
        ("rescue", beep([523, 784, 659, 1046], 0.07, "square", 0.45), [HOSTAGE_RESCUED]),
    ]
    table = [NONE] * MAX_SOUNDS
    samples = []
    for i, (name, x, slots) in enumerate(effects):
        samples.append((name, x))
        for s in slots:
            table[s] = i
    return samples, table
