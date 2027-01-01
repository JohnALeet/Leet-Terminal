// A gray arrow grip on every edge between blocks, to drag them bigger or smaller.
import Cocoa

let showGrips = false   // grips between blocks: written but not tested, so off

/// A grip on the edge between two blocks. Ghostty can already drag that edge, but
/// only by an unmarked strip 7 points wide. Pressing the grip presses the edge
/// underneath, and from there Ghostty follows the mouse itself.
final class Grip: NSView {
    var sideways = true { didSet { if oldValue != sideways { needsDisplay = true } } }
    var grab: () -> Void = {}
    private var hover = false
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways], owner: self))
    }
    override func mouseEntered(with event: NSEvent) { hover = true; needsDisplay = true }
    override func mouseExited(with event: NSEvent) { hover = false; needsDisplay = true }
    override func mouseDown(with event: NSEvent) { grab() }
    override func draw(_ dirty: NSRect) {
        NSColor(white: hover ? 0.48 : 0.34, alpha: 1).setFill()
        NSBezierPath(roundedRect: bounds, xRadius: 5, yRadius: 5).fill()
        let p = NSBezierPath(), c = NSPoint(x: bounds.midX, y: bounds.midY), a: CGFloat = 6, b: CGFloat = 3
        func at(_ along: CGFloat, _ across: CGFloat) -> NSPoint {
            sideways ? NSPoint(x: c.x + along, y: c.y + across) : NSPoint(x: c.x + across, y: c.y + along)
        }
        p.move(to: at(-a, 0)); p.line(to: at(a, 0))
        for s in [-1.0, 1.0] as [CGFloat] {
            p.move(to: at(s * (a - b), b)); p.line(to: at(s * a, 0)); p.line(to: at(s * (a - b), -b))
        }
        p.lineWidth = 1.6; p.lineCapStyle = .round; p.lineJoinStyle = .round
        NSColor(white: hover ? 1 : 0.88, alpha: 1).setStroke(); p.stroke()
    }
}

extension Closer {
    func makeGrip() -> NSPanel {
        let v = Grip(frame: NSRect(x: 0, y: 0, width: 18, height: 34)), p = makePanel(v)
        v.toolTip = "Drag to resize"
        v.grab = { [weak self, weak p] in
            guard let self = self, let p = p, self.dragging == nil else { return }
            p.ignoresMouseEvents = true           // let the mouse through to Ghostty's own edge
            let top = NSScreen.screens.first?.frame.maxY ?? 0
            let spot = CGPoint(x: p.frame.midX, y: top - p.frame.midY)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.03) {
                guard NSEvent.pressedMouseButtons & 1 == 1 else { p.ignoresMouseEvents = false; return }
                CGEvent(mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: spot, mouseButton: .left)?.post(tap: .cghidEventTap)
                let t = Timer(timeInterval: 0.03, repeats: true) { t in     // keep up with the edge
                    self.update()
                    if NSEvent.pressedMouseButtons & 1 == 0 { t.invalidate(); self.dragging = nil; p.ignoresMouseEvents = false }
                }
                RunLoop.main.add(t, forMode: .common); self.dragging = t
            }
        }
        return p
    }
}
