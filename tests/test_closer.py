"""The Mac helper (src/mac/closer): it builds, and a part that fails takes nothing else with it (parts.swift).
The parts here are pretend ones: nothing comes on the screen, and the log goes to a pretend home folder."""
import glob, os, shutil, signal, subprocess, sys, tempfile, time, unittest
import common

MAIN = r'''
import Foundation
let name = CommandLine.arguments.last!, home = NSHomeDirectory()
func put(_ file: String, _ words: String) { try! words.write(toFile: home + "/" + file, atomically: true, encoding: .utf8) }
Part.pause = 0.1; Part.patience = 3
var beats = 0, parts: [Part] = []
if CommandLine.arguments.count == 3 {                      // a part, as the core starts it
    Part.answer { put(name + ".looked", "") }
} else { parts = ["good", "bad", "stuck"].map { Part($0) } }
let t = Timer(timeInterval: 0.1, repeats: true) { _ in
    Part.beat(); beats += 1
    if CommandLine.arguments.count != 3 { put("beats", "\(beats)"); parts.forEach { $0.look() } }      // these stand for the shortcuts
    if name == "bad" { kill(getpid(), SIGKILL) }           // not a crash: macOS would write a report of that
    if name == "stuck", !FileManager.default.fileExists(atPath: home + "/hung") { put("hung", ""); while true { sleep(9) } }
}
RunLoop.main.add(t, forMode: .common)
RunLoop.main.run()
'''

@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "only on a Mac with Apple's command line tools")
class Closer(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="leet-test"))
        self.addCleanup(shutil.rmtree, self.home, True)
        os.makedirs(self.home + "/Library/Logs")
        self.exe = self.home + "/pretend-closer"
    def build(self, *files):
        r = subprocess.run(["swiftc", "-wmo", *files, "-o", self.exe], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual((r.returncode, r.stdout.decode()), (0, ""))                # no warnings either
    def read(self, name):
        try:
            with open(os.path.join(self.home, name)) as f:
                return f.read()
        except OSError:
            return ""
    def log(self):
        return self.read("Library/Logs/leet-closer.log")
    def running(self):
        """{part: its process}, and the core under ""."""
        rows = subprocess.run(["/bin/ps", "-axo", "pid=,args="], stdout=subprocess.PIPE).stdout.decode("utf-8", "replace").split("\n")
        end = os.path.basename(self.home) + "/pretend-closer"                       # macOS leaves out the /private before it
        return {r.split(end, 1)[1].replace(" --part ", ""): int(r.split()[0]) for r in rows if end in r}
    def until(self, what, wait=8.0):
        end = time.time() + wait
        while not what():
            self.assertLess(time.time(), end, self.log())
            time.sleep(0.05)

    def test_click_rechecks_focus(self):
        """Check the guard's place without changing focus on a real Mac."""
        with open(common.SRC + "/mac/closer/clicks.swift") as f:
            tell = f.read().split("func tell(", 1)[1]
        guard = tell.split("let tty = osa(", 1)[1].split("let fd = open(", 1)[0]
        self.assertIn('guard pipes.contains(name), attr(pane.text, "AXFocused") as? Bool == true else { return }', guard)

    def test_builds(self):
        sdk = subprocess.run(["xcrun", "--show-sdk-version"], stdout=subprocess.PIPE).stdout.decode().strip()
        if sdk and int(sdk.split(".")[0]) < 12:
            self.skipTest("Apple's tools here are too old to build it; such a Mac gets it ready-made from leet update")
        self.build(*glob.glob(common.SRC + "/mac/closer/*.swift"))
        def ask(*a, words=b""):
            r = subprocess.run([self.exe, *a], input=words, stdout=subprocess.PIPE, timeout=20)
            return r.returncode, r.stdout.decode().strip()
        line = "─" * 60
        self.assertEqual(ask("--rows", "40", words=f"words\n{line}\n❯ hello\n{line}".encode()), (0, "2"))
        self.assertEqual(ask("--menu-rows", "80", "the last line", words=b"menu\nthe last line\nwords\n"), (0, "2"))
        self.assertEqual(ask("--part", "nosuch")[0], 2)
        self.assertEqual(ask("--part", "wallpaper"), (0, ""))                       # no core at the other end of the pipe

    def test_parts(self):
        with open(self.home + "/main.swift", "w") as f:
            f.write(MAIN)
        self.build(self.home + "/main.swift", *(common.SRC + "/mac/closer/" + f for f in ("parts.swift", "settings.swift")))
        core = subprocess.Popen([self.exe], env={**os.environ, "CFFIXED_USER_HOME": self.home}, stdin=subprocess.DEVNULL)
        self.addCleanup(core.wait); self.addCleanup(core.kill)
        self.until(lambda: os.path.exists(self.home + "/good.looked"))              # it runs, and hears the core
        # killed: it comes back, and the core never stopped
        first = self.running()["good"]
        os.kill(first, signal.SIGKILL)
        self.until(lambda: self.running().get("good", first) != first)
        self.assertIn("good: ended (signal 9), starts again", self.log())
        # it hangs: noticed, and started again
        self.until(lambda: "stuck: ended (code 3)" in self.log())
        self.assertIn("stuck: hangs", self.log())
        # it fails again and again: given up, and all the others go on
        self.until(lambda: "bad: ended 5 times in a row" in self.log())
        self.until(lambda: "stuck" in self.running())
        self.assertEqual(set(self.running()), {"", "good", "stuck"})
        beats = int(self.read("beats"))
        self.until(lambda: int(self.read("beats") or 0) > beats + 5)
        self.assertEqual(self.log().count("bad: "), 5)
        # the core is killed while a part hangs: every part ends with it
        os.unlink(self.home + "/hung")
        self.until(lambda: os.path.exists(self.home + "/hung"))
        core.kill(); core.wait()
        self.until(lambda: not self.running(), 2)                                   # sooner than the part would notice that it hangs

if __name__ == "__main__":
    unittest.main()
