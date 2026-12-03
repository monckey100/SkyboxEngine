"""time-lapse of the original ocean sky over one full day (24000 ticks = 20 min), looking north and south"""
import subprocess, sys, shutil
import numpy as np, sky2, views
from PIL import Image, ImageDraw, ImageFont
N, STEP, W, H = 480, 50, 960, 540
work = sky2.HERE / 'work' / 'ocean_day'; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
glsl = work / 'ocean.glsl'
subprocess.run([sys.executable, 'skyglsl.py', '5', str(glsl)], check=True)
t = glsl.read_text(encoding='utf-8')
# the film runs 60x faster than the game (24 fps x 50 ticks): keep the WAVES at their real speed, or they only flicker
a = 'GameTime * 1000 * timeMultiplier'; assert t.count(a) == 2
t = t.replace(a, 'GameTime * 1000 / 60.0 * timeMultiplier')
b = 'vec3(iTime * 0.2, CAMERA_HEIGHT, 1)'; assert t.count(b) == 1
t = t.replace(b, 'vec3(iTime / 60.0 * 0.2, CAMERA_HEIGHT, 1)')
glsl.write_text(t, encoding='utf-8')
jobs = work / 'jobs.txt'
with open(jobs, 'w') as o:
    for k, yw in (('north', 180), ('south', 0)):
        P0, E1, E2 = views.view_plane(yw, -14)
        o.write(' '.join([k, str(W), str(H)] + ['%.9f' % x for x in list(P0) + list(E1) + list(E2)]) + '\n')
r = subprocess.run([sky2.JAVA, '-cp', sky2.CP, 'SkyRender', str(glsl), str(jobs), str(work), '5', '1', '0.0', repr(STEP / 24000), str(N), '1', '1', '1', '1'], capture_output=True, text=True)
if r.returncode: raise SystemExit(r.stdout[-2000:] + r.stderr[-2000:])
font = ImageFont.truetype('arial.ttf', 26); out = work / 'film'; out.mkdir(); stills = []
for k in range(N):
    im = Image.new('RGB', (W * 2 + 8, H + 44), (20, 20, 20)); d = ImageDraw.Draw(im)
    for i, v in enumerate(('north', 'south')):
        im.paste(Image.open(work / v / ('f%04d.png' % k)).convert('RGB'), (i * (W + 8), 44)); d.text((i * (W + 8) + 12, 7), 'Looking ' + v, font=font, fill='white')
    s = k * STEP / 20; d.text((W * 2 - 250, 7), 'minute %d:%02d of 20' % (s // 60, s % 60), font=font, fill='white')
    im.save(out / ('%04d.png' % k))
    if k % 60 == 0: stills.append(im.resize((im.width // 2, im.height // 2)))
w, h = stills[0].size; sheet = Image.new('RGB', (w * 2 + 8, (h + 8) * 4))
for i, s in enumerate(stills): sheet.paste(s, ((i % 2) * (w + 8), (i // 2) * (h + 8)))
sheet.save(work / 'ocean_day_stills.png')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '24', '-i', str(out / '%04d.png'), '-c:v', 'libx264', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(work / 'ocean_day_cycle.mp4')], check=True)
