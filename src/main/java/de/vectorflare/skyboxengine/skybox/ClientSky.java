package de.vectorflare.skyboxengine.skybox;

import de.vectorflare.skyboxengine.SkyboxEngine;
import de.vectorflare.skyboxengine.config.Settings;
import de.vectorflare.skyboxengine.skybox.baked.SkyTest;
import de.vectorflare.skyboxengine.tintcolor.premade.ShowProvider;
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
        // "painted" is the shader sky itself, drawn cheaper: also for players whose pack has the sky shaders
        if (name.isEmpty() || !name.equals("painted")
                && SkyboxEngine.getPlayerSkyboxManager().getSkyStyle(player) == SkyStyle.SHADER) {
            return null;
        }
        String channel = "departed:sky_" + name;
        return player.getListeningPluginChannels().contains(channel) ? channel : null;
    }

    static void show(Player player, String channel, Settings.SkyboxSettings sky) {
        send(player, channel, "{\"on\":true,\"sea\":" + sky.getSeaLevel() + ",\"sky\":" + number(sky)
                + ",\"show\":" + ShowProvider.get(player.getUniqueId()) + SkyTest.json(player.getUniqueId()) + "}");
    }

    /** N of {@code skyboxengine:model_shader_N}: the mod numbers its skies the same way */
    private static String number(Settings.SkyboxSettings sky) {
        return sky.getSkyboxId().substring(sky.getSkyboxId().lastIndexOf('_') + 1);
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
