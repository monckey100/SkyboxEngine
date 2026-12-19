package de.vectorflare.skyboxengine.skybox.baked;

import com.github.retrooper.packetevents.protocol.entity.type.EntityTypes;
import com.github.retrooper.packetevents.util.Quaternion4f;
import com.github.retrooper.packetevents.util.Vector3f;
import com.github.retrooper.packetevents.wrapper.play.server.WrapperPlayServerSetPassengers;
import de.vectorflare.skyboxengine.SkyboxEngine;
import de.vectorflare.skyboxengine.tintcolor.premade.ShowProvider;
import de.vectorflare.skyboxengine.util.ConversionUtils;
import me.tofaa.entitylib.meta.display.AbstractDisplayMeta;
import me.tofaa.entitylib.meta.display.ItemDisplayMeta;
import me.tofaa.entitylib.meta.display.TextDisplayMeta;
import me.tofaa.entitylib.wrapper.WrapperEntity;
import net.kyori.adventure.text.Component;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.joml.Matrix3f;
import org.joml.Quaternionf;
import org.joml.Vector3d;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * One baked sky drawn for one player: a root display at the eye with every item/text display of the sky riding it
 * as a passenger, so a tick costs one teleport packet instead of one per display (skies have 12 to 100 displays).
 * Layers with motion are driven from the world clock the shader used as GameTime, so the picture stays in step.
 * All lengths of the sky file are in units of D = base size * file.size, times the layer's distance.
 */
public final class BakedSky {

    /**
     * How far the pack's wall model leans. Vanilla lights it as facing up at any lean; Sodium measures the real direction in
     * steps of 1/127, so it must be too small for that to notice.
     */
    private static final double WALL_TILT = Math.toRadians(0.2);
    private static final int FULL_BRIGHT = 255;
    /** how far the nearest see-through layer of a 12-sided sky is, straight ahead of a wall */
    private static final double SKY_FRONT = 0.9545;

    private static final class ItemState {
        final SkyFile.Item def;
        final WrapperEntity entity = new WrapperEntity(EntityTypes.ITEM_DISPLAY);
        String model;
        int tint = 0xFFFFFF;
        boolean shown = true;
        boolean panelOff;    // the other model of the panel is the one in use
        double[] panel;      // last panel placement

        ItemState(SkyFile.Item def) {
            this.def = def;
            this.model = def.model();
        }
    }

    private static final class LineState {
        final WrapperEntity entity = new WrapperEntity(EntityTypes.TEXT_DISPLAY);
        double[] last;       // the transformation + colour last sent, to skip identical updates
        boolean shown;
    }

    private static final class LayerState {
        final SkyFile.Layer def;
        final List<ItemState> items = new ArrayList<>();
        final List<LineState> lines = new ArrayList<>();
        boolean visible = true;
        /** never shown to this player (SkyStyle.SOLID: a see-through layer) */
        boolean locked;
        // motion bookkeeping for the jump rule
        boolean started;
        double lastF;
        int lastStep;
        int lastFrame = -1;

        LayerState(SkyFile.Layer def) {
            this.def = def;
        }
    }

    private final Player player;
    private final SkyFile file;
    private final WrapperEntity root = new WrapperEntity(EntityTypes.ITEM_DISPLAY);
    private final List<LayerState> layers = new ArrayList<>();
    private final Map<String, LayerState> byId = new HashMap<>();
    private final SkyScript script;
    private final SkyFrame frame = new SkyFrame(this);
    private final int updateTicks;
    private final int own;       // how many of the colours are the sky's own; the rest are blends of them
    private final int[] colors;  // the colours as last sent

    private double d;            // blocks per unit of the file
    private int tickCounter;
    private long lastT = Long.MIN_VALUE;
    private boolean jump;        // the clock jumped since the last update: send instantly
    private boolean spawned;

    public BakedSky(Player player, SkyFile file) {
        this.player = player;
        this.file = file;
        this.updateTicks = Math.max(1, SkyboxEngine.getConfigInstance().getUpdateTicks());
        this.script = file.scriptId == null ? null : SkyScripts.create(file.scriptId);
        frame.params = file.scriptParams;
        this.own = file.palette != null ? file.palette.colors().length
                : file.scriptParams.get("colors") instanceof Number n ? n.intValue() : 0;
        this.colors = own == 0 ? null : new int[own + file.blends.size()];
        boolean solidOnly = SkyboxEngine.getPlayerSkyboxManager().getSkyStyle(player) == de.vectorflare.skyboxengine.skybox.SkyStyle.SOLID;
        for (SkyFile.Layer l : file.layers) {
            LayerState ls = new LayerState(l);
            for (SkyFile.Item it : l.items()) {
                ls.items.add(new ItemState(it));
            }
            for (int i = 0; i < l.lines(); i++) {
                ls.lines.add(new LineState());
            }
            // SOLID style: only the first layer (the solid colour grid) is drawn
            if (solidOnly && !layers.isEmpty()) {
                ls.locked = true;
                ls.visible = false;
                for (ItemState it : ls.items) {
                    it.shown = false;
                }
            }
            layers.add(ls);
            byId.put(l.id(), ls);
        }
    }

    private int baseSize() {
        return Math.min(player.getClientViewDistance(), player.getViewDistance()) * 16;
    }

    private Location eye() {
        Location eye = player.getEyeLocation();
        eye.setPitch(0);
        eye.setYaw(0);
        return eye;
    }

    private long clock() {
        Long test = SkyTest.clock(player.getUniqueId());
        return test != null ? test : Math.floorMod(player.getWorld().getGameTime(), 24000L);
    }

    // ---- lifecycle ----

    public void create() {
        d = baseSize() * file.size;
        long t = clock();
        fillFrame(t);
        jump = frame.jumped = true;
        updateWindows(t);
        updatePalette(t);
        // Meta first, no viewers yet: the first packets already carry the right picture.
        for (LayerState l : layers) {
            for (ItemState it : l.items) {
                initItem(it);
            }
            for (LineState ln : l.lines) {
                initLine(ln);
            }
        }
        for (LayerState l : layers) {
            updateMotion(l, t, true, false);
        }
        runScript();
        lastT = t;

        Location eye = eye();
        AbstractDisplayMeta rm = (AbstractDisplayMeta) root.getEntityMeta();
        ((ItemDisplayMeta) root.getEntityMeta()).setItem(ConversionUtils.toPacketEventsItemStack(new ItemStack(Material.AIR)));
        rm.setViewRange(1000);
        rm.setPositionRotationInterpolationDuration(1);
        List<WrapperEntity> all = allEntities();
        var user = ConversionUtils.toUser(player);
        root.addViewer(user);
        root.spawn(ConversionUtils.toPacketEventsLocation(eye));
        root.refresh();
        int[] ids = new int[all.size()];
        for (int i = 0; i < ids.length; i++) {
            WrapperEntity e = all.get(i);
            e.addViewer(user);
            e.spawn(ConversionUtils.toPacketEventsLocation(eye));
            e.refresh();
            ids[i] = e.getEntityId();
        }
        root.sendPacketToViewers(new WrapperPlayServerSetPassengers(root.getEntityId(), ids));
        spawned = true;
    }

    public void remove() {
        spawned = false;
        for (WrapperEntity e : allEntities()) {
            e.remove();
        }
        root.remove();
    }

    private List<WrapperEntity> allEntities() {
        List<WrapperEntity> all = new ArrayList<>();
        for (LayerState l : layers) {
            for (ItemState it : l.items) {
                all.add(it.entity);
            }
            for (LineState ln : l.lines) {
                all.add(ln.entity);
            }
        }
        return all;
    }

    // ---- per tick ----

    public void tick() {
        if (!spawned) {
            return;
        }
        root.teleport(ConversionUtils.toPacketEventsLocation(eye()));

        double nd = baseSize() * file.size;
        boolean resize = nd != d;
        d = nd;
        long t = clock();
        boolean update = resize || tickCounter++ % updateTicks == 0;
        if (update) {
            long delta = Math.floorMod(t - lastT + 12000L, 24000L) - 12000L;
            jump = resize || Math.abs(delta) > 2L * updateTicks;
            fillFrame(t);
            frame.jumped = jump;
            updateWindows(t);
            updatePalette(t);
            for (LayerState l : layers) {
                updateMotion(l, t, jump, true);
            }
            if (resize) {
                for (LayerState l : layers) {
                    if (l.def.motion() == null) {
                        for (ItemState it : l.items) {
                            applyItem(it, l, null, null, 0, true);
                        }
                    }
                }
            }
            runScript();
            lastT = t;
        } else {
            // Frame layers swap the picture every tick it changes.
            for (LayerState l : layers) {
                if (l.def.motion() != null && l.def.motion().kind() == SkyFile.Kind.FRAMES) {
                    updateMotion(l, t, false, true);
                }
            }
        }
    }

    private void fillFrame(long t) {
        frame.T = t;
        frame.gameTime01 = t / 24000.0;
        frame.seconds = frame.gameTime01 * 1200;
        frame.dayTime = SkyTest.clock(player.getUniqueId()) != null ? t : Math.floorMod(player.getPlayerTime(), 24000L);
        frame.show = ShowProvider.get(player.getUniqueId());
    }

    private void runScript() {
        if (script != null) {
            script.tick(frame);
        }
    }

    /** Layers with a window show only while the clock is inside it (from > to wraps past 24000). */
    private void updateWindows(long t) {
        for (LayerState l : layers) {
            int[] w = l.def.window();
            if (w != null) {
                setVisible(l.def.id(), w[0] <= w[1] ? t >= w[0] && t < w[1] : t >= w[0] || t < w[1]);
            }
        }
    }

    /** A colour is sent again once it is 2 of 255 off, so a slow day costs a packet every few seconds. */
    private void updatePalette(long t) {
        if (colors == null) {
            return;
        }
        boolean[] changed = new boolean[colors.length];
        boolean any = false;
        int[] now = new int[colors.length];
        if (file.palette == null) {
            int[] scripted = new int[own];
            script.colors(frame, scripted);
            System.arraycopy(scripted, 0, now, 0, own);
        }
        for (int i = 0; file.palette != null && i < own; i++) {
            now[i] = file.palette.at(i, t);
        }
        for (SkyFile.Pulse p : file.palette == null ? List.<SkyFile.Pulse>of() : file.palette.pulses()) {
            double k = 1 + p.amount() * (Math.cos(2 * Math.PI * (t / p.period() + p.phase())) - 1) / 2;
            int c = now[p.color()];
            now[p.color()] = (int) ((c >> 16 & 255) * k) << 16 | (int) ((c >> 8 & 255) * k) << 8 | (int) ((c & 255) * k);
        }
        // Neighbouring pieces of the colour grid share their border colours, so all of them step together.
        boolean grid = false;
        for (int i = own; i < now.length; i++) {
            now[i] = blend(file.blends.get(i - own), now);
            grid |= off(now[i], colors[i]) >= 2;
        }
        for (int i = 0; i < now.length; i++) {
            int a = now[i];
            if (i < own ? off(a, colors[i]) >= 2 || !spawned : grid && a != colors[i] || !spawned) {
                colors[i] = a;
                changed[i] = true;
                any = true;
            }
        }
        if (!any || !spawned) {
            return;
        }
        for (LayerState l : layers) {
            for (ItemState it : l.items) {
                if (it.def.tints() == null || !it.shown || it.panelOff) {
                    continue;
                }
                for (int c : it.def.tints()) {
                    if (changed[c]) {
                        sendItem(it);
                        break;
                    }
                }
            }
        }
    }

    private static int off(int a, int b) {
        return Math.max(Math.abs((a >> 16 & 255) - (b >> 16 & 255)),
                Math.max(Math.abs((a >> 8 & 255) - (b >> 8 & 255)), Math.abs((a & 255) - (b & 255))));
    }

    private static int blend(SkyFile.Blend mix, int[] from) {
        float r = 0.5f, g = 0.5f, b = 0.5f;
        for (int k = 0; k < mix.from().length; k++) {
            int c = from[mix.from()[k]];
            float w = mix.weight()[k];
            r += (c >> 16 & 255) * w;
            g += (c >> 8 & 255) * w;
            b += (c & 255) * w;
        }
        // a mix can come out brighter than a screen can show: dim it as a whole, or its colour would shift
        float k = Math.min(1, 255 / Math.max(r, Math.max(g, b)));
        return level(r * k) << 16 | level(g * k) << 8 | level(b * k);
    }

    private static int level(float v) {
        return Math.max(0, Math.min(255, (int) v));
    }

    // ---- motion ----

    private void updateMotion(LayerState l, long t, boolean forceJump, boolean send) {
        SkyFile.Motion m = l.def.motion();
        if (m == null) {
            if (!send) {
                for (ItemState it : l.items) {
                    applyItem(it, l, null, null, 0, false);
                }
            }
            return;
        }
        SkyFile.Clock c = m.clock();
        double f = (t / c.period()) - Math.floor(t / c.period());
        if (m.kind() == SkyFile.Kind.FRAMES) {
            int frameIdx = Math.min(m.count() - 1, (int) Math.floor(f * m.count()));
            if (frameIdx == l.lastFrame) {
                return;
            }
            l.lastFrame = frameIdx;
            for (ItemState it : l.items) {
                it.model = String.format(it.def.frames(), frameIdx);
                if (send) {
                    sendItem(it);
                } else {
                    setItemStack((ItemDisplayMeta) it.entity.getEntityMeta(), it);
                }
            }
            return;
        }
        if (m.kind() == SkyFile.Kind.PULSE) {
            double v = c.offset() + c.amount() * Math.cos(2 * Math.PI * (f + m.phase()));
            int g = (int) Math.round(Math.max(0, Math.min(1, v)) * 63) * 255 / 63;   // 64 levels: fewer packets
            setTint(l.def.id(), (g << 16) | (g << 8) | g);
            return;
        }
        int step = 0;
        double fv = f;
        if (c.steps() > 0) {
            step = (int) Math.floor(f * c.steps());
            fv = (double) step / c.steps();
        }
        // The shader jumps on a wrap or a step, so those are sent instantly; everything else glides.
        boolean instant = forceJump || !l.started || f < l.lastF || (c.steps() > 0 && step != l.lastStep);
        l.started = true;
        l.lastF = f;
        l.lastStep = step;
        float value = (float) (c.offset() + c.amount() * fv);
        Quaternionf q = new Quaternionf().fromAxisAngleRad(m.axis()[0], m.axis()[1], m.axis()[2], value);
        int duration = instant ? 0 : updateTicks;
        for (ItemState it : l.items) {
            if (m.kind() == SkyFile.Kind.TURN) {
                applyItem(it, l, q, null, duration, send);
            } else {
                applyItem(it, l, null, q, duration, send);
            }
        }
    }

    // ---- items ----

    private void initItem(ItemState it) {
        ItemDisplayMeta meta = (ItemDisplayMeta) it.entity.getEntityMeta();
        meta.setViewRange(1000);
        meta.setBrightnessOverride(FULL_BRIGHT);
        meta.setTransformationInterpolationDuration(0);
        meta.setPositionRotationInterpolationDuration(0);
        setItemStack(meta, it);
        // static layers get their transformation here; moving ones in updateMotion
        applyItem(it, layerOf(it), null, null, 0, false);
    }

    private LayerState layerOf(ItemState it) {
        for (LayerState l : layers) {
            if (l.items.contains(it)) {
                return l;
            }
        }
        throw new IllegalStateException();
    }

    private void setItemStack(ItemDisplayMeta meta, ItemState it) {
        boolean shown = it.shown && !it.panelOff;
        // a block item: 1.21.11 draws solid pictures in its solid pass only for those (DepartedPacks build.solid_items)
        ItemStack stack = new ItemStack(shown ? Material.STONE : Material.AIR);
        if (shown && it.model != null) {
            ItemMeta im = stack.getItemMeta();
            NamespacedKey key = NamespacedKey.fromString(it.model);
            if (key != null) {
                im.setItemModel(key);
            }
            if (it.def.tint()) {
                var cmd = im.getCustomModelDataComponent();
                cmd.setColors(List.of(Color.fromRGB(it.tint)));
                im.setCustomModelDataComponent(cmd);
            } else if (it.def.tints() != null) {
                var cmd = im.getCustomModelDataComponent();
                List<Color> list = new ArrayList<>();
                for (int c : it.def.tints()) {
                    list.add(Color.fromRGB(colors[c]));
                }
                cmd.setColors(list);
                im.setCustomModelDataComponent(cmd);
            }
            stack.setItemMeta(im);
        }
        meta.setItem(ConversionUtils.toPacketEventsItemStack(stack));
    }

    private void sendItem(ItemState it) {
        ItemDisplayMeta meta = (ItemDisplayMeta) it.entity.getEntityMeta();
        meta.setNotifyAboutChanges(false);
        setItemStack(meta, it);
        meta.setNotifyAboutChanges(true);
    }

    /** turn rotates the whole layer about the eye; spin turns each picture inside its own plane. */
    private void applyItem(ItemState it, LayerState l, Quaternionf turn, Quaternionf spin, int duration, boolean send) {
        SkyFile.Item def = it.def;
        float k = (float) (d * l.def.distance());
        float[] lq = def.left(), rq = def.right(), s = def.scale(), tr = def.translation();
        Quaternionf left = new Quaternionf(lq[0], lq[1], lq[2], lq[3]);
        org.joml.Vector3f t = new org.joml.Vector3f(tr[0], tr[1], tr[2]);
        Quaternionf right = new Quaternionf(rq[0], rq[1], rq[2], rq[3]);
        if (turn != null) {
            left = new Quaternionf(turn).mul(left);
            turn.transform(t);
        }
        if (spin != null) {
            right.mul(spin);
        }
        ItemDisplayMeta meta = (ItemDisplayMeta) it.entity.getEntityMeta();
        if (send) {
            meta.setNotifyAboutChanges(false);
        }
        meta.setInterpolationDelay(0);
        meta.setTransformationInterpolationDuration(duration);
        meta.setLeftRotation(new Quaternion4f(left.x, left.y, left.z, left.w));
        meta.setScale(new Vector3f(s[0] * k, s[1] * k, s[2] * k));
        meta.setRightRotation(new Quaternion4f(right.x, right.y, right.z, right.w));
        meta.setTranslation(new Vector3f(t.x * k, t.y * k, t.z * k));
        if (send) {
            meta.setNotifyAboutChanges(true);
        }
    }

    // ---- script calls ----

    void setTint(String layerId, int rgb) {
        LayerState l = byId.get(layerId);
        if (l == null) {
            return;
        }
        rgb &= 0xFFFFFF;
        for (ItemState it : l.items) {
            if (it.def.tint() && it.tint != rgb) {
                it.tint = rgb;
                if (spawned) {
                    sendItem(it);
                } else {
                    setItemStack((ItemDisplayMeta) it.entity.getEntityMeta(), it);
                }
            }
        }
    }

    void setVisible(String layerId, boolean visible) {
        LayerState l = byId.get(layerId);
        if (l == null || l.locked || l.visible == visible) {
            return;
        }
        l.visible = visible;
        for (ItemState it : l.items) {
            it.shown = visible;
            if (spawned) {
                sendItem(it);
            } else {
                setItemStack((ItemDisplayMeta) it.entity.getEntityMeta(), it);
            }
        }
        for (LineState ln : l.lines) {
            if (!visible) {
                hide(ln);
            }
        }
    }

    /**
     * Places the panel's picture square to the view direction. Vanilla lights an item by its model's UP direction, so
     * the display is sheared until that still points up (only solvable below the zenith, hence the second, flat model).
     * In the vertical plane through the direction the transformation is a 2x2 matrix m over (y, z); its rotation-
     * scale-rotation form is what a display takes.
     * A panel that sinks leans toward the eye near the horizon, in the plane that cuts the sky's walls exactly at eye
     * level: what is below the horizon then lies behind the sea instead of in front of it.
     */
    void setPanel(String layerId, double azimuth, double elevation, double size, boolean sinks) {
        LayerState l = byId.get(layerId);
        if (l != null) {
            setPanel(layerId, azimuth, elevation, size, sinks, l.def.distance(), 0, 0);
        }
    }

    void setPanel(String layerId, double azimuth, double elevation, double size, boolean sinks, double r0, int picture, int glide) {
        LayerState l = byId.get(layerId);
        if (l == null || !l.visible) {
            return;
        }
        double lean = elevation, stretch = 1;
        if (sinks && elevation < 0.6) {
            double w = Math.max(0, (elevation - 0.2) / 0.4);
            w = w * w * (3 - 2 * w);
            double tilt = Math.toRadians(30);
            lean = tilt * (1 - w) + Math.max(elevation, tilt * (1 - w)) * w;
            r0 = (1 - w) * SKY_FRONT / (Math.cos(elevation) + Math.tan(tilt) * Math.sin(elevation)) + w * r0;
            stretch = 1 / Math.cos(lean - elevation);
        }
        boolean top = lean > Math.toRadians(75);
        double h = 2 * Math.tan(size / 2) * r0, ce = Math.cos(lean) * stretch, se = Math.sin(lean) * stretch;
        double a, b, c, e;      // m = [a b; c e]
        if (top) {
            a = se * h;
            b = ce * h;
            c = ce * h;
            e = -se * h;
        } else {
            double st = Math.sin(WALL_TILT), ct = Math.cos(WALL_TILT);
            e = 0.3 * h;
            a = ce * h / st;
            b = 0;
            c = -(se * h + e * ct) / st;
        }
        double p = (a + e) / 2, q = (a - e) / 2, r = (c + b) / 2, s = (c - b) / 2;
        double big = Math.hypot(p, s), small = Math.hypot(q, r), a1 = Math.atan2(r, q), a2 = Math.atan2(s, p);
        Quaternionf left = new Quaternionf().rotateY((float) azimuth).rotateX((float) ((a2 + a1) / 2));
        Quaternionf right = new Quaternionf().rotateX((float) ((a2 - a1) / 2));
        float k = (float) d;
        double[] now = {azimuth, elevation, size, r0, k};
        for (int i = 0; i < l.items.size(); i++) {
            ItemState it = l.items.get(i);
            boolean off = top != (i == 1);
            if (it.panelOff != off) {
                it.panelOff = off;
                if (spawned) {
                    sendItem(it);
                } else {
                    setItemStack((ItemDisplayMeta) it.entity.getEntityMeta(), it);
                }
            }
            if (off || java.util.Arrays.equals(now, it.panel)) {
                continue;
            }
            it.panel = now;
            ItemDisplayMeta meta = (ItemDisplayMeta) it.entity.getEntityMeta();
            if (spawned) {
                meta.setNotifyAboutChanges(false);
            }
            if (it.def.frames() != null) {
                String model = String.format(it.def.frames(), picture);
                if (!model.equals(it.model)) {
                    it.model = model;
                    setItemStack(meta, it);     // with the move: on its own it would restart the glide halfway
                }
            }
            meta.setInterpolationDelay(0);
            meta.setTransformationInterpolationDuration(glide);
            meta.setLeftRotation(new Quaternion4f(left.x, left.y, left.z, left.w));
            meta.setScale(new Vector3f((float) (h * k), (float) ((big + small) * k), (float) ((big - small) * k)));
            meta.setRightRotation(new Quaternion4f(right.x, right.y, right.z, right.w));
            meta.setTranslation(new Vector3f((float) (Math.sin(azimuth) * Math.cos(elevation) * r0 * k),
                    (float) (Math.sin(elevation) * r0 * k), (float) (Math.cos(azimuth) * Math.cos(elevation) * r0 * k)));
            if (spawned) {
                meta.setNotifyAboutChanges(true);
            }
        }
    }

    private void initLine(LineState ln) {
        TextDisplayMeta meta = (TextDisplayMeta) ln.entity.getEntityMeta();
        meta.setText(Component.text(" "));
        meta.setBackgroundColor(0);
        meta.setUseDefaultBackground(false);
        meta.setShadow(false);
        meta.setSeeThrough(false);
        meta.setBillboardConstraints(AbstractDisplayMeta.BillboardConstraints.FIXED);
        meta.setBrightnessOverride(FULL_BRIGHT);
        meta.setViewRange(1000);
        meta.setPositionRotationInterpolationDuration(0);
        meta.setTransformationInterpolationDuration(0);
    }

    void hideLine(String layerId, int index) {
        LineState ln = line(layerId, index);
        if (ln != null) {
            hide(ln);
        }
    }

    private void hide(LineState ln) {
        if (!ln.shown && ln.last != null) {
            return;
        }
        ln.shown = false;
        ln.last = new double[]{};
        TextDisplayMeta meta = (TextDisplayMeta) ln.entity.getEntityMeta();
        meta.setNotifyAboutChanges(false);
        meta.setBackgroundColor(0);
        meta.setNotifyAboutChanges(true);
    }

    private LineState line(String layerId, int index) {
        LayerState l = byId.get(layerId);
        if (l == null || !l.visible || index < 0 || index >= l.lines.size()) {
            return null;
        }
        return l.lines.get(index);
    }

    /** Geometry per ENGINE_SPEC: a text " " background quad stretched from direction a to b, front facing the eye. */
    void setLine(String layerId, int index, Vector3d a, Vector3d b, double widthRad, int argb) {
        LineState ln = line(layerId, index);
        if (ln == null) {
            return;
        }
        double r = d * byId.get(layerId).def.distance();
        Vector3d bigA = new Vector3d(a).mul(r), bigB = new Vector3d(b).mul(r);
        Vector3d e = new Vector3d(bigB).sub(bigA);
        double eLen = e.length();
        // The client discards a background with alpha < 0.1
        if (((argb >>> 24) & 0xFF) < 26 || eLen < 1e-6 || widthRad <= 0) {
            hide(ln);
            return;
        }
        Vector3d mid = new Vector3d(a).add(b).normalize();
        Vector3d w = new Vector3d(mid).cross(e);
        if (w.lengthSquared() < 1e-12) {
            hide(ln);
            return;
        }
        w.normalize().mul(widthRad * r);
        if (new Vector3d(w).cross(e).dot(new Vector3d(bigA).negate()) < 0) {
            w.negate();
        }
        double wLen = w.length();
        Vector3d x = new Vector3d(w).div(wLen);
        Vector3d y = new Vector3d(e).div(eLen);
        Vector3d n = new Vector3d(w).cross(e).normalize();
        Quaternionf left = new Quaternionf().setFromNormalized(new Matrix3f(
                (float) x.x, (float) x.y, (float) x.z,
                (float) y.x, (float) y.y, (float) y.z,
                (float) n.x, (float) n.y, (float) n.z));
        double sx = wLen / 0.125, sy = eLen / 0.25;
        // local x 0.0125 is the middle of the rectangle, so shift it back onto the a->b axis
        Vector3d tr = new Vector3d(bigA).sub(new Vector3d(x).mul(sx * 0.0125));

        double[] now = {left.x, left.y, left.z, left.w, sx, sy, tr.x, tr.y, tr.z, argb};
        if (java.util.Arrays.equals(now, ln.last)) {
            return;
        }
        // Instant when the line appears or the clock jumped; otherwise glide to the new place.
        int duration = (!ln.shown || jump) ? 0 : updateTicks;
        ln.shown = true;
        ln.last = now;
        TextDisplayMeta meta = (TextDisplayMeta) ln.entity.getEntityMeta();
        if (spawned) {
            meta.setNotifyAboutChanges(false);
        }
        meta.setInterpolationDelay(0);
        meta.setTransformationInterpolationDuration(duration);
        meta.setLeftRotation(new Quaternion4f(left.x, left.y, left.z, left.w));
        meta.setScale(new Vector3f((float) sx, (float) sy, 1f));
        meta.setRightRotation(new Quaternion4f(0, 0, 0, 1));
        meta.setTranslation(new Vector3f((float) tr.x, (float) tr.y, (float) tr.z));
        meta.setBackgroundColor(argb);
        if (spawned) {
            meta.setNotifyAboutChanges(true);
        }
    }
}
