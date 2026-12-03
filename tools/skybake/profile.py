"""How fast each face of a sky changes: renders low-res frames 0.5 s apart and reports per face the mean change per
frame step (0-255) and the share of texels that change at all."""
import json, subprocess, sys, os
import numpy as np
from PIL import Image
sid, name = int(sys.argv[1]), sys.argv[2]
base = sys.argv[3:7] if len(sys.argv) > 6 else ['1', '1', '1', '1']
t0 = 0.3
subprocess.run([sys.executable, 'skyglsl.py', str(sid), 'p_%s.glsl' % name], check=True)
subprocess.run([sys.executable, 'jobs.py', 'prism6.json', '64', '128', '64', 'jobs_low.txt'], check=True)
cp = open('../linktest/cp.txt').read().strip()
out = 'prof_%s' % name
step = 0.5 / 1200.0
subprocess.run([r'C:/Program Files/Microsoft/jdk-21.0.11.10-hotspot/bin/java', '-cp', cp + ';.', 'SkyRender', 'p_%s.glsl' % name, 'jobs_low.txt', out,
                str(sid), '1', str(t0), str(step), '24'] + base, check=True, capture_output=True)
faces = [f['name'] for f in json.load(open('prism6.json'))]
for f in faces:
    fr = [np.asarray(Image.open('%s/%s/f%04d.png' % (out, f, k)).convert('RGB')).astype(int) for k in range(24)]
    d1 = np.mean([np.abs(fr[k + 1] - fr[k]).mean() for k in range(23)])
    moving = np.mean(np.max([np.abs(fr[k] - fr[0]).max(-1) for k in range(24)], 0) > 3)
    print('%-9s change/0.5s %5.2f  moving texels %3.0f%%  mean level %5.1f' % (f, d1, moving * 100, np.mean(fr[0])))
