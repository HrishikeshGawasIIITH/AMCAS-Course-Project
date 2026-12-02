"""Read-decoupled 8T SRAM cell in sky130 (logic nfet_01v8 / pfet_01v8, L = 0.15 um).

Topology (6T write core + 2T read stack):
  PUL  pfet  Q   <- QB   VDD          PUR  pfet  QB  <- Q   VDD
  PDL  nfet  Q   <- QB   0            PDR  nfet  QB  <- Q   0
  PGL  nfet  WBL <- WWL  Q            PGR  nfet  WBLB<- WWL QB
  RPD  nfet  X   <- QB   0            RAX  nfet  RBL <- RWL X
RBL is precharged high; it discharges when QB = 1 (Q = 0).

Flattened model cards: for each (W, L) the matching tt bin is copied from the PDK pm3
file and renamed, so ngspice does no bin search. Mismatch: per-instance delvto with
sigma = vth0_slope / sqrt(W L), slope read from the bin's own vth0 expression.
"""
import os, re, subprocess, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.abspath(os.path.join(HERE, "..", "..", "pdk", "sky130_prebuilt", "merged", "sky130A"))
LIB = os.path.join(PDK, "libs.tech", "ngspice", "sky130.lib.spice").replace("\\", "/")
PR = os.path.join(PDK, "libs.ref", "sky130_fd_pr", "spice")
NGSPICE = os.environ.get("NGSPICE", r"C:\ngspice\Spice64\bin\ngspice_con.exe")
RUNS = os.environ.get("RUNS_DIR", os.path.join(HERE, "runs")); os.makedirs(RUNS, exist_ok=True)
L0 = 0.15
CORNER = os.environ.get("CORNER", "tt")     # process corner of the flattened cards (tt/ff/ss/fs/sf)
TEMP = os.environ.get("TEMP_C", "27")

_cache = {}
LOD = {f"sky130_fd_pr__pfet_01v8__{k}_diff": v for k, v in dict(ku0="4.5e-8", kvsat="0.5", kvth0="3.29e-8", lku0="0.0",
       lkvth0="0.0", wku0="2.5e-7", wkvth0="2.0e-7", wlod="0.0").items()}


def _slopes(t):
    txt = open(os.path.join(PR, f"sky130_fd_pr__{t}fet_01v8__mismatch.corner.spice")).read()
    return {m.group(1): float(m.group(2)) for m in re.finditer(rf"sky130_fd_pr__{t}fet_01v8__(vth0_slope\d*)=([\d.eE+-]+)", txt)}


def card(t, W, L=L0, corner=None):
    """Return (model_name, model_text, sigma_vth) for device type t in {'n','p'}."""
    corner = corner or CORNER
    key = (t, round(W, 3), round(L, 3), corner)
    if key in _cache:
        return _cache[key]
    lines = open(os.path.join(PR, f"sky130_fd_pr__{t}fet_01v8__{corner}.pm3.spice"), errors="ignore").read().splitlines()
    starts = [i for i, l in enumerate(lines) if l.startswith(".model")] + [len(lines)]
    for a, b in zip(starts[:-1], starts[1:]):
        e = a + 1
        while e < b and (lines[e].startswith(("+", "*")) or not lines[e].strip()):
            e += 1
        blk = "\n".join(lines[a:e])
        g = {k: float(v) for k, v in re.findall(r"(?<![a-z])(lmin|lmax|wmin|wmax)\s*=\s*([\d.eE+-]+)", blk, re.I)}
        if g["lmin"] <= L * 1e-6 * (1 + 1e-9) < g["lmax"] and g["wmin"] <= W * 1e-6 * (1 + 1e-9) < g["wmax"]:
            name = f"{t}w{int(round(W * 1000))}l{int(round(L * 1000))}{corner}"
            blk = re.sub(r"^\.model\s+\S+", f".model {name}", blk)
            # strip the inline AGAUSS mismatch term (MC_MM_SWITCH=0 anyway) to keep the card simple
            slope = re.search(r"__(vth0_slope\d*)/sqrt", blk).group(1)
            blk = re.sub(r"\+MC_MM_SWITCH\*AGAUSS\(0,1\.0,1\)\*(\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))", "", blk, flags=re.I)
            for k, v in LOD.items():   # LOD constants from parameters/lod.spice, so no .lib is needed
                blk = blk.replace(k, v)
            sig = _slopes(t)[slope] / np.sqrt(W * L)
            _cache[key] = (name, blk, sig)
            return _cache[key]
    raise ValueError(f"no bin for {t} W={W} L={L}")


# default sizing (um); see sizing sweep in design.py
SIZE = dict(pu=0.42, pd=0.64, pg=0.42, rpd=0.84, rax=0.84)


def devices(sz):
    """List of (name, d, g, s, b, type, W)."""
    return [("PUL", "q", "qb", "vdd", "vdd", "p", sz["pu"]), ("PUR", "qb", "q", "vdd", "vdd", "p", sz["pu"]),
            ("PDL", "q", "qb", "0", "0", "n", sz["pd"]), ("PDR", "qb", "q", "0", "0", "n", sz["pd"]),
            ("PGL", "wbl", "wwl", "q", "0", "n", sz["pg"]), ("PGR", "wblb", "wwl", "qb", "0", "n", sz["pg"]),
            ("RPD", "x", "qb", "0", "0", "n", sz["rpd"]), ("RAX", "rbl", "rwl", "x", "0", "n", sz["rax"])]


def header(sz, title):
    cards, seen = [], set()
    for *_, t, W in devices(sz):
        nm, txt, _ = card(t, W)
        if nm not in seen:
            seen.add(nm); cards.append(txt)
    return [f"* {title}", ".option scale=1.0u", *cards, f".temp {TEMP}",
            ".option method=gear reltol=1e-4 abstol=1e-14 vntol=1e-7"]


def mos(name, d, g, s, b, t, W, sz, dv=0.0, nodemap=lambda n: n, L=L0):
    nm = card(t, W, L)[0]
    return f"M{name} {nodemap(d)} {nodemap(g)} {nodemap(s)} {nodemap(b)} {nm} W={W} L={L} ad={W*0.29:.4f} as={W*0.29:.4f} pd={2*W+0.58:.4f} ps={2*W+0.58:.4f} delvto={dv:.5f}"


def run(net, tag):
    cir, raw = os.path.join(RUNS, tag + ".cir"), os.path.join(RUNS, tag + ".raw")
    open(cir, "w").write(net.replace("OUTRAW", tag + ".raw"))
    r = subprocess.run([NGSPICE, "-b", cir], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, cwd=RUNS)   # py3.6-safe (server 27)
    log = r.stdout + r.stderr
    open(os.path.join(RUNS, tag + ".log"), "w").write(log)
    if not os.path.exists(raw):
        raise RuntimeError(tag + " failed:\n" + "\n".join(l for l in log.splitlines() if re.search("error|fatal", l, re.I))[:2000])
    return raw


def mismatch(sz, n, rng):
    """n x 8 array of delvto (V), rows = samples, columns in devices() order; row 0 nominal if rng is None."""
    sig = np.array([card(t, W)[2] for *_, t, W in devices(sz)])
    if rng is None:
        return np.zeros((n, len(sig)))
    return rng.normal(size=(n, len(sig))) * sig
