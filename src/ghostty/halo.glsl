// Keeps text readable on any picture, and draws the box you type in and its cursor.
// Ghostty draws the empty background half see-through (background-opacity in
// wave.conf) and letters solid, so how solid a pixel is tells where text is.
// "wave theme" copies this file with other values for the lines marked THEME.
const float EMPTY = 0.5;      // keep equal to background-opacity
const float STRENGTH = 0.80;  // THEME 0 = no halo, 1 = solid right next to the letters
const vec3 HALO = vec3(0.0);  // THEME the halo's colour
const vec3 TINT = vec3(0.07, 0.20, 0.08);   // THEME behind the words you type
const vec3 WORD = vec3(0.93);               // THEME a letter under the cursor
const float ROUND = 0.0;      // THEME how round the box's corners are, in pixels
const vec3 MAIN = vec3(0.43, 0.84, 0.35);    // THEME the main colour
const bool LIGHT = false;     // THEME dark words on a light ground
const bool RGB = false;       // THEME greens run through all colours
const float BEAT = 6.0;       // seconds for one slow swell of the cursor, like a candle; more = slower
const float DIMMEST = 0.65;   // how bright it stays at the faintest point; 1 = steady
const bool PANES = false;     // blocks drawn inside one terminal, with lines between them (tmux)
const float ROW = 1.15;       // height of a row next to the cursor's (adjust-cell-height)
const float PAD = 20.0;       // window-padding-x, in pixels
const int MOST = 14;          // rows the box can grow to

float ink(vec2 p) {
    return clamp((texture(iChannel0, p / iResolution.xy).a - EMPTY) / (1.0 - EMPTY), 0.0, 1.0);
}
bool solid(vec2 p) { return ink(p) > 0.35; }

bool lineAt(float x, float y, float h, float slack) {
    bool on = false;
    for (float k = -slack; k <= slack && !on; k += 1.0) on = solid(vec2(x, y + k));
    return on && !solid(vec2(x, y - h * 0.32)) && !solid(vec2(x, y + h * 0.32));
}
// Is this row a line across the screen, as above and below Claude's text box?
bool rule(float y, float h, float slack) {
    for (int i = 0; i < 5; i++)
        if (!lineAt(iCurrentCursor.x + (iResolution.x - iCurrentCursor.x) * (0.08 + 0.17 * float(i)), y, h, slack)) return false;
    return true;
}
// Is anything written in this cell?
bool cell(float x, float y, float w, float h) {
    for (int i = 0; i < 8; i++)
        if (ink(vec2(x + w * (0.3 + 0.4 * float(i / 4)), y + h * (-0.27 + 0.18 * float(i - i / 4 * 4)))) > 0.25) return true;
    return false;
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

vec3 rainbow(float t) { return 0.5 + 0.5 * cos(6.2831853 * (t + vec3(0.0, 0.33, 0.67))); }
// A steady wave with a glint that runs along it: for thick lines, the box and the cursor.
vec3 wave(vec2 p) {
    float at = (p.x + p.y * 0.6) / 900.0 - iTime * 0.22;
    float glint = pow(0.5 + 0.5 * sin(6.2831853 * ((p.x - p.y) / 700.0 - iTime * 0.35)), 24.0);
    return mix(rainbow(at) * 0.85 + 0.15, vec3(1.0), 0.55 * glint);
}
// Slow embers: colours that smoulder and drift upward, for light green words.
vec3 burn(vec2 p) {
    float t = iTime * 0.10;
    float n = sin(p.x / 170.0 + t * 5.0) + sin(p.y / 95.0 + t * 9.0 + sin(p.x / 230.0 - t * 4.0) * 1.7) + 0.5 * sin((p.x + p.y) / 60.0 - t * 13.0);
    vec3 c = rainbow(0.16 * n + t);
    return (0.45 + 0.55 * c) * (0.90 + 0.10 * sin(iTime * 1.3 + p.x / 120.0));
}
// Greens of the letters and lines on the screen, in those colours. Dark greens (such as behind added lines) stay.
vec4 colours(vec4 c, vec2 p) {
    vec3 rgb = c.rgb / max(c.a, 0.01);
    float green = rgb.g - max(rgb.r, rgb.b), k = smoothstep(0.10, 0.26, green) * smoothstep(0.40, 0.55, rgb.g);
    if (k <= 0.0) return c;
    // Thick: solid well to both sides, or well above and below.
    bool thick = (solid(p + vec2(5.0, 0.0)) && solid(p - vec2(5.0, 0.0)) && solid(p + vec2(9.0, 0.0)) && solid(p - vec2(9.0, 0.0)))
              || (solid(p + vec2(0.0, 11.0)) && solid(p - vec2(0.0, 11.0)) && solid(p + vec2(0.0, 17.0)) && solid(p - vec2(0.0, 17.0)));
    return vec4(mix(rgb, (thick ? wave(p) : burn(p)) * mix(0.8, 1.0, rgb.g), k) * c.a, c.a);
}

// Parts of the list, the bar and the blocks that should move are drawn in colours nothing else uses
// (MARKS in themes.py). These are the same colours as Ghostty hands them on, in Display P3.
const vec3 PROJECT[6] = vec3[6](vec3(0.5743, 0.8764, 0.7214), vec3(0.8681, 0.7805, 0.5213), vec3(0.8327, 0.5029, 0.8393), vec3(0.5212, 0.6616, 0.8678), vec3(0.8344, 0.5210, 0.5119), vec3(0.7122, 0.8801, 0.5295));
const vec3 FRAME = vec3(0.9903, 0.9997, 0.8551), HOT = vec3(0.5483, 0.8567, 0.4212), TILE = vec3(0.2779, 0.4723, 0.2255);
bool same(vec3 a, vec3 b) { return distance(a, b) < 0.022; }

// Under the mouse: bands of light sweep across.
vec3 shimmer(vec2 p, vec3 base) {
    float slant = p.x + p.y * 0.8;
    float band = pow(0.5 + 0.5 * sin(6.2831853 * (slant / 420.0 - iTime * 0.75)), 10.0);
    float fine = pow(0.5 + 0.5 * sin(6.2831853 * (slant / 150.0 - iTime * 1.15 + 0.3)), 18.0);
    if (RGB) base = mix(base, rainbow(slant / 600.0 - iTime * 0.35), 0.75);
    return mix(base, vec3(1.0), clamp(0.70 * band + 0.35 * fine, 0.0, 0.9));
}
// Around a project: two pulses set off from the top left corner, one along the top, one down the
// side, and meet at the bottom right. The tail cools into the neighbouring colour.
vec3 racing(vec2 p, vec3 base) {
    float run = fract((p.x + p.y * 1.6) / 1150.0 - iTime * 0.30);      // 1 at the head, falling behind it
    float head = pow(run, 34.0), tail = pow(run, 5.0);
    vec3 cool = base.gbr;
    vec3 low = LIGHT ? base * 0.62 : base * 0.50;
    vec3 c = mix(low, mix(base, cool, 0.55), tail);
    return mix(c, LIGHT ? base * 0.25 : vec3(1.0), head);
}
vec4 moving(vec4 c, vec2 p) {
    if (c.a < 0.97) return c;
    if (same(c.rgb, FRAME)) return vec4(shimmer(p, LIGHT ? MAIN * 0.8 : mix(MAIN, vec3(1.0), 0.25)), 1.0);
    if (same(c.rgb, HOT)) return vec4(LIGHT ? mix(vec3(1.0), shimmer(p, MAIN), 0.35) : shimmer(p, MAIN) * 0.95, 1.0);
    if (same(c.rgb, TILE)) return vec4(LIGHT ? mix(vec3(1.0), shimmer(p, MAIN), 0.30) : shimmer(p, MAIN * 0.62) * 0.62, 1.0);
    for (int i = 0; i < 6; i++) if (same(c.rgb, PROJECT[i])) return vec4(racing(p, PROJECT[i]), 1.0);
    return c;
}
vec3 p3(vec3 c) {                                            // sRGB to what the screen's picture holds
    c = mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
    c = vec3(0.8225 * c.r + 0.1774 * c.g, 0.0332 * c.r + 0.9669 * c.g, 0.0171 * c.r + 0.0724 * c.g + 0.9108 * c.b);
    return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
}

vec4 typing(vec4 under, vec4 c, vec2 p) {
    float tall = iCurrentCursor.w, w = max(iCurrentCursor.z, tall * 0.42), h = tall * ROW;
    vec3 raw = iCurrentCursorColor.rgb, accent = p3(raw);
    // wrap.py and attach.zsh turn the cursor grey when you clicked outside the box.
    float most = max(raw.r, max(raw.g, raw.b)), least = min(raw.r, min(raw.g, raw.b));
    if (iFocus == 0 || iCursorVisible == 0 || tall < 4.0 || most - least < 0.12) return under;
    float top = iCurrentCursor.y - tall, mid = iCurrentCursor.y - tall * 0.5;
    if (abs(p.y - mid) > h * (float(MOST) + 1.0)) return under;
    vec3 shown = RGB ? wave(p) : accent;                     // accent itself is needed to tell the cursor from letters

    // How many rows of the box are above and below the cursor's?
    int up = 0, down = 0;
    bool box = false;
    float right = iResolution.x - PAD - 8.0, first = PAD + mod(iCurrentCursor.x - PAD, w);
    if (!PANES) {
        for (int i = 1; i <= MOST && up == 0; i++) if (rule(mid - h * float(i), h, 3.0 + float(i) * 0.5)) up = i;
        if (up > 0) for (int i = 1; i <= MOST && down == 0; i++) if (rule(mid + h * float(i), h, 3.0 + float(i) * 0.5)) down = i;
        box = up > 0 && down > 0;
        if (!box) {                                          // a command line: rows above that are full to the edge belong to it
            up = down = 1;
            float edge = first + w * (floor((right - first) / w) - 1.0);
            for (int i = 1; i <= MOST; i++) { if (!cell(edge, mid - h * float(i), w, h)) break; up = i + 1; }
            for (int i = 0; i <= MOST; i++) { if (!cell(edge, mid + h * float(i), w, h)) break; down = i + 2; }
        }
    } else up = down = 1;
    float a = mid - h * (float(up) - 0.5) + 1.0, b = mid + h * (float(down) - 0.5) - 1.0;

    if (p.y >= a - 1.0 && p.y <= b + 1.0 && !(PANES && across(p, w, top, h))) {
        // Left: after the arrow. In a shell the last bits of the cursor's colour say how wide the prompt is.
        ivec3 bits = ivec3(raw * 255.0 + 0.5) & 3;
        int prompt = bits.r * 16 + bits.g * 4 + bits.b;
        float left = first + w * (box ? 2.0 : up == 1 ? float(prompt) : 0.0);
        if (up == 1 && down == 1) {                          // one row: only as wide as the words
            float x = iCurrentCursor.x + w;
            int gap = 0;
            for (int i = 0; i < 200 && gap < 14; i++) {
                float at = iCurrentCursor.x + w * float(i + 1);
                if (at + w > right) break;
                if (cell(at, mid, w, h)) { x = at + w; gap = 0; } else gap++;
            }
            right = min(right, x + 6.0);
        }
        vec2 lo = vec2(left - 9.0, a), hi = vec2(right, b);
        float r = min(ROUND, (b - a) * 0.5);
        vec2 q = abs(p - (lo + hi) * 0.5) - (hi - lo) * 0.5 + r;
        float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;      // below 0 inside the box
        float body = clamp(0.5 - d, 0.0, 1.0), line = body * clamp(d + 2.5, 0.0, 1.0), letter = ink(p);
        under = mix(under, vec4(TINT, 1.0), 0.55 * body * (1.0 - letter));
        under = mix(under, vec4(shown, 1.0), 0.9 * line * (1.0 - letter));
    }

    // The cursor glows like a candle: three waves that never line up the same way.
    float t = 6.2831853 * iTime / BEAT;
    float flame = 0.60 * sin(t) + 0.28 * sin(t * 1.73 + 1.3) + 0.12 * sin(t * 3.91 + 0.7);
    float glow = mix(DIMMEST, 1.0, 0.5 + 0.5 * flame);
    vec2 in_ = p - vec2(iCurrentCursor.x, top);
    if (in_.x >= -2.0 && in_.y >= 0.0 && in_.x < w && in_.y < tall) {
        bool block = iCurrentCursor.z >= tall * 0.3, on = false;
        for (int i = 0; i < 20 && !on; i++)                  // is it on a letter?
            on = block && distance(texture(iChannel0, (vec2(iCurrentCursor.x, top) + vec2(w * (0.2 + 0.2 * float(i - i / 4 * 4)), tall * (0.2 + 0.15 * float(i / 4)))) / iResolution.xy).rgb, accent) > 0.25;
        if (!on) { if (in_.x >= 0.0) under = vec4(mix(TINT, shown, glow), 1.0); }
        else {                                               // then a thin line before it, and the letter as it was
            float letter = in_.x < 0.0 ? 0.0 : smoothstep(0.25, 0.65, distance(c.rgb, accent));
            if (in_.x >= 0.0) under = vec4(mix(TINT, WORD, letter), 1.0);
            if (in_.x < 2.0) under = vec4(mix(TINT, shown, max(0.8, glow)), 1.0);
        }
    }
    return under;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec4 c = texture(iChannel0, fragCoord / iResolution.xy);
    vec4 was = c;
    c = moving(c, fragCoord);
    if (RGB && c == was) c = colours(c, fragCoord);
    fragColor = c;
    if (c.a < 0.98) {                                        // a letter needs no halo of its own
        float near = 0.0, far = 0.0;
        for (int i = 0; i < 8; i++) {
            float t = 0.78539816 * float(i);
            vec2 d = vec2(cos(t), sin(t));
            near += ink(fragCoord + d * 2.5);
            far += ink(fragCoord + vec2(d.x * 0.924 - d.y * 0.383, d.x * 0.383 + d.y * 0.924) * 7.0);
        }
        float halo = STRENGTH * clamp(near / 8.0 * 1.8 + far / 8.0 * 1.35, 0.0, 1.0);
        float still = halo * (1.0 - ink(fragCoord)) * 0.6;
        // Colours are premultiplied: filling in what shows through is adding solidity.
        fragColor = vec4(mix(c.rgb, HALO * c.a, still) + HALO * (1.0 - c.a) * halo, c.a + (1.0 - c.a) * halo);
    }
    fragColor = typing(fragColor, texture(iChannel0, fragCoord / iResolution.xy), fragCoord);
}
