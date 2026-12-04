package de.vectorflare.skyboxengine.skybox;

import de.vectorflare.skyboxengine.SkyboxEngine;
import de.vectorflare.skyboxengine.config.Settings;
import de.vectorflare.skyboxengine.skybox.baked.SkyTest;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.plugin.messaging.Messenger;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

/** Skies the Departed client mod draws itself: the mod listens on one channel per sky it can draw. */
public final class ClientSky {

    private ClientSky() {
    }

    /** @return the mod's channel for this sky, or null when this player's client can not draw it */
    public static String channel(Player player, Settings.SkyboxSettings sky) {
        String name = sky.getClientSky();
        if (name.isEmpty() || SkyboxEngine.getPlayerSkyboxManager().getSkyStyle(player) == SkyStyle.SHADER) {
            return null;
        }
        String channel = "departed:sky_" + name;
        return player.getListeningPluginChannels().contains(channel) ? channel : null;
    }

    static void show(Player player, String channel, Settings.SkyboxSettings sky) {
        send(player, channel, "{\"on\":true,\"sea\":" + sky.getSeaLevel() + SkyTest.json(player.getUniqueId()) + "}");
    }

    static void hide(Player player, String channel) {
        send(player, channel, "{\"on\":false}");
    }

    private static void send(Player player, String channel, String json) {
        Messenger messenger = Bukkit.getMessenger();
        if (!messenger.isOutgoingChannelRegistered(SkyboxEngine.getInstance(), channel)) {
            messenger.registerOutgoingPluginChannel(SkyboxEngine.getInstance(), channel);
        }
        byte[] text = json.getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream out = new ByteArrayOutputStream(text.length + 1);
        out.write(text.length);         // always under 128 bytes: a one-byte length
        out.writeBytes(text);
        player.sendPluginMessage(SkyboxEngine.getInstance(), channel, out.toByteArray());
    }
}
