# config.ps1  — cargar en cada terminal:  . .\config.ps1
$env:MAVEN_OPTS = "-Xmx2g -Dfile.encoding=UTF-8"
function ae($cls, $a) { mvn -q "org.codehaus.mojo:exec-maven-plugin:3.1.0:java" "-Dexec.mainClass=uy.fing.ae.$cls" "-Dexec.args=$a" }

# --- parámetros finales (ver sección 2) ---
$MUT    = 2
$TAU    = 0.10
$LAM    = 1
$E_PASO = 40000     # Experiment (un paso)
$E_ROLL = 35000     # semana rodante  (PROVISORIO hasta E2) / el experimento anterior nos dice que 35000 es el correcto (mirar gemini)
$WARM   = 14         # días de calentamiento voraz común (CONFIRMAR con E1)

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