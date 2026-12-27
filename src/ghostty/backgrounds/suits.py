"""Which effect of the text box suits each picture: effects.txt. From its name first, then from the weather in motion.txt."""
import os
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
NAMES = [("lava", "cinder- anvil- rime-and- volcano fire-demon"), ("fire", "witchfire dragon golden-throne"), ("runes", "silkspire bellstone violet-terraces halcyon hourglass monolith dwarf-hall wizard elven city-of-wrong"),
         ("stars", "shatterdeep black-hole the-planet ringed ring-station derelict mothership moonlit starry night"), ("aurora", "northlight hollow-crown clean-dark-aurora skymeadow"), ("water", "drowned tollwreck sunstep great-wave clean-light-silk-sea clean-dark-lagoon"),
         ("storm", "stormglass gullstorm thunderhead"), ("mist", "blightmoor gloamwood jademist murkfen rotgrove english-winter"), ("embers", "clean-dark-ember crimson-manor ironroot"), ("sand", "saltglass sunken-dunes sunkings desert pyramids")]
WEATHER = [("ember", "fire"), ("rain", "rain"), ("snow", "snow"), ("bubble", "bubbles"), ("sand", "sand"), ("leaf", "leaves"), ("petal", "leaves"), ("ash", "embers"), ("firefly", "fireflies")]
rows = {}
moves = dict(l.rstrip("\n").split(": ", 1) for l in open(HERE + "motion.txt") if ": " in l and l[0] != "#")
for l in open(HERE + "hues.txt"):
    if l[0] == "#" or not l.strip(): continue
    n = l.split()[0]; kinds = [o.split()[0] for o in moves.get(os.path.splitext(n)[0], "").split(";") if o.split()]
    rows[n] = next((e for e, w in NAMES if any(k in n for k in w.split())), None) or next((e for k, e in WEATHER if k in kinds), "fire")
open(HERE + "effects.txt", "w").write("".join(f"{n} {e}\n" for n, e in sorted(rows.items())))
