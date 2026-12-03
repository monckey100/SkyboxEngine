import shutil, numpy as np, sky2
from PIL import Image
import waterfit as wf
wf.work = sky2.HERE / 'work' / 'waterfit2'; shutil.rmtree(wf.work, ignore_errors=True); wf.work.mkdir(parents=True); g = wf.work / 'w.glsl'
t = wf.water_glsl("float az = uv.x * 6.2831853, el = -uv.y * uv.y * 0.87; vec3 p = vec3(sin(az) * cos(el), sin(el), cos(az) * cos(el));")
a = "getAtmosphereOcean(R, sunDir) + getSunOcean(R, sunDir) + getOceanClouds(R, sunDir)"; assert t.count(a) == 1
t = t.replace(a, "getAtmosphereOcean(R, sunDir)").replace("vec3(0.9, 0.88, 0.82) * moonRefl", "vec3(0.0)"); g.write_text(t, encoding='utf-8')
Ts = (6000, 2400, 800, 400, 150, 0, 12100, 12300, 18000); phs = np.arange(6) / 6; H, W = 64, 96
X = {T: np.stack([wf.shot(g, 's', T, p) for p in phs]) for T in Ts}
uy = 1 - (np.arange(H) + .5) / H; el = np.degrees(uy ** 2 * .87); az = (np.arange(W) + .5) / W * 2 * np.pi
kn = [0, 1.5, 4, 9, 18, 50]; E = np.stack([np.interp(el, kn, np.eye(len(kn))[i]) for i in range(len(kn))])
A = np.stack([np.maximum(np.cos(az), 0) ** 2, np.maximum(-np.cos(az), 0) ** 2, np.sin(az) ** 2])
w = (E[:, None, :, None] * A[None, :, None, :]).reshape(-1, H, W)
# mask + its own shade: noon, per elevation row: dark end colour lo(el), bright end hi(el)
N = X[6000]; L = N.mean(-1); hi = np.percentile(L, 97, axis=(0, 2))[None, :, None]; lo = np.percentile(L, 2, axis=(0, 2))[None, :, None]
dark = np.clip((hi - L) / np.maximum(hi - lo, 1), 0, 1); dark[dark < .1] = 0
shade = np.stack([np.where(dark > .8, N[..., c], np.nan) for c in range(3)], -1); shade = np.nanmean(shade, axis=(0, 2)); shade = np.nan_to_num(shade, nan=float(np.nanmean(shade)))
out = []
for T in Ts:
    base = (w[None] * (1 - dark)[:, None]).transpose(0, 2, 3, 1).reshape(-1, len(w)); R = np.zeros_like(X[T])
    for c in range(3):
        M = np.concatenate([base, (dark * shade[None, :, None, c]).reshape(-1, 1) / 255], 1)
        s = np.linalg.lstsq(M, X[T][..., c].reshape(-1), rcond=None)[0]; R[..., c] = (M @ np.clip(s, 0, 255)).reshape(dark.shape)
    e = np.abs(R - X[T]); print('tick %5d: mean error %.1f  p99 %.0f  (sea brightness spread %.1f)' % (T, e.mean(), np.percentile(e, 99), X[T].std()))
    if T in (6000, 800, 150, 12100): out.append(np.concatenate([X[T][0], np.full((H, 2, 3), 255), R[0]], 1))
Image.fromarray(np.clip(np.concatenate(out, 0), 0, 255).astype(np.uint8)).resize(((W * 2 + 2) * 8, H * 4 * 5), Image.NEAREST).save(wf.work / 'cmp.png')
