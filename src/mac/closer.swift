// Puts a small gray x in the top right corner of every Ghostty block (split), and
// a gray arrow grip on every edge between blocks, to drag them bigger or smaller.
// Ghostty has no such buttons, so this floats real ones over its front window.
// Also makes the first click count: Ghostty uses up a click on an unfocused block
// just to focus it, so this focuses the block a moment before the click arrives.
// If another app was in front, that click only wakes Ghostty; on a widget block it
// is then repeated once.
// Started from wave.zsh inside Ghostty, whose Accessibility permission it uses.
// Build: swiftc -O closer.swift -o ~/.local/bin/wave-closer
import Cocoa
import Carbon.HIToolbox

let bundleID = "com.mitchellh.ghostty"
let size: CGFloat = 18
let showGrips = false   // grips between blocks: written but not tested, so off
let testing = getenv("WAVE_CLOSER_TEST") != nil   // show the buttons even when another app is in front

func note(_ text: String) {
    let path = NSHomeDirectory() + "/Library/Logs/wave-closer.log"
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
    i.fileHandleForWriting.write(script.data(using: .utf8)!); i.fileHandleForWriting.closeFile()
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

/// The settings that wave keeps ("tabs off" and so on), read again when they change.
var waveSettings: [String: String] = [:], settingsStamp: Date?
func setting(_ name: String, _ otherwise: String) -> String {
    let file = NSHomeDirectory() + "/.config/ghostty/wave-settings"
    let d = (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date
    if d != settingsStamp {
        settingsStamp = d; waveSettings = [:]
        for l in ((try? String(contentsOfFile: file, encoding: .utf8)) ?? "").split(separator: "\n") where !l.hasPrefix("#") {
            let p = l.split(separator: " ", maxSplits: 1).map(String.init)
            if p.count == 2 { waveSettings[p[0]] = p[1] }
        }
    }
    return waveSettings[name] ?? otherwise
}

/// Run a wave command for the block in use in the front window.
func wave(_ args: [String]) {
    DispatchQueue.global().async {
        let tty = osa("tell application \"Ghostty\" to return tty of focused terminal of selected tab of front window")
        guard tty.hasPrefix("/dev/") else { NSSound.beep(); return }
        let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/wave")
        p.arguments = args
        p.environment = ProcessInfo.processInfo.environment.merging(["WAVE_TTY": tty]) { $1 }
        p.standardInput = FileHandle.nullDevice; p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
        try? p.run()
    }
}
func newTab() { DispatchQueue.global().async { _ = osa("tell application \"Ghostty\" to new tab in front window") } }

/// Two buttons at the right end of the title bar: a new tab, and the widget bar on or off.
final class TabButtons: NSView {
    static let one: CGFloat = 26
    static let open: CGFloat = 66                          // the second button while the bar is closed: it says Tools
    static func width(_ barIsOpen: Bool) -> CGFloat { one + (barIsOpen ? one : open) }
    var barIsOpen = false { didSet { if oldValue != barIsOpen { needsDisplay = true } } }
    var menuAt: () -> Void = {}
    private var hover = -1, down = -1
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
    private func which(_ e: NSEvent) -> Int {
        let p = convert(e.locationInWindow, from: nil)
        return bounds.contains(p) ? min(1, Int(p.x / TabButtons.one)) : -1
    }
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .mouseMoved, .activeAlways], owner: self))
    }
    private func point(_ i: Int) {
        if i != hover { hover = i; needsDisplay = true; toolTip = i == 0 ? "New tab (Cmd T)" : i == 1 ? (barIsOpen ? "Hide the tools" : "Bring the tools back") : nil }
    }
    override func mouseEntered(with event: NSEvent) { point(which(event)) }
    override func mouseMoved(with event: NSEvent) { point(which(event)) }
    override func mouseExited(with event: NSEvent) { point(-1) }
    override func mouseDown(with event: NSEvent) { down = which(event); needsDisplay = true }
    override func mouseUp(with event: NSEvent) {
        let hit = which(event) == down ? down : -1
        down = -1; needsDisplay = true
        if hit == 0 { newTab() } else if hit == 1 { wave(["bar"]) }
    }
    override func rightMouseDown(with event: NSEvent) { menuAt() }
    override func draw(_ dirty: NSRect) {
        let green = NSColor(red: 110 / 255, green: 214 / 255, blue: 88 / 255, alpha: 1)
        for i in 0..<2 {
            let named = i == 1 && !barIsOpen
            let r = NSRect(x: CGFloat(i) * TabButtons.one + 2, y: (bounds.height - 20) / 2, width: named ? TabButtons.open - 4 : 22, height: 20)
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
    override func accessibilityLabel() -> String? { "New tab, and widget bar" }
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
func ghosttyApp() -> NSRunningApplication? {
    let app = NSRunningApplication.runningApplications(withBundleIdentifier: bundleID).first
    if let app { ghosttyPID = app.processIdentifier }
    return app
}

/// One picture behind each whole Ghostty window. Ghostty is half see-through, so
/// all its blocks lie on top of the same picture.
final class Backdrops {
    private var windows: [Int: NSWindow] = [:], picture: (NSImage, Float)?, frames: [CGImage] = [], stamp: Date?, base = NSColor(white: 17 / 255, alpha: 1).cgColor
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
        if let s = CGImageSourceCreateWithURL(URL(fileURLWithPath: loop) as CFURL, nil) {
            frames = (0..<CGImageSourceGetCount(s)).compactMap { CGImageSourceCreateImageAtIndex(s, $0, now) }
        } else { frames = [] }
        return true
    }

    private func paint(_ w: NSWindow, fade: Bool) {
        guard let picture, let layer = w.contentView?.layer?.sublayers?.first else { return }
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
        if load() { windows.values.forEach { paint($0, fade: true) } }
        _ = ghosttyApp()
        let pid = ghosttyPID
        guard pid != 0 else { return }
        let front = NSWorkspace.shared.frontmostApplication?.processIdentifier == pid
        for w in windows.values { if let art = w.contentView?.layer?.sublayers?.first { play(front, art) } }
        let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
        let numbers = list.map { $0[kCGWindowNumber as String] as? Int ?? 0 }, top = NSScreen.screens.first?.frame.maxY ?? 0
        var seen = Set<Int>()
        for (i, info) in list.enumerated() where info[kCGWindowOwnerPID as String] as? pid_t == pid {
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

/// Cmd Option ] and Cmd Option [ change the picture. They are registered only
/// while Ghostty is in front, so other apps keep these keys.
final class PictureKeys {
    private var keys: [EventHotKeyRef?] = []
    init() {
        var kind = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, event, _ in
            var id = EventHotKeyID()
            GetEventParameter(event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID), nil, MemoryLayout<EventHotKeyID>.size, nil, &id)
            let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/wave")
            p.arguments = ["background", id.id == 1 ? "next" : "previous"]
            p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
            p.terminationHandler = { _ in DispatchQueue.main.async { (NSApp.delegate as? Closer)?.update() } }
            try? p.run()
            return noErr
        }, 1, &kind, nil, nil)
    }
    func update() {
        let front = NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundleID
        if front, keys.isEmpty {
            for (n, code) in [(1, kVK_ANSI_RightBracket), (2, kVK_ANSI_LeftBracket)] {
                var ref: EventHotKeyRef?
                let e = RegisterEventHotKey(UInt32(code), UInt32(cmdKey | optionKey), EventHotKeyID(signature: 0x57415645, id: UInt32(n)), GetApplicationEventTarget(), 0, &ref)
                if e != noErr { note("picture key \(n) not available (\(e))") }
                keys.append(ref)
            }
        } else if !front, !keys.isEmpty { keys.forEach { if let k = $0 { UnregisterEventHotKey(k) } }; keys = [] }
    }
}

final class Closer: NSObject, NSApplicationDelegate {
    var buttons: [NSPanel] = [], grips: [NSPanel] = [], dragging: Timer?, shown: [Pane] = [], busy = false, tap: CFMachPort?, tabs: NSPanel?, titleBar = CGRect.zero, barIsOpen = false, backdrops = Backdrops(), pictureKeys = PictureKeys(), moving: Timer?, waking: CGPoint?, pressed = CGPoint.zero

    func applicationDidFinishLaunching(_ n: Notification) {
        let c = NSWorkspace.shared.notificationCenter
        for name in [NSWorkspace.didActivateApplicationNotification, NSWorkspace.activeSpaceDidChangeNotification] {
            c.addObserver(forName: name, object: nil, queue: .main) { _ in self.update() }
        }
        c.addObserver(forName: NSWorkspace.didTerminateApplicationNotification, object: nil, queue: .main) { _ in
            // The list can be empty for a moment while Ghostty is running, so ask about its process.
            let last = ghosttyPID
            if ghosttyApp() == nil, last == 0 || kill(last, 0) != 0 { note("stopped: Ghostty quit"); exit(0) }
        }
        let t = Timer(timeInterval: 0.15, repeats: true) { _ in self.update() }
        t.tolerance = 0.03
        RunLoop.main.add(t, forMode: .common)
        // A new background picture every half hour; `wave background` works out which.
        var half = 0
        let pictures = Timer(timeInterval: 15, repeats: true) { _ in
            let now = Int(Date().timeIntervalSince1970) / 1800
            if now == half { return }
            half = now
            let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/wave")
            p.arguments = ["background"]; p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
            try? p.run()
        }
        RunLoop.main.add(pictures, forMode: .common); pictures.fire()
        // The Mac turned light or dark: a theme set to auto follows.
        DistributedNotificationCenter.default().addObserver(forName: Notification.Name("AppleInterfaceThemeChangedNotification"), object: nil, queue: .main) { _ in
            if setting("theme-mode", "dark") == "auto" { wave(["theme", "again"]) }
        }
        // A newer version of this helper was installed: stop, and the next prompt or widget bar starts that one.
        let me = NSHomeDirectory() + "/.local/bin/wave-closer"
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
        if let tap { CFRunLoopAddSource(CFRunLoopGetMain(), CFMachPortCreateRunLoopSource(nil, tap, 0), .commonModes) }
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
        if (buttons + grips + [tabs].compactMap { $0 }).contains(where: { $0.isVisible && $0.frame.contains(here) }) { return }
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

    /// Tell the program in a block where it was clicked, so Cmd A knows if you are in the text box.
    /// Each terminal that wants to know has a pipe named after it (attach.zsh, wrap.py).
    func tell(_ point: CGPoint) {
        guard hypot(point.x - pressed.x, point.y - pressed.y) < 4, NSWorkspace.shared.frontmostApplication?.bundleIdentifier == bundleID,
              let f = shown.first(where: { $0.frame.contains(point) })?.frame else { return }
        let dir = NSHomeDirectory() + "/.cache/wave-blocks/clicks/"
        guard let pipes = try? FileManager.default.contentsOfDirectory(atPath: dir), !pipes.isEmpty else { return }
        let scale = NSScreen.main?.backingScaleFactor ?? 2
        DispatchQueue.global().asyncAfter(deadline: .now() + 0.1) {
            let tty = osa("tell application \"Ghostty\" to return tty of focused terminal of selected tab of front window")
            let name = (tty as NSString).lastPathComponent
            guard pipes.contains(name) else { return }
            let fd = open(dir + name, O_WRONLY | O_NONBLOCK)
            guard fd >= 0 else { unlink(dir + name); return }      // nobody listens any more
            let line = "\(point.x - f.minX) \(point.y - f.minY) \(f.width) \(f.height) \(scale)\n"
            _ = line.withCString { write(fd, $0, strlen($0)) }; Darwin.close(fd)
        }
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
                      tell application "Ghostty"
                        set t to selected tab of front window
                        if (count of terminals of t) is not ((item 2 of argv) as integer) then return ""
                        return tty of terminal ((item 1 of argv) as integer) of t
                      end tell
                    end run
                    """, [String(i + 1), String(count)])
                guard !tty.isEmpty, programs(tty).contains("/wave _") else { return }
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
        if let other { AXUIElementPerformAction(other, "AXPress" as CFString) }   // it is about the tab you clicked
        DispatchQueue.main.asyncAfter(deadline: .now() + (other == nil ? 0 : 0.35)) {
            self.update()
            let m = NSMenu(); m.autoenablesItems = false
            func add(_ title: String, _ on: Bool? = nil, _ run: @escaping () -> Void) {
                let i = Item(title, run); i.state = on == true ? .on : .off; m.addItem(i)
            }
            func ghostty(_ action: String) { DispatchQueue.global().async { _ = osa("on run argv\ntell application \"Ghostty\" to perform action (item 1 of argv) on focused terminal of selected tab of front window\nend run", [action]) } }
            add("Widget bar", self.barIsOpen) { wave(["bar"]) }
            add("Widget bar in every new tab", setting("start", "on") == "on") { wave(["start", setting("start", "on") == "on" ? "off" : "on"]) }
            m.addItem(.separator())
            add("New tab") { newTab() }
            add("Rename tab…") { ghostty("prompt_tab_title") }
            add("Close tab…") { ghostty("close_tab:this") }
            m.addItem(.separator())
            add("Go back to a chat…") { wave(["resume"]) }
            add("Shape of your tabs…") { wave(["layout"]) }
            add("Settings…") { wave(["settings"]) }
            m.addItem(.separator())
            add("Show the + and widget buttons", setting("tab-buttons", "on") == "on") { wave(["tabs", setting("tab-buttons", "on") == "on" ? "buttons-off" : "buttons-on"]) }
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
        guard let window, let first = panes.map({ $0.frame.minY }).min() else { titleBar = .zero; tabs?.orderOut(nil); return }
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
            guard let self, let p, self.dragging == nil else { return }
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

    func update() {
        backdrops.update(); pictureKeys.update()
        var now: [Pane] = [], edges: [CGRect] = [], window: AXUIElement?
        let front = testing ? NSRunningApplication.runningApplications(withBundleIdentifier: bundleID).first
                            : NSWorkspace.shared.frontmostApplication
        if let front, front.bundleIdentifier == bundleID {
            let app = AXUIElementCreateApplication(front.processIdentifier)
            AXUIElementSetMessagingTimeout(app, 0.3)
            if let w = element(app, "AXFocusedWindow") { window = w; (now, edges) = layout(w) }
        }
        placeTabs(window, now)
        if !showGrips { edges = [] }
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
                      tell application "Ghostty"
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
                let widget = running.contains("/wave _run ") || running.contains("/wave _bar")
                _ = osa("""
                    on run argv
                      tell application "Ghostty"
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

if CommandLine.arguments.count > 2, CommandLine.arguments[1] == "--picture" {   // for checking its looks
    let v: NSView = CommandLine.arguments[2].contains("tabs") ? TabButtons(frame: NSRect(x: 0, y: 0, width: 52, height: 24)) : CommandLine.arguments.count > 4 ? Grip(frame: NSRect(x: 0, y: 0, width: 18, height: 34)) : CloseButton(frame: NSRect(x: 0, y: 0, width: size, height: size))
    if CommandLine.arguments.count == 4, let b = v as? CloseButton { b.hover = true }
    let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(v.frame.width) * 10, pixelsHigh: Int(v.frame.height) * 10, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    r.size = v.bounds.size; v.cacheDisplay(in: v.bounds, to: r)
    try! r.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[2])); exit(0)
}
// One copy only; outlives the shell that started it.
let lock = open(NSTemporaryDirectory() + "wave-closer.lock", O_CREAT | O_RDWR | O_CLOEXEC, 0o600)
if flock(lock, LOCK_EX | LOCK_NB) != 0 { exit(0) }
signal(SIGHUP, SIG_IGN)
let ownSession = setsid() != -1
note("started by pid \(getppid())\(ownSession ? "" : ", still in its shell's session")")
guard AXIsProcessTrusted() else { note("stopped: no Accessibility permission"); exit(1) }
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
