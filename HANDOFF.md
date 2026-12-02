# AMCAS course project: handoff

Last updated 2026-11-30. State as of the mid-evaluation (13 Nov 2026). Nothing has changed in `v1/` or `mid_eval/` since then.

## 1. Project in one paragraph

ECE2.414 Advanced Memory Circuits and Systems. Problem statement: *Approximate / precision-scalable SRAM for quantized transformer inference.* We use **one 8T SRAM array with two operating modes**:

- **Mode H:** 1.8 V array supply, full speed, near-zero bit errors.
- **Mode L:** reduced array supply, about 0.85 to 1.0 V, with slower timing and some bit errors.

A compiler "criticality" flag picks the mode per tensor or per bit plane. "Dual-mode" means two operating modes of one array, not two cell types; the user corrected this early on.

Deliverables:

1. Bitcell variant.
2. Fault-injection framework.
3. Accuracy-vs-energy curve for a small quantized transformer.

Team: Hrishikesh Milind Gawas (2024122006), Vedant Pahariya (20231XXXXX, the full roll number is still not given). No team name.

## 2. Status

| Item | State |
|---|---|
| Literature collection (58 papers) + 3 reading guides | Done (`references/`) |
| SRAM macro chosen and characterized (v1) | Done |
| SPICE Monte Carlo fault model (v1) | Done: 10 VDD points, 1000 cells each |
| GPU fault injector for FP16 / INT8 / INT4 | Done (v1) |
| DistilBERT + GPT-2 experiments (v1) | Done, all runs finished |
| Mid-eval deck (16 slides, speaker notes) | Done: `mid_eval/AMCAS_MidEval_v1.pptx` |
| Own 8T SRAM cell + 128x64 array (schematic, layout, DRC/LVS, MC, post-layout) | Done: `sram8t/`, see section 12 |
| Version 2 ("final cut"): post-layout 8T fault model, compiler, final deck and report | Done: `v2/`, `final/`, see section 13 |

## 3. Key decisions and why

- **Macro: `sky130_sram_1kbyte_1rw1r_32x256_8`** (OpenRAM, `pdk/sky130_sram_macros/`).
  - Geometry: 128 x 64 array, 2:1 column mux, 32-bit words, byte mask.
  - Why: the user did not want to design an 8T/10T macro. No open PDK ships a read-decoupled 8T or 10T array; we searched sky130, GF180, IHP, FreePDK45, ASAP7 and Toy-SRAM. This was the best available 8T.
  - A 32-bit word holds 4 INT8 or 8 INT4 weights.
- **Its cell (`dp_cell`) is a differential dual-port 8T, NOT read-decoupled.** Both ports connect to Q/QB, so a read disturbs the cell like a 6T read. Every report must say so.
- **Schematic netlist + flattened model cards** (user's choice, for speed). Flattening cut ngspice RAM from 5.6 GB to 0.3 GB.
  - Flattening removes per-device mismatch. We add it back with a per-instance `delvto` (Vth shift). σ = `vth0_slope / sqrt(W*L)` from the PDK mismatch files:
    - nfet_latch 0.21/0.15: **29.8 mV**
    - pfet_latch 0.14/0.15: **38.4 mV**
  - Verified: ngspice accepts `delvto` on these BSIM3 (level 49) cards.
- **No whole-macro transients.** A whole-macro transient never got past the DC operating point. We simulate independent columns instead: 250 per netlist, one test cell each, lumped 100 fF per bitline, 1 kΩ write driver.
- **Mode timing assumption (v1):**
  - Sense time = time for the nominal cell to reach ΔV = 120 mV on BL1/BR1.
  - Write pulse = 3x the nominal write time.
  - So Mode L is automatically "low power AND low speed".
- **SA offset:** σ = 18 mV, estimated from SA device sizes with Pelgrom. It is not simulated.
- **INT4 format = linear layers INT4 (group 128, asymmetric), embeddings INT8.** Pure INT4 GPT-2 has perplexity 1968 because `wte` is tied to the LM head; INT4 `wte` alone gives 1314.
- **GPT-2 `Conv1D` weights are (in, out),** so INT4 groups are taken along the input dimension (transpose before quantizing).
- **Scales, zero points, LayerNorm and biases are kept error-free** (assumed in Mode H) in v1.

## 4. Directory map

```
AMCAS Course Project/
  HANDOFF.md                  this file
  references/                 58 PDFs in 7 topic folders + README.md
    READING_GUIDE_Sze_Deng.md            exact sections of Sze & Deng surveys
    READING_GUIDE_error_model.md         how to build the SRAM bit-error model (3 layers)
    READING_GUIDE_transformer_bit_errors.md   INT4/INT8 transformer fault-injection papers
  _tools/
    download_ieee.py, papers.csv         IEEE download via IIIT proxy (python download_ieee.py)
    build_magic.sh                       script used to build Magic 8.3.698 in WSL
    venv/                                py3.11 venv with ciel + zstandard (PDK install attempt)
  pdk/
    sky130_prebuilt/merged/sky130A/      ngspice-ready sky130 models (libs.tech/ngspice/sky130.lib.spice)
    libraries/sky130_fd_bd_sram/         SRAM cells (.spice/.gds/.mag/.lef)
    sky130_sram_macros/                  VLSIDA OpenRAM macros (main branch; a dev branch was fetched, not extracted)
    postlayout/dp_cell_pex.spice         Magic PEX of dp_cell (capacitance only) + extract_dp_cell.tcl
  v1/
    fault_params.json         fitted per-VDD fault-model parameters (OUTPUT of spice/analyse.py)
    plots.py                  -> figs/*.png and results/summary.md
    spice/
      mc_cell.py              generates + runs one MC netlist (VDD N SEED [tag] [nominal])
      sweep.py / sweep2.py    run all VDD points (16 parallel ngspice jobs)
      analyse.py              waveforms -> fault_params.json (tail fits, energy model)
      rawread.py              ngspice binary .raw reader
      runs/                   157 files, 1.9 GB of .raw/.cir/.log (safe to delete; regenerate with sweep)
      legacy/                 earlier-session scripts (cell_tb.py, macro_smoke.py, snm_dp.py, ...)
    ml/
      sramfault.py            quantizer + uniform injector + SRAM fault sampler (SramMemory)
      run_exp.py              all experiments for one model (distilbert|gpt2)
      run_all.sh              runs both models in WSL (DELETES results/*.jsonl first)
      diag_gpt2.py            per-tensor INT4 diagnostic that found the wte problem
      smoke_*.jsonl, dummy_params.json   smoke-test leftovers
    results/                  distilbert.jsonl (344 rows), gpt2.jsonl (206 rows), *.log, summary.md
    figs/                     fault_model.png, distilbert.png, gpt2.png
  mid_eval/
    AMCAS_MidEval_v1.pptx            FINAL deck (academic style, 16 slides)
    AMCAS_MidEval_v1_blueprint.pptx  alternative: dark "engineering blueprint" style (15 slides)
    AMCAS_MidEval_v1_pine.pptx       first version (pine/vermilion, 15 slides)
    build/
      build_academic.js       builds the FINAL deck (reads v1 results live)
      build_blueprint.js      builds the blueprint version
      build_deck.js           builds the pine version
      fig_cell.py, fig_waves.py   schemdraw cell schematic + SPICE waveform figures -> fig/
      apply_theme.js, node_modules/  pptxgenjs installed locally here
```

**All three `build_*.js` scripts write to the same file, `mid_eval/AMCAS_MidEval_v1.pptx`.** Run only `build_academic.js`, or copy the output away first.

## 5. Environment and tools

| Where | What | Notes |
|---|---|---|
| Windows | ngspice 47 at `C:\ngspice\Spice64\bin\ngspice_con.exe`; Python 3.14 (numpy, scipy, matplotlib, schemdraw, python-pptx); Node 24 | SPICE sweep runs here (20 threads) |
| Windows | PowerPoint (COM) | Used to render slides to PNG for checks. LibreOffice is not installed, and the pptx skill's `validate.py` fails on Windows paths. |
| WSL Ubuntu-22.04 | torch 2.12+cu130 (CUDA OK), transformers 5.20, datasets 5.2; Magic 8.3.698 in `/opt/magic`; ngspice | ML runs here on the RTX 3060 (6 GB). WSL RAM is capped at ~7 GB. |
| WSL `~/AMCAS/A1/` | CACTI (`cacti/cacti`, 22–90 nm only, no Vdd knob), NVSim (`NVSim/nvsim`, has a 120 nm node), gem5 X86 (`gem5/build/X86/gem5.opt`) | From Assignment 1. Not used in v1. |
| Server `IIIT2024122005@10.2.20.27` | 80 threads, 125 GB RAM, **no GPU**, RHEL 7.9 (glibc 2.17, gcc 4.8.5, py3.6). Spectre 20.1 at `/cad/install_cadence_2023/install/SPECTRE201/tools/bin/spectre` with `CDS_LIC_FILE=5280@14.139.1.126` | ngspice NOT installed yet. Shared machine: use `nice` + memory guard (pattern in `~/claude_sim/mmd/go.sh`). |

Connectors tried for templates:

- **Beautiful.ai:** "AI generation is not available in this workspace".
- **PPT Depot:** $20 per template; free packs are email-gated.
- **Presenton:** design #8 ("engineering blueprint") was used as inspiration only.

The final deck copies the style of `C:\Users\Hrishikesh\Desktop\IIITH\4-1\MNFCT\Seminar\DRIE_Bosch_Cryo_Topic20.pptx`, with the vivid palette of the first version.

## 6. How to reproduce v1

```bash
# 1. SPICE Monte Carlo (Windows, ~15 min; writes v1/spice/runs/)
cd "v1/spice" && python sweep.py && python sweep2.py      # sweep2 = 0.85 V and 0.8 V points
python analyse.py                                         # -> v1/fault_params.json

# 2. ML experiments (WSL + GPU, ~75 min total; run_all.sh wipes old results first)
wsl -d Ubuntu-22.04 -- bash "/mnt/c/Users/Hrishikesh/Desktop/IIITH/4-1/AMCAS/AMCAS Course Project/v1/ml/run_all.sh"

# 3. Plots + tables (Windows)
python v1/plots.py                                        # -> v1/figs/*.png, v1/results/summary.md

# 4. Deck (Windows)
cd mid_eval/build && python fig_cell.py && python fig_waves.py && node build_academic.js
```

Notes:
- Run time per model: DistilBERT ~18 min (1000 test samples, 5 maps); GPT-2 ~35 min (20 × 1024 WikiText-2 tokens, 3 maps).
- Perplexity is capped at exp(20) ≈ 4.85e8. In `summary.md` that value means "collapsed".

## 7. v1 results

**Fault model** (TT, 27 °C, 1000 cells per point):

| VDD (V) | Sense time (ns) | Effective BER | Main cause | Read energy / word (pJ) |
|---|---|---|---|---|
| 1.80 | 0.20 | 2.5e-11 | sense | 9.59 |
| 1.40 | 0.37 | 1.4e-10 | sense | 6.28 |
| 1.20 | 0.60 | 1.0e-9 | sense | 4.88 |
| 1.10 | 0.86 | 8.0e-9 | sense | 4.24 |
| 1.00 | 1.39 | 3.5e-7 | write + sense | 3.64 (0.38x) |
| 0.90 | 2.77 | 8.8e-4 | write | 3.09 |
| 0.85 | 4.39 | 4.2e-3 | write | 2.83 |
| 0.80 | 10.3 | 1.1e-1 | write + sense | 2.58 |

Read disturb is about 0 at all VDD: the low-node bump is 6–12 % of VDD. No hold failures were observed.

**DistilBERT** (`bhadresh-savani/distilbert-base-uncased-emotion`, emotion dataset, 6 classes):

- Clean accuracy: FP16 92.2 %, INT8 92.3 %, INT4 92.9 %.
- **Uniform random flips:** FP16 collapses already at 1e-7 (exponent flips). INT8 and INT4 hold up to 1e-3. INT8 falls to 33.8 % at 1e-2.
- **SRAM fault model, all bits in Mode L:**
  - INT8 at 1.0 V: 92.3 % at 0.38x energy.
  - INT8 at 0.9 V: 91.6 % at 0.32x.
  - INT8 at 0.85 V: 53.1 %.
- **MSB in Mode H:** INT8 at 0.85 V holds 92.4 % at 0.38x.
- **INT4, all bits in Mode L:** 92.8 % at 0.9 V at **0.22x** (best). 80.3 % at 0.85 V.

**GPT-2** (WikiText-2 perplexity; clean FP16 31.0, INT8 32.1, INT4 35.3):

- **INT8, all bits in Mode L:** fine at 1.0 V (32.1, 0.38x). Collapses at 0.9 V.
- **INT8, upper 4 bits in Mode H:** 32.4 at 0.9 V (0.66x), 38.5 at 0.85 V.
- **INT8, embeddings in Mode H:** 44.6 at 0.9 V (0.54x).
- **INT4, all bits in Mode L:** 35.3 at 1.0 V (**0.25x**). Collapses at 0.9 V.
- **INT4, upper half in Mode H:** 36.1 at 0.9 V (0.44x).
- **INT8 bit position at BER 1e-3:** bits 0–2 harmless, bit 3 gives 37.4, bit 4 gives 511, bits 5–7 collapse.
- **Uniform flips:** INT8 and INT4 already break at 1e-6. The tied `wte`/LM head makes GPT-2 far more fragile than DistilBERT.

All energies are relative to INT8 weight reads at 1.8 V. The energy model counts weight reads only.

## 8. Known issues and caveats (fix in v2)

1. **Write-test asymmetry.** For write-1 the test measures the slow rising Q node, so `pw1` > 0 and `pw0` = 0. This overstates write-1 failures. Fix: measure the node being pulled down, or simulate a real pulse and check the final state.
2. **0.85 V and 0.8 V write windows.** The required Tw (7.8 and 16 ns) exceeds the 10 ns simulated WL pulse. "Never written" cells are counted as failures, so these two points are pessimistic.
3. **Gaussian tail fits only.** There is no importance sampling, and Agarwal–Nassif warns that write tails are non-Gaussian. BERs below ~1e-4 are extrapolations.
4. **SA offset is assumed** (18 mV), not simulated. Corners: TT only, 27 °C only.
5. **Energy model is rough.** Array: CV² from 100 fF bitlines with a 120 mV swing × 64 columns. Periphery: OpenRAM `.lib` 9.59 pJ scaled by (V/1.8)². The `.lib` numbers are analytical, not SPICE.
6. **Open question: Gao et al. (ISCAS 2024) report INT8 DistilBERT holding to BER 1e-2. We fail there.** The likely cause is that their BER counts errors per weight, not per bit; that is a guess. Check their Sec. III-B/IV-B. Slide 11 carries a `[CHECK]` marker for this.
7. **DistilBERT bit-position test at 1e-3 shows no effect.** Re-run at 1e-2 for useful sensitivity data.
8. **GPU memory is nearly full** (5.97/6.1 GB) during GPT-2 injection. Halve `CH` in `sramfault.py` or reduce the temporaries.
9. **Only weights are faulted.** KV cache and activations are not.
10. **Fault-map nesting relies on fixed seeds.** `SramMemory(seed=1234+m)`, plus per-tensor/chunk generator seeds, give identical draws at every VDD. Keep that if you refactor.

## 9. Version 2 plan (priority order)

1. **Fix the fault model's weak spots:**
   - Symmetric write criterion (issue 1).
   - Longer pulses at low VDD (issue 2).
   - Mean-shift importance sampling or statistical blockade for the tails.
   - Simulate the macro's own `sky130_fd_bd_sram__openram_sense_amp` with mismatch, to replace the 18 mV assumption.
2. **Move SPICE to the server:**
   - Build ngspice from source in `~/opt` (micromamba if gcc 4.8.5 fails).
   - Run with 64 workers. Add SS/FF corners and 85 °C.
3. **Real column slice from the macro `.sp`:** precharge, column mux, SA and write driver, with PEX bitline capacitance (`pdk/postlayout`). Use it for energy too.
4. **Criticality flag:** per-tensor sensitivity sweep, then a greedy assignment, then a Pareto curve. Compare against the bit-plane policies.
5. **More models:** Qwen2.5-0.5B / Qwen3-1.7B, and Llama-3.2-1B, which is gated and needs the user's HF token. Possibly OPT-1.3B with PIQA/ARC-e (WOLF-style). Raise the WSL memory limit in `.wslconfig` first (ask the user).
6. **Energy cross-check** with CACTI (90 nm, scaled) and NVSim (120 nm). gem5 only if access counts need validating.
7. **KV-cache and activation faults; stage-aware model** (write at load, sense per read, accumulated disturb, hold at idle).
8. **Resolve the Gao BER-definition question** and add a per-weight BER mode to `run_exp.py`.

## 10. Mid-eval deck

- **File:** `mid_eval/AMCAS_MidEval_v1.pptx`. 16 slides plus speaker notes (~1,200 words, ~9–10 min). Native, editable charts.
- **Language:** slide text and notes follow ASD-STE100 rules (active voice, ≤20 words per sentence) at the user's request.
- **Style:** copied from the user's DRIE seminar deck: Calibri, 30 pt titles, "(a)" captions, light tables, course footer, references slide. Palette: pine `#12352F` titles, vermilion `#E2582D`, teal `#2F8F83`, mustard `#D9A93A`.
- **Placeholders left:**
  - Vedant's roll number (20231XXXXX).
  - Slide 11 `[CHECK]` note.
  - Slide 14 `[Owner]` / `[Target date]` cells.
- **Corrected in the references slide:** Chen et al. is TVLSI **Nov 2010** and Stutz et al. is TPAMI **Mar 2023**. The file names in `references/` say 2009 and 2022.

## 11. Earlier conversations

- **Full first-session transcript:** literature, PDK, macro choice, Magic build. At `C:\Users\Hrishikesh\.claude\projects\C--Users-Hrishikesh-Desktop-IIITH-4-1-AMCAS-AMCAS-Course-Project\a37c4b2a-3343-48af-97dd-217c28cbc981.jsonl`.
- **Second session:** v1 build and the mid-eval deck. `f2d0eece-91fb-43e2-8f2e-dcb9518d5ffa.jsonl` in the same folder.
- **Memory notes** for Claude are in the `memory/` folder next to those transcripts.

## 12. Custom 8T SRAM (`sram8t/`)

**PDK macro check.** The sky130 OpenRAM macros used in v1 have no ECC (SEC-DED), no spare rows or columns and no trim bits. They have a 128x64 array, one replica column, one dummy column and two dummy rows. OpenRAM can add spare rows/columns, but these builds do not.

**Cell.** A read-decoupled 8T cell: 6T write core plus a 2-transistor read stack (RPD gate = QB, RAX gate = RWL) on a separate RBL. All devices are `nfet_01v8`/`pfet_01v8` with L = 0.15 um.
- Sizing A (in the layout): PU 0.42, PD 0.64, PG 0.42, RPD 0.84, RAX 0.84 um.
- Sizing B (simulated only): PG 0.52, PD 0.84.
- Layout: 3.78 x 3.55 um = 13.42 um^2. It passes Magic `drc(full)` and netgen LVS. It uses logic design rules, so it is about 7x the foundry bitcell area.
- Array: 128 rows x 64 columns, rows mirrored about shared rails, met2 strap column. 241.9 x 454.4 um = 0.111 mm^2. No periphery and no dummy ring.
- Pictures: `sram8t/layout/fig/{cell,array_4x4,array_full}.png`.

**Scripts.**
- `sram8t/sim/cell8t.py`: flattened model cards (tt bin, AGAUSS removed, LOD inlined), so one run takes 0.8 s instead of 3 min.
- `sram8t/sim/design.py`: `sweep`, and `mc N pg pd` (Monte Carlo, delvto with sigma = slope/sqrt(WL)).
- `sram8t/sim/postlayout.py`: 128-cell column from the PEX netlist.
- `sram8t/layout/gen_cell.py`, `gen_array.py`: generate the Magic Tcl. `render.py` draws the PNGs.
- `sram8t/sim/run27.sh`: full server run.
- Results: `sram8t/sim/results27/`.

**Server 27 flow.** `source ~/claude_sim/opt/env.sh` (ngspice-47, Magic, netgen, sky130A subset, all built without sudo by `_tools/build_server27.sh`). Mirror: `~/claude_sim/amcas`. `~/.spiceinit` sets `num_threads=1`, otherwise ngspice OpenMP overloads the shared machine. Use `nice`.

**Monte Carlo (4000 samples per VDD, mean/sigma in mV, 0 fails in all runs).**

| VDD | A hold SNM | A half-sel SNM | A write trip | B hold SNM | B half-sel SNM | B write trip |
|---|---|---|---|---|---|---|
| 1.8 | 711/5.9 | 372/6.7 | 648/15.4 | 701/5.5 | 355/5.9 | 714/13.3 |
| 1.0 | 423/5.7 | 237/7.3 | 203/14.6 | 427/5.0 | 224/6.7 | 240/13.4 |
| 0.9 | 369/6.9 | 221/7.5 | 153/15.5 | 376/5.9 | 208/6.9 | 187/14.1 |
| 0.8 | 312/7.7 | 206/7.5 | 103/14.8 | 320/6.8 | 192/6.9 | 134/13.3 |
| 0.7 | 254/8.5 | 189/7.0 | 48/12.9 | 263/7.8 | 176/6.7 | 77/11.5 |

- Write margin limits Vmin. Sizing A stays above 5 sigma down to about 0.75 V (3.7 sigma at 0.7 V). Sizing B stays above 5 sigma at 0.7 V (6.7 sigma), but the cell is larger and half-select SNM is 13-17 mV lower.
- Read current (both): 252 / 24.9 / 11.2 / 3.48 / 0.64 uA at 1.8 / 1.0 / 0.9 / 0.8 / 0.7 V.

**Post-layout column (128 PEX cells, sizing A).**

| VDD | Read-0 (RBL to VDD/2) | Write | Neighbour Q dip |
|---|---|---|---|
| 1.8 V | 0.58 ns | 65 ps | 1.4 % |
| 1.2 V | 1.44 ns | 85 ps | 2.0 % |
| 1.0 V | 3.24 ns | 125 ps | 2.5 % |
| 0.9 V | 6.52 ns | 185 ps | 2.8 % |
| 0.8 V | 18.9 ns | 425 ps | 2.8 % |

Read-1 RBL droop from 127 leaking neighbours is under 1 mV. RBL wire C is about 0.55 fF per cell.

**Compared with Team 1 (`AMCAS_P2_Team1_Approx_SRAM.pdf`).** Their 8T retention mode lowers only the idle cell supply, which saves leakage. Our v1 lowers the access VDD, which saves read energy. They flag 16-row blocks per bit plane with a greedy KL compiler on bert-mini/SST-2. We use bit-position policies on DistilBERT and GPT-2.

**Open items.** Choose sizing A or B for the final layout. Possible additions: per-16-row-block VDD headers (retention mode), ECC/spare columns, periphery (precharge, sense, drivers).

## 13. Version 2: post-layout fault model, compiler and final deliverables (done 2026-12-02)

**Deliverables:** `final/AMCAS_Final.pptx` (21 slides, notes; built by `final/build/build_final.js`, run `node build_final.js`), `final/report/AMCAS_Final_Report.html` and `.pdf` (print with Edge headless `--print-to-pdf`). Figures: `v2/figs/`. All numbers: `v2/results/summary_v2.md`. Papers: `references/8_v2_correlated_model/` + `references/READING_GUIDE_v2_correlated_model.md`.

**Pipeline**
1. Cell characterisation on server 27 (ngspice, flattened sky130 cards per corner): `sram8t/sim/v2char.py {stack|write|hold|leak}`, driver `run27v2.sh` (tt/ss/ff at 27 °C, tt/ff at 85 °C). Mean-shift IS of the read tail: `v2is.py`. PEX column check: `v2col.py`. Outputs copied to `sram8t/sim/v2/`.
2. Model: `v2/model/build_model.py` -> `v2/fault_model_v2.json`. Levels: chip z_G (ss/ff = -/+3 sigma), sub-array Vth shift 4 mV, column SA offset 18 mV + data-dependent leakage of the other 127 cells, cell read current from an MC+IS quantile table. Write tail and retention also in the model. Read faults are one-way (stored 0 read as 1).
3. GPU injector `v2/ml/sramfault2.py` (corr and iid, nested maps, polarity, SEC-DED). Experiments `v2/ml/run_v2.py MODEL {premise|ber|profile|pareto|d2d|od}`; batch scripts `run_a.sh`, `run_b.sh` (WSL, `python3`). Results in `v2/results/*.jsonl`.
4. Plots + tables: `python v2/plots_v2.py` (Windows Python).

**Main results (tt 27 °C unless noted)**
- Vmin about 0.85 V (BER 3.2e-4), read energy 0.258x of 1.8 V. ss needs about 0.1 V more. Model vs PEX read swing: -0.6 % mean, 7.7 % worst.
- Premise: INT8 weights hold to BER 1e-3; FP16 weights fail at 1e-7, activations at 1e-6..1e-5, LN/bias at 1e-5.
- DistilBERT: uniform 0.85 V keeps clean accuracy at 0.258x. At 0.84 V correlated 84.9 % vs iid 88.3 % (worst map 72.8 vs 81.0): iid is optimistic at the cliff. Compiler B=10 % keeps 92.4 % at 0.84 V.
- GPT-2 collapses at BER 2e-6. Cause (checked with `v2/ml/checks/gpt2_culprit.py`): one-way faults raise weights; the tied wte/lm_head and outlier hidden dim 496 (mean +192) turn one MSB flip into +113 logit for one token everywhere. Fix (`run_v2.py ... od`): keep wte on the 4 largest-mean dims in mode H (0.2 % of bits). Then B=10 % gives ppl 33.2 at 0.339x (INT8) and 36.5 at 0.224x (INT4); greedy alone needs B=30 % (0.485x).
- Chip population: 29/30 chips fine at 0.9 V uniform; B=10 % keeps all 30. Per-chip trim: mean 0.862 V, -3 sigma 0.935 V, saves 16 % energy.
- SEC-DED: BER 3.2e-4 -> 1.7e-5 at 0.85 V, only 2.6x at 0.84 V. Polarity flag: no gain (planes near half zeros; errors become two-way, 63.1 % at 0.84 V).
- Mode R (idle cells at 0.4 V): no state loss, leakage 20.6x lower at 27 °C, 14.6x at 85 °C.

**Caveats:** SA offset is a Pelgrom estimate; periphery energy scaled from the OpenRAM .lib; GPT-2 uses 2-4 maps and ppl is capped at e^20; the od fix is tested on GPT-2 only; the deck/report team line still has the placeholder roll number for Vedant Pahariya.
