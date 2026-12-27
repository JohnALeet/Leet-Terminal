/** Why each recent call was made: what Claude had just written, by tool_use_id. */
export type Reasons = Record<string, string>

/** What one prompt led to. `did`, `why` and `effect` are written by a small model, once. */
export type Turn = {
  key: string
  prompt: string
  files: string[]
  looked: number
  ran: number
  failed: number
  reply: string
  codes: string[]
  did?: string
  why?: string
  effect?: string
}
export type Turns = Record<string, Turn>

/** What a highlighted word is, why it matters, and what can be done with it now. */
export type Term = { what: string; why: string; now: string; cause?: string; effect?: string }
export type Terms = Record<string, Term>

export type Action = { title: string; why: string; prompt: string }
export type View =
  | { kind: 'path'; path: string }
  | { kind: 'turn'; key: string; summary?: boolean }
  | { kind: 'term'; term: string }
  | { kind: 'calls'; title: string; steps: Step[]; why?: string }
/** One tool call, as the panel shows it: `words` are the programs in it and what each does. */
export type Step = { what: string; means: string; went: string; bad: boolean; command?: string; path?: string; words: Array<[string, string]> }
export type Panel = { stack: View[]; actions?: Action[]; busy?: string }
export type Conf = { on: boolean; ai: boolean; buttons: boolean; ticker: boolean; look: string }
/** The last prompt you sent: its key, the turn while it runs, and which of its buttons is open. */
export type Live = { key: string; turnId?: string; open?: 'steer' | 'delete'; stopped?: boolean }

declare module 'claude-code' {
  interface PluginState {
    'hover-explain': { reasons: Reasons; turns: Shaped<Turns>; terms: Shaped<Terms>; panel: Shaped<Panel>; conf: Shaped<Conf>; live: Shaped<Live>; tick: number; jump: number }
  }
}
