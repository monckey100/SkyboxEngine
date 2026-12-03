"""Bakes the ocean sky (Lumbridge) with its full day cycle. Per face one solid item and one item holding a stack of
see-through tinted quads; colours come from the palette (oceanpal.py), clouds and waves are looping client videos."""
import json, shutil, hashlib, sys
import numpy as np, yaml
from PIL import Image
import sky2, oceanpal as op
from disp import qmat, roty, rotx
from drum import drum
from prism import model_pts
import stack
from stack import dirs, dither, img, texture, item, grid, halfwall, OUT, ID, rng
NAME = stack.NAME = 'ocean'; FLOOR = 26 / 255; NIGHT = (12100, 23900)
W_ = op.WORK; W_.mkdir(parents=True, exist_ok=True)

S, Wd = op.data(); sn, sc, _ = op.fit_sky(S); wn, wc, _, shade = op.fit_water(Wd); hi, lo, _, _ = op.water_ref(Wd)
el_rows = op.grid(op.WW, op.WH, -1)[1][:, 0]                      # elevation of the reference rows (0 side last)
names = ['s' + n for n in sn] + ['w' + n for n in wn] + ['gal', 'star0', 'star1', 'moon'] + ['glow%d' % j for j in range(1, 8)] + ['cloud_' + f['name'] + s for f in drum(12, .5) for s in (['_u'] if f['name'][:4] == 'wall' else [''] if f['name'][:4] == 'ceil' else [])]
COL = np.zeros((op.N, len(names), 3)); COL[:, :len(sn)] = sc; COL[:, len(sn):len(sn) + len(wn)] = wc
ID.update({n: i for i, n in enumerate(names)})

# ---------------------------------------------------------------------------------------------------- shader pictures
def shots(glsl_body, its, res, frames=1, tag='x', ss=2, extra='', ph=None, dt=0.0, t0=.25):
    return None
CL, CT = 20, 40                                                     # cloud frames, ticks each
def cloud_glsl():
    t = op.shader(None, wave=False); a = "float density = ocFbm(cloudUV * 0.8);"; assert t.count(a) == 1
    P = CL * CT / 24000 * 200
    t = t.replace(a, """float lp = BaseColorU.r; vec2 vel = vec2(0.3, 0.1) * %.6f;
    vec2 c0 = dir.xz * t; float w1 = 1.0 - lp, w2 = lp;
    float density = 0.47 + (w1 * (ocFbm((c0 + vel * lp) * 0.8) - 0.47) + w2 * (ocFbm((c0 + vel * (lp - 1.0)) * 0.8) - 0.47)) / sqrt(w1 * w1 + w2 * w2);""" % P)
    t = t.replace("density *= 1.0 - smoothstep(0.95, 0.999, sunProximity);", "")
    m = "skyMain(normalize(p));"; assert t.count(m) == 1
    # alpha of a white-ish cloud over the noon sky: how far it moves the sky toward full cloud colour
    return t.replace(m, """vec3 d = normalize(p); vec3 sun = vec3(0.0, 0.8, 0.6); vec3 b = getAtmosphereOcean(d, sun); vec3 c = getOceanClouds(d, sun);
    float den = c.r / max(0.6 + 0.4 * pow(max(dot(d, sun), 0.0), 3.0), 0.01);
    float lo = aces_tonemapOcean(b * 2.0).r, hi = aces_tonemapOcean((b + vec3(0.75)) * 2.0).r, me = aces_tonemapOcean((b + vec3(0.75) * den) * 2.0).r;
    fragColor = vec4(vec3(clamp((me - lo) / max(hi - lo, 0.02), 0.0, 1.0)), 1.0);""")
def render(g, its, res, phases, tag, ss=2, t0=.25):
    out = []
    for k, ph in enumerate(phases):
        j = ''.join(' '.join([it['name'], str(res(it)[0]), str(res(it)[1])] + ['%.9f' % x for x in list(it['P0']) + list(np.subtract(it['P1'], it['P0'])) + list(np.subtract(it['P2'], it['P0']))]) + '\n' for it in its)
        op.run(g, None, 0, 0, t0, 0.0, 1, ph, ss, jobs=j)
        out.append({it['name']: np.asarray(Image.open(W_ / it['name'] / 'f0000.png').convert('RGB')).astype(float) for it in its})
    return out
V = 26 / 255                                     # the thinnest the game still draws; every cloud / wave texel is at least this, the grid behind corrects for it
def veil(a): return 1 - (1 - a) * (1 - V)
def skyw(az, el, cloud):
    w = {'s' + n: float(x[0, 0]) for n, x in op.masks(np.full((1, 1), az), np.full((1, 1), max(el, 0.0)), op.SEL)}
    return w if not cloud else {**{k: v / (1 - V) for k, v in w.items()}, cloud: -V / (1 - V)}
def seaw(az, el):
    w = {'w' + n: float(x[0, 0]) / (1 - V) for n, x in op.masks(np.full((1, 1), az), np.full((1, 1), max(-el, 0.0)), op.WEL, True)}
    return {**w, 'wdark': -V / (1 - V)}
HR = np.cos(np.radians(15)); UPV = [0] + [1 - HR * np.tan(np.radians(e)) for e in (42, 38, 34.5, 31, 27.5, 24, 22, 20, 18, 16.5, 13, 11, 9, 7, 5.7, 4.4, 3.2, 2.6, 2.1, 1.6, 1.1, .85, .6, .4, .2, 0)]
DOWNV = [HR * np.tan(np.radians(e)) for e in (0, .35, .7, 1.3, 2, 3, 4, 5, 7, 9, 11, 15, 19, 24, 34)] + [1]
def main():
    for d in OUT.values(): shutil.rmtree(d / NAME, ignore_errors=True)
    faces = drum(12, .5); walls = [f for f in faces if f['name'][:4] == 'wall']; ceil = [f for f in faces if f['name'][:4] == 'ceil']; floor = [f for f in faces if f['name'][:4] == 'floo']
    up = [halfwall(f, 0) for f in walls] + ceil; down = [halfwall(f, 1) for f in walls]
    # clouds
    g = W_ / 'c.glsl'; g.write_text(cloud_glsl(), encoding='utf-8')
    cl = render(g, up, lambda it: (128, 128), np.arange(CL) / CL, 'cloud'); print('clouds rendered')
    clouds = {}
    for it in up:
        a = np.concatenate([c[it['name']][..., 0] for c in cl], 0) / 255; a = np.round(a * 127) / 127
        if a.max() > .03: clouds[it['name']] = texture(img(veil(a)), {"frametime": CT, "interpolate": True, "width": 128, "height": 128}, 'cloud')
    # waves: 4 different walls repeated 3 times, cross-faded over the last 12 degrees so the seams are invisible
    WF, WT = 50, 4; g.write_text(op.shader(None), encoding='utf-8'); need = down[:5]
    vid = render(g, need, lambda it: (256, 256), np.arange(WF) / WF, 'wave'); print('waves rendered')
    az, el = dirs(*(down[0][k] for k in ('P0', 'P1', 'P2')), 256, 256); order = np.argsort(el_rows)
    H = lambda e: np.interp(-e, el_rows[order], hi[order])
    waves = []
    for w in range(4):
        fr = []
        for v in vid:
            D = op.dark_of(v[down[w]['name']].mean(-1), H(el), 0)
            if w == 0:                                              # wall0 starts where wall4 of the pattern would: fade into it
                E = op.dark_of(v[down[4]['name']].mean(-1), H(el), 0); ang = np.degrees(np.angle(np.exp(1j * (az - az.min())))); q = np.clip(ang / 12, 0, 1)
                m = (D + E).mean(1, keepdims=True) / 2; D = np.clip(m + (q * (D - m) + (1 - q) * (E - m)) / np.sqrt(q * q + (1 - q) ** 2), 0, 1)
            fr.append(D)
        a = np.concatenate(fr); a = veil(np.round(a * 24) / 24)
        waves.append(texture(img(a), {"frametime": WT, "interpolate": True, "width": 256, "height": 256}, 'wave'))
    FF, FT = 12, 17; fv = render(g, floor, lambda it: (128, 128), np.arange(FF) / FF, 'fl'); fwave = {}
    for it in floor:
        e = dirs(it['P0'], it['P1'], it['P2'], 128, 128)[1]
        a = veil(np.round(np.concatenate([op.dark_of(v[it['name']].mean(-1), H(e), 0) for v in fv]) * 24) / 24)
        fwave[it['name']] = texture(img(a), {"frametime": FT, "interpolate": True, "width": 128, "height": 128}, 'wave')
    # night: galaxy in two colours, stars in two twinkle groups
    night = {}; g.write_text(nightglsl(), encoding='utf-8')
    nr = render(g, up, lambda it: (384, 384), [0.0, .1, .2], 'night', ss=3, t0=.75)
    items_base, items_stack, items_night = [], [], []
    for it in faces:
        nm = it['name']; wall = nm[:4] == 'wall'; parts = []
        if wall: parts = [(halfwall(it, 0), 0, .5, 1), (halfwall(it, 1), .5, 1, -1)]
        else: parts = [(it, 0, 1, 1 if nm[:4] == 'ceil' else -1)]
        st = []; ni = []
        for k, (pt, v0, v1, sign) in enumerate(parts):
            cl_ = 'cloud_' + pt['name'] if pt['name'] in clouds else None
            if wall: us = np.linspace(0, 1, 13 if sign < 0 and nm in ('wall5', 'wall11') else 9); vs = UPV if sign > 0 else DOWNV; res = (256, 512)
            else: us = vs = np.linspace(0, 1, 6 if sign > 0 else 4); res = (192, 192)
            items_base.append(grid(pt, us, vs, res, (lambda a, e, c=cl_: skyw(a, e, c)) if sign > 0 else seaw, 'base_%s_%d' % (nm, k), (v0, v1)))
            if sign > 0 and pt['name'] in clouds: st.append((clouds[pt['name']], 'cloud_' + pt['name'], v0, v1))
            if sign < 0 and wall: st.append((waves[int(nm[4:]) % 4], 'wdark', v0, v1))
            if sign < 0 and not wall: st.append((fwave[nm], 'wdark', v0, v1))
            if sign > 0:
                for k, part in enumerate(nightmasks(nr, pt['name'])):
                    part, rgb = part if isinstance(part, tuple) else (part, None)
                    if (part > 0).any(): ni.append((texture(img(part, rgb), None, 'n'), ('gal', 'star0', 'star1')[k], v0, v1))
        if st: items_stack.append(item(dict(it, base=1), nm, st))
        if ni: items_night.append(item(dict(it, base=22), 'night_' + nm, ni))
    panels()
    palette_rest(); write(items_base, items_stack, items_night)

def nightglsl():
    t = op.shader(None, wave=False); m = "skyMain(normalize(p));"
    return t.replace(m, """vec3 d = normalize(p); vec2 b = vec2(atan(d.x, d.z), asin(clamp(d.y, -1.0, 1.0)));
    vec3 base = vec3(0.005, 0.007, 0.02) * (1.0 + 0.5 * d.y) + vec3(0.15, 0.08, 0.04) * exp(-d.y * 8.0) * 0.06; vec3 B = aces_tonemapOcean(base * 2.0);
    if (BaseColorU.r < 0.05) fragColor = vec4(aces_tonemapOcean((base + getGalaxy(d)) * 2.0) - B, 1.0);
    else { float s = getStars(d, b); float grp = step(0.5, starHash(floor(b * 30.0))); vec3 T = aces_tonemapOcean((base + getStarColor(b) * s * 0.74) * 2.0) - B;
      fragColor = vec4(T * (BaseColorU.r < 0.15 ? grp : 1.0 - grp), 1.0); }""")
def nightmasks(nr, name):
    G = nr[0][name]; G = G.reshape(128, 3, 128, 3, 3).mean((1, 3)) / 255; out = []
    B = np.array([11, 15, 33]) / 255; a = np.maximum((G / (1 - B)).max(-1), FLOOR)      # exact glow over the night sky
    a = np.ceil(a * 255) / 255; out.append((a, np.clip((G + B * a[..., None]) / a[..., None], 0, 1)))
    for k in (1, 2):
        s = nr[k][name].max(-1) / 255 / .9; out.append(np.where(s < .05, 0, np.clip(s, .1025, 1)))
    return out

def panels():
    n = 256; a = np.radians(44) / 2; g = (np.arange(n) + .5) / n * 2 - 1; X, Y = np.meshgrid(g, g); r = np.arctan(np.hypot(X, Y) * np.tan(a))
    f = lambda v: np.clip(v * (2.51 * v + .03) / (v * (2.43 * v + .59) + .14), 0, 1) ** (1 / 2.2)
    s = np.cos(np.minimum(r, 1.5)) ** 720 * 210; b = .25; al = (aces(2 * (b + s)) - aces(2 * b)) / (aces(2e3) - aces(2 * b))
    al = np.where(r > a * .98, 0, al); pic = {'sun': (img(np.where(al < .1025, 0, al)), 'white')}
    # below that the glow fades in seven colours between the sky's and white, so no edge shows where the game cuts it off
    nz = np.tile(stack.bluenoise(), (4, 4)); lv = np.where((al < .1025) & (r <= a * .98), np.floor(al / .1025 * 8 + nz), 0)
    ring = [(texture(img(np.where(lv == q, .1025, 0)), None, 'glow'), 'glow%d' % min(q, 7), 0, 1) for q in range(1, 9)]
    W_.mkdir(exist_ok=True); gl = W_ / 'm.glsl'; t = op.shader(None, wave=False); h = np.tan(np.radians(2.5))
    t = t.replace("skyMain(normalize(p));", "vec3 d = normalize(vec3((uv.x * 2.0 - 1.0) * %.6f, (1.0 - uv.y * 2.0) * -%.6f, 1.0)); fragColor = vec4(aces_tonemapOcean(getMoon(d, vec3(0.0, 0.0, -1.0)) * 2.0), 1.0);" % (h, h)).replace("moonDir.y = max(moonDir.y, 0.05);", "")
    gl.write_text(t, encoding='utf-8'); M = op.run(gl, 'moon', 128, 128, .75, 0, 1, 0, 3)[0] / 255.
    al = M.max(-1); al = np.clip(al / .85, 0, 1); rgb = M / np.maximum(M.max(-1, keepdims=True), .02) * np.where(al < 1, 1, M.max(-1) / 1.0)[..., None]
    pic['moon'] = (img(np.where(al < .03, 0, np.maximum(al, .1025)), np.clip(rgb, 0, 1)), 'moon')
    for k, (im, c) in pic.items():
        t = texture(im, None, k); ID.setdefault('white', len(names))
        for j, par in enumerate(('wall', 'cap')):
            f = dict(left=[0, 0, 0, 1.0], scale=[1.0, 1, 1], right=[0, 0, 0, 1.0], translation=[0, 0, 1.0], parent=par)
            PAN.setdefault(k, []).append(item(f, '%s_%s' % (k, par), [(t, c, 0, 1)] + (ring if k == 'sun' else [])))
PAN = {}
def aces(v):
    m1 = np.array([[.59719, .35458, .04823], [.076, .90834, .01566], [.0284, .13383, .83777]]); m2 = np.array([[1.60475, -.53108, -.07367], [-.10208, 1.10813, -.00605], [-.00327, -.07276, 1.07602]])
    x = m1.sum(1) * np.asarray(v)[..., None]; a = x * (x + .0245786) - .000090537; b = x * (.983729 * x + .432951) + .238081
    return (np.clip((a / b) @ m2.T, 0, 1) ** (1 / 2.2))[..., 0]
def palette_rest():
    global COL
    T = np.arange(op.N) * 25; a = 2 * np.pi * T / 24000; sy = np.sin(a); sm = lambda e0, e1, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - e0) / (e1 - e0), 0, 1))
    nf = 1 - sm(-.15, .1, sy); day = sm(-.1, .15, sy)
    bg = COL[:, ID['s45N']:ID['s45N'] + 3].mean(1); low = COL[:, ID['s24N']:ID['s24N'] + 3].mean(1)
    lin = lambda c: (c / 255) ** 2.2
    full = {'star0': (235, 235, 240), 'star1': (240, 238, 232)}
    nl = nf * np.clip((((T - 12100) % 24000) / 75), 0, 1) * np.clip((((23900 - T) % 24000) / 75), 0, 1)      # fades in and out at the window's ends
    # what the light adds up to over the sky of the moment, solved for the tint of a bright galaxy texel / a star
    add = lambda light, al: np.clip((tone(invtone(bg) + nl[:, None] * np.array(light)) - bg * (1 - al)) / al, 0, 255)
    end = tone(np.array([[.005, .007, .02]]) + np.array([.20, .21, .33]))[0]
    g = (tone(invtone(bg) + nl[:, None] * np.array([.20, .21, .33])) - bg * .45) / .55; gn = (end - tone(np.array([[.005, .007, .02]]))[0] * .45) / .55
    COL[:, ID['gal']] = np.clip(g / gn * 255 * (1 - .1 * (1 - nf[:, None])), 0, 255)
    for k, c in full.items(): COL[:, ID[k]] = add([1.1, 1.1, 1.15], 1.0)
    mix = np.array([[1, .98, .95]]) * .75 * day[:, None] + np.array([[.55, .45, .65]]) * (1 - day[:, None])
    sun = np.stack([0 * a, np.sin(a), -np.cos(a)], 1); rows = []
    for f in drum(12, .5):
        wall = f['name'][:4] == 'wall'
        if f['name'][:4] == 'floo': continue
        az, el = dirs(f['P0'], f['P1'], f['P2'], 1, 1); el = np.full((1, 1), 18.0) if wall else el; rd = np.radians(el[0, 0])
        w = np.array([float(x[0, 0]) for x in op.effective(op.alphas([q for _, q in op.masks(az, el, op.SEL)]))])
        here = np.einsum('k,tkc->tc', w, COL[:, :len(w)]); d = np.array([np.sin(az[0, 0]) * np.cos(rd), np.sin(rd), np.cos(az[0, 0]) * np.cos(rd)])
        lit = np.where(day > 0, (.6 + .4 * np.maximum(sun @ d, 0) ** 3) / .75, 1); k = mix * (1 + (lit - 1) * day)[:, None]
        rows.append(ID['cloud_' + f['name'] + ('_u' if wall else '')]); COL[:, rows[-1]] = np.clip(tone(invtone(here) + k * np.maximum(day, .1)[:, None]), 0, 255)
    here = np.where((T < 18000)[:, None], COL[:, ID['s3.2N']], COL[:, ID['s3.2S']])
    su = np.stack([0 * a, np.sin(a), -np.cos(a)], 1); e_ = np.degrees(np.arcsin(np.clip(su[:, 1], 0, 1))); z_ = np.arctan2(su[:, 0], su[:, 2]) % (2 * np.pi)
    sw = op.masks(z_[:, None], np.clip(e_, 5, 90)[:, None], op.SEL); at = sum(w * COL[:, ID['s' + n]] for n, w in sw)
    for j in range(1, 8): COL[:, ID['glow%d' % j]] = at + (255 - at) * j / 8
    COL[:, ID['moon']] = np.clip(tone(invtone(here) + 2.2 * nf[:, None]), 0, 255)
    COL[:, rows] = .5 * COL[:, rows] + .5 * COL[:, rows].mean(1, keepdims=True)                # neighbouring faces stay close: no seams in a cloud
    COL = np.concatenate([COL, np.full((op.N, 1, 3), 255.0)], 1)
G_ = np.concatenate([[0], np.geomspace(1e-4, 20, 4000)])
def tone(c):
    m1 = np.array([[.59719, .35458, .04823], [.076, .90834, .01566], [.0284, .13383, .83777]]); m2 = np.array([[1.60475, -.53108, -.07367], [-.10208, 1.10813, -.00605], [-.00327, -.07276, 1.07602]])
    x = np.asarray(c) * 2 @ m1.T; a = x * (x + .0245786) - .000090537; b = x * (.983729 * x + .432951) + .238081
    return np.clip((a / b) @ m2.T, 0, 1) ** (1 / 2.2) * 255
def invtone(v):                                                     # Newton-free inverse, good enough for the sky colour under a cloud
    x = np.full(v.shape, .1)
    for _ in range(60): x = np.clip(x * ((np.asarray(v) + 1) / (tone(x) + 1)) ** 1.5, 1e-5, 20)
    return x
def write(b, s, n):
    keep = [0]; K = COL                                             # keys only where a straight line would be 1.5 off
    i = 0
    while i < op.N:
        j = i + 1
        while j < op.N and j - i < 40:
            q = np.arange(i, j + 2); c = K[q % op.N]; f = np.linspace(0, 1, len(q))[:, None, None]
            if np.abs(c - (c[0] * (1 - f) + c[-1] * f)).max() > 1.5: break
            j += 1
        i = j
        if i < op.N: keep.append(i)
    # the night layer covers the whole sky at 10 percent: the colours under it are corrected while it shows
    ticks = sorted(set([k * 25 for k in keep] + [NIGHT[0] - 1, NIGHT[0], NIGHT[1] - 1, NIGHT[1]])); raw = np.stack([K[int(t // 25)] * (1 - t % 25 / 25) + K[int(t // 25 + 1) % op.N] * (t % 25 / 25) for t in ticks])
    under = [i for n_, i in ID.items() if n_ in ['s' + q for q in sn] or n_.startswith('cloud_')]
    for i, t in enumerate(ticks):
        if t >= NIGHT[0] and t < NIGHT[1]: raw[i, under] = (raw[i, under] - FLOOR * raw[i, ID['gal']] * np.array([11, 15, 33]) / 255) / (1 - FLOOR)
    K = raw; keep = range(len(ticks))
    cols = [''.join('%02x%02x%02x' % tuple(int(v) for v in np.clip(np.round(K[k, c]), 0, 255)) for k in keep) for c in range(K.shape[1])]
    own = len(cols); [stack.resolved(x, own) for x in (b, s, n, PAN['sun'], PAN['moon'])]
    doc = {'size': .86, 'script': {'id': 'ocean'},
           'palette': {'keys': ticks, 'colors': cols,
                       'pulses': [{'color': ID['star0'], 'amount': .3, 'period': 50, 'phase': 0.0}, {'color': ID['star1'], 'amount': .3, 'period': 50, 'phase': .5}]},
   'blends': stack.blendlines(), 'layers': [{'id': 'base', 'distance': 1.0, 'items': b}, {'id': 'sky', 'distance': .985, 'items': s},
                      {'id': 'night', 'distance': .97, 'items': n, 'window': list(NIGHT)},
                      {'id': 'sun', 'distance': .9, 'items': PAN['sun'], 'window': [23000, 13000]}, {'id': 'moon', 'distance': .9, 'items': PAN['moon'], 'window': [11600, 400]}]}
    (sky2.SKYDIR / (NAME + '.yml')).write_text('# generated by the sky bake tool (tools/skybake/ocean.py); do not edit\n' + yaml.safe_dump(doc, sort_keys=False, default_flow_style=None, width=200))
    import glob
    px = an = mb = 0
    for p in (OUT['textures/item/baked'] / NAME).glob('*.png'):
        w, h = Image.open(p).size; mb += p.stat().st_size
        if p.with_name(p.name + '.mcmeta').exists(): an += w * h
        else: px += w * h
    print('%d keys, %d colours, displays %d, most quads %d; %.2f MB, static %.1f Mpx, animated %.1f Mpx' % (len(keep), K.shape[1], len(b) + len(s) + len(n) + 4, max(len(json.loads((OUT['models/item/baked'] / (i['model'].split('baked/')[1] + '.json')).read_text())['elements']) for i in s), mb / 1e6, px / 1e6, an / 1e6))
if __name__ == '__main__': main()
