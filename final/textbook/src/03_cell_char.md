# Our own 8T cell and array

The OpenRAM cell of v1 is not read-decoupled, so we designed our own read-decoupled 8T cell in sky130. This chapter covers the netlist, the sizing, the Monte Carlo sign-off, the layout and the post-layout column. All files sit in `sram8t/`.

## Topology and devices

The cell is a 6T write core plus a 2-transistor read stack (see the schematic in Chapter 2). All devices are sky130 logic transistors `nfet_01v8` and `pfet_01v8` with L = 0.15 µm.

| Device | Role | Gate | Drain – source | Sizing A, W (µm) | Sizing B, W (µm) |
|---|---|---|---|---|---|
| PUL, PUR | Pull-up (PMOS) | QB, Q | Q/QB – VDD | 0.42 | 0.42 |
| PDL, PDR | Pull-down (NMOS) | QB, Q | Q/QB – GND | 0.64 | 0.84 |
| PGL, PGR | Write access | WWL | WBL/WBLB – Q/QB | 0.42 | 0.52 |
| RPD | Read pull-down | QB | X – GND | 0.84 | 0.84 |
| RAX | Read access | RWL | RBL – X | 0.84 | 0.84 |

RBL is precharged high. It discharges when RWL = 1 and QB = 1, that is when the cell stores Q = 0. So in this book "the cell stores 0" means Q = 0, and that is the state whose read can fail.

## The netlist generator `cell8t.py`

`sram8t/sim/cell8t.py` writes ngspice netlists for the cell. It does three things that make large Monte Carlo runs practical.

1. **Flattened model cards.** For each (W, L) it finds the matching bin in the PDK `.pm3.spice` file for the chosen corner, copies it, and renames it. ngspice then does no bin search.
2. **No inline mismatch.** It strips the PDK's `AGAUSS` mismatch term and inlines the length-of-diffusion constants. One run then takes 0.8 s instead of 3 minutes.
3. **Explicit mismatch.** It reads the bin's `vth0_slope` and returns σ = slope/√(W·L). `mismatch()` draws one `delvto` per device per sample.

@code sram8t/sim/cell8t.py::card | find, copy and clean the PDK bin for one device size; return its mismatch σ
@code sram8t/sim/cell8t.py::devices | the eight transistors: (name, drain, gate, source, bulk, type, W)
@code sram8t/sim/cell8t.py::mismatch | one delvto per device per Monte Carlo sample

The corner and temperature come from environment variables `CORNER` (tt, ss, ff, fs, sf) and `TEMP_C`. The same code therefore serves every corner run on the server.

## Sign-off testbenches `design.py`

`design.py` follows the lecture recipe for SRAM sign-off. For each sample it measures:

| Metric | Test | Meaning |
|---|---|---|
| Hold SNM | Butterfly curves with WWL = 0 | Margin of the stored state when idle |
| Half-select SNM | Butterfly with WWL = V<sub>DD</sub>, WBL = WBLB = V<sub>DD</sub> | A cell on an active write row but in an unselected column sees a pseudo-read through its write port |
| Write trip voltage | Ramp WBL from V<sub>DD</sub> to 0 with WWL on | The WBL level at which the cell flips; higher means easier to write |
| Read current | RWL = V<sub>DD</sub>, QB = V<sub>DD</sub>, RBL = V<sub>DD</sub> | The current that discharges RBL |
| Leakage | RWL = 0, QB = V<sub>DD</sub> | The leakage of one unselected read stack |

Because the read port never touches Q or QB, read SNM equals hold SNM. That is the whole point of the 8T cell.

### Seevinck's SNM in code

The butterfly method draws both inverter transfer curves on one plot, one of them mirrored. The SNM is the side of the largest square that fits in the smaller lobe. Seevinck et al. compute it by rotating the axes by 45°: the square's diagonal becomes a vertical distance between the two rotated curves. `snm()` does exactly that.

@code sram8t/sim/design.py::snm | Seevinck SNM: rotate both curves by 45°, take the largest vertical gap in each lobe, keep the smaller

The VTC netlist drives both half-cells of every sample from one swept source, so one DC sweep gives the curves of hundreds of samples at once.

@code sram8t/sim/design.py::vtc_net | one netlist, many samples: every half-cell driven by the swept source vin

## Monte Carlo sign-off results

4000 samples per supply for both sizings (mean / σ in mV). No sample failed in any run.

| V<sub>DD</sub> | A hold SNM | A half-sel SNM | A write trip | B hold SNM | B half-sel SNM | B write trip |
|---|---|---|---|---|---|---|
| 1.8 | 711 / 5.9 | 372 / 6.7 | 648 / 15.4 | 701 / 5.5 | 355 / 5.9 | 714 / 13.3 |
| 1.0 | 423 / 5.7 | 237 / 7.3 | 203 / 14.6 | 427 / 5.0 | 224 / 6.7 | 240 / 13.4 |
| 0.9 | 369 / 6.9 | 221 / 7.5 | 153 / 15.5 | 376 / 5.9 | 208 / 6.9 | 187 / 14.1 |
| 0.8 | 312 / 7.7 | 206 / 7.5 | 103 / 14.8 | 320 / 6.8 | 192 / 6.9 | 134 / 13.3 |
| 0.7 | 254 / 8.5 | 189 / 7.0 | 48 / 12.9 | 263 / 7.8 | 176 / 6.7 | 77 / 11.5 |

Read the table as a margin in units of σ. At 0.7 V sizing A has a write trip of 48 mV with σ = 12.9 mV, so the margin is 48/12.9 = 3.7σ. Sizing B gives 77/11.5 = 6.7σ. **Write margin limits V<sub>min</sub>.** Sizing A stays above 5σ down to about 0.75 V. Sizing B reaches 0.7 V, but its cell is larger and its half-select SNM is 13–17 mV lower. We chose **sizing A** for the layout, because our operating range stops at 0.8 V anyway.

The read current is the same for both sizings, since the read stack is identical: 252, 24.9, 11.2, 3.48 and 0.64 µA at 1.8, 1.0, 0.9, 0.8 and 0.7 V. Note the steep fall: a factor of 22 from 1.0 V to 0.7 V. The read stack enters near-threshold operation, and that is where the read faults come from.

## Layout

The layout is generated by Python scripts that write Magic Tcl. Nothing is hand-drawn, so the layout can be regenerated exactly.

- `sram8t/layout/gen_cell.py` writes the cell. Poly gates are vertical and diffusion is horizontal. An n-strip holds the write core NMOS, a read strip holds RPD and RAX, and a p-strip in the n-well holds the pull-ups. Metal 1 carries the GND and VDD rails and the word lines; local interconnect carries Q and QB; metal 2 carries WBL, WBLB and RBL vertically.
- `sram8t/layout/gen_array.py` builds a two-row pair (the second row mirrored to share the VDD rail), arrays it, and adds a strap column on the left that ties the rails together and brings the word lines out for drivers.
- `sram8t/layout/render.py` draws the PNG pictures below from the Magic output.

@code sram8t/layout/gen_cell.py:1-14 | floorplan of the cell, as written in the generator header

@fig sram8t/layout/fig/cell.png {640px} | Layout of the 8T cell, 3.78 × 3.55 µm = 13.42 µm². It passes Magic `drc(full)` and netgen LVS against the schematic.

The cell uses the **logic** design rules of sky130, not the foundry's special SRAM rules. So it is about 7 times the area of the foundry bitcell. This matters for density, but not for the electrical study: the devices and wires are real and extracted.

@fig sram8t/layout/fig/array_4x4.png {640px} | A 4 × 4 tile. Rows mirror about shared supply rails; metal-2 bitlines run vertically.

@fig sram8t/layout/fig/array_full.png {520px} | The full 128-row × 64-column array with its strap column: 241.9 × 454.4 µm = 0.111 mm². No periphery and no dummy ring were drawn.

## Post-layout column

Magic extracts the parasitic capacitances of the layout (PEX, `cthresh 0`, so every capacitance is kept). `postlayout.py` builds one column of 128 extracted cells on shared WBL, WBLB and RBL, and runs three worst-case tests.

| V<sub>DD</sub> | Read-0 (RBL to V<sub>DD</sub>/2) | Write | Neighbour Q dip during write |
|---|---|---|---|
| 1.8 V | 0.58 ns | 65 ps | 1.4 % |
| 1.2 V | 1.44 ns | 85 ps | 2.0 % |
| 1.0 V | 3.24 ns | 125 ps | 2.5 % |
| 0.9 V | 6.52 ns | 185 ps | 2.8 % |
| 0.8 V | 18.9 ns | 425 ps | 2.8 % |

The read-1 test puts Q = 1 in row 0 and Q = 0 in all 127 others, so every other read stack leaks. RBL droops by less than 1 mV. The RBL wire adds about 0.55 fF per cell, and the total C<sub>RBL</sub> is 140 to 152 fF depending on V<sub>DD</sub> (junction capacitance changes with voltage).

Two lessons come out of this column. First, the write is fast (hundreds of ps) and the read is slow (ns), so at low supply the **read** fails first. Second, leakage is tiny in a 128-cell column. Both lessons shape the fault model.

# Characterising the cell on the server

The fault model needs distributions, not single numbers. This chapter describes the v2 characterisation runs: what each one measures, how it is set up, and what it returned. They ran on server 27 under `nice`, with 48 parallel ngspice workers.

## The run driver

`run27v2.sh` loops over the measurements and the corners. Each corner is a separate set of flattened model cards (Chapter 5).

@code sram8t/sim/run27v2.sh | server driver: five corner/temperature pairs, 4000 MC samples per point (200 for leakage, 2000 for write)

| Configuration | Meaning | Used as |
|---|---|---|
| tt, 27 °C | Typical | Default for all results |
| ss, 27 °C | Slow NMOS and PMOS | z<sub>G</sub> = −3 |
| ff, 27 °C | Fast | z<sub>G</sub> = +3 |
| tt, 85 °C | Hot typical | Temperature check |
| ff, 85 °C | Hot fast | Leakage worst case |

## The four measurements of `v2char.py`

### Read stack currents (`stack`)

For every sample the script builds four copies of the read stack with the same mismatch and holds RBL at V<sub>DD</sub>. A DC sweep of V<sub>DD</sub> from 0.5 to 1.8 V in 50 mV steps gives all supplies in one run.

| State | RWL | QB | Meaning |
|---|---|---|---|
| `on` | V<sub>DD</sub> | V<sub>DD</sub> | Accessed cell storing Q = 0: the read current I<sub>on</sub> |
| `self` | V<sub>DD</sub> | 0 | Accessed cell storing Q = 1: should not discharge |
| `l0` | 0 | V<sub>DD</sub> | Unaccessed neighbour storing Q = 0: the leaky stack |
| `l1` | 0 | 0 | Unaccessed neighbour storing Q = 1 |

@code sram8t/sim/v2char.py::stack_net | four stack states per sample, one DC sweep over VDD

At 0.9 V and tt, the accessed cell draws about 11.2 µA. The 127 leaky neighbours together draw about 0.12 nA, five orders of magnitude less. Leakage is in the model, but it never decides a read at these supplies.

### Dynamic write time (`write`)

A write-0 test: the cell starts at Q = 1. A 2 kΩ driver pulls WBL low into 120 fF of bitline capacitance (the PEX value for 128 cells). The WWL steps on at t<sub>0</sub>. ngspice's `.meas` records the time when Q falls through V<sub>DD</sub>/2. Cells that never flip get t = ∞. The simulation time stretches at low supply (10, 40 or 150 ns) so slow cells are not miscounted, which fixes v1 issue 3.

@code sram8t/sim/v2char.py::write_net | dynamic write-0 netlist with a real driver and bitline load

The test always watches the node that is **pulled down**, which removes the v1 write asymmetry.

### Retention (`hold`)

Mode R lowers the supply of idle cells. The question is whether each cell keeps its state. The script computes the hold butterfly curves at low V<sub>DD</sub>, then iterates the two transfer curves from each starting state, Q ← f<sub>A</sub>(f<sub>B</sub>(Q)), 150 times. If the iteration ends on the other side of V<sub>DD</sub>/2, the cell has lost that state.

@code sram8t/sim/v2char.py::survives | does a stored state survive? Iterate the loop of the two inverters to its fixed point

### Standby leakage (`leak`)

All bitlines at V<sub>DD</sub>, both word lines at 0, cell storing Q = 1. The supply current per cell, at supplies from 0.3 to 1.8 V, with 200 samples. Mode R uses it (Chapter 12).

## Importance sampling of the read tail (`v2is.py`)

Plain Monte Carlo with 4000 samples cannot see probabilities below about 1e-4. The read failure at 0.85 V lives far below that. `v2is.py` therefore runs 8000 extra read-stack samples with a **mean shift** on the two read devices.

- The RPD and RAX threshold shifts are drawn from N(+s, 1)σ, where s alternates between K/2 and K. The two-component mixture covers both the near tail and the far tail.
- Each sample gets the weight w = φ(z) / (½ φ(z − K/2) + ½ φ(z − K)), computed over the two shifted coordinates.
- The weighted fraction of samples with I<sub>on</sub> below a threshold estimates the true probability.

@code sram8t/sim/v2is.py:8-24 | the mixture mean shift and its importance weights

The check compares the importance-sampling estimate with a lognormal fit to the plain MC body:

| V<sub>DD</sub> | Threshold | P by importance sampling | P from lognormal fit | Ratio |
|---|---|---|---|---|
| 0.85 V | I < 0.7 I<sub>nom</sub> | 1.1e-5 | 2.8e-6 | 3.9× |
| 0.85 V | I < 0.6 I<sub>nom</sub> | 1.6e-9 | 3.8e-11 | 42× |
| 0.85 V | I < 0.5 I<sub>nom</sub> | 3.8e-14 | 5.1e-19 | 75 000× |

The deeper the tail, the worse the lognormal fit. The lower tail of ln I<sub>on</sub> is heavier than Gaussian. The reason is physical: in near-threshold operation the current depends exponentially on V<sub>th</sub>, and two stacked devices multiply their weaknesses. So the model does not use a lognormal. It uses an empirical quantile table (Chapter 7).

@fig v2/figs/v2_cell_stats.png | Cell statistics from the characterisation. (a) Normal QQ plot of ln I<sub>read</sub>: the body is Gaussian and the lower tail is heavier, as importance sampling confirms. (b) Fraction of states lost in retention against supply, per corner (4000 MC). (c) Leakage power per cell against supply (200 MC).

## PEX column validation runs (`v2col.py`)

The fault model will compute the RBL swing with a simple formula. `v2col.py` checks that formula against the extracted 128-cell column, with mismatch on **every** cell.

1. Build the column from the PEX subcircuit, each cell with its own `delvto` values.
2. Row 0 is read. Rows 1–127 store either all Q = 0 (worst-case leakage) or a random pattern.
3. Run the transient. Record the RBL swing at three sense times.
4. For the same `delvto` values, simulate the DC stack currents and evaluate the analytic formula.
5. Fit C<sub>RBL</sub> once per supply from the nominal column.

@code sram8t/sim/v2col.py:1-12 | what the validation run does

The results are in Chapter 7, together with the model they validate.
