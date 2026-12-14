package uy.fing.ae;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.uma.jmetal.solution.integersolution.IntegerSolution;
import org.uma.jmetal.util.pseudorandom.JMetalRandom;

import uy.fing.ae.Simulator.*;
import uy.fing.ae.Simulator.Result;
import uy.fing.ae.Simulator.State;

/**
 * Compara NSGA-II vs SPEA-2 y constrained-domination vs penalización suave sobre UN paso de planificación
 * (estado precalentado con el voraz). Uso: Experiment algs=nsga2+spea2 pens=cdom+soft cx=0.9 mut=1.0 swap=0.2 runs=30 evals=20000 warm=4(días) pop=100 tag=base out=out data=datos ... (+ claves de Scenario)
 * Escribe out/<tag>/fronts/<alg>_<pen>_<run>.csv (f1,f2,v re-evaluados), greedy.csv y out/<tag>/times.csv
 * Con warm=D días, el paso planificado es el primero tras el calentamiento y cae en startDow (por defecto lunes).
 */
public class Experiment {
    /** pens=cdom+soft (por defecto ambas) */
    static boolean[] pens(Map<String, String> a) {
        String[] p = a.getOrDefault("pens", "cdom+soft").split("\\+");
        boolean[] r = new boolean[p.length];
        for (int i = 0; i < p.length; i++) r[i] = p[i].equals("soft");
        return r;
    }

    public static void main(String[] args) throws Exception {
        Map<String, String> a = Scenario.parse(args);
        int runs = Integer.parseInt(a.getOrDefault("runs", "30")), evals = Integer.parseInt(a.getOrDefault("evals", "20000"));
        a.putIfAbsent("warm", "4");                      // días de calentamiento voraz (como en RollingHorizon)
        int warm = Integer.parseInt(a.get("warm")) * Instance.H, pop = Integer.parseInt(a.getOrDefault("pop", "100"));
        String tag = a.getOrDefault("tag", "base"), out = a.getOrDefault("out", "out");
        Solver.configure(a);
        Instance in = Scenario.build(a);
        Simulator sim = new Simulator(in);
        State st = sim.initial();
        for (int t = 0; t < warm; t++) st = sim.evaluate(st, t, Greedy.plan(sim, in, st, t), true).first;
        int t0 = warm;
        Path base = Path.of(out, tag);
        Files.createDirectories(base.resolve("fronts"));
        Result g = sim.evaluate(st, t0, Greedy.plan(sim, in, st, t0), false);
        try (PrintWriter w = new PrintWriter(base.resolve("fronts/greedy.csv").toFile())) { w.println("f1,f2,v"); w.printf(Locale.ROOT, "%f,%f,%f%n", g.f1, g.f2, g.v); }
        Path tp = base.resolve("times.csv");
        boolean freshTimes = !Files.exists(tp);
        try (PrintWriter times = new PrintWriter(Files.newBufferedWriter(tp, StandardOpenOption.CREATE, StandardOpenOption.APPEND))) {
            if (freshTimes) times.println("alg,pen,run,seconds");
            for (String alg : a.getOrDefault("algs", "nsga2+spea2").split("\\+"))
                for (boolean soft : pens(a))
                    for (int run = 0; run < runs; run++) {
                        JMetalRandom.getInstance().setSeed(1000 + run);
                        WastePlanningProblem p = new WastePlanningProblem(sim, in, st, t0, soft, 1000);
                        p.seedInitialPopulation(pop, null);
                        long n0 = System.nanoTime();
                        List<IntegerSolution> front = Solver.run(alg, p, in, pop, evals);
                        double sec = (System.nanoTime() - n0) / 1e9;
                        String pen = soft ? "soft" : "cdom";
                        try (PrintWriter w = new PrintWriter(base.resolve("fronts/" + alg + "_" + pen + "_" + run + ".csv").toFile())) {
                            w.println("f1,f2,v");
                            for (IntegerSolution s : front) {
                                int[] genes = new int[s.variables().size()];
                                for (int j = 0; j < genes.length; j++) genes[j] = s.variables().get(j);
                                Result r = sim.evaluate(st, t0, genes, false);
                                w.printf(Locale.ROOT, "%f,%f,%f%n", r.f1, r.f2, r.v);
                            }
                        }
                        times.printf(Locale.ROOT, "%s,%s,%d,%.2f%n", alg, pen, run, sec);
                        times.flush();
                        System.out.printf(Locale.ROOT, "%s/%s run %d: %d sol, %.1fs%n", alg, pen, run, front.size(), sec);
                    }
        }
    }
}
