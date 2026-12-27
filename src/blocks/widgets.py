"""How the buttons on the widget bar look: what moves inside them, their borders, letters and colours.
leet widgets                      what there is, and what is in use
leet widgets effect|border|letters|colour NAME
Each is "auto" (from the wallpaper), "surprise" (another one every few minutes), or a name from here."""
import colorsys, math, os, random, time
import themes

sin, cos, exp, pi2 = math.sin, math.cos, math.exp, 6.2831853
def h(n): n = sin(n * 12.9898 + 4.1) * 43758.5453; return n - math.floor(n)
def fr(n): return n - math.floor(n)
def bump(d, w): return exp(-(d / w) ** 2)
def soft(x, y):                                            # smooth noise, 0 to 1
    i, j = math.floor(x), math.floor(y); a, b = x - i, y - j; a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    k = lambda p, q: h(p * 1.7 + q * 57.3)
    return (k(i, j) * (1 - a) + k(i + 1, j) * a) * (1 - b) + (k(i, j + 1) * (1 - a) + k(i + 1, j + 1) * a) * b
def drops(x, Y, t, speed, long, many, slant=0):            # things that fall (or rise, if speed is below 0)
    x = x + slant * Y; c = math.floor(x); r = h(c * 3.1)
    if r > many: return 0
    d = fr((Y - t * speed * (0.6 + 0.8 * h(c + 9.0))) / 16 + h(c * 7.7)) * 16
    d = 16 - d if speed > 0 else d
    return max(0, 1 - d / long)

# ---- inside: f(x, y, Y, t, i, W, H) -> (how strong 0-1, which colour 0-1).  x column, y half row in the
# button, Y half row on the whole bar (so that some effects run on through every button), i the button.
FILLS = {
 "Fire and lava": {
  "embers": lambda x, y, Y, t, i, W, H: (max(0, soft(x * .5, Y * .5 + t * 1.3) * 1.5 - .75) * (y + 1.5) / H * 1.4, soft(x * .7, t)),
  "flames": lambda x, y, Y, t, i, W, H: (max(0, min(1, (y + 1) / H * 1.25 - .75 * soft(x * .8 + i * 9, y * .5 + t * 3.2))), 1 - y / H),
  "lava": lambda x, y, Y, t, i, W, H: ((lambda v: max(0, 1 - abs(v - .5) * 4.5))(soft(x * .35 + sin(t * .2), Y * .4 - t * .25)), soft(Y * .2, x * .2)),
  "eruption": lambda x, y, Y, t, i, W, H: (max(0, 1 - abs(x - W / 2 - (h(i + math.floor(t / 2)) - .5) * 4 * (H - y) / H) / (1 + (H - y) * .5)) * max(0, sin(t * pi2 / 2)), y / H),
  "fuse": lambda x, y, Y, t, i, W, H: (bump(fr(t * .16 + i * .13) * (W + 6) - 3 - x, 1.1) + (.28 if x > fr(t * .16 + i * .13) * (W + 6) - 3 and y == H // 2 else 0), .2 + .8 * h(math.floor(t * 9))),
  "forge": lambda x, y, Y, t, i, W, H: (.25 + .6 * abs(sin(t * 1.6 + i * .7)) ** 6 * (1 - abs(x / W - .5)), .3 + .7 * abs(sin(t * 1.6 + i * .7)) ** 6)},
 "Water": {
  "tide": lambda x, y, Y, t, i, W, H: (.62 if y > H * (.5 + .32 * sin(t * .8 + x * .55 + i)) else .08, .5 + .5 * sin(x * .5 + t)),
  "waves": lambda x, y, Y, t, i, W, H: (.5 + .5 * sin(x * .7 + Y * .9 - t * 2.2), .5 + .5 * sin(Y * .5 + t)),
  "rain": lambda x, y, Y, t, i, W, H: (drops(x, Y, t, 13, 3, .62), .7),
  "ripples": lambda x, y, Y, t, i, W, H: ((lambda d: max(0, sin(d * 1.6 - t * 4)) * exp(-d / 6))(math.hypot(x - W * h(i + 2), (y - H / 2) * 1.2)), .5),
  "bubbles": lambda x, y, Y, t, i, W, H: (.12 + .8 * drops(x, Y, t, -4, 1.3, .55), .9),
  "whirlpool": lambda x, y, Y, t, i, W, H: ((lambda a, d: .5 + .5 * sin(a * 2 + d * .9 - t * 3))(math.atan2((y - H / 2 + .5) * 1.6, x - W / 2 + .5), abs(x - W / 2)), .5 + .5 * sin(t + x)),
  "tsunami": lambda x, y, Y, t, i, W, H: ((lambda s: (1 if abs(x - s) < 1 else .55) if x < s and y > (0 if s - x < 3 else H * .45) else .05)(fr(t * .14 + i * .05) * (W + 8) - 2), .3 + x / W * .7)},
 "Weather": {
  "snow": lambda x, y, Y, t, i, W, H: (drops(x + .6 * sin(t * .7 + Y * .3), Y, t, 2.6, 1.2, .6), 1),
  "blizzard": lambda x, y, Y, t, i, W, H: (drops(x, Y, t, 9, 1.6, .8, .9), .9),
  "lightning": lambda x, y, Y, t, i, W, H: ((lambda k: (1 if abs(x - W * h(k) - 2.2 * (h(k + Y * 3.3) - .5)) < .9 else .22) * max(0, 1 - fr(t * .9 + h(i // 3)) * 5) + .06)(math.floor(t * .9 + h(i // 3)) + i // 3 * 7), 1),
  "wind": lambda x, y, Y, t, i, W, H: (max(0, sin(x * .35 - t * (2 + 2 * h(Y)) + h(Y) * 9)) ** 5 * .8, h(Y + 3)),
  "aurora": lambda x, y, Y, t, i, W, H: (max(0, .55 + .45 * sin(x * .45 + 1.7 * sin(Y * .13 + t * .4) + t * .5)) * (.5 + .5 * soft(x * .3, t * .4 + Y * .1)), .5 + .5 * sin(Y * .12 + t * .3)),
  "fog": lambda x, y, Y, t, i, W, H: (.65 * soft(x * .25 + t * .35, Y * .22), soft(Y * .1, t * .1)),
  "tornado": lambda x, y, Y, t, i, W, H: (bump(x - W / 2 - (W * .3) * sin(t * .8 + i), .8 + (H - y) * .7) * (.55 + .45 * sin(x * 2 + y * 2 - t * 11)), 1 - y / H)},
 "Nature": {
  "fireflies": lambda x, y, Y, t, i, W, H: ((lambda c: max(0, sin(t * (.7 + h(c)) + c)) ** 4 if h(c * 1.3) > .84 else .03)(x * 31 + Y * 17), h(x + Y)),
  "spores": lambda x, y, Y, t, i, W, H: (.10 + .75 * drops(x + sin(t * .5 + Y * .4) * 1.2, Y, t, -1.6, 1.4, .5), .5 + .5 * sin(t + x)),
  "mushrooms": lambda x, y, Y, t, i, W, H: ((lambda c, d: (.55 + .35 * sin(t * 1.4 + c)) if (y == H - 3 - int(h(c + i) * 1.9) and d < 1.6) or (y > H - 3 - int(h(c + i) * 1.9) and d < .6) else .05)(math.floor(x / 4), abs(x % 4 - 1.5)), .8 - y / H * .6),
  "vines": lambda x, y, Y, t, i, W, H: (.75 if abs(x - W / 2 - W * .38 * sin(Y * .33 + .3 * sin(t * .5))) < .8 else .4 if h(x * 3 + Y * 7) > .93 else .03, .5 + .5 * sin(Y * .6 + t)),
  "petals": lambda x, y, Y, t, i, W, H: (.85 * drops(x + 1.6 * sin(t * .6 + Y * .35), Y, t, 1.9, 1.3, .45, .3), h(math.floor(x) + i)),
  "grass": lambda x, y, Y, t, i, W, H: (.65 if H - y <= 1 + 2.4 * h(x + i * 13) + .7 * sin(t * 1.5 + x * .5) else .04, h(x * 2.0)),
  "sunrise": lambda x, y, Y, t, i, W, H: (max(0, 1.05 - math.hypot((x - W / 2) * .42, y - H + .5 + .8 * sin(t * .4 + i * .2)) * .42), y / H)},
 "Space": {
  "stars": lambda x, y, Y, t, i, W, H: (.35 + .6 * sin(t * 2 * h(x * 7 + Y) + x) if h(x * 5.1 + Y * 9.7) > .87 else .02, h(x + Y * 3)),
  "warp": lambda x, y, Y, t, i, W, H: ((lambda d: max(0, 1 - fr(d / 9 - t * (1 + h(Y)) + h(Y * 5)) * 5) * min(1, d / 4))(abs(x - W / 2 + .5)), .8),
  "nebula": lambda x, y, Y, t, i, W, H: (.85 * soft(x * .33 + t * .15, Y * .28 - t * .1) ** 1.4, soft(x * .25 - t * .1, Y * .2 + 40)),
  "comet": lambda x, y, Y, t, i, W, H: ((lambda d: max(0, 1 - d / 7) if d >= 0 and y == int(H * h(i + math.floor(t * .35 + h(i))) ) else .03)(fr(t * .35 + h(i)) * (W + 9) - x), 1),
  "orbit": lambda x, y, Y, t, i, W, H: (sum(bump(math.hypot(x - W / 2 + .5 - W * .42 * cos(t * s + k + i), (y - H / 2 + .5 - H * .36 * sin(t * s + k + i)) * 1.5), 1.1) for s, k in ((1.6, 0), (1.6, 3.14))), .5 + .5 * sin(t + i)),
  "black hole": lambda x, y, Y, t, i, W, H: ((lambda d: 0 if d < 1.5 else exp(-(d - 1.5) / 2.2) * (.7 + .3 * sin(math.atan2(y - H / 2, x - W / 2) * 3 + t * 5)))(math.hypot(x - W / 2 + .5, (y - H / 2 + .5) * 1.5)), .7)},
 "Machines": {
  "falling code": lambda x, y, Y, t, i, W, H: (drops(x, Y, t, 8, 7, .85), drops(x, Y, t, 8, 1.6, .85)),
  "equalizer": lambda x, y, Y, t, i, W, H: (.7 if H - y <= .4 + H * abs(sin(t * (1.5 + 2 * h(x // 2 + i)) + 9 * h(x // 2 + i * 5))) and x % 2 < 1.5 else .04, 1 - y / H),
  "scanner": lambda x, y, Y, t, i, W, H: (bump(x - (W - 1) * (.5 + .5 * sin(t * 1.8 + i * .35)), 1.7), .5),
  "circuit": lambda x, y, Y, t, i, W, H: ((.22 + .75 * max(0, 1 - fr(x / 14 - t * .5 + h(Y)) * 5)) if y % 2 == int(h(i) * 2) or h(x * 3 + i) > .86 else .03, h(Y)),
  "radar": lambda x, y, Y, t, i, W, H: (max(0, 1 - fr((math.atan2((y - H / 2 + .5) * 1.6, x - W / 2 + .5) - t * 1.6) / -pi2) * 2.6), .3),
  "gears": lambda x, y, Y, t, i, W, H: (.55 if sin(math.atan2((y - H / 2 + .5) * 1.7, (x % 6) - 2.5) * 5 + t * (2 if x // 6 % 2 else -2)) > 0 else .15, .5),
  "progress": lambda x, y, Y, t, i, W, H: (.6 if x < W * min(1, fr(t * .09 + h(i)) * 1.3) else .06, x / W),
  "glitch": lambda x, y, Y, t, i, W, H: ((lambda k: .8 * h(k * 3 + x // 3 + Y) if h(k + Y * 1.9) > .80 else .06)(math.floor(t * 6)), h(math.floor(t * 6) + Y))},
 "Party": {
  "plasma": lambda x, y, Y, t, i, W, H: (.55, .5 + .25 * (sin(x * .55 + t) + sin(Y * .5 - t * 1.2 + sin(x * .3)))),
  "disco": lambda x, y, Y, t, i, W, H: (.15 + .7 * h(x // 3 + Y // 2 * 7 + math.floor(t * 2.2) * 13), h(x // 3 * 5 + Y // 2 + math.floor(t * 2.2))),
  "confetti": lambda x, y, Y, t, i, W, H: (.9 * drops(x, Y, t, 4, 1.2, .8), h(math.floor(x) * 3 + i)),
  "hearts": lambda x, y, Y, t, i, W, H: ((lambda u, v, s: .85 if (u * u + v * v - 1) ** 3 - u * u * v ** 3 < 0 else .05)((x - W / 2 + .5) / (2.6 + .7 * sin(t * 3.2 + i * .5)), -(y - H / 2 + .35) / 1.55, 0), .2),
  "candy": lambda x, y, Y, t, i, W, H: (.55 if fr((x + Y * 1.4 - t * 2.4) / 6) < .5 else .10, .5 + .5 * sin(Y * .3)),
  "checkers": lambda x, y, Y, t, i, W, H: (.5 * (.5 + .5 * sin(t * 1.4 + (x // 2 + Y) * .5)) if (x // 2 + Y) % 2 else .06, x / W),
  "lava lamp": lambda x, y, Y, t, i, W, H: (min(.8, sum(1.6 / (1 + ((x - W * (.2 + .3 * k) - 1.3 * sin(t * .5 + k * 2 + i)) ** 2 + ((y - H / 2 - H * .5 * sin(t * (.4 + .13 * k) + k * 3 + i)) * 1.5) ** 2)) for k in range(3)) * .7), y / H),
  "fireworks": lambda x, y, Y, t, i, W, H: ((lambda k, a: bump(math.hypot(x - W * (.25 + .5 * h(k)), (y - H / 2) * 1.6) - a * 7, .9) * (1 - a))(math.floor(t * .6 + h(i)) + i * 5, fr(t * .6 + h(i))), h(math.floor(t * .6 + h(i)) + i))},
 "Spooky": {
  "blood": lambda x, y, Y, t, i, W, H: (.8 if y < H * (.25 + .6 * h(x * 3 + i) * (.6 + .4 * sin(t * .5 + x))) else .04, .1),
  "eyes": lambda x, y, Y, t, i, W, H: ((lambda e, d: 0 if e and d < .7 else .85 if e and d < 2 and abs(y - H / 2 + .5) < 1.2 else .04)(sin(t * .8 + i * 2.4) > -.85, min(abs(x - W * .28 + .3 - sin(t * .6 + i)), abs(x - W * .72 + .3 - sin(t * .6 + i)))), .9),
  "heartbeat": lambda x, y, Y, t, i, W, H: ((lambda d, w: max(.05, 1 - d / 8) if abs(y - w) < .8 else .04)(fr(t * .5) * (W + 5) - x if fr(t * .5) * (W + 5) >= x else 9, H / 2 - .5 + (H * .45 * (1 if x == W // 2 else -1 if x == W // 2 + 1 else 0))), .2),
  "slime": lambda x, y, Y, t, i, W, H: (.65 if y < 1 + 1.6 * (.5 + .5 * sin(x * .9 + i + .6 * sin(t * .7))) + (1.2 if h(x + i * 3) > .8 else 0) * (.5 + .5 * sin(t + x)) else .05, .4 + .4 * sin(x + t)),
  "ghosts": lambda x, y, Y, t, i, W, H: ((lambda d: .7 if d < 1.7 and y >= 1 + .6 * sin(t * 2 + i) and not (abs(d - .7) < .4 and y == H // 2) else .05)(abs(x - fr(t * .08 + h(i)) * (W + 5) + 2)), 1)},
 "Quiet": {
  "glass": lambda x, y, Y, t, i, W, H: (.16 + .12 * x / W + .45 * bump(fr(t * .11 + i * .06) * (W + 26) - 6 - x, 2.4), x / W),
  "breath": lambda x, y, Y, t, i, W, H: (.22 + .16 * sin(t * .9 + i * .45), .5 + .5 * sin(t * .3 + i)),
  "silk": lambda x, y, Y, t, i, W, H: (.22 + .18 * sin(x * .4 + sin(Y * .25 + t * .4) * 2 + t * .3), .5 + .5 * sin(Y * .15 + t * .2)),
  "dusk": lambda x, y, Y, t, i, W, H: (.10 + .32 * y / H, y / H),
  "waterfall light": lambda x, y, Y, t, i, W, H: (.10 + .55 * bump(fr(t * .07) * 110 - 8 - Y - x * .4, 5), .5)},
}
ALL = {n: f for g in FILLS.values() for n, f in g.items()}

# ---- borders: f(a, t, i) -> (how bright 0-1, which colour 0-1, how white 0-1).  a goes from 0 to 1 round the button.
ROUND, SQUARE, HEAVY, DOUBLE, DASH, DOTS, BLOCK = "╭─╮│╰╯", "┌─┐│└┘", "┏━┓┃┗┛", "╔═╗║╚╝", "╭╌╮╎╰╯", "╭┈╮┊╰╯", "▛▀▜▌▙▟"
BORDERS = {
 "spark": (ROUND, lambda a, t, i: (.6, fr(a + t * .05 + i * .09), exp(-fr(t * .28 + i * .37 - a) * 14))),
 "twin sparks": (ROUND, lambda a, t, i: (.45, a, exp(-fr(t * .25 + i * .2 - a) * 16) + exp(-fr(t * .25 + i * .2 + .5 - a) * 16))),
 "against each other": (ROUND, lambda a, t, i: (.4, .5, exp(-fr(t * .3 - a) * 14) + exp(-fr(t * .3 + a) * 14))),
 "comet": (HEAVY, lambda a, t, i: (.15 + .85 * exp(-fr(t * .35 + i * .13 - a) * 3), fr(t * .35 + i * .13 - a), exp(-fr(t * .35 + i * .13 - a) * 30))),
 "colour wheel": (ROUND, lambda a, t, i: (.85, .5 + .5 * sin(pi2 * (a * 2 - t * .3)), 0)),
 "marching": (DASH, lambda a, t, i: (.9 if fr(a * 8 - t * .8) < .5 else .15, .3, 0)),
 "barber pole": (HEAVY, lambda a, t, i: (.8, 1 if fr(a * 6 - t * .5) < .5 else 0, .25 if fr(a * 6 - t * .5) < .15 else 0)),
 "breathing": (ROUND, lambda a, t, i: (.45 + .4 * sin(t * 1.1 + i * .5), .5 + .5 * sin(t * .4 + i), 0)),
 "heartbeat": (HEAVY, lambda a, t, i: ((lambda p: .25 + .75 * max(bump(p - .12, .07), .7 * bump(p - .32, .08)))(fr(t * .9)), .1, 0)),
 "neon": (DOUBLE, lambda a, t, i: (.12 if h(math.floor(t * 9) + i * 7) > .93 else .92, h(i + 1), .15)),
 "neon sign": (ROUND, lambda a, t, i: (1 if fr(t * .5 + i / 12) < .7 else .2, i % 3 / 2, .1)),
 "twinkle": (DOTS, lambda a, t, i: (.35 + .65 * max(0, sin(t * 3 * (0.4 + h(a * 91 + i)) + a * 400)) ** 6, h(a * 37 + i), .5 * max(0, sin(t * 3 * (.4 + h(a * 91 + i)) + a * 400)) ** 12)),
 "fire edge": (BLOCK, lambda a, t, i: (.3 + .7 * soft(a * 14 + i * 5, t * 3), soft(a * 9, t * 2 + 5), 0)),
 "electric": (SQUARE, lambda a, t, i: ((lambda k: (1 if h(math.floor(a * 24) + k * 3) > .75 else .25) if h(k + i) > .55 else .25)(math.floor(t * 11)), 1, .6 if h(math.floor(a * 24) + math.floor(t * 11) * 5 + i) > .9 else 0)),
 "corners": (HEAVY, lambda a, t, i: (.18 + .8 * max(bump(min(abs(a - c), 1 - abs(a - c)), .045) for c in (0, .39, .5, .89)) * (.65 + .35 * sin(t * 2 + i)), .5, 0)),
 "sunrise": (ROUND, lambda a, t, i: (.25 + .75 * max(0, cos(pi2 * (a - fr(t * .06 + i * .02)))), a, 0)),
 "ribbon": (DOUBLE, lambda a, t, i: (.7, fr(a + i * .12 - t * .12), 0)),
 "wave": (ROUND, lambda a, t, i: (.25 + .75 * max(0, sin(i * .6 - t * 2)), .5 + .5 * sin(i * .6), 0)),
 "domino": (HEAVY, lambda a, t, i: (.9 if int(t * 5) % 16 == i else .3, .5, .7 if int(t * 5) % 16 == i else 0)),
 "loading": (HEAVY, lambda a, t, i: (.95 if a < fr(t * .2 + h(i)) else .15, a, 0)),
 "glitch": (SQUARE, lambda a, t, i: (.8 if h(math.floor(t * 7) + math.floor(a * 7) * 3 + i) > .35 else .1, h(math.floor(t * 7) + math.floor(a * 5)), 0)),
 "raindrops": (DOTS, lambda a, t, i: (.3 + .7 * exp(-fr(t * .7 + h(math.floor(a * 9) + i) - a * 2) * 5), .6, 0)),
 "gold leaf": (DOUBLE, lambda a, t, i: (.6 + .25 * sin(a * 30 + i), .5 + .5 * sin(a * 12), .55 * bump(fr(t * .13 + i * .04) - a, .05))),
 "plain": (ROUND, lambda a, t, i: (.45, .5, 0)),
 "soft": (ROUND, lambda a, t, i: (.28, .5, 0)),
}
# ---- letters: f(x, i, t) -> (how white, how much of the second colour)
LETTERS = {
 "shine": lambda x, i, t: (.9 * bump(fr(t * .16) * 90 - 8 - x - i * 4, 2.4), 0),
 "steady": lambda x, i, t: (0, 0),
 "wave": lambda x, i, t: (0, .5 + .5 * sin(x * .7 + i * .5 - t * 2.4)),
 "pulse": lambda x, i, t: (.5 + .5 * sin(t * 1.6 + i * .5), .3),
 "typewriter": lambda x, i, t: (.9 if int(t * 7) % 40 == x + i % 4 * 10 else 0, .35 if int(t * 7) % 40 > x else 0),
 "twinkle": lambda x, i, t: (max(0, sin(t * 2.4 * (.5 + h(x * 3 + i)) + x * 9)) ** 10, .2),
 "two colours": lambda x, i, t: (0, x / 9),
 "flicker": lambda x, i, t: (0, .8 if h(math.floor(t * 8) + x + i * 9) > .93 else 0),
}
# ---- colours: three hues, how strong
COLOURS = {"ocean": (200, 175, 230, 1), "sunset": (12, 38, 320, 1), "forest": (110, 80, 150, .8), "lava": (8, 28, 48, 1.1), "candy": (320, 190, 50, .8), "royal": (265, 45, 300, .9), "ice": (195, 210, 180, .45),
           "toxic": (85, 120, 60, 1.1), "blood": (355, 10, 340, 1.1), "gold": (43, 35, 52, .95), "neon": (310, 185, 265, 1.2), "vaporwave": (300, 180, 225, .85), "autumn": (25, 45, 5, .9), "mint": (160, 140, 185, .6),
           "rose": (345, 330, 20, .65), "midnight": (230, 260, 200, .8), "copper": (20, 160, 32, .75), "silver": (215, 215, 215, .08)}

# which go with a wallpaper: by the kind of its text box effect (effects.py)
SUIT = {
 "Fire": (("embers", "flames", "forge", "fuse"), ("fire edge", "comet", "heartbeat"), ("shine", "flicker")),
 "Lava and volcanoes": (("lava", "eruption", "embers", "lava lamp"), ("fire edge", "comet", "sunrise"), ("shine", "wave")),
 "Water": (("tide", "bubbles", "ripples", "waves", "rain", "whirlpool"), ("raindrops", "wave", "ribbon"), ("wave", "shine")),
 "Waves, wind and disasters": (("tsunami", "tornado", "lightning", "wind"), ("electric", "comet", "against each other"), ("twinkle", "shine")),
 "Winter": (("snow", "blizzard", "aurora", "fog"), ("twinkle", "spark", "breathing"), ("twinkle", "shine")),
 "Peaceful": (("silk", "petals", "fireflies", "breath", "sunrise", "aurora"), ("breathing", "sunrise", "soft", "ribbon"), ("shine", "two colours")),
 "Growing things": (("spores", "mushrooms", "vines", "grass", "fireflies"), ("twinkle", "breathing", "marching"), ("shine", "twinkle")),
 "Space": (("stars", "warp", "nebula", "comet", "orbit", "black hole"), ("spark", "twin sparks", "comet", "twinkle"), ("twinkle", "shine")),
 "Action": (("lightning", "fireworks", "equalizer", "warp"), ("electric", "against each other", "domino"), ("pulse", "typewriter")),
 "Horror": (("blood", "eyes", "ghosts", "slime", "heartbeat", "fog"), ("heartbeat", "neon", "glitch"), ("flicker", "steady")),
 "Fractals and patterns": (("plasma", "checkers", "candy", "whirlpool"), ("colour wheel", "barber pole", "gold leaf"), ("two colours", "wave")),
 "Machines and city": (("circuit", "gears", "radar", "scanner", "equalizer", "falling code"), ("neon", "neon sign", "loading", "corners"), ("typewriter", "flicker")),
 "Strange": (("lava lamp", "slime", "glitch", "eyes", "disco"), ("glitch", "colour wheel", "neon sign"), ("wave", "flicker")),
}
WHAT = {"effect": ("widget-effect", ALL), "border": ("widget-border", BORDERS), "letters": ("widget-letters", LETTERS), "colour": ("widget-colour", COLOURS)}

def mix(a, b, k): return tuple(x + (y - x) * k for x, y in zip(a, b))
def hsv(hue, s, v): return tuple(255 * c for c in colorsys.hsv_to_rgb(hue / 360 % 1, min(1, max(0, s)), v))

def style():
    """What the settings and the wallpaper ask for: dict(fills, border, letters, colours...)."""
    s = themes.effective(themes.settings()); look = themes.choose(s); light = look.endswith("-light"); name = themes.picture() or look
    calm = s.get("reading", "off") == "on" or s.get("effects", "on") == "off"
    kind = "Peaceful"
    try:
        kind = themes.fx.ALL[(themes.chosen({**s, "fast": "off", "textbox-effect": "auto"}) or ["silk"])[0]][3]
    except Exception:
        pass
    suit = SUIT.get(kind) or next((v for k, v in SUIT.items() if k.split()[0].strip(",") == kind.split()[0].strip(",")), SUIT["Peaceful"])
    dice, now = random.Random(name), random.Random(int(time.time() // 300))
    def pick(what, suits, all_):
        want = s.get(what, "auto")
        return want if want in all_ else now.choice(sorted(all_)) if want == "surprise" else dice.choice(suits)
    want = s.get("widget-effect", "auto")
    fills = [want] if want in ALL else list(FILLS[want]) if want in FILLS else [] if want == "none" or calm else now.sample(sorted(ALL), 6) if want == "surprise" else dice.sample(suit[0], min(3, len(suit[0])))
    border = "soft" if calm else pick("widget-border", suit[1], BORDERS)
    letters = "steady" if calm else pick("widget-letters", suit[2], LETTERS)
    c = s.get("widget-colour", "auto")
    c = now.choice(sorted(COLOURS)) if c == "surprise" else c
    if c in COLOURS:
        *hs, k = COLOURS[c]
    else:
        two = themes.hues(s) if s.get("scheme", "auto") == "auto" and not look.startswith("leet") else None
        a = colorsys.rgb_to_hsv(*(int(themes.LOOKS[look]["accent"][i:i + 2], 16) / 255 for i in (0, 2, 4)))[0] * 360
        hs, k = (two[0], two[1], two[0] + (two[1] - two[0]) * 2 + 40) if two else (a, a + 28, a + 70), 0.7 if look.startswith("clean") else 1
    a, b, d = hs
    if light:
        col = dict(base=hsv(a, .08 * k, .97), a=hsv(a, .55 * k, .92), b=hsv(b, .50 * k, .96), line=(hsv(a, .85 * k, .62), hsv(b, .8 * k, .66), hsv(d, .8 * k, .62)), dim=hsv(a, .10 * k, .86), white=hsv(a, .9 * k, .30), text=hsv(a, .6 * k, .16), icon=hsv(a, .9 * k, .42), other=hsv(b, .9 * k, .38), top=.50)
    else:
        col = dict(base=hsv(a, .45 * k, .10), a=hsv(a, .85 * k, .80), b=hsv(b, .75 * k, .92), line=(hsv(a, .72 * k, .95), hsv(b, .66 * k, 1), hsv(d, .6 * k, .95)), dim=hsv(a, .35 * k, .12), white=(255, 255, 245), text=hsv(a, .10 * k, .93), icon=hsv(b, .45 * k, 1), other=hsv(b, .55 * k, 1), top=.62)
    return dict(fills=fills, border=border, letters=letters, light=light, name=name, **col)

def ramp(c, m):
    m = min(1, max(0, m)) * 2
    return mix(c[0], c[1], m) if m < 1 else mix(c[1], c[2], m - 1)

AMBER = (255, 190, 60)
def bar(S, groups, wide, tall, framed, t):
    """All rows of the bar. groups: [title, [dict(i, icon, name, tells, lit, down, lifted, alert)]]; tall: rows of a button."""
    out, W = [], wide - 2 if framed else wide
    shape, edge = BORDERS[S["border"]]; let = LETTERS[S["letters"]]; H = tall * 2
    col = lambda c: "%d;%d;%d" % tuple(max(0, min(255, int(v))) for v in c)
    for g, (title, buttons) in enumerate(groups):
        high = len(buttons) * tall + 2; n = 2 * (wide + high) - 4
        busy = any(b["lit"] or b["lifted"] for b in buttons); calls = any(b["alert"] for b in buttons)
        sh = "╭━╮┃╰╯" if busy and shape in (ROUND, DASH, DOTS) else shape
        def rim(x, y):
            at = x if y == 0 else wide - 1 + y if x == wide - 1 else 2 * wide + high - 3 - x if y == high - 1 else n - y
            v, m, w = edge(at / n, t, g * 3)
            c = mix(S["dim"], ramp(S["line"], m), min(1, max(0, v) * (1.3 if busy else 1)))
            if calls:                                          # something waits for you: the frame says so too
                c = mix(c, (190, 110, 0) if S["light"] else AMBER, .45 + .35 * sin(t * 3))
            return col(mix(c, S["white"], min(1, max(0, w))))
        if framed:
            name = f" {title} " if title else ""
            row = "\x1b[0m"
            for x in range(wide):
                if 2 <= x < 2 + len(name):
                    row += f"\x1b[1;38;2;{col(S['icon'])}m{name[x - 2]}\x1b[22m"
                else:
                    row += f"\x1b[38;2;{rim(x, 0)}m{sh[0] if x == 0 else sh[2] if x == wide - 1 else sh[1]}"
            out.append(row)
        for k, b in enumerate(buttons):
            i = b["i"]; f = ALL[S["fills"][i % len(S["fills"])]] if S["fills"] else None
            speed = t * (1.9 if b["lit"] else 1)
            words = [f"{b['icon']} {b['name']}"[:W]] + [("  " + b["tells"])[:W - 1]] * (tall > 1)
            def fill(x, y, near):
                v, m = f(x, y, y + i * H, speed, i, W, H) if f else (.05, .5)
                v = min(1, max(0, v)) * S["top"] * ((.45 if not S["light"] else .35) if near else 1.2) * (1.15 if b["lit"] else .9) + (.22 if b["lit"] else 0) + (.2 if b["down"] else 0)
                c = mix(S["base"], mix(S["a"], S["b"], min(1, max(0, m))), min(.85, v))
                return col(mix(c, AMBER, .5 + .2 * sin(t * 5)) if b["lifted"] else c)
            for r in range(tall):
                word = words[r]; s = f"\x1b[0;38;2;{rim(0, 1 + k * tall + r)}m{sh[3]}" if framed else "\x1b[0m"
                for x in range(W):
                    at = x - (W > len(word))
                    ch = word[at] if 0 <= at < len(word) else " "
                    near = bool(word) and at <= len(word)
                    up, low = fill(x, 2 * r, near), fill(x, 2 * r + 1, near)
                    if ch != " ":
                        white, other = let(x, i, t)
                        dark = b["lifted"]
                        if b["alert"]: c = (170, 90, 0) if S["light"] else AMBER
                        elif dark: c = (30, 20, 0)
                        elif r: c = mix(S["text"], S["base"], .30)                 # the second line is quieter
                        else: c = mix(mix(S["icon"] if at == 0 else S["text"], S["other"], .75 * other), S["white"], min(1, white))
                        s += f"\x1b[{22 if r else 1};38;2;{col(c)};48;2;{up}m{ch}"
                    else:
                        s += f"\x1b[22;38;2;{up};48;2;{low}m▀"
                out.append(s + (f"\x1b[0;38;2;{rim(wide - 1, 1 + k * tall + r)}m" + ("▐" if sh is BLOCK else sh[3]) if framed else "\x1b[0m"))
        if framed:
            out.append("\x1b[0m" + "".join(f"\x1b[38;2;{rim(x, high - 1)}m{sh[4] if x == 0 else sh[5] if x == wide - 1 else '▄' if sh is BLOCK else sh[1]}" for x in range(wide)))
    return out

def main(a):
    s = themes.effective(themes.settings())
    S = style()
    print("Widget buttons now:  effect", ", ".join(S["fills"]) or "none", "·  border", S["border"], "·  letters", S["letters"], "·  colour", s.get("widget-colour", "auto"), "\n")
    for g, fs in FILLS.items(): print(f"  {g + ':':<16}{', '.join(fs)}")
    for n in ("border", "letters", "colour"): print(f"\n  {n}: {', '.join(WHAT[n][1])}")
    print(f"\n{len(ALL)} effects, {len(BORDERS)} borders, {len(LETTERS)} kinds of letters, {len(COLOURS)} colour sets.\nleet widgets effect|border|letters|colour NAME, or auto, or surprise. For one group of effects: leet widgets effect Space")
