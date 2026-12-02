# Limitations and future work

## What the results do not cover

| Limitation | Effect on the results | How to fix |
|---|---|---|
| The sense-amplifier offset (18 mV) is a Pelgrom estimate, not simulated | The column-level correlation could be stronger or weaker | Lay out a sense amplifier and run Monte Carlo on it |
| No periphery layout; periphery energy is scaled from the OpenRAM `.lib` | The absolute energy ratios carry this uncertainty; the comparisons between policies do not | Draw decoder, drivers and sense amplifiers; extract their energy |
| Logic design rules; the cell is about 7× a foundry bitcell | Area and bitline capacitance are larger than in a product | Use the foundry SRAM rules |
| Corners: tt, ss, ff at 27 °C and tt, ff at 85 °C only | No cold corner, no skewed corners (fs, sf) in the model | Run the same scripts with `CORNER=fs/sf`, `TEMP_C=-40` |
| Only weights are faulted | KV cache and activations stay error-free | Store them in the array and extend the injector |
| ECC and the polarity flag exist in the model only | Their costs are estimates | Add them to the layout |
| GPT-2 uses 2–4 maps per point; perplexity capped at e<sup>20</sup> | GPT-2 confidence intervals are wide | More maps (about 35 min per map set on a 6 GB GPU) |
| The outlier-dimension fix is tested on GPT-2 only | It may or may not transfer | Test on larger LLMs with massive activations |
| The energy model counts weight reads only | Totals for a whole accelerator are lower in relative terms | Combine with a full accelerator model |

## Next steps that would add the most

1. **Sense-amplifier layout and Monte Carlo.** It replaces the one assumed number in the correlation model.
2. **Larger language models** (Qwen2.5-0.5B, Llama-3.2-1B). They test whether the outlier-dimension effect is general.
3. **Activation-aware compiler.** Fold activation statistics into the score, so the compiler finds the outlier elements by itself rather than as a separate rule.
4. **Per-16-row-block supply headers.** Finer regions than one sub-array would let the compiler protect less.

# Reproducing everything

Every number in this book can be regenerated from the scripts in Appendix A. The order matters, because each step reads the output of the step before.

## 1. Cell sign-off (server 27)

```bash
source ~/claude_sim/opt/env.sh            # ngspice, Magic, netgen built in the home folder
cd ~/claude_sim/amcas/sram8t/sim
bash run27.sh                             # sizing sweep, MC for sizings A and B, PEX column at 5 supplies
```

## 2. Layout (WSL, Magic and netgen)

```bash
cd sram8t/layout
python3 gen_cell.py                        # -> draw_cell.tcl, prints the cell size
bash lvs_cell.sh                           # Magic DRC (check_cell.tcl), extraction, netgen LVS of the cell
python3 gen_array.py 128 64                # -> sram8t_array_128x64.mag + schematic netlist
bash array_flow.sh sram8t_array_128x64     # array DRC, extraction and LVS
python3 render.py                          # -> fig/cell.png, array_4x4.png, array_full.png
```

`run_magic.sh` wraps Magic in batch mode (`magic -dnull -noconsole -rcfile sky130A.magicrc < script.tcl`).

## 3. v2 characterisation (server 27)

```bash
STEPS="stack hold leak" bash run27v2.sh                  # 5 configurations, then write at 4 of them
CORNER=tt TEMP_C=27 nice -n 10 python3 v2is.py N SHIFT   # importance sampling, N = 8000 (per corner)
CORNER=tt TEMP_C=27 nice -n 10 python3 v2col.py VDD NCOL # PEX column validation (0.8, 0.9, 1.0, 1.8 V)
```

Copy `sram8t/sim/v2/` back to the laptop.

## 4. Fault model (Windows or WSL)

```bash
python v2/model/build_model.py            # -> v2/fault_model_v2.json, prints the BER table
```

## 5. Experiments (WSL with GPU)

```bash
cd v2/ml
bash run_a.sh                              # premise test + sensitivity profiles (probe supply 0.83 V)
bash run_b.sh                              # BER sweep, Pareto, chip population
python3 run_v2.py gpt2 od 2 ../results/gpt2_od.jsonl 0.86,0.85,0.84,0.83
```

@code v2/ml/run_b.sh | batch B: maps per point and supply lists for every experiment

## 6. Figures, tables and deliverables (Windows)

```bash
python v2/plots_v2.py                      # -> v2/figs/*.png and v2/results/summary_v2.md
cd final/build && node build_final.js      # -> final/AMCAS_Final.pptx
msedge --headless=new --no-pdf-header-footer --print-to-pdf=AMCAS_Final_Report.pdf AMCAS_Final_Report.html
python final/textbook/build_textbook.py    # -> this book
```

# The deliverables

| File | What it is |
|---|---|
| `final/AMCAS_Final.pptx` | Final presentation: 21 slides with speaker notes, built by `final/build/build_final.js` with pptxgenjs. Slide text follows ASD-STE100 writing rules (active voice, at most 20 words per sentence). |
| `final/report/AMCAS_Final_Report.html` and `.pdf` | Final report, 12 pages, IEEE-style sections: introduction, related work, cell and array, fault model, injector and compiler, results, limitations, conclusion, references. |
| `mid_eval/AMCAS_MidEval_v1.pptx` | Mid-evaluation deck (v1 results, 16 slides). |
| `final/textbook/AMCAS_Textbook.html` | This book. |
| `HANDOFF.md` | Running project notes. |

The final deck runs: title; motivation; one array with two modes; prior work; the 8T cell; layout; Monte Carlo sign-off; the fault model; validation; BER and energy; premise test; profile; correlated against iid; compiler; GPT-2; chip population; ECC and polarity; mode R; limitations; conclusions; references.

# Glossary

| Term | Meaning |
|---|---|
| 6T / 8T cell | SRAM cell with six / eight transistors. Our 8T cell adds a separate read port. |
| BER | Bit error rate: fraction of stored bits that read back wrong. |
| C<sub>RBL</sub> | Capacitance of the read bitline (140–152 fF for 128 cells). |
| Corner (tt, ss, ff) | Typical, slow, fast process models of the PDK. |
| delvto | ngspice instance parameter: a shift of the threshold voltage of one transistor. Used for mismatch. |
| DRC / LVS | Design rule check / layout versus schematic. |
| Greedy compiler | Ranks (tensor, bit plane) regions by KL per bit and keeps the top ones in mode H within budget B. |
| iid | Independent and identically distributed: every bit fails on its own with the same probability. |
| Importance sampling (IS) | Monte Carlo that samples near the failure region and re-weights the samples. |
| KL | Kullback–Leibler divergence between output distributions. |
| Mode H / L / R | Array at 1.8 V / at reduced supply / idle cells at 0.4 V. |
| Nested maps | A cell that fails at one supply also fails at all lower supplies. |
| Offset binary | Unsigned code with a zero point: larger code means larger value. |
| OD | Outlier dimensions: the hidden dimensions of GPT-2 with very large mean activation. |
| Pareto front | The set of points where no other point has both higher accuracy and lower energy. |
| PEX | Parasitic extraction from the layout. |
| Perplexity | exp(mean negative log-likelihood per token); lower is better. |
| RBL, RWL | Read bitline, read wordline. |
| Region | One (tensor, bit plane); the unit that gets a mode flag. |
| SA | Sense amplifier. |
| SEC-DED | Single-error-correct, double-error-detect code; here (72, 64). |
| SNM | Static noise margin (hold, read, half-select). |
| Sub-array | The 128 × 64 array; holds one bit plane of 8192 weights. |
| t<sub>s</sub> | Sense time: how long RWL stays on before sensing (≤ 4 ns). |
| V<sub>min</sub> | Lowest supply at which accuracy stays at its clean value. |
| WBL, WWL | Write bitline, write wordline. |
| z<sub>G</sub> | Die-to-die shift of a chip, in units of the corner spread (ss = −3, ff = +3). |

# References

1. M. Horowitz, "Computing's energy problem (and what we can do about it)," Proc. IEEE ISSCC, 2014.
2. M. Chang, P. Mohapatra and K. Roy, "A priority-based 6T/8T hybrid SRAM architecture for aggressive voltage scaling in video applications," IEEE TCSVT, 2011.
3. F. Frustaci et al., "SRAM for error-tolerant applications with dynamic energy-quality management in 28 nm CMOS," IEEE JSSC, 2015.
4. N. Chandramoorthy et al., "Resilient low voltage accelerators for high energy efficiency," Proc. IEEE HPCA, 2019.
5. D. Stutz et al., "Bit error robustness for energy-efficient DNN accelerators," MLSys 2021; "Random and adversarial bit error robustness," IEEE TPAMI, 2023.
6. S. Mukhopadhyay, H. Mahmoodi and K. Roy, "Modeling of failure probability and statistical design of SRAM array for yield enhancement in nanoscaled CMOS," IEEE TCAD, 2005.
7. G. Chen, D. Sylvester, D. Blaauw and T. Mudge, "Yield-driven near-threshold SRAM design," IEEE TVLSI, 2010.
8. K. Agarwal and S. Nassif, "The impact of random device variation on SRAM cell stability in sub-90-nm CMOS technologies," IEEE TVLSI, 2007.
9. E. Seevinck, F. List and J. Lohstroh, "Static-noise margin analysis of MOS SRAM cells," IEEE JSSC, 1987.
10. N. Verma and A. Chandrakasan, "A 256 kb 65 nm 8T subthreshold SRAM employing sense-amplifier redundancy," IEEE JSSC, 2008.
11. T.-H. Kim, J. Liu, J. Keane and C. Kim, "A 0.2 V, 480 kb subthreshold SRAM with 1 k cells per bitline," IEEE JSSC, 2008.
12. L. T. Pang and B. Nikolic, "Measurements and analysis of process variability in 90 nm CMOS," IEEE JSSC, 2009.
13. H. Qin, Y. Cao, D. Markovic, A. Vladimirescu and J. Rabaey, "SRAM leakage suppression by minimizing standby supply voltage," Proc. ISQED, 2004.
14. S. Yang and B. Murmann, "SRAM voltage scaling for energy-efficient convolutional neural networks," Proc. ISQED, 2017.
15. A. Salami, O. Unsal and A. Cristal, "Comprehensive evaluation of supply voltage underscaling in FPGA on-chip memories," Proc. IEEE/ACM MICRO, 2018.
16. R. Kanj, R. Joshi and S. Nassif, "Mixture importance sampling and its application to the analysis of SRAM designs in the presence of rare failure events," Proc. DAC, 2006.
17. M. J. M. Pelgrom, A. C. J. Duinmaijer and A. P. G. Welbers, "Matching properties of MOS transistors," IEEE JSSC, 1989.
18. SkyWater Technology and Google, "SKY130 open-source PDK," github.com/google/skywater-pdk.
19. OpenRAM: an open-source memory compiler, VLSIDA, UC Santa Cruz.

The project's `references/` folder holds 65 papers. Appendix C lists them by topic, with the reading guides that we wrote.

# Appendix A: complete source code

Every script of the project, in pipeline order. Click a file to open it. Line numbers match the files on disk.

@allsource

# Appendix B: complete result tables

`v2/results/summary_v2.md` is written by `plots_v2.py` from the JSON-lines result files. It holds every aggregated number of version 2, including the rows that the chapters left out.

@include v2/results/summary_v2.md

The version 1 summary, for comparison:

@include v1/results/summary.md

# Appendix C: the literature folder

@include references/README.md
@include references/READING_GUIDE_v2_correlated_model.md
@include references/READING_GUIDE_error_model.md
@include references/READING_GUIDE_transformer_bit_errors.md
@include references/READING_GUIDE_Sze_Deng.md
