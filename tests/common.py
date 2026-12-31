"""Where the parts are, also those that are programs without .py. The tests use only src/ and pretend home folders: nothing of yours."""
import importlib.machinery, importlib.util, os, sys
sys.dont_write_bytecode = True
SRC = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, SRC + "/blocks")
SHELL, TOOLS, CONF = (SRC + "/linux/" + n for n in ("leet-shell", "tools", "tmux.conf"))

def load(path, name):
    l = importlib.machinery.SourceFileLoader(name, path)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, l))
    l.exec_module(m)
    return m
