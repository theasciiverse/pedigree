# Pedigree

A six-degrees-of-freedom mine shooter drawn in the terminal: the engine of
a 1995 classic (DXX-Rebirth's Descent 2 engine) filled only with content of
our own, the way Freedoom and Aftershock are. No original game data is
needed, shipped or searched for. Notes only so far (name settled with David
2026-11-27).

The name plays on the other meaning of "descent": ancestry, a line of
descent. The store page may wink at that; it never names the original.

## Identity rules

- The title is **Pedigree**. Never "Descent", Parallax's or Interplay's
  names, logos, robot, place or weapon names, or story texts anywhere: title,
  menus, HUD, messages, briefings, store text, commits.
- Our own world, story, robots and names.

## What was checked (2026-11-27)

- **No free data set exists.** Freescent (2007) is placeholders with no
  licence of its own and non-free sounds; the Open Descent Foundation's
  SourceForge project (GPL-2, last code 2008) holds Descent 3 tools only;
  Flight Back never shipped content. Texture packs from dxx-redux and the
  D2X-XL community are reworked original art, not usable.
- **Engine:** github.com/dxx-rebirth/dxx-rebirth (active). Parallax's code
  is for non-commercial use only; Rebirth's own code is GPLv3 with an
  exception for that conflict. The software renderer is still in
  (`opengl=0`, SDL1 only). Parallax's data compiler survives: `bmread.cpp`
  reads `bitmaps.tbl` plus source art and the PIG can be rebuilt, so our art
  goes through the original pipeline. The built-in editor is experimental.
- **Walls to start from:** nburri/d2xx-ai-textures, CC0 1.0. 50 designs,
  163 files with animation frames (rock, lava, metal, grates, lights, panels,
  fan, doors), made from text prompts only with no image input; they read
  well at 64x64. Files are named after the textures they stood in for
  (`rock072`): give them our own names. Credit Nicolas Burri in the README.

## Repo and build (2026-11-27)

This folder is a git repo on DXX-Rebirth (remote `upstream`, full history;
`main` starts at upstream 3155f19a3). Ours so far:

- `term/`: the terminal layer. `term/av_*.c` and their headers are the
  shared Asciiverse frontend copied from Aftershock (all ours, clean room,
  GPL-2.0-or-later): pictures (half, sextant, Braille, chafa, caca),
  terminal setup, render thread, key decoding, pointer, look. `term/gr.cpp`
  is Rebirth's SDL software video file reworked: the 8-bit canvas goes
  through the palette to RGB and into `av_render_submit`. Terminal keys are
  pushed into SDL's queue as key events, so the engine's own key handling is
  untouched. SDL2 runs on its dummy video driver (no window) for sound,
  timing and events. `term/av_overlay.c` is empty for now (text HUD and
  menus come next).
- Engine hooks, each marked `Pedigree:` and behind `DXX_USE_TERM`: `main`
  strips our options (`--video=`, `--symbols=`), `event_poll` pumps the
  terminal first, and the console never prints to stdout (stdout is the
  picture). `SConstruct` has a `term` option.
- Tools not on the system: SCons in a venv at
  `~/.local/share/pedigree-tools`, PhysicsFS 3.2.0 built static into
  `build/deps` (sha256 1991500e...d560).

Build and run (always under the 4G scope, as in Aftershock):

    export PKG_CONFIG_PATH=$PWD/build/deps/lib/pkgconfig
    systemd-run --user --scope -q -p MemoryMax=4G ~/.local/share/pedigree-tools/bin/scons -j8 \
        d1x=0 d2x=1 sdl2=1 opengl=0 term=1 sdlmixer=1 sdlimage=0 builddir=build/term
    ./build/term/d2x-rebirth/d2x-rebirth -nosound -nomusic --video=sextant

It needs a real tty (test through `script` with `stty cols/rows`, as in
Aftershock). Tests always pass `-nosound -nomusic` and a scratch `HOME`.
With no data it stops with "Could not find a valid hog file" in
`~/.d2x-rebirth/gamelog.txt`.

## Data pipeline

Parallax's compiler is still in the engine: with `editor=1`, the D2 build
reads `BITMAPS.TBL` plus source art (IFF .bbm), models (.pof) and sounds
when no `groupa.pig` exists (`properties_init` in similar/main/piggy.cpp,
similar/main/bmread.cpp), and can write the PIG and HAM out. Our content goes
in as sources and through that path. The game also needs, in a HOG:
palettes (`.256`), fonts (`font1-1.fnt`, `font2-*.fnt`, `font3-1.fnt` and
their `h` versions), menu and briefing pictures (`.pcx`), text (`.txb`,
`.tex`), and levels (`.rl2`) with a mission file.

## Plan

1. Our own terminal frontend, written clean (not borrowed; see the OmaQuake
   trouble in `../aftershock/CLAUDE.md`): half blocks and sextants, text HUD
   and menus over the picture, keys, mouse, pad, sound, session logging.
2. Our own palette, chosen for half blocks and sextants.
3. Walls from the CC0 pack, then our own to fill the gaps.
4. Robots and the player ship (models, animation, AI and weapon tables,
   bosses), power-ups, weapon effects, explosions.
5. Sounds and music of our own.
6. A test level first, to answer the open question early: does 6DOF flight
   down dark tunnels read at terminal resolution? Then the campaign,
   briefings and story.
