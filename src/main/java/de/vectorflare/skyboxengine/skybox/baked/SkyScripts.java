package de.vectorflare.skyboxengine.skybox.baked;

import de.vectorflare.skyboxengine.skybox.baked.scripts.FourthScript;
import de.vectorflare.skyboxengine.skybox.baked.scripts.OceanScript;
import de.vectorflare.skyboxengine.skybox.baked.scripts.WeatherScript;
import de.vectorflare.skyboxengine.skybox.baked.scripts.WormholeScript;

import java.util.Map;
import java.util.function.Supplier;

/** Script id (the sky file's script.id) -> factory. */
public final class SkyScripts {

    private static final Map<String, Supplier<SkyScript>> REGISTRY = Map.of(
            "fourth", FourthScript::new,
            "ocean", OceanScript::new,
            "weather", WeatherScript::new,
            "wormhole", WormholeScript::new
    );

    private SkyScripts() {
    }

    public static boolean exists(String id) {
        return REGISTRY.containsKey(id);
    }

    public static SkyScript create(String id) {
        Supplier<SkyScript> s = REGISTRY.get(id);
        return s == null ? null : s.get();
    }
}
