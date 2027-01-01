// For leet check, the tests, and to check the looks: these answer or draw off the screen, and end.
import Cocoa

func answerChecks() {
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
}
