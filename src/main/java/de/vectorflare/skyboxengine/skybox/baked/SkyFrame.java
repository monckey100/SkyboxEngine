package de.vectorflare.skyboxengine.skybox.baked;

import org.joml.Vector3d;

import java.util.Map;

/**
 * What a script sees each update: the shader clock (the world clock the shader read as GameTime) and the calls that
 * move lines, tint layers and hide layers. Calls land directly on the player's display entities.
 */
public final class SkyFrame {

    /** world gameTime mod 24000 */
    public long T;
    public double gameTime01;
    public double seconds;
    /** the player's time of day */
    public long dayTime;
    /** the "show" tint value 0..255 */
    public int show;
    /** the clock or the sky's size jumped: nothing may glide from where it was */
    public boolean jumped;
    public Map<String, Object> params = Map.of();

    private final BakedSky sky;

    SkyFrame(BakedSky sky) {
        this.sky = sky;
    }

    /** Line from direction a to direction b (need not be unit), width in radians, colour ARGB. */
    public void line(String layerId, int index, Vector3d a, Vector3d b, double widthRad, int argb) {
        sky.setLine(layerId, index, a, b, widthRad, argb);
    }

    public void hideLine(String layerId, int index) {
        sky.hideLine(layerId, index);
    }

    /** RGB only: the client forces the tint alpha to opaque. */
    public void tint(String layerId, int rgb) {
        sky.setTint(layerId, rgb);
    }

    /**
     * A square picture facing the eye in a direction, size in radians of view, always at full brightness. The layer
     * holds two items with the same picture: the tilted model (sides) and the flat one (within 15 degrees of overhead).
     */
    public void panel(String layerId, double azimuth, double elevation, double size, boolean sinks) {
        sky.setPanel(layerId, azimuth, elevation, size, sinks);
    }

    /** The same at a distance of its own, showing one of its pictures, gliding there for some ticks (0 = at once). */
    public void panel(String layerId, double azimuth, double elevation, double size, double distance, int picture, int glide) {
        sky.setPanel(layerId, azimuth, elevation, size, false, distance, picture, glide);
    }

    public void visible(String layerId, boolean visible) {
        sky.setVisible(layerId, visible);
    }
}
