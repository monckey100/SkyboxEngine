package de.vectorflare.skyboxengine.skybox.baked.scripts;

import de.vectorflare.skyboxengine.skybox.baked.SkyFrame;
import de.vectorflare.skyboxengine.skybox.baked.SkyScript;
import org.joml.Vector3d;

import java.util.List;

/** The conducted weather skies: colours from {@link WeatherColors}, plus the sun, the eclipse, meteors and the comet. */
public final class WeatherScript implements SkyScript {

    private static final int METEORS = 6, PARTS = 3;
    private static final double HALO = Math.toRadians(44), DISC = Math.toRadians(8);
    /** the comet's glow: nested strips (half widths in radians), widest first, in pieces that get short toward the head */
    private static final double[] COMET = {0.110, 0.086, 0.066, 0.050, 0.037, 0.026, 0.017, 0.010, 0.005, 0.002};
    private static final double[] COMET_CUTS = {0.04, 0.12, 0.2, 0.28, 0.37, 0.46, 0.55, 0.64, 0.73, 0.82, 0.9, 0.96, 1};
    private static final int COMET_PIECES = 12;

    private double[][] faces;

    @Override
    public void colors(SkyFrame f, int[] out) {
        if (faces == null) {
            List<?> l = (List<?>) f.params.get("faces");
            faces = new double[l.size() / 2][2];
            for (int n = 0; n < l.size(); n++) {
                faces[n / 2][n % 2] = ((Number) l.get(n)).doubleValue();
            }
        }
        show(f).fill(out, faces);
    }

    private static WeatherColors show(SkyFrame f) {
        return new WeatherColors(((Number) f.params.get("mode")).intValue(), f.T, f.dayTime, f.show);
    }

    @Override
    public void tick(SkyFrame f) {
        WeatherColors w = show(f);
        if (w.mode == WeatherColors.STARFALL) {
            meteors(f, w);
            comet(f, w);
            return;
        }
        if (w.mode == WeatherColors.AURORA) {
            f.visible("crown", w.f > 0);
            f.visible("crowntop", w.f > 0);
            return;
        }
        f.visible("stars", w.starlight() > 0.04);
        f.visible("clouds", w.i > 0.05);
        double az = w.sunX >= 0 ? Math.PI / 2 : -Math.PI / 2, el = Math.atan2(w.sunY, Math.abs(w.sunX));
        f.visible("sun", w.mode == WeatherColors.ECLIPSE || w.sunY > -0.1 && (w.mode == WeatherColors.DOLDRUMS || w.open() > 0.03));
        f.panel("sun", az, el, HALO, false);
        if (w.mode == WeatherColors.ECLIPSE) {
            f.visible("corona", w.i > 0.02);
            f.panel("corona", az, el, HALO, false);
            // the moon slides in from the south as the show builds
            double z = (1 - w.i) * 0.16;
            f.panel("cover", Math.atan2(w.sunX, z), Math.atan2(w.sunY, Math.hypot(w.sunX, z)), DISC, false);
        }
    }

    private static void meteors(SkyFrame f, WeatherColors w) {
        for (int k = 0; k < METEORS; k++) {
            double loc = w.sec * 0.45 + k * 0.618, phase = loc - Math.floor(loc);
            double seed = (Math.floor(loc) * 7 + k * 13) % 4096;
            boolean on = phase <= 0.35 && WeatherColors.hash(seed + 5.3) <= w.i * 0.9;
            if (!on) {
                for (int p = 0; p < PARTS; p++) {
                    f.hideLine("meteors", k * PARTS + p);
                }
                continue;
            }
            double a = (WeatherColors.hash(seed) - 0.5) * 2 * Math.PI, y = 0.25 + 0.70 * WeatherColors.hash(seed + 1.7);
            double c = Math.sqrt(Math.max(1 - y * y, 0)), p = phase / 0.35;
            Vector3d from = new Vector3d(Math.cos(a) * c, y, Math.sin(a) * c);
            Vector3d go = new Vector3d(from).cross(0, 1, 0).normalize().mul(WeatherColors.hash(seed + 3.1) > 0.5 ? 0.8 : -0.8).add(0, -0.45, 0);
            double tail = Math.max(p - 0.18, 0);
            for (int part = 0; part < PARTS; part++) {          // brighter toward the head
                double s0 = tail + (p - tail) * part / PARTS, s1 = tail + (p - tail) * (part + 1) / PARTS;
                double alpha = (0.3 + 0.7 * (part + 0.7) / PARTS) * (1 - p);
                f.line("meteors", k * PARTS + part, new Vector3d(from).fma(s0 * 0.45, go).normalize(),
                        new Vector3d(from).fma(s1 * 0.45, go).normalize(), 0.0035, argb(alpha, 0xE6F2FF));
            }
        }
    }

    private static void comet(SkyFrame f, WeatherColors w) {
        double pass = w.comet();
        f.visible("comethead", pass > 0.1);
        Vector3d head = head(w.f);
        f.panel("comethead", Math.atan2(head.x, head.z), Math.asin(head.y), 0.32, false);
        double[] under = new double[COMET_PIECES];
        for (int g = 0; g < COMET.length; g++) {
            double near = 1 - g * 0.004;          // each strip a little in front of the wider one
            for (int n = 0; n < COMET_PIECES; n++) {
                int id = g * COMET_PIECES + n;
                double t0 = COMET_CUTS[n], t1 = COMET_CUTS[n + 1], t = (t0 + t1) / 2;
                double want = cometGlow(w.f, t, COMET[g] * 0.8) * (0.2 + 0.8 * t) * pass
                        * WeatherColors.smooth(0, 0.6, t) * (COMET[g] < 0.02 ? 1 : 1 - WeatherColors.smooth(0.6, 1, t)), v = want - under[n];
                if (v < 0.003) {
                    f.hideLine("comet", id);
                    continue;
                }
                under[n] = want;
                // the client drops alpha under 0.1: a faint layer is the sky's own colour plus the light, at 0.1
                double alpha = Math.max(v, 0.102);
                Vector3d at = along(w.f, t);
                f.line("comet", id, along(w.f, t0).mul(near), along(w.f, t1).mul(near), 2 * COMET[g], argb(alpha, WeatherColors.plus(w.sky(at.x, at.y, at.z, 0), 0.75, 0.90, 1, v / alpha)));
            }
        }
    }

    /** The shader measures to the straight chord from tail to head, which runs inside the sphere: bright ends, faint middle. */
    private static double cometGlow(double f, double t, double beside) {
        double length = cometLength(f), dip = length * length * t * (1 - t) / 2, r = Math.hypot(beside, dip);
        double head = Math.hypot(beside, length * (1 - t));          // the head's round glow is a picture
        return glow(r) - glow(head);
    }

    private static double glow(double r) {
        return Math.exp(-260 * r) + 0.25 * Math.exp(-30 * r);
    }

    private static double cometLength(double f) {
        return tail(f).distance(head(f));
    }

    private static Vector3d tail(double f) {
        return new Vector3d(1.5 - 2 * f, 0.60, 0.45).normalize();
    }

    private static Vector3d head(double f) {
        return new Vector3d(1 - 2 * f, 0.55, 0.45).normalize();
    }

    private static Vector3d along(double f, double t) {
        return tail(f).lerp(head(f), t).normalize();
    }

    private static int argb(double alpha, int rgb) {
        return (int) Math.round(WeatherColors.clamp(alpha) * 255) << 24 | rgb;
    }
}
