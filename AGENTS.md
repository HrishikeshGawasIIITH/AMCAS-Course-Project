# Guide for AI coding agents

This repository is a finished course project: approximate 8T SRAM for quantized transformer inference (sky130 circuits + PyTorch fault injection). Start with these files:

1. `SETUP.md` covers installing and running everything, in stages. Do the stages in order.
2. `python setup/check_env.py` shows what can run on this machine. Run it first.
3. `README.md` holds the overview and the folder map.
4. `HANDOFF.md` holds the design decisions and history.
5. `final/textbook/AMCAS_Textbook.html` explains every script and result.

## Rules for this repo

- **Do not edit the hardcoded paths in the scripts** (`/mnt/c/Users/Hrishikesh/...`, `~/claude_sim/...`, `~/AMCAS/...`, `/opt/magic/...`, `C:\ngspice\...`). The owner wants them kept. Use `setup/link_paths.sh` and `setup/run_portable.sh` instead.
- `pdk/` is not in git. Create it with `bash setup/fetch_pdk.sh` (`--minimal` is enough for everything except v1).
- Committed results (`v2/results/*.jsonl`, `v2/fault_model_v2.json`, `v2/ml/profile_*.json`, `sram8t/sim/v2/*.npz`) are the source of every number in the deck, report and textbook. Do not overwrite them during a setup check. Write test runs to a scratch path such as `/tmp/test.jsonl`.
- `v2/ml/run_v2.py` appends to its output file. `v1/ml/run_all.sh` deletes `v1/results/*.jsonl` first.
- ML scripts need a CUDA GPU (`device="cuda"`). SPICE scripts need `NGSPICE` set or `ngspice` on `PATH`, except `v1/spice/mc_cell.py`, which needs the Windows path.
- On shared machines, run SPICE under `nice` and keep `~/.spiceinit` at `set num_threads=1`.
- Use Python 3 (`python3` on Linux/WSL). On WSL, `python` may not exist.

## Quick smoke tests

```bash
python v2/model/build_model.py                                     # prints BER 3.1e-4 at 0.85 V (tt 27)
python v2/plots_v2.py                                              # regenerates figures + summary
cd v2/ml && python3 run_v2.py distilbert ber 1 /tmp/t.jsonl 0.85   # GPU: accuracy ~0.92, ber ~3e-4
cd sram8t/sim && python3 design.py sweep                           # needs PDK + ngspice
```
