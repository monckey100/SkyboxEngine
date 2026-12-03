"""Bake a sky into SkyboxEngine baked-box assets (static: one picture per face).
usage: bake.py <shader id> <sky name> <assets root> [gameTime] [r g b a]
Writes <assets root>/skyboxengine/{textures/item/baked/<sky>/<face>.png, models/item/baked/<sky>/<face>.json,
items/baked/<sky>/<face>.json} and the two parent models (models/item/baked/_wall.json, _cap.json)."""
import json, subprocess, sys, shutil
from pathlib import Path
sid, sky, root = int(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
gt = sys.argv[4] if len(sys.argv) > 4 else '0.3'
base = sys.argv[5:9] if len(sys.argv) > 8 else ['1', '1', '1', '1']
WALL, CAP, SS = (256, 512), 256, 3
subprocess.run([sys.executable, 'skyglsl.py', str(sid), 'b_%s.glsl' % sky], check=True)
subprocess.run([sys.executable, 'jobs.py', 'prism6.json', str(WALL[0]), str(WALL[1]), str(CAP), 'jobs_b.txt'], check=True)
cp = open('../linktest/cp.txt').read().strip()
out = Path('bake_%s' % sky)
shutil.rmtree(out, ignore_errors=True)
subprocess.run([r'C:/Program Files/Microsoft/jdk-21.0.11.10-hotspot/bin/java', '-cp', cp + ';.', 'SkyRender', 'b_%s.glsl' % sky, 'jobs_b.txt', str(out),
                str(sid), str(SS), gt, '0', '1'] + base, check=True, capture_output=True)
ns = root / 'skyboxengine'
tex = ns / 'textures/item/baked' / sky; mod = ns / 'models/item/baked' / sky; itm = ns / 'items/baked' / sky
for d in (tex, mod, itm): shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
el = lambda tilt: {"from": [0, 8, 0], "to": [16, 8, 16],
                   **({"rotation": {"angle": tilt, "axis": "x", "origin": [8, 8, 8]}} if tilt else {}),
                   "faces": {"up": {"uv": [0, 0, 16, 16], "texture": "#0"}}}
(ns / 'models/item/baked').mkdir(parents=True, exist_ok=True)
# parents: one UP face; the wall's is tilted 22.5 deg (still counted as UP), see SkyboxEngine BakedBox
(ns / 'models/item/baked/_wall.json').write_text(json.dumps({"elements": [el(22.5)]}))
(ns / 'models/item/baked/_cap.json').write_text(json.dumps({"elements": [el(0)]}))
from PIL import Image
for f in json.load(open('prism6.json')):
    n = f['name']
    Image.open(out / n / 'f0000.png').convert('RGB').save(tex / (n + '.png'), optimize=True)
    parent = 'skyboxengine:item/baked/_wall' if n.startswith('wall') else 'skyboxengine:item/baked/_cap'
    (mod / (n + '.json')).write_text(json.dumps({"parent": parent, "textures": {"0": "skyboxengine:item/baked/%s/%s" % (sky, n), "particle": "skyboxengine:item/baked/%s/%s" % (sky, n)}}))
    (itm / (n + '.json')).write_text(json.dumps({"model": {"type": "minecraft:model", "model": "skyboxengine:item/baked/%s/%s" % (sky, n)}}))
size = sum(p.stat().st_size for p in tex.glob('*.png'))
print('baked %s: 12 faces, %.2f MB' % (sky, size / 1e6))
