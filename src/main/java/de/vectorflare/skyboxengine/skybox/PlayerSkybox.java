package de.vectorflare.skyboxengine.skybox;

import com.github.retrooper.packetevents.wrapper.play.server.WrapperPlayServerSetPassengers;
import de.vectorflare.skyboxengine.SkyboxEngine;
import de.vectorflare.skyboxengine.config.Settings;
import de.vectorflare.skyboxengine.tintcolor.TintProvider;
import de.vectorflare.skyboxengine.util.ConversionUtils;
import de.vectorflare.skyboxengine.util.ItemDisplays;
import lombok.Getter;
import lombok.Setter;
import me.tofaa.entitylib.wrapper.WrapperEntity;
import org.bukkit.*;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;

import java.util.ArrayList;
import java.util.List;

public class PlayerSkybox {

    private final Player player;
    @Getter
    private final Settings.SkyboxSettings settings;

    private WrapperEntity skyboxEntity;
    // Baked sky box: one display per face of BakedBox.FACES (same order)
    private final List<WrapperEntity> bakedEntities = new ArrayList<>();
    private float bakedDistance;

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
    // Baked box circumradius. Vanilla fogs everything past ~90 % of the render distance and computes fog per VERTEX,
    // so every face corner (all at horizontal distance <= D) must stay inside it.
    private float bakedDistance() {
        return getBaseSize() * 0.86f;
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


    public PlayerSkybox(Player player, Settings.SkyboxSettings settings) {
        this.player = player;
        this.settings = settings;

        String tintProviderKey = settings.getTintProvider();
        this.tintProvider =SkyboxEngine.getTintProviders().getTintProvider(tintProviderKey);
    }

    public void createSkybox() {
        if (SkyboxEngine.getData().disabledSkyboxes.contains(player.getUniqueId())) {
            return;
        }
        Location spawn = player.getLocation();
        spawn.setPitch(0);
        spawn.setYaw(0);
        if (settings.isBakedBox()) {
            createBakedBox();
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

    private void createBakedBox() {
        bakedDistance = bakedDistance();
        String prefix = settings.getSkyboxId();
        for (BakedBox.Face face : BakedBox.FACES) {
            WrapperEntity entity = ItemDisplays.spawnVFX(new ItemStack(Material.LEATHER_HORSE_ARMOR), player.getLocation(), player);
            ItemDisplays.setDisplayModel(entity, NamespacedKey.fromString(prefix + "/" + face.name()));
            BakedBox.apply(entity, face, bakedDistance);
            ItemDisplays.setDisplayRenderDistance(entity, 1000);
            ItemDisplays.setDisplayTeleportInterpolation(entity, 1);
            ItemDisplays.setDisplayTransformationInterpolation(entity, 0);
            ItemDisplays.teleportDisplay(entity, eye());
            bakedEntities.add(entity);
        }
    }

    private void tickBakedBox() {
        float d = bakedDistance();
        boolean resize = d != bakedDistance;
        bakedDistance = d;
        Location eye = eye();
        for (int i = 0; i < bakedEntities.size(); i++) {
            WrapperEntity entity = bakedEntities.get(i);
            if (resize) {
                BakedBox.apply(entity, BakedBox.FACES.get(i), d);
            }
            ItemDisplays.teleportDisplay(entity, eye);
        }
    }

    public void tickSkybox() {
        if (settings.isBakedBox()) {
            tickBakedBox();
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
        if (settings.isBakedBox()) {
            List<WrapperEntity> entities = new ArrayList<>(bakedEntities);
            bakedEntities.clear();
            if (delay > 0) {
                Bukkit.getScheduler().runTaskLater(SkyboxEngine.getInstance(), () -> entities.forEach(WrapperEntity::remove), delay);
            } else {
                entities.forEach(WrapperEntity::remove);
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
