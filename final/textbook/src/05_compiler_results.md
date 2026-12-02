# The criticality compiler

The compiler decides which regions (tensor, bit plane) stay in mode H. It has two steps. A **profile** measures how much each region matters. A **greedy pass** keeps the most important regions in mode H until a bit budget is used. All of it lives in `v2/ml/run_v2.py`.

## Step 1: the sensitivity profile

For every tensor *t* and every bit plane *b*, the profile:

1. puts only that one plane in mode L at a probe supply of 0.83 V, just past the cliff, so that every plane shows some errors (the other planes and tensors stay error-free);
2. injects two fault maps;
3. runs a calibration batch (256 training sentences for DistilBERT, 2 × 512 training tokens for GPT-2);
4. measures the KL divergence of the output distribution from the clean output, averaged over the two maps.

The result is one KL number per (tensor, bit). It goes to `v2/ml/profile_<model>.json`.

@code v2/ml/run_v2.py:227-248 | the profile experiment

The profile costs one forward pass per (tensor, bit, map): about 40 weight matrices × 8 bits × 2 maps for DistilBERT, and about 50 for GPT-2. It uses calibration data, never the test set.

## Step 2: greedy assignment under a bit budget

Each region gets a score: its KL divided by its number of bits. That is the damage it does **per stored bit**, which is the right ratio because a region's energy cost in mode H is proportional to its bits. The pass sorts all regions by score and keeps the top ones in mode H while the total stays within a budget B of all stored bits (B = 5, 10, 20 or 30 %). Every other region runs in mode L at the chosen supply V<sub>L</sub>.

@code v2/ml/run_v2.py:261-275 | greedy: rank by KL per stored bit, fill the budget

INT4 planes reuse the INT8 profile of the same significance: bit *k* of an INT4 code is scored with bit *k* + 4 of the INT8 profile. So one profile serves both formats.

Each pair (B, V<sub>L</sub>) gives one point of accuracy against energy. The set of best points is the **Pareto front**. The output is a per-tensor, per-bit-plane flag: exactly the information the hardware needs.

## Baselines

To show that the compiler helps, `pareto` runs these policies at the same supplies:

| Policy | Mode H regions | Idea |
|---|---|---|
| `allL` | none | Uniform voltage scaling |
| `msb1H`, `msb2H` | top 1 or 2 bit planes of every tensor | Protect by bit significance (Chang et al., Frustaci et al.) |
| `layer5` … `layer30` | whole layers in order of their summed KL, same budget | Per-layer boost |
| `allL_ecc` | none, with SEC-DED | ECC instead of mode H |
| `allL_pol`, `greedy10_pol` | with the polarity flag | Exploit one-way faults |
| `greedy5` … `greedy30` | the compiler | This work |
| `…+od` (GPT-2) | the compiler plus 4 outlier dimensions of `wte` | Chapter 11 |

@code v2/ml/run_v2.py:276-283 | the per-layer baseline

# Results

This chapter gives every result with its figure and table. Unless noted, the configuration is tt at 27 °C. Accuracy is the mean over fault maps with a 95 % confidence interval where it is shown. Perplexity is the median over maps, because a single collapsed map would dominate a mean. Energy is relative to INT8 reads at 1.8 V.

## Premise test: what tolerates bit flips?

Before any SRAM physics, we test which data survive random flips at all. The premise experiment flips bits uniformly in DistilBERT with three maps per point, in four targets.

| Accuracy (%) | 1e-7 | 1e-6 | 1e-5 | 1e-4 | 1e-3 | 1e-2 |
|---|---|---|---|---|---|---|
| INT8 weights | 92.3 | 92.2 | 92.2 | 92.4 | 92.6 | 33.0 |
| FP16 weights | 20.7 | 25.5 | 15.0 | 12.3 | 24.3 | 17.3 |
| FP16 activations | 92.0 | 88.7 | 64.7 | 20.8 | 18.1 | 18.0 |
| FP16 LayerNorm + bias | 92.3 | 92.3 | 76.3 | 24.9 | 25.2 | 18.7 |

@fig v2/figs/v2_premise.png | Premise test: DistilBERT accuracy against uniform bit error rate for four targets.

- **INT8 weights hold to 1e-3.** A flip changes a weight by at most 128 × scale, a bounded amount.
- **FP16 weights fail at 1e-7.** With 66 M weights × 16 bits, 1e-7 means about 100 flips. One exponent flip can turn a weight into a huge number or NaN, and that is enough.
- **Activations and LayerNorm/bias fail near 1e-5.** So they cannot go to mode L.

This justifies the design: weights go to quantized codes that may live in mode L; scales, zero points, LayerNorm and biases stay in mode H; activations are not stored in the faulty array.

## Sensitivity profiles

@fig v2/figs/v2_distilbert_profile.png | DistilBERT sensitivity profile: KL per tensor and bit (log colour scale).

@fig v2/figs/v2_gpt2_profile.png | GPT-2 sensitivity profile: KL per tensor and bit.

KL summed over all tensors, per bit:

| Bit | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| DistilBERT | 9.1e-6 | 4.8e-5 | 2.0e-4 | 1.1e-3 | 4.1e-3 | 9.6e-2 | 5.3e-2 | 5.1e-1 |
| GPT-2 | 1.6e-2 | 5.9e-2 | 1.5 | 4.5 | 13.2 | 43.7 | 113 | 295 |

KL rises with significance in both models: a mean factor of 4.8 per bit step for DistilBERT (bits 2–7) and 2.9 for GPT-2. GPT-2's numbers are 100 to 1000 times larger. Its profile is dominated by the high bits of the tied `wte` matrix, which already hints at Chapter 11.

## Correlated against independent faults

Same supply, same mean bit error rate, two fault structures. All bits in mode L.

| Format | V<sub>L</sub> | BER | Correlated (%) | iid (%) | Energy |
|---|---|---|---|---|---|
| INT8 | 0.900 | 2.4e-6 | 92.25 ± 0.04 | 92.29 ± 0.09 | 0.295 |
| INT8 | 0.860 | 1.4e-4 | 92.59 ± 0.19 | 92.38 ± 0.11 | 0.265 |
| INT8 | 0.850 | 3.2e-4 | 92.69 ± 0.22 | 92.38 ± 0.10 | 0.258 |
| INT8 | **0.840** | **4.5e-3** | **84.94 ± 4.02** | **88.33 ± 1.93** | 0.246 |
| INT8 | 0.830 | 2.9e-2 | 32.48 ± 1.25 | 33.70 ± 0.00 | 0.235 |
| INT4 | 0.850 | 3.2e-4 | 93.10 ± 0.17 | 92.99 ± 0.14 | 0.175 |
| INT4 | 0.840 | 4.5e-3 | 91.24 ± 0.39 | 91.59 ± 0.31 | 0.167 |

@fig v2/figs/v2_distilbert_corr_vs_iid.png | DistilBERT accuracy against supply, correlated against independent faults at the same bit error rate. Bars: 95 % CI over 10 fault maps.

- At 0.85 V and above, both models keep DistilBERT at clean accuracy (92.3 %). Small gains above clean are noise of ±0.3 points.
- At the cliff (0.84 V), the correlated model gives 84.9 % against 88.3 %, and the **worst map** falls to 72.8 % against 81.0 %. Correlation roughly doubles the spread between maps.
- So **independent injection is optimistic exactly where the design decision is made**. A designer who used an iid model would pick a supply that fails on some chips.
- INT4 shows the same trend with a smaller gap.

@fig v2/figs/v2_gpt2_corr_vs_iid.png | GPT-2 perplexity against supply under both fault models. GPT-2 collapses (perplexity at the e<sup>20</sup> cap) at every supply from 0.9 V down, in both models.

GPT-2 collapses under both models at 0.9 V, where the BER is only 2.4e-6. A single fault is enough there, so the fault structure does not matter. Chapter 11 explains why.

## Accuracy against energy: DistilBERT

@fig v2/figs/v2_distilbert_pareto.png | DistilBERT accuracy against relative read energy for all policies, INT8 and INT4.

Selected INT8 points (mean over maps; clean 92.3 %):

| Policy | V<sub>L</sub> | Bits in H | Energy | Accuracy (%) |
|---|---|---|---|---|
| allL | 0.85 | 0 % | **0.258** | **92.8** |
| allL | 0.84 | 0 % | 0.246 | 85.1 |
| allL_ecc | 0.84 | 0 % | 0.277 | 92.0 |
| allL_pol | 0.84 | 0 % | 0.246 | 63.1 |
| msb1H | 0.84 | 12.5 % | 0.341 | 92.1 |
| layer10 | 0.84 | 9.4 % | 0.317 | 89.3 |
| greedy10 | 0.84 | 10 % | 0.321 | 92.4 |
| greedy20 | 0.83 | 20 % | 0.388 | 85.1 |
| greedy30 | 0.83 | 30 % | 0.464 | 92.7 |

- **At the typical corner DistilBERT needs no protection.** Uniform scaling to 0.85 V keeps clean accuracy at 0.258×.
- One step lower (0.84 V) uniform scaling loses 7.2 points. The compiler with B = 10 % recovers it (92.4 %); the per-layer boost with the same budget does not (89.3 %). Protecting the top bit plane works too but costs more (0.341×).
- **INT4:** the compiler with B = 5 % keeps 92.3 % at 0.192×, against 91.9 % at 0.167× for uniform scaling at 0.84 V.

So for DistilBERT at tt the compiler buys safety margin below V<sub>min</sub>, not energy at V<sub>min</sub>. Its value shows up across chips (Section 10.6).

## Accuracy against energy: GPT-2

@fig v2/figs/v2_gpt2_pareto.png | GPT-2 perplexity against relative read energy (median over maps), INT8 and INT4. The dashed line is the clean perplexity. Policies whose every point exceeds four times the clean perplexity are off scale: uniform scaling, MSB in mode H, per-layer boost, SEC-DED and the polarity flag. Faint points are dominated.

| Policy | Format | V<sub>L</sub> | Bits in H | Energy | Perplexity (clean 32.1 / 35.3) |
|---|---|---|---|---|---|
| greedy30 | INT8 | 0.86 | 30 % | 0.485 | 32.5 |
| greedy10 + od | INT8 | 0.86 | 10.1 % | **0.339** | **33.2** |
| greedy10 + od | INT8 | 0.85 | 10.1 % | 0.333 | 34.8 |
| greedy5 + od | INT8 | 0.86 | 5.1 % | 0.303 | 33.5 |
| allL + od | INT8 | 0.86 | 0.2 % | 0.266 | 66.0 |
| greedy10 + od | INT4 | 0.86 | 10.2 % | **0.224** | **36.5** |
| greedy10 + od | INT4 | 0.85 | 10.2 % | 0.219 | 38.6 |

- Every bit-plane policy collapses up to B = 20 %. The greedy compiler alone needs B = 30 % (0.485×).
- Adding the four outlier dimensions of `wte` to mode H (0.2 % of the bits) changes everything: B = 10 % then stays within 1.2 perplexity points of clean at 0.339× for INT8 and 0.224× for INT4. **That is 30 % less energy than the compiler alone at the same quality.**

## Chip population

Thirty chips, each with its own die-to-die shift z<sub>G</sub> ~ N(0, 1) (seeded per map), DistilBERT INT8.

@fig v2/figs/v2_d2d.png | Accuracy of each simulated chip against its die-to-die shift, for three supplies and two policies.

| V<sub>L</sub> | Policy | Median accuracy | 10th percentile | Chips within 1 point of clean |
|---|---|---|---|---|
| 1.00 | allL / greedy10 | 92.3 | 92.3 | 100 % |
| 0.95 | allL / greedy10 | 92.3 | 92.2 / 92.3 | 100 % |
| 0.90 | allL | 92.3 | 92.2 | 97 % (29 of 30) |
| 0.90 | greedy10 | 92.3 | 92.3 | 100 % |

The one failing chip at 0.9 V is the slowest (z<sub>G</sub> = −2.3): 80.4 % with uniform scaling. The compiler with B = 10 % keeps it at 92.2 %.

From the model alone (`v2/ml/checks/final_numbers.py`), the supply needed to reach the tt V<sub>min</sub> error rate (3.2e-4) is:

| Chip | Needed supply |
|---|---|
| z<sub>G</sub> = 0 (typical) | 0.85 V |
| 10th percentile | 0.89 V |
| −3σ | 0.935 V |
| Population mean with per-chip trim | 0.862 V |

Only 47 % of chips reach the target at 0.85 V. A single supply that serves every chip must be set for the −3σ chip (0.935 V). A per-chip trim (test each chip, store its supply code) averages 0.862 V and **saves 16 % of the weight-read energy**.

## ECC and the polarity flag

**SEC-DED (72, 64).** It lowers the BER from 3.2e-4 to 1.7e-5 at 0.85 V, a factor of 19. At 0.84 V it lowers it only from 4.5e-3 to 1.7e-3, a factor of 2.6, because many rows now hold two or more errors (correlation makes this worse). At 0.84 V it lifts DistilBERT from 85.1 % to 92.0 %. GPT-2 still collapses: the harmful flips are single flips that ECC corrects only when they are alone in their row. The cost is 12.5 % more cells and read energy, plus an encoder and a decoder that we did not model.

**Polarity flag.** It lowers the BER by only about 4 %. Weight bit planes hold close to half zeros, so inverting a sub-array barely changes the number of stored 0s. Worse, after inversion, faults become two-way (1 → 0 errors appear). At 0.84 V DistilBERT falls to 63.1 %, below uniform scaling. **The flag gives no V<sub>min</sub> gain for this data.**

## Summary of the numbers

| Question | Answer |
|---|---|
| V<sub>min</sub> at tt, 27 °C | 0.85 V, BER 3.1e-4, read energy 0.258× |
| Model against PEX | −0.6 % mean swing error, 7.7 % worst |
| What tolerates flips | INT8/INT4 weights to 1e-3; FP16 anything fails at 1e-7 to 1e-5 |
| DistilBERT best point | 92.8 % at 0.258× (INT8, uniform 0.85 V); INT4 92.3 % at 0.192× |
| GPT-2 best point | 33.2 at 0.339× (INT8), 36.5 at 0.224× (INT4), with compiler + 4 outlier dims |
| Correlated vs iid | iid is optimistic at the cliff; spread between maps doubles |
| Chip population | per-chip trim saves 16 %; −3σ chip needs 0.935 V |
| ECC | 19× at 0.85 V, 2.6× at 0.84 V |
| Polarity flag | no gain |
| Mode R | 20.6× less leakage at 27 °C, no state lost |

# The GPT-2 investigation

GPT-2 collapsed at a bit error rate of 2.4e-6. DistilBERT shrugs off 3e-4. A factor of 100 in tolerance between two models of similar size needed an explanation. This chapter tells the story of how we found it, because the method is as useful as the answer.

## The symptom

At 0.9 V, INT8, all bits in mode L, half the fault maps sent GPT-2 to the perplexity cap (4.85e8). At 2.4e-6, GPT-2 holds about 124 M × 8 ≈ 1 G bits, so each map has roughly 2400 faulty bits. Most of them must be harmless. A few must be catastrophic.

## Step 1: which tensor?

`v2/ml/checks/gpt2_culprit.py` takes one failing map (map 1 at 0.9 V) and restores one tensor at a time to its clean codes, keeping all other faults. If restoring a tensor brings the perplexity down by more than 10×, that tensor holds the culprit.

@code v2/ml/checks/gpt2_culprit.py:1-24 | restore one tensor at a time in a failing map

Only one tensor passed the test: `transformer.wte.weight`. Restoring it alone brought perplexity from the cap back to **32.1**, the clean value. A second script, `gpt2_tied.py`, counts the MSB hits per tensor type in failing maps, as a cross-check.

## Step 2: why `wte`?

GPT-2 ties `wte` to the output head. The logit of token *t* at every position is

@eq logit<sub>t</sub> = h<sub>final</sub> · wte[t] = Σ<sub>d</sub> h<sub>final</sub>[d] · wte[t, d]

A fault that changes wte[t, d] by Δw changes logit<sub>t</sub> by Δw · h<sub>final</sub>[d] **at every position**.

Two facts make this explosive.

**Fact 1: one-way faults raise weights.** Read faults on our array only turn a stored 0 into a 1 (Chapter 7). In the offset-binary code, 0 → 1 always increases the code. So every fault adds +2<sup>k</sup> · scale to its weight. Nothing averages out: the faults all push the same way.

**Fact 2: the final hidden state has outlier dimensions.** The script averages h<sub>final</sub> over the calibration windows. A handful of the 768 dimensions are huge. Dimension 496 has a mean of **+192**, far above the other dimensions. This is the known "massive activation" behaviour of GPT-2.

Put them together. One MSB flip in wte[t, 496] adds about 128 × scale ≈ +0.59 to the weight. The logit of token *t* rises by 0.59 × 192 ≈ **113**, at every position in every sentence. A logit 113 above the rest takes essentially all the probability. The model now predicts token *t* everywhere, and the negative log-likelihood of every real token explodes.

## Step 3: confirm the mechanism

A mechanism is only a story until it predicts something. The script ranks every faulty `wte` element by its logit shift Δw · mean(h<sub>final</sub>[d]) and undoes only the **five largest**, leaving the other ~2400 faults in place. Perplexity returned to **32.1**. Five flips out of thousands caused the whole collapse.

This also explains three earlier observations:

- Why correlation did not matter for GPT-2 (Section 10.3): one flip is enough, wherever it lands.
- Why ECC did not save GPT-2: the killer flip is a single flip, and ECC fixes it only when it is alone in its row.
- Why the compiler alone needed B = 30 %: it protects whole bit planes. The dangerous bits are only 4 columns of one matrix, so plane-level protection wastes budget on everything else in `wte`.

## Step 4: the fix

Protect exactly the dangerous elements. The `od` experiment:

1. runs the model once on calibration text (training split, never the test windows);
2. finds the K = 4 hidden dimensions with the largest |mean h<sub>final</sub>|;
3. keeps wte[:, d] for those dimensions in mode H, at all bit positions. That is 4 × 50 257 elements, **0.2 % of all stored bits**;
4. runs the compiler as usual for everything else.

@code v2/ml/run_v2.py:301-319 | the outlier-dimension protection

In hardware this is cheap: the embedding is stored so that those 4 columns sit in their own sub-arrays with the H flag. The energy accounting (`od_energy`) moves their bits from mode L to mode H.

With the fix, B = 10 % gives 33.2 at 0.339× (INT8) and 36.5 at 0.224× (INT4). Even with no compiler at all (`allL+od`), GPT-2 stays at 66–73 instead of 4.85e8.

## The general lesson

Two things that are each harmless combine into a failure: one-way faults (a circuit property) and outlier activations in a tied embedding (a model property). An iid, symmetric bit-flip model would have hidden this, because its flips go both ways and average out. **The fault model's physics changed the protection strategy.** A compiler for approximate memory should look at activation statistics, not only at weight-bit sensitivity.

We tested the outlier fix on GPT-2 only. Other models with massive activations (many LLMs have them) should show the same effect, but we did not check.

# Retention mode R

Mode H and mode L are about access energy. Mode R is about idle energy: tensors that sit in memory between uses still leak.

## The idea

Lower the supply of idle sub-arrays to a retention voltage. Raise it back to 1.8 V before an access. The data must survive at the low voltage, and the saving must exceed the cost of switching.

## Does the data survive?

`v2char.py hold` (Chapter 6) iterates the inverter loop at each supply for 4000 MC samples per corner. At **0.4 V no sample lost its state at any corner.** Retention failures start only far below that (see panel (b) of the cell-statistics figure in Chapter 6).

## What does it save?

| Temperature | Leakage per cell at 1.8 V | at 0.4 V | Reduction |
|---|---|---|---|
| 27 °C | 53.0 pW | 2.57 pW | 20.6× |
| 85 °C | 1031 pW | 70.5 pW | 14.6× |

One bit read at 1.8 V costs 161 fJ. That equals 3.0 ms of one cell's 1.8 V leakage at 27 °C, or 0.16 ms at 85 °C. So mode R pays off for tensors that stay idle for more than a few milliseconds, which is typical for large models where each layer is used once per token. Team 1 in the course used this retention mode as their main idea; in our project it is the third mode next to H and L.
