package uy.fing.ae;

import uy.fing.ae.Simulator.State;

/** Baseline voraz determinista: por etapa, cada camión va a la zona permitida con mayor (llenos restantes, suma de antigüedades). */
public final class Greedy {
    private Greedy() {}

    public static int[] plan(Simulator sim, Instance in, State start, int t0) {
        int K = in.kMax, Z = in.nZones, P = in.window;
        int[] genes = new int[P * K];
        State s = start.copy();
        for (int p = 0; p < P; p++) {
            int t = t0 + p;
            int[] full = new int[Z];
            long[] ageSum = new long[Z];
            for (int i = 0; i < in.n; i++)
                if (s.q[i] >= Instance.CAP - 1e-9) { full[in.zone[i]]++; ageSum[in.zone[i]] += s.age[i]; }
            int[] trucks = new int[Z];
            for (int k = 0; k < in.fleetAt(t); k++) {
                int best = -1, bestRem = 0;
                for (int z = 0; z < Z; z++) {
                    if (!in.allowedAt(t, z)) continue;
                    int rem = full[z] - Instance.PER_TRUCK * trucks[z];
                    if (rem <= 0) continue;
                    if (best < 0 || rem > bestRem || (rem == bestRem && ageSum[z] > ageSum[best])) { best = z; bestRem = rem; }
                }
                if (best < 0) break;                              // nada lleno que atender: camión sin usar
                trucks[best]++;
                genes[p * K + k] = best + 1;
            }
            sim.step(s, t, trucks);
        }
        return genes;
    }
}
