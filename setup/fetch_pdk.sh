#!/usr/bin/env bash
# Recreate the ignored pdk/ folder exactly as the project used it.
#
#   pdk/sky130_prebuilt/merged/sky130A   ciel sky130 release 5740c4a8 (common + sky130_fd_pr), ~106 MB unpacked
#   pdk/libraries/sky130_fd_bd_sram      google/skywater-pdk-libs-sky130_fd_bd_sram @ be33adb (2021-10-20), v1 only
#   pdk/sky130_sram_macros               VLSIDA/sky130_sram_macros @ 965df15 (2024-07-12), v1 only, ~325 MB
#
# Usage (from anywhere, Linux / WSL / Git Bash):  bash setup/fetch_pdk.sh [--minimal]
#   --minimal   only the sky130A models (all that v2, the 8T cell and the layout flow need)
# Needs: curl, tar, zstd, git.  Safe to re-run: finished parts are skipped.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PDK="$REPO/pdk"
CIEL_HASH=5740c4a81c42f9fe4af5ef2ee258a99151053d28
CIEL_URL="https://github.com/fossi-foundation/ciel-releases/releases/download/sky130-$CIEL_HASH"
MERGED="$PDK/sky130_prebuilt/merged"
MINIMAL=0; [ "${1:-}" = "--minimal" ] && MINIMAL=1

need() { command -v "$1" >/dev/null || { echo "ERROR: '$1' not found. Install it first (e.g. sudo apt install $1)."; exit 1; }; }

# ---------------------------------------------------------------- sky130A models (ciel release)
if [ -f "$MERGED/sky130A/libs.tech/ngspice/sky130.lib.spice" ] && [ -f "$MERGED/sky130A/libs.ref/sky130_fd_pr/spice/sky130_fd_pr__nfet_01v8__tt.pm3.spice" ]; then
  echo "sky130A already present: $MERGED/sky130A"
else
  need curl; need tar; need zstd
  TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
  for part in common sky130_fd_pr; do
    echo "downloading $part.tar.zst"
    curl -fL --retry 3 -o "$TMP/$part.tar.zst" "$CIEL_URL/$part.tar.zst"
    mkdir -p "$TMP/x_$part"
    zstd -dc "$TMP/$part.tar.zst" | tar -x -C "$TMP/x_$part"
  done
  mkdir -p "$MERGED/sky130A"
  # Each archive holds a sky130A/ tree (possibly under a prefix). Merge both into merged/sky130A.
  for part in common sky130_fd_pr; do
    SRC="$(find "$TMP/x_$part" -maxdepth 3 -type d -name sky130A | head -1)"
    if [ -z "$SRC" ]; then   # archive without a sky130A/ folder: its top level is the PDK root
      SRC="$TMP/x_$part"
    fi
    cp -a "$SRC/." "$MERGED/sky130A/"
  done
  echo "sky130A installed in $MERGED/sky130A"
fi

# ---------------------------------------------------------------- v1-only sources
clone_at() {  # url dir commit
  if [ -d "$2/.git" ]; then echo "$(basename "$2") already present"; return; fi
  need git
  git clone -q "$1" "$2" && git -C "$2" checkout -q "$3" && echo "$(basename "$2") @ $3"
}
if [ $MINIMAL = 0 ]; then
  mkdir -p "$PDK/libraries"
  clone_at https://github.com/google/skywater-pdk-libs-sky130_fd_bd_sram.git "$PDK/libraries/sky130_fd_bd_sram" be33adb
  clone_at https://github.com/VLSIDA/sky130_sram_macros.git "$PDK/sky130_sram_macros" 965df15
fi

# ---------------------------------------------------------------- check the files the scripts read
miss=0
for f in libs.tech/ngspice/sky130.lib.spice libs.tech/magic/sky130A.magicrc libs.tech/netgen/sky130A_setup.tcl; do
  [ -f "$MERGED/sky130A/$f" ] || { echo "MISSING sky130A/$f"; miss=1; }
done
for t in n p; do for c in tt ss ff fs sf mismatch.corner; do
  f="libs.ref/sky130_fd_pr/spice/sky130_fd_pr__${t}fet_01v8__$c"; [ "$c" = mismatch.corner ] && f="$f.spice" || f="$f.pm3.spice"
  [ -f "$MERGED/sky130A/$f" ] || { echo "MISSING sky130A/$f"; miss=1; }
done; done
[ $miss = 0 ] && echo "PDK OK" || { echo "PDK incomplete"; exit 1; }
