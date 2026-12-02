"""Compara algoritmos en el horizonte rodante a partir de out/rolling_summary.csv (una fila por corrida).
Uso: python analysis_rolling.py [out/rolling_summary.csv] [tag]      (pip install pandas numpy scipy)
Métricas: horas_llenas, f1_real, desbordes, v_total, dist_total, cpu_s. 'greedy' es determinista (1 corrida): se lo
compara con el resto por Wilcoxon de una muestra y proporción de corridas que lo mejoran."""
import sys, itertools
import numpy as np, pandas as pd
from scipy import stats

f = sys.argv[1] if len(sys.argv) > 1 else "out/rolling_summary.csv"
df = pd.read_csv(f)
if len(sys.argv) > 2: df = df[df.escenario.str.startswith(sys.argv[2])]
METRICS = ["horas_llenas", "f1_real", "desbordes", "v_total", "dist_total", "cpu_s"]
df["cfg"] = df.alg + "|" + df.escenario.str.extract(r"pen=(\w+)")[0].fillna("")
df["grupo"] = df.escenario.map(lambda e: e.split(" | ")[0] + " | " + e.split(" | ")[-1])   # tag + parámetros de escenario (el voraz cae en el mismo grupo)
print(df.groupby(["grupo", "cfg"])[METRICS].agg(["mean", "std"]).round(1).to_string())

def a12(x, y):
    x, y = np.asarray(x), np.asarray(y)
    return ((x[:, None] < y[None]).sum() + 0.5 * (x[:, None] == y[None]).sum()) / (len(x) * len(y))   # P(x mejor) minimizando

for esc, g in df.groupby("grupo"):
    print("\n#####", esc)
    gr = g[g.alg == "greedy"]; moea = {c: d for c, d in g[g.alg != "greedy"].groupby("cfg")}
    for m in ["horas_llenas", "f1_real", "dist_total", "desbordes"]:
        print(f"\n== {m} ==")
        for c, d in moea.items():
            v = d[m].values
            sh = stats.shapiro(v).pvalue if len(v) >= 3 else float("nan")
            line = f"{c}: media={v.mean():.1f} sd={v.std(ddof=1) if len(v)>1 else 0:.1f} Shapiro p={sh:.3f}"
            if len(gr):
                gv = gr[m].iloc[0]
                better = (v < gv).mean()
                w = stats.wilcoxon(v - gv).pvalue if len(v) >= 6 and np.any(v != gv) else float("nan")
                line += f" | voraz={gv:.1f}, mejoran al voraz el {100*better:.0f}% de las corridas, Wilcoxon p={w:.4g}"
            print(line)
        cfgs = list(moea)
        if len(cfgs) >= 3: print("Kruskal-Wallis p=%.4g" % stats.kruskal(*[moea[c][m].values for c in cfgs]).pvalue)
        for c1, c2 in itertools.combinations(cfgs, 2):
            x, y = moea[c1][m].values, moea[c2][m].values
            if len(x) > 1 and len(y) > 1:
                print(f"{c1} vs {c2}: Mann-Whitney p={stats.mannwhitneyu(x, y).pvalue:.4g}, A12(P[{c1} mejor])={a12(x, y):.3f}")
