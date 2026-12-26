"""Falling code for the leet theme, each a loop of 40 frames, 8 a second.
  python leet.py         writes leet-*.png, moving/leet-*.webp and pictures-leet.txt"""
import os, random
import numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
W, H, N = 800, 500, 40
SIGNS = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ0123456789:.=*+-<>"
KINDS = {  # cell, how many columns fall, colours of the head, body, far end, seed, words hidden in it
    "leet-rain": (13, .80, (215, 255, 225), (40, 235, 90), (0, 70, 25), 1337, ""),
    "leet-deep": (20, .55, (200, 255, 235), (30, 200, 110), (0, 50, 35), 42, ""),
    "leet-fine": (10, .75, (200, 255, 200), (30, 190, 60), (0, 55, 15), 7, ""),
    "leet-name": (13, .75, (215, 255, 225), (40, 235, 90), (0, 70, 25), 31337, "LEET"),
}
def make(name):
    size, share, head, body, far, seed, word = KINDS[name]
    r, cols, rows = random.Random(seed), W // size, H // size + 1
    font = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc", int(size * .86))
    cells = {}
    for ch in SIGNS:                                     # mirrored, as in the film
        im = Image.new("L", (size, size)); ImageDraw.Draw(im).text((size / 2, size / 2), ch, 255, font, anchor="mm")
        cells[ch] = np.asarray(im.transpose(Image.FLIP_LEFT_RIGHT), np.float32) / 255
    glyphs = np.stack([cells[c] for c in SIGNS])
    grid = np.array([[r.randrange(len(SIGNS)) for _ in range(cols)] for _ in range(rows)])
    flick = np.array([[r.choice((0, 0, 0, 0, 1, 2)) for _ in range(cols)] for _ in range(rows)])   # some signs keep changing
    # Each drop goes a whole number of rounds in one loop, so the end meets the beginning.
    drops = [[(r.randrange(4 * rows), 1, r.randint(rows // 3, rows)) for _ in range(r.choice((1, 2)))] if r.random() < share else [] for _ in range(cols)]
    mask = np.zeros((rows, cols), np.float32)
    if word:
        im = Image.new("L", (cols, rows)); f = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", int(rows * .62), index=1)
        ImageDraw.Draw(im).text((cols / 2, rows / 2), word, 255, f, anchor="mm"); mask = np.asarray(im, np.float32) / 255
    frames = []
    for n in range(N):
        light, white = np.zeros((rows, cols), np.float32), np.zeros((rows, cols), np.float32)
        for x, ds in enumerate(drops):
            for start, rounds, tail in ds:
                circle = 2 * rows
                at = (start + n * rounds * circle / N) % circle
                for y in range(rows):
                    back = (at - y) % circle
                    if back < tail:
                        light[y, x] = max(light[y, x], (1 - back / tail) ** 1.4)
                        if back < 1: white[y, x] = 1
        light = np.maximum(light, .03) + mask * (.30 + .10 * np.sin(2 * np.pi * n / N))
        which = (grid + flick * (n // 5) * 7) % len(SIGNS)
        px = glyphs[which].transpose(0, 2, 1, 3).reshape(rows * size, cols * size)[:H]
        up = lambda a: np.repeat(np.repeat(a, size, 0), size, 1)[:H]
        L, Wh = np.clip(up(light), 0, 1)[..., None], up(white)[..., None]
        c = np.array(far) + (np.array(body) - np.array(far)) * L
        c = (c * np.clip(L * 1.5, 0, 1)) * (1 - Wh) + np.array(head) * Wh
        out = np.zeros((H, W, 3), np.float32); part = (px[..., None] * c); out[:part.shape[0], :part.shape[1]] = part
        frames.append(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)))
    frames[0].save(HERE + name + ".png")
    os.makedirs(HERE + "moving", exist_ok=True)
    frames[0].save(HERE + f"moving/{name}.webp", save_all=True, append_images=frames[1:], duration=125, loop=0, quality=55, method=2)
    return name
if __name__ == "__main__":
    with Pool(3) as p:
        for n in p.imap_unordered(make, KINDS): print(n, flush=True)
    open(HERE + "pictures-leet.txt", "w").write("".join(f"{n}.png 0.30\n" for n in KINDS))
