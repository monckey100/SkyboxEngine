"""Baked skies v2: a sky = layers of flat item displays (+ script-driven lines) drawn by vanilla around the eye.
Writes pack assets (textures/models/items under skyboxengine:baked/<sky>/<layer>/...) and the sky file
plugins/SkyboxEngine/baked/<sky>.yml read by SkyboxEngine (see ENGINE_SPEC.md).
Layer kinds: hex-prism faces (the 12 faces of prism6.json, any subset) or panels (one flat quad). Each layer may be
static, client-animated (mcmeta strip), server frames, or move (turn about a world axis / spin in its own plane)."""
import json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
from disp import roty, rotx, light, TILT
from prism import model_pts, quat

HERE = Path(__file__).resolve().parent
JAVA = r'C:/Program Files/Microsoft/jdk-21.0.11.10-hotspot/bin/java'
CP = (HERE.parent / 'linktest' / 'cp.txt').read_text().strip() + ';' + str(HERE)
REL = Path(r'C:/Users/Admin/Desktop/Minecraft Mods/GIT SERVER/DepartedServer-release/server/plugins')
ASSETS = REL / 'DepartedPacks/assets/assets/skyboxengine'
SKYDIR = REL / 'SkyboxEngine/baked'
PRISM = json.load(open(HERE / 'prism6.json'))
SHADERS = Path(r'C:/Users/Admin/Desktop/Minecraft Mods/my items/EQUIPMENT/departedshaders/Departedshaders/departedshaders_PROTECTED/departedbeauty_1_21_9/assets/minecraft/shaders/include')

HEAD = """#version 330
uniform float GameTime; uniform vec2 ScreenSize; uniform vec4 BaseColorU; uniform int SKY;
uniform vec3 P0; uniform vec3 E1; uniform vec3 E2; uniform vec2 RES; uniform float SS;
#define PI 3.14159265359
vec4 baseColor;
out vec4 fragColor;
vec4 applyFog(vec4 c, float m) { return c; }
// Additive glow `add` over a KNOWN base colour, as one alpha-blended texel. The game shows base*(1-a) + c*bright*a
// (bright = the display's vanilla shading) and discards a < 0.1, so: a >= 0.1, and c chosen so the result is
// exactly base + add: c = (add + base*a) / (bright*a), with a large enough that c <= 1.
vec4 addOverCut(vec3 add, float bright, vec3 base, float cut) {
    add = max(add, vec3(0.0));
    if (max(add.r, max(add.g, add.b)) < cut) return vec4(0.0);
    vec3 room = max(vec3(bright) - base, vec3(1e-3));
    float a = clamp(max(0.1, max(add.r / room.r, max(add.g / room.g, add.b / room.b))), 0.1, 1.0);
    return vec4(clamp((add + base * a) / (bright * a), 0.0, 1.0), a);
}
vec4 addOver(vec3 add, float bright, vec3 base) { return addOverCut(add, bright, base, 0.0015); }
"""

def expand(text, seen):
    import re
    def rep(m):
        name = m.group(1).replace('minecraft:', '')
        p = SHADERS / name
        if name in seen or not p.exists(): return '// (import %s skipped)' % name
        seen.add(name)
        return expand(p.read_text(encoding='utf-8'), seen)
    return re.sub(r'#moj_import\s*<([^>]+)>', rep, text)

def frag(common, body):
    """common: GLSL (may #moj_import shader includes); body: statements of `vec4 layerColor(vec3 d, float BRIGHT)`."""
    main = """
vec4 layerColor(vec3 d, float BRIGHT) {
%s
}
void main() {
    baseColor = BaseColorU;
    vec2 uv = gl_FragCoord.xy / SS / RES;
    vec3 p = P0 + uv.x * E1 + (1.0 - uv.y) * E2;   // PNG row 0 = texture v 0
    fragColor = layerColor(normalize(p), BRIGHT_U);
}
""" % body
    return HEAD + 'uniform float BRIGHT_U;\n' + expand(common, set()) + main

# ----------------------------------------------------------------------------------------------------------- geometry
def face_model(tilt):
    """model corners after the item renderer's own transform: q0 (tex 0,0), e1 (tex u), e2 (tex v), true normal"""
    return model_pts(tilt)

def decompose(A):
    U, sv, Vt = np.linalg.svd(A)
    if np.linalg.det(U) < 0: U[:, 2] *= -1; sv[2] *= -1
    if np.linalg.det(Vt) < 0: Vt[2, :] *= -1; sv[2] *= -1
    assert np.allclose(U @ np.diag(sv) @ Vt, A, atol=1e-9)
    return quat(U), [float(v) for v in sv], quat(Vt)

def flat_panel(P0, P1, P2):
    """A flat (tilt 0) model face onto the parallelogram P0 (tex 0,0), P1 (tex u end), P2 (tex v end), front toward
    the eye. Spinning it about model +y (right * Q) turns the picture inside the panel and keeps the lighting normal,
    which vanilla takes from the model's UP direction. Returns L, S, R, T, brightness, spin sign
    (+1: positive model spin = right-handed turn about the panel normal that points at the eye)."""
    q0, e1, e2, n = face_model(0)
    t1, t2 = P1 - P0, P2 - P0
    nn = np.cross(t1, t2); nn /= np.linalg.norm(nn)
    scale_n = np.linalg.norm(t1) / np.linalg.norm(e1)
    for s in (1.0, -1.0):
        A = np.column_stack([t1, t2, s * nn * scale_n]) @ np.linalg.inv(np.column_stack([e1, e2, n]))
        front = np.linalg.det(A) * (np.linalg.inv(A).T @ n)
        centre = P0 + (t1 + t2) / 2
        if front @ (-centre) > 0: break
    else: raise ValueError('panel cannot face the eye')
    T = P0 - A @ q0
    ln = np.linalg.inv(A).T @ np.array([0, 1.0, 0])
    L, S, R = decompose(A)
    # spin sense in the world, seen from the eye
    Q = roty(0.01)
    a0 = A @ e1; a1 = A @ (Q @ e1)
    toward_eye = -(P0 + (t1 + t2) / 2); toward_eye /= np.linalg.norm(toward_eye)
    sign = 1 if np.cross(a0, a1) @ toward_eye > 0 else -1
    return dict(left=L, scale=S, right=R, translation=[float(v) for v in T], brightness=light(ln), spin_sign=sign,
                P0=P0.tolist(), P1=P1.tolist(), P2=P2.tolist(), parent='cap')

def prism_faces(names=None):
    out = []
    for f in PRISM:
        if names is not None and f['name'] not in names: continue
        out.append(dict(name=f['name'], left=f['left'], scale=f['scale'], right=f['right'], translation=f['translation'],
                        brightness=1.0, P0=f['P0'], P1=f['P1'], P2=f['P2'],
                        parent='wall' if f['name'].startswith('wall') else 'cap'))
    return out

def crop_item(it, u0, u1, v0, v1):
    """the same face cut to the texture window [u0,u1) x [v0,v1): new corners and a re-solved transformation"""
    from prism import solve
    P0, P1, P2 = (np.array(it[k], float) for k in ('P0', 'P1', 'P2'))
    E1, E2 = P1 - P0, P2 - P0
    Q0 = P0 + u0 * E1 + v0 * E2; Q1 = Q0 + (u1 - u0) * E1; Q2 = Q0 + (v1 - v0) * E2
    if it['parent'] == 'wall':
        mid = (P0 + P1) / 2; inward = -np.array([mid[0], 0, mid[2]]); inward /= np.linalg.norm(inward); tilt = TILT
    elif 'spin_sign' in it:
        out = flat_panel(Q0, Q1, Q2); out['name'] = it['name']; return out
    else:
        inward = np.array([0, -1.0 if P0[1] > 0 else 1.0, 0]); tilt = 0
    A, T, U, sv, Vt = solve(Q0, Q1, Q2, tilt, inward)
    from prism import quat
    return dict(it, left=quat(U), scale=[float(v) for v in sv], right=quat(Vt), translation=[float(v) for v in T],
                P0=Q0.tolist(), P1=Q1.tolist(), P2=Q2.tolist())

# ------------------------------------------------------------------------------------------------------------ render
def render(glsl, items, res, t0, dt, frames, out, ss=2, base=(1, 1, 1, 1), sky=0):
    """items: dicts with P0/P1/P2/name/brightness; res(name) -> (W, H). Writes out/<name>/fNNNN.png (RGBA)."""
    out = Path(out); shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    groups = {}
    for it in items: groups.setdefault(round(it['brightness'], 6), []).append(it)
    for b, its in groups.items():
        g = out / ('_frag_%d.glsl' % int(b * 1e6)); g.write_text(glsl.replace('BRIGHT_U;', 'BRIGHT_U = %.6f;' % b).replace('uniform float BRIGHT_U = ', 'const float BRIGHT_U = '), encoding='utf-8')
        jobs = out / ('_jobs_%d.txt' % int(b * 1e6))
        with open(jobs, 'w') as o:
            for it in its:
                P0, P1, P2 = (np.array(it[k]) for k in ('P0', 'P1', 'P2'))
                W, H = res(it)
                o.write(' '.join([it['name'], str(W), str(H)] + ['%.9f' % x for x in list(P0) + list(P1 - P0) + list(P2 - P0)]) + '\n')
        r = subprocess.run([JAVA, '-cp', CP, 'SkyRender', str(g), str(jobs), str(out), str(sky), str(ss), repr(t0), repr(dt), str(frames)]
                           + [str(x) for x in base], capture_output=True, text=True)
        if r.returncode != 0: raise SystemExit(r.stdout + r.stderr)

# ------------------------------------------------------------------------------------------------------------ assets
PARENTS = {
    'wall': {"elements": [{"from": [0, 8, 0], "to": [16, 8, 16], "rotation": {"angle": TILT, "axis": "x", "origin": [8, 8, 8]},
                           "faces": {"up": {"uv": [0, 0, 16, 16], "texture": "#0"}}}]},
    'cap': {"elements": [{"from": [0, 8, 0], "to": [16, 8, 16], "faces": {"up": {"uv": [0, 0, 16, 16], "texture": "#0"}}}]},
}
def write_parents():
    d = ASSETS / 'models/item/baked'; d.mkdir(parents=True, exist_ok=True)
    for k, m in PARENTS.items():
        (d / ('_%s.json' % k)).write_text(json.dumps(m))
        mt = json.loads(json.dumps(m)); mt['elements'][0]['faces']['up']['tintindex'] = 0
        (d / ('_%s_t.json' % k)).write_text(json.dumps(mt))

def own_pack(name):
    """Skies with their own pack (sent only where they are used) are written to DepartedPacks/<name>; returns core's folder."""
    global ASSETS
    core, ASSETS = ASSETS, REL / ('DepartedPacks/%s/assets/skyboxengine' % name)
    return core

def stand_ins(core, name):
    """Core has empty stand-ins for such a sky's items, so nothing shows while its pack loads."""
    for f in (ASSETS / 'items/baked' / name).rglob('*.json'):
        g = core / f.relative_to(ASSETS); g.parent.mkdir(parents=True, exist_ok=True)
        g.write_text('{"model":{"type":"minecraft:empty"}}')
    write_parents()

def lift(im):
    """the game drops pixels under 10 percent: faint light over a dark sky keeps its strength at 10 percent with a darker colour"""
    if im.mode != 'RGBA': return im
    p = np.array(im).astype(float); a = p[..., 3]; m = (a > 0) & (a < 26); light = p[..., :3].max(-1) * a / 255 >= .6
    p[..., :3][m] *= (a[m] / 26)[:, None]; p[..., 3] = np.where(m, np.where(light, 26, 0), np.where((a > 244) & (a < 255), 244, a))
    return Image.fromarray(np.round(p).astype(np.uint8), 'RGBA')

def asset(sky, layer, name, png, parent, tint=False, mcmeta=None, frame=None):
    """One item: texture + model + item definition. Returns the item model id."""
    rel = '%s/%s/%s' % (sky, layer, name) + ('/f%02d' % frame if frame is not None else '')
    tex = ASSETS / 'textures/item/baked' / (rel + '.png'); tex.parent.mkdir(parents=True, exist_ok=True)
    lift(png).save(tex, optimize=True)
    if mcmeta: (tex.parent / (tex.name + '.mcmeta')).write_text(json.dumps(mcmeta))
    mod = ASSETS / 'models/item/baked' / (rel + '.json'); mod.parent.mkdir(parents=True, exist_ok=True)
    tid = 'skyboxengine:item/baked/' + rel
    mod.write_text(json.dumps({"parent": 'skyboxengine:item/baked/_%s%s' % (parent, '_t' if tint else ''),
                               "textures": {"0": tid, "particle": tid}}))
    itm = ASSETS / 'items/baked' / (rel + '.json'); itm.parent.mkdir(parents=True, exist_ok=True)
    model = {"type": "minecraft:model", "model": tid}
    if tint: model["tints"] = [{"type": "minecraft:custom_model_data", "default": 16777215}]
    itm.write_text(json.dumps({"model": model}))
    return 'skyboxengine:baked/' + rel

def depth_steps(layers, step=.004):
    """1.21.11 draws see-through pieces by how far their centres are and lets them block what is behind: pieces lying on
    each other in one wall get depth steps in that same order"""
    out = []
    for l in layers:
        by = {}
        for n, i in enumerate(l.get('items') or []): by.setdefault(i['model'].split('/')[-1], []).append(n)
        items = list(l.get('items') or [])
        for ns in by.values():
            for k, n in enumerate(sorted(ns, key=lambda n: -np.linalg.norm(items[n]['translation']))):
                if k: items[n] = {**items[n], **{f: [round(float(v) * (1 - step * k), 6) for v in items[n][f]] for f in ('scale', 'translation')}}
        out.append({**l, 'items': items} if items else l)
    return out

class Sky:
    def __init__(self, name, size=0.86, script=None):
        self.name, self.size, self.script, self.layers = name, size, script, []
        for sub in ('textures/item/baked', 'models/item/baked', 'items/baked'):
            shutil.rmtree(ASSETS / sub / name, ignore_errors=True)
        write_parents()
        self.work = HERE / 'work' / name; shutil.rmtree(self.work, ignore_errors=True); self.work.mkdir(parents=True)
        self.sizes = {}; self.px = {}

    def layer(self, lid, glsl, items, res, t0=0.0, distance=1.0, motion=None, anim=None, frames=None, tint=False,
              opaque=False, ss=2, sky=0, crop=True, tiles=1):
        """anim: client animation {count, frametime, dt (GameTime per frame), interpolate};
        frames: server frames {count, period, dt}; motion: {kind, axis, clock{period, amount, offset, steps}}."""
        n = (anim or frames or {}).get('count', 1); dt = (anim or frames or {}).get('dt', 0.0)
        if motion and motion['kind'] == 'spin': crop = False      # a spinning panel turns about its own centre
        out = self.work / lid
        render(glsl, items, res, t0, dt, n, out, ss=ss, sky=sky)
        entries = []; total = 0
        work_items = []
        for it in items:
            imgs = [Image.open(out / it['name'] / ('f%04d.png' % k)).convert('RGBA') for k in range(n)]
            if opaque:
                work_items.append((it, [im.convert('RGB') for im in imgs])); continue
            if max(np.asarray(im)[..., 3].max() for im in imgs) == 0: continue     # nothing on this face
            if not crop:
                work_items.append((it, imgs)); continue
            # keep only the parts of the face that show something (tiles x tiles windows, each cropped)
            al = np.max([np.asarray(im)[..., 3] for im in imgs], 0) > 0
            W_, H_ = imgs[0].size
            for ti in range(tiles):
                for tj in range(tiles):
                    wx0, wx1, wy0, wy1 = tj * W_ // tiles, (tj + 1) * W_ // tiles, ti * H_ // tiles, (ti + 1) * H_ // tiles
                    sub = al[wy0:wy1, wx0:wx1]
                    if not sub.any(): continue
                    ys, xs = np.where(sub)
                    x0, x1, y0, y1 = wx0 + xs.min(), wx0 + xs.max() + 1, wy0 + ys.min(), wy0 + ys.max() + 1
                    name = it['name'] + ('_%d%d' % (ti, tj) if tiles > 1 else '')
                    if (x1 - x0) * (y1 - y0) < 0.9 * W_ * H_:
                        c = dict(crop_item(it, x0 / W_, x1 / W_, y0 / H_, y1 / H_), name=name)
                        work_items.append((c, [im.crop((x0, y0, x1, y1)) for im in imgs]))
                    else:
                        work_items.append((dict(it, name=name), imgs))
        for it, imgs in work_items:
            e = {k: it[k] for k in ('left', 'scale', 'right', 'translation')}
            W_, H_ = imgs[0].size
            a_, r_ = self.px.get(lid, (0, 0)); self.px[lid] = (a_ + W_ * H_ * (len(imgs) if frames else 1), r_ + (W_ * H_ * len(imgs) if anim else 0))
            if anim:
                W, H = imgs[0].size
                strip = Image.new(imgs[0].mode, (W, H * n))
                for k, im in enumerate(imgs): strip.paste(im, (0, H * k))
                if anim.get('bits'):                 # fewer colour bits: the strip compresses much better
                    a = np.asarray(strip).copy(); q = 8 - anim['bits']
                    a[..., :3] = (a[..., :3] >> q << q) | (a[..., :3] >> (8 - q) if q else 0)
                    strip = Image.fromarray(a, strip.mode)
                # frame size is explicit: without it the client cuts the strip into SQUARE frames
                mc = {"animation": {"frametime": anim['frametime'], "interpolate": anim.get('interpolate', True), "width": W, "height": H}}
                e['model'] = asset(self.name, lid, it['name'], strip, it['parent'], tint, mc)
            elif frames:
                fids = [asset(self.name, lid, it['name'], im, it['parent'], tint, frame=k) for k, im in enumerate(imgs)]
                e['frames'] = fids[0][:-2] + '%02d'
                e['model'] = fids[0]
            else:
                e['model'] = asset(self.name, lid, it['name'], imgs[0], it['parent'], tint)
            if tint: e['tint'] = True
            entries.append(e)
        for p in (ASSETS / 'textures/item/baked' / self.name / lid).rglob('*.png'): total += p.stat().st_size
        self.sizes[lid] = total
        L = {'id': lid, 'distance': distance, 'items': entries}
        if motion: L['motion'] = motion
        if frames: L['motion'] = {'kind': 'frames', 'count': n, 'clock': {'period': frames['period'], 'amount': 0, 'offset': 0}}
        self.layers.append(L)
        return L

    def lines(self, lid, count, distance):
        self.layers.append({'id': lid, 'distance': distance, 'lines': count})

    def write(self, name=None, layers=None, script='same'):
        """one sky file; name/layers/script default to this sky's own (several files may share one asset set)"""
        SKYDIR.mkdir(parents=True, exist_ok=True)
        doc = {'size': self.size}
        sc = self.script if script == 'same' else script
        if sc: doc['script'] = sc
        doc['layers'] = depth_steps(self.layers if layers is None else layers)
        import yaml
        (SKYDIR / ((name or self.name) + '.yml')).write_text('# generated by the sky bake tool (scratch skybake/sky2.py); do not edit\n'
                                                   + yaml.safe_dump(doc, sort_keys=False, default_flow_style=None, width=200))
        if name is None or name == self.name or not getattr(self, '_reported', False):
            self._reported = True
            tot = sum(self.sizes.values())
            atlas = sum(a for a, r in self.px.values()) / 1e6; ram = sum(r for a, r in self.px.values()) / 1e6
            print('%s: %s, total %.2f MB, atlas %.2f Mpx, animation frames %.2f Mpx' % (self.name,
                  ', '.join('%s %.2f MB' % (k, v / 1e6) for k, v in self.sizes.items()), tot / 1e6, atlas, ram))
