"""Stacked skies: textures and item models with many tinted quads (shared by ocean.py and weather.py)."""
import json, hashlib
import numpy as np
from PIL import Image
import sky2
from disp import qmat, roty, rotx, TILT
NAME = None                                     # the sky's asset folder, set by the bake script
ID = {}                                         # colour name -> row in the sky's colour list
STEP = 0.0005
rng = np.random.default_rng(5)
OUT = {k: sky2.ASSETS / k for k in ('textures/item/baked', 'models/item/baked', 'items/baked')}

def dirs(P0, P1, P2, w, h):
    P0, P1, P2 = map(np.asarray, (P0, P1, P2)); u, v = np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h)
    d = P0 + u[..., None] * (P1 - P0) + v[..., None] * (P2 - P0); d /= np.linalg.norm(d, axis=-1, keepdims=True)
    return np.arctan2(d[..., 0], d[..., 2]) % (2 * np.pi), np.degrees(np.arcsin(d[..., 1]))
def dither(a):                                                      # the game drops alpha < 0.1
    a = np.where((a < .1) & (a > .004), np.where(rng.random(a.shape) < a / .1, .1025, 0), a); return np.where(a <= .004, 0, a)
def img(a, rgb=None):
    # never 245-254: the pack's item shader gives those alphas a meaning (251 = dropped), also between animation frames
    o = np.full(a.shape + (4,), 255, np.uint8); o[..., 3] = np.minimum(np.ceil(np.clip(a, 0, 1) * 255 - 1e-6), 244)
    if rgb is not None: o[..., :3] = np.clip(rgb * 255 + .5, 0, 255)
    o[o[..., 3] == 0] = 0 if False else [255, 255, 255, 0]
    return Image.fromarray(o, 'RGBA')
TEX = {}
UV = {}                                         # part of the picture a quad shows, when not all of it
def padded(im):
    """1.21.11 draws solid pictures from the block atlas, which loses its mipmaps unless every size is a multiple of 16"""
    w, h = im.size; W, H = -(-w // 16) * 16, -(-h // 16) * 16; o = Image.new('RGBA', (W, H), (255, 255, 255, 0)); o.paste(im, (0, 0))
    t = texture(o, None, 'g%dx%d' % (w, h)); UV[t] = [0, 0, 16 * w / W, 16 * h / H]; return t
def texture(im, mc=None, label='t'):
    key = hashlib.md5(im.tobytes() + repr((im.size, mc)).encode()).hexdigest()[:12]
    if key not in TEX:
        rel = '%s/%s_%s' % (NAME, label, key); p = OUT['textures/item/baked'] / (rel + '.png'); p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p, optimize=True)
        if mc: p.with_name(p.name + '.mcmeta').write_text(json.dumps({"animation": mc}))
        TEX[key] = 'skyboxengine:item/baked/' + rel
    return TEX[key]

def item(it, name, quads, flat=0):
    """quads: (texture id, colour name, v0, v1 of the face) far to near; every quad after the first is the face drawn
    slightly smaller around the eye, so it lies just in front and covers exactly the same part of the sky"""
    A = qmat(it['left']) @ np.diag(it['scale']) @ qmat(it['right']); eye = np.linalg.solve(A, -np.array(it['translation']))
    e = (roty(np.pi).T @ eye + .5) * 16; tilt = TILT if it['parent'] == 'wall' else 0
    o = np.array([8, 8, 8.0]); e = rotx(np.radians(tilt)).T @ (e - o) + o
    els = []; tex = {}; tints = []; order = []
    for i, (t, col, v0, v1, *u) in enumerate(quads):
        s = 1 - STEP * i if it.get('base') is None else 1 - STEP * (i + it['base'])
        if flat: s = 1.004 if i < flat else 1                        # the first ones are solid, behind; the rest side by side in one plane
        u0, u1 = u or (0, 1)
        a = e + (np.array([16 * u0, 8, 16 * v0]) - e) * s; b = e + (np.array([16 * u1, 8, 16 * v1]) - e) * s
        k = 't%d' % len(tex) if t not in tex else tex[t]; tex.setdefault(t, k); k = tex[t]
        if col not in order: order.append(col)
        el = {"from": [round(float(x), 8) for x in a], "to": [round(float(x), 8) for x in b],
              "faces": {"up": {"uv": UV.get(t, [0, 0, 16, 16]), "texture": '#' + k, "tintindex": order.index(col)}}}
        if tilt: el["rotation"] = {"angle": TILT, "axis": "x", "origin": [8, 8, 8]}
        els.append(el)
    tx = {k: t for t, k in tex.items()}; tx['particle'] = quads[0][0]
    rel = '%s/%s' % (NAME, name)
    for k, doc in (('models/item/baked', {"textures": tx, "elements": els}),
                   ('items/baked', {"model": {"type": "minecraft:model", "model": 'skyboxengine:item/baked/' + rel,
                                              "tints": [{"type": "minecraft:custom_model_data", "index": i, "default": 16777215} for i in range(len(order))]}})):
        p = OUT[k] / (rel + '.json'); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(doc))
    return {**{k: it[k] for k in ('left', 'scale', 'right', 'translation')}, 'model': 'skyboxengine:baked/' + rel, 'tints': [ID[c] for c in order]}

# ---- the solid colour grid: no see-through layers. Every texel belongs to one of the four grid points around it, picked
# by a fixed noise in proportion to how near it is, so the colours run into each other without blending.
def bluenoise(n=64):
    r = np.random.default_rng(3); f = np.fft.fftfreq(n); G = np.exp(-(f[:, None] ** 2 + f[None] ** 2) * 2 * np.pi ** 2 * 1.9 ** 2)
    e = np.zeros((n, n)); rank = np.zeros((n, n)); used = np.zeros((n, n), bool); g = np.fft.ifft2(G).real; e += r.random((n, n)) * 1e-6
    for k in range(n * n):
        i, j = np.unravel_index(np.argmin(np.where(used, 1e9, e)), e.shape); used[i, j] = True; rank[i, j] = (k + .5) / n / n; e += np.roll(g, (i, j), (0, 1))
    return rank
BLENDS = []                                     # each: {colour name: weight}; tint index -1-n until resolved()
NOISE = None
def blend(w):
    BLENDS.append({k: float(v) for k, v in w.items() if abs(v) > 5e-4}); n = '@%d' % (len(BLENDS) - 1); ID[n] = -len(BLENDS); return n
def grid(it, us, vs, res, weights, name, part=(0, 1)):
    """us, vs: grid lines 0..1 over the face; weights(az, el) -> {colour: weight} at one point;
    part: the rows of the whole face this piece (halfwall) covers"""
    global NOISE
    if NOISE is None: NOISE = bluenoise()
    W, H = res; X = np.unique(np.round(np.array(us) * W).astype(int)); Y = np.unique(np.round(np.array(vs) * H).astype(int))
    n1 = np.tile(NOISE, (H // 64 + 1, W // 64 + 1))[:H, :W]; n2 = np.tile(np.roll(NOISE.T, (23, 37), (0, 1)), (H // 64 + 1, W // 64 + 1))[:H, :W]
    def pick(L, n, N):                                              # which grid line each texel takes
        c = np.arange(N) + .5; i = np.clip(np.searchsorted(L, c) - 1, 0, len(L) - 2); return i, (c - L[i]) / (L[i + 1] - L[i])
    ix, fx = pick(X, n1, W); iy, fy = pick(Y, n2, H); cx = ix[None] + (fx[None] > n1); cy = iy[:, None] + (fy[:, None] > n2)
    P0, P1, P2 = (np.array(it[k], float) for k in ('P0', 'P1', 'P2')); q = []; solid = []
    white = texture(Image.new('RGB', (16, 16), (255, 255, 255)), None, 'solid')
    for j, y in enumerate(Y):
        for i, x in enumerate(X):
            x0, x1, y0, y1 = X[max(i - 1, 0)], X[min(i + 1, len(X) - 1)], Y[max(j - 1, 0)], Y[min(j + 1, len(Y) - 1)]
            m = ((cx == i) & (cy == j))[y0:y1, x0:x1]
            if not m.any(): continue
            d = P0 + x / W * (P1 - P0) + y / H * (P2 - P0); d /= np.linalg.norm(d)
            c = blend(weights(np.arctan2(d[0], d[2]) % (2 * np.pi), np.degrees(np.arcsin(d[1]))))
            at = (part[0] + y0 / H * (part[1] - part[0]), part[0] + y1 / H * (part[1] - part[0]), x0 / W, x1 / W)
            # every second point both ways is a solid tile: together they cover the face, so a hairline gap between the
            # cut-out ones in front shows a neighbour's colour
            if i % 2 == 0 and j % 2 == 0: solid.append((white, c, *at)); continue
            o = np.full(m.shape + (4,), 255, np.uint8); o[..., 3] = np.where(m, 255, 0)
            q.append((padded(Image.fromarray(o, 'RGBA')), c, *at))
    return item(it, name, solid + q, flat=len(solid))
def resolved(items, own):
    for i in items: i['tints'] = [t if t >= 0 else own - 1 - t for t in i['tints']]
    return items
def blendlines():
    return [' '.join('%d:%.4g' % (ID[k], v) for k, v in b.items()) for b in BLENDS]

def halfwall(it, lower):
    P0, P1, P2 = (np.array(it[k], float) for k in ('P0', 'P1', 'P2')); m = (P2 - P0) / 2
    return dict(it, P0=P0 + m * lower, P1=P1 + m * lower, P2=P2 + m * (lower - 1), name=it['name'] + '_' + 'ul'[lower])
