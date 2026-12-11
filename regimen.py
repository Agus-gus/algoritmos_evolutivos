"""Diagnóstico de régimen: ¿cuántos días de calentamiento hacen falta? Se corre sobre una corrida LARGA del voraz (>= 21 días, warm=0):
    GreedyBaseline days=21 data=datos init=levantes tag=regimen   ->   python regimen.py out/regimen/greedy
Imprime llenos/desbordados medios por día y propone B = primer día desde el cual el nivel de llenos queda dentro de ±10 % del régimen
(promedio de la segunda mitad de la corrida) y ya no sale."""
import sys
import pandas as pd

p = pd.read_csv(sys.argv[1] + "/pasos.csv"); p["dia"] = p.t // 3
g = p.groupby("dia").agg(llenos=("llenos", "mean"), desbordados=("desbordados", "mean"),
                         camiones=("camiones_usados", "mean"), flota=("flota", "mean"), exceso=("exceso_tau", "mean")).round(1)
print(g.to_string())
w = g.llenos.rolling(7).mean().shift(-6)        # media de los 7 días que EMPIEZAN en cada día
ref = g.llenos.iloc[len(g)//2:].mean()
ok = ((w - ref).abs() <= 0.10*ref) | w.isna()   # las ventanas incompletas del final no cuentan
B = next((i for i in range(len(g)) if ok.iloc[i:].all()), None)
print(f"\nrégimen (2ª mitad): llenos ≈ {ref:.0f} | desbordados ≈ {g.desbordados.iloc[len(g)//2:].mean():.0f}")
if B is None or B > len(g) // 2:
    print("NO se estabiliza dentro de la corrida (el nivel de llenos sigue creciendo o derivando): alargar la corrida (days=35) o revisar la escala generación/flota")
else:
    print(f"calentamiento sugerido B = {B} días (usá warm={max(B, 1)}; redondeá hacia arriba a días enteros)")
if g.desbordados.iloc[len(g) // 2:].mean() > 0:
    print("ATENCIÓN: R1 se viola también en régimen: el voraz no logra vaciar a tiempo; ver 'pct_factibles' en analysis.py")
