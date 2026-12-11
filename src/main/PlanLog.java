package uy.fing.ae;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

import uy.fing.ae.Simulator.*;
import uy.fing.ae.Simulator.Result;
import uy.fing.ae.Simulator.State;

/**
 * Escribe, para cada paso ejecutado, qué se asignó a cada zona. Archivos en la carpeta de salida:
 *  plan.csv    t,dia,dow,turno,id_zona,camiones,recolectados,kg,distancia      (una fila por zona con camiones asignados)
 *  estado.csv  t,id_zona,contenedores,llenos,edad_max,exceso_tau               (estado de cada zona al final del paso)
 *  pasos.csv   t,dia,dow,turno,flota,camiones_usados,llenos,desbordados,v,distancia,exceso_tau,seg,fase(warm|medido)
 */
public final class PlanLog implements AutoCloseable {
    static final String[] DOW = {"lun", "mar", "mie", "jue", "vie", "sab", "dom"};
    private final Instance in;
    private final PrintWriter plan, estado, pasos;

    public PlanLog(Path dir, Instance in) throws IOException {
        this.in = in;
        Files.createDirectories(dir);
        plan = new PrintWriter(dir.resolve("plan.csv").toFile(), "UTF-8");
        estado = new PrintWriter(dir.resolve("estado.csv").toFile(), "UTF-8");
        pasos = new PrintWriter(dir.resolve("pasos.csv").toFile(), "UTF-8");
        plan.println("t,dia,dow,turno,id_zona,camiones,recolectados,kg,distancia");
        estado.println("t,id_zona,contenedores,llenos,edad_max,exceso_tau");
        pasos.println("t,dia,dow,turno,flota,camiones_usados,llenos,desbordados,v,distancia,exceso_tau,seg,fase");
    }

    /** genes = plan ya reparado por Simulator.evaluate. @return {llenos, desbordados, v, distancia, exceso_tau} del paso. */
    public double[] record(int t, Result r, int[] genes, State after, double secs, boolean warm) {
        int K = in.kMax, Z = in.nZones;
        int dia = t / Instance.H, turno = t % Instance.H + 1;
        String dow = DOW[(in.startDow + dia) % 7];
        int[] trucks = new int[Z];
        int used = 0;
        for (int k = 0; k < K; k++) if (genes[k] > 0) { trucks[genes[k] - 1]++; used++; }
        for (int z = 0; z < Z; z++)
            if (trucks[z] > 0)
                plan.printf(Locale.ROOT, "%d,%d,%s,%d,%d,%d,%d,%.0f,%.0f%n", t, dia, dow, turno, in.zoneId[z], trucks[z],
                            r.collCount0[z], r.collKg0[z], trucks[z] * in.distSite[z]);
        int[] nFull = new int[Z], ageMax = new int[Z];
        int full = 0, over = 0;
        double v = 0;
        for (int i = 0; i < in.n; i++) {
            int z = in.zone[i];
            if (after.q[i] >= Instance.CAP - 1e-9) { nFull[z]++; full++; }
            ageMax[z] = Math.max(ageMax[z], after.age[i]);
            if (after.age[i] > Instance.MAX_AGE) { over++; v += after.age[i] - Instance.MAX_AGE; }
        }
        double excTot = 0;
        for (int z = 0; z < Z; z++) {
            if (in.byZone[z].length == 0) continue;
            double exc = Math.max(0, nFull[z] - in.tau * in.byZone[z].length);
            excTot += exc;
            estado.printf(Locale.ROOT, "%d,%d,%d,%d,%d,%.2f%n", t, in.zoneId[z], in.byZone[z].length, nFull[z], ageMax[z], exc);
        }
        pasos.printf(Locale.ROOT, "%d,%d,%s,%d,%d,%d,%d,%d,%.0f,%.0f,%.2f,%.2f,%s%n", t, dia, dow, turno, in.fleetAt(t), used, full, over, v, r.f2First, excTot, secs, warm ? "warm" : "medido");
        return new double[]{full, over, v, r.f2First, excTot};
    }

    @Override public void close() { plan.close(); estado.close(); pasos.close(); }
}
