"""leet settings."""
import os, sys
from attach import WSL
from page import Page
from programs import BIN
from ui import width, cut, GREEN, TEXT, DIM, BOLD, AMBER

class Settings(Page):
    title, all_, effects_ = "Settings", False, False
    MAIN = ("Text box theme", "Theme", "The bar's buttons", "Light or dark", "Fast mode", "Tell me when", "A new wallpaper", "Colour scheme", "What moves", "Kinds of wallpaper", "Wallpaper strength", "Wallpaper", "How many chats", "Menus", "Helper AI", "Web browser")

    def load(self):
        import importlib.machinery, importlib.util
        l = importlib.machinery.SourceFileLoader("wave_settings", BIN + "leet")
        m = importlib.util.module_from_spec(importlib.util.spec_from_loader("wave_settings", l))
        sys.dont_write_bytecode = True
        l.exec_module(m)
        self.leet = m

    def lines(self, w):
        import notes
        W, s, rows = self.leet, self.leet.settings(), []
        full = s.get("menu", "simple") == "full" or self.all_
        drawn = getattr(W.themes(), "shown", lambda: True)()     # does this terminal draw wallpapers and effects?
        pictures = drawn or WSL and os.path.exists(os.path.dirname(os.path.abspath(__file__)) + "/windows.py")
        unseen = (() if drawn else ("The text box's shape", "What moves")) + (() if pictures else ("A new wallpaper", "Kinds of wallpaper", "Wallpaper"))
        if unseen:
            import textwrap
            rows += [([(l, AMBER)], None) for l in textwrap.wrap("This terminal can't draw " + ("text box effects" if pictures else "wallpapers or text box effects") + ", so those choices are left out. Ghostty can.", w)] + [([], None)]
        def group(name, about, choices):
            from ui import local
            if name.startswith(unseen):
                return
            name, about = local(name), local(about)
            if not full and not name.startswith(self.MAIN):    # simple mode: the rest is one click away
                return
            rows.append(([(name, "1;" + BOLD)], None))
            rows.append(([(cut(about, w), DIM)], None))
            line, used = [], 0
            for label, action, on in choices:
                if used and used + width(label) + 5 > w:
                    rows.append((line, None))
                    line, used = [], 0
                line.append((("● " if on else "") + label, GREEN if on else TEXT, action))
                used += width(label) + 3 + 2 * on
            rows.extend([(line, None), ([], None)])
        group("Menus", "Simple: the main tools and settings, the rest one click away. Full: everything at once.", [(n.capitalize(), ("menu", n), n == s.get("menu", "simple")) for n in ("simple", "full")])
        have, now = [b for b in W.IN_BLOCK + W.OWN_WINDOW if os.path.isdir(f"/Applications/{b}.app")], s.get("browser", "Google Chrome")
        have and group("Web browser", "Shows pages inside a block." if now in W.IN_BLOCK else "Opens its own window. Chrome, Brave, Edge and Chromium can show pages in a block.", [(b, ("browser", b), b == now) for b in have])
        on = s.get("start", "on")
        group("Widget bar in every new window", "Takes effect in the next window or tab.", [("On", ("start", "on"), on == "on"), ("Off", ("start", "off"), on != "on")])
        if sys.platform == "darwin":
            t, b = s.get("tabs", "on"), s.get("tab-buttons", "on")
            group("Tabs: right-click a tab for a menu", "Turns the widget bar on or off, opens or renames a tab. Option with the click: Ghostty's own menu.", [("On", ("tabs", "on"), t == "on"), ("Off", ("tabs", "off"), t != "on")])
            group("Buttons on the title bar", "+ opens a tab, the other one shows or hides the widget bar.", [("On", ("tab-buttons", "on"), b == "on" and t == "on"), ("Off", ("tab-buttons", "off"), b != "on" or t != "on")])
        th, tm = s.get("theme", "steel"), s.get("theme-mode", "dark")
        group("Theme", "Pixel: pixel art. Clean: calm. Leet: falling code. Steel: minimal, steel gray, quiet.", [(n.capitalize(), ("theme", n), n == th) for n in ("pixel", "clean", "leet", "steel")])
        folder = W.themes().active()
        if folder:
            rows.insert(-1, ([(f"You are in {os.path.basename(folder)}, which has its own look: changes here count only for it.", AMBER)], None))
        s = {**s, **{k: v for k, v in W.themes().effective(s).items() if k in W.themes().KEPT}}
        group("Light or dark", "Auto follows the Mac. Leet is always dark.", [(n.capitalize(), ("theme", n), n == tm) for n in ("dark", "light", "auto")])
        mine = sorted(k[6:] for k, v in s.items() if k.startswith("saved-") and v != "-")
        group("Your saved looks", "Keeps the theme, light or dark, and the wallpaper you see now.", [("+ Save what I have now", ("theme", "save"), False)] + [(n, ("theme", n), False) for n in mine] + [(f"× {n}", ("theme", "forget", n), False) for n in mine])
        group("Try a look for a minute", "It goes back by itself, unless you choose it in that time.", [(n, ("theme", "try", n), False) for n in mine + ["steel", "clean", "leet", "pixel"]])
        fm, parts = s.get("fast", "off"), W.fast_parts(s)
        group("Fast mode (Cmd Option S)", "Quicker, and easier on the battery. It turns on by itself under 20% battery, or whenever you unplug, or never.", [(n, ("fast", v), v == fm) for n, v in (("On", "on"), ("When battery is low", "off"), ("When unplugged", "battery"), ("Never", "never"))])
        group("How much it saves", "Most: a plain look, and everything rests until you use it.", [("Normal", ("fast", "normal"), "saver" not in parts), ("Most", ("fast", "saver") if "saver" not in parts else ("fast", "again"), "saver" in parts)])
        ask = s.get("fast-ask", "on")
        group("Ask when I unplug", "A small window that offers fast mode.", [(n, ("fast", "ask", v), v == ask) for n, v in (("On", "on"), ("Off", "off"))])
        group("What fast mode turns down", "Click to choose. ● is turned down while fast mode is on, and comes back afterwards.", [(x[0], ("fast", p), p in parts) for p, x in W.FAST.items()])
        for p, x in W.FAST.items():
            full and rows.insert(-1, ([(cut(f"  {x[0]}: {x[1]}", w), DIM)], None))
        group("Reading mode (Cmd Option R)", "Hides the wallpaper, the borders and the bar.", [("On", ("toggle", "reading", "on"), s.get("reading") == "on"), ("Off", ("toggle", "reading", "off"), s.get("reading") != "on")])
        group("Simple mode: nothing between you and an AI", "For AIs you start from now on. Claude keeps undo, alerts and recovery. Not there: Cmd A for only your words, unsent words back, dropping files on another computer.",
              [("On", ("toggle", "simple", "on"), s.get("simple") == "on"), ("Off", ("toggle", "simple", "off"), s.get("simple") != "on")])
        for key, name, about in (("alerts", "Tell me when an AI needs me", "A Mac notification; click it to go to that chat. Also a number on the agents button. Cmd Shift I goes there."),
                                 ("last-first", "Your last session is always top left", "In the list of a new terminal, before the ones you keep with a star."),
                                 ("tab-names", "Names on tabs", "The project, with a dot: blue is working, orange needs you, green has finished."),
                                 ("snapshots", "Remember files before each prompt", "So you can look at what an AI changed, and undo it. Kept 14 days on this computer only."),
                                 ("review-auto", "Open the review when an AI has changed files", "Otherwise Cmd Shift R opens it."),
                                 ("errors", "Marks on failed and slow commands", "Type why after a failed one and an AI explains it."),
                                 ("ticker", "The running line of keys", "Under the usage meter in Claude, and in the usage block.")):
            v = s.get(key, W.SWITCHES[key][1])
            group(name, about, [("On", (key, "on"), v == "on"), ("Off", (key, "off"), v != "on")])
        import ask
        group("A new wallpaper every…", "In random order; none comes back before you have seen them all. Cmd Option ] shows the next one now, Cmd Option Q keeps the one you see.", [(n, ("wallpaper-every", m), s.get("wallpaper-every", "120") == m) for m, n in W.CHANGES.items()])
        sch = s.get("scheme", "auto")
        group("Colour scheme", "Wallpaper: the cursor, buttons, frames and lines take the colours of each new wallpaper. Theme: always the theme's own.", [("Wallpaper", ("scheme", "auto"), sch == "auto"), ("Theme", ("scheme", "theme"), sch != "auto")])
        fx = s.get("textbox-effect", "auto")
        T = W.themes()
        if T.choose(s).startswith("steel"):
            b, (name_, shape_, _, tone_) = s.get("box-theme", "auto"), T.box(s)
            group("Text box theme (Cmd Option E: the next)", f"Now: {name_}, {T.BOXES[name_][3]}. Auto: what suits the wallpaper.", [(n.capitalize(), ("box-theme", n), n == b) for n in ("auto", *T.BOXES)])
            group("The text box's shape", f"Auto: the theme's own. Now: {shape_}, {T.SHAPES[shape_]}.", [(n.capitalize(), ("box-shape", n), n == s.get("box-shape", "auto")) for n in ("auto", *T.SHAPES)])
        nice, shown = lambda n: n.replace("-", " ").capitalize(), ", ".join(W.themes().chosen(s)).replace("-", " ") or "nothing"
        group("What moves in the text box (Cmd Option E: the next)", f"Auto: what suits the wallpaper, another one in each terminal. Now: {shown}.", [(n, ("textbox-effect", k), k == fx) for n, k in (("Auto", "auto"), ("Surprise me", "surprise"), ("Nothing", "none"))])
        for g, names in W.effects().items():
            if full or fx in names or self.effects_:
                group(f"What moves: {g}", "Choose one for every terminal, or a changing one from this group.", [("Any of these", ("textbox-effect", g.lower().replace(" ", "-")), fx == g.lower().replace(" ", "-"))] + [(nice(n), ("textbox-effect", n), n == fx) for n in names])
        if drawn and not (full or self.effects_):
            rows[-1:] = [([(f"See all {sum(map(len, W.effects().values()))} effects", GREEN, ("effects",))], None), ([], None)]
        box = s.get("textbox", "auto")
        group("The text box's colours", "Auto: the colours of the wallpaper you see.", [(n.capitalize(), ("textbox", n), n == box) for n in W.BOXES[:1] + (W.TONES if T.choose(s).startswith("steel") else ()) + W.BOXES[1:]])
        import widgets
        now_ = widgets.style()
        for what, name, about in (("effect", "The bar's buttons: what moves", "Auto: what suits the wallpaper. Now: " + (", ".join(now_["fills"]) or "nothing") + "."),
                                  ("border", "The bar's buttons: borders", f"Auto: what suits the wallpaper. Now: {now_['border']}."),
                                  ("colour", "The bar's buttons: colours", "Auto: the wallpaper's own colours."),
                                  ("letters", "The bar's buttons: letters", f"Now: {now_['letters']}.")):
            key, every = widgets.WHAT[what]
            v = s.get(key, "auto")
            v = "auto" if v == "-" else v
            few_ = [("Auto", (key, "auto"), v == "auto"), ("Surprise me", (key, "surprise"), v == "surprise")] + ([("Plain", (key, "none"), v == "none")] if what == "effect" else [])
            names_ = list(widgets.FILLS) + (sorted(every) if full or self.effects_ else []) if what == "effect" else sorted(every)
            if what in ("effect", "border", "colour") or full:
                group(name, about, few_ + [(n[0].upper() + n[1:], (key, n), n == v) for n in names_])
        if ask.have():
            who = ask.helper()
            group("Helper AI", "Answers the short questions: why, and Summary. Auto: the AI you are working with.", [("Auto", ("helper", "auto"), s.get("helper", "auto") == "auto")] + [(h[1], ("helper", h[0]), s.get("helper") == h[0]) for h in ask.have()])
        c, ai = s.get("context", "on"), s.get("context-ai", "on")
        group("Explaining cards in Claude", "Point at a prompt, a file or a highlighted word to see what it is. Click it for more.", [("On", ("context", "on"), c == "on"), ("Off", ("context", "off"), c != "on")])
        group("Let a small Claude model write the explanations", "One short question after each answer; it uses a little of your Claude limit. Off: only what your computer can tell.", [("On", ("context-ai", "on"), ai == "on" and c == "on"), ("Off", ("context-ai", "off"), ai != "on" or c != "on")])
        pb = s.get("prompt-buttons", "on")
        group("Buttons under your last prompt in Claude", "Stop, steer, go on, edit or delete it.", [("On", ("prompt-buttons", "on"), pb == "on"), ("Off", ("prompt-buttons", "off"), pb != "on")])
        rec, many = s.get("recent", "on"), s.get("recent-count", "9")
        group("Your last chats in every new terminal", "With any AI, and what each was for. Click one to go back into it; × takes it off the list.", [("On", ("recent", "on"), rec == "on"), ("Off", ("recent", "off"), rec != "on"), ("Bring back the ones I took off", ("unhide",), False)])
        group("How many chats", "Fewer are shown when the window is small.", [(str(n), ("recent-count", str(n)), str(n) == many) for n in range(5, 11)])
        group("Blocks: where they open, how big, and locks", "For example the browser always on the right half, or processes always bottom left.", [("Choose the shape", ("layout",), False)])
        off, all_ = W.hidden(), [n for n, _ in W.WIDGETS + W.MORE if n not in ("more", "back")]
        group("Buttons on the widget bar", "Click to add or remove one. On the bar, drag them to move them; hold one over the terminal to go back a page. (picture shows the next wallpaper.)",
              [(n, ("button", n), n not in off) for n in all_] + [("↺ First order", ("bar", ""), False)])
        there, some = W.kinds(l.split()[0] for l in open(W.BG_DIR + W.themed()["pictures"]) if l.strip() and l[0] != "#"), W.chosen_kinds(s)
        if there:
            group("Kinds of wallpaper in this theme", "Choose one or more. Cmd Option K goes through them.", [("All", ("kind", ""), not some)] + [(k.capitalize(), ("kind", k), k in some) for k in there])
        k = s.get("wallpaper", "normal")
        group("Wallpaper", W.background()[:-4].replace("-", " "), [("‹ Previous", ("skip", -1), False), ("Next ›", ("skip", 1), False)])
        group("Wallpaper strength", "How clearly it shows behind the words.", [(n.capitalize(), ("wallpaper", n), n == k) for n in W.STRENGTH])
        d = notes.default()
        group("Delete new notes by themselves", "Each note's ◷ button changes that one note.", [(("Never" if t == "never" else "After " + t), ("notes", t), t == d) for t in notes.TIMES + ([] if d in notes.TIMES else [d])])
        if not full:
            rows.append(([("Show all settings", GREEN, ("all",))], None))
        return rows

    def do(self, a):
        if a[0] == "all":
            self.all_ = True
        elif a[0] == "effects":
            self.effects_ = True
        elif a[0] == "layout":
            import layout                                  # it is built on this page, so not at the top
            layout.Layout(self.ui).run()
        elif a[0] == "button":
            off = set(self.leet.hidden()) ^ {a[1]}
            self.leet.save_setting("bar-hidden", " ".join(sorted(off)) or "none")
        elif a[0] == "theme":
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                self.leet.theme(list(a[1:]))
        elif a[0] == "toggle":
            if self.leet.settings().get(a[1], "off") != a[2]:
                self.leet.toggle(a[1])
        elif a[0] == "kind":
            on = set(self.leet.chosen_kinds(self.leet.themes().effective(self.leet.settings()))) ^ {a[1]} if a[1] else set()
            self.leet.save_look("pictures", ",".join(k for k in self.leet.KINDS if k in on) or "-")
            self.leet.save_look("pin", "-")
            self.leet.background()
        elif a[0] == "fast":
            self.say(self.leet.fast(*a[1:]))
        elif a[0].startswith("widget-"):
            self.leet.save_look(*a)
        elif a[0] == "box-theme":
            self.leet.set_box(a[1])
        elif a[0] in ("textbox", "textbox-effect", "scheme", "box-shape"):
            self.leet.save_look(*a)
            self.leet.themes().apply(self.leet.save_setting)
        elif a[0] == "wallpaper":
            self.leet.save_look(*a)
            self.leet.background()
        elif a[0] == "unhide":
            import recent
            recent.hide("")
            self.say("They are back in the next new terminal.")
        elif a[0] == "skip":
            self.leet.background(a[1])
        elif a[0] == "notes":
            import notes
            notes.set_default(a[1])
            notes.sync_soon()
        else:
            self.leet.save_setting(*a)
