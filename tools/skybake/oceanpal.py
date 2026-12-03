"""Ocean sky: fixed see-through masks whose colours follow the clock. This file: the masks and the colour fit."""
import subprocess, shutil, sys
import numpy as np, sky2, skyglsl
from PIL import Image
WORK = sky2.HERE / 'work' / 'oceanpal'
N = 960; NPH = 3; WP = 200                       # colour samples a day; wave phases; wave loop in ticks
SEL = [90, 45, 24, 13, 7, 3.2, 1.1, 0]           # mask elevations, far to near (first = the solid base)
WEL = [90, 24, 11, 5, 2, .7, 0]                  # degrees below the horizon

def lobes(az):
    c = np.cos(az); return np.stack([np.maximum(-c, 0) ** 2, np.maximum(c, 0) ** 2, np.sin(az) ** 2])     # N S side
def masks(az, el, knots, columns=False):
    """list of (name, weight) for direction arrays; weights sum to 1"""
    k = np.array(knots[::-1], float); L = lobes(az); out = []
    if columns:                                  # narrow glitter columns under sun and moon
        nc = np.stack([np.exp(-(np.angle(np.exp(1j * (az - np.pi))) / np.radians(6.5)) ** 2), np.exp(-(np.angle(np.exp(1j * az)) / np.radians(6.5)) ** 2)])
        L = np.concatenate([L * (1 - nc.sum(0)), nc])
    for i, kn in enumerate(knots):
        e = np.interp(el, k, np.eye(len(k))[len(k) - 1 - i])
        if i == 0: out.append(('%g' % kn, e)); continue
        for j, l in enumerate(L): out.append(('%g%s' % (kn, 'NSEns'[j]), e * l))
    return out
def alphas(w):
    """back to front alphas of a partition of unity (the first is solid)"""
    a = []; cum = 0
    for i, x in enumerate(w): cum = cum + x; a.append(np.ones_like(x) if i == 0 else np.where(cum > 1e-6, x / np.maximum(cum, 1e-6), 0))
    return a
def effective(al):
    """share of each mask in the final colour (alphas under 0.1 are dithered, so right on average)"""
    out = [None] * len(al); rest = 1.0
    for i in range(len(al) - 1, -1, -1): out[i] = al[i] * rest; rest = rest * (1 - al[i])
    return out

TONE = "aces_tonemapOcean"
def shader(body, nosky=True, wave=True):
    skyglsl.seen.clear(); t = skyglsl.build(5)
    def rep(a, b, n=1):
        nonlocal t
        assert t.count(a) == n, (t.count(a), a); t = t.replace(a, b)
    if nosky:
        rep("    C += getOceanClouds(ray, sunDir);\n    C += getNightSky(ray, sunDir);", "    float nf = smoothstep(0.1, -0.15, sunDir.y);\n    C += nf * (vec3(0.005, 0.007, 0.02) * (1.0 + 0.5 * max(ray.y, 0.0)) + vec3(0.15, 0.08, 0.04) * exp(-max(ray.y, 0.0) * 8.0) * 0.06);")
        rep("getAtmosphereOcean(ray, sunDir) + getSunOcean(ray, sunDir)", "getAtmosphereOcean(ray, sunDir)")
    if wave:                                      # waves that repeat exactly; BaseColorU.r = loop phase
        rep("GameTime * 1000 * timeMultiplier", "6.2831853 * floor(timeMultiplier * %.6f + 0.5) * BaseColorU.r" % (1000 * WP / 24000 / (2 * np.pi)), 2)
        rep("vec3(iTime * 0.2, CAMERA_HEIGHT, 1)", "vec3(0.0, CAMERA_HEIGHT, 1)")
        rep("getSunOcean(R, sunDir) + getOceanClouds(R, sunDir)", "min(getSunOcean(R, sunDir), 3.0)")
    if body:
        m = "vec3 p = P0 + uv.x * E1 + (1.0 - uv.y) * E2;"; i = t.index(m); e = t.index('\n', i); t = t[:i] + body + t[e:]
    return t
def run(g, name, w, h, t0, dt, n, ph=0.0, ss=1, jobs=None):
    j = WORK / 'j.txt'; j.write_text(jobs or '%s %d %d 0 0 0 1 0 0 0 1 0\n' % (name, w, h))
    r = subprocess.run([sky2.JAVA, '-cp', sky2.CP, 'SkyRender', str(g), str(j), str(WORK), '5', str(ss), repr(t0), repr(dt), str(n), repr(ph), '1', '1', '1'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
    return np.stack([np.asarray(Image.open(WORK / name / ('f%04d.png' % k)).convert('RGB')) for k in range(n)]) if not jobs else None
SW, SH, WW, WH = 96, 56, 120, 60
def grid(w, h, sign):
    uy = 1 - (np.arange(h) + .5) / h; el = np.degrees(uy ** 2 * (np.pi / 2 if sign > 0 else .87)); az = (np.arange(w) + .5) / w * 2 * np.pi
    return np.meshgrid(az, el)
def data():
    f = WORK / 'data.npz'
    if f.exists(): d = np.load(f); return d['S'], d['W']
    shutil.rmtree(WORK, ignore_errors=True); WORK.mkdir(parents=True); g = WORK / 'g.glsl'
    g.write_text(shader("float az = uv.x * 6.2831853, el = uv.y * uv.y * 1.5707963; vec3 p = vec3(sin(az) * cos(el), sin(el), cos(az) * cos(el));"), encoding='utf-8')
    S = run(g, 's', SW, SH, 0.0, 1 / N, N)
    g.write_text(shader("float az = uv.x * 6.2831853, el = -uv.y * uv.y * 0.87; vec3 p = vec3(sin(az) * cos(el), sin(el), cos(az) * cos(el));"), encoding='utf-8')
    W = np.stack([run(g, 'w%d' % k, WW, WH, 0.0, 1 / N, N, k / NPH, 2) for k in range(NPH)])
    np.savez_compressed(f, S=S, W=W); return S, W
def fit_sky(S):
    az, el = grid(SW, SH, 1); m = masks(az, el, SEL); X = np.stack(effective(alphas([w for _, w in m])), -1).reshape(-1, len(m))
    wt = np.sqrt(np.cos(np.radians(el)).ravel() * 0 + 1)
    reg = 1e-3 * np.eye(len(m)); P = np.linalg.solve(X.T @ X + reg, X.T)
    c = np.clip(np.einsum('kp,tpc->tkc', P, S.reshape(len(S), -1, 3).astype(float)), 0, 255)
    e = np.abs(np.einsum('pk,tkc->tpc', X, c) - S.reshape(len(S), -1, 3))
    return [n for n, _ in m], c, e
def dark_of(L, hi, lo): return np.clip((hi - L) / np.maximum(hi - DK, 8), 0, 1)     # share of ONE dark colour over the crest colour: follows the base all day
DK = 14.0
def water_ref(W):
    """per elevation: brightness of crests and troughs at noon, and the trough colour"""
    N0 = W[:, N // 4].astype(float); L = N0.mean(-1)
    hi = np.maximum(np.percentile(L, 99.7, axis=(0, 2)) * (1 + .12 * np.clip(grid(WW, WH, -1)[1][:, 0] / 6, 0, 1)), 95); lo = np.percentile(L, 3, axis=(0, 2)); D = dark_of(L, hi[None, :, None], lo[None, :, None])
    sh = np.stack([(N0[..., c] * (D > .75)).sum((0, 2)) / np.maximum((D > .75).sum((0, 2)), 1) for c in range(3)], -1)
    return hi, lo, sh, D
def fit_water(W):
    hi, lo, sh, D = water_ref(W); sh = np.ones_like(sh); az, el = grid(WW, WH, -1); m = masks(az, el, WEL, True)
    E = np.stack(effective(alphas([w for _, w in m])), -1); K = E.shape[-1]
    sh = sh / sh.max()
    c = np.zeros((N, K + 1, 3)); err = np.zeros((N,)); 
    for ch in range(3):
        X = np.concatenate([(E[None] * (1 - D)[..., None]), (D * sh[None, :, None, ch])[..., None]], -1).reshape(-1, K + 1)
        Y = W[..., ch].transpose(1, 0, 2, 3).reshape(N, -1).astype(float); XY = Y @ X; XX = X.T @ X
        # the glitter columns start from the colour of the sea beside them, so empty ones stay invisible
        M = np.zeros((K + 1, K + 1)); 
        for i, (nm, _) in enumerate(m): M[i, i if nm[-1] not in 'ns' else [q for q, _ in m].index(nm[:-1] + nm[-1].upper())] = 1
        M[K, K] = 1; Xm = X @ M; c0 = np.linalg.solve(Xm.T @ Xm + 2.0 * np.eye(K + 1), Xm.T @ Y.T).T.clip(0, 255) @ M.T
        c[..., ch] = np.clip(c0 + np.linalg.solve(XX + 8.0 * np.eye(K + 1), (XY - c0 @ XX).T).T, 0, None)
        err += np.abs(c[..., ch] @ X.T - Y).mean(1) / 3
    c *= np.minimum(1, 255 / np.maximum(c.max(-1, keepdims=True), 1))            # too bright: keep the hue
    return [n for n, _ in m] + ['dark'], c, err, sh
if __name__ == '__main__':
    S, W = data(); n, c, e = fit_sky(S); em = e.mean((1, 2))
    print('sky: %d colours, mean %.2f, p99 %.1f, worst moment %.1f at tick %d' % (len(n), e.mean(), np.percentile(e[::8], 99), em.max(), em.argmax() * 25))
    n, c, err, sh = fit_water(W); print('water: %d colours, mean %.2f, worst %.1f at tick %d' % (len(n), err.mean(), err.max(), err.argmax() * 25))
    print('flat-sea difference', np.abs(W[:, 240] - W[:, 240].mean((0, 2), keepdims=True)).mean())
