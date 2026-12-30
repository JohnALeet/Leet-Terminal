import { expect, test } from 'claude-code/testing'
import { DARKER, MOVING, PAINTS } from '../hooks/register'
import { COLOURS, RED } from '../hooks/words'
import { about, asPath, codes, json, parts, tokens } from '../hooks/text'

test('reading a reply', async () => {
  expect(codes('Use `a b` and `c`, `c`.\n```\n`no`\n```').join('|')).toBe('a b|c')
  expect(tokens('see `x.py`, **now `y`** ok').map(t => t.map(w => w.text).join('')).join('|')).toBe('see|x.py,|now|y|ok')
  const p = parts('Hello.\n\n- one `a`\n- two\n\n```py\nx = `1`\n```\n\n| `t` | u |\n|---|---|\n| 1 | 2 |\n\n1. do `b`')
  expect(p.map(x => x.kind).join()).toBe('markdown,line,markdown,line')
  expect(asPath('~/.local/share/x.py', '/Users/j', '/p')).toBe('/Users/j/.local/share/x.py')
  expect(asPath('app/tap.py:12', '/Users/j', '/p')).toBe('/p/app/tap.py')
  expect(asPath('/desk', '/Users/j', '/p')).toBe(undefined)
  expect(asPath('! leet chat', '/Users/j', '/p')).toBe(undefined)
  expect(about('#!/usr/bin/env python3\n"""Runs a program.\nTwo things:\n\nmore"""\n')).toBe('Runs a program. Two things:')
  expect(about('// A soft halo.\n// Drawn late.\nconst x')).toBe('A soft halo. Drawn late.')
  expect((json('Sure: {"did":"x"}') as any).did).toBe('x')
})

const world = (on: any, settings = '', keys = '', list = '', names: string[] = [], home = '/Users/j') => {
  on('env.get', () => ({ value: home }))
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 's1' }))
  on('session.start', (_: any, e: any) => ({ cwd: e.cwd }))
  on('command.register', (_: any, e: any) => { names.push(e.name); return { value: { command: e.name } } })
  on('store.get', () => ({ value: undefined }))
  on('store.set', () => ({ value: undefined }))
  on('store.keys', () => ({ value: [] }))
  on('clock.now', () => ({ value: Date.now() }))
  on('clock.every', () => ({ deny: 'no timers in a test' }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('fs.stat', (_: any, e: any) => { if (/missing/.test(e.path)) throw new Error('gone'); return { value: { kind: /\.\w+$/.test(e.path.replace('/.local', '')) ? 'file' : 'dir', size: 2100, mtimeMs: Date.now() - 7200000, isLink: false } } })
  on('fs.list', () => ({ value: [{ name: 'blocks.py', kind: 'file', size: 9, mtimeMs: 1, isLink: false }, { name: 'state', kind: 'dir', size: 0, mtimeMs: 0, isLink: false }] }))
  on('fs.read', (_: any, e: any) => ({ value: /slash\.txt$/.test(e.path) ? list : /leet-settings/.test(e.path) ? settings : /leet-keys/.test(e.path) ? keys : '"""Clickable blocks for the terminal."""\nimport os\n' }))
  on('session.messages', () => ({ value: [
    { role: 'user', text: 'Fix the leet chat command', toolUses: [], uuid: 'u1' },
    { role: 'assistant', text: 'I fixed `~/w/blocks.py`.', uuid: 'a1', toolUses: [{ tool_use_id: 't', tool: 'Edit', input: { file_path: '/Users/j/w/blocks.py' } }, { tool_use_id: 't2', tool: 'Bash', input: { command: 'ls' } }] },
  ] }))
  on('ui.render', ($: any, e: any) => { const { Text } = $.ui.resolve(e); return <Text>{e.component === 'StatusLine' ? e.props.text.replace(/\u001b\[[\d;]*m/g, '') : 'engine row'}</Text> })
}
const PROMPT = { plugin: 'hover-explain', component: 'UserMessage', requestId: 'r1', surface: 'terminal', props: { text: 'Fix the leet chat command', origin: { kind: 'composer' }, isExpanded: false } }
const REPLY = { plugin: 'hover-explain', component: 'AssistantMessage', requestId: 'r2', surface: 'terminal', props: { text: 'See `~/w/blocks.py`, then `DIMMEST`.\n\n- in `~/w` now', isFirstOfReply: true } }
const PANEL = { plugin: 'hover-explain', component: 'Pane', requestId: 'context', surface: 'terminal', props: { title: 'Context', isFocused: false, bodyColumns: 60, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} } }
const has = async (ui: any, text: RegExp) => (await ui.find({ type: 'Text', text })) !== undefined

test('a prompt has a card, and its button opens the panel', async ($: any, on: any) => {
  world(on)
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(PROMPT)
  expect(await has(ui, /engine row/)).toBe(true)
  expect(await has(ui, /What came of this prompt/)).toBe(true)
  expect(await has(ui, /1 file changed, 1 command run/)).toBe(true)
  await ui.press({ key: 'details' })
  const pane = await $.ui.mount(PANEL)
  expect(await has(pane, /What was done/)).toBe(true)
  expect((await pane.find({ type: 'Button', key: 'f:0' })) !== undefined).toBe(true)
})

test('highlighted words: files, folders and other words', async ($: any, on: any) => {
  world(on)
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(REPLY)
  expect(await has(ui, /Clickable blocks for the terminal/)).toBe(true)
  expect(await has(ui, /state\/ {2}blocks\.py/)).toBe(true)
  expect(await has(ui, /Click it to see where it came up/)).toBe(true)
  await ui.press({ key: 'open:l1:2' })
  const pane = await $.ui.mount(PANEL)
  expect((await pane.find({ type: 'Button', key: 'e:0' }))?.text).toBe('state/')
  await pane.press({ key: 'e:1' })
  expect((await pane.find({ type: 'Code' })) !== undefined).toBe(true)
})

test('suggested actions fill the text box', async ($: any, on: any) => {
  world(on)
  let filled = ''
  on('model.fork', () => ({ value: { isAnswered: true, text: '[{"title":"Test it","why":"To be sure","prompt":"Run the tests"},{"title":"B","why":"","prompt":"b"},{"title":"C","why":"","prompt":"c"}]', usage: {} } }))
  on('prompt.read', () => ({ value: { text: '', cursor: 0 } }))
  on('prompt.fill', (_: any, e: any) => { filled = e.text; return { isFilled: true } })
  on('ui.toast', () => ({ value: undefined }))
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(PROMPT)
  await ui.press({ key: 'suggest' })
  const pane = await $.ui.mount(PANEL)
  for (let i = 0; i < 40 && (await pane.find({ type: 'Button', key: 'act:0' })) === undefined; i++) await new Promise<void>(r => queueMicrotask(r))
  await pane.press({ key: 'act:0' })
  expect(filled).toBe('Run the tests')
})

test('a tool line opens its steps, with key words', async ($: any, on: any) => {
  world(on)
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ plugin: 'hover-explain', component: 'ToolUse', requestId: 't8', surface: 'terminal', props: { tool_use_id: 't8', tool: 'Bash', input: { command: 'git status | grep x', description: 'Look for x' }, isRunning: false, isErrored: false, isInterrupted: false, isExpanded: false } })
  await ui.press({ key: 'more' })
  const pane = await $.ui.mount(PANEL)
  expect(await has(pane, /Key words/)).toBe(true)
  expect(await has(pane, /searches inside files/)).toBe(true)
})

test('buttons under the last prompt', async ($: any, on: any) => {
  world(on)
  const did: string[] = []
  on('turn.abort', (_: any, e: any) => { did.push('stop ' + e.turnId); return { value: undefined } })
  on('turn.start', (_: any, e: any) => ({ turnId: e.turnId }))
  on('session.load', (_: any, e: any) => { did.push('load ' + e.messages.length); return { skip: 'only a test' } })
  on('prompt.read', () => ({ value: { text: '', cursor: 0 } }))
  on('prompt.fill', (_: any, e: any) => { did.push('fill ' + e.text); return { isFilled: true } })
  on('prompt.submit', (_: any, e: any) => { did.push(`send ${e.wait} ${e.text}`); return { text: e.text } })
  on('ui.toast', () => ({ value: undefined }))
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  await $.turn.start({ text: 'Fix the leet chat command', turnId: 't1' })
  const ui = await $.ui.mount(PROMPT)
  await ui.press({ key: 'steer' })
  await ui.input({ key: 'say', text: 'Use Python' })
  expect(did.join()).toBe('send false Use Python')
  await ui.press({ key: 'stop' })
  expect(did[1]).toBe('stop t1')
  expect((await ui.find({ key: 'go' }))?.text).toBe('▶ Go on from where it stopped')
  await ui.press({ key: 'edit' })
  expect(did.slice(2).join()).toBe('load 0')
  await ui.press({ key: 'delete' })
  await ui.press({ key: 'yes' })
  expect(did.at(-1)).toBe('load 0')
})

test('switched off, Claude draws everything itself', async ($: any, on: any) => {
  world(on, 'start on\ncontext off\nprompt-buttons off\n')
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  for (const m of [PROMPT, REPLY]) {
    const ui = await $.ui.mount(m)
    expect(await has(ui, /engine row/)).toBe(true)
    expect(await has(ui, /What came|Clickable/)).toBe(false)
    await ui.unmount()
  }
})

test('a picture in the chat stays free to click', async ($: any, on: any) => {
  world(on)
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ plugin: 'hover-explain', component: 'ToolUse', requestId: 't9', surface: 'terminal', props: { tool_use_id: 't9', tool: 'Read', input: { file_path: '/a/b.png' }, isRunning: false, isErrored: false, isInterrupted: false, isExpanded: false } })
  expect((await ui.find({ type: 'Box', key: 'mark' })) !== undefined).toBe(true)
  expect(await ui.find({ type: 'Box', key: 'call' })).toBe(undefined)
})

const KEYLIST = 'cmd+p = find | Find anything\n# x\ncmd+opt+r = toggle reading | Reading mode\n'
test('summary: what was done, why, the effect, and what to ask next', async ($: any, on: any) => {
  world(on)
  on('model.complete', () => ({ value: { isAnswered: true, text: '{"did":"Repaired the command","why":"It opens again","effect":"One file is different","terms":[]}' } }))
  on('model.fork', () => ({ value: { isAnswered: true, text: '[{"title":"Try it","why":"To be sure","prompt":"Run leet chat once"}]' } }))
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const band = await $.ui.mount({ plugin: 'hover-explain', component: 'AbovePrompt', requestId: 'b', surface: 'terminal', props: {} })
  await band.press({ key: 'summary' })
  await new Promise(r => setTimeout(r, 50))
  const pane = await $.ui.mount(PANEL)
  for (const words of [/Summary of this answer/, /Repaired the command/, /It opens again/, /One file is different/, /What you could ask next/]) expect(await has(pane, words)).toBe(true)
  expect((await pane.find({ type: 'Button', key: 'act:0' })) !== undefined).toBe(true)
})

test('the running line of keys goes under the usage meter', async ($: any, on: any) => {
  world(on, '', KEYLIST)
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ plugin: 'hover-explain', component: 'StatusLine', requestId: 's', surface: 'terminal', props: { text: 'meter', isManaged: false, isWorking: false, maxRows: 5, columns: 100 } })
  for (const words of [/meter/, /Cmd P/, /Find anything/, /Cmd Option R/]) expect(await has(ui, words)).toBe(true)
})

test('/leet lists the commands, and /leet-today runs one', async ($: any, on: any) => {
  const names: string[] = []
  world(on, '', '', '# list\n-|leet today|What was done (Cmd T)\nf|leet ask|Add an idea\n-|leet check --fix|Repair\nm|leet tabs on|Buttons\n-|why|no\n', names)
  const ran: string[][] = []
  on('process.run', (_: any, e: any) => { ran.push([...e.argv]); return { value: { exitCode: 0, stdout: '\u001b[1mdone it\u001b[0m\n', stderr: '' } } })
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  expect(names.join()).toBe('cards,leet,leet-today,leet-ask,leet-check-fix,leet-tabs-on')
  const all = await $.command.run({ command: 'leet', args: '' })
  expect(/\/leet-today +What was done/.test(all.text)).toBe(true)
  expect((await $.command.run({ command: 'leet-check-fix', args: '' })).text).toBe('done it')
  expect(ran[ran.length - 1].slice(4).join(' ')).toBe('check --fix')
  expect(/Add it after/.test((await $.command.run({ command: 'leet-ask', args: '' })).text)).toBe(true)
  await $.command.run({ command: 'leet-ask', args: 'a new idea' })
  expect(ran[ran.length - 1].slice(4).join(' ')).toBe('ask a new idea')
  await $.command.run({ command: 'leet', args: 'theme steel' })
  expect(ran[ran.length - 1].slice(4).join(' ')).toBe('theme steel')
})

test('the buttons above the text box go on while Claude works', async ($: any, on: any) => {
  world(on)
  on('turn.start', (_: any, e: any) => ({ turnId: e.turnId }))
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const band = await $.ui.mount({ plugin: 'hover-explain', component: 'AbovePrompt', requestId: 'b', surface: 'terminal', props: {} })
  await $.turn.start({ text: 'Fix the leet chat command', turnId: 't1' })
  for (const key of ['summary', 'attach', 'before', 'after']) expect((await band.find({ type: 'Button', key })) !== undefined).toBe(true)
})

const lum = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(x => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)).reduce((a, x, i) => a + x * [0.2126, 0.7152, 0.0722][i]!, 0)
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x! + 0.05) / (y! + 0.05) }
test('every theme can be read, also under the pointer', async () => {
  expect(Object.keys(PAINTS).sort().join()).toBe('clean-dark,clean-light,leet-dark,pixel-dark,pixel-light,steel-dark,steel-light')
  for (const [name, [ink, soft, bright, accent, link, ground]] of Object.entries(PAINTS)) {
    const light = name.endsWith('-light'), kinds = [...Object.values(COLOURS), RED].map(c => (light ? DARKER[c] ?? c : c))
    for (const c of [ink, soft, bright, accent, link, light ? bright : MOVING, ...kinds]) expect(`${name} ${c} ${contrast(c, ground) >= 4.5}`).toBe(`${name} ${c} true`)
  }
})

test('Open shows a file on Linux too, and says so when it cannot', async ($: any, on: any) => {
  world(on, '', '', '', [], '/home/j')
  const ran: string[][] = [], said: string[] = []
  on('process.run', (_: any, e: any) => { ran.push([...e.argv]); return { value: { exitCode: 1, stdout: '', stderr: '' } } })
  on('ui.toast', (_: any, e: any) => { said.push(JSON.stringify(e)); return { value: undefined } })
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(REPLY)
  await ui.press({ key: 'open:l1:2' })
  const pane = await $.ui.mount(PANEL)
  await pane.press({ key: 'finder' })
  expect(ran.at(-1)!.slice(0, 2).join(' ')).toBe('/bin/sh -c')
  expect(/could not open/.test(said.join())).toBe(true)
})
