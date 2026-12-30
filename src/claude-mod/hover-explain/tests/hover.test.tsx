import { expect, test } from 'claude-code/testing'
import { explain, impact, programs, reason } from '../hooks/words'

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

test('what a command does to your files', async () => {
  const says = (command: string) => impact({ tool: 'Bash', input: { command }, isRunning: false, isErrored: false, isInterrupted: false }).effect.split(' ')[0]
  const reads = ['ls 2>/dev/null', 'cat tests/x.py', 'grep foo build/log', 'ls 2>&1 | head', 'ls &>/dev/null', "grep 'a > b' x", 'echo "rm x"', 'cd tests && ls', 'test -f x && cat x', 'git log --grep push', '[[ 2 > 1 ]] && ls', "awk '$1 > 3' f", 'sed -n 1,5p f', 'tar -tf a.tar', 'cat check.py # rm x']
  for (const c of reads) expect(`${c}: ${says(c)}`).toBe(`${c}: Mostly`)
  const others: Array<[string, string]> = [['echo a > b', 'Makes,'], ['echo a >> b 2>&1', 'Makes,'], ['cat <<E > f\nx\nE', 'Makes,'], ['ls | tee out', 'Makes,'], ["sed -i '' s/a/b/ f", 'Makes,'], ["python3 - <<'E'\nopen('x','w').write('a')\nE", 'Makes,'], ['tar xf a.tar', 'Makes,'],
    ['cd x && rm -r y', 'Deletes'], ['find . -name x -exec rm {} +', 'Deletes'], ['ls | xargs rm', 'Deletes'], ['bash -c "rm x"', 'Deletes'], ['echo "$(rm x)"', 'Deletes'], ['git -C /p push', 'Sends'], ['git commit -m "x > y"', 'Saves'], ['sudo ls', 'Changes'],
    ['pytest -q', 'Runs'], ['uv run pytest', 'Runs'], ['python3 -m pytest x', 'Runs'], ['npm test', 'Runs'], ['npm run lint', 'Runs'], ['bash tests/run.sh', 'Runs'], ['make', 'Builds'], ['npm run build', 'Builds'], ['./build.sh', 'Builds'], ['make check', 'Runs'], ['curl -s x', 'Talks'], ['npm install x', 'Puts'], ["ssh box 'ls'", 'Works']]
  for (const [c, w] of others) expect(`${c}: ${says(c)}`).toBe(`${c}: ${w}`)
})
