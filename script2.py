import pandas as pd
d = pd.read_csv("out/rolling_summary.csv")
d["tag"] = d.escenario.str.split(" | ", regex=False).str[0]
d = d[d.tag.str.startswith("cal3")]
print(d.groupby("tag")[["horas_llenas", "exceso_tau", "desbordes", "dist_total"]].agg(["mean", "std"]).round(1))
