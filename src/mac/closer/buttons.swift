// The part "buttons": all that floats over Ghostty's front window and all that a click does. The x on each block, the
// buttons and the menu on the title bar, the paperclip with its window, the bars' light, and the question about the battery.
// Ghostty has no such buttons, so this floats real ones over its front window. They share what this file finds on the
// screen (update), so they are one part; each has a file of its own.
import Cocoa

let testing = getenv("LEET_CLOSER_TEST") != nil   // show the buttons even when another app is in front

final class Closer: NSObject, NSApplicationDelegate {
    let power = Power()
    let clips = Clips()
    var buttons: [NSPanel] = [], grips: [NSPanel] = [], dragging: Timer?, shown: [Pane] = [], busy = false, tap: CFMachPort?, tabs: NSPanel?, titleBar = CGRect.zero, barIsOpen = false, waking: CGPoint?, pressed = CGPoint.zero
    var lone: [Pane] = []                                  // the only block of a tab: no x, but clicks count there too
    var inSight = "?"

    func applicationDidFinishLaunching(_ n: Notification) {
        clips.closer = self
        if !AXIsProcessTrusted() { note("buttons: started, but without the Accessibility permission that the shortcuts have") }
        Part.answer(update)
        keepLooking(update)
        power.watch()
        listen()
    }

    func makePanel(_ v: NSView) -> NSPanel {
        let p = NSPanel(contentRect: v.frame,
                        styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        p.isOpaque = false; p.backgroundColor = .clear; p.hasShadow = false
        p.level = .floating; p.hidesOnDeactivate = false; p.becomesKeyOnlyIfNeeded = true
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
        p.contentView = v
        return p
    }

    func update() {
        var now: [Pane] = [], edges: [CGRect] = [], window: AXUIElement?
        let front = testing ? runningGhostty()
                            : NSWorkspace.shared.frontmostApplication
        if let front = front, front.bundleIdentifier == bundleID {
            let app = AXUIElementCreateApplication(front.processIdentifier)
            AXUIElementSetMessagingTimeout(app, 0.3)
            if let w = element(app, "AXFocusedWindow") { window = w; (now, edges) = layout(w) }
        }
        placeTabs(window, now)
        if setting("motion", "on") == "on", setting("saver", "off") != "on" { tellBars(window, now.count) }
        clips.called(); clips.update(now)
        if !showGrips { edges = [] }
        lone = now.count == 1 ? now : []
        if now.count < 2 { now = []; edges = [] }              // a lone block has the tab's own x
        shown = now
        while buttons.count < now.count { buttons.append(makeButton(buttons.count)) }
        let top = NSScreen.screens.first?.frame.maxY ?? 0
        for (i, b) in buttons.enumerated() {
            guard i < now.count else { if b.isVisible { b.orderOut(nil) }; continue }
            let f = now[i].frame
            let o = NSPoint(x: f.maxX - size - 4, y: top - f.minY - size - 3)
            if b.frame.origin != o { b.setFrameOrigin(o) }
            if !b.isVisible { b.orderFrontRegardless() }
        }
        while grips.count < edges.count { grips.append(makeGrip()) }
        for (i, g) in grips.enumerated() {
            guard i < edges.count else { if g.isVisible { g.orderOut(nil) }; continue }
            let e = edges[i], sideways = e.width < e.height
            let s = sideways ? NSSize(width: 18, height: 34) : NSSize(width: 34, height: 18)
            let f = NSRect(x: (e.midX - s.width / 2).rounded(), y: (top - e.midY - s.height / 2).rounded(), width: s.width, height: s.height)
            (g.contentView as? Grip)?.sideways = sideways
            if g.frame != f { g.setFrame(f, display: true) }
            if !g.isVisible { g.orderFrontRegardless() }
        }
    }
}
