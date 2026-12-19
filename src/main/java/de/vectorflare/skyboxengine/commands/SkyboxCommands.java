package de.vectorflare.skyboxengine.commands;

import de.vectorflare.skyboxengine.SkyboxEngine;
import de.vectorflare.skyboxengine.config.ConfigManager;
import de.vectorflare.skyboxengine.config.Settings;
import de.vectorflare.skyboxengine.manager.PlayerSkyboxData;
import de.vectorflare.skyboxengine.skybox.ActiveSkybox;
import de.vectorflare.skyboxengine.skybox.PlayerSkybox;
import de.vectorflare.skyboxengine.skybox.SkyStyle;
import de.vectorflare.skyboxengine.skybox.SkyboxReason;
import de.vectorflare.skyboxengine.skybox.baked.SkyTest;
import de.vectorflare.skyboxengine.tintcolor.premade.ShowProvider;
import de.vectorflare.skyboxengine.util.TextOutputUtil;
import dev.jorel.commandapi.CommandAPICommand;
import dev.jorel.commandapi.arguments.*;
import dev.jorel.commandapi.CommandAPI;
import dev.jorel.commandapi.exceptions.WrapperCommandSyntaxException;
import org.bukkit.command.CommandSender;
import org.bukkit.command.ProxiedCommandSender;
import org.bukkit.entity.Player;

import java.util.Map;
import java.util.Objects;

public class SkyboxCommands {

    public static String[] getActiveSkyboxes(Player player) {
        return SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player).playerSkyboxes.stream().map(s -> SkyboxEngine.getConfigInstance().getSkyboxRegistry().entrySet().stream().filter(entry -> Objects.equals(entry.getValue(), s.skybox)).map(Map.Entry::getKey).findFirst().orElse(null)).toArray(String[]::new);
    }

    public static String[] getRegisteredSkyboxes() {

        return SkyboxEngine.getConfigInstance().getSkyboxRegistry().keySet().toArray(String[]::new);
    }

    public static  CommandAPICommand getToggleCommand() {
        return new CommandAPICommand("togglevisuals")
                .withArguments(new EntitySelectorArgument.OnePlayer("target"))
                .withArguments(new BooleanArgument("toggle"))
                .executes((p,args) -> {
                    Player player = args.getUnchecked("target");
                    if (player == null) {
                        return;
                    }
                    boolean toggle = args.getOrDefaultUnchecked("toggle",true);

                    if (toggle) {
                        if (SkyboxEngine.getData().disabledSkyboxes.contains(player.getUniqueId())) {
                            SkyboxEngine.getData().disabledSkyboxes.remove(player.getUniqueId());
                            SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player).changeRenderedPlayerSkybox(true);
                            SkyboxEngine.getInstance().saveData();
                        }
                        TextOutputUtil.sendMiniMessage(p,true,"Skybox visuals for <accent>" + player.getName() + " <base>have been <accent>enabled");
                    } else {
                        if (!SkyboxEngine.getData().disabledSkyboxes.contains(player.getUniqueId())) {
                            SkyboxEngine.getData().disabledSkyboxes.add(player.getUniqueId());
                            SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player).changeRenderedPlayerSkybox(true);
                            SkyboxEngine.getInstance().saveData();
                        }
                        TextOutputUtil.sendMiniMessage(p,true,"Skybox visuals for <accent>" + player.getName() + " <base>have been <accent>disabled");
                    }

                });
    }


    public static CommandAPICommand getSkyStyleCommand() {
        return new CommandAPICommand("skystyle")
                .withArguments(new EntitySelectorArgument.OnePlayer("target"))
                .withArguments(new StringArgument("style").replaceSuggestions(ArgumentSuggestions.strings("shader", "baked", "solid")))
                .executes((sender, args) -> {
                    Player player = args.getUnchecked("target");
                    if (player == null) {
                        return;
                    }
                    String raw = args.getUnchecked("style");
                    SkyStyle style;
                    try {
                        style = SkyStyle.valueOf(raw.toUpperCase(java.util.Locale.ROOT));
                    } catch (IllegalArgumentException e) {
                        TextOutputUtil.sendMiniMessage(sender, true, "<red>Style must be shader, baked or solid");
                        return;
                    }
                    PlayerSkyboxData data = SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player);
                    boolean changed = SkyboxEngine.getPlayerSkyboxManager().setSkyStyle(player, style);
                    // Re-render also when the style was unknown (waitForSkyStyle holds the sky back until now)
                    if (changed && data != null) {
                        data.changeRenderedPlayerSkybox(true);
                    }
                    TextOutputUtil.sendMiniMessage(sender, true, "Sky style for <accent>" + player.getName() + " <base>is <accent>" + style.name().toLowerCase(java.util.Locale.ROOT));
                });
    }

    /**
     * Looks at any sky from where the player stands: test sky NAME [show], test time TICK, test cycle (a day a minute),
     * test off. The show value (0-255) is the strength of a conducted weather sky: 200 = full, 255 = end of its finale.
     */
    public static CommandAPICommand getTestCommand() {
        return new CommandAPICommand("test")
                .withPermission("skyboxengine.command.test")
                .withSubcommand(new CommandAPICommand("sky")
                        .withArguments(new StringArgument("skybox").replaceSuggestions(ArgumentSuggestions.strings(info -> getRegisteredSkyboxes())))
                        .withOptionalArguments(new IntegerArgument("show", 0, 255))
                        .executes((sender, args) -> {
                            Player player = player(sender);
                            String name = args.getUnchecked("skybox");
                            Settings.SkyboxSettings sky = ConfigManager.getSkyboxSettings(name);
                            if (sky == null) {
                                TextOutputUtil.sendMiniMessage(player, true, "<red>There is no sky called " + name);
                                return;
                            }
                            endTest(player);
                            ShowProvider.set(player, args.getOrDefaultUnchecked("show", 200));
                            SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player)
                                    .addActivePlayerSkybox(new ActiveSkybox(sky, SkyboxReason.TEST, 0));
                            TextOutputUtil.sendMiniMessage(player, true, "Showing <accent>" + name);
                        }))
                .withSubcommand(new CommandAPICommand("time")
                        .withArguments(new IntegerArgument("tick", 0, 23999))
                        .executes((sender, args) -> {
                            Player player = player(sender);
                            int tick = args.getUnchecked("tick");
                            SkyTest.set(player.getUniqueId(), tick, 0);
                            testClockChanged(player);
                            TextOutputUtil.sendMiniMessage(player, true, "Sky time held at <accent>" + tick);
                        }))
                .withSubcommand(new CommandAPICommand("cycle")
                        .executes((sender, args) -> {
                            Player player = player(sender);
                            SkyTest.set(player.getUniqueId(), 0, 20);
                            testClockChanged(player);
                            TextOutputUtil.sendMiniMessage(player, true, "A whole sky day now takes a minute");
                        }))
                .withSubcommand(new CommandAPICommand("off")
                        .executes((sender, args) -> {
                            Player player = player(sender);
                            endTest(player);
                            SkyTest.clear(player.getUniqueId());
                            testClockChanged(player);
                            ShowProvider.clear(player.getUniqueId());
                            TextOutputUtil.sendMiniMessage(player, true, "Back to the normal sky");
                        }));
    }

    /** also "execute as PLAYER run ..." from the console */
    private static Player player(CommandSender sender) throws WrapperCommandSyntaxException {
        if ((sender instanceof ProxiedCommandSender p ? p.getCallee() : sender) instanceof Player player) {
            return player;
        }
        throw CommandAPI.failWithString("Only a player can look at a sky");
    }

    private static void testClockChanged(Player player) {
        PlayerSkybox drawn = SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player).renderedPlayerSkybox;
        if (drawn != null) {
            drawn.testClockChanged();
        }
    }

    private static void endTest(Player player) {
        PlayerSkyboxData data = SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(player);
        if (data.playerSkyboxes.removeIf(s -> s.reason == SkyboxReason.TEST)) {
            data.changeRenderedPlayerSkybox();
        }
    }

    public static CommandAPICommand getInfoCommand() {
        return new CommandAPICommand("info")
                .withArguments(new StringArgument("skybox").replaceSuggestions(ArgumentSuggestions.strings(getRegisteredSkyboxes())))
                .executes(((commandSender, commandArguments) -> {

                    String skybox = commandArguments.getUnchecked("skybox");

                    Settings.SkyboxSettings settings = ConfigManager.getSkyboxSettings(skybox);
                    if (settings == null) {
                        TextOutputUtil.sendMiniMessage(commandSender,true,"<red>Please specify a valid skybox");
                        return;
                    }

                    TextOutputUtil.sendMiniMessage(commandSender,true,"<base>Showing Info for <accent>" + skybox);

                    TextOutputUtil.sendMiniMessage(commandSender,false,"  <base>Shader Model: <accent>" + settings.getSkyboxId());
                    if (settings.getTintProvider() != null && !settings.getTintProvider().isEmpty()) {
                        TextOutputUtil.sendMiniMessage(commandSender, "  <base>Tint Provider: <accent>" + settings.getTintProvider());
                    } else {
                        TextOutputUtil.sendMiniMessage(commandSender, "  <base>Tint Provider: <accent>not specified");
                    }

                    //TextOutputUtil.sendMiniMessage(commandSender,true,"<base> - " + settings.ge);
                }));
    }

    public static CommandAPICommand getEnableCommand() {
        return new CommandAPICommand("enable")
                .withArguments(new EntitySelectorArgument.OnePlayer("target"))
                .withArguments(new StringArgument("skybox").replaceSuggestions(ArgumentSuggestions.strings(getRegisteredSkyboxes())))
                .withOptionalArguments(new IntegerArgument("priority"))
                .withOptionalArguments(new GreedyStringArgument("forceCheck").withPermission("skyboxengine.command.force").replaceSuggestions(ArgumentSuggestions.strings(new String[]{"force"})))
                .executes((commandSender, commandArguments) -> {
                    Player p = commandArguments.getUnchecked("target");
                    if (p == null) {
                        return;
                    }
                    String skybox = commandArguments.getUnchecked("skybox");
                    int priority = commandArguments.getOrDefaultUnchecked("priority",SkyboxEngine.getConfigInstance().getCommandSkyboxPriority());
                    if (priority == -1) {
                        priority = SkyboxEngine.getConfigInstance().getCommandSkyboxPriority();
                    }
                    Settings.SkyboxSettings settings = ConfigManager.getSkyboxSettings(skybox);
                    if (settings == null) {
                        TextOutputUtil.sendMiniMessage(commandSender,true,"<red>Please specify a valid skybox");
                    }


                    PlayerSkyboxData data = SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(p);
                    ActiveSkybox current = null;
                    for (ActiveSkybox as : data.playerSkyboxes.toArray(ActiveSkybox[]::new)) {
                        if (as.skybox.equals(settings)) {
                            current = as;
                        }
                    }

                    boolean forceCheck = commandArguments.getOrDefaultUnchecked("forceCheck","").equals("force");
                    if (!forceCheck && current != null) {
                        TextOutputUtil.sendMiniMessage(commandSender,true,"<red>Registering multiple instances of the same skybox on a player is not supported and may lead to visual artifacts. You can fix this by adding a new skybox configuration with the same settings as this one.");
                        TextOutputUtil.sendMiniMessage(commandSender,"<red>If you wish to continue anyways, add 'force' to the end of the command <i>(You can enter a priority of -1 to continue without overriding the priority)</i>");
                        return;
                    }

                    data.addActivePlayerSkybox(new ActiveSkybox(settings, SkyboxReason.COMMAND, priority));
                    TextOutputUtil.sendMiniMessage(commandSender,true,"<base>Enabled Skybox <accent>" + skybox + "<base> for <accent> " + p.getName());
                });
    }


    public static CommandAPICommand getReplaceCommand() {
        return new CommandAPICommand("replace")
                .withArguments(new EntitySelectorArgument.OnePlayer("target"))
                .withArguments(new StringArgument("skybox").replaceSuggestions(ArgumentSuggestions.strings(getRegisteredSkyboxes())))
                .withOptionalArguments(new IntegerArgument("priority"))
                .withOptionalArguments(new GreedyStringArgument("forceCheck").withPermission("skyboxengine.command.force").replaceSuggestions(ArgumentSuggestions.strings(new String[]{"force"})))
                .executes((commandSender, commandArguments) -> {
                    Player p = commandArguments.getUnchecked("target");
                    if (p == null) {
                        return;
                    }
                    String skybox = commandArguments.getUnchecked("skybox");
                    int priority = commandArguments.getOrDefaultUnchecked("priority",SkyboxEngine.getConfigInstance().getCommandSkyboxPriority());
                    if (priority == -1) {
                        priority = SkyboxEngine.getConfigInstance().getCommandSkyboxPriority();
                    }
                    Settings.SkyboxSettings settings = ConfigManager.getSkyboxSettings(skybox);
                    if (settings == null) {
                        TextOutputUtil.sendMiniMessage(commandSender,true,"<red>Please specify a valid skybox");
                    }


                    PlayerSkyboxData data = SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(p);
                    for (ActiveSkybox as : data.playerSkyboxes.toArray(ActiveSkybox[]::new)) {
                        if (as.reason == SkyboxReason.COMMAND || as.reason == SkyboxReason.CUSTOM) {
                            data.removeActiveSkybox(new ActiveSkybox(as.skybox, SkyboxReason.COMMAND, 1));
                        }
                    }

                    data.addActivePlayerSkybox(new ActiveSkybox(settings, SkyboxReason.COMMAND, priority));
                    TextOutputUtil.sendMiniMessage(commandSender,true,"<base>Enabled Skybox <accent>" + skybox + "<base> for <accent> " + p.getName());
                });
    }

    public static CommandAPICommand getDisableCommand() {
        return new CommandAPICommand("disable")
                .withArguments(new EntitySelectorArgument.OnePlayer("target"))
                .withArguments(new StringArgument("skybox").replaceSuggestions(ArgumentSuggestions.strings(info -> getActiveSkyboxes(info.previousArgs().getUnchecked("target")))))
                .withOptionalArguments(new GreedyStringArgument("forceCheck").withPermission("skyboxengine.command.force").replaceSuggestions(ArgumentSuggestions.strings(new String[]{"force"})))
                .executes((commandSender, commandArguments) -> {
                    Player p = commandArguments.getUnchecked("target");
                    if (p == null) {
                        return;
                    }
                    String skybox = commandArguments.getUnchecked("skybox");
                    Settings.SkyboxSettings settings = ConfigManager.getSkyboxSettings(skybox);
                    if (settings == null) {
                        TextOutputUtil.sendMiniMessage(commandSender,true,"<red>Please specify a valid skybox");
                    }

                    PlayerSkyboxData data = SkyboxEngine.getPlayerSkyboxManager().getSkyboxData(p);
                    ActiveSkybox current = null;
                    for (ActiveSkybox as : data.playerSkyboxes.toArray(ActiveSkybox[]::new)) {
                        if (as.skybox.equals(settings)) {
                            current = as;
                        }
                    }

                    if (current == null) {
                        TextOutputUtil.sendMiniMessage(commandSender,true,"<red>Skybox isn't active on player");
                        return;
                    }

                    boolean forceCheck = commandArguments.getOrDefaultUnchecked("forceCheck","").equals("force");
                    if (!forceCheck && ( current.reason == SkyboxReason.BIOME || current.reason == SkyboxReason.DIMENSION)) {
                        TextOutputUtil.sendMiniMessage(commandSender,true,"<red>This Skybox is registered internally, removing these manually is not supported and may lead to visual artifacts. Please add 'force' to the end of the command if you wish to continue anyways");
                        return;
                    }


                    data.removeActiveSkybox(new ActiveSkybox(settings, SkyboxReason.COMMAND, 1));
                    TextOutputUtil.sendMiniMessage(commandSender,true,"<base>Disabled Skybox <accent>" + skybox + "<base> for <accent> " + p.getName());
                });
    }

}
