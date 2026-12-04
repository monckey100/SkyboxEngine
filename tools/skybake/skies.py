"""The baked skies. usage: skies.py <sky> [...]   (heaven, distantwormhole, ...)"""
import sys
import numpy as np
import sky2
from sky2 import Sky, frag, prism_faces, flat_panel

from drum import drum, half
WALL, CAP = (256, 512), 256
def face_res(it): return WALL if it['name'].startswith('wall') else (CAP, CAP)
def half_res(it): return (128, 256) if it['name'].startswith('wall') else (128, 128)
def fine_res(it): return (512, 1024) if it['name'].startswith('wall') else (512, 512)   # thin lines (cropped)
def turn(axis, period, amount, offset=0.0, steps=0):
    c = {'period': period, 'amount': float(amount), 'offset': float(offset)}
    if steps: c['steps'] = steps
    return {'kind': 'turn', 'axis': [float(a) for a in axis], 'clock': c}

# ------------------------------------------------------------------------------------------------------- heaven
def heaven():
    import skyglsl
    s = Sky('heaven')
    full = skyglsl.build(8).replace('void main() {', 'void unused_main() {')
    # the whole original sky as the (static, opaque) base
    g = sky2.HEAD.replace('#version 330', '') if False else None
    body = """
    fragColor = vec4(0.0, 0.0, 0.0, 1.0);
    skyMain(d);
    return vec4(fragColor.rgb, 1.0);"""
    glsl = full.replace('out vec4 fragColor;', 'out vec4 fragColor;\nconst float BRIGHT_U = 1.0;') + """
vec4 layerColor(vec3 d, float BRIGHT) {%s
}
void main() {
    baseColor = BaseColorU;
    vec2 uv = gl_FragCoord.xy / SS / RES;
    vec3 p = P0 + uv.x * E1 + (1.0 - uv.y) * E2;
    vec4 c = layerColor(normalize(p), 1.0);
    fragColor = c;
}
""" % body
    s.layer('base', glsl, drum(12), half(face_res), t0=0.3, opaque=True, ss=3, sky=8)
    s.write()

# --------------------------------------------------------------------------------------------- distant wormhole
DW_COMMON = """#moj_import <skyboxes/distantwormhole.glsl>
vec2 dwP(vec3 dir, out float yaw, out float pitch) {
    yaw = atan(dir.x, dir.z) - DW_YAW;
    yaw = yaw - DW_TAU * floor((yaw + DW_PI) / DW_TAU);
    pitch = asin(clamp(dir.y, -1.0, 1.0));
    return vec2(yaw / DW_HALF_W, (pitch - DW_CENTER_Y) / DW_HALF_H);
}
float dwHole(vec2 p) { return 1.0 - smoothstep(0.10, 0.22, length(p)); }
vec3 baseAt(vec3 dir) {          // the sky without stars and swirl (the still base)
    float h = dir.y, yaw, pitch; vec2 p = dwP(dir, yaw, pitch);
    vec3 col = mix(DW_SKY_HORIZON, DW_SKY_TOP, pow(clamp(h, 0.0, 1.0), 0.55));
    if (h < 0.0) col = mix(DW_SKY_HORIZON, DW_SKY_TOP * 0.55, clamp(-h * 3.0, 0.0, 1.0));
    float haze = exp(-abs(pitch - 0.01) * 13.0);
    float nearDisc = exp(-yaw * yaw * 2.2);
    col += haze * (vec3(0.030, 0.040, 0.070) + nearDisc * (DW_TEAL * 0.035 + DW_VIOLET * 0.03));
    return col * (1.0 - dwHole(p) * 0.92);
}
"""
def distantwormhole():
    s = Sky('distantwormhole')
    s.layer('base', frag(DW_COMMON, "    return vec4(clamp(baseAt(d), 0.0, 1.0), 1.0);"), drum(12), half(half_res), opaque=True)   # smooth
    # stars: twinkle = 0.8 + 0.2 cos(2pi (GameTime*60 + pick*37)): one cycle per 400 ticks, each star its own phase.
    # Two phase groups (opposite phases), each a still star layer at full twinkle that the engine fades by tint (pulse) in its phase.
    G = 2
    for g in range(G):
        stars = """
    vec3 dir = d; float h = dir.y, yaw, pitch; vec2 p = dwP(dir, yaw, pitch);
    vec3 col = vec3(0.0);
    if (h > 0.04) {
        vec3 sp = dir * 170.0; vec3 cell = floor(sp); float pick = dwHash13(cell);
        float ph = fract(pick * 37.0);
        if (pick > 0.9965 && int(mod(floor(ph * %d.0 + 0.5), %d.0)) == %d) {
            vec3 starPos = cell + 0.25 + 0.5 * dwHash33(cell);
            float dd = length(sp - starPos);
            float st = (1.0 - smoothstep(0.0, 0.38, dd));
            st *= (0.18 + 0.22 * dwHash13(cell + 7.0)) * smoothstep(0.04, 0.22, h);
            col += vec3(0.80, 0.86, 1.00) * st;
        }
    }
    return addOver(col * (1.0 - dwHole(p) * 0.92), BRIGHT, baseAt(dir));""" % (G, G, g)
        s.layer('stars_%d' % g, frag(DW_COMMON, stars), prism_faces(), face_res, distance=0.97 - 0.002 * g, tint=True,
                motion={'kind': 'pulse', 'phase': g / G, 'clock': {'period': 400, 'amount': 0.2, 'offset': 0.8}})
    # the swirl: drawn at rot = 0 on a panel the engine spins like the shader: one turn per 80 s (1600 ticks).
    # The shader turns it in disc space (yaw/pitch over the half sizes); the panel maps disc space linearly
    # (matched at 80 % of the radius), so the turning picture is slightly off near the rim.
    HW, HH, CY = 0.6109, 0.1608, 0.075
    z0 = 0.65; R = 1.25
    kx = np.tan(0.8 * HW) / (0.8 * HW); ky = 1 / np.cos(CY) ** 2
    cx, cy = 0.0, z0 * np.tan(CY)
    hx, hy = z0 * kx * HW * R, z0 * ky * HH * R
    P0 = np.array([cx + hx, cy + hy, z0]); P1 = np.array([cx - hx, cy + hy, z0]); P2 = np.array([cx + hx, cy - hy, z0])
    pan = flat_panel(P0, P1, P2); pan['name'] = 'panel'
    swirl = """
    float yaw, pitch; vec2 p = dwP(d, yaw, pitch);
    return addOver(dwSwirl(p, 0.0), BRIGHT, baseAt(d));"""
    sg = pan['spin_sign']
    s.layer('swirl', frag(DW_COMMON, swirl), [pan], lambda it: (512, 512), distance=1.0,
            motion={'kind': 'spin', 'axis': [0.0, 1.0, 0.0],
                    'clock': {'period': 1600, 'amount': float(2 * np.pi * sg), 'offset': float(-np.pi * sg)}})
    print('swirl panel brightness %.3f spin sign %d' % (pan['brightness'], sg))
    s.write()

# ------------------------------------------------------------------------------------------- fourth dimension
FD_COLS = [((0.10, 0.03, 0.20), (0.02, 0.00, 0.06), (0.62, 0.36, 1.00), (0.96, 0.90, 1.00)),
           ((0.00, 0.12, 0.16), (0.00, 0.03, 0.05), (0.20, 0.92, 0.95), (0.85, 1.00, 0.98)),
           ((0.02, 0.05, 0.22), (0.00, 0.01, 0.07), (0.30, 0.55, 1.00), (0.90, 0.95, 1.00)),
           ((0.18, 0.02, 0.12), (0.05, 0.00, 0.04), (1.00, 0.35, 0.62), (1.00, 0.92, 0.95)),
           ((0.16, 0.06, 0.02), (0.05, 0.01, 0.02), (1.00, 0.78, 0.25), (1.00, 0.98, 0.90))]
def fd_common(sl):
    top, low, glow, far = FD_COLS[sl]
    v = lambda c: 'vec3(%.2f, %.2f, %.2f)' % c
    return """
const vec3 fdTop = %s; const vec3 fdLow = %s; const vec3 fdGlow = %s;
vec3 gradAt(vec3 d) { return mix(fdLow, fdTop, smoothstep(-0.5, 0.9, d.y)); }
vec3 starsAt(vec3 d) {
    vec3 c = floor(d * 140.0);
    vec3 h3 = fract(c * vec3(0.1031, 0.1030, 0.0973)); h3 += dot(h3, h3.yzx + 33.33);
    return vec3(step(0.9965, fract((h3.x + h3.y) * h3.z))) * 0.75;
}
""" % (v(top), v(low), v(glow))

def fd_lines(sl):
    """Python twin of SkyboxEngine FourthScript (for the simulator)."""
    glow, far = np.array(FD_COLS[sl][2]), np.array(FD_COLS[sl][3])
    def fn(T):
        g = (T % 24000) / 24000.0; A = (g * 24.0 - np.floor(g * 24.0)) * 2 * np.pi
        c1, s1 = np.cos(A), np.sin(A); A2 = A * 0.5 + sl * 0.6283185; c2, s2 = np.cos(A2), np.sin(A2)
        ce = np.array([0.15, 0.55, 1.0]); ce /= np.linalg.norm(ce)
        ri = np.cross([0, 1.0, 0], ce); ri /= np.linalg.norm(ri); up = np.cross(ce, ri)
        V, W = [], []
        for k in range(16):
            P = np.array([1 if k & 1 else -1, 1 if k & 2 else -1, 1 if k & 4 else -1, 1 if k & 8 else -1], float)
            P = np.array([P[0] * c1 - P[3] * s1, P[1], P[2], P[0] * s1 + P[3] * c1])
            P = np.array([P[0], P[1], P[2] * c2 - P[3] * s2, P[2] * s2 + P[3] * c2])
            k4 = 2.2 / (3.2 - P[3]); p3 = P[:3] * k4
            v = ce + (ri * p3[0] + up * p3[1]) * 0.36 + ce * p3[2] * 0.04
            V.append(v / np.linalg.norm(v)); W.append(P[3])
        out = []
        CD, HD = np.log(1 / 0.02) / 600, np.log(0.14 / 0.008) / 90
        top, low = np.array(FD_COLS[sl][0]), np.array(FD_COLS[sl][1])
        dip = lambda a, b, u: 1 - np.linalg.norm(a + (b - a) * u)
        def reach(a, b, mx):
            if dip(a, b, 0.5) < mx: return 0.5
            lo, hi = 0.0, 0.5
            for _ in range(24):
                m = (lo + hi) / 2
                if dip(a, b, m) < mx: lo = m
                else: hi = m
            return lo
        def stretch(a, b, ln, width, col, k):
            if ln <= 1e-4: return
            halo = width > 0.01
            mean = np.mean([(0.63 * 0.14 * np.exp(-90 * dip(a, b, ln * (i + .5) / 8)) if halo else np.exp(-600 * dip(a, b, ln * (i + .5) / 8))) for i in range(8)]) * k
            end = a + (b - a) * ln; end = end / np.linalg.norm(end)
            mid = (a + end) / np.linalg.norm(a + end)
            t_ = np.clip((mid[1] + 0.5) / 1.4, 0, 1); t_ = t_ * t_ * (3 - 2 * t_); base = low + (top - low) * t_
            g = np.array(col) * mean
            if g.max() < 0.004: return
            al = min(1, max(0.1, (g / np.maximum(1e-3, 1 - base)).max()))
            c = np.clip((g + base * al) / al, 0, 1)
            argb = (round(al * 255) << 24) | (round(c[0] * 255) << 16) | (round(c[1] * 255) << 8) | round(c[2] * 255)
            if halo: out.append((a * 1.003, end * 1.003, width, argb))
            else: out.append((a, end, width, argb))
        for k in range(16):
            for bit in (1, 2, 4, 8):
                if k & bit: continue
                j = k | bit; isfar = W[k] < 0 and W[j] < 0
                col = far if isfar else glow; gain = 1.3 if isfar else 0.9
                rc, rh = reach(V[k], V[j], CD), reach(V[k], V[j], HD)
                stretch(V[k], V[j], 1.0 if rc >= 0.5 else rc, 2 / 600, col, gain)
                stretch(V[k], V[j], 1.0 if rh >= 0.5 else rh, 2 / 90, col, gain)
                stretch(V[j], V[k], 0.0 if rc >= 0.5 else rc, 2 / 600, col, gain)
                stretch(V[j], V[k], 0.0 if rh >= 0.5 else rh, 2 / 90, col, gain)
        return out
    return fn

def fourth(sl=None):
    """One asset set for all five slices: per slice only the (smooth, low-res) gradient; the stars and the five
    slice-plane rings are baked once in white and coloured per slice by the item tint (FourthScript sets fdGlow)."""
    s = Sky('fourth')
    small = lambda it: (64, 128) if it['name'].startswith('wall') else (64, 64)
    bases = [s.layer('base_%d' % k, frag(fd_common(k), "    return vec4(clamp(gradAt(d), 0.0, 1.0), 1.0);"),
                     drum(12), half(small), opaque=True) for k in range(5)]
    stars = s.layer('stars', frag(fd_common(0), "    return addOver(starsAt(d), BRIGHT, vec3(0.0));"),
                    prism_faces(), face_res, distance=0.98, ss=1)   # hard star cells, no averaging
    # Slice-plane ring i at fdA = 0; precession about the vertical = the layer's turn (-fdA/4, restarting every 1000
    # ticks). The sharp core is shared by all slices (white, tinted fdGlow by FourthScript; its faint tail is cut so
    # it never dims the sky); the soft glow is baked per slice in its colour over the real sky (exact), at 64 px.
    ring = """
    float ph = %d.0 * 1.2566371;
    vec3 n = normalize(vec3(cos(ph) * 0.35, 1.0, sin(ph) * 0.35));
    float dd = abs(dot(d, n) - (-0.30 + 0.15 * %d.0));
    return %s;"""
    # 0.78, not the shader's 0.55: blending over the glow and other rings loses what the shader adds; the script's
    # per-slice ring gain brings each slice to the measured match.
    cores = [s.layer('ring_%d' % i, frag(fd_common(0), ring % (i, i, 'addOverCut(vec3(exp(-dd * 140.0) * 0.78), BRIGHT, vec3(0.0), 0.02)')),
                     prism_faces(), fine_res, distance=0.85, tint=True) for i in range(5)]
    glows = {}
    for k in range(5):
        for i in range(k + 1):
            glows[k, i] = s.layer('ringglow_%d_%d' % (k, i), frag(fd_common(k), ring % (i, i,
                                  'addOver(fdGlow * exp(-dd * 18.0) * 0.06, BRIGHT, gradAt(d))')), prism_faces(), small, distance=0.86)
    rings = [None] * 5
    for k in ([sl] if sl is not None else range(5)):
        ring_layer = {'id': 'rings', 'distance': 0.85, 'items': sum((glows[k, i]['items'] for i in range(k + 1)), [])
                                                                   + sum((cores[i]['items'] for i in range(k + 1)), []),
                      'motion': turn([0, 1, 0], 1000, -np.pi / 2)}
        s.write('fourth_w%d' % k, [bases[k], stars, ring_layer, {'id': 'tesseract', 'distance': 0.8, 'lines': 128}],
                {'id': 'fourth', 'slice': k})

# ------------------------------------------------------------------------------------------------- the time void
TV_COMMON = """#moj_import <skyboxes/timevoid.glsl>
vec3 tvBase(vec3 d) { return vec3(0.010, 0.008, 0.022) * (0.5 + 0.5 * d.y); }
float tvFade(vec3 d) { return clamp((d.y - 0.05) / 0.30, 0.0, 1.0); }
"""
def tv_river_axis(i):
    def h(p):
        p = np.array(p, float) * np.array([0.1031, 0.1030, 0.0973]); p -= np.floor(p)
        p += p @ (p[[1, 0, 2]] + 33.33); return (p[0] + p[1]) * p[2] - np.floor((p[0] + p[1]) * p[2])
    n = np.array([h([i, 1, 7]), h([i, 2, 3]), h([i, 5, 9])]) - 0.5
    return n / np.linalg.norm(n)

def timevoid():
    s = Sky('timevoid')
    tiny = lambda it: (32, 64) if it['name'].startswith('wall') else (32, 32)
    low = lambda it: (64, 128) if it['name'].startswith('wall') else (64, 64)
    s.layer('base', frag(TV_COMMON, "    return vec4(tvBase(d), 1.0);"), drum(12), half(tiny), opaque=True)
    # frozen sand: tw = 0.6 + 0.4 tri(fract(0.3 t + hh*7)), period 3.33 s; two phase groups pulsed by tint (cos)
    for g in range(2):
        body = """
    vec3 col = vec3(0.0);
    vec3 c = floor(d * 90.0);
    float hh = tvHash(c);
    float ph = fract(hh * 7.0);
    if (hh > 0.9965 && int(mod(floor(ph * 2.0 + 0.5), 2.0)) == %d) {
        float b = 0.25 + 0.75 * tvHash(c + vec3(3.0, 0.0, 0.0));
        vec3 dd = d * 90.0 - c - 0.5;
        col += vec3(0.85, 0.85, 1.0) * exp(-dot(dd, dd) * 6.0) * b * 0.6;
    }
    return addOver(col, BRIGHT, tvBase(d));""" % g
        # tri peaks at fract(0.3t + ph) = 0.5 -> cos(2pi (f + ph - 0.5)) with f = frac(T / 66.667)
        s.layer('sand_%d' % g, frag(TV_COMMON, body), prism_faces(), face_res, distance=0.97 - 0.002 * g, tint=True, ss=1,
                motion={'kind': 'pulse', 'phase': g / 2 - 0.5, 'clock': {'period': 20 / 0.3, 'amount': 0.2, 'offset': 0.8}})
    # rivers of time: river i flows at (0.05 + 0.02 i) grains per second, 24 grains round the circle, so the layer
    # turns about the river's axis by one grain (15 deg) and starts again (identical picture). Small turns keep the
    # lighting normal near up (full bright); distance 0.6 keeps the turning faces inside the still base.
    for i in range(6):
        n = tv_river_axis(i); sgn = 1.0 if i % 2 == 0 else -1.0; rate = 0.05 + 0.02 * i
        body = """
    vec3 col = vec3(0.0);
    float fi = %d.0;
    vec3 n = normalize(vec3(tvHash(vec3(fi, 1.0, 7.0)), tvHash(vec3(fi, 2.0, 3.0)), tvHash(vec3(fi, 5.0, 9.0))) - 0.5);
    float line = exp(-abs(dot(d, n)) * 140.0);
    if (line >= 0.002) {
        vec3 u = normalize(cross(n, abs(n.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0)));
        vec3 v = cross(n, u);
        float sgn = mod(fi, 2.0) < 1.0 ? 1.0 : -1.0;
        float flow = fract(atan(dot(d, v), dot(d, u)) / 6.28318531 * 24.0);
        float grain = clamp(flow / 0.08, 0.0, 1.0) * (1.0 - clamp((flow - 0.08) / 0.42, 0.0, 1.0));
        float hb = tvHash(vec3(fi, 4.0, 4.0));
        col += mix(vec3(0.95, 0.78, 0.45), vec3(0.70, 0.78, 0.95), hb) * line * (0.10 + 0.55 * grain);
    }
    return addOverCut(col, BRIGHT, tvBase(d), 0.004);""" % i
        s.layer('river_%d' % i, frag(TV_COMMON, body), prism_faces(), fine_res, distance=0.6 - 0.01 * i,
                motion=turn(n, 20 / rate, sgn * 2 * np.pi / 24))
    # the dials overhead (p = d.xz / d.y): a turn about the vertical turns the picture in p; atan(p.x, p.y) + a shows
    # the pattern turned by -a. The void's floor is a mirror: the same layers again, upside down, 1.25 times as bright
    # (the shader skies get that from the prop of model_shader_26; the lower half has its own rivers and sand).
    dial = """
    vec3 col = vec3(0.0); vec3 up = vec3(d.x, d.y * %s, d.z);
    if (up.y > 0.02) {
        vec2 p = up.xz / up.y; float r = length(p); float w = 0.004 * (1.0 + r * r);
        %s
    }
    return addOverCut(col * %s, BRIGHT, tvBase(d), 0.004);"""
    for tag, sy, gain in (('', '1.0', '1.0'), ('_floor', '-1.0', '1.25')):
        s.layer('dial_outer' + tag, frag(TV_COMMON, dial % (sy, "col += vec3(0.75, 0.80, 0.90) * 0.20 * tvDial(p, r, 1.9, w, 60.0, 0.0) * tvFade(up);", gain)),
                prism_faces(), fine_res, distance=0.85, motion=turn([0, 1, 0], 20 * 2 * np.pi / 0.05, -2 * np.pi))
        s.layer('dial_inner' + tag, frag(TV_COMMON, dial % (sy, "col += vec3(0.70, 0.75, 0.95) * 0.16 * tvDial(p, r, 0.5, w, 24.0, 0.0) * tvFade(up);", gain)),
                prism_faces(), fine_res, distance=0.84, motion=turn([0, 1, 0], 20 * 2 * np.pi / 0.2, 2 * np.pi))
        # the trapped dial and its hand: three ticks forward then back, one per second (aMid = -mod(floor t, 4) * 30 deg)
        s.layer('dial_trapped' + tag, frag(TV_COMMON, dial % (sy, """col += vec3(0.95, 0.80, 0.45) * 0.30 * tvDial(p, r, 1.1, w, 12.0, 0.0) * tvFade(up);
        float pr = clamp(dot(p, vec2(0.0, 1.0)), 0.0, 0.95);
        col += vec3(0.95, 0.82, 0.50) * 0.35 * exp(-length(p - pr * vec2(0.0, 1.0)) / (w * 0.8)) * tvFade(up);""", gain)),
                prism_faces(), fine_res, distance=0.83, motion=turn([0, 1, 0], 80, 2 * np.pi / 3, steps=4))
        # the ripple from the zenith, once a second with the trapped dial's tick: 20 server frames (frame = T mod 20)
        s.layer('ripple' + tag, frag(TV_COMMON, dial % (sy, """float tk = fract(GameTime * 1200.0);
        col += vec3(0.75, 0.80, 0.95) * 0.12 * exp(-abs(r - tk * 3.0) * 12.0) * (1.0 - tk) * (1.0 - tk) * tvFade(up);""", gain)),
                prism_faces(), low, distance=0.75, frames={'count': 20, 'period': 20, 'dt': 1 / 24000.0})
    s.write()

# ------------------------------------------------------------------------------------------------- the black hole
def blackhole(count=94, ft=8):
    """A looping video on the prism faces (cropped to where the hole shows). The shader repeats every 10 pi of
    iTime = GameTime * 1000 (754 ticks); 94 frames every 8 ticks, blended by the client = a 752-tick loop, 6-bit.
    Within 46 deg of the hole at full resolution, the faint outskirts (from 45 deg) at half."""
    core = sky2.own_pack('blackhole')
    s = Sky('blackhole')
    tiny = lambda it: (32, 64) if it['name'].startswith('wall') else (32, 32)
    s.layer('base', frag("", "    return vec4(0.0, 0.0, 0.0, 1.0);"), drum(12), half(tiny), opaque=True)
    anim = {'count': count, 'frametime': ft, 'interpolate': True, 'dt': 10 * np.pi / 1000 / count, 'bits': 6}
    part = ("    if (dot(d, BH_DIR) %s) return vec4(0.0);\n"
            "    vec4 c = mainImageBlackhole(d);\n    return addOver(c.rgb, BRIGHT, vec3(0.0));")
    s.layer('hole', frag("#moj_import <skyboxes/blackhole.glsl>\n", part % "< cos(radians(46.0))"),
            prism_faces(), lambda it: (204, 408) if it['name'].startswith('wall') else (204, 204), distance=0.97, sky=7, anim=anim)
    s.layer('outskirts', frag("#moj_import <skyboxes/blackhole.glsl>\n", part % "> cos(radians(45.0))"),
            prism_faces(), half_res, distance=0.975, sky=7, anim=anim, tiles=2)
    s.write()
    sky2.stand_ins(core, 'blackhole')
    sky2.ASSETS = core

if __name__ == '__main__':
    for n in sys.argv[1:]:
        globals()[n]()
