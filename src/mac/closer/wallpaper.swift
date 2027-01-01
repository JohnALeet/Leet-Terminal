// The part "wallpaper": the picture behind the windows, its turn to change, and a theme that follows the Mac.
import Cocoa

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

final class Wallpaper: NSObject, NSApplicationDelegate {
    private let backdrops = Backdrops()
    private var moving: Timer?

    func applicationDidFinishLaunching(_ n: Notification) {
        Part.answer(backdrops.update)
        keepLooking(backdrops.update)
        NSEvent.addGlobalMonitorForEvents(matching: .leftMouseDown) { _ in self.follow() }
        // A new background picture every half hour, or as set; `leet background` works out which.
        var half = 0
        let pictures = Timer(timeInterval: 15, repeats: true) { _ in
            if setting("saver", "off") == "on" { half = 0; return }
            let now = Int(Date().timeIntervalSince1970) / (60 * max(1, Int(setting("wallpaper-every", "120")) ?? 120))
            if now == half { return }
            half = now
            let p = Process(); p.executableURL = URL(fileURLWithPath: NSHomeDirectory() + "/.local/bin/leet")
            p.arguments = ["background"]; p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
            try? p.run()
        }
        RunLoop.main.add(pictures, forMode: .common); pictures.fire()
        // The Mac turned light or dark: a theme set to auto follows.
        DistributedNotificationCenter.default().addObserver(forName: Notification.Name("AppleInterfaceThemeChangedNotification"), object: nil, queue: .main) { _ in
            if setting("theme-mode", "dark") == "auto" { leet(["theme", "again"]) }
        }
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
}
