package uy.fing.ae;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.*;
import java.util.Locale;
import uy.fing.ae.Simulator.*;

/** Horizonte rodante sobre el calendario: planifica in.window etapas, ejecuta SOLO la 1ª, avanza (sin dependencias de jMetal). */
public final class RollingCore {
    private RollingCore() {}

    @FunctionalInterface
    public interface Planner { int[] plan(State real, int t0, int[] prev) throws Exception; }

    public static final class Metrics {
        public double horas, exceso, desbordes, v, dist, cpu, maxStep;
        public int llenosFinal, steps;
        public double f1Real(Instance in) { return horas + Instance.DELTA * in.lambda * exceso; }
    }

    public static Metrics run(Instance in, Simulator sim, Planner planner, int steps, Path outDir) throws Exception {
        return run(in, sim, planner, planner, 0, steps, outDir);
    }

    /**
     * Calentamiento común: los primeros warmSteps pasos los decide warmPlanner (el voraz, igual para todos los algoritmos)
     * y NO entran en las métricas; los siguientes `steps` pasos los decide `planner` y son el período medido.
     */
    public static Metrics run(Instance in, Simulator sim, Planner planner, Planner warmPlanner, int warmSteps, int steps, Path outDir) throws Exception {
        State real = sim.initial();
        int[] prev = null;
        Metrics m = new Metrics();
        m.steps = steps;
        try (PlanLog log = new PlanLog(outDir, in)) {
            for (int t = 0; t < warmSteps + steps; t++) {
                boolean warm = t < warmSteps;
                long t0 = System.nanoTime();
                int[] genes = (warm ? warmPlanner : planner).plan(real, t, warm ? null : prev);
                double secs = (System.nanoTime() - t0) / 1e9;
                Result r = sim.evaluate(real, t, genes, true);        // repara genes in place; r.first = estado tras la 1ª etapa
                real = r.first;
                prev = genes;
                double[] s = log.record(t, r, genes, real, secs, warm);
                if (warm) continue;
                m.horas += Instance.DELTA * s[0]; m.desbordes += s[1]; m.v += s[2]; m.dist += s[3]; m.exceso += s[4];
                m.cpu += secs; m.maxStep = Math.max(m.maxStep, secs); m.llenosFinal = (int) s[0];
            }
        }
        return m;
    }

    /** Una fila por corrida en out/rolling_summary.csv (agrega encabezado si el archivo es nuevo). */
    public static void appendSummary(Path file, String alg, long seed, String scen, Instance in, Metrics m, int warmDays) throws IOException {
        boolean fresh = !Files.exists(file);
        if (file.getParent() != null) Files.createDirectories(file.getParent());
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(file, java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND))) {
            if (fresh) w.println("alg,seed,escenario,pasos,window,warm_dias,horas_llenas,exceso_tau,f1_real,desbordes,v_total,dist_total,cpu_s,max_paso_s,llenos_final");
            w.printf(Locale.ROOT, "%s,%d,\"%s\",%d,%d,%d,%.0f,%.2f,%.0f,%.0f,%.0f,%.0f,%.2f,%.2f,%d%n", alg, seed, scen, m.steps, in.window, warmDays,
                     m.horas, m.exceso, m.f1Real(in), m.desbordes, m.v, m.dist, m.cpu, m.maxStep, m.llenosFinal);
        }
    }
}
