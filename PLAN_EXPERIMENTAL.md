# Plan experimental completo — recolección de residuos en Montevideo (NSGA-II / SPEA-2)

Este documento fija **las variables finales**, justifica cada una con los resultados que ya tenemos, define **el protocolo de medición** (para que todo se compare con la misma vara) y lista **todos los experimentos** con sus comandos, en el orden en que conviene correrlos. Reemplaza los pasos 4 en adelante del `README.md`.

> **Cómo leer la columna "confianza":** *Alta* = respaldado por resultados nuestros con diferencias claras. *Media* = respaldado, pero con limitaciones que hay que declarar. *Baja* = valor estándar o provisorio, sin evidencia propia todavía.

## Índice

1. [Qué cambió en el código (v3)](#1-qué-cambió-en-el-código-v3)
2. [Variables finales y justificación](#2-variables-finales-y-justificación)
3. [Protocolo de medición (la misma vara para todos)](#3-protocolo-de-medición-la-misma-vara-para-todos)
4. [Configuración (`config.ps1`)](#4-configuración-configps1)
5. [Experimentos](#5-experimentos)
6. [Presupuesto de cómputo](#6-presupuesto-de-cómputo)
7. [Mapa contra la sección V del informe](#7-mapa-contra-la-sección-v-del-informe)
8. [Limitaciones a declarar en el informe](#8-limitaciones-a-declarar-en-el-informe)

---

## 1. Qué cambió en el código (v3)

Archivos que cambian respecto de v2 (compará con los tuyos antes de pisar): `PlanLog.java`, `RollingCore.java`, `Scenario.java`, `GreedyBaseline.java`, `RollingHorizon.java`, `Experiment.java`, `analysis.py`; archivo nuevo: `regimen.py`.

| Cambio | Para qué |
|---|---|
| `warm=<días>` en `RollingHorizon`, `GreedyBaseline` y `Experiment` | Calentamiento **común**: los primeros días los decide siempre el voraz y **no entran en las métricas**; el período medido arranca del mismo estado para todos |
| `startDow=` ahora es el día en que **empieza el período medido** | Con `warm=7`, el período medido empieza un lunes si `startDow=0` (el calendario del calentamiento se ajusta solo) |
| Columna `fase` (`warm`/`medido`) en `pasos.csv` y `warm_dias` en `rolling_summary.csv` | Poder separar el calentamiento al analizar |
| `warmplan=self` (solo `RollingHorizon`) | Sensibilidad: que el calentamiento lo decida el propio MOEA |
| `regimen.py` | Decidir cuántos días de calentamiento hacen falta |
| `analysis.py` imprime `pct_factibles`; `python analysis.py <carpeta> todas` incluye soluciones con v > 0 | Saber qué fracción de cada frente viola R1 y no perder frentes enteros si R1 está activa |

Verificado en mi entorno: `Validacion` 43/43 y el calentamiento (21 pasos `warm` + 21 `medido`). Los archivos que dependen de jMetal solo se revisaron por sintaxis, no se compilaron: `mvn clean compile` es el primer paso.

---

## 2. Variables finales y justificación

### 2.1 Resultados de calibración en los que nos apoyamos

**Convergencia (`Experiment`, un paso, NSGA-II `cdom`, 5 corridas por nivel, mismo estado inicial):**

| Evaluaciones | HV medio | sd | Mejora respecto del nivel anterior |
|---:|---:|---:|---:|
| 2.000 | 0,6072 | 0,0027 | — |
| 5.000 | 0,7305 | 0,0103 | +20,3 % |
| 10.000 | 0,8318 | 0,0111 | +13,9 % |
| 20.000 | 0,9232 | 0,0065 | +11,0 % |
| 40.000 | 0,9706 | 0,0062 | +5,1 % |
| 80.000 | 0,9914 | 0,0037 | +2,1 % |
| 160.000 | 1,0017 | 0,0029 | +1,0 % |

**Mutación (a 10.000 evaluaciones, 5 corridas, normalizadas juntas):** `mut=1` → 0,9359 (sd 0,0145); `mut=2` → 0,9532 (sd 0,0095); `mut=4` → 0,9424 (sd 0,0117).

**τ y λ (`RollingHorizon`, 3 días, `E=5000`, `init=levantes`, **una** corrida por celda):**

| τ | λ | horas llenas | exceso τ | zona-turnos sobre τ |
|---:|---:|---:|---:|---:|
| 0,05 | 0 / 1 / 5 | 15.800 / 14.216 / 15.000 | 750,7 / 601,8 / 660,2 | 15,1 % / 14,2 % / 14,8 % |
| 0,10 | 0 / 1 / 5 | 15.800 / 14.688 / 15.704 | 339,9 / 249,7 / 249,5 | 7,2 % / 6,7 % / 7,2 % |
| 0,20 | 0 / 1 / 5 | 15.800 / 16.008 / 15.560 | 103,6 / 68,2 / 51,0 | 2,1 % / 2,0 % / 1,6 % |

### 2.2 Valores y justificación

| Variable | Valor | Justificación | Confianza |
|---|---|---|---|
| **Evaluaciones por paso en `Experiment`** (`$E_PASO`) | **40.000** | La curva no llega a la meseta estricta (mejora < 1 %): cada duplicación rinde la mitad que la anterior y 160k todavía suma +1,0 %. 40k alcanza el 96,9 % del HV de 160k y cuesta un cuarto. Se fija **por presupuesto de cómputo**, con la curva como evidencia | Media |
| **Evaluaciones por paso en la semana rodante** (`$E_ROLL`) | **10.000, provisorio** | Cada paso arranca sembrado con el plan anterior y el voraz, así que necesita menos que el paso aislado. Se confirma en la calibración `roll_e` (experimento E2) | Baja hasta E2 |
| **Mutación** (`mut`, múltiplo de 1/n) | **2** | Sube el HV un 1,8 % respecto de `mut=1` y no empeora; `mut=4` no se distingue. La diferencia **no es significativa** al 5 % (Welch con estos promedios y desviaciones: p ≈ 0,06, n = 5): se adopta como desempate sin costo, y se usa **igual en NSGA-II y SPEA-2** | Baja-Media |
| **Cruzamiento** (`cx`), **swap** (`swap`), **población** (`pop`) | 0,9 / 0,2 / 100 | **No se calibraron**: valores estándar de NSGA-II. Se declara como limitación | Baja |
| **Penalización suave** (λ_v) | 1000 | **No calibrada.** Fijo en el código (`WastePlanningProblem(..., 1000)`). Solo importa si R1 está activa; el `pct_factibles` de E4 indica si importa | Baja |
| **τ** | **0,10** | Con λ = 0 la restricción se viola en el 15,1 % de los zona-turnos si τ = 0,05 (demasiado estricta), en el 7,2 % si τ = 0,10 (activa pero alcanzable) y en el 2,1 % si τ = 0,20 (casi inactiva). Con 0,10 el término de tolerancia influye sin ser inalcanzable | Media |
| **λ** | **1** | A τ = 0,10 reduce el exceso un 27 % (339,9 → 249,7) y λ = 5 no mejora más (249,5). Las diferencias de horas llenas entre filas (±10 %) son **ruido** (se ve en que las tres filas con λ = 0 son idénticas, como corresponde, y en que λ > 0 da a veces *menos* horas que λ = 0): con `E=5000` y una sola corrida no se pueden interpretar. Se respalda con E3 (3 réplicas) | Media-Baja |
| **g** (kg/persona/día) | 1,1 | Dato del informe (CEMPRE, ref. [7]); la tasa de generación resultante fue verificada como consistente con los datos | Media |
| **R, β** (IDW) | 300 m, 1,5 | **Placeholders sin calibrar.** Se estudia su efecto en E8 | Baja |
| **Flota, Q, c** | 33/30/34; 14.000 kg; 500 kg | Del informe | — |
| **Regla de tránsito** | Provisoria por municipio | No hay fuente de datos; se declara como supuesto y se estudia en E8 | Baja |
| **Estado inicial** | `init=levantes` + calentamiento voraz común | Misma condición para todos y cercana a la operación real; ver [sección 3](#3-protocolo-de-medición-la-misma-vara-para-todos) | Media |

> **Importante:** la calibración de evaluaciones y mutación se hizo con `init=cero` y 4 días de calentamiento; la de τ y λ, con `init=levantes` y sin calentamiento común. El protocolo final usa `init=levantes` + calentamiento común. El experimento opcional E2b confirma en pocos minutos que no cambia las conclusiones.

---

## 3. Protocolo de medición (la misma vara para todos)

Todas las comparaciones se hacen bajo estas reglas:

1. **Mismo estado inicial:** `init=levantes` (nivel de cada contenedor estimado desde `dias_sin_levantar`). Es determinista: todos los algoritmos y escenarios arrancan idénticos.
2. **Calentamiento común:** `warm=$WARM` días decididos **siempre por el voraz**, que no cuentan para las métricas. Así el período medido arranca de un estado "de régimen" en vez de un transitorio. **Cómo elegir `$WARM`:** correr el voraz 28 días y que `regimen.py` diga desde qué día el nivel de llenos queda dentro de ±10 % del régimen (E1). Criterio de respaldo: al menos el doble de la mediana del tiempo de llenado que imprime `Validacion` (si es ≈ 3,7 días, unos 7 días).
3. **Período medido:** 7 días (21 pasos), **de lunes a domingo** (`startDow=0` con `warm` activo hace que el período medido empiece un lunes). Cubre laborables, sábado y domingo.
4. **Mismas semillas:** corridas con semillas `1…30` en el rolling y `1000…1029` en `Experiment`; el mismo juego de semillas para todos los algoritmos.
5. **Mismas claves de escenario:** se usa **siempre** la misma cadena `$COMUN` en todos los comandos de una comparación (también en el voraz). Es lo que hace que `analysis_rolling.py` agrupe al voraz con los MOEA.
6. **Mismo presupuesto:** mismas evaluaciones por paso para NSGA-II y SPEA-2.
7. **Métricas** (todas calculadas solo sobre el período medido):

| Métrica | Definición |
|---|---|
| `horas_llenas` | δ · Σ contenedores llenos al final de cada turno (f1 sin penalización) |
| `exceso_tau` | Σ E_{z,p} (exceso sobre la tolerancia) |
| `f1_real` | `horas_llenas` + δ·λ·`exceso_tau` |
| `desbordes` | contenedores-turno con más de 48 h llenos (a > 6) |
| `v_total` | Σ máx(0, a − 6): violación acumulada de R1 |
| `dist_total` | f2 acumulado de los turnos ejecutados |
| `cpu_s`, `max_paso_s` | tiempo de planificación total y del peor paso |
| `pct_factibles` | fracción de cada frente con v = 0 (solo en `Experiment`) |

8. **Sesgo conocido:** como el calentamiento lo hace el voraz, el estado inicial tiene "forma voraz" y podría favorecerlo levemente. Se acota en E7b (`warmplan=self`).

---

## 4. Configuración (`config.ps1`)

```powershell
# config.ps1  — cargar en cada terminal:  . .\config.ps1
$env:MAVEN_OPTS = "-Xmx2g -Dfile.encoding=UTF-8"
function ae($cls, $a) { mvn -q "org.codehaus.mojo:exec-maven-plugin:3.1.0:java" "-Dexec.mainClass=uy.fing.ae.$cls" "-Dexec.args=$a" }

# --- parámetros finales (ver sección 2) ---
$MUT    = 2
$TAU    = 0.10
$LAM    = 1
$E_PASO = 40000     # Experiment (un paso)
$E_ROLL = 10000     # semana rodante  (PROVISORIO hasta E2)
$WARM   = 7         # días de calentamiento voraz común (CONFIRMAR con E1)

# cadena común: TIENE que ser idéntica en voraz y MOEA de una misma comparación
$COMUN = "data=datos init=levantes tau=$TAU lambda=$LAM mut=$MUT warm=$WARM"

# atajo para la semana rodante:  rh <alg> <pen> <seed> <reps> <carpeta_out> <tag> "<claves extra>"
function rh($alg, $pen, $seed, $reps, $outdir, $tag, $extra) {
  ae RollingHorizon "alg=$alg pen=$pen days=7 evals=$E_ROLL reps=$reps seed=$seed out=$outdir tag=$tag $COMUN $extra"
}

# atajo para el GA mono-objetivo (E9):  mr <f1|sum> <seed> <reps> <carpeta_out> <tag> "<claves extra>"
function mr($mode, $seed, $reps, $outdir, $tag, $extra) {
  ae MonoRolling "mono=$mode days=7 evals=$E_ROLL reps=$reps seed=$seed out=$outdir tag=$tag $COMUN $extra"
}
```

---

## 5. Experimentos

Orden recomendado: **E0 → E1 → E2 → (E3, E2b opcionales) → E4 → E5 → E6 → E7 → E8 → E9**. E10 no se hace (ver al final).

### Cómo sumar una configuración a un experimento ya corrido (sin repetir los anteriores)

Los análisis (`analysis.py`, `analysis_rolling.py`) **recalculan todo a partir de los archivos que hay en la carpeta**, así que una configuración nueva se suma sin volver a correr las anteriores, con tres condiciones:

1. **Mismo problema:** exactamente las mismas claves (`$COMUN`, escenario, `warm`) y el mismo código de evaluación que cuando corrieron las anteriores. `MonoExperiment` lo verifica solo: compara el plan voraz con el guardado en `greedy.csv` y aborta si no coincide.
2. **Misma carpeta y nombre de archivo con el patrón `alg_pen_corrida.csv`** (para frentes de `Experiment`) o el mismo `tag` y `$COMUN` (para la semana rodante, así el grupo coincide con el del voraz).
3. **Volver a correr el análisis** (no los experimentos): la normalización de HV e IGD+ usa todos los frentes de la carpeta, así que los valores absolutos de las configuraciones viejas cambian un poco al sumar una nueva. Reportá siempre la tabla final recalculada con todas.

Solo habría que repetir los experimentos viejos si cambia algo que afecta sus resultados (operadores, función de evaluación, datos).

### E0 — Compilar, validar y separar los resultados de calibración

**Objetivo:** partir de un código que cumple el informe y de una carpeta de resultados limpia.

```powershell
. .\config.ps1
mvn clean compile
ae Validacion "datos"
Move-Item out calib_out          # NO usar un nombre que empiece con "out_": el análisis final junta out_*/
```

**Condición para seguir:** `Validacion` con 0 fallas y las alertas resueltas o decididas. Mover `out/` evita mezclar el formato viejo de `rolling_summary.csv` (cambió el encabezado: ahora incluye `warm_dias`).

### E1 — Régimen y días de calentamiento

**Objetivo:** fijar `$WARM` y saber si R1 se viola incluso en régimen.

```powershell
ae GreedyBaseline "days=28 data=datos init=levantes tag=regimen"
python regimen.py out/regimen/greedy
```

**Cómo leerlo:**
- *"calentamiento sugerido B = N días"* → `$WARM = N`.
- *"NO se estabiliza"* → el voraz acumula llenos sin tope: es un problema de escala generación/flota que hay que resolver antes de seguir (todo lo que sigue dependería de un transitorio).
- *"R1 se viola también en régimen"* (`desbordados > 0`) → R1 está activa aun con el voraz. Implica que muchas soluciones tendrán v > 0: mirá `pct_factibles` en E4 y usá `analysis.py <carpeta> todas` si el filtro de factibles deja frentes vacíos.

**Tiempo:** segundos.

### E2 — Calibrar `E_ROLL` (evaluaciones por paso en la semana rodante)

**Objetivo:** elegir el menor número de evaluaciones que no pierda calidad en el resultado que importa (horas llenas), no en hipervolumen.

```powershell
foreach ($e in 5000,10000,20000,40000) {
  ae RollingHorizon "alg=nsga2 days=3 evals=$e reps=3 seed=1 tag=roll_e$e $COMUN"
}
python analysis_rolling.py out/rolling_summary.csv roll_e
```

**Decisión:** el menor `E` cuyo `horas_llenas` medio quede dentro de la desviación entre repeticiones del de 40.000 (y a menos de ~2 %). Se escribe en `$E_ROLL` de `config.ps1`.

**Tiempo:** ≈ 1 h (en paralelo, ≈ 15 min).

### E2b (opcional) — Confirmar mutación y evaluaciones con la vara final

**Objetivo:** comprobar que `mut=2` y la curva de convergencia se sostienen con `init=levantes` + calentamiento común.

```powershell
foreach ($m in 1,2) { ae Experiment "algs=nsga2 pens=cdom runs=5 evals=10000 tag=conf_mut$m $COMUN mut=$m" }
python calib_evals.py conf_mut1 conf_mut2
```

(`calib_evals.py` es el script de hipervolumen que ya tenés, con las carpetas como argumentos.) **Tiempo:** ≈ 4 min.

### E3 (opcional) — Respaldar λ con repeticiones

**Objetivo:** convertir la elección de λ en un resultado con réplicas (hoy es una corrida por celda con `E=5000`).

```powershell
foreach ($l in 0,1,5) { ae RollingHorizon "alg=nsga2 days=3 evals=$E_ROLL reps=3 seed=1 tag=cal3_l$l $COMUN lambda=$l" }
```

```python
import pandas as pd
d = pd.read_csv("out/rolling_summary.csv")
d["tag"] = d.escenario.str.split(" | ", regex=False).str[0]
d = d[d.tag.str.startswith("cal3")]
print(d.groupby("tag")[["horas_llenas", "exceso_tau", "desbordes", "dist_total"]].agg(["mean", "std"]).round(1))
```

Comparar `horas_llenas` y `exceso_tau` (no `f1_real`, que incluye el término de λ y no es comparable entre λ). Si λ = 1 baja el exceso sin subir las horas llenas fuera del ruido, queda justificado. **Tiempo:** ≈ 20 min.

### E4 — Comparación en un paso: NSGA-II contra SPEA-2, `cdom` contra `soft`

**Objetivo (informe, sección V):** comparar NSGA-II y SPEA-2, y penalización suave contra constrained-domination, mirando el frente de Pareto completo.

**Diseño:** 4 escenarios × 4 configuraciones (nsga2/spea2 × cdom/soft) × 30 corridas, `E_PASO` evaluaciones, el voraz como punto de referencia.

```powershell
# una terminal por escenario (corren en paralelo)
ae Experiment "runs=30 evals=$E_PASO tag=paso_normal   $COMUN demand=1   fleet=1"
ae Experiment "runs=30 evals=$E_PASO tag=paso_pico     $COMUN demand=1.2 fleet=1"
ae Experiment "runs=30 evals=$E_PASO tag=paso_reducida $COMUN demand=1   fleet=0.8"
ae Experiment "runs=30 evals=$E_PASO tag=paso_picored  $COMUN demand=1.2 fleet=0.8"
```

Análisis, por escenario:

```powershell
python analysis.py out/paso_normal            # solo soluciones con v = 0
python analysis.py out/paso_normal todas      # incluye infactibles (si pct_factibles es bajo)
python -c "import pandas as pd; print(pd.read_csv('out/paso_normal/times.csv').groupby(['alg','pen']).seconds.agg(['mean','std']).round(1))"
```

**Qué sale:** HV, IGD+, tamaño del frente y `pct_factibles` por configuración; Shapiro-Wilk, Kruskal-Wallis con Dunn (Holm), Mann-Whitney y Vargha-Delaney Â12 por pares; HV e IGD+ del voraz; tiempo de CPU.

**Valores de pico y flota reducida (1,2 y 0,8):** son ejemplos, no datos. Cambialos si tenés cifras reales.

**Tiempo:** ≈ 2,5 h por escenario (120 corridas de ≈ 76 s).

### E5 — Semana rodante, escenario normal (resultado principal)

**Objetivo:** el resultado que más importa: ¿cuánto mejoran los MOEA al voraz en una semana de operación? Cuatro configuraciones:

| Config | Comando base | Qué comparación habilita |
|---|---|---|
| Voraz | `GreedyBaseline` | Referencia |
| NSGA-II `cdom` | `rh nsga2 cdom ...` | Penalización: contra NSGA-II `soft` |
| NSGA-II `soft` | `rh nsga2 soft ...` | Algoritmo: contra SPEA-2 `soft` (misma penalización) |
| SPEA-2 `soft` | `rh spea2 soft ...` | SPEA-2 puede ignorar restricciones, por eso `soft` |

**E5a — Piloto (sacar cuántas repeticiones hacen falta):**

```powershell
ae GreedyBaseline "days=7 tag=piloto $COMUN"
rh nsga2 cdom 1 3 out piloto ""
rh nsga2 soft 1 3 out piloto ""
rh spea2 soft 1 3 out piloto ""
python analysis_rolling.py out/rolling_summary.csv piloto
```

Con la desviación σ de `horas_llenas` y la mejora mínima δ que quieras detectar (contra el voraz):

```
n ≈ 7,85 · σ² / δ²        (tope: 30)
```

**E5b — Corrida final (30 repeticiones por configuración):** un proceso por núcleo libre, cada uno con su `seed` y su carpeta `out_...` (para que no se pisen). Las semillas cubren 1…30 exactamente (8 + 8 + 7 + 7):

```powershell
# ronda 1 — NSGA-II cdom (cuatro terminales)
rh nsga2 cdom  1 8 out_n_cdom_0 final ""
rh nsga2 cdom  9 8 out_n_cdom_1 final ""
rh nsga2 cdom 17 7 out_n_cdom_2 final ""
rh nsga2 cdom 24 7 out_n_cdom_3 final ""

# ronda 2 — NSGA-II soft: igual, con "soft" y carpetas out_n_soft_0..3
# ronda 3 — SPEA-2 soft: igual, con "spea2 soft" y carpetas out_s_soft_0..3

# referencia determinista
ae GreedyBaseline "days=7 out=out_g tag=final $COMUN"
```

Juntar y analizar:

```powershell
python -c "import pandas as pd,glob; pd.concat(map(pd.read_csv, glob.glob('out_*/rolling_summary.csv'))).to_csv('rolling_final.csv', index=False)"
python analysis_rolling.py rolling_final.csv final
python ver_plan.py out_n_soft_0/final/nsga2_s1 datos/zonas.csv      # qué se asignó a cada zona
```

**Qué sale:** por métrica (`horas_llenas`, `f1_real`, `dist_total`, `desbordes`): media y desviación por configuración, Shapiro-Wilk, proporción de corridas que mejoran al voraz y Wilcoxon de una muestra contra el voraz, Kruskal-Wallis y Mann-Whitney + Â12 entre MOEA.

**Tiempo:** unas 10 h de CPU en total (30 × 3 configuraciones × 6,7 min a `E_ROLL = 10.000`); ≈ 2,5 h con 4 procesos.

### E6 — Semana rodante en escenarios de estrés

**Objetivo:** ver si la ventaja de los MOEA se sostiene con más demanda y con menos flota (escenarios del informe: día normal/pico, flota nominal/reducida).

Usá la **mejor configuración de E5** (abajo `nsga2 soft` como ejemplo) y 10 repeticiones:

```powershell
foreach ($e in @(@("pico","demand=1.2 fleet=1"), @("reducida","demand=1 fleet=0.8"), @("picored","demand=1.2 fleet=0.8"))) {
  ae GreedyBaseline "days=7 out=out_g_$($e[0]) tag=est_$($e[0]) $COMUN $($e[1])"
  rh nsga2 soft 1 10 "out_e_$($e[0])" "est_$($e[0])" $e[1]
}
python -c "import pandas as pd,glob; pd.concat(map(pd.read_csv, glob.glob('out_*/rolling_summary.csv'))).to_csv('rolling_final.csv', index=False)"
python analysis_rolling.py rolling_final.csv est_
```

**Fin de semana:** hoy el sábado y el domingo valen igual que un laborable (multiplicadores en 1). Cuando tengas datos reales de la IM, agregá `satFleet= sunFleet= satDemand= sunDemand=` (y `tipo_dia` en `transito.csv`) y repetí E5.

**Tiempo:** ≈ 3,4 h de CPU.

### E7 — Sensibilidad del horizonte (anticipación) y del calentamiento

**E7a — Ventana de planificación.** El informe justifica los MOEA por la *anticipación* (Sección III). Esto lo pone a prueba comparando planificar 1 turno (miope), 3 (el informe) y 6:

```powershell
rh nsga2 soft 1 10 out_w1 vent_w1 "window=1"
rh nsga2 soft 1 10 out_w3 vent_w3 "window=3"
rh nsga2 soft 1 10 out_w6 vent_w6 "window=6"
python -c "import pandas as pd,glob; pd.concat(map(pd.read_csv, glob.glob('out_*/rolling_summary.csv'))).to_csv('rolling_final.csv', index=False)"
python analysis_rolling.py rolling_final.csv vent_
```

Si `window=3` mejora claramente a `window=1`, la anticipación aporta. Con `window=6` el genoma es el doble y puede necesitar más evaluaciones: tenelo en cuenta al interpretar. **Tiempo:** ≈ 3,7 h de CPU (la ventana de 6 es la más cara).

**E7b — Sesgo del calentamiento voraz.** Mismo experimento con el calentamiento decidido por el propio MOEA:

```powershell
rh nsga2 soft 1 10 out_ws warm_self "warmplan=self"
```

Compará con las mismas 10 semillas de E5. Si no cambia el orden de los algoritmos, el sesgo es despreciable. **Tiempo:** ≈ 2,2 h de CPU (el calentamiento también lo planifica el MOEA).

### E8 — Sensibilidad del modelo

**Objetivo (informe: "variación de parámetros g, ω_b, τ, λ"):** ver cuánto dependen los resultados de lo que no pudimos calibrar. Con el voraz, cada corrida tarda segundos.

```powershell
# g: Δq es proporcional a g, así que variar g equivale a variar "demand"
foreach ($d in 0.8,0.9,1.0,1.1,1.2) { ae GreedyBaseline "days=7 out=out_sens tag=sens_g$d $COMUN demand=$d" }

# R y β del IDW (cambian cómo se reparte la población entre contenedores)
foreach ($r in 150,300,500) { ae GreedyBaseline "days=7 out=out_sens tag=sens_R$r $COMUN R=$r" }
foreach ($b in 1,1.5,2)     { ae GreedyBaseline "days=7 out=out_sens tag=sens_b$b $COMUN beta=$b" }

# regla de tránsito: ninguna / solo Alta (actual) / Alta+Media
ae GreedyBaseline "days=7 out=out_sens tag=sens_tr_ninguna $COMUN blocked=NINGUNO"
ae GreedyBaseline "days=7 out=out_sens tag=sens_tr_alta    $COMUN blocked=Alta"
ae GreedyBaseline "days=7 out=out_sens tag=sens_tr_altamedia $COMUN blocked=Alta+Media"

python -c "import pandas as pd; d=pd.read_csv('out_sens/rolling_summary.csv'); d['tag']=d.escenario.str.split(' | ',regex=False).str[0]; print(d[['tag','horas_llenas','exceso_tau','desbordes','dist_total']].to_string(index=False))"
```

**Cómo leerlo:** si `horas_llenas` casi no se mueve con R, β o la regla de tránsito, la conclusión es robusta a esos supuestos; si se mueve mucho, hay que declararlos como determinantes y hacerlo con más cuidado.

**τ y λ en instancias sintéticas** (instancia chica y rápida; sin `data=`):

```powershell
foreach ($t in 0.05,0.10,0.20) { foreach ($l in 0,1,5) {
  ae RollingHorizon "alg=nsga2 days=7 evals=$E_ROLL reps=5 seed=1 out=out_sint tag=sint_t${t}_l${l} tau=$t lambda=$l mut=$MUT warm=4"
} }
```

**ω_b (influencia por barrio):** no está modelado (los datos de barrio no entran al pipeline y se usa ω = 1). Se declara como no cubierto.

**Tiempo:** el voraz son segundos; el bloque sintético ≈ 1 h.

### E9 — Mono-objetivo contra MOEA

**Objetivo (informe, sección V):** ver qué aporta optimizar dos objetivos con un frente de Pareto frente a un GA que optimiza uno solo.

**Implementación:** GA generacional propio (`MonoGA`, sin jMetal), con los mismos operadores, la misma función de evaluación y el mismo presupuesto de evaluaciones que NSGA-II / SPEA-2; elitismo de 1, torneo binario y R1 por factibilidad (menor violación gana). Dos variantes:

| Modo | Qué minimiza |
|---|---|
| `mono=f1` | Solo las horas llenas (ignora la distancia) |
| `mono=sum` (`w=0.5`) | (1 − w)·f1/f1_voraz + w·f2/f2_voraz: suma ponderada normalizada con el plan voraz de ese paso como referencia |

**E9a — Un paso** (se suma a la carpeta de E4 del escenario normal, con **las mismas claves que E4**):

```powershell
ae MonoExperiment "mono=f1+sum w=0.5 runs=30 evals=$E_PASO tag=paso_normal $COMUN demand=1 fleet=1"
python analysis.py out/paso_normal
```

Cada corrida deja un solo punto (f1, f2, v) en `fronts/mono_f1_<n>.csv` o `mono_sum_<n>.csv`, y `analysis.py` lo trata como una configuración más (`mono_f1`, `mono_sum`): HV, IGD+ y las pruebas por pares. Un punto cubre mucho menos área que un frente, así que el hipervolumen va a ser menor casi por construcción; lo informativo es **dónde cae** ese punto respecto del frente y del voraz. **Tiempo:** ≈ 40 min por modo.

**E9b — Semana rodante** (mismas semillas que E5b, 30 repeticiones por modo; cuatro terminales por modo):

```powershell
mr f1  1 8 out_m_f1_0 final ""
mr f1  9 8 out_m_f1_1 final ""
mr f1 17 7 out_m_f1_2 final ""
mr f1 24 7 out_m_f1_3 final ""
# igual con "sum" y carpetas out_m_sum_0..3

python -c "import pandas as pd,glob; pd.concat(map(pd.read_csv, glob.glob('out_*/rolling_summary.csv'))).to_csv('rolling_final.csv', index=False)"
python analysis_rolling.py rolling_final.csv final
```

Las filas `mono_f1` y `mono_sum` entran en el mismo grupo que el voraz y los MOEA siempre que `$COMUN` sea idéntico al de E5b. **Tiempo:** unas 1,6 h de CPU por modo (≈ 25 min con 4 procesos).

**Cómo leerlo:** compará `horas_llenas` **y** `dist_total` contra NSGA-II con `pick=eps` (que elige menor f1 con distancia ≤ la del voraz). `mono=f1` debería lograr horas iguales o menores a costa de más distancia; `mono=sum` depende del peso w, que es fijo y a priori, justo lo que el informe dice que un MOEA evita. Si el MOEA con `pick=eps` iguala las horas del mono-objetivo sin pasarse de distancia, queda mostrado el valor del enfoque multiobjetivo. Como el GA es de elaboración propia y su aptitud usa el plan voraz como referencia, declaralo en el informe.

### E10 — Escalabilidad por CCZ *(no se hace)*

Se deja como trabajo futuro y se declara en las limitaciones. Como aproximación sin código nuevo se puede mostrar cómo crece el tiempo con el tamaño usando instancias sintéticas (la de tamaño real sale de E5):

```powershell
foreach ($n in 500,1000,2000,5000) {
  ae RollingHorizon "alg=nsga2 days=2 evals=$E_ROLL reps=3 n=$n z=$([int]($n/150)) tag=esc_n$n mut=$MUT warm=4"
}
python -c "import pandas as pd; d=pd.read_csv('out/rolling_summary.csv'); d['tag']=d.escenario.str.split(' | ',regex=False).str[0]; d=d[d.tag.str.startswith('esc_')]; d['seg_por_paso']=d.cpu_s/d.pasos; print(d.groupby('tag').seg_por_paso.agg(['mean','std']).round(2))"
```

No es una escalabilidad por CCZ (subinstancias reales con flota proporcional), solo del tiempo por paso con el número de contenedores.

---

## 6. Presupuesto de cómputo

Estimación con ≈ 1,9 ms por evaluación (medido en una instancia sintética del tamaño real; incluye el calentamiento de la JVM, así que verificalo con la columna `seg` de `pasos.csv`). CPU en un núcleo; el "tiempo real" supone 4 procesos en paralelo.

| Experimento | Corridas | CPU | Tiempo real (4 procesos) |
|---|---|---:|---:|
| E1 régimen | 1 | segundos | segundos |
| E2 calibrar `E_ROLL` | 12 | ≈ 1 h | ≈ 15 min |
| E4 un paso (4 escenarios) | 480 | ≈ 10 h | ≈ 2,5 h |
| E5a piloto | 9 | ≈ 1 h | ≈ 15 min |
| E5b semana final | 90 | ≈ 10 h | ≈ 2,5 h |
| E6 estrés (3 escenarios) | 30 | ≈ 3,4 h | ≈ 1 h |
| E7a ventana | 30 | ≈ 3,7 h | ≈ 55 min |
| E7b calentamiento propio | 10 | ≈ 2,2 h | ≈ 35 min |
| E8 sensibilidad | ≈ 70 + 45 | ≈ 1 h | ≈ 15 min |
| E9 mono-objetivo (un paso + semana) | 60 + 60 | ≈ 4,4 h | ≈ 1,2 h |
| **Total** | | **≈ 36 h** | **≈ 9 h** |

Si E2 baja `E_ROLL` a 5.000, los experimentos de semana rodante se reducen a la mitad.

---

## 7. Mapa contra la sección V del informe

| Punto del informe | Experimento |
|---|---|
| Instancias: contenedores IMM, Censo 2023, flota por turno | Todos (`data=datos`) |
| Escenarios: día normal / pico, flota nominal / reducida | E4, E6 |
| Variación de g, τ, λ en sintéticas | E8 |
| Variación de ω_b | No cubierto (declarar) |
| Subinstancias por CCZ para escalabilidad | No se hace (se declara); aproximación con sintéticas en E10 |
| Baseline voraz | E4 (punto de referencia), E5, E6 |
| NSGA-II contra SPEA-2 | E4, E5 |
| Mono-objetivo contra MOEA | E9 |
| Penalización suave contra constrained-domination | E4, E5 |
| Hipervolumen, IGD+ | E4 (`analysis.py`) |
| Desbordes, violaciones R1, distancia, tiempo de CPU | E5, E6 (`analysis_rolling.py`) y `times.csv` de E4 |
| 30 corridas independientes | E4 (30), E5b (30) |
| Shapiro-Wilk, Mann-Whitney / Kruskal-Wallis con Dunn-Holm, Vargha-Delaney | `analysis.py`, `analysis_rolling.py` |
| Calibración previa | Sección 2 de este documento y E2, E3 |

---

## 8. Limitaciones a declarar en el informe

- El número de evaluaciones se fijó **por presupuesto de cómputo**: la curva de convergencia no alcanza la meseta (40k está al 96,9 % del HV de 160k).
- La mutación (`mut=2`) se eligió con una diferencia **no significativa** (p ≈ 0,06, n = 5). Cruzamiento, swap, población y la penalización suave λ_v **no se calibraron**.
- τ y λ se eligieron con corridas únicas y sin converger (`E=5000`); E3 las respalda con réplicas.
- R y β del IDW, y la regla de tránsito, son **supuestos sin dato** (E8 mide su efecto).
- El fin de semana se modela igual que un día laborable hasta contar con datos reales.
- El calentamiento lo hace el voraz (E7b acota el sesgo).
- ω_b (influencia por barrio) no está modelado: se usa ω = 1.
- No se estudió la escalabilidad por CCZ (solo una aproximación con instancias sintéticas).
- El GA mono-objetivo es de elaboración propia (mismos operadores y presupuesto que los MOEA, no el de jMetal).
- El modelo es discreto por zona: no ordena visitas ni calcula tiempos de viaje; la distancia al sitio de disposición es un proxy.
- Generación determinista, flota homogénea y una carga por camión y turno (supuestos del informe).