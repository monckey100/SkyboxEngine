package de.vectorflare.skyboxengine.skybox.baked.scripts;

import de.vectorflare.skyboxengine.skybox.baked.SkyFrame;
import de.vectorflare.skyboxengine.skybox.baked.SkyScript;

/**
 * Moves the sun and moon of the ocean sky: the sun rises in the north (-z) at T = 0, stands overhead at 6000 and sets
 * in the south; the moon is opposite and never sinks below a few degrees, as in the original shader.
 */
public final class OceanScript implements SkyScript {

    private static final double SUN = Math.toRadians(44), MOON = Math.toRadians(5);

    @Override
    public void tick(SkyFrame f) {
        double a = 2 * Math.PI * f.gameTime01;
        double up = Math.sin(a), north = Math.cos(a);
        place(f, "sun", north, up, SUN, true);
        place(f, "moon", -north, Math.max(-up, 0.05), MOON, false);
    }

    private static void place(SkyFrame f, String layer, double north, double up, double size, boolean sinks) {
        f.panel(layer, north > 0 ? Math.PI : 0, Math.atan2(up, Math.abs(north)), size, sinks);
    }
}
