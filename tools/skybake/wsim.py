"""Weather skies: simulator (the plugin's own colours) against magika.glsl / sea.glsl. usage: wsim.py sky:T:clock:show ..."""
import subprocess, sys
import numpy as np, yaml
from PIL import Image
import sky2, views, stacksim, sim, skyglsl
from stacksim import panel
CLS = r'C:/Users/Admin/Documents/minecraftplugins/SkyboxEngine/build/classes/java/main'
SKIES = ['magika_aurora', 'magika_starfall', 'magika_eclipse', 'sea_squall', 'sea_doldrums', 'sea_tide', 'sea_kraken']
fr = lambda v: v - np.floor(v)
def h1(x): h = fr(x * .1031); h *= h + 33.33; h *= h + h; return fr(h)
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); nrm = lambda v: np.array(v) / np.linalg.norm(v)
def comet_sky(d, ps): u = np.clip(nrm(d)[1] / .9, 0, 1); return np.array([.020, .030, .070]) + (np.array([.004, .006, .020]) - np.array([.020, .030, .070])) * u * u * (3 - 2 * u) + np.array([.03, .05, .08]) * ps
def lines(mode, T, I, F):                           # mirrors WeatherScript
    if mode != 1: return {}
    out = {'meteors': [], 'comet': []}; sec = T / 20
    for k in range(6):
        loc = sec * .45 + k * .618; ph = fr(loc); s = (np.floor(loc) * 7 + k * 13) % 4096
        if ph > .35 or h1(s + 5.3) > I * .9: continue
        a = (h1(s) - .5) * 2 * np.pi; y = .25 + .7 * h1(s + 1.7); c = np.sqrt(1 - y * y); p = ph / .35; f = np.array([np.cos(a) * c, y, np.sin(a) * c])
        go = nrm(np.cross(f, [0, 1, 0])) * (.8 if h1(s + 3.1) > .5 else -.8) + [0, -.45, 0]; t = max(p - .18, 0)
        for q in range(3):
            al = (.3 + .7 * (q + .7) / 3) * (1 - p)
            if al >= .1: out['meteors'].append((nrm(f + go * (t + (p - t) * q / 3) * .45), nrm(f + go * (t + (p - t) * (q + 1) / 3) * .45), .0035, (al, (.9, .95, 1))))
    ps = sm(0, .1, F) * (1 - sm(.9, 1, F)) if F > 0 else 0
    if ps > 0:
        A, B = nrm([1.5 - 2 * F, .6, .45]), nrm([1 - 2 * F, .55, .45]); L = np.linalg.norm(A - B); cut = [0, 0.02, 0.08, 0.25, 0.5, 0.72, 0.86, 0.94, 0.98, 1]; und = [0.] * 9
        for g, h in enumerate((0.060, 0.044, 0.032, 0.022, 0.014, 0.008, 0.004, 0.002)):
            for n in range(9):
                t0, t1 = cut[n], cut[n + 1]; t = (t0 + t1) / 2; r = np.hypot(h * .8, L * L * t * (1 - t) / 2); q = np.hypot(h * .8, L * (1 - t)); want = (np.exp(-260 * r) + .25 * np.exp(-30 * r) - np.exp(-260 * q) - .25 * np.exp(-30 * q)) * (.2 + .8 * t) * ps; v = want - und[n]
                if v < .003: continue
                und[n] = want; al = max(v, .102); out['comet'].append((nrm(A + (B - A) * t0) * (1 - g * .004), nrm(A + (B - A) * t1) * (1 - g * .004), 2 * h, (al, tuple(np.array([.75, .9, 1]) * v / al + comet_sky(A + (B - A) * t, ps)))))
    return out
def run(sky, T, clock, show):
    mode = SKIES.index(sky); doc = yaml.safe_load((sky2.SKYDIR / (sky + '.yml')).read_text()); I, F = min(show / 200, 1), max(0, (show - 200) / 55)
    r = subprocess.run([sky2.JAVA, '-cp', CLS, 'SkyCols.java', str(mode), str(T), str(clock), str(show)] + [str(v) for v in doc['script']['faces']], capture_output=True, text=True, cwd=sky2.HERE)
    if r.returncode: raise SystemExit(r.stderr)
    C = [np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)]) / 255 for c in r.stdout.split()]
    a = clock / 24000 * 2 * np.pi; sx, sy = np.cos(a), np.sin(a); az, el = (np.pi / 2 if sx >= 0 else -np.pi / 2), np.arctan2(sy, abs(sx)); z = (1 - I) * .16
    pans = lambda T: {'sun': panel(az, el, np.radians(44), .80), 'corona': panel(az, el, np.radians(44), .79), 'cover': panel(np.arctan2(sx, z), np.arctan2(sy, np.hypot(sx, z)), np.radians(8), .76)}
    if mode == 1:
        hd = nrm([1 - 2 * F, .55, .45]); pans0 = pans; pans = lambda T: {**pans0(T), 'comethead': panel(np.arctan2(hd[0], hd[2]), np.arcsin(hd[1]), .32, .88)}
    R = lambda i: r.stdout.split()[i]
    hide = [] if (mode == 2 or sy > -.1) else ['sun']; hide += ['crown', 'crowntop', 'comethead'] if F <= 0 else []; hide += ['stars'] if (mode == 2 and I < .65) or (mode > 2 and (I > .9 or np.sin(a) > .17)) else []
    V = dict(views.VIEWS); V.pop('down'); V.pop('sw_down')
    if mode == 5: V['up'] = (31, -15)
    elif mode == 1: V['up'] = (0, -45)
    elif sy > 0: V['up'] = (-90 if sx >= 0 else 90, -np.degrees(el))
    s = stacksim.simulate(sky, T, V, pans, C, lines(mode, T, I, F), hide)
    work = sky2.HERE / 'work' / 'wsim'; work.mkdir(parents=True, exist_ok=True); sid = (18, 19, 20, 21, 22, 23, 24)[mode]; skyglsl.seen.clear(); g = work / 'g.glsl'; g.write_text(skyglsl.build(sid), encoding='utf-8'); j = work / 'j.txt'
    with open(j, 'w') as o:
        for k, (yw, pt) in V.items(): o.write(' '.join(['v_' + k, str(views.W), str(views.H)] + ['%.9f' % x for v in views.view_plane(yw, pt) for x in v]) + '\n')
    r = subprocess.run([sky2.JAVA, '-cp', sky2.CP, 'SkyRender', str(g), str(j), str(work), str(sid), '2', repr(T / 24000), '0', '1', repr((clock // 255) / 255), repr((clock % 255) / 255), repr(show / 255), '1'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stdout[-2000:] + r.stderr[-1000:])
    rows = []; msg = []
    for k in V:
        d = np.asarray(Image.open(work / ('v_' + k) / 'f0000.png').convert('RGB')); msg.append('%s %.1f' % (k, np.abs(d.astype(int) - s[k]).mean())); rows.append(np.concatenate([d, np.full((views.H, 4, 3), 60, np.uint8), s[k]], 1))
    print(sky, T, clock, show, ' '.join(msg)); return np.concatenate([rows[0], rows[1], rows[-2], rows[-1]], 0)
if __name__ == '__main__':
    out = [run(*[a.split(':')[0]] + [int(x) for x in a.split(':')[1:]]) for a in sys.argv[2:]]
    n = (len(out) + 1) // 2; out += [np.zeros_like(out[0])] * (2 * n - len(out)); Image.fromarray(np.concatenate([np.concatenate(out[2 * i:2 * i + 2], 1) for i in range(n)], 0)).save(sky2.HERE / 'work' / sys.argv[1])
