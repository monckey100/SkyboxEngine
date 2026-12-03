package de.vectorflare.skyboxengine.skybox.baked;

import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.configuration.file.YamlConfiguration;

import java.io.File;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * A baked sky as written by the sky-bake tool (plugins/SkyboxEngine/baked/NAME.yml). The face tables live in the
 * file instead of in code so a new sky never needs a plugin build. Lengths are in units of D (see BakedSky).
 */
public final class SkyFile {

    /** PULSE: the layer's tint (grey) = offset + amount * cos(2pi (f + phase)), e.g. stars twinkling in phase groups. */
    public enum Kind { TURN, SPIN, FRAMES, PULSE }

    public record Clock(double period, double amount, double offset, int steps) {
    }

    public record Motion(Kind kind, Clock clock, float[] axis, int count, double phase) {
    }

    public record Item(String model, String frames, float[] left, float[] scale, float[] right, float[] translation,
                       boolean tint, int[] tints) {
    }

    /**
     * Colours that follow the world clock: row i of colors holds colour i at every key tick, linear in between,
     * wrapping at 24000. Items list the colours their model's tint indices use.
     */
    public record Palette(int[] keys, int[][] colors, List<Pulse> pulses) {

        int at(int i, double t) {
            int n = keys.length;
            int hi = 0;
            while (hi < n && keys[hi] <= t) {
                hi++;
            }
            int lo = (hi + n - 1) % n;
            hi %= n;
            double span = Math.floorMod(keys[hi] - keys[lo], 24000);
            double f = span == 0 ? 0 : (t - keys[lo] + (t < keys[lo] ? 24000 : 0)) / span;
            int a = colors[i][lo], b = colors[i][hi];
            return mix(a >> 16, b >> 16, f) << 16 | mix(a >> 8, b >> 8, f) << 8 | mix(a, b, f);
        }

        private static int mix(int a, int b, double f) {
            return (int) Math.round((a & 255) * (1 - f) + (b & 255) * f);
        }
    }

    /** colour i is scaled by 1 + amount * (cos(2pi (t / period + phase)) - 1) / 2 */
    public record Pulse(int color, double amount, double period, double phase) {
    }

    public record Layer(String id, double distance, List<Item> items, int lines, Motion motion,
                        int[] window) {
    }

    /**
     * A colour worked out from others: the sum of colors[from[k]] * weight[k]. The points of a sky's solid colour grid
     * are such mixes, so a sky needs only a few dozen real colours. Their indices follow the sky's own colours.
     */
    public record Blend(int[] from, float[] weight) {
    }

    public final String name;
    public final double size;
    public final String scriptId;
    public final Map<String, Object> scriptParams;
    public final List<Layer> layers;
    /** null when the sky has no clock-driven colours */
    public final Palette palette;
    public final List<Blend> blends;

    private SkyFile(String name, double size, String scriptId, Map<String, Object> scriptParams, List<Layer> layers,
                    Palette palette, List<Blend> blends) {
        this.name = name;
        this.size = size;
        this.scriptId = scriptId;
        this.scriptParams = scriptParams;
        this.layers = layers;
        this.palette = palette;
        this.blends = blends;
    }

    /** @throws IllegalArgumentException on a missing or malformed key (the caller logs it and draws nothing) */
    public static SkyFile load(String name, File file) {
        YamlConfiguration yaml = YamlConfiguration.loadConfiguration(file);
        double size = yaml.getDouble("size", 0);
        if (size <= 0) {
            throw new IllegalArgumentException("size missing");
        }
        String scriptId = null;
        Map<String, Object> params = new LinkedHashMap<>();
        ConfigurationSection script = yaml.getConfigurationSection("script");
        if (script != null) {
            scriptId = script.getString("id");
            for (String key : script.getKeys(false)) {
                if (!key.equals("id")) {
                    params.put(key, script.get(key));
                }
            }
        }
        List<Layer> layers = new ArrayList<>();
        for (Map<?, ?> raw : yaml.getMapList("layers")) {
            layers.add(parseLayer(raw));
        }
        if (layers.isEmpty()) {
            throw new IllegalArgumentException("no layers");
        }
        return new SkyFile(name, size, scriptId, Collections.unmodifiableMap(params), List.copyOf(layers),
                parsePalette(yaml.getConfigurationSection("palette")), parseBlends(yaml.getStringList("blends")));
    }

    /** one colour per line: "index:weight index:weight ..." */
    private static List<Blend> parseBlends(List<String> lines) {
        List<Blend> out = new ArrayList<>();
        for (String line : lines) {
            String[] parts = line.split(" ");
            Blend b = new Blend(new int[parts.length], new float[parts.length]);
            for (int i = 0; i < parts.length; i++) {
                int colon = parts[i].indexOf(':');
                b.from()[i] = Integer.parseInt(parts[i], 0, colon, 10);
                b.weight()[i] = Float.parseFloat(parts[i].substring(colon + 1));
            }
            out.add(b);
        }
        return List.copyOf(out);
    }

    private static Palette parsePalette(ConfigurationSection s) {
        if (s == null) {
            return null;
        }
        int[] keys = ints(s.getList("keys"));
        List<String> rows = s.getStringList("colors");
        int[][] colors = new int[rows.size()][keys.length];
        for (int i = 0; i < colors.length; i++) {
            if (rows.get(i).length() != keys.length * 6) {
                throw new IllegalArgumentException("palette colour " + i + ": expected " + keys.length + " values");
            }
            for (int k = 0; k < keys.length; k++) {
                colors[i][k] = Integer.parseInt(rows.get(i), k * 6, k * 6 + 6, 16);
            }
        }
        List<Pulse> pulses = new ArrayList<>();
        for (Map<?, ?> p : s.getMapList("pulses")) {
            pulses.add(new Pulse((int) num(p.get("color")), num(p.get("amount")), num(p.get("period")), num(p.get("phase"))));
        }
        return new Palette(keys, colors, List.copyOf(pulses));
    }

    private static Layer parseLayer(Map<?, ?> m) {
        String id = String.valueOf(m.get("id"));
        double distance = m.containsKey("distance") ? num(m.get("distance")) : 1.0;
        List<Item> items = new ArrayList<>();
        Object rawItems = m.get("items");
        if (rawItems instanceof List<?> list) {
            for (Object o : list) {
                Map<?, ?> im = (Map<?, ?>) o;
                items.add(new Item(
                        im.containsKey("model") ? String.valueOf(im.get("model")) : null,
                        im.containsKey("frames") ? String.valueOf(im.get("frames")) : null,
                        floats(im.get("left"), 4), floats(im.get("scale"), 3), floats(im.get("right"), 4),
                        floats(im.get("translation"), 3),
                        Boolean.parseBoolean(String.valueOf(im.get("tint"))),
                        im.get("tints") instanceof List<?> tl ? ints(tl) : null));
            }
        }
        int lines = m.containsKey("lines") ? (int) num(m.get("lines")) : 0;
        Motion motion = null;
        if (m.get("motion") instanceof Map<?, ?> mm) {
            Kind kind = Kind.valueOf(String.valueOf(mm.get("kind")).toUpperCase());
            Map<?, ?> c = (Map<?, ?>) mm.get("clock");
            Clock clock = new Clock(num(c.get("period")), c.containsKey("amount") ? num(c.get("amount")) : 0,
                    c.containsKey("offset") ? num(c.get("offset")) : 0, c.containsKey("steps") ? (int) num(c.get("steps")) : 0);
            if (clock.period() <= 0) {
                throw new IllegalArgumentException("layer " + id + ": clock.period must be > 0");
            }
            float[] axis = kind == Kind.FRAMES || kind == Kind.PULSE ? null : floats(mm.get("axis"), 3);
            double phase = mm.containsKey("phase") ? num(mm.get("phase")) : 0;
            int count = mm.containsKey("count") ? (int) num(mm.get("count")) : 0;
            if (kind == Kind.FRAMES) {
                if (count <= 0) {
                    throw new IllegalArgumentException("layer " + id + ": frames needs count");
                }
                for (Item it : items) {
                    if (it.frames() == null) {
                        throw new IllegalArgumentException("layer " + id + ": frames item without frames key");
                    }
                }
            }
            motion = new Motion(kind, clock, axis, count, phase);
        }
        return new Layer(id, distance, List.copyOf(items), lines, motion,
                m.get("window") instanceof List<?> w ? ints(w) : null);
    }

    private static double num(Object o) {
        return ((Number) o).doubleValue();
    }

    private static int[] ints(List<?> l) {
        return l.stream().mapToInt(o -> (int) num(o)).toArray();
    }

    private static float[] floats(Object o, int n) {
        List<?> l = (List<?>) o;
        if (l == null || l.size() != n) {
            throw new IllegalArgumentException("expected a list of " + n + " numbers");
        }
        float[] out = new float[n];
        for (int i = 0; i < n; i++) {
            out[i] = (float) num(l.get(i));
        }
        return out;
    }
}
