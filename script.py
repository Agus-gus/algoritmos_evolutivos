import pandas as pd
from pathlib import Path

rows = []
for d in sorted(Path("out").glob("cal2_*/nsga2_s1")):
    name = d.parent.name
    tau = float(name.split("_t")[1].split("_")[0]); lam = float(name.split("_l")[1])
    p = pd.read_csv(d / "pasos.csv"); e = pd.read_csv(d / "estado.csv")
    rows.append(dict(tau=tau, lam=lam, horas=8 * p.llenos.sum(), llenos_max=p.llenos.max(),
                     exceso=p.exceso_tau.sum(), sobre_tau_pct=100 * ((e.llenos / e.contenedores) > tau).mean(),
                     desbordados=p.desbordados.sum(), dist=p.distancia.sum()))
df = pd.DataFrame(rows).sort_values(["tau", "lam"])
base = df[df.lam == 0].set_index("tau").horas
df["d_horas_pct"] = (100 * (df.horas / df.tau.map(base) - 1)).round(1)
print(df.round(1).to_string(index=False))