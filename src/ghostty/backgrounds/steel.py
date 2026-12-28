"""Quiet pictures for the steel theme: brushed metal, folded paper and far hills in steel gray, each with one faint
warm light. They should not be noticed at first, and hold up when you do look.
  python steel.py       writes steel-*.png and pictures-steel-dark.txt / pictures-steel-light.txt"""
import os, sys
import numpy as np
from PIL import Image
from clean import H, W, U, V, hexa, smooth, mix, ramp, glow
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
R = W / H

def lamp(im, x, y, wide, high, colour, k):
    """One warm light, wider than it is high, with no edge anywhere."""
    d = ((U - x) * R / wide) ** 2 + ((V - y) / high) ** 2
    return mix(im, hexa(colour), k / (1 + d) ** 1.6)
def brushed(im, seed, k):
    """The fine lines of brushed metal: noise drawn out sideways."""
    n = np.random.default_rng(seed).normal(size=(H, W)).astype(np.float32)
    f = np.fft.rfft(n, axis=1); w = np.arange(f.shape[1], dtype=np.float32)
    n = np.fft.irfft(f * np.exp(-(w / 9) ** 2), W, axis=1); n /= n.std()
    n = n * .6 + np.roll(n, 1, 0) * .4
    return im * (1 + k * n.astype(np.float32)[..., None])
def edge(d, soft): return np.clip(d * H / soft + .5, 0, 1)

def plate(base, warm, k, k_=.012):                                  # a brushed plate; the light glances off it
    im = ramp(np.clip(.5 + .5 * np.sin((U * .9 + V * .35) * 4.2 - .6), 0, 1), base)
    return lamp(brushed(im, 3, k_), .80, .30, .62, .30, warm, k)
def fold(base, shadow, warm, k):                           # large sheets, laid one over the other
    im = ramp(V * .8 + U * .2, base)
    for i, (at, lean) in enumerate(((.18, .34), (.46, .22), (.74, .30))):
        d = V - at - lean * (U - .5)
        im = mix(im, hexa(shadow), np.where(d < 0, np.exp(d * 9), 0) * .55 * edge(-d, 3))
        im = mix(im, hexa(warm), np.where(d > 0, np.exp(-d * 26), 0) * k * np.exp(-((U - .72) / .42) ** 2) * edge(d, 3))
    return im
def arc(base, line, warm, k):                              # the edge of something very large, just lit
    im = ramp(V, base); d = np.hypot((U - .42) * R, V - 1.92) - 1.32
    im = mix(im, hexa(line), np.where(d < 0, np.exp(d * 3.2), 0) * .55 * edge(-d, 3))
    along = np.exp(-((U - .70) / .30) ** 2)
    im = mix(im, hexa(warm), np.exp(-np.abs(d) * 200) * along * min(1, k * 2.4))
    return mix(im, hexa(warm), np.where(d > 0, np.exp(-d * 8), 0) * along * k * .8)
def hills(base, land, warm, k):                            # far hills before the sun is up
    im = lamp(ramp(V * 1.2, base), .66, .54, .95, .16, warm, k)
    for i, c in enumerate(land):
        line = .55 + .115 * i + .045 * np.sin(U * (2.3 + i * .4) + 1.7 * i + .6) + .016 * np.sin(U * 6.1 + 2.3 * i)
        d = V - line; fog = np.exp(-np.maximum(d, 0) * 7)[..., None] * .35
        c = hexa(c) * (1 - fog) + im * fog
        im = im + (c - im) * edge(d, 2)[..., None]
    return im
def room(base, warm, k):                                   # an evening wall, with a lamp out of sight
    im = ramp(.25 + .5 * U + .25 * V, base)
    return lamp(im, 1.02, .98, .85, .62, warm, k)
def slats(base, dark, warm, k):                            # light through a blind, out of focus
    im = ramp(U * .3 + V * .7, base); t = (V + U * .16) * 3.4
    s = smooth(.5 + .5 * np.sin(t * 6.2832)) * np.exp(-((U - .66) / .36) ** 2 - ((V - .46) / .42) ** 2)
    return mix(mix(im, hexa(dark), .25 * (1 - s)), hexa(warm), s * k)

D, L = ["15181c", "1f242a", "181b20"], ["eceef0", "dfe3e7", "f0f1f2"]
PICTURES = {
    "steel-dark-plate": lambda: plate(["1a1e23", "2b323a", "1d2126"], "a58a6c", .30, .035),
    "steel-dark-fold": lambda: fold(["262c33", "1d2228", "15181c"], "0c0e11", "b89a78", .34),
    "steel-dark-arc": lambda: arc(["14171b", "191d22", "1d2228"], "2c343c", "c9a27a", .30),
    "steel-dark-hills": lambda: hills(["171b20", "252c34", "39414a"], ["2a3139", "21272e", "191d23", "121519"], "b08d6c", .50),
    "steel-dark-room": lambda: room(["171a1e", "20252b", "2a2f35"], "8d7257", .55),
    "steel-dark-blinds": lambda: slats(["1a1e23", "20262c", "181b20"], "0f1215", "a78a6a", .20),
    "steel-light-plate": lambda: plate(["d9dde1", "eceef0", "dde1e5"], "f6e7d3", .60),
    "steel-light-fold": lambda: fold(["f0f1f2", "e6e9ec", "dadfe3"], "b3bcc5", "fbeedd", .85),
    "steel-light-arc": lambda: arc(["eef0f2", "e9ecee", "e4e8eb"], "cdd4da", "f3d9ba", .55),
    "steel-light-hills": lambda: hills(["dfe4e8", "e8ebed", "efeeec"], ["cfd6dc", "c0c9d1", "b0bbc5", "a2aeb9"], "f7e3ca", .75),
    "steel-light-room": lambda: room(["e4e8eb", "e9ebed", "eeeeed"], "f5dfc4", .75),
    "steel-light-blinds": lambda: slats(["e6e9ec", "eceeef", "e3e7ea"], "ccd4da", "fbecd8", .65),
}
if __name__ == "__main__":
    noise = np.random.default_rng(1).normal(0, .75, (H, W, 1))         # hides the steps in long blends
    for name, make in PICTURES.items():
        if len(sys.argv) > 1 and not any(w in name for w in sys.argv[1:]): continue
        Image.fromarray(np.clip(make() * 255 + .5 + noise, 0, 255).astype(np.uint8)).save(HERE + name + ".png")
        print(name, flush=True)
    for mode, k in (("dark", .60), ("light", .60)):
        open(HERE + f"pictures-steel-{mode}.txt", "w").write("".join(f"{n}.png {k}\n" for n in PICTURES if f"-{mode}-" in n))
