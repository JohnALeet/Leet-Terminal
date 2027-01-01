"""The parts fit together: what one file takes from another is there, and pages do not lean on each other in a circle."""
import ast, builtins, os, subprocess, symtable, unittest
import common, probe

def names(tree):
    got = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            got.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            got.add(n.id)
        elif isinstance(n, ast.arg):
            got.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            got.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            got |= {(a.asname or a.name).split(".")[0] for a in n.names}
    return got

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = {f[:-3]: os.path.join(probe.BLOCKS, f) for f in os.listdir(probe.BLOCKS) if f.endswith(".py")}
def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()

TEXTS = {m: read(p) for m, p in {**FILES, "leet": ROOT + "/src/bin/leet"}.items()}
TREES = {m: ast.parse(s) for m, s in TEXTS.items()}

class Parts(unittest.TestCase):
    def test_borrowed_names_are_there(self):
        """Also those that are only asked for when you click something."""
        has, bad = {m: names(t) for m, t in TREES.items()}, []
        for m, t in TREES.items():
            taken = {a.asname or a.name: a.name for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names if a.name in FILES}
            own = {x.arg for x in ast.walk(t) if isinstance(x, ast.arg)} | {x.id for x in ast.walk(t) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
            for n in ast.walk(t):
                if isinstance(n, ast.ImportFrom) and n.module in FILES:
                    bad += [f"{m} line {n.lineno}: {n.module}.{a.name}" for a in n.names if a.name != "*" and a.name not in has[n.module]]
                elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in taken and n.value.id not in own and n.attr not in has[taken[n.value.id]]:
                    bad.append(f"{m} line {n.lineno}: {taken[n.value.id]}.{n.attr}")
        self.assertEqual(bad, [])
    def test_no_unknown_names(self):
        """A name that nobody made, such as one left behind when code moved to another file."""
        bad, usual = [], set(dir(builtins)) | {"__file__", "__doc__"}
        def walk(m, table, known):
            for s in table.get_symbols():
                if s.is_referenced() and (s.is_global() or table.get_type() == "module" and not s.is_assigned() and not s.is_imported() and not s.is_namespace()) and s.get_name() not in known:
                    bad.append(f"{m}: {s.get_name()} in {table.get_name()}")
            for c in table.get_children():
                walk(m, c, known)
        for m, t in TREES.items():
            known = names(t) | usual
            for n in ast.walk(t):
                if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
                    known |= names(TREES[n.module]) if n.module in TREES else set(dir(__import__(n.module)))
            walk(m, symtable.symtable(TEXTS[m], m, "exec"), known)
        self.assertEqual(sorted(set(bad)), [])
    def test_no_circles(self):
        """What a file needs to start (its imports at the top) never leads back to itself."""
        needs = {m: {x for n in t.body for x in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) else []) if x in FILES} for m, t in TREES.items()}
        def walk(m, path):
            self.assertNotIn(m, path, " → ".join(path + (m,)))
            for k in needs.get(m, ()):
                walk(k, path + (m,))
        for m in needs:
            walk(m, ())
    def test_every_page_is_there(self):
        with probe.Home() as h:
            code = f"import sys; sys.path.insert(0, {probe.BLOCKS!r}); import blocks; print(all(callable(blocks.page(n)) for n in blocks.PAGES), len(blocks.PAGES))"
            r = subprocess.run([probe.PY, "-B", "-c", code], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(r.stdout.decode(), "True 21\n")

class Attached(unittest.TestCase):
    def test_file_name_arrives(self):
        """You choose a file: its name comes back as a terminal takes it."""
        with probe.Home() as h:
            code = f"import sys; sys.path.insert(0, {probe.BLOCKS!r}); from attach import Attach; Attach.give(type('Page', (), dict(target='', after=None))(), ['/tmp/a b.txt', '/tmp/c.txt'])"
            r = subprocess.run([probe.PY, "-B", "-c", code], env={**h.env, "LEET_OUT": h.at + "/out"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.assertEqual((r.stdout, h.read("out")), (b"", b"/tmp/a\\ b.txt /tmp/c.txt "))

if __name__ == "__main__":
    unittest.main()
