package uy.fing.ae;

import java.util.List;
import org.uma.jmetal.algorithm.Algorithm;
import org.uma.jmetal.algorithm.multiobjective.nsgaii.NSGAIIBuilder;
import org.uma.jmetal.algorithm.multiobjective.spea2.SPEA2Builder;
import org.uma.jmetal.solution.integersolution.IntegerSolution;

public final class Solver {
    private Solver() {}

    // operadores (se pueden cambiar por línea de comandos: cx=0.9 mut=1.0 (múltiplo de 1/n) swap=0.2)
    static double CX = 0.9, MUT_MULT = 1.0, SWAP = 0.2;
    /** Regla para elegir el plan a ejecutar: "eps" = menor f1 entre las soluciones con f2 <= f2 del voraz (por defecto); "knee" = punto más cercano al ideal normalizado. */
    static String PICK = "eps";

    public static void configure(java.util.Map<String, String> a) {
        CX = Double.parseDouble(a.getOrDefault("cx", "0.9"));
        MUT_MULT = Double.parseDouble(a.getOrDefault("mut", "1.0"));
        SWAP = Double.parseDouble(a.getOrDefault("swap", "0.2"));
        PICK = a.getOrDefault("pick", "eps");
    }

    /** alg = "nsga2" | "spea2". Devuelve el frente aproximado. */
    public static List<IntegerSolution> run(String alg, WastePlanningProblem p, Instance in, int popSize, int maxEvals) {
        var cx = new StageCrossover(CX, in.kMax, true);
        var mut = new StageMutation(MUT_MULT / p.numberOfGenes(), SWAP, in.kMax, in.active);
        Algorithm<List<IntegerSolution>> a;
        if (alg.equals("nsga2"))
            a = new NSGAIIBuilder<>(p, cx, mut, popSize).setMaxEvaluations(maxEvals).build();
        else   // SPEA2 itera por generaciones; si no respeta constraints usar softPenalty=true
            a = new SPEA2Builder<>(p, cx, mut).setPopulationSize(popSize).setMaxIterations(maxEvals / popSize).build();
        a.run();
        return a.result();
    }

    /**
     * Elige del frente devuelto: (1) solo las de menor violación v; (2) de esas, solo las NO DOMINADAS en (f1, f2) [regla pick=eps: la de menor f1 con f2 <= f2 del voraz; pick=knee: la más cercana al ideal]
     * (SPEA-2 puede devolver un archivo con soluciones dominadas de relleno, que estiraban la normalización);
     * (3) la más cercana al punto ideal con objetivos normalizados sobre ese conjunto.
     */
    public static int[] pick(List<IntegerSolution> front, Simulator sim, Instance in, Simulator.State st, int t0) {
        int m = front.size();
        int[][] genes = new int[m][];
        double[][] f = new double[m][];
        double minV = Double.MAX_VALUE;
        for (int s = 0; s < m; s++) {
            genes[s] = new int[front.get(s).variables().size()];
            for (int j = 0; j < genes[s].length; j++) genes[s][j] = front.get(s).variables().get(j);
            Simulator.Result r = sim.evaluate(st, t0, genes[s], false);
            f[s] = new double[]{r.f1, r.f2, r.v};
            minV = Math.min(minV, r.v);
        }
        java.util.List<Integer> cand = new java.util.ArrayList<>();
        for (int s = 0; s < m; s++) {
            if (f[s][2] != minV) continue;
            boolean dominated = false;
            for (int u = 0; u < m && !dominated; u++) {
                if (u == s || f[u][2] != minV) continue;
                dominated = f[u][0] <= f[s][0] && f[u][1] <= f[s][1] && (f[u][0] < f[s][0] || f[u][1] < f[s][1]);
            }
            if (!dominated) cand.add(s);
        }
        if (PICK.equals("eps")) {
            // mejor f1 sin gastar más distancia que el plan voraz de este mismo paso (si el frente tiene alguna así)
            int[] gg = Greedy.plan(sim, in, st, t0);
            Simulator.Result rg = sim.evaluate(st, t0, gg.clone(), false);
            int bestE = -1;
            for (int s : cand) if (f[s][1] <= rg.f2 + 1e-9 && (bestE < 0 || f[s][0] < f[bestE][0])) bestE = s;
            if (bestE >= 0) return genes[bestE];
            // si ninguna cumple, cae al punto de compromiso
        }
        double lo1 = Double.MAX_VALUE, hi1 = -1, lo2 = Double.MAX_VALUE, hi2 = -1;
        for (int s : cand) { lo1 = Math.min(lo1, f[s][0]); hi1 = Math.max(hi1, f[s][0]); lo2 = Math.min(lo2, f[s][1]); hi2 = Math.max(hi2, f[s][1]); }
        int best = cand.get(0);
        double bd = Double.MAX_VALUE;
        for (int s : cand) {
            double d1 = (f[s][0] - lo1) / Math.max(1e-9, hi1 - lo1), d2 = (f[s][1] - lo2) / Math.max(1e-9, hi2 - lo2);
            double d = d1 * d1 + d2 * d2;
            if (d < bd) { bd = d; best = s; }
        }
        return genes[best];
    }
}