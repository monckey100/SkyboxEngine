"""What the game should show: rebuilds camera views of a baked sky (sky file + pack textures) at world time T the
way SkyboxEngine + vanilla draw it (motion per ENGINE_SPEC.md, solid base first, then see-through layers far to
near, lines as flat quads), and compares them with the original shader rendered at the same time.
usage: sim.py <sky> <shader id> <T ticks> [<T ticks> ...]  -> work/<sky>/sim_<T>.png + mean differences"""
import json, subprocess, sys
from pathlib import Path
import numpy as np, yaml
from PIL import Image
from disp import qmat, roty, rotx, light, TILT
from prism import model_pts
import sky2, views

def quat_axis(axis, a):
    axis = np.array(axis, float); axis /= np.linalg.norm(axis); s = np.sin(a / 2)
    return [axis[0] * s, axis[1] * s, axis[2] * s, np.cos(a / 2)]
def qmul(a, b):
    x1, y1, z1, w1 = a; x2, y2, z2, w2 = b
    return [w1*x2 + x1*w2 + y1*z2 - z1*y2, w1*y2 - x1*z2 + y1*w2 + z1*x2, w1*z2 + x1*y2 - y1*x2 + z1*w2, w1*w2 - x1*x2 - y1*y2 - z1*z2]

def clock_value(c, T):
    f = (T % 24000) / c['period']; f -= np.floor(f)
    if c.get('steps', 0): f = np.floor(f * c['steps']) / c['steps']
    return c.get('offset', 0) + c.get('amount', 0) * f, f

def tex_at(model, T):
    """texture (RGBA float) of an item model at time T (client animation by mcmeta, linear interpolation)"""
    rel = model.split('skyboxengine:baked/')[1]
    p = sky2.ASSETS / 'textures/item/baked' / (rel + '.png')
    im = np.asarray(Image.open(p).convert('RGBA')).astype(float) / 255
    mc = p.with_name(p.name + '.mcmeta')
    if not mc.exists(): return im
    a = json.loads(mc.read_text())['animation']; W = im.shape[1]; n = im.shape[0] // a.get('height', min(W, a.get('width', W)))
    H = im.shape[0] // n; ft = a['frametime']; k = (T // ft) % n; fr = (T % ft) / ft
    f0 = im[H * k:H * (k + 1)]; f1 = im[H * ((k + 1) % n):H * ((k + 1) % n + 1)]
    return f0 * (1 - fr) + f1 * fr if a.get('interpolate') else f0

def item_quad(e, D, parent):
    L, S, R, Tr = qmat(e['left']), np.array(e['scale']), qmat(e['right']), np.array(e['translation'])
    A = L @ np.diag(S * D) @ R
    q0, e1, e2, n = model_pts(TILT if parent == 'wall' else 0)
    P0 = A @ q0 + Tr * D
    return P0, A @ e1, A @ e2, light(np.linalg.inv(A).T @ np.array([0, 1.0, 0]))

def raycast(dirs, P0, E1, E2):
    n = np.cross(E1, E2)
    t = (P0 @ n) / (dirs @ n)
    rel = dirs * t[..., None] - P0
    G = np.array([[E1 @ E1, E1 @ E2], [E1 @ E2, E2 @ E2]]); Gi = np.linalg.inv(G)
    r1, r2 = rel @ E1, rel @ E2
    a = Gi[0, 0] * r1 + Gi[0, 1] * r2; b = Gi[1, 0] * r1 + Gi[1, 1] * r2
    ok = (t > 0) & (a >= 0) & (a < 1) & (b >= 0) & (b < 1)
    return ok, t, a, b

def simulate(sky, T, line_fn=None):
    doc = yaml.safe_load((sky2.SKYDIR / (sky + '.yml')).read_text())
    D = 1.0
    out = {}
    for k, (yw, pt) in views.VIEWS.items():
        P0v, E1v, E2v = views.view_plane(yw, pt)
        u, v = np.meshgrid((np.arange(views.W) + .5) / views.W, (np.arange(views.H) + .5) / views.H)
        dirs = P0v[None, None] + u[..., None] * E1v + v[..., None] * E2v
        layers_hits = []     # (distance-ish, rgba image, mask)
        for L in doc['layers']:
            dist = L.get('distance', 1.0)
            if 'lines' in L:
                if line_fn is None: continue
                for (a, b, w, argb) in line_fn(T):
                    a, b = np.array(a), np.array(b); r = D * dist
                    A_, B_ = a * r, b * r; e = B_ - A_; mid = (a + b) / np.linalg.norm(a + b)
                    Wv = np.cross(mid, e); Wv = Wv / np.linalg.norm(Wv) * w * r
                    P0 = A_ - Wv / 2
                    ok, t, aa, bb = raycast(dirs, P0, Wv, e)
                    col = np.zeros(dirs.shape[:2] + (4,)); al = ((argb >> 24) & 255) / 255
                    if al < 0.1: continue
                    col[..., 0] = ((argb >> 16) & 255) / 255; col[..., 1] = ((argb >> 8) & 255) / 255; col[..., 2] = (argb & 255) / 255; col[..., 3] = al
                    layers_hits.append((t, col, ok, False, np.linalg.norm((A_ + B_) / 2)))
                continue
            mo = L.get('motion')
            for e in L['items']:
                e = dict(e)
                if mo and mo['kind'] in ('turn', 'spin'):
                    val, _ = clock_value(mo['clock'], T); q = quat_axis(mo['axis'], val)
                    if mo['kind'] == 'turn':
                        e['left'] = qmul(q, e['left']); e['translation'] = list(qmat(q) @ np.array(e['translation']))
                    else:
                        e['right'] = qmul(e['right'], q)
                model = e['model']
                if mo and mo['kind'] == 'frames':
                    _, f = clock_value(mo['clock'], T); n = sum(1 for _ in (sky2.ASSETS / 'textures/item/baked').glob(model.split('skyboxengine:baked/')[1][:-3] + 'f*.png'))
                    model = e['frames'] % int(np.floor(f * n))
                parent = 'wall' if '/wall' in model else 'cap'
                if 'panel' in model.split('/')[-1] or model.split('/')[-2].startswith('panel'): parent = 'cap'
                P0, E1, E2, b = item_quad(e, D * dist, parent)
                ok, t, aa, bb = raycast(dirs, P0, E1, E2)
                tex = tex_at(model, T)
                th_, tw_ = tex.shape[:2]
                px = np.clip((aa * tw_).astype(int), 0, tw_ - 1); py = np.clip((bb * th_).astype(int), 0, th_ - 1)
                col = tex[py, px].copy(); col[..., :3] *= b
                if e.get('tint') and mo and mo['kind'] == 'pulse':
                    _, f = clock_value(mo['clock'], T); c_ = mo['clock']
                    col[..., :3] *= np.clip(c_['offset'] + c_['amount'] * np.cos(2 * np.pi * (f + mo.get('phase', 0))), 0, 1)
                elif e.get('tint') and 'tint_fn' in globals(): col[..., :3] *= tint_fn(L['id'], T)
                opaque = tex.shape[2] == 4 and tex[..., 3].min() >= 1.0
                layers_hits.append((t, col, ok & (col[..., 3] >= 0.1), opaque, np.linalg.norm(P0 + (E1 + E2) / 2)))
        img = np.zeros(dirs.shape[:2] + (3,)); depth = np.full(dirs.shape[:2], np.inf)
        for t, col, ok, opq, _ in layers_hits:            # solid pass: nearest opaque
            if not opq: continue
            m = ok & (t < depth); img[m] = col[m, :3]; depth[m] = t[m]
        trans = [h for h in layers_hits if not h[3]]
        trans.sort(key=lambda h: -h[4])                # the game's order: distance to the quad's centre, depth written
        for t, col, ok, opq, _ in trans:
            m = ok & (t < depth * 1.00001); depth[m] = t[m]
            a = col[..., 3:4]
            img[m] = img[m] * (1 - a[m]) + col[m, :3] * a[m]
        out[k] = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    return out

def direct(shader_id, T, work):
    glsl = work / ('direct_%d.glsl' % shader_id)
    subprocess.run([sys.executable, str(sky2.HERE / 'skyglsl.py'), str(shader_id), str(glsl)], check=True)
    jobs = work / 'views_jobs.txt'; views.jobs(str(jobs))
    out = work / ('direct_%d' % T)
    r = subprocess.run([sky2.JAVA, '-cp', sky2.CP, 'SkyRender', str(glsl), str(jobs), str(out), str(shader_id), '2',
                        repr((T % 24000) / 24000.0), '0', '1', '1', '1', '1', '1'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stdout + r.stderr)
    return {k: np.asarray(Image.open(out / ('view_' + k) / 'f0000.png').convert('RGB')) for k in views.VIEWS}

def compare(sky, shader_id, Ts, line_fn=None):
    work = sky2.HERE / 'work' / sky; work.mkdir(parents=True, exist_ok=True)
    for T in Ts:
        sim = simulate(sky, T, line_fn); dr = direct(shader_id, T, work)
        rows = []; msg = []
        for k in views.VIEWS:
            d = np.abs(sim[k].astype(int) - dr[k].astype(int)).mean(); msg.append('%s %.2f' % (k, d))
            rows.append(np.concatenate([dr[k], np.full((views.H, 6, 3), 60, np.uint8), sim[k]], 1))
        Image.fromarray(np.concatenate(rows, 0)).save(work / ('sim_%d.png' % T))
        print('T=%d  ' % T + '  '.join(msg))

if __name__ == '__main__':
    compare(sys.argv[1], int(sys.argv[2]), [int(x) for x in sys.argv[3:]])
