package de.vectorflare.skyboxengine.skybox.baked.scripts;

import de.vectorflare.skyboxengine.skybox.baked.SkyFrame;
import de.vectorflare.skyboxengine.skybox.baked.SkyScript;
import org.joml.Vector3d;

/**
 * Port of the tesseract in skyboxes/fourth.glsl: a rotating 4D cube projected to 32 edges, each drawn as a thin core
 * line plus a wide faint halo (the shader's exp(-600d) + 0.14 exp(-90d) glow, approximated by two quads).
 * Layer "tesseract", 64 lines: edge e -> core 2e, halo 2e+1.
 */
public final class FourthScript implements SkyScript {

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
        int e = 0;
        for (int k = 0; k < 16; k++) {
            for (int bit = 1; bit <= 8; bit <<= 1) {
                if ((k & bit) != 0) {
                    continue;
                }
                int j = k | bit;
                boolean isFar = w[k] < 0 && w[j] < 0;
                int rgb = isFar ? rgb(far, 1.3) : rgb(glow, 0.9);
                int haloAlpha = Math.max(26, Math.min(255, (int) Math.round(255 * 0.14 * (isFar ? 1.3 : 0.9))));
                f.line(LAYER, 2 * e, v[k], v[j], 2.0 / 600.0, 0xFF000000 | rgb);
                f.line(LAYER, 2 * e + 1, new Vector3d(v[k]).mul(HALO_PUSH), new Vector3d(v[j]).mul(HALO_PUSH),
                        2.0 / 90.0, (haloAlpha << 24) | rgb);
                e++;
            }
        }
    }

    private static int rgb(double[] c, double mul) {
        int r = (int) Math.round(Math.min(1.0, c[0] * mul) * 255);
        int g = (int) Math.round(Math.min(1.0, c[1] * mul) * 255);
        int b = (int) Math.round(Math.min(1.0, c[2] * mul) * 255);
        return (r << 16) | (g << 8) | b;
    }
}
