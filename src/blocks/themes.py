"""How everything looks. leet theme NAME [dark|light|auto] picks one of these:

  pixel   the pixel-art pictures, green, a nerdy font            (dark and light)
  clean   calm, minimal pictures, blue, rounded, a plain font    (dark and light)
  leet    falling code, and greens that glow through all colours (dark only)

auto follows the Mac's own light or dark mode. apply() writes what Ghostty reads
(theme-now.conf and halo-NAME.glsl); recolor() turns the blocks' colours into the theme's."""
import colorsys, glob, hashlib, json, os, re, subprocess, sys

HOME = os.path.expanduser("~")
DIR = HOME + "/.config/ghostty/"
SETTINGS = DIR + "leet-settings"
MODES = {"pixel": ("dark", "light"), "clean": ("dark", "light"), "leet": ("dark",)}

# background, words, accent (its last two bits must be 0: attach.zsh uses them), 16 colours
LOOKS = {
    "pixel-dark": dict(back="111111", text="e4e4e4", accent="58c040", ink="111111", select="3a4a38", line="3a3a3a", font="Hack Nerd Font Mono",
        palette="757575 cc685c 76c266 cbca9b 85aacb cc72ca 74a7cb c1c1c1 a0a0a0 cc9d97 a3dd97 cbcaaa 9ab6cb cc8ecb b7b8cb f0f0f0",
        shader=dict(STRENGTH="0.80", HALO="vec3(0.0)", TINT="vec3(0.07, 0.20, 0.08)", WORD="vec3(0.93)", ROUND="0.0", MAIN="vec3(0.51, 0.83, 0.40)", LIGHT="false", RGB="false"), pictures="pictures.txt", base="111111", k=1),
    "pixel-light": dict(back="f4f2ea", text="24301f", accent="348c20", ink="ffffff", select="c4e2ba", line="c9c7bd", font="Hack Nerd Font Mono",
        palette="24301f b3261e 2f7d1e 8a6400 2458a8 96309a 12747c 5d655a 6b7368 c23a30 347f24 946c00 2e66bc a43ca8 178088 1a1f18",
        shader=dict(STRENGTH="0.90", HALO="vec3(0.96, 0.95, 0.92)", TINT="vec3(0.84, 0.94, 0.80)", WORD="vec3(0.10, 0.14, 0.08)", ROUND="0.0", MAIN="vec3(0.30, 0.54, 0.20)", LIGHT="true", RGB="false"), pictures="pictures.txt", base="f4f2ea", k=.55),
    "clean-dark": dict(back="0c0c0e", text="f2f2f7", accent="0884fc", ink="ffffff", select="24436b", line="2c2c2e", font="Menlo",
        palette="636366 ff6961 30d158 ffd60a 409cff bf7af2 64d2ff d1d1d6 98989d ff8a84 5be07c ffe04d 70b5ff d09cf7 8fdeff ffffff",
        shader=dict(STRENGTH="0.45", HALO="vec3(0.0)", TINT="vec3(0.10, 0.14, 0.20)", WORD="vec3(0.96)", ROUND="16.0", MAIN="vec3(0.25, 0.60, 1.0)", LIGHT="false", RGB="false"), pictures="pictures-clean-dark.txt", base="0c0c0e", k=1),
    "clean-light": dict(back="fbfbfd", text="1c1c1e", accent="0078f8", ink="ffffff", select="b8d8ff", line="d8d8dc", font="Menlo",
        palette="1c1c1e c4261d 1d7f37 8c6200 0059c1 8432b5 006f94 5f5f64 6c6c70 d1332a 248a3d 966a00 0066d6 9440c8 007aa3 000000",
        shader=dict(STRENGTH="0.60", HALO="vec3(0.985)", TINT="vec3(0.88, 0.94, 1.0)", WORD="vec3(0.10)", ROUND="16.0", MAIN="vec3(0.10, 0.46, 0.96)", LIGHT="true", RGB="false"), pictures="pictures-clean-light.txt", base="fbfbfd", k=1),
    "leet-dark": dict(back="020604", text="d2ecd4", accent="00f040", ink="001004", select="0b4a1c", line="124a20", font="Hack Nerd Font Mono",
        palette="5f7a64 ff5f56 3df06a d8f06a 52b4ff d77bff 46f0d0 c4dcc6 86a88b ff8a84 7dff9b eaff9c 8fd0ff e6a6ff 90ffe8 f0fff2",
        shader=dict(STRENGTH="0.85", HALO="vec3(0.0)", TINT="vec3(0.02, 0.10, 0.04)", WORD="vec3(0.90, 1.0, 0.92)", ROUND="0.0", MAIN="vec3(0.30, 0.95, 0.40)", LIGHT="false", RGB="true"), pictures="pictures-leet.txt", base="000000", k=1),
}
FRAMES = {"clean": ((120, 160, 210), (150, 170, 200), (110, 150, 220)), "leet": ((255, 60, 60), (255, 190, 40), (60, 255, 90), (50, 200, 255), (110, 90, 255), (255, 70, 210))}

def settings():
    try:
        return dict(l.strip().split(" ", 1) for l in open(SETTINGS) if " " in l.strip() and l[0] != "#")
    except OSError:
        return {}

# A project may have a look of its own (settings, This project). It counts while you are in that project;
# everywhere else, and in every project without one, it is the look you chose for all.
PROJECTS = DIR + "projects.json"                           # {folder: {"look": {...}, "blocks": [...], "private": [...]}}
ACTIVE = HOME + "/.cache/leet-blocks/project-now"          # the project whose look is in use
KEPT = ("theme", "theme-mode", "wallpaper", "pin", "pictures", "textbox", "textbox-effect", "glow", "pictures-before", "scheme", "widget-effect", "widget-border", "widget-letters", "widget-colour")

def projects():
    try:
        with open(PROJECTS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def save_project(folder, **new):
    """Change what is kept for a project; None forgets it."""
    all_ = projects()
    p = {k: v for k, v in {**all_.get(folder, {}), **new}.items() if v is not None}
    all_[folder] = p
    if not p:
        del all_[folder]
    write(PROJECTS, json.dumps(all_, indent=1) + "\n")
    os.makedirs(os.path.dirname(ACTIVE), exist_ok=True)     # the shell reads only these names
    write(os.path.dirname(ACTIVE) + "/project-looks", "".join(f + "\n" for f, v in all_.items() if v.get("look")))

def active():
    try:
        folder = open(ACTIVE).read().strip()
    except OSError:
        return ""
    return folder if projects().get(folder, {}).get("look") else ""

def effective(s):
    """The settings, with the look of the project you are in."""
    folder = active()
    return {**s, **{k: "-" for k in ("pin", "pictures", "textbox", "textbox-effect", "glow", "pictures-before", "widget-effect", "widget-border", "widget-letters", "widget-colour") if folder}, **projects()[folder]["look"]} if folder else s

def mac_is_dark():
    if sys.platform != "darwin":
        return True
    return subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True).stdout.strip() == "Dark"

def choose(s):
    """The look the settings ask for, such as clean-light."""
    name, mode = s.get("theme", "pixel"), s.get("theme-mode", "dark")
    name = name if name in MODES else "pixel"
    mode = ("dark" if mac_is_dark() else "light") if mode == "auto" else mode
    return f"{name}-{mode if mode in MODES[name] else 'dark'}"

_seen = [None, "pixel-dark", None]                         # when the settings changed, the look, the wallpaper's hue
def now():
    """The look in use. apply() keeps it in the settings; read again only when they change."""
    try:
        t = os.stat(SETTINGS).st_mtime_ns
    except OSError:
        return "pixel-dark"
    if t != _seen[0]:
        s = settings()
        look, hue = s.get("look", "pixel-dark"), s.get("scheme-hue", "-")
        _seen[:] = [t, look if look in LOOKS else "pixel-dark", int(hue) if hue.isdigit() and s.get("scheme", "auto") == "auto" else None]
        _made.clear()
    return _seen[1]

# Colours halo.glsl sets in motion: the six of the project windows, then what is under the mouse
# (a frame, a name, a button). It knows them by these exact values, so they are never recoloured in Ghostty.
PROJECT = [(120, 226, 181), (226, 198, 123), (226, 123, 219), (123, 170, 226), (226, 128, 128), (170, 226, 123)]
FRAME, HOT, TILE = (252, 255, 214), (112, 221, 90), (52, 122, 48)
MARKS = {";".join(map(str, c)) for c in PROJECT + [FRAME, HOT, TILE]}
MOVES = sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "ghostty" and not os.environ.get("TMUX")

_made = {}
def shade(m):
    """One colour of a block, as it is in the pixel-dark look, in the look in use."""
    if MOVES and ";".join(m.group(2, 3, 4)) in MARKS:
        return m[0]
    if m[0] not in _made:
        name, mode = _seen[1].split("-")
        h, l, s = colorsys.rgb_to_hls(*(min(255, int(m[i])) / 255 for i in (2, 3, 4)))
        green = 0.2 < h < 0.45
        if _seen[2] is not None and name != "leet" and green and s >= 0.05:      # the wallpaper's colour in place of green
            h, green = _seen[2] / 360, False
            if m[1] == "38" and 0.55 < h < 0.95 and s > 0.3 and mode == "dark":
                l = max(l, 0.70)                           # blue and violet need more light to read as well
        if name == "clean":
            if s < 0.25 or l > 0.9 or l < 0.2:
                h, s = 0.63, s * 0.35                      # greys with no green in them
            elif green:
                h, s = 0.585, max(s, 0.85) if m[1] == "38" else min(s, 0.6)
        if mode == "light":
            l = max(0.08, min(0.40, 1 - l)) if m[1] == "38" else 1 - l * 0.5
        _made[m[0]] = f"{m[1]};2;" + ";".join(str(round(255 * v)) for v in colorsys.hls_to_rgb(h, l, s))
    return _made[m[0]]

COLOUR = re.compile(r"([34]8);2;(\d+);(\d+);(\d+)")
def recolor(s):
    return s if now() == "leet-dark" or now() == "pixel-dark" and _seen[2] is None else COLOUR.sub(shade, s)

HUES = {"fire": (16, 40), "ice": (205, 185), "forest": (130, 85), "violet": (275, 315), "gold": (38, 50), "rose": (340, 20)}
import effects as fx
EFFECTS = tuple(fx.ALL)
def picture():
    try:
        return open(DIR + "backgrounds/now.txt").read().split()[0]
    except (OSError, IndexError):
        return ""

def fitting(name):
    """The effects that suit a picture: effects.txt says what kind of place it is, effects.SUIT what goes with that."""
    try:
        kind = next(l.split()[1] for l in open(DIR + "backgrounds/effects.txt") if l.startswith(name + " "))
    except (OSError, StopIteration, IndexError):
        kind = "fire"
    more = ["horror"] if re.match(r"drowned|the-eye|cthulhu|trench|beneath|the-thing|city-of-wrong|rdr-undead|wh-vampire|wh-skaven|realm-blight|realm-rot", name) else \
        ["space"] if re.match(r"scifi|black-hole|the-planet|ringed|corporate|derelict|monolith", name) else ["city"] if re.match(r"neon|term-|hive|noodle|dust-city", name) else \
        ["battle"] if re.match(r"40k|wh-|ork|crimson|last-stand|riders|tripod|saucers", name) else ["cave"] if re.match(r"delve|dwarf|realm-underdeep|realm-anvil", name) else []
    own, extra = fx.SUIT.get(kind, [kind] if kind in fx.ALL else []), [n for m in more for n in fx.SUIT[m]]
    return own + extra + extra * (len(own) // max(1, len(extra)))

def chosen(s):
    """The effects in use now, up to four: every terminal shows another one. Your choice, or what suits the wallpaper, or any at all."""
    want = s.get("textbox-effect", "auto")
    if want in ("none", "off"):
        return []
    if want in fx.ALL:
        return [want]
    import random
    name = picture()
    pool = list(dict.fromkeys(fx.ALL if want == "surprise" else fitting(name) if want in ("auto", "-") else [n for n in fx.ALL if fx.ALL[n][3].lower().replace(" ", "-") == want] or ["fire"]))
    try:
        turn = os.stat(DIR + "backgrounds/now.txt").st_mtime_ns // 10 ** 9     # another choice each time the picture changes
    except OSError:
        turn = 0
    random.Random(f"{name}{turn}").shuffle(pool)
    return pool[:1 if s.get("fast-now") == "on" else 4]

def effect(s):
    return (chosen(s) or ["none"])[0]

def hues(s):
    """The one or two hues of the wallpaper you see, or None."""
    try:
        row = next(l.split() for l in open(DIR + "backgrounds/hues.txt") if l.startswith(picture() + " "))
        a = int(row[1])
        return a, int(row[2]) if row[2] != "-" else (a + (24 if a < 45 or a > 330 else -28)) % 360
    except (OSError, StopIteration, IndexError, ValueError):
        return None

def dressed(s, look):
    """This look in the colours of the wallpaper: cursor, selection, lines, frames, buttons. leet scheme theme: always the theme's own."""
    L, h = dict(LOOKS[look]), hues(s) if s.get("scheme", "auto") == "auto" and not look.startswith("leet") else None
    if not h:
        return L, "-"
    light = look.endswith("-light")
    def rgb(l, k):
        r, g, b = colorsys.hls_to_rgb(h[0] / 360, l, k)
        return r, g, b
    lum = lambda c: 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    main = next((c for c in (rgb(v / 100, 0.72) for v in (range(60, 20, -2) if light else range(40, 86, 2))) if (lum(c) < 0.40 if light else lum(c) > 0.52)), rgb(0.5, 0.7))
    hexa, vec = lambda c, m=255: "".join("%02x" % (round(255 * v) & m) for v in c), lambda c: "vec3(%.3f, %.3f, %.3f)" % tuple(c)
    L.update(accent=hexa(main, 252), select=hexa(rgb(0.82 if light else 0.26, 0.45)), line=hexa(rgb(0.78 if light else 0.26, 0.22)))
    L["shader"] = {**L["shader"], "MAIN": vec(main), "TINT": vec(rgb(0.88 if light else 0.13, 0.5))}
    return L, str(h[0])

def embers(s, look):
    """The shader's colours for the text box: of the wallpaper you see, of a name you chose, or of the theme; an effect may have its own."""
    want, light, h = s.get("textbox", "auto"), look.endswith("-light"), None
    main = LOOKS[look]["accent"]
    if want in ("-", "auto"):
        try:
            row = next(l.split() for l in open(DIR + "backgrounds/hues.txt") if l.startswith(picture() + " "))
            if row[1] != "-":
                a = int(row[1])
                h = (a, int(row[2]) if row[2] != "-" else (a + (24 if a < 45 or a > 330 else -28)) % 360)
        except (OSError, StopIteration, IndexError, ValueError):
            pass
    elif want in HUES:
        h = HUES[want]
    if h is None:
        a = round(360 * colorsys.rgb_to_hsv(*(int(main[i:i + 2], 16) / 255 for i in (0, 2, 4)))[0])
        h = (a, (a + 25) % 360)
    def rgb(hue, s_, v):
        r, g, b = colorsys.hsv_to_rgb(hue / 360 % 1, s_, v)
        k = 0.30 * r + 0.59 * g + 0.11 * b                  # yellow and green look brighter than blue: even that out
        even = min(1.25, max(0.55, (0.42 / max(k, 0.05)) ** 0.45)) if v > 0.9 and not light else 1
        return "vec3(%.3f, %.3f, %.3f)" % tuple(min(1, c * even) for c in (r, g, b))
    these = chosen(s)
    three = []
    for n in these or ["fire"]:
        own = fx.ALL[n][2] if want in ("-", "auto") else None
        a, b, k = (own + [1.0])[:3] if own else (*h, 1.0)
        three.append((rgb(a, 0.95 * k, 0.40), rgb(a, 0.88 * k, 1.0 if not light else 0.92), rgb(b, 0.60 * k, 1.0)))
    three = (three * 4)[:4]
    pack = lambda i: "vec3[4](" + ", ".join(t[i] for t in three) + ")"
    return dict(DEEP=pack(0), FIRE=pack(1), TIP=pack(2), MANY=str(len(these) or 1), EDGE=rgb(*((h[1], 0.65, 0.75) if want != "fire" else (108, 0.58, 0.84))),
                EMBERS="0.0" if want == "plain" or not these else f"{0.80 * int(s.get('glow', '100') or 100) / 100:.2f}")

def shading(shader, s, look):
    """The shader with this look's colours and the chosen effects in it."""
    for name, value in {**dressed(s, look)[0]["shader"], **embers(s, look)}.items():
        shader, n = re.subn(rf"(?m)^(const \w+ {name}(?:\[4\])? = )[^;]+;", lambda m: m[1] + value + ";", shader)
        assert n == 1, name
    a, _, b = shader.split("//FX", 2)
    return a + "//FX" + _.split("\n")[0] * 0 + "\n" + fx.code(chosen(s) or ["fire"]) + "//FX" + b

def write(path, text):
    """True if that changed the file."""
    try:
        if open(path).read() == text:
            return False
    except OSError:
        pass
    with open(path + ".new", "w") as f:
        f.write(text)
    os.replace(path + ".new", path)
    return True

def apply(save):
    """Write the look the settings ask for, and have Ghostty read it. save(name, value) keeps a setting."""
    s = settings()
    look = choose(effective(s))
    calm = s.get("reading", "off") == "on" or s.get("effects", "on") == "off" or s.get("saver") == "on"      # reading mode, maximum saving: no borders, no glow
    moving = "false" if s.get("motion", "on") == "off" else "true"
    L, hue = dressed(effective(s), look)
    if s.get("scheme-hue", "-") != hue:
        save("scheme-hue", hue)
    shader = open(DIR + "halo.glsl").read()
    shader = shading(shader, effective(s), look)
    # A name of its own for each set of colours: Ghostty reads a shader again only when its name changes.
    halo = f"halo-{look}-{hashlib.md5(shader.encode()).hexdigest()[:8]}.glsl"
    new = write(DIR + halo, shader)
    old = sorted((p for p in glob.glob(DIR + "halo-*-????????.glsl") if not p.endswith(halo)), key=os.path.getmtime)
    for p in old[:-6]:                                      # a window that is still open may need the last few
        os.unlink(p)
    a = [int(L["accent"][i:i + 2], 16) for i in (0, 2, 4)]
    write(DIR + "accent", " ".join(map(str, a)) + "\n")
    demo = lambda *c: recolor("\x1b[" + ";".join(map(str, c)) + "m")
    if s.get("look") != look:
        save("look", look)
    write(DIR + "colours.zsh", "# Written by leet theme: the colours of the list in a new terminal.\n" + "".join(
        f"_c_{n}=$'\\e[{b}{recolor('38;2;%d;%d;%d' % c)}m'\n" for n, b, c in (("green", "1;", (110, 214, 88)), ("head", "1;", (240, 245, 238)), ("soft", "", (176, 188, 176)))))
    new |= write(DIR + "theme-now.conf", f"# Written by: leet theme ({look}). Change themes.py, not this file.\n"
        f"background = #{L['back']}\nforeground = #{L['text']}\ncursor-color = #{L['accent']}\ncursor-text = #{L['ink']}\n"
        f"selection-background = #{L['select']}\nselection-foreground = #{L['text']}\nsplit-divider-color = #{L['line']}\n"
        f"font-family = \"\"\nfont-family = {L['font']}\nwindow-theme = {look.split('-')[1]}\n" + (f"custom-shader = {halo}\ncustom-shader-animation = {moving}\n" if sys.platform == "darwin" and not calm else "")
        + "".join(f"palette = {i}=#{c}\n" for i, c in enumerate(L["palette"].split())))
    if new and sys.platform == "darwin":
        subprocess.run(["/usr/bin/osascript", "-e", 'if application id "com.mitchellh.ghostty" is running then tell application id "com.mitchellh.ghostty" to perform action "reload_config" on focused terminal of selected tab of front window'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return look
