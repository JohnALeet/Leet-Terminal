// Shortcuts for Ghostty, and beside them the wallpaper and the buttons on its windows, each a part (parts.swift).
// Started from leet.zsh inside Ghostty, whose Accessibility permission it uses.
// Build: swiftc -O -wmo closer/*.swift -o ~/.local/bin/leet-closer
import Cocoa

let parts: [String: () -> NSApplicationDelegate] = ["wallpaper": { Wallpaper() }, "buttons": { Closer() }]
answerChecks()
signal(SIGHUP, SIG_IGN)
let wanted = CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--part" ? CommandLine.arguments[2] : nil
if let name = wanted {
    guard isatty(0) == 0, parts[name] != nil else { print("The core starts these: run leet-closer"); exit(2) }
} else { startAlone() }
let app = NSApplication.shared
let role = wanted.flatMap { parts[$0]?() } ?? Core(parts.keys.sorted(by: >))      // the core starts the wallpaper first
app.setActivationPolicy(.accessory)
app.delegate = role
app.run()
