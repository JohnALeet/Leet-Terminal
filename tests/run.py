#!/usr/bin/env python3
"""python3 tests/run.py [WORDS]   all tests, or those with one of these words in their name; several at a time, as they mostly wait."""
import os, subprocess, sys, tempfile, time, unittest
from concurrent.futures import ThreadPoolExecutor
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
pretend = tempfile.TemporaryDirectory(prefix="leet-test")        # before anything is loaded: no test may see or change your own files
os.environ["HOME"] = pretend.name

def names(suite):
    for t in suite:
        yield from names(t) if isinstance(t, unittest.TestSuite) else [t.id()]

def one(name):
    t = time.time()
    r = subprocess.run([sys.executable, "-m", "unittest", name], cwd=here, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return name, r.returncode, r.stdout.decode("utf-8", "replace"), time.time() - t

found = unittest.defaultTestLoader.discover(here)
if unittest.defaultTestLoader.errors:
    sys.exit("\n".join(unittest.defaultTestLoader.errors))
all_ = [n for n in names(found) if not sys.argv[1:] or any(w in n for w in sys.argv[1:])]
start, bad, skipped = time.time(), 0, 0
with ThreadPoolExecutor(min(8, os.cpu_count() or 2)) as pool:
    for name, code, said, took in pool.map(one, all_):
        left_out = not code and "\nOK (skipped=" in said
        skipped += left_out
        print("✕" if code else "-" if left_out else "✓", name, f"({took:.1f} s)" if took > 3 else "", "left out" if left_out else "", flush=True)
        if code:
            bad += 1
            print(said)
print(f"{len(all_) - bad - skipped} of {len(all_)} passed, {skipped} skipped ({time.time() - start:.0f} seconds)")
sys.exit(1 if bad or not all_ else 0)
