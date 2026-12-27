"""The shader Ghostty on Linux uses now: the moving picture (backgrounds/shader/NAME.glsl, or none) with the
text box of halo-linux.glsl, in the colours and the effect that belong to the theme and the wallpaper.
  shader_now.make(picture_shader, constants)   writes it under ~/.config/ghostty and returns its path"""
import glob, hashlib, os, re
DIR = os.path.expanduser("~/.config/ghostty/")

def make(picture="", constants=None, here=DIR):
    text = open(here + "halo-linux.glsl").read()
    if picture and os.path.exists(picture):
        p, begin = open(picture).read(), "// The text box you are typing in, and the cursor."
        head = text[text.index("const float STRENGTH"):text.index("float ink(")]
        head = "".join(l + "\n" for l in head.split("\n") if l.startswith("const") and not re.search(r"\b" + l.split()[2] + r"\s*=", p))
        box = text[text.index("// >>>"):text.index("// <<<")]
        text = p[:p.index(begin)] + head + box + p[p.index("void mainImage("):]
    constants = dict(constants or {})
    if "FX" in constants and text.count("//FX") == 2:      # the chosen effects (effects.py)
        a, _, b = text.split("//FX")
        text = a + "//FX\n" + constants.pop("FX") + "//FX" + b
    for name, value in constants.items():                  # one that this shader lacks is left out
        text = re.sub(rf"(?m)^(const \w+ {name}(?:\[4\])? = )[^;]+;", lambda m: m[1] + value + ";", text)
    # A name of its own each time: Ghostty reads a shader again only when its name changes.
    path = here + f"now-{hashlib.md5(text.encode()).hexdigest()[:8]}.glsl"
    if not os.path.exists(path):
        with open(path + ".new", "w") as f:
            f.write(text)
        os.replace(path + ".new", path)
    for old in sorted((p for p in glob.glob(here + "now-????????.glsl") if p != path), key=os.path.getmtime)[:-6]:
        os.unlink(old)
    return path
