"""v1 SRAM fault model + quantized-weight injector (PyTorch, GPU).

Memory model: weights stored as INT8/INT4 codes (or raw FP16 bits) in an array of
sky130_sram_1kbyte_1rw1r_32x256_8 macros: 32-bit words, 256 words/macro, 2:1 column mux,
one sense amp per (macro, bit position). Scales / zero-points / LayerNorm / biases are
kept in the protected (high-power) mode and are not faulted in v1.

Per-bit fault physics (fit from SPICE MC of the dp_cell, see ../spice/analyse.py):
  stored 1 reads 0  if  SA_offset < -dV1_cell   or write-1 fails   or read disturb 1->0
  stored 0 reads 1  if  SA_offset >  dV0_cell   or write-0 fails   or read disturb 0->1
dV_cell ~ N(mu, s) per cell, SA_offset ~ N(0, sigma_sa) per (macro, bit) -> column-correlated.
All faults are persistent (stuck-at, data dependent). Same random draws at every voltage for a
given map seed -> fault maps are nested across voltage (Chandramoorthy et al., HPCA'19).
"""
import json, math, torch

WORD, WPM = 32, 256          # bits/word, words/macro
CH = 1 << 21                 # elements per chunk


def load_params(fn):
    P = json.load(open(fn))
    return {float(k): v for k, v in P["modes"].items()}


# ---------------------------------------------------------------- quantization
def quantize(W, bits, group=None):
    W = W.float()
    if W.dim() != 2:
        W = W.reshape(W.shape[0], -1)
    rows, cols = W.shape
    if group is None or cols % group:
        group = cols
    G = W.reshape(rows, cols // group, group)
    mn, mx = G.amin(-1, keepdim=True), G.amax(-1, keepdim=True)
    qmax = 2 ** bits - 1
    scale = (mx - mn).clamp(min=1e-8) / qmax
    zp = torch.round(-mn / scale)
    q = torch.clamp(torch.round(G / scale) + zp, 0, qmax).to(torch.uint8)
    return dict(q=q.reshape(-1), scale=scale, zp=zp, shape=(rows, cols // group, group), bits=bits)


def dequant(Q, q=None):
    q = Q["q"] if q is None else q
    G = (q.reshape(Q["shape"]).float() - Q["zp"]) * Q["scale"]
    return G.reshape(Q["shape"][0], -1)


# ---------------------------------------------------------------- fault injection on codes
def _bits(x, w):
    k = torch.arange(w, device=x.device, dtype=torch.int32)
    return (x[:, None] >> k) & 1, k


def _pack(b, k):
    return (b.to(torch.int32) << k).sum(1)


def uniform_flip(codes, w, ber, gen):
    """codes: int32 1-D (values < 2**w). Flip each bit independently with prob ber."""
    out = torch.empty_like(codes)
    for s in range(0, codes.numel(), CH):
        c = codes[s:s + CH]
        b, k = _bits(c, w)
        f = (torch.rand(b.shape, device=c.device, generator=gen) < ber).to(torch.int32)
        out[s:s + CH] = _pack(b ^ f, k)
    return out


class SramMemory:
    """Holds the per-map random state (SA offsets) for one whole-model memory image."""

    def __init__(self, total_bits, seed, device):
        self.seed, self.device = seed, device
        n_sa = (total_bits // (WORD * WPM) + 2) * WORD
        g = torch.Generator(device=device).manual_seed(seed)
        self.z_sa = torch.randn(n_sa, device=device, generator=g)

    def inject(self, codes, w, base_bit, mode_of_bit, tensor_id):
        """mode_of_bit: list of w param dicts (index 0 = LSB). Returns faulty codes."""
        dev = codes.device
        f = lambda key: torch.tensor([m[key] for m in mode_of_bit], device=dev)
        mu1, s1, mu0, s0 = f("mu1"), f("s1"), f("mu0"), f("s0")
        keep1 = (1 - f("pw1")) * (1 - f("prd1"))
        keep0 = (1 - f("pw0")) * (1 - f("prd0"))
        ssa = f("sigma_sa")
        out = torch.empty_like(codes)
        gen = torch.Generator(device=dev)
        for ci, s in enumerate(range(0, codes.numel(), CH)):
            c = codes[s:s + CH]
            b, k = _bits(c, w)
            i = torch.arange(s, s + c.numel(), device=dev, dtype=torch.int64)
            g = base_bit + i[:, None] * w + k[None, :].to(torch.int64)
            word = g // WORD
            sa = (word // WPM) * WORD + (g % WORD)
            off = self.z_sa[sa] * ssa
            gen.manual_seed(self.seed * 1_000_003 + tensor_id * 7919 + ci)
            u1 = torch.rand(b.shape, device=dev, generator=gen)
            u0 = torch.rand(b.shape, device=dev, generator=gen)
            p1 = 1 - (1 - torch.special.ndtr((-mu1 - off) / s1)) * keep1      # stored 1 -> reads 0
            p0 = 1 - (1 - torch.special.ndtr((off - mu0) / s0)) * keep0       # stored 0 -> reads 1
            nb = torch.where(b == 1, (u1 >= p1).to(torch.int32), (u0 < p0).to(torch.int32))
            out[s:s + CH] = _pack(nb, k)
        return out


def effective_ber(mode):
    """Average per-bit error probability for random data (analytic, used for reporting)."""
    sd1 = math.sqrt(mode["s1"] ** 2 + mode["sigma_sa"] ** 2)
    sd0 = math.sqrt(mode["s0"] ** 2 + mode["sigma_sa"] ** 2)
    n = lambda x: 0.5 * math.erfc(-x / math.sqrt(2))
    p1 = 1 - (1 - n(-mode["mu1"] / sd1)) * (1 - mode["pw1"]) * (1 - mode["prd1"])
    p0 = 1 - (1 - n(-mode["mu0"] / sd0)) * (1 - mode["pw0"]) * (1 - mode["prd0"])
    return 0.5 * (p1 + p0)
