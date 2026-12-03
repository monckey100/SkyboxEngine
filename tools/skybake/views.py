"""Camera views for checking a baked sky: direct shader views (jobs for SkyRender) and the same views rebuilt
from the baked faces by ray casting (nearest texel, as the game samples item textures)."""
import json, sys
import numpy as np
from PIL import Image
VIEWS = {'north': (180, 0), 'east': (-90, 0), 'south': (0, 0), 'west': (90, 0), 'up': (0, -89), 'down': (0, 89),
         'ne_up': (-135, -40), 'sw_down': (45, 30)}
W, H, FOV = 480, 270, 70
def basis(yaw, pitch):
    y, p = np.radians(yaw), np.radians(pitch)
    fwd = np.array([-np.sin(y) * np.cos(p), -np.sin(p), np.cos(y) * np.cos(p)])  # MC: yaw 0 = +Z, pitch + = down
    right = np.cross(fwd, [0, 1, 0]); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    return fwd, right, up
def view_plane(yaw, pitch):
    fwd, right, up = basis(yaw, pitch)
    th = np.tan(np.radians(FOV / 2)); tw = th * W / H
    P0 = fwd - right * tw + up * th
    return P0, right * 2 * tw, -up * 2 * th
def jobs(path):
    with open(path, 'w') as o:
        for k, (yw, pt) in VIEWS.items():
            P0, E1, E2 = view_plane(yw, pt)
            o.write(' '.join(['view_' + k, str(W), str(H)] + ['%.9f' % x for x in list(P0) + list(E1) + list(E2)]) + '\n')
def rebuild(faces_json, facedir, frame=0):
    faces = json.load(open(faces_json)); tex = {}
    for f in faces:
        tex[f['name']] = np.asarray(Image.open('%s/%s/f%04d.png' % (facedir, f['name'], frame)).convert('RGB'))
    out = {}
    for k, (yw, pt) in VIEWS.items():
        P0, E1, E2 = view_plane(yw, pt)
        u, v = np.meshgrid((np.arange(W) + .5) / W, (np.arange(H) + .5) / H)
        d = P0[None, None] + u[..., None] * E1 + v[..., None] * E2
        img = np.zeros((H, W, 3), np.uint8); best = np.full((H, W), np.inf)
        for f in faces:
            Q0, Q1, Q2 = (np.array(f[x]) for x in ('P0', 'P1', 'P2'))
            e1, e2 = Q1 - Q0, Q2 - Q0; n = np.cross(e1, e2)
            t = (Q0 @ n) / (d @ n)
            hit = d * t[..., None]
            rel = hit - Q0
            # solve rel = a e1 + b e2 (least squares on the plane)
            G = np.array([[e1 @ e1, e1 @ e2], [e1 @ e2, e2 @ e2]]); Gi = np.linalg.inv(G)
            r1, r2 = rel @ e1, rel @ e2
            a = Gi[0, 0] * r1 + Gi[0, 1] * r2; b = Gi[1, 0] * r1 + Gi[1, 1] * r2
            ok = (t > 0) & (a >= 0) & (a <= 1) & (b >= 0) & (b <= 1) & (t < best)
            T = tex[f['name']]; th_, tw_ = T.shape[:2]
            px = np.clip((a * tw_).astype(int), 0, tw_ - 1); py = np.clip((b * th_).astype(int), 0, th_ - 1)
            img[ok] = T[py[ok], px[ok]]; best[ok] = t[ok]
        assert np.isfinite(best).all(), 'hole in the sky box in view ' + k
        out[k] = img
    return out
if __name__ == '__main__':
    if sys.argv[1] == 'jobs': jobs(sys.argv[2])
    else:
        faces_json, facedir, viewdir, outpng = sys.argv[2:6]
        reb = rebuild(faces_json, facedir)
        rows = []; diffs = []
        for k in VIEWS:
            direct = np.asarray(Image.open('%s/view_%s/f0000.png' % (viewdir, k)).convert('RGB'))
            dd = np.abs(direct.astype(int) - reb[k].astype(int)).mean(); diffs.append((k, dd))
            rows.append(np.concatenate([direct, np.full((H, 8, 3), 40, np.uint8), reb[k]], 1))
        Image.fromarray(np.concatenate([np.concatenate([r, np.full((8, r.shape[1], 3), 40, np.uint8)], 0) for r in rows], 0)).save(outpng)
        for k, dd in diffs: print('%-8s mean diff %.2f / 255' % (k, dd))
