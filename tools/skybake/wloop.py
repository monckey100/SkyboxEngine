"""The wormhole's wall made to repeat: the shader's own wall with its lengths and speeds nudged so that the whole picture
comes round again after LOOP seconds (LENGTH units of tunnel)."""
import numpy as np
LOOP, SPEED = 3.4, 10.0
LENGTH = LOOP * SPEED                       # the wall noise repeats after this much tunnel
ARM_TURNS, ARM_SWEEPS = 4, 6                # arm windings in LENGTH (the shader: 4.06), arm passes in LOOP (the shader: 6.007)
SCALES = [1.0, 2.02, 2.02 * 2.03, 2.02 * 2.03 * 2.01, 2.02 * 2.03 * 2.01 * 2.02]

def loop(s):
    """edits the shader source: same functions, repeating"""
    def sub(a, b):
        nonlocal s
        assert a in s, a
        s = s.replace(a, b)
    k = 2 * np.pi / LENGTH
    # the tunnel snakes once per LENGTH sideways (the shader: every 37 units) and up (the shader: every 63, wider)
    sub('return vec2(sin(z*.17)*.4,sin(z*.1+4.))*3. * tunnelShake;', 'return vec2(sin(z*%.9f)*1.2,sin(z*%.9f+4.)*1.8) * tunnelShake;' % (k, k))
    sub('return atan(pos.y,pos.x) - pos.z*.25 + time*3.7 + sin(time)*.2;',
        'return atan(pos.y,pos.x) - pos.z*%.9f + time*%.9f;' % (ARM_TURNS * k / 3, ARM_SWEEPS * 2 * np.pi / (3 * LOOP)))
    sub('float r = sin(pos.z*.1)*0.5 + 3. + Map5WormHole(pos)*.3', 'float r = sin(pos.z*%.9f)*0.35 + 3. + Map5LoopWH(pos)*.3' % k)
    octaves = '\n'.join('    f += %.5f * NoiseLoopWH(vec3(p.xy * %.6f, p.z * %.9f), %d.0);' % (.5 ** (i + 1), sc, round(LENGTH * sc) / LENGTH, round(LENGTH * sc))
                        for i, sc in enumerate(SCALES))
    sub('float MapWormHole(vec3 pos)', """
// NoiseWormHole on a lattice that wraps along z
float NoiseLoopWH(vec3 x, float period) {
    vec3 p = floor(x); vec3 f = fract(x); f = f*f*(3.0-2.0*f);
    float a = p.x + p.y*157.0 + 113.0*mod(p.z, period), b = p.x + p.y*157.0 + 113.0*mod(p.z + 1.0, period);
    return -1.0 + 2.0 * mix(
        mix(mix(hashWH(a), hashWH(a+1.0), f.x), mix(hashWH(a+157.0), hashWH(a+158.0), f.x), f.y),
        mix(mix(hashWH(b), hashWH(b+1.0), f.x), mix(hashWH(b+157.0), hashWH(b+158.0), f.x), f.y), f.z);
}
float Map5LoopWH(vec3 p) {
    float f = 0.0;
%s
    return f;
}
float MapWormHole(vec3 pos)""" % octaves)
    return s
