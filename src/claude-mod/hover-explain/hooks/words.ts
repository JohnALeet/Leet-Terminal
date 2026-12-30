/** Plain words for tool calls. Nothing here asks a model: it is all worked out on the spot. */

export type Call = {
  tool_use_id?: string
  tool: string
  input: unknown
  isRunning: boolean
  isErrored: boolean
  isInterrupted: boolean
}

export const PROGRAMS: Record<string, string> = {
  awk: 'picks columns or lines out of text', bash: 'runs a script', bd: 'works with the task list', brew: 'installs or checks Mac software',
  cargo: 'builds or tests Rust code', cat: 'shows a file', chmod: 'changes who may use a file', cksum: 'checks that files are identical',
  claude: 'runs Claude Code itself', cp: 'copies files', curl: 'fetches something from the web', cut: 'trims text', diff: 'compares files',
  docker: 'works with containers', find: 'looks for files', gh: 'talks to GitHub', git: 'works with version history', grep: 'searches inside files',
  head: 'shows the start of something', jq: 'reads structured data', kill: 'stops a program', ln: 'links a file to another place', ls: 'lists files',
  make: 'builds, tests or starts the project', mkdir: 'makes a folder', mv: 'moves or renames files', node: 'runs JavaScript',
  npm: 'manages or runs JavaScript packages', npx: 'runs a JavaScript tool', open: 'opens something on the screen', osascript: 'controls a Mac app',
  pip: 'installs Python packages', ps: 'lists running programs', pytest: 'runs the Python tests', python: 'runs Python', python3: 'runs Python',
  rg: 'searches inside files', rm: 'deletes files', rsync: 'copies files between places', scp: 'copies files to or from another computer',
  sed: 'reads or changes text', sleep: 'waits a moment', sort: 'puts lines in order', ssh: 'runs something on another computer', swiftc: 'builds a Mac program',
  tail: 'shows the end of something', tar: 'packs or unpacks files', tmux: 'runs a hidden terminal', touch: 'makes an empty file', uv: 'runs or installs Python tools',
  wc: 'counts lines or words', zsh: 'runs a script',
}
const QUIET = new Set(['cd', 'echo', 'printf', 'export', 'set', 'true', 'test', 'env', 'sudo', 'time', 'command', 'exec', 'then', 'do', 'if', 'for', 'while', 'else', 'fi', 'done'])

const text = (v: unknown): string => (typeof v === 'string' ? v : '')
const name = (path: string): string => path.split('/').filter(Boolean).pop() ?? path
export const cut = (s: string, n: number): string => (s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s)

/** The programs a shell command runs, in order, once each. */
export function programs(command: string): string[] {
  const bare = command.replace(/<<-?\s*(['"]?)(\w+)\1[^\n]*\n[\s\S]*?\n\s*\2(?=\s|$)/g, ' ').replace(/'[^']*'|"(?:\\.|[^"\\])*"/g, '""')
  const found: string[] = []
  for (const part of bare.split(/\|\|?|&&?|;|\n|\$\(|\(|\{/)) {
    const word = part.trim().split(/\s+/).map(name).find(w => w !== '' && !/^\w+=/.test(w) && !QUIET.has(w))
    if (word !== undefined && word in PROGRAMS && !found.includes(word)) found.push(word)
  }
  return found
}

/** What the call does, and what that means for somebody who does not know the tool. */
export function explain(call: Call): { what: string; means: string } {
  const i = (call.input ?? {}) as Record<string, unknown>
  const file = name(text(i.file_path) || text(i.notebook_path) || text(i.path))
  switch (call.tool) {
    case 'Bash': {
      const ran = programs(text(i.command)).slice(0, 3)
      return { what: text(i.description) || 'Ran a command in the terminal', means: ran.map(p => `${p} ${PROGRAMS[p]}`).join('; ') }
    }
    case 'Read': return { what: `Read ${file}`, means: 'Looks at a file without changing it' }
    case 'Edit': case 'MultiEdit': case 'NotebookEdit': return { what: `Changed part of ${file}`, means: 'Replaces some of the text; the rest stays' }
    case 'Write': return { what: `Wrote ${file}`, means: 'Makes a new file, or replaces all of an old one' }
    case 'Grep': return { what: `Searched for "${cut(text(i.pattern), 40)}"`, means: 'Finds which files hold some words; changes nothing' }
    case 'Glob': return { what: `Looked for files named ${cut(text(i.pattern), 40)}`, means: 'Finds files by name; changes nothing' }
    case 'WebSearch': return { what: `Searched the web for "${cut(text(i.query), 60)}"`, means: 'Sends those words to a search engine' }
    case 'WebFetch': return { what: `Read a web page: ${cut(text(i.url), 60)}`, means: 'Fetches the page; changes nothing' }
    case 'Agent': case 'Task': return { what: text(i.description) || 'Started a helper', means: 'A second Claude works on one part and reports back' }
    case 'Skill': return { what: `Loaded the ${text(i.skill)} skill`, means: 'Reads instructions written for this kind of work' }
    case 'ToolSearch': return { what: 'Loaded more tools', means: 'Gets the instructions of tools it had not needed yet' }
  }
  const mcp = /^mcp__(.+?)__(.+)$/.exec(call.tool)
  return mcp ? { what: `${mcp[2]!.replace(/_/g, ' ')}`, means: `Uses the ${mcp[1]!.replace(/_/g, ' ')} connection` } : { what: call.tool, means: '' }
}

export type Kind = 'look' | 'run' | 'change' | 'web' | 'helper'
export function kind(tool: string): Kind {
  if (/^(Read|Grep|Glob|LSP|ToolSearch|Skill)$/.test(tool)) return 'look'
  if (/Edit$|^Write$/.test(tool)) return 'change'
  if (/^Web|^mcp__/.test(tool)) return 'web'
  return /^(Agent|Task)/.test(tool) ? 'helper' : 'run'
}
export const COLOURS: Record<Kind, string> = { look: '#6cb6ff', run: '#6ed658', change: '#f5c446', web: '#c792ea', helper: '#ff9e64' }
export const RED = '#ff685c'
export const colour = (calls: readonly Call[]): string =>
  calls.some(c => c.isErrored) ? RED : COLOURS[kind(calls[calls.length - 1]?.tool ?? '')]

export const outcome = (c: Call): string =>
  c.isRunning ? 'Still running' : c.isInterrupted ? 'Stopped before it finished' : c.isErrored ? 'Did not work; Claude sees the error and can try again' : 'Worked'

/** The last sentence or two of what Claude had written, without markdown. */
export function reason(said: string): string {
  const plain = said.replace(/```[\s\S]*?(```|$)/g, ' ').replace(/[*_`#>|]/g, '').replace(/\s+/g, ' ').trim()
  return cut(plain.split(/(?<=[.!?:])\s+/).slice(-2).join(' '), 180)
}

/** Each program of a command with its own words, without what is quoted; and whether something is written into a file. */
function steps(command: string): { each: string[]; writes: boolean } {
  const inner = [...command.matchAll(/\b(?:ba|z|da)?sh\s+-\w*c\s+(?:'([^']*)'|"((?:\\.|[^"\\])*)")/g)].map(m => steps(m[1] ?? m[2] ?? ''))
  const bare = command
    .replace(/<<-?\s*(['"]?)(\w+)\1([^\n]*)\n[\s\S]*?\n\s*\2(?=\s|$)/g, ' $3\n')
    .replace(/'[^']*'/g, '""')
    .replace(/"(?:\\.|[^"\\])*"/g, q => '""' + (q.match(/\$\([^()]*\)/g) ?? []).join(' '))
    .replace(/(^|\s)#[^\n]*/g, '$1')
    .replace(/\(\([^\n]*?\)\)|\[\[[^\n]*?\]\]/g, ' ')
    .replace(/\d*>&\s*[\d-]+|&?\d*>>?\s*\/dev\/(null|stdout|stderr|tty)\b/g, ' ')
  const each = bare.split(/\|\|?|&&?|;|\n|\$\(|\(|\{(?=\s)|`/).flatMap(part => {
    const words = part.trim().split(/\s+/)
    let sudo = false
    while (words.length > 0 && (words[0] === '' || /^(\w+=|-|!$)/.test(words[0]!) || QUIET.has(name(words[0]!)) || /^(xargs|nohup|timeout|npx)$/.test(name(words[0]!)) || /^\d+[smh]?$/.test(words[0]!))) sudo = words.shift() === 'sudo' || sudo
    if (words[0] === 'uv' && words[1] === 'run') words.splice(0, 2)
    if (/^python3?$/.test(name(words[0] ?? '')) && words[1] === '-m') words.splice(0, 2)
    const run = words.length === 0 ? '' : [name(words[0]!), ...words.slice(1)].join(' ')
    const also = /\s-exec(?:dir)?\s+(.+)/.exec(run)?.[1]
    return [...(sudo ? ['sudo'] : []), ...(run === '' ? [] : [run]), ...(also === undefined ? [] : [also])]
  })
  return { each: [...each, ...inner.flatMap(i => i.each)], writes: />>?\|?\s*[^\s&|;)]/.test(bare) || inner.some(i => i.writes) }
}

/** What a step changes, on what, and why you would care. Worked out here, from the step itself. */
export function impact(c: Call): { effect: string; matters: string } {
  const i = (c.input ?? {}) as Record<string, unknown>, k = kind(c.tool), command = text(i.command)
  const file = name(text(i.file_path) || text(i.notebook_path) || text(i.path))
  const undo = 'You can look at it and put it back: leet review.'
  if (c.isErrored) return { effect: 'It did not work, so what it was meant to change may be unchanged or half done.', matters: 'The next steps count on it. Check that Claude noticed and tried again.' }
  if (k === 'change') return { effect: `Changes ${file || 'a file'} on this computer. Everything that uses that file behaves differently from now on.`, matters: undo }
  if (k === 'look') return { effect: 'Nothing changes: it only reads.', matters: 'What it finds decides what Claude does next.' }
  if (command === '') return { effect: 'It hands work to another tool. Your files change only if that tool says so.', matters: 'Its answer decides what Claude does next.' }
  const says: Array<[RegExp, string, string]> = [
    [/^git\s+(?:-[Cc]\s+\S+\s+|--\S+\s+)*push\b/, 'Sends saved work to GitHub, where others with access can see it.', 'This leaves your computer, and taking it back is hard.'],
    [/^(rm|rmdir|unlink)(\s|$)|^find\s.*\s-delete\b/, 'Deletes files on this computer.', 'Deleted files do not go to the Trash.'],
    [/^(ssh|scp|rsync)\s/, 'Works on another computer, not only this one.', 'Undo here does not reach the other computer.'],
    [/^git\s+(?:-[Cc]\s+\S+\s+|--\S+\s+)*commit\b/, 'Saves the changes as a step in the project’s history, on this computer.', 'You can always come back to this point.'],
    [/^git\s+(?:-[Cc]\s+\S+\s+|--\S+\s+)*(reset|checkout|switch|restore|clean|rebase|merge|pull|stash)\b/, 'Changes which version of the project’s files you have.', 'Work that was not saved in git could be replaced.'],
    [/^(sudo|chmod|chown|launchctl)\b|^defaults\s+write\b/, 'Changes a setting of the computer itself, not only of the project.', 'It can affect other programs too.'],
    [/^(brew|npm|pip3?|uv|cargo|pkg|apt(-get)?)\s+(-\S+\s+)*(install|add|i|upgrade|sync)\b/, 'Puts new software on this computer, for this project or for everything.', 'The project may need it from now on.'],
    [/^(kill|pkill|killall)\s/, 'Stops a program that is running.', 'What that program had not saved is lost.'],
    [/^(pytest|tsc|eslint|ruff|mypy|jest|vitest|shellcheck)\b|^(npm|pnpm|yarn|bun|make|cargo|go|swift|leet|claude|node)\s(.*\s)?-{0,2}(test|tests|check|lint|validate)\b|^((ba|z)?sh|python3?|node)\s+(\S*\/)?tests?\b|^(run[-_]?)?tests?\.\w+/, 'Runs checks. It should not change your files.', 'It shows whether the last changes work.'],
    [/^(curl|wget|gh)\s/, 'Talks to a service on the internet.', 'What it fetches decides what Claude does next.'],
    [/^(mv|cp|ln|mkdir|touch|unzip|install|dd|truncate)\s|^tar\s+(?!-?\w*t)|^sed\s+(-\S+\s+)*(-\w*i|--in-place)|^tee\s+(?!\/dev\/)/, 'Makes, moves or changes files on this computer.', undo],
    [/^(make|swiftc|cargo|gcc|clang|xcodebuild)\b|^(npm|pnpm|yarn|bun|go|swift|docker)\s(.*\s)?build\b|^build(\.\w+)?(\s|$)/, 'Builds the program again from its parts.', 'What you start next is the new version.'],
  ]
  const { each, writes } = steps(command)
  const inFile = writes || (each.some(x => /^(python3?|node|perl|ruby)\b/.test(x)) && /\bwrite(_\w+|File\w*)?\(/.test(command))
  const hit = says.find(([re, effect]) => each.some(x => re.test(x)) || (inFile && effect.startsWith('Makes, moves')))
  return hit === undefined ? { effect: 'Mostly reads. No change to your files that can be seen from the command.', matters: 'What it finds decides what Claude does next.' } : { effect: hit[1], matters: hit[2] }
}
