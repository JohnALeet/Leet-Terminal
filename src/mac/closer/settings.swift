// What every part reads: leet's settings and the colours of the theme. And the log.
import Cocoa

func note(_ text: String) {
    let path = NSHomeDirectory() + "/Library/Logs/leet-closer.log"
    let line = "\(Date().description(with: Locale(identifier: "en_US_POSIX"))) [\(getpid())] \(text)\n"
    let fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0o600)
    if fd >= 0 { _ = line.withCString { write(fd, $0, strlen($0)) }; close(fd) }
}

/// The settings that leet keeps ("tabs off" and so on), read again when they change.
var leetSettings: [String: String] = [:], settingsStamp: Date?
func setting(_ name: String, _ otherwise: String) -> String {
    let file = NSHomeDirectory() + "/.config/ghostty/leet-settings"
    let d = (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date
    if d != settingsStamp {
        settingsStamp = d; leetSettings = [:]
        for l in ((try? String(contentsOfFile: file, encoding: .utf8)) ?? "").split(separator: "\n") where !l.hasPrefix("#") {
            let p = l.split(separator: " ", maxSplits: 1).map(String.init)
            if p.count == 2 { leetSettings[p[0]] = p[1] }
        }
    }
    return leetSettings[name] ?? otherwise
}

/// The colours of the theme in use, as Ghostty reads them.
var themeColours: [String: NSColor] = [:], themeStamp: Date?
func themeColour(_ name: String, _ otherwise: NSColor) -> NSColor {
    let file = NSHomeDirectory() + "/.config/ghostty/theme-now.conf"
    let d = (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date
    if d != themeStamp {
        themeStamp = d; themeColours = [:]
        for l in ((try? String(contentsOfFile: file, encoding: .utf8)) ?? "").split(separator: "\n") {
            let p = l.components(separatedBy: " = #")
            if p.count == 2, let v = UInt32(p[1].trimmingCharacters(in: .whitespaces), radix: 16) {
                themeColours[p[0]] = NSColor(red: CGFloat(v >> 16 & 255) / 255, green: CGFloat(v >> 8 & 255) / 255, blue: CGFloat(v & 255) / 255, alpha: 1)
            }
        }
    }
    return themeColours[name] ?? otherwise
}
