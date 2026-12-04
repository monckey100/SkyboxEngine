"""The wormhole as a place: the shader's nebula and sun all around, its vortex ahead and behind as the shader's own moving
picture, its planets flying by. Shader z (forward) = world +x, shader x = world -z.

The vortex: seen from inside, the shader's glass wall only shows where the eye grazes it, which is within about 35 degrees
of the way ahead (and behind); square-on it is invisible. So the vortex is two flat pictures there, each a client-animated
texture of wormAround() (wref.py: the shader's mainImage for any direction) minus the still sky behind it: only what the
wall changes is in the picture (black strands, bent and mirrored sky, haze). The wall is the shader's with lengths nudged so
it repeats (wloop.py), 20 pictures a second: a strand lives about a tenth of a second, so nothing in between would be seen.
The planets are driven by WormholeScript (same numbers: PLANETS, STEPS, FROM, TO)."""
from disp import TILT
import numpy as np
from PIL import Image, ImageFilter
import sky2, wloop, wref
from sky2 import Sky, frag, asset
from drum import drum
from prism import solve, quat

CORE = sky2.ASSETS              # the wormhole has its own pack; core only has empty stand-ins for its items
sky2.ASSETS = sky2.REL / 'DepartedPacks/wormhole/assets/skyboxengine'
STEPS = 30
SUN = np.array([.727393, .581914, .363696])
#          what      shader type, distance, radius, angle around the tunnel (shader x, y)
PLANETS = [('fire', 0, 20, 13, 160), ('earth', 1, 13, 7, 35), ('gas', 2, 13, 7, 205)]
SHADE = 256
FROM, TO = 190.0, -60.0
HAZE = np.array([.2, .1, .3]) * 1.5
VORTEX = np.tan(np.radians(45))             # half width of a vortex picture at distance 1
# The picture ahead is two: the black strands in front of the planets, the bent sky and haze behind them (painted over a
# planet that would be patches of sky colour). Behind the player, where planets are small and hazed, it is one picture.
#          layer, side, pixels, distance in sky radii (WormholeScript keeps the planets between 0.46 and 0.6), part
PICTURES = [('vortex_glow', 1, 320, 0.62, 'glow'), ('vortex', 1, 512, 0.44, 'strands'), ('vortex_back', -1, 320, 0.44, 'all')]
FRAMES = round(wloop.LOOP * 20)
WH = '#moj_import <skyboxes/wormhole.glsl>\n'

SKY = """
vec3 nebula(vec3 s) {
    bool hit; vec3 hp, hn, rf;
    return BackgroundInnerWormHole(vec3(0.0, 1e7, 0.0), s, true, hit, hp, hn, rf);      // from far off: the planets fly on their own
}
float vignette(float side) { return 1.15 + .6 * exp(-side * side * 3.0); }   // the middle of the shader's picture is 1.75 times as bright
vec3 flare(vec3 s) {                // the shader's lens flare, around the sun instead of on the screen
    float f = dot(s, sunDir);
    if (f <= 0.05) return vec3(0.0);
    vec3 r = normalize(cross(sunDir, vec3(0.0, 1.0, 0.0))), u = cross(r, sunDir);
    vec2 x = abs(vec2(dot(s, r), dot(s, u)) / f);
    float e = pow(pow(x.x * .5, 1.5) + pow(x.y * 3.0, 1.5), 1.0 / 1.5);
    return (exp(-2.5 * e) * .15 + exp(-e * e) * .05) * sunColor * smoothstep(0.05, 0.4, f);
}
vec3 sky(vec3 s) {                  // the still sky: what a smooth wall would show
    time = 333.3; tunnelShake = 1.0; z_offset = 0.0;
    float side = max(length(s.xy), 1e-4); vec3 n = vec3(s.xy / side, 0.0);
    vec3 c = mix(nebula(s), nebula(normalize(s - 2.0 * side * n)), pow(1.0 - side, 5.0));
    float far = exp(-min(3.0 / side, 60.0) * .05);
    c = c * far + (1.0 - far) * vec3(.2, .1, .3) + .02 + .02 * (1.0 - far);
    return clamp((c + flare(s)) * vignette(side), 0.0, 1.0);
}
"""
BASE = "    return vec4(sky(normalize(vec3(-d.z, d.y, d.x))), 1.0);"
# the shader's picture where it differs from the still sky; faint differences stay out (they are most of the file size)
VORTEX_BODY = """
    vec3 s = normalize(vec3(-d.z, d.y, d.x));
    vec3 still = sky(s);
    vec3 c = wormAround(s, GameTime * 1000.0, 1.0);
    c = clamp((c + flare(s)) * vignette(length(s.xy)), 0.0, 1.0);
    vec3 e = abs(c - still);
    float a = smoothstep(.08, .24, max(e.r, max(e.g, e.b)));
    a *= 1.0 - smoothstep(%f, %f, length(d.yz) / abs(d.x));       // the picture's round edge
    float dark = 1.0 - clamp(max(c.r, max(c.g, c.b)) / .08, 0.0, 1.0);      // the black strands (where the glass mirrors totally)
    return STRANDS ? vec4(0.0, 0.0, 0.0, a * dark) : vec4(c, 1.0) * (a * (1.0 - dark));""" % (np.tan(np.radians(39)), VORTEX * .99)

PLANET = """
    vec2 q = d.xy * 2.0 - 1.0; q.y = -q.y;
    float rr = dot(q, q); if (rr > 1.0) return vec4(0.0);
    vec3 N = vec3(q, sqrt(1.0 - rr));
    float L = %f * max(0.0, dot(N, normalize(vec3(%f, %f, %f))));
    vec2 coord = vec2(acos(N.y) / (2.0 * PI), atan(N.x, N.z) / (2.0 * PI)) + vec2(0.0, .12);
    vec3 c; float mirror = 0.0;
#if TYPE == 0
    float h = pow(min(Map5WormHole(N * 4.0) * .5 + .8, 1.0), 8.0);
    vec3 fire = (planetTexWH(coord * 5.0) + planetTexWH(coord)) * vec3(3, 1, 1) * .5;
    c = (planetTexWH(coord) * .25 - planetTexWH(coord * 7.0) * .1) * L * sunColor + fire * pow(1.0 - h, 16.0);
#elif TYPE == 2
    float o = planetTexWH(coord).x * .003;
    vec3 al = (planetTexWH(coord * vec2(.4, 0) + vec2(o, 0)) - .5) * .7 + .4;
    al += planetTexWH(coord) * .2 + planetTexWH(coord * 16.0) * .075;
    c = al * L * sunColor;
#else
    vec3 te = planetTexWH(coord) + planetTexWH(coord * 3.0) * .3;
    float land = smoothstep(.45, .5, te.x);
    vec3 al = mix(vec3(.1, .2, .45), (vec3(.055, .275, .0275) + .45 * te + te * te * .5 * planetTexWH(2.0 * coord)) * .4, land);
    float k = smoothstep(.4, .8, (planetTexWH(coord).x + planetTexWH(coord * 2.0).x) * .5);
    c = mix(al * L * sunColor, vec3(.9) * L * sunColor, k);
    mirror = mix(.1, 0.0, k);
#endif
    // the shader's planets mirror the sky at their edge (its Fresnel term, seen from straight ahead; the nebula's mean colour)
    float R = mirror + (1.0 - mirror) * pow(1.0 - N.z, 5.0);
    c += (vec3(.25, .12, .45) * (1.0 - R) + vec3(1, 2, 3) * .075) * R * sunColor;
    return vec4(clamp(c, 0.0, 1.0), 1.0);"""

def flat(common, body):            # pictures by u, v instead of by view direction
    return frag(common, body).replace('layerColor(normalize(p), BRIGHT_U)', 'layerColor(p, BRIGHT_U)')
def square(name): return dict(name=name, P0=[0, 0, 0], P1=[1, 0, 0], P2=[0, 1, 0], brightness=1.0)
def picture(glsl, name, w, h, ss):
    out = sky2.HERE / 'work' / 'wormhole_tmp'
    sky2.render(glsl, [square(name)], lambda it: (w, h), 0.3, 0, 1, out, ss=ss)
    return Image.open(out / name / 'f0000.png').convert('RGBA')
IDENT = dict(left=[0, 0, 0, 1], scale=[1, 1, 1], right=[0, 0, 0, 1], translation=[0, 0, 0])

def around(glsl, stars=True):
    """The shader only ever looks forward: its nebula coordinates pinch at the sides. The same noise read in 3D is the
    same picture ahead and whole everywhere else. (The vortex pictures leave the star grain to the sky behind them.)"""
    a, b = 'vec2 uv = vec2(acos(dir.x), atan(dir.y,dir.z));', 'vec3 planetTexWH(vec2 coord) {'
    assert a in glsl and b in glsl
    return glsl.replace(a, 'vec3 uv = vec3(1.570796 - dir.x, dir.y, dir.z - 1.0);').replace(b, """
vec3 nebulaTexWH(vec3 q) {
    float star = %s * pow(max(hashWH2(q.xy * 5.3 + vec2(17.1, 31.7)) * hashWH2(q.xy * 7.1 + vec2(73.3, 59.1)), 0.0), 8.0);
    vec3 n = vec3(NoiseWormHole(q * 4.0), NoiseWormHole(q * 8.0 + vec3(0, 0, 1)), NoiseWormHole(q * 2.0 + vec3(0, 0, 2))) * .5 + .5;
    return n * vec3(.5, .4, .6) + star * vec3(1.0, .8, .6);
}
""" % ('1.0' if stars else '0.0') + b, 1)

def vortex_glsl(strands):
    return around(frag(wref.source(False, wloop.loop) + SKY, VORTEX_BODY.replace('STRANDS', 'true' if strands else 'false')), stars=False)

def upright(name, x):
    """a square picture across the way ahead (x = 1) or behind (x = -1), lit fully (the tilted wall model)"""
    h = VORTEX; P0, P1, P2 = np.array([x, h, -h * x]), np.array([x, h, h * x]), np.array([x, -h, -h * x])
    inward = np.array([-x, 0, 0.0])
    for tilt in (TILT, -TILT):
        try: A, T, U, sv, Vt = solve(P0, P1, P2, tilt, inward); break
        except AssertionError: pass
    else: raise SystemExit('no transformation for ' + name)
    assert tilt == TILT
    return dict(name=name, left=quat(U), scale=[float(v) for v in sv], right=quat(Vt), translation=[float(v) for v in T],
                brightness=1.0, P0=P0.tolist(), P1=P1.tolist(), P2=P2.tolist(), parent='wall')

def pack(strands, glow, part):
    """One part of a vortex picture (strands: their cover; glow: colour times alpha, alpha), in fewer levels so it packs
    small: 16 of alpha, and colour as fine as its alpha lets it show."""
    # a strand is thinner than a pixel of this picture and the game draws the picture larger still: a little more weight
    cover = np.clip(np.asarray(strands, float)[..., 3] / 255 * 1.5, 0, 1) * (part != 'glow')
    g = np.asarray(glow, float) / 255; ga = g[..., 3] * (1 - cover) * (part != 'strands')
    al = cover + ga; rgb = np.clip(g[..., :3] / np.maximum(g[..., 3:], 1 / 255), 0, 1) * (ga / np.maximum(al, 1e-6))[..., None]
    al = np.where(al < .1, 0, np.maximum(np.round(al * 15) / 15, .1))
    n = (2 ** np.where(al < .3, 3, np.where(al < .65, 4, 5)) - 1)[..., None]
    out = np.dstack([np.round(rgb * n) / n, al]); out[al == 0] = 0
    return Image.fromarray(np.round(out * 255).astype(np.uint8), 'RGBA')

def vortex(s, lid, x, px, near, part):
    it = upright('swirl', x); out = s.work / lid
    for k in (0, 1): sky2.render(vortex_glsl(k == 0), [it], lambda i: (px, px), 0.1, .05 / 1000, FRAMES, out / str(k), ss=3)
    strip = Image.new('RGBA', (px, px * FRAMES))
    for k in range(FRAMES):
        strip.paste(pack(*(Image.open(out / q / 'swirl' / ('f%04d.png' % k)).convert('RGBA') for q in '01'), part), (0, px * k))
    # frame size is explicit: without it the client cuts the strip into SQUARE frames (which it is here, but say so)
    mc = {"animation": {"frametime": 1, "interpolate": False, "width": px, "height": px}}
    e = {k: it[k] for k in ('left', 'scale', 'right', 'translation')}
    e['model'] = asset('wormhole', lid, 'swirl', strip, 'wall', mcmeta=mc)
    s.layers.append({'id': lid, 'distance': near, 'items': [e]})

def planets(s):
    for name, typ, dist, rad, ang in PLANETS:
        g = flat('#define TYPE %d\n' % typ + WH, '%s')
        shot = lambda lit, v, n: np.asarray(picture(g % (PLANET % ((lit,) + tuple(v))), name, n, n, 2), float)
        # lit face on and from both sides: the picture keeps the brightest of them, the shade darkens it again
        views = ((0, 0, 1), (1, 0, .35), (-1, 0, .35), (0, 1, .35), (0, -1, .35))
        full = np.maximum.reduce([shot(1, v, 512) for v in views])
        # the disc is cut out on the shade's coarser grid in both pictures: cut finer here, the shade would end short of
        # the edge and leave a ring of the wrong brightness (the "outline")
        disc = np.hypot(*(np.mgrid[0:SHADE, 0:SHADE] / (SHADE / 2 - .5) - 1)) < 1
        pic = np.dstack([full[..., :3], 255 * np.kron(disc, np.ones((512 // SHADE, 512 // SHADE)))])
        s.layers.append({'id': name, 'distance': 1.0, 'items': [dict(IDENT, model=asset('wormhole', name, 'face', Image.fromarray(np.round(pic).astype(np.uint8), 'RGBA'), 'wall'))]})
        small = np.maximum.reduce([shot(1, v, SHADE) for v in views]) / 255
        first = None
        for f in range(STEPS):
            z = FROM + (TO - FROM) * (f + .5) / STEPS; a = np.radians(ang)
            c = np.array([z, np.sin(a) * dist, -np.cos(a) * dist]); n = c / np.linalg.norm(c)
            right = np.cross(n, [0, 1.0, 0]); right /= np.linalg.norm(right); up = np.cross(right, n)
            lit = shot(1, (SUN @ right, SUN @ up, -(SUN @ n)), SHADE) / 255
            haze = 1 - np.exp(-.05 * min(3 / max(np.hypot(n[1], n[2]), 1e-3), 60))
            L = np.clip(lit[..., :3].max(-1) / np.maximum(small[..., :3].max(-1), .02), 0, 1) * (1 - haze)
            # smoothed and in few levels: the surface's own grain is in the face, here it would only cost file size
            L = np.asarray(Image.fromarray(np.round(L * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), float) / 255
            al = np.round((1 - L) * 24) / 24; col = HAZE * haze / np.maximum(al, .05)[..., None]
            rgba = np.dstack([np.clip(col, 0, 1) * np.ones((SHADE, SHADE, 1)), al * disc])
            rgba[rgba[..., 3] < .1] = 0
            im = Image.fromarray(np.round(rgba * 255).astype(np.uint8), 'RGBA')
            i = asset('wormhole', name, 'shade', im, 'wall', frame=f); first = first or i
        s.layers.append({'id': name + '_shade', 'distance': 1.0, 'items': [dict(IDENT, model=first, frames=first[:-2] + '%02d')]})

def main():
    s = Sky('wormhole', script={'id': 'wormhole'})
    s.layer('base', around(frag(WH + SKY, BASE)), drum(12), lambda it: (256, 512) if it['name'].startswith('wall') else (192, 192), opaque=True, ss=2)
    for p in PICTURES: vortex(s, *p)
    planets(s)
    s.write()
    total = sum(p.stat().st_size for p in (sky2.ASSETS / 'textures/item/baked/wormhole').rglob('*.png'))
    print('wormhole: %.2f MB' % (total / 1e6))
    for f in (sky2.ASSETS / 'items/baked/wormhole').rglob('*.json'):
        g = CORE / f.relative_to(sky2.ASSETS); g.parent.mkdir(parents=True, exist_ok=True)
        g.write_text('{"model":{"type":"minecraft:empty"}}')
    sky2.write_parents()

if __name__ == '__main__': main()
