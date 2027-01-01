// Tells the button bars which of them you can see.
import Cocoa

extension Closer {
    /// Which terminals are in use: those in the front tab of the front window, and none while another app is in use.
    /// The button bars read it (leet, "resting"): there is no use in moving light that nobody sees.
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
}
