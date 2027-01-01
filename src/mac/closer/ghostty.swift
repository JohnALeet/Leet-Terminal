// Ghostty itself: which copy runs, and asking it, or leet, to do something.
import Cocoa

let bundleID = "com.mitchellh.ghostty"

/// Ghostty's process id, remembered from the last time macOS listed it.
var ghosttyPID: pid_t = 0
/// The running Ghostty to work with. Leet Terminal.app is a renamed copy with the same app ID, and both
/// may be open: use the one in front, else the one with windows on screen, else Leet Terminal.
func runningGhostty() -> NSRunningApplication? {
    let all = NSRunningApplication.runningApplications(withBundleIdentifier: bundleID)
    if all.count < 2 { return all.first }
    if let front = NSWorkspace.shared.frontmostApplication, front.bundleIdentifier == bundleID { return front }
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
    let owners = Set(list.compactMap { $0[kCGWindowOwnerPID as String] as? pid_t })
    return all.first { owners.contains($0.processIdentifier) }
        ?? all.first { $0.bundleURL?.lastPathComponent == "Leet Terminal.app" } ?? all.first
}
/// AppleScript sent "by app ID" reaches either copy; send it to the one in use, by its place on disk.
func aimed(_ script: String) -> String {
    guard NSRunningApplication.runningApplications(withBundleIdentifier: bundleID).count > 1,
          let path = runningGhostty()?.bundleURL?.path else { return script }
    return script.replacingOccurrences(of: "application id \"com.mitchellh.ghostty\"", with: "application \"\(path)\"")
}
func ghosttyApp() -> NSRunningApplication? {
    let app = runningGhostty()
    if let app = app { ghosttyPID = app.processIdentifier }
    return app
}

func osa(_ script: String, _ args: [String] = []) -> String {
    let p = Process(), i = Pipe(), o = Pipe()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
    p.arguments = ["-"] + args
    p.standardInput = i; p.standardOutput = o; p.standardError = FileHandle.nullDevice
    guard (try? p.run()) != nil else { return "" }
    i.fileHandleForWriting.write(aimed(script).data(using: .utf8)!); i.fileHandleForWriting.closeFile()
    let d = o.fileHandleForReading.readDataToEndOfFile(); p.waitUntilExit()
    return String(decoding: d, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
}

/// The command lines running in a terminal.
func programs(_ tty: String) -> String {
    let p = Process(), o = Pipe()
    p.executableURL = URL(fileURLWithPath: "/bin/ps")
    p.arguments = ["-t", (tty as NSString).lastPathComponent, "-o", "command="]
    p.standardOutput = o; p.standardError = FileHandle.nullDevice
    guard (try? p.run()) != nil else { return "" }
    let d = o.fileHandleForReading.readDataToEndOfFile(); p.waitUntilExit()
    return String(decoding: d, as: UTF8.self)
}

/// Run a leet command for the block in use in the front window.
func leet(_ args: [String], then: ((String) -> Void)? = nil) {
    DispatchQueue.global().async {
        let tty = osa("tell application id \"com.mitchellh.ghostty\" to return tty of focused terminal of selected tab of front window")
        guard tty.hasPrefix("/dev/") else { NSSound.beep(); return }
        let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/leet")
        p.arguments = args
        p.environment = ProcessInfo.processInfo.environment.merging(["LEET_TTY": tty]) { $1 }
        p.standardInput = FileHandle.nullDevice; p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
        guard let then = then else { try? p.run(); return }
        let said = Pipe(); p.standardOutput = said
        guard (try? p.run()) != nil else { return }
        let text = String(decoding: said.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
        DispatchQueue.main.async { then(text) }
    }
}
func newTab() { DispatchQueue.global().async { _ = osa("tell application id \"com.mitchellh.ghostty\" to new tab in front window") } }
