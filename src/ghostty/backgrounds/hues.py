"""Which one or two colours stand out in each picture: hues.txt, which gives the text box its colours.
  python hues.py [name.png ...]      (without names: every picture that is not in the list yet)"""
import colorsys, glob, os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"

def hues(path):
    a = np.asarray(Image.open(path).convert("HSV").resize((184, 116), Image.NEAREST)).reshape(-1, 3) / 255.
    weight = a[:, 1] ** 1.5 * a[:, 2] ** .8 * (a[:, 1] > .22)
    bins = np.bincount((a[:, 0] * 36).astype(int) % 36, weight, 36)
    if bins.sum() < 0.03 * len(a):
        return "- -"                                        # grey: the theme's own colour is used
    soft = bins + .5 * (np.roll(bins, 1) + np.roll(bins, -1)); one = int(soft.argmax())
    far = [i for i in range(36) if min((i - one) % 36, (one - i) % 36) >= 4]
    two = max(far, key=lambda i: soft[i])
    return f"{one * 10 + 5} " + (str(two * 10 + 5) if soft[two] > .22 * soft[one] else "-")

if __name__ == "__main__":
    try: rows = dict(l.split(" ", 1) for l in open(HERE + "hues.txt").read().split("\n") if l and l[0] != "#")
    except OSError: rows = {}
    for p in [HERE + n for n in sys.argv[1:]] or [p for p in glob.glob(HERE + "*.png") if os.path.basename(p) not in rows]:
        rows[os.path.basename(p)] = hues(p)
    with open(HERE + "hues.txt", "w") as f:
        f.write("# name, then one or two hues (0-360) that stand out in it, or -. Made by hues.py\n" + "".join(f"{n} {h}\n" for n, h in sorted(rows.items())))
