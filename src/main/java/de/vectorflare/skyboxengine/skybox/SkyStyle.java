package de.vectorflare.skyboxengine.skybox;

/** How a player gets their sky: sky shaders (needs the client mod / a supported version) or pre-rendered baked boxes. */
public enum SkyStyle {
    SHADER,
    BAKED,
    /**
     * No sky from us: the client runs a shader pack, which draws its own sky and cannot draw ours (the shader skies
     * show as broken textures, the baked ones' see-through layers as white specks).
     */
    NONE
}
