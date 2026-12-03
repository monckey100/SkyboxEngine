package de.vectorflare.skyboxengine.skybox.baked.scripts;

import de.vectorflare.skyboxengine.skybox.baked.SkyFrame;
import de.vectorflare.skyboxengine.skybox.baked.SkyScript;
import org.joml.Vector3d;

/**
 * Port of the tesseract in skyboxes/fourth.glsl: a rotating 4D cube projected to 32 edges. The shader measures the
 * distance from the view direction to the straight CHORD between two unit directions; a long chord dips inside the
 * sphere, so only the stretch near each end shows (glowing stubs fading out from the corners). Each edge is drawn as
 * one stub from each end, as long as the shader shows it (dip < ln10/600) and as bright as its mean glow there, each
 * a thin core line plus a wide faint halo (exp(-600d) + 0.14 exp(-90d) by two quads).
 * Layer "tesseract", 128 lines: edge e -> 4e + (end * 2) + (halo ? 1 : 0). The halo is wider, fainter and reaches
 * farther than the core, so each has its own stretch.
 */
public final class FourthScript implements SkyScript {

    /** Ring strength per slice, fitted against the shader (it adds light, the game can only blend layers). */
    private static final double[] RING_GAIN = {0.8, 0.85, 0.9, 0.9, 0.9};

    private static final double[][] GLOW = {{0.62, 0.36, 1.00}, {0.20, 0.92, 0.95}, {0.30, 0.55, 1.00}, {1.00, 0.35, 0.62}, {1.00, 0.78, 0.25}};
    private static final double[][] FAR = {{0.96, 0.90, 1.00}, {0.85, 1.00, 0.98}, {0.90, 0.95, 1.00}, {1.00, 0.92, 0.95}, {1.00, 0.98, 0.90}};
    private static final String LAYER = "tesseract";
    // The halo sits a hair behind the core so the two coplanar quads do not z-fight.
    private static final double HALO_PUSH = 1.003;

    @Override
    public void tick(SkyFrame f) {
        int slice = f.params.get("slice") instanceof Number n ? Math.max(0, Math.min(4, n.intValue())) : 0;
        double t = f.gameTime01 * 24.0;
        double fdA = (t - Math.floor(t)) * 2 * Math.PI;
        double c1 = Math.cos(fdA), s1 = Math.sin(fdA);
        double fdA2 = fdA * 0.5 + slice * 0.6283185;
        double c2 = Math.cos(fdA2), s2 = Math.sin(fdA2);

        Vector3d centre = new Vector3d(0.15, 0.55, 1.0).normalize();
        Vector3d right = new Vector3d(0, 1, 0).cross(centre).normalize();
        Vector3d up = new Vector3d(centre).cross(right);

        Vector3d[] v = new Vector3d[16];
        double[] w = new double[16];
        for (int k = 0; k < 16; k++) {
            double px = (k & 1) != 0 ? 1 : -1, py = (k & 2) != 0 ? 1 : -1, pz = (k & 4) != 0 ? 1 : -1, pw = (k & 8) != 0 ? 1 : -1;
            double x = px * c1 - pw * s1;
            double ww = px * s1 + pw * c1;
            px = x;
            pw = ww;
            double z = pz * c2 - pw * s2;
            pw = pz * s2 + pw * c2;
            pz = z;
            double k4 = 2.2 / (3.2 - pw);
            double x3 = px * k4, y3 = py * k4, z3 = pz * k4;
            v[k] = new Vector3d(centre)
                    .add(right.x * x3 * 0.36 + up.x * y3 * 0.36 + centre.x * z3 * 0.04,
                            right.y * x3 * 0.36 + up.y * y3 * 0.36 + centre.y * z3 * 0.04,
                            right.z * x3 * 0.36 + up.z * y3 * 0.36 + centre.z * z3 * 0.04)
                    .normalize();
            w[k] = pw;
        }

        double[] glow = GLOW[slice], far = FAR[slice];
        // the ring cores are one white texture set shared by all slices: colour them (sent only when it changes)
        f.tint("rings", rgb(glow, RING_GAIN[slice]));
        int e = 0;
        for (int k = 0; k < 16; k++) {
            for (int bit = 1; bit <= 8; bit <<= 1) {
                if ((k & bit) != 0) {
                    continue;
                }
                int j = k | bit;
                boolean isFar = w[k] < 0 && w[j] < 0;
                double[] col = isFar ? far : glow;
                double gain = isFar ? 1.3 : 0.9;
                double rc = reach(v[k], v[j], CORE_DIP), rh = reach(v[k], v[j], HALO_DIP);
                // two stretches per edge (one from each corner), core and halo each; a whole edge = one stretch
                stretch(f, 4 * e, v[k], v[j], rc >= 0.5 ? 1.0 : rc, 2.0 / 600.0, col, gain, slice);
                stretch(f, 4 * e + 1, v[k], v[j], rh >= 0.5 ? 1.0 : rh, 2.0 / 90.0, col, gain, slice);
                stretch(f, 4 * e + 2, v[j], v[k], rc >= 0.5 ? 0.0 : rc, 2.0 / 600.0, col, gain, slice);
                stretch(f, 4 * e + 3, v[j], v[k], rh >= 0.5 ? 0.0 : rh, 2.0 / 90.0, col, gain, slice);
                e++;
            }
        }
    }

    // Stretch shown: the core where exp(-600 dip) >= 0.02, the halo where 0.14 exp(-90 dip) >= 0.008.
    private static final double CORE_DIP = Math.log(1 / 0.02) / 600.0, HALO_DIP = Math.log(0.14 / 0.008) / 90.0;

    /** dip of the chord a->b below the unit sphere at u */
    private static double dip(Vector3d a, Vector3d b, double u) {
        return 1.0 - Math.sqrt(Math.pow(a.x + (b.x - a.x) * u, 2) + Math.pow(a.y + (b.y - a.y) * u, 2) + Math.pow(a.z + (b.z - a.z) * u, 2));
    }

    /** how far along a->b (0..0.5; 0.5 = all of it) the dip stays under max */
    private static double reach(Vector3d a, Vector3d b, double max) {
        if (dip(a, b, 0.5) < max) return 0.5;
        double lo = 0, hi = 0.5;
        for (int i = 0; i < 24; i++) {
            double m = (lo + hi) / 2;
            if (dip(a, b, m) < max) lo = m; else hi = m;
        }
        return lo;
    }

    /**
     * One glowing stretch from a towards b over [0, len] at its mean glow g (per channel, already times the colour).
     * A text background shows base*(1-alpha) + colour*alpha and drops alpha < 0.1, so faint glow is drawn with
     * alpha >= 0.1 and the sky colour under it folded in: colour = (g + base*alpha) / alpha.
     */
    private void stretch(SkyFrame f, int index, Vector3d a, Vector3d b, double len, double width, double[] col, double k, int slice) {
        if (len <= 1e-4) { f.hideLine(LAYER, index); return; }
        double mean = 0;
        for (int i = 0; i < 8; i++) {
            double d = dip(a, b, len * (i + 0.5) / 8);
            // a flat halo quad carries the mean of exp(-90 x) across its width (0.63 of the peak)
            mean += width > 0.01 ? 0.63 * 0.14 * Math.exp(-90 * d) : Math.exp(-600 * d);
        }
        mean = mean / 8 * k;
        Vector3d end = new Vector3d(a).lerp(b, len).normalize();
        Vector3d mid = new Vector3d(a).add(end).normalize();
        double[] base = gradient(slice, mid.y);
        double[] g = {col[0] * mean, col[1] * mean, col[2] * mean};
        double alpha = 0.1;
        for (int c = 0; c < 3; c++) alpha = Math.max(alpha, g[c] / Math.max(1e-3, 1 - base[c]));
        alpha = Math.min(1, alpha);
        if (Math.max(g[0], Math.max(g[1], g[2])) < 0.004) { f.hideLine(LAYER, index); return; }
        int argb = (int) Math.round(alpha * 255) << 24;
        for (int c = 0; c < 3; c++) {
            int v = (int) Math.round(Math.min(1, (g[c] + base[c] * alpha) / alpha) * 255);
            argb |= v << (16 - 8 * c);
        }
        if (width > 0.01) f.line(LAYER, index, new Vector3d(a).mul(HALO_PUSH), end.mul(HALO_PUSH), width, argb);
        else f.line(LAYER, index, a, end, width, argb);
    }

    private static final double[][] TOP = {{0.10, 0.03, 0.20}, {0.00, 0.12, 0.16}, {0.02, 0.05, 0.22}, {0.18, 0.02, 0.12}, {0.16, 0.06, 0.02}};
    private static final double[][] LOW = {{0.02, 0.00, 0.06}, {0.00, 0.03, 0.05}, {0.00, 0.01, 0.07}, {0.05, 0.00, 0.04}, {0.05, 0.01, 0.02}};

    /** the sky under the lines: mix(low, top, smoothstep(-0.5, 0.9, y)) like fourth.glsl */
    private static double[] gradient(int slice, double y) {
        double t = Math.max(0, Math.min(1, (y + 0.5) / 1.4));
        t = t * t * (3 - 2 * t);
        double[] r = new double[3];
        for (int c = 0; c < 3; c++) r[c] = LOW[slice][c] + (TOP[slice][c] - LOW[slice][c]) * t;
        return r;
    }

    private static int rgb(double[] c, double mul) {
        int r = (int) Math.round(Math.min(1.0, c[0] * mul) * 255);
        int g = (int) Math.round(Math.min(1.0, c[1] * mul) * 255);
        int b = (int) Math.round(Math.min(1.0, c[2] * mul) * 255);
        return (r << 16) | (g << 8) | b;
    }
}
