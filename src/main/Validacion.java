package uy.fing.ae;

import java.nio.file.*;
import java.util.*;
import uy.fing.ae.Simulator.*;

/**
 * Validación del código contra el informe.  Uso: Validacion [dirDatos]
 *  A) consistencia con el modelo del informe (constantes, IDW, dinámica, recolección, R1, R2/R3, f1/f2 con un
 *     "oráculo" reimplementado aparte y comparado contra Simulator en planes aleatorios)
 *  B) sanidad del baseline voraz
 *  C) realismo de los datos (solo con dirDatos): escala generación/flota, tiempos de llenado, dias_sin_levantar
 * [FALLA] = el código no cumple el informe.  [ALERTA] = supuesto de datos/escala que hay que revisar (no es un bug).
 */
public class Validacion {
    static int pass = 0, fail = 0, warns = 0;

    static void check(String name, boolean ok, String detail) {
        if (ok) pass++; else fail++;
        System.out.println("[" + (ok ? "OK   " : "FALLA") + "] " + name + (detail.isEmpty() ? "" : "  -> " + detail));
    }
    static void warn(String name, boolean ok, String detail) {
        if (!ok) { warns++; System.out.println("[ALERTA] " + name + "  -> " + detail); }
        else System.out.println("[ok   ] " + name + (detail.isEmpty() ? "" : "  -> " + detail));
    }
    static void info(String fmt, Object... a) { System.out.println("        " + String.format(Locale.ROOT, fmt, a)); }
    static String f(String fmt, Object... a) { return String.format(Locale.ROOT, fmt, a); }

    public static void main(String[] a) throws Exception {
        boolean real = a.length > 0;
        Instance in = real ? Instance.load(Path.of(a[0]), Instance.DEFAULT_R, Instance.DEFAULT_BETA, Set.of("Alta"), true)
                           : Instance.synthetic(1500, 12, 7);
        Simulator sim = new Simulator(in);
        sim.generateAfterCollect = false;              // convención del informe: q(t+1)=0 si se recolecta
        System.out.println("== A) Consistencia con el informe ==");
        constantes(in); idw(); dinamica(in); recoleccion(in, sim); r1(in, sim);
        diferencial(in, sim, "semana laboral, ventana " + in.window);
        // calendario: empieza el viernes, fin de semana con demanda/flota/tránsito distintos, y ventana de 5 etapas
        int w0 = in.window, sd0 = in.startDow, km0 = in.kMax;
        double[] dem0 = in.demandDT.clone();
        int[][] fl0 = new int[3][];
        for (int d = 0; d < 3; d++) fl0[d] = in.fleetDT[d].clone();
        boolean[][][] al0 = new boolean[3][3][];
        for (int d = 0; d < 3; d++) for (int h = 0; h < 3; h++) al0[d][h] = in.allowedDT[d][h].clone();
        in.startDow = 4; in.window = 5;
        in.demandDT[1] = 0.8; in.demandDT[2] = 0.6;
        for (int h = 0; h < 3; h++) { in.fleetDT[1][h] = Math.max(1, (int) Math.round(in.fleetDT[0][h] * 0.7)); in.fleetDT[2][h] = Math.max(1, (int) Math.round(in.fleetDT[0][h] * 0.4)); }
        for (int z = 0; z < in.nZones; z += 3) for (int h = 0; h < 3; h++) in.allowedDT[2][h][z] = !in.allowedDT[0][h][z];
        in.refreshKMax();
        diferencial(in, sim, "viernes->fin de semana (demanda 0,8/0,6; flota 0,7/0,4; tránsito distinto), ventana 5");
        check("calendario desde viernes: t=0..2 laborable, t=3..5 sábado, t=6..8 domingo, t=9 vuelve a laborable", in.dayType(0) == 0 && in.dayType(3) == 1 && in.dayType(6) == 2 && in.dayType(9) == 0, "");
        in.startDow = sd0; in.window = w0; in.demandDT = dem0; in.fleetDT = fl0; in.allowedDT = al0; in.refreshKMax();
        System.out.println("== B) Baseline voraz ==");
        greedy(in, sim);
        if (real) { System.out.println("== C) Realismo de los datos ==");  realidad(in); }
        System.out.printf("%nRESUMEN: %d ok, %d fallas, %d alertas%n", pass, fail, warns);
        System.exit(fail == 0 ? 0 : 1);
    }

    // ---------------------------------------------------------------- constantes y partición
    static void constantes(Instance in) {
        check("α_1+α_2+α_3 = 1", Math.abs(Arrays.stream(Instance.ALPHA).sum() - 1) < 1e-12, "");
        check("Q/c = 28 contenedores llenos por camión (14000/500)", Instance.PER_TRUCK == 28, "PER_TRUCK=" + Instance.PER_TRUCK);
        check("δ = 8 h y R1 = 6 turnos (48 h)", Instance.DELTA == 8 && Instance.MAX_AGE == 6, "");
        if (Arrays.equals(in.fleet, new int[]{33, 30, 34}))
            check("flota 33/30/34 -> K_P = 3·34 = 102 genes", 3 * in.kMax == 102, "kMax=" + in.kMax);
        else info("flota de esta instancia %s (no es 33/30/34)", Arrays.toString(in.fleet));
        int tot = 0;
        for (int[] z : in.byZone) tot += z.length;
        check("partición: cada contenedor en exactamente una zona (Σ|Z_k| = N)", tot == in.n, tot + " vs " + in.n);
    }

    // ---------------------------------------------------------------- IDW y generación (ecuaciones del informe)
    static void idw() {
        // c0=(0,0), c1=(300,0); m0=(100,0) pop 90 (d=100 y 200, β=1 -> reparto 2/3 y 1/3); m1 aislada pop 30 -> contenedor más cercano (c1)
        double[][] dq = Generation.dq(new double[]{0, 300}, new double[]{0, 0}, new double[]{100, 5000}, new double[]{0, 5000},
                                      new double[]{90, 30}, 500, 1.0, 1.1, Instance.ALPHA, new double[]{1, 1});
        double tot = 0;
        for (double[] row : dq) for (double x : row) tot += x;
        check("conservación de masa: Σ_h Σ_i Δq = g·Σπ", Math.abs(tot - 1.1 * 120) < 1e-9, f("%.6f vs %.6f", tot, 1.1 * 120));
        boolean ok0 = true, ok1 = true;
        for (int h = 0; h < 3; h++) {
            ok0 &= Math.abs(dq[h][0] - Instance.ALPHA[h] * 1.1 * 60) < 1e-9;        // P0 = 90·2/3
            ok1 &= Math.abs(dq[h][1] - Instance.ALPHA[h] * 1.1 * 60) < 1e-9;        // P1 = 90/3 + 30 aislada
        }
        check("IDW: reparto ∝ 1/max(d,1)^β entre contenedores dentro de R", ok0, "");
        check("IDW: manzana aislada va al contenedor más cercano", ok1, "");
        check("Δq por turno ∝ α_h (0,3 / 0,5 / 0,2)", Math.abs(dq[1][0] / dq[0][0] - 5.0 / 3) < 1e-9 && Math.abs(dq[2][0] / dq[0][0] - 2.0 / 3) < 1e-9, "");
    }

    // ---------------------------------------------------------------- evolución del nivel sin recolección
    static void dinamica(Instance in) {
        Simulator sim = new Simulator(in);
        State s = new State(in.n);
        int[] none = new int[in.nZones];
        double[] cum = new double[in.n];
        int[] ageExp = new int[in.n];
        int bad = 0;
        for (int t = 0; t < 15; t++) {
            int h = t % 3;
            sim.step(s, h, none);
            for (int i = 0; i < in.n; i++) {
                cum[i] += in.dq[h][i] * in.demandAt(t);
                double q = Math.min(Instance.CAP, cum[i]);
                ageExp[i] = q >= Instance.CAP - 1e-9 ? ageExp[i] + 1 : 0;
                if (Math.abs(s.q[i] - q) > 1e-6 || s.age[i] != ageExp[i]) bad++;
            }
        }
        check("q_i(t+1) = min{c, q_i(t)+Δq_{i,h(t+1)}} y a_i cuenta turnos seguidos llenos", bad == 0, bad + " discrepancias");
    }

    // ---------------------------------------------------------------- recolección: Q (R4), prioridad, una vez, resto intacto
    static void recoleccion(Instance in, Simulator sim) {
        State s = new State(in.n);
        int[] none = new int[in.nZones];
        for (int t = 0; t < 15; t++) sim.step(s, t % 3, none);
        int z = 0;
        for (int k = 0; k < in.nZones; k++) if (in.byZone[k].length > in.byZone[z].length) z = k;
        int h = 1;
        for (int m = 1; m <= 2; m++) {
            State b = s.copy(), af = s.copy();
            int[] tr = new int[in.nZones];
            tr[z] = m;
            sim.step(af, h, tr);
            double mass = 0;
            boolean outside = false, others = true, ageReset = true;
            long minC = Long.MAX_VALUE, maxU = -1;
            int col = 0;
            for (int i = 0; i < in.n; i++) {
                boolean collected = b.q[i] > 0 && af.q[i] == 0;
                long prio = (long) b.age[i] * 1000 + Math.round(b.q[i]);
                if (collected) {
                    col++; mass += b.q[i]; minC = Math.min(minC, prio);
                    if (in.zone[i] != z) outside = true;
                    if (af.age[i] != 0) ageReset = false;
                } else {
                    if (in.zone[i] == z && b.q[i] > 0) maxU = Math.max(maxU, prio);
                    if (Math.abs(af.q[i] - Math.min(Instance.CAP, b.q[i] + in.dq[h][i] * in.demandAt(h))) > 1e-6) others = false;
                }
            }
            long full = Arrays.stream(in.byZone[z]).filter(i -> b.q[i] >= Instance.CAP - 1e-9).count();
            String tag = " (m=" + m + " camión/es, zona " + z + ")";
            check("recolecta solo en la zona asignada" + tag, !outside, "");
            check("R4: carga recolectada ≤ m·Q" + tag, mass <= m * Instance.Q + 1e-9, f("%.0f kg de %.0f", mass, m * Instance.Q));
            if (full >= (long) m * Instance.PER_TRUCK)
                check("camión se llena: recolecta m·28 contenedores" + tag, col == m * Instance.PER_TRUCK, col + " recolectados");
            check("orden de recolección: antigüedad y luego nivel (los recolectados son un prefijo)" + tag, col == 0 || minC >= maxU, "");
            check("contenedores no recolectados solo reciben generación" + tag, others, "");
            check("contenedor recolectado queda en a=0" + tag, ageReset, "");
        }
    }

    // ---------------------------------------------------------------- R1: v mide a_i(p) > 6
    static void r1(Instance in, Simulator sim) {
        int z = -1, h0 = -1;
        outer:
        for (int h = 0; h < 3; h++)
            for (int zz : in.active) if (in.allowedAt(h, zz) && in.fleetAt(h) >= 1) { z = zz; h0 = h; break outer; }
        State st = new State(in.n);
        int c = in.byZone[z][0];
        st.q[c] = Instance.CAP; st.age[c] = 6;
        int[] g0 = new int[in.window * in.kMax], g1 = new int[in.window * in.kMax];
        g1[0] = z + 1;                                     // un camión a la zona de c en la etapa 1
        double vNo = sim.evaluate(st, h0, g0, false).v, vSi = sim.evaluate(st, h0, g1, false).v;
        check("R1: contenedor con a=6 sin recolectar acumula violación (1+2+3); recolectarlo en la etapa 1 la evita",
              vNo - vSi >= 6 - 1e-9, f("v sin camión=%.0f, con camión=%.0f", vNo, vSi));
    }

    // ---------------------------------------------------------------- oráculo independiente: R2, R3, f1, f2, v
    static final class Orc { double f1, f2, v; int[] genes; double[] q0; int[] age0; }

    static Orc oracle(Instance in, State start, int h0, int[] genes) {
        Orc o = new Orc();
        o.genes = genes.clone();
        double[] q = start.q.clone();
        int[] age = start.age.clone();
        int K = in.kMax, Z = in.nZones;
        for (int p = 0; p < in.window; p++) {
            int t = h0 + p, h = t % 3;
            int dow = (in.startDow + t / 3) % 7, dt = dow < 5 ? 0 : (dow == 5 ? 1 : 2);   // calendario recalculado aparte
            int[] trucks = new int[Z];
            for (int k = 0; k < K; k++) {
                int g = o.genes[p * K + k];
                boolean valid = k < in.fleetDT[dt][h] && g >= 0 && g <= Z && (g == 0 || in.allowedDT[dt][h][g - 1]);   // R3 y R2
                if (!valid) { o.genes[p * K + k] = 0; continue; }
                if (g > 0) { trucks[g - 1]++; o.f2 += in.distSite[g - 1]; }
            }
            boolean[] taken = new boolean[in.n];
            for (int z = 0; z < Z; z++) {
                if (trucks[z] == 0) continue;
                final int zz = z;
                List<Integer> cand = new ArrayList<>();
                for (int j = 0; j < in.byZone[z].length; j++) if (q[in.byZone[z][j]] > 0) cand.add(j);
                cand.sort((j1, j2) -> {
                    int i1 = in.byZone[zz][j1], i2 = in.byZone[zz][j2];
                    int c = Integer.compare(age[i2], age[i1]);
                    if (c != 0) return c;
                    c = Long.compare(Math.round(q[i2]), Math.round(q[i1]));
                    return c != 0 ? c : Integer.compare(j2, j1);       // mismo desempate que el Simulator
                });
                double cap = trucks[z] * Instance.Q, load = 0;
                for (int j : cand) {
                    int id = in.byZone[z][j];
                    if (load + q[id] > cap) break;
                    load += q[id]; taken[id] = true;
                }
            }
            int[] nFull = new int[Z];
            int full = 0;
            for (int i = 0; i < in.n; i++) {
                if (taken[i]) { q[i] = 0; age[i] = 0; }
                else {
                    q[i] = Math.min(Instance.CAP, q[i] + in.dq[h][i] * in.demandDT[dt]);
                    age[i] = q[i] >= Instance.CAP - 1e-9 ? age[i] + 1 : 0;
                }
                if (q[i] >= Instance.CAP - 1e-9) { nFull[in.zone[i]]++; full++; }
                o.v += Math.max(0, age[i] - Instance.MAX_AGE);
            }
            double exc = 0;
            for (int z = 0; z < Z; z++) exc += Math.max(0, nFull[z] - in.tau * in.byZone[z].length);   // E_{z,p}
            o.f1 += Instance.DELTA * full + Instance.DELTA * in.lambda * exc;                            // f1 del informe
            if (p == 0) { o.q0 = q.clone(); o.age0 = age.clone(); }
        }
        return o;
    }

    static boolean close(double x, double y) { return Math.abs(x - y) <= 1e-6 * (1 + Math.abs(y)); }

    static void diferencial(Instance in, Simulator sim, String etiqueta) {
        Random rnd = new Random(123);
        int[] none = new int[in.nZones];
        State empty = new State(in.n), warm = new State(in.n), over = new State(in.n);
        for (int t = 0; t < 12; t++) warm = sim.evaluate(warm, t, Greedy.plan(sim, in, warm, t), true).first;
        for (int t = 0; t < 15; t++) sim.step(over, t, none);
        State[] starts = {empty, warm, over};
        String[] names = {"vacío", "precalentado (voraz)", "sobrecargado (sin camiones)"};
        for (int si = 0; si < 3; si++) {
            int badObj = 0, badGenes = 0, badState = 0, trials = 60, nViol = 0;
            for (int t = 0; t < trials; t++) {
                int[] genes = new int[in.window * in.kMax];
                for (int j = 0; j < genes.length; j++) genes[j] = rnd.nextDouble() < 0.25 ? 0 : 1 + rnd.nextInt(in.nZones);
                int h0 = t % 9;   // paso absoluto de inicio: cruza turnos y días (y el fin de semana si startDow=4)
                Orc o = oracle(in, starts[si], h0, genes);
                int[] gs = genes.clone();
                Result r = sim.evaluate(starts[si], h0, gs, true);
                if (!close(r.f1, o.f1) || !close(r.f2, o.f2) || !close(r.v, o.v)) badObj++;
                if (!Arrays.equals(gs, o.genes)) badGenes++;
                boolean st = true;
                for (int i = 0; i < in.n && st; i++) st = Math.abs(r.first.q[i] - o.q0[i]) < 1e-9 && r.first.age[i] == o.age0[i];
                if (!st) badState++;
                if (o.v > 0) nViol++;
            }
            String tag = " [" + etiqueta + "; estado " + names[si] + ", " + trials + " planes]";
            check("f1, f2 y v del Simulator = oráculo independiente" + tag, badObj == 0, badObj + " discrepancias");
            check("reparación R2/R3 idéntica a la del oráculo" + tag, badGenes == 0, badGenes + " discrepancias");
            check("estado tras la 1ª etapa (el que se ejecuta en el horizonte rodante) idéntico" + tag, badState == 0, badState + " discrepancias");
            if (si == 2) info("planes con v>0 en el estado sobrecargado: %d de %d (confirma que R1 se ejerce)", nViol, trials);
        }
    }

    // ---------------------------------------------------------------- baseline voraz
    static void greedy(Instance in, Simulator sim) {
        State st = new State(in.n);
        for (int t = 0; t < 12; t++) st = sim.evaluate(st, t, Greedy.plan(sim, in, st, t), true).first;
        int h0 = 0, K = in.kMax;
        int[] g = Greedy.plan(sim, in, st, h0);
        boolean valid = true;
        for (int p = 0; p < in.window; p++)
            for (int k = 0; k < K; k++) {
                int t = h0 + p, x = g[p * K + k];
                if (x != 0 && (k >= in.fleetAt(t) || !in.allowedAt(t, x - 1))) valid = false;
            }
        check("voraz respeta flota (R3) y tránsito (R2) sin necesitar reparación", valid, "");
        Result rg = sim.evaluate(st, h0, g.clone(), false), r0 = sim.evaluate(st, h0, new int[g.length], false);
        check("voraz mejora f1 respecto de no recolectar", rg.f1 <= r0.f1 + 1e-9, f("%.0f vs %.0f", rg.f1, r0.f1));
        Random rnd = new Random(5);
        double mean = 0;
        for (int t = 0; t < 100; t++) {
            int[] r = new int[g.length];
            for (int j = 0; j < r.length; j++) r[j] = rnd.nextDouble() < 0.3 ? 0 : 1 + in.active[rnd.nextInt(in.active.length)];
            mean += sim.evaluate(st, h0, r, false).f1 / 100;
        }
        info("f1: voraz=%.0f | vacío=%.0f | media de 100 planes aleatorios=%.0f  (f2 voraz=%.0f)", rg.f1, r0.f1, mean, rg.f2);
        warn("voraz bate al plan aleatorio medio en f1", rg.f1 <= mean, f("%.0f vs %.0f", rg.f1, mean));
    }

    // ---------------------------------------------------------------- realismo de los datos
    static double pct(double[] sorted, double p) { return sorted.length == 0 ? Double.NaN : sorted[(int) Math.min(sorted.length - 1, Math.floor(p * sorted.length))]; }

    static void realidad(Instance in) {
        double[] daily = new double[in.n];
        double tot = 0;
        for (int i = 0; i < in.n; i++) { daily[i] = in.dq[0][i] + in.dq[1][i] + in.dq[2][i]; tot += daily[i]; }
        double cap = 0, loads = 0;
        for (int h = 0; h < 3; h++) { cap += in.fleet[h] * Instance.Q; loads += in.fleet[h]; }
        info("contenedores=%d, zonas=%d (con contenedores: %d), generación=%.0f kg/día", in.n, in.nZones, in.active.length, tot);
        warn("flota nominal alcanza a sostener la generación (ratio < 1)", tot / cap < 1,
             f("generación/capacidad = %.3f (%.0f vs %.0f kg/día, 1 carga por camión y turno)", tot / cap, tot, cap));
        info("cargas de camión/día = %.0f -> como mucho %.0f contenedores llenos/día; hacen falta ≈ %.0f/día para que no se acumulen",
             loads, loads * Instance.PER_TRUCK, tot / Instance.CAP);
        double[] tf = Arrays.stream(daily).filter(d -> d > 0).map(d -> Instance.CAP / d).sorted().toArray();
        info("tiempo de llenado (días): p10=%.1f mediana=%.1f p90=%.1f | sin población asignada: %d contenedores | llenan en <1 día: %d",
             pct(tf, .1), pct(tf, .5), pct(tf, .9), in.n - tf.length, Arrays.stream(daily).filter(d -> d >= Instance.CAP).count());
        double[] nz = Arrays.stream(in.byZone).mapToDouble(x -> x.length).sorted().toArray();
        info("contenedores por zona: min=%.0f mediana=%.0f max=%.0f | zonas vacías: %d", nz[0], pct(nz, .5), nz[nz.length - 1], in.nZones - in.active.length);
        String[] dtn = {"laborable", "sábado", "domingo"};
        for (int d = 0; d < 3; d++)
            for (int h = 0; h < 3; h++) {
                int blocked = 0;
                for (int z = 0; z < in.nZones; z++) if (!in.allowedDT[d][h][z]) blocked++;
                info("%s, turno %d: flota=%d, zonas bloqueadas por tránsito = %d de %d (regla de tránsito a confirmar)", dtn[d], h + 1, in.fleetDT[d][h], blocked, in.nZones);
            }
        if (in.daysSince != null) {
            double[] lvl = new double[in.n];
            double md = 0;
            for (int i = 0; i < in.n; i++) { lvl[i] = Math.min(1, in.daysSince[i] * daily[i] / Instance.CAP); md += in.daysSince[i] / in.n; }
            double ml = Arrays.stream(lvl).average().orElse(0);
            Arrays.sort(lvl);
            long full = Arrays.stream(lvl).filter(x -> x >= 1).count();
            info("dias_sin_levantar: media=%.2f | nivel que predice el modelo hoy: media=%.2f mediana=%.2f, llenos=%d (%.1f%%)", md, ml, pct(lvl, .5), full, 100.0 * full / in.n);
            warn("nivel medio predicho por el modelo para el estado real ≤ 0,8", ml <= 0.8,
                 "el modelo da contenedores casi llenos desde el inicio: g, R/β o la capacidad c probablemente están sobredimensionados");
        } else info("no hay dias_sin_levantar cargado: no se puede contrastar la tasa de llenado con datos reales");
    }
}
