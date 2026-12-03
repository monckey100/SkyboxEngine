"""Still daytime ocean on a 6-sided and a 12-sided drum, to judge the box shape in game (owner 12-03)."""
import sys
import numpy as np
import sky2, skyglsl, sim
from prism import solve, quat
from disp import light
from sky2 import Sky, prism_faces

def drum(N):
    """N walls; floor and ceiling tiled with rhombi (a regular 2n-gon splits into n(n-1)/2), so every corner stays
    on or inside the circle (vanilla fog is computed per vertex)."""
    V = [np.array([np.sin(2 * np.pi * i / N), 0, np.cos(2 * np.pi * i / N)]) for i in range(N)]
    up = np.array([0, 1.0, 0]); fs = []
    for i in range(N):
        c0, c1 = V[i], V[(i + 1) % N]; mid = (c0 + c1) / 2
        fs.append(('wall%d' % i, c1 + up, c0 + up, c1 - up, -22.5, -mid / np.linalg.norm(mid)))
    n = N // 2; e = [V[i + 1] - V[i] for i in range(n)]; path = list(range(n)); k = 0; area = 0
    while path != list(range(n))[::-1]:
        p = next(i for i in range(n - 1) if path[i] < path[i + 1]); a, b = path[p], path[p + 1]
        P = V[0] + sum((e[q] for q in path[:p]), np.zeros(3)); area += np.linalg.norm(np.cross(e[a], e[b]))
        for nm, s in (('ceiling', 1), ('floor', -1)):
            fs.append(('%s%d' % (nm, k), P + s * up, P + e[a] + s * up, P + e[b] + s * up, 0, np.array([0, -s, 0.0])))
        path[p], path[p + 1] = b, a; k += 1
    assert abs(area - N / 2 * np.sin(2 * np.pi / N)) < 1e-9, 'caps do not cover the polygon'
    out = []
    for name, P0, P1, P2, tilt, inward in fs:
        for tl, Q1, Q2 in ([(tilt, P1, P2), (-tilt, P1, P2)] if tilt else [(0, P1, P2), (0, P2, P1)]):
            try: A, T, U, sv, Vt = solve(P0, Q1, Q2, tl, inward); break
            except AssertionError: pass
        else: raise SystemExit('no transformation for ' + name)
        assert tl in (0, 22.5), (name, tl)      # the pack's wall model is tilted +22.5
        b = light(np.linalg.inv(A).T @ np.array([0, 1.0, 0])); assert b > 0.999, (name, b)
        it = dict(name=name, left=quat(U), scale=[float(v) for v in sv], right=quat(Vt), translation=[float(v) for v in T],
                  brightness=1.0, P0=P0.tolist(), P1=Q1.tolist(), P2=Q2.tolist(), parent='wall' if tilt else 'cap')
        q, a1, a2, _ = sim.item_quad(it, 1.0, it['parent'])
        assert max(abs(q - P0).max(), abs(q + a1 - Q1).max(), abs(q + a2 - Q2).max()) < 1e-6, name
        out.append(it)
    return out

T = 6000
for N in (6, 12):
    s = Sky('ocean_test%d' % N)
    items = prism_faces() if N == 6 else drum(N)
    res = lambda it: (3072 // N, 1024) if it['name'].startswith('wall') else ((512, 512) if N == 6 else (256, 256))
    s.layer('base', skyglsl.build(5).replace('#version 330', '#version 330\n// still'), items, res, t0=T / 24000, opaque=True, ss=2, sky=5)
    s.write(); skyglsl.seen.clear()
