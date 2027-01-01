// How often the core and each part look at the windows.
import Cocoa

func keepLooking(_ update: @escaping () -> Void) {
    let c = NSWorkspace.shared.notificationCenter
    for name in [NSWorkspace.didActivateApplicationNotification, NSWorkspace.activeSpaceDidChangeNotification] {
        c.addObserver(forName: name, object: nil, queue: .main) { _ in update() }
    }
    // Fast mode looks less often, and maximum saving hardly at all: a click or another app in front is noticed at once anyway.
    func again() {
        let every = setting("saver", "off") == "on" ? 2 : setting("helper-speed", "normal") == "slow" ? 0.6 : 0.15
        let t = Timer(timeInterval: every, repeats: false) { _ in Part.beat(); update(); again() }
        t.tolerance = every / 5
        RunLoop.main.add(t, forMode: .common)
    }
    again()
}
