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

ROOT = os.path.dirname(common.SRC)
FILES = {f[:-3]: os.path.join(probe.BLOCKS, f) for f in os.listdir(probe.BLOCKS) if f.endswith(".py")}
def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()

TEXTS = {m: read(p) for m, p in {**FILES, "leet": ROOT + "/src/bin/leet"}.items()}
TREES = {m: ast.parse(s) for m, s in TEXTS.items()}

class Parts(unittest.TestCase):
    def test_runner_counts_skips(self):
        with probe.Home() as h:
            os.symlink(ROOT + "/tests/run.py", h.at + "/run.py")
            h.put("test_sample.py", "import unittest\nclass Sample(unittest.TestCase):\n def test_ok(self): pass\n def test_skip(self):\n  for n in range(2):\n   with self.subTest(n=n): self.skipTest('not here')\n")
            said = subprocess.check_output([probe.PY, "run.py"], cwd=h.at, env=h.env)
            self.assertIn(b"1 of 2 passed, 1 skipped", said)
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
    def in_blocks(self, code):
        with probe.Home() as h:
            return subprocess.check_output([probe.PY, "-c", code], cwd=probe.BLOCKS, env=h.env)
    def test_lazy_agents_page(self):
        said = self.in_blocks("""import agents, blocks, sys
print('agents_page' in sys.modules, 'agents_markdown' in sys.modules)
agents.agents = lambda: []
kind = blocks.page('agents')
import agents_page
p = kind(None)
print(kind is agents_page.Agents, p.lines(60)[0][0][0][0])""")
        self.assertEqual(said, b"False False\nTrue No AI is running here now.\n")
    def test_session_readers_without_page(self):
        said = self.in_blocks("""import ais, sys
print(ais.talk("Claude", "absent"), "recent" in sys.modules)
import recent_sessions as r
r.read_sessions = lambda n: [n]
r.sessions(3).clear(); r.read_sessions = lambda n: []
print(r.sessions(3), r.sessions(4), "recent" in sys.modules)""")
        self.assertEqual(said, b"[] False\n[3] [] False\n")
    def test_project_readers_without_recent_page(self):
        said = self.in_blocks("""import os, sys, projects, brief, finish, handover, today
p = os.path.expanduser('~/Projects/shop'); os.makedirs(p)
with open(p + '/README.md', 'w') as f: f.write('This project sells books and maps.')
row = (0, 'Kiro', 'Bookshop', p, [], 'kiro-cli')
print(projects.projects()[0][1] == p, finish.place(p) == (p, p), brief.of(row)['what'])
print('recent' in sys.modules)
import recent, recent_sessions
recent_sessions.KNOWN[150] = [row]
print('Bookshop' in recent.draw(100, 20, [])[0])""")
        self.assertEqual(said, b"True True This project sells books and maps.\nFalse\nTrue\n")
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
