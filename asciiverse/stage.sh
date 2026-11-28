#!/bin/sh
# Lays out the av archive in stage/: the start script at the top, the
# binary in lib/, the game data in data/, and the licences and credits.
set -eu
cd "$(dirname "$0")/.."
rm -rf stage && mkdir -p stage/lib stage/data stage/licenses
cp asciiverse/pedigree stage/pedigree
cp build/release/pedigree stage/lib/pedigree
cp build/data/pedigree.hog stage/data/
cp README.md stage/
cp COPYING.txt GPL-3.txt stage/licenses/
cp data/models/kenney-space-kit/License.txt stage/licenses/kenney-space-kit.txt
cp data/walls/SOURCES.txt stage/licenses/walls.txt
cp data/music/SOURCES.txt stage/licenses/music.txt
