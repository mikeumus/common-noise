#!/bin/bash
# Render every scene in 3 parallel shards; safe to rerun, finished frames are skipped.
cd "$(dirname "$0")"; mkdir -p build
for i in 0 1 2; do ( for s in city coins globe map die test join; do nice -n 10 blender -b --factory-startup -P film.py -- $s --part $i/3 2>&1 | grep --line-buffered -E 'FRAME|Error|File "'; done ) > build/render-$i.log & done
wait; echo ALLDONE >> build/render-0.log
