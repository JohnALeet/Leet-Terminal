// The AI agents at work, in a small panel that stays over every window.
// Everything it knows and does comes from agents.py, so it is the same list as `leet agents`.
import SwiftUI
import AppKit

struct Agent: Decodable, Identifiable, Equatable {
    let id, ai, kind, model, name, folder, state, doing, said, review, parent: String
    let files: [String]; let time: Double
    /// A sign and a colour of its own for each AI, the colours as on the page.
    var look: (String, Color) {
        func c(_ r: Double, _ g: Double, _ b: Double) -> Color { Color(red: r / 255, green: g / 255, blue: b / 255) }
        switch ai {
        case "Claude Code": return ("wand.and.stars", c(242, 158, 98))
        case "Kiro": return ("paperplane.fill", c(182, 140, 255))
        case "Gemini": return ("star.fill", c(104, 172, 255))
        case "Codex": return ("chevron.left.forwardslash.chevron.right", c(84, 214, 178))
        case "Qwen": return ("cpu", c(255, 128, 190))
        case "Aider": return ("wrench.fill", c(242, 210, 84))
        case "OpenCode": return ("cube.fill", c(214, 220, 226))
        case "Goose": return ("bird.fill", c(110, 216, 240))
        default: return ("terminal.fill", c(170, 184, 170))
        }
    }
    var needs: Bool { state == "needs you" || !review.isEmpty }
}
let home = NSHomeDirectory(), script = home + "/.local/share/leet-blocks/agents.py"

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
    @State private var choices: [[String]] = []; @State private var report = ""; @State private var naming = false; @State private var newName = ""
    var colour: Color { a.state == "working" ? .green : a.needs ? .orange : a.state == "finished" ? .blue : .gray }
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Image(systemName: a.look.0).font(.system(size: 11, weight: .bold)).foregroundColor(.black).frame(width: 22, height: 18).background(RoundedRectangle(cornerRadius: 5).fill(a.look.1))
                Text(a.name).font(.system(size: 13, weight: .semibold)).lineLimit(1)
                Spacer(minLength: 4)
                Circle().fill(colour).frame(width: 7, height: 7)
                Text(a.state).font(.system(size: 11)).foregroundColor(colour)
            }
            Text([a.parent.isEmpty ? a.ai : a.ai + " helper", a.model, a.parent.isEmpty ? (a.folder as NSString).lastPathComponent : ""].filter { !$0.isEmpty }.joined(separator: " · "))
                .font(.system(size: 11)).foregroundColor(.secondary).lineLimit(1)
            if !a.doing.isEmpty { Text(a.doing).font(.system(size: 12)).lineLimit(2) }
            if !a.review.isEmpty { Text("For you: " + a.review).font(.system(size: 12)).foregroundColor(.orange).lineLimit(2) }
            if more {
                if !report.isEmpty {
                    ScrollView { Text(.init(report)).font(.system(size: 12)).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading) }.frame(height: 220)
                } else if !a.said.isEmpty { Text(a.said).font(.system(size: 12)).textSelection(.enabled) }
                if !a.files.isEmpty { Text("Changed: " + a.files.suffix(6).map { ($0 as NSString).lastPathComponent }.joined(separator: ", ")).font(.system(size: 11)).foregroundColor(.secondary) }
                if naming {
                    TextField("Its name. Empty: its own name again", text: $newName).textFieldStyle(.roundedBorder).onSubmit { m.does(["name", a.id, newName]); naming = false }
                }
                ForEach(choices, id: \.self) { c in
                    Button { m.does(["do", a.id] + c); choices = [] } label: { Text(c[0]).lineLimit(2).frame(maxWidth: .infinity, alignment: .leading) }.controlSize(.small)
                }
                HStack {
                    TextField(a.parent.isEmpty ? "Tell it something" : "Tell it something, through its chat", text: $words).textFieldStyle(.roundedBorder).onSubmit(send)
                    Button("Send", action: send).disabled(words.isEmpty)
                }
                HStack {
                    Button("Go to it") { m.does(["open", a.id]) }
                    Button(report.isEmpty ? "Read" : "Less") { if report.isEmpty { ask(["read", a.id]) { report = String(decoding: $0, as: UTF8.self); m.load() } } else { report = "" } }
                    Button("Rename") { newName = a.name; naming.toggle() }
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
        .onTapGesture { more.toggle(); if more { fetch() } }
        .onChange(of: a.state) { _ in if more { fetch() } }
        .onHover { over = $0; if $0 { NSCursor.pointingHand.push() } else { NSCursor.pop() } }
    }
    func fetch() { ask(["options", a.id]) { choices = (try? JSONDecoder().decode([[String]].self, from: $0)) ?? [] } }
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
