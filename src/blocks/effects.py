"""What can move behind the words you type: over 200 effects from about 60 little drawing machines.
Each machine is a few lines for the graphics card. K0 to K3 are its knobs. An effect is a machine, its knobs and,
if it needs them (blood is red on every wallpaper), its own two colours. themes.py puts only the chosen ones into the shader.

In a machine:  p pixels, lo hi the box, u across and up in box heights, y = u.y (0 bottom, 1 top), t seconds, A the width in
box heights, q = p / 48, e about a pixel.  c is the colour to give back. DP FR TP are the dark, the main and the light colour.
"""
HELP = """
vec2 turn(vec2 p, float a) { float s = sin(a), k = cos(a); return vec2(k * p.x - s * p.y, s * p.x + k * p.y); }
float seg(vec2 p, vec2 a, vec2 b) { vec2 d = b - a; return length(p - a - d * clamp(dot(p - a, d) / max(dot(d, d), 1e-5), 0.0, 1.0)); }
float on(float d, float e) { return smoothstep(e, -e, d); }       // 1 where the distance d is below 0
float ridge(vec2 p) { return 1.0 - abs(2.0 * fbm(p) - 1.0); }
"""
M = dict(
fire="""float x = u.x / K1, b = (noise(vec2(x * 0.8, y * 1.4 - t * K2 * 0.7)) - 0.5) * 1.1 * y + K3 * y;
 float r = K0 * (0.42 + 0.75 * noise(vec2(x * 0.75 + 4.0, t * 0.85))), n = fbm(vec2((x - b) * 1.5 + b * 0.5, y * 1.25 - t * K2));
 float v = clamp((r - y) * 1.15 + (n - 0.5) * 1.9 * (0.35 + y), 0.0, 1.0); v *= mix(1.0, 0.45 + 0.9 * n, smoothstep(0.55, 1.0, v)); c = ramp(v * 0.86) * 0.84 + TP * sparks(p, 24.0, vec2(5.0 + 60.0 * K3, -30.0 * K2), 0.10) * (1.0 - v);""",
coals="""float v = clamp(fbm(q * K0 + vec2(t * 0.05, 0.0)) * 1.6 - 0.45 - 0.25 * y, 0.0, 1.0) * (0.72 + 0.28 * sin(t * K1 + 6.0 * noise(q)));
 c = ramp(v * 0.72) + TP * 0.8 * sparks(p, 26.0, vec2(4.0, -K2), K3);""",
cracks="""vec2 w = q * K0 + vec2(t * K1, 0.0); w += 0.5 * vec2(noise(w * 1.3 + t * K1 * 1.2), noise(w * 1.3 + 9.0 - t * K1)); c = ramp(K3 + pow(ridge(w * 1.5), K2) * 0.86);""",
frost="""float d = min(min(p.x - lo.x, hi.x - p.x), min(p.y - lo.y, hi.y - p.y)) / tall, n = 1.0 - abs(2.0 * noise(vec2(q.x * 3.0 + q.y * 2.0, q.y * 3.0 - q.x * 2.0) * K0) - 1.0);
 c = ramp(clamp(pow(n, K1) * (0.95 + 0.25 * sin(t * K2) - 1.5 * d) + 0.10, 0.0, 1.0) * 0.8) + vec3(0.9) * sparks(p, 18.0, vec2(0.0, 3.0), K3);""",
pool="""vec2 w = q * K0; for (int i = 0; i < 3; i++) w += 0.42 * vec2(sin(w.y * 1.7 + t * K1 + float(i)), cos(w.x * 1.5 - t * K1 * 0.8 + float(i) * 2.0));
 c = ramp(K2 + K3 * pow(1.0 - abs(sin(w.x + w.y)), 3.0));""",
bolt="""c = ramp(K3 * fbm(q + vec2(t * 0.25, 0.0))); for (int i = 0; i < 3; i++) { if (float(i) >= K2) break; float f = float(i) * 0.37, b = floor(t * K0 + f), k = step(K1, hash(vec2(b, 2.0 + float(i)))) * exp(-fract(t * K0 + f) * 4.0);
 float z = lo.y + (hi.y - lo.y) * (0.1 + 0.8 * fbm(vec2(p.x / 60.0, b * 7.0 + float(i) * 31.0))), d = abs(p.y - z); c += ramp(0.12) * k * 0.6 + TP * k * (exp(-d / 1.6) + 0.35 * exp(-d / 9.0)); }""",
aurora="""float x = p.x / (110.0 * K0) + 0.5 * noise(vec2(p.x / 150.0, t * 0.25 * K1)), f = pow(0.5 + 0.5 * sin(6.28 * x + 3.0 * noise(vec2(x * 2.0, t * 0.35 * K1))), K2);
 c = mix(DP * 0.16, mix(FR, TP, clamp(y, 0.0, 1.0)), 0.75 * f * (0.65 + 0.35 * noise(vec2(p.x / K3, t * 0.8))) * smoothstep(-0.1, 0.5, y));""",
stars="""c = ramp(K0 * fbm(q * 0.8 + vec2(t * 0.04, 0.0))) + TP * sparks(p, 15.0, vec2(-K1, 0.0), K2) + vec3(0.8) * sparks(p + 9.0, 31.0, vec2(-2.3 * K1, 0.0), K3);""",
tumble="""c = ramp(0.10 + 0.10 * noise(q * 0.7 + vec2(t * 0.3, 0.0))); for (int i = 0; i < 2; i++) { float big = 30.0 + 14.0 * float(i); vec2 g = (p - vec2(K0, K1) * (1.0 + 0.5 * float(i)) * t + vec2(0.0, 5.0 * sin(t * 1.3 + p.x / 70.0))) / big, at = floor(g), f = fract(g) - 0.5;
 float h = hash(at + 11.0 * float(i)), a = t * (1.0 + 2.0 * h) + h * 6.28; f = turn(f, a); float s = max(0.30, abs(cos(a * 1.7))), d = K2 < 0.5 ? length(vec2(f.x, f.y * 2.4 / s)) - 0.16 : max(abs(f.x) - 0.13, abs(f.y) - 0.10 * s);
 vec3 k = K3 > 0.5 ? rainbow(hash(at + 5.0)) : mix(FR, TP, hash(at + 5.0)); c = mix(c, k * 0.8, on(d, 0.035) * step(0.52, h)); }""",
rain="""c = ramp(0.14 + 0.06 * y); for (int i = 0; i < 2; i++) { float w = (9.0 + 6.0 * float(i)) / K0, a = p.x + p.y * K1, o = floor(a / w), h = hash(vec2(o, 3.0 + float(i))), d = fract((p.y - lo.y) / 90.0 - t * K2 * (1.7 + 0.8 * h) + h * 9.0);
 c += FR * 0.55 * smoothstep(0.72, 1.0, d) * smoothstep(1.3, 0.2, abs(fract(a / w) - 0.5) * w); } vec2 g = vec2(p.x / 46.0, floor(t * 1.4)); float r = fract(t * 1.4), l = length(vec2((fract(g.x) - 0.5) * 46.0, (hi.y - 4.0 - p.y) * 2.6));
 c += TP * K3 * step(0.45, hash(floor(g))) * (1.0 - r) * smoothstep(1.8, 0.4, abs(l - r * 15.0));""",
sand="""float d = sin(p.y / K0 + 3.0 * noise(vec2(p.x / 70.0 - t * 0.25 * K1, p.y / 40.0)) + p.x / 60.0); c = ramp(K3 + 0.11 * d + 0.10 * noise(vec2(p.x / 90.0 - t * 1.2 * K1, p.y / 14.0))) + TP * K2 * smoothstep(0.80, 1.0, noise(vec2(p.x / 9.0 - t * 16.0 * K1, p.y / 1.6)));""",
wander="""c = ramp(K3 + 0.08 * noise(q + t * 0.06)); for (int i = 0; i < 2; i++) { vec2 g = p / (K0 * (1.0 + 0.38 * float(i))) + float(i) * 3.7, at = floor(g); float h = hash(at), a = t * K1 * (0.35 + 0.5 * h) + h * 40.0,
 d = length((fract(g) - 0.5 - 0.27 * vec2(cos(a), sin(a * 1.3))) * 44.0), k = pow(0.5 + 0.5 * sin(t * (0.8 + h) + h * 30.0), 2.0) * step(0.35, h); c += k * (TP * smoothstep(K2, K2 * 0.3, d) + FR * 0.45 * exp(-d / (K2 * 2.3)) * smoothstep(20.0, 8.0, d)); }""",
bubble="""c = ramp(K3 + 0.07 * sin(p.x / 40.0 + t * 0.5) * y); for (int i = 0; i < 3; i++) { float b = (17.0 + 11.0 * float(i)) * K0; vec2 g = vec2(p.x + 4.0 * sin(t * 1.1 + p.y / 22.0), p.y + t * K1 * (13.0 + 9.0 * float(i))) / b, at = floor(g); float h = hash(at + 7.0 * float(i)), r = b * (0.12 + 0.16 * hash(at + 2.0));
 vec2 f = (fract(g) - 0.5) * b; float d = length(f); c += step(1.0 - K2, h) * (FR * 0.55 * smoothstep(1.4, 0.3, abs(d - r)) + TP * 0.8 * smoothstep(1.7, 0.4, length(f + r * 0.45))); }""",
snow="""c = ramp(0.13 + 0.12 * smoothstep(0.35, -0.05, y + 0.12 * noise(vec2(p.x / 26.0, 1.0)))); for (int i = 0; i < 4; i++) { float b = (13.0 + 8.0 * float(i)) / K2; vec2 g = vec2(p.x - K1 * t * (1.0 + 0.4 * float(i)) + 5.0 * sin(t * 0.8 + p.y / 25.0 + float(i)), p.y - t * K0 * (9.0 + 8.0 * float(i))) / b, at = floor(g);
 c += mix(TP, vec3(1.0), K3) * 0.75 * step(0.55, hash(at + 5.0 * float(i))) * smoothstep(1.0 + 0.7 * float(i), 0.2, length((fract(g) - 0.25 - 0.5 * vec2(hash(at + 1.0), hash(at + 2.0))) * b)); }""",
mist="""float a = fbm(vec2(q.x * 0.8 * K0 - t * K1, q.y * 1.6 * K0)), b = fbm(vec2(q.x * 0.6 * K0 + t * K1 * 0.7 + 5.0, q.y * 1.3 * K0 + 2.0)); c = ramp(0.06 + K2 * smoothstep(0.35, 0.85, a) + K3 * smoothstep(0.4, 0.8, b));""",
runes="""vec2 g = p / vec2(19.0, 23.0) / K0 + vec2(0.0, K3 * t), at = floor(g), f = fract(g); float s = 0.0; for (int i = 0; i < 3; i++) { float a = floor(hash(at + float(i)) * 6.0), b = floor(hash(at + 9.0 + float(i)) * 6.0); s = max(s, smoothstep(0.075, 0.03, seg(f, vec2(0.28 + 0.4 * mod(a, 2.0), 0.2 + 0.3 * floor(a / 2.0)), vec2(0.28 + 0.4 * mod(b + 1.0, 2.0), 0.2 + 0.3 * floor(b / 2.0))))); }
 float k = pow(0.5 + 0.5 * sin(t * K1 - at.x * K2 + 5.0 * hash(at + 4.0)), 3.0); c = ramp(0.08) + s * mix(DP * 0.7, mix(FR, TP, k), k);""",
code="""float w = 11.0 * K0, o = floor(p.x / w), h = hash(vec2(o, 1.0)); vec2 g = vec2(p.x / w, p.y / (w * 1.4)), at = vec2(o, floor(g.y)), f = fract(g); float s = 0.0, z = floor(t * 3.0 * hash(at));
 for (int i = 0; i < 3; i++) { float a = floor(hash(at + float(i) + z) * 6.0), b = floor(hash(at + 9.0 + float(i) + z) * 6.0); s = max(s, smoothstep(0.10, 0.03, seg(f, vec2(0.25 + 0.45 * mod(a, 2.0), 0.2 + 0.3 * floor(a / 2.0)), vec2(0.25 + 0.45 * mod(b + 1.0, 2.0), 0.2 + 0.3 * floor(b / 2.0))))); }
 float d = fract((p.y - lo.y) / (tall * K2) - t * K1 * (0.5 + h) + h * 7.0); c = ramp(0.07) + s * mix(DP * 0.5, mix(FR, TP, pow(d, 12.0)), pow(d, K3));""",
wave="""float x = u.x - t * K2, o = floor(x / K0), f = fract(x / K0), b = 0.55 + 0.45 * hash(vec2(o, 3.0)), s = 0.20 + 0.05 * sin(u.x * 5.0 + t * 2.0) + K1 * b * pow(f, 2.6) * smoothstep(1.0, 0.94, f);
 float n = fbm(vec2(u.x * 2.4 - t * K2 * 0.7, y * 3.0)), k = on(y - s, 0.03); c = mix(ramp(0.10 + 0.10 * n), ramp(0.24 + 0.34 * y / s * n * 1.6), k);
 c += mix(TP, vec3(1.0), 0.55) * K3 * (exp(-abs(y - s) * 13.0) * (0.35 + noise(vec2(u.x * 13.0 - t * 5.0, y * 11.0 + t * 3.0))) + (1.0 - k) * exp(-(y - s) * 5.0) * f * f * step(0.72, noise(vec2(u.x * 22.0 - t * 14.0, y * 19.0 + t * 5.0))));""",
swirl="""vec2 m = vec2((fract(u.x / K0) - 0.5) * K0, (y - 0.5) * 2.0); float r = length(m), a = atan(m.y, m.x), s = 0.5 + 0.5 * sin(a * K1 + log(r + 0.06) * K2 - t * K3), n = fbm(vec2(r * 4.0 - t * 0.4 + 1.6 * cos(a), 3.0 + 1.6 * sin(a)));
 c = ramp(clamp((0.35 + 0.65 * s) * (0.45 + n) * exp(-r * 0.55) * smoothstep(0.03, 0.30, r) * smoothstep(0.5, 0.40, abs(m.x) / K0) * 0.95, 0.0, 1.0));""",
funnel="""c = ramp(0.10 + 0.18 * fbm(vec2(u.x * 0.9 - t * 0.5, y * 1.5)) * y); for (int i = 0; i < 4; i++) { float f = float(i), x = mod(t * K0 * (0.6 + 0.3 * f) + f * A * 0.29, A + 3.0) - 1.5, w = 0.05 + K1 * y * y, d = (u.x - x - 0.22 * sin(y * 4.0 + t * 2.0 + f) * y) / w;
 c += ramp(0.62) * exp(-d * d * 1.4) * (0.5 + 0.5 * sin(y * K3 + d * 2.5 - t * K2)) + TP * 0.55 * exp(-abs(u.x - x) * 2.2) * smoothstep(0.45, 0.0, y) * noise(vec2(u.x * 14.0 - t * 9.0, y * 14.0)); }""",
fountain="""float o = floor(u.x / K0), x = (fract(u.x / K0) - 0.5) * K0; float v = K1 - abs(x) * 0.85 + 0.03 * noise(vec2(u.x * 9.0, o)); c = ramp(0.10 + 0.10 * fbm(q + t * 0.1)); c = mix(c, ramp(0.07 + 0.30 * exp(-abs(x) * 9.0) * noise(vec2(x * 14.0, y * 5.0 + t * 1.5))), on(y - v, 0.02) * step(0.01, K1));
 c += FR * 0.7 * exp(-length(vec2(x * 2.0, y - K1)) * 5.0) * (0.7 + 0.3 * sin(t * 7.0 + o)); for (int i = 0; i < 14; i++) { float h = hash(vec2(o, float(i))), g = hash(vec2(float(i), o + 5.0)), a = fract(t * K2 * (0.6 + 0.6 * h) + h * 7.0); vec2 w = vec2((g - 0.5) * K3 * a, K1 + a * (1.3 + h) - 1.9 * a * a);
 float d = length(vec2(x, y) - w); c += mix(TP, FR, a) * (on(d - 0.025, 0.018) + 0.25 * exp(-d * 18.0)) * (1.0 - a); }""",
burst="""c = ramp(0.09 + 0.05 * fbm(q)); for (int i = 0; i < 7; i++) { float s = t * K0 + float(i) * 0.143 * 5.0, n = floor(s), a = fract(s); vec2 m = u - vec2(hash(vec2(n, float(i))) * A, 0.25 + 0.55 * hash(vec2(float(i), n))); float r = length(m), g = atan(m.y, m.x), h = hash(vec2(n, 9.0));
 float w = pow(0.5 + 0.5 * sin(g * K3 + h * 6.0), 5.0), z = sqrt(a) * K1; vec3 k = K2 > 0.5 ? mix(rainbow(h), vec3(1.0), 0.2) : mix(TP, FR, a); c += k * (1.0 - a) * (1.1 * exp(-abs(r - z) * 26.0) * w + 0.5 * w * step(r, z) * exp(-(z - r) * 7.0)) + vec3(1.0, 0.95, 0.85) * exp(-r * 7.0) * exp(-a * 9.0); }""",
trace="""c = ramp(0.08) + DP * 0.25 * (step(0.96, fract(u.x * 2.0)) + step(0.93, fract(y * 4.0))); for (int i = 0; i < 3; i++) { if (float(i) >= K3) break; float f = float(i), x = u.x * K0 - t * K1, z = 0.5 + K2 * 3.0 * (noise(vec2(x * 7.0, f * 5.0)) - 0.5) * pow(noise(vec2(x * 0.45 - f, f + 3.0)), 2.0), d = abs(y - z);
 c += mix(FR, TP, 0.3 * f) * (on(d - 0.02, 0.025) + 0.3 * exp(-d * 13.0)); }""",
pulse="""float x = u.x / K0, f = fract(x), s = 0.42 + K2 * (exp(-pow((f - 0.5) * 34.0, 2.0)) - 0.45 * exp(-pow((f - 0.54) * 34.0, 2.0)) + 0.16 * exp(-pow((f - 0.34) * 14.0, 2.0)) + 0.2 * exp(-pow((f - 0.72) * 11.0, 2.0)));
 float b = fract(t * K1 - u.x / A), k = pow(1.0 - b, K3), d = abs(y - s) / (1.0 + 9.0 * exp(-pow((f - 0.52) * 18.0, 2.0))); c = ramp(0.07) + DP * 0.3 * step(0.94, fract(y * 4.0)) + (TP * on(d - 0.02, 0.02) + FR * 0.4 * exp(-d * 16.0)) * k + vec3(1.0) * exp(-length(vec2((b < 0.5 ? b : b - 1.0) * A, y - s)) * 16.0);""",
streak="""c = ramp(0.08 + 0.08 * fbm(q * 0.6)); vec2 g = vec2(cos(K2), sin(K2)); for (int i = 0; i < 14; i++) { float f = float(i), h = hash(vec2(f, floor(t * K0 * (0.6 + 0.7 * hash(vec2(f, 1.0))) + f * 0.37))), a = fract(t * K0 * (0.6 + 0.7 * hash(vec2(f, 1.0))) + f * 0.37); vec2 s = vec2(h * A, g.y < -0.05 ? 1.3 : g.y > 0.05 ? -0.3 : fract(h * 17.0)) + (g.y * g.y < 0.0026 ? vec2(-sign(g.x) * 2.0, 0.0) : vec2(0.0));
 vec2 w = u - s - g * a * K1; float l = dot(w, -g), d = abs(dot(w, vec2(-g.y, g.x))); c += (l > 0.0 ? mix(FR, TP, exp(-l * 4.0)) * exp(-l * K3) * exp(-d * 34.0) : vec3(0.0)) + vec3(1.0) * exp(-length(w) * 26.0); }""",
julia="""vec2 z = turn(vec2(abs(mod(u.x, 4.4) - 2.2) - 1.1, (y - 0.5) * 1.15) * K2, 0.25 * sin(t * 0.13)), k = vec2(K0, K1) + 0.035 * vec2(cos(t * 0.45), sin(t * 0.37)); float n = 0.0, m = 9.0; for (int i = 0; i < 30; i++) { z = vec2(z.x * z.x - z.y * z.y, 2.0 * z.x * z.y) + k; m = min(m, abs(z.x * z.y)); if (dot(z, z) > 16.0) break; n += 1.0; }
 float v = n / 30.0; c = K3 > 0.5 ? rainbow(v * 1.6 + t * 0.05) * (0.12 + 0.8 * v * (1.0 - 0.5 * step(0.99, v))) : ramp(v > 0.99 ? 0.22 + 0.5 * exp(-m * 40.0) : 0.05 + 0.95 * pow(v, 0.8));""",
fold="""vec2 z = vec2(abs(mod(u.x, 2.0 * K0) - K0), y - 0.5) * 1.6; float g = 0.0; for (int i = 0; i < 6; i++) { z = turn(abs(z) - K1, K2 + t * K3) * 1.28; g += exp(-abs(min(z.x, z.y)) * 14.0) * 0.32; } c = ramp(clamp(g * 0.55, 0.0, 1.0));""",
carpet="""ivec2 g = ivec2(floor(p / K0) + vec2(floor(t * K1), 0.0)); int v = (g.x & (g.y + int(floor(t * K2)))) & 63; float k = v == 0 ? 1.0 : 0.0, n = float((g.x ^ g.y) & 31) / 31.0; c = ramp(0.08 + k * (0.45 + 0.35 * sin(t + float(g.x) * 0.05)) + K3 * n * 0.30);""",
veins="""vec2 w = u * K0 + vec2(t * 0.02, 0.0); w += 0.6 * vec2(fbm(w * 1.1), fbm(w * 1.1 + 7.0)); float a = pow(ridge(w), K1), b = pow(ridge(w * 2.7 + 3.0), K1 * 0.8) * 0.55, s = pow(0.5 + 0.5 * sin(fbm(w * 0.5) * 22.0 - t * K2), 3.0); c = ramp(K3 + (a + b) * (0.26 + 0.62 * s));""",
mushroom="""c = ramp(0.08 + 0.10 * exp(-y * 3.0)); for (int i = 0; i < 3; i++) { float f = float(i), w = K0 * (0.7 + 0.35 * f), x = u.x / w + f * 0.37, o = floor(x), h = hash(vec2(o, f)), b = K1 * (0.35 + 0.65 * h) * (0.7 + 0.15 * f), m = (fract(x) - 0.5) * w - 0.04 * sin(t * 0.9 + h * 9.0) * y, r = (0.13 + 0.13 * h) * K0 * 1.6, k = 0.75 + 0.25 * sin(t * K2 + h * 20.0);
 c = mix(c, TP * 0.42, on(abs(m) - 0.03 - 0.02 * h, 0.012) * on(y - b, 0.02)); float d = length(vec2(m, (y - b) * 1.35)) - r; vec3 a = mix(FR * 0.62, TP, smoothstep(r, 0.0, length(vec2(m + r * 0.3, y - b - r * 0.5)))) * k; a = mix(a, vec3(1.0, 0.96, 0.88), 0.8 * on(length(fract(vec2(m, y - b) * 9.0 + h) - 0.5) - 0.2, 0.08));
 c = mix(c, a, on(d, 0.015) * step(b, y)); c += FR * 0.30 * k * exp(-max(d, 0.0) * 7.0) * step(y, b + 0.05) * smoothstep(0.5, 0.28, abs(fract(x) - 0.5)); } c += TP * sparks(p, 17.0, vec2(3.0, -9.0), K3);""",
puff="""c = ramp(0.08 + 0.10 * fbm(q + t * 0.05)); for (int i = 0; i < 2; i++) { float w = K0 * (1.0 + 0.6 * float(i)), x = u.x / w + 0.31 * float(i), o = floor(x), h = hash(vec2(o, float(i))), s = t * K1 * (0.6 + 0.6 * h) + h * 5.0, a = fract(s); vec2 m = vec2((fract(x) - 0.5) * w, y - 0.05 - a * 0.9); float r = 0.08 + 0.55 * a, d = length(m) / r;
 c += (ramp(0.55) * smoothstep(1.0, 0.0, d + 0.6 * noise(m * 9.0 + s)) + TP * 1.2 * step(d, 1.15) * step(1.0 - K2, hash(floor((m * 24.0 + h * 9.0) / (0.4 + a))))) * (1.0 - a); } c += TP * sparks(p, 12.0, vec2(4.0, -11.0), K3);""",
drip="""float a = u.x * K0, n = noise(vec2(a, floor(a) * 0.0 + t * K1)), m = noise(vec2(a * 2.7 + 9.0, t * K1 * 0.7)), l = 0.10 + 0.95 * pow(n, K2) + 0.12 * m, d = (1.0 - y) - l; c = ramp(0.06 + 0.05 * fbm(q)); float k = on(d, 0.025); c = mix(c, mix(DP * 0.9, FR * 0.78, smoothstep(-0.5, 0.0, d)), k);
 c += vec3(1.0, 0.93, 0.9) * K3 * k * exp(-abs(d + 0.07) * 30.0) * smoothstep(0.35, 0.8, m); float w = 0.9 / K0, o = floor(u.x / w), h = hash(vec2(o, 4.0)), s = fract(t * 0.35 * (0.6 + h) + h * 8.0); vec2 z = vec2((fract(u.x / w) - 0.3 - 0.4 * h) * w, y - 0.75 + 1.1 * s * s); c = mix(c, FR * 0.8, on(length(vec2(z.x, z.y * (z.y > 0.0 ? 0.45 : 1.0))) - 0.035, 0.015) * step(0.35, h));""",
eyes="""c = ramp(0.06 + 0.06 * fbm(q * 0.8 + t * 0.05)); float w = K0, o = floor(u.x / w), n = floor(y / 0.95), h = hash(vec2(o, n + 2.0)); vec2 m = vec2((fract(u.x / w) - 0.5) * w - (h - 0.5) * 0.15, fract(y / 0.95) * 0.95 - 0.48); float b = smoothstep(0.02, 0.12, abs(sin(t * 0.35 * (0.6 + h) + h * 20.0))) * step(1.0 - K2, h), z = 0.27 * b * (1.0 - pow(abs(m.x) / 0.42, 1.8)), k = on(abs(m.y) - z, 0.02) * step(0.02, b) * step(abs(m.x), 0.42);
 vec2 g = m - vec2(0.13 * sin(t * 0.7 + h * 30.0 + floor(t * 0.5 + h) * 2.0), 0.02 * sin(t)); float r = length(g); vec3 i = mix(mix(vec3(0.92, 0.88, 0.78), TP, 0.25), mix(FR, TP, 0.5 + 0.5 * sin(atan(g.y, g.x) * 17.0)), on(r - 0.19, 0.02)); i *= 1.0 - on(K1 > 0.5 ? length(g * vec2(3.4, 0.85)) - 0.13 : r - 0.085, 0.02); i += on(length(g + vec2(0.05, -0.06)) - 0.025, 0.015); c = mix(c + FR * 0.22 * b * exp(-length(m) * 4.0), i * (0.65 + 0.35 * K3), k);""",
strands="""c = ramp(0.09 + 0.08 * (1.0 - y)); for (int i = 0; i < 3; i++) for (int j = -1; j < 2; j++) { float f = float(i), w = K0 * (1.0 + 0.3 * f), o = floor(u.x / w + f * 0.33) + float(j), h = hash(vec2(o, f)), l = (0.55 + 0.6 * h) * (1.0 - 0.1 * f), x = u.x + f * 0.33 * w - (o + 0.2 + 0.6 * h) * w - K1 * y * y * sin(t * K2 + h * 6.0 + y * 2.6), d = abs(x) - K3 * max(0.0, 1.0 - y / l);
 c = mix(c, mix(DP, mix(FR, TP, 0.45 * h), 0.25 + 0.55 * y / l) * (0.55 + 0.45 * smoothstep(0.0, -K3, d) + 0.25 * f), on(d, 0.012) * step(y, l)); }""",
cells="""vec2 w = u * K0, g = floor(w); float a = 9.0, b = 9.0; vec2 id = g; for (int i = -1; i < 2; i++) for (int j = -1; j < 2; j++) { vec2 k = g + vec2(float(i), float(j)); float h = hash(k), d = length(w - k - 0.5 - 0.38 * vec2(sin(t * K1 + h * 6.28), cos(t * K1 * 0.8 + h * 17.0))); if (d < a) { b = a; a = d; id = k; } else if (d < b) b = d; }
 float h = hash(id + 3.0); c = ramp(clamp(0.07 + K2 * smoothstep(0.16, 0.0, b - a) + K3 * (0.4 + 0.6 * sin(t * 0.9 + h * 30.0)) * h * (1.0 - a), 0.0, 1.0)); c += TP * 0.5 * step(0.9, K3) * on(a - 0.12, 0.05);""",
glitch="""float s = floor(t * K0), r = floor(p.y / (3.0 + 9.0 * hash(vec2(floor(p.y / 11.0), s)))), h = hash(vec2(r, s)), o = (h - 0.5) * 220.0 * step(1.0 - K1, h); vec2 g = floor(vec2((p.x + o) / (14.0 + 50.0 * h), r)); float a = step(1.0 - K1 * 0.7, hash(g + s)), b = step(1.0 - K1 * 0.7, hash(g + s + 3.0));
 c = ramp(0.07 + 0.05 * step(0.5, fract(p.y / 4.0))) + FR * a * 0.75 + TP * b * 0.5 + (K3 > 0.5 ? rainbow(h + p.x / 900.0) * a * 0.5 : vec3(0.0)) + K2 * vec3(hash(floor(p / 2.0) + fract(t * 7.0) * 91.0)) * 0.42;""",
grid="""float z = K0 - y; if (z > 0.0) { float d = 0.16 / (z + 0.03); vec2 g = vec2((u.x - A * 0.5) * d * K1, d * 3.0 + t * K2); vec2 f = abs(fract(g) - 0.5); float l = max(smoothstep(0.5 - 0.035 * d * 3.0, 0.5, f.x), smoothstep(0.5 - 0.05 * d * 3.0, 0.5, f.y)); c = DP * 0.18 + mix(FR, TP, z) * l * smoothstep(0.0, 0.25, z) * 0.9; } else { c = mix(FR * 0.42, DP * 0.12, smoothstep(0.0, 0.5, -z)) + vec3(0.8) * sparks(p, 21.0, vec2(-2.0, 0.0), 0.2);
 float x = (fract(u.x / 9.0) - 0.5) * 9.0, d = length(vec2(x, y - K0 - 0.04)) - K3; c = mix(c, mix(FR, TP, (y - K0) * 2.4), on(d, 0.012) * step(0.28, fract((y - K0) * 11.0 + t * 0.4) + (y - K0) * 1.4)); }""",
warp="""vec2 m = vec2((u.x - A * 0.5) * K3, y - 0.5); float a = atan(m.y, m.x), r = length(m); c = ramp(0.06 + 0.16 * exp(-r * 3.0)); for (int i = 0; i < 3; i++) { float s = K0 * (1.0 + 0.6 * float(i)), o = floor(a * s), h = hash(vec2(o, float(i))), d = fract(h * 7.0 + t * K1 * (0.5 + h)), z = d * d * 3.2, w = abs(fract(a * s) - 0.5) / s * r;
 c += mix(FR, vec3(1.0), 0.5 * h + 0.3 * d) * exp(-w * 70.0) * smoothstep(z - K2 * d, z, r) * step(r, z) * d; }""",
tunnel="""vec2 m = vec2((fract(u.x / 4.6) - 0.5) * 4.6 * 0.42, y - 0.5); float r = length(m) + 0.02, a = atan(m.y, m.x), d = K0 / r + t * K1, n = noise(vec2(d + 2.0 * cos(a), 5.0 + 2.0 * sin(a))); c = ramp(0.9 * exp(-r * 0.9) * smoothstep(0.96, 0.62, r) * clamp((0.5 + 0.5 * sin(d * 6.28)) * (0.5 + 0.5 * sin(a * K2 + d * K3)) * smoothstep(0.0, 0.5, r) * (0.6 + 0.6 * n), 0.0, 1.0));""",
plasma="""vec2 w = u * K0; float v = sin(w.x + t * K1) + sin(w.y * 1.7 - t * K1 * 0.8) + sin((w.x + w.y) * 0.7 + t * K1 * 0.6) + sin(length(w - vec2(sin(t * 0.3) * 4.0 + A * 0.4, 2.0)) * 1.4 - t * K1); v = 0.5 + 0.5 * sin(v * K3); c = K2 > 0.5 ? rainbow(v + t * 0.04) * (0.25 + 0.35 * v) : ramp(0.08 + 0.72 * v);""",
blobs="""float g = 0.0; for (int j = -2; j < 3; j++) for (int i = 0; i < 2; i++) { float o = floor(u.x / K0) + float(j), h = hash(vec2(o, float(i))), s = t * K1 * (0.5 + h) + h * 30.0; vec2 m = u - vec2((o + 0.5 + 0.35 * sin(s * 0.7)) * K0, 0.5 + 0.55 * sin(s)); float r = K2 * (0.5 + 0.8 * h); g += r * r / (dot(m, m) + 0.002); }
 c = mix(ramp(0.07 + 0.10 * min(g, 1.0)), ramp(clamp(0.38 + 0.16 * (g - 1.0), 0.0, K3)), smoothstep(0.90, 1.10, g)); c += TP * 0.45 * exp(-abs(g - 1.05) * 9.0);""",
circuit="""vec2 g = u * K0, o = floor(g), f = fract(g) - 0.5; float h = hash(o), k = hash(o + 7.0), a = step(h, 0.62), b = step(k, 0.40), r = hash(vec2(o.y, 3.0)), v = hash(vec2(o.x, 8.0)); float l = max(a * on(abs(f.y) - 0.045, 0.03), b * on(abs(f.x) - 0.045, 0.03)), n = (a + b > 1.5 || h > 0.9) ? on(abs(length(f) - 0.15) - 0.05, 0.03) : 0.0;
 float s = max(a * exp(-abs(f.y) * 12.0) * pow(0.5 + 0.5 * sin(g.x * K2 - t * K1 * (0.6 + r) + r * 40.0), 14.0), b * exp(-abs(f.x) * 12.0) * pow(0.5 + 0.5 * sin(g.y * K2 + t * K1 * (0.6 + v) + v * 40.0), 14.0)); c = ramp(0.06) + FR * 0.34 * l + FR * 0.55 * n + mix(FR, vec3(1.0), 0.5) * s * K3;""",
skyline="""c = mix(FR * 0.30, DP * 0.14, smoothstep(0.0, 1.0, y)) + vec3(0.7) * sparks(p, 23.0, vec2(0.0), 0.12) * smoothstep(0.5, 1.0, y); for (int i = 0; i < 2; i++) { float f = float(i), w = K0 * (1.0 + 0.4 * f), x = u.x + t * K1 * (0.5 + f), o = floor(x / w), h = 0.95 * (0.35 + 0.6 * hash(vec2(o, f))) * (1.0 - 0.28 * f), m = fract(x / w); float k = on(y - h, 0.01); vec2 g = vec2(m * 5.0, y * 9.0), z = fract(g);
 float l = step(0.22, z.x) * step(z.x, 0.72) * step(0.25, z.y) * step(z.y, 0.75) * step(0.5, hash(floor(g) + o * 7.0 + f + floor(t * 0.13 + hash(floor(g) + o)))) * step(0.5, g.x) * step(g.x, 4.8); c = mix(c, DP * (0.20 - 0.10 * f) + l * TP * 0.75, k); } c += ramp(clamp((0.45 * K2 - y * 0.8) + (fbm(vec2(u.x * 3.0, y * 2.5 - t * 1.6)) - 0.5) * 1.3 * K2, 0.0, 1.0)) * step(0.01, K2) + FR * K3 * sparks(p, 9.0, vec2(-14.0, 240.0), 0.25);""",
hills="""c = mix(ramp(0.40), ramp(0.12), smoothstep(0.1, 1.0, y)); float x = (fract(u.x / 8.0) - 0.5) * 8.0, d = length(vec2(x, y - 0.62 - 0.06 * sin(t * 0.2))) - K3; c = mix(c, mix(TP, vec3(1.0), 0.4), on(d, 0.012) * step(0.01, K3)); c += TP * 0.3 * exp(-max(d, 0.0) * 5.0) * step(0.01, K3); for (int i = 0; i < 4; i++) { float f = float(i), h = (0.70 - 0.16 * f) * K2 * (0.35 + fbm(vec2(u.x * K0 * (0.6 + 0.3 * f) + t * K1 * (0.4 + f) + f * 17.0, f))); c = mix(c, mix(FR * 0.45, DP * 0.10, (f + 1.0) / 4.0), on(y - h, 0.012)); }""",
pines="""c = mix(ramp(0.30), ramp(0.10), smoothstep(0.0, 1.0, y)); for (int i = 0; i < 3; i++) { float f = float(i), w = K0 * (0.6 + 0.35 * f), x = u.x / w + f * 0.41 + t * 0.01 * f, o = floor(x), h = K1 * (0.55 + 0.45 * hash(vec2(o, f))) * (0.65 + 0.15 * f), m = abs(fract(x) - 0.5) * w, k = (h - y) * 0.30 * (0.65 + 0.35 * fract((h - y) * 7.0 / K1)); c = mix(c, mix(FR * 0.24, DP * 0.09, (f + 1.0) / 3.0), on(min(m - k, 9.0), 0.010) * step(y, h)); c = mix(c, mix(TP, vec3(1.0), 0.5) * 0.55, K3 * on(m - k, 0.01) * step(y, h) * step(0.72, fract((h - y) * 7.0 / K1)) * step(0.4, f)); }
 c += mix(TP, vec3(1.0), 0.4) * (sparks(p, 13.0, vec2(-6.0, K2), 0.26) + sparks(p + 5.0, 19.0, vec2(-9.0, K2 * 1.5), 0.26)) * 0.8;""",
flock="""c = ramp(0.10 + 0.22 * fbm(vec2(u.x * 0.5 - t * 0.05, y * 0.9))); for (int i = 0; i < 3; i++) { float b = K0 * (0.7 + 0.35 * float(i)); vec2 g = vec2(p.x - t * K1 * (0.7 + 0.3 * float(i)), p.y + 9.0 * sin(t * 1.2 + p.x / 90.0)) / b, o = floor(g), f = fract(g) - 0.5; float h = hash(o + 7.0 * float(i)), s = sin(t * K2 * (0.7 + 0.6 * h) + h * 20.0), x = abs(f.x);
 float d = max(abs(f.y + 0.12 - x * (0.30 + 0.75 * s) - 0.05 * sin(x * 16.0)) - 0.10 * (1.0 - x / 0.36), x - 0.36); d = min(d, length(f * vec2(1.6, 0.9) + vec2(0.0, 0.10)) - 0.09); c = mix(c, K3 > 0.5 ? mix(FR, TP, h) * 0.9 : DP * 0.03, on(d, 0.04) * step(0.45, h)); }""",
fish="""c = ramp(0.14 + 0.10 * y + 0.10 * pow(1.0 - abs(sin(q.x + sin(q.y * 2.0 + t) + t * 0.3)), 4.0)); for (int i = 0; i < 3; i++) { float b = K0 * (0.7 + 0.35 * float(i)), z = float(i) == 1.0 ? -1.0 : 1.0; vec2 g = vec2(p.x * z - t * K1 * (0.7 + 0.4 * float(i)), p.y + 5.0 * sin(t + p.x / 60.0)) / vec2(b, b * 0.6), o = floor(g), f = (fract(g) - 0.5) * vec2(1.0, 0.6); float h = hash(o + 5.0 * float(i)); f.y += 0.03 * sin(f.x * 9.0 + t * K2);
 float d = min(length(f * vec2(1.0, 2.5)) - 0.24, max(abs(f.y) - (-f.x - 0.19) * 0.75, max(-f.x - 0.38, f.x + 0.17))); vec3 k = mix(FR, mix(vec3(1.0), TP, 0.3), K3 * step(0.52, noise(f * 9.0 + h * 40.0))); c = mix(c, k * 0.9, on(d, 0.025) * step(0.52, h)); c *= 1.0 - on(length(f - vec2(0.15, 0.03)) - 0.018, 0.012) * step(0.52, h); }""",
web="""float o = floor(u.x / K0), h = hash(vec2(o, 2.0)); vec2 m = vec2((fract(u.x / K0) - 0.5) * K0, y - 0.55 + 0.2 * (h - 0.5) + 0.02 * sin(t * 1.3 + o)); float r = length(m), a = atan(m.y, m.x) + h, s = 6.2832 / K1, f = abs(fract(a / s) - 0.5) * s, k = smoothstep(0.022, 0.006, r * sin(0.5 * s - f)), z = r * (1.0 + 0.16 * cos((f) * K1) ), n = smoothstep(0.10, 0.02, abs(fract(z * K2) - 0.5) / 1.0) * step(r, K0 * 0.62);
 float g = pow(0.5 + 0.5 * sin(r * 9.0 - t * K3 + a * 2.0), 6.0); c = ramp(0.07 + 0.05 * fbm(q)) + mix(FR * 0.35, TP, g) * max(k * step(r, K0 * 0.7), n) * 0.8; float d = length(m - vec2(0.0, 0.12 * sin(t * 0.6 + h * 9.0))); c = mix(c, TP * 0.9, on(d - 0.055, 0.015));""",
rings="""c = ramp(0.13 + 0.06 * noise(q + t * 0.1)); for (int i = 0; i < 7; i++) { float f = float(i), s = t * K0 + f * 0.619, n = floor(s), a = fract(s); vec2 m = (u - vec2(hash(vec2(n, f)) * A, hash(vec2(f, n)))) * vec2(1.0, K3); float r = length(m), z = a * K1; c += mix(TP, FR, a) * (1.0 - a) * 0.8 * pow(0.5 + 0.5 * cos((r - z) * K2), 5.0) * smoothstep(0.55, 0.0, abs(r - z)) * step(r, z + 0.05); }""",
seeds="""float w = K3; vec2 m = vec2((fract(u.x / w) - 0.5) * w, (y - 0.5) * 1.05); float r = length(m), a = atan(m.y, m.x) + t * K2, l = log(r + 0.01) * K0; vec2 g = vec2(l * 1.6 + a * K1 / 6.2832, l - a * (K1 + 8.0) / 6.2832); vec2 f = fract(g) - 0.5; float h = 0.5 + 0.5 * sin(l * 2.0 - t * 1.6); c = ramp(0.07) + mix(FR, TP, h) * on(length(f) - 0.30, 0.10) * smoothstep(0.03, 0.12, r) * (0.35 + 0.6 * h) * smoothstep(w * 0.6, w * 0.3, r);""",
weave="""vec2 g = u * K0, o = floor(g), f = fract(g); float h = hash(o + floor(t * K3 + hash(o) * 3.0) * 13.0); if (h > 0.5) f.x = 1.0 - f.x; float a = length(f), b = length(f - 1.0), d = min(abs(a - 0.5), abs(b - 0.5)), s = a < b ? atan(f.y, f.x) : atan(1.0 - f.y, 1.0 - f.x), k = pow(0.5 + 0.5 * sin(s * 2.0 * (mod(o.x + o.y, 2.0) < 1.0 ? 1.0 : -1.0) - t * K2), 6.0);
 float v = on(d - K1, 0.035); c = ramp(0.07) + v * mix(FR * 0.32, TP, k) * (0.65 + 0.35 * smoothstep(K1, 0.0, d));""",
helix="""float x = u.x * K0 - t * K1, a = 0.5 + K2 * sin(x), b = 0.5 - K2 * sin(x), z = cos(x), w = 0.045; c = ramp(0.07 + 0.05 * fbm(q)); float s = fract(x * K3), k = abs(y - 0.5) < abs(a - 0.5) ? on(abs(s - 0.5) - 0.10, 0.05) : 0.0; c += mix(DP, FR, 0.6) * 0.7 * k * (y > 0.5 == a > 0.5 ? 1.0 : 0.55);
 float d1 = abs(y - a) / (1.0 + 0.7 * abs(z)), d2 = abs(y - b) / (1.0 + 0.7 * abs(z)); vec3 p1 = FR * (0.75 + 0.25 * z), p2 = TP * (0.75 - 0.25 * z); if (z > 0.0) { c = mix(c, p2 * 0.6, on(d2 - w, 0.015)); c = mix(c, p1, on(d1 - w, 0.015)); } else { c = mix(c, p1 * 0.6, on(d1 - w, 0.015)); c = mix(c, p2, on(d2 - w, 0.015)); }""",
smoke="""vec2 w = u * K0 - vec2(K1, K2) * t; w += 0.9 * vec2(fbm(w + t * 0.10), fbm(w + 5.2 - t * 0.08)); float v = fbm(w * 1.3); c = ramp(clamp((v - 0.32) * K3 * 1.5, 0.03, 1.0) * 0.86);""",
gale="""float b = 0.18 * sin(u.x * 0.7 + t * 0.8) + 0.1 * sin(u.x * 1.9 - t); float a = fbm(vec2(u.x * K0 - t * K1, (y + b) * K2)), n = noise(vec2(u.x * K0 * 0.6 - t * K1 * 1.6, (y + b) * K2 * 2.3)); c = ramp(0.08 + 0.78 * pow(a, K3 + 0.6) * 1.25 + 0.35 * smoothstep(0.82, 1.0, n));""",
blocks="""vec2 g = vec2(p.x, p.y - lo.y) / K0; float o = floor(g.x), h = hash(vec2(o, 5.0)), s = g.y - t * K1 * (0.5 + h); vec2 k = vec2(floor(g.x / 2.0), floor(s / 3.0)), f = fract(vec2(g.x, s)); float n = step(1.0 - K2, hash(k + 3.0)) * step(0.25, hash(vec2(o, floor(s)))), z = hash(k); vec3 a = K3 > 0.5 ? rainbow(z) * 0.8 : mix(FR, TP, z) * 0.8;
 float e1 = min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y)); c = ramp(0.07 + 0.03 * step(e1, 0.06)) + n * a * (e1 < 0.05 ? 0.0 : (f.x < 0.2 || f.y < 0.2) ? 1.0 : 0.62);""",
hole="""float w = K0; vec2 m = vec2((fract(u.x / w) - 0.5) * w, (y - 0.5)); float r = length(m), a = atan(m.y, m.x); vec2 l = p + 30.0 * normalize(m + 1e-4) * vec2(-1.0, 1.0) / (0.4 + r * 6.0); c = ramp(0.10 * fbm(q)) + vec3(0.8) * sparks(l, 17.0, vec2(-2.0, 0.0), 0.22); float ringed = exp(-abs(r - 0.27) * 34.0), d = exp(-abs(m.y + 0.10 * m.x) * 24.0) * smoothstep(0.20, 0.34, abs(m.x)) * smoothstep(1.7, 0.4, abs(m.x));
 float n = 0.55 + 0.75 * fbm(vec2(a * 3.0 - t * K1, r * 9.0)); if (r < 0.255 && (K2 < 0.5 || abs(m.y + 0.10 * m.x) > 0.05)) c = vec3(0.0); c += ringed * mix(FR, TP, 0.6) * n * 1.1 + K2 * d * mix(FR, TP, exp(-abs(m.x) * 1.6)) * n * (1.0 + 0.4 * sign(m.x)) + (1.0 - K2) * FR * 0.8 * step(0.25, r) * exp(-(r - 0.25) * 6.0) * (0.4 + noise(vec2(a * 5.0, t * K1 * 0.5 - r * 2.0))) + K3 * vec3(1.0) * exp(-length(m - vec2(0.2, 0.18)) * 18.0);""",
gears="""c = ramp(0.07); for (int i = 0; i < 2; i++) { float f = float(i), w = K0 * (1.0 + 0.7 * f), x = u.x / w + 0.4 * f, o = floor(x), z = mod(o, 2.0) < 1.0 ? 1.0 : -1.0; vec2 m = vec2((fract(x) - 0.5) * w, y - 0.5 + (f - 0.5) * 0.5); float r = length(m), a = atan(m.y, m.x) + z * t * K1 / (1.0 + 0.7 * f), n = K2 * (1.0 + 0.7 * f), R = w * 0.43, d = r - R - 0.035 * clamp(sin(a * n) * 3.0, -1.0, 1.0);
 float k = on(d, 0.012) * (1.0 - on(r - R * 0.18, 0.012)) * (1.0 - on(abs(r - R * 0.55) - R * 0.20, 0.012) * step(0.30, abs(sin(a * 2.5)))); c = mix(c, mix(DP * 0.8, mix(FR, TP, 0.5 + 0.5 * sin(atan(m.y, m.x) - 0.8)), 0.25 + 0.45 * f + K3 * exp(-abs(d) * 40.0)) * 0.8, k); }""",
jaws="""float s = 0.5 + 0.5 * sin(t * K1), o = K3 > 0.5 ? 1.0 - pow(1.0 - s, 6.0) : s, x = fract(u.x / K0), z = fract(u.x / K0 + 0.5), a = K2 * (1.0 - pow(abs(x - 0.5) * 2.0, 1.4)), b = K2 * (1.0 - pow(abs(z - 0.5) * 2.0, 1.4)), g = 0.10 - 0.05 * o + 0.03 * noise(vec2(u.x * 5.0, 1.0)), T = 1.0 - g - (1.0 - o) * 0.10, B = g + (1.0 - o) * 0.10; c = ramp(0.05 + 0.10 * fbm(vec2(u.x * 2.0, y * 2.0 - t * 0.4)));
 vec3 w = mix(vec3(0.94, 0.90, 0.78), TP, 0.15); c = mix(c, w * (0.45 + 0.55 * (y - B) / K2), on(y - B - b, 0.015)); c = mix(c, w * (0.45 + 0.55 * (T - y) / K2), on(T - a - y, 0.015)); c = mix(c, FR * (0.42 + 0.2 * noise(u * 9.0)), max(on(y - B, 0.015), on(T - y, 0.015)));""",
ghosts="""c = ramp(0.07 + 0.12 * fbm(vec2(u.x * 0.8 - t * 0.1, y))); for (int i = 0; i < 2; i++) { float w = K0 * (1.0 + 0.5 * float(i)), x = (u.x - t * K1 * (1.0 + 0.5 * float(i))) / w, o = floor(x), h = hash(vec2(o, float(i))); vec2 m = vec2((fract(x) - 0.5) * w, y - 0.55 - K2 * sin(t * (0.8 + h) + h * 20.0)); float d = m.y > 0.0 ? length(m) - 0.22 : max(abs(m.x) - 0.22 - 0.03 * sin(m.y * 9.0 + t * 3.0), -m.y - 0.30 - 0.05 * sin(m.x * 28.0 + t * 4.0 + h));
 float k = (0.30 + 0.35 * h) * (0.75 + 0.25 * sin(t * 0.9 + h * 9.0)) * step(0.3, h); c = mix(c, mix(TP, vec3(1.0), 0.45), k * on(d, 0.04) * smoothstep(-0.42, 0.05, m.y)); c += FR * 0.18 * k * exp(-max(d, 0.0) * 7.0); float z = min(length((m - vec2(0.075, 0.03)) * vec2(1.3, 0.9)), length((m + vec2(0.075, -0.03)) * vec2(1.3, 0.9))); c *= 1.0 - 0.9 * step(0.3, h) * max(on(z - 0.035, 0.012), K3 * on(length((m + vec2(0.0, 0.09)) * vec2(1.2, 0.7)) - 0.04, 0.012)); }""",
shards="""c = ramp(0.08 + 0.08 * fbm(q)); for (int s = 0; s < 2; s++) { if (s == 1 && K3 < 0.5) break; float Y = s == 0 ? y : 1.0 - y; for (int i = 0; i < 3; i++) { float f = float(i), w = K0 * (0.7 + 0.35 * f), x = u.x / w + f * 0.37 + 0.5 * float(s), o = floor(x), h = hash(vec2(o, f + 5.0 * float(s))), l = K1 * (0.35 + 0.65 * h) * (0.8 + 0.1 * f), n = (h - 0.5) * 0.7, m = (fract(x) - 0.5) * w - n * Y, b = w * 0.24 * min(1.0, (l - Y) / (l * 0.35)); float g = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(t * K2 + h * 30.0), 2.0);
 vec3 k = m < -b * 0.15 ? mix(FR, TP, 0.65) : mix(DP, FR, 0.55); c = mix(c, k * (0.35 + 0.55 * g) + TP * 0.5 * exp(-abs(m + b * 0.15) * 70.0) * g, on(abs(m) - b, 0.012) * step(Y, l)); } }""",
moire="""vec2 a = u - vec2(A * 0.5 + 3.0 * sin(t * K1), 0.5 + 0.8 * cos(t * K1 * 1.3)), b = u - vec2(A * 0.5 - 3.0 * sin(t * K1 * 0.8), 0.5 - 0.9 * sin(t * K1)); float v = sin(length(a) * K0) * sin(length(b) * (K0 + K2)); c = ramp(0.08 + K3 * smoothstep(-0.2, 0.7, v));""",
candles="""float o = floor(u.x / K0), h = hash(vec2(o, 3.0)), b = K1 * (0.45 + 0.55 * h), x = (fract(u.x / K0) - 0.5) * K0, w = 0.05 + 0.03 * h; c = ramp(0.07); float s = 0.8 + 0.2 * noise(vec2(t * 6.0, o * 7.0)); vec2 m = vec2(x - (K2 * 0.25 + 0.05 * sin(t * 5.0 + h * 9.0)) * max(0.0, y - b), y - b - 0.12); c += FR * 0.55 * s * exp(-length(m) * 3.4) * smoothstep(0.5, 0.22, abs(x) / K0); c = mix(c, mix(vec3(0.86, 0.78, 0.64), TP, 0.3) * (0.30 + 0.5 * exp(-(b - y) * 6.0)), on(abs(x) - w - 0.012 * noise(vec2(x * 40.0, y * 9.0)), 0.012) * step(y, b));
 float d = length(vec2(m.x * (1.9 + 2.2 * max(0.0, m.y * 6.0)), m.y)) - 0.11 * s * K3; c = mix(c, mix(TP, vec3(1.0, 0.98, 0.88), smoothstep(0.0, -0.08, d)), on(d, 0.03));""",
jelly="""c = ramp(0.10 + 0.10 * y) + vec3(0.6) * sparks(p, 23.0, vec2(-2.0, -5.0), 0.14); for (int i = 0; i < 2; i++) { float w = K0 * (1.0 + 0.55 * float(i)), x = u.x / w + 0.37 * float(i) - t * 0.02, o = floor(x), h = hash(vec2(o, float(i) + 2.0)), s = sin(t * K1 * (0.7 + 0.5 * h) + h * 20.0); vec2 m = vec2((fract(x) - 0.5) * w, y - 0.62 - 0.14 * sin(t * 0.5 + h * 12.0)); float r = K2 * (0.75 + 0.4 * h) * (1.0 + 0.10 * s), k = step(0.25, h);
 float d = length(vec2(m.x, m.y * (1.5 + 0.2 * s))) - r; c += k * (FR * 0.5 * on(d, 0.02) * step(0.0, m.y) + TP * 0.8 * exp(-abs(d) * 40.0) * step(-0.01, m.y) + FR * 0.22 * exp(-max(d, 0.0) * 6.0)); float z = m.x / r * 3.5, f = abs(fract(z + 0.5 + 0.22 * sin(m.y * 13.0 + t * 2.5)) - 0.5); c += k * TP * 0.55 * smoothstep(0.16, 0.03, f) * step(abs(z), 3.2) * step(m.y, 0.0) * smoothstep(-K3, 0.0, m.y); }""",
hearts="""c = ramp(0.10 + 0.07 * noise(q + t * 0.1)); for (int i = 0; i < 3; i++) { float b = K0 * (0.75 + 0.4 * float(i)); vec2 g = vec2(p.x + 6.0 * sin(t + p.y / 30.0), p.y + t * K1 * (0.6 + 0.4 * float(i))) / b, o = floor(g), f = (fract(g) - 0.5) * vec2(1.0, -1.0) * (2.6 - 0.35 * pow(0.5 + 0.5 * sin(t * K2), 6.0)); float h = hash(o + 7.0 * float(i)); f.y += 0.1; float d = length(vec2(f.x, 1.15 * f.y - 0.62 * sqrt(abs(f.x) + 0.001))) - 0.62; c = mix(c, mix(FR, TP, 0.6 * h) * 0.85, on(d, 0.10) * step(1.0 - K3, h)); }""",
skulls="""c = ramp(0.06 + 0.08 * fbm(q + t * 0.05)); float w = K0, x = (u.x - t * K1) / w, o = floor(x), h = hash(vec2(o, 6.0)); vec2 m = vec2((fract(x) - 0.5) * w, y - 0.54 - 0.04 * sin(t + h * 9.0)); float j = 0.05 * max(0.0, sin(t * K2 + h * 20.0)), d = min(length(m * vec2(1.0, 1.08) - vec2(0.0, 0.05)) - 0.27, max(abs(m.x) - 0.15, abs(m.y + 0.25 + j) - 0.09)); vec3 k = mix(vec3(0.90, 0.86, 0.76), TP, 0.25) * (0.42 + 0.7 * clamp(0.5 + m.y * 1.4 - m.x * 0.7, 0.0, 1.0));
 float z = min(length(m - vec2(0.105, 0.0)), length(m + vec2(0.105, 0.0))); k = mix(k, FR * (0.25 + K3 * (0.6 + 0.4 * sin(t * 2.0 + h * 9.0)) * exp(-z * 22.0) * 2.0), on(z - 0.075, 0.015)); k *= 1.0 - 0.85 * max(on(length((m + vec2(0.0, 0.10)) * vec2(1.6, 0.9)) - 0.035, 0.012), step(m.y, -0.17) * step(0.70, fract(m.x * 17.0))); c = mix(c + FR * 0.14 * exp(-max(d, 0.0) * 6.0), k, on(d, 0.015));""",
spiders="""c = ramp(0.08 + 0.07 * fbm(q)); for (int i = 0; i < 2; i++) { float b = K0 * (1.0 + 0.5 * float(i)), z = i == 0 ? 1.0 : -1.0; vec2 g = vec2(p.x * z - t * K1 * (1.0 + 0.4 * float(i)), p.y + float(i) * 13.0) / b, o = floor(g), f = fract(g) - 0.5; float h = hash(o + 3.0 * float(i)); if (h < 1.0 - K2) continue; float d = min(length((f + vec2(0.10, 0.0)) * vec2(0.85, 1.0)) - 0.12, length(f - vec2(0.07, 0.0)) - 0.075); for (int j = 0; j < 4; j++) { float a = float(j), s = 0.05 * sin(t * 14.0 + a * 1.7 + h * 9.0); vec2 r = vec2(f.x, abs(f.y)), k = vec2(-0.20 + a * 0.15 + s, 0.24); d = min(d, min(seg(r, vec2(0.0 + a * 0.02, 0.04), k), seg(r, k, vec2(-0.30 + a * 0.21 + s, 0.42))) - 0.014); }
 c = mix(c, mix(DP * 0.05, FR * 0.8, K3), on(d, 0.02)); c += FR * on(min(length(f - vec2(0.12, 0.025)), length(f - vec2(0.12, -0.025))) - 0.014, 0.01); }""",
train="""float s = u.x - t * K0, o = floor(s / K1), f = fract(s / K1), h = hash(vec2(o, 2.0)); c = mix(ramp(0.16), ramp(0.07), y); float b = on(abs(y - 0.48) - 0.32, 0.015) * step(0.03, f) * step(f, 0.97); c = mix(c, mix(DP * 0.55, FR * 0.40, smoothstep(0.2, 0.8, y)), b); float w = fract(f * 6.0), l = step(0.16, w) * step(w, 0.84) * on(abs(y - 0.56) - 0.12, 0.015) * b; c = mix(c, TP * (0.55 + 0.4 * hash(vec2(floor(f * 6.0), o))), l * step(0.2, hash(vec2(floor(f * 6.0) + 3.0, o))));
 c += TP * 0.5 * K2 * exp(-abs(y - 0.30) * 60.0) * b + TP * exp(-abs(y - 0.08) * 40.0) * noise(vec2(u.x * 9.0 + t * 30.0, 1.0)) * K3;""",
checker="""vec2 m = vec2((fract(u.x / K2) - 0.5) * K2, y - 0.5); float r = length(m), b = 1.0 - K1 * exp(-r * r * 6.0) * (0.6 + 0.4 * sin(t * 1.3)); vec2 g = (m * b) * K0 + vec2(t * K3, 0.3 * sin(t * 0.7)); float v = step(0.5, fract((floor(g.x) + floor(g.y)) * 0.5)); c = mix(ramp(0.07), ramp(0.50) * (0.6 + 0.5 * exp(-r * 2.0)), v);""",
snake="""c = ramp(0.07 + 0.02 * step(0.9, max(fract(p.x / K0), fract(p.y / K0)))); vec2 g = floor(p / K0); float R = max(2.0, floor((hi.y - lo.y) / K0)), W = floor((hi.x - lo.x) / K0), r = g.y - floor(lo.y / K0), x = g.x - floor(lo.x / K0), a = mod(r, 2.0) < 1.0 ? r * W + x : r * W + W - 1.0 - x, h = floor(t * K1), n = R * W; for (int i = 0; i < 3; i++) { float b = mod(h + float(i) * n / 3.0 - a, n); if (b < K2) c = mix(FR, TP, 1.0 - b / K2) * (0.9 - 0.5 * b / K2) * step(0.08, min(fract(p.x / K0), fract(p.y / K0))); } vec2 f = floor(p / K0 / 9.0); if (all(equal(mod(g, 9.0), floor(vec2(hash(f + floor(t * 0.1)), hash(f + 3.0)) * 9.0)))) c = TP * K3;""",
# --- steel: slow and quiet. iCurrentCursor and iTimeCursorChange let two of them follow what you type.
brushed="""float g = 0.55 * noise(vec2(p.x / 95.0, p.y * 0.9)) + 0.45 * noise(vec2(p.x / 24.0 + 7.0, p.y * 1.7)), s = (fract(t * K0) * (A + 9.0) - 4.5 - u.x + 0.5 * y) / K2; c = ramp(0.09 + K1 * g) + TP * K3 * exp(-s * s) * (0.35 + 0.65 * g);""",
sheen="""float k = smoothstep(0.0, 1.0, clamp(fract(t * K0) * K1, 0.0, 1.0)), s = k * (A + 6.0) - 3.0 - u.x + 0.7 * y; c = ramp(0.11 + 0.11 * y * y) + FR * 0.10 * smoothstep(0.52, 0.50, 1.0 - y) + TP * (K2 * exp(-s * s * 2.2) + K3 * exp(-(s - 1.3) * (s - 1.3) * 16.0));""",
lamp="""float k = 1.0 - exp(-max(iTime - iTimeCursorChange, 0.0) * 9.0); vec2 m = mix(iPreviousCursor.xy, iCurrentCursor.xy, k) + vec2(4.0, -0.5 * iCurrentCursor.w); if (abs(iPreviousCursor.y - iCurrentCursor.y) > 200.0) m = iCurrentCursor.xy;
 float d = length((p - m) * vec2(1.0, 1.5)) / tall; c = ramp(0.09 + 0.05 * noise(q * 0.7)) + mix(FR, TP, exp(-d * 0.9)) * K0 * (0.94 + 0.06 * sin(t * 0.9)) * (0.75 * exp(-d * d / K1) + 0.25 * exp(-d / K2));""",
echo="""float a = max(iTime - iTimeCursorChange, 0.0), d = length(p - iCurrentCursor.xy - vec2(4.0, -0.5 * iCurrentCursor.w)); c = ramp(0.10 + 0.06 * noise(q * 0.6 + t * 0.05));
 for (int i = 0; i < 2; i++) { float r = (a - 0.16 * float(i)) * K0; c += mix(TP, FR, float(i)) * K1 * step(0.0, r) * exp(-abs(d - r) / K2) * exp(-a * K3); } c += TP * 0.10 * exp(-d / 40.0);""",
horizon="""float n = 0.55 + 0.45 * noise(vec2(u.x * 0.45 - t * K0, t * 0.05)), s = (u.x - A * (0.5 + 0.32 * sin(t * K0 * 0.8))) / K1; c = ramp(0.08 + 0.10 * (1.0 - y)) + mix(FR, TP, 0.95) * n * (K2 * exp(-y * 3.6) + K3 * exp(-y * 20.0)) * (0.35 + 0.65 * exp(-s * s));""",
dusk="""float a = fbm(vec2(u.x * K0 - t * K1, y * 0.7 + t * 0.02)), b = fbm(vec2(u.x * K0 * 0.7 + t * K1 * 0.6 + 9.0, y * 0.9)); c = ramp(0.08 + 0.24 * smoothstep(0.30, 0.75, a)) + TP * K2 * smoothstep(0.42, 0.80, b) * (1.0 - 0.6 * y);""",
lattice="""vec2 g = abs(fract((p - lo) / K0 + 0.5) - 0.5) * K0, h = abs(fract((p - lo) / (K0 * 4.0) + 0.5) - 0.5) * K0 * 4.0; float a = smoothstep(1.1, 0.4, min(g.x, g.y)), b = smoothstep(1.2, 0.5, min(h.x, h.y)), s = fract(t * K1) * (A + 8.0) - 4.0 - u.x - y; c = ramp(0.09) + FR * (0.10 * a + 0.13 * b) + TP * max(a * 0.5, b) * K2 * exp(-s * s / K3);""",
contour="""vec2 w = u * vec2(K0, K0 * 1.3) + vec2(t * K1, 3.0); float z = fbm(w) * K2, z2 = fbm(w + vec2(K0, 0.0) / tall) * K2, z3 = fbm(w + vec2(0.0, K0 * 1.3) / tall) * K2, r = length(vec2(z2 - z, z3 - z)) + 1e-3, l = smoothstep(1.3, 0.3, abs(fract(z) - 0.5) / r); c = ramp(0.08 + 0.05 * z / K2) + mix(FR, TP, step(0.75, fract(floor(z) * 0.25 + 0.01))) * K3 * l;""",
halftone="""vec2 g = (fract(vec2(p.x + p.y, p.x - p.y) / K0) - 0.5) * K0; float n = smoothstep(0.25, 0.80, fbm(vec2(u.x * 0.55 - t * K1, y * 0.8 + t * 0.04))); c = ramp(0.08) + mix(FR, TP, n) * K3 * (0.25 + 0.75 * n) * smoothstep(0.7, -0.5, length(g) - 0.4 - K2 * n);""",
filament="""float d = abs(p.y - hi.y + K2), k = 0.5 - 0.5 * cos(t * K0), s = abs(abs(u.x - A * 0.5) - A * 0.5 * k); c = ramp(0.08 + 0.04 * noise(q * 0.7)) + FR * 0.22 * smoothstep(1.4, 0.4, d) + mix(FR, TP, exp(-s)) * exp(-s / K1) * (0.95 * smoothstep(1.8, 0.4, d) + K3 * exp(-d / 9.0));""",
louvre="""float s = abs(fract((u.x + y * 0.55) / K0) - 0.5) * 2.0, n = smoothstep(0.25, 0.75, noise(vec2(u.x * 0.30 - t * K1, t * 0.06))); c = ramp(0.09 + 0.05 * y) + mix(FR, TP, 0.75) * K2 * (0.30 + 0.70 * n) * smoothstep(K3, K3 + 0.45, s);""",
carbon="""vec2 g = p / K0, o = floor(g), f = fract(g); float k = step(mod(o.x + o.y, 4.0), 1.5), v = k > 0.5 ? sin(f.y * 3.1416) : sin(f.x * 3.1416), s = (fract(t * K1) * (A + 9.0) - 4.5 - u.x + (k > 0.5 ? 0.6 : -0.6)) / 1.7; c = ramp(0.07 + K2 * (0.35 + 0.65 * v) * (0.55 + 0.45 * k)) + TP * K3 * exp(-s * s) * v;""",
)
L = """
# Fire and embers
fire: fire 1 .34 2.1 0
inferno: fire 1.7 .42 2.8 0 | 8 34
wildfire: fire 1.15 .30 3 .9 | 18 44
gas-flame: fire .8 .16 2.6 0 | 218 190
witchfire: fire 1.05 .36 1.7 0 | 118 78
soul-fire: fire 1.1 .40 1.3 0 | 185 165
dragon-breath: fire 1.35 .60 4.2 2.6 | 12 48
hellfire: fire 1.5 .22 3.4 0 | 355 20
embers: coals 1.4 1.4 26 .14
campfire-coals: coals 2.2 .9 40 .22 | 14 40
forge: coals .9 2.6 90 .34 | 22 50
candles: candles .8 .5 0 1 | 30 46
candles-in-the-wind: candles .6 .45 2.2 .9 | 28 46
# Lava and volcanoes
lava: cracks 1.1 .10 7 0
magma-ocean: cracks .7 .22 3 .10 | 14 44
cooling-crust: cracks 1.9 .02 11 .02 | 10 36
volcano: fountain 2.6 .42 .5 1.3 | 12 42
eruption: fountain 1.7 .30 .9 2.2 | 6 40
lava-lamp: blobs 1.1 .35 .30 .62 | 340 35
lava-surge: wave 3.4 .85 .9 .5 | 10 40
hellmouth: tunnel .22 .7 3 2 | 4 36
# Water and sea life
water: pool 1.7 .9 .16 .55
sea-floor: pool 1 .5 .08 .42 | 200 175
tropical-shallows: pool 2.4 1.1 .30 .45 | 178 165
rain: rain 1 .22 1 .5
monsoon: rain 1.9 .5 1.7 .8 | 205 190
ripples: rings .45 1.6 34 1.6
pond-in-the-rain: rings 1.3 .9 44 2.2 | 190 160
bubbles: bubble 1 1 .45 .17
fizz: bubble .55 3.2 .6 .20 | 48 55
deep-sea-vents: bubble .8 2 .5 .06 | 210 25
jellyfish: jelly 1.5 1.6 .26 .55 | 290 190
koi-pond: fish 90 26 7 .8 | 14 35
fish-school: fish 34 60 14 0 | 200 185
kelp-forest: strands .34 .34 .9 .05 | 150 95
# Waves, wind and disasters
tsunami: wave 5 1 1.3 1 | 205 180
rogue-wave: wave 8 1.15 .8 .9 | 215 195
surf: wave 2.2 .55 .7 .9 | 190 175
gentle-tide: wave 3.5 .25 .25 .5 | 195 170
hurricane: swirl 5 3 7 3.2 | 205 195 .5
typhoon: swirl 3.2 5 5 4.5 | 190 210
whirlpool: swirl 2.6 2 11 2.4 | 185 165
maelstrom: swirl 7 4 14 5 | 220 180
tornado: funnel .35 .30 9 26 | 35 45 .4
twin-tornadoes: funnel .8 .16 14 40 | 210 40 .5
fire-tornado: funnel .5 .26 11 30 | 10 42
dust-devils: funnel .9 .10 12 34 | 34 42 .6
wind: gale .7 1.1 5 1.6
gale-force: gale .9 3.4 7 1.5 | 205 190 .4
silk-in-the-wind: gale .35 .5 2.4 1.2
earthquake: trace 1.1 2.6 .9 1 | 8 40
seismograph: trace .8 1 .6 3 | 100 55
cracked-earth: cells 1.7 .02 .45 .22 | 30 42 .6
sinkhole: tunnel .30 .35 2 1 | 28 40 .6
landslide: smoke 1.6 1.7 -.7 1.6 | 26 40 .6
avalanche: wave 4 1.1 1.8 1.6 | 208 200 .3
wrecking-flood: wave 1.6 .7 1.9 1.3 | 34 44 .5
storm: bolt 1.6 .45 1 .24
thunderhead: bolt 1.1 .25 3 .42 | 255 215
tesla-coil: bolt 5 .15 3 .10 | 275 200
sandstorm: sand 7 2.6 .9 .28 | 32 44
sand: sand 5.5 1 .55 .20
# Winter
snow: snow 1 0 1 .6
blizzard: snow 1.5 170 1.6 .9 | 208 200 .4
first-snow: snow .55 4 .8 .7 | 220 210 .4
winter-pines: pines .55 1.0 11 1 | 212 200 .5
frost: frost 1 4 0 .12
hoarfrost: frost 1.8 3 .5 .24 | 200 185
broken-ice: cells 1.3 .10 .62 .20 | 200 185
icicles: shards .28 .7 .5 1 | 200 188
ice-cave: shards .5 .55 .8 1 | 215 185
northern-lights: aurora 1 1 2 7 | 150 280
# Peaceful
aurora: aurora 1 1 2 7
slow-curtains: aurora 2.2 .4 1.2 30
mist: mist 1 .10 .46 .20
morning-fog: mist .6 .05 .36 .30 | 205 40 .35
leaves: tumble -46 13 0 0
autumn-gust: tumble -120 24 0 0 | 18 46
cherry-petals: tumble -30 18 0 0 | 338 350 .55
wheat-field: strands .10 .30 1.3 .018 | 42 50
tall-grass: strands .13 .36 1.1 .022 | 105 75
reeds-at-dusk: strands .22 .16 .7 .016 | 20 285
hills-at-sunrise: hills .5 .02 .9 .22 | 20 44
moonlit-dunes: hills .35 .015 .75 .16 | 225 48 .6
misty-mountains: hills .9 .01 1.1 0 | 200 185 .5
clouds: smoke .7 .12 0 1.5 | 210 200 .45
fireflies: wander 44 1 2.6 .10
lanterns: wander 70 .4 6 .08 | 24 44
butterflies: flock 46 24 9 1
birds-at-sunset: flock 34 40 7 0 | 18 42
stained-glass: cells 1.5 .12 .02 .9
sunflowers: seeds 4 13 .15 2.2 | 40 50
# Growing things
mushrooms: mushroom .6 .72 1.2 .16
toadstool-ring: mushroom .42 .5 .8 .10 | 2 40
glowcaps: mushroom .8 .85 1.8 .26 | 172 140
midnight-fungi: mushroom .5 .62 2.6 .30 | 275 190
mycelium: veins 1.5 7 1.6 .05
mycelium-network: veins 2.6 9 2.6 .04 | 40 55 .7
root-system: veins 1.1 5 .5 .06 | 28 85 .7
spores: puff 1.4 .30 .10 .20
spore-storm: puff .8 .55 .16 .36 | 75 50
puffballs: puff 2.2 .18 .06 .10 | 35 45 .5
toxic-bloom: puff 1.1 .40 .14 .24 | 95 290
pollen: snow -.25 14 1.5 0 | 50 56
creeping-vines: weave 2.2 .10 1.2 0 | 125 80
slime-mould: veins 2 4 1.1 .12 | 54 48
crystal-garden: shards .45 .8 1.1 0
geode: shards .24 .6 1.6 1 | 285 320
petri-dish: cells 2.4 .8 .30 .95 | 120 170
# Space
stars: stars .26 3 .22 .30
nebula: smoke .55 .03 .02 1.5 | 285 200
hyperspace: warp 5 .55 1.4 .22 | 215 195 .6
meteor-shower: streak .35 3.2 -2.5 2.2 | 28 48
shooting-stars: streak .16 4 -2.8 1.6 | 215 50 .5
galaxy: swirl 4.4 2 6 .5 | 265 35
black-hole: hole 5 1.2 1 0 | 24 44
eclipse: hole 4 .8 0 1 | 30 46
wormhole: tunnel .28 1.2 5 3 | 265 190
supernova: burst .22 2.6 0 12 | 20 200
asteroid-belt: tumble -60 3 1 0 | 28 40 .4
event-horizon: hole 3 3 1 0 | 205 280
solar-wind: gale .5 2.2 3 1.9 | 44 200
# Action
explosions: burst .6 1 0 9 | 16 46
fireworks: burst .5 1.1 1 14
artillery: burst 1.3 .6 0 5 | 22 48
tracer-fire: streak 1.6 9 .03 2.4 | 14 48
laser-battle: streak 1.3 11 3.13 1.1 | 350 130
arrow-storm: streak .9 5 -.5 5 | 38 46 .5
pinball: burst 1.8 .4 1 8
night-train: train 2.4 4.5 .6 .6 | 215 46
bullet-train: train 7 6 1 1 | 195 50
speed-lines: gale .2 7 14 2.2
heartbeat: pulse 2.4 .28 .52 2.2 | 350 5
flatline: pulse 9 .18 .5 1.4 | 120 100
sound-wave: trace 2.2 3 1.2 2
# Horror
blood: drip 2.2 .10 2.0 .7 | 356 2
blood-rain: rain 1.3 .1 1 .7 | 354 4
slime: drip 1.6 .16 1.6 .8 | 95 70
melting: drip .9 .20 1.2 .3
black-tar: drip 1.3 .06 2.2 .9 | 260 220 .3
eyes: eyes 1.05 0 .75 .8 | 45 30
cat-eyes: eyes 1.0 1 .5 1 | 75 52
thousand-eyes: eyes .86 1 1 .7 | 350 40
the-watcher: eyes 6 0 1 1 | 20 48
teeth: jaws .28 1.1 .38 0 | 352 8
snapping-jaws: jaws .42 2.4 .46 1 | 0 20
tentacles: strands .5 .55 1.3 .09 | 285 330
hairs: strands .06 .22 2 .010 | 20 40 .4
ghosts: ghosts 1.3 .12 .08 1 | 200 180 .5
wailing-spirits: ghosts .8 .45 .14 1 | 150 170 .6
skulls: skulls 1 .06 1.1 1 | 8 40
laughing-skulls: skulls .8 .2 9 1 | 110 80
spiders: spiders 42 22 .4 0 | 350 25
spider-swarm: spiders 24 46 .7 .1 | 0 20
spider-web: web 2 11 7 2 | 210 200 .3
bats: flock 38 90 17 0 | 280 25
haunted-wood: pines .7 1.1 -6 0 | 95 60
crows: flock 52 55 6 0 | 355 30
nerves: veins 1.8 8 4.5 .04 | 330 190
parasites: strands .16 .20 4.5 .03 | 345 25
# Fractals and patterns
julia: julia -.79 .156 1.25 0
julia-rainbow: julia -.4 .6 1.2 1
dendrite: julia 0 1 1.35 0 | 190 280
dragon-fractal: julia .36 .36 1.0 0 | 130 45
spiral-fractal: julia .285 .01 .9 0
kaleidoscope: fold 1.6 .42 .7 .12
snowflake-fold: fold 1 .30 1.05 .05 | 205 185
temple-fold: fold 2.4 .5 1.57 .03 | 40 20
sierpinski: carpet 3 7 0 0
living-carpet: carpet 4 3 2 1
plasma: plasma 1.7 .8 0 .8
oil-slick: plasma 1.1 .4 1 .6
zebra: plasma 1.5 .5 0 3.4 | 0 0 0
hypnosis: tunnel .5 .6 0 1
moire: moire 22 .13 3 .55
op-art: checker 5 .55 2.4 .3 | 0 0 0
labyrinth: weave 3 .10 2 .05
celtic-knots: weave 2 .16 1.4 0 | 45 30
honeycomb: cells 2 0 .40 .60 | 40 48
phyllotaxis: seeds 6 21 -.12 1.4
# Machines and city
runes: runes 1 1.1 .42 0
falling-code: code 1 .6 2.4 3 | 125 105
ancient-tablet: runes 1.5 .5 .1 .1 | 38 46
circuit: circuit 4 3 1.2 1
motherboard: circuit 6 5 .8 1 | 140 50
clockwork: gears .9 .5 12 0 | 34 46
brass-engine: gears 1.4 1.4 18 .4 | 28 44
city-at-night: skyline .42 .03 0 0 | 225 45
city-in-the-rain: skyline .36 .02 0 .8 | 265 40
burning-city: skyline .4 .02 .9 0 | 12 42
neon-grid: grid .55 2.4 .8 .30 | 310 40
moon-grid: grid .5 1.8 .25 .22 | 215 200
glitch: glitch 9 .22 .10 0
tv-static: glitch 14 .05 1 0 | 0 0 0
corrupted: glitch 6 .45 .25 1
falling-blocks: blocks 11 3 .6 1
pixel-rain: blocks 6 9 .35 0
snake-game: snake 9 14 26 1 | 115 0
sonar: rings .22 5 14 1 | 135 110
mercury: blobs .8 .5 .26 .9 | 210 200 .15
dna: helix 2.6 1.1 .38 1.3
rope: helix 5 .4 .22 2.6 | 35 42 .6
quicksilver-gears: gears .6 2.2 9 .5 | 210 200 .2
# Steel
brushed-steel: brushed .055 .26 1.5 .30
glass: sheen .075 2.6 .20 .22
lamplight: lamp .62 3.2 5.5 0
echo: echo 150 .55 7 1.9
horizon: horizon .10 6 .60 .75
dusk: dusk .42 .05 .30 0
blueprint: lattice 13 .06 .42 3
contour-lines: contour .50 .03 5.5 .32
graphite: halftone 7 .07 2.0 .30
filament: filament .35 1.1 5 .22
blinds: louvre 1.5 .05 .26 .30
carbon-fibre: carbon 6 .06 .20 .26
# Strange
confetti: tumble -14 40 1 1
hearts: hearts 40 22 3 .5 | 345 335
beating-hearts: hearts 58 9 7 .6 | 355 10
jelly-cubes: checker 3 -.7 1.6 .12 | 320 280
ink-in-water: smoke 1.2 .02 -.10 2.3 | 235 215
acid-trip: plasma 2.6 1.6 1 1.6
goo: blobs .7 .8 .34 .7 | 80 60
amoebas: blobs 1.5 .25 .42 .5 | 160 60
dragon-scales: cells 3.2 .05 .22 .55 | 140 48
alien-script: runes .7 2.2 .15 .3 | 165 290
will-o-the-wisps: wander 90 1.6 7 .05 | 165 185
teleporter: warp 9 1.1 2.2 .5 | 160 185
candy-stripes: plasma .8 1.3 0 2.2 | 345 330 .6
goldfish-bowl: fish 60 14 9 .2 | 28 44
"""

def read():
    """{name: (machine, [4 knobs], colours or None, group)}, in order."""
    all_, group = {}, ""
    for l in L.strip().split("\n"):
        if l.startswith("# "):
            group = l[2:]
            continue
        name, rest = l.split(": ")
        how, _, own = rest.partition(" | ")
        m, *k = how.split()
        all_[name] = (m, [float(v) for v in k], [float(v) for v in own.split()] if own else None, group)
    return all_

ALL = read()

def code(names):
    """The shader's part for these effects: fx(which, ...)."""
    import re
    out, call = HELP, ""
    for i, n in enumerate(names):
        m, k, _, _ = ALL[n]
        body = re.sub(r"K([0-3])", lambda x: "(%r)" % k[int(x[1])] if k[int(x[1])] < 0 else repr(k[int(x[1])]), M[m])
        out += f"vec3 fx{i}(vec2 p, vec2 lo, vec2 hi, vec2 u, float tall, float A, float t) {{ // {n}\n float y = u.y; vec2 q = p / 48.0; vec3 c = vec3(0.0);\n {body}\n return c;\n}}\n"
        call += f"    if (which == {i}) return fx{i}(p, lo, hi, u, tall, A, t);\n"
    return out + "vec3 fx(int which, vec2 p, vec2 lo, vec2 hi, vec2 u, float tall, float A, float t) {\n" + call + "    return vec3(0.0);\n}\n"

# What goes with what: the kinds of picture suits.py knows, and the effects that fit each.
SUIT = dict(
 fire="fire wildfire embers campfire-coals candles forge lanterns hills-at-sunrise birds-at-sunset", embers="embers campfire-coals candles-in-the-wind forge fire coals-none",
 lava="lava magma-ocean cooling-crust volcano eruption lava-surge fire-tornado inferno", frost="frost hoarfrost icicles ice-cave broken-ice first-snow snowflake-fold",
 water="water sea-floor tropical-shallows ripples jellyfish koi-pond fish-school kelp-forest gentle-tide surf", storm="storm thunderhead monsoon tesla-coil hurricane gale-force tornado",
 aurora="aurora northern-lights slow-curtains crystal-garden shooting-stars", stars="stars shooting-stars meteor-shower nebula galaxy hyperspace eclipse", leaves="leaves autumn-gust cherry-petals tall-grass butterflies creeping-vines",
 rain="rain monsoon pond-in-the-rain city-in-the-rain ripples", sand="sand sandstorm dust-devils moonlit-dunes wheat-field wind", fireflies="fireflies glowcaps mushrooms spores will-o-the-wisps midnight-fungi mycelium pollen",
 bubbles="bubbles jellyfish deep-sea-vents fizz kelp-forest", snow="snow blizzard first-snow winter-pines frost avalanche", mist="mist morning-fog misty-mountains haunted-wood ghosts reeds-at-dusk", runes="runes alien-script ancient-tablet labyrinth temple-fold celtic-knots",
 horror="eyes tentacles blood skulls ghosts spiders crows nerves black-tar", city="city-at-night circuit neon-grid falling-code motherboard night-train clockwork", battle="explosions tracer-fire artillery burning-city wildfire crows", space="hyperspace black-hole wormhole galaxy nebula stars supernova asteroid-belt solar-wind", cave="crystal-garden geode glowcaps cracked-earth forge embers root-system")
SUIT = {k: [n for n in v.split() if n in ALL] for k, v in SUIT.items()}

# The pixel theme offers only these, so that its list can be read at a glance. The other themes have them all.
PIXEL = """fire embers forge candles lava volcano water rain ripples bubbles jellyfish koi-pond kelp-forest tsunami
 storm tornado sand snow winter-pines frost northern-lights aurora mist leaves cherry-petals tall-grass hills-at-sunrise fireflies lanterns
 mushrooms spores crystal-garden stars shooting-stars nebula galaxy hyperspace explosions fireworks tracer-fire laser-battle
 eyes tentacles skulls ghosts runes labyrinth city-at-night neon-grid falling-code clockwork falling-blocks pixel-rain snake-game""".split()
