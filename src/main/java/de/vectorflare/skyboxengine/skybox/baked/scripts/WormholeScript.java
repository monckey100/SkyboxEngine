package de.vectorflare.skyboxengine.skybox.baked.scripts;

import de.vectorflare.skyboxengine.skybox.baked.SkyFrame;
import de.vectorflare.skyboxengine.skybox.baked.SkyScript;

import java.util.Arrays;

/**
 * Flying through the wormhole toward +x: its three planets come out of the haze ahead, pass the player and vanish behind.
 * (The vortex itself needs no code: it is two pictures the client animates, see tools/skybake/wormhole.py.) Numbers are
 * the wormhole shader's, lengths in its units. A planet is shrunk toward the eye to stay inside the sky, which looks the
 * same from the eye. It is always sent to where it will be in GLIDE ticks and gets its next goal before it arrives, so
 * it never stops and waits for a packet.
 */
public final class WormholeScript implements SkyScript {

    private static final int STEPS = 30, GLIDE = 12, EVERY = 4;
    /** ticks from one end to the other, dividing the 24000 tick clock: 10 units a second, the shader's speed */
    private static final int PLANET_TICKS = 500;
    private static final double FROM = 190, TO = -60;
    /** the furthest a planet's edge may be, in sky radii: between the vortex's strands (0.44) and its bent sky (0.62) */
    private static final double PLANET_FAR = 0.6;

    private record Planet(String layer, double distance, double radius, double angle) {
    }

    private static final Planet[] PLANETS = {
            new Planet("fire", 20, 13, Math.toRadians(160)),
            new Planet("earth", 13, 7, Math.toRadians(35)),
            new Planet("gas", 13, 7, Math.toRadians(205))};

    private final double[] lastWay = new double[PLANETS.length];

    public WormholeScript() {
        Arrays.fill(lastWay, 2);        // everything starts with a jump to its place
    }

    @Override
    public void tick(SkyFrame f) {
        for (int i = 0; i < PLANETS.length; i++) {
            double way = (f.T + i * PLANET_TICKS / PLANETS.length) % PLANET_TICKS / (double) PLANET_TICKS;
            boolean jump = f.jumped || way < lastWay[i];
            if (jump || (f.T / 2 + i) % (EVERY / 2) == 0) {
                lastWay[i] = way;
                planet(f, PLANETS[i], jump ? way : Math.min(1, way + GLIDE / (double) PLANET_TICKS), jump);
            }
        }
    }

    private void planet(SkyFrame f, Planet p, double way, boolean jump) {
        double x = FROM + (TO - FROM) * way, y = Math.sin(p.angle) * p.distance, z = -Math.cos(p.angle) * p.distance;
        double away = Math.sqrt(x * x + y * y + z * z);
        double grow = Math.max(0.01, Math.min(1, 20 * Math.min(way, 1 - way)));      // comes out of the haze and goes back into it
        double half = Math.asin(p.radius / away * grow);
        double azimuth = Math.atan2(x, z), elevation = Math.asin(y / away), distance = PLANET_FAR * Math.cos(half);
        int duration = jump ? 0 : GLIDE;
        f.panel(p.layer, azimuth, elevation, 2 * half, distance, 0, duration);
        f.panel(p.layer + "_shade", azimuth, elevation, 2 * half, distance * 0.995, Math.min(STEPS - 1, (int) (way * STEPS)), duration);
    }
}
