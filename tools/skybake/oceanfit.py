"""Can fixed alpha masks with time-varying colours reproduce the ocean sky's day? (sky half, no sun disc/clouds/stars/moon)"""
import subprocess, shutil, sys
import numpy as np, sky2, skyglsl
from PIL import Image
work = sky2.HERE / 'work' / 'oceanfit'
N = 480                                    # every 50 ticks
def shots():
    shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
    t = skyglsl.build(5)
    a = "    C += getOceanClouds(ray, sunDir);\n    C += getNightSky(ray, sunDir);"
    assert t.count(a) == 1
    t = t.replace(a, "    float nf = smoothstep(0.1, -0.15, sunDir.y);\n    C += nf * (vec3(0.005, 0.007, 0.02) * (1.0 + 0.5 * max(ray.y, 0.0)) + vec3(0.15, 0.08, 0.04) * exp(-max(ray.y, 0.0) * 8.0) * 0.06);")
    b = "getAtmosphereOcean(ray, sunDir) + getSunOcean(ray, sunDir)"; assert t.count(b) == 1
    t = t.replace(b, "getAtmosphereOcean(ray, sunDir)")
    # one picture = the whole sky half: x = azimuth (0 = +z), y = elevation 90..0 deg
    m = "vec3 p = P0 + uv.x * E1 + (1.0 - uv.y) * E2;"; i = t.index(m); e = t.index('\n', i)
    t = t[:i] + "float az = uv.x * 6.2831853, el = uv.y * uv.y * 1.5707963; vec3 p = vec3(sin(az) * cos(el), sin(el), cos(az) * cos(el));" + t[e:]
    g = work / 's.glsl'; g.write_text(t, encoding='utf-8')
    j = work / 'j.txt'; j.write_text('sky 48 96 0 0 0 1 0 0 0 1 0\n')
    r = subprocess.run([sky2.JAVA, '-cp', sky2.CP, 'SkyRender', str(g), str(j), str(work), '5', '1', '0.0', repr(1 / N), str(N), '1', '1', '1', '1'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
def load(): return np.stack([np.asarray(Image.open(work / 'sky' / ('f%04d.png' % k)).convert('RGB')) for k in range(N)]).astype(float)
if __name__ == '__main__':
    S = load(); H, W = S.shape[1:3]
    uy = 1 - (np.arange(H) + .5) / H; el = np.degrees(uy ** 2 * np.pi / 2); az = (np.arange(W) + .5) / W * 2 * np.pi
    d = np.abs(np.diff(S, axis=0)).max(-1); print('fastest colour change: %.1f levels per 50 ticks; daily mean %.2f' % (np.percentile(d.max((1, 2)), 99), d.mean()))
    m = d.mean((1, 2)); print('change per 50 ticks (levels, mean over sky) at ticks:', {int(k * 50): round(float(m[k]), 1) for k in range(N - 1) if m[k] > 8})
    for T in (23800, 23950, 0, 100, 200, 400, 800): print(T, 'north, el 1/10/45 deg:', [S[T // 50, np.abs(el - q).argmin(), W // 2].astype(int).tolist() for q in (1, 10, 45)])
    def weights(knots, azf):
        E = np.stack([np.interp(el, knots, np.eye(len(knots))[i]) for i in range(len(knots))], 0)      # K x H
        A = np.stack([np.maximum(np.cos(az), 0) ** 2, np.maximum(-np.cos(az), 0) ** 2, np.sin(az) ** 2]) if azf else np.ones((1, W))
        return (E[:, None, :, None] * A[None, :, None, :]).reshape(-1, H, W)
    def composite(w):                      # back-to-front alphas, 8 bit, the game's 0.1 discard -> effective weights
        cum = np.cumsum(w, 0); a = np.where(cum > 1e-9, w / np.maximum(cum, 1e-9), 0); a = np.round(a * 255) / 255; a[a < 0.1] = 0; a[0] = 1
        eff = np.zeros_like(a); rest = np.ones(a.shape[1:])
        for k in range(len(a) - 1, -1, -1): eff[k] = a[k] * rest; rest = rest * (1 - a[k])
        return eff
    for name, kn in (('6', [0, 2, 6, 15, 35, 90]), ('8', [0, 1, 3, 6, 12, 22, 40, 90]), ('10', [0, .7, 2, 4, 7, 12, 20, 32, 50, 90])):
        for azf in (0, 1):
            w = composite(weights(kn, azf)[::-1]).reshape(-1, H * W).T; X = np.linalg.pinv(w)
            c = np.clip(np.einsum('kp,tpc->tkc', X, S.reshape(N, -1, 3)), 0, 255)
            e = np.abs(np.einsum('pk,tkc->tpc', w, c) - S.reshape(N, -1, 3)).reshape(N, H, W, 3)
            print('%2s elevations, %s: %2d colours, mean error %.2f, p99 %.1f, worst moment mean %.1f (tick %d)' % (name, 'N/S/side' if azf else 'round   ', w.shape[1], e.mean(), np.percentile(e, 99), e.mean((1, 2, 3)).max(), e.mean((1, 2, 3)).argmax() * 50))
