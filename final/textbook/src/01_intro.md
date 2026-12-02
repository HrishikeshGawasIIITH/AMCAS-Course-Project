# How to read this book

This book explains the whole AMCAS course project from the first idea to the final numbers. It is self-contained. Every figure, every code file and every result table sits inside this one HTML file. You do not need the slides, the report or the project folder to follow it.

| | |
|---|---|
| Course | ECE2.414 Advanced Memory Circuits and Systems (AMCAS), IIIT Hyderabad, Monsoon 2026 |
| Team | Hrishikesh Milind Gawas (2024122006), Vedant Pahariya (20231XXXXX) |
| Problem statement | Approximate or precision-scalable SRAM for quantized transformer inference |

The chapters follow the order of the work:

| Part | Chapters | What you learn |
|---|---|---|
| Foundations | 1–3 | The problem, the background theory, and the map of the project folder |
| Version 1 | 4 | A first fault model built on the sky130 OpenRAM macro, and what was wrong with it |
| The 8T cell | 5–6 | Our own read-decoupled 8T cell, its layout, its Monte Carlo sign-off, and the characterisation runs |
| The model | 7–8 | The post-layout correlated fault model and the GPU fault injector |
| The compiler | 9 | The sensitivity profile and the mode-assignment pass |
| Results | 10–12 | All results, the GPT-2 investigation, and the retention mode |
| Wrap-up | 13–17 | Limitations, how to reproduce everything, the deliverables, a glossary and the references |
| Appendices | A–C | Every source file in full, every result table in full, and the old v1 notes |

Each chapter says *where* the work lives (file paths relative to the project folder), *how* it works (theory, then code), and *what* it gave (numbers and plots). Code excerpts carry their file name and line numbers. Appendix A holds every script in full, so you can read any function that the text mentions.

> A short reading path: Chapter 1 for the idea, Chapter 7 for the fault model, Chapter 9 for the compiler, Chapter 10 for the results and Chapter 11 for the main finding.

# The problem and the idea

## Why weight memory sets the energy

A transformer that generates text one token at a time reads every weight once per token. At batch size 1 there is almost no reuse. So the accelerator spends most of its energy moving weights out of on-chip SRAM.

Horowitz gives the classic numbers for 45 nm. A 64-bit read from an 8 KB SRAM costs about 10 pJ. A 32-bit integer add costs about 0.1 pJ. The memory read is about 100 times more expensive than the arithmetic. Any saving in weight-read energy is therefore a saving in total energy.

## Voltage scaling: the lever and its price

The dynamic energy of an SRAM read scales roughly with the square of the supply:

@eq E<sub>read</sub> ≈ α · C · V<sub>DD</sub> · ΔV<sub>BL</sub> + C<sub>WL</sub> · V<sub>DD</sub><sup>2</sup> + E<sub>periphery</sub>(V<sub>DD</sub>)

Lowering V<sub>DD</sub> from 1.8 V to 0.85 V cuts the read energy of our array to about 0.26 of its 1.8 V value. The price is reliability. At low supply the transistors are weak and slow. Random threshold-voltage mismatch then decides whether each cell can still be read or written in time. Some cells fail, and the memory returns wrong bits.

Neural networks tolerate some wrong bits. Quantized INT8 and INT4 weights tolerate more than FP16 weights, because a flipped bit in an integer code changes the value by a bounded amount. A flipped exponent bit in FP16 can turn a weight into 65 504 or NaN. This tolerance opens a design space between accuracy and energy. The project maps that space.

## One array, two modes

We use **one** 8T SRAM array with two operating modes. "Dual-mode" means two operating modes of the same array, not two cell types.

| Mode | Array supply | Speed | Bit errors | Use |
|---|---|---|---|---|
| H (high) | 1.8 V | Full speed | Near zero | Critical data |
| L (low) | 0.85–1.0 V | Slower | Some | Tolerant data |
| R (retention) | 0.4 V when idle | No access | None (checked) | Idle tensors, to cut leakage |

A compiler sets a **criticality flag** for each region of memory. A region is one bit plane of one tensor, for example "bit 7 of the query weights of layer 3". The flag selects mode H or mode L for that region. So the hardware cost is small: a supply switch per sub-array and a few flag bits.

## The questions we answer

1. How many bits fail at each supply, and how are the failures arranged in the array? (Chapters 5–7)
2. How do those failures change the accuracy of DistilBERT and the perplexity of GPT-2? (Chapters 8 and 10)
3. Which tensors and bit planes must stay in mode H, and what energy does that cost? (Chapters 9 and 10)
4. What changes across a population of chips, with ECC, and with a polarity flag? (Chapter 10)
5. Why does GPT-2 break at a bit error rate of only 2e-6, and how do we fix it? (Chapter 11)

## The whole pipeline in one picture

@@html
<div class="diagram"><svg viewBox="0 0 980 300" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI,Arial" font-size="13">
<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#59636e"/></marker></defs>
<g stroke="#12352F" stroke-width="1.5">
<rect x="10" y="30" width="170" height="96" rx="8" fill="#eaf2ef"/><rect x="210" y="30" width="170" height="96" rx="8" fill="#eaf2ef"/>
<rect x="410" y="30" width="170" height="96" rx="8" fill="#fdf0ea"/><rect x="610" y="30" width="170" height="96" rx="8" fill="#fdf0ea"/>
<rect x="810" y="30" width="160" height="96" rx="8" fill="#fff6dd"/>
<rect x="210" y="180" width="170" height="96" rx="8" fill="#eaf2ef"/><rect x="610" y="180" width="170" height="96" rx="8" fill="#fdf0ea"/>
</g>
<g fill="#1f2328" text-anchor="middle">
<text x="95" y="55" font-weight="700">8T cell + array</text><text x="95" y="75">schematic, layout</text><text x="95" y="93">DRC / LVS / PEX</text><text x="95" y="111" fill="#59636e">sram8t/layout, sim</text>
<text x="295" y="55" font-weight="700">Characterisation</text><text x="295" y="75">ngspice MC, 5 corners</text><text x="295" y="93">importance sampling</text><text x="295" y="111" fill="#59636e">v2char.py, v2is.py</text>
<text x="495" y="55" font-weight="700">Fault model</text><text x="495" y="75">chip / sub-array /</text><text x="495" y="93">column / cell</text><text x="495" y="111" fill="#59636e">build_model.py</text>
<text x="695" y="55" font-weight="700">GPU injector</text><text x="695" y="75">flip stored bits of</text><text x="695" y="93">INT8 / INT4 codes</text><text x="695" y="111" fill="#59636e">sramfault2.py</text>
<text x="890" y="55" font-weight="700">Results</text><text x="890" y="75">accuracy / ppl</text><text x="890" y="93">vs energy</text><text x="890" y="111" fill="#59636e">plots_v2.py</text>
<text x="295" y="205" font-weight="700">PEX column</text><text x="295" y="225">128 extracted cells</text><text x="295" y="243">validates the model</text><text x="295" y="261" fill="#59636e">v2col.py</text>
<text x="695" y="205" font-weight="700">Compiler</text><text x="695" y="225">KL profile, greedy</text><text x="695" y="243">H/L flag per plane</text><text x="695" y="261" fill="#59636e">run_v2.py profile/pareto</text>
</g>
<g stroke="#59636e" stroke-width="1.6" fill="none" marker-end="url(#ar)">
<path d="M180,78H208"/><path d="M380,78H408"/><path d="M580,78H608"/><path d="M780,78H808"/>
<path d="M295,180V128"/><path d="M380,228Q470,228 480,130"/><path d="M695,180V128"/>
</g>
<text x="420" y="200" font-size="12" fill="#59636e">checks</text>
</svg></div>
@@end

The left half is circuit work (Chapters 5–7). The right half is machine-learning work (Chapters 8–10). The fault model in the middle connects them: it turns SPICE statistics into a function that says which stored bits read back wrong.

# Background theory

This chapter collects the theory that the later chapters use. Skip the parts you know.

## The SRAM cell: hold, read, write

### The 6T cell

A 6T cell is two cross-coupled inverters plus two access transistors. The inverters hold a bit on nodes Q and QB. The wordline WL turns on the access transistors and connects Q and QB to the bitlines BL and BLB.

- **Hold.** WL is off. The inverters keep the state as long as each one has gain. The *hold static noise margin* (SNM) is the largest DC noise that the loop survives.
- **Read.** Both bitlines are precharged high. WL turns on. The side that stores 0 pulls its bitline down through the access and pull-down transistors. A sense amplifier sees the small difference. During a read, the 0 node rises a little because current flows into it. If it rises past the trip point of the other inverter, the read flips the cell. This is a *read disturb*. The *read SNM* measures the margin against it.
- **Write.** One bitline is driven to 0. The access transistor must overpower the pull-up transistor on that side. The *write margin* (or write trip voltage) measures how easily this happens.

Read stability wants a strong pull-down and a weak access transistor. Writability wants a strong access transistor and a weak pull-up. In a 6T cell these demands conflict, and the conflict gets worse at low supply.

### The read-decoupled 8T cell

The 8T cell adds a separate read port: two NMOS transistors in series on a separate read bitline RBL.

@@html
<div class="diagram"><svg viewBox="0 0 760 330" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI,Arial" font-size="13">
<g stroke="#1f2328" stroke-width="1.6" fill="none">
<path d="M60,20V150"/><path d="M500,20V150"/><path d="M640,20V150"/><path d="M660,175H700"/>
<path d="M20,40H560"/><path d="M20,300H700"/>
<path d="M200,70V120"/><path d="M360,70V120"/><path d="M200,40V70"/><path d="M360,40V70"/>
<path d="M200,170V250"/><path d="M360,170V250"/><path d="M200,250V300"/><path d="M360,250V300"/>
<path d="M200,145H60"/><path d="M360,145H500"/>
<path d="M200,120V170"/><path d="M360,120V170"/>
<path d="M232,95L328,215"/><path d="M328,95L232,215"/>
<path d="M640,200V230"/><path d="M640,260V300"/>
</g>
<g fill="#eaf2ef" stroke="#12352F" stroke-width="1.4">
<rect x="180" y="72" width="40" height="46" rx="4"/><rect x="340" y="72" width="40" height="46" rx="4"/>
<rect x="180" y="200" width="40" height="46" rx="4"/><rect x="340" y="200" width="40" height="46" rx="4"/>
<rect x="100" y="125" width="46" height="40" rx="4" fill="#fdf0ea"/><rect x="414" y="125" width="46" height="40" rx="4" fill="#fdf0ea"/>
<rect x="620" y="150" width="40" height="50" rx="4" fill="#fff6dd"/><rect x="620" y="230" width="40" height="30" rx="4" fill="#fff6dd"/>
</g>
<g font-size="12" text-anchor="middle" fill="#1f2328">
<text x="200" y="99">PUL</text><text x="360" y="99">PUR</text><text x="200" y="227">PDL</text><text x="360" y="227">PDR</text>
<text x="123" y="149">PGL</text><text x="437" y="149">PGR</text><text x="640" y="179">RAX</text><text x="640" y="249">RPD</text>
</g>
<g fill="#1f2328">
<text x="24" y="34">VDD</text><text x="24" y="318">GND</text>
<text x="40" y="16">WBL</text><text x="478" y="16">WBLB</text><text x="625" y="16">RBL</text>
<text x="208" y="162" font-weight="700" fill="#E2582D">Q</text><text x="330" y="162" font-weight="700" fill="#E2582D">QB</text>
<text x="96" y="190">WWL</text><text x="410" y="190">WWL</text><text x="704" y="179">RWL</text>
<text x="668" y="249">gate ← QB</text>
</g>
<path d="M372,160H570V245H620" stroke="#E2582D" stroke-dasharray="4 3" fill="none" stroke-width="1.4"/>
<text x="20" y="270" font-size="12" fill="#59636e">6T write core (left) · 2T read stack on its own RBL (right)</text>
</svg></div>
@@end

The read pull-down RPD has its gate on QB. The read access transistor RAX has its gate on the read wordline RWL. RBL is precharged high. When RWL turns on and QB = 1 (so Q = 0), the stack conducts and discharges RBL. When QB = 0, the stack is off and RBL stays high. The read current never flows into Q or QB, so **a read cannot flip the cell**. Read SNM equals hold SNM. The write core can then be sized for writability alone.

Two failure mechanisms remain for a read:

1. **Weak cell.** A cell that stores 0 must discharge RBL by enough voltage within the sense window. A cell with high threshold voltages in RPD and RAX may be too slow. The sense amplifier then reads 1. This is a **one-way fault**: a stored 0 reads as 1, never the other way round.
2. **Leakage.** The other 127 cells on the same RBL leak a little through their off read stacks. That leakage also pulls RBL down. It can help a weak cell or, for a stored 1, cause a false 0. In our array it is tiny (Chapter 7).

The one-way nature of the read fault turns out to be the key to the GPT-2 result in Chapter 11.

### Sense amplifier and timing

A single-ended sense amplifier compares RBL with a reference ΔV<sub>REF</sub> = 100 mV below V<sub>DD</sub>. Its own transistors are mismatched, so each amplifier has a random input offset. Every cell on the same column shares that offset. This is one source of *correlated* faults: a column with a bad offset fails more often for all its cells.

The sense window t<sub>s</sub> is how long RWL stays on before the amplifier fires. A replica column times it: the replica fires when a nominal cell has developed the swing. The clock caps it at 4 ns. At 0.9 V and above, the replica sets t<sub>s</sub> (2.68 ns at 0.9 V). At 0.85 V and below, the 4 ns cap binds, and weak cells start to fail fast.

## Mismatch, Monte Carlo and tails

### Pelgrom's law

Two transistors drawn the same are never identical. Random dopant fluctuation and line-edge roughness shift their threshold voltages. Pelgrom's law gives the spread:

@eq σ(V<sub>th</sub>) = A<sub>Vt</sub> / √(W · L)

Small devices have large spread. SRAM cells use minimum-size devices, so they have the worst mismatch on the chip. The sky130 PDK stores A<sub>Vt</sub> as the parameter `vth0_slope` in its mismatch files. Our scripts read it from there and apply a random per-device shift `delvto` with that σ.

### Monte Carlo

A Monte Carlo (MC) run draws a random `delvto` for every transistor, simulates the cell, and records a metric (SNM, read current, write time). Thousands of samples give the distribution. The failure probability is the fraction of samples beyond a limit.

Plain MC cannot see rare events. With 4000 samples, the smallest probability you can measure is about 1/4000 = 2.5e-4. A memory with 100 million bits needs failure rates near 1e-6 to 1e-9. So we need either a fitted tail or a better sampler.

### Importance sampling

Mean-shift importance sampling (IS) moves the sampling distribution towards the failure region. We draw the RPD and RAX threshold shifts from N(+kσ, σ) instead of N(0, σ). This produces many weak cells. Each sample then gets a weight that undoes the shift:

@eq w(x) = φ(x) / φ(x − k)

where φ is the standard normal density in units of σ. The weighted fraction of failing samples is an unbiased estimate of the true tail probability. Chen et al. (TVLSI 2010) and Kanj et al. (DAC 2006) describe this method for SRAM.

### Why tails matter

A Gaussian fit to the body of a distribution can be badly wrong in the tail. Agarwal and Nassif warn about this for SRAM metrics. Our IS run confirms it for the read current: at 0.85 V the true probability of a very weak cell is about 40 times higher than a lognormal fit predicts (Chapter 6). So the model uses an empirical quantile table that joins MC and IS, not a fitted curve.

## Correlated and nested faults

Faults in a real chip are not independent. Pang and Nikolic split process variation into parts:

- **Die-to-die (global).** The whole chip is fast or slow. We call this shift z<sub>G</sub>, in units of the corner spread: ss = −3, tt = 0, ff = +3.
- **Within-die systematic.** Nearby devices share a small shift. We give each 128 × 64 sub-array its own V<sub>th</sub> shift with σ = 4 mV.
- **Column.** All cells on a column share one sense amplifier and its offset (σ = 18 mV).
- **Random.** Each cell has its own mismatch.

Fault maps also **nest** in voltage. Chandramoorthy et al. observed on silicon that a cell that fails at one supply also fails at every lower supply. Our injector keeps this property by seeding every random draw with the map, tensor and plane number only, never with the voltage.

## Quantization

### Asymmetric (offset-binary) INT8

The injector stores weights as unsigned integer codes. For each row (or group) of a weight matrix:

@eq scale = (max − min) / (2<sup>b</sup> − 1),  zp = round(−min / scale),  q = clamp(round(w / scale) + zp, 0, 2<sup>b</sup> − 1)

and the weight is recovered as w = (q − zp) · scale. The code q is an unsigned number from 0 to 255 for INT8. Bit 7 is the most significant bit (MSB).

This code is *offset binary*. A larger code always means a larger weight. So a 0 → 1 bit flip always **raises** the weight, by 2<sup>k</sup> · scale for bit k. Combine that with one-way read faults and every fault in our array pushes a weight up. A two's-complement code would behave differently: an MSB flip there changes the sign.

### INT4 with groups

For INT4 we use groups of 128 weights along the input dimension, each with its own scale and zero point. This keeps the INT4 error small. Embeddings stay at INT8, because GPT-2's tied embedding breaks at INT4 even without faults (perplexity 1314 instead of 35). Scales, zero points, LayerNorm parameters and biases stay in mode H in FP16. They are a tiny fraction of the bits, and the premise test (Chapter 10) shows that FP16 values do not tolerate flips.

## The two models

| | DistilBERT | GPT-2 (small) |
|---|---|---|
| Checkpoint | `bhadresh-savani/distilbert-base-uncased-emotion` | `gpt2` |
| Task | 6-class emotion classification (`dair-ai/emotion`) | Next-token prediction (WikiText-2 raw) |
| Metric | Accuracy on 1000 test sentences | Perplexity on 20 windows of 1024 tokens |
| Size | 6 layers, hidden 768, ~66 M parameters | 12 layers, hidden 768, ~124 M parameters |
| Clean FP16 / INT8 / INT4 | 92.2 / 92.3 / 92.9 % | 31.0 / 32.1 / 35.3 |

**Perplexity** is exp(average negative log-likelihood per token). Lower is better. A model that guesses uniformly over 50 257 tokens has perplexity 50 257. We cap the average NLL at 20, so the largest reported perplexity is e<sup>20</sup> ≈ 4.85e8. That value means "collapsed".

GPT-2 **ties** its input embedding and its output head. The same matrix `wte` (50 257 × 768) maps tokens to vectors at the input and computes the logits at the output: logit<sub>t</sub> = h · wte[t]. A fault in `wte` therefore hurts twice.

## KL divergence as a sensitivity measure

To rank which bits matter, we flip the bits of one slice and measure how far the output distribution moves from the clean output. The Kullback–Leibler divergence does this:

@eq KL(P<sub>clean</sub> ‖ P<sub>faulty</sub>) = Σ<sub>y</sub> P<sub>clean</sub>(y) · log( P<sub>clean</sub>(y) / P<sub>faulty</sub>(y) )

averaged over calibration inputs. KL is smooth and does not need labels. It reacts to small changes that accuracy cannot see.

## Error-correcting codes

SEC-DED (single-error-correct, double-error-detect) adds 8 check bits to each 64 data bits, giving a (72, 64) code. It corrects one wrong bit per word. Two wrong bits are detected but not corrected. The cost is 12.5 % more cells and read energy, plus an encoder and a decoder. ECC works well when errors are rare and spread out. Correlated faults can put several errors in one word, and then ECC fails.
