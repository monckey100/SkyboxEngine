"""Build a stand-alone fragment shader that evaluates the deployed sky code for one view direction per pixel.
usage: skyglsl.py <shader id> <out.glsl>. Sources: departedshaders_PROTECTED/departedbeauty_1_21_9 (what 1.21.11
players run). fxColor/fog are left out on purpose: the live item shader applies them to the baked panels."""
import re, sys
from pathlib import Path
ROOT = Path(r'C:/Users/Admin/Desktop/Minecraft Mods/my items/EQUIPMENT/departedshaders/Departedshaders/departedshaders_PROTECTED/departedbeauty_1_21_9/assets/minecraft/shaders/include')
seen = set()
def expand(text):
    def rep(m):
        name = m.group(1).replace('minecraft:', '')
        p = ROOT / name
        if name in seen or not p.exists():
            return '// (import %s skipped)' % name
        seen.add(name)
        return expand(p.read_text(encoding='utf-8'))
    return re.sub(r'#moj_import\s*<([^>]+)>', rep, text)
def build(sid):
    head = """#version 330
uniform float GameTime; uniform vec2 ScreenSize; uniform vec4 BaseColorU; uniform int SKY;
uniform vec3 P0; uniform vec3 E1; uniform vec3 E2; uniform vec2 RES; uniform float SS;
#define PI 3.14159265359
#define SKYBOX_SHADERS 1
#define SKYBOX_ENABLE_SDF_SCENE 0
#define SKYBOX_ENABLE_WORMHOLE 1
#define SKYBOX_ENABLE_DISTANT_WORMHOLE 1
vec4 baseColor;
vec2 texCoord0 = vec2(0.0);
uniform sampler2D Sampler0;
out vec4 fragColor;
vec4 applyFog(vec4 c, float m) { return c; }
float DayTime() { return baseColor.r; }
float DayTimePrecise() { return (baseColor.r * 255.0 * 255.0 + baseColor.g * 255.0) / 24000.0; }
vec2 normalToSpherical(vec3 normal) {
    vec2 base = vec2(atan(normal.x, normal.z), asin(normal.y)) / PI;
    return base * vec2(0.5, -1) + vec2(0.5, 0.5);
}
vec2 localTextureUV(vec2 imageSize, in vec2 localTexCoord) { return localTexCoord; }
#define MODEL_SHADER(id) if (_cachedShaderId == int(id))
#define TEXTURE_SHADER(id) if (_cachedTextureId == int(id))
"""
    body = '#moj_import <raymarching.glsl>\n#moj_import <utils.glsl>\n'
    for f in ('skyboxes/ocean.glsl', 'skyboxes/blackhole.glsl', 'skyboxes/timevoid.glsl', 'skyboxes/wormhole.glsl', 'skyboxes/distantwormhole.glsl'):
        body += '#moj_import <%s>\n' % f
    cfg = (ROOT / 'skybox_config.glsl').read_text(encoding='utf-8')
    main = """
void skyMain(vec3 worldDirection) {
    int _cachedShaderId = SKY;
    int _cachedTextureId = -1;
""" + cfg + """
}
void main() {
    baseColor = BaseColorU;
    vec2 uv = gl_FragCoord.xy / SS / RES;
    vec3 p = P0 + uv.x * E1 + (1.0 - uv.y) * E2;   // PNG row 0 = texture v 0
    fragColor = vec4(0.0, 0.0, 0.0, 1.0);
    skyMain(normalize(p));
}
"""
    return head + expand(body) + expand(main)
if __name__ == '__main__':
    Path(sys.argv[2]).write_text(build(int(sys.argv[1])), encoding='utf-8')
