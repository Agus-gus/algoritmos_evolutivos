package uy.fing.ae;

import java.io.PrintWriter;
import java.nio.file.*;
import java.util.*;
import uy.fing.ae.Simulator.*;

/**
 * E9 (un paso): GA mono-objetivo sobre EXACTAMENTE el mismo problema que Experiment, para sumarlo a la misma carpeta de frentes.
 * Uso: MonoExperiment mono=f1+sum w=0.5 runs=30 evals=40000 pop=100 tag=paso_normal out=out + las mismas claves de $COMUN y de escenario que en E4
 * Escribe out/<tag>/fronts/mono_<modo>_<corrida>.csv (una fila: f1,f2,v) y agrega a out/<tag>/times.csv.
 * Aborta si el estado del problema no coincide con el de los frentes ya guardados (greedy.csv): así se garantiza la comparabilidad.
 */
public class MonoExperiment {
    public static void main(String[] args) throws Exception {
        Map<String, String> a = Scenario.parse(args);
        a.putIfAbsent("warm", "4");
        int runs = Integer.parseInt(a.getOrDefault("runs", "30")), evals = Integer.parseInt(a.getOrDefault("evals", "20000"));
        int pop = Integer.parseInt(a.getOrDefault("pop", "100"));
        double w = Double.parseDouble(a.getOrDefault("w", "0.5")), cx = Double.parseDouble(a.getOrDefault("cx", "0.9"));
        double mut = Double.parseDouble(a.getOrDefault("mut", "1.0")), swap = Double.parseDouble(a.getOrDefault("swap", "0.2"));
        String tag = a.getOrDefault("tag", "base"), out = a.getOrDefault("out", "out");
        String[] modes = a.getOrDefault("mono", "f1+sum").split("\\+");
        Instance in = Scenario.build(a);
        Simulator sim = new Simulator(in);
        State st = sim.initial();
        int warm = Integer.parseInt(a.get("warm")) * Instance.H;
        for (int t = 0; t < warm; t++) st = sim.evaluate(st, t, Greedy.plan(sim, in, st, t), true).first;
        int t0 = warm;
        Path base = Path.of(out, tag);
        Files.createDirectories(base.resolve("fronts"));
        Result g = sim.evaluate(st, t0, Greedy.plan(sim, in, st, t0), false);
        Path gp = base.resolve("fronts/greedy.csv");
        if (Files.exists(gp)) {
            String[] r = Files.readAllLines(gp).get(1).split(",");
            double[] saved = {Double.parseDouble(r[0]), Double.parseDouble(r[1]), Double.parseDouble(r[2])}, now = {g.f1, g.f2, g.v};
            for (int i = 0; i < 3; i++)
                if (Math.abs(saved[i] - now[i]) > 1e-3 * (1 + Math.abs(saved[i])))
                    throw new IllegalStateException("El problema NO coincide con el de los frentes ya guardados en " + base
                        + " (voraz guardado " + Arrays.toString(saved) + " contra actual " + Arrays.toString(now)
                        + "). Usá exactamente las mismas claves ($COMUN, warm, escenario) que en E4.");
            System.out.println("OK: mismo problema que los frentes ya guardados (el voraz coincide).");
        } else try (PrintWriter pw = new PrintWriter(gp.toFile())) { pw.println("f1,f2,v"); pw.printf(Locale.ROOT, "%f,%f,%f%n", g.f1, g.f2, g.v); }

        Path tp = base.resolve("times.csv");
        boolean fresh = !Files.exists(tp);
        try (PrintWriter times = new PrintWriter(Files.newBufferedWriter(tp, StandardOpenOption.CREATE, StandardOpenOption.APPEND))) {
            if (fresh) times.println("alg,pen,run,seconds");
            for (String mode : modes)
                for (int run = 0; run < runs; run++) {
                    long n0 = System.nanoTime();
                    MonoGA.Out o = MonoGA.run(sim, in, st, t0, null, mode, w, pop, evals, cx, mut, swap, 1000 + run);
                    double sec = (System.nanoTime() - n0) / 1e9;
                    Result r = sim.evaluate(st, t0, o.genes.clone(), false);
                    try (PrintWriter pw = new PrintWriter(base.resolve("fronts/mono_" + mode + "_" + run + ".csv").toFile())) {
                        pw.println("f1,f2,v");
                        pw.printf(Locale.ROOT, "%f,%f,%f%n", r.f1, r.f2, r.v);
                    }
                    times.printf(Locale.ROOT, "mono,%s,%d,%.2f%n", mode, run, sec);
                    times.flush();
                    System.out.printf(Locale.ROOT, "mono/%s run %d: f1=%.0f f2=%.0f v=%.0f (voraz f1=%.0f f2=%.0f), %.1fs%n", mode, run, r.f1, r.f2, r.v, g.f1, g.f2, sec);
                }
        }
    }
}
