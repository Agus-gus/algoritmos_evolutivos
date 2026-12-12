package uy.fing.ae;

import java.nio.file.Path;
import java.util.*;
import org.uma.jmetal.solution.integersolution.IntegerSolution;
import org.uma.jmetal.util.pseudorandom.JMetalRandom;

/**
 * Horizonte rodante con un MOEA sobre el calendario. Uso (clave=valor; el resto de las claves son las de Scenario):
 *   RollingHorizon alg=nsga2|spea2|greedy days=7 reps=10 seed=1 evals=20000 pop=100 pen=cdom|soft tag=base out=out data=datos ...
 * Salida: out/<tag>/<alg>_s<seed>/{plan,estado,pasos}.csv y una fila por corrida en out/rolling_summary.csv
 */
public class RollingHorizon {
    public static void main(String[] args) throws Exception {
        Map<String, String> a = Scenario.parse(args);
        String alg = a.getOrDefault("alg", "nsga2"), out = a.getOrDefault("out", "out"), tag = a.getOrDefault("tag", "base");
        int days = Integer.parseInt(a.getOrDefault("days", "7")), evals = Integer.parseInt(a.getOrDefault("evals", "20000"));
        int pop = Integer.parseInt(a.getOrDefault("pop", "100")), reps = alg.equals("greedy") ? 1 : Integer.parseInt(a.getOrDefault("reps", "1"));
        long seed0 = Long.parseLong(a.getOrDefault("seed", "1"));
        boolean soft = a.getOrDefault("pen", "cdom").equals("soft");
        int warmDays = Integer.parseInt(a.getOrDefault("warm", "0"));
        Solver.configure(a);
        Instance in = Scenario.build(a);
        Simulator sim = new Simulator(in);
        int steps = days * Instance.H;
        String scen = tag + " | pen=" + (soft ? "soft" : "cdom") + " evals=" + evals + " pop=" + pop + " pick=" + Solver.PICK + " | " + Scenario.describe(a);
        for (int rep = 0; rep < reps; rep++) {
            long seed = seed0 + rep;
            JMetalRandom.getInstance().setSeed(seed);
            RollingCore.Planner planner = alg.equals("greedy")
                ? (st, t, prev) -> Greedy.plan(sim, in, st, t)
                : (st, t, prev) -> {
                    WastePlanningProblem p = new WastePlanningProblem(sim, in, st, t, soft, 1000);
                    p.seedInitialPopulation(pop, prev);
                    List<IntegerSolution> front = Solver.run(alg, p, in, pop, evals);
                    return Solver.pick(front, sim, in, st, t);
                };
            RollingCore.Planner greedy = (st, t, prev) -> Greedy.plan(sim, in, st, t);
            // warmplan=self: el calentamiento lo decide el propio MOEA (sensibilidad: el estado inicial deja de ser "forma voraz")
            RollingCore.Planner warmPl = "self".equals(a.get("warmplan")) ? planner : greedy;
            RollingCore.Metrics m = RollingCore.run(in, sim, planner, warmPl, warmDays * Instance.H, steps, Path.of(out, tag, alg + "_s" + seed));
            RollingCore.appendSummary(Path.of(out, "rolling_summary.csv"), alg, seed, scen, in, m, warmDays);
            System.out.printf(Locale.ROOT, "%s seed=%d: horas-llenas=%.0f desbordes=%.0f v=%.0f dist=%.0f cpu=%.0fs (max paso %.1fs)%n",
                              alg, seed, m.horas, m.desbordes, m.v, m.dist, m.cpu, m.maxStep);
        }
    }
}