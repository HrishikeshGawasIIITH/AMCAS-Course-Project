#!/bin/bash
# Run the 8T characterisation on server 27 (no sudo). Usage: bash run27.sh
cd ~/claude_sim/amcas/sram8t/sim
export NGSPICE=$HOME/claude_sim/opt/bin/ngspice
export OMP_NUM_THREADS=1
export MC_WORKERS=48
mkdir -p runs logs
echo "start $(date +%T)"
for v in 1.8 1.2 1.0 0.9 0.8; do
  nice -n 10 python3 postlayout.py $v > logs/pl_$v.log 2>&1 &
done
nice -n 10 python3 design.py sweep > logs/sweep.log 2>&1
nice -n 10 python3 design.py mc 4000 0.42 0.64 > logs/mc_a.log 2>&1
nice -n 10 python3 design.py mc 4000 0.52 0.84 > logs/mc_b.log 2>&1
wait
echo "done $(date +%T)"
