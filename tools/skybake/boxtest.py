"""Does the sky box shape show? One ocean moment baked on an N-sided drum, seen aimed at a corner."""
import subprocess, sys, shutil
import numpy as np, sky2, views
from PIL import Image, ImageDraw, ImageFont
W, H, T, D = 960, 540, 3600, 110.0      # D blocks = 8 chunks * 16 * 0.86
work = sky2.HERE / 'work' / 'boxtest'; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
glsl = work / 'o.glsl'; subprocess.run([sys.executable, 'skyglsl.py', '5', str(glsl)], check=True)
def shader(jobs):
    f = work / 'jobs.txt'
    f.write_text(''.join(' '.join([n, str(w), str(h)] + ['%.9f' % x for x in list(P) + list(a) + list(b)]) + '\n' for n, w, h, P, a, b in jobs))
    r = subprocess.run([sky2.JAVA, '-cp', sky2.CP, 'SkyRender', str(glsl), str(f), str(work), '5', '2', repr(T / 24000), '0', '1', '1', '1', '1', '1'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
    return {j[0]: np.asarray(Image.open(work / j[0] / 'f0000.png').convert('RGB')) for j in jobs}
def drum(N, px):                        # px = texels across a 60 degree wall (same density for any N)
    V = [np.array([np.sin(2 * np.pi * i / N), 0, np.cos(2 * np.pi * i / N)]) for i in range(N)]
    up = np.array([0, 1.0, 0]); q = []
    for i in range(N):
        c0, c1 = V[i], V[(i + 1) % N]; q.append(('w%d_%d_%d' % (N, px, i), px * 6 // N, px * 2, c1 + up, c0 - c1, -2 * up))
    for s in (1, -1): q.append(('c%d_%d_%d' % (N, px, s), px * 2, px * 2, np.array([-1.0, s, -1]), np.array([2.0, 0, 0]), np.array([0, 0, 2.0])))
    return q
def rays(yaw, pitch):
    P0, a, b = views.view_plane(yaw, pitch); u, v = np.meshgrid((np.arange(W) + .5) / W, (np.arange(H) + .5) / H)
    return P0 + u[..., None] * a + v[..., None] * b
def look(d, quads, tex, eye=np.zeros(3), ground=None):
    img = np.zeros((H, W, 3)); best = np.full((H, W), np.inf)
    for n, w, h, P, a, b in quads:
        nn = np.cross(a, b)
        with np.errstate(all='ignore'): t = ((P - eye) @ nn) / (d @ nn)
        r = eye + d * t[..., None] - P; x, y = r @ a / (a @ a), r @ b / (b @ b)
        ok = (t > 0) & (x >= -1e-9) & (x <= 1 + 1e-9) & (y >= -1e-9) & (y <= 1 + 1e-9) & (t < best)
        img[ok] = tex[n][np.clip((y[ok] * h).astype(int), 0, h - 1), np.clip((x[ok] * w).astype(int), 0, w - 1)]; best[ok] = t[ok]
    return land(img, d, best, eye, ground)
def land(img, d, best, eye, ground):    # flat land `ground` blocks under the eye, loaded 8 chunks out
    if ground is None: return img
    with np.errstate(all='ignore'): t = (-ground / D - eye[1]) / d[..., 1]
    p = (eye + d * np.where(t > 0, t, 0)[..., None]) * D
    ok = (t > 0) & (t < best) & (np.abs(p[..., 0]) < 128) & (np.abs(p[..., 2]) < 128)
    c = ((np.floor(p[..., 0] / 8) + np.floor(p[..., 2] / 8)) % 2)[..., None] * np.array([10, 14, 8]) + np.array([84, 124, 58]); img[ok] = c[ok]; return img
sets = {(N, px): drum(N, px) for N, px in ((6, 256), (6, 512), (12, 512))}
cams = {'up': (0, -42), 'level': (0, 4)}
jobs = sum(sets.values(), []) + [('v_' + k, W, H) + views.view_plane(*c) for k, c in cams.items()]
tex = shader(jobs); inf = np.full((H, W), np.inf); o = np.zeros(3)
up, lv = rays(*cams['up']), rays(*cams['level'])
tp = np.array([0, 1.4, -3.7]) / D       # third person: 4 blocks behind, a little above
rows = [[('Original shader, looking up at a corner', tex['v_up'].astype(float)), ('Baked, 256 px walls (size used so far)', look(up, sets[6, 256], tex)), ('Baked, 512 px walls', look(up, sets[6, 512], tex))],
        [('Original shader, third person', tex['v_level'].astype(float)), ('Baked 512, first person', look(lv, sets[6, 512], tex)), ('Baked 512, third person', look(lv, sets[6, 512], tex, tp))],
        [('Original, standing 25 blocks above flat land', land(tex['v_level'].astype(float), lv, inf, o, 25)), ('Baked, 6 sides (now)', look(lv, sets[6, 512], tex, o, 25)), ('Baked, 12 sides', look(lv, sets[12, 512], tex, o, 25))]]
rows[1][0] = ('Original shader, level', rows[1][0][1])
font = ImageFont.truetype('arial.ttf', 26); sheet = Image.new('RGB', (W * 3 + 16, (H + 40) * 3), (20, 20, 20)); dr = ImageDraw.Draw(sheet)
for r, row in enumerate(rows):
    for c, (lab, im) in enumerate(row):
        x, y = c * (W + 8), r * (H + 40); dr.text((x + 10, y + 5), lab, font=font, fill='white'); sheet.paste(Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)), (x, y + 38))
        print('%-48s diff to original %.2f' % (lab, np.abs(im - row[0][1]).mean()))
sheet.save(work / 'ocean_box_test.png')
