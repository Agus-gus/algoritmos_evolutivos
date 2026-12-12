import glob, pandas as pd, numpy as np

for esc in ["normal", "pico", "reducida", "picored"]:
    g = pd.read_csv(f"out/paso_{esc}/fronts/greedy.csv").iloc[0]
    print(f"\n== {esc}: voraz f1={g.f1:.0f} f2={g.f2:.0f} v={g.v:.0f}")
    for cfg in ["nsga2_cdom", "nsga2_soft", "spea2_cdom", "spea2_soft"]:
        dom, vmin, f1v, feas = [], [], [], []
        for f in sorted(glob.glob(f"out/paso_{esc}/fronts/{cfg}_*.csv")):
            d = pd.read_csv(f)
            ok = (d.v <= g.v) & (d.f1 <= g.f1) & (d.f2 <= g.f2) & ((d.v < g.v) | (d.f1 < g.f1) | (d.f2 < g.f2))
            dom.append(ok.any())
            vmin.append(d.v.min()); f1v.append(d[d.v == d.v.min()].f1.min()); feas.append((d.v == 0).mean())
        print(f"{cfg:11s} domina al voraz en {100*np.mean(dom):3.0f}% | v mínimo (mediana)={np.median(vmin):.0f} "
              f"| f1 con ese v (mediana)={np.median(f1v):.0f} | soluciones factibles {100*np.mean(feas):.0f}%")