import { expect, test } from 'claude-code/testing'
import { explain, programs, reason } from '../hooks/words'

test('words', async () => {
  expect(programs("cd x && git status | grep 'rm -rf' ; FOO=1 python3 - <<'E'\nrm all\nE\nls").join()).toBe('git,grep,python3,ls')
  expect(reason('Long story. I will check the tests now. Running them:')).toBe('I will check the tests now. Running them:')
  expect(explain({ tool: 'Read', input: { file_path: '/a/b.txt' }, isRunning: false, isErrored: false, isInterrupted: false }).what).toBe('Read b.txt')
})

test('a group shows what, and keeps its own line', async ($, on) => {
  on('ui.render', ($, e) => { const { Text } = $.ui.resolve(e); return <Text>Ran 1 shell command</Text> })
  const ui = await $.ui.mount({ plugin: 'hover-explain', component: 'ToolGroup', requestId: 'g', surface: 'terminal', props: { isActive: false, isExpanded: false,
    calls: [{ tool_use_id: 't1', tool: 'Bash', input: { command: 'git status', description: 'Show changed files' }, isRunning: false, isErrored: false, isInterrupted: false }] } } as any)
  expect((await ui.find({ type: 'Text', text: /Ran 1 shell/ })) !== undefined).toBe(true)
  expect((await ui.find({ type: 'Text', text: /Show changed files/ })) !== undefined).toBe(true)
  expect((await ui.find({ type: 'Text', text: /version history/ })) !== undefined).toBe(true)
  await ui.unmount()
})
