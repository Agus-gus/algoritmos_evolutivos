"""Visualiza qué se asignó a cada zona en una corrida del horizonte rodante.
Uso: python ver_plan.py out/<tag>/<alg>_s<seed>   [zonas.csv de datos/ para mostrar municipio]   (pip install pandas matplotlib)
Genera <carpeta>/resumen.png y <carpeta>/camiones_por_zona.csv, e imprime las zonas más atendidas."""
import sys, os
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = sys.argv[1]
plan = pd.read_csv(os.path.join(d, "plan.csv")); est = pd.read_csv(os.path.join(d, "estado.csv")); pas = pd.read_csv(os.path.join(d, "pasos.csv"))
muni = None
if len(sys.argv) > 2:
    z = pd.read_csv(sys.argv[2]); muni = z.set_index("id_zona")["municipio"]

# camiones-turno por zona vs. contenedores de la zona
tot = plan.groupby("id_zona").agg(camiones_turno=("camiones", "sum"), kg=("kg", "sum"), distancia=("distancia", "sum"), turnos_atendida=("t", "nunique"))
ncont = est.groupby("id_zona")["contenedores"].first()
tot["contenedores"] = ncont.reindex(tot.index)
tot["kg_por_contenedor"] = tot.kg / tot.contenedores
llenos_prom = est.groupby("id_zona")["llenos"].mean()
tot["llenos_promedio"] = llenos_prom.reindex(tot.index)
if muni is not None: tot["municipio"] = muni.reindex(tot.index)
tot = tot.sort_values("camiones_turno", ascending=False)
tot.round(1).to_csv(os.path.join(d, "camiones_por_zona.csv"))
print("Zonas más atendidas (camiones-turno):"); print(tot.head(15).round(1).to_string())
sin = sorted(set(est.id_zona) - set(plan.id_zona))
print(f"\nZonas con contenedores que NUNCA recibieron camión: {len(sin)}" + (f" -> {sin[:20]}" if sin else ""))

fig, ax = plt.subplots(3, 1, figsize=(13, 13), gridspec_kw={"height_ratios": [1.6, 1, 1]})
top = tot.head(40).index
heat = plan[plan.id_zona.isin(top)].pivot_table(index="id_zona", columns="t", values="camiones", aggfunc="sum", fill_value=0).reindex(top)
im = ax[0].imshow(heat.values, aspect="auto", cmap="viridis"); plt.colorbar(im, ax=ax[0], label="camiones")
ax[0].set_yticks(range(len(top))); ax[0].set_yticklabels(top, fontsize=6); ax[0].set_xlabel("paso t (turno)"); ax[0].set_ylabel("id_zona (40 más atendidas)")
ax[0].set_xticks(range(0, int(pas.t.max()) + 1, 3)); ax[0].set_xticklabels([f"{r.dow}" for r in pas[pas.turno == 1].itertuples()], fontsize=7)
ax[0].set_title("Camiones asignados por zona y turno (eje x: día de la semana)")
ax[1].plot(pas.t, pas.llenos, label="contenedores llenos"); ax[1].plot(pas.t, pas.desbordados, label="con >48 h llenos (R1)")
ax[1].set_ylabel("contenedores"); ax[1].legend(); ax[1].set_xlabel("paso t"); ax[1].set_title("Llenos y desbordados al final de cada turno")
ax[2].bar(pas.t, pas.camiones_usados, label="camiones usados", alpha=.8); ax[2].plot(pas.t, pas.flota, "r.-", label="flota disponible")
ax[2].legend(); ax[2].set_xlabel("paso t"); ax[2].set_title("Uso de la flota")
plt.tight_layout(); plt.savefig(os.path.join(d, "resumen.png"), dpi=130)
print("\nguardado:", os.path.join(d, "resumen.png"), "y camiones_por_zona.csv")
