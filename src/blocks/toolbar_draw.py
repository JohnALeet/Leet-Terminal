"""The steel, styled and glass buttons. All colours, sizes and times come from the bar."""
import math
from typing import NamedTuple

FRAME = ((110, 214, 88), (64, 224, 190), (92, 150, 255), (190, 120, 255), (64, 224, 190))

def mix(a, b, k):
    k = max(0, min(1, k))
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))

class Button(NamedTuple):
    """One button as it is now: what it says, where it stands and what the mouse does to it."""
    name: str
    icon: str
    calls: int
    index: int
    wide: int
    pitch: int
    left: int
    lit: bool
    down: bool
    lifted: bool

    def cursor(self, y):
        return f"\x1b[{1 + self.index * self.pitch + y};{self.left}H"

    def words(self):
        badge = f" {self.calls}" if self.calls else ""
        if self.pitch > 3:
            return self.icon + badge, self.name
        return (f"{self.icon} {self.name}{badge}",)

def steel(name, calls, wide, p, lit, lifted, nav, colour, corners):
    """A faint plate with opposite corners cut off to catch the light."""
    ink = (240, 190, 90) if lifted or calls else (245, 247, 250) if lit else (120, 130, 140) if nav else (178, 188, 196)
    line = "38;2;%d;%d;%d" % colour
    cut = "38;2;240;190;90" if lifted else "38;2;245;247;250" if lit else "38;2;120;140;155"
    room = max(1, wide - 4)
    text = (name + (f"  {calls}" if calls else ""))[:room]
    word = f"\x1b[0;{'1;' if lit else ''}38;2;{ink[0]};{ink[1]};{ink[2]}m{text:<{room}}"
    middle = f"\x1b[0;{line}m│ {word}\x1b[0;{line}m │"
    if p < 3:
        return [middle] + [" " * wide] * (p - 1)
    flat = "─" * (wide - 2)
    a, b = corners
    return [f"\x1b[0;{line}m╭{flat}\x1b[{cut}m{a}", middle, f"\x1b[0;{cut}m{b}\x1b[{line}m{flat}╯"] + [" " * wide] * (p - 3)

def styled(b, style, now):
    import widgets
    lines = widgets.button(style, b.index, b.words(), b.wide, b.pitch, now % 100000, b.lit, b.down, bool(b.calls), b.lifted)
    return "".join(b.cursor(y) + line for y, line in enumerate(lines))

def tile(b, x, quick):
    if b.lifted:
        return mix((120, 82, 18), (240, 190, 90), math.exp(-((x - quick) / 2.6) ** 2) * 0.4)
    if not b.lit:
        return mix((22, 29, 26), (30, 40, 36), x / b.wide)
    k = math.exp(-((x - quick) / 2.6) ** 2) * 0.5
    return mix((40, 92, 40) if b.down else (34, 84, 44), (170, 240, 140), k + 0.12 * (1 - x / b.wide))

def rim(b, x, y, now, ring, nav):
    around = 2 * (b.wide + b.pitch) - 4
    if y == 0:
        place = x
    elif x == b.wide - 1:
        place = b.wide - 1 + y
    elif y == b.pitch - 1:
        place = 2 * b.wide + b.pitch - 3 - x
    else:
        place = around - y
    if b.lifted:
        base = mix((255, 176, 46), (255, 232, 150), 0.5 + 0.5 * math.sin(6.2832 * place / around + now * 5))
    else:
        turn = (place / around + now * 0.05 + b.index * 0.09) % 1 * len(ring)
        base = mix(ring[int(turn)], ring[(int(turn) + 1) % len(ring)], turn % 1)
        base = mix((16, 22, 20), base, 1 if b.lit else 0.35 if nav else 0.6)
    behind = ((now * (1.1 if b.lit else 0.28) + b.index * 0.37) % 1 * around - place) % around
    return "%d;%d;%d" % mix(base, (240, 255, 235), 0.95 * math.exp(-behind / (3.5 if b.lit else 2.2)))

def glass(b, now, light, ring, nav):
    framed = b.pitch > 2
    quick = (now * 20) % (b.wide + 16) - 4
    side = "┃" if b.lit or b.lifted else "│"
    out = []
    if framed:
        edge = "┏━┓┗━┛" if b.down else "╭━╮╰━╯" if b.lit or b.lifted else "╭─╮╰─╯"
        for y in (0, b.pitch - 1):
            left, mid, right = edge[:3] if y == 0 else edge[3:]
            out.append(b.cursor(y) + "\x1b[0m")
            for x in range(b.wide):
                ch = left if x == 0 else right if x == b.wide - 1 else mid
                out.append(f"\x1b[38;2;{rim(b, x, y, now, ring, nav)}m{ch}")
    for k, text in enumerate(b.words()):
        y = framed + k
        start = (b.wide - len(text)) // 2 if framed else 0
        out.append(b.cursor(y) + "\x1b[0m")
        for x in range(b.wide):
            if framed and x in (0, b.wide - 1):
                out.append(f"\x1b[0;38;2;{rim(b, x, 1 + k, now, ring, nav)}m{side}")
                continue
            ch = text[x - start] if 0 <= x - start < len(text) else " "
            if framed or b.lit or b.lifted:
                out.append("\x1b[48;2;%d;%d;%dm" % tile(b, x, quick))
            if ch != " ":
                ink = (255, 250, 235) if b.lifted else (245, 255, 240) if b.lit else (110, 214, 88) if k == 0 and x == start else (196, 212, 194)
                d = x + (b.index * b.pitch + y) * 1.0
                glow = math.exp(-((d - light) / 2.4) ** 2)
                out.append("\x1b[1;38;2;%d;%d;%dm" % mix((255, 190, 60) if b.calls else ink, (255, 255, 225), glow))
            out.append(ch)
        out.append("\x1b[0m")
    return "".join(out)
