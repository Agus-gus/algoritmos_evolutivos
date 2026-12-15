#!/usr/bin/env python3
"""generar_informe.py — arma UN documento HTML autocontenido con las respuestas de cada experimento.

Uso (desde la carpeta del proyecto, la que tiene out/, out_g/, out_n_cdom_0/, ...):
    python generar_informe.py                       # escribe resultados/informe_experimentos.html
    python generar_informe.py <carpeta> <salida.html>

Qué hace: busca todos los rolling_summary.csv (out*/, calib_out/), los frentes de Experiment (*/paso_*/fronts, */ev*/fronts, ...)
y las corridas con plan.csv / estado.csv / pasos.csv, y por cada experimento calcula las tablas y pruebas estadísticas, dibuja los
gráficos y escribe una "lectura" automática. Si falta algún experimento, esa sección dice "no encontrado" y el resto sigue.
El HTML no depende de nada externo: se abre con el navegador, se manda tal cual, y con Ctrl+P se guarda como PDF.
Requiere: pandas numpy scipy matplotlib
"""
import sys, re, io, base64, html, itertools, warnings, traceback
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.simplefilter("ignore")
BASE = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else BASE / "resultados" / "informe_experimentos.html"
LOG, SUMMARY = [], []          # LOG: qué se encontró/omitió | SUMMARY: frases clave para el resumen ejecutivo


# ============================================================ formato
def num(x, nd=0, signed=False):
    if x is None or (isinstance(x, (float, np.floating)) and np.isnan(x)):
        return "–"
    s = f"{x:,.{nd}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    if signed and x > 0:
        s = "+" + s
    return s.replace("-", "−")

def pct(x, nd=1):
    if x is not None and not (isinstance(x, float) and np.isnan(x)) and round(x, nd) == 0:
        x = 0.0
    return num(x, nd, signed=True) + " %"

def peq(p):
    """'p = 0,067' o 'p < 0,001' (sin el '=' delante del '<')."""
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "p = n/a"
    return "p < 0,001" if p < 0.001 else "p = " + pv(p)

def pv(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "n/a"
    return "<0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")

def ms(v, nd=0):
    v = np.asarray(v, dtype=float)
    return f"{num(v.mean(), nd)} ± {num(v.std(ddof=1) if len(v) > 1 else 0, nd)}"

NAMES = {"nsga2|cdom": "NSGA-II (cdom)", "nsga2|soft": "NSGA-II (soft)", "spea2|cdom": "SPEA-2 (cdom)", "spea2|soft": "SPEA-2 (soft)",
         "mono_f1|f1": "Mono-objetivo (f1)", "mono_sum|sum": "Mono-objetivo (suma ponderada)", "mono|f1": "Mono-objetivo (f1)",
         "mono|sum": "Mono-objetivo (suma ponderada)", "greedy|": "Voraz"}

def nm(c):
    if c in NAMES:
        return NAMES[c]
    return NAMES.get(c.replace("_", "|", 1), c)      # "nsga2_cdom" (frentes) -> "nsga2|cdom"; las etiquetas desconocidas quedan como están


# ============================================================ estadística
def a12(x, y):
    x, y = np.asarray(x), np.asarray(y)
    return ((x[:, None] < y[None]).sum() + 0.5 * (x[:, None] == y[None]).sum()) / (len(x) * len(y))   # P(x mejor), minimizando

def mwu(x, y):
    x, y = np.asarray(x), np.asarray(y)
    if len(x) < 2 or len(y) < 2 or np.ptp(np.concatenate([x, y])) == 0:
        return None
    return float(stats.mannwhitneyu(x, y).pvalue)

def wilc(v, g):
    d = np.asarray(v) - g
    if len(d) < 6 or not np.any(d != 0):
        return None
    try:
        return float(stats.wilcoxon(d).pvalue)
    except ValueError:
        return None

def holm(ps):
    idx = [i for i, p in enumerate(ps) if p is not None]
    out = list(ps)
    run, m = 0.0, len(idx)
    for k, i in enumerate(sorted(idx, key=lambda i: ps[i])):
        run = max(run, min(1.0, (m - k) * ps[i]))
        out[i] = run
    return out

def pairs_table(groups, lower_better=True, label="A"):
    """groups: dict nombre -> valores. Mann-Whitney por pares con Holm y Â12."""
    names = list(groups)
    pairs = list(itertools.combinations(names, 2))
    ps = [mwu(groups[a], groups[b]) for a, b in pairs]
    ph = holm(ps)
    rows = []
    for (a, b), p, q in zip(pairs, ps, ph):
        x, y = groups[a], groups[b]
        e = a12(x, y) if lower_better else a12(y, x)
        rows.append({"A": nm(a), "B": nm(b), "p (Mann-Whitney)": pv(p), "p ajustado (Holm)": pv(q), f"Â12: prob. de que A sea mejor": num(e, 2)})
    return pd.DataFrame(rows)


# ============================================================ HTML
def esc(t):
    return html.escape(str(t))

class Doc:
    def __init__(self):
        self.parts, self.toc, self.n = [], [], 0
    def h2(self, t):
        self.n += 1
        self.toc.append((f"s{self.n}", t))
        self.parts.append(f'<h2 id="s{self.n}">{esc(t)}</h2>')
    def h3(self, t):
        self.parts.append(f"<h3>{esc(t)}</h3>")
    def p(self, t, raw=False):
        self.parts.append(f"<p>{t if raw else esc(t)}</p>")
    def note(self, items, title="Lectura"):
        items = [items] if isinstance(items, str) else items
        li = "".join(f"<li>{esc(i)}</li>" for i in items)
        self.parts.append(f'<div class="note"><b>{esc(title)}</b><ul>{li}</ul></div>')
    def warn(self, t):
        self.parts.append(f'<div class="warn">{esc(t)}</div>')
    def pre(self, t):
        self.parts.append(f"<pre>{esc(t)}</pre>")
    def table(self, df, caption=None):
        if df is None or len(df) == 0:
            self.warn("(tabla vacía)")
            return
        cap = f"<div class='cap'>{esc(caption)}</div>" if caption else ""
        self.parts.append(cap + df.to_html(index=False, border=0, classes="t", escape=True, na_rep="–"))
    def fig(self, fig, caption=None):
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
        plt.close(fig)
        b = base64.b64encode(buf.getvalue()).decode()
        cap = f"<div class='cap'>{esc(caption)}</div>" if caption else ""
        self.parts.append(f'<div class="fig"><img src="data:image/png;base64,{b}">{cap}</div>')

CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;max-width:1050px;margin:2em auto;padding:0 1em;color:#1f2430;line-height:1.5}
h1{margin-bottom:.1em} h2{margin-top:2.2em;border-bottom:2px solid #d9dde7;padding-bottom:.2em} h3{margin-top:1.4em}
table.t{border-collapse:collapse;font-size:.88em;margin:.6em 0 1em;width:100%} .t th{background:#eef1f7;text-align:left;padding:5px 8px}
.t td{padding:4px 8px;border-bottom:1px solid #e6e9f0} .t tr:hover td{background:#fafbfd}
.note{background:#eef6ee;border-left:4px solid #4c9a4c;padding:.5em 1em;margin:1em 0} .note ul{margin:.3em 0 .3em 1.1em;padding:0}
.warn{background:#fff6e5;border-left:4px solid #e0a020;padding:.5em 1em;margin:1em 0}
.cap{font-size:.82em;color:#59607a;margin:.4em 0} .fig{margin:1em 0} .fig img{max-width:100%}
pre{background:#f4f5f9;padding:.8em;overflow:auto;font-size:.82em} .meta{color:#59607a;font-size:.9em} nav ul{columns:2}
"""

def safe(doc, title, fn):
    """Cada experimento se genera por separado: si uno falla, el resto del informe sigue."""
    doc.h2(title)
    try:
        r = fn(doc)
        if r is False:
            LOG.append(f"- {title}: no encontrado (se omite)")
        else:
            LOG.append(f"- {title}: ok")
    except Exception as e:
        traceback.print_exc()
        doc.warn(f"No se pudo generar esta sección: {e}")
        LOG.append(f"- {title}: ERROR ({e})")


# ============================================================ carga de datos

def _read_rolling_csv(path):
    try:
        return pd.read_csv(path)
    except pd.errors.ParserError:
        with open(path, encoding="utf-8", errors="replace") as fh:
            rows = [line.rstrip("\r\n").split(",") for line in fh if line.strip()]
        if not rows:
            return pd.DataFrame()
        header = rows[0]
        ncols = len(header)
        clean = [r[:ncols] for r in rows[1:] if len(r) == ncols]
        df = pd.DataFrame(clean, columns=header)
        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="ignore")
        return df

def load_rolling():
    frames = []
    for f in sorted(BASE.glob("*/rolling_summary.csv")):
        try:
            d = _read_rolling_csv(f)
            d["fuente"] = f.parent.name
            frames.append(d)
        except Exception as e:
            LOG.append(f"- no se pudo leer {f}: {e}")
    if not frames:
        return pd.DataFrame()
    d = pd.concat(frames, ignore_index=True).drop_duplicates(subset=["alg", "seed", "escenario"], keep="last")
    d["tag"] = d.escenario.str.split(" | ", regex=False).str[0]
    d["pen"] = d.escenario.str.extract(r"pen=(\w+)")[0].fillna("")
    d["cfg"] = d.alg + "|" + d.pen
    d["desc"] = d.escenario.map(lambda e: e.split(" | ")[-1])
    d["grupo"] = d.tag + " | " + d.desc
    return d

ROLL = pd.DataFrame()

def front_dirs():
    """tag -> carpeta fronts (prefiere out/ sobre calib_out/ y el resto)."""
    found = {}
    for fr in sorted(BASE.glob("*/*/fronts")):
        tag, top = fr.parent.name, fr.parent.parent.name
        if tag not in found or top == "out":
            found[tag] = fr
    return found

FRONTS = {}

def run_dirs(tag_glob):
    return sorted(BASE.glob(f"*/{tag_glob}"))


# ============================================================ frentes (un paso)
def nd(P):
    """No dominados en 2D (minimización) en O(n log n): ordenados por f1, se queda con los que bajan f2."""
    P = np.unique(P, axis=0)                                  # ordena por f1 y luego f2, sin duplicados
    keep, best = [], np.inf
    for i in range(len(P)):
        if P[i, 1] < best:
            keep.append(i); best = P[i, 1]
    return P[keep]

def hv2d(P, ref):
    P = nd(P)
    P = P[np.argsort(P[:, 0])]
    h, prev = 0.0, ref[1]
    for x, y in P:
        h += max(0.0, ref[0] - x) * max(0.0, prev - y)
        prev = min(prev, y)
    return h

def igd_plus(P, R):
    return float(np.mean([np.min(np.sqrt((np.maximum(P - z, 0) ** 2).sum(1))) for z in R]))

def read_fronts(fdir):
    runs = {}
    for f in sorted(Path(fdir).glob("*_*_*.csv")):
        cfg = f.stem.rsplit("_", 1)[0]
        try:
            d = pd.read_csv(f)
        except Exception:
            continue
        if {"f1", "f2", "v"} <= set(d.columns) and len(d):
            runs.setdefault(cfg, []).append(d)
    g = None
    if (Path(fdir) / "greedy.csv").exists():
        g = pd.read_csv(Path(fdir) / "greedy.csv").iloc[0]
    return runs, g

def analyze_fronts(runs, g, incluir_infactibles=False):
    sel, meta = {}, []
    for cfg, lst in runs.items():
        for i, d in enumerate(lst):
            dd = d if incluir_infactibles else d[d.v == 0]
            meta.append((cfg, i, len(d), int((d.v == 0).sum())))
            if len(dd):
                sel[(cfg, i)] = dd[["f1", "f2"]].values
    if not sel:
        return None, None
    allp = np.vstack(list(sel.values()))
    lo, hi = allp.min(0), allp.max(0)
    norm = lambda P: (P - lo) / (hi - lo + 1e-12)
    ref = np.array([1.1, 1.1])
    R = nd(norm(allp))
    df = pd.DataFrame([dict(cfg=c, run=i, HV=hv2d(norm(P), ref), IGD=igd_plus(norm(P), R), size=len(P)) for (c, i), P in sel.items()])
    df = df.merge(pd.DataFrame(meta, columns=["cfg", "run", "ntot", "nfeas"]), on=["cfg", "run"])
    df["pct_fact"] = 100 * df.nfeas / df.ntot.clip(lower=1)
    gh = None
    if g is not None:
        gp = norm(np.array([[g.f1, g.f2]]))
        gh = (hv2d(gp, ref), igd_plus(gp, R))
    return df, gh

def dominance_table(runs, g):
    rows = []
    for cfg, lst in sorted(runs.items()):
        dom, vmin, f1v, feas = [], [], [], []
        for d in lst:
            ok = (d.v <= g.v) & (d.f1 <= g.f1) & (d.f2 <= g.f2) & ((d.v < g.v) | (d.f1 < g.f1) | (d.f2 < g.f2))
            dom.append(bool(ok.any()))
            vmin.append(d.v.min())
            f1v.append(d[d.v == d.v.min()].f1.min())
            feas.append((d.v == 0).mean())
        rows.append({"Configuración": nm(cfg), "Corridas": len(lst), "Domina al voraz": f"{100 * np.mean(dom):.0f} %",
                     "v mínimo (mediana)": num(np.median(vmin), 0), "f1 con ese v (mediana)": num(np.median(f1v), 0),
                     "Soluciones factibles": f"{100 * np.mean(feas):.0f} %"})
    return pd.DataFrame(rows)

def front_section(doc, tag, fdir):
    runs, g = read_fronts(fdir)
    if not runs:
        doc.p("Sin frentes en esta carpeta.")
        return
    todas_infactibles = all((d.v > 0).all() for lst in runs.values() for d in lst)
    sin_fact = [c for c, lst in runs.items() if all((d.v > 0).all() for d in lst)]
    incl = bool(sin_fact)
    df, gh = analyze_fronts(runs, g, incluir_infactibles=incl)
    if incl:
        doc.warn(f"Las configuraciones {', '.join(nm(c) for c in sin_fact)} no tienen NINGUNA solución factible (v = 0) en este escenario: "
                 "el sistema está sobrecargado y R1 no se puede cumplir. Para HV e IGD+ se incluyeron las soluciones infactibles; "
                 "la tabla de dominancia (v, f1, f2) es la comparación más justa.")
    if df is not None:
        tab = df.groupby("cfg").agg(HV=("HV", lambda x: ms(x, 3)), IGDp=("IGD", lambda x: ms(x, 3)), n=("run", "count"),
                                    tam=("size", "mean"), fact=("pct_fact", "mean")).reset_index()
        tab = pd.DataFrame({"Configuración": tab.cfg.map(nm), "Corridas": tab.n, "HV (↑ mejor)": tab.HV, "IGD+ (↓ mejor)": tab.IGDp,
                            "Tamaño del frente": tab.tam.map(lambda x: num(x, 0)), "% soluciones factibles": tab.fact.map(lambda x: num(x, 0))})
        if gh is not None:
            tab.loc[len(tab)] = ["Voraz (1 punto)", 1, num(gh[0], 3), num(gh[1], 3), "1", "–"]
        doc.table(tab, f"Hipervolumen e IGD+ ({tag}); normalizados con todos los frentes de la carpeta")
        groups_hv = {c: d.HV.values for c, d in df.groupby("cfg")}
        if len(groups_hv) >= 2:
            doc.table(pairs_table(groups_hv, lower_better=False), "Comparaciones por pares en hipervolumen (Mann-Whitney con ajuste de Holm)")
        # lectura
        best = max(groups_hv, key=lambda c: groups_hv[c].mean())
        txt = [f"Mayor hipervolumen medio: {nm(best)} ({num(groups_hv[best].mean(), 3)})."]
        others = sorted([c for c in groups_hv if c != best], key=lambda c: -groups_hv[c].mean())
        if others:
            p = mwu(groups_hv[best], groups_hv[others[0]])
            txt.append(f"Contra {nm(others[0])} (segundo): Mann-Whitney {peq(p)}, Â12 (prob. de que {nm(best)} sea mejor) = "
                       f"{num(1 - a12(groups_hv[best], groups_hv[others[0]]), 2)}" + (" → diferencia estadísticamente distinguible." if p is not None and p < 0.05 else " → no se distinguen al 5 %."))
        eq = [c for c in groups_hv if c.endswith("_soft") and c.replace("_soft", "_cdom") in groups_hv]
        for c in eq:
            c2 = c.replace("_soft", "_cdom")
            if len(groups_hv[c]) == len(groups_hv[c2]) and np.allclose(sorted(groups_hv[c]), sorted(groups_hv[c2])):
                txt.append(f"{nm(c)} y {nm(c2)} dan resultados idénticos: R1 no se activa en este escenario, por lo que ambas formas de manejarla son equivalentes.")
        doc.note(txt)
    dt = None
    if g is not None:
        dt = dominance_table(runs, g)
        doc.table(dt, f"¿El frente domina al plan voraz? (voraz: f1 = {num(g.f1)}, f2 = {num(g.f2)}, v = {num(g.v)})")
    return dt


# ============================================================ semana rodante
def compare_table(g):
    gr = g[g.alg == "greedy"]
    gv = gr.iloc[0] if len(gr) else None
    rows = []
    if gv is not None:
        rows.append({"Configuración": "Voraz (referencia)", "Corridas": 1, "Horas llenas": num(gv.horas_llenas), "Δ horas vs voraz": "–",
                     "Distancia total": num(gv.dist_total), "Δ dist vs voraz": "–",
                     "Desbordes (corridas con >0)": f"{int(gv.desbordes > 0)} de 1", "CPU por semana (s)": "–"})
    for cfg, d in sorted(g[g.alg != "greedy"].groupby("cfg")):
        r = {"Configuración": nm(cfg), "Corridas": len(d), "Horas llenas": ms(d.horas_llenas), "Δ horas vs voraz": "–",
             "Distancia total": ms(d.dist_total), "Δ dist vs voraz": "–",
             "Desbordes (corridas con >0)": f"{int((d.desbordes > 0).sum())} de {len(d)}", "CPU por semana (s)": num(d.cpu_s.mean(), 0)}
        if gv is not None:
            r["Δ horas vs voraz"] = pct(100 * (d.horas_llenas.mean() / gv.horas_llenas - 1))
            r["Δ dist vs voraz"] = pct(100 * (d.dist_total.mean() / gv.dist_total - 1))
        rows.append(r)
    return pd.DataFrame(rows)

def rolling_boxplot(g, metric, ylabel):
    gr = g[g.alg == "greedy"]
    groups = {c: d[metric].values for c, d in sorted(g[g.alg != "greedy"].groupby("cfg"))}
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ax.boxplot(list(groups.values()), showmeans=True)
    ax.set_xticks(range(1, len(groups) + 1))
    ax.set_xticklabels([nm(c).replace(" (", "\n(") for c in groups])      # compatible con cualquier versión de matplotlib
    if len(gr):
        ax.axhline(gr[metric].iloc[0], color="#c0392b", ls="--", label="voraz")
        ax.legend()
    ax.set_ylabel(ylabel)
    ax.grid(alpha=.3)
    return fig

def rolling_block(doc, g, plots=True):
    """Tabla comparativa + pruebas + gráficos + lectura para un grupo (mismo tag y mismos parámetros de escenario)."""
    doc.table(compare_table(g))
    gr = g[g.alg == "greedy"]
    gv = gr.horas_llenas.iloc[0] if len(gr) else None
    moea = {c: d for c, d in sorted(g[g.alg != "greedy"].groupby("cfg"))}
    if len(moea) >= 2:
        doc.table(pairs_table({c: d.horas_llenas.values for c, d in moea.items()}), "Comparación por pares: horas llenas (menos es mejor)")
        doc.table(pairs_table({c: d.dist_total.values for c, d in moea.items()}), "Comparación por pares: distancia total (menos es mejor)")
    if gv is not None:
        rows = []
        for c, d in moea.items():
            rows.append({"Configuración": nm(c), "Corridas que mejoran al voraz (horas)": f"{int((d.horas_llenas < gv).sum())} de {len(d)}",
                         "Wilcoxon (1 muestra) p": pv(wilc(d.horas_llenas.values, gv))})
        doc.table(pd.DataFrame(rows), "Contra el voraz (determinista: una sola corrida)")
    if plots and moea:
        doc.fig(rolling_boxplot(g, "horas_llenas", "horas llenas en la semana"), "Horas llenas por configuración (línea roja: voraz)")
        doc.fig(rolling_boxplot(g, "dist_total", "distancia total"), "Distancia total por configuración (línea roja: voraz)")
    # lectura
    txt = []
    for c, d in moea.items():
        s = f"{nm(c)}: horas llenas {num(d.horas_llenas.mean())}"
        if gv is not None:
            s += f" ({pct(100 * (d.horas_llenas.mean() / gv - 1))} vs voraz; mejora en {int((d.horas_llenas < gv).sum())} de {len(d)} corridas)"
        s += f"; desbordes en {int((d.desbordes > 0).sum())} de {len(d)} corridas."
        txt.append(s)
    if len(moea) >= 2:
        order = sorted(moea, key=lambda c: moea[c].horas_llenas.mean())
        a, b = order[0], order[1]
        p = mwu(moea[a].horas_llenas.values, moea[b].horas_llenas.values)
        txt.append(f"Mejor en horas llenas: {nm(a)}; frente a {nm(b)}: Mann-Whitney {peq(p)}, Â12 = {num(a12(moea[a].horas_llenas.values, moea[b].horas_llenas.values), 2)}"
                   + (" → diferencia distinguible." if p is not None and p < 0.05 else " → no distinguible al 5 %."))
    doc.note(txt)
    return txt


# ============================================================ secciones
def sec_config(doc):
    f = BASE / "config.ps1"
    doc.p(f"Informe generado el {datetime.now():%d/%m/%Y %H:%M} a partir de la carpeta {BASE}.")
    if f.exists():
        doc.p("Configuración de los experimentos (config.ps1):")
        doc.pre(f.read_text(encoding="utf-8", errors="replace"))
    else:
        return False

def sec_regimen(doc):
    cands = sorted(BASE.glob("*/regimen/greedy/pasos.csv"))
    if not cands:
        return False
    p = pd.read_csv(cands[0])
    p["dia"] = p.t // 3
    g = p.groupby("dia").agg(llenos=("llenos", "mean"), desbordados=("desbordados", "mean"), camiones=("camiones_usados", "mean"),
                             flota=("flota", "mean")).reset_index()
    g["semana"] = g.dia // 7 + 1
    w = g.groupby("semana").agg(dias=("dia", "count"), llenos=("llenos", "mean"), desbordados=("desbordados", "mean"),
                                camiones=("camiones", "mean"), flota=("flota", "mean")).reset_index()
    ref = g.llenos.iloc[len(g) // 2:].mean()
    w["Δ vs régimen"] = (100 * (w.llenos / ref - 1)).map(lambda x: pct(x, 0))
    t = pd.DataFrame({"Semana": w.semana, "Días": w.dias, "Llenos (media)": w.llenos.map(lambda x: num(x, 0)),
                      "Desbordados (media)": w.desbordados.map(lambda x: num(x, 1)), "Camiones usados / flota": [f"{num(a, 1)} / {num(b, 1)}" for a, b in zip(w.camiones, w.flota)],
                      "Δ vs régimen": w["Δ vs régimen"]})
    doc.p(f"Corrida larga del voraz desde el estado real (días sin levantar). Régimen = promedio de la segunda mitad ({num(ref, 0)} contenedores llenos).")
    doc.table(t, "Medias semanales de la corrida de régimen")
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(g.dia, g.llenos, marker="o", ms=3, label="llenos (media diaria)")
    ax.plot(g.dia, g.desbordados, marker="s", ms=3, label="desbordados (>48 h)")
    ax.axhline(ref, color="gray", ls=":", label="régimen")
    ax.set_xlabel("día"); ax.legend(); ax.grid(alpha=.3)
    doc.fig(fig, "Evolución diaria: el arranque es un transitorio que se amortigua")
    sem1 = w.llenos.iloc[0]
    doc.note([f"La primera semana promedia {pct(100 * (sem1 / ref - 1), 0)} respecto del régimen: es un transitorio del estado inicial, por eso se usa un calentamiento común antes de medir.",
              f"Desbordados en régimen: {num(g.desbordados.iloc[len(g) // 2:].mean(), 1)} por día" + (" → R1 no se activa con el voraz." if g.desbordados.iloc[len(g) // 2:].mean() < 0.5 else " → R1 sí se activa en régimen.")])
    SUMMARY.append(f"Régimen: el voraz se estabiliza en ≈ {num(ref, 0)} contenedores llenos; la primera semana es un transitorio ({pct(100 * (sem1 / ref - 1), 0)}).")

def hv_by_tags(tags):
    runs = {}
    for t in tags:
        r, _ = read_fronts(FRONTS[t])
        if "nsga2_cdom" in r:
            runs[t] = r["nsga2_cdom"]
    if not runs:
        return None
    df, _ = analyze_fronts(runs, None)
    return df

def sec_calibracion(doc):
    hit = False
    ev = sorted([t for t in FRONTS if re.fullmatch(r"ev\d+", t)], key=lambda t: int(t[2:]))
    if len(ev) >= 2:
        hit = True
        doc.h3("Evaluaciones por paso (NSGA-II, un paso)")
        df = hv_by_tags(ev)
        rows, prev = [], None
        for t in ev:
            v = df[df.cfg == t].HV.values
            rows.append({"Evaluaciones": num(int(t[2:])), "HV medio": num(v.mean(), 4), "sd": num(v.std(ddof=1) if len(v) > 1 else 0, 4),
                         "Mejora vs nivel anterior": "–" if prev is None else pct(100 * (v.mean() / prev - 1)), "Corridas": len(v)})
            prev = v.mean()
        doc.table(pd.DataFrame(rows), "Curva de convergencia (hipervolumen con normalización común)")
        fig, ax = plt.subplots(figsize=(6.5, 3.4))
        ax.errorbar([int(t[2:]) for t in ev], [df[df.cfg == t].HV.mean() for t in ev], yerr=[df[df.cfg == t].HV.std() for t in ev], marker="o", capsize=3)
        ax.set_xscale("log"); ax.set_xlabel("evaluaciones por paso"); ax.set_ylabel("HV medio"); ax.grid(alpha=.3)
        doc.fig(fig, "Hipervolumen contra evaluaciones")
        means = [df[df.cfg == t].HV.mean() for t in ev]
        gains = [100 * (means[i + 1] / means[i] - 1) for i in range(len(means) - 1)]
        plateau = [ev[i] for i, gn in enumerate(gains) if gn < 1]
        txt = [f"Cada duplicación rinde menos: mejoras sucesivas de {', '.join(pct(x) for x in gains)}."]
        txt.append("Se alcanza la meseta estricta (mejora < 1 %) en " + num(int(plateau[0][2:])) + " evaluaciones." if plateau else
                   "No se alcanza la meseta estricta (mejora < 1 %): el número de evaluaciones se fija por presupuesto de cómputo.")
        doc.note(txt)
        SUMMARY.append("Calibración de evaluaciones: " + txt[-1])
    mut = [t for t in ["ev10000"] + sorted([t for t in FRONTS if re.fullmatch(r"mut\d+", t)]) if t in FRONTS]
    if len(mut) >= 2:
        hit = True
        doc.h3("Mutación (múltiplo de 1/n, a 10.000 evaluaciones)")
        df = hv_by_tags(mut)
        base = df[df.cfg == "ev10000"].HV.values if "ev10000" in set(df.cfg) else None
        rows = []
        for t in mut:
            v = df[df.cfg == t].HV.values
            p = None
            if base is not None and t != "ev10000" and len(v) > 1 and len(base) > 1:
                p = float(stats.ttest_ind(v, base, equal_var=False).pvalue)
            rows.append({"Configuración": "mut=1" if t == "ev10000" else t.replace("mut", "mut="), "HV medio ± sd": ms(v, 4),
                         "Δ vs mut=1": "–" if t == "ev10000" or base is None else pct(100 * (v.mean() / base.mean() - 1)), "p (Welch) vs mut=1": pv(p), "Corridas": len(v)})
        doc.table(pd.DataFrame(rows))
        gains = [(r["Configuración"], r["Δ vs mut=1"], r["p (Welch) vs mut=1"]) for r in rows if r["Configuración"] != "mut=1"]
        best_g = max(((t, df[df.cfg == t].HV.mean()) for t in mut if t != "ev10000"), key=lambda x: x[1], default=None)
        if best_g and base is not None and best_g[1] > base.mean():
            v = df[df.cfg == best_g[0]].HV.values
            p = float(stats.ttest_ind(v, base, equal_var=False).pvalue) if len(v) > 1 and len(base) > 1 else None
            doc.note(f"{best_g[0].replace('mut', 'mut=')} tiene el mayor HV medio ({pct(100 * (best_g[1] / base.mean() - 1))} vs mut=1, Welch {peq(p)}). "
                     + ("La diferencia es significativa al 5 %." if p is not None and p < 0.05 else "No es significativa al 5 %: se adopta solo como desempate sin costo, no como evidencia fuerte."))
        else:
            doc.note("Ninguna de las mutaciones probadas mejora el hipervolumen medio de mut=1.")
    c2 = sorted(BASE.glob("*/cal2_t*_l*/nsga2_s1"))
    if c2:
        hit = True
        doc.h3("Tolerancia τ y peso λ (una corrida por celda)")
        rows = []
        for d in c2:
            m = re.search(r"cal2_t([\d.]+)_l([\d.]+)", d.parent.name)
            tau, lam = float(m.group(1)), float(m.group(2))
            p = pd.read_csv(d / "pasos.csv"); e = pd.read_csv(d / "estado.csv")
            rows.append(dict(tau=tau, lam=lam, horas=8 * p.llenos.sum(), exceso=p.exceso_tau.sum(), sobre=100 * ((e.llenos / e.contenedores) > tau).mean(),
                             desb=p.desbordados.sum(), dist=p.distancia.sum()))
        t = pd.DataFrame(rows).sort_values(["tau", "lam"])
        base0 = t[t.lam == 0].set_index("tau").horas
        out = pd.DataFrame({"τ": t.tau.map(lambda x: num(x, 2)), "λ": t.lam.map(lambda x: num(x, 0)), "Horas llenas": t.horas.map(num),
                            "Δ horas vs λ=0": [pct(100 * (h / base0[ta] - 1)) if ta in base0.index else "–" for h, ta in zip(t.horas, t.tau)],
                            "Exceso τ": t.exceso.map(lambda x: num(x, 1)), "Zona-turnos sobre τ": t.sobre.map(lambda x: num(x, 1) + " %"),
                            "Desbordados": t.desb.map(num)})
        doc.table(out, "Calibración con 3 días, una corrida por celda y presupuesto bajo")
        l0 = t[t.lam == 0]
        txt = []
        if len(l0) >= 2 and l0.horas.nunique() == 1:
            txt.append("Las filas con λ = 0 dan exactamente las mismas horas llenas para τ distintos (con λ = 0, τ no entra en f1): comprobación de que τ y λ están bien conectados.")
        txt.append("Con una corrida por celda y presupuesto bajo, las diferencias de horas llenas entre filas no son interpretables; lo que se puede leer es cuánto baja el exceso sobre τ al subir λ.")
        doc.note(txt)
    if not ROLL.empty:
        c3 = ROLL[ROLL.tag.str.startswith("cal3_l")]
        if len(c3):
            hit = True
            doc.h3("λ con repeticiones")
            rows = [{"Etiqueta": t, "Corridas": len(d), "Horas llenas": ms(d.horas_llenas), "Exceso τ": ms(d.exceso_tau, 1), "Desbordes": num(d.desbordes.mean(), 1),
                     "Distancia": ms(d.dist_total)} for t, d in sorted(c3.groupby("tag"))]
            doc.table(pd.DataFrame(rows))
        re_ = ROLL[ROLL.tag.str.match(r"roll_e\d+$")]
        if len(re_):
            hit = True
            doc.h3("Evaluaciones por paso en la semana rodante")
            rows = [{"Evaluaciones": num(int(t[6:])), "Corridas": len(d), "Horas llenas": ms(d.horas_llenas), "CPU por semana (s)": num(d.cpu_s.mean(), 0)}
                    for t, d in sorted(re_.groupby("tag"), key=lambda kv: int(kv[0][6:]))]
            doc.table(pd.DataFrame(rows), "Se elige el menor número de evaluaciones cuyas horas llenas queden dentro de la desviación del de mayor presupuesto")
    return hit or False

def sec_paso(doc):
    tags = sorted([t for t in FRONTS if t.startswith("paso_")])
    if not tags:
        return False
    names = {"paso_normal": "Escenario normal", "paso_pico": "Pico de demanda (+20 %)", "paso_reducida": "Flota reducida (−20 %)", "paso_picored": "Pico y flota reducida"}
    for t in tags:
        doc.h3(names.get(t, t))
        dt = front_section(doc, t, FRONTS[t])
        if dt is not None and len(dt):
            moea = dt[~dt["Configuración"].str.startswith("Mono")]
            SUMMARY.append(f"Un paso ({names.get(t, t)}): el frente domina al plan voraz en " + ", ".join(f"{r['Configuración']} {r['Domina al voraz']}" for _, r in moea.iterrows())
                           + f" de las corridas (factibles: {', '.join(r['Soluciones factibles'] for _, r in moea.iterrows())}).")
        tp = FRONTS[t].parent / "times.csv"
        if tp.exists():
            tt = pd.read_csv(tp)
            if len(tt):
                tab = tt.groupby(["alg", "pen"]).seconds.agg(["mean", "std", "count"]).reset_index()
                doc.table(pd.DataFrame({"Algoritmo": tab.alg, "Variante": tab.pen, "Tiempo por corrida (s)": [f"{num(a, 1)} ± {num(0 if np.isnan(b) else b, 1)}" for a, b in zip(tab["mean"], tab["std"])],
                                        "Corridas": tab["count"]}), "Tiempo de CPU de un paso de planificación")

def sec_semana(doc):
    if ROLL.empty:
        return False
    fin = ROLL[ROLL.tag == "final"]
    if fin.empty:
        return False
    for gname, g in fin.groupby("grupo"):
        doc.p(f"Semana de lunes a domingo, después del calentamiento común. Grupo: {gname}")
        txt = rolling_block(doc, g)
        SUMMARY.extend(["Semana rodante: " + s for s in txt])
    return True

def sec_estres(doc):
    if ROLL.empty:
        return False
    est = ROLL[ROLL.tag.str.startswith("est_")]
    if est.empty:
        return False
    summ = []
    for t, tg in sorted(est.groupby("tag")):
        doc.h3(t.replace("est_", "Escenario: "))
        for gname, g in tg.groupby("grupo"):
            doc.p(f"Parámetros: {g.desc.iloc[0]}")
            rolling_block(doc, g, plots=False)
            gr = g[g.alg == "greedy"]
            for c, d in g[g.alg != "greedy"].groupby("cfg"):
                if len(gr):
                    summ.append({"Escenario": t.replace("est_", ""), "Configuración": nm(c), "Δ horas vs voraz": pct(100 * (d.horas_llenas.mean() / gr.horas_llenas.iloc[0] - 1)),
                                 "Desbordes voraz": num(gr.desbordes.iloc[0], 0), "Desbordes MOEA (media)": num(d.desbordes.mean(), 1)})
    if summ:
        doc.h3("Resumen de escenarios de estrés")
        doc.table(pd.DataFrame(summ))
    doc.note("Si en algún escenario el voraz ya tiene desbordes, el sistema quedó por encima de lo que la flota puede mover y R1 no se puede cumplir: "
             "ahí lo informativo es la violación (columna de desbordes) además de las horas llenas.")

def sec_ventanas(doc):
    if ROLL.empty:
        return False
    v = ROLL[ROLL.tag.str.startswith("vent_") & (ROLL.alg != "greedy")]
    if v.empty:
        return False
    v = v.copy()
    v["bloque"] = v.desc.str.replace(r"window=\d+\s*", "", regex=True)
    for blk, b in v.groupby("bloque"):
        doc.p(f"Escenario: {blk}")
        rows = []
        for t, d in sorted(b.groupby("tag")):
            rows.append({"Etiqueta": t, "Ventana": int(d.window.iloc[0]), "Corridas": len(d), "Horas llenas": ms(d.horas_llenas), "f1_real": ms(d.f1_real),
                         "Distancia": ms(d.dist_total), "Desbordes (corridas con >0)": f"{int((d.desbordes > 0).sum())} de {len(d)}", "CPU por semana (s)": num(d.cpu_s.mean(), 0)})
        doc.table(pd.DataFrame(rows))
        groups = {t: d.horas_llenas.values for t, d in sorted(b.groupby("tag"))}
        if len(groups) >= 2:
            tab = pairs_table(groups)
            doc.table(tab, "Comparación por pares en horas llenas")
        ws = {t: d for t, d in b.groupby("tag")}
        if {"vent_w1", "vent_w3"} <= set(ws):
            h1, h3 = ws["vent_w1"].horas_llenas.values, ws["vent_w3"].horas_llenas.values
            p = mwu(h1, h3)
            lines = [f"Ventana 1 contra ventana 3: {num(h1.mean())} contra {num(h3.mean())} horas llenas ({pct(100 * (h3.mean() / h1.mean() - 1))}), Mann-Whitney {peq(p)}"
                     + (" → no hay evidencia de que anticipar 3 turnos mejore a planificar solo el inmediato." if p is None or p >= 0.05 else " → diferencia distinguible."),
                     f"Costo de CPU: {num(ws['vent_w1'].cpu_s.mean(), 0)} s contra {num(ws['vent_w3'].cpu_s.mean(), 0)} s por semana."]
            if "vent_w6" in ws:
                lines.append(f"Ventana 6: {pct(100 * (ws['vent_w6'].horas_llenas.mean() / h3.mean() - 1))} respecto de la ventana 3 con el mismo presupuesto; con el genoma el doble de grande, probablemente falta presupuesto.")
            doc.note(lines)
            SUMMARY.append("Ventanas: " + lines[0])
    ws = ROLL[ROLL.tag == "warm_self"]
    fin = ROLL[(ROLL.tag == "final") & (ROLL.alg == "nsga2")]
    if len(ws) and len(fin):
        doc.h3("Sesgo del calentamiento voraz")
        a = ws.horas_llenas.values
        b = fin[fin.seed.isin(ws.seed)].horas_llenas.values
        if len(b):
            p = mwu(a, b)
            doc.table(pd.DataFrame([{"Calentamiento": "decidido por el voraz (E5)", "Corridas": len(b), "Horas llenas": ms(b)},
                                    {"Calentamiento": "decidido por el MOEA (warmplan=self)", "Corridas": len(a), "Horas llenas": ms(a)}]))
            doc.note(f"Diferencia {pct(100 * (a.mean() / b.mean() - 1))}, Mann-Whitney {peq(p)}"
                     + (": el calentamiento voraz no sesga la comparación." if p is None or p >= 0.05 else ": hay un sesgo detectable; declararlo."))
    return True

def sec_sens(doc):
    if ROLL.empty:
        return False
    s = ROLL[ROLL.tag.str.match(r"(sens_|cliff_)")]
    hit = False
    if len(s):
        hit = True
        def parse(t):
            for pat, nmx in [(r"sens_g(.+)", "g (demanda)"), (r"sens_R(.+)", "R (radio IDW, m)"), (r"sens_b(.+)", "β (IDW)"),
                             (r"sens_tr_(.+)", "Regla de tránsito"), (r"cliff_d(.+)", "Borde de factibilidad: demanda"), (r"cliff_f(.+)", "Borde de factibilidad: flota")]:
                m = re.fullmatch(pat, t)
                if m:
                    return nmx, m.group(1)
            return "otro", t
        rows = []
        for t, d in sorted(s.groupby("tag")):
            par, val = parse(t)
            rows.append({"Parámetro": par, "Valor": val, "Horas llenas": num(d.horas_llenas.mean()), "Exceso τ": num(d.exceso_tau.mean(), 1),
                         "Desbordes": num(d.desbordes.mean(), 0), "v total": num(d.v_total.mean(), 0), "Distancia": num(d.dist_total.mean())})
        doc.table(pd.DataFrame(rows).sort_values(["Parámetro", "Valor"]), "Voraz sobre una semana (un solo plan determinista por valor)")
        doc.note("Si las horas llenas casi no se mueven al variar un parámetro, las conclusiones son robustas a ese supuesto; si se mueven mucho, el supuesto es determinante.")
    si = ROLL[ROLL.tag.str.match(r"sint_t[\d.]+_l[\d.]+$")]
    if len(si):
        hit = True
        si = si.copy()
        si["tau"] = si.tag.str.extract(r"_t([\d.]+)_")[0].astype(float)
        si["lam"] = si.tag.str.extract(r"_l([\d.]+)$")[0].astype(float)
        for col, lab, nd_ in [("horas_llenas", "Horas llenas (media)", 0), ("exceso_tau", "Exceso sobre τ (media)", 1)]:
            pv_ = si.pivot_table(index="tau", columns="lam", values=col, aggfunc="mean")
            t = pv_.reset_index()
            t.columns = ["τ \\ λ"] + [f"λ = {num(c, 0)}" for c in pv_.columns]
            for c in t.columns[1:]:
                t[c] = t[c].map(lambda x: num(x, nd_))
            t["τ \\ λ"] = t["τ \\ λ"].map(lambda x: num(x, 2))
            doc.table(t, f"{lab} en instancias sintéticas")
    return hit or False

def sec_mono(doc):
    if ROLL.empty:
        return False
    m = ROLL[(ROLL.tag == "final") & (ROLL.alg.str.startswith("mono_"))]
    if m.empty:
        return False
    fin = ROLL[ROLL.tag == "final"]
    for gname, g in fin.groupby("grupo"):
        if not g.alg.str.startswith("mono_").any():
            continue
        fig, ax = plt.subplots(figsize=(7.2, 4.4))
        for c, d in sorted(g[g.alg != "greedy"].groupby("cfg")):
            ax.scatter(d.dist_total, d.horas_llenas, s=22, alpha=.7, label=nm(c))
        gr = g[g.alg == "greedy"]
        if len(gr):
            ax.scatter(gr.dist_total, gr.horas_llenas, marker="*", s=180, color="k", label="Voraz")
        ax.set_xlabel("distancia total (menos es mejor)"); ax.set_ylabel("horas llenas (menos es mejor)"); ax.grid(alpha=.3); ax.legend(fontsize=8)
        doc.fig(fig, "Cada punto es una semana simulada: la esquina inferior izquierda es mejor en ambos objetivos")
        moea = {c: d for c, d in g[g.alg != "greedy"].groupby("cfg")}
        ref = next((c for c in ["nsga2|cdom", "nsga2|soft"] if c in moea), None)
        lines = []
        for c in moea:
            if c.startswith("mono_") and ref:
                dh = 100 * (moea[c].horas_llenas.mean() / moea[ref].horas_llenas.mean() - 1)
                dd = 100 * (moea[c].dist_total.mean() / moea[ref].dist_total.mean() - 1)
                p = mwu(moea[c].horas_llenas.values, moea[ref].horas_llenas.values)
                lines.append(f"{nm(c)} contra {nm(ref)}: horas llenas {pct(dh)} (Mann-Whitney {peq(p)}), distancia {pct(dd)}.")
        if lines:
            doc.note(lines)
            SUMMARY.extend(["Mono-objetivo: " + l for l in lines])
    return True

def sec_plan(doc):
    cands = sorted(BASE.glob("*/final/*/plan.csv"))
    pref = [c for c in cands if "nsga2" in str(c)]
    f = (pref or cands or [None])[0]
    if f is None:
        return False
    d = f.parent
    plan, est, pas = pd.read_csv(d / "plan.csv"), pd.read_csv(d / "estado.csv"), pd.read_csv(d / "pasos.csv")
    pas = pas[pas.fase == "medido"] if "fase" in pas.columns and (pas.fase == "medido").any() else pas
    doc.p(f"Corrida: {d.relative_to(BASE)}")
    tot = plan.groupby("id_zona").agg(camiones_turno=("camiones", "sum"), recolectados=("recolectados", "sum"), kg=("kg", "sum"), distancia=("distancia", "sum")).reset_index()
    nc = est.groupby("id_zona").contenedores.first()
    tot["contenedores"] = tot.id_zona.map(nc)
    zf = next(iter(BASE.glob("datos/zonas.csv")), None)
    if zf is not None:
        z = pd.read_csv(zf)
        if "municipio" in z.columns:
            tot["municipio"] = tot.id_zona.map(z.set_index("id_zona").municipio)
    tot = tot.sort_values("camiones_turno", ascending=False)
    show = tot.head(12).copy()
    for c in ["camiones_turno", "recolectados", "kg", "distancia", "contenedores"]:
        show[c] = show[c].map(num)
    doc.table(show, "Zonas con más camiones-turno asignados en el período")
    sin = sorted(set(est.id_zona) - set(plan.id_zona))
    doc.p(f"Zonas con contenedores que no recibieron ningún camión en el período: {len(sin)}" + (f" ({', '.join(map(str, sin[:15]))}{'…' if len(sin) > 15 else ''})." if sin else "."))
    top = tot.head(30).id_zona.tolist()
    heat = plan[plan.id_zona.isin(top)].pivot_table(index="id_zona", columns="t", values="camiones", aggfunc="sum", fill_value=0).reindex(top)
    fig, ax = plt.subplots(2, 1, figsize=(9, 7.2), gridspec_kw={"height_ratios": [1.5, 1]})
    im = ax[0].imshow(heat.values, aspect="auto", cmap="viridis")
    plt.colorbar(im, ax=ax[0], label="camiones")
    ax[0].set_yticks(range(len(top))); ax[0].set_yticklabels(top, fontsize=6); ax[0].set_xlabel("paso (turno)"); ax[0].set_ylabel("id_zona (30 más atendidas)")
    ax[0].set_title("Camiones asignados por zona y turno")
    ax[1].plot(pas.t, pas.llenos, label="llenos"); ax[1].plot(pas.t, pas.desbordados, label="desbordados")
    ax[1].bar(pas.t, pas.camiones_usados, alpha=.25, label="camiones usados"); ax[1].plot(pas.t, pas.flota, "r.-", ms=3, label="flota")
    ax[1].legend(fontsize=8); ax[1].set_xlabel("paso (turno)"); ax[1].grid(alpha=.3)
    fig.tight_layout()
    doc.fig(fig, "Asignación de camiones y evolución de llenos, desbordados y uso de flota")

def sec_limitaciones(doc):
    doc.note([
        "El número de evaluaciones por paso se fijó por presupuesto de cómputo: la curva de convergencia no alcanza una meseta estricta.",
        "La mutación elegida (mut = 2) se adoptó con una diferencia no significativa; cruzamiento, swap, población y la penalización suave λ_v no se calibraron.",
        "τ y λ se eligieron con corridas únicas y sin converger; el efecto de λ sobre las horas llenas no se distingue del ruido.",
        "R y β del IDW y la regla de tránsito son supuestos sin dato; los análisis de sensibilidad miden cuánto importan.",
        "El fin de semana se modela como un día laborable salvo que se hayan cargado valores propios.",
        "El calentamiento lo decide el voraz; la comparación con el calentamiento propio del MOEA acota ese sesgo.",
        "No se modela la influencia por barrio (ω_b = 1) ni se estudió la escalabilidad por CCZ.",
        "El modelo es discreto por zona: no ordena visitas ni calcula tiempos de viaje; la distancia al sitio de disposición es un proxy.",
        "Generación determinista, flota homogénea y una carga por camión y turno (supuestos del informe).",
        "El voraz del informe es un baseline simple a propósito: parte de la mejora observada viene de su debilidad.",
    ], title="Limitaciones del plan experimental (revisar cuáles aplican)")


# ============================================================ armado
def main():
    global ROLL, FRONTS
    ROLL = load_rolling()
    FRONTS = front_dirs()
    LOG.append(f"- filas de rolling_summary: {len(ROLL)}; carpetas de frentes: {len(FRONTS)}")
    doc = Doc()
    safe(doc, "Configuración de la corrida", sec_config)
    safe(doc, "E1 · Régimen y calentamiento", sec_regimen)
    safe(doc, "Calibración de parámetros (evaluaciones, mutación, τ y λ)", sec_calibracion)
    safe(doc, "E4 · Comparación en un paso: NSGA-II contra SPEA-2, cdom contra soft", sec_paso)
    safe(doc, "E5 · Semana rodante: ¿cuánto mejoran los MOEA al voraz?", sec_semana)
    safe(doc, "E6 · Semana rodante bajo estrés (pico de demanda, flota reducida)", sec_estres)
    safe(doc, "E7 · Sensibilidad de la ventana de planificación y del calentamiento", sec_ventanas)
    safe(doc, "E8 · Sensibilidad del modelo", sec_sens)
    safe(doc, "E9 · Mono-objetivo contra MOEA", sec_mono)
    safe(doc, "Qué se asignó a cada zona (plan ejecutado)", sec_plan)
    safe(doc, "Limitaciones", sec_limitaciones)

    head = ["<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Resultados experimentales — recolección de residuos</title>",
            f"<style>{CSS}</style></head><body>",
            "<h1>Resultados experimentales</h1><div class='meta'>Planificación multiobjetivo de recolección de residuos en Montevideo con algoritmos evolutivos (NSGA-II, SPEA-2) — "
            f"generado el {datetime.now():%d/%m/%Y %H:%M}</div>"]
    if SUMMARY:
        head.append("<h2>Resumen</h2><div class='note'><ul>" + "".join(f"<li>{esc(s)}</li>" for s in SUMMARY) + "</ul></div>")
    head.append("<nav><b>Contenido</b><ul>" + "".join(f"<li><a href='#{a}'>{esc(t)}</a></li>" for a, t in doc.toc) + "</ul></nav>")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(head + doc.parts + ["</body></html>"]), encoding="utf-8")
    print("\n".join(LOG))
    print(f"\nInforme escrito en: {OUT}")

if __name__ == "__main__":
    main()
