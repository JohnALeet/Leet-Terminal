// Reading Ghostty's windows through macOS Accessibility.
import Cocoa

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

/// Are these still the blocks in front? Asked after Ghostty said which terminal is where: you may have gone to another tab meanwhile.
func still(_ panes: [Pane]) -> Bool {
    guard let app = runningGhostty(), let w = element(AXUIElementCreateApplication(app.processIdentifier), "AXFocusedWindow") else { return false }
    let now = layout(w).panes
    return now.count == panes.count && zip(now, panes).allSatisfy { CFEqual($0.text, $1.text) }
}
