"""Simulator for skies with palettes, stacked models and panels: reads the real model files and mirrors BakedSky."""
import json, sys
import numpy as np, yaml
from PIL import Image
import sky2, views, sim
from disp import qmat, roty, rotx, light, TILT
from functools import lru_cache
@lru_cache(None)
def raw(tid):
    p = sky2.ASSETS / 'textures/item' / (tid.split('item/')[1] + '.png'); im = np.asarray(Image.open(p).convert('RGBA')); mc = p.with_name(p.name + '.mcmeta')
    return im, json.loads(mc.read_text())['animation'] if mc.exists() else None
def tex(tid, T):
    im, a = raw(tid)
    if a is None: return im / 255.
    H = a['height']; n = len(im) // H; ft = a['frametime']; k = int(T // ft) % n; f = (T % ft) / ft
    return im[H * k:H * (k + 1)] / 255. * (1 - f) + im[H * ((k + 1) % n):H * ((k + 1) % n + 1)] / 255. * f
def colour(pal, i, T):
    ks = pal['keys']; row = pal['colors'][i]; c = np.array([[int(row[k * 6 + j:k * 6 + j + 2], 16) for j in (0, 2, 4)] for k in range(len(ks))], float)
    return np.array([np.interp(T % 24000, ks + [ks[0] + 24000], np.append(c[:, j], c[0, j])) for j in range(3)]) / 255
def panel(az, e, size, dist=.9, sink=False):
    """same numbers as BakedSky.setPanel; el = the panel's own lean (equal to the elevation when square to the view)"""
    el, r, hv = e, dist, 1.0
    if sink:
        w = np.clip((e - .2) / .4, 0, 1); w = w * w * (3 - 2 * w); lean = np.radians(30); el = lean * (1 - w) + max(e, lean * (1 - w)) * w if w < 1 else e
        z0 = .9545; r = (1 - w) * z0 / (np.cos(e) + np.tan(lean) * np.sin(e)) + w * dist; hv = 1 / np.cos(el - e)
    top = el > np.radians(75); h = 2 * np.tan(size / 2) * r; ce, se = np.cos(el) * hv, np.sin(el) * hv
    if top: m = np.array([[se, ce], [ce, -se]]) * h
    else:
        st, ct = np.sin(np.radians(TILT)), np.cos(np.radians(TILT)); g = .3 * h; m = np.array([[ce * h / st, 0], [-(se * h + g * ct) / st, g]])
    (a, b), (c, g) = m; p, q, u, s = (a + g) / 2, (a - g) / 2, (c + b) / 2, (c - b) / 2
    big, small = np.hypot(p, s), np.hypot(q, u); a1, a2 = np.arctan2(u, q), np.arctan2(s, p)
    return top, roty(az) @ rotx((a2 + a1) / 2) @ np.diag([h, big + small, big - small]) @ rotx((a2 - a1) / 2), np.array([np.sin(az) * np.cos(e), np.sin(e), np.cos(az) * np.cos(e)]) * r
def ocean_panels(T):
    a = 2 * np.pi * T / 24000; up, no = np.sin(a), np.cos(a); P = lambda n, u, s, k=False: panel(np.pi if n > 0 else 0, np.arctan2(u, abs(n)), s, .9, k)
    return {'sun': P(no, up, np.radians(44), True), 'moon': P(-no, max(-up, .05), np.radians(5))}
def simulate(sky, T, vs=None, panels=None, cols=None, lines=None, hide=()):
    doc = yaml.safe_load((sky2.SKYDIR / (sky + '.yml')).read_text()); out = {}; quads = []; pal = doc.get('palette'); C = cols if cols is not None else [colour(pal, i, T) for i in range(len(pal['colors']))]
    pans = panels(T) if panels else {}
    for L in doc['layers']:
        w = L.get('window')
        if w and not (w[0] <= T % 24000 < w[1] if w[0] <= w[1] else T % 24000 >= w[0] or T % 24000 < w[1]): continue
        if L['id'] in hide: continue
        for (a_, b_, w_, argb) in (lines or {}).get(L['id'], []):
            k = L['distance']; a_, b_ = np.array(a_) * k, np.array(b_) * k; e = b_ - a_; W = np.cross(a_ + b_, e); W = W / np.linalg.norm(W) * w_ * k
            quads.append((False, np.linalg.norm((a_ + b_) / 2), a_ - W / 2, W, e, argb, None))
        mo = L.get('motion')
        for ii, it in enumerate(L.get('items', [])):
            A = qmat(it['left']) @ np.diag(it['scale']) @ qmat(it['right']); tr = np.array(it['translation'])
            if mo:
                v, _ = sim.clock_value(mo['clock'], T); Q = qmat(sim.quat_axis(mo['axis'], v)); A = Q @ A; tr = Q @ tr
            if L['id'] in pans:
                top, A, tr = pans[L['id']]
                if top != (ii == 1): continue
            else: A = A * L['distance']; tr = tr * L['distance']
            b = light(np.linalg.inv(A).T @ np.array([0, 1., 0]))
            m = json.loads((sky2.ASSETS / 'models/item/baked' / (it['model'].split('baked/', 1)[1] + '.json')).read_text())
            solid = all(raw(m['textures'][e['faces']['up']['texture'][1:]])[0][..., 3].min() == 255 for e in m['elements'])
            for e in m['elements']:
                f, t = np.array(e['from']), np.array(e['to']); R = rotx(np.radians(TILT)) if 'rotation' in e else np.eye(3); o = np.array([8, 8, 8.])
                g = lambda x, z: A @ (roty(np.pi) @ ((R @ (np.array([x, f[1], z]) - o) + o) / 16 - .5)) + tr
                P0, P1, P2 = g(f[0], f[2]), g(t[0], f[2]), g(f[0], t[2]); cen = np.linalg.norm((P1 + P2) / 2)
                quads.append((solid, cen, P0, P1 - P0, P2 - P0, m['textures'][e['faces']['up']['texture'][1:]], C[it['tints'][e['faces']['up']['tintindex']]] * b))
    quads.sort(key=lambda q: (not q[0], -q[1]))
    for k, (yw, pt) in (vs or views.VIEWS).items():
        P0v, E1v, E2v = views.view_plane(yw, pt); u, v = np.meshgrid((np.arange(views.W) + .5) / views.W, (np.arange(views.H) + .5) / views.H)
        dirs = P0v + u[..., None] * E1v + v[..., None] * E2v; img = np.zeros(dirs.shape); dep = np.full(dirs.shape[:2], np.inf)
        for solid, cen, P0, E1, E2, tid, col in quads:
            ok, t, a, b = sim.raycast(dirs, P0, E1, E2); ok &= t < dep * 1.00001
            if not ok.any(): continue
            if col is None:
                idx = np.where(ok); al = tid[0]; img[idx] = img[idx] * (1 - al) + np.array(tid[1]) * al; dep[idx] = t[idx]; continue
            tx = tex(tid, T); hh, ww = tx.shape[:2]; s = tx[(b[ok] * hh).astype(int).clip(0, hh - 1), (a[ok] * ww).astype(int).clip(0, ww - 1)]
            vis = s[:, 3] >= .1; idx = np.where(ok); idx = (idx[0][vis], idx[1][vis]); s = s[vis]
            img[idx] = img[idx] * (1 - s[:, 3:]) + s[:, :3] * col * s[:, 3:]; dep[idx] = t[idx]
        out[k] = (img.clip(0, 1) * 255 + .5).astype(np.uint8)
    return out
def compare(sky, sid, Ts, panels=None, tag='sim'):
    work = sky2.HERE / 'work' / sky; work.mkdir(parents=True, exist_ok=True)
    for T in Ts:
        s = simulate(sky, T, panels=panels); d = sim.direct(sid, T, work); rows = []
        print('T=%d ' % T, '  '.join('%s %.1f' % (k, np.abs(s[k].astype(int) - d[k]).mean()) for k in s))
        for k in s: rows.append(np.concatenate([d[k], np.full((views.H, 6, 3), 60, np.uint8), s[k]], 1))
        Image.fromarray(np.concatenate(rows)).save(work / ('%s_%d.png' % (tag, T)))
if __name__ == '__main__': compare('ocean', 5, [int(x) for x in sys.argv[1:]], ocean_panels)
