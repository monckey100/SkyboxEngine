package de.vectorflare.skyboxengine.skybox.baked.scripts;

import java.util.Arrays;

/**
 * The colours of the conducted weather skies (Magika aurora / starfall / eclipse, sea squall / doldrums / tide / kraken):
 * the smooth parts of magika.glsl and sea.glsl, evaluated at the points the dome's masks stand for. The pictures
 * (stars, clouds, curtains) are baked; only their colour comes from here. No Bukkit types, so the bake tool can run it.
 */
public final class WeatherColors {

    public static final int AURORA = 0, STARFALL = 1, ECLIPSE = 2, SQUALL = 3, DOLDRUMS = 4, TIDE = 5, KRAKEN = 6;

    /** dome masks: zenith, then these elevations (degrees) at 8 compass points each, then straight down */
    static final double[] ELEVATIONS = {50, 28, 14, 6, 0, -5, -20};
    public static final int NADIR = 1 + ELEVATIONS.length * 8;
    public static final int STARS = NADIR + 1, STARS_MORE = STARS + 1, STARS_MOST = STARS + 2, TWINKLE_A = STARS + 3,
            TWINKLE_B = STARS + 4, HALO = STARS + 5, DISC = STARS + 6, COVER = STARS + 7, CORONA = STARS + 8, BAND = STARS + 9,
            CROWN = STARS + 10, MOON = STARS + 11, SHIMMER = STARS + 12, CLOUDS = STARS + 13;
    public static final int FACES = 42;
    /** one cloud colour per face, then the near and the far curtain at 12 compass points */
    public static final int CURTAINS = CLOUDS + FACES, COMET = CURTAINS + 24, SUN_SKY = COMET + 1, COUNT = SUN_SKY + 1;

    final int mode;
    final double i, f, sec, sunX, sunY, day, low;

    public WeatherColors(int mode, long worldTime, double clock, int show) {
        this.mode = mode;
        i = clamp(show / 200.0);
        f = clamp((show - 200) / 55.0);
        sec = worldTime / 20.0;
        double a = clock / 24000.0 * 2 * Math.PI;
        sunX = Math.cos(a);
        sunY = Math.sin(a);
        day = smooth(-0.14, 0.20, sunY);
        low = 1 - smooth(0, 0.45, Math.abs(sunY));
    }

    /** faces: azimuth and elevation (radians) of every face's middle, in the order of the sky file */
    public void fill(int[] out, double[][] faces) {
        Arrays.fill(out, 0);
        out[0] = rgb(sky(0, 1, 0, LIGHT));
        for (int e = 0; e < ELEVATIONS.length; e++) {
            for (int k = 0; k < 8; k++) {
                out[1 + e * 8 + k] = rgb(skyAt(k * Math.PI / 4, Math.toRadians(ELEVATIONS[e]), LIGHT));
            }
        }
        out[NADIR] = rgb(sky(0, -1, 0, LIGHT));
        if (i > 0.05 && (mode == SQUALL || mode == KRAKEN)) {
            // the thinnest cloud still covers a tenth of the sky with the cloud colour: the sky behind makes up for it
            double k = (1 - VEIL * (1 - smooth(0.05, 0.6, i))) / (1 - VEIL);
            brighten(out, 0, 1 + 5 * 8, k);
        }
        if (mode == STARFALL || mode == TIDE) {                     // the milky way / moon picture covers everything
            brighten(out, 0, NADIR + 1, 1 / (1 - VEIL));
        }
        if (mode == TIDE) {                                         // the shimmer covers the walls
            brighten(out, 1 + 8, NADIR, 1 / (1 - VEIL));
        }
        double[] top = skyAt(0, 0.35, 0.5), sun = sky(sunX, sunY, 0, 0.5);
        double open = open();
        double stars = starlight();

        out[STARS] = plus(top, 1, 1, 1, stars);
        out[STARS_MORE] = fade(top, 1, 1, 1, smooth(0.15, 0.6, i));
        out[STARS_MOST] = fade(top, 1, 1, 1, smooth(0.55, 1, i));
        double tw = 0.25 * Math.sin(sec * 0.35 * 2 * Math.PI);
        out[TWINKLE_A] = fade(top, 1, 1, 1, i * (0.75 + tw) * (1 + 0.3 * f) + (1 - i) * (1 - day));
        out[TWINKLE_B] = fade(top, 1, 1, 1, i * (0.75 - tw) * (1 + 0.3 * f) + (1 - i) * (1 - day));
        out[SUN_SKY] = rgb(sun);
        double up = smooth(-0.08, 0.02, sunY);
        if (mode == ECLIPSE) {
            out[HALO] = plus(sun, 1, 0.97, 0.85, 0.64 * (1 - 0.7 * i));
            out[DISC] = rgb(new double[]{1, 1, 0.92});
            out[COVER] = rgb(new double[]{0.01, 0, 0.02});
            out[CORONA] = plus(sun, 0.85, 0.70, 1, 0.55 * i);
        } else {
            double coin = mode == DOLDRUMS ? 0.45 * i * day : 0;
            out[HALO] = plus(sun, 1, 0.97, 0.85, 0.55 * up * open);
            out[DISC] = plus(sun, 1, 0.98, 0.90, up * open + coin);
        }
        out[BAND] = grey(i);
        out[MOON] = grey(i);
        out[COMET] = grey(comet());
        double bell = f * (1 - f) * 4, build = smooth(0, 0.7, f), gone = 1 - smooth(0.85, 1, f);
        out[SHIMMER] = grey(i * (0.30 + 1.10 * bell) / 1.4);
        out[CROWN] = rgb(scale(mix(new double[]{0.22, 1, 0.62}, new double[]{1, 0.95, 0.80}, build * 0.5), build * gone));
        if (mode == SQUALL || mode == KRAKEN) {
            for (int n = 0; n < faces.length; n++) {
                // black at full strength; while they form they start from the colour of the sky behind
                out[CLOUDS + n] = rgb(scale(skyAt(faces[n][0], 0.65, LIGHT), 1 - smooth(0.05, 0.6, i)));
            }
        }
        if (mode == AURORA) {
            for (int n = 0; n < 12; n++) {
                // the curtains turn slowly around the sky, so a sector's place depends on the time
                double az = n * Math.PI / 6 - 2 * Math.PI * sec / 200, u = az / (2 * Math.PI) + 0.5;
                double breath = 0.72 + 0.28 * Math.sin((u * 2 - sec / 8 - 0.5) * 2 * Math.PI);
                double north = 1 - (1 - smooth(-0.3, 0.7, -Math.cos(az) * 0.95)) * (1 - smooth(0.4, 1, i));
                for (int c = 0; c < 2; c++) {
                    out[CURTAINS + c * 12 + n] = grey(i * north * breath * smooth(c * 0.35, c * 0.35 + 0.30, i) * gone);
                }
            }
        }
    }

    /** the light end of the cloud noise: the dome carries it, the cloud pictures darken it */
    static final double LIGHT = 0.15;

    private static void brighten(int[] out, int from, int to, double k) {
        for (int n = from; n < to; n++) {
            out[n] = rgb(scale(c(out[n] >> 16 & 255, out[n] >> 8 & 255, out[n] & 255), k / 255));
        }
    }

    /** opacity of the thinnest see-through pixel the game draws */
    private static final double VEIL = 26 / 255.0;

    private double[] skyAt(double az, double el, double cloud) {
        return sky(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el), cloud);
    }

    /** how much of the plain sky still shows */
    double open() {
        return switch (mode) {
            case SQUALL, KRAKEN -> 1 - cover(LIGHT);
            case DOLDRUMS -> 1 - 0.95 * i;
            case TIDE -> 1 - i;
            default -> 1;
        };
    }

    double starlight() {
        return switch (mode) {
            case AURORA, STARFALL -> 1;
            case ECLIPSE -> 0.9 * smooth(0.6, 1, i);
            default -> (1 - day) * open();
        };
    }

    private double cover(double cloud) {
        return smooth(0, 1, i * 1.5 - (1 - cloud) * 0.7 * (1 - i));
    }

    /** the shader's colour in a direction, without stars, sun, rays and lines; cloud = the cloud noise there */
    double[] sky(double x, double y, double z, double cloud) {
        double up = Math.max(y, 0), grad = smooth(-0.05, 0.7, y), u = Math.atan2(x, z) / (2 * Math.PI) + 0.5;
        double[] night = mix(c(0.020, 0.030, 0.070), c(0.004, 0.006, 0.020), smooth(0, 0.9, up));
        if (mode == ECLIPSE) {
            return mix(mix(c(0.70, 0.82, 1), c(0.42, 0.16, 0.42), i), mix(c(0.33, 0.55, 0.95), c(0.07, 0.02, 0.16), i), grad);
        }
        if (mode == AURORA) {
            double flash = smooth(0.72, 0.82, f) * (1 - smooth(0.82, 1, f)) * (0.35 + 0.65 * up);
            return add(night, 1, 0.93, 0.75, flash);
        }
        if (mode == STARFALL) {
            return add(night, 0.03, 0.05, 0.08, comet());
        }
        double[] base = mix(mix(c(0.020, 0.030, 0.070), c(0.004, 0.006, 0.020), grad), mix(c(0.70, 0.82, 1), c(0.33, 0.55, 0.95), grad), day);
        double sd = Math.sqrt((x - sunX) * (x - sunX) + (y - sunY) * (y - sunY) + z * z);
        base = add(base, 1, 0.50, 0.20, low * Math.exp(-sd * 2.2) * Math.exp(-up * 3) * 0.8);
        double light = 0.30 + 0.70 * day;
        switch (mode) {
            case SQUALL -> {
                double[] s = scale(mix(c(0.16, 0.18, 0.21), c(0.035, 0.040, 0.055), cloud), light);
                s = mix(s, c(0.20 * light, 0.23 * light, 0.26 * light), Math.exp(-up * 5) * 0.6);
                double az = hash(Math.floor(sec * 0.5) % 4096), da = Math.abs(frac(u - az + 0.5) - 0.5);
                return mix(base, add(s, 0.70, 0.80, 1, f * (0.18 + Math.exp(-da * 9) * Math.exp(-up * 1.5) * 1.1) * 0.9), cover(cloud));
            }
            case KRAKEN -> {
                double[] s = scale(mix(c(0.060, 0.120, 0.100), c(0.008, 0.028, 0.026), cloud), light);
                double pulse = 0.60 + 0.40 * Math.sin((frac(sec / 5) - 0.5) * 2 * Math.PI);
                s = add(s, 0.16, 0.50, 0.30, Math.exp(-up * 6) * pulse * 0.55);
                return mix(base, add(s, 0.25, 0.95, 0.55, f * Math.exp(-up * 3.5) * 0.95), cover(cloud));
            }
            case DOLDRUMS -> {
                double drift = 0.97 + 0.03 * Math.sin((u * 3 + sec * 0.004 - 0.5) * 2 * Math.PI);
                double[] mist = scale(mix(c(0.80, 0.83, 0.85), c(0.62, 0.66, 0.71), smooth(0, 0.8, up)), drift);
                return add(mix(base, mix(c(0.075, 0.085, 0.105), mist, day), i * 0.95), 1, 0.98, 0.92, Math.exp(-sd * 5) * 0.12 * i * day);
            }
            default -> {
                double bell = f * (1 - f) * 4;
                double[] n = mix(c(0.016, 0.028, 0.060), c(0.003, 0.005, 0.018), smooth(0, 0.9, up));
                // the steady part of the sea's glow; the shimmer picture adds the rest
                return mix(base, add(n, 0.05, 0.60, 0.55, Math.exp(-up * (9 - 6 * bell)) * 0.40 * (0.30 + 1.10 * bell)), i);
            }
        }
    }

    /** how far the comet's light is up (0 outside its pass) */
    double comet() {
        return mode == STARFALL && f > 0 ? smooth(0, 0.1, f) * (1 - smooth(0.9, 1, f)) : 0;
    }

    // ---- shader arithmetic ----

    static double hash(double seed) {
        double h = frac(seed * 0.1031);
        h *= h + 33.33;
        h *= h + h;
        return frac(h);
    }

    static double frac(double v) {
        return v - Math.floor(v);
    }

    static double clamp(double v) {
        return Math.max(0, Math.min(1, v));
    }

    static double smooth(double a, double b, double v) {
        double t = clamp((v - a) / (b - a));
        return t * t * (3 - 2 * t);
    }

    private static double[] c(double r, double g, double b) {
        return new double[]{r, g, b};
    }

    private static double[] mix(double[] a, double[] b, double t) {
        return c(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t);
    }

    private static double[] scale(double[] a, double k) {
        return c(a[0] * k, a[1] * k, a[2] * k);
    }

    private static double[] add(double[] a, double r, double g, double b, double k) {
        return c(a[0] + r * k, a[1] + g * k, a[2] + b * k);
    }

    private static int grey(double v) {
        return rgb(c(v, v, v));
    }

    /** a picture that is fully there at 1 and has the colour of the sky behind it at 0 */
    private static int fade(double[] behind, double r, double g, double b, double k) {
        return rgb(mix(new double[]{clamp(behind[0]), clamp(behind[1]), clamp(behind[2])}, c(r, g, b), clamp(k)));
    }

    static int plus(double[] behind, double r, double g, double b, double k) {
        return rgb(add(behind, r, g, b, k));
    }

    static int over(double[] behind, double r, double g, double b, double alpha) {
        return rgb(mix(behind, c(r, g, b), clamp(alpha)));
    }

    private static int rgb(double[] v) {
        return (int) Math.round(clamp(v[0]) * 255) << 16 | (int) Math.round(clamp(v[1]) * 255) << 8 | (int) Math.round(clamp(v[2]) * 255);
    }
}
