package de.vectorflare.skyboxengine.skybox;

/** How a player gets their sky: sky shaders (needs the client mod / a supported version) or pre-rendered baked boxes. */
public enum SkyStyle {
    SHADER,
    BAKED,
    /**
     * The baked sky without its see-through layers (sun, moon, stars, haze): for clients whose shader pack draws
     * see-through pictures solid, which turned those layers into white specks.
     */
    SOLID
}
