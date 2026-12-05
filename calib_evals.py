import glob, numpy as np, pandas as pd
from pathlib import Path

def nd(P):
    P = np.unique(P, axis=0)
    return P[[i for i, p in enumerate(P) if not any((q <= p).all() and (q < p).any() for q in P)]]

def hv(P, ref):
    P = nd(P); P = P[np.argsort(P[:, 0])]; h, prev = 0, ref[1]
    for x, y in P:
        h += (ref[0] - x) * (prev - y); prev = y
    return h

F = {}
for f in glob.glob("out/ev*/fronts/nsga2_cdom_*.csv"):
    d = pd.read_csv(f); d = d[d.v == 0]                 # solo soluciones factibles (R1)
    F[f] = (Path(f).parts[1], d[["f1", "f2"]].values)

allp = np.vstack([P for _, P in F.values()]); lo, hi = allp.min(0), allp.max(0)
res = {}
for tag, P in F.values():
    res.setdefault(tag, []).append(hv((P - lo) / (hi - lo), (1.1, 1.1)))

for tag, v in sorted(res.items(), key=lambda kv: int(kv[0][2:])):   # orden numérico: ev2000, ev5000, ev10000, ...
    print(f"{tag:8s} HV medio = {np.mean(v):.4f}   sd = {np.std(v):.4f}")