#!/usr/bin/env bash
# Create the machine-specific paths that some scripts expect, as links into this repo.
# The scripts themselves are left unchanged (they still hold the original authors' paths).
#
#   ~/AMCAS/pdkroot          -> <repo>/pdk/sky130_prebuilt/merged    (layout: run_magic.sh, lvs_cell.sh, array_flow.sh)
#   ~/AMCAS/sram8t           -> <repo>/sram8t                        (layout: lvs_cell.sh, array_flow.sh)
#   ~/tools/netgen_lvs.sh    <- copy of setup/netgen_lvs.sh          (layout LVS)
#   ~/claude_sim/amcas       -> <repo>                               (SPICE drivers: sram8t/sim/run27.sh, run27v2.sh)
#   ~/claude_sim/opt/env.sh  <- small env file (PATH, NGSPICE)       (sourced by run27v2.sh)
#   /opt/magic/bin/magic     needs sudo: printed as a command, not run
#
# Paths under /mnt/c/Users/... (v1/ml/run_all.sh, v2/ml/run_a.sh, run_b.sh) cannot be linked without root;
# run those with:  bash setup/run_portable.sh <script>
#
# Usage (Linux or WSL):  bash setup/link_paths.sh        Existing paths are never overwritten.
set -eu
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

link() {  # target linkname
  if [ -e "$2" ] || [ -L "$2" ]; then echo "keep   $2 (already exists -> $(readlink -f "$2" 2>/dev/null || echo '?'))"; return; fi
  mkdir -p "$(dirname "$2")"; ln -s "$1" "$2"; echo "link   $2 -> $1"
}

link "$REPO/pdk/sky130_prebuilt/merged" "$HOME/AMCAS/pdkroot"
link "$REPO/sram8t" "$HOME/AMCAS/sram8t"
link "$REPO" "$HOME/claude_sim/amcas"

if [ -e "$HOME/tools/netgen_lvs.sh" ]; then echo "keep   ~/tools/netgen_lvs.sh"; else
  mkdir -p "$HOME/tools"; cp "$REPO/setup/netgen_lvs.sh" "$HOME/tools/netgen_lvs.sh"; chmod +x "$HOME/tools/netgen_lvs.sh"
  echo "copy   ~/tools/netgen_lvs.sh"
fi

ENV="$HOME/claude_sim/opt/env.sh"
if [ -e "$ENV" ]; then echo "keep   $ENV"; else
  mkdir -p "$(dirname "$ENV")"
  cat > "$ENV" <<'EOS'
# Environment for the SPICE drivers (created by setup/link_paths.sh).
# Tools built by _tools/build_server27.sh live in ~/claude_sim/opt; system tools are used otherwise.
export PATH="$HOME/claude_sim/opt/bin:$PATH"
export LD_LIBRARY_PATH="$HOME/claude_sim/opt/lib:${LD_LIBRARY_PATH:-}"
export NGSPICE="${NGSPICE:-$(command -v ngspice)}"
export OMP_NUM_THREADS=1
EOS
  echo "write  $ENV"
fi

# ngspice OpenMP threads overload a shared machine when many jobs run in parallel
if [ ! -e "$HOME/.spiceinit" ]; then echo "set num_threads=1" > "$HOME/.spiceinit"; echo "write  ~/.spiceinit (num_threads=1)"; fi

if [ ! -x /opt/magic/bin/magic ]; then
  if command -v magic >/dev/null; then
    echo "TODO   run_magic.sh calls /opt/magic/bin/magic. Link it once with:"
    echo "         sudo mkdir -p /opt/magic/bin && sudo ln -s $(command -v magic) /opt/magic/bin/magic"
  else
    echo "TODO   Magic 8.3 not found. Build it into /opt/magic with: sudo bash _tools/build_magic.sh"
    echo "       (or without sudo into ~/claude_sim/opt with _tools/build_server27.sh, then link as above)"
  fi
fi
echo "done"
