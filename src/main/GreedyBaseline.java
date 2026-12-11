package uy.fing.ae;

import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;

/** Baseline voraz sobre el calendario (sin jMetal). Uso: GreedyBaseline [days=7] [out=out] [tag=base] [data=datos] [demand=...] ... (ver Scenario) */
public class GreedyBaseline {
    public static void main(String[] args) throws Exception {
        Map<String, String> a = Scenario.parse(args);
        Instance in = Scenario.build(a);
        Simulator sim = new Simulator(in);
        int steps = Integer.parseInt(a.getOrDefault("days", "7")) * Instance.H, warmDays = Integer.parseInt(a.getOrDefault("warm", "0"));
        String out = a.getOrDefault("out", "out"), tag = a.getOrDefault("tag", "base");
        RollingCore.Planner g = (st, t, prev) -> Greedy.plan(sim, in, st, t);
        RollingCore.Metrics m = RollingCore.run(in, sim, g, g, warmDays * Instance.H, steps, Path.of(out, tag, "greedy"));
        RollingCore.appendSummary(Path.of(out, "rolling_summary.csv"), "greedy", 0, tag + " | " + Scenario.describe(a), in, m, warmDays);
        System.out.printf(Locale.ROOT, "greedy %d pasos: horas-llenas=%.0f exceso-tau=%.1f desbordes(cont-turno)=%.0f v=%.0f distancia=%.0f cpu=%.1fs llenos-final=%d%n",
                          steps, m.horas, m.exceso, m.desbordes, m.v, m.dist, m.cpu, m.llenosFinal);
        System.out.println("detalle en " + Path.of(out, tag, "greedy"));
    }
}
