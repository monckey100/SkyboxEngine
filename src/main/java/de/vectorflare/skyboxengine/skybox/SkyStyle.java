package de.vectorflare.skyboxengine.skybox;

/** How a player gets their sky: sky shaders (needs the client mod / a supported version) or pre-rendered baked boxes. */
public enum SkyStyle {
    SHADER,
    BAKED,
    /**
     * The client runs a shader pack: skies marked hideWithShaderPack are not drawn (the pack's own sky shows), every
     * other sky as for BAKED.
     */
    NONE
}
