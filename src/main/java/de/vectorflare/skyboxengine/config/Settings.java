package de.vectorflare.skyboxengine.config;

import de.exlll.configlib.Comment;
import de.exlll.configlib.Configuration;
import de.exlll.configlib.Ignore;
import lombok.Getter;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@SuppressWarnings("FieldMayBeFinal")
@Configuration
@Getter
public final class Settings {

    private String prefix = "<base>[<gradient:aqua:light_purple>SkyboxEngine</gradient><base>]";
    private String baseColor = "#aaa8aa";
    private String accentColor = "aqua";

    @Comment({"1 -> Player skybox changes", "2 -> Skybox Time Color Data"})
    private int debugLogLevel = 0;
    private Map<String,SkyboxSettings> skyboxRegistry = new HashMap<>();

    @Comment("Lowest Priority Skyboxes always applied if no other is active, leave empty to disable")
    private String defaultSkybox = "";


    @Comment("Maps Dimension Keys (e.g minecraft:overworld) to registered skyboxes")
    private Map<String,String> dimensionSkyboxes = new HashMap<>();

    @Comment("Maps Biome Keys (e.g minecraft:forest) to registered skyboxes")
    private Map<String,String> biomeSkyboxes = new HashMap<>();
    private int biomeCheckInterval = 20;

    @Comment({"Skyboxes are only applied once the client confirms it loaded into the destination world.",
            "This is the fallback delay (in ticks) after a join/world change/long-distance teleport",
            "before the skybox is applied anyway, in case no chunk-load confirmation arrives."})
    private int worldLoadTimeoutTicks = 40;


    @Comment("Configurable to solve Conflicts with skyboxes activated through the API")
    private int dimensionSkyboxPriority = 150;
    private int biomeSkyboxPriority = 100;
    private int commandSkyboxPriority = 50;

    @Comment("Baked skies: how often (ticks) moving layers and scripted lines are updated")
    private int updateTicks = 2;

    @Comment({"true: a player whose sky style (/skyboxengine skystyle) is not known yet gets no sky until it arrives",
            "(DepartedPacks sends it shortly after join). false: unknown = shader style."})
    private boolean waitForSkyStyle = false;

    @Comment({"Dimension keys (e.g. minecraft:heaven) whose players get a fog-free copy of the dimension type,",
            "so a baked sky far away is not hazed. Needs the generated datapack (loads on the next server start)."})
    private List<String> fogFreeSkyWorlds = new ArrayList<>();





    @SuppressWarnings("unused")
    @Configuration
    @Getter
    public static class SkyboxSettings {
        private String skyboxId = "";
        @Ignore
        private String registryName = "";
        private String tintProvider = "";

        private boolean useMountMovementSync = false;

        // A pre-rendered sky: one flat picture panel that always faces the camera (billboard), drawn by the vanilla
        // item renderer with no sky shader. skyboxId = its item model. The model is a 3 x 1.6875 block panel.
        private boolean screenPanel = false;

        // A pre-rendered sky built from a sky file plugins/SkyboxEngine/baked/<bakedSky>.yml (layers of flat item
        // displays + driven text lines, written by the sky-bake tool). Empty = not a baked-sky entry; skyboxId is
        // ignored when set.
        private String bakedSky = "";

        // Registry name of the baked version of this sky, used for players whose sky style is BAKED.
        // Empty = this sky has no baked version (they get the sky itself). "none" = they get no sky here: the game's own.
        public static final String NO_BAKED_SKY = "none";
        private String baked = "";

        // Name of this sky in the Departed client mod, which then draws it as the real sky (nothing is spawned). Used
        // for every player without SHADER style whose mod listens on departed:sky_<clientSky>. "painted" = the shader sky by its model_shader number. Empty = the mod does not know this sky.
        private String clientSky = "";

        // clientSky only: y of the top water block of the sea the mod lays its waves on.
        private int seaLevel = 0;

        // true: a player whose sky style is NONE (the client runs a shader pack) gets no sky here and sees the shader
        // pack's own. false: such a player gets the shader sky (the shader pack draws it).
        private boolean hideWithShaderPack = false;


        public SkyboxSettings() {

        }
        public SkyboxSettings(String skyboxId,String tintProvider,boolean useMountMovementSync) {
            this.skyboxId = skyboxId;
            this.tintProvider = tintProvider;
            this.useMountMovementSync = useMountMovementSync;
        }

    }

}