// Parts: this same program, started again by the core with --part NAME. So a part that crashes or hangs takes nothing
// else with it. A pipe goes from the core to each part: a byte in it means "look now", its end means that the core is gone.
import Foundation

/// The core's side: one part, started again when it ends. Each time the pause is twice as long, and after five times
/// in a row the part stays off.
final class Part {
    static var pause = 1.0, calm = 300.0                   // seconds: the first pause, and how long a part must run to count as well again
    private let name: String
    private var line = Pipe(), faults = 0, since = DispatchTime.now()
    init(_ name: String) { self.name = name; start() }

    private func start() {
        let p = Process()
        line = Pipe(); since = .now()
        let end = line.fileHandleForWriting.fileDescriptor
        _ = fcntl(end, F_SETNOSIGPIPE, 1); _ = fcntl(end, F_SETFL, O_NONBLOCK)      // a part that is gone or hangs can't stop the core
        p.executableURL = Bundle.main.executableURL; p.arguments = ["--part", name]; p.standardInput = line
        p.terminationHandler = { p in DispatchQueue.main.async { self.ended(p.terminationReason == .uncaughtSignal ? "signal \(p.terminationStatus)" : "code \(p.terminationStatus)") } }
        do { try p.run() } catch { ended("not started") }
    }
    private func ended(_ how: String) {
        if since + Part.calm < .now() { faults = 0 }
        faults += 1
        if faults == 5 { note("\(name): ended 5 times in a row (\(how)), so it stays off until leet reload. The rest goes on"); return }
        let wait = Part.pause * pow(2, Double(faults - 1))
        note("\(name): ended (\(how)), starts again in \(Int(wait.rounded(.up))) s")
        DispatchQueue.main.asyncAfter(deadline: .now() + wait) { self.start() }
    }
    func look() { _ = write(line.fileHandleForWriting.fileDescriptor, "\n", 1) }
}

/// The part's side. It has a thread of its own, so it ends with the core also while the part hangs.
extension Part {
    static var patience = 60.0                             // seconds without a beat: this part hangs
    private static var last = DispatchTime.now()           // this clock stands still while the Mac sleeps
    /// The part looked at the windows: it doesn't hang. From a timer, because those go on while a menu is open.
    static func beat() { last = .now() }
    static func answer(_ look: @escaping () -> Void) {
        beat()
        Thread.detachNewThread {
            var line = pollfd(fd: 0, events: Int16(POLLIN), revents: 0), bytes = [UInt8](repeating: 0, count: 64)
            while true {
                if poll(&line, 1, Int32(patience / 6 * 1000)) > 0 {
                    if read(0, &bytes, 64) <= 0 { _exit(0) }
                    DispatchQueue.main.async(execute: look)
                }
                if last + patience < .now() { note("\(CommandLine.arguments.last!): hangs"); _exit(3) }
            }
        }
    }
}
