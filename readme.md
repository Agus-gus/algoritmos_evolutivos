# Recolección de residuos en Montevideo con algoritmos evolutivos — guía de experimentos

Guía para compilar, validar y correr los experimentos del proyecto (NSGA-II y SPEA-2 en jMetal contra un baseline voraz), en el orden en que conviene hacerlo: **de lo barato a lo caro**, eligiendo parámetros con corridas chicas antes de lanzar las largas.
Otra cosa, los primeros pasos que son de preparacion de los datos ya esta hecho en el git solo tendriamos que cambiar los de transito por los datos reales si los tenemos, sino lo podemos hacer a dedo tmb no pasa nada.
Todos los comandos son PowerShell, ejecutados desde la carpeta del `pom.xml`.

---

## Índice

1. [Qué hay en el proyecto](#1-qué-hay-en-el-proyecto)
2. [Decisiones previas](#2-decisiones-previas)
3. [Resumen del plan](#3-resumen-del-plan)
4. [Paso 0 — Preparación](#paso-0--preparación-una-vez)
5. [Paso 1 — Datos](#paso-1--datos)
6. [Paso 2 — Validación y referencia](#paso-2--validación-y-referencia)
7. [Paso 3 — Prueba de humo](#paso-3--prueba-de-humo)
8. [Paso 4 — Calibrar evaluaciones](#paso-4--calibrar-el-número-de-evaluaciones)
9. [Paso 5 — Calibrar τ y λ](#paso-5--calibrar-τ-y-λ)
10. [Paso 6 — Comparación en un paso](#paso-6--comparación-en-un-paso-nsga-ii-contra-spea-2)
11. [Paso 7 — Piloto de la semana rodante](#paso-7--piloto-de-la-semana-rodante)
12. [Paso 8 — Semana rodante final](#paso-8--semana-rodante-final)
13. [Paso 9 — Escenarios y sensibilidad](#paso-9--escenarios-y-sensibilidad)
14. [Paso 10 — Pendiente de código](#paso-10--pendiente-de-código)
15. [Notas de método](#notas-de-método)
16. [Tiempos de referencia](#tiempos-de-referencia)

---

## 1. Qué hay en el proyecto

| Pieza | Para qué sirve |
|---|---|
| `preparar_datos.py` | Convierte los CSV originales (zonas, contenedores, censo) a `datos/` en UTM 21S |
| `Validacion` | Verifica que el código implementa el informe y alerta sobre la escala de los datos |
| `GreedyBaseline` | Horizonte rodante con el baseline voraz (sin jMetal) |
| `RollingHorizon` | Horizonte rodante con NSGA-II / SPEA-2 (planifica `window` etapas, ejecuta solo la primera) |
| `Experiment` | Un solo paso de planificación, varias corridas, para comparar frentes de Pareto |
| `ver_plan.py` | Gráficos y tablas de qué camiones fueron a cada zona |
| `analysis.py` | Hipervolumen, IGD+ y estadística sobre los frentes de `Experiment` |
| `analysis_rolling.py` | Estadística sobre las semanas rodantes (`rolling_summary.csv`) |

Las clases se llaman con `ae <Clase> "<clave=valor ...>"`. Las claves de escenario son las de `Scenario`:

| Grupo | Claves |
|---|---|
| Datos | `data=` `R=` `beta=` `g=` `blocked=Alta[+Media]` `init=cero\|levantes` |
| Modelo | `tau=` `lambda=` `window=` `startDow=` (0 = lunes) |
| Escenario | `demand=` `fleet=` `satDemand=` `sunDemand=` `satFleet=` `sunFleet=` |
| Algoritmo | `alg=` `pen=cdom\|soft` `pop=` `evals=` `cx=` `mut=` `swap=` |
| Corrida | `days=` `reps=` `seed=` `tag=` `out=` |

Salidas por corrida en `out/<tag>/<alg>_s<seed>/`:

| Archivo | Contenido |
|---|---|
| `plan.csv` | Camiones, recolectados, kg y distancia por zona y turno |
| `estado.csv` | Llenos y edad máxima por zona al final de cada turno |
| `pasos.csv` | Totales por turno (llenos, desbordados, distancia, segundos) |

Cada corrida agrega además una fila a `out/rolling_summary.csv`.

---

## 2. Decisiones previas

Antes de gastar horas hay que cerrar (o dejar explícitos como supuestos del informe) estos puntos:

| Decisión | Dónde se cambia | Estado |
|---|---|---|
| Regla de tránsito (qué niveles bloquean, por tipo de día y turno) | `preparar_datos.py` (`ALTA`/`MEDIA`) y `blocked=` | **Provisoria** (por municipio) |
| Escala generación / flota (`Validacion` y `preparar_datos.py` imprimen el ratio) | `g=`, flota, factor de camión | **Pendiente**: con el censo da ≈ 1,04 |
| R, β y g del IDW | `R=` `beta=` `g=` | Placeholders (300 m, 1,5, 1,1) |
| Condición inicial | `init=cero` o `init=levantes` | A decidir |
| Convención de recolección (`q=0` o vaciar y generar) | `Simulator.generateAfterCollect` | Del informe: `q=0` |
| Valores de pico, flota reducida y fin de semana | `demand= fleet= satDemand= ...` | Los de los ejemplos **no son datos** |
| Coordenadas de Felipe Cardoso | `SITE_LATLON` en `preparar_datos.py` | **Falta** |

---

## 3. Resumen del plan

| Paso | Qué se hace | Tiempo (con E = 10.000) | Qué se decide |
|---|---|---|---|
| 0 | Compilar, variables | minutos | — |
| 1 | Preparar datos | minutos | Si el ratio generación/flota es razonable |
| 2 | `Validacion` + voraz | minutos | Seguir solo con 0 fallas |
| 3 | Prueba de humo NSGA-II | ~1 min | Que corra y mejore al voraz |
| 4 | Convergencia de `evals` | ~15 min | `$E` |
| 5 | Grilla τ × λ | ~15–20 min | `$TAU`, `$LAM` |
| 6 | Un paso, 4 escenarios, 30 corridas | ~40 min por escenario | NSGA-II vs SPEA-2, `cdom` vs `soft` |
| 7 | Piloto de la semana | ~1 h | Cuántas repeticiones |
| 8 | Semana final | horas (paralelizable) | Resultado principal |
| 9 | Escenarios y ventana | horas | Sensibilidad |
| 10 | GA mono-objetivo y subinstancias por CCZ | — | Falta código |

---

## Paso 0 — Preparación (una vez)

```powershell
pip install pandas numpy scipy scikit-posthocs matplotlib pyproj
mvn clean compile
```

Creá un `config.ps1` en la raíz del proyecto y cargalo en **cada terminal nueva** con `. .\config.ps1` (las variables y la función no se heredan entre terminales):

```powershell
# config.ps1
$env:MAVEN_OPTS = "-Xmx2g -Dfile.encoding=UTF-8"
function ae($cls, $a) { mvn -q "org.codehaus.mojo:exec-maven-plugin:3.1.0:java" "-Dexec.mainClass=uy.fing.ae.$cls" "-Dexec.args=$a" }

# Completar a medida que avanza la calibración
$E   = 10000   # evaluaciones por paso   (paso 4)
$TAU = 0.10    # tolerancia por zona     (paso 5)
$LAM = 1       # peso de la tolerancia   (paso 5)
```

```powershell
. .\config.ps1
```

Si `mvn clean compile` falla, el error más probable es una diferencia de firma con tu versión de jMetal (`result()` frente a `getResult()`, constructores de los builders).

---

## Paso 1 — Datos

Completá `SITE_LATLON` en `preparar_datos.py` y corré:

```powershell
python preparar_datos.py "C:\Users\mroch\AE\algoritmos_evolutivos" datos
```

Mirá el **ratio generación/flota** que imprime. Si está por encima de 1, la flota nominal no puede sostener la generación y f1 crecerá sin tope: resolvelo (ver [Decisiones previas](#2-decisiones-previas)) antes de seguir.

---

## Paso 2 — Validación y referencia

```powershell
ae Validacion "datos"
ae GreedyBaseline "days=7 data=datos tag=base"
python ver_plan.py out/base/greedy datos/zonas.csv
```

> **Seguí solo si** `Validacion` da 0 fallas y las alertas están resueltas o decididas.
> `[FALLA]` = el código no cumple el informe. `[ALERTA]` = un supuesto de datos o escala que hay que revisar.

---

## Paso 3 — Prueba de humo

```powershell
ae RollingHorizon "alg=nsga2 days=1 evals=2000 data=datos tag=smoke"
python ver_plan.py out/smoke/nsga2_s1 datos/zonas.csv
```

Chequeá que corra, que mejore al voraz y que el tiempo por paso (columna `seg` de `pasos.csv`) sea razonable. Con ese tiempo medido podés recalcular la [tabla de tiempos](#tiempos-de-referencia) para tu máquina.

---

## Paso 4 — Calibrar el número de evaluaciones

```powershell
foreach ($e in 2000,5000,10000,20000,40000) {
  ae Experiment "algs=nsga2 pens=cdom runs=5 evals=$e data=datos tag=ev$e"
}
```

Compará el hipervolumen de todos con **la misma normalización** (`analysis.py` normaliza por carpeta, así que no sirve para esto):

```python
import glob, numpy as np, pandas as pd
from pathlib import Path

def nd(P):
    P = np.unique(P, axis=0)
    return P[[i for i, p in enumerate(P) if not any((q <= p).all() and (q < p).any() for q in P)]]

def hv(P, ref):
    P = nd(P); P = P[np.argsort(P[:, 0])]; h, prev = 0, ref[1]
    for x, y in P:
        h += (ref[0] - x) * (prev - y); prev = y
    return h

F = {}
for f in glob.glob("out/ev*/fronts/nsga2_cdom_*.csv"):
    d = pd.read_csv(f); d = d[d.v == 0]                 # solo soluciones factibles (R1)
    F[f] = (Path(f).parts[1], d[["f1", "f2"]].values)

allp = np.vstack([P for _, P in F.values()]); lo, hi = allp.min(0), allp.max(0)
res = {}
for tag, P in F.values():
    res.setdefault(tag, []).append(hv((P - lo) / (hi - lo), (1.1, 1.1)))

for tag, v in sorted(res.items(), key=lambda kv: int(kv[0][2:])):   # orden numérico: ev2000, ev5000, ev10000, ...
    print(f"{tag:8s} HV medio = {np.mean(v):.4f}   sd = {np.std(v):.4f}")
```

**Regla:** quedate con el menor número de evaluaciones tal que pasar al siguiente nivel mejore el hipervolumen medio **menos de ~1 %** y menos que la desviación. En la semana rodante suele alcanzar con menos que en un paso aislado, porque cada paso arranca sembrado con el plan anterior y el voraz.

Dejá el resultado en `config.ps1` (`$E = ...`).

---

## Paso 5 — Calibrar τ y λ

τ y λ **cambian f1**, así que no se comparan por hipervolumen: se eligen por significado y por métricas comunes.

```powershell
foreach ($t in 0.05,0.10,0.20) { foreach ($l in 0,1,5) {
  ae RollingHorizon "alg=nsga2 days=2 evals=$E data=datos tau=$t lambda=$l tag=cal_t${t}_l${l}"
} }
```

```python
import pandas as pd
from pathlib import Path

for d in sorted(Path("out").glob("cal_*/nsga2_s1")):
    tau = float(d.parent.name.split("_t")[1].split("_")[0])
    p = pd.read_csv(d / "pasos.csv"); e = pd.read_csv(d / "estado.csv")
    sobre = 100 * ((e.llenos / e.contenedores) > tau).mean()
    print(f"{d.parent.name:18s} horas_llenas = {8 * p.llenos.sum():8.0f}   zona-turnos sobre tau = {sobre:5.1f}%")
```

**Criterios:**

- **τ:** por criterio operativo (qué proporción de contenedores llenos es aceptable en una zona). Probá 0,05, 0,10 y 0,20.
- **λ:** que el término de tolerancia pese del orden del **20–50 %** del término de horas llenas en el plan voraz (heurística). Probá 0, 1 y 5.
- **Elección:** la combinación que mantiene las zonas bajo τ casi siempre sin subir las horas llenas más de unos pocos puntos.

Dejá el resultado en `config.ps1` (`$TAU`, `$LAM`). Si τ o λ cambiaron mucho, conviene repetir el paso 4 con un par de valores de `evals`.

**Operadores:** dejá los defaults (`cx=0.9`, `mut=1.0`, `swap=0.2`) y tocalos solo si la convergencia es mala. Si hace falta, probá `mut=2` y `swap=0.1` con 3 corridas.

---

## Paso 6 — Comparación en un paso: NSGA-II contra SPEA-2

Cada escenario corre **las cuatro combinaciones** (NSGA-II / SPEA-2 × `cdom` / `soft`), 30 corridas cada una. El informe promete 30 corridas independientes, así que aquí van las 30.

```powershell
$esc = @{
  normal   = "demand=1 fleet=1"
  pico     = "demand=1.2 fleet=1"
  reducida = "demand=1 fleet=0.8"
  picored  = "demand=1.2 fleet=0.8"
}
foreach ($k in $esc.Keys) {
  ae Experiment "runs=30 evals=$E data=datos tau=$TAU lambda=$LAM tag=paso_$k $($esc[$k])"
}
foreach ($k in $esc.Keys) { python analysis.py out/paso_$k }
```

> Los valores de pico y flota reducida son **ejemplos, no datos**. Los escenarios son independientes: se pueden lanzar en terminales distintas.

`analysis.py` imprime hipervolumen e IGD+ por configuración, Shapiro-Wilk, Kruskal-Wallis con Dunn (Holm) y, por pares, Mann-Whitney y Â12. Si en los frentes `v` casi siempre es 0, R1 casi no se activa y `cdom` y `soft` dan lo mismo.

---

## Paso 7 — Piloto de la semana rodante

Tres configuraciones, 3 repeticiones cada una:

```powershell
$S = "data=datos tau=$TAU lambda=$LAM tag=piloto"
ae GreedyBaseline "days=7 $S"
ae RollingHorizon "alg=nsga2 days=7 evals=$E reps=3 seed=1 pen=cdom $S"
ae RollingHorizon "alg=nsga2 days=7 evals=$E reps=3 seed=1 pen=soft $S"
ae RollingHorizon "alg=spea2 days=7 evals=$E reps=3 seed=1 pen=soft $S"
python analysis_rolling.py out/rolling_summary.csv piloto
```

Las tres configuraciones permiten dos comparaciones **limpias**:

- **Algoritmo:** NSGA-II `soft` contra SPEA-2 `soft` (misma penalización).
- **Penalización:** NSGA-II `cdom` contra NSGA-II `soft` (mismo algoritmo).

**Decisión:** con la desviación σ de las horas llenas en el piloto, las repeticiones necesarias contra el voraz son aproximadamente

```
n ≈ 7,85 · σ² / δ²
```

con δ la mejora mínima que te importe detectar. Si da más de 30, usá 30.

---

## Paso 8 — Semana rodante final

Lanzá un proceso por núcleo libre, cada uno con `seed=` y `out=` **distintos** (así no se pisan los `rolling_summary.csv`). El proceso *i* (0 a 3) usa `seed = 1 + 8·i` y 8 repeticiones, con lo que se cubren 32 semanas por configuración.

```powershell
# NSGA-II con constrained-domination: cuatro terminales (cambiar seed y out)
ae RollingHorizon "alg=nsga2 pen=cdom days=7 evals=$E reps=8 seed=1  out=out_n_cdom_0 data=datos tau=$TAU lambda=$LAM tag=final"
ae RollingHorizon "alg=nsga2 pen=cdom days=7 evals=$E reps=8 seed=9  out=out_n_cdom_1 data=datos tau=$TAU lambda=$LAM tag=final"
ae RollingHorizon "alg=nsga2 pen=cdom days=7 evals=$E reps=8 seed=17 out=out_n_cdom_2 data=datos tau=$TAU lambda=$LAM tag=final"
ae RollingHorizon "alg=nsga2 pen=cdom days=7 evals=$E reps=8 seed=25 out=out_n_cdom_3 data=datos tau=$TAU lambda=$LAM tag=final"

# Repetir lo mismo cambiando alg/pen y el prefijo de out:
#   alg=nsga2 pen=soft  -> out_n_soft_0..3
#   alg=spea2 pen=soft  -> out_s_soft_0..3

# Referencia determinista
ae GreedyBaseline "days=7 data=datos tau=$TAU lambda=$LAM tag=final out=out_g"
```

Juntar y analizar:

```powershell
python -c "import pandas as pd,glob; pd.concat(map(pd.read_csv, glob.glob('out_*/rolling_summary.csv'))).to_csv('rolling_final.csv', index=False)"
python analysis_rolling.py rolling_final.csv final
python ver_plan.py out_n_cdom_0/final/nsga2_s1 datos/zonas.csv
```

> **Importante:** las claves de escenario (`data`, `tau`, `lambda`, `demand`, `fleet`, ...) tienen que ser **idénticas** entre el voraz y los MOEA de una misma comparación. Si no, `analysis_rolling.py` los pone en grupos distintos y no los compara.

`analysis_rolling.py` compara cada MOEA con el voraz (que es determinista: una sola corrida) con Wilcoxon de una muestra y la proporción de corridas que lo mejoran, y entre MOEA con Mann-Whitney y Â12.

---

## Paso 9 — Escenarios y sensibilidad

Repetí el paso 8 (o su piloto) cambiando `tag` y agregando:

| Variante | Claves |
|---|---|
| Fin de semana | `satFleet= sunFleet= satDemand= sunDemand=` con valores **reales** de la IM (y `tipo_dia` en `transito.csv` si el tránsito cambia) |
| Día pico | `demand=1.2` |
| Flota reducida | `fleet=0.8` |
| Ventana de planificación | `window=6` y `window=9`, con 5 repeticiones |

El tag distingue los escenarios en `rolling_summary.csv`; el análisis agrupa por tag y parámetros de escenario.

---

## Paso 10 — Pendiente de código

Falta implementar, y el informe los promete:

- GA **mono-objetivo** para la comparación mono-objetivo contra MOEA.
- **Subinstancias por CCZ** para el estudio de escalabilidad.

Se hacen cuando los pasos 1 a 8 estén andando.

---

## Notas de método

- **Hipervolumen entre carpetas:** `analysis.py` normaliza por carpeta; para comparar *entre* corridas de calibración usá el script del paso 4.
- **τ y λ** no se eligen por hipervolumen (cambian el objetivo): se eligen por métricas comunes (horas llenas, zonas sobre τ).
- **`cdom` contra `soft`:** SPEA-2 puede ignorar las restricciones; usalo con `pen=soft`. Para comparar algoritmos, usá la misma penalización en ambos.
- **Repeticiones:** 30 en el paso único (`Experiment`). En la semana rodante podés justificar menos con la fórmula del paso 7, o bajar `evals` y mantener 30.
- **Calibración de `evals`** con NSGA-II solo: SPEA-2 podría necesitar otro valor; si en el paso 6 se ve que no convergió, repetí con más.

---

## Tiempos de referencia

Medidos sobre una instancia sintética del tamaño real (10.461 contenedores, 135 zonas): **≈ 1,9 ms por evaluación** (incluye el calentamiento de la JVM; en tu máquina puede variar, medilo en el paso 3). Un proceso, un núcleo:

| Evaluaciones por paso (E) | Por paso | Una semana (21 pasos) | 30 semanas |
|---|---:|---:|---:|
| 2.000 | 3,8 s | 1,3 min | 0,7 h |
| 5.000 | 9,5 s | 3,3 min | 1,7 h |
| 10.000 | 19 s | 6,7 min | 3,3 h |
| 20.000 | 38 s | 13 min | 6,7 h |
| 40.000 | 76 s | 27 min | 13 h |

El tiempo crece de forma aproximadamente lineal con la ventana (`window`). Con varios procesos en paralelo (uno por núcleo) el tiempo total se divide por el número de procesos.