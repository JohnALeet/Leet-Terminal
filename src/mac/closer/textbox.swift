// Finding things in the words of a block.
import Foundation

/// Where the arrow of the text box is in the words of a block, or nil. In any program: the arrow
/// under a line across the screen, or else an arrow on the last lines (a shell). Not "❯ 1. Yes".
func textBoxRow(_ text: String, rows: Int) -> Int? {
    var lines = text.components(separatedBy: "\n")
    if lines.count > rows { lines = Array(lines.suffix(rows)) }
    func isArrow(_ i: Int) -> Bool {
        guard lines.indices.contains(i) else { return false }
        let l = lines[i].trimmingCharacters(in: CharacterSet(charactersIn: " \u{a0}│┃|"))
        return ["❯", "›"].contains(l.prefix(1)) && l.range(of: "^[❯›]\\s*[0-9]+[.)] ", options: .regularExpression) == nil
            && (lines[i].firstIndex { "❯›".contains($0) }.map { lines[i].distance(from: lines[i].startIndex, to: $0) } ?? 9) <= 2
    }
    func isLine(_ i: Int) -> Bool { lines.indices.contains(i) && lines[i].filter { "─━╌▔▁▄▀".contains($0) }.count > 11 }
    if let i = lines.indices.last(where: { isArrow($0) && isLine($0 - 1) }) { return i }
    guard let end = lines.indices.last(where: { !lines[$0].trimmingCharacters(in: .whitespaces).isEmpty }) else { return nil }
    return (max(0, end - 2)...end).last(where: isArrow)
}

/// The main menu (tools.zsh), if it is in the words of a block: how many rows from its last line to the last words
/// of all, both counted. A row that went on in the next one is one line here.
func menuRows(_ text: String, last words: String, cols: Int) -> Int? {
    var lines = text.components(separatedBy: "\n")
    while let l = lines.last, l.trimmingCharacters(in: .whitespaces).isEmpty { lines.removeLast() }
    let words = words.trimmingCharacters(in: .whitespacesAndNewlines)
    guard cols > 0, words.count > 7, let foot = lines.lastIndex(where: { $0.trimmingCharacters(in: .whitespaces) == words }) else { return nil }
    return lines[foot...].reduce(0) { $0 + max(1, ($1.count + cols - 1) / cols) }
}
