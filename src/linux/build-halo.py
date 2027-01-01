"""Makes halo-linux.glsl from ../halo.glsl, so that the text box is the same on Linux: python3 build-halo.py
Three things differ there: Ghostty hands shaders linear light, tmux draws all blocks in one terminal, and
Windows shows the window solid. The part between the marks can also go into backgrounds/shader/*.glsl."""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
s = open(next(p for p in (HERE + "../halo.glsl", HERE + "../ghostty/halo.glsl") if os.path.exists(p))).read()      # installed, or in the repository
def cut(a, b): i = s.index(a); return s[i:s.index(b, i)]
def r(t, *changes):
    for a, b in changes:
        assert t.count(a) == 1, (t.count(a), a); t = t.replace(a, b)
    return t
consts = cut("const vec3 TINT", "const float ROW") + cut("const float ROW", "\nfloat ink(")
consts = consts.replace("const bool PANES = false;", "const bool PANES = true; ")
tools = cut("bool solid(", "// Is there a line between blocks")
tools = r(tools, ("bool rule(float y, float h, float slack) {", "bool rule(float y, float h, float slack, float from, float to) {"),
          ("lineAt(iCurrentCursor.x + (iResolution.x - iCurrentCursor.x) * (0.08 + 0.17 * float(i))", "lineAt(from + (to - from) * (0.08 + 0.17 * float(i))"),
          ("lineAt(PAD + (iResolution.x - 2.0 * PAD) * (0.70 + 0.045 * float(i))", "lineAt(from + (to - from) * (0.70 + 0.045 * float(i))"),
          ("int lineNear(float y, float h, int a, int b) {", "int lineNear(float y, float h, int a, int b, float from, float to) {"), ("3.0 + float(i) * 0.5)) return i;", "3.0 + float(i) * 0.5, from, to)) return i;"))
edge = """// Where the block with the cursor ends: at a line from top to bottom of the row, or at the window's edge.
float edgeOf(float dir, float w, float top, float h) {
    float x = iCurrentCursor.x + w * 0.5;
    for (int i = 0; i < 300; i++) {
        x += dir * w;
        if (x < 0.0) return 0.0;
        if (x > iResolution.x) return iResolution.x;
        if (solid(vec2(x, top + 1.0)) && solid(vec2(x, top + h * 0.5)) && solid(vec2(x, top + h - 1.0))) return x;
    }
    return x;
}
// Linux gives shaders linear light; the colours above and the effects are made for the eye.
vec3 lin(vec3 c) { return pow(clamp(c, 0.0, 1.0), vec3(2.2)); }
vec3 eye(vec3 c) { return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)); }
"""
fx = cut("float hash(vec2 p)", "vec4 typing(")
ty = cut("vec4 typing(", "void mainImage(")
ty = re.sub(r"(lineNear\(mid, [^()]*(?:\([^()]*\))?[^()]*)\)", r"\1, from + w, to - w)", ty)      # only inside this block
ty = r(ty, ("accent = p3(raw);", "accent = raw;"), ("most - least < 0.12", "most - least < 0.05"),
    ("    if (!PANES) {\n", "    float from = PANES ? edgeOf(-1.0, w, top, tall) : 0.0, to = PANES ? edgeOf(1.0, w, top, tall) : iResolution.x;\n    if (p.x < from || p.x > to) return under;          // another block\n    if (PANES) {                                       // where this block's letters begin and end\n        float x0 = from > 0.0 ? from + w * 0.5 : PAD;\n        first = x0 + mod(iCurrentCursor.x - x0 + w * 0.02, w);\n        if (to < iResolution.x) right = to - w * 0.5 - 2.0;\n        edge = first + w * (floor((right - first) / w) - 1.0);\n    }\n    {\n"),
    ("    } else up = down = 1;\n", "    }\n"), (" && !(PANES && across(p, w, top, h))) {", ") {"),
    ("int prompt = bits.r * 16 + bits.g * 4 + bits.b;", "int prompt = 0;                                      // bash does not tell how wide the prompt is"),
    ("        ivec3 bits = ivec3(raw * 255.0 + 0.5) & 3;\n", ""),
    ("under = mix(under, vec4(LIGHT ? mix(c, vec3(1.0), 0.92 * by) : c * (1.0 - 0.94 * by), 1.0)", "under = mix(under, vec4(lin(LIGHT ? mix(c, vec3(1.0), 0.92 * by) : c * (1.0 - 0.94 * by)), 1.0)"),
    ("float bright = max(under.r, max(under.g, under.b)) / max(under.a, 0.01), grey = bright - min(under.r, min(under.g, under.b)) / max(under.a, 0.01);", "vec3 seen = eye(under.rgb); float bright = max(seen.r, max(seen.g, seen.b)), grey = bright - min(seen.r, min(seen.g, seen.b));"),
    ("under.rgb = LIGHT ? min(under.rgb, vec3(0.36 * under.a)) : under.rgb * clamp(", "under.rgb = lin(LIGHT ? min(seen, vec3(0.36)) : seen * clamp("), ("bright > 0.24 ? 3.6 : 1.0);", "bright > 0.24 ? 3.6 : 1.0));"),
    ("vec4(LIGHT ? vec3(1.0) : TINT * 0.45, 1.0)", "vec4(lin(LIGHT ? vec3(1.0) : TINT * 0.45), 1.0)"), ("vec4(EDGE * 0.85, 1.0)", "vec4(lin(EDGE * 0.85), 1.0)"),
    ("vec4(o.rgb, 1.0)", "vec4(lin(o.rgb), 1.0)"),
    ("vec4(chasing(p, lo, hi), 1.0)", "vec4(lin(chasing(p, lo, hi)), 1.0)"),
    ("vec4(mix(TINT, shown, glow), 1.0)", "vec4(lin(mix(TINT, shown, glow)), 1.0)"), ("vec4(mix(TINT, word, letter), 1.0)", "vec4(lin(mix(TINT, word, letter)), 1.0)"), ("float k = max(word.r, max(word.g, word.b));", "word = eye(word); float k = max(word.r, max(word.g, word.b));"),
    ("vec4(mix(TINT, shown, max(0.8, glow)), 1.0)", "vec4(lin(mix(TINT, shown, max(0.8, glow))), 1.0)"))
head = """// Made by build-halo.py from halo.glsl: change that one. For Ghostty on Linux.
// A soft halo behind every letter, so text stays readable on any picture, and the box you type in.
// Ghostty draws the empty background half see-through (background-opacity in
// config.ghostty) and letters solid, so how solid a pixel is tells where text is.
const float EMPTY = 0.5;      // keep equal to background-opacity
""" + cut("const float STRENGTH", "const vec3 TINT") + "\n" + cut("float ink(", "bool solid(")
end = """void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec4 c = texture(iChannel0, fragCoord / iResolution.xy);
    float near = 0.0, far = 0.0;
    for (int i = 0; i < 12; i++) {
        float t = 6.2831853 * float(i) / 12.0;
        vec2 d = vec2(cos(t), sin(t));
        near += ink(fragCoord + d * 2.5);
        far += ink(fragCoord + d.yx * 6.0) + 0.6 * ink(fragCoord + d * 10.0);
    }
    float halo = STRENGTH * clamp(near / 12.0 * 1.8 + far / 12.0 * 0.9, 0.0, 1.0);
    // Windows shows this window solid, so finish the mixing here.
    vec3 seen = c.rgb / max(c.a, 0.01);
    float dim = halo * (1.0 - ink(fragCoord)) * 0.8;
    fragColor = vec4(mix(seen, LIGHT ? lin(HALO) : vec3(0.05), dim), 1.0);
    fragColor = typing(fragColor, c, fragCoord);
}
"""
open(HERE + "halo-linux.glsl", "w").write(head + "\n// >>> the text box you are typing in, and the cursor\n" + consts + "\n" + tools + edge + cut("vec3 rainbow(", "\n") + "\n" + fx + "\n" + ty + "// <<< the text box\n\n" + end)
