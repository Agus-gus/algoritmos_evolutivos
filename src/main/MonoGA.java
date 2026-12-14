package uy.fing.ae;

import java.util.*;
import uy.fing.ae.Simulator.*;

/**
 * GA generacional mono-objetivo (propio, sin jMetal) para la comparación "mono-objetivo vs MOEA" del informe.
 * Mismo genotipo, mismos operadores (cruzamiento por etapas, mutación por reasignación + intercambio entre etapas),
 * misma función de evaluación y mismo presupuesto de evaluaciones que NSGA-II / SPEA-2. Elitismo de 1, torneo binario.
 * Manejo de R1 por factibilidad (Deb): menor violación v gana; a igual v, menor aptitud.
 * mode = "f1"  : minimiza solo las horas llenas (f1), ignora la distancia
 *        "sum" : minimiza (1-w)·f1/f1_voraz + w·f2/f2_voraz  (suma ponderada normalizada con el plan voraz del mismo paso)
 */
public final class MonoGA {
    private MonoGA() {}

    public static final class Out { public int[] genes; public double f1, f2, v; }

    private static final class Ind { int[] g; double f1, f2, v, fit; }

    public static Out run(Simulator sim, Instance in, State st, int t0, int[] prev, String mode, double w,
                          int popSize, int maxEvals, double cx, double mutMult, double swap, long seed) {
        Random rnd = new Random(seed);
        final int K = in.kMax, P = in.window, nv = P * K;
        int[] greedy = Greedy.plan(sim, in, st, t0);
        Result rg = sim.evaluate(st, t0, greedy.clone(), false);
        final double f1ref = Math.max(rg.f1, 1), f2ref = Math.max(rg.f2, 1);
        final boolean sum = mode.equals("sum");
        final double pm = mutMult / nv;
        final int[] cnt = {0};
        final Ind[] best = {null};

        java.util.function.Function<int[], Ind> eval = g -> {
            Ind x = new Ind();
            x.g = g;
            Result r = sim.evaluate(st, t0, x.g, false);          // repara x.g in place
            x.f1 = r.f1; x.f2 = r.f2; x.v = r.v;
            x.fit = sum ? (1 - w) * r.f1 / f1ref + w * r.f2 / f2ref : r.f1;
            cnt[0]++;
            if (best[0] == null || better(x, best[0])) best[0] = x;
            return x;
        };

        // población inicial: voraz, plan previo desplazado, voraz perturbado (25 %), resto aleatorio
        List<Ind> pop = new ArrayList<>();
        pop.add(eval.apply(greedy.clone()));
        if (prev != null && popSize > 1) pop.add(eval.apply(shift(prev, K, P)));
        for (int s = 0; s < popSize / 4 && pop.size() < popSize; s++) {
            int[] c = greedy.clone();
            for (int j = 0; j < nv; j++) if (rnd.nextDouble() < 0.1) c[j] = randomGene(rnd, in);
            pop.add(eval.apply(c));
        }
        while (pop.size() < popSize) {
            int[] c = new int[nv];
            for (int j = 0; j < nv; j++) c[j] = randomGene(rnd, in);
            pop.add(eval.apply(c));
        }

        while (cnt[0] < maxEvals) {
            List<Ind> next = new ArrayList<>();
            next.add(best[0]);                                       // elitismo
            while (next.size() < popSize && cnt[0] < maxEvals) {
                Ind p1 = tournament(pop, rnd), p2 = tournament(pop, rnd);
                int[] c1 = p1.g.clone(), c2 = p2.g.clone();
                if (rnd.nextDouble() <= cx)                          // cruzamiento por etapas
                    for (int p = 0; p < P; p++)
                        if (rnd.nextDouble() < 0.5)
                            for (int k = 0; k < K; k++) { int t = c1[p * K + k]; c1[p * K + k] = c2[p * K + k]; c2[p * K + k] = t; }
                mutate(c1, rnd, in, pm, swap); mutate(c2, rnd, in, pm, swap);
                next.add(eval.apply(c1));
                if (next.size() < popSize && cnt[0] < maxEvals) next.add(eval.apply(c2));
            }
            pop = next;
        }
        Out o = new Out();
        o.genes = best[0].g; o.f1 = best[0].f1; o.f2 = best[0].f2; o.v = best[0].v;
        return o;
    }

    static boolean better(Ind a, Ind b) { return a.v != b.v ? a.v < b.v : a.fit < b.fit; }

    static Ind tournament(List<Ind> pop, Random rnd) {
        Ind a = pop.get(rnd.nextInt(pop.size())), b = pop.get(rnd.nextInt(pop.size()));
        return better(a, b) ? a : b;
    }

    static int randomGene(Random rnd, Instance in) { return rnd.nextDouble() < 0.3 ? 0 : 1 + in.active[rnd.nextInt(in.active.length)]; }

    static void mutate(int[] g, Random rnd, Instance in, double pm, double swap) {
        int K = in.kMax, P = in.window;
        for (int j = 0; j < g.length; j++) if (rnd.nextDouble() < pm) g[j] = randomGene(rnd, in);
        if (rnd.nextDouble() < swap) {
            int p1 = rnd.nextInt(P), p2 = rnd.nextInt(P), kk = rnd.nextInt(K);
            if (p1 != p2) { int t = g[p1 * K + kk]; g[p1 * K + kk] = g[p2 * K + kk]; g[p2 * K + kk] = t; }
        }
    }

    /** Plan de la ventana anterior corrido una etapa (la última se repite). */
    static int[] shift(int[] prev, int k, int window) {
        int[] g = new int[prev.length];
        for (int p = 0; p < window; p++) System.arraycopy(prev, Math.min(p + 1, window - 1) * k, g, p * k, k);
        return g;
    }
}
