import sys, os, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.join("..", "..", "v1", "spice")); from rawread import read_raw
plt.rcParams.update({"font.family": "Calibri", "font.size": 13, "axes.edgecolor": "#8C8C8C", "axes.labelcolor": "#404040",
                     "xtick.color": "#595959", "ytick.color": "#595959", "axes.spines.top": False, "axes.spines.right": False})
V = 0.9
d = read_raw(os.path.join("..", "..", "v1", "spice", "runs", f"v{V:.2f}_s0.raw")); t = d["time"] * 1e9
N = 60; G, M, O = "#A6A6A6", "#E2582D", "#D9A93A"
def fig(): return plt.subplots(figsize=(4.2, 3.0), dpi=200)
# (a) write 1: Q rising
f, a = fig(); fails = 0
for i in range(N):
    q = d[f"v(q_{i})"]; m = (t > 0.8) & (t < 9)
    slow = np.interp(1 + 4.06, t, q) < V / 2; fails += slow
    a.plot(t[m] - 1, q[m], color=O if slow else G, lw=1.6 if slow else 0.7, zorder=3 if slow else 1)
a.axvline(4.06, color=M, ls="--", lw=1.2); a.text(4.2, 0.08, "end of write\npulse (3x nominal)", color=M, fontsize=11)
a.set_xlabel("time after WL rise (ns)"); a.set_ylabel("Q (V)"); a.set_ylim(-0.05, 0.95)
f.tight_layout(); f.savefig("fig/wave_write.png"); plt.close(f)
# (b) read: bitline difference
f, a = fig(); ts = 2.77
for i in range(N):
    dv = (d[f"v(bl1_{i})"] - d[f"v(br1_{i})"]) * 1e3; m = (t > 15) & (t < 20.5)
    a.plot(t[m] - 15, dv[m], color=G, lw=0.7)
a.axvline(ts, color=M, ls="--", lw=1.2); a.axhspan(-54, 54, color=O, alpha=0.25, lw=0)
a.text(ts + 0.1, 360, "sense time", color=M, fontsize=11); a.text(3.0, 18, "3 sigma SA offset", color=O, fontsize=11)
a.set_xlabel("time after WL1 rise (ns)"); a.set_ylabel("BL1 - BR1 (mV)"); a.set_ylim(-20, 420)
f.tight_layout(); f.savefig("fig/wave_read.png"); plt.close(f)
# (c) read disturb: low-node bump
f, a = fig()
for i in range(N):
    qb = d[f"v(qb_{i})"]; m = (t > 14) & (t < 37)
    a.plot(t[m] - 15, qb[m], color=G, lw=0.7)
a.axhline(V / 2, color=M, ls="--", lw=1.2); a.text(0.3, V / 2 + 0.02, "trip point ~ VDD/2", color=M, fontsize=11)
a.set_xlabel("time after WL1 rise (ns)"); a.set_ylabel("QB, low node (V)"); a.set_ylim(-0.02, 0.6)
f.tight_layout(); f.savefig("fig/wave_disturb.png"); plt.close(f)
print("slow writes in sample:", fails)
