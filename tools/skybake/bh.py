"""numpy twin of skyboxes/blackhole.glsl in the black hole's gnomonic plane p (p = (x, y)/z / tan45)"""
import numpy as np
def bh(p, it):
    px, py = p[..., 0], p[..., 1]
    i = .2
    bx, by = px + i, py - i                      # b = p - i*d, d = (-1, 1)
    k = 1 / (.1 + i / (bx * bx + by * by))
    # c = p * mat2(1, 1, d*k): GLSL mat2(1,1,-k,k) columns (1,1),(-k,k); row vector * mat -> (dot(p,col0), dot(p,col1))
    cx = px + py; cy = -k * px + k * py
    a = cx * cx + cy * cy
    ang = .5 * np.log(a) + it * i
    m = [np.cos(ang + o) for o in (0, 33, 11, 0)]    # mat2(m0, m1, m2, m3): columns (m0,m1), (m2,m3)
    vx = (cx * m[0] + cy * m[1]) / i; vy = (cx * m[2] + cy * m[3]) / i
    wx = np.zeros_like(px); wy = np.zeros_like(px)
    while True:
        cond = i < 9.; i += 1
        if not cond: break
        nvx = vx + .7 * np.sin(vy * i + it) / i + .5
        nvy = vy + .7 * np.sin(vx * i + it) / i + .5
        vx, vy = nvx, nvy
        wx += 1 + np.sin(vx); wy += 1 + np.sin(vy)
    ii = np.hypot(np.sin(vx / .3) * .4 + cx * 2., np.sin(vy / .3) * .4 + cy * 4.)
    den = wx[..., None] * 0 + np.stack([wx, wy, wy, wx], -1)
    den = den * (2 + ii * ii / 4 - ii)[..., None] * (.5 + 1 / a)[..., None] * (.03 + np.abs(np.hypot(px, py) - .7))[..., None]
    col = 1 - np.exp(-np.exp(cx[..., None] * np.array([.6, -.4, -1, 0])) / den)
    lum = col[..., 0] * .2126 + col[..., 1] * .7152 + col[..., 2] * .0722
    col = col[..., :3] * (lum >= .02)[..., None]
    return col
