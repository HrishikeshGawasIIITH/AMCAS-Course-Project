"""v2 fault sampler: post-layout model of the custom 8T array, applied to quantized weight codes (PyTorch, GPU).

Memory organisation (one flag per region, set by the compiler):
  * a sub-array is the 128 x 64 8T array of sram8t/ (no column mux, one single-ended SA per column);
  * each sub-array stores ONE bit plane of 8192 consecutive weights of one tensor:
        weight i of the tensor, bit b  ->  sub-array i // 8192, row (i % 8192) // 64, column i % 64;
  * the 8 (or 4) planes of a weight sit in 8 (4) sub-arrays that are read in parallel;
  * a region = one (tensor, bit plane): all its sub-arrays share the supply mode (H = 1.8 V, or L = V_L).

Fault physics per bit (see v2/model/build_model.py, validated against the PEX column):
  write   : t_w = exp(mu_w + sd_w z_w) > T_W  -> the cell keeps its previous content (random old bit)
  read    : physical 0 is read iff (I_cell + L_col) t_s / C_RBL > DV_REF + o_col
            I_cell = exp(mu + sd z_r + dlnI*s_arr) if stored 0 else I_self;  L_col from the other cells' data
  shared  : o_col ~ N(0, SIGMA_SA) per column (128 cells), s_arr ~ N(0, SIGMA_SYS) per sub-array,
            z_G ~ N(0,1) per chip (die-to-die, optional)
  "iid"   : same marginal per-bit probabilities (p0, p1, pw from the model) but every bit independent.
Draws are seeded by (map, tensor, plane) only, so maps are nested across V (Chandramoorthy et al., HPCA'19).
Options: polarity (store a plane inverted when most of its bits are 0: read faults hit stored 0s only),
         ecc (SEC-DED (72,64) per 64-bit row: rows with a single error are corrected; 8 check cells per row).
"""
import json, math, sys, os, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model"))
from build_model import params_at, CORNER_Z

SUB, R, C = 8192, 128, 64
BLK = 256                      # sub-arrays per GPU chunk (2 M bits)


class Model8T:
    def __init__(self, fn, cfg="tt_27"):
        self.m = json.load(open(fn))
        self.cfg = cfg
        self.V = self.m["V"]
        self._cache = {}

    def P(self, v, zG=0.0):
        """Model parameters at any VDD (linear interpolation between the 50 mV grid points)."""
        key = (round(v, 4), round(zG, 3))
        if key in self._cache:
            return self._cache[key]
        V = self.V
        j = max(0, min(len(V) - 2, int((v - V[0]) // (V[1] - V[0]))))
        a = (v - V[j]) / (V[j + 1] - V[j])
        P0, P1 = params_at(self.m, self.cfg, j, zG), params_at(self.m, self.cfg, j + 1, zG)
        lin = lambda k: (1 - a) * P0[k] + a * P1[k]
        lg = lambda k: math.exp((1 - a) * math.log(max(P0[k], 1e-30)) + a * math.log(max(P1[k], 1e-30)))
        P = dict(mu=lin("mu"), sd=lin("sd"), dlnI=lin("dlnI"), I_self=lg("I_self"), I_l0=lg("I_l0"), I_l1=lg("I_l1"),
                 C=lin("C"), mu_w=lin("mu_w"), sd_w=lin("sd_w"), t_s=lg("t_s"),
                 qz=[(1 - a) * x + a * y for x, y in zip(P0["qz"], P1["qz"])])
        self._cache[key] = P
        return P

    def marginal(self, v, zG=0.0):
        """(p0, p1, pw) for the i.i.d. comparison model, random data background (SA offset + sub-array shift integrated)."""
        P, m = self.P(v, zG), self.m
        o = torch.linspace(-6, 6, 121, dtype=torch.float64)[:, None] * m["SIGMA_SA"]
        s = torch.linspace(-5, 5, 21, dtype=torch.float64)[None, :] * m["SIGMA_SYS"]
        w = torch.exp(-0.5 * (o / m["SIGMA_SA"]) ** 2) * torch.exp(-0.5 * (s / m["SIGMA_SYS"]) ** 2); w /= w.sum()
        L = 63.5 * (P["I_l0"] + P["I_l1"])
        Ith = (m["DV_REF"] + o) * P["C"] / P["t_s"] - L
        x = torch.log(Ith.clamp(min=1e-30)) - P["dlnI"] * s
        zs = _interp(x, torch.tensor(P["qz"], dtype=torch.float64), torch.tensor(m["ZG"], dtype=torch.float64))
        p0 = torch.where(Ith > 0, torch.special.ndtr(zs), torch.zeros_like(zs))
        p1 = ((P["I_self"] + L) * P["t_s"] / P["C"] > m["DV_REF"] + o).double().expand_as(p0)
        pw = 0.5 * math.erfc(-(P["mu_w"] - math.log(m["T_W"])) / P["sd_w"] / math.sqrt(2))
        return float((p0 * w).sum()), float((p1 * w).sum()), pw


def _interp(x, xp, fp):
    """Piecewise-linear interpolation (xp increasing), constant-slope extrapolation at both ends."""
    i = torch.clamp(torch.bucketize(x.contiguous(), xp) - 1, 0, len(xp) - 2)
    x0, x1, f0, f1 = xp[i], xp[i + 1], fp[i], fp[i + 1]
    return f0 + (f1 - f0) * (x - x0) / (x1 - x0).clamp(min=1e-12)


def _gen(dev, *k):
    s = 0
    for x in k:
        s = (s * 1_000_003 + int(x)) % (2 ** 62)
    return torch.Generator(device=dev).manual_seed(s)


def inject_plane(bits, model, v, seed, tid, plane, kind="corr", zG=0.0, polarity=False, ecc=False, stats=None):
    """bits: uint8/int tensor of 0/1 (one bit plane of one tensor, flattened). Returns the bits as read back."""
    dev = bits.device
    n = bits.numel()
    A = (n + SUB - 1) // SUB
    x = torch.zeros(A * SUB, dtype=torch.uint8, device=dev)
    x[:n] = bits.to(torch.uint8)
    x = x.view(A, R, C)
    m, P = model.m, model.P(v, zG)
    out = torch.empty_like(x)
    lnTW = math.log(m["T_W"])
    if kind == "iid":
        p0, p1, pw = model.marginal(v, zG)
    else:
        ZGt = torch.tensor(m["ZG"], device=dev, dtype=torch.float32)
        QZt = torch.tensor(P["qz"], device=dev, dtype=torch.float32)
    for a0 in range(0, A, BLK):
        xb = x[a0:a0 + BLK]
        nb = xb.shape[0]
        pol = torch.zeros(nb, 1, 1, dtype=torch.uint8, device=dev)
        if polarity:
            pol = (xb.float().mean((1, 2), keepdim=True) < 0.5).to(torch.uint8)   # mostly zeros -> store inverted
        ph = xb ^ pol
        g = _gen(dev, seed, tid, plane, a0)
        if kind == "iid":
            u = torch.rand(xb.shape, device=dev, generator=g)
            uw = torch.rand(xb.shape, device=dev, generator=g)
            old = (torch.rand(xb.shape, device=dev, generator=g) < 0.5).to(torch.uint8)
            st = torch.where((uw < pw) & (old != ph), old, ph)
            flip = torch.where(st == 0, u < p0, u < p1)
            rd = st ^ flip.to(torch.uint8)
        else:
            z_r = torch.randn(xb.shape, device=dev, generator=g)
            z_w = torch.randn(xb.shape, device=dev, generator=g)
            old = (torch.rand(xb.shape, device=dev, generator=g) < 0.5).to(torch.uint8)
            o = torch.randn(nb, 1, C, device=dev, generator=g) * m["SIGMA_SA"]
            s = torch.randn(nb, 1, 1, device=dev, generator=g) * m["SIGMA_SYS"]
            wfail = (P["mu_w"] + P["sd_w"] * z_w) > lnTW
            st = torch.where(wfail & (old != ph), old, ph)
            n0 = (st == 0).sum(1, keepdim=True).float()
            L = (n0 - (st == 0).float()) * P["I_l0"] + (R - 1 - n0 + (st == 0).float()) * P["I_l1"]
            I = torch.where(st == 0, torch.exp(_interp(z_r, ZGt, QZt) + P["dlnI"] * s), torch.full_like(z_r, P["I_self"]))
            dv = (I + L) * (P["t_s"] / P["C"])
            rd = (dv <= m["DV_REF"] + o).to(torch.uint8)      # 1 = not discharged = physical 1
        lg = rd ^ pol
        if ecc:
            err = (lg != xb)
            ne = err.sum(2)                                                   # errors per 64-bit row
            pr = (ne.float().sum() / err.numel()).item()                      # check cells fail like data cells
            chk = (torch.rand(nb, R, 8, device=dev, generator=g) < pr).sum(2)
            fix = (ne + chk) == 1
            lg = torch.where(fix[..., None] & err, xb, lg)
        out[a0:a0 + BLK] = lg
    res = out.view(-1)[:n]
    if stats is not None:
        e = (res != bits.to(torch.uint8))
        stats["bits"] = stats.get("bits", 0) + n
        stats["err"] = stats.get("err", 0) + int(e.sum())
        stats["err01"] = stats.get("err01", 0) + int((e & (bits == 0)).sum())
    return res


def inject_codes(codes, w, modes, model, seed, tid, kind="corr", zG=0.0, polarity=False, ecc=False, stats=None):
    """codes: int32 1-D. modes: list of w VDDs (None or >=1.8 -> mode H, error free). Returns faulty codes."""
    out = codes.clone()
    for b in range(w):
        v = modes[b]
        if v is None or v >= 1.79:
            if stats is not None:
                stats["bits"] = stats.get("bits", 0) + codes.numel()
            continue
        bits = (codes >> b) & 1
        nb = inject_plane(bits, model, v, seed, tid, b, kind, zG, polarity, ecc, stats).to(torch.int32)
        out = (out & ~(1 << b)) | (nb << b)
    return out
