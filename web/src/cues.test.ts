import { expect, it } from 'vitest'
import { NERVES, play } from './bots'
import { afterMove, afterRest, remember, type Cue } from './cues'
import { Run } from './run'

/** Every turn of many runs, with the sounds it made. */
function turns(visit: (run: Run, cues: Cue[], turn: number) => void) {
  for (const nerve of Object.values(NERVES)) for (let i = 0; i < 60; i++) {
    const run = new Run(`cue ${i}`)
    const moves = play(new Run(run.seed), nerve)
    for (const [turn, m] of [...moves].entries()) {
      const before = remember(run)
      if (m === 'r') run.rest()
      else run.move(m as 'n')
      visit(run, m === 'r' ? afterRest(before, run) : afterMove(before, run), turn)
    }
  }
}

it('only the first change of the dungeon is heard, so sound never gives the later ones away', () => {
  const heard = new Map<Run, number>()
  turns((run, cues) => {
    if (!cues.includes('shift')) return
    heard.set(run, (heard.get(run) ?? 0) + 1)
    expect(run.changes.length).toBe(1)
    expect(run.notes.some((n) => n.text.includes('ink in your notebook is moving'))).toBe(true)
  })
  expect(heard.size).toBeGreaterThan(20)
  expect(Math.max(...heard.values())).toBe(1)
})

it('every sound of an event comes with words on the screen', () => {
  const words: Partial<Record<Cue, RegExp>> = {
    loot: /^Loot \+/, supplies: /Supplies \+/, hazard: /bites/, anchor: /steadies/, hungry: /No supplies left/, gate: /entrance is open/, correct: /was wrong/, rest: /You rest/,
  }
  const seen = new Set<string>()
  turns((run, cues) => {
    for (const [cue, text] of Object.entries(words)) {
      if (cues.includes(cue as Cue)) seen.add(cue)
      expect([cue, cues.includes(cue as Cue)]).toEqual([cue, run.notes.some((n) => text.test(n.text))])
    }
    expect(cues.includes(run.status as Cue)).toBe(run.status !== 'active')
  })
  expect(seen.size).toBe(Object.keys(words).length)
})
