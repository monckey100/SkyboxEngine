package de.vectorflare.skyboxengine.fog;

import com.github.retrooper.packetevents.event.PacketListenerAbstract;
import com.github.retrooper.packetevents.event.PacketListenerPriority;
import com.github.retrooper.packetevents.event.PacketSendEvent;
import com.github.retrooper.packetevents.protocol.packettype.PacketType;
import com.github.retrooper.packetevents.protocol.world.dimension.DimensionTypeRef;
import com.github.retrooper.packetevents.wrapper.configuration.server.WrapperConfigServerRegistryData;
import com.github.retrooper.packetevents.wrapper.play.server.WrapperPlayServerJoinGame;
import com.github.retrooper.packetevents.wrapper.play.server.WrapperPlayServerRespawn;
import de.vectorflare.skyboxengine.SkyboxEngine;
import org.bukkit.Bukkit;
import org.bukkit.NamespacedKey;
import org.bukkit.World;

import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Swaps the dimension type of sky worlds for a fog-free copy. The client learns the dimension_type registry in the
 * configuration phase (network id = index in the element list); join / respawn packets then name the type by id.
 */
public class FogFreeDimensionListener extends PacketListenerAbstract {

    private static final int OVERWORLD = 0, NETHER = 1, END = 2;

    // Per user: network ids of sky_overworld / sky_nether / sky_end (-1 = not in the registry)
    private final Map<UUID, int[]> ids = new ConcurrentHashMap<>();
    private final AtomicBoolean warnedMissing = new AtomicBoolean();

    public FogFreeDimensionListener() {
        super(PacketListenerPriority.NORMAL);
    }

    @Override
    public void onPacketSend(PacketSendEvent event) {
        try {
            if (event.getPacketType() == PacketType.Configuration.Server.REGISTRY_DATA) {
                onRegistryData(event);
            } else if (event.getPacketType() == PacketType.Play.Server.JOIN_GAME) {
                WrapperPlayServerJoinGame packet = new WrapperPlayServerJoinGame(event);
                if (swap(event, packet.getWorldName(), packet.getDimensionTypeRef(), packet::setDimensionTypeRef)) {
                    event.markForReEncode(true);
                }
            } else if (event.getPacketType() == PacketType.Play.Server.RESPAWN) {
                WrapperPlayServerRespawn packet = new WrapperPlayServerRespawn(event);
                if (swap(event, packet.getWorldName().orElse(null), packet.getDimensionTypeRef(), packet::setDimensionTypeRef)) {
                    event.markForReEncode(true);
                }
            }
        } catch (Throwable t) {
            SkyboxEngine.warning("Fog-free dimension listener failed: " + t);
        }
    }

    public void forget(UUID uuid) {
        ids.remove(uuid);
    }

    private void onRegistryData(PacketSendEvent event) {
        WrapperConfigServerRegistryData packet = new WrapperConfigServerRegistryData(event);
        if (packet.getRegistryKey() == null || !"minecraft:dimension_type".equals(packet.getRegistryKey().toString())) {
            return;
        }
        UUID uuid = event.getUser().getUUID();
        if (uuid == null) {
            return;
        }
        int[] found = {-1, -1, -1};
        List<WrapperConfigServerRegistryData.RegistryElement> elements = packet.getElements();
        for (int i = 0; i < elements.size(); i++) {
            String id = elements.get(i).getId().toString();
            if (id.equals(SkyDatapack.NAMESPACE + ":sky_overworld")) found[OVERWORLD] = i;
            else if (id.equals(SkyDatapack.NAMESPACE + ":sky_nether")) found[NETHER] = i;
            else if (id.equals(SkyDatapack.NAMESPACE + ":sky_end")) found[END] = i;
        }
        ids.put(uuid, found);
    }

    private interface RefSetter {
        void set(DimensionTypeRef ref);
    }

    /** @return true if the packet was changed */
    private boolean swap(PacketSendEvent event, String worldKey, DimensionTypeRef current, RefSetter setter) {
        if (worldKey == null || !SkyboxEngine.getConfigInstance().getFogFreeSkyWorlds().contains(worldKey)) {
            return false;
        }
        UUID uuid = event.getUser().getUUID();
        int[] known = uuid == null ? null : ids.get(uuid);
        int variant = variantOf(worldKey, current);
        if (known == null || known[variant] < 0) {
            if (warnedMissing.compareAndSet(false, true)) {
                SkyboxEngine.warning("Fog-free dimension types are not loaded (skyboxengine:sky_* missing from the dimension_type registry), "
                        + "sky worlds keep vanilla fog. Restart the server once so the generated datapack loads.");
            }
            return false;
        }
        setter.set(new DimensionTypeRef.IdRef(known[variant]));
        return true;
    }

    private static int variantOf(String worldKey, DimensionTypeRef current) {
        try {
            String name = current.getName().toString();
            if (name.endsWith("the_nether") || name.endsWith("sky_nether")) return NETHER;
            if (name.endsWith("the_end") || name.endsWith("sky_end")) return END;
            return OVERWORLD;
        } catch (Throwable ignored) {
            // id-only ref that cannot be resolved here: fall back to the Bukkit world's environment
        }
        NamespacedKey key = NamespacedKey.fromString(worldKey);
        World world = key == null ? null : Bukkit.getWorld(key);
        if (world == null) {
            return OVERWORLD;
        }
        return switch (world.getEnvironment()) {
            case NETHER -> NETHER;
            case THE_END -> END;
            default -> OVERWORLD;
        };
    }
}
