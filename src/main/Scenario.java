package uy.fing.ae;

import java.io.IOException;
import java.nio.file.Path;
import java.util.*;

/**
 * Todos los supuestos "decidibles" entran por línea de comandos como clave=valor (ver tabla en el README / respuesta).
 *  datos:   data=<dir> R=300 beta=1.5 g=1.1 blocked=Alta[+Media] init=cero|levantes     (sin data= -> instancia sintética: n=2000 z=12 instSeed=42)
 *  modelo:  tau=0.10 lambda=1 window=3 startDow=0(lunes = primer día del período medido) warm=0 (días de calentamiento voraz común)
 *  escenario: demand=1.0 fleet=1.0 satDemand=1 sunDemand=1 satFleet=1 sunFleet=1   (multiplicadores; sáb/dom se aplican encima de demand/fleet)
 */
public final class Scenario {
    private Scenario() {}
    private static final List<String> SCEN_KEYS = List.of("data", "R", "beta", "g", "blocked", "init", "tau", "lambda", "window", "startDow", "warm",
                                                         "demand", "fleet", "satDemand", "sunDemand", "satFleet", "sunFleet", "cx", "mut", "swap");

    public static Map<String, String> parse(String[] args) {
        Map<String, String> m = new LinkedHashMap<>();
        for (String s : args) {
            int i = s.indexOf('=');
            if (i < 0) throw new IllegalArgumentException("argumento esperado clave=valor, llegó: " + s);
            m.put(s.substring(0, i).trim(), s.substring(i + 1).trim());
        }
        return m;
    }

    static double d(Map<String, String> a, String k, double def) { return a.containsKey(k) ? Double.parseDouble(a.get(k)) : def; }
    static int i(Map<String, String> a, String k, int def) { return a.containsKey(k) ? Integer.parseInt(a.get(k)) : def; }

    public static Instance build(Map<String, String> a) throws IOException {
        Instance in;
        if (a.containsKey("data")) {
            Set<String> blocked = new HashSet<>(Arrays.asList(a.getOrDefault("blocked", "Alta").split("\\+")));
            in = Instance.load(Path.of(a.get("data")), d(a, "R", Instance.DEFAULT_R), d(a, "beta", Instance.DEFAULT_BETA), blocked,
                               a.getOrDefault("init", "cero").equals("levantes"), d(a, "g", Instance.DEFAULT_G));
        } else in = Instance.synthetic(i(a, "n", 2000), i(a, "z", 12), i(a, "instSeed", 42));
        in.tau = d(a, "tau", in.tau);
        in.lambda = d(a, "lambda", in.lambda);
        in.window = i(a, "window", in.window);
        int warm = i(a, "warm", 0);          // días de calentamiento común (voraz) antes del período medido
        in.startDow = (((i(a, "startDow", in.startDow) - warm) % 7) + 7) % 7;   // startDow = día en que EMPIEZA el período medido
        double dem = d(a, "demand", 1), fl = d(a, "fleet", 1);
        double[] dm = {1, d(a, "satDemand", 1), d(a, "sunDemand", 1)}, fm = {1, d(a, "satFleet", 1), d(a, "sunFleet", 1)};
        for (int t = 0; t < 3; t++) {
            in.demandDT[t] = dem * dm[t];
            for (int h = 0; h < Instance.H; h++) in.fleetDT[t][h] = Math.max(0, (int) Math.round(in.fleetDT[t][h] * fl * fm[t]));
        }
        in.refreshKMax();
        return in;
    }

    public static String describe(Map<String, String> a) {
        StringBuilder sb = new StringBuilder();
        for (String k : SCEN_KEYS) if (a.containsKey(k)) sb.append(k).append('=').append(a.get(k)).append(' ');
        return sb.length() == 0 ? "base" : sb.toString().trim();
    }
}
