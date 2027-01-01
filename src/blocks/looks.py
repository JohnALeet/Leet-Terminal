"""How it looks: which wallpaper, the theme, trying one out, fast mode, and how strong the text box's effect is.
themes.py has the colours; this chooses, and keeps what you chose."""
import glob, contextlib, os, re, shutil, subprocess, sys, time
from base import *

BG_DIR = HOME + "/.config/ghostty/backgrounds/"
BG_NOW = BG_DIR + "now.txt"          # read by leet-closer, which shows the picture
# pictures.txt lists the rotation: a file name, and how strongly it shows (0 to 1).
BG_SECONDS = 30 * 60

STRENGTH = {"off": 0, "faint": .5, "normal": 1, "strong": 1.5}

def shuffled(p, n):
    """Which of n pictures comes at step p: a new random order each time through,
    so none returns before all were shown. background.js, leet and art.py must agree."""
    def order(r):
        x, a = r % 2147483646 + 1, list(range(n))
        for _ in range(20):
            x = x * 16807 % 2147483647
        for i in range(n - 1, 0, -1):
            x = x * 16807 % 2147483647
            j = x % (i + 1)
            a[i], a[j] = a[j], a[i]
        return a
    a = order(p // n)
    if n > 2 and a[0] == order(p // n - 1)[-1]:              # not twice in a row
        a[0], a[1] = a[1], a[0]
    return a[p % n]

def themes():
    if HOME + "/.local/share/leet-blocks" not in sys.path:
        sys.path.insert(0, HOME + "/.local/share/leet-blocks")
    sys.dont_write_bytecode = True
    import themes as t
    return t

def themed():
    """The theme in use: which pictures, how strong, and the colour behind them."""
    try:
        t = themes()
        L = {**t.LOOKS[t.now()], "s": t.effective(settings())}
        if os.path.exists(BG_DIR + L["pictures"]):
            return L
    except ImportError:
        pass
    return {"pictures": "pictures.txt", "k": 1, "base": "111111", "s": settings()}

# Which pictures are of what kind, by the start of their names. A picture may be of two kinds.
KINDS = {
    "sci-fi": "escape- scifi- term- saucers monolith corporate the-planet black-hole moon-colony ringed twin-suns neon- tripod noodle giant-robot ring-station derelict rocket desert-leviathan the-thing warmachine-",
    "warhammer": "wh- 40k- hive-city crimson-knights cathedral-ship walking-cathedral ork- tomb-legion river-kings griffon-siege realm-of-ruin",
    "fantasy": "vesper- beacons hobbit eagles last-stand castle dragon fellowship fire-demon elven dark-tower lonely-peak golden- tree-herders white-city riders dwarf-hall moonlit riddles barrels tower-in-the-ring",
    "farhallow": "realm-amberwood realm-anvil-gorge realm-bellstone-deep realm-bladewaste realm-blightmoor realm-cinder-steppe realm-cobalt-span realm-crimson-manor realm-dreaming-grove realm-drowned-gardens realm-eagle-stair realm-elderbirch-pass realm-elderbone-waste realm-frosthollow realm-gloamwood realm-glowcap-marsh realm-goldengrass realm-greenvale realm-gullstorm realm-halcyon-heights realm-highmere realm-hollow-crown realm-hollow-sun realm-hourglass-valley realm-ironroot realm-jademist realm-kindlewood realm-lantern-terraces realm-lanternfall-isles realm-long-wall-steppe realm-longcliff-fjord realm-murkfen realm-needle-spires realm-northlight-hills realm-redmire realm-redrock-reach realm-restwater realm-rime-and-ember realm-rosegold-eaves realm-rotgrove realm-saltglass realm-scrapwharf realm-serpent-isle realm-shardbasin realm-shatterdeep realm-silkspire realm-skymeadow realm-starleaf-vale realm-stormglass realm-sunken-dunes realm-sunkings-reach realm-sunstep realm-thornwild realm-thunderhead realm-tollharbour realm-tollwreck-shore realm-underdeep realm-violet-terraces realm-windmere-isles realm-witchfire-vale",
    "mining": "delve- dwarf-hall realm-underdeep realm-anvil-gorge",
    "horror": "drowned- the-eye cthulhu last-harbour trench-of-eyes angler deep-city city-of-wrong shore-of dust-city beneath- kraken the-thing night-swim dread-",
    "old west": "rdr-",
    "neon 80s": "escape- neon-",
    "art": "art- cubist- soft-time nativity crucifixion noahs-ark stilt-elephants",
    "places": "land- pyramids colosseum mount-fuji lighthouse english-winter cathedral.png nordic-forest castle birthday moon-colony",
    "heavy metal": "metal-",
    "dread": "dread-",
    "machine war": "warmachine-",
    "comedy": "absurd-",
    "steel": "steel-",
    "silk": "clean-light-silk clean-dark-silk",
    "skies": "clean-light-cloud clean-light-dawn clean-light-sun clean-light-sand clean-light-mint clean-light-paper clean-light-lilac clean-dark-midnight clean-dark-aurora clean-dark-dusk clean-dark-ember clean-dark-graphite clean-dark-moon clean-dark-lagoon clean-dark-orchid",
}
def kinds(names):
    """The kinds there are among these pictures."""
    names = list(names)                                    # we look through them more than once
    return [k for k, v in KINDS.items() if any(n.startswith(tuple(v.split())) for n in names)]

def names_in(file):
    try:
        return [l.split()[0] for l in open(BG_DIR + file) if l.strip() and l[0] != "#"]
    except OSError:
        return []

def here_kinds():
    """The kinds the theme in use has."""
    return kinds(names_in(themed()["pictures"]))

def no_kind(kind):
    t = themes()
    have = [n for n in t.MODES if any(kind in kinds(names_in(t.LOOKS[f"{n}-{m}"]["pictures"])) for m in t.MODES[n])]
    return f"leet: the {t.now().split('-')[0]} theme has no {kind} wallpapers. " + (f"They are in:  leet theme {have[0]}" if have else "They come with the wallpaper add-on:  ./install.sh --wallpapers  in the Leet-Terminal folder")

def chosen_kinds(s):
    return [k for k in s.get("pictures", "-").split(",") if k in KINDS]

def pictures():
    """[(name, strength)]: the pictures of this theme, of the kinds you chose. (All of them, if it has none of those.)"""
    L = themed()
    rows = [l.split() for l in open(BG_DIR + L["pictures"]) if l.strip() and l[0] != "#"]
    starts = tuple(" ".join(KINDS[k] for k in chosen_kinds(L["s"])).split())
    return [r for r in rows if starts and r[0].startswith(starts)] or rows

def save_look(name, value):
    """A part of the look: of the project you are in, if it has its own, or else of everything."""
    t = themes()
    folder = t.active()
    if folder:
        t.save_project(folder, look={**t.projects()[folder]["look"], name: value})
    else:
        save_setting(name, value)
    if sys.platform == "linux":                           # there the shader is written by background()
        import atexit
        atexit.unregister(background); atexit.register(background)

# ---- the text box's colours: from the wallpaper, unless you choose them
EFFECTS = ("auto", "surprise", "none")                    # and every name in effects.py, or one of its groups
def effects(every=False):
    """{group: [names]} of the theme in use, or of all themes"""
    t = themes()
    out = {}
    for n in t.fx.ALL if every else t.offered(effective_now()):
        out.setdefault(t.fx.ALL[n][3], []).append(n)
    return out
def all_effects(every=False):
    e = effects(every)
    return EFFECTS + tuple(k.lower().replace(" ", "-") for k in e) + tuple(n for v in e.values() for n in v)
def set_box(name):
    """The steel theme's text box: a ready theme, or "shape NAME". What you had mixed yourself goes back to the theme's own."""
    save_look("box-theme", name)
    for k in ("box-shape", "textbox", "textbox-effect"):
        if effective_now().get(k, "auto") not in ("auto", "-"):
            save_look(k, "auto")
    themes().apply(save_setting)
    return name
def effective_now():
    return themes().effective(settings())
TONES = ("steel", "graphite", "frost", "brass", "copper", "sage")      # quiet colours, for the steel theme
BOXES = ("auto", "fire", "ice", "forest", "violet", "gold", "rose", "theme", "plain")

def in_project(folder):
    """You are in this folder now. Take on the look of its project, or go back to the look for all."""
    t = themes()
    folder = os.path.realpath(folder) if folder else ""
    have = [p for p, v in t.projects().items() if v.get("look") and (folder + "/").startswith(p + "/")]
    want, was = max(have, key=len, default=""), t.active()
    if want != was:
        os.makedirs(os.path.dirname(t.ACTIVE), exist_ok=True)
        t.write(t.ACTIVE, want + "\n")
        t.apply(save_setting)
        background()

def own_look(folder, on):
    """Give a project a look of its own: to begin with, the one you see now. Or take it away."""
    t = themes()
    s = t.effective(settings())
    t.save_project(folder, look={k: str(t.glow_of(s)) if k == "glow" else s.get(k, {"theme": "steel", "theme-mode": "dark", "wallpaper": "normal"}.get(k, "-")) for k in t.KEPT} if on else None)
    in_project(folder)
    t.apply(save_setting)
    background()

TRIAL = HOME + "/.cache/leet-blocks/trial.json"          # the look from before the trial that is going on
def end_trial():
    """Everything as it was before the trial."""
    import json
    t = themes()
    with contextlib.suppress(OSError, ValueError, KeyError):
        d = json.load(open(TRIAL))
        os.unlink(TRIAL)
        if d["folder"]:
            t.save_project(d["folder"], look=d["look"])
        save_settings({**d["before"], "trying": None})
    if settings().get("trying"):
        save_setting("trying", None)

def try_look(want, seconds):
    """See a theme for a while; then everything is as it was, unless you kept it."""
    import json
    t = themes()
    if settings().get("trying", "-") != "-":               # a second trial during the first: back to your own look before it
        end_trial()
    folder, before = t.active(), settings()
    os.makedirs(os.path.dirname(TRIAL), exist_ok=True)
    t.write(TRIAL, json.dumps(dict(folder=folder, look=t.projects().get(folder, {}).get("look"), before={k: before.get(k) for k in t.KEPT})))
    mark = f"{time.time():.3f}"
    save_setting("trying", mark)
    theme(want)
    print(f"Look around. In {seconds} seconds it goes back by itself. To keep it:  leet theme {' '.join(want)}", flush=True)
    if os.fork():
        return
    os.setsid()
    null = os.open(os.devnull, os.O_WRONLY); os.dup2(null, 1); os.dup2(null, 2)
    time.sleep(seconds)
    if settings().get("trying") != mark:                   # you chose a theme meanwhile
        os._exit(0)
    end_trial()
    t.apply(save_setting); background()
    os._exit(0)

# ---- fast mode: less to draw and less to wait for. Each part can be left out.
FAST = {  # part: (in words, what it saves, what it sets, on at first?)
    "motion": ("Moving light", "The glow, embers and borders stay, but stand still. Saves the most power.", {"motion": ("on", "off")}, True),
    "shell": ("Quick start", "New terminals open sooner: conda loads when you first use it.", {"quick-shell": ("off", "on")}, True),
    "helper": ("Calmer helper", "The x and the title bar buttons follow the window a little later.", {"helper-speed": ("normal", "slow")}, True),
    "ticker": ("Running line of keys", "The moving line under the usage meter.", {"ticker": ("on", "off")}, True),
    "effects": ("All borders and glow", "No shader at all. The plainest and the lightest.", {"effects": ("on", "off")}, False),
    "saver": ("Maximum saving", "The longest battery life: a plain look, and everything rests until you use it. Also: leet fast max.", {"saver": ("off", "on")}, False),
    "wallpaper": ("Wallpaper", "A plain background.", {"wallpaper": ("normal", "off")}, False),
    "recent": ("Last chats", "The list of chats in a new terminal.", {"recent": ("on", "off")}, False),
    "context": ("Explaining cards", "The cards in Claude, and the small questions that fill them.", {"context": ("on", "off")}, False),
    "names": ("Names on tabs", "The project and its coloured dot.", {"tab-names": ("on", "off")}, False),
    "snapshots": ("Remembering files", "Without it you cannot undo what an AI changed.", {"snapshots": ("on", "off")}, False),
}
def fast_parts(s):
    return [p for p in s.get("fast-parts", ",".join(p for p, x in FAST.items() if x[3])).split(",") if p in FAST]

LOW = 20                                                    # percent: under this, fast mode turns on by itself
def battery():
    """(running on the battery?, percent or None if there is no battery)"""
    if os.environ.get("LEET_BATTERY"):                     # for tests: "battery 15" or "power 80"
        how, pct = os.environ["LEET_BATTERY"].split()
        return how == "battery", int(pct)
    with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError):
        if sys.platform == "darwin":
            said = subprocess.run(["/usr/bin/pmset", "-g", "batt"], capture_output=True, text=True, timeout=5).stdout
            pct = re.search(r"InternalBattery.*?(\d+)%", said)
            return bool(pct) and "'Battery Power'" in said, int(pct[1]) if pct else None
        for p in glob.glob("/sys/class/power_supply/BAT*"):
            return open(p + "/status").read().strip() == "Discharging", int(open(p + "/capacity").read())
    return False, None

def fast(want="", ask=""):
    """leet fast [on|off|battery|low|never]  |  leet fast PART: leave a part out, or take it in.
    By itself: battery = whenever unplugged, off or low = only under 20%, never = not even then.
    leet fast max [battery|low]: the same, saving as much as possible; leet fast normal goes back.
    leet fast ask on|off: the window that asks when you unplug."""
    s = settings()
    mode, active, parts = s.get("fast", "off"), s.get("fast-now", "off") == "on", fast_parts(s)
    new = list(parts)
    if want == "ask":
        if ask not in ("on", "off"):
            sys.exit("leet: say leet fast ask on, or leet fast ask off")
        save_setting("fast-ask", ask)
        return "The question when you unplug: " + ask
    if want in ("on", "off", "low", "battery", "never"):
        mode = "off" if want == "low" else want
    elif want in ("max", "normal"):
        new = [p for p in FAST if p in parts and p != "saver" or p == "saver" and want == "max"]
        if want == "max":
            if ask not in ("", "on", "battery", "low"):
                sys.exit("leet: say leet fast max, leet fast max battery or leet fast max low")
            mode = {"": "on", "low": "off"}.get(ask, ask)
    elif want in FAST:
        new = [p for p in FAST if (p in parts) != (p == want)]
    elif want not in ("", "again"):
        sys.exit("leet: fast can be on, off, battery, low or never, or one of its parts: " + ", ".join(FAST))
    unplugged, pct = battery()
    low = unplugged and pct is not None and pct < LOW
    now = mode == "on" or mode != "never" and low or mode == "battery" and unplugged
    change = {"fast": mode, **({"fast-auto": mode} if mode != "on" else {}), **({"fast-ask": "off"} if ask == "noask" else {}), "fast-now": "on" if now else "off", "fast-parts": ",".join(new) or "none"}
    if active and (not now or new != parts):               # give back what it changed, but not what you changed since
        for p in parts:
            for key, (first, quick) in FAST[p][2].items():
                if s.get(key, first) == quick:
                    change[key] = s.get("was-" + key, first)
    if now and (not active or new != parts):
        for p in new:
            for key, (first, quick) in FAST[p][2].items():
                change["was-" + key] = change.get(key, s.get(key, first))
                change[key] = quick
    if any(s.get(k) != v for k, v in change.items()):
        save_settings(change)
        if any(s.get(k) != change[k] for k in ("motion", "effects", "wallpaper", "saver") if k in change):
            themes().apply(save_setting)
            background()
    if mode == "off" and low:
        return f"Fast mode: on, the battery is under {LOW}%. To stop that: leet fast never"
    return "Fast mode: " + {"on": "on", "off": f"off, until the battery is under {LOW}%", "never": "off, also when the battery is low",
                            "battery": "on battery only" + (", so on now" if now else ", so off now")}[mode]

def glow(way):
    """The text box's effect: brighter, dimmer, as it was, or so many percent. Without a word: how strong it is."""
    now = themes().glow_of(themes().effective(settings()))
    if way and way not in ("up", "down", "reset") and not re.fullmatch(r"\d{1,3}%?", way):
        sys.exit(f"leet: glow doesn't know “{way}”. Say up, down, reset, or a number from 0 to 130")
    if way:
        now = 100 if way == "reset" else max(0, min(130, now + (15 if way == "up" else -15) if way in ("up", "down") else int(way.rstrip("%"))))
        save_look("glow", str(now))
        themes().apply(save_setting)
    return (f"Text box effect: {now} %" if now else "Text box effect: off") + ("" if way else "\nChange it:  leet glow up | down | reset | 0 to 130")

def only(kind):
    """These wallpapers only; the same again: the ones you had."""
    s = themes().effective(settings())
    if chosen_kinds(s) != [kind] and kind not in here_kinds():
        sys.exit(no_kind(kind))
    if chosen_kinds(s) == [kind]:
        save_look("pictures", s.get("pictures-before", "-")); says = "Wallpapers: as before"
    else:
        save_look("pictures-before", s.get("pictures", "-")); save_look("pictures", kind); says = f"Wallpapers: {kind} only"
    save_look("pin", "-")
    background()
    return says

def tidy_name(words):
    """The name a look is kept under: my-look for "My Look"."""
    return re.sub(r"[^\w-]+", "-", " ".join(words)).strip("-").lower()

def known(want, s):
    """Stop before anything changes if one of these words is no theme and no look you saved."""
    t = themes()
    if s.get("saved-" + tidy_name(want), "-") == "-":
        wrong = next((w for w in want if w not in t.MODES and w not in ("dark", "light", "auto", "again")), None)
        if wrong is not None:
            sys.exit(f"leet: there is no theme “{wrong}”. The themes are " + ", ".join(t.MODES) + "; add dark, light or auto")

def theme(want):
    """leet theme [pixel|clean|leet|steel] [dark|light|auto]; "again" works it out anew, as when the Mac turns dark."""
    t = themes()
    s = t.effective(settings())
    if want[:1] == ["try"]:
        seconds = int(want[-1]) if want[-1].isdigit() else 60
        names = [w for w in want[1:] if not w.isdigit()]
        names = names or [list(t.MODES)[(list(t.MODES).index(t.now().split("-")[0]) + 1) % len(t.MODES)]]      # none said: the next one
        known(names, s)
        return try_look(names, seconds)
    if want and want != ["again"] and settings().get("trying", "-") != "-" and sys._getframe(1).f_code.co_name != "try_look":
        save_setting("trying", "-")                         # kept, or something else was chosen
    saved = {k[6:]: v.split() for k, v in s.items() if k.startswith("saved-") and v != "-"}
    if want[:1] in (["save"], ["forget"]):
        name = tidy_name(want[1:])
        if want[0] == "save" and not name:                  # no name given: my-look-1, my-look-2 ...
            name = next(f"my-look-{i}" for i in range(1, 999) if f"my-look-{i}" not in saved)
        if want[0] == "save" and (name in t.MODES or name in ("dark", "light", "auto", "again", "save", "forget", "try")):
            sys.exit(f"leet: {name} is a word of leet theme itself. Choose another name for it")
        if want[0] == "forget":
            if name not in saved:
                sys.exit(f"leet: nothing is saved as {name}" if name else "leet: say which one:  leet theme forget NAME")
            save_setting("saved-" + name, "-")
            return print(f"{name} is no longer saved.")
        save_setting("saved-" + name, " ".join((s.get("theme", "steel"), s.get("theme-mode", "dark"), s.get("wallpaper", "normal"), background())))
        return print(f"Saved the theme, light or dark, and this wallpaper as {name}. Go back to it with:  leet theme {name}")
    known(want, s)
    if want and tidy_name(want) in saved:
        for k, v in zip(("theme", "theme-mode", "wallpaper", "pin"), saved[tidy_name(want)]):
            save_look(k, v)
        want = ["again"]
    for w in want:
        if w != "again" and s.get("pin", "-") != "-":
            save_look("pin", "-")                           # another theme: its own pictures, changing as usual
        if w in t.MODES:
            save_look("theme", w)
        elif w in ("dark", "light", "auto"):
            save_look("theme-mode", w)
    if want:
        t.apply(save_setting)
        background()
    s = t.effective(settings())
    name, mode = s.get("theme", "steel"), s.get("theme-mode", "dark")
    print(f"Theme: {name}, {mode}" + (" (leet is always dark)" if name == "leet" and mode != "dark" else "") + ("" if want else "\nChange it:   leet theme pixel | clean | leet | steel     and:  leet theme dark | light | auto\nKeep it:     leet theme save NAME, later: leet theme NAME, or: leet theme forget NAME" + ("\nSaved:       " + ", ".join(sorted(saved)) if saved else "")))

CHANGES = {"5": "5 minutes", "15": "15 minutes", "30": "half hour", "60": "hour", "120": "2 hours", "180": "3 hours", "1440": "day"}
def change_minutes(s):
    """How long a wallpaper stays. Which one comes next is random, and none returns before all were shown."""
    try:
        return max(1, int(s.get("wallpaper-every", "120")))
    except ValueError:
        return 120

IN_WINDOWS = []                                            # [(the picture, its strength), does Windows Terminal have it?]
def unseen(what="wallpaper"):
    """What to add when this terminal can't show what was chosen."""
    if themes().shown():
        return ""
    if what == "wallpaper":
        if not IN_WINDOWS:
            background()
        if IN_WINDOWS[1:] == [True]:
            return "\nWindows Terminal shows it once you close all its windows and open it again."
        return "\nThis terminal can't show wallpapers. Your choice is kept for Ghostty, which can."
    return "\nThis terminal can't show effects round the text box. Your choice is kept for Ghostty, which can."

def background(skip=0):
    """Choose the picture for this moment. Every caller works out the same one
    from the clock, so only how many were skipped needs remembering."""
    try:
        old = open(BG_NOW).read()
    except FileNotFoundError:
        old = ""
    if settings().get("saver") == "on" and old and not skip and sys.platform == "darwin":
        new = re.sub(r"\A(\S+) \S+", r"\1 0.00", old)       # the same picture, unseen, until maximum saving ends
        if new != old:
            with open(BG_NOW + ".new", "w") as f:
                f.write(new)
            os.replace(BG_NOW + ".new", BG_NOW)
        return old.split()[0]
    L, rows = themed(), pictures()
    s = L["s"]
    m = re.search(r"^skipped (-?\d+)", old, re.M)
    skipped = (int(m[1]) if m else 0) + skip
    name, strength = rows[shuffled(int(time.time() // (60 * change_minutes(s))) + skipped, len(rows))]
    while skip and len(rows) > 1 and old.split()[:1] == [name]:      # asked for another one: never the one you see
        skipped += 1 if skip > 0 else -1
        name, strength = rows[shuffled(int(time.time() // (60 * change_minutes(s))) + skipped, len(rows))]
    pin = s.get("pin", "-")                       # a saved look keeps its picture, until the next one is asked for
    if skip and pin != "-":
        save_look("pin", "-")
    elif pin != "-" and os.path.exists(BG_DIR + pin):
        name, strength = pin, dict(rows).get(pin, strength)
    k = 0 if s.get("reading") == "on" or s.get("saver") == "on" else STRENGTH.get(s.get("wallpaper", "normal"), 1)
    k *= L["k"]
    if k != 1:
        strength = f"{min(.5, float(strength) * k):.2f}"
    new = f"{name} {strength}\nskipped {skipped}\nbase {L['base']}\n"
    if new != old:
        with open(BG_NOW + ".new", "w") as f:
            f.write(new)
        os.replace(BG_NOW + ".new", BG_NOW)
    if sys.platform == "linux":                           # Ghostty itself shows it, and the text box
        sys.path.insert(0, HOME + "/.config/ghostty")
        import shader_now
        t = themes()
        now = t.effective(settings())
        look = t.choose(now)
        calm = now.get("reading", "off") == "on" or now.get("effects", "on") == "off" or now.get("saver") == "on"
        moves = now.get("motion", "on") != "off" and not calm
        picture = BG_DIR + f"shader/{name[:-4]}.glsl" if moves else ""    # moves the picture; see animate.py
        shader = shader_now.make(picture, {**t.dressed(now, look)[0]["shader"], **t.embers(now, look), "FX": t.fx.code(t.chosen(now) or ["fire"]), **({"EMBERS": "0.0"} if calm else {})})
        if t.write(HOME + "/.config/ghostty/background.conf", f"# Written by leet.\nbackground-image = {BG_DIR}{name}\n"
                   f"background-image-opacity = {strength}\nbackground-image-fit = cover\n"
                   f"custom-shader = {shader}\ncustom-shader-animation = {str(moves).lower()}\n") and shutil.which("pkill") and not os.environ.get("LEET_CHECKING"):
            subprocess.run(["pkill", "-USR2", "-x", "ghostty"])
        if not t.shown() and IN_WINDOWS[:1] != [(name, strength)]:
            IN_WINDOWS[:] = [(name, strength), False]
            with contextlib.suppress(Exception):           # Windows Terminal has a place for a picture of its own
                import windows
                IN_WINDOWS[1] = bool(windows.put(BG_DIR + name, float(strength)))
    if sys.platform == "darwin" and ("auto" in (s.get("textbox", "auto"), s.get("scheme", "auto")) or s.get("textbox-effect", "auto") not in ("none", "off")):
        with contextlib.suppress(Exception):               # the text box takes on its colours
            themes().apply(save_setting)
    return name
