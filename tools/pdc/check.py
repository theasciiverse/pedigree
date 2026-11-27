"""Check levels drawn as text before flying them:

    python3 -m tools.pdc.check [data/levels/*.txt]

For each level: its size, what it holds, and whether every cube can be
reached from the start and the exit from there (doors count as open).
Exits non-zero if a level has cubes nobody can reach or no way out.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import collections
import glob
import os
import sys

from . import level

NAMES = {"*": "drone", "^": "wasp", "#": "brute", "$": "sentry", "F": "boss", "~": "spark", "&": "reactor",
         "+": "shield", "%": "energy", "!": "missiles", "W": "spray gun", "J": "ion gun", "?": "seekers",
         "P": "miner", "Z": "robot maker", "T": "maker trigger", "E": "energy station", "H": "repair bay", "=": "door", "L": "locked door", "X": "exit",
         "0": "barrels", "1": "generator", "2": "relay", "3": "boulder", "4": "tank"}


def check(path):
    with open(path) as f:
        name, cells = level.parse(f.read())
    starts = [c for c, ch in cells.items() if ch == "@"]
    problems = []
    if len(starts) != 1:
        return name, [f"needs one '@', has {len(starts)}"], ""
    seen, todo = {starts[0]}, collections.deque(starts)
    while todo:
        c = todo.popleft()
        for d in level.SIDE_DIR:
            n = tuple(a + b for a, b in zip(c, d))
            if n in cells and n not in seen:
                seen.add(n)
                todo.append(n)
    lost = sorted(set(cells) - seen)
    if lost:
        problems.append(f"{len(lost)} cubes not reachable, e.g. (x, layer, z) {lost[:4]}")
    if not any(cells[c] == "X" for c in seen):
        problems.append("no reachable exit")
    if any(ch == "&" for ch in cells.values()) and any(ch == "F" for ch in cells.values()):
        problems.append("a boss and a reactor: the engine removes the reactor")
    if not any(ch in "&F" for ch in cells.values()):
        problems.append("no reactor or boss: the locked doors never open")
    count = collections.Counter(NAMES[ch] for ch in cells.values() if ch in NAMES)
    summary = f"{len(cells)} cubes; " + ", ".join(f"{n} {k}" for k, n in sorted(count.items()))
    return name, problems, summary


def main(argv=None):
    paths = (argv if argv else None) or sys.argv[1:] or sorted(
        glob.glob(os.path.join(os.path.dirname(__file__), "..", "..", "data", "levels", "*.txt")))
    bad = 0
    for p in paths:
        name, problems, summary = check(p)
        print(f"{os.path.basename(p)}: {name}: {summary}")
        for q in problems:
            print(f"  problem: {q}")
        bad += bool(problems)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
