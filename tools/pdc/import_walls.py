"""Bring walls in from nburri/d2xx-ai-textures (CC0 1.0, Nicolas Burri)
under our own names, at the engine's 64x64.

    python3 -m tools.pdc.import_walls SRC_PACK_DIR

data/walls/SOURCES.txt lists our name, the source file and its use; this
reads that list and writes data/walls/<name>.png. Run it again after
adding lines. The source pictures are 512x512 RGBA.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WALLS = os.path.join(ROOT, "data", "walls")


def entries():
    with open(os.path.join(WALLS, "SOURCES.txt")) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                name, src, *_ = line.split()
                yield name, src


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    src_dir = argv[0]
    for name, src in entries():
        if src == "ours":
            continue
        im = Image.open(os.path.join(src_dir, src)).convert("RGBA")
        im = im.resize((64, 64), Image.LANCZOS)
        im.save(os.path.join(WALLS, name + ".png"))
        print(name, "<-", src)


if __name__ == "__main__":
    main()
