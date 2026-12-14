package uy.fing.ae;

import java.nio.file.Path;
import java.util.*;

/**
 * E9 (semana rodante): GA mono-objetivo en el horizonte rodante, con la misma estructura de salida que RollingHorizon.
 * Uso: MonoRolling mono=f1|sum w=0.5 days=7 reps=8 seed=1 evals=10000 pop=100 tag=final out=out_m_f1_0 + las mismas claves de $COMUN que en E5
 * Filas en <out>/rolling_summary.csv con alg = mono_<modo>; se analizan junto a los demás con analysis_rolling.py (mismo tag y $COMUN).
 */
public class MonoRolling {
    public static void main(String[] args) throws Exception {
        Map<String, String> a = Scenario.parse(args);
        String mode = a.getOrDefault("mono", "f1"), out = a.getOrDefault("out", "out"), tag = a.getOrDefault("tag", "base");
        int days = Integer.parseInt(a.getOrDefault("days", "7")), evals = Integer.parseInt(a.getOrDefault("evals", "20000"));
        int pop = Integer.parseInt(a.getOrDefault("pop", "100")), reps = Integer.parseInt(a.getOrDefault("reps", "1"));
        int warmDays = Integer.parseInt(a.getOrDefault("warm", "0"));
        long seed0 = Long.parseLong(a.getOrDefault("seed", "1"));
        double w = Double.parseDouble(a.getOrDefault("w", "0.5")), cx = Double.parseDouble(a.getOrDefault("cx", "0.9"));
        double mut = Double.parseDouble(a.getOrDefault("mut", "1.0")), swap = Double.parseDouble(a.getOrDefault("swap", "0.2"));
        Instance in = Scenario.build(a);
        Simulator sim = new Simulator(in);
        int steps = days * Instance.H;
        String label = "mono_" + mode;
        String scen = tag + " | pen=" + mode + " evals=" + evals + " pop=" + pop + (mode.equals("sum") ? " w=" + w : "") + " | " + Scenario.describe(a);
        RollingCore.Planner greedy = (st, t, prev) -> Greedy.plan(sim, in, st, t);
        for (int rep = 0; rep < reps; rep++) {
            final long seed = seed0 + rep;
            RollingCore.Planner planner = (st, t, prev) ->
                MonoGA.run(sim, in, st, t, prev, mode, w, pop, evals, cx, mut, swap, seed * 100003L + t).genes;
            RollingCore.Metrics m = RollingCore.run(in, sim, planner, greedy, warmDays * Instance.H, steps, Path.of(out, tag, label + "_s" + seed));
            RollingCore.appendSummary(Path.of(out, "rolling_summary.csv"), label, seed, scen, in, m, warmDays);
            System.out.printf(Locale.ROOT, "%s seed=%d: horas-llenas=%.0f desbordes=%.0f v=%.0f dist=%.0f cpu=%.0fs%n", label, seed, m.horas, m.desbordes, m.v, m.dist, m.cpu);
        }
    }
}
