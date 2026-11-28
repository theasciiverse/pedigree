#!/bin/sh
# Records the catalog preview, asciiverse/pedigree.cast: 100x30, sound off.
# The ship is flown by tools/test/pilot.py (the autopilot, on a virtual
# pad) for $LEN seconds (default 50); the pilot's name is typed through
# tmux. A throwaway HOME keeps real pilots untouched; the
# game runs under a 2 GB memory cap. Then re-encode (pyte and Pillow are in
# the pedigree-tools venv), trim to flight and re-encode lighter:
#
#   sh asciiverse/record-preview.sh
#   P=~/.local/share/pedigree-tools/bin/python3
#   $P ../aftershock/asciiverse/recast.py build/raw.cast build/recast.cast 12 8
#   $P ../../hub/tools/casttrim.py build/recast.cast build/trim.cast 13.5 73.5
#   $P ../aftershock/asciiverse/recast.py build/trim.cast asciiverse/pedigree.cast 8 24
# (the site is on Cloudflare Pages, which takes files up to 25 MiB; 10 fps
# at tolerance 16 made 34 MiB, 8 fps at 24 makes 23 MiB)
#
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")/.."
out=build/raw.cast
tmp=$PWD/build/rec-home
bin=$PWD/build/rec-bin
rm -rf "$tmp" "$bin"; mkdir -p "$tmp" "$bin"
ln -s "$PWD/build/term/d2x-rebirth/d2x-rebirth" "$bin/pedigree"
trap 'tmux -L pedrec kill-server 2>/dev/null || true; rm -rf "$tmp" "$bin"' EXIT
rm -f "$out"
# The pad goes in before the game starts (under env -i a pad plugged in
# later is not found).
python3 tools/test/pilot.py "$tmp/dbg.txt" --start=6 --time="${LEN:-50}" --log=build/rec-pilot.log &
pad=$!
sleep 0.5
tmux -L pedrec new-session -d -s rec -x 100 -y 30 \
  "systemd-run --user --scope -q -p MemoryMax=2G \
   env -i PATH=$bin:/usr/bin:/bin HOME=$tmp USER=player LOGNAME=player \
     TERM=xterm-256color COLORTERM=truecolor LANG=C.UTF-8 \
     PEDIGREE_DEBUG=$tmp/dbg.txt PEDIGREE_DEBUG_HZ=20 \
   asciinema rec --window-size 100x30 --idle-time-limit 2 \
     --capture-env TERM,COLORTERM,LANG --title 'Pedigree' \
     --command 'pedigree -nosound -nomusic -hogdir build/data' $out"
sleep 4
tmux -L pedrec send-keys -t rec -l player; sleep 0.5
tmux -L pedrec send-keys -t rec Enter
wait $pad
tmux -L pedrec send-keys -t rec F10; sleep 3
ls -la "$out"
