"""Smoke-test OpenRAM sky130 macros in ngspice: write addr1 via port0 @10ns, read via port1 @20ns.
Usage: python macro_smoke.py <macro_name> <sp|lvs> <mem_limit_MB> <time_limit_s>
Writes everything into scratchpad/smoke_<macro>_<variant>/ and prints a summary."""
import sys, os, re, subprocess, time, shutil

ROOT = r"C:\Users\Hrishikesh\Desktop\IIITH\4-1\AMCAS\AMCAS Course Project\pdk"
LIB = ROOT.replace("\\", "/") + "/sky130_prebuilt/merged/sky130A/libs.tech/ngspice/sky130.lib.spice"
NGSPICE = r"C:\ngspice\Spice64\bin\ngspice_con.exe"
HERE = os.path.dirname(os.path.abspath(__file__))

name, variant, mem_lim, t_lim = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
src = os.path.join(ROOT, "sky130_sram_macros", name)
work = os.path.join(HERE, f"smoke_{name}_{variant}")
shutil.rmtree(work, ignore_errors=True); os.makedirs(work)

netlist = f"{name}.sp" if variant == "sp" else f"{name}.lvs.sp"
t = open(os.path.join(src, netlist), encoding="utf-8", errors="ignore").read()
n_pass = t.count("special_pfet_pass")
t = t.replace("sky130_fd_pr__special_pfet_pass", "sky130_fd_pr__special_pfet_latch")  # broken wrapper in prebuilt PDK

# Flatten cell devices: PDK wrappers keep a private .model per instance (~70 KB each, 85k cells -> >6 GB).
# Use plain MOSFETs sharing one global model set (identical cards, same W/L). Mismatch draws become shared.
PR = os.path.join(ROOT, "sky130_prebuilt", "merged", "sky130A", "libs.ref", "sky130_fd_pr", "spice")
def model_cards(fn, dev):
    """.model cards inside the wrapper subckt `dev` of PDK file fn (bins .0 .1 ...)."""
    L = open(os.path.join(PR, fn), errors="ignore").read().splitlines()
    s0 = next(i for i, l in enumerate(L) if re.match(rf"^\.subckt\s+{dev}\s", l))
    i0 = next(i for i in range(s0, len(L)) if L[i].startswith(".model"))
    i1 = next(i for i in range(s0, len(L)) if L[i].startswith(".ends"))
    return "\n".join(L[i0:i1])
STD = "nf=1 ad=0 as=0 pd=0 ps=0 nrd=0 nrs=0 sa=0 sb=0 sd=0"   # wrapper's instance params (from the pm3 files)
LAT = "ad=0 as=0 pd=0 ps=0 nrd=0 nrs=0"
DEVS = {  # device subckt -> (pdk file, default instance params)
    "sky130_fd_pr__nfet_01v8": ("sky130_fd_pr__nfet_01v8__tt.pm3.spice", STD),   # TT corner includes this file, not the generic one
    "sky130_fd_pr__pfet_01v8": ("sky130_fd_pr__pfet_01v8__tt.pm3.spice", STD),
    "sky130_fd_pr__special_nfet_latch": ("sky130_fd_pr__special_nfet_latch.pm3.spice", LAT),
    "sky130_fd_pr__special_pfet_latch": ("sky130_fd_pr__special_pfet_latch.pm3.spice", LAT),
}
glob_models = ".param l=1 w=1 mult=1\n" + "\n".join(model_cards(fn, d) for d, (fn, _) in DEVS.items())
pat = re.compile(r"^X(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(" + "|".join(DEVS) + r")\s+(.*)$", re.M)
n_flat = len(pat.findall(t))
def flat(m):
    given = {k.lower(): v for k, v in re.findall(r"(\w+)\s*=\s*(\S+)", m[7])}
    dflt = {k: v for k, v in (kv.split("=") for kv in DEVS[m[6]][1].split())}
    for k, v in dflt.items(): given.setdefault(k, v)
    return f"M{m[1]} {m[2]} {m[3]} {m[4]} {m[5]} {m[6]}__model " + " ".join(f"{k}={v}" for k, v in given.items())
t = pat.sub(flat, t)
open(os.path.join(work, "macro.sp"), "w").write(t)

s = open(os.path.join(src, "functional_stim.sp"), encoding="utf-8", errors="ignore").read()
s = re.sub(r'^\.lib ".*?sky130\.lib\.spice" tt', lambda m: f'.lib "{LIB}" tt\n{glob_models}', s, count=1, flags=re.M)
s = re.sub(r'^\.include ".*?"', '.include "macro.sp"', s, flags=re.M)
s = "\n".join(l for l in s.splitlines() if not l.startswith((".meas", ".plot", ".end", ".probe")))

# expected word: din0 PWL value at t=15ns (inside write cycle that starts at 10ns)
def pwl_at(line, tq):
    nums = re.findall(r"([-0-9.eE+]+)n\s+([-0-9.eE+]+)v", line)
    pts = [(float(a), float(b)) for a, b in nums]
    prev = pts[0]
    for p in pts:
        if p[0] >= tq:
            if p[0] == prev[0]: return p[1]
            return prev[1] + (p[1] - prev[1]) * (tq - prev[0]) / (p[0] - prev[0])
        prev = p
    return pts[-1][1]
nbits = int(re.search(r"(\d+)x\d+", name).group(1))
exp = []
for k in range(nbits):
    m = re.search(rf"^Vdin0_{k}\s.*$", s, flags=re.M)
    exp.append(1 if pwl_at(m.group(0), 15.0) > 0.9 else 0)

saves = " ".join(f"v(dout1_{k}) v(dout0_{k})" for k in range(nbits))
meas = "\n".join(f"meas tran d1_{k} avg v(dout1_{k}) from=29.9n to=30.1n" for k in range(nbits))
s += f"""
.options reltol=1e-3 abstol=1e-12 vntol=1e-5 itl4=100
.save {saves} i(Vvdd)
.tran 20p 35n
.control
set noaskquit
run
meas tran iq avg i(Vvdd) from=5n to=9n
meas tran ipk max i(Vvdd) from=9n to=35n
{meas}
quit
.endc
.end
"""
open(os.path.join(work, "tb.sp"), "w").write(s)

log = open(os.path.join(work, "run.log"), "w")
t0 = time.time()
p = subprocess.Popen([NGSPICE, "-b", "tb.sp"], cwd=work, stdout=log, stderr=subprocess.STDOUT)
peak = 0.0; status = "finished"
while p.poll() is None:
    time.sleep(3)
    out = subprocess.run(["tasklist", "/FI", f"PID eq {p.pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    m = re.findall(r'"([\d,]+) K"', out)
    if m: peak = max(peak, int(m[-1].replace(",", "")) / 1024)
    if peak > mem_lim: p.kill(); status = f"KILLED: memory {peak:.0f} MB > limit {mem_lim:.0f} MB"; break
    if time.time() - t0 > t_lim: p.kill(); status = f"KILLED: time {time.time()-t0:.0f}s > limit {t_lim:.0f}s"; break
log.close()
el = time.time() - t0
text = open(os.path.join(work, "run.log"), errors="ignore").read()
print(f"== {name} [{variant}] special_pfet_pass patched: {n_pass}; cell MOSFET lines flattened: {n_flat}")
print(f"status: {status}; elapsed {el:.0f}s; peak RAM {peak:.0f} MB")
errs = [l for l in text.splitlines() if re.search(r"error|fatal|singular|no convergence|timestep too small", l, re.I)]
print("errors:", errs[:4] if errs else "none")
vals = {}
for k in range(nbits):
    m = re.search(rf"^d1_{k}\s+=\s+(\S+)", text, flags=re.M)
    if m: vals[k] = float(m.group(1))
for key in ("iq", "ipk"):
    m = re.search(rf"^{key}\s+=\s+(\S+)", text, flags=re.M)
    print(f"{key}: {m.group(1) if m else 'n/a'} A")
if vals:
    got = [1 if vals.get(k, 0) > 0.9 else 0 for k in range(nbits)]
    bad = [k for k in range(nbits) if got[k] != exp[k]]
    print(f"readback: {nbits-len(bad)}/{nbits} bits match the written word; mismatching bits: {bad}")
    print("expected:", "".join(map(str, exp[::-1])), " got:", "".join(map(str, got[::-1])))
    print("dout1 levels (min/max V):", f"{min(vals.values()):.2f}/{max(vals.values()):.2f}")
else:
    print("no measurements produced; log tail:"); print("\n".join(text.splitlines()[-6:]))
