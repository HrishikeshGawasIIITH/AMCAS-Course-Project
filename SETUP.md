# Setting up this repository on a new machine

This guide is for people and AI coding agents. Follow the stages in order and stop at the stage you need. Every committed result can be re-plotted at stage 1. The later stages rerun the experiments and the circuit simulations.

The scripts still hold the paths of the original machines (Windows + WSL laptop, and a Linux SPICE server). **Do not edit those paths.** Use the helpers in `setup/` instead:

| Helper | What it does |
|---|---|
| `setup/check_env.py` | Reports which stages can run here. Run it first and after each stage. |
| `setup/requirements-analysis.txt` | Python packages for plots, the fault model, SPICE post-processing and the textbook |
| `setup/requirements-ml.txt` | Python packages for the GPU experiments |
| `setup/fetch_pdk.sh` | Downloads the exact sky130 PDK release and the OpenRAM sources into the ignored `pdk/` folder |
| `setup/link_paths.sh` | Creates the home-folder paths that some scripts expect (`~/AMCAS/...`, `~/claude_sim/...`, `~/tools/netgen_lvs.sh`) as links into this repo |
| `setup/run_portable.sh` | Runs a batch script with the original machine paths replaced by this repo's path, in memory only |
| `setup/netgen_lvs.sh` | Portable netgen LVS wrapper (copied to `~/tools/` by `link_paths.sh`) |

## Stage 0: what you need

| Stage | OS | Hardware | Software |
|---|---|---|---|
| 1. Plots, tables, fault model, textbook | Any | Any | Python ≥ 3.10 |
| 2. ML experiments | Linux or WSL | NVIDIA GPU, ≥ 6 GB, CUDA driver | Python 3.10+, PyTorch with CUDA, internet for Hugging Face downloads |
| 3. 8T cell SPICE (sign-off, characterisation) | Linux or WSL (Windows works for single runs) | Many cores help: the original run used 48 workers on an 80-thread server | ngspice 47, the PDK |
| 4. Layout (DRC, extraction, LVS) | Linux or WSL | Any | Magic 8.3.698, netgen ≥ 1.5, the PDK |
| 5. v1 (OpenRAM dp_cell) SPICE | Windows | Any | ngspice 47 at `C:\ngspice\Spice64\bin\ngspice_con.exe` |
| 6. Decks | Any | Any | Node.js ≥ 18 |

## Stage 1: plots, tables, fault model, textbook

```bash
python -m pip install -r setup/requirements-analysis.txt
python setup/check_env.py
python v2/model/build_model.py            # rebuilds v2/fault_model_v2.json from sram8t/sim/v2/*.npz, prints the BER table
python v2/plots_v2.py                     # v2/figs/*.png and v2/results/summary_v2.md from v2/results/*.jsonl
python v1/plots.py                        # v1/figs/*.png and v1/results/summary.md
python final/textbook/build_textbook.py   # final/textbook/AMCAS_Textbook.html
```

**Check:** `build_model.py` prints a BER of 3.1e-4 at 0.85 V for tt 27 °C. `git status` shows no changed numbers in `v2/results/summary_v2.md`. Figure PNGs may differ in bytes because of font and library versions.

## Stage 2: ML experiments (GPU)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install torch==2.12.0 --index-url https://download.pytorch.org/whl/cu130   # pick the index for your CUDA driver
pip install -r setup/requirements-ml.txt
python3 setup/check_env.py                                                      # "ML experiments" must be ok
```

Quick test (one experiment, writes to a scratch file, a few minutes):

```bash
cd v2/ml
python3 run_v2.py distilbert ber 1 /tmp/test_ber.jsonl 0.85
```

**Check:** the log line for INT8 at 0.85 V shows `value` near 0.92 and `ber` near 3e-4.

Full runs. `run_a.sh` and `run_b.sh` `cd` to the original Windows path, so start them through the helper:

```bash
bash setup/run_portable.sh v2/ml/run_a.sh     # premise test + sensitivity profiles (overwrites v2/ml/profile_*.json)
bash setup/run_portable.sh v2/ml/run_b.sh     # BER sweep, Pareto, chip population (several hours)
cd v2/ml && python3 run_v2.py gpt2 od 2 ../results/gpt2_od.jsonl 0.86,0.85,0.84,0.83
```

Notes:

- `run_v2.py` **appends** to its output `.jsonl`. Move the old result file away before a full rerun, or the plots will average old and new rows.
- The scripts use `device="cuda"` and do not fall back to CPU.
- GPT-2 injection nearly fills a 6 GB GPU.
- The original runs used fixed seeds, so the same versions give the same fault maps. Other PyTorch or CUDA versions can change the random streams. The statistics stay the same, but single numbers can move slightly.

## Stage 3: 8T cell SPICE

```bash
sudo apt install ngspice                  # Ubuntu 22.04 ships ngspice 36; the project used 47 (see below)
bash setup/fetch_pdk.sh --minimal         # sky130A models only (~20 MB download); drop --minimal for the v1 sources too
bash setup/link_paths.sh                  # ~/claude_sim/amcas, ~/claude_sim/opt/env.sh, ~/.spiceinit
python3 -m pip install -r setup/requirements-analysis.txt
export NGSPICE=$(command -v ngspice)
cd sram8t/sim && python3 design.py sweep  # quick test: nominal sizing sweep
```

**ngspice 47.** To build ngspice 47, Magic 8.3.698 and netgen without root, use `_tools/build_server27.sh`. It installs into `~/claude_sim/opt`, which `env.sh` already puts on `PATH`. The script was written for an old RHEL 7 server: the `numpy<1.20` stage is only needed for Python 3.6.

Full runs (long; use `nice` on shared machines):

```bash
bash setup/run_portable.sh sram8t/sim/run27.sh                      # sizing sweep, MC 4000 x 2 sizings, PEX column
STEPS="stack hold leak" bash setup/run_portable.sh sram8t/sim/run27v2.sh
cd sram8t/sim && CORNER=tt TEMP_C=27 python3 v2is.py 8000 <SHIFT>     # importance sampling, once per corner
cd sram8t/sim && CORNER=tt TEMP_C=27 python3 v2col.py <VDD> <NCOL>    # PEX column validation (0.8, 0.9, 1.0, 1.8 V)
```

- The worker count is `MC_WORKERS` (default 48). Lower it on small machines.
- Outputs go to `sram8t/sim/v2/`. Raw waveforms go to `RUNS_DIR` (`/tmp/claude_v2runs` in `run27v2.sh`) and are deleted after reading.
- The shift and column count used for `v2is.py` and `v2col.py` were not recorded. `v2is.py` mixes shifts of SHIFT/2 and SHIFT. Pick SHIFT so that the hits printed at 0.85 V cover I/I<sub>nom</sub> < 0.5.

## Stage 4: layout

```bash
sudo apt install magic netgen-lvs         # or build Magic 8.3.698 with _tools/build_magic.sh (installs to /opt/magic)
bash setup/fetch_pdk.sh --minimal
bash setup/link_paths.sh                  # ~/AMCAS/pdkroot, ~/AMCAS/sram8t, ~/tools/netgen_lvs.sh
sudo mkdir -p /opt/magic/bin && sudo ln -s "$(command -v magic)" /opt/magic/bin/magic   # run_magic.sh calls this path
cd sram8t/layout
python3 gen_cell.py && bash lvs_cell.sh                 # cell: DRC count, extraction, LVS
python3 gen_array.py 128 64 && bash array_flow.sh sram8t_array_128x64
```

**Check:** `check.log` reports a DRC count of 0. `lvs_cell.out` ends with "Circuits match uniquely". Compare with the committed logs in `sram8t/layout/`.

## Stage 5: v1 SPICE (Windows)

Install ngspice 47 for Windows to `C:\ngspice\` (`v1/spice/mc_cell.py` hardcodes `C:\ngspice\Spice64\bin\ngspice_con.exe`). Then run `bash setup/fetch_pdk.sh` (full, including `pdk/sky130_sram_macros`) from Git Bash, and:

```bash
cd v1/spice && python sweep.py && python sweep2.py && python analyse.py   # -> v1/fault_params.json
```

v1 ML: `bash setup/run_portable.sh v1/ml/run_all.sh` on the GPU machine. **This deletes `v1/results/*.jsonl` first.**

## Stage 6: decks

```bash
cd mid_eval/build && npm install          # pptxgenjs 4, jszip (package.json is committed)
node build_academic.js                    # mid-evaluation deck
cd ../../final/build && node build_final.js   # final deck; loads pptxgenjs from mid_eval/build/node_modules
```

The report PDF is printed from `final/report/AMCAS_Final_Report.html` with a headless browser, for example:

```bash
msedge --headless=new --no-pdf-header-footer --print-to-pdf=AMCAS_Final_Report.pdf AMCAS_Final_Report.html
```

## Exact versions used

| Item | Version |
|---|---|
| sky130 PDK | ciel release `sky130-5740c4a81c42f9fe4af5ef2ee258a99151053d28` (archives `common`, `sky130_fd_pr`) |
| sky130_fd_bd_sram | `be33adb` (2021-10-20) |
| VLSIDA/sky130_sram_macros | `965df15` (2024-07-12) |
| ngspice | 47 (Windows and server), 36 in WSL (not used for results) |
| Magic | 8.3.698 |
| netgen | netgen-lvs 1.5.133 (Debian package) |
| Python (analysis) | 3.14.6, numpy 2.5.4, scipy 1.18.1, matplotlib 3.11.2, markdown 3.11.3 |
| Python (ML, WSL Ubuntu 22.04) | 3.10.12, torch 2.12.0+cu130, transformers 5.20.2, datasets 5.2.0 |
| Python (SPICE server) | 3.6, numpy < 1.20 (RHEL 7.9) |
| GPU | RTX 3060 Laptop, 6 GB, driver 592.00 |
| Node.js | 24.17, pptxgenjs 4.0.1 |

## Where things are

The `README.md` table maps the folders. `HANDOFF.md` holds the design decisions and the project history. `final/textbook/AMCAS_Textbook.html` explains every script in detail (Chapter 14 covers reproduction).
