package de.vectorflare.skyboxengine.listener;

import de.vectorflare.skyboxengine.SkyboxEngine;
import de.vectorflare.skyboxengine.manager.PlayerSkyboxData;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerRegisterChannelEvent;
import org.bukkit.event.player.PlayerUnregisterChannelEvent;

public class MainListener implements Listener {
    @EventHandler
    public void onJoin(PlayerJoinEvent event) {
        SkyboxEngine.getPlayerSkyboxManager().addPlayer(event.getPlayer());
    }

    /** The client mod starts and stops listening as it can draw a sky (an Iris shader pack draws its own). */
    @EventHandler
    public void onChannel(PlayerRegisterChannelEvent event) {
        channelChanged(event.getPlayer(), event.getChannel());
    }

    @EventHandler
    public void onChannel(PlayerUnregisterChannelEvent event) {
        // the event comes before the channel leaves the player's list
        Bukkit.getScheduler().runTask(SkyboxEngine.getInstance(), () -> channelChanged(event.getPlayer(), event.getChannel()));
    }

    private static void channelChanged(Player player, String channel) {
        PlayerSkyboxData data = SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player);
        if (data != null && channel.startsWith("departed:sky_")) {
            data.changeRenderedPlayerSkybox();
        }
    }

    @EventHandler
    public void onLeave(PlayerQuitEvent event) {
        SkyboxEngine.getPlayerSkyboxManager().removePlayer(event.getPlayer());
        if (SkyboxEngine.getInstance().getFogListener() != null) {
            SkyboxEngine.getInstance().getFogListener().forget(event.getPlayer().getUniqueId());
        }
    }
}
