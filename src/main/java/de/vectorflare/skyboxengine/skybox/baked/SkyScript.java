package de.vectorflare.skyboxengine.skybox.baked;

/** Code-driven part of a baked sky (thin lines that cannot be pre-rendered); one instance per player and sky. */
public interface SkyScript {
    /** Called on the update cadence (updateTicks), main/async tick thread of the sky. */
    void tick(SkyFrame f);

    /** Fills the sky's colours (as many as the file's script.colors says) before each update. */
    default void colors(SkyFrame f, int[] out) {
    }
}
