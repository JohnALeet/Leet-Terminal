// A soft dark halo behind every letter, so text stays readable on any picture.
// Ghostty draws the empty background half see-through (background-opacity in
// wave.conf) and letters solid, so how solid a pixel is tells where text is.
const float EMPTY = 0.5;      // keep equal to background-opacity
const float STRENGTH = 0.80;  // 0 = no halo, 1 = black right next to the letters

float ink(vec2 p) {
    return clamp((texture(iChannel0, p / iResolution.xy).a - EMPTY) / (1.0 - EMPTY), 0.0, 1.0);
}

// The text box you are typing in, and the cursor.
const float BEAT = 2.4;       // seconds for one slow flash of the cursor
const float GROW = 4.0;       // how much bigger than a letter it is, in pixels on each side
const vec3 TINT = vec3(0.004, 0.032, 0.006);   // behind the words; Linux gives shaders linear light
const bool PANES = true;     // blocks drawn inside one terminal, with lines between them (tmux)

bool solid(vec2 p) { return ink(p) > 0.35; }

// Is this row a line across the screen, as above and below Claude's text box?
bool rule(float y, float h) {
    int n = 0;
    for (int i = 0; i < 5; i++) {
        float x = iCurrentCursor.x + (iResolution.x - iCurrentCursor.x) * (0.1 + 0.17 * float(i));
        bool on = false;
        for (int k = -3; k <= 3; k++) on = on || solid(vec2(x, y + float(k)));
        if (on && !solid(vec2(x, y - h * 0.3)) && !solid(vec2(x, y + h * 0.3))) n++;
    }
    return n == 5;
}

// Is there a line between blocks from the cursor to here?
bool across(vec2 p, float w, float top, float h) {
    float dir = p.x < iCurrentCursor.x ? -1.0 : 1.0, x = iCurrentCursor.x + w * 0.5;
    for (int i = 0; i < 300; i++) {
        x += dir * w;
        if (x < 0.0 || x > iResolution.x || (x - p.x) * dir > 0.0) return false;
        if (solid(vec2(x, top + 1.0)) && solid(vec2(x, top + h * 0.5)) && solid(vec2(x, top + h - 1.0))) return true;
    }
    return false;
}

vec4 typing(vec4 under, vec4 c, vec2 p) {
    float h = iCurrentCursor.w, w = max(iCurrentCursor.z, h * 0.42);
    vec3 green = iCurrentCursorColor.rgb;
    // wrap.py and attach.zsh turn the cursor grey when you clicked outside the box.
    if (iFocus == 0 || iCursorVisible == 0 || h < 4.0 || green.g < green.r * 1.4) return under;
    float top = iCurrentCursor.y - h, bottom = iCurrentCursor.y;
    if (abs(p.y - bottom) > h * 9.0) return under;
    float a = top - 3.0, b = bottom + 3.0;
    int up = 0, down = 0;
    if (!PANES) {
        for (int i = 1; i <= 8 && up == 0; i++) if (rule(top - h * (float(i) - 0.5), h)) up = i;
        for (int i = 1; i <= 8 && down == 0; i++) if (rule(bottom + h * (float(i) - 0.5), h)) down = i;
        if (up > 0 && down > 0) { a = top - h * (float(up) - 0.5); b = bottom + h * (float(down) - 0.5); }
    }
    float letter = ink(p);
    if (p.y >= a && p.y <= b && !(PANES && across(p, w, top, h))) {
        float edge = (p.y < a + 2.0 || p.y > b - 2.0) ? 0.95 : 0.0;
        float side = p.x < 6.0 && !PANES ? 1.0 : 0.0;
        float k = max(0.5, max(edge, side)) * (1.0 - letter * (1.0 - max(edge, side)));
        vec3 tint = max(edge, side) > 0.0 ? green : TINT;
        under = mix(under, vec4(tint, 1.0), k);
    }
    // The cursor: a thick block that slowly flashes.
    float beat = smoothstep(-0.35, 0.35, cos(6.2831853 * iTime / BEAT)), glow = 0.25 + 0.75 * beat;
    vec2 mid = vec2(iCurrentCursor.x + w * 0.5 + 2.0, (top + bottom) * 0.5), d = abs(p - mid) - vec2(w * 0.5 + 2.0, h * 0.5) - GROW;
    float far = max(d.x, d.y);
    if (far <= 0.0) {
        bool block = iCurrentCursor.z >= h * 0.3, inside = p.x >= iCurrentCursor.x && p.x < iCurrentCursor.x + iCurrentCursor.z && p.y >= top && p.y < bottom;
        // Letters stay readable: Ghostty draws one under a block cursor dark, so it turns light as the block fades.
        float text = block && inside ? smoothstep(0.15, 0.5, distance(c.rgb, green)) : (distance(c.rgb / max(c.a, 0.01), green) > 0.35 ? letter : 0.0);
        vec3 face = mix(TINT, green, glow), word = block && inside ? mix(vec3(0.93), vec3(0.05), step(0.55, glow)) : c.rgb;
        under = vec4(mix(face, word, text), 1.0);
    } else if (far < 10.0) {
        float g = 0.45 * glow * (1.0 - far / 10.0) * (1.0 - letter);
        under = mix(under, vec4(green, 1.0), g);
    }
    return under;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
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
    fragColor = vec4(mix(seen, vec3(0.05), dim), 1.0);
    fragColor = typing(fragColor, c, fragCoord);
}
