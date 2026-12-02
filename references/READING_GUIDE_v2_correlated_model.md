# v2 correlated bit-fault model: numbers to use, with where they come from

Target: 8T read-decoupled SRAM, sky130, 128 rows x 64 cols, single-ended RBL, per-column sense amp, faults injected into quantized transformer weights.
New PDFs are in `8_v2_correlated_model/`. "p." = printed page; "Sec/Fig" as printed. All numbers below were read from the PDF text unless marked **[UNVERIFIED]**.
Not obtained: Kanj DAC 2006 (ACM, closed; proxy returned HTML), Hsiao 1970 (IEEE-hosted IBM J. R&D, proxy returned no PDF). Use Chen TVLSI for (e); (f) Hsiao items are from memory.

## a) Die-to-die vs within-die variation; spatial correlation (Pang & Nikolic, JSSC 44(5), May 2009, pp. 1655-1663)
- 90 nm test chip; metrics are ring-oscillator (RO) frequency and off-state leakage, NOT Vth directly. Abstract p.1655: WID 3sigma/mean ~ 3.5% of RO freq; D2D 3sigma/median = 15% (over half a wafer; Sec IV p.1658); layout (poly density) shift up to 10%.
  - So D2D : WID ~ 4 : 1 in 3-sigma terms. Use as the ratio of the die-level shift vs within-die random part, not as sigma_Vth.
- Spatial correlation (Sec IV-C, p.1659-1660, Fig. 16, Table I): Pearson correlation of RO frequency between immediate neighbours = 0.4 (vertical gates, horizontal spacing) and 0.25 (horizontal gates, vertical spacing). Depends on gate orientation and spacing direction (step-and-scan litho), not on distance alone. Leakage has much smaller spatial correlation (p.1660).
- Chip = 10x16 tile array; each tile has 12 ROs. Tile pitch/total area text is garbled in extraction **[UNVERIFIED]**; neighbour spacing is likely ~0.1 mm, far larger than one 128x64 macro (~100-200 um in sky130). Implication: within a single small macro the *lithographic* correlation is weak; a die-level offset (D2D) plus an optional smooth gradient is the defensible structure. Correlation length vs distance for sub-mm range is NOT given.
- Spatial correlation is the justification for a per-die shift + weak neighbour correlation, not for strong column clustering.

## b) DRV distribution and retention failures (Qin et al., ISQED 2004; 0.13 um, 4 KB SRAM)
- Sec 2, Eq. (1) and text: when VDD < DRV the cross-coupled inverters "flip to the biased state determined by the deteriorated VTC", i.e. the cell loses data toward its mismatch-preferred state.
- DRV with perfectly matched cell = 77 mV (SPICE 78); with 3-sigma Vth and L variation = 169 mV (SPICE 170) (Sec 2, before Fig. 3).
- Measured (Sec 4.1, Fig. 8): 50 cells, DRV 80 to 250 mV, mean 170 mV, "approximately normal". Fig. 7: two cells, DRV = 190 mV storing "1" vs 180 mV storing "0" (state-dependent DRV, so the preferred state differs per cell).
- Temperature: +0.169 mV/C (Sec 2); 27 C -> 100 C adds ~12 mV; measured 183 mV at 100 C vs 181 mV predicted (Sec 4.1, Fig. 9 note ~13 mV).
- Guard band 100 mV above DRV gives SNM ~60 mV, 55 mV worst case with 20 mV supply ripple (Sec 3).
- Use: per-cell DRV ~ N(170, sigma ~ 30 mV) **[sigma inferred from 80-250 mV range ~ +/-3 sigma; not stated]**; retention fault at VDD < DRV_cell, flips to the cell's preferred state (so error is polarity-biased per cell, persistent).
- MATIC (DATE 2018, Sec II-A/B, p.2-3) agrees for read failures: a cell flipped by a low-voltage read goes to its "preferred state", stays there on repeated reads; random in space, stable in value (static bias from mismatch).

## c) Read-bitline leakage and data dependence
- Verma & Chandrakasan, JSSC 43(1) 2008, pp.141-149 (65 nm, 8T, 256 rows x 128 cols per block):
  - Sec II-C p.143, Fig. 4: aggregate leakage of unaccessed cells depends on stored data; worst when the leaking devices see a large voltage drop; at low VDD it exceeds the weak-cell Ion (assuming 256 cells/BL) so the two states become indistinguishable.
  - Sec III-A pp.143-144, Fig. 6-7: single-ended 8T RDBL is pulled low by leakage of unaccessed read buffers regardless of the accessed cell's state; with only 64 cells/RDBL the conventional case already fails (Fig. 6a). Fix: pull the unaccessed read-buffer feet up (footer, boosted ~2x VDD, Fig. 8, >500x drive) -> RDBL stays high even with 256 cells; residual droop is gate/junction leakage.
  - Sec IV-B pp.146-147, Fig. 16, 18: sense-amp offsets are local, "nondeterministic and uncorrelated" per amp; two redundant amps cut sense-error probability ~5x at 60 mV input swing, >10x for larger redundancy at 50 mV. Chip: full R/W to 350 mV, retention to 300 mV, leakage 2.2 uW at 350 mV (Sec V-A, Fig. 20; 0/27/75 C curves).
- Calhoun & Chandrakasan, JSSC 42(3) 2007, pp.680-688 (65 nm 10T): Sec III-A pp.683-684, Fig. 8: 6T-type cell allows at most 16 cells per BL at 300 mV; 10T allows 256 over 0-100 C. Bitline "1" droops at low temperature because sub-Vt leakage falls below the (nearly T-independent) gate leakage into unaccessed cells; bit errors in 1% of bits at 300 mV (p.686, Sec V).
- Kim, Liu, Keane, Kim, JSSC 43(2) 2008, pp.518-529 (130 nm 10T): Sec II-D pp.522-523, Fig. 7-9: data-dependent leakage -> worst case for reading "1" is a column whose unselected cells all leak toward the opposite level (and vice versa for "0"); RBL(1) can end up below RBL(0). Prior design limit "256 cells at 0.3 V" falls to **16 cells at 0.2 V** (their simulation). Their data-independent cell gives 130 mV RBL swing at 0.2 V with 1k cells/BL. Temperature: only the VGND replica is measured 27-80 C (Fig. 15); no RBL-vs-T curve for the conventional cell.
- Take-away for 128 cells/BL at sky130 (not stated in papers): leakage margin shrinks with VDD, worst-case pattern is all-same-data-in-column (opposite to the read value), and failures are therefore column-correlated and data-dependent. Model RBL error as P(read_value | column data statistics, VDD, T), per column.

## d) Measured spatial structure of low-voltage faults
- Stutz et al., TPAMI 2022 (Sec 3.1 p.3635, Fig. 3): 64x128-bit segments of two chips, two voltages. Chip 1 ~ random/independent; chip 2 "bit errors distributed along columns" and (Sec 6, Table 6 caption) "strongly aligned along columns and biased towards 0-to-1 flips". Errors at higher V are a subset of errors at lower V (persistent, nested). Cell failure is per-cell vulnerability from process variation.
- Chandramoorthy HPCA 2019 (14 nm, Sec 5.1 pp.153-154): fault inclusion across voltages; faulty cell flips with p = 0.5; 100 Monte Carlo maps; BER 0.014 at 0.44 V. No column structure modelled.
- Yang & Murmann ISCAS 2018 (28 nm MSBNN, Fig. 2-3, Sec III-A): 10 chips, Vmin cut-off from 0.63 V to 0.8 V; "spatial errors roughly uniformly distributed", temporal variation small; one chip is an outlier with much worse accuracy.
- Yang & Murmann ISQED 2017 (28 nm FD-SOI, 8 KB, Fig. 3-4, Sec 4.2): 3 chips from the same wafer, different Vmin (retention spec 0.55 V) and BER curves; errors modelled as uniform; BER from ~1e-8 at 0.56 V up to ~1e-3 near 0.46 V (read from Fig. 5 image labels, approximate).
- Salami et al., MICRO 2018 (FPGA BRAM, folder 3, Sec III pp.727-728): 99.9% of faults are 1->0; fault rate proportional to number of '1's (all-ones pattern ~2x 0xAAAA, all-zero almost none); location and rate stable over 100 reads; 38.9% of BRAMs never fault, 88.6% "low-vulnerable" (avg 0.02%), max 2.84% in one BRAM at Vcrash 0.54 V (VC707); two same-model boards have very different fault maps (D2D); rate falls >3x when T rises 50->80 C.
- Ganapathy et al., DAC 2015 (28 nm FD-SOI, Sec 2 + Fig. 2): fault count/location persistent after fabrication; fault inclusion across VDD; yield = (1-Pcell)^M, ~0 for 16 KB at 0.73 V; fault maps modelled i.i.d. (binomial Eq. 4), Pcell = 1e-3 for the 16 KB case.
- MATIC (above): failures static, polarity fixed per cell.
- Net: three robust facts = persistent, nested across voltage, polarity-biased per cell. Column alignment is observed on some chips (Stutz chip 2), not quantified beyond the figure. No paper here gives a column-vs-row cluster statistic **[UNVERIFIED / not available]**.

## e) Mean-shift / mixture importance sampling recipe (Chen et al., TVLSI 18(11) 2010, Sec III-D pp.1593-1594, Fig. 4-6; Kanj DAC 2006 not available)
1. Model each Vth (and L) as independent Gaussian; failure = metric (SNM, write margin, read current) crosses threshold.
2. Pick a sampling PDF (SPDF) per transistor: same sigma, mean shifted toward the failure region by the sampled value plus a fixed offset (shift magnitude garbled in extraction **[UNVERIFIED]**).
3. Draw n samples from the SPDF, run SPICE/surrogate, indicator I_fail.
4. Weight each sample w = PDF(x)/SPDF(x); estimate P_fail = (1/n) sum w*I_fail.
5. Shift too small -> few failures, no variance reduction; too large -> tiny weights, inaccurate (Fig. 5). Tune on a 6T cell.
6. Converges with ~20,000 samples (Fig. 6); plain MC would need >=1e7-1e8, "50 million times faster". Kanj's mixture version samples a mix of the natural PDF and the shifted PDF (defensive mixture) so no sample region is missed **[from memory]**.
7. Target for 99% yield on 8 KB: Pcell about 1.5e-7 (computed: 1-0.99^(1/65536)); the paper's own value is garbled.

## f) SEC-DED and bit interleaving
- (39,32): 7 check bits, 21.9% overhead, ~13 gate delays added to read access (Ganapathy Sec 2, Fig. 1, ref [17]); P-ECC example H(22,16) = 6 check bits.
- (72,64): 8 check bits = 12.5% overhead; Hsiao odd-weight-column construction gives uniform column weights, fewer XOR gates, faster decode than classic Hamming-extended code **[UNVERIFIED: Hsiao PDF not obtained; standard textbook values]**.
- SEC-DED corrects 1 and detects 2 errors per word. Persistent column-aligned faults or cluster faults put several errors in one word if one word spans adjacent cells. Bit interleaving (Chang et al., JSSC 44(2) 2009, Sec III p.652, folder 2): multiple-bit errors in adjacent cells become single-bit errors in several different logical words so conventional ECC works. Note for 8T: read-decoupled cell makes interleaving cheap because unselected columns see no read-disturb (their Sec III; the 6T alternative needs write-after-read).
- Ganapathy: ECC/redundancy overhead is large; their bit-shuffling alternative uses a 5-bit-per-row fault-map LUT to move faulty cells under LSBs, with up to 83% read power saving vs ECC (abstract).

## g) Energy numbers (Horowitz, ISSCC 2014 pp.10-14, Fig. 1.1.9, 45 nm 0.9 V; read from the figure image)
| Op | Energy |
|---|---|
| 8-bit int add | 0.03 pJ |
| 32-bit int add | 0.1 pJ |
| 8-bit int mult / 32-bit mult | 0.2 pJ / 3.1 pJ |
| 8 KB SRAM read (64-bit) | 10 pJ |
| 32 KB / 1 MB cache (64-bit) | 20 pJ / 100 pJ |
| DRAM access | 1.3 - 2.6 nJ (text p.14: 1-2 nJ, "orders of magnitude" above a ~10 pJ cache access) |
- 64-bit access: per bit 8KB SRAM ~0.16 pJ/bit; DRAM I/O alone >20 pJ/bit (text).
- These are 45 nm; scale or mark as ratios (SRAM:DRAM ~ 1:130-260, add:SRAM ~ 1:100) for sky130.

## Ten numbers to carry forward
1. WID 3sigma/mean ~3.5% vs D2D 3sigma/median 15% of RO frequency (Pang, abstract).
2. Neighbour spatial correlation 0.4 / 0.25 depending on orientation (Pang Table I); leakage far less correlated.
3. DRV: mean 170 mV, range 80-250 mV, approx normal; ideal 77 mV (Qin Fig. 8).
4. DRV temperature coefficient 0.169 mV/C; state "1" vs "0" DRV 190 vs 180 mV (Qin).
5. 99.9% of undervolt faults are 1->0; rate proportional to number of ones (Salami).
6. Faults persistent in value and location, nested across voltage; flip prob p=0.5 for a faulty cell (Chandramoorthy, Stutz, Ganapathy, MATIC).
7. Cells per bitline: 6T-type 16 at 0.2-0.3 V, 256 at 0.3 V for 10T (Calhoun), 8T needs footer assist (Verma); data-dependent leakage worst when all unselected cells hold the opposite value.
8. Chip-to-chip Vmin spread 0.63-0.8 V over 10 chips (Yang ISCAS 2018); 3 chips same wafer differ (Yang ISQED 2017).
9. SEC-DED (39,32) = 7 bits (21.9%), (72,64) = 8 bits (12.5%); interleave to turn column clusters into single-bit errors per word.
10. Horowitz 45 nm: 8KB SRAM read 10 pJ/64b, DRAM 1.3-2.6 nJ, 32b add 0.1 pJ.
