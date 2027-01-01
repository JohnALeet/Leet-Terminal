// The shortcuts.
import Cocoa
import Carbon.HIToolbox

/// The keys in the file leet-keys, such as "cmd+p = find | Find anything". They are registered only
/// while Ghostty is in front, so other apps keep them, and they work inside any program.
final class LeetKeys {
    private var keys: [EventHotKeyRef?] = [], commands: [[String]] = [], stamp: Date?, looked = Date.distantPast
    private let file = NSHomeDirectory() + "/.config/ghostty/leet-keys", hud = Hud()
    private static let codes: [String: Int] = [
        "a": kVK_ANSI_A, "b": kVK_ANSI_B, "c": kVK_ANSI_C, "d": kVK_ANSI_D, "e": kVK_ANSI_E, "f": kVK_ANSI_F, "g": kVK_ANSI_G, "h": kVK_ANSI_H, "i": kVK_ANSI_I,
        "j": kVK_ANSI_J, "k": kVK_ANSI_K, "l": kVK_ANSI_L, "m": kVK_ANSI_M, "n": kVK_ANSI_N, "o": kVK_ANSI_O, "p": kVK_ANSI_P, "q": kVK_ANSI_Q, "r": kVK_ANSI_R,
        "s": kVK_ANSI_S, "t": kVK_ANSI_T, "u": kVK_ANSI_U, "v": kVK_ANSI_V, "w": kVK_ANSI_W, "x": kVK_ANSI_X, "y": kVK_ANSI_Y, "z": kVK_ANSI_Z,
        "0": kVK_ANSI_0, "1": kVK_ANSI_1, "2": kVK_ANSI_2, "3": kVK_ANSI_3, "4": kVK_ANSI_4, "5": kVK_ANSI_5, "6": kVK_ANSI_6, "7": kVK_ANSI_7, "8": kVK_ANSI_8, "9": kVK_ANSI_9,
        ";": kVK_ANSI_Semicolon, "/": kVK_ANSI_Slash, ",": kVK_ANSI_Comma, ".": kVK_ANSI_Period, "'": kVK_ANSI_Quote, "[": kVK_ANSI_LeftBracket, "]": kVK_ANSI_RightBracket, "\\": kVK_ANSI_Backslash, "-": kVK_ANSI_Minus, "=": kVK_ANSI_Equal,
        "f1": kVK_F1, "f2": kVK_F2, "f3": kVK_F3, "f4": kVK_F4, "f5": kVK_F5, "f6": kVK_F6, "f7": kVK_F7, "f8": kVK_F8, "f9": kVK_F9, "f10": kVK_F10]
    init() {
        var kind = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, event, me in
            var id = EventHotKeyID()
            GetEventParameter(event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID), nil, MemoryLayout<EventHotKeyID>.size, nil, &id)
            Unmanaged<LeetKeys>.fromOpaque(me!).takeUnretainedValue().press(Int(id.id))
            return noErr
        }, 1, &kind, Unmanaged.passUnretained(self).toOpaque(), nil)
    }
    private func press(_ i: Int) {
        guard i < commands.count else { return }
        let c = commands[i]
        leet(c) { said in
            (NSApp.delegate as? Core)?.look()
            if ["toggle", "next", "glow", "kind", "last"].contains(c[0]), let line = said.split(separator: "\n").last { self.hud.show(String(line)) }
        }
    }
    private func drop() { keys.forEach { if let k = $0 { UnregisterEventHotKey(k) } }; keys = [] }
    func update() {
        let front = NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundleID
        if front, Date().timeIntervalSince(looked) > 3 {     // the file changed?
            looked = Date()
            let d = (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date
            if d != stamp { stamp = d; drop() }
        }
        if front, keys.isEmpty {
            commands = []
            for l in ((try? String(contentsOfFile: file, encoding: .utf8)) ?? "").split(separator: "\n") where !l.hasPrefix("#") {
                guard let eq = l.range(of: " = "), let bar = l.range(of: " | ", range: eq.upperBound..<l.endIndex) else { continue }
                let command = l[eq.upperBound..<bar.lowerBound].split(separator: " ").map(String.init)
                if command.isEmpty || command == ["-"] { continue }
                let parts = l[..<eq.lowerBound].lowercased().split(separator: "+").map(String.init)
                var mods = 0
                for m in parts.dropLast() { mods |= ["cmd": cmdKey, "opt": optionKey, "shift": shiftKey, "ctrl": controlKey][m] ?? 0 }
                guard let last = parts.last, let code = LeetKeys.codes[last], mods & (cmdKey | controlKey | optionKey) != 0 || last.count > 1 else { note("leet-keys: not understood: \(l)"); continue }
                var ref: EventHotKeyRef?
                let e = RegisterEventHotKey(UInt32(code), UInt32(mods), EventHotKeyID(signature: 0x57415645, id: UInt32(commands.count)), GetApplicationEventTarget(), 0, &ref)
                if e != noErr { note("key \(l) not available (\(e))") }
                keys.append(ref); commands.append(command)
            }
        } else if !front, !keys.isEmpty { drop() }
    }
}
