"""Mean-shift importance sampling check of the read-current tail (Chen et al. TVLSI 2010 / Kanj et al. DAC 2006).

The fault model extrapolates P(I_on < I_th) with a lognormal fit. Here the RPD and RAX Vth samples are drawn from
N(+k sigma, sigma) (weak cells), each sample weighted by phi(x)/phi(x - k), and the weighted tail probability is
compared with the lognormal prediction at the thresholds used by the model (I_th = DV_REF*C/t_s, o_col = 0).
Usage: CORNER=tt TEMP_C=27 python v2is.py N SHIFT
"""
import os, sys, json, numpy as np
from cell8t import card, SIZE, mismatch
import v2char

N, K = int(sys.argv[1]), float(sys.argv[2])
sig = np.array([card(t, W)[2] for *_, t, W in v2char.devices(SIZE)])
rng = np.random.default_rng(99)
z = rng.normal(size=(N, 8))
# two-component mixture of mean shifts along RPD/RAX (weak read): K/2 and K per device
sh = np.where(np.arange(N) % 2 == 0, K / 2, K)
z[:, 6:8] += sh[:, None]
phi2 = lambda m: np.exp(-0.5 * ((z[:, 6] - m) ** 2 + (z[:, 7] - m) ** 2))
w = phi2(0.0) / (0.5 * phi2(K / 2) + 0.5 * phi2(K))
dvs = z * sig


def one(a):
    k, d = a
    r = v2char.simread(v2char.stack_net(d), f"v2is_{k}")
    return np.array([np.abs(r[f"i(vmon_{i})"]) for i in range(len(d))])


chunks = [(k, dvs[s:s + 250]) for k, s in enumerate(range(0, N, 250))]
I = np.concatenate(v2char.pmap(one, chunks))
V = np.round(np.arange(0.5, 1.8 + 1e-9, 0.05), 2)
np.savez(os.path.join(v2char.OUT, f"is_{v2char.TAG}.npz"), I=I, w=w, V=np.round(np.arange(0.5, 1.8 + 1e-9, 0.05), 2))
st = np.load(os.path.join(v2char.OUT, f"stack_{v2char.TAG}.npz"))
ln = np.log(st["on"]); mu, sd = ln.mean(0), ln.std(0)
from math import erfc, sqrt
out = []
for j, v in enumerate(V):
    for q in (0.5, 0.6, 0.7):                    # I_th / I_nominal ratios around the model's decision point
        th = np.exp(mu[j]) * q
        p_is = float(np.mean(w * (I[:, j] < th)))
        p_ln = 0.5 * erfc(-((np.log(th) - mu[j]) / sd[j]) / sqrt(2))
        out.append(dict(V=float(v), ratio=q, p_is=p_is, p_lognormal=p_ln, n_hit=int((I[:, j] < th).sum())))
        if v in (0.8, 0.85, 0.9, 1.0, 1.2):
            print(f"V={v:.2f} I/Inom<{q}: IS {p_is:.2e} (hits {int((I[:, j] < th).sum())})  lognormal {p_ln:.2e}")
json.dump(out, open(os.path.join(v2char.OUT, f"is_check_{v2char.TAG}.json"), "w"), indent=0)
