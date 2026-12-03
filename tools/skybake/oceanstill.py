"""Still daytime ocean on a 6-sided and a 12-sided drum, to judge the box shape in game (owner 12-03)."""
import sys
import numpy as np
import sky2, skyglsl, sim
from prism import solve, quat
from disp import light
from sky2 import Sky, prism_faces

from drum import drum

T = 6000
for N in (6, 12):
    s = Sky('ocean_test%d' % N)
    items = prism_faces() if N == 6 else drum(N)
    res = lambda it: (3072 // N, 1024) if it['name'].startswith('wall') else ((512, 512) if N == 6 else (256, 256))
    s.layer('base', skyglsl.build(5).replace('#version 330', '#version 330\n// still'), items, res, t0=T / 24000, opaque=True, ss=2, sky=5)
    s.write(); skyglsl.seen.clear()
