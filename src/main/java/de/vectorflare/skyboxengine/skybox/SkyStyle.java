package de.vectorflare.skyboxengine.skybox;

/** How a player gets their sky: sky shaders (needs the client mod / a supported version) or pre-rendered baked boxes. */
public enum SkyStyle {
    SHADER,
    BAKED,
    /**
     * The client runs a shader pack (the Departed Photon edit draws our shader skies itself, from the sky's own
     * display): skies marked hideWithShaderPack are not drawn (the pack's own sky shows), every other sky is the
     * shader sky, never the baked one (a shader pack draws its see-through layers as white specks).
     */
    NONE
}
