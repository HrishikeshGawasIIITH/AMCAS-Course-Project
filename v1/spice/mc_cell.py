"""v1 Monte Carlo of the sky130 OpenRAM dp_cell (cell of sky130_sram_1kbyte_1rw1r_32x256_8).

One netlist = N independent columns (one victim cell each, 128-row bitline load lumped as C_BL),
schematic cell netlist, flattened global model cards, per-transistor mismatch as instance `delvto`
with sigma = vth0_slope/sqrt(W*L) taken from the PDK mismatch corner files.

Sequence (port 0 = RW, port 1 = R, as in the 1RW1R macro):
  t0: Q=0 | write 1 on port 0 | read port 1 | write 0 on port 0 | read port 1
Writes the raw waveform; analyse.py extracts margins.

Usage: python mc_cell.py VDD N SEED [tag] [nominal]
"""
import os, re, sys, subprocess, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "pdk"))
LIB = os.path.join(ROOT, "sky130_prebuilt", "merged", "sky130A", "libs.tech", "ngspice", "sky130.lib.spice").replace("\\", "/")
PR = os.path.join(ROOT, "sky130_prebuilt", "merged", "sky130A", "libs.ref", "sky130_fd_pr", "spice")
NGSPICE = r"C:\ngspice\Spice64\bin\ngspice_con.exe"

SIG_N = 5.289e-3 / np.sqrt(0.21 * 0.15)   # special_nfet_latch vth0_slope / sqrt(WL)  -> 29.8 mV
SIG_P = 5.567e-3 / np.sqrt(0.14 * 0.15)   # special_pfet_latch                        -> 38.4 mV
CBL = 100e-15                             # per bitline, ~128 rows
RDRV = 1e3                                # write driver + column mux on-resistance

# timing (ns): generous windows; analyse.py applies the mode timing afterwards
T = dict(w1=1.0, tw=10.0, r1=15.0, tr=20.0, w0=40.0, r0=55.0, end=80.0)


def model_cards(fn, dev):
    L = open(os.path.join(PR, fn), errors="ignore").read().splitlines()
    s0 = next(i for i, l in enumerate(L) if re.match(rf"^\.subckt\s+{dev}\s", l))
    i0 = next(i for i in range(s0, len(L)) if L[i].startswith(".model"))
    i1 = next(i for i in range(s0, len(L)) if L[i].startswith(".ends"))
    return "\n".join(L[i0:i1])


GLOB = ".param l=1 w=1 mult=1\n" + model_cards("sky130_fd_pr__special_nfet_latch.pm3.spice", "sky130_fd_pr__special_nfet_latch") + "\n" \
       + model_cards("sky130_fd_pr__special_pfet_latch.pm3.spice", "sky130_fd_pr__special_pfet_latch")
NM, PM = "sky130_fd_pr__special_nfet_latch__model", "sky130_fd_pr__special_pfet_latch__model"
LAT = "ad=0 as=0 pd=0 ps=0 nrd=0 nrs=0"

# (name, d, g, s, b, type, W, L) of dp_cell; X1/X2 and X5/X6 are pull-down fingers
CELL = [("0", "q", "wl1", "bl1", "0", "n", .21, .15), ("4", "qb", "wl1", "br1", "0", "n", .21, .15),
        ("3", "bl0", "wl0", "q", "0", "n", .21, .15), ("7", "br0", "wl0", "qb", "0", "n", .21, .15),
        ("1", "0", "qb", "q", "0", "n", .21, .15), ("2", "0", "qb", "q", "0", "n", .21, .15),
        ("5", "0", "q", "qb", "0", "n", .21, .15), ("6", "0", "q", "qb", "0", "n", .21, .15),
        ("9", "q", "qb", "vdd", "vdd", "p", .14, .15), ("8", "vdd", "q", "qb", "vdd", "p", .14, .15)]


def pwl(pts):
    return "PWL(" + " ".join(f"{t}n {v}" for t, v in pts) + ")"


def netlist(vdd, n, seed, nominal=False):
    rng = np.random.default_rng(seed)
    e = 0.05  # edge ns
    V = vdd
    wl0 = pwl([(0, 0), (T["w1"], 0), (T["w1"] + e, V), (T["w1"] + T["tw"], V), (T["w1"] + T["tw"] + e, 0),
               (T["w0"], 0), (T["w0"] + e, V), (T["w0"] + T["tw"], V), (T["w0"] + T["tw"] + e, 0)])
    wl1 = pwl([(0, 0), (T["r1"], 0), (T["r1"] + e, V), (T["r1"] + T["tr"], V), (T["r1"] + T["tr"] + e, 0),
               (T["r0"], 0), (T["r0"] + e, V), (T["r0"] + T["tr"], V), (T["r0"] + T["tr"] + e, 0)])
    # port-0 drivers: BR0 low while writing 1, BL0 low while writing 0 (otherwise precharged high)
    dbr = pwl([(0, V), (T["w1"] - .2, V), (T["w1"] - .2 + e, 0), (T["w1"] + T["tw"] + .2, 0), (T["w1"] + T["tw"] + .2 + e, V)])
    dbl = pwl([(0, V), (T["w0"] - .2, V), (T["w0"] - .2 + e, 0), (T["w0"] + T["tw"] + .2, 0), (T["w0"] + T["tw"] + .2 + e, V)])
    # port-1 precharge on except during each read window
    pre = pwl([(0, V), (T["r1"] - .1, V), (T["r1"] - .1 + e, 0), (T["r1"] + T["tr"] + .5, 0), (T["r1"] + T["tr"] + .5 + e, V),
               (T["r0"] - .1, V), (T["r0"] - .1 + e, 0), (T["r0"] + T["tr"] + .5, 0), (T["r0"] + T["tr"] + .5 + e, V)])
    out = [f"* dp_cell MC VDD={vdd} N={n} seed={seed}", f'.lib "{LIB}" tt', GLOB, ".temp 27",
           ".option method=gear reltol=1e-3 abstol=1e-13 vntol=1e-6",
           f"Vdd vdd 0 {V}", f"Vpch vpch 0 {V}", f"Vwl0 wl0 0 {wl0}", f"Vwl1 wl1 0 {wl1}",
           f"Vdbl dbl 0 {dbl}", f"Vdbr dbr 0 {dbr}", f"Vpre pre 0 {pre}",
           f".model swm sw(vt={V/2} vh=0.01 ron=300 roff=1e12)"]
    ics, saves = [], []
    for i in range(n):
        s = lambda nd: nd if nd in ("0", "vdd", "wl0", "wl1") else f"{nd}_{i}"
        out += [f"Rd0_{i} dbl bl0_{i} {RDRV}", f"Rd1_{i} dbr br0_{i} {RDRV}",
                f"Cb0_{i} bl0_{i} 0 {CBL}", f"Cr0_{i} br0_{i} 0 {CBL}", f"Cb1_{i} bl1_{i} 0 {CBL}", f"Cr1_{i} br1_{i} 0 {CBL}",
                f"Sp_{i} bl1_{i} vpch pre 0 swm", f"Spb_{i} br1_{i} vpch pre 0 swm"]
        for name, d, g, so, b, typ, W, L in CELL:
            dv = 0.0 if nominal else rng.normal() * (SIG_N if typ == "n" else SIG_P)
            out.append(f"M{name}_{i} {s(d)} {s(g)} {s(so)} {s(b)} {NM if typ == 'n' else PM} W={W} L={L} {LAT} delvto={dv:.5f}")
        # drain-only dummies on BL1/BR1 (loading)
        out += [f"M12_{i} bl1_{i} 0 bl1_{i} 0 {NM} W=0.21 L=0.08 {LAT}", f"M14_{i} br1_{i} 0 br1_{i} 0 {NM} W=0.21 L=0.08 {LAT}"]
        ics.append(f"v(q_{i})=0 v(qb_{i})={V}")
        saves += [f"v(q_{i})", f"v(qb_{i})", f"v(bl1_{i})", f"v(br1_{i})"]
    out += [".ic " + l for l in ics]
    out += [f".tran 20p {T['end']}n uic", ".control", "set noaskquit", "set filetype=binary",
            "save " + " ".join(saves) + " i(vdd) i(vpch) i(vwl0) i(vwl1) i(vdbl) i(vdbr)",
            "run", "write OUTRAW", "quit", ".endc", ".end"]
    return "\n".join(out)


if __name__ == "__main__":
    vdd, n, seed = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    tag = sys.argv[4] if len(sys.argv) > 4 else f"v{vdd:.2f}_s{seed}"
    nominal = len(sys.argv) > 5 and sys.argv[5] == "nominal"
    wd = os.path.join(HERE, "runs"); os.makedirs(wd, exist_ok=True)
    cir, raw = os.path.join(wd, tag + ".cir"), os.path.join(wd, tag + ".raw")
    open(cir, "w").write(netlist(vdd, n, seed, nominal).replace("OUTRAW", tag + ".raw"))
    r = subprocess.run([NGSPICE, "-b", cir], capture_output=True, text=True, cwd=wd)
    log = r.stdout + r.stderr
    open(os.path.join(wd, tag + ".log"), "w").write(log)
    errs = [l for l in log.splitlines() if re.search(r"error|fatal|unknown|singular|timestep too small", l, re.I)]
    print(tag, "rc", r.returncode, "raw" if os.path.exists(raw) else "NO RAW", errs[:3])
