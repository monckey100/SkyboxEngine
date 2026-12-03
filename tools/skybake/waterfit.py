import subprocess, shutil
import numpy as np, sky2, skyglsl
from PIL import Image
work = sky2.HERE / 'work' / 'waterfit'; P = 300
def water_glsl(body=None):
    """the ocean shader with waves that repeat exactly: wave phase = BaseColorU.r (0..1 of a 15 s loop), no drift"""
    skyglsl.seen.clear(); t = skyglsl.build(5)
    a = "GameTime * 1000 * timeMultiplier"; assert t.count(a) == 2
    t = t.replace(a, "6.2831853 * floor(timeMultiplier * %.6f + 0.5) * BaseColorU.r" % (1000 * P / 24000 / (2 * np.pi)))
    b = "vec3(iTime * 0.2, CAMERA_HEIGHT, 1)"; assert t.count(b) == 1
    t = t.replace(b, "vec3(0.0, CAMERA_HEIGHT, 1)")
    m = "vec3 p = P0 + uv.x * E1 + (1.0 - uv.y) * E2;"; i = t.index(m); e = t.index('\n', i)
    if body: t = t[:i] + body + t[e:]
    return t
def shot(g, name, T, ph, w=96, h=64, ss=2):
    j = work / 'j.txt'; j.write_text('%s %d %d 0 0 0 1 0 0 0 1 0\n' % (name, w, h))
    r = subprocess.run([sky2.JAVA, '-cp', sky2.CP, 'SkyRender', str(g), str(j), str(work), '5', str(ss), repr(T / 24000), '0', '1', repr(ph), '1', '1', '1'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
    return np.asarray(Image.open(work / name / 'f0000.png').convert('RGB')).astype(float)
if __name__ == '__main__':
    shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True); g = work / 'w.glsl'
    g.write_text(water_glsl("float az = uv.x * 6.2831853, el = -uv.y * uv.y * 0.87; vec3 p = vec3(sin(az) * cos(el), sin(el), cos(az) * cos(el));"), encoding='utf-8')
    Ts = (6000, 2400, 9000, 800, 11400, 150, 11900, 12300, 23700, 18000); phs = np.arange(6) / 6
    X = {T: np.stack([shot(g, 's', T, p) for p in phs]) for T in Ts}; H, W = 64, 96
    uy = 1 - (np.arange(H) + .5) / H; el = np.degrees(uy ** 2 * .87); az = (np.arange(W) + .5) / W * 2 * np.pi
    # mask: how dark a facet is at noon, against its own elevation's range
    L = X[6000].mean(-1); hi = np.percentile(L, 96, axis=(0, 2))[None, :, None]; lo = np.percentile(L, 2, axis=(0, 2))[None, :, None]
    dark = np.clip((hi - L) / (hi - lo), 0, 1); dark[dark < .1] = 0
    kn = [0, 1.5, 4, 9, 18, 50]; E = np.stack([np.interp(el, kn, np.eye(len(kn))[i]) for i in range(len(kn))])
    A = np.stack([np.maximum(np.cos(az), 0) ** 2, np.maximum(-np.cos(az), 0) ** 2, np.sin(az) ** 2])
    w = (E[:, None, :, None] * A[None, :, None, :]).reshape(-1, H, W)
    rows = []
    for T in Ts:
        for nd in (1, len(kn)):      # one dark colour, or one per elevation
            Dm = [dark] if nd == 1 else [dark * E[i][None, :, None] for i in range(nd)]
            M = np.concatenate([(w[None] * (1 - dark)[:, None]).transpose(0, 2, 3, 1).reshape(-1, len(w)), np.stack(Dm, -1).reshape(-1, nd)], 1)
            c = np.clip(np.linalg.lstsq(M, X[T].reshape(-1, 3), rcond=None)[0], 0, 255); R = (M @ c).reshape(X[T].shape)
            e = np.abs(R - X[T]); f = np.abs(X[T] - X[T].mean((0, 2), keepdims=True))
            print('tick %5d, %d dark colour(s): mean error %.1f (a flat sea would be %.1f)  p99 %.0f' % (T, nd, e.mean(), f.mean(), np.percentile(e, 99)))
        rows.append(np.concatenate([X[T][0], R[0]], 1))
    Image.fromarray(np.concatenate(rows[:8], 0).astype(np.uint8)).resize((W * 8, H * 8 * 4 // 2)).save(work / 'cmp.png')
