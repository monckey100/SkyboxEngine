# SkyboxEngine: baked skies v2 (layers, motion, live lines)

Repo: C:\Users\Admin\Documents\minecraftplugins\SkyboxEngine (master, last commit e1b0577 added `bakedBox`).
Build: `cd /c/Users/Admin/Documents/minecraftplugins/SkyboxEngine && JAVA_HOME="/c/Program Files/Microsoft/jdk-21.0.11.10-hotspot" ./gradlew shadowJar`.

## Why
Vanilla 26.x clients get pre-rendered skies instead of the shader skies. A pre-rendered sky is a set of flat item
displays (and text displays for thin lines) around the player's eye. Most skies move, so a sky is made of LAYERS:
a still base plus moving pieces the server drives from the world clock, in step with what the shader did
(shader time = GameTime = (world gameTime mod 24000) / 24000).

## Replace `bakedBox` with `bakedSky`
- Remove `bakedBox`, `BakedBox.java` and its hard-coded face table: the table now comes from the sky file
  (the bake tool writes the same numbers). Keep `baked:` (registry name of the baked version) and the sky style
  code exactly as they are.
- New SkyboxSettings field `bakedSky` (String, default ""): name of a sky file `plugins/SkyboxEngine/baked/<name>.yml`.
  When non-empty this registry entry is drawn by the new code path; `skyboxId` is ignored for it.
- Sky files are loaded on enable and on `/skyboxengine reload`. A missing/broken file: log a warning, draw nothing.

## Sky file format (written by the bake tool; never edited by hand)
```yaml
size: 0.86                 # D = getBaseSize() * size (blocks). Every number below that is a length is in units of D.
script: {id: fourth, slice: 0}   # optional; Java SkyScript id + its parameters (map)
layers:
  - id: base
    distance: 1.0          # optional, default 1.0: extra length multiplier for this layer (overlays sit inside: 0.97 ...)
    items:                 # item displays (LEATHER_HORSE_ARMOR stack, item_model set)
      - model: skyboxengine:baked/heaven/base/wall0
        left: [x, y, z, w]          # quaternion
        scale: [x, y, z]            # may be negative: keep the sign
        right: [x, y, z, w]
        translation: [x, y, z]
        tint: false        # optional: when true the script may colour this item (see tints)
    motion: ...            # optional, see below
  - id: tesseract
    distance: 0.9
    lines: 64              # number of text-display lines this layer owns (positions come from the script)
```
Display transformation of an item = translation*D*distance, left, scale*D*distance (component-wise), right.

### motion (optional, one per layer)
`clock` = `{period: <ticks>, amount: <float>, offset: <float>, steps: <int, default 0>}`;
f = frac(T / period) with T = world.getGameTime() mod 24000 (of the player's world);
if steps > 0: f = floor(f * steps) / steps; value = offset + amount * f.
- `kind: turn`, `axis: [x,y,z]` (world axis through the eye): the whole layer turns: for each item
  left' = Q(axis, value) * left and translation' = Q(axis, value) applied to translation.
- `kind: spin`, `axis: [x,y,z]` (model-space axis of each item, after the item's own right rotation is applied
  FIRST to the model): right' = right * Q(axis, value). (Turns each item's picture inside its own plane.)
- `kind: frames`, `models: "<format with one %d>"`, `count: N`: value is ignored; frame = floor(frac(T/period) * N);
  every item of the layer gets item model String.format(models, frame). (Only for single-item layers.)
Updates: every `updateTicks` ticks (top-level config option, default 2) send the new transformation with
interpolation start 0 and duration = updateTicks. If the angle changed by more than 0.6 rad since the last update
(a wrap or a step), send it with duration 0 instead (the shader jumps there too). Frames: update every tick, only
when the frame index changed.

### lines (text displays, driven by the script)
Each line = text display with text " " (one space), background colour ARGB, no shadow, not see-through,
billboard FIXED, brightness override 15/15, view range 1000 (same as the items), interpolation as for motion.
Measured from the 26.1.2 client (DisplayRenderer$TextDisplayRenderer): for text " " the background is the
rectangle x in [-0.05, 0.075], y in [0, 0.25], z = 0 in the display's transformed space, and its FRONT faces +z.
The script gives a line as (unit direction a, unit direction b, width in radians, ARGB). With r = D * distance:
A = a*r, B = b*r, e = B - A, mid = normalize(a + b), W = normalize(cross(mid, e)) * (width * r);
if dot(cross(W, e), -A) < 0 then W = -W (so the front faces the eye at the origin);
N = normalize(cross(W, e)).
Transformation: left = rotation whose columns are (W/|W|, e/|e|, N); scale = (|W| / 0.125, |e| / 0.25, 1);
right = identity; translation = A - (W/|W|) * (|W| / 0.125) * 0.0125.
(Local x 0.0125 is the rectangle's centre, so the line is centred on a->b; local y 0..0.25 runs A..B.)
A line with alpha < 26 (0.1) or zero length is hidden by setting background 0 (the client discards alpha < 0.1).

### tints
`SkyFrame.tint(layerId, rgb)` sets the custom_model_data colours [rgb] on every `tint: true` item of the layer
(the bake tool writes those item definitions with a custom_model_data tint, default white). RGB only: the client
forces tint alpha to opaque.

## Following the player: one root, everything rides it
Spawn one root ITEM_DISPLAY with no item at the eye (pitch 0, yaw 0). Every item and text display of the sky is
spawned at the same place and made a PASSENGER of the root (one WrapperPlayServerSetPassengers). Each tick only
the root is teleported to the eye (teleport interpolation 1). (The old per-display teleport cost one packet per
display per tick; skies now have 12 to 100 displays.) View-distance change: re-send all transformations.

## SkyScript (Java, one class per animated sky that needs code)
```java
public interface SkyScript {
    void tick(SkyFrame f);   // called on the update cadence (updateTicks), main thread
}
// SkyFrame: long T (gameTime mod 24000), double gameTime01 = T / 24000.0, double seconds = gameTime01 * 1200,
//   long dayTime (player's time of day), int show (the "show" value of the existing show tint provider, 0..255),
//   Map<String,Object> params (from script:), and:
//   void line(String layerId, int index, Vector3d a, Vector3d b, double widthRad, int argb)
//   void hideLine(String layerId, int index)
//   void tint(String layerId, int rgb)
//   void visible(String layerId, boolean visible)   // hidden layer = items get an empty item model? -> use
//                                                     // item model "minecraft:air"? NO: set the ItemStack to AIR.
```
Register scripts in a static map id -> factory. First script: `fourth` (below).

### Script `fourth` (exact port of skyboxes/fourth.glsl, the tesseract part)
Params: slice (0..4). Layer id `tesseract`, 64 lines (32 edges x core + halo).
```
fdT = frac(gameTime01 * 24.0); fdA = fdT * 2pi
colours per slice (fdGlow, fdFar):
 0 (0.62,0.36,1.00) (0.96,0.90,1.00); 1 (0.20,0.92,0.95) (0.85,1.00,0.98); 2 (0.30,0.55,1.00) (0.90,0.95,1.00)
 3 (1.00,0.35,0.62) (1.00,0.92,0.95); 4 (1.00,0.78,0.25) (1.00,0.98,0.90)
c1 = cos(fdA), s1 = sin(fdA); fdA2 = fdA*0.5 + slice*0.6283185; c2 = cos(fdA2), s2 = sin(fdA2)
centre = normalize(0.15, 0.55, 1.0); right = normalize(cross((0,1,0), centre)); up = cross(centre, right)
for k in 0..15: P = (k&1 ? 1 : -1, k&2 ? 1 : -1, k&4 ? 1 : -1, k&8 ? 1 : -1)
  P = (P.x*c1 - P.w*s1, P.y, P.z, P.x*s1 + P.w*c1)            // XW
  P = (P.x, P.y, P.z*c2 - P.w*s2, P.z*s2 + P.w*c2)            // ZW
  k4 = 2.2 / (3.2 - P.w); p3 = P.xyz * k4
  V[k] = normalize(centre + (right*p3.x + up*p3.y)*0.36 + centre*p3.z*0.04); W[k] = P.w
edges: for k in 0..15, for bit in {1,2,4,8}: if (k & bit) == 0: j = k | bit -> edge (k, j)  (32 edges)
far = W[k] < 0 && W[j] < 0
core line: width 2/600 rad, colour far ? fdFar*1.3 : fdGlow*0.9 (clamp to 1), alpha 255
halo line: width 2/90 rad, colour same, alpha round(255 * 0.14 * (far ? 1.3 : 0.9)) clamped to >= 26
```
(The shader draws exp(-600 d) + 0.14 exp(-90 d) around each edge; core + halo quads approximate it.)

## Done means
- Builds; `bakedBox` code removed; `bakedSky` drawn from files; motion kinds turn/spin/frames; lines; tints;
  visible; root + passengers; script registry with `fourth`.
- A short comment per class saying WHY.
- Commit (explicit paths) + push. Do not deploy, do not touch anything outside the repo.

## Stacked skies with a palette (ocean, 2026-12-03)
- `palette: {keys: [ticks], colors: ["rrggbb" per key, concatenated, one row per colour], pulses: [...]}`: colours follow
  world time, linear between keys. An item's `tints: [row, ...]` lists the rows its model's tint indices use.
- `window: [from, to]` on a layer: shown only while world time is inside.
- One display can hold many tinted quads (ocean.py `item`): each quad is the face shrunk around the eye, so it lies just
  in front of the one before. Never crop them: the game sorts quads by centre distance.
- `SkyFrame.panel(layer, azimuth, elevation, size, sinks)`: sun/moon pictures (two items: tilted + flat model).
- `stacksim.py` compares such a sky with its shader using the real model files.
