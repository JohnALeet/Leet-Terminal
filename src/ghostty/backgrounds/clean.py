"""Calm, minimal pictures for the clean theme: soft light, thin arcs, layered hills.
  python clean.py        writes clean-*.png and pictures-clean-dark.txt / pictures-clean-light.txt"""
import os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
W, H = 2560, 1600
Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
U, V = X / W, Y / H
hexa = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
smooth = lambda v: (lambda t: t * t * t * (t * (t * 6 - 15) + 10))(np.clip(v, 0, 1))
mix = lambda a, b, k: a + (b - a) * k[..., None]

def ramp(t, colours):
    """Colours blended softly along t (0 to 1)."""
    c, t = [hexa(h) for h in colours], np.clip(t, 0, 1) * (len(colours) - 1)
    out = np.broadcast_to(c[0], (H, W, 3)).copy()
    for i, b in enumerate(c[1:]):
        out = mix(out, b, smooth(t - i))
    return out
def glow(im, x, y, r, colour, k):
    d = np.hypot((U - x) * W / H, V - y) / r
    return mix(im, hexa(colour), k * np.exp(-d * d * 1.6))
def blobs(back, spots):
    im = ramp(V * .7 + U * .3, back)
    for s in spots: im = glow(im, *s)
    return im
def hills(sky, land, seed):
    r, im = np.random.default_rng(seed), ramp(V * 1.35, sky)
    for i, c in enumerate(land):
        base, k = .52 + .12 * i, r.uniform(0, 6.28, 3)
        line = base + .055 * np.sin(U * 3.1 + k[0]) + .028 * np.sin(U * 6.7 + k[1]) + .012 * np.sin(U * 13 + k[2])
        shade = np.clip((V - line) / .30, 0, 1)[..., None]
        im = im + (hexa(c) * (1 - shade) + hexa(land[min(i + 1, len(land) - 1)]) * shade * .5 + hexa(c) * shade * .5 - im) * np.clip((V - line) * H / 1.6 + .5, 0, 1)[..., None]
    return im
def ribbons(back, colours, seed):
    r, im = np.random.default_rng(seed), ramp(U * .5 + V * .5, back)
    for i, c in enumerate(colours):
        a, b = r.uniform(0, 6.28, 2)
        mid = .30 + .12 * i + .13 * np.sin(U * 2.6 + a) + .05 * np.sin(U * 5.2 + b)
        d = V - mid
        im = mix(im, hexa(c), np.where(d > 0, np.exp(-d * 4.2) * .75, 0) * np.clip(d * H / 2 + .5, 0, 1))
    return im
def orb(back, colour, rim, x=.68, y=.46, r=.30):
    im = ramp(V, back); d = np.hypot((U - x) * W / H, V - y)
    im = mix(im, hexa(colour), np.exp(-np.maximum(d - r, 0) * 7) * .35)
    inside = np.clip((r - d) * H / 2 + .5, 0, 1); lit = smooth(.5 + ((x - U) * W / H + (y - V)) / r * .55)
    return mix(im, hexa(colour) * (1 - lit[..., None]) * .55 + hexa(rim) * lit[..., None], inside * .9)

PICTURES = {
    "clean-dark-midnight": lambda: blobs(["05060d", "0b1024", "0a0a12"], [(.78, .22, .55, "2b4bd8", .75), (.30, .85, .60, "6a2bd0", .55), (.95, .75, .4, "0fa3c9", .35)]),
    "clean-dark-aurora": lambda: ribbons(["04070c", "081420", "05070d"], ["0f6d6a", "1b8f7a", "2c5fb8", "3a2f8f"], 4),
    "clean-dark-dusk": lambda: hills(["0b1026", "3a2a5e", "a8527a", "f0a070"], ["3b2a55", "281f44", "191633", "0c0b1c"], 7),
    "clean-dark-ember": lambda: blobs(["0c0707", "1a0c10", "080608"], [(.75, .80, .55, "e0562b", .6), (.45, .95, .5, "b0245c", .55), (.95, .45, .4, "f0a040", .3)]),
    "clean-dark-graphite": lambda: ribbons(["0b0b0d", "17171b", "0b0b0d"], ["3a3a42", "4a4a54", "2f2f37", "26262d"], 11),
    "clean-dark-moon": lambda: orb(["060810", "0d1322", "151d33"], "8fa4d8", "f1f4ff"),
    "clean-dark-lagoon": lambda: hills(["051018", "0b2a3c", "1c6078", "7fc4c0"], ["155064", "0e3a4c", "092836", "051720"], 21),
    "clean-dark-orchid": lambda: ribbons(["0a0612", "180b28", "08060f"], ["7a2bbf", "b03a9e", "4a3bd0", "2a2475"], 30),
    "clean-light-cloud": lambda: blobs(["f7f9fd", "eaf0fb", "fdf6f4"], [(.78, .22, .55, "9cc2ff", .8), (.25, .85, .6, "ffc9dc", .75), (.95, .8, .4, "ffe2b0", .6)]),
    "clean-light-dawn": lambda: hills(["cfe3ff", "f4e4f0", "ffd9c2", "fff1de"], ["c7bce6", "aeb0e0", "96a2d6", "7f94ca"], 7),
    "clean-light-silk": lambda: ribbons(["fafafc", "eef1f8", "fbfafc"], ["bcd3ff", "cfc6ff", "f3c6e6", "ffd9c4"], 4),
    "clean-light-silk-rose": lambda: ribbons(["fdfafb", "f9eef3", "fcfafd"], ["ffc9d6", "f6c4ea", "d6c9ff", "ffdcc8"], 8),
    "clean-light-silk-sea": lambda: ribbons(["f9fcfd", "eaf4f8", "f9fbfd"], ["b5e4f0", "bcd3ff", "c9ccff", "c8f0de"], 19),
    "clean-light-silk-sunrise": lambda: ribbons(["fffbf6", "fdf1ea", "f8f8fe"], ["ffd8a8", "ffc4b8", "f3c0e0", "c4cfff"], 26),
    "clean-dark-silk-night": lambda: ribbons(["080912", "10142a", "0b0a14"], ["34508f", "57479c", "8a4585", "94594a"], 4),
    "clean-dark-silk-tide": lambda: ribbons(["060a10", "0c1a28", "080a12"], ["1f6480", "34509a", "5a4aa0", "2b7a68"], 19),
    "clean-light-sand": lambda: hills(["fdf8f0", "fbeedd", "f8e0c6", "f3d2b0"], ["efd0ac", "e6bf98", "dcae86", "cf9c75"], 15),
    "clean-light-mint": lambda: blobs(["f5fcf9", "e6f7f1", "f4faff"], [(.75, .75, .6, "93e0c4", .75), (.25, .25, .5, "a9dcff", .7), (.55, .95, .4, "d9f2a8", .5)]),
    "clean-light-sun": lambda: orb(["eaf3ff", "fdf1ea", "ffe6d6"], "ff9a76", "ffd9b8"),
    "clean-light-paper": lambda: ribbons(["fbfbfa", "f1f1ef", "fafaf9"], ["d6d6d2", "c9c9c6", "deded9", "e6e6e2"], 11),
    "clean-light-lilac": lambda: blobs(["faf7ff", "efe8ff", "fff5fb"], [(.3, .25, .55, "c4b0ff", .75), (.8, .7, .55, "ffb8e0", .65), (.9, .1, .35, "b0d8ff", .6)]),
}
if __name__ == "__main__":
    noise = np.random.default_rng(1).uniform(-.5, .5, (H, W, 1))        # hides the steps in long blends
    for name, make in PICTURES.items():
        if len(sys.argv) > 1 and not any(w in name for w in sys.argv[1:]): continue
        Image.fromarray(np.clip(make() * 255 + .5 + noise, 0, 255).astype(np.uint8)).save(HERE + name + ".png")
        print(name, flush=True)
    for mode, k in (("dark", .42), ("light", .45)):
        open(HERE + f"pictures-clean-{mode}.txt", "w").write("".join(f"{n}.png {k}\n" for n in PICTURES if f"-{mode}-" in n))
