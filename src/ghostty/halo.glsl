// Keeps text readable on any picture, and draws the box you type in and its cursor.
// Ghostty draws the empty background half see-through (background-opacity in
// leet.conf) and letters solid, so how solid a pixel is tells where text is.
// "leet theme" copies this file with other values for the lines marked THEME.
const float EMPTY = 0.5;      // keep equal to background-opacity
const float STRENGTH = 0.80;  // THEME 0 = no halo, 1 = solid right next to the letters
const vec3 HALO = vec3(0.0);  // THEME the halo's colour
const vec3 TINT = vec3(0.07, 0.20, 0.08);   // THEME behind the words you type
const vec3 WORD = vec3(0.93);               // THEME a letter under the cursor
const float ROUND = 0.0;      // THEME how round the box's corners are, in pixels
const vec3 MAIN = vec3(0.43, 0.84, 0.35);    // THEME the main colour
const bool LIGHT = false;     // THEME dark words on a light ground
const bool RGB = false;       // THEME greens run through all colours
const bool QUIET = false;     // THEME nothing moves: a thin still line round the box, a steady cursor
const int FORM = 0;           // THEME the box's outline: 0 = lights that run round it; 1 line, 2 underline, 3 corners, 4 side, 5 bevel, 6 inset, 7 none
const vec3 DEEP[4] = vec3[4](vec3(0.40, 0.05, 0.01), vec3(0.40, 0.05, 0.01), vec3(0.40, 0.05, 0.01), vec3(0.40, 0.05, 0.01));   // THEME the text box's colours: where it is nearly out,
const vec3 FIRE[4] = vec3[4](vec3(1.00, 0.36, 0.05), vec3(1.00, 0.36, 0.05), vec3(1.00, 0.36, 0.05), vec3(1.00, 0.36, 0.05));   // THEME where it glows,
const vec3 TIP[4] = vec3[4](vec3(1.00, 0.80, 0.36), vec3(1.00, 0.80, 0.36), vec3(1.00, 0.80, 0.36), vec3(1.00, 0.80, 0.36));    // THEME and where it is hottest
const vec3 EDGE = vec3(0.43, 0.84, 0.35);   // THEME the box's thin border, before the light that runs round it
const float EMBERS = 0.62;    // THEME how strongly they show behind the words; 0 = plain
const int MANY = 1;           // THEME how many effects are in here (1 to 4): each terminal shows its own
int MINE = 0;                 // which of them this terminal shows: two bits of its cursor's colour say so
vec3 DP, FR, TP;              // its colours
const float BEAT = 1.8;       // seconds for one swell of the cursor, like a flame; more = slower
const float DIMMEST = 0.45;   // how bright it stays at the faintest point; 1 = steady
const bool PANES = false;     // blocks drawn inside one terminal, with lines between them (tmux)
const float ROW = 1.15;       // height of a row next to the cursor's (adjust-cell-height)
const float PAD = 20.0;       // window-padding-x, in pixels
const int MOST = 30;          // rows the box can grow to

float ink(vec2 p) {
    return clamp((texture(iChannel0, p / iResolution.xy).a - EMPTY) / (1.0 - EMPTY), 0.0, 1.0);
}
bool solid(vec2 p) { return ink(p) > 0.35; }

bool lineAt(float x, float y, float h, float slack) {
    bool on = false;
    float by = h > 30.0 ? 2.0 : 1.0;                        // lines are two pixels thick on a sharp screen
    for (float k = -slack; k <= slack && !on; k += by) on = solid(vec2(x, y + k));
    return on && !solid(vec2(x, y - h * 0.32)) && !solid(vec2(x, y + h * 0.32));
}
// Is this row a line across the screen, as above and below Claude's text box?
bool rule(float y, float h, float slack) {
    bool all = true;
    for (int i = 0; i < 5 && all; i++) all = lineAt(iCurrentCursor.x + (iResolution.x - iCurrentCursor.x) * (0.08 + 0.17 * float(i)), y, h, slack);
    if (all) return true;
    // Something may be written over part of it: then its right end will do.
    for (int i = 0; i < 6; i++) if (!lineAt(PAD + (iResolution.x - 2.0 * PAD) * (0.70 + 0.045 * float(i)), y, h, slack)) return false;
    return true;
}
// The nearest such line, from a to b rows below y (above, if h is negative). 0 = none.
int lineNear(float y, float h, int a, int b) {
    for (int i = a; i <= b; i++) if (rule(y + h * float(i), abs(h), 3.0 + float(i) * 0.5)) return i;
    return 0;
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

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
// What moves behind the words you type. No effect gets bright right next to a letter (see typing).
float fbm(vec2 p) { return 0.55 * noise(p) + 0.29 * noise(p * 2.1 + 7.3) + 0.16 * noise(p * 4.3 + 3.1); }
vec3 ramp(float v) {                                          // cold to hot: nearly nothing, DP, FR, TP, almost white
    vec3 c = mix(DP * 0.16, DP, smoothstep(0.02, 0.22, v));
    c = mix(c, FR, smoothstep(0.18, 0.50, v));
    c = mix(c, TP, smoothstep(0.50, 0.82, v));
    return mix(c, vec3(1.0, 0.97, 0.86), 0.55 * smoothstep(0.85, 1.0, v));
}
float sparks(vec2 p, float size, vec2 drift, float many) {    // small points that travel and go out
    vec2 g = (p - drift * iTime) / size, at = floor(g);
    float born = hash(at + 3.7);
    return step(1.0 - many, born) * (0.5 + 0.5 * sin(iTime * (1.5 + 2.0 * born) + born * 40.0)) * smoothstep(0.13, 0.02, length(fract(g) - vec2(0.3 + 0.4 * hash(at), 0.5)));
}
//FX (themes.py puts the chosen effects here; they are in effects.py)
vec3 fx(int which, vec2 p, vec2 lo, vec2 hi, vec2 u, float tall, float A, float t) { return vec3(0.0); }
//FX
vec3 embers(vec2 p, vec2 lo, vec2 hi) {
    float tall = clamp(hi.y - lo.y, 34.0, 120.0);
    vec3 c = max(fx(MINE, p, lo, hi, vec2(p.x - lo.x, hi.y - p.y) / tall, tall, (hi.x - lo.x) / tall, iTime), vec3(0.0));
    if (LIGHT && FORM > 0) return 0.975 * mix(vec3(1.0), 0.80 * pow(c / max(max(c.r, max(c.g, c.b)), 0.01), vec3(0.55)), clamp(1.5 * max(c.r, max(c.g, c.b)) - 0.08, 0.0, 0.85));      // steel: quiet tints on a white plate
    if (LIGHT) return mix(vec3(1.0), c, 0.16 + 0.40 * clamp(max(c.r, max(c.g, c.b)), 0.0, 1.0));      // on paper: washes of colour
    return min(c * min(1.0, 0.50 / max(dot(c, vec3(0.30, 0.59, 0.11)), 0.01)), vec3(1.0));           // never so bright that words drown in it
}
// Its border: two lights that chase each other round, each with a tail that cools.
vec3 chasing(vec2 p, vec2 lo, vec2 hi) {
    if (QUIET) return mix(LIGHT ? vec3(1.0) : vec3(0.0), MAIN, 0.62);
    float w = hi.x - lo.x, h = hi.y - lo.y, all = 2.0 * (w + h);
    float t = p.y - lo.y, b = hi.y - p.y, l = p.x - lo.x, r = hi.x - p.x, m = min(min(t, b), min(l, r));
    float at = m == t ? l : m == r ? w + t : m == b ? w + h + r : 2.0 * w + h + b;
    float gap = max(all / 2.0, 1.0);
    float back = fract((iTime * 520.0 - at) / gap) * gap;       // pixels behind the nearest light
    float head = exp(-back / 14.0), tail = exp(-back / min(260.0, gap * 0.45));
    vec3 c = mix(LIGHT ? mix(EDGE, vec3(1.0), 0.25) : EDGE * 0.55, FR, tail);
    c = mix(c, TP, 0.8 * tail * tail);
    return mix(c, LIGHT ? DP : vec3(1.0), head);
}
// The quiet outlines (the steel theme): colour, and how much of it.
vec4 outline(vec2 p, vec2 lo, vec2 hi, float body, float line) {
    float t = p.y - lo.y, b = hi.y - p.y, l = p.x - lo.x, r = hi.x - p.x, down = clamp(t / max(hi.y - lo.y, 1.0), 0.0, 1.0);
    vec3 m = mix(LIGHT ? vec3(1.0) : vec3(0.0), MAIN, 0.62);
    if (FORM == 2) return vec4(mix(m, MAIN, 0.6), body * step(b, 2.5));
    if (FORM == 3) return vec4(mix(m, MAIN, 0.7), line * step(min(l, r), 16.0) * step(min(t, b), min(12.0, (hi.y - lo.y) * 0.34)));
    if (FORM == 4) return vec4(mix(m, MAIN, 0.8), body * step(l, 3.5));
    if (FORM == 5) return vec4(LIGHT ? mix(vec3(1.0), m * 0.82, down) : mix(min(m * 1.35, vec3(1.0)), m * 0.38, down), line);
    if (FORM == 6) return vec4(LIGHT ? m * 0.85 : mix(vec3(0.02), m, down), body * max(line / max(body, 0.01) * (LIGHT ? 0.35 + 0.3 * (1.0 - down) : 0.8), (LIGHT ? 0.22 : 0.55) * exp(-t / 5.0)));
    if (FORM == 7) return vec4(0.0);
    return vec4(m, line);
}

vec4 typing(vec4 under, vec4 c, vec2 p) {
    float tall = iCurrentCursor.w, w = max(iCurrentCursor.z, tall * 0.42), h = tall * ROW;
    vec3 raw = iCurrentCursorColor.rgb, accent = p3(raw);
    // wrap.py and attach.zsh turn the cursor grey when you clicked outside the box.
    float most = max(raw.r, max(raw.g, raw.b)), least = min(raw.r, min(raw.g, raw.b));
    if (iCursorVisible == 0 || tall < 4.0) return under;
    bool calm = iFocus == 0 || most - least < 0.12;        // you are in another block, or clicked outside the box
    MINE = int(mod(floor(raw.b * 255.0 / 4.0 + 0.13), 4.0)); if (MINE >= MANY) MINE -= MANY * (MINE / MANY);
    DP = DEEP[MINE]; FR = FIRE[MINE]; TP = TIP[MINE];
    float top = iCurrentCursor.y - tall, mid = iCurrentCursor.y - tall * 0.5;
    if (abs(p.y - mid) > h * (float(MOST) + 1.0)) return under;
    float right = iResolution.x - PAD - 8.0, first = PAD + mod(iCurrentCursor.x - PAD, w);
    float edge = first + w * (floor((right - first) / w) - 1.0);
    vec3 shown = QUIET ? MAIN : mix(FR, TP, 0.35);                     // accent itself is needed to tell the cursor from letters

    // How many rows of the box are above and below the cursor's?
    int up = 0, down = 0;
    bool box = false;
    if (!PANES) {
        // This runs for every pixel of every frame, so most of them must be done after a few looks at the screen.
        // away: how many rows this pixel is from the cursor's. It only matters if the box reaches that far.
        int away = int(ceil(abs(p.y - mid) / h - 0.5));
        if (away > 0) {
            if (p.x < first - 10.0 || p.x > right + 1.0) return under;
            float dir = p.y < mid ? -h : h;
            if (!cell(edge, p.y < mid ? mid - h : mid, w, h)) {   // not a long command line, so only a box between two lines
                if (lineNear(mid, dir, 1, min(2, away)) > 0) return under;      // a line before we get here: outside
                int far = lineNear(mid, dir, away + 1, MOST);
                if (far == 0 || lineNear(mid, dir, 3, away) > 0) return under;
                int other = lineNear(mid, -dir, 1, MOST);
                if (other == 0) return under;
                up = p.y < mid ? far : other; down = p.y < mid ? other : far;
            }
        }
        if (up == 0) {
            up = lineNear(mid, -h, 1, MOST);
            if (up > 0) down = lineNear(mid, h, 1, MOST);
        }
        box = up > 0 && down > 0;
        if (!box) {                                          // a command line: rows above that are full to the edge belong to it
            up = down = 1;
            for (int i = 1; i <= MOST; i++) { if (!cell(edge, mid - h * float(i), w, h)) break; up = i + 1; }
            for (int i = 0; i <= MOST; i++) { if (!cell(edge, mid + h * float(i), w, h)) break; down = i + 2; }
        }
    } else up = down = 1;
    if (calm && !box) return under;
    float a = mid - h * (float(up) - 0.5) + 1.0, b = mid + h * (float(down) - 0.5) - 1.0;

    if (p.y >= a - 1.0 && p.y <= b + 1.0 && !(PANES && across(p, w, top, h))) {
        // Left: after the arrow. In a shell the last bits of the cursor's colour say how wide the prompt is.
        ivec3 bits = ivec3(raw * 255.0 + 0.5) & 3;
        int prompt = bits.r * 16 + bits.g * 4 + bits.b;
        float left = first + w * (box ? 2.0 : up == 1 ? float(prompt) : 0.0);
        vec2 lo = vec2(left - 9.0, a), hi = vec2(right, b);
        float r = min(ROUND, (b - a) * 0.5);
        vec2 q = abs(p - (lo + hi) * 0.5) - (hi - lo) * 0.5 + r;
        float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;      // below 0 inside the box
        float body = clamp(0.5 - d, 0.0, 1.0), line = body * clamp(d + 2.5, 0.0, 1.0), letter = ink(p);
        // Grey words in the box, such as a suggested prompt, must stay readable on what moves behind them.
        float bright = max(under.r, max(under.g, under.b)) / max(under.a, 0.01), grey = bright - min(under.r, min(under.g, under.b)) / max(under.a, 0.01);
        if (body > 0.0 && letter > 0.02 && grey < 0.22) under.rgb = LIGHT ? min(under.rgb, vec3(0.36 * under.a)) : under.rgb * clamp(0.90 / max(bright, 0.05), 1.0, letter > 0.5 && bright > 0.24 ? 3.6 : 1.0);
        if (calm) {                                          // plain and quiet, with a thin border
            under = mix(under, vec4(LIGHT ? vec3(1.0) : TINT * 0.45, 1.0), 0.82 * body * (1.0 - letter));
            return mix(under, vec4(EDGE * 0.85, 1.0), 0.85 * line * (1.0 - letter));
        }
        if (body > 0.0 && EMBERS > 0.0) {
            float by = 0.0;                                  // dim it round the letters, so that every word stays clear
            for (int i = 0; i < 8; i++) { vec2 dir = vec2(cos(0.7854 * float(i)), sin(0.7854 * float(i))); by += ink(p + dir * 2.5) + 0.7 * ink(p + dir * 5.5); }
            by = clamp(by / 5.0, 0.0, 1.0);
            vec3 c = embers(p, lo, hi);
            under = mix(under, vec4(LIGHT ? mix(c, vec3(1.0), 0.92 * by) : c * (1.0 - 0.94 * by), 1.0), EMBERS * body * (1.0 - letter));
        }
        if (FORM > 0) { vec4 o = outline(p, lo, hi, body, line); under = mix(under, vec4(o.rgb, 1.0), 0.95 * o.a * (1.0 - letter)); }
        else under = mix(under, vec4(chasing(p, lo, hi), 1.0), 0.95 * line * (1.0 - letter));
    }

    // The cursor glows like a candle: three waves that never line up the same way.
    float t = 6.2831853 * iTime / BEAT;
    float flame = 0.60 * sin(t) + 0.28 * sin(t * 1.73 + 1.3) + 0.12 * sin(t * 3.91 + 0.7);
    float glow = QUIET ? 0.9 : mix(DIMMEST, 1.0, 0.5 + 0.5 * flame);
    vec2 in_ = p - vec2(iCurrentCursor.x, top);
    if (in_.x >= -2.0 && in_.y >= 0.0 && in_.x < w && in_.y < tall) {
        bool block = iCurrentCursor.z >= tall * 0.3, on = false;
        for (int i = 0; i < 20 && !on; i++)                  // is it on a letter?
            on = block && distance(texture(iChannel0, (vec2(iCurrentCursor.x, top) + vec2(w * (0.2 + 0.2 * float(i - i / 4 * 4)), tall * (0.2 + 0.15 * float(i / 4)))) / iResolution.xy).rgb, accent) > 0.25;
        if (!on) { if (in_.x >= 0.0) under = vec4(mix(TINT, shown, glow), 1.0); }
        else {                                               // then a thin line before it, and the letter as it was
            float letter = in_.x < 0.0 ? 0.0 : smoothstep(0.25, 0.65, distance(c.rgb, accent));
            vec3 word = vec3(0.0);                           // as bright as the letters after it: a suggested prompt is grey
            for (int i = 0; i < 48; i++) {
                vec4 s = texture(iChannel0, (vec2(iCurrentCursor.x + w * (1.15 + 0.2 * float(i - i / 12 * 12)), top + tall * (0.32 + 0.14 * float(i / 12)))) / iResolution.xy);
                if (s.a > 0.9 && dot(s.rgb, vec3(1.0)) > dot(word, vec3(1.0))) word = s.rgb;
            }
            float k = max(word.r, max(word.g, word.b));
            word = LIGHT || k < 0.24 ? WORD : word * max(1.0, 0.90 / k);
            if (in_.x >= 0.0) under = vec4(mix(TINT, word, letter), 1.0);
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
            far += ink(fragCoord + vec2(d.x * 0.924 - d.y * 0.383, d.x * 0.383 + d.y * 0.924) * 7.0);
        }
        for (int i = 0; i < 8; i++) {                        // every other one first: on empty ground those four are enough
            if (i == 4 && near + far == 0.0) break;
            float t = 0.78539816 * float(i < 4 ? 2 * i : 2 * i - 7);
            near += ink(fragCoord + vec2(cos(t), sin(t)) * 2.5);
        }
        float halo = STRENGTH * clamp(near / 8.0 * 1.8 + far / 8.0 * 1.35, 0.0, 1.0);
        float still = halo * (1.0 - clamp((c.a - EMPTY) / (1.0 - EMPTY), 0.0, 1.0)) * 0.6;
        // Colours are premultiplied: filling in what shows through is adding solidity.
        fragColor = vec4(mix(c.rgb, HALO * c.a, still) + HALO * (1.0 - c.a) * halo, c.a + (1.0 - c.a) * halo);
    }
    fragColor = typing(fragColor, was, fragCoord);
}
