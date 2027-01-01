// The small gray x in the top right corner of every Ghostty block (split).
import Cocoa

let size: CGFloat = 18

final class CloseButton: NSView {
    var action: () -> Void = {}
    var hover = false, down = false
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways], owner: self))
    }
    override func mouseEntered(with event: NSEvent) { hover = true; needsDisplay = true }
    override func mouseExited(with event: NSEvent) { hover = false; needsDisplay = true }
    override func mouseDown(with event: NSEvent) { down = true; needsDisplay = true }
    override func mouseUp(with event: NSEvent) {
        let hit = down && bounds.contains(convert(event.locationInWindow, from: nil))
        down = false; needsDisplay = true
        if hit { action() }
    }
    override func draw(_ dirty: NSRect) {
        // A round glass button: gray, turning red with a bright rim under the mouse.
        let disc = NSBezierPath(ovalIn: bounds.insetBy(dx: 0.75, dy: 0.75))
        let c: (NSColor, NSColor) = down ? (NSColor(red: 0.55, green: 0.16, blue: 0.16, alpha: 1), NSColor(red: 0.72, green: 0.24, blue: 0.22, alpha: 1))
            : hover ? (NSColor(red: 1, green: 0.46, blue: 0.42, alpha: 1), NSColor(red: 0.78, green: 0.2, blue: 0.2, alpha: 1))
            : (NSColor(white: 0.5, alpha: 1), NSColor(white: 0.27, alpha: 1))
        NSGradient(starting: c.0, ending: c.1)?.draw(in: disc, angle: -90)
        NSGraphicsContext.saveGraphicsState(); disc.addClip()
        NSColor(white: 1, alpha: hover ? 0.3 : 0.16).setFill()
        NSBezierPath(ovalIn: NSRect(x: bounds.minX + 3, y: bounds.midY + 1.5, width: bounds.width - 6, height: bounds.height / 2 - 3)).fill()
        NSGraphicsContext.restoreGraphicsState()
        NSColor(white: 1, alpha: hover ? 0.75 : 0.22).setStroke(); disc.lineWidth = hover ? 1.2 : 0.8; disc.stroke()
        let x = NSBezierPath(), r = bounds.insetBy(dx: 6, dy: 6)
        x.move(to: NSPoint(x: r.minX, y: r.minY)); x.line(to: NSPoint(x: r.maxX, y: r.maxY))
        x.move(to: NSPoint(x: r.minX, y: r.maxY)); x.line(to: NSPoint(x: r.maxX, y: r.minY))
        x.lineWidth = 1.6; x.lineCapStyle = .round
        NSColor(white: hover ? 1 : 0.9, alpha: 1).setStroke(); x.stroke()
    }
    override func isAccessibilityElement() -> Bool { true }
    override func accessibilityRole() -> NSAccessibility.Role? { .button }
    override func accessibilityLabel() -> String? { "Close block" }
    override func accessibilityPerformPress() -> Bool { DispatchQueue.main.async { self.action() }; return true }
}

extension Closer {
    func makeButton(_ index: Int) -> NSPanel {
        let v = CloseButton(frame: NSRect(x: 0, y: 0, width: size, height: size))
        v.toolTip = "Close this block"
        v.action = { [weak self] in self?.close(index) }
        return makePanel(v)
    }

    func close(_ index: Int) {
        guard !busy, index < shown.count else { return }
        guard still(shown) else { NSSound.beep(); return update() }       // you changed tabs, and this x was for the one before
        busy = true
        let all = shown, pane = all[index]
        let before = all.first { attr($0.text, "AXFocused") as? Bool == true }
        AXUIElementSetAttributeValue(pane.text, "AXFocused" as CFString, kCFBooleanTrue)
        DispatchQueue.global().async {
            // Two independent answers to "which block is this?": the one that now has
            // the focus, and the one at the same place in Ghostty's list. Both must agree.
            var id = "", tty = ""
            for _ in 0..<5 where id.isEmpty {
                usleep(60_000)
                let r = osa("""
                    on run argv
                      set n to (item 1 of argv) as integer
                      tell application id "com.mitchellh.ghostty"
                        set t to selected tab of front window
                        set f to focused terminal of t
                        if (count of terminals of t) is not ((item 2 of argv) as integer) then return ""
                        if (id of f) is not (id of terminal n of t) then return ""
                        return (id of f) & linefeed & (tty of f)
                      end tell
                    end run
                    """, [String(index + 1), String(all.count)]).split(separator: "\n").map(String.init)
                if r.count == 2, still(all) { id = r[0]; tty = r[1] }
            }
            if id.isEmpty { NSSound.beep() } else {
                // Widget blocks close at once. For a shell, Ghostty asks first if a program is running in it.
                let running = programs(tty)
                let widget = running.contains("/leet _run ") || running.contains("/leet _bar")
                _ = osa("""
                    on run argv
                      tell application id "com.mitchellh.ghostty"
                        repeat with q in terminals of selected tab of front window
                          if (id of q) is (item 1 of argv) then
                            \(widget ? "close q" : "perform action \"close_surface\" on q")
                            return
                          end if
                        end repeat
                      end tell
                    end run
                    """, [id])
                if widget, let b = before, !CFEqual(b.text, pane.text) {
                    usleep(150_000)
                    AXUIElementSetAttributeValue(b.text, "AXFocused" as CFString, kCFBooleanTrue)
                }
            }
            DispatchQueue.main.async { self.busy = false; self.update() }
        }
    }
}
