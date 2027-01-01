// The battery: fast mode by itself, and the window that asks about it.
import Cocoa
import IOKit.ps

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
