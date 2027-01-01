// The title bar: its buttons, and the menu of a tab.
import Cocoa

/// Three buttons at the right end of the title bar: back to the main menu, a new tab, and the widget bar on or off.
final class TabButtons: NSView {
    static let one: CGFloat = 26, back: CGFloat = 66
    static let open: CGFloat = 66                          // the second button while the bar is closed: it says Tools
    static func width(_ barIsOpen: Bool) -> CGFloat { back + one + (barIsOpen ? one : open) }
    var barIsOpen = false { didSet { if oldValue != barIsOpen { needsDisplay = true } } }
    var menuAt: () -> Void = {}
    private var hover = -1, down = -1
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
    private func which(_ e: NSEvent) -> Int {
        let p = convert(e.locationInWindow, from: nil)
        return !bounds.contains(p) ? -1 : p.x < TabButtons.back ? 2 : p.x < TabButtons.back + TabButtons.one ? 0 : 1
    }
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .mouseMoved, .activeAlways], owner: self))
    }
    private func point(_ i: Int) {
        if i != hover { hover = i; needsDisplay = true; toolTip = i == 0 ? "New tab (Cmd T)" : i == 1 ? (barIsOpen ? "Hide the tools" : "Bring the tools back") : i == 2 ? "Back to the main menu (Cmd Shift M)" : nil }
    }
    override func mouseEntered(with event: NSEvent) { point(which(event)) }
    override func mouseMoved(with event: NSEvent) { point(which(event)) }
    override func mouseExited(with event: NSEvent) { point(-1) }
    override func mouseDown(with event: NSEvent) { down = which(event); needsDisplay = true }
    override func mouseUp(with event: NSEvent) {
        let hit = which(event) == down ? down : -1
        down = -1; needsDisplay = true
        if hit == 0 { newTab() } else if hit == 1 { leet(["bar"]) } else if hit == 2 { leet(["back"]) }
    }
    override func rightMouseDown(with event: NSEvent) { menuAt() }
    override func draw(_ dirty: NSRect) {
        let green = NSColor(red: 110 / 255, green: 214 / 255, blue: 88 / 255, alpha: 1)
        for i in 0..<3 {
            let named = i == 2 || i == 1 && !barIsOpen
            let r = NSRect(x: (i == 2 ? 0 : TabButtons.back + CGFloat(i) * TabButtons.one) + 2, y: (bounds.height - 20) / 2, width: i == 2 ? TabButtons.back - 4 : named ? TabButtons.open - 4 : 22, height: 20)
            let back = NSBezierPath(roundedRect: r, xRadius: 6, yRadius: 6)
            NSColor(white: 0.16, alpha: 0.92).setFill(); back.fill()
            (down == i ? green.withAlphaComponent(0.55) : hover == i ? green.withAlphaComponent(0.3) : NSColor(white: 1, alpha: 0.06)).setFill(); back.fill()
            (hover == i ? green : NSColor(white: 1, alpha: 0.18)).setStroke(); back.lineWidth = 1; back.stroke()
            let c = NSPoint(x: named ? r.minX + 12 : r.midX, y: r.midY), ink = hover == i ? NSColor.white : i == 1 && barIsOpen ? green : NSColor(white: 0.85, alpha: 1)
            if i == 0 {
                let p = NSBezierPath(); p.lineWidth = 1.7; p.lineCapStyle = .round
                p.move(to: NSPoint(x: c.x - 4.5, y: c.y)); p.line(to: NSPoint(x: c.x + 4.5, y: c.y))
                p.move(to: NSPoint(x: c.x, y: c.y - 4.5)); p.line(to: NSPoint(x: c.x, y: c.y + 4.5))
                ink.setStroke(); p.stroke()
            } else if i == 2 {                                            // an arrow to the left, and its name
                let p = NSBezierPath(); p.lineWidth = 1.7; p.lineCapStyle = .round; p.lineJoinStyle = .round
                p.move(to: NSPoint(x: c.x + 2, y: c.y - 4.5)); p.line(to: NSPoint(x: c.x - 2.5, y: c.y)); p.line(to: NSPoint(x: c.x + 2, y: c.y + 4.5))
                ink.setStroke(); p.stroke()
                let t = NSAttributedString(string: "Menu", attributes: [.font: NSFont.systemFont(ofSize: 11.5, weight: .medium), .foregroundColor: ink])
                t.draw(at: NSPoint(x: r.minX + 21, y: r.midY - t.size().height / 2))
            } else {                                                      // a window with a bar of buttons at its right
                let w = NSBezierPath(roundedRect: NSRect(x: c.x - 6.5, y: c.y - 5, width: 13, height: 10), xRadius: 2, yRadius: 2)
                ink.setStroke(); w.lineWidth = 1.3; w.stroke()
                ink.setFill()
                for y in [-3.2, -0.8, 1.6] as [CGFloat] { NSRect(x: c.x + 2.4, y: c.y + y, width: 2.6, height: 1.5).fill() }
                if named {
                    let t = NSAttributedString(string: "Tools", attributes: [.font: NSFont.systemFont(ofSize: 11.5, weight: .medium), .foregroundColor: ink])
                    t.draw(at: NSPoint(x: r.minX + 23, y: r.midY - t.size().height / 2))
                }
            }
        }
    }
    override func isAccessibilityElement() -> Bool { true }
    override func accessibilityRole() -> NSAccessibility.Role? { .group }
    override func accessibilityLabel() -> String? { "Back to the main menu, new tab, and widget bar" }
}

extension Closer {
    /// The tab under the mouse, if there are several.
    func tab(at point: CGPoint) -> AXUIElement? {
        guard let front = NSWorkspace.shared.frontmostApplication, front.bundleIdentifier == bundleID,
              let w = element(AXUIElementCreateApplication(front.processIdentifier), "AXFocusedWindow") else { return nil }
        func find(_ e: AXUIElement, _ depth: Int) -> AXUIElement? {
            if role(e) == "AXRadioButton", frame(e).contains(point) { return e }
            if depth < 6, ["AXTabGroup", "AXToolbar", "AXGroup", "AXWindow"].contains(role(e)) { for c in children(e) { if let f = find(c, depth + 1) { return f } } }
            return nil
        }
        return find(w, 0)
    }

    func menu(_ point: CGPoint) {
        let other = tab(at: point).flatMap { attr($0, "AXValue") as? Int == 1 ? nil : $0 }
        if let other = other { AXUIElementPerformAction(other, "AXPress" as CFString) }   // it is about the tab you clicked
        DispatchQueue.main.asyncAfter(deadline: .now() + (other == nil ? 0 : 0.35)) {
            self.update()
            let m = NSMenu(); m.autoenablesItems = false
            func add(_ title: String, _ on: Bool? = nil, _ run: @escaping () -> Void) {
                let i = Item(title, run); i.state = on == true ? .on : .off; m.addItem(i)
            }
            func ghostty(_ action: String) { DispatchQueue.global().async { _ = osa("on run argv\ntell application id \"com.mitchellh.ghostty\" to perform action (item 1 of argv) on focused terminal of selected tab of front window\nend run", [action]) } }
            add("Back to the main menu") { leet(["back"]) }
            m.addItem(.separator())
            add("Widget bar", self.barIsOpen) { leet(["bar"]) }
            add("Widget bar in every new tab", setting("start", "on") == "on") { leet(["start", setting("start", "on") == "on" ? "off" : "on"]) }
            m.addItem(.separator())
            add("New tab") { newTab() }
            add("Rename tab…") { ghostty("prompt_tab_title") }
            add("Close tab…") { ghostty("close_tab:this") }
            m.addItem(.separator())
            add("Go back to a chat…") { leet(["resume"]) }
            add("Shape of your tabs…") { leet(["layout"]) }
            add("Settings…") { leet(["settings"]) }
            m.addItem(.separator())
            add("Show these buttons on the title bar", setting("tab-buttons", "on") == "on") { leet(["tabs", setting("tab-buttons", "on") == "on" ? "buttons-off" : "buttons-on"]) }
            let top = NSScreen.screens.first?.frame.maxY ?? 0
            m.popUp(positioning: nil, at: NSPoint(x: point.x, y: top - point.y), in: nil)
        }
    }
    final class Item: NSMenuItem {
        let run: () -> Void
        init(_ title: String, _ run: @escaping () -> Void) { self.run = run; super.init(title: title, action: #selector(go), keyEquivalent: ""); target = self }
        required init(coder: NSCoder) { fatalError() }
        @objc func go() { run() }
    }

    /// Keep the two buttons at the right end of the title bar.
    func placeTabs(_ window: AXUIElement?, _ panes: [Pane]) {
        guard let window = window, let first = panes.map({ $0.frame.minY }).min() else { titleBar = .zero; tabs?.orderOut(nil); return }
        let w = frame(window), high = first - w.minY
        titleBar = high > 12 && high < 90 ? CGRect(x: w.minX, y: w.minY, width: w.width, height: high) : .zero
        barIsOpen = panes.count > 1 && panes.contains { $0.frame.width < 170 && $0.frame.height > w.height * 0.4 }
        guard titleBar != .zero, setting("tabs", "on") == "on", setting("tab-buttons", "on") == "on" else { tabs?.orderOut(nil); return }
        let size = NSSize(width: TabButtons.width(barIsOpen), height: 24)
        let p = tabs ?? {
            let v = TabButtons(frame: NSRect(origin: .zero, size: size))
            v.menuAt = { [weak self] in if let l = CGEvent(source: nil)?.location { self?.menu(l) } }
            let n = makePanel(v); n.acceptsMouseMovedEvents = true; tabs = n; return n
        }()
        (p.contentView as? TabButtons)?.barIsOpen = barIsOpen
        let top = NSScreen.screens.first?.frame.maxY ?? 0
        let o = NSPoint(x: (w.maxX - size.width - 8).rounded(), y: (top - w.minY - high / 2 - size.height / 2).rounded())
        if p.frame.origin != o || p.frame.size != size { p.setFrame(NSRect(origin: o, size: size), display: true) }
        if !p.isVisible { p.orderFrontRegardless() }
    }
}
