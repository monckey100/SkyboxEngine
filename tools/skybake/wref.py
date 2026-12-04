"""The real wormhole shader seen from the player's place in any direction (the shader itself only looks forward), for
comparing with what the displays show. Shader z (forward) = world +x, shader x = world -z."""
import numpy as np
from PIL import Image
import sky2
from sky2 import frag

WH = '#moj_import <skyboxes/wormhole.glsl>\n'
AROUND = """
// mainImageWormhole with the view direction given and without what belongs to the screen (roll, vignette, lens flare)
vec3 wormAround(vec3 eyeDir, float T, float shake) {
    time = T; z_offset = time * SPEED; tunnelShake = shake;
    vec3 camPos = vec3(0); camPos.xy += TunnelCenterWormHole(camPos.z - z_offset) * .5;
    float t = 0.0; vec3 p = camPos; float iterationCount = 0.0;
    for (int i = 0; i < 70; i++) {
        float dist = MapWormHole(p); t += dist; p += dist * eyeDir; iterationCount++;
        if (abs(dist) < .001) break;
        if (t > 60.0) break;
    }
    vec3 normal = NormalWormHole(p);
    vec3 refraction = refract(normalize(eyeDir), normal, 1.012);
    vec3 reflection = reflect(-normalize(eyeDir), normal);
    vec3 R = FresnelWormHole(vec3(0.0), normal, -eyeDir);
    vec3 bgRefraction, bgReflection;
    BackgroundPairWormHole(p, refraction, -reflection, bgRefraction, bgReflection);
    vec3 outColor = bgRefraction * (vec3(1.0) - R) + bgReflection * R;
    float tunnelDist = length(p - camPos);
    outColor = outColor * exp(-tunnelDist * .05) + (1.0 - exp(-tunnelDist * .05)) * vec3(2, 1, 3) * .1;
    outColor += sqrt(iterationCount) * .005;
    return outColor;
}
"""
def source(planets=True, edit=lambda s: s):
    s = sky2.expand(WH, set())
    a = 'return hit ? best_dist : -1.;'; assert a in s
    return edit(s.replace(a, 'return %s ? best_dist : -1.;' % ('hit' if planets else 'false'))) + AROUND

def view_plane(yaw, pitch, fov=70.0, aspect=16 / 9):
    y, p = np.radians(yaw), np.radians(pitch)
    f = np.array([-np.sin(y) * np.cos(p), -np.sin(p), np.cos(y) * np.cos(p)])
    r = np.array([-np.cos(y), 0, -np.sin(y)]); u = np.cross(r, f)
    h = np.tan(np.radians(fov) / 2); w = h * aspect
    P0 = f - r * w + u * h
    return dict(P0=P0.tolist(), P1=(P0 + 2 * w * r).tolist(), P2=(P0 - 2 * h * u).tolist(), brightness=1.0)

def shots(common, body, views, name, W=960, H=540, ss=2, t=0.3333, n=1, dt=0.0, post=lambda g: g):
    """pictures of `body` (statements of vec4 layerColor(vec3 d, float BRIGHT), d = world direction) for (yaw, pitch) views"""
    out = sky2.HERE / 'work' / name
    items = [dict(view_plane(*v), name='v%d' % i) for i, v in enumerate(views)]
    sky2.render(post(frag(common, body)), items, lambda it: (W, H), t, dt, n, out, ss=ss)
    return [[Image.open(out / it['name'] / ('f%04d.png' % k)).convert('RGB') for k in range(n)] for it in items]

def sheet(ims, cols, path):
    W, H = ims[0].size; s = Image.new('RGB', (W * cols, H * -(-len(ims) // cols)))
    for i, m in enumerate(ims): s.paste(m, (i % cols * W, i // cols * H))
    s.save(path)

BODY = "    return vec4(clamp(wormAround(normalize(vec3(-d.z, d.y, d.x)), GameTime * 1000.0, %s), 0.0, 1.0), 1.0);"
if __name__ == '__main__':
    V = [(-90, 0), (-45, 0), (0, 0), (90, 0), (-90, -60), (-90, 30)]
    a = shots(source(False), BODY % '1.0', V, 'wref_a')
    sheet([x[0] for x in a], 2, sky2.HERE.parent / 'worm' / 'around.png')
