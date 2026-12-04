package de.vectorflare.skyboxengine.fog;

import de.vectorflare.skyboxengine.SkyboxEngine;
import org.bukkit.Bukkit;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Writes the datapack with the fog-free dimension types (copies of the vanilla ones, fog pushed out of range). */
public final class SkyDatapack {

    public static final String NAMESPACE = "skyboxengine";
    public static final String[] TYPES = {"sky_overworld", "sky_nether", "sky_end"};

    private static final String PACK_DIR = "skyboxengine_sky";

    private SkyDatapack() {
    }

    public static void install() {
        if (SkyboxEngine.getConfigInstance().getFogFreeSkyWorlds().isEmpty()) {
            return;
        }
        Path root = Bukkit.getWorlds().get(0).getWorldFolder().toPath().resolve("datapacks").resolve(PACK_DIR);
        boolean wrote = false;
        try {
            // Same mcmeta form DepartedSFX uses (accepted by Paper 1.21.x): old and new format keys together
            wrote |= write(root.resolve("pack.mcmeta"),
                    "{\n"
                  + "  \"pack\": {\n"
                  + "    \"pack_format\": 61,\n"
                  + "    \"min_format\": [48, 0],\n"
                  + "    \"max_format\": [999, 0],\n"
                  + "    \"supported_formats\": [48, 999],\n"
                  + "    \"description\": \"SkyboxEngine fog-free sky dimension types\"\n"
                  + "  }\n"
                  + "}\n");
            Path dir = root.resolve("data").resolve(NAMESPACE).resolve("dimension_type");
            for (String type : TYPES) {
                try (InputStream in = SkyDatapack.class.getResourceAsStream("/sky_dimension_types/" + type + ".json")) {
                    if (in == null) {
                        SkyboxEngine.warning("Missing bundled dimension type " + type);
                        continue;
                    }
                    wrote |= write(dir.resolve(type + ".json"), new String(in.readAllBytes(), StandardCharsets.UTF_8));
                }
            }
        } catch (IOException e) {
            SkyboxEngine.warning("Could not write the sky datapack to " + root + ": " + e);
            return;
        }
        if (wrote) {
            SkyboxEngine.warning("Wrote the fog-free sky datapack to " + root
                    + ". Dimension types are frozen before plugins enable, so it loads on the NEXT server start.");
        }
    }

    private static boolean write(Path file, String content) throws IOException {
        if (Files.exists(file) && Files.readString(file, StandardCharsets.UTF_8).equals(content)) {
            return false;
        }
        Files.createDirectories(file.getParent());
        Files.writeString(file, content, StandardCharsets.UTF_8);
        return true;
    }
}
