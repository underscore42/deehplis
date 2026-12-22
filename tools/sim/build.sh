#!/bin/sh
# PC harness: tools/sim/build.sh [scenario.c]  -> $SIMDIR/sim (default /tmp/dp-sim)
set -e
H=$(cd "$(dirname "$0")" && pwd); SRC="$H/../../src"; W="${SIMDIR:-/tmp/dp-sim}"
mkdir -p "$W/out" "$W/shim"; cp "$H"/shim/*.h "$W/shim/"; cp "$H"/*.c "$W/"; cp "$H"/*.inc "$W/" 2>/dev/null || true
sed -E 's/\(((volatile )?(u8|u16|u32)) ?\*\)(0x[0-9A-Fa-f]+)/(\1 *)(R+\4)/g' "$SRC/main.c" > "$W/main.c"
cat "$H/dbg.inc" >> "$W/main.c"
for f in "$SRC"/*.c "$SRC"/*.h; do case "$f" in */main.c) ;; *) cp "$f" "$W/";; esac; done
cd "$W" && gcc -O1 -g -Wall -Wno-main -Wno-unused-function -Wno-unused-variable -Wno-char-subscripts -Wno-misleading-indentation -Ishim -I. -o sim sim.c main.c $(ls "$SRC"/*.c | xargs -n1 basename | grep -v '^main.c$') "${1:-scen.c}" 2>&1 | grep -v "^$" | head -40
echo "built $W/sim"
