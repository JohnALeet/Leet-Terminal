"""How everything looks. wave theme NAME [dark|light|auto] picks one of these:

  pixel   the pixel-art pictures, green, a nerdy font            (dark and light)
  clean   calm, minimal pictures, blue, rounded, a plain font    (dark and light)
  leet    falling code, and greens that glow through all colours (dark only)

auto follows the Mac's own light or dark mode. apply() writes what Ghostty reads
(theme-now.conf and halo-NAME.glsl); recolor() turns the blocks' colours into the theme's."""
import colorsys, os, re, subprocess, sys

HOME = os.path.expanduser("~")
DIR = HOME + "/.config/ghostty/"
SETTINGS = DIR + "wave-settings"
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

_seen = [None, "pixel-dark"]
def now():
    """The look in use. apply() keeps it in the settings; read again only when they change."""
    try:
        t = os.stat(SETTINGS).st_mtime_ns
    except OSError:
        return "pixel-dark"
    if t != _seen[0]:
        look = settings().get("look", "pixel-dark")
        _seen[:] = [t, look if look in LOOKS else "pixel-dark"]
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
    return s if now() in ("pixel-dark", "leet-dark") else COLOUR.sub(shade, s)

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
    look = choose(settings())
    L = LOOKS[look]
    shader = open(DIR + "halo.glsl").read()
    for name, value in L["shader"].items():
        shader, n = re.subn(rf"(?m)^(const \w+ {name} = )[^;]+;", lambda m: m[1] + value + ";", shader)
        assert n == 1, name
    new = write(DIR + f"halo-{look}.glsl", shader)
    a = [int(L["accent"][i:i + 2], 16) for i in (0, 2, 4)]
    write(DIR + "accent", " ".join(map(str, a)) + "\n")
    demo = lambda *c: recolor("\x1b[" + ";".join(map(str, c)) + "m")
    if settings().get("look") != look:
        save("look", look)
    write(DIR + "colours.zsh", "# Written by wave theme: the colours of the list in a new terminal.\n" + "".join(
        f"_c_{n}=$'\\e[{b}{recolor('38;2;%d;%d;%d' % c)}m'\n" for n, b, c in (("green", "1;", (110, 214, 88)), ("head", "1;", (240, 245, 238)), ("soft", "", (176, 188, 176)))))
    new |= write(DIR + "theme-now.conf", f"# Written by: wave theme ({look}). Change themes.py, not this file.\n"
        f"background = #{L['back']}\nforeground = #{L['text']}\ncursor-color = #{L['accent']}\ncursor-text = #{L['ink']}\n"
        f"selection-background = #{L['select']}\nselection-foreground = #{L['text']}\nsplit-divider-color = #{L['line']}\n"
        f"font-family = \"\"\nfont-family = {L['font']}\nwindow-theme = {look.split('-')[1]}\n" + (f"custom-shader = halo-{look}.glsl\n" if sys.platform == "darwin" else "")
        + "".join(f"palette = {i}=#{c}\n" for i, c in enumerate(L["palette"].split())))
    if new and sys.platform == "darwin":
        subprocess.run(["/usr/bin/osascript", "-e", 'if application "Ghostty" is running then tell application "Ghostty" to perform action "reload_config" on focused terminal of selected tab of front window'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return look
