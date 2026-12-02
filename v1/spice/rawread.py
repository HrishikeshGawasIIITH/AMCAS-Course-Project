"""Minimal ngspice binary raw reader (real transient)."""
import numpy as np
def read_raw(fn):
    b = open(fn, "rb").read()
    i = b.index(b"Binary:\n") + len(b"Binary:\n")
    hdr = b[:i].decode(errors="ignore").splitlines()
    nv = int(next(l for l in hdr if l.startswith("No. Variables")).split(":")[1])
    npnt = int(next(l for l in hdr if l.startswith("No. Points")).split(":")[1])
    k = hdr.index("Variables:")
    names = [hdr[k + 1 + j].split()[1].lower() for j in range(nv)]
    d = np.frombuffer(b[i:i + 8 * nv * npnt], dtype=np.float64).reshape(npnt, nv)
    return {n: d[:, j] for j, n in enumerate(names)}
