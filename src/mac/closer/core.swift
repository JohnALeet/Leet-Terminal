// The core: the shortcuts, and keeping the parts running. Whatever can fail or wait on Ghostty belongs in a part.
import Cocoa

final class Core: NSObject, NSApplicationDelegate {
    private let leetKeys = LeetKeys(), names: [String]
    private var parts: [Part] = []
    init(_ names: [String]) { self.names = names }

    func applicationDidFinishLaunching(_ n: Notification) {
        parts = names.map { Part($0) }
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didTerminateApplicationNotification, object: nil, queue: .main) { _ in
            // The list can be empty for a moment while Ghostty is running, so ask about its process.
            let last = ghosttyPID
            if ghosttyApp() == nil, last == 0 || kill(last, 0) != 0 { note("stopped: Ghostty quit"); exit(0) }
        }
        keepLooking(update)
        // A newer version of this helper was installed: stop, and the next prompt or widget bar starts that one.
        let me = NSHomeDirectory() + "/.local/bin/leet-closer"
        let built = { (try? FileManager.default.attributesOfItem(atPath: me))?[.modificationDate] as? Date }
        let mine = built()
        let newer = Timer(timeInterval: 20, repeats: true) { _ in if let d = built(), d != mine { note("stopped: a newer version is here"); exit(0) } }
        RunLoop.main.add(newer, forMode: .common)
    }

    private func update() { _ = ghosttyApp(); leetKeys.update() }
    /// A shortcut did something: everyone looks now.
    func look() { update(); parts.forEach { $0.look() } }
}

/// Before the core starts: one copy only, the permission, and who asks it to stop.
func startAlone() {
    // One copy only; outlives the shell that started it.
    let lock = open(NSTemporaryDirectory() + "leet-closer.lock", O_CREAT | O_RDWR | O_CLOEXEC, 0o600)
    if flock(lock, LOCK_EX | LOCK_NB) != 0 { exit(0) }
    let ownSession = setsid() != -1
    note("started by pid \(getppid())\(ownSession ? "" : ", still in its shell's session")")
    if !AXIsProcessTrusted() {
        // Ask macOS to show its "allow Accessibility" prompt for the terminal, at most once a day,
        // since this helper starts again at every prompt. Without it there is no wallpaper, tool bar or close buttons.
        let asked = NSHomeDirectory() + "/.cache/leet-accessibility-asked"
        let last = (try? FileManager.default.attributesOfItem(atPath: asked))?[.modificationDate] as? Date
        if last == nil || Date().timeIntervalSince(last!) > 86400 {
            try? FileManager.default.createDirectory(atPath: NSHomeDirectory() + "/.cache", withIntermediateDirectories: true)
            FileManager.default.createFile(atPath: asked, contents: nil)
            _ = AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary)
        }
        note("stopped: no Accessibility permission"); exit(1)
    }
    // Say who asked it to stop, so a missing x can be explained afterwards.
    var onStop = sigaction()
    onStop.__sigaction_u.__sa_sigaction = { sig, info, _ in
        note("stopped: signal \(sig) from pid \(info?.pointee.si_pid ?? 0)"); exit(0)
    }
    onStop.sa_flags = SA_SIGINFO
    sigaction(SIGTERM, &onStop, nil); sigaction(SIGINT, &onStop, nil)
}
