// Lets you drop pictures that are not files onto a Ghostty block: from a web page, Photos, Preview
// or a chat. Ghostty itself takes files, links and text; those are left to it. The picture is saved,
// and its path is put into the block, as when a file is dropped.
// Started from attach.zsh inside Ghostty, whose Accessibility permission it uses.
// Build: swiftc -O drop.swift -o ~/.local/bin/leet-drop
import Cocoa

let bundleID = "com.mitchellh.ghostty"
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
let kept = URL(fileURLWithPath: NSHomeDirectory() + "/.local/share/leet-blocks/attached", isDirectory: true)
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

func quoted(_ p: String) -> String {
    p.replacingOccurrences(of: "([^\\w@%+=:,./~\\-\\u0080-\\uffff])", with: "\\\\$1", options: .regularExpression)
}

let promised = NSFilePromiseReceiver.readableDraggedTypes.map { NSPasteboard.PasteboardType($0) }

/// Is something being dragged that Ghostty would not take, or only as a link?
func wanted(_ b: NSPasteboard) -> Bool {
    let t = b.types ?? []
    if t.contains(.fileURL) { return false }
    return t.contains(.png) || t.contains(.tiff) || t.contains(where: promised.contains)
}

/// Save what was dropped, then call done with the files.
func receive(_ b: NSPasteboard, _ done: @escaping ([URL]) -> Void) {
    try? FileManager.default.createDirectory(at: kept, withIntermediateDirectories: true)
    func picture() -> [URL] {
        guard let i = NSImage(pasteboard: b), let d = i.tiffRepresentation, let r = NSBitmapImageRep(data: d),
              let png = r.representation(using: .png, properties: [:]) else { return [] }
        let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd-HHmmss"
        let name = f.string(from: Date())
        var u = kept.appendingPathComponent(name + ".png"), n = 2
        while FileManager.default.fileExists(atPath: u.path) { u = kept.appendingPathComponent("\(name)-\(n).png"); n += 1 }      // two in one second
        return (try? png.write(to: u)) == nil ? [] : [u]
    }
    let all = b.readObjects(forClasses: [NSFilePromiseReceiver.self]) as? [NSFilePromiseReceiver] ?? []
    if all.isEmpty { return done(picture()) }
    let backup = picture()                                  // the drag's own copy, in case the promise is not kept
    let q = OperationQueue(); var got: [URL] = [], left = all.count, finished = false
    func end() { if !finished { finished = true; done(got.isEmpty ? backup : got); if !got.isEmpty { backup.forEach { try? FileManager.default.removeItem(at: $0) } } } }
    for r in all {
        r.receivePromisedFiles(atDestination: kept, options: [:], operationQueue: q) { u, error in
            DispatchQueue.main.async { if error == nil { got.append(u) }; left -= 1; if left == 0 { end() } }
        }
    }
    DispatchQueue.main.asyncAfter(deadline: .now() + 20) { end() }
}

/// Put the paths into the block at this place (from the top left of the screen).
func deliver(_ files: [URL], at point: CGPoint) {
    guard !files.isEmpty, let app = runningGhostty() else { NSSound.beep(); return }
    let ax = AXUIElementCreateApplication(app.processIdentifier)
    let windows = attr(ax, "AXWindows") as? [AXUIElement] ?? []
    var index = 0, count = 0
    if let w = windows.first(where: { frame($0).contains(point) }) {
        AXUIElementPerformAction(w, "AXRaise" as CFString)
        let panes = layout(w).panes
        count = panes.count; index = (panes.firstIndex { $0.frame.contains(point) } ?? -1) + 1
    }
    app.activate()
    let text = files.map { quoted($0.path) }.joined(separator: " ") + " "
    DispatchQueue.global().asyncAfter(deadline: .now() + 0.2) {
        _ = osa("""
            on run argv
              set n to (item 1 of argv) as integer
              tell application id "com.mitchellh.ghostty"
                set t to selected tab of front window
                set x to focused terminal of t
                if n > 0 and (count of terminals of t) is ((item 2 of argv) as integer) then set x to terminal n of t
                input text (item 3 of argv) to x
                focus x
              end tell
            end run
            """, [String(index), String(count), text])
    }
}

final class Target: NSView {
    var over = false { didSet { needsDisplay = true } }
    override init(frame: NSRect) { super.init(frame: frame); registerForDraggedTypes([.png, .tiff] + promised) }
    required init?(coder: NSCoder) { fatalError() }
    override func draggingEntered(_ s: NSDraggingInfo) -> NSDragOperation { over = true; return .copy }
    override func draggingExited(_ s: NSDraggingInfo?) { over = false }
    override func performDragOperation(_ s: NSDraggingInfo) -> Bool {
        let p = window!.convertPoint(toScreen: s.draggingLocation), top = NSScreen.screens.first?.frame.maxY ?? 0
        receive(s.draggingPasteboard) { deliver($0, at: CGPoint(x: p.x, y: top - p.y)) }
        return true
    }
    override func draw(_ r: NSRect) {
        guard over else { return }
        NSColor(red: 0.43, green: 0.84, blue: 0.35, alpha: 0.9).setStroke()
        let b = NSBezierPath(roundedRect: bounds.insetBy(dx: 3, dy: 3), xRadius: 10, yRadius: 10); b.lineWidth = 3; b.stroke()
    }
}

final class Drop: NSObject, NSApplicationDelegate {
    var panels: [NSPanel] = [], last = NSPasteboard(name: .drag).changeCount, drag = 0
    func applicationDidFinishLaunching(_ n: Notification) {
        NSEvent.addGlobalMonitorForEvents(matching: [.leftMouseDragged]) { _ in
            let b = NSPasteboard(name: .drag)
            guard b.changeCount != self.last else { return }
            self.last = b.changeCount
            if wanted(b) { self.show() }
        }
        // Away at once when you press, a moment later when you let go: the drop comes first. Not if you drag again by then.
        NSEvent.addGlobalMonitorForEvents(matching: [.leftMouseUp, .leftMouseDown]) { e in
            if e.type == .leftMouseDown { self.drag += 1; self.hide(); return }
            let this = self.drag
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { if this == self.drag { self.hide() } }
        }
        // Leave when Ghostty has quit.
        Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { _ in
            if NSRunningApplication.runningApplications(withBundleIdentifier: bundleID).isEmpty { exit(0) }
        }
    }
    /// A clear sheet just above each Ghostty window, only while a picture is being dragged.
    func show() {
        hide()
        guard let pid = runningGhostty()?.processIdentifier else { return }
        let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
        let top = NSScreen.screens.first?.frame.maxY ?? 0
        for w in list where w[kCGWindowOwnerPID as String] as? pid_t == pid && w[kCGWindowLayer as String] as? Int == 0 {
            guard let b = w[kCGWindowBounds as String], let r = CGRect(dictionaryRepresentation: b as! CFDictionary), r.width > 100, r.height > 100,
                  let number = w[kCGWindowNumber as String] as? Int else { continue }
            let p = NSPanel(contentRect: NSRect(x: r.minX, y: top - r.maxY, width: r.width, height: r.height), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
            p.isOpaque = false; p.backgroundColor = NSColor(white: 0, alpha: 0.01); p.hasShadow = false; p.isReleasedWhenClosed = false
            p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
            p.contentView = Target(frame: NSRect(origin: .zero, size: r.size))
            p.order(.above, relativeTo: number)
            panels.append(p)
        }
    }
    func hide() { panels.forEach { $0.orderOut(nil) }; panels = [] }
}

if CommandLine.arguments.dropFirst().first == "--test" {    // saves a picture from a private pasteboard
    let b = NSPasteboard(name: .init("leet-drop-test")); b.clearContents()
    let i = NSImage(size: NSSize(width: 20, height: 10), flipped: false) { NSColor.red.setFill(); $0.fill(); return true }
    b.setData(i.tiffRepresentation!, forType: .tiff)
    let plain = NSPasteboard(name: .init("leet-drop-test2")); plain.clearContents(); plain.writeObjects([URL(fileURLWithPath: "/tmp") as NSURL])
    print("picture wanted:", wanted(b), " file left to Ghostty:", !wanted(plain), " trusted:", AXIsProcessTrusted(), " quoted:", quoted("/a b/ü (1).png"))
    receive(b) { print($0.map(\.path)); $0.forEach { try? FileManager.default.removeItem(at: $0) } }
    exit(0)
}
let lock = open(NSTemporaryDirectory() + "leet-drop.lock", O_CREAT | O_RDWR | O_CLOEXEC, 0o600)
if flock(lock, LOCK_EX | LOCK_NB) != 0 { exit(0) }
signal(SIGHUP, SIG_IGN); _ = setsid()
let app = NSApplication.shared, drop = Drop()
app.setActivationPolicy(.accessory); app.delegate = drop
app.run()
