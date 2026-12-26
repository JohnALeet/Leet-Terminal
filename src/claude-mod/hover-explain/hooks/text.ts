/** Reading Claude's replies: which lines hold highlighted words, and what each one is. */

export type Word = { text: string; code?: boolean; bold?: boolean; italic?: boolean; href?: string }
export type Part = { kind: 'markdown'; text: string } | { kind: 'line'; lead: string; indent: number; tokens: Word[][] }

const INLINE = /(`+)([^`]|[^`][\s\S]*?[^`])\1(?!`)|\*\*([^*]+?)\*\*|(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])|\[([^\]]+)\]\(([^)\s]+)\)/

/** Cuts a line into words, each a list of pieces that must stay together: `code`, then its comma. */
export function tokens(line: string, style: Omit<Word, 'text'> = {}): Word[][] {
  const out: Word[][] = []
  let glued = false
  const plain = (s: string, st: Omit<Word, 'text'>) => {
    for (const bit of s.split(/(\s+)/)) {
      if (bit === '') continue
      if (/^\s+$/.test(bit)) { glued = false; continue }
      const w = { ...st, text: bit }
      if (glued && out.length > 0) out[out.length - 1]!.push(w)
      else out.push([w])
      glued = true
    }
  }
  const put = (w: Word) => {
    if (glued && out.length > 0) out[out.length - 1]!.push(w)
    else out.push([w])
    glued = true
  }
  const walk = (s: string, st: Omit<Word, 'text'>) => {
    let rest = s
    while (rest !== '') {
      const m = INLINE.exec(rest)
      if (m === null) return plain(rest, st)
      plain(rest.slice(0, m.index), st)
      if (m[2] !== undefined) put({ ...st, text: m[2].trim(), code: true })
      else if (m[3] !== undefined) walk(m[3], { ...st, bold: true })
      else if (m[4] !== undefined) walk(m[4], { ...st, italic: true })
      else plain(m[5]!, { ...st, href: m[6]! })
      rest = rest.slice(m.index + m[0].length)
    }
  }
  walk(line, style)
  return out
}

/** The highlighted words of a reply, once each, outside code blocks. */
export function codes(text: string): string[] {
  const bare = text.replace(/^( *)(```|~~~)[\s\S]*?^\1\2\s*$/gm, '')
  return [...new Set([...bare.matchAll(/(`+)([^`]|[^`][\s\S]*?[^`])\1(?!`)/g)].map(m => m[2]!.trim()))].filter(c => c !== '' && c.length <= 120)
}

/** A reply as parts: lines with highlighted words, and everything else, which stays markdown. */
export function parts(text: string): Part[] {
  const out: Part[] = []
  let held: string[] = [], fence = '', paragraph: string[] = []
  const flush = () => {
    const t = held.join('\n').replace(/^\n+|\s+$/g, '')
    if (t !== '') out.push({ kind: 'markdown', text: t })
    held = []
  }
  const end = () => {
    if (paragraph.length === 0) return
    const whole = paragraph.join('\n'), item = /^(\s*)([-*+]|\d+[.)])\s+/.exec(whole)
    const plain = !/`[^`]/.test(whole) || /^\s*(\||>|#|<|!\[)/.test(whole) || /^ {4,}/.test(whole) && item === null || /\\`|\$\$/.test(whole)
    if (plain) held.push(whole)
    else {
      flush()
      const body = item === null ? whole : whole.slice(item[0].length)
      const lead = item === null ? '' : /\d/.test(item[2]!) ? item[2]! : '-'
      out.push({ kind: 'line', lead, indent: item === null ? 0 : item[1]!.length, tokens: tokens(body.replace(/\s*\n\s*/g, ' ')) })
    }
    paragraph = []
  }
  for (const l of text.split('\n')) {
    const mark = /^\s*(```+|~~~+)/.exec(l)
    if (fence !== '') { held.push(l); if (mark !== null && l.trim().startsWith(fence)) fence = ''; continue }
    if (mark !== null) { end(); fence = mark[1]!; held.push(l); continue }
    if (l.trim() === '') { end(); held.push(''); continue }
    if (/^\s*([-*+]|\d+[.)])\s+/.test(l) || /^\s*[|>#]/.test(l) || /^\s*[|]/.test(paragraph[0] ?? '')) end()
    paragraph.push(l)
  }
  end(); flush()
  return out
}

/** The file or folder a highlighted word names, or nothing. A line number at the end is left off. */
export function asPath(code: string, home: string, cwd: string): string | undefined {
  const c = code.replace(/:\d+(:\d+)?$/, '').replace(/\/+$/, m => (code === m ? '/' : ''))
  if (/\s/.test(c) && !/^[~/]/.test(c) || /[*?<>|"$;&]/.test(c) || c.length > 300) return undefined
  if (c === '~') return home
  if (c.startsWith('~/')) return home + c.slice(1)
  if (/^\/[\w.]/.test(c)) return /^\/[a-z][\w-]*$/.test(c) && !/^\/(tmp|etc|usr|var|bin|opt|dev)$/.test(c) ? undefined : c
  if (/^(\.\.?\/|[\w@.-]+\/)/.test(c) || /^[\w.-]+\.[A-Za-z][A-Za-z0-9]{0,7}$/.test(c)) return `${cwd}/${c.replace(/^\.\//, '')}`
  return undefined
}

/** The first words a file says about itself: its opening comment, docstring or heading. */
export function about(source: string): string {
  const lines = source.split('\n').slice(0, 40)
  if (/^\s*\{/.test(source)) {
    const d = /"description"\s*:\s*"((?:\\.|[^"\\])*)"/.exec(source.slice(0, 4000))
    return d === null ? '' : d[1]!
  }
  const found: string[] = []
  let quoted = false
  for (const raw of lines) {
    const l = raw.trim()
    if (l.startsWith('#!') || l === '' && found.length === 0 || /^(---|\/\/ swift-tools|<!doctype|<\?xml|@charset|["']use strict)/i.test(l)) continue
    const open = /^(?:[rRuU]?"""|'''|\/\*\*?|<!--)\s*(.*)$/.exec(l)
    const note = quoted ? l : open !== null ? open[1]! : /^(?:#+|\/\/+|--|;+|%+|\*)\s+(.*)$/.exec(l)?.[1]
    if (note === undefined || quoted && note === '') break
    if (open !== null) quoted = true
    const clean = note.replace(/("""|'''|\*\/|-->).*$/, '').replace(/^\*\s?/, '').trim()
    if (clean !== '') found.push(clean)
    if (/("""|'''|\*\/|-->)/.test(open === null ? l : open[1]!)) break
    if (found.join(' ').length > 220) break
  }
  return found.join(' ').replace(/\s+/g, ' ')
}

export const KINDS: Record<string, string> = {
  py: 'Python program', js: 'JavaScript', mjs: 'JavaScript', ts: 'TypeScript', tsx: 'TypeScript for screens', swift: 'Swift, for Mac programs', sh: 'shell script', zsh: 'zsh script',
  md: 'notes in Markdown', json: 'settings or data', jsonl: 'a log of data, one entry on each line', html: 'web page', css: 'how a web page looks', glsl: 'an effect the graphics card draws',
  png: 'picture', jpg: 'picture', jpeg: 'picture', webp: 'picture', gif: 'picture', pdf: 'PDF document', csv: 'table', toml: 'settings', yml: 'settings', yaml: 'settings', conf: 'settings', plist: 'Mac settings', lean: 'Lean proof', sqlite: 'database', txt: 'text',
}
export const size = (n: number): string => (n < 1000 ? `${n} bytes` : n < 1e6 ? `${Math.round(n / 1000)} KB` : n < 1e9 ? `${(n / 1e6).toFixed(1)} MB` : `${(n / 1e9).toFixed(1)} GB`)
export function ago(ms: number): string {
  const s = Math.max(0, ms / 1000)
  for (const [n, unit] of [[86400, 'day'], [3600, 'hour'], [60, 'minute']] as const) if (s >= n) return `${Math.floor(s / n)} ${unit}${s >= 2 * n ? 's' : ''} ago`
  return 'just now'
}
export const keyOf = (prompt: string): string => prompt.replace(/\s+/g, ' ').trim().slice(0, 240)

/** The first JSON object or list in a model's answer. */
export function json(answer: string): unknown {
  const from = answer.search(/[[{]/), to = Math.max(answer.lastIndexOf('}'), answer.lastIndexOf(']'))
  if (from < 0 || to < from) return undefined
  try { return JSON.parse(answer.slice(from, to + 1)) } catch { return undefined }
}
