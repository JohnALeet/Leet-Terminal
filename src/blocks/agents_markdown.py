"""Render an agent's Markdown answer as styled rows with link actions."""
import re
from ui import cut, width, BLUE, BOLD, DIM, GREEN, TEXT

CODE, CODE_BACK = "38;2;200;222;190", "48;2;24;30;27"
INLINE = re.compile(r"(`+)(.+?)\1|\*\*(.+?)\*\*|__(.+?)__|(?<![\w*])\*(?!\s)([^*\n]+?)\*(?![\w*])"
                    r"|!?\[([^\]]*)\]\(([^)\s]+)[^)]*\)|(https?://[^\s)>\]]+)")
FENCE = re.compile(r"\s*(`{3,}|~{3,})\s*(\w*)")
TABLE_RULE = re.compile(r"\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-+:?\s*)*\|?\s*")
BLOCK_START = re.compile(r"\s*([-*+]\s|\d{1,3}[.)]\s|#{1,6}\s|>|`{3}|~{3}|\|)")

def spans(text, style=TEXT):
    """Split inline markup into (words, style, link) spans."""
    parts, at = [], 0
    for match in INLINE.finditer(text):
        parts.append((text[at:match.start()], style, None))
        at = match.end()
        if match[2]:
            parts.append((match[2], CODE + ";" + CODE_BACK, None))
        elif match[3] or match[4]:
            nested = spans(match[3] or match[4], BOLD if style == TEXT else style)
            parts.extend((s, colour if colour.startswith("1;") else "1;" + colour, link) for s, colour, link in nested)
        elif match[5]:
            parts.extend((s, "3;" + colour, link) for s, colour, link in spans(match[5], style))
        else:
            url = match[7] or match[8]
            parts.append((match[6] or url, "4;" + BLUE, url))
    parts.append((text[at:], style, None))
    return [part for part in parts if part[0]]

def wrap(parts, w):
    """Wrap styled words without cutting them off; keep the first link on each row."""
    rows, row, used, link, w = [], [], 0, None, max(4, w)
    for text, style, url in parts:
        for word in re.findall(r"\s+|\S+", text):
            if word.isspace():
                if not used:
                    continue
                word = " "
            while word:
                size = width(word)
                if used + size <= w:
                    row.append((word, style)); used += size; link = link or url
                    break
                if word == " " or used and (size <= w or used > w * 2 // 3):
                    rows.append((row, link)); row, used, link = [], 0, None
                    if word == " ":
                        break
                    continue
                n = 0
                while n < len(word) and used + width(word[:n + 1]) <= w:
                    n += 1
                n = max(1, n)
                row.append((word[:n], style)); word = word[n:]
                rows.append((row, link or url)); row, used, link = [], 0, None
    return rows + [(row, link)] if row or not rows else rows

def flow(parts, w, lead=(), hang=None):
    """Put a marker on the first row and indent the rest to match."""
    if hang is None:
        hang = [(" " * sum(width(s) for s, _ in lead), "")]
    return [(list(lead if i == 0 else hang) + row, ("link", link) if link else None) for i, (row, link) in enumerate(wrap(parts, w))]

def space(out):
    if out and out[-1][0]:
        out.append(([], None))

def fenced_code(out, lines, i, w, opening):
    space(out)
    out.append(([(cut(" " + opening[2], w).ljust(w), DIM + ";" + CODE_BACK)], None))
    while i < len(lines):
        line = lines[i]; i += 1
        fence = FENCE.match(line)
        if fence and fence[1][0] == opening[1][0]:
            out.append(([(" " * w, CODE_BACK)], None)); space(out)
            break
        rest = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", line)
        while True:                                        # keep the code's spaces, even on a blank line
            n = len(rest)
            while n > 0 and width(rest[:n]) > w - 2:
                n -= 1
            n = max(n, 1)
            piece, rest = rest[:n], rest[n:]
            out.append(([(" " + piece + " " * max(0, w - 1 - width(piece)), CODE + ";" + CODE_BACK)], None))
            if not rest:
                break
            if w > 12:
                rest = "  " + rest
    return i

def cells(line):
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", re.sub(r"^\s*\||\|\s*$", "", line))]

def columns(out, rows, sizes):
    for index, cells_ in enumerate(rows):
        style = "1;" + GREEN if index == 0 else TEXT
        wrapped = [wrap(spans(cell, style), size) for cell, size in zip(cells_, sizes)]
        for y in range(max(map(len, wrapped))):
            parts, link = [], None
            for k, column in enumerate(wrapped):
                row, url = column[y] if y < len(column) else ([], None)
                link = link or url
                parts.extend(row)
                parts.append((" " * (sizes[k] - sum(width(s) for s, _ in row)), ""))
                if k < len(sizes) - 1:
                    parts.append((" │ ", DIM))
            out.append((parts, ("link", link) if link else None))
        if index < len(rows) - 1:
            out.append(([("─┼─".join("─" * size for size in sizes), DIM if index == 0 else "38;2;58;68;60")], None))

def table(out, lines, i, w):
    head = cells(lines[i])
    rows, count, i = [head], len(head), i + 2
    while i < len(lines) and "|" in lines[i]:
        rows.append((cells(lines[i]) + [""] * count)[:count]); i += 1
    sizes = [max(3, max(sum(width(s) for s, _, _ in spans(cell)) for cell in column)) for column in zip(*rows)]
    room = w - 3 * (count - 1)
    space(out)
    if room >= 9 * count or sum(sizes) <= room:
        while sum(sizes) > room:
            sizes[sizes.index(max(sizes))] -= 1
        columns(out, rows, sizes)
    else:                                                  # too narrow for columns: repeat each cell's label
        for row in rows[1:]:
            for label, cell in zip(head, row):
                if cell:
                    out.extend(flow([(label + ": ", "1;" + GREEN, None)] + spans(cell), w))
            space(out)
    space(out)
    return i

def heading(out, match, w):
    major = len(match[1]) < 3
    space(out)
    out.extend(flow(spans(match[2], "1;" + (GREEN if major else BOLD)), w))
    if major:
        out.append(([("─" * min(w, max(8, width(match[2]))), DIM)], None))

def rule(out, w):
    space(out); out.append(([("─" * w, DIM)], None)); space(out)

def list_item(match, w):
    indent = min(len(match[1]) // 2, 4) * 2
    sign = match[2] if match[2][0].isdigit() else "•" if indent == 0 else "◦"
    rest = match[3]
    box = re.match(r"\[([ xX])\]\s+(.*)", rest)
    if box:
        sign, rest = "☑" if box[1] != " " else "☐", box[2]
    return flow(spans(rest), w - indent - width(sign) - 1, [(" " * indent, ""), (sign + " ", "1;" + GREEN)])

def quote(text, w):
    lead = [("▎ ", GREEN)]
    return flow(spans(text, DIM), w - 2, lead, lead)

def paragraph(out, lines, i, w):
    text = lines[i]; i += 1
    while i < len(lines) and lines[i].strip() and not text.endswith("  ") and not BLOCK_START.match(lines[i]) and "|" not in lines[i]:
        text += " " + lines[i].strip(); i += 1
    out.extend(flow(spans(text.strip()), w))
    return i

def markdown(text, w):
    """Return page rows (styled parts, action) for the answer."""
    lines, out, i = text.replace("\t", "    ").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        if fence := FENCE.match(line):
            i = fenced_code(out, lines, i + 1, w, fence)
        elif "|" in line and i + 1 < len(lines) and TABLE_RULE.fullmatch(lines[i + 1]):
            i = table(out, lines, i, w)
        elif title := re.match(r"\s{0,3}(#{1,6})\s+(.*?)\s*#*$", line):
            heading(out, title, w); i += 1
        elif re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", line):
            rule(out, w); i += 1
        elif item := re.match(r"(\s*)([-*+]|\d{1,3}[.)])\s+(.*)", line):
            out.extend(list_item(item, w)); i += 1
        elif quoted := re.match(r"\s*>\s?(.*)", line):
            out.extend(quote(quoted[1], w)); i += 1
        elif not line.strip():
            space(out); i += 1
        else:
            i = paragraph(out, lines, i, w)
    while out and not out[-1][0]:
        out.pop()
    return out
