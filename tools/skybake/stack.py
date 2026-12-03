"""Stacked skies: textures and item models with many tinted quads (shared by ocean.py and weather.py)."""
import json, hashlib
import numpy as np
from PIL import Image
import sky2
from disp import qmat, roty, rotx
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
    o = np.full(a.shape + (4,), 255, np.uint8); o[..., 3] = np.ceil(np.clip(a, 0, 1) * 255 - 1e-6)
    if rgb is not None: o[..., :3] = np.clip(rgb * 255 + .5, 0, 255)
    o[o[..., 3] == 0] = 0 if False else [255, 255, 255, 0]
    return Image.fromarray(o, 'RGBA')
TEX = {}
def texture(im, mc=None, label='t'):
    key = hashlib.md5(im.tobytes() + repr((im.size, mc)).encode()).hexdigest()[:12]
    if key not in TEX:
        rel = '%s/%s_%s' % (NAME, label, key); p = OUT['textures/item/baked'] / (rel + '.png'); p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p, optimize=True)
        if mc: p.with_name(p.name + '.mcmeta').write_text(json.dumps({"animation": mc}))
        TEX[key] = 'skyboxengine:item/baked/' + rel
    return TEX[key]

def item(it, name, quads):
    """quads: (texture id, colour name, v0, v1 of the face) far to near; every quad after the first is the face drawn
    slightly smaller around the eye, so it lies just in front and covers exactly the same part of the sky"""
    A = qmat(it['left']) @ np.diag(it['scale']) @ qmat(it['right']); eye = np.linalg.solve(A, -np.array(it['translation']))
    e = (roty(np.pi).T @ eye + .5) * 16; tilt = 22.5 if it['parent'] == 'wall' else 0
    o = np.array([8, 8, 8.0]); e = rotx(np.radians(tilt)).T @ (e - o) + o
    els = []; tex = {}; tints = []; order = []
    for i, (t, col, v0, v1) in enumerate(quads):
        s = 1 - STEP * i if it.get('base') is None else 1 - STEP * (i + it['base'])
        a = e + (np.array([0, 8, 16 * v0]) - e) * s; b = e + (np.array([16, 8, 16 * v1]) - e) * s
        k = 't%d' % len(tex) if t not in tex else tex[t]; tex.setdefault(t, k); k = tex[t]
        if col not in order: order.append(col)
        el = {"from": [round(float(x), 5) for x in a], "to": [round(float(x), 5) for x in b],
              "faces": {"up": {"uv": [0, 0, 16, 16], "texture": '#' + k, "tintindex": order.index(col)}}}
        if tilt: el["rotation"] = {"angle": 22.5, "axis": "x", "origin": [8, 8, 8]}
        els.append(el)
    tx = {k: t for t, k in tex.items()}; tx['particle'] = quads[0][0]
    rel = '%s/%s' % (NAME, name)
    for k, doc in (('models/item/baked', {"textures": tx, "elements": els}),
                   ('items/baked', {"model": {"type": "minecraft:model", "model": 'skyboxengine:item/baked/' + rel,
                                              "tints": [{"type": "minecraft:custom_model_data", "index": i, "default": 16777215} for i in range(len(order))]}})):
        p = OUT[k] / (rel + '.json'); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(doc))
    return {**{k: it[k] for k in ('left', 'scale', 'right', 'translation')}, 'model': 'skyboxengine:baked/' + rel, 'tints': [ID[c] for c in order]}

def halfwall(it, lower):
    P0, P1, P2 = (np.array(it[k], float) for k in ('P0', 'P1', 'P2')); m = (P2 - P0) / 2
    return dict(it, P0=P0 + m * lower, P1=P1 + m * lower, P2=P2 + m * (lower - 1), name=it['name'] + '_' + 'ul'[lower])
