# The post-layout correlated fault model

The fault model answers one question: *given the supply, the stored data and the random state of the chip, which bits read back wrong?* `v2/model/build_model.py` builds it from the characterisation data and writes `v2/fault_model_v2.json`. The injector (Chapter 8) evaluates it on the GPU for every stored bit.

## Four levels of variation

@@html
<div class="diagram"><svg viewBox="0 0 900 250" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI,Arial" font-size="13">
<g stroke="#12352F" stroke-width="1.5">
<rect x="10" y="20" width="200" height="200" rx="10" fill="#eaf2ef"/>
<rect x="240" y="20" width="200" height="200" rx="10" fill="#dff0ea"/>
<rect x="470" y="20" width="200" height="200" rx="10" fill="#fdf0ea"/>
<rect x="700" y="20" width="190" height="200" rx="10" fill="#fff6dd"/>
</g>
<g text-anchor="middle" fill="#1f2328">
<text x="110" y="48" font-weight="700" font-size="15">Chip</text>
<text x="110" y="74">die-to-die shift z<tspan baseline-shift="sub" font-size="10">G</tspan> ~ N(0,1)</text>
<text x="110" y="96">ss = −3, tt = 0, ff = +3</text>
<text x="110" y="118">all parameters</text><text x="110" y="136">interpolated in z<tspan baseline-shift="sub" font-size="10">G</tspan></text>
<text x="110" y="196" fill="#59636e">one draw per chip</text>
<text x="340" y="48" font-weight="700" font-size="15">Sub-array</text>
<text x="340" y="74">systematic V<tspan baseline-shift="sub" font-size="10">th</tspan> shift</text>
<text x="340" y="96">σ<tspan baseline-shift="sub" font-size="10">SYS</tspan> = 4 mV</text>
<text x="340" y="118">(Pang &amp; Nikolic scale)</text>
<text x="340" y="196" fill="#59636e">one draw per 8192 bits</text>
<text x="570" y="48" font-weight="700" font-size="15">Column</text>
<text x="570" y="74">SA offset o<tspan baseline-shift="sub" font-size="10">col</tspan></text>
<text x="570" y="96">σ<tspan baseline-shift="sub" font-size="10">SA</tspan> = 18 mV (Pelgrom)</text>
<text x="570" y="118">+ leakage L<tspan baseline-shift="sub" font-size="10">col</tspan> of the</text>
<text x="570" y="136">other 127 cells (data)</text>
<text x="570" y="196" fill="#59636e">one draw per 128 cells</text>
<text x="795" y="48" font-weight="700" font-size="15">Cell</text>
<text x="795" y="74">read current I<tspan baseline-shift="sub" font-size="10">cell</tspan></text>
<text x="795" y="96">(MC + IS quantile table)</text>
<text x="795" y="118">write time t<tspan baseline-shift="sub" font-size="10">w</tspan></text>
<text x="795" y="140">retention check</text>
<text x="795" y="196" fill="#59636e">one draw per bit</text>
</g>
<g fill="#59636e" font-size="22"><text x="217" y="128">⊃</text><text x="447" y="128">⊃</text><text x="677" y="128">⊃</text></g>
</svg></div>
@@end

Each level draws its own random numbers. Every cell inside a level shares that level's draw. This produces **correlated** faults: a slow chip, a weak sub-array or a column with a bad sense-amplifier offset fails more often in all its cells. An independent (iid) model would spread the same number of errors evenly.

## The read decision

### The equation

RBL starts at V<sub>DD</sub>. RWL turns on for the sense time t<sub>s</sub>. The cell current plus the column leakage discharge C<sub>RBL</sub>. The single-ended sense amplifier fires and reads **0** if RBL fell by more than its reference plus its offset:

@eq read 0 ⇔ (I<sub>cell</sub> + L<sub>col</sub>) · t<sub>s</sub> / C<sub>RBL</sub> &gt; ΔV<sub>REF</sub> + o<sub>col</sub>,  ΔV<sub>REF</sub> = 100 mV

with

- I<sub>cell</sub> = I<sub>on</sub> of this cell if it stores Q = 0, or the tiny I<sub>self</sub> if it stores Q = 1;
- L<sub>col</sub> = n<sub>0</sub> · I<sub>l0</sub> + n<sub>1</sub> · I<sub>l1</sub>, from the data of the other 127 cells of the column;
- o<sub>col</sub> ~ N(0, 18 mV), one value per column;
- C<sub>RBL</sub>(V), from the PEX column (140–152 fF).

A stored 0 fails when the cell is too weak: it reads as 1. A stored 1 would fail only if I<sub>self</sub> + L<sub>col</sub> could discharge 100 mV. That never happens at these supplies. So **read faults are one-way: 0 → 1.**

@@html
<div class="diagram"><svg viewBox="0 0 760 290" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI,Arial" font-size="13">
<g stroke="#59636e" stroke-width="1.3" fill="none"><path d="M70,20V250H730"/></g>
<text x="20" y="44" fill="#1f2328">V<tspan baseline-shift="sub" font-size="10">DD</tspan></text>
<path d="M70,40H730" stroke="#d8dee4" stroke-dasharray="4 4"/>
<path d="M70,110H730" stroke="#E2582D" stroke-dasharray="6 4" stroke-width="1.5"/>
<text x="560" y="104" fill="#E2582D">V<tspan baseline-shift="sub" font-size="10">DD</tspan> − ΔV<tspan baseline-shift="sub" font-size="10">REF</tspan> − o<tspan baseline-shift="sub" font-size="10">col</tspan></text>
<path d="M120,40L460,180" stroke="#257de0" stroke-width="2.4" fill="none"/>
<path d="M120,40L460,95" stroke="#f2a600" stroke-width="2.4" fill="none"/>
<path d="M120,40L460,42" stroke="#00b894" stroke-width="2.4" fill="none"/>
<path d="M460,30V250" stroke="#1f2328" stroke-width="1.4"/>
<text x="430" y="270">t<tspan baseline-shift="sub" font-size="10">s</tspan> = min(4 ns, t<tspan baseline-shift="sub" font-size="10">replica</tspan>)</text>
<text x="112" y="270">RWL on</text><text x="700" y="270">time</text>
<text x="470" y="185" fill="#257de0">nominal stored 0 → reads 0 ✓</text>
<text x="470" y="88" fill="#b07800">weak stored 0 → reads 1 ✗</text>
<text x="470" y="52" fill="#008a6a">stored 1 (leakage only) → reads 1 ✓</text>
<text x="18" y="160" fill="#59636e" transform="rotate(-90 18 160)">RBL voltage</text>
</svg></div>
@@end

### Replica timing

The sense time follows the supply. A replica column on the same die fires the sense amplifier when a nominal cell has developed **twice** the reference, 2ΔV<sub>REF</sub> = 200 mV. The clock caps it at 4 ns (a 100 MHz clock, with the rest of the cycle for decoding and precharge):

@eq t<sub>nom</sub> = 2 · ΔV<sub>REF</sub> · C<sub>RBL</sub> / I<sub>nom</sub>(V),  t<sub>s</sub> = min(4 ns, t<sub>nom</sub>)

While the replica sets t<sub>s</sub>, a cell fails only if its current is below about half of nominal (minus the offset). That is a deep-tail event, so the bit error rate is low. Once V<sub>DD</sub> falls far enough that t<sub>nom</sub> exceeds 4 ns, the window stops growing. Even the nominal cell then develops less than 200 mV, and the failure threshold climbs into the body of the distribution. This is why the BER curve has a **cliff** between 0.85 V and 0.8 V.

A replica on the same die tracks its own chip: a slow chip has a slow replica and gets a longer t<sub>s</sub>, until it hits the 4 ns cap. The model computes t<sub>s</sub> per chip in `params_at`.

### The quantile table

I<sub>cell</sub> for a stored 0 comes from a table, not a formula. Each cell draws a standard normal z<sub>r</sub>. The table maps z<sub>r</sub> to ln I<sub>on</sub>:

- For z<sub>r</sub> ≥ −2.5: the empirical quantiles of the 4000 plain MC samples.
- For z<sub>r</sub> < −2.5, where the IS samples cover it: the weighted empirical CDF of the 8000 importance samples.
- Beyond the IS coverage: a straight-line extrapolation with the slope of the last covered 1σ.
- Finally a running maximum, so the table is monotone.

@code v2/model/build_model.py::qtable | ln I_on at the standard-normal quantiles: MC body, IS tail, linear extrapolation

The grid runs from z = −8 to +4 in 97 points. The injector interpolates it on the GPU (`_interp` in Chapter 8). A Gaussian draw passed through this table reproduces the heavy lower tail exactly.

### Sub-array shift

The systematic sub-array term shifts the V<sub>th</sub> of both read devices by s ~ N(0, 4 mV). The model needs to know how much that changes ln I<sub>on</sub>. `build()` regresses ln I<sub>on</sub> on the RPD and RAX `delvto` values of the MC samples and sums the two slopes:

@eq ln I<sub>cell</sub> = Q(z<sub>r</sub>) + (∂ln I / ∂V<sub>th</sub>) · s<sub>arr</sub>

### Die-to-die shift

The ss and ff corners are taken as z<sub>G</sub> = −3 and +3. For any z<sub>G</sub>, `params_at` interpolates every parameter (quantile table, leakage, write fit) linearly between the corners. A chip with z<sub>G</sub> = −2.3 therefore behaves like a point 77 % of the way from tt to ss.

@code v2/model/build_model.py::params_at | parameters of one chip at one supply: interpolation in z_G, replica timing, write failure probability

## Write and retention

**Write.** The write word line pulse is fixed at T<sub>W</sub> = 4 ns. The model fits the upper tail of ln t<sub>w</sub> with a Gaussian whose mean is the median and whose σ is (q<sub>99</sub> − q<sub>50</sub>)/2.326. A cell with t<sub>w</sub> > T<sub>W</sub> keeps its old content, which the injector draws at random. The write is so fast (Chapter 5) that write failures do not matter at 0.8 V and above. They stay in the model for completeness.

**Retention.** Only mode R lowers the supply of idle cells. A cell whose hold SNM is negative at the retention supply flips to its mismatch-preferred state. Chapter 12 shows that this never happens at 0.4 V.

## The energy model

The energy per bit read at supply V has three parts, all per 64-bit row of one sub-array and then divided by 64:

@eq E<sub>RBL</sub> = ½ · 64 · C<sub>RBL</sub> · V · ΔV<sub>swing</sub>,  ΔV<sub>swing</sub> = min(2ΔV<sub>REF</sub>, I<sub>nom</sub> t<sub>s</sub> / C<sub>RBL</sub>)
@eq E<sub>RWL</sub> = 64 · C<sub>RWL,cell</sub> · V<sup>2</sup>,  C<sub>RWL,cell</sub> = 2.35 fF (PEX wire 1.28 fF + RAX gate ≈ 1.07 fF)
@eq E<sub>periph</sub> = 8.2 pJ · (V / 1.8)<sup>2</sup>

The factor ½ assumes random data: half the columns discharge. The periphery number comes from the OpenRAM 1 KB macro `.lib` (9.59 pJ per access) minus its array part, scaled with V². We did not lay out a periphery, so this is the weakest part of the energy model. All energies in this book are relative to INT8 reads with every bit at 1.8 V.

The swing cap explains the kink in the energy curve near 0.85 V. Above it, the replica gives a 200 mV swing. Below it, the 4 ns cap shrinks the swing, so the bitline energy falls faster than V².

@code v2/model/build_model.py:131-142 | energy per bit read

## The marginal model for the iid comparison

To compare correlated against independent faults at the **same** mean error rate, the model also computes per-bit marginal probabilities. `marginal()` integrates the read decision over the SA offset and the sub-array shift with Gauss–Hermite quadrature, for random data:

- p<sub>0</sub> = P(stored 0 reads 1),
- p<sub>1</sub> = P(stored 1 reads 0) (zero in practice),
- p<sub>w</sub> = P(write fails).

The iid injector then flips each bit independently with these probabilities. The measured bit error rates of the two models agree, which the results tables confirm.

## Validation against the PEX column

The analytic swing (I<sub>acc</sub> + ΣI<sub>leak</sub>) · t / C<sub>RBL</sub> was compared with the transient of the 128-cell extracted column with mismatch on all cells: 60 points at four supplies.

@fig v2/figs/v2_validation.png {620px} | RBL swing from the analytic model against the PEX column transient. Colours are supplies; the fitted C<sub>RBL</sub> is in the legend. The grey line is y = x.

- Mean error of the read-0 swing: **−0.6 %**. Largest error: 7.7 % (at 1.8 V, where the swing is large and the current is no longer constant).
- Read-1 droop: below 1 mV in the PEX column, mostly RWL coupling. The model gives below 0.01 mV. Both are negligible.

So the simple constant-current model is good enough in the region that matters (0.8–1.0 V).

## Bit error rate and energy against supply

@fig v2/figs/v2_fault_model.png | Left: bit error rate for random data against array supply, for four corner/temperature pairs. Right: read energy per bit relative to 1.8 V.

| V<sub>L</sub> (V) | t<sub>s</sub> (ns) | E/bit (rel.) | BER tt 27 °C | BER ss 27 °C | BER ff 27 °C | BER tt 85 °C |
|---|---|---|---|---|---|---|
| 0.75 | 4.00 | 0.161 | 5.0e-1 | 7.8e-1 | 5.3e-2 | 4.6e-1 |
| 0.80 | 4.00 | 0.201 | 3.3e-1 | 5.0e-1 | 9.7e-6 | 2.4e-2 |
| 0.85 | 4.00 | 0.258 | 3.1e-4 | 4.8e-1 | 1.9e-6 | 2.3e-6 |
| 0.90 | 2.68 | 0.295 | 2.3e-6 | 7.2e-2 | 5.4e-7 | 7.8e-7 |
| 0.95 | 1.73 | 0.323 | 7.2e-7 | 2.8e-6 | 2.1e-7 | 2.9e-7 |
| 1.00 | 1.19 | 0.352 | 2.7e-7 | 9.6e-7 | 9.9e-8 | 1.5e-7 |
| 1.20 | 0.44 | 0.484 | 3.5e-8 | 6.1e-8 | 2.4e-8 | 3.1e-8 |
| 1.80 | 0.11 | 1.000 | 1.1e-8 | 1.4e-8 | 9.3e-9 | 1.1e-8 |

How to read it:

- At tt and 27 °C, **V<sub>min</sub> ≈ 0.85 V** with BER 3.1e-4 at 0.258× the energy. One step lower, 0.8 V, is past the cliff.
- The ss corner needs about 0.1 V more. This is why per-chip supply trim matters (Chapter 10).
- Hot (85 °C) is **better** than cold here. The read current of the stack rises with temperature at these supplies (the threshold voltage falls faster than mobility), so the tt 85 °C curve sits left of tt 27 °C.
- The floor near 1e-8 at high supply comes from the extreme tail of the quantile table and the SA offset. It is a model floor, far below anything the networks notice.

## The model file

`v2/fault_model_v2.json` holds, for every configuration (corner_temperature): the quantile table per supply, the mean and σ of ln I<sub>on</sub>, the sensitivity ∂ln I/∂V<sub>th</sub>, I<sub>self</sub>, I<sub>l0</sub>, I<sub>l1</sub>, the write fit, the hold data, the leakage, and the marginal probabilities. It also stores the supply grid, t<sub>s</sub>, C<sub>RBL</sub> and the energy per bit. Run `python v2/model/build_model.py` to rebuild it; it prints the BER table above.

# The GPU fault injector

`v2/ml/sramfault2.py` applies the fault model to the weight codes of a network on the GPU. It is the bridge between the circuit and the neural network.

## How the weights sit in memory

@@html
<div class="diagram"><svg viewBox="0 0 920 270" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI,Arial" font-size="13">
<defs><marker id="ar2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#59636e"/></marker></defs>
<text x="20" y="28" font-weight="700">One tensor (flattened INT8 codes)</text>
<g stroke="#12352F">
<rect x="20" y="40" width="240" height="30" fill="#eaf2ef"/><rect x="260" y="40" width="240" height="30" fill="#dff0ea"/><rect x="500" y="40" width="120" height="30" fill="#eaf2ef"/>
</g>
<text x="80" y="60">weights 0 … 8191</text><text x="315" y="60">weights 8192 … 16383</text><text x="540" y="60">…</text>
<text x="20" y="110" font-weight="700">Bit planes</text>
<g stroke="#12352F" fill="#fdf0ea">
<rect x="20" y="120" width="60" height="26"/><rect x="85" y="120" width="60" height="26"/><rect x="150" y="120" width="60" height="26"/><rect x="215" y="120" width="60" height="26" fill="#fff6dd"/>
</g>
<text x="34" y="138">bit 0</text><text x="99" y="138">bit 1</text><text x="160" y="138">  …</text><text x="229" y="138">bit 7</text>
<path d="M140,72V116" stroke="#59636e" marker-end="url(#ar2)"/>
<g stroke="#12352F" fill="#fff"><rect x="660" y="30" width="240" height="200"/></g>
<g stroke="#d8dee4">
<path d="M660,55H900M660,80H900M660,105H900M660,130H900M660,155H900M660,180H900M660,205H900"/>
<path d="M690,30V230M720,30V230M750,30V230M780,30V230M810,30V230M840,30V230M870,30V230"/>
</g>
<rect x="780" y="30" width="30" height="200" fill="#257de0" opacity="0.18"/>
<text x="700" y="250">sub-array: 128 rows × 64 columns</text>
<text x="785" y="22" font-size="11" fill="#257de0">column (one SA)</text>
<path d="M278,133Q470,133 655,130" stroke="#59636e" marker-end="url(#ar2)" fill="none"/>
<text x="330" y="175">weight i, bit b of tensor t is stored in</text>
<text x="330" y="196">sub-array i // 8192, row (i mod 8192) // 64, column i mod 64</text>
<text x="330" y="217" fill="#59636e">(one region = one (tensor, bit plane) = one supply mode)</text>
</svg></div>
@@end

- A **sub-array** is the 128 × 64 array of Chapter 5, with one single-ended sense amplifier per column and no column mux. It holds 8192 bits.
- Each sub-array holds **one bit plane** of 8192 consecutive weights of one tensor.
- The 8 (or 4) planes of a weight sit in 8 (or 4) sub-arrays that are read in parallel.
- A **region** is one (tensor, bit plane). All its sub-arrays share one supply mode. The compiler flag is set per region.

This layout makes the compiler's job natural: bit 7 of a tensor lives in its own sub-arrays and can run at 1.8 V while bit 0 runs at 0.85 V. It also fixes which weights share a column offset and a sub-array shift, so the correlation structure is realistic.

## One bit plane through the injector

`inject_plane` takes the bits of one plane of one tensor and returns the bits as read back. It reshapes them into sub-arrays (A × 128 × 64) and processes 256 sub-arrays (2 M bits) per GPU chunk.

@code v2/ml/sramfault2.py::inject_plane | the core of the injector: one bit plane in, faulty bits out

Step by step, for the correlated model (`kind="corr"`):

1. **Draw the random state.** `z_r` (cell strength) and `z_w` (write time) per bit; `old` (previous content) per bit; `o` per column (shape nb × 1 × 64, so all 128 rows share it); `s` per sub-array.
2. **Write.** A bit whose write time exceeds T<sub>W</sub> keeps `old`. Only matters if `old` differs from the new value.
3. **Column leakage.** Count the stored zeros n<sub>0</sub> per column and subtract the cell itself, so L is the leakage of the *other* 127 cells.
4. **Cell current.** Stored 0: exp(Q(z<sub>r</sub>) + ∂lnI/∂V<sub>th</sub> · s). Stored 1: I<sub>self</sub>.
5. **Sense.** ΔV = (I + L) · t<sub>s</sub>/C. Read 1 if ΔV ≤ ΔV<sub>REF</sub> + o. A 1 means "not discharged".

For the iid model (`kind="iid"`), the same marginal p<sub>0</sub>, p<sub>1</sub>, p<sub>w</sub> apply to every bit independently.

## Nested fault maps

The random generator for each chunk is seeded only by (map, tensor, plane, chunk):

@code v2/ml/sramfault2.py::_gen | the seed never includes the supply

So map *m* draws the same z<sub>r</sub>, o and s at every supply. Lowering the supply only raises the failure threshold. A cell that fails at 0.86 V therefore also fails at 0.85 V. This is the nesting property that Chandramoorthy et al. observed on silicon. It also makes curves smooth: the difference between two supplies is the effect of the supply, not of new random numbers.

## Polarity flag and ECC

Both options sit inside `inject_plane`.

**Polarity flag.** Only stored 0s fail. If a sub-array holds mostly 0s, store it inverted, so fewer cells hold 0. A flag per sub-array (`pol`) records the inversion and the read path undoes it. The catch: after inversion, a fault in a stored 0 becomes a logical 1 → 0 error. So errors become two-way.

**SEC-DED (72, 64).** Per 64-bit row, count the data errors. The 8 check cells fail like data cells, with the measured error rate of the chunk. If the row has exactly one error in total, it is corrected. Two or more are left as they are. The energy model multiplies the array energy by 72/64.

## From codes to the network

`inject_codes` loops over the bit planes of one tensor. Planes in mode H (supply `None` or ≥ 1.79 V) are skipped: they are error-free. Each other plane is extracted, injected and put back.

@code v2/ml/sramfault2.py::inject_codes | apply the per-plane supplies of one tensor

`run_v2.py` prepares the codes. `build(fmt)` quantizes every 2-D weight tensor:

- INT8: per-row asymmetric codes.
- INT4: groups of 128, except embeddings, which stay INT8.
- GPT-2 uses `Conv1D` layers whose weights are stored (in, out). The script transposes them before quantizing, so that INT4 groups run along the input dimension.
- FP16 (premise test only): the raw 16-bit pattern is the code.

`load()` dequantizes faulty codes and copies them into the model's parameters. 1-D parameters (LayerNorm weights, biases) are never touched.

@code v2/ml/run_v2.py::build | quantize every weight tensor into a list of code images
@code v2/ml/run_v2.py::load | dequantize faulty codes back into the model

## Energy bookkeeping

`energy()` counts, for every tensor and plane, the number of bits times the energy per bit at that plane's supply (with the 72/64 factor if ECC is on), and divides by the cost of reading all weights as INT8 at 1.8 V. So an INT4 model with all planes at 1.8 V scores 0.5, and INT8 at 0.85 V scores 0.258.

@code v2/ml/run_v2.py::energy | relative weight-read energy of a mode assignment

`run_maps` ties it together: for each fault map it injects every tensor, loads the network, measures the metric and logs one JSON line with the supply, policy, measured BER, the fraction of errors that were 0 → 1, and the energy.

@code v2/ml/run_v2.py::run_maps | one experiment point: several fault maps, one JSON line each
