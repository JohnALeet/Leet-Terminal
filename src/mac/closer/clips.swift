// The paperclip on every text box, and what it attaches.
import Cocoa

/// The paperclip at the start of a text box. It lights up under the mouse, and only a click opens it.
final class ClipButton: NSView {
    var action: () -> Void = {}, over: (Bool) -> Void = { _ in }
    var hover = false, down = false
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { false }
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways], owner: self))
    }
    func lit(_ on: Bool) { if hover != on { hover = on; needsDisplay = true; over(on) } }
    override func mouseEntered(with event: NSEvent) { lit(true); NSCursor.pointingHand.set() }
    override func mouseExited(with event: NSEvent) { lit(false); NSCursor.arrow.set() }
    override func mouseDown(with event: NSEvent) { down = true; needsDisplay = true }
    override func mouseUp(with event: NSEvent) {
        let hit = down && bounds.contains(convert(event.locationInWindow, from: nil))
        down = false; needsDisplay = true
        if hit { action() }
    }
    override func draw(_ dirty: NSRect) {
        let accent = themeColour("cursor-color", .systemGreen), back = themeColour("background", .black)
        let shape = NSBezierPath(roundedRect: bounds.insetBy(dx: 1, dy: 1), xRadius: 6, yRadius: 6)
        back.setFill(); shape.fill()
        (hover ? (down ? accent.blended(withFraction: 0.25, of: .black) ?? accent : accent) : accent.withAlphaComponent(0.16)).setFill(); shape.fill()
        (hover ? NSColor.white : accent.withAlphaComponent(0.55)).setStroke(); shape.lineWidth = hover ? 1.5 : 1; shape.stroke()
        let look = NSImage.SymbolConfiguration(pointSize: 12, weight: .bold).applying(.init(paletteColors: [hover ? back : accent]))
        if let i = NSImage(systemSymbolName: "paperclip", accessibilityDescription: "Attach")?.withSymbolConfiguration(look) {
            i.draw(in: NSRect(x: bounds.midX - i.size.width / 2, y: bounds.midY - i.size.height / 2, width: i.size.width, height: i.size.height))
        }
    }
    override func isAccessibilityElement() -> Bool { true }
    override func accessibilityRole() -> NSAccessibility.Role? { .button }
    override func accessibilityLabel() -> String? { "Attach files" }
    override func accessibilityPerformPress() -> Bool { DispatchQueue.main.async { self.action() }; return true }
}

final class Clips {
    struct Block { let text: AXUIElement; let id: String; let tty: String; let ours: Bool }
    private var panels: [NSPanel] = [], blocks: [Block] = [], asking = false, asked = Date.distantPast, tip: NSPanel?
    weak var closer: Closer?
    func contains(_ p: NSPoint) -> Bool { panels.contains { $0.isVisible && $0.frame.contains(p) } }

    /// Which terminal each block is. Asked again only when the blocks in front change.
    private func learn(_ panes: [Pane]) {
        guard !asking, Date().timeIntervalSince(asked) > 0.5 else { return }
        asking = true; asked = Date()
        DispatchQueue.global().async {
            let rows = osa("""
                tell application id "com.mitchellh.ghostty"
                  set o to ""
                  repeat with x in terminals of selected tab of front window
                    set o to o & (id of x) & " " & (tty of x) & linefeed
                  end repeat
                  return o
                end tell
                """).split(separator: "\n").map { $0.split(separator: " ").map(String.init) }.filter { $0.count == 2 }
            let ours = rows.map { programs($0[1]).contains("/leet _") }
            DispatchQueue.main.async {
                self.asking = false
                guard rows.count == panes.count, still(panes) else { return }
                self.blocks = zip(panes, zip(rows, ours)).map { Block(text: $0.text, id: $1.0[0], tty: $1.0[1], ours: $1.1) }
            }
        }
    }

    func update(_ panes: [Pane]) {
        var spots: [(NSRect, Block)] = []
        if setting("attach-button", "on") == "on", !panes.isEmpty {
            let mine = panes.map { p in blocks.first { CFEqual($0.text, p.text) } }
            if mine.contains(where: { $0 == nil }) || Date().timeIntervalSince(asked) > 15 { learn(panes) }
            let top = NSScreen.screens.first?.frame.maxY ?? 0, scale = NSScreen.main?.backingScaleFactor ?? 2
            for (pane, b) in zip(panes, mine) {
                guard let b = b, !b.ours else { continue }
                let fd = Darwin.open(b.tty, O_RDONLY | O_NOCTTY | O_NONBLOCK)
                guard fd >= 0 else { continue }
                var z = winsize(); let ok = ioctl(fd, TIOCGWINSZ, &z); Darwin.close(fd)
                guard ok == 0, z.ws_row > 0, z.ws_col > 0, z.ws_ypixel > 0, let text = attr(pane.text, "AXValue") as? String,
                      let row = textBoxRow(text, rows: Int(z.ws_row)) else { continue }
                let high = CGFloat(z.ws_ypixel) / CGFloat(z.ws_row) / scale, wide = CGFloat(z.ws_xpixel) / CGFloat(z.ws_col) / scale
                let x = pane.frame.minX + max(0, pane.frame.width - wide * CGFloat(z.ws_col)) / 2
                let y = pane.frame.minY + max(0, pane.frame.height - high * CGFloat(z.ws_row)) / 2 + (CGFloat(row) + 0.5) * high
                let side = min(26, high + 3), right = x + wide * 2 - 1           // it ends just before the words
                spots.append((NSRect(x: (right - side).rounded(), y: (top - y - side / 2).rounded(), width: side, height: side), b))
            }
        }
        while panels.count < spots.count {
            let v = ClipButton(frame: NSRect(x: 0, y: 0, width: 24, height: 24)); v.autoresizingMask = [.width, .height]
            panels.append(closer!.makePanel(v))
        }
        for (i, p) in panels.enumerated() {
            guard let v = p.contentView as? ClipButton else { continue }
            guard i < spots.count else { if p.isVisible { v.lit(false); p.orderOut(nil) }; continue }
            let (f, b) = spots[i]
            v.action = { [weak self, weak p] in if let self = self, let p = p { self.menu(b.id, NSPoint(x: p.frame.minX, y: p.frame.maxY + 4)) } }
            v.over = { [weak self, weak p] on in self?.hint(on ? p : nil) }
            if p.frame != f { p.setFrame(f, display: true) }
            if !p.isVisible { p.orderFrontRegardless() }
            v.needsDisplay = true
        }
    }

    /// "Attach files", just above the button while the mouse is on it.
    private func hint(_ over: NSPanel?) {
        tip?.orderOut(nil); tip = nil
        guard let over = over, finder == nil else { return }
        let label = NSTextField(labelWithString: "Click to attach a file, picture or folder   ⌘U")
        label.font = .systemFont(ofSize: 12, weight: .medium); label.textColor = .white; label.sizeToFit()
        let v = NSView(frame: NSRect(x: 0, y: 0, width: label.frame.width + 20, height: 26)); v.wantsLayer = true
        v.layer?.backgroundColor = NSColor(white: 0.08, alpha: 0.96).cgColor; v.layer?.cornerRadius = 7
        v.layer?.borderWidth = 1; v.layer?.borderColor = themeColour("cursor-color", .systemGreen).cgColor
        label.setFrameOrigin(NSPoint(x: 10, y: (26 - label.frame.height) / 2)); v.addSubview(label)
        let p = closer!.makePanel(v); p.ignoresMouseEvents = true
        p.setFrameOrigin(NSPoint(x: over.frame.minX, y: over.frame.maxY + 5)); p.orderFrontRegardless(); tip = p
    }

    /// The paths go into the text box of that terminal, and you are back where you were typing.
    private func give(_ id: String, _ paths: [String]) {
        _ = ghosttyApp()                                   // it sets ghosttyPID
        NSRunningApplication(processIdentifier: ghosttyPID)?.activate()
        guard !paths.isEmpty else { return }
        note("attach: \(paths.count) for \(id)")
        let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/leet")
        p.arguments = ["_put", id] + paths
        p.standardInput = FileHandle.nullDevice; p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
        try? p.run()
    }
    private func newFile() -> String {
        let folder = NSHomeDirectory() + "/.local/share/leet-blocks/attached", f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"
        try? FileManager.default.createDirectory(atPath: folder, withIntermediateDirectories: true)
        return folder + "/picture-" + f.string(from: Date()) + ".png"
    }
    static func recent() -> [URL] {
        let fm = FileManager.default
        var all: [(Date, URL)] = []
        for d in ["Downloads", "Desktop", "Pictures"] {
            for u in (try? fm.contentsOfDirectory(at: fm.homeDirectoryForCurrentUser.appendingPathComponent(d), includingPropertiesForKeys: [.contentModificationDateKey], options: .skipsHiddenFiles)) ?? [] {
                if let t = try? u.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate { all.append((t, u)) }
            }
        }
        return all.sorted { $0.0 > $1.0 }.prefix(40).map { $0.1 }
    }

    private var finder: AttachWindow?
    func menu(_ id: String, _ at: NSPoint) {
        hint(nil)
        if let f = finder { f.close(); if f.id == id { return } }           // a second click closes it
        let f = AttachWindow(id, at)
        f.give = { [weak self] paths in self?.give(id, paths) }
        f.newFile = newFile
        f.gone = { [weak self, weak f] in if self?.finder === f { self?.finder = nil } }
        finder = f; f.makeKeyAndOrderFront(nil)
    }

    /// Cmd U, or the widget bar's button: "leet attach" leaves the terminal's id in a file.
    func called() {
        let file = NSHomeDirectory() + "/.cache/leet-blocks/attach-now"
        guard let id = try? String(contentsOfFile: file, encoding: .utf8) else { return }
        try? FileManager.default.removeItem(atPath: file)
        let i = blocks.firstIndex { $0.id == id.trimmingCharacters(in: .whitespacesAndNewlines) }
        let spot = i == nil ? nil : panels.first { $0.isVisible }
        menu(id.trimmingCharacters(in: .whitespacesAndNewlines), spot.map { NSPoint(x: $0.frame.minX, y: $0.frame.maxY + 4) } ?? NSEvent.mouseLocation)
    }
}
