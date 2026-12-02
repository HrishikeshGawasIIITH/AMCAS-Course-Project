# The project folder, tools and timeline

## Timeline

| Phase | Dates (2026) | Output |
|---|---|---|
| Literature and PDK survey | Oct | 58 papers in `references/` (65 by the end), four reading guides, the sky130 PDK and OpenRAM macros in `pdk/` |
| Version 1 | Oct – 13 Nov | SPICE Monte Carlo of the OpenRAM `dp_cell`, first GPU injector, DistilBERT and GPT-2 runs, mid-evaluation deck |
| Own 8T cell | Nov | Read-decoupled 8T cell and 128 × 64 array: schematic, layout, DRC, LVS, Monte Carlo, post-layout column |
| Version 2 | Nov – 2 Dec | Characterisation on server 27, post-layout correlated fault model, new injector, compiler, final deck and report |

## Directory map

Every path in this book is relative to the project folder `AMCAS Course Project/`.

```
AMCAS Course Project/
  HANDOFF.md                     project notes (status, decisions, how to reproduce)
  references/                    65 PDFs in 8 topic folders + reading guides
  pdk/
    sky130_prebuilt/merged/sky130A/  ngspice-ready sky130 models
    libraries/sky130_fd_bd_sram/     foundry SRAM cells
    sky130_sram_macros/              OpenRAM macros (used in v1)
    postlayout/                      PEX of the OpenRAM dp_cell (v1)
  v1/                            version 1 (mid-evaluation)
    spice/  mc_cell.py sweep.py analyse.py rawread.py
    ml/     sramfault.py run_exp.py run_all.sh diag_gpt2.py
    fault_params.json  plots.py  figs/  results/
  sram8t/                        our own 8T cell and array
    layout/ gen_cell.py gen_array.py render.py fig/
    sim/    cell8t.py design.py postlayout.py         (sign-off)
            v2char.py v2is.py v2col.py run27v2.sh     (v2 characterisation)
            v2/                                        characterisation outputs (.npz, .json)
  v2/                            version 2 (final)
    model/  build_model.py       -> v2/fault_model_v2.json
    ml/     sramfault2.py run_v2.py run_a.sh run_b.sh checks/
    results/  *.jsonl *.log summary_v2.md
    figs/     v2_*.png
    plots_v2.py
  mid_eval/                      mid-evaluation deck and its build scripts
  final/
    AMCAS_Final.pptx             final deck (21 slides)
    build/build_final.js         deck builder (pptxgenjs)
    report/AMCAS_Final_Report.html, .pdf
    textbook/                    this book and its builder
  _tools/                        helper scripts (paper download, server tool build)
```

## Where each tool runs

| Machine | Tools | Used for |
|---|---|---|
| Windows laptop | ngspice 47, Python 3.14 (numpy, scipy, matplotlib), Node 24, PowerPoint | v1 SPICE, all plots, deck and report builds |
| WSL Ubuntu 22.04 on the same laptop | PyTorch with CUDA on an RTX 3060 (6 GB), Hugging Face `transformers` and `datasets`, Magic, netgen | All machine-learning runs, layout, DRC and LVS |
| IIIT server 27 (shared) | 80 threads, 125 GB RAM, no GPU. ngspice 47, Magic and netgen built from source in the home folder | All v2 SPICE characterisation (thousands of Monte Carlo runs) |

Two habits matter on the shared server. Every job runs under `nice`, so it does not starve other users. And `~/.spiceinit` sets `num_threads=1`, because ngspice's OpenMP threads otherwise overload the machine when 48 jobs run at once.

## The literature

The `references/` folder holds 65 papers in eight topic folders: surveys, SRAM bitcells and stability, DNN resilience and fault injection, quantization of transformers, SRAM failure models, DNN bit-error models, transformer bit errors, and (for v2) correlated fault models. Chapter 17 lists the papers that the text cites.

# Version 1: a first fault model on the OpenRAM macro

Version 1 was the mid-evaluation milestone. It built the whole pipeline end to end, quickly, with simple physics. Its weaknesses motivated version 2. This chapter explains what v1 did and what was wrong with it.

## The macro and its cell

No open PDK ships a read-decoupled 8T or 10T SRAM array. We searched sky130, GF180, IHP, FreePDK45, ASAP7 and Toy-SRAM. The best available array was the OpenRAM macro `sky130_sram_1kbyte_1rw1r_32x256_8`:

- 128 × 64 cell array, 2:1 column mux, 32-bit words, byte mask.
- A 32-bit word holds 4 INT8 or 8 INT4 weights.
- Its cell `dp_cell` is a **differential dual-port 8T** cell. Both ports connect to Q and QB. So a read through either port disturbs the cell like a 6T read. It is **not** read-decoupled.

@fig mid_eval/build/fig/dp_cell.png {520px} | The OpenRAM `dp_cell`: a 6T core with a second pair of access transistors. Both ports touch Q and QB, so both can disturb the cell.

## The v1 SPICE flow

The full macro netlist never got past the DC operating point in ngspice. So v1 simulates **independent columns** instead. Each netlist holds 250 columns. Each column has one test cell, a lumped 100 fF bitline per side, and a 1 kΩ write driver.

The PDK model cards use binning and inline mismatch expressions. Loading them for every device took 5.6 GB of RAM. v1 **flattens** them: it copies the matching bin for each device size into a plain `.model` card. That cut the RAM to 0.3 GB. Flattening removes the PDK's built-in mismatch, so the script adds it back as a per-instance `delvto` with σ = `vth0_slope`/√(W·L):

| Device | W/L (µm) | σ(V<sub>th</sub>) |
|---|---|---|
| nfet_latch | 0.21 / 0.15 | 29.8 mV |
| pfet_latch | 0.14 / 0.15 | 38.4 mV |

Each test cell runs one sequence: start at Q = 0, write 1 on port 0, read on port 1, write 0 on port 0, read on port 1.

@code v1/spice/mc_cell.py:1-29 | header: what one netlist contains

The sweep runs 1000 cells at each of 10 supply points, with 16 ngspice jobs in parallel.

@fig mid_eval/build/fig/wave_read.png {760px} | v1 read waveforms of the dp_cell (nominal cell): the bitline that the 0 node pulls down develops the sense swing.

@fig mid_eval/build/fig/wave_write.png {760px} | v1 write waveforms: the access transistor overpowers the pull-up and the cell flips.

@fig mid_eval/build/fig/wave_disturb.png {760px} | v1 read disturb: the 0 node bumps up during a read. The bump stays at 6–12 % of V<sub>DD</sub>, far below the trip point.

## From waveforms to fault parameters

`v1/spice/analyse.py` turns the waveforms into per-supply fault parameters. Its timing rule is "low power = low speed":

- Sense time t<sub>s</sub> = time for the **nominal** cell to develop ΔV = 120 mV on the read bitlines.
- Write pulse T<sub>w</sub> = 3 × the nominal write time.

Then, for each supply:

- **Write failure:** fit ln(t<sub>write</sub>) with a Gaussian and take P(t<sub>write</sub> > T<sub>w</sub>), plus the cells that never flipped.
- **Sense failure:** fit the bitline swing ΔV(t<sub>s</sub>) with a Gaussian per stored value. The sense amplifier offset (σ = 18 mV, a Pelgrom estimate from the SA device sizes) is added in the sampler.
- **Read disturb:** fit the peak bump of the low node over V<sub>DD</sub> and take P(bump > V<sub>DD</sub>/2).
- **Energy:** CV² of the bitlines plus the OpenRAM `.lib` periphery energy scaled by (V/1.8)².

@code v1/spice/analyse.py:1-22 | header of the analysis script

@fig v1/figs/fault_model.png | v1 fault model of the dp_cell (1000 MC cells per point). Left: probability per bit against array supply, split into write failure, sense failure and read disturb. Right: read and write energy per 32-bit word, and the sense time (dotted, right axis).

| V<sub>DD</sub> (V) | Sense time (ns) | Effective BER | Main cause | Read energy per word (pJ) |
|---|---|---|---|---|
| 1.80 | 0.20 | 2.5e-11 | sense | 9.59 |
| 1.40 | 0.37 | 1.4e-10 | sense | 6.28 |
| 1.20 | 0.60 | 1.0e-9 | sense | 4.88 |
| 1.10 | 0.86 | 8.0e-9 | sense | 4.24 |
| 1.00 | 1.39 | 3.5e-7 | write + sense | 3.64 |
| 0.90 | 2.77 | 8.8e-4 | write | 3.09 |
| 0.85 | 4.39 | 4.2e-3 | write | 2.83 |
| 0.80 | 10.3 | 1.1e-1 | write + sense | 2.58 |

## The v1 injector

`v1/ml/sramfault.py` holds three pieces that v2 reuses or replaces.

**Quantizer.** `quantize` and `dequant` implement the asymmetric per-row (or per-group) code of Chapter 2. v2 still imports them.

@code v1/ml/sramfault.py::quantize | asymmetric quantizer (also used by v2)
@code v1/ml/sramfault.py::dequant | dequantizer

**Uniform flips.** `uniform_flip` flips each bit independently with a fixed probability. The premise test of v2 uses it.

@code v1/ml/sramfault.py::uniform_flip | independent bit flips at a fixed rate

**SramMemory.** The v1 sampler lays the weights out in 32-bit words of 256-word macros. One sense amplifier serves each (macro, bit position), so its offset is shared by a whole column of words. A bit fails if its cell swing plus the shared SA offset crosses zero, or its write failed, or a read disturb flipped it.

@code v1/ml/sramfault.py::SramMemory | v1 sampler with column-shared sense-amplifier offsets

## v1 results

@fig v1/figs/distilbert.png | v1 DistilBERT. Left: uniform bit flips; FP16 collapses already at 1e-7, INT8 and INT4 hold to 1e-3. Middle: flips at 1e-3 in one INT8 bit position at a time show no effect. Right: accuracy against weight-read energy for four policies (all bits in mode L, MSB in mode H, upper bits in mode H, embeddings in mode H).

@fig v1/figs/gpt2.png | v1 GPT-2 perplexity. GPT-2 is far more fragile than DistilBERT. Uniform flips break INT8 and INT4 already at 1e-6.

Main v1 numbers (energy relative to INT8 reads at 1.8 V):

- DistilBERT INT8 with all bits in mode L: 92.3 % at 1.0 V (0.38×), 91.6 % at 0.9 V (0.32×), 53.1 % at 0.85 V.
- DistilBERT INT4 with all bits in mode L: 92.8 % at 0.9 V (0.22×).
- GPT-2 INT8 with all bits in mode L: fine at 1.0 V (32.1), collapsed at 0.9 V. Upper 4 bits in mode H: 32.4 at 0.9 V (0.66×).
- GPT-2 INT8 bit position at BER 1e-3: bits 0–2 harmless, bit 3 gives 37.4, bit 4 gives 511, bits 5–7 collapse.

## What was wrong with v1

v1 worked end to end, but its physics had clear gaps. These became the v2 work plan.

1. **Wrong cell.** The dp_cell is not read-decoupled, so it is not the cell the project proposes.
2. **Write-test asymmetry.** For write-1 the test watched the slow rising node. This overstated write-1 failures.
3. **Short write window.** At 0.85 V and 0.8 V the needed write time exceeded the simulated 10 ns pulse, so these points were pessimistic.
4. **Gaussian tails only.** BERs below about 1e-4 were extrapolations of a Gaussian fit, with no importance sampling.
5. **No layout.** Bitline capacitance was a lumped guess, not extracted.
6. **Only one kind of correlation.** Only the sense-amplifier offset was shared. There was no die-to-die or sub-array variation.
7. **Fixed bit-position policies.** There was no compiler that measures which tensors matter.

Version 2 fixes every item: our own read-decoupled 8T cell with a real layout (Chapter 5), characterisation with importance sampling and five corners (Chapter 6), a hierarchical correlated model validated against the extracted column (Chapter 7), and a sensitivity-driven compiler (Chapter 9).
