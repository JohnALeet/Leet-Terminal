// Puts a small gray x in the top right corner of every Ghostty block (split), and
// a gray arrow grip on every edge between blocks, to drag them bigger or smaller.
// Ghostty has no such buttons, so this floats real ones over its front window.
// Also makes the first click count: Ghostty uses up a click on an unfocused block
// just to focus it, so this focuses the block a moment before the click arrives.
// If another app was in front, that click only wakes Ghostty; on a widget block it
// is then repeated once.
// Started from leet.zsh inside Ghostty, whose Accessibility permission it uses.
// Build: swiftc -O closer.swift -o ~/.local/bin/leet-closer
import Cocoa
import Carbon.HIToolbox
import IOKit.ps

let bundleID = "com.mitchellh.ghostty"
let size: CGFloat = 18
let showGrips = false   // grips between blocks: written but not tested, so off
let testing = getenv("LEET_CLOSER_TEST") != nil   // show the buttons even when another app is in front

func note(_ text: String) {
    let path = NSHomeDirectory() + "/Library/Logs/leet-closer.log"
    let line = "\(Date().description(with: Locale(identifier: "en_US_POSIX"))) [\(getpid())] \(text)\n"
    let fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0o600)
    if fd >= 0 { _ = line.withCString { write(fd, $0, strlen($0)) }; close(fd) }
}

func attr(_ e: AXUIElement, _ k: String) -> AnyObject? {
    var v: AnyObject?
    return AXUIElementCopyAttributeValue(e, k as CFString, &v) == .success ? v : nil
}
func element(_ e: AXUIElement, _ k: String) -> AXUIElement? {
    guard let v = attr(e, k), CFGetTypeID(v) == AXUIElementGetTypeID() else { return nil }
    return (v as! AXUIElement)
}
func frame(_ e: AXUIElement) -> CGRect {
    var p = CGPoint.zero, s = CGSize.zero
    if let v = attr(e, "AXPosition") { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
    if let v = attr(e, "AXSize") { AXValueGetValue(v as! AXValue, .cgSize, &s) }
    return CGRect(origin: p, size: s)
}
func role(_ e: AXUIElement) -> String { attr(e, "AXRole") as? String ?? "" }
func children(_ e: AXUIElement) -> [AXUIElement] { attr(e, "AXChildren") as? [AXUIElement] ?? [] }

func label(_ e: AXUIElement) -> String { attr(e, "AXDescription") as? String ?? "" }

struct Pane { let text: AXUIElement; let frame: CGRect }

/// The blocks of a window, in Ghostty's own order (left before right, top before bottom),
/// and the edges between them.
func layout(_ window: AXUIElement) -> (panes: [Pane], edges: [CGRect]) {
    var found: [Pane] = [], edges: [CGRect] = []
    func walk(_ e: AXUIElement, _ depth: Int) {
        switch role(e) {
        case "AXScrollArea":
            if let t = children(e).first(where: { role($0) == "AXTextArea" }) { found.append(Pane(text: t, frame: frame(e))) }
        case "AXButton" where label(e).contains("split divider"): edges.append(frame(e))
        case "AXGroup" where depth < 40: children(e).forEach { walk($0, depth + 1) }
        default: break
        }
    }
    for c in children(window) {
        if role(c) == "AXSheet" { return ([], []) }      // a question is open: stay out of the way
        if role(c) == "AXGroup" { walk(c, 0) }
    }
    return (found, edges)
}

let repeated: Int64 = 0x57415645   // marks a click made here, so it is not handled twice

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

/// The settings that leet keeps ("tabs off" and so on), read again when they change.
var slowly = false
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

/// One picture behind each whole Ghostty window. Ghostty is half see-through, so
/// all its blocks lie on top of the same picture.
final class Backdrops {
    private var windows: [Int: NSWindow] = [:], moving = true, picture: (NSImage, Float)?, frames: [CGImage] = [], stamp: Date?, base = NSColor(white: 17 / 255, alpha: 1).cgColor
    private let folder = NSHomeDirectory() + "/.config/ghostty/backgrounds/"

    private func load() -> Bool {        // true if the picture has changed
        let file = folder + "now.txt"
        guard let d = (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date, d != stamp,
              let text = try? String(contentsOfFile: file, encoding: .utf8), let line = text.split(separator: "\n").first else { return false }
        stamp = d
        let part = line.split(separator: " ").map(String.init)
        guard part.count == 2, let image = NSImage(contentsOfFile: folder + part[0]), let strength = Float(part[1]) else { return false }
        if let b = text.split(separator: "\n").first(where: { $0.hasPrefix("base ") }), let v = UInt32(b.dropFirst(5), radix: 16) { base = NSColor(red: CGFloat(v >> 16 & 255) / 255, green: CGFloat(v >> 8 & 255) / 255, blue: CGFloat(v & 255) / 255, alpha: 1).cgColor }
        picture = (image, min(1, strength / 0.5))                    // Ghostty itself covers half
        // The moving version, made by animate.py: a loop at 8 frames a second.
        let loop = folder + "moving/" + (part[0] as NSString).deletingPathExtension + ".webp"
        let now = [kCGImageSourceShouldCacheImmediately: true] as CFDictionary
        if moving, strength > 0, let s = CGImageSourceCreateWithURL(URL(fileURLWithPath: loop) as CFURL, nil) {
            frames = (0..<CGImageSourceGetCount(s)).compactMap { CGImageSourceCreateImageAtIndex(s, $0, now) }
        } else { frames = [] }
        return true
    }

    private func paint(_ w: NSWindow, fade: Bool) {
        guard let picture = picture, let layer = w.contentView?.layer?.sublayers?.first else { return }
        if fade { let t = CATransition(); t.type = .fade; t.duration = 1.5; layer.add(t, forKey: "fade") }
        w.contentView?.layer?.backgroundColor = base
        layer.contents = picture.0; layer.opacity = picture.1
        layer.removeAnimation(forKey: "move")
        guard frames.count > 1, !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion else { return }
        let m = CAKeyframeAnimation(keyPath: "contents")
        m.values = frames; m.calculationMode = .discrete; m.duration = Double(frames.count) / 8; m.repeatCount = .infinity
        m.isRemovedOnCompletion = false; m.preferredFrameRateRange = CAFrameRateRange(minimum: 8, maximum: 10, preferred: 8)
        layer.add(m, forKey: "move")
    }

    /// Hold the picture still while another app is in front, to save power.
    private func play(_ on: Bool, _ layer: CALayer) {
        if on, layer.speed == 0 {
            let at = layer.timeOffset; layer.speed = 1; layer.timeOffset = 0; layer.beginTime = 0
            layer.beginTime = layer.convertTime(CACurrentMediaTime(), from: nil) - at
        } else if !on, layer.speed != 0 {
            layer.timeOffset = layer.convertTime(CACurrentMediaTime(), from: nil); layer.speed = 0
        }
    }

    private func make() -> NSWindow {
        let w = NSWindow(contentRect: .zero, styleMask: .borderless, backing: .buffered, defer: false)
        w.isOpaque = false; w.backgroundColor = .clear; w.hasShadow = false; w.ignoresMouseEvents = true
        w.isReleasedWhenClosed = false; w.animationBehavior = .none
        w.collectionBehavior = [.canJoinAllSpaces, .transient, .ignoresCycle, .fullScreenAuxiliary]
        let v = NSView(); v.wantsLayer = true; w.contentView = v
        v.layer?.backgroundColor = base
        v.layer?.cornerRadius = 16; v.layer?.masksToBounds = true
        let art = CALayer(); art.contentsGravity = .resizeAspectFill; art.magnificationFilter = .nearest; art.minificationFilter = .linear
        art.autoresizingMask = [.layerWidthSizable, .layerHeightSizable]; v.layer?.addSublayer(art)
        return w
    }

    func update() {
        // Fast mode: the wallpaper stands still too. (It is read again when that changes.)
        let moves = setting("motion", "on") == "on" && setting("saver", "off") != "on"
        if moves != moving { moving = moves; stamp = nil }
        if load() { windows.values.forEach { paint($0, fade: true) } }
        _ = ghosttyApp()
        // Every running copy: Ghostty.app and Leet Terminal.app share the app ID, and both may be open.
        let pids = Set(NSRunningApplication.runningApplications(withBundleIdentifier: bundleID).map { $0.processIdentifier })
        guard !pids.isEmpty else { return }
        let front = pids.contains(NSWorkspace.shared.frontmostApplication?.processIdentifier ?? -1)
        for w in windows.values { if let art = w.contentView?.layer?.sublayers?.first { play(front, art) } }
        let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
        let numbers = list.map { $0[kCGWindowNumber as String] as? Int ?? 0 }, top = NSScreen.screens.first?.frame.maxY ?? 0
        var seen = Set<Int>()
        for (i, info) in list.enumerated() where pids.contains(info[kCGWindowOwnerPID as String] as? pid_t ?? -1) {
            guard let b = info[kCGWindowBounds as String], let r = CGRect(dictionaryRepresentation: b as! CFDictionary),
                  r.width >= 300, r.height >= 150, (info[kCGWindowAlpha as String] as? Double ?? 1) > 0.5 else { continue }
            let id = numbers[i]; seen.insert(id)
            let w = windows[id] ?? { let n = make(); windows[id] = n; paint(n, fade: false); return n }()
            let f = NSRect(x: r.minX, y: top - r.maxY, width: r.width, height: r.height).insetBy(dx: 0.5, dy: 0.5)
            if w.frame != f {
                CATransaction.begin(); CATransaction.setDisableActions(true)
                w.setFrame(f, display: true); w.contentView?.layer?.sublayers?.first?.frame = CGRect(origin: .zero, size: f.size)
                CATransaction.commit()
            }
            let level = NSWindow.Level(rawValue: info[kCGWindowLayer as String] as? Int ?? 0)
            if w.level != level { w.level = level }
            if i + 1 >= numbers.count || numbers[i + 1] != w.windowNumber { w.order(.below, relativeTo: id) }
        }
        for (id, w) in windows where !seen.contains(id) { w.orderOut(nil); w.close(); windows[id] = nil }
    }
}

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
            (NSApp.delegate as? Closer)?.update()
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

/// Where the arrow of the text box is in the words of a block, or nil. In any program: the arrow
/// under a line across the screen, or else an arrow on the last lines (a shell). Not "❯ 1. Yes".
func textBoxRow(_ text: String, rows: Int) -> Int? {
    var lines = text.components(separatedBy: "\n")
    if lines.count > rows { lines = Array(lines.suffix(rows)) }
    func isArrow(_ i: Int) -> Bool {
        guard lines.indices.contains(i) else { return false }
        let l = lines[i].trimmingCharacters(in: CharacterSet(charactersIn: " \u{a0}│┃|"))
        return ["❯", "›"].contains(l.prefix(1)) && l.range(of: "^[❯›]\\s*[0-9]+[.)] ", options: .regularExpression) == nil
            && (lines[i].firstIndex { "❯›".contains($0) }.map { lines[i].distance(from: lines[i].startIndex, to: $0) } ?? 9) <= 2
    }
    func isLine(_ i: Int) -> Bool { lines.indices.contains(i) && lines[i].filter { "─━╌▔▁▄▀".contains($0) }.count > 11 }
    if let i = lines.indices.last(where: { isArrow($0) && isLine($0 - 1) }) { return i }
    guard let end = lines.indices.last(where: { !lines[$0].trimmingCharacters(in: .whitespaces).isEmpty }) else { return nil }
    return (max(0, end - 2)...end).last(where: isArrow)
}

/// The main menu (tools.zsh), if it is in the words of a block: how many rows from its last line to the last words
/// of all, both counted. A row that went on in the next one is one line here.
func menuRows(_ text: String, last words: String, cols: Int) -> Int? {
    var lines = text.components(separatedBy: "\n")
    while let l = lines.last, l.trimmingCharacters(in: .whitespaces).isEmpty { lines.removeLast() }
    let words = words.trimmingCharacters(in: .whitespacesAndNewlines)
    guard cols > 0, words.count > 7, let foot = lines.lastIndex(where: { $0.trimmingCharacters(in: .whitespaces) == words }) else { return nil }
    return lines[foot...].reduce(0) { $0 + max(1, ($1.count + cols - 1) / cols) }
}

/// Attach: a search bar, the recent files under it, and the other ways to choose. A Mac window, not a terminal.
final class AttachWindow: NSPanel, NSTableViewDataSource, NSTableViewDelegate, NSSearchFieldDelegate {
    let id: String
    var give: ([String]) -> Void = { _ in }, newFile: () -> String = { "" }, gone: () -> Void = {}
    private let field = NSSearchField(), table = NSTableView(), status = NSTextField(labelWithString: ""), attachButton = NSButton()
    private var files: [URL] = [], asked = 0, away: Any?, choosing = false
    override var canBecomeKey: Bool { true }

    init(_ id: String, _ at: NSPoint) {
        self.id = id
        let w: CGFloat = 560, h: CGFloat = 430, s = (NSScreen.screens.first { $0.frame.contains(at) } ?? NSScreen.main!).visibleFrame
        super.init(contentRect: NSRect(x: min(max(s.minX + 8, at.x), s.maxX - w - 8), y: min(max(s.minY + 8, at.y), s.maxY - h - 8), width: w, height: h),
                   styleMask: [.titled, .closable, .fullSizeContentView, .nonactivatingPanel], backing: .buffered, defer: false)
        title = "Attach"; titlebarAppearsTransparent = true; titleVisibility = .hidden; isMovableByWindowBackground = true
        level = .floating; isReleasedWhenClosed = false; hidesOnDeactivate = false; animationBehavior = .utilityWindow
        for b in [NSWindow.ButtonType.closeButton, .miniaturizeButton, .zoomButton] { standardWindowButton(b)?.isHidden = true }
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .transient]
        if themeColour("background", .black).brightnessComponent < 0.5 { appearance = NSAppearance(named: .darkAqua) }
        let accent = themeColour("cursor-color", .controlAccentColor)
        let v = NSVisualEffectView(frame: NSRect(x: 0, y: 0, width: w, height: h)); v.material = .menu; v.state = .active; contentView = v

        field.frame = NSRect(x: 14, y: h - 46, width: w - 28, height: 32); field.font = .systemFont(ofSize: 15); field.controlSize = .large
        field.placeholderString = "Search every file: a name, or words inside it"; field.delegate = self; field.sendsSearchStringImmediately = true
        v.addSubview(field)

        var x: CGFloat = 14
        func button(_ title: String, _ symbol: String, _ what: Selector) {
            let b = NSButton(title: title, target: self, action: what); b.bezelStyle = .rounded; b.image = NSImage(systemSymbolName: symbol, accessibilityDescription: nil); b.imagePosition = .imageLeading
            b.sizeToFit(); b.setFrameOrigin(NSPoint(x: x, y: h - 82)); x += b.frame.width + 6; v.addSubview(b)
        }
        button("Browse…", "folder", #selector(browse)); button("Screen picture", "camera.viewfinder", #selector(shot))
        if !copiedFiles().isEmpty || NSPasteboard.general.canReadObject(forClasses: [NSImage.self], options: nil) { button(copiedFiles().isEmpty ? "Copied picture" : "Copied files", "doc.on.clipboard", #selector(copied)) }

        let c = NSTableColumn(identifier: .init("file")); c.width = w - 50; table.addTableColumn(c); table.headerView = nil; table.rowHeight = 34
        table.dataSource = self; table.delegate = self; table.allowsMultipleSelection = true; table.backgroundColor = .clear; table.style = .inset
        table.target = self; table.action = #selector(clicked); table.doubleAction = #selector(attach)
        let scroll = NSScrollView(frame: NSRect(x: 6, y: 46, width: w - 12, height: h - 136)); scroll.documentView = table; scroll.hasVerticalScroller = true; scroll.drawsBackground = false
        v.addSubview(scroll)
        status.frame = NSRect(x: 16, y: 14, width: w - 150, height: 18); status.font = .systemFont(ofSize: 11); status.textColor = .secondaryLabelColor; v.addSubview(status)
        attachButton.title = "Attach"; attachButton.bezelStyle = .rounded; attachButton.bezelColor = accent; attachButton.target = self; attachButton.action = #selector(attach)
        attachButton.frame = NSRect(x: w - 114, y: 8, width: 100, height: 30); v.addSubview(attachButton)
        show(Clips.recent(), "Recent files. Click one, or Cmd click several, then Attach.")
        initialFirstResponder = field
        away = NSEvent.addGlobalMonitorForEvents(matching: .leftMouseDown) { [weak self] _ in if let self = self, !self.choosing { self.close() } }
    }

    private func show(_ new: [URL], _ words: String) { files = new; table.reloadData(); status.stringValue = words; attachButton.isEnabled = false }
    override func close() { asked += 1; if let a = away { NSEvent.removeMonitor(a); away = nil }; super.close(); gone() }
    override func cancelOperation(_ sender: Any?) { close() }
    private func done(_ paths: [String]) { let g = give; close(); g(paths) }

    // Searching: names first, then words inside files, with Spotlight.
    func controlTextDidChange(_ n: Notification) {
        asked += 1
        let me = asked, words = field.stringValue.trimmingCharacters(in: .whitespaces)
        if words.isEmpty { show(Clips.recent(), "Recent files. Click one, or Cmd click several, then Attach."); return }
        status.stringValue = "Looking…"
        DispatchQueue.global().asyncAfter(deadline: .now() + 0.2) {
            guard me == self.asked else { return }
            for inside in [false, true] {
                let found = AttachWindow.search(words, inside: inside)
                DispatchQueue.main.async {
                    guard me == self.asked else { return }
                    let picked = self.table.selectedRowIndexes
                    let all = inside ? self.files + found.filter { !self.files.contains($0) } : found
                    self.show(all, all.isEmpty ? (inside ? "Nothing found. Browse… shows every folder." : "Looking inside files…") : "\(all.count) found\(inside ? "" : ", still looking inside files…")")
                    if inside, !picked.isEmpty { self.table.selectRowIndexes(picked, byExtendingSelection: false) }
                }
            }
        }
    }
    static func search(_ words: String, inside: Bool) -> [URL] {
        if words.hasPrefix("/") || words.hasPrefix("~") {                    // a place: what is in it
            if inside { return [] }
            let full = (words as NSString).expandingTildeInPath + (words.hasSuffix("/") ? "/" : ""), folder = full.hasSuffix("/") ? full : (full as NSString).deletingLastPathComponent, start = full.hasSuffix("/") ? "" : (full as NSString).lastPathComponent.lowercased()
            return ((try? FileManager.default.contentsOfDirectory(at: URL(fileURLWithPath: folder), includingPropertiesForKeys: nil)) ?? []).filter { $0.lastPathComponent.lowercased().hasPrefix(start) }.sorted { $0.lastPathComponent.lowercased() < $1.lastPathComponent.lowercased() }
        }
        let each = words.split(separator: " ").map { $0.filter { !"\\\"*".contains($0) } }.filter { !$0.isEmpty }
        guard !each.isEmpty else { return [] }
        let query = each.map { inside ? "kMDItemTextContent == \"\($0)*\"cd" : "kMDItemFSName == \"*\($0)*\"cd" }.joined(separator: " && ")
        let p = Process(), o = Pipe(); p.executableURL = URL(fileURLWithPath: "/usr/bin/mdfind"); p.arguments = [query]; p.standardOutput = o; p.standardError = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return [] }
        DispatchQueue.global().asyncAfter(deadline: .now() + 8) { if p.isRunning { p.terminate() } }
        let paths = String(decoding: o.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self).split(separator: "\n").prefix(4000).map(String.init)
        let first = each[0].lowercased()
        func rank(_ s: String) -> (Int, Double) {
            let name = (s as NSString).lastPathComponent.lowercased()
            let dull = s.contains("/Library/") || s.hasPrefix("/Applications/") || s.hasPrefix("/System/") || s.hasPrefix("/usr/") || ["/node_modules/", "/site-packages/", "/__pycache__/", "/venv/", "-venv/", "/build/", "/."].contains { s.contains($0) }
            let t = (try? FileManager.default.attributesOfItem(atPath: s))?[.modificationDate] as? Date ?? .distantPast
            let whole = name.split { !$0.isLetter && !$0.isNumber }.contains { $0 == first }
            let near = ["/Desktop/", "/Downloads/", "/Documents/", "/Pictures/"].contains { s.hasPrefix(NSHomeDirectory() + $0) }
            return ((dull ? 8 : 0) + (name.contains(first) ? 0 : 4) + (whole ? 0 : 2) + (near ? 0 : 1), -t.timeIntervalSince1970)
        }
        return paths.map { ($0, rank($0)) }.sorted { $0.1 < $1.1 }.prefix(200).map { URL(fileURLWithPath: $0.0) }
    }
    func control(_ control: NSControl, textView: NSTextView, doCommandBy s: Selector) -> Bool {
        switch s {
        case #selector(NSResponder.insertNewline(_:)): if table.selectedRowIndexes.isEmpty, !files.isEmpty { table.selectRowIndexes([0], byExtendingSelection: false) }; attach(); return true
        case #selector(NSResponder.moveDown(_:)), #selector(NSResponder.moveUp(_:)):
            guard !files.isEmpty else { return true }
            let i = max(0, min(files.count - 1, table.selectedRow + (s == #selector(NSResponder.moveDown(_:)) ? 1 : -1)))
            table.selectRowIndexes([i], byExtendingSelection: false); table.scrollRowToVisible(i); return true
        case #selector(NSResponder.cancelOperation(_:)): if field.stringValue.isEmpty { close() } else { field.stringValue = ""; controlTextDidChange(Notification(name: NSControl.textDidChangeNotification)) }; return true
        default: return false
        }
    }

    func numberOfRows(in t: NSTableView) -> Int { files.count }
    func tableView(_ t: NSTableView, viewFor c: NSTableColumn?, row: Int) -> NSView? {
        let u = files[row], v = NSTableCellView(), wide = t.bounds.width - 24
        let icon = NSImageView(frame: NSRect(x: 2, y: 5, width: 24, height: 24)); icon.image = NSWorkspace.shared.icon(forFile: u.path); v.addSubview(icon)
        let name = NSTextField(labelWithString: u.lastPathComponent); name.font = .systemFont(ofSize: 13); name.lineBreakMode = .byTruncatingMiddle; name.frame = NSRect(x: 34, y: 15, width: wide - 40, height: 17); v.addSubview(name)
        let when = (try? u.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate).map { RelativeDateTimeFormatter().localizedString(for: $0, relativeTo: Date()) } ?? ""
        let place = NSTextField(labelWithString: (u.deletingLastPathComponent().path as NSString).abbreviatingWithTildeInPath + "   " + when)
        place.font = .systemFont(ofSize: 10.5); place.textColor = .secondaryLabelColor; place.lineBreakMode = .byTruncatingMiddle; place.frame = NSRect(x: 34, y: 1, width: wide - 40, height: 14); v.addSubview(place)
        return v
    }
    func tableViewSelectionDidChange(_ n: Notification) {
        let c = table.selectedRowIndexes.count
        attachButton.isEnabled = c > 0; attachButton.title = c > 1 ? "Attach \(c)" : "Attach"
    }
    @objc func clicked() {}
    @objc func attach() { let p = table.selectedRowIndexes.filter { $0 < files.count }.map { files[$0].path }; if !p.isEmpty { done(p) } }
    @objc func browse() {
        choosing = true; level = .normal
        let o = NSOpenPanel(); o.canChooseDirectories = true; o.canChooseFiles = true; o.allowsMultipleSelection = true; o.prompt = "Attach"; o.message = "Attach any files or folders to what you are typing"
        NSApp.activate(ignoringOtherApps: true); o.level = .modalPanel
        done(o.runModal() == .OK ? o.urls.map(\.path) : [])
    }
    @objc func shot() {
        let f = newFile(), g = give; close()
        DispatchQueue.global().async {
            let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture"); p.arguments = ["-i", f]
            try? p.run(); p.waitUntilExit()
            DispatchQueue.main.async { g(FileManager.default.fileExists(atPath: f) ? [f] : []) }
        }
    }
    private func copiedFiles() -> [String] { ((NSPasteboard.general.readObjects(forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]) as? [URL]) ?? []).map(\.path) }
    @objc func copied() {
        let c = copiedFiles(); if !c.isEmpty { done(c); return }
        let f = newFile()
        guard let i = NSImage(pasteboard: .general), let t = i.tiffRepresentation, let d = NSBitmapImageRep(data: t)?.representation(using: .png, properties: [:]), (try? d.write(to: URL(fileURLWithPath: f))) != nil else { NSSound.beep(); return }
        done([f])
    }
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
                guard rows.count == panes.count else { return }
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

/// (running on the battery?, percent), or nil without a battery.
func batteryNow() -> (unplugged: Bool, percent: Int)? {
    guard let info = IOPSCopyPowerSourcesInfo()?.takeRetainedValue(), let list = IOPSCopyPowerSourcesList(info)?.takeRetainedValue() as? [CFTypeRef] else { return nil }
    for s in list {
        guard let d = IOPSGetPowerSourceDescription(info, s)?.takeUnretainedValue() as? [String: Any], d[kIOPSTypeKey] as? String == kIOPSInternalBatteryType,
              let now = d[kIOPSCurrentCapacityKey] as? Int, let most = d[kIOPSMaxCapacityKey] as? Int, most > 0 else { continue }
        return (d[kIOPSPowerSourceStateKey] as? String == kIOPSBatteryPowerValue, Int((Double(now) / Double(most) * 100).rounded()))
    }
    return nil
}

/// A button that works with the first click, also while another window is in use.
final class ReadyButton: NSButton { override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true } }

/// Asks, when the Mac is unplugged, when fast mode should turn on. It never takes the keyboard.
final class BatteryWindow: NSPanel {
    private let quiet = ReadyButton(checkboxWithTitle: "Don’t show this again", target: nil, action: nil)
    private let ways = ["battery", "low", "never"]

    init(_ percent: Int) {
        super.init(contentRect: NSRect(x: 0, y: 0, width: 470, height: 200), styleMask: [.titled, .closable, .fullSizeContentView, .nonactivatingPanel], backing: .buffered, defer: false)
        title = "Running on battery"; titlebarAppearsTransparent = true; titleVisibility = .hidden; isMovableByWindowBackground = true
        level = .floating; isReleasedWhenClosed = false; hidesOnDeactivate = false; becomesKeyOnlyIfNeeded = true
        for b in [NSWindow.ButtonType.miniaturizeButton, .zoomButton] { standardWindowButton(b)?.isHidden = true }
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .transient]
        if themeColour("background", .black).brightnessComponent < 0.5 { appearance = NSAppearance(named: .darkAqua) }
        let head = NSTextField(labelWithString: "Running on battery, \(percent)% left"); head.font = .systemFont(ofSize: 16, weight: .semibold)
        let about = NSTextField(wrappingLabelWithString: "Leet fast battery can make a charge last much longer: the moving light stands still, and the helpers look less often. When should it turn on by itself?")
        about.font = .systemFont(ofSize: 13); about.textColor = NSColor.labelColor.withAlphaComponent(0.85); about.preferredMaxLayoutWidth = 422
        let mode = setting("fast-auto", setting("fast", "off")), now = mode == "off" || mode == "on" ? "low" : mode
        let row = NSStackView(views: zip(["When unplugged", "When battery is low", "Never"], ways).enumerated().map { i, w in
            let b = ReadyButton(title: w.0, target: self, action: #selector(choose(_:))); b.tag = i; b.bezelStyle = .rounded; b.controlSize = .large
            if w.1 == now { b.bezelColor = themeColour("cursor-color", .controlAccentColor); b.setAccessibilityHelp("What it is set to now") }
            return b
        })
        row.spacing = 8
        let small = NSTextField(labelWithString: "Low means under 20%. Never turns that off too. Change it later in leet settings.")
        small.font = .systemFont(ofSize: 11); small.textColor = NSColor.labelColor.withAlphaComponent(0.7)
        let all = NSStackView(views: [head, about, row, small, quiet]); all.orientation = .vertical; all.alignment = .leading; all.spacing = 12
        all.edgeInsets = NSEdgeInsets(top: 34, left: 24, bottom: 20, right: 24)
        let v = NSVisualEffectView(); v.material = .menu; v.state = .active; contentView = v
        all.translatesAutoresizingMaskIntoConstraints = false; v.addSubview(all)
        NSLayoutConstraint.activate([all.topAnchor.constraint(equalTo: v.topAnchor), all.bottomAnchor.constraint(equalTo: v.bottomAnchor), all.leadingAnchor.constraint(equalTo: v.leadingAnchor), all.trailingAnchor.constraint(equalTo: v.trailingAnchor), v.widthAnchor.constraint(equalToConstant: 470)])
        setContentSize(v.fittingSize)
        let s = (NSScreen.main ?? NSScreen.screens[0]).visibleFrame
        setFrameTopLeftPoint(NSPoint(x: s.maxX - frame.width - 16, y: s.maxY - 16))
    }

    static func run(_ args: [String]) {
        let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/leet")
        p.arguments = ["fast"] + args; p.standardInput = FileHandle.nullDevice; p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
        try? p.run()
    }
    @objc func choose(_ b: NSButton) { BatteryWindow.run([ways[b.tag]] + (quiet.state == .on ? ["noask"] : [])); orderOut(nil) }
    /// Closed without an answer: nothing changes, but the little box still counts.
    override func close() { if quiet.state == .on { BatteryWindow.run(["ask", "off"]) }; super.close() }
}

/// Fast mode by itself: when the battery is low, or whenever the Mac is unplugged.
final class Power {
    private var unplugged: Bool?, low: Bool?, window: BatteryWindow?
    func look() {
        guard let b = batteryNow() else { return }
        let isLow = b.unplugged && b.percent < 20, was = unplugged
        if b.unplugged == was, isLow == low { return }
        unplugged = b.unplugged; low = isLow
        BatteryWindow.run(["again"])
        if !b.unplugged { window?.orderOut(nil); window = nil }
        else if was == false, setting("fast-ask", "on") == "on", setting("fast", "off") != "on" { window = BatteryWindow(b.percent); window?.orderFrontRegardless() }
    }
    func watch() {
        look()
        let me = Unmanaged.passUnretained(self).toOpaque()                       // it lives as long as the helper
        if let s = IOPSNotificationCreateRunLoopSource({ Unmanaged<Power>.fromOpaque($0!).takeUnretainedValue().look() }, me)?.takeRetainedValue() { CFRunLoopAddSource(CFRunLoopGetMain(), s, .commonModes) }
    }
}

final class Closer: NSObject, NSApplicationDelegate {
    let power = Power()
    let clips = Clips()
    var buttons: [NSPanel] = [], grips: [NSPanel] = [], dragging: Timer?, shown: [Pane] = [], busy = false, tap: CFMachPort?, tabs: NSPanel?, titleBar = CGRect.zero, barIsOpen = false, backdrops = Backdrops(), leetKeys = LeetKeys(), moving: Timer?, waking: CGPoint?, pressed = CGPoint.zero

    func applicationDidFinishLaunching(_ n: Notification) {
        clips.closer = self
        let c = NSWorkspace.shared.notificationCenter
        for name in [NSWorkspace.didActivateApplicationNotification, NSWorkspace.activeSpaceDidChangeNotification] {
            c.addObserver(forName: name, object: nil, queue: .main) { _ in self.update() }
        }
        c.addObserver(forName: NSWorkspace.didTerminateApplicationNotification, object: nil, queue: .main) { _ in
            // The list can be empty for a moment while Ghostty is running, so ask about its process.
            let last = ghosttyPID
            if ghosttyApp() == nil, last == 0 || kill(last, 0) != 0 { note("stopped: Ghostty quit"); exit(0) }
        }
        // Fast mode looks less often, and maximum saving hardly at all: a click or another app in front is noticed at once anyway.
        func again() {
            let every = setting("saver", "off") == "on" ? 2 : slowly ? 0.6 : 0.15
            let t = Timer(timeInterval: every, repeats: false) { _ in self.update(); again() }
            t.tolerance = every / 5
            RunLoop.main.add(t, forMode: .common)
        }
        again()
        // A new background picture every half hour, or as set; `leet background` works out which.
        var half = 0
        slowly = setting("helper-speed", "normal") == "slow"
        let pictures = Timer(timeInterval: 15, repeats: true) { _ in
            slowly = setting("helper-speed", "normal") == "slow"
            if setting("saver", "off") == "on" { half = 0; return }
            let now = Int(Date().timeIntervalSince1970) / (60 * max(1, Int(setting("wallpaper-every", "120")) ?? 120))
            if now == half { return }
            half = now
            let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/leet")
            p.arguments = ["background"]; p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
            try? p.run()
        }
        RunLoop.main.add(pictures, forMode: .common); pictures.fire()
        power.watch()
        // The Mac turned light or dark: a theme set to auto follows.
        DistributedNotificationCenter.default().addObserver(forName: Notification.Name("AppleInterfaceThemeChangedNotification"), object: nil, queue: .main) { _ in
            if setting("theme-mode", "dark") == "auto" { leet(["theme", "again"]) }
        }
        // A newer version of this helper was installed: stop, and the next prompt or widget bar starts that one.
        let me = NSHomeDirectory() + "/.local/bin/leet-closer"
        let built = { (try? FileManager.default.attributesOfItem(atPath: me))?[.modificationDate] as? Date }
        let mine = built()
        let newer = Timer(timeInterval: 20, repeats: true) { _ in if let d = built(), d != mine { note("stopped: a newer version is here"); exit(0) } }
        RunLoop.main.add(newer, forMode: .common)
        tap = CGEvent.tapCreate(tap: .cgSessionEventTap, place: .headInsertEventTap, options: .defaultTap,
                                eventsOfInterest: 1 << CGEventType.leftMouseDown.rawValue | 1 << CGEventType.leftMouseUp.rawValue | 1 << CGEventType.rightMouseDown.rawValue,
                                callback: { _, type, event, me in
            let closer = Unmanaged<Closer>.fromOpaque(me!).takeUnretainedValue()
            if event.getIntegerValueField(.eventSourceUserData) == repeated { return Unmanaged.passUnretained(event) }
            if type == .leftMouseDown { closer.pressed = event.location; closer.focusBlock(at: event.location); closer.follow() }
            else if type == .leftMouseUp { closer.released(at: event.location); closer.tell(event.location) }
            else if type == .rightMouseDown {
                // On a tab or the title bar: our menu. With Option: Ghostty's own.
                if closer.titleBar.contains(event.location), !event.flags.contains(.maskAlternate), NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundleID,
                   closer.ghosttyIsTopmost(at: event.location), setting("tabs", "on") == "on" {
                    let at = event.location
                    DispatchQueue.main.async { closer.menu(at) }
                    return nil
                }
            }
            else if let t = closer.tap { CGEvent.tapEnable(tap: t, enable: true) }   // macOS paused it
            return Unmanaged.passUnretained(event)
        }, userInfo: Unmanaged.passUnretained(self).toOpaque())
        if let tap = tap { CFRunLoopAddSource(CFRunLoopGetMain(), CFMachPortCreateRunLoopSource(nil, tap, 0), .commonModes) }
    }

    /// While the mouse button is down a window may be moving: keep the picture with it.
    func follow() {
        guard moving == nil, NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundleID else { return }
        let t = Timer(timeInterval: 1 / 60, repeats: true) { t in
            self.backdrops.update()
            if NSEvent.pressedMouseButtons & 1 == 0 { t.invalidate(); self.moving = nil }
        }
        RunLoop.main.add(t, forMode: .common); moving = t
    }

    func focusBlock(at point: CGPoint) {
        waking = nil
        if NSWorkspace.shared.frontmostApplication?.bundleIdentifier != bundleID {
            if ghosttyIsTopmost(at: point) { waking = point }
            return
        }
        guard !busy,
              let pane = shown.first(where: { $0.frame.insetBy(dx: 4, dy: 4).contains(point) }) else { return }
        let top = NSScreen.screens.first?.frame.maxY ?? 0, here = NSPoint(x: point.x, y: top - point.y)
        if (buttons + grips + [tabs].compactMap { $0 }).contains(where: { $0.isVisible && $0.frame.contains(here) }) || clips.contains(here) { return }
        AXUIElementSetMessagingTimeout(pane.text, 0.15)
        if attr(pane.text, "AXFocused") as? Bool != true {
            AXUIElementSetAttributeValue(pane.text, "AXFocused" as CFString, kCFBooleanTrue)
        }
    }

    func ghosttyIsTopmost(at point: CGPoint) -> Bool {
        let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
        for w in list {      // front to back
            guard let b = w[kCGWindowBounds as String], let r = CGRect(dictionaryRepresentation: b as! CFDictionary), r.contains(point),
                  (w[kCGWindowAlpha as String] as? Double ?? 1) > 0, (w[kCGWindowLayer as String] as? Int ?? 0) < 25,
                  let pid = w[kCGWindowOwnerPID as String] as? pid_t else { continue }
            return NSRunningApplication(processIdentifier: pid)?.bundleIdentifier == bundleID
        }
        return false
    }

    private var lone: [Pane] = []                          // the only block of a tab: no x, but clicks count there too
    /// Tell the program in a block where it was clicked, so Cmd A knows if you are in the text box.
    /// Each terminal that wants to know has a pipe named after it (attach.zsh, wrap.py).
    func tell(_ point: CGPoint) {
        let start = pressed, drag = hypot(point.x - start.x, point.y - start.y) >= 4     // a drag marks words: both ends are told
        guard NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundleID,
              let pane = (shown + lone).first(where: { $0.frame.contains(drag ? start : point) }) else { return }
        let f = pane.frame
        if clips.contains(NSPoint(x: point.x, y: (NSScreen.screens.first?.frame.maxY ?? 0) - point.y)) { return }
        let dir = NSHomeDirectory() + "/.cache/leet-blocks/clicks/"
        guard let pipes = try? FileManager.default.contentsOfDirectory(atPath: dir), !pipes.isEmpty else { return }
        let scale = NSScreen.main?.backingScaleFactor ?? 2
        DispatchQueue.global().asyncAfter(deadline: .now() + 0.1) {
            let tty = osa("tell application id \"com.mitchellh.ghostty\" to return tty of focused terminal of selected tab of front window")
            let name = (tty as NSString).lastPathComponent
            guard pipes.contains(name) else { return }
            var list = ""
            if !drag, let words = try? String(contentsOfFile: NSHomeDirectory() + "/.cache/leet-blocks/menu/" + name, encoding: .utf8), words.count > 7,
               let text = attr(pane.text, "AXValue") as? String, !self.scrolledUp(pane.text) {
                let t = open(tty, O_RDONLY | O_NOCTTY | O_NONBLOCK); var z = winsize()
                if t >= 0 { if ioctl(t, TIOCGWINSZ, &z) == 0, let n = menuRows(text, last: words, cols: Int(z.ws_col)) { list = "list \(n)\n" }; Darwin.close(t) }
            }
            let fd = open(dir + name, O_WRONLY | O_NONBLOCK)
            guard fd >= 0 else { unlink(dir + name); return }      // nobody listens any more
            let first = drag ? start : point
            let line = list + "\(first.x - f.minX) \(first.y - f.minY) \(f.width) \(f.height) \(scale)" + (drag ? " \(point.x - f.minX) \(point.y - f.minY)" : "") + "\n"
            _ = line.withCString { write(fd, $0, strlen($0)) }; Darwin.close(fd)
        }
    }

    /// You scrolled back in this block: what is on the screen isn't where the shell thinks it is.
    func scrolledUp(_ text: AXUIElement) -> Bool {
        guard let around = element(text, "AXParent") else { return false }
        for e in children(around) + (element(around, "AXParent").map(children) ?? []) where role(e) == "AXScrollBar" {
            if let v = (attr(e, "AXValue") as? NSNumber)?.doubleValue, v > 0.001, v < 0.999 { return true }
        }
        return false
    }

    func released(at point: CGPoint) {
        guard let start = waking else { return }
        waking = nil
        guard hypot(point.x - start.x, point.y - start.y) < 4 else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) {
            self.update()
            guard let i = self.shown.firstIndex(where: { $0.frame.insetBy(dx: 4, dy: 4).contains(point) }) else { return }
            let pane = self.shown[i], count = self.shown.count
            DispatchQueue.global().async {
                let tty = osa("""
                    on run argv
                      tell application id "com.mitchellh.ghostty"
                        set t to selected tab of front window
                        if (count of terminals of t) is not ((item 2 of argv) as integer) then return ""
                        return tty of terminal ((item 1 of argv) as integer) of t
                      end tell
                    end run
                    """, [String(i + 1), String(count)])
                guard !tty.isEmpty, programs(tty).contains("/leet _") else { return }
                DispatchQueue.main.async {
                    guard NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundleID,
                          let now = CGEvent(source: nil)?.location, hypot(now.x - point.x, now.y - point.y) < 8 else { return }
                    AXUIElementSetAttributeValue(pane.text, "AXFocused" as CFString, kCFBooleanTrue)
                    for type in [CGEventType.leftMouseDown, .leftMouseUp] {
                        let e = CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: point, mouseButton: .left)
                        e?.setIntegerValueField(.mouseEventClickState, value: 1)
                        e?.setIntegerValueField(.eventSourceUserData, value: repeated)
                        e?.post(tap: .cghidEventTap)
                    }
                }
            }
        }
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

    func makeButton(_ index: Int) -> NSPanel {
        let v = CloseButton(frame: NSRect(x: 0, y: 0, width: size, height: size))
        v.toolTip = "Close this block"
        v.action = { [weak self] in self?.close(index) }
        return makePanel(v)
    }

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

    /// Which terminals are in use: those in the front tab of the front window, and none while another app is in use.
    /// The button bars read it (leet, "resting"): there is no use in moving light that nobody sees.
    private var inSight = "?"
    func tellBars(_ window: AXUIElement?, _ panes: Int) {
        var now = ""
        if let w = window {
            func tabs(_ e: AXUIElement, _ depth: Int) -> [AXUIElement] {
                if role(e) == "AXTabGroup" { return children(e).filter { role($0) == "AXRadioButton" } }
                if depth < 3 { for c in children(e) where ["AXTabGroup", "AXToolbar"].contains(role(c)) { let t = tabs(c, depth + 1); if !t.isEmpty { return t } } }
                return []
            }
            let t = tabs(w, 0)
            now = "\(CFHash(w)) \(t.firstIndex { attr($0, "AXValue") as? Int == 1 } ?? -1) \(t.count) \(panes)"
        }
        if now == inSight { return }
        inSight = now
        let file = NSHomeDirectory() + "/.cache/leet-blocks/in-sight"
        if now.isEmpty { try? "".write(toFile: file, atomically: true, encoding: .utf8); return }
        DispatchQueue.global().async {
            let seen = osa("tell application id \"com.mitchellh.ghostty\" to return tty of every terminal of selected tab of front window").replacingOccurrences(of: ", ", with: "\n")
            DispatchQueue.main.async { if self.inSight == now, !seen.isEmpty { try? seen.write(toFile: file, atomically: true, encoding: .utf8) } }
        }
    }

    func update() {
        backdrops.update(); leetKeys.update()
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

    func close(_ index: Int) {
        guard !busy, index < shown.count else { return }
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
                if r.count == 2 { id = r[0]; tty = r[1] }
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

if CommandLine.arguments.count > 2, CommandLine.arguments[1] == "--search" {
    for inside in [false, true] { print(inside ? "inside:" : "names:"); AttachWindow.search(CommandLine.arguments[2], inside: inside).prefix(4).forEach { print("  " + $0.path) } }; exit(0)
}
if CommandLine.arguments.count > 2, CommandLine.arguments[1] == "--window" {     // draw the attach window, off the screen
    _ = NSApplication.shared
    let w = AttachWindow("", NSPoint(x: 100, y: 100)); w.contentView!.layoutSubtreeIfNeeded()
    let b = w.contentView!.bitmapImageRepForCachingDisplay(in: w.contentView!.bounds)!; w.contentView!.cacheDisplay(in: w.contentView!.bounds, to: b)
    try! b.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[2])); exit(0)
}
if CommandLine.arguments.count > 1, CommandLine.arguments[1] == "--rows" {      // for leet check: where is the text box in this text?
    let t = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
    print(textBoxRow(t, rows: Int(CommandLine.arguments.last!) ?? 40).map(String.init) ?? "none"); exit(0)
}
if CommandLine.arguments.count > 3, CommandLine.arguments[1] == "--menu-rows" {    // for tests: a screen, its columns, the menu's last line
    print(menuRows(String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self), last: CommandLine.arguments[3], cols: Int(CommandLine.arguments[2]) ?? 80).map(String.init) ?? "none"); exit(0)
}
if CommandLine.arguments.count > 2, CommandLine.arguments[1] == "--picture" {   // for checking its looks
    let v: NSView = CommandLine.arguments[2].contains("clip") ? ClipButton(frame: NSRect(x: 0, y: 0, width: 24, height: 24)) : CommandLine.arguments[2].contains("tabs") ? TabButtons(frame: NSRect(x: 0, y: 0, width: TabButtons.width(false), height: 24)) : CommandLine.arguments.count > 4 ? Grip(frame: NSRect(x: 0, y: 0, width: 18, height: 34)) : CloseButton(frame: NSRect(x: 0, y: 0, width: size, height: size))
    if CommandLine.arguments.count == 4 { (v as? CloseButton)?.hover = true; (v as? ClipButton)?.hover = true }
    let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(v.frame.width) * 10, pixelsHigh: Int(v.frame.height) * 10, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    r.size = v.bounds.size; v.cacheDisplay(in: v.bounds, to: r)
    try! r.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[2])); exit(0)
}
// leet-closer battery-window FILE.png: a picture of the window that asks about fast mode, to check its looks.
if CommandLine.arguments.count == 3, CommandLine.arguments[1] == "battery-window" {
    _ = NSApplication.shared
    let w = BatteryWindow(batteryNow()?.percent ?? 80), v = w.contentView!
    v.layoutSubtreeIfNeeded()
    if let r = v.bitmapImageRepForCachingDisplay(in: v.bounds) { v.cacheDisplay(in: v.bounds, to: r); try? r.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: CommandLine.arguments[2])) }
    exit(0)
}
// One copy only; outlives the shell that started it.
let lock = open(NSTemporaryDirectory() + "leet-closer.lock", O_CREAT | O_RDWR | O_CLOEXEC, 0o600)
if flock(lock, LOCK_EX | LOCK_NB) != 0 { exit(0) }
signal(SIGHUP, SIG_IGN)
let ownSession = setsid() != -1
note("started by pid \(getppid())\(ownSession ? "" : ", still in its shell's session")")
if !AXIsProcessTrusted() {
    // Ask macOS to show its "allow Accessibility" prompt for the terminal, at most once a day,
    // since this helper starts again at every prompt. Without it there is no wallpaper, tool bar or close buttons.
    let asked = NSHomeDirectory() + "/.cache/leet-accessibility-asked"
    let last = (try? FileManager.default.attributesOfItem(atPath: asked))?[.modificationDate] as? Date
    if last == nil || Date().timeIntervalSince(last!) > 86400 {
        try? FileManager.default.createDirectory(atPath: NSHomeDirectory() + "/.cache", withIntermediateDirectories: true)
        FileManager.default.createFile(atPath: asked, contents: nil)
        _ = AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary)
    }
    note("stopped: no Accessibility permission"); exit(1)
}
// Say who asked it to stop, so a missing x can be explained afterwards.
var onStop = sigaction()
onStop.__sigaction_u.__sa_sigaction = { sig, info, _ in
    note("stopped: signal \(sig) from pid \(info?.pointee.si_pid ?? 0)"); exit(0)
}
onStop.sa_flags = SA_SIGINFO
sigaction(SIGTERM, &onStop, nil); sigaction(SIGINT, &onStop, nil)
let app = NSApplication.shared, closer = Closer()
app.setActivationPolicy(.accessory)
app.delegate = closer
app.run()
