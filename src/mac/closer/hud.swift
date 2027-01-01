// The words that a shortcut shows.
import Cocoa

/// A few words in the middle of the window for a moment: what a key just turned on or off.
final class Hud {
    private var panel: NSPanel?, gone: DispatchWorkItem?
    func show(_ text: String) {
        gone?.cancel(); panel?.orderOut(nil)
        let label = NSTextField(labelWithString: text)
        label.font = .systemFont(ofSize: 17, weight: .semibold); label.textColor = .white; label.sizeToFit()
        let size = NSSize(width: label.frame.width + 44, height: 48)
        let v = NSView(frame: NSRect(origin: .zero, size: size)); v.wantsLayer = true
        v.layer?.backgroundColor = NSColor(white: 0.08, alpha: 0.92).cgColor; v.layer?.cornerRadius = 14
        v.layer?.borderWidth = 1; v.layer?.borderColor = NSColor(red: 0.43, green: 0.84, blue: 0.35, alpha: 0.8).cgColor
        label.setFrameOrigin(NSPoint(x: 22, y: (48 - label.frame.height) / 2)); v.addSubview(label)
        let p = NSPanel(contentRect: v.frame, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        p.isOpaque = false; p.backgroundColor = .clear; p.level = .statusBar; p.ignoresMouseEvents = true; p.contentView = v; p.isReleasedWhenClosed = false
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .transient]
        let s = (NSScreen.main ?? NSScreen.screens[0]).visibleFrame
        p.setFrameOrigin(NSPoint(x: s.midX - size.width / 2, y: s.minY + s.height * 0.16))
        p.orderFrontRegardless(); panel = p
        let g = DispatchWorkItem { NSAnimationContext.runAnimationGroup({ $0.duration = 0.3; p.animator().alphaValue = 0 }) { p.orderOut(nil) } }
        gone = g; DispatchQueue.main.asyncAfter(deadline: .now() + 1.6, execute: g)
    }
}
