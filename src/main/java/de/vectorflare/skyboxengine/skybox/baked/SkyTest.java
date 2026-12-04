package de.vectorflare.skyboxengine.skybox.baked;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/** /skyboxengine test: a player's own sky clock, so any time of a baked sky's day can be looked at. Memory only. */
public final class SkyTest {

    private record Clock(long start, long since, double speed) {
    }

    private static final Map<UUID, Clock> CLOCKS = new ConcurrentHashMap<>();

    /** speed: sky ticks per real tick, 0 holds the time */
    public static void set(UUID player, long start, double speed) {
        CLOCKS.put(player, new Clock(start, System.nanoTime(), speed));
    }

    public static void clear(UUID player) {
        CLOCKS.remove(player);
    }

    /** @return the clock as the client mod reads it (more fields of a json object), or "" */
    public static String json(UUID player) {
        Clock c = CLOCKS.get(player);
        return c == null ? "" : ",\"clock\":" + clock(player) + ",\"speed\":" + c.speed;
    }

    /** @return the sky time 0..23999, or null when the player has no test clock */
    static Long clock(UUID player) {
        Clock c = CLOCKS.get(player);
        return c == null ? null : Math.floorMod(c.start + (long) ((System.nanoTime() - c.since) / 50e6 * c.speed), 24000L);
    }
}
