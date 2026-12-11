import sys, glob, numpy as np, pandas as pd
from pathlib import Path

tags = sys.argv[1:] or sorted({Path(p).parts[1] for p in glob.glob("out/*/fronts/nsga2_cdom_*.csv")})

def nd(P):
    P = np.unique(P, axis=0)
    return P[[i for i, p in enumerate(P) if not any((q <= p).all() and (q < p).any() for q in P)]]

def hv(P, ref):
    P = nd(P); P = P[np.argsort(P[:, 0])]; h, prev = 0, ref[1]
    for x, y in P:
        h += (ref[0] - x) * (prev - y); prev = y
    return h

F = []
for tag in tags:
    for f in glob.glob(f"out/{tag}/fronts/nsga2_cdom_*.csv"):
        d = pd.read_csv(f); d = d[d.v == 0]
        F.append((tag, d[["f1", "f2"]].values))

allp = np.vstack([P for _, P in F]); lo, hi = allp.min(0), allp.max(0)
res = {}
for tag, P in F:
    res.setdefault(tag, []).append(hv((P - lo) / (hi - lo), (1.1, 1.1)))
for tag in tags:
    print(f"{tag:10s} HV medio = {np.mean(res[tag]):.4f}   sd = {np.std(res[tag]):.4f}")