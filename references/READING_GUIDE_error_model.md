# Building the SRAM bit-error model: what to read

Goal: a model that turns (bitcell type, supply voltage, cell sizing/density, temperature) into a per-bit flip
probability, plus an energy number, and feeds a fault injector for a quantized transformer.

Page numbers: "p." = printed page where I verified it (Mukhopadhyay, Chandramoorthy, Stutz); "PDF p." = page of the file
(use this for everything else). New PDFs are in `5_sram_failure_models/` and `6_dnn_bit_error_models/`.
Kanj et al., "Mixture importance sampling" (DAC 2006) could not be fetched through the proxy; Chen (2009) and
Singhee (2009) cover the same ground.

## The model has three layers. Read in this order.

### Layer 1: circuit level, P_fail(cell, Vdd, sizing)
1. **Mukhopadhyay, Mahmoodi, Roy, TCAD 2005** (the core paper, 22 pages)
   - Sec. II, pp. 1861-1863: what read / write / access-time / hold failure mean (PDF 2-4).
   - Sec. III, pp. 1863-1867 (PDF 5-9): the analytic model. Eq. (2) sigma_Vt scales as 1/sqrt(W*L), so smaller cell means more failures;
     Eq. (3)-(4) mean/sigma of a function of Gaussian Vt's and P[y > Y0]; Eq. (9)-(12) read failure; Eq. (13) write failure;
     Eq. (24) total P_F with joint-event terms; Eq. (25) column/memory failure with redundancy.
   - Sec. V-A, p. 1870 (PDF 12): P_F vs Vdd and temperature. Sec. V-B (PDF 12-13): P_F vs transistor size.
   - Sec. VI-C, p. 1874 (PDF 16): area estimate of the array. This is your density link.
   - Skip Sec. IV (long-channel equations) on a first pass.
2. **Singhee and Rutenbar, Statistical Blockade, TCAD 2009**, Sec. II only (PDF 3-4): array yield vs cell yield,
   Eq. (6) P_f,arr = 1 - (1 - P_f,cell)^N, and redundancy. Sec. III-IV only if you need rare-event Monte Carlo.
3. **Chen, Sylvester, Blaauw, Mudge, TVLSI 2009**, Sec. II, III-D, IV (PDF 2, 4-8): importance sampling by shifting the Vt PDFs, and
   Vdd-vs-yield results for 6T vs 8T. Notes an 8T cell is over 33% larger than a differential 6T.
4. **Kulkarni and Roy, TVLSI 2011** (folder 2, already downloaded), PDF 4-7: Monte Carlo read / hold failure vs Vdd for iso-area
   6T, Schmitt-trigger, 8T and 10T cells (Figs. 9-10). Closest thing to "8T vs 10T failure vs Vdd".
5. **Calhoun and Chandrakasan, JSSC 2006**, Sec. II-A and II-C (PDF 2-4): closed-form SNM vs Vdd in sub-threshold and
   sigma(SNM) from random doping. Fastest way to a hand-derived P_fail = P(SNM < 0).
6. **Bhavnagarwala et al., JSSC 2001**, Sec. III-IV (PDF 6-8): distribution of SNM and projections vs scaling.
   **Seevinck 1987**: only for the SNM definition (PDF 1-3).
7. **Agarwal and Nassif, TVLSI 2007**, Sec. III-VII (PDF 5-11): separate read-stability, write and access-time failure models;
   shows the write-failure tail is not Gaussian (Fig. 20), a caution for Mukhopadhyay's Gaussian assumption.
8. **Qazi, Sinangil, Chandrakasan, IEEE D&T 2010**: read once end to end (12 pages) for the low-voltage SRAM overview; I only skimmed it.

### Layer 2: from P_fail to a fault map for the DNN
1. **Chandramoorthy et al., HPCA 2019** (best template, IBM, 14 nm chip):
   - Sec. 2, pp. 148-149 (PDF 12-13): measured SRAM bit error rate vs voltage and DNN accuracy vs BER; weights are far more sensitive than
     inputs at the same BER (0.014 at 0.44 V: 1% vs 44% accuracy drop).
   - Sec. 5.1, pp. 153-154 (PDF 71-72): the recipe. Fit F(v) to measured failure rate with an exponential; give every bitcell a
     normally distributed vulnerability; cell is faulty at v if its random value exceeds the point where P = F(v); fault maps are nested
     (faulty at v1 stays faulty at lower v2); a faulty cell flips with probability p = 0.5; average accuracy over 100 Monte Carlo fault maps.
   - Sec. 5.2, pp. 154 (PDF 72): energy model, Eq. (2)-(7): dynamic = accesses x E_SRAM(V) + MACs x E_PE, plus leakage; SRAM energy from Spectre.
2. **Stutz et al., TPAMI 2022**:
   - Sec. 3.1, p. 3635 (PDF 4): the "random bit error model": one probability p for all bits, persistent across voltage. Fig. 3 shows
     measured chip patterns (also column-aligned ones).
   - Sec. 4.1, pp. 3637-3638 (PDF 6-7): Eq. (4) fixed-point quantizer; why MSB flips cost half the range; asymmetric per-layer
     quantization with rounding is more robust. Read this before writing your INT8/INT4 injector.
   - Sec. 4.2-4.3 (PDF 7-8): weight clipping and RandBET if you later want training-time hardening.
3. **Denkinger et al., IEEE D&T 2019**, "Methodology" (PDF 3-4, printed pp. 86-87): Table 1 gives BER vs voltage for a commercial 40 nm 6T SRAM;
   error masks per die; accuracy-energy-yield analysis over hundreds of dies. Closest to your accuracy-vs-energy curve.
4. **Yang et al., ISCAS 2018** (5 pages), PDF 2-3: silicon-measured P_error vs V_MEM on 10 chips (Vmin spread 0.63-0.8 V); CIFAR-10 accuracy vs V_MEM;
   Sec. III-C weights vs activations.
5. **Kim et al., TCAS-I 2018 (MATIC)**, Sec. III and VI-C (PDF 3-4, 9): bit-failure polarity bias (stuck-at asymmetry). Also **Salami et al., MICRO 2018**
   (folder 3): most undervolting faults are 1->0, fault rate rises exponentially below Vmin, faults are static per location. Use these if
   you want asymmetric flips instead of Stutz's symmetric ones.
6. **Minerva, ISCA 2016**, Sec. 8 (folder 3): SPICE Monte Carlo (10,000 samples) per voltage step; word masking vs bit masking mitigation.

### Layer 3: where 8T/10T enters
- **Hybrid 6T/8T, Chang, Mohapatra, Roy, TCSVT 2011** (folder 2), PDF 2-5: P_F = P(RF) + P(WF) with 30,000-sample Monte Carlo at 65 nm;
  8T read failure about 1000x lower than 6T at 600 mV but write failure dominates; 8T cell is 0.832 um^2 vs 0.64 um^2 (about 30% larger);
  then per-bit-position error injection (MSB in 8T, LSB in 6T) and the quality-per-area metric (HMM). This is the structure of your dual-mode idea.

## Suggested minimal model for your first implementation
P_bit(cell, V) = P_F from a Monte Carlo SPICE sweep of the cell (or Mukhopadhyay/Calhoun closed form), fitted to exp(a - b*V) below Vmin;
nested random fault map per Chandramoorthy; flip probability 0.5 per faulty cell (or 1->0 bias per Salami); quantizer per Stutz Eq. (4);
energy per access from SPICE; area from the cell layout. Critical data goes to the 8T/10T mode (P_bit about 0 at the chosen V), non-critical
to the dense mode.

## Not verified
I read the sections cited for Mukhopadhyay, Chandramoorthy, Stutz and Denkinger closely. For Chen, Kulkarni, Calhoun, Bhavnagarwala,
Agarwal-Nassif, Yang and Kim I checked headings and keyword hits, not every equation. I only skimmed Qazi and did not read Ponzina (E2CNNs)
beyond its abstract-level match. Equation numbers for the Mukhopadhyay paper come from the text extract; confirm them against the PDF.
