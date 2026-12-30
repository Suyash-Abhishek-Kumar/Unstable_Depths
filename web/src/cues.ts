// Which sounds a turn makes. Only what the screen also shows: sound must never be the only way to know something.
import { RULES } from './rules'
import type { Run } from './run'

export type Cue =
  | 'seal' | 'step' | 'pen' | 'correct' | 'mark' | 'loot' | 'supplies' | 'hazard' | 'anchor' | 'hungry' | 'rest'
  | 'gate' | 'shift' | 'warning' | 'escaped' | 'dead' | 'starved' | 'collapsed'

export type Before = { explored: number; surprises: number; supplies: number; changes: number }
export const remember = (run: Run): Before =>
  ({ explored: run.explored, surprises: run.surprises, supplies: run.supplies, changes: run.changes.length })

/** The dungeon's first change is heard. Later ones are silent, or listening would replace reading the ink. */
const shifted = (before: Before, run: Run) => before.changes === 0 && run.changes.length > 0

export function afterMove(before: Before, run: Run): Cue[] {
  const cues: Cue[] = ['step']
  if (before.supplies === 0) cues.push('hungry')
  if (run.status === 'starved') return [...cues, 'starved']
  if (run.explored > before.explored) cues.push('pen')
  if (run.surprises > before.surprises) cues.push('correct')
  const { kind } = run.room
  if (!run.returned && (kind === 'loot' || kind === 'supplies' || kind === 'hazard' || kind === 'anchor')) cues.push(kind)
  if (run.status !== 'active') return [...cues, run.status]
  if (run.explored > before.explored && run.explored === RULES.toOpen) cues.push('gate')
  if (shifted(before, run)) cues.push('shift')
  if (run.notes.some((n) => n.tone === 'bad' && n.about)) cues.push('warning')
  return cues
}

export function afterRest(before: Before, run: Run): Cue[] {
  if (run.status !== 'active') return ['rest', run.status]
  return shifted(before, run) ? ['rest', 'shift'] : ['rest']
}
