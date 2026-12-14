"""Compara configuraciones en el horizonte rodante a partir de las filas de rolling_summary.csv (una por corrida).
Uso:  python analysis_rolling.py <csv> [prefijo_de_tag] [juntar]
  prefijo_de_tag : solo las filas cuyo escenario empieza con ese texto (p. ej. final, vent_, piloto)
  juntar         : compara TODAS las configuraciones entre sí aunque tengan distinto tag/escenario (p. ej. ventanas w1/w3/w6,
                   o una misma configuración con presupuestos distintos); en este modo no se compara contra el voraz.
Métricas: horas_llenas, f1_real, dist_total, desbordes, v_total, cpu_s. 'greedy' es determinista (1 corrida): se lo compara con
Wilcoxon de una muestra (n >= 6) y con la proporción de corridas que lo mejoran.
Desbordes y v_total son conteos casi siempre en 0: se reportan como 'corridas con >0 / total' y se comparan con Fisher exacto;
las pruebas que no tienen sentido con datos constantes se omiten ('n/a') en vez de dar nan."""
import sys, itertools, warnings
import numpy as np, pandas as pd
from scipy import stats

warnings.simplefilter("ignore", RuntimeWarning)
f = sys.argv[1] if len(sys.argv) > 1 else "out/rolling_summary.csv"
prefijo = sys.argv[2] if len(sys.argv) > 2 else ""
juntar = "juntar" in sys.argv[3:]
df = pd.read_csv(f)
if prefijo: df = df[df.escenario.str.startswith(prefijo)]
if df.empty: sys.exit("no hay filas con ese prefijo")
df = df.copy()
df["tag"] = df.escenario.str.split(" | ", regex=False).str[0]
df["cfg"] = df.alg + "|" + df.escenario.str.extract(r"pen=(\w+)")[0].fillna("")
df["grupo"] = df.escenario.map(lambda e: e.split(" | ")[0] + " | " + e.split(" | ")[-1])   # tag + parámetros de escenario
if juntar:
    df = df[df.alg != "greedy"].copy()
    df["cfg"] = df.tag + " : " + df.cfg
    df["grupo"] = "todos los tags juntos"

METRICS = ["horas_llenas", "f1_real", "dist_total", "desbordes", "v_total", "cpu_s"]
COUNTS = {"desbordes", "v_total"}
pd.set_option("display.width", 250)
print(df.groupby(["grupo", "cfg"])[METRICS].agg(["mean", "std"]).round(1).to_string())

def a12(x, y):                                    # P(x mejor que y), minimizando
    x, y = np.asarray(x), np.asarray(y)
    return ((x[:, None] < y[None]).sum() + 0.5 * (x[:, None] == y[None]).sum()) / (len(x) * len(y))

def p_shapiro(v):
    v = np.asarray(v)
    if len(v) < 3: return "n/a (n<3)"
    return "n/a (constante)" if np.ptp(v) == 0 else f"{stats.shapiro(v).pvalue:.3f}"

def p_wilcoxon(v, g):
    d = np.asarray(v) - g
    if len(d) < 6: return "n/a (n<6)"
    if not np.any(d != 0): return "n/a (todo igual al voraz)"
    try: return f"{stats.wilcoxon(d).pvalue:.4g}"
    except ValueError: return "n/a"

def p_mwu(x, y):
    x, y = np.asarray(x), np.asarray(y)
    if len(x) < 2 or len(y) < 2: return "n/a (n<2)"
    if np.ptp(np.concatenate([x, y])) == 0: return "n/a (idénticos)"
    return f"{stats.mannwhitneyu(x, y).pvalue:.4g}"

def p_fisher(x, y):
    k1, k2, n1, n2 = int((np.asarray(x) > 0).sum()), int((np.asarray(y) > 0).sum()), len(x), len(y)
    if k1 + k2 == 0: return "n/a (ninguna corrida con >0)"
    return f"{stats.fisher_exact([[k1, n1 - k1], [k2, n2 - k2]])[1]:.4g}"

for esc, g in df.groupby("grupo"):
    print("\n#####", esc)
    gr = g[g.alg == "greedy"]
    cfgs = {c: d for c, d in g[g.alg != "greedy"].groupby("cfg")}
    for m in METRICS:
        print(f"\n== {m} ==")
        gv = gr[m].iloc[0] if len(gr) else None
        for c, d in cfgs.items():
            v = d[m].values
            if m in COUNTS:
                line = f"{c}: corridas con >0: {int((v > 0).sum())} de {len(v)} | media={v.mean():.2f} máx={v.max():.0f}"
                if gv is not None:
                    line += f" | voraz={gv:.0f}; corridas peores que el voraz: {100 * (v > gv).mean():.0f}%"
            else:
                line = f"{c}: media={v.mean():.1f} sd={(v.std(ddof=1) if len(v) > 1 else 0):.1f} Shapiro p={p_shapiro(v)}"
                if gv is not None and m != "cpu_s":
                    line += f" | voraz={gv:.1f}, mejoran al voraz el {100 * (v < gv).mean():.0f}% de las corridas, Wilcoxon p={p_wilcoxon(v, gv)}"
            print(line)
        names = list(cfgs)
        if len(names) >= 3:
            vals = [cfgs[c][m].values for c in names]
            kw = "n/a (idénticos)" if np.ptp(np.concatenate(vals)) == 0 else f"{stats.kruskal(*vals).pvalue:.4g}"
            print("Kruskal-Wallis p=" + kw)
        for c1, c2 in itertools.combinations(names, 2):
            x, y = cfgs[c1][m].values, cfgs[c2][m].values
            if m in COUNTS:
                print(f"{c1} vs {c2}: Fisher (proporción de corridas con >0) p={p_fisher(x, y)}")
            else:
                print(f"{c1} vs {c2}: Mann-Whitney p={p_mwu(x, y)}, A12(P[{c1} mejor])={a12(x, y):.3f}")