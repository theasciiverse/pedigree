"""Put saved frames side by side on one picture, to look at a test run.

    python3 tools/test/sheet.py FRAMES_DIR OUT.png FIRST LAST [STEP]

SPDX-License-Identifier: GPL-3.0-or-later
"""
import os
import sys

from PIL import Image


def main():
    d, out, first, last = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    step = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    names = [os.path.join(d, f"{i:04d}.ppm") for i in range(first, last + 1, step)]
    ims = [Image.open(n) for n in names if os.path.exists(n)]
    if not ims:
        print("no frames")
        return 1
    w, h, cols = 400, 240, 3
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows))
    for k, im in enumerate(ims):
        sheet.paste(im.resize((w, h)), ((k % cols) * w, (k // cols) * h))
    sheet.save(out)
    print(len(ims), "frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
