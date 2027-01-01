"""Markdown in a note, as it is read or written."""
import re
from ui import width, GREEN, TEXT, DIM, BOLD, AMBER, BLUE, TILE

LINE = "38;2;48;60;50"
CHECK = re.compile(r"(\s*[-*+] )\[([ xX])\] ?(.*)")

def spans(text, style=TEXT):
    """[(words, style)] for bold, italic, code and links."""
    out, at = [], 0
    for m in re.finditer(r"`([^`]+)`|\*\*(.+?)\*\*|__(.+?)__|~~(.+?)~~|(?<![\w*])\*([^\s*](?:[^*]*[^\s*])?)\*(?![\w*])|(?<!\w)_([^_\s](?:[^_]*[^_\s])?)_(?!\w)|\[([^\]]+)\]\(([^)\s]+)\)|https?://[^\s)>]+", text):
        if m.start() > at:
            out.append((text[at:m.start()], style))
        code, b1, b2, gone, i1, i2, label, url = m.groups()
        if code: out.append((code, f"{AMBER};{TILE}"))
        elif b1 or b2: out += spans(b1 or b2, "1;" + BOLD)
        elif gone: out.append((gone, "9;" + DIM))
        elif i1 or i2: out += spans(i1 or i2, "3;" + style)
        elif label: out += [(label, "4;" + BLUE), (f" ({url})", DIM)] if label != url else [(url, "4;" + BLUE)]
        else: out.append((m[0], "4;" + BLUE))
        at = m.end()
    return out + ([(text[at:], style)] if at < len(text) else [])

def flow(parts, room, first="", rest="", mark=GREEN):
    """Wrap styled words to the room there is. Each line is [(words, style)]."""
    lines, line, used = [], [(first, mark)], width(first)
    empty = True
    for text, style in parts:
        for word in re.findall(r"\s+|[^\s]+", text):
            while word:
                if used + width(word) <= room:
                    if not (empty and word.isspace() and lines):
                        line.append((word, style)); used += width(word); empty = empty and word.isspace()
                    word = ""
                elif word.isspace():
                    word = ""
                    lines.append(line); line, used, empty = [(rest, mark)], width(rest), True
                elif not empty:
                    lines.append(line); line, used, empty = [(rest, mark)], width(rest), True
                else:                                      # longer than a whole line
                    k = 1
                    while k < len(word) and used + width(word[:k + 1]) <= room:
                        k += 1
                    line.append((word[:k], style)); word = word[k:]
                    lines.append(line); line, used, empty = [(rest, mark)], width(rest), True
    return lines + [line]

def render(body, room):
    """[(line, number of the source line if it is a checkbox, number of the source line)]"""
    out, code, src = [], False, []
    for n, l in enumerate(body.split("\n")):
        src += [n - 1] * (len(out) - len(src))
        l = l.replace("\t", "    ").rstrip()
        if re.match(r"\s*(```|~~~)", l):
            code = not code
            continue
        if code:
            out += [([("  ", ""), (part + " " * max(0, room - 2 - width(part)), f"{AMBER};{TILE}")], None)
                    for part in [l[i:i + max(1, room - 2)] for i in range(0, len(l) or 1, max(1, room - 2))]]
            continue
        h, c = re.match(r"(#{1,6})\s+(.*)", l), CHECK.match(l)
        b, q = re.match(r"(\s*)([-*+]|\d+[.)])\s+(.*)", l), re.match(r"\s*>\s?(.*)", l)
        if h:
            if out and any(s.strip() for s, _ in out[-1][0]):
                out.append(([], None))
            out += [(x, None) for x in flow(spans(h[2], "1;" + (GREEN if len(h[1]) < 3 else BOLD)), room)]
        elif re.match(r"\s*([-*_])\s*(\1\s*){2,}$", l):
            out.append(([("─" * room, LINE)], None))
        elif c:
            pad, on = " " * min(8, len(c[1]) - 2), c[2] != " "
            parts = spans(c[3], "9;" + DIM if on else TEXT)
            for x in flow(parts, room, pad + ("■ " if on else "□ "), pad + "  ", DIM if on else GREEN):
                out.append((x, n))
        elif b:
            pad = " " * min(12, len(b[1])) + ("• " if b[2] in "-*+" else b[2] + " ")
            out += [(x, None) for x in flow(spans(b[3]), room, pad, " " * width(pad))]
        elif q:
            out += [(x, None) for x in flow(spans(q[1], "3;" + TEXT), room, "▌ ", "▌ ")]
        else:
            out += [(x, None) for x in flow(spans(l), room)]
    src += [body.count("\n")] * (len(out) - len(src))
    return [(l, box, n) for (l, box), n in zip(out, src)]

def styles(l):
    """The style of each letter of a line while it is being written: marks are dim, words look finished."""
    h, c = re.match(r"#{1,6} ", l), CHECK.match(l)
    out = ["1;" + (GREEN if h and h.end() < 4 else BOLD) if h else "9;" + DIM if c and c[2] != " " else TEXT] * len(l)
    m = h or re.match(r"\s*([-*+] \[[ xX]\]|[-*+]|\d+[.)]|>)(?= |$)", l)
    if m:
        out[:m.end()] = [DIM if h or c and c[2] != " " else GREEN] * m.end()
    for m in re.finditer(r"`[^`]+`|\*\*.+?\*\*|https?://[^\s)>]+", l):
        a, b = m.span()
        k = 2 if m[0][0] == "*" else 1 if m[0][0] == "`" else 0
        out[a:b] = [DIM] * k + [AMBER if k == 1 else "1;" + BOLD if k else "4;" + BLUE] * (b - a - 2 * k) + [DIM] * k
    return out
