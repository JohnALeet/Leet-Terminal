"""How everything looks. leet theme NAME [dark|light|auto] picks one of these:

  pixel   the pixel-art pictures, green, a nerdy font            (dark and light)
  clean   calm, minimal pictures, blue, rounded, a plain font    (dark and light)
  leet    falling code, and greens that glow through all colours (dark only)
  steel   minimal: steel gray with one warm light. No boxes, no icons, a quiet text box (dark and light)

auto follows the Mac's own light or dark mode. apply() writes what Ghostty reads
(theme-now.conf and halo-NAME.glsl); recolor() turns the blocks' colours into the theme's."""
import colorsys, fcntl, glob, hashlib, json, os, re, subprocess, sys, unicodedata

from base import SETTINGS, settings

HOME = os.path.expanduser("~")
DIR = HOME + "/.config/ghostty/"
MODES = {"pixel": ("dark", "light"), "clean": ("dark", "light"), "leet": ("dark",), "steel": ("dark", "light")}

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
    "steel-dark": dict(back="16181b", text="d9dcdf", accent="88a0b4", ink="16181b", select="34404b", line="2a2e33", font="Menlo",
        palette="7b848d cd938c a3b99f cfb88c 93acc4 b5a4c1 94b7b9 c4c8cc 959ca4 d9a59e b3c8af dcc79d a8bfd4 c5b6d0 a8c9cb eef0f2",
        shader=dict(STRENGTH="0.35", HALO="vec3(0.075, 0.082, 0.092)", TINT="vec3(0.13, 0.15, 0.17)", WORD="vec3(0.93, 0.94, 0.95)", ROUND="8.0", MAIN="vec3(0.53, 0.63, 0.71)", LIGHT="false", RGB="false", QUIET="true"), pictures="pictures-steel-dark.txt", base="16181b", k=1),
    "steel-light": dict(back="eef0f2", text="262a2e", accent="446880", ink="ffffff", select="c3d0da", line="cfd4d9", font="Menlo",
        palette="262a2e 97443c 456740 7a5a1c 3d6285 70517f 2f686c 555c63 5f666d a24c43 4e7249 82611f 476e93 7b5b8a 38747a 15181b",
        shader=dict(STRENGTH="0.45", HALO="vec3(0.935, 0.942, 0.95)", TINT="vec3(0.86, 0.89, 0.915)", WORD="vec3(0.12)", ROUND="8.0", MAIN="vec3(0.27, 0.41, 0.50)", LIGHT="true", RGB="false", QUIET="true"), pictures="pictures-steel-light.txt", base="eef0f2", k=1),
}
FRAMES = {"clean": ((120, 160, 210), (150, 170, 200), (110, 150, 220)), "leet": ((255, 60, 60), (255, 190, 40), (60, 255, 90), (50, 200, 255), (110, 90, 255), (255, 70, 210))}

# A project may have a look of its own (settings, This project). It counts while you are in that project;
# everywhere else, and in every project without one, it is the look you chose for all.
PROJECTS = DIR + "projects.json"                           # {folder: {"look": {...}, "blocks": [...], "private": [...]}}
ACTIVE = HOME + "/.cache/leet-blocks/project-now"          # the project whose look is in use
KEPT = ("theme", "theme-mode", "wallpaper", "pin", "pictures", "box-theme", "box-shape", "textbox", "textbox-effect", "glow", "pictures-before", "scheme", "widget-effect", "widget-border", "widget-letters", "widget-colour")

class ProjectError(RuntimeError):
    """The project settings can't be trusted. Nothing private may leave."""

def projects(display=False):
    try:
        with open(PROJECTS) as f:
            d = json.load(f)
        def valid(p):
            return (isinstance(p, dict) and p.keys() <= {"look", "web", "blocks", "private"} and isinstance(p.get("web", ""), str) and
                    isinstance(p.get("look", {}), dict) and all(isinstance(v, str) for v in p.get("look", {}).values()) and
                    all(isinstance(v, list) and all(isinstance(w, str) for w in v) for v in (p.get("private", []), p.get("blocks", []))))
        if isinstance(d, dict) and all(os.path.isabs(f) and "\x00" not in f and valid(p) for f, p in d.items()):
            return d
    except FileNotFoundError:
        if not os.path.islink(PROJECTS):
            return {}
    except (OSError, ValueError, RecursionError):
        pass
    if display:                                            # a page can draw without the project's look
        return {}
    raise ProjectError(f"Can't read project settings: {PROJECTS}")

def private(folder):
    """The names you marked as private for the project this folder is in. What mentions one is not for another AI."""
    at = os.path.join(os.path.realpath(folder), "")
    return [w for f, v in projects().items() if at.startswith(os.path.join(os.path.realpath(f), "")) for w in v.get("private", []) if w]

def mentions(text, words):
    """Is one of these private words in it? é has two spellings; they count as the same."""
    text = unicodedata.normalize("NFC", text)
    return any(unicodedata.normalize("NFC", w) in text for w in words)

def project_label(folder, private, name=None):
    """The path or display name an AI may see. A shortened name can still identify a private folder."""
    name = folder if name is None else name
    return "this project" if mentions(f"{folder}/", private) or mentions(name, private) else name

def save_project(folder, look_part=None, **new):
    """Change what is kept for a project; None forgets it."""
    with open(PROJECTS + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        all_ = projects()
        p = all_.get(folder, {})
        if look_part:
            if not p.get("look"):
                raise ProjectError("This project no longer has its own look")
            new["look"] = {**p["look"], **look_part}
        p = {k: v for k, v in {**p, **new}.items() if v is not None}
        if p:
            all_[folder] = p
        else:
            all_.pop(folder, None)
        with open(os.open(PROJECTS + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(all_, f, indent=1)
            f.write("\n")
        os.replace(PROJECTS + ".new", PROJECTS)
        os.makedirs(os.path.dirname(ACTIVE), exist_ok=True)     # the shell reads only these names
        write(os.path.dirname(ACTIVE) + "/project-looks", "".join(f + "\n" for f, v in all_.items() if v.get("look")))

def active_look(display=False):
    try:
        with open(ACTIVE) as f:
            folder = f.read().strip()
    except OSError:
        folder = ""
    look = projects(display).get(folder, {}).get("look") if folder else None
    return (folder, look) if look else ("", {})

def effective(s):
    """The settings, with the look of the project you are in."""
    folder, look = active_look(display=True)
    return {**s, **{k: "-" for k in ("pin", "pictures", "textbox", "textbox-effect", "glow", "pictures-before", "widget-effect", "widget-border", "widget-letters", "widget-colour")}, **look} if folder else s

def glow_of(s):
    """How strong the text box's effect is, in percent. Anything that isn't a number counts as never set."""
    try:
        return max(0, min(130, int(s.get("glow", 100))))
    except (TypeError, ValueError):
        return 100

def shown():
    """Does this terminal draw wallpapers and text box effects? Only Ghostty does."""
    return sys.platform == "darwin" or bool(os.environ.get("GHOSTTY_RESOURCES_DIR"))

def mac_is_dark():
    if sys.platform != "darwin":
        return True
    return subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True).stdout.strip() == "Dark"

def choose(s):
    """The look the settings ask for, such as clean-light."""
    name, mode = s.get("theme", "steel"), s.get("theme-mode", "dark")
    name = name if name in MODES else "steel"
    mode = ("dark" if mac_is_dark() else "light") if mode == "auto" else mode
    return f"{name}-{mode if mode in MODES[name] else 'dark'}"

_seen = [None, "steel-dark", None]                         # when the settings changed, the look, the wallpaper's hue
def now():
    """The look in use. apply() keeps it in the settings; read again only when they change."""
    try:
        t = os.stat(SETTINGS).st_mtime_ns
    except OSError:
        return "steel-dark"                                # no settings yet
    if t != _seen[0]:
        s = settings()
        look, hue = s.get("look"), s.get("scheme-hue", "-")
        _seen[:] = [t, look if look in LOOKS else choose(s), int(hue) if hue.isdigit() and s.get("scheme", "auto") == "auto" else None]
        _made.clear()
    return _seen[1]

def stamp():
    """Another value whenever the blocks' colours change: then everything is drawn again."""
    return now(), _seen[2]

# Colours halo.glsl sets in motion: the six of the project windows, then what is under the mouse
# (a frame, a name, a button). It knows them by these exact values, so they are never recoloured in Ghostty.
PROJECT = [(120, 226, 181), (226, 198, 123), (226, 123, 219), (123, 170, 226), (226, 128, 128), (170, 226, 123)]
FRAME, HOT, TILE = (252, 255, 214), (112, 221, 90), (52, 122, 48)
MARKS = {";".join(map(str, c)) for c in PROJECT + [FRAME, HOT, TILE]}
MOVES = sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "ghostty" and not os.environ.get("TMUX")

def minimal():
    """The steel theme: faint frames on the start page, and only words on the tool bar."""
    return now().startswith("steel")

_made = {}
GHOST, GLOW = (84, 98, 110), (85, 98, 110)               # steel: the frames on the start page, hardly there until the mouse is on one

STEEL = {GHOST: ("50;58;66", "204;211;218"), GLOW: ("136;158;176", "92;120;142"),      # (dark, light)
         (34, 46, 40): ("33;38;44", "222;227;232"), HOT: ("136;158;176", "68;96;120"), (17, 17, 17): ("16;19;23", "250;251;252")}      # a tool's button, the one under the mouse, and the words on that

def shade(m):
    """One colour of a block, as it is in the pixel-dark look, in the look in use."""
    if MOVES and not minimal() and ";".join(m.group(2, 3, 4)) in MARKS:
        return m[0]
    if m[0] in EDGES:                                      # the rim of a button: as its own plate, not as words
        return "38" + shade(COLOUR.match("48" + m[0][2:]))[2:]
    if m[0] not in _made:
        if m[0] == ON_PLATE:                               # words on a coloured plate stay dark in every look, or they fade into it
            _made[m[0]] = m[0]
            return m[0]
        name, mode = _seen[1].split("-")
        h, l, s = colorsys.rgb_to_hls(*(min(255, int(m[i])) / 255 for i in (2, 3, 4)))
        green = 0.2 < h < 0.45
        if _seen[2] is not None and name not in ("leet", "steel") and green and s >= 0.05:      # the wallpaper's colour in place of green
            h, green = _seen[2] / 360, False
            if m[1] == "38" and 0.55 < h < 0.95 and s > 0.3 and mode == "dark":
                l = max(l, 0.70)                           # blue and violet need more light to read as well
        if name == "clean":
            if s < 0.25 or l > 0.9 or l < 0.2:
                h, s = 0.63, s * 0.35                      # greys with no green in them
            elif green:
                h, s = 0.585, max(s, 0.85) if m[1] == "38" else min(s, 0.6)
        if name == "steel" and tuple(map(int, m.group(2, 3, 4))) in STEEL:
            _made[m[0]] = f"{m[1]};2;" + STEEL[tuple(map(int, m.group(2, 3, 4)))][mode == "light"]
            return _made[m[0]]
        if name == "steel":                                 # one steel hue; what should be seen is a muted, warm one
            if green or s < 0.25 or 0.45 <= h < 0.95:
                h, s = 0.575, min(s, 0.6) * (0.35 if green or s >= 0.25 else 0.15)
                if m[1] == "38" and mode == "dark" and l < 0.62:
                    l = max(l, 0.56)                        # small words stay readable
            else:
                s = min(s, 0.75) * 0.6
        if mode == "light":
            l = max(0.08, min(0.33 if name == "steel" else 0.40, 1 - l)) if m[1] == "38" else 1 - l * 0.5
        _made[m[0]] = f"{m[1]};2;" + ";".join(str(round(255 * v)) for v in colorsys.hls_to_rgb(h, l, s))
    return _made[m[0]]

ON_PLATE = "38;2;16;20;18"                                 # the name of an AI in the agents list
EDGES = ("38;2;36;45;38", "38;2;52;122;48")                # ui.TILE and TILE_ON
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

def offered(s):
    """The effects of the theme in use: a short list in pixel, all of them in the others."""
    return fx.PIXEL if choose(s).startswith("pixel") else list(fx.ALL)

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
    if want in ("auto", "-") and choose(s).startswith("steel"):
        return [e for e in [box(s)[2]] if e]
    have = offered(s)
    if want in have:
        return [want]
    import random
    name = picture()
    group = [n for n in have if fx.ALL[n][3].lower().replace(" ", "-") == want]      # none: what you chose isn't in this theme, so what suits
    pool = list(dict.fromkeys(have if want == "surprise" else group or [n for n in fitting(name) if n in have] or ["fire"]))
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
    L, h = dict(LOOKS[look]), hues(s) if s.get("scheme", "auto") == "auto" and not look.startswith(("leet", "steel")) else None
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

# ---- the steel theme's text box: ready themes (shape, effect, colours), and the parts to mix yourself
SHAPES = {"line": "a thin line all round", "underline": "one line below", "corners": "only the four corners", "side": "a bar on the left",
          "bevel": "a raised plate: light above, dark below", "inset": "set into the page: a soft shadow above", "bare": "no line at all"}
TONES = {"steel": (207, .30, 205, .10), "graphite": (215, .09, 210, .04), "frost": (203, .38, 192, .16), "brass": (207, .24, 38, .46), "copper": (212, .24, 20, .58), "sage": (165, .20, 95, .22)}
BOXES = {"still": ("line", None, "steel", "a thin line, nothing moves"), "brushed": ("bevel", "brushed-steel", "steel", "a steel plate; a sheen passes slowly"),
         "glass": ("bevel", "glass", "frost", "a pane of glass that catches the light now and then"), "lamplight": ("line", "lamplight", "brass", "a warm light that follows your typing"),
         "echo": ("line", "echo", "steel", "each key sends out one faint ring"), "horizon": ("underline", "horizon", "copper", "the last light along the bottom edge"),
         "dusk": ("side", "dusk", "copper", "slow haze, steel and warm"), "blueprint": ("corners", "blueprint", "frost", "a fine grid with a passing light"),
         "contour": ("corners", "contour-lines", "sage", "the lines of a map, drifting"), "graphite": ("inset", "graphite", "graphite", "fine dots that swell and fade"),
         "filament": ("bare", "filament", "brass", "a glowing wire at the bottom"), "blinds": ("inset", "blinds", "brass", "light through blinds"), "carbon": ("bevel", "carbon-fibre", "graphite", "woven carbon with a slow sheen")}
SUITS = {"plate": "brushed", "fold": "glass", "arc": "horizon", "hills": "dusk", "room": "lamplight", "blinds": "blinds"}

def box(s):
    """(name, shape, effect or None, colours) of the text box in the steel theme: your choice, or what suits the wallpaper."""
    name = s.get("box-theme", "auto")
    if name not in BOXES:
        name = SUITS.get(picture().rsplit(".", 1)[0].rsplit("-", 1)[-1], "still")
    shape, effect_, tone, _ = BOXES[name]
    return name, s["box-shape"] if s.get("box-shape") in SHAPES else shape, effect_, s["textbox"] if s.get("textbox") in TONES else tone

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
    if look.startswith("steel"):                            # muted: steel, and at most one warm tip
        ha, sa, hb, sb = TONES[box(s)[3]] if want not in HUES else (h[0], .42, h[1], .42)
        c = lambda hue, s_, v: "vec3(%.3f, %.3f, %.3f)" % colorsys.hsv_to_rgb(hue / 360 % 1, s_, v)
        all4 = lambda v: "vec3[4](" + ", ".join([v] * 4) + ")"
        glow = 0.0 if want == "plain" or not these else (0.90 if light else 0.72) * glow_of(s) / 100
        return dict(DEEP=all4(c(ha, min(1, sa * 1.3), 0.30)), FIRE=all4(c(ha, min(1, sa * (1.5 if light else 1.0)), 0.62 if light else 0.80)), TIP=all4(c(hb, sb, 0.95 if light and sb > .3 else 0.70 if light else 0.96)),
                    MANY=str(len(these) or 1), EDGE=c(ha, sa, 0.55), EMBERS=f"{glow:.2f}", FORM=str(1 + list(SHAPES).index(box(s)[1])))
    three = []
    for n in these or ["fire"]:
        own = fx.ALL[n][2] if want in ("-", "auto") else None
        a, b, k = (own + [1.0])[:3] if own else (*h, 1.0)
        three.append((rgb(a, 0.95 * k, 0.40), rgb(a, 0.88 * k, 1.0 if not light else 0.92), rgb(b, 0.60 * k, 1.0)))
    three = (three * 4)[:4]
    pack = lambda i: "vec3[4](" + ", ".join(t[i] for t in three) + ")"
    return dict(DEEP=pack(0), FIRE=pack(1), TIP=pack(2), MANY=str(len(these) or 1), FORM="0", EDGE=rgb(*((h[1], 0.65, 0.75) if want != "fire" else (108, 0.58, 0.84))),
                EMBERS="0.0" if want == "plain" or not these else f"{0.80 * glow_of(s) / 100:.2f}")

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
    moving = "false" if s.get("motion", "on") == "off" or look.startswith("steel") and not chosen(effective(s)) else "true"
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
    if s.get("look") != look:
        save("look", look)
    write(DIR + "colours.zsh", "# Written by leet theme: the colours of the list in a new terminal.\n" + "".join(
        f"_c_{n}=$'\\e[{b}{recolor('38;2;%d;%d;%d' % c)}m'\n" for n, b, c in (("green", "1;", (110, 214, 88)), ("head", "1;", (240, 245, 238)), ("soft", "", (176, 188, 176)))))
    new |= write(DIR + "theme-now.conf", f"# Written by: leet theme ({look}). Change themes.py, not this file.\n"
        f"background = #{L['back']}\nforeground = #{L['text']}\ncursor-color = #{L['accent']}\ncursor-text = #{L['ink']}\n"
        f"selection-background = #{L['select']}\nselection-foreground = #{L['text']}\nsplit-divider-color = #{L['line']}\n"
        f"font-family = \"\"\nfont-family = {L['font']}\nwindow-theme = {look.split('-')[1]}\n" + (f"custom-shader = {halo}\ncustom-shader-animation = {moving}\n" if sys.platform == "darwin" and not calm else "")
        + "".join(f"palette = {i}=#{c}\n" for i, c in enumerate(L["palette"].split())))
    if sys.platform == "linux":                             # the lines between the blocks; shell.py has tmux read it
        write(DIR + "theme-tmux.conf", f"# Written by: leet theme ({look}).\nset -g pane-border-style \"fg=#{L['line']}\"\nset -g pane-active-border-style \"fg=#{L['accent']}\"\n"
              f"set -g status-style \"bg=#{L['back']},fg=#{L['text']}\"\nset -g window-status-current-format \"#[bg=#{L['accent']},fg=#{L['ink']},bold] #{{=24:#{{E:@tabname}}}} \"\n")
    if new and sys.platform == "darwin" and not os.environ.get("LEET_CHECKING"):
        subprocess.run(["/usr/bin/osascript", "-e", 'if application id "com.mitchellh.ghostty" is running then tell application id "com.mitchellh.ghostty" to perform action "reload_config" on focused terminal of selected tab of front window'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return look
