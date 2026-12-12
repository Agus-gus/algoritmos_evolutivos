import glob, pandas as pd, numpy as np
def frac_nd(P):
    return np.mean([not any((q <= p).all() and (q < p).any() for q in P) for p in P])
for cfg in ["nsga2_cdom", "spea2_soft"]:
    r = []
    for f in glob.glob(f"out/paso_normal/fronts/{cfg}_*.csv"):
        d = pd.read_csv(f); d = d[d.v == 0]
        r.append(frac_nd(d[["f1", "f2"]].values))
    print(cfg, f"fracción no dominada del frente devuelto: {100*np.mean(r):.0f}%")