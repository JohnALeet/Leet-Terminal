// The window that chooses files to attach.
import Cocoa

/// Attach: a search bar, the recent files under it, and the other ways to choose. A Mac window, not a terminal.
final class AttachWindow: NSPanel, NSTableViewDataSource, NSTableViewDelegate, NSSearchFieldDelegate {
    let id: String
    var give: ([String]) -> Void = { _ in }, newFile: () -> String = { "" }, gone: () -> Void = {}
    private let field = NSSearchField(), table = NSTableView(), status = NSTextField(labelWithString: ""), attachButton = NSButton()
    private var files: [URL] = [], asked = 0, away: Any?, choosing = false, looking = false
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

    private func show(_ new: [URL], _ words: String) { looking = false; files = new; table.reloadData(); status.stringValue = words; attachButton.isEnabled = false }
    override func close() { asked += 1; if let a = away { NSEvent.removeMonitor(a); away = nil }; super.close(); gone() }
    override func cancelOperation(_ sender: Any?) { close() }
    private func done(_ paths: [String]) { let g = give; close(); g(paths) }

    // Searching: names first, then words inside files, with Spotlight.
    func controlTextDidChange(_ n: Notification) {
        asked += 1
        let me = asked, words = field.stringValue.trimmingCharacters(in: .whitespaces)
        if words.isEmpty { show(Clips.recent(), "Recent files. Click one, or Cmd click several, then Attach."); return }
        status.stringValue = "Looking…"; looking = true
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
        case #selector(NSResponder.insertNewline(_:)):
            if looking { return true }                       // the list is still of what you typed before
            if table.selectedRowIndexes.isEmpty, !files.isEmpty { table.selectRowIndexes([0], byExtendingSelection: false) }; attach(); return true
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
