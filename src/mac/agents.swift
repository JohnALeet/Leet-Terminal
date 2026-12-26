// The AI agents at work, in a small panel that stays over every window.
// Everything it knows and does comes from agents.py, so it is the same list as `wave agents`.
import SwiftUI
import AppKit

struct Agent: Decodable, Identifiable, Equatable {
    let id, ai, kind, model, name, folder, state, doing, said, review, parent: String
    let files: [String]; let time: Double
    var needs: Bool { state == "needs you" || !review.isEmpty }
}
let home = NSHomeDirectory(), script = home + "/.local/share/wave-blocks/agents.py"

func ask(_ args: [String], _ done: @escaping (Data) -> Void) {
    DispatchQueue.global().async {
        let p = Process(), pipe = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/python3"); p.arguments = [script] + args
        p.standardOutput = pipe; p.standardError = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return }
        let d = pipe.fileHandleForReading.readDataToEndOfFile(); p.waitUntilExit()
        DispatchQueue.main.async { done(d) }
    }
}

final class Model: ObservableObject {
    @Published var all: [Agent] = []
    @Published var note = ""
    @Published var show = UserDefaults.standard.string(forKey: "show") ?? "all" { didSet { UserDefaults.standard.set(show, forKey: "show") } }
    private var busy = false
    func load() {
        if busy { return }; busy = true
        ask(["json"]) { d in
            self.busy = false
            if let a = try? JSONDecoder().decode([Agent].self, from: d), a != self.all { self.all = a }
        }
    }
    func does(_ args: [String]) {
        ask(args) { d in
            self.note = String(decoding: d, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            self.load()
            DispatchQueue.main.asyncAfter(deadline: .now() + 4) { self.note = "" }
        }
    }
    var shown: [Agent] { all.filter { show == "all" || show == "now" && $0.state == "working" || show == "need" && $0.needs } }
}

struct Row: View {
    let a: Agent; @ObservedObject var m: Model
    @State private var words = ""; @State private var more = false; @State private var over = false
    var colour: Color { a.state == "working" ? .green : a.needs ? .orange : a.state == "finished" ? .blue : .gray }
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Circle().fill(colour).frame(width: 8, height: 8)
                Text(a.name).font(.system(size: 13, weight: .semibold)).lineLimit(1)
                Spacer(minLength: 4)
                Text(a.state).font(.system(size: 11)).foregroundColor(colour)
            }
            Text([a.parent.isEmpty ? a.ai : "helper", a.model, a.parent.isEmpty ? (a.folder as NSString).lastPathComponent : ""].filter { !$0.isEmpty }.joined(separator: " · "))
                .font(.system(size: 11)).foregroundColor(.secondary).lineLimit(1)
            if !a.doing.isEmpty { Text(a.doing).font(.system(size: 12)).lineLimit(2) }
            if !a.review.isEmpty { Text("For you: " + a.review).font(.system(size: 12)).foregroundColor(.orange).lineLimit(2) }
            if more {
                if !a.said.isEmpty { Text(a.said).font(.system(size: 12)).textSelection(.enabled) }
                if !a.files.isEmpty { Text("Changed: " + a.files.suffix(6).map { ($0 as NSString).lastPathComponent }.joined(separator: ", ")).font(.system(size: 11)).foregroundColor(.secondary) }
                HStack {
                    TextField(a.parent.isEmpty ? "Tell it something" : "Tell it something, through its chat", text: $words).textFieldStyle(.roundedBorder).onSubmit(send)
                    Button("Send", action: send).disabled(words.isEmpty)
                }
                HStack {
                    Button("Go to it") { m.does(["open", a.id]) }
                    if a.state == "working" { Button("Stop") { m.does(["stop", a.id]) } }
                    if a.ai == "Claude Code" && a.parent.isEmpty {
                        Menu("Model") { ForEach(["Opus", "Sonnet", "Haiku"], id: \.self) { n in Button(n) { m.does(["tell", a.id, "/model " + n.lowercased()]) } } }.frame(width: 90)
                    }
                }.controlSize(.small)
            }
        }
        .padding(9).padding(.leading, a.parent.isEmpty ? 0 : 14)
        .background(RoundedRectangle(cornerRadius: 9).fill(Color.primary.opacity(over ? 0.10 : 0.05)))
        .overlay(RoundedRectangle(cornerRadius: 9).stroke(over ? colour : Color.primary.opacity(0.08), lineWidth: over ? 1.5 : 1))
        .contentShape(Rectangle())
        .onTapGesture { more.toggle() }
        .onHover { over = $0; if $0 { NSCursor.pointingHand.push() } else { NSCursor.pop() } }
    }
    func send() { if !words.isEmpty { m.does(["tell", a.id, words]); words = "" } }
}

struct Panel: View {
    @ObservedObject var m: Model
    var body: some View {
        VStack(spacing: 8) {
            Picker("", selection: $m.show) { Text("All").tag("all"); Text("At work").tag("now"); Text("Need you").tag("need") }.pickerStyle(.segmented).labelsHidden()
            ScrollView { LazyVStack(spacing: 6) {
                ForEach(m.shown) { Row(a: $0, m: m) }
                if m.shown.isEmpty { Text("None now").foregroundColor(.secondary).padding(.top, 30) }
            } }
            if !m.note.isEmpty { Text(m.note).font(.system(size: 11)).foregroundColor(.secondary) }
        }.padding(10).frame(minWidth: 260, minHeight: 160)
    }
}

final class Delegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let m = Model(); var panel: NSPanel!
    func applicationDidFinishLaunching(_ n: Notification) {
        panel = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 340, height: 460), styleMask: [.titled, .closable, .resizable, .utilityWindow, .nonactivatingPanel, .fullSizeContentView], backing: .buffered, defer: false)
        panel.title = "Agents"; panel.level = .floating; panel.hidesOnDeactivate = false; panel.delegate = self
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        panel.titlebarAppearsTransparent = true; panel.isMovableByWindowBackground = true; panel.isOpaque = false; panel.backgroundColor = .clear
        let glass = NSVisualEffectView(); glass.material = .hudWindow; glass.state = .active; glass.blendingMode = .behindWindow
        let v = NSHostingView(rootView: Panel(m: m)); v.translatesAutoresizingMaskIntoConstraints = false
        glass.addSubview(v); panel.contentView = glass
        NSLayoutConstraint.activate([v.topAnchor.constraint(equalTo: glass.topAnchor, constant: 22), v.bottomAnchor.constraint(equalTo: glass.bottomAnchor), v.leadingAnchor.constraint(equalTo: glass.leadingAnchor), v.trailingAnchor.constraint(equalTo: glass.trailingAnchor)])
        if !panel.setFrameUsingName("agents"), let s = NSScreen.main?.visibleFrame { panel.setFrameOrigin(NSPoint(x: s.maxX - 360, y: s.maxY - 480)) }
        panel.setFrameAutosaveName("agents")
        panel.orderFrontRegardless(); m.load()
        Timer.scheduledTimer(withTimeInterval: 3, repeats: true) { _ in self.m.load() }
    }
    func windowWillClose(_ n: Notification) { NSApp.terminate(nil) }
}
let app = NSApplication.shared, d = Delegate()
app.setActivationPolicy(.accessory); app.delegate = d; app.run()
