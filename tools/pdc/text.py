"""Game text: data/text/strings.txt to descent.tex, the file the engine's
load_text reads (similar/main/text.cpp).

strings.txt holds one entry per line, INDEX<TAB>MACRO<TAB>text, in index
order; MACRO is the TXT_ name in common/main/text.h (D2 block) or "-".
The text keeps the engine's own escapes (\\n, \\t, \\\\) as written, since
load_text decodes them itself. descent.tex is the texts alone, one a line.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import sys

N_TEXT_STRINGS = 649
ESCAPES = "nt\\"


def read_strings(src_path):
    texts = []
    with open(src_path, "rb") as f:
        raw = f.read()
    try:
        data = raw.decode("ascii")
    except UnicodeDecodeError as e:
        line = raw[:e.start].count(b"\n") + 1
        raise ValueError(f"{src_path}:{line}: non-ASCII byte") from None
    for lineno, line in enumerate(data.split("\n"), 1):
        line = line.rstrip("\r")
        if not line:
            continue
        parts = line.split("\t", 2)
        if len(parts) != 3:
            raise ValueError(f"{src_path}:{lineno}: want INDEX<TAB>MACRO<TAB>text")
        index, _macro, text = parts
        if not index.isdigit() or int(index) != len(texts):
            raise ValueError(f"{src_path}:{lineno}: index {index!r}, expected {len(texts)}")
        i = 0
        while (i := text.find("\\", i)) >= 0:
            if i + 1 >= len(text) or text[i + 1] not in ESCAPES:
                raise ValueError(f"{src_path}:{lineno}: bad escape in {text!r}")
            i += 2
        texts.append(text)
    if len(texts) != N_TEXT_STRINGS:
        raise ValueError(f"{src_path}: {len(texts)} strings, need {N_TEXT_STRINGS}")
    return texts


def build_tex(src_path):
    """Return descent.tex bytes built from strings.txt."""
    texts = read_strings(src_path)
    return ("\n".join(texts) + "\n").encode("ascii")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 -m tools.pdc.text strings.txt descent.tex")
    blob = build_tex(sys.argv[1])
    with open(sys.argv[2], "wb") as f:
        f.write(blob)
