package de.vectorflare.skyboxengine.skybox;

import com.github.retrooper.packetevents.wrapper.play.server.WrapperPlayServerSetPassengers;
import de.vectorflare.skyboxengine.SkyboxEngine;
import de.vectorflare.skyboxengine.config.Settings;
import de.vectorflare.skyboxengine.skybox.baked.BakedSky;
import de.vectorflare.skyboxengine.skybox.baked.SkyFile;
import de.vectorflare.skyboxengine.skybox.baked.SkyFiles;
import de.vectorflare.skyboxengine.tintcolor.TintProvider;
import de.vectorflare.skyboxengine.tintcolor.premade.ShowProvider;
import de.vectorflare.skyboxengine.util.ConversionUtils;
import de.vectorflare.skyboxengine.util.ItemDisplays;
import lombok.Getter;
import lombok.Setter;
import me.tofaa.entitylib.wrapper.WrapperEntity;
import org.bukkit.*;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;


public class PlayerSkybox {

    private final Player player;
    @Getter
    private final Settings.SkyboxSettings settings;

    private WrapperEntity skyboxEntity;
    // Baked sky (bakedSky: key): drawn by the layer engine from a sky file
    private BakedSky bakedSky;
    // Drawn by the player's client mod: its channel for this sky, else null
    @Getter
    private final String clientChannel;
    // the show value the client mod was last told
    private int sentShow;

    @Setter
    private TintProvider tintProvider;


    private int getBaseSize() {
        return Math.min(player.getClientViewDistance(),player.getViewDistance()) * 16;
    }
    // Screen panel: how far in front of the camera it stands. Vanilla fades entities into fog over the last tenth of
    // the render distance (measured sideways as well), so the panel's corners must stay inside that.
    private float panelDistance() {
        return Math.max(24f, Math.min(90f, getBaseSize() * 0.30f));
    }
    private Location eye() {
        Location eye = player.getEyeLocation();
        eye.setPitch(0);
        eye.setYaw(0);
        return eye;
    }
    private int getSize() {
        return getBaseSize() * -4;
    }
    public static int getInterpolationDuration() {
        return 0;
    }

    private NamespacedKey getSkyboxModel() {
        return NamespacedKey.fromString(settings.getSkyboxId());
    }

    public Color getColor() {
        return Color.fromRGB(255,255,255);
    }


    public PlayerSkybox(Player player, Settings.SkyboxSettings settings, String clientChannel) {
        this.clientChannel = clientChannel;
        this.player = player;
        this.settings = settings;

        String tintProviderKey = settings.getTintProvider();
        this.tintProvider =SkyboxEngine.getTintProviders().getTintProvider(tintProviderKey);
    }

    public void createSkybox() {
        if (SkyboxEngine.getData().disabledSkyboxes.contains(player.getUniqueId())) {
            return;
        }
        if (clientChannel != null) {
            showOnClient();
            return;
        }
        Location spawn = player.getLocation();
        spawn.setPitch(0);
        spawn.setYaw(0);
        if (isBaked()) {
            createBakedSky();
            return;
        }
        skyboxEntity = ItemDisplays.spawnVFX(new ItemStack(Material.LEATHER_HORSE_ARMOR),spawn,player);
        ItemDisplays.setDisplayModel(skyboxEntity,getSkyboxModel());
        if (settings.isScreenPanel()) {
            ItemDisplays.setScreenPanel(skyboxEntity, panelDistance());
            ItemDisplays.teleportDisplay(skyboxEntity, eye());
            ItemDisplays.setDisplayRenderDistance(skyboxEntity,1000);
            ItemDisplays.setDisplayTeleportInterpolation(skyboxEntity,1);
            return;
        }
        ItemDisplays.setDisplaySize(skyboxEntity,getSize());
        ItemDisplays.setDisplayRenderDistance(skyboxEntity,1000);
        ItemDisplays.setDisplayTeleportInterpolation(skyboxEntity,getInterpolationDuration());
        ItemDisplays.setDisplayColor(skyboxEntity, tintProvider != null ? tintProvider.getTintColor(player,settings) : getColor());
        if (settings.isUseMountMovementSync()) {
            WrapperPlayServerSetPassengers wrapperPlayServerSetPassengers = new WrapperPlayServerSetPassengers(player.getEntityId(),new int[]{skyboxEntity.getEntityId()});
            skyboxEntity.sendPacketsToViewers(wrapperPlayServerSetPassengers);
        }
    }

    private boolean isBaked() {
        return !settings.getBakedSky().isEmpty();
    }

    private void createBakedSky() {
        SkyFile file = SkyFiles.get(settings.getBakedSky());
        if (file == null) {
            SkyboxEngine.warning("Baked sky file '" + settings.getBakedSky() + ".yml' is missing or broken, drawing nothing");
            return;
        }
        bakedSky = new BakedSky(player, file);
        bakedSky.create();
    }

    /** the player's test clock was set or cleared; only the client mod has to be told */
    public void testClockChanged() {
        if (clientChannel != null) {
            showOnClient();
        }
    }

    private void showOnClient() {
        sentShow = ShowProvider.get(player.getUniqueId());
        ClientSky.show(player, clientChannel, settings);
    }

    public void tickSkybox() {
        if (clientChannel != null) {
            if (settings.getTintProvider().equals("show") && sentShow != ShowProvider.get(player.getUniqueId())) {
                showOnClient();
            }
            return;
        }
        if (isBaked()) {
            if (bakedSky != null) {
                bakedSky.tick();
            }
            return;
        }
        if (settings.isScreenPanel()) {
            ItemDisplays.teleportDisplay(skyboxEntity, eye());
            return;
        }
        Location spawn = player.getLocation();
        spawn.setPitch(0);
        spawn.setYaw(0);
        ItemDisplays.setDisplaySize(skyboxEntity,getSize());
        ItemDisplays.setDisplayTransformationInterpolation(skyboxEntity,getInterpolationDuration());
        if (player.getLocation().distanceSquared(ConversionUtils.toBukkitLocation(skyboxEntity.getLocation(), player.getWorld())) > Math.pow(getBaseSize() * 0.5,2)) {
            removeSkybox();
            createSkybox();
            return;
        }

        // One colour per tick: the tint provider's (e.g. "daytime" = day time for the shader's
        // DayTimePrecise) or plain white. Setting white first and then the tint sent two item
        // updates per tick and let the white one reach the client.
        ItemDisplays.setDisplayColor(skyboxEntity, tintProvider != null ? tintProvider.getTintColor(player,settings) : getColor());
        ItemDisplays.teleportDisplay(skyboxEntity,spawn);
    }

    public void removeSkybox() {
        removeSkybox(0);
    }
    public void removeSkybox(int delay) {
        if (clientChannel != null) {
            ClientSky.hide(player, clientChannel);
            return;
        }
        if (isBaked()) {
            BakedSky sky = bakedSky;
            bakedSky = null;
            if (sky == null) {
                return;
            }
            if (delay > 0) {
                Bukkit.getScheduler().runTaskLater(SkyboxEngine.getInstance(), sky::remove, delay);
            } else {
                sky.remove();
            }
            return;
        }
        if (delay > 0)  {
            Bukkit.getScheduler().runTaskLater(SkyboxEngine.getInstance(),() -> skyboxEntity.remove(),delay);
        }
        else {
            skyboxEntity.remove();
        }
    }

}
