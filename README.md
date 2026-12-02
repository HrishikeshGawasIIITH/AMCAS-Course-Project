# Approximate 8T SRAM for quantized transformer inference

Course project for ECE2.414 Advanced Memory Circuits and Systems (AMCAS), IIIT Hyderabad, Monsoon 2026.
Team: Hrishikesh Milind Gawas, Vedant Pahariya.

One 8T SRAM array runs in two modes. **Mode H** runs the array at 1.8 V with near-zero bit errors. **Mode L** lowers the supply to 0.85–1.0 V, which saves read energy but adds bit errors. A compiler flag selects the mode for each tensor and bit plane of a quantized transformer. A third mode, **mode R**, lowers the supply of idle cells to cut leakage.

**Start here:** [`final/textbook/AMCAS_Textbook.html`](final/textbook/AMCAS_Textbook.html) explains the whole project in one self-contained file: theory, circuits, code, figures and results. Download it and open it in a browser.

## What the project contains

1. A read-decoupled 8T cell and a 128 × 64 array in sky130. The cell is 13.42 µm² and passes DRC and LVS.
2. Monte Carlo sign-off, importance sampling of the read tail, and a 128-cell post-layout (PEX) column.
3. A hierarchical correlated fault model with four levels: chip, sub-array, column and cell. It matches the PEX column to within 0.6 % mean error.
4. A GPU fault injector for INT8, INT4 and FP16 weights. It covers correlated and iid faults, nested fault maps, SEC-DED and a polarity flag.
5. A criticality compiler that ranks (tensor, bit plane) regions by KL divergence per stored bit.
6. Accuracy-versus-energy results for DistilBERT (emotion) and GPT-2 (WikiText-2).

## Main results (tt corner, 27 °C)

| Result | Value |
|---|---|
| Minimum supply | about 0.85 V, bit error rate 3.1e-4, read energy 0.258 × the 1.8 V value |
| DistilBERT INT8 | clean accuracy (92.8 %) at 0.258 × energy, with no protection |
| GPT-2 | collapses at a bit error rate of 2e-6 without protection |
| GPT-2 with compiler + 4 outlier dimensions | perplexity 33.2 at 0.339 × (INT8) and 36.5 at 0.224 × (INT4) |
| Correlated against iid faults at 0.84 V | 84.9 % against 88.3 %: iid injection is optimistic near the cliff |
| Per-chip supply trim | saves 16 % against one worst-case supply |
| SEC-DED | 19 × lower bit error rate at 0.85 V, only 2.6 × at 0.84 V |
| Mode R at 0.4 V | 20.6 × less leakage, no state lost |

GPT-2 collapses because read faults on this array only turn a stored 0 into a 1. In the offset-binary code, every fault therefore raises a weight. GPT-2's tied embedding and one outlier hidden dimension then turn a single high-bit flip into a +113 logit for one token at every position. Protecting four embedding dimensions (0.2 % of the bits) fixes it.

## Repository layout

| Folder | Contents |
|---|---|
| `final/` | Final deck (`AMCAS_Final.pptx`), report (HTML and PDF), textbook, and their build scripts |
| `sram8t/layout/` | Layout generators for the cell and array (Magic Tcl), DRC/LVS scripts and logs, layout pictures |
| `sram8t/sim/` | Cell netlists, sign-off Monte Carlo, v2 characterisation, importance sampling, PEX column validation, outputs (`v2/`, `results27/`) |
| `v2/` | Fault model (`model/build_model.py` → `fault_model_v2.json`), GPU injector and experiments (`ml/`), results, figures |
| `v1/` | First version on the OpenRAM `dp_cell` (mid-evaluation) |
| `mid_eval/` | Mid-evaluation decks and their build scripts |
| `references/` | Reading guides and the paper list (the PDFs are not included) |
| `_tools/` | Helper scripts (paper download, server tool build) |
| `HANDOFF.md` | Running project notes: decisions, status, how to reproduce |

## Not included

These items are excluded by `.gitignore` because of their size or licence. Each one can be regenerated or downloaded.

- `pdk/`: the sky130 PDK (`sky130A`), the foundry SRAM cells and the OpenRAM macros. `bash setup/fetch_pdk.sh` downloads the exact versions used.
- SPICE `runs/` folders and `.raw` waveforms (several GB). The sweep and characterisation scripts regenerate them.
- The downloaded papers. `references/README.md` and the reading guides list them.

## Reproducing

**Setting up on a new machine:** follow [`SETUP.md`](SETUP.md). Run `python setup/check_env.py` to see what can run, and `bash setup/fetch_pdk.sh` to download the exact PDK. AI agents should read [`AGENTS.md`](AGENTS.md).

Chapter 14 of the textbook gives the full order of commands. In short:

```bash
bash sram8t/sim/run27v2.sh                 # characterisation (ngspice, many cores)
python v2/model/build_model.py             # -> v2/fault_model_v2.json
cd v2/ml && bash run_a.sh && bash run_b.sh # experiments (PyTorch + CUDA)
python v2/plots_v2.py                      # figures and v2/results/summary_v2.md
python final/textbook/build_textbook.py    # textbook
```

Software: ngspice 47, Magic 8.3, netgen, Python 3 with numpy, scipy and matplotlib, PyTorch with CUDA, Hugging Face `transformers` and `datasets`, and Node.js with pptxgenjs for the decks.
