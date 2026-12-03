package de.vectorflare.skyboxengine.skybox.baked;

import de.vectorflare.skyboxengine.SkyboxEngine;

import java.io.File;
import java.util.HashMap;
import java.util.Map;

/** Registry of the sky files; replaced as a whole on enable/reload so ticking threads never see a half-loaded set. */
public final class SkyFiles {

    private static volatile Map<String, SkyFile> files = Map.of();

    private SkyFiles() {
    }

    public static void load() {
        Map<String, SkyFile> loaded = new HashMap<>();
        File[] list = new File(SkyboxEngine.getInstance().getDataFolder(), "baked").listFiles((d, n) -> n.endsWith(".yml"));
        if (list != null) {
            for (File f : list) {
                String name = f.getName().substring(0, f.getName().length() - 4);
                try {
                    SkyFile sky = SkyFile.load(name, f);
                    if (sky.scriptId != null && !SkyScripts.exists(sky.scriptId)) {
                        throw new IllegalArgumentException("unknown script '" + sky.scriptId + "'");
                    }
                    loaded.put(name, sky);
                } catch (Exception e) {
                    SkyboxEngine.warning("Baked sky file " + f.getName() + " is broken, drawing nothing for it: " + e);
                }
            }
        }
        files = loaded;
        SkyboxEngine.info("Loaded " + loaded.size() + " baked sky files");
    }

    public static SkyFile get(String name) {
        return files.get(name);
    }
}
