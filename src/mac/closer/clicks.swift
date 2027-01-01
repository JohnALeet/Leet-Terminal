// Clicks on Ghostty's windows. The first click counts: Ghostty uses up a click on an unfocused block
// just to focus it, so this focuses the block a moment before the click arrives.
// If another app was in front, that click only wakes Ghostty; on a widget block it
// is then repeated once.
import Cocoa

let repeated: Int64 = 0x57415645   // marks a click made here, so it is not handled twice

extension Closer {
    func listen() {
        tap = CGEvent.tapCreate(tap: .cgSessionEventTap, place: .headInsertEventTap, options: .defaultTap,
                                eventsOfInterest: 1 << CGEventType.leftMouseDown.rawValue | 1 << CGEventType.leftMouseUp.rawValue | 1 << CGEventType.rightMouseDown.rawValue,
                                callback: { _, type, event, me in
            let closer = Unmanaged<Closer>.fromOpaque(me!).takeUnretainedValue()
            if event.getIntegerValueField(.eventSourceUserData) == repeated { return Unmanaged.passUnretained(event) }
            if type == .leftMouseDown { closer.pressed = event.location; closer.focusBlock(at: event.location) }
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
            guard pipes.contains(name), attr(pane.text, "AXFocused") as? Bool == true else { return }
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
}
