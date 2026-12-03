"""Bakes the seven conducted weather skies from one shared picture set. Colours: WeatherColors.java in the plugin."""
import json, shutil, sys
import numpy as np, yaml
from PIL import Image
import sky2, stack
from stack import dirs, img, texture, item, grid, halfwall, OUT, ID, rng
V = 26 / 255
def veil(a): return 1 - (1 - a) * (1 - V)
from drum import drum
NAME = stack.NAME = 'weather'
EL = [50, 28, 14, 6, 0, -5, -20]; NAD = 1 + len(EL) * 8; ST = NAD + 1
FACES = drum(12, .5); NF = len(FACES)
for i, n in enumerate(['stars', 'more', 'most', 'twA', 'twB', 'halo', 'disc', 'cover', 'corona', 'band', 'crown', 'moon', 'shimmer']): ID[n] = ST + i
CL, CU = ST + 13, ST + 13 + NF
fr = lambda v: v - np.floor(v)
def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def h1(x): h = fr(x * .1031); h = h * (h + 33.33); h = h * (h + h); return fr(h)
def noise1(u, n, add=0.0, mul=0.0):                                     # the shader's ring noise: n cells round the sky
    x = u * n; i = np.mod(np.floor(x), n); f = fr(x); f = f * f * (3 - 2 * f)
    return h1(i + add) * (1 - f) + h1(np.mod(i + 1, n) + add) * f
def vec(f, w, h):
    az, el = dirs(f['P0'], f['P1'], f['P2'], w, h); el = np.radians(el); return np.sin(az) * np.cos(el), np.sin(el), np.cos(az) * np.cos(el), az, el
def glow(v, cut=.6):
    """light added to a nearly black sky as one see-through texel: never under the game's 0.1 cut, so no edge shows"""
    m = v.max(-1); a = np.ceil(np.maximum(m, .102) * 255) / 255; return img(np.where(m > cut / 255, a, 0), v / a[..., None])
def has(v): return v.max() > 2 / 255

DK = np.array(([90] + EL + [-90])[::-1], float); HR = np.cos(np.radians(15))
def domew(az, el):
    e = np.array([np.interp(el, DK, row) for row in np.eye(len(DK))]); w = {'d0': e[-1], 'd%d' % NAD: e[0]}
    for k in range(len(EL)):
        for j in range(8):
            d = abs(np.angle(np.exp(1j * (az - j * np.pi / 4)))); w['d%d' % (1 + k * 8 + j)] = e[len(EL) - k] * max(0, 1 - d / (np.pi / 4))
    return w
UPV = [0] + [1 - HR * np.tan(np.radians(e)) for e in (40, 34, 28, 24, 20, 17, 14, 12, 10, 8, 6, 4.5, 3, 1.5, 0)]
DOWNV = [HR * np.tan(np.radians(e)) for e in (0, 1.2, 2.5, 3.7, 5, 9, 14, 20, 30)] + [1]
def dome():
    """the plain sky: solid, no see-through layers"""
    ID.update({'d%d' % i: i for i in range(NAD + 1)}); out = []
    for f in FACES:
        if f['name'][:4] == 'wall':
            for k, vs in enumerate((UPV, DOWNV)): out.append(grid(halfwall(f, k), np.linspace(0, 1, 5), vs, (256, 512), domew, 'base_%s_%d' % (f['name'], k), (k / 2, k / 2 + .5)))
        else: n = 5 if f['name'][:4] == 'ceil' else 3; out.append(grid(f, np.linspace(0, 1, n), np.linspace(0, 1, n), (192, 192), domew, 'base_' + f['name']))
    return out

def faceset(lid, colours, fn, res=(96, 96, 192), base=24, only=None, upper=False):
    """one display per face with one quad per colour; fn(x, y, z, az, el, colour) -> RGBA picture or None"""
    out = []
    for n, f in enumerate(FACES):
        wall = f['name'][:4] == 'wall'; q = []
        if only and not only(f): continue
        # walls always as two halves: the game sorts quads by their centre, so every layer must be cut the same way
        for part, v0, v1 in ([(halfwall(f, 0), 0, .5)] + ([] if upper else [(halfwall(f, 1), .5, 1)]) if wall else [(f, 0, 1)]):
            w, h = (res[1], res[2]) if wall else (res[0], res[0]); x, y, z, az, el = vec(part, w, h)
            for c in colours:
                im = fn(x, y, z, az, el, c)
                if im is not None: q.append((texture(*im, lid) if isinstance(im, tuple) else texture(im, None, lid), c if c in ID else '%s_%d' % (c, n), v0, v1))
        if q: out.append(item(dict(f, base=base), '%s_%s' % (lid, f['name']), q))
    return out

def cells(x, y, z):
    c = np.floor(np.stack([x, y, z], -1).astype(np.float32) * np.float32(150)); h = fr(c * np.array([.1031, .1030, .0973], np.float32))
    h = h + (h * (h[..., [1, 2, 0]] + np.float32(33.33))).sum(-1, keepdims=True); return fr((h[..., 0] + h[..., 1]) * h[..., 2]), fr(h[..., 0]) if False else h[..., 0]
BAND = np.array([.35, .60, .72]) / np.linalg.norm([.35, .60, .72]); TB = np.array([.30, .55, -.78]) / np.linalg.norm([.30, .55, -.78])
def band(x, y, z, n, k): return np.exp(-(x * n[0] + y * n[1] + z * n[2]) ** 2 * k)
def star(x, y, z, az, el, c):
    s, h = cells(x, y, z); b = band(x, y, z, BAND, 14); t = band(x, y, z, TB, 12)
    if c == 'stars': m = s > .9972; v = .45 + .5 * np.clip(h, 0, 1)
    elif c == 'more': m = (s > .99545 - .002 * b) & (s <= .9972); v = .45 + .55 * np.clip(h, 0, 1)
    elif c == 'most': m = (s > .9937 - .004 * b) & (s <= .99545 - .002 * b); v = .45 + .55 * np.clip(h, 0, 1)
    else: m = (s > .9966 - .0045 * t) & ((fr(h * 7.31) < .5) == (c == 'twA')); v = .4 + .6 * np.clip(h, 0, 1)
    return img(np.where(m, np.clip(v, .11, 1), 0)) if m.any() else None

def curtain(x, y, z, az, el, c):
    """c<curtain>_<compass point>: the near / far curtain, cut into 12 overlapping sectors so its brightness can travel"""
    cu, lobe = (int(q) for q in c[1:].split('_')); u = az / (2 * np.pi) + .5; G, V, P = np.array([.22, 1, .62]), np.array([.62, .36, 1]), np.array([1, .42, .80])
    w = np.clip(1 - np.abs(np.angle(np.exp(1j * (az - lobe * np.pi / 6)))) / (np.pi / 6), 0, 1)
    if w.max() <= 0: return None
    s1 = np.sin((fr(u * 2 + cu * .33) - .5) * 2 * np.pi); s2 = np.sin((fr(u * 5 + cu * .61) - .5) * 2 * np.pi); H = y - (.10 + .20 * cu + .05 * s1 + .03 * s2)
    v = sm(0, .025, H) * np.exp(-np.maximum(H, 0) * 6.2) * (.25 + .75 * noise1(u, 96, cu * 131.)) * (H > 0) * (1 - sm(.75, .98, y)) * 1.5
    t = G + (V - G) * sm(.02, .30, H)[..., None]; t = t + (P - t) * (sm(.28, .55, H) * .6)[..., None]; v = np.clip(t * (v * w)[..., None], 0, 1)
    return glow(v, 2.5) if has(v) else None
def streaks(x, y, z, az, el, c):
    """dark rays sliding over the curtains: what is left is the product of the shader's two ray noises"""
    a = .42 * (1 - noise1(az / (2 * np.pi) + .5, 40, 57.)) * sm(.02, .10, y) * (1 - sm(.5, .69, y)); return img(veil(a), np.zeros(a.shape + (3,)))
def crown(x, y, z, az, el, c):
    v = (.3 + .7 * noise1(az / (2 * np.pi) + .5, 64, 211.)) * np.exp(-np.hypot(x, z) * 2.2) * (y > 0); v = np.repeat(v[..., None], 3, -1); return glow(v) if has(v) else None
def milky(x, y, z, az, el, c):
    v = np.array([.55, .60, .90]) * band(x, y, z, BAND, 14)[..., None] * .10; return glow(v, -1)
def tidemoon(x, y, z, az, el, c):
    m = np.array([-.5, .26, .82]); m /= np.linalg.norm(m); d = np.sqrt((x - m[0]) ** 2 + (y - m[1]) ** 2 + (z - m[2]) ** 2)
    v = np.array([.92, .96, 1]) * (sm(.085, .078, d) * .95 + np.exp(-d * 7) * .20)[..., None] + np.array([.42, .48, .78]) * band(x, y, z, TB, 12)[..., None] * .11
    return glow(np.clip(v, 0, 1), -1)
def shimmer(x, y, z, az, el, c):
    v = np.array([.05, .60, .55]) * (np.exp(-np.maximum(y, 0) * 9) * .6 * (.5 + .5 * np.sin((fr((az / (2 * np.pi) + .5) * 8) - .5) * 2 * np.pi)) * 1.4)[..., None]; return glow(np.clip(v, 0, 1), -1)

CF, CT = 32, 25
def hash2(q):
    q = np.mod(q, 1024); p = fr(np.stack([q[..., 0], q[..., 1], q[..., 0]], -1) * .1031); p = p + (p * (p[..., [1, 2, 0]] + 33.33)).sum(-1, keepdims=True); return fr((p[..., 0] + p[..., 1]) * p[..., 2])
def vnoise(p):
    i = np.floor(p); f = p - i; f = f * f * (3 - 2 * f); o = np.array
    a, b, c, d = (hash2(i + o(k)) for k in ([0., 0], [1., 0], [0., 1], [1., 1])); return (a * (1 - f[..., 0]) + b * f[..., 0]) * (1 - f[..., 1]) + (c * (1 - f[..., 0]) + d * f[..., 0]) * f[..., 1]
def cloud(x, y, z, az, el, c):
    g = np.stack([x, z], -1) / (np.maximum(y, 0) + .22)[..., None] * 1.5; P = CF * CT / 20.; rows = []
    def at(sec): p = g + np.array([.035, .021]) * sec; return .65 * vnoise(p) + .35 * vnoise(p * 2.3 + np.array([17., 31]) + np.array([.020, -.012]) * sec)
    for k in range(CF):
        l = k / CF; rows.append(.5 + ((1 - l) * (at(l * P) - .5) + l * (at((l - 1) * P) - .5)) / np.hypot(1 - l, l))
    # clouds darken the sky behind them; haze takes the contrast out toward the horizon
    H = np.exp(-np.maximum(y, 0) * 5); dark = (1 - (.4 * 0 + (1 - .6 * H) * .042 + .6 * H * .23) / ((1 - .6 * H) * .18 + .6 * H * .23)) * sm(0, .05, y) * .9
    a = np.clip((np.concatenate(rows) - .15) / .7, 0, 1) * np.tile(dark, (CF, 1)); a = veil(np.round(a * 31) / 31)
    h, w = x.shape; return img(a), {"frametime": CT, "interpolate": True, "width": w, "height": h}

TAILS = 8
def panels():
    n = 640; g = (np.arange(n) + .5) / n * 2 - 1; X, Y = np.meshgrid(g, -g); T = np.tan(np.radians(22)); r = 2 * np.sin(np.arctan(np.hypot(X, Y) * T) / 2); out = {}
    edge = 1 - sm(.30, .37, r)
    halo = np.exp(-r * 10) * .55 * edge; disc = sm(.050, .044, r)
    nz = np.tile(stack.bluenoise(), (10, 10)); lv = np.where((halo < .1025) & (halo > 0), np.floor(halo / .1025 * 8 + nz), 0)
    ring = [(texture(img(np.where(lv == q, .1025, 0)), None, 'glow'), stack.blend({'sunsky': 1 - q / 8, 'halo': q / 8}), 0, 1) for q in range(1, 9)]
    def pan(name, quads):
        out[name] = [item(dict(left=[0, 0, 0, 1.], scale=[1., 1, 1], right=[0, 0, 0, 1.], translation=[0, 0, 1.], parent=p), '%s_%s' % (name, p), quads) for p in ('wall', 'cap')]
    pan('sun', [(texture(img(np.where(halo < .1025, 0, halo)), None, 'sun'), 'halo', 0, 1)] + ring + [(texture(img(stack.dither(disc)), None, 'sun'), 'disc', 0, 1)])
    c = (np.arange(64) + .5) / 64 * 2 - 1; CX, CY = np.meshgrid(c, c)
    pan('cover', [(texture(img(stack.dither(sm(1.0, .93, np.hypot(CX, CY) / (.0495 / np.tan(np.radians(4)))))), None, 'cover'), 'cover', 0, 1)])
    F = 56; m = 256; g = (np.arange(m) + .5) / m * 2 - 1; X, Y = np.meshgrid(g, -g); r = 2 * np.sin(np.arctan(np.hypot(X, Y) * T) / 2); fl = []
    for k in range(F):                                                    # the rays turn once in 560 seconds
        a = np.arctan2(X, Y) / (2 * np.pi) + .5; fl.append(np.exp(-r * 14) * (.55 + .45 * noise1(fr(a + k / F), 28)) * .9 / .55 * (1 - sm(.2, .3, r)) * sm(.046, .048, r))
    v = np.round(np.concatenate(fl) * 63) / 63; a = np.maximum(v, .1025); c0 = np.array([.30, .17, .34]); inside = np.tile(r < .2, (F, 1)) & np.tile(r > .046, (F, 1))
    rgb = c0 + (1 - c0) * (v / a)[..., None]                              # where the rays end the picture has the colour of the eclipsed sky
    lv = np.where(r >= .2, np.floor(np.exp(-r * 14) * .775 * .9 / .55 * (1 - sm(.2, .3, r)) / .1025 * 8 + stack.bluenoise().repeat(1, 0)[np.ix_(np.arange(m) % 64, np.arange(m) % 64)]), 0)
    out_ = [(texture(img(np.where(lv == q, .1025, 0)), None, 'glow'), stack.blend({'sunsky': 1 - q / 8, 'corona': q / 8}), 0, 1) for q in range(1, 9) if (lv == q).any()]
    pan('corona', [(texture(img(np.where(inside, a, 0), rgb), {"frametime": 200, "interpolate": True, "width": m, "height": m}, 'corona'), 'corona', 0, 1)] + out_)
    g = (np.arange(256) + .5) / 128 - 1; X, Y = np.meshgrid(g, -g); r = 2 * np.sin(np.arctan(np.hypot(X, Y) * np.tan(.16)) / 2)      # the comet's round head
    v = (np.exp(-r * 260) + .25 * np.exp(-r * 30)) * (1 - sm(.11, .158, r)); v = v[..., None] * np.array([.75, .9, 1]); a = np.ceil(np.maximum(v.max(-1), .102) * 255) / 255
    pan('comethead', [(texture(img(np.where(v.max(-1) > .6 / 255, a, 0), np.clip((v + np.array([.039, .063, .115]) * a[..., None]) / a[..., None], 0, 1)), None, 'comethead'), 'comet', 0, 1)])
    # the tail: round glows in a row (no text lines: 1.21.11 draws those before the sky). WeatherScript.TAIL places them.
    g = (np.arange(128) + .5) / 64 - 1; X, Y = np.meshgrid(g, -g); r = 2 * np.sin(np.arctan(np.hypot(X, Y) * np.tan(.12)) / 2); Ln = .58; S = .045
    for k in range(TAILS):
        t = .2 + .75 * k / (TAILS - 1); glow = lambda q: np.exp(-260 * q) + .25 * np.exp(-30 * q)
        b = (glow(Ln * Ln * t * (1 - t) / 2) - glow(Ln * (1 - t))) * (.2 + .8 * t) * float(sm(0, .6, np.array(t)))
        v = max(b, .004) / (np.sqrt(2 * np.pi) * S / (Ln * .75 / (TAILS - 1))) * np.exp(-(r / S) ** 2 / 2) * (1 - sm(.09, .118, r)); v = v[..., None] * np.array([.75, .9, 1]); a = .102
        pan('comettail%d' % k, [(texture(img(np.where(v.max(-1) > .6 / 255, a, 0), np.clip(v / a + np.array([.039, .063, .115]), 0, 1)), None, 'comettail'), 'comet', 0, 1)])
    return out

def main():
    for d in OUT.values(): shutil.rmtree(d / NAME, ignore_errors=True)
    for n in range(NF):
        ID['cloud_%d' % n] = CL + n
    for k in range(24): ID['c%d_%d' % (k // 12, k % 12)] = CU + k
    ID['comet'] = CU + 24; ID['sunsky'] = CU + 25
    base = dome(); P = panels(); up = lambda f: f['name'][:4] != 'floo'
    L = {'base': dict(distance=1.0, items=base)}
    def add(k, items, dist=.985, **kw): L[k] = dict(distance=dist, items=items, **kw)
    turn = lambda sec, s: {'kind': 'turn', 'axis': [0, 1, 0], 'clock': {'period': sec * 20., 'amount': s * 2 * np.pi, 'offset': 0.0}}
    R = (192, 192, 192); wl = lambda f: f['name'][:4] == 'wall'; ce = lambda f: f['name'][:4] == 'ceil'
    add('stars', faceset('stars', ['stars'], star, R, 24)); mixed = lambda *a: milky(*a) if a[-1] == 'band' else star(*a)
    add('many', faceset('many', ['band', 'stars', 'more', 'most'], mixed, R, 22)); add('twinkle', faceset('twinkle', ['stars', 'twA', 'twB'], star, R, 24))
    add('moon', faceset('moon', ['moon'], tidemoon, (256, 256, 256), 22))
    add('clouds', faceset('clouds', ['cloud'], cloud, (96, 96, 96), 0, up, True), .9)
    # turning layers: walls just inside the dome, ceiling pieces much closer (any of them may pass any piece of the dome)
    C = ['c%d_%d' % (k // 12, k % 12) for k in range(24)]
    add('rays1', faceset('rays1', C, curtain, (96, 160, 256), 0, wl, True), .94, motion=turn(200, -1)); add('rays1top', faceset('rays1top', C, curtain, (96, 1, 1), 0, ce), .75, motion=turn(200, -1))
    add('rays2', faceset('rays2', ['cover'], streaks, (64, 128, 64), 0, wl, True), .905, motion=turn(160, 1))
    add('crown', faceset('crown', ['crown'], crown, (128, 96, 96), 0, wl, True), .70, motion=turn(640 / 3, -1)); add('crowntop', faceset('crowntop', ['crown'], crown, (128, 1, 1), 0, ce), .55, motion=turn(640 / 3, -1))
    add('shimmer', faceset('shimmer', ['shimmer'], shimmer, (64, 64, 128), 0, wl), .94, motion=turn(800 / 3, 1))
    for k, d in (('sun', .80), ('corona', .79), ('cover', .76), ('comethead', .88)): add(k, P[k], d)
    for k in range(TAILS): add('comettail%d' % k, P['comettail%d' % k], .92 - .004 * k)
    add('meteors', None, .93, lines=18); del L['meteors']['items']
    face = [round(float(v), 4) for f in FACES for v in np.radians([np.degrees(dirs(f['P0'], f['P1'], f['P2'], 1, 1)[0][0, 0]), 18. if f['name'][:4] == 'wall' else dirs(f['P0'], f['P1'], f['P2'], 1, 1)[1][0, 0]])]
    for l in L.values(): stack.resolved(l.get('items') or [], CU + 26)
    SK = {'magika_aurora': (0, 'stars rays1 rays1top rays2 crown crowntop'), 'magika_starfall': (1, 'many meteors ' + ' '.join('comettail%d' % k for k in range(TAILS)) + ' comethead'), 'magika_eclipse': (2, 'stars sun corona cover'), 'sea_squall': (3, 'stars clouds sun'),
          'sea_doldrums': (4, 'stars sun'), 'sea_tide': (5, 'twinkle moon shimmer sun'), 'sea_kraken': (6, 'stars clouds sun')}
    for s, (mode, ls) in SK.items():
        ls = ['base'] + ls.split()
        doc = {'size': .86, 'script': {'id': 'weather', 'mode': mode, 'colors': CU + 26, 'faces': face}, 'blends': stack.blendlines(), 'layers': [dict(id=k, **L[k]) for k in ls]}
        class D(yaml.SafeDumper):
            def ignore_aliases(self, d): return True
        (sky2.SKYDIR / (s + '.yml')).write_text('# generated by the sky bake tool (tools/skybake/weather.py); do not edit\n' + yaml.dump(doc, Dumper=D, sort_keys=False, default_flow_style=None, width=200))
        print(s, 'displays', sum(len(L[k].get('items', [])) + L[k].get('lines', 0) for k in ls))
    px = an = mb = 0
    for p in (OUT['textures/item/baked'] / NAME).glob('*.png'):
        w, h = Image.open(p).size; mb += p.stat().st_size
        if p.with_name(p.name + '.mcmeta').exists(): an += w * h
        else: px += w * h
    print('%.2f MB, static %.1f Mpx, animated %.1f Mpx' % (mb / 1e6, px / 1e6, an / 1e6))
if __name__ == '__main__': main()
