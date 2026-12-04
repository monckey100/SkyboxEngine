"""Sky box for the vanilla renderer: N upright walls (a prism around the eye, apothem 1) + ceiling + floor.
Every face is one item model whose single UP face vanilla lights at 100 %, placed by a display transformation
(T * L * S * R) solved here. Walls: the model face is tilted 22.5 deg (still counts as UP), the transformation
stands it upright and keeps the lighting normal up. Ceiling: flat face, mirrored (det < 0) so it shows from below
with the lighting normal still up. Floor: flat face, plain. Output: per face L, S, R, T for distance 1, and the
three texture corners P0 (tex 0,0), P1 (tex 16,0), P2 (tex 0,16) in eye space for the renderer."""
import json, sys
import numpy as np
from disp import roty, rotx, light, TILT

def model_pts(tilt):
    o = np.array([8, 8, 8.0])
    def m(x, z):
        p = rotx(np.radians(tilt)) @ (np.array([x, 8.0, z]) - o) + o
        return roty(np.pi) @ (p / 16 - 0.5)       # the item renderer's 180 deg turn
    q0, q1, q2 = m(0, 0), m(16, 0), m(16 * 0, 16)  # uv [0,0,16,16]: u -> +x, v -> +z
    e1, e2 = q1 - q0, q2 - q0
    ntrue = np.cross(e2, e1); ntrue /= np.linalg.norm(ntrue)
    if ntrue[1] < 0: ntrue = -ntrue                # true normal of the UP face points (mostly) up
    return q0, e1, e2, ntrue

def solve(P0, P1, P2, tilt, inward):
    q0, e1, e2, n = model_pts(tilt)
    t1, t2 = P1 - P0, P2 - P0
    best = None
    for s in (1.0, -1.0):
        # image of the true normal: horizontal part along the inward normal (walls) or zero (ceiling/floor);
        # its y fixed by the lighting condition row_y(A) = (0, 1/k, 0)
        k = None
        if abs(e2[1]) > 1e-9: k = e2[1] / t2[1]
        else: k = 1.0
        c = np.array([0, n[1] / k, 0]) + s * np.array([inward[0], 0, inward[2]]) * (0 if tilt == 0 else 1)
        if tilt == 0: c = np.array([0, s * n[1] / k, 0])
        A = np.column_stack([t1, t2, c]) @ np.linalg.inv(np.column_stack([e1, e2, n]))
        ln = np.linalg.inv(A).T @ np.array([0, 1, 0])
        front = np.linalg.det(A) * (np.linalg.inv(A).T @ n)
        ok = ln[1] > 0 and abs(ln[0]) < 1e-9 and abs(ln[2]) < 1e-9 and front @ inward > 0
        if ok: best = A; break
    assert best is not None, 'no transformation for this face'
    A = best
    T = P0 - A @ q0
    U, sv, Vt = np.linalg.svd(A)
    if np.linalg.det(U) < 0: U[:, 2] *= -1; sv[2] *= -1
    if np.linalg.det(Vt) < 0: Vt[2, :] *= -1; sv[2] *= -1
    assert np.allclose(U @ np.diag(sv) @ Vt, A)
    return A, T, U, sv, Vt

def quat(Rm):
    """rotation matrix -> quaternion (x, y, z, w), Shepperd's method (stable for every rotation)"""
    m = Rm; tr = m[0,0] + m[1,1] + m[2,2]
    if tr > 0:
        s = np.sqrt(tr + 1.0) * 2; w = 0.25 * s
        x = (m[2,1] - m[1,2]) / s; y = (m[0,2] - m[2,0]) / s; z = (m[1,0] - m[0,1]) / s
    elif m[0,0] > m[1,1] and m[0,0] > m[2,2]:
        s = np.sqrt(1.0 + m[0,0] - m[1,1] - m[2,2]) * 2; x = 0.25 * s
        w = (m[2,1] - m[1,2]) / s; y = (m[0,1] + m[1,0]) / s; z = (m[0,2] + m[2,0]) / s
    elif m[1,1] > m[2,2]:
        s = np.sqrt(1.0 + m[1,1] - m[0,0] - m[2,2]) * 2; y = 0.25 * s
        w = (m[0,2] - m[2,0]) / s; x = (m[0,1] + m[1,0]) / s; z = (m[1,2] + m[2,1]) / s
    else:
        s = np.sqrt(1.0 + m[2,2] - m[0,0] - m[1,1]) * 2; z = 0.25 * s
        w = (m[1,0] - m[0,1]) / s; x = (m[0,2] + m[2,0]) / s; y = (m[1,2] + m[2,1]) / s
    return [float(x), float(y), float(z), float(w)]

def faces(N=6, h=1.0):
    """Hexagonal prism, circumradius 1 (every corner of every face at horizontal distance <= 1: vanilla fog is
    computed per vertex, so no corner may stick out). Walls: 6 upright rectangles. Ceiling and floor: the hexagon as
    three rhombi (centre + three hexagon corners each)."""
    assert N == 6
    r = 1.0
    V = [np.array([np.sin(2 * np.pi * i / N) * r, 0, np.cos(2 * np.pi * i / N) * r]) for i in range(N)]
    out = []
    for i in range(N):
        c0, c1 = V[i], V[(i + 1) % N]
        mid = (c0 + c1) / 2; inward = -mid / np.linalg.norm(mid)
        P0 = c1 + [0, h, 0]; P1 = c0 + [0, h, 0]; P2 = c1 - [0, h, 0]
        out.append(('wall%d' % i, P0, P1, P2, -TILT, inward))
    C = np.zeros(3)
    for j in range(3):
        a, b = V[2 * j], V[(2 * j + 2) % N]          # rhombus: centre, V[2j], V[2j+1], V[2j+2]
        out.append(('ceiling%d' % j, C + [0, h, 0], a + [0, h, 0], b + [0, h, 0], 0, np.array([0, -1.0, 0])))
        out.append(('floor%d' % j, C - [0, h, 0], a - [0, h, 0], b - [0, h, 0], 0, np.array([0, 1.0, 0])))
    return out

if __name__ == '__main__':
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    res = []
    for name, P0, P1, P2, tilt, inward in faces(N):
        for tl, Q1, Q2 in ([(tilt, P1, P2), (-tilt, P1, P2)] if tilt else [(0, P1, P2), (0, P2, P1)]):
            try: A, T, U, sv, Vt = solve(P0, Q1, Q2, tl, inward); tilt = tl; P1, P2 = Q1, Q2; break
            except AssertionError: pass
        else: raise SystemExit('no transformation for ' + name)
        ln = np.linalg.inv(A).T @ np.array([0, 1, 0])
        res.append({'name': name, 'tilt': tilt, 'left': quat(U), 'scale': [float(v) for v in sv], 'right': quat(Vt),
                    'translation': [float(v) for v in T], 'P0': P0.tolist(), 'P1': P1.tolist(), 'P2': P2.tolist(),
                    'brightness': light(ln)})
    json.dump(res, open('prism%d.json' % N, 'w'), indent=1)
    for f in res: print(f['name'], 'bright', round(f['brightness'], 3), 'scale', np.round(f['scale'], 3))
