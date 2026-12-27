import { describe, expect, it } from 'vitest'
import { NERVES, play } from './bots'
import { BACK, beyond, buildDungeon, depth, DIRECTIONS, HOME, idOf } from './dungeon'
import { route, Run } from './run'
import { RULES } from './rules'

const seeds = Array.from({ length: 60 }, (_, i) => `test ${i}`)

/** Plays the moves a bot chose, one at a time. */
function replay(seed: string, moves: string, after: (run: Run) => void) {
  const run = new Run(seed)
  for (const m of moves) {
    if (m === 'r') run.rest()
    else run.move(m as 'n')
    after(run)
  }
  return run
}

describe('the dungeon', () => {
  it('is the same for everyone with the same seed', () => {
    const show = (seed: string) => JSON.stringify([...buildDungeon(seed)].map(([id, r]) => [id, r.kind, r.amount, r.name, [...r.exits].sort()]))
    expect(show('a')).toBe(show('a'))
    expect(show('a')).not.toBe(show('b'))
  })

  it('connects every room, with doors that work both ways', () => {
    for (const seed of seeds) {
      const rooms = buildDungeon(seed)
      for (const room of rooms.values()) {
        for (const d of room.exits) expect(rooms.get(beyond(room, d))!.exits.has(BACK[d])).toBe(true)
        expect(route(HOME, idOf(room), (id) => rooms.get(id) ?? null)).not.toBeNull()
      }
      expect(rooms.get(HOME)!.exits.size).toBeGreaterThanOrEqual(3)
    }
  })

  it('has supplies and loot near the entrance, and richer loot further in', () => {
    const near: number[] = [], far: number[] = []
    for (const seed of seeds) {
      const rooms = [...buildDungeon(seed).values()]
      const close = rooms.filter((r) => depth(r) > 0 && depth(r) <= 2).map((r) => r.kind)
      expect(close).toContain('supplies')
      expect(close).toContain('loot')
      for (const r of rooms) if (r.kind === 'loot') (depth(r) <= 2 ? near : depth(r) >= 6 ? far : []).push(r.amount)
    }
    const mean = (v: number[]) => v.reduce((a, b) => a + b) / v.length
    expect(mean(far)).toBeGreaterThan(mean(near) * 1.6)
  })
})

describe('a run', () => {
  it('goes the same way for the same moves', () => {
    for (const seed of seeds.slice(0, 20)) {
      const first = new Run(seed)
      const moves = play(first, NERVES.bold)
      const again = replay(seed, moves, () => {})
      expect([again.here, again.health, again.supplies, again.loot, again.reality, again.changes]).toEqual(
        [first.here, first.health, first.supplies, first.loot, first.reality, first.changes])
    }
  })

  it('opens the entrance after enough rooms, and only lets you out there', () => {
    const run = new Run('test 1')
    run.escape()
    expect(run.status).toBe('active')
    play(run, NERVES.careful)
    if (run.status === 'escaped') {
      expect(run.here).toBe(HOME)
      expect(run.explored).toBeGreaterThanOrEqual(RULES.toOpen)
    }
  })

  it('always leaves a way home through rooms you have seen', () => {
    for (const seed of seeds) {
      const moves = play(new Run(seed), NERVES.reckless)
      replay(seed, moves, (run) => expect(run.wayHome()).not.toBeNull())
    }
  })

  it('keeps the notebook true until reality weakens, and never changes the room you are in or the entrance', () => {
    let changed = 0
    for (const seed of seeds) {
      const moves = play(new Run(seed), NERVES.reckless)
      let before = 0
      replay(seed, moves, (run) => {
        if (run.wholeness >= 0.7 && !run.changes.length) for (const id of run.pages.keys()) expect(run.lies(id)).toBe(false)
        expect(run.lies(run.here)).toBe(false)
        if (run.changes.length > before) {
          before = run.changes.length
          changed++
          const { type, rooms } = run.changes.at(-1)!
          expect(rooms).not.toContain(run.here)
          if (type === 'hazard') expect(rooms).not.toContain(HOME)
          expect(rooms.every((id) => run.lies(id))).toBe(true)
        }
      })
    }
    expect(changed).toBeGreaterThan(60)
  })

  it('never lets more than a few rooms be wrong at once', () => {
    for (const seed of seeds) {
      replay(seed, play(new Run(seed), NERVES.reckless), (run) => {
        // One change can touch two rooms.
        expect([...run.pages.keys()].filter((id) => run.lies(id)).length).toBeLessThanOrEqual(RULES.changes[0].atOnce + 1)
      })
    }
  })

  it('corrects the notebook when you walk back in, on both sides of a door', () => {
    let seen = 0
    for (const seed of seeds) {
      const moves = play(new Run(seed), NERVES.reckless)
      let was = 0
      replay(seed, moves, (run) => {
        if (run.surprises === was) return
        was = run.surprises
        seen++
        const page = run.pages.get(run.here)!
        expect([...page.exits].sort()).toEqual([...run.room.exits].sort())
        for (const d of DIRECTIONS) {
          const next = run.pages.get(beyond(run.room, d))
          if (next) expect(next.exits.has(BACK[d])).toBe(run.room.exits.has(d))
        }
      })
    }
    expect(seen).toBeGreaterThan(20)
  })

  it('costs health to walk without supplies', () => {
    const run = new Run('test 2')
    run.supplies = 0
    run.move([...run.room.exits][0])
    expect(run.health).toBeLessThanOrEqual(RULES.health - 1)
  })

  it('goes round the marks on a mapped room', () => {
    const run = new Run('test 3')
    const marks = [1, 2, 3, 4].map(() => (run.mark(HOME), run.pages.get(HOME)!.mark))
    expect(marks).toEqual(['danger', 'doubt', 'return', null])
  })

  it('explains reality and supplies on the first two steps', () => {
    for (const seed of seeds.slice(0, 10)) {
      const said: (string | undefined)[] = []
      replay(seed, play(new Run(seed), NERVES.careful).slice(0, 2), (run) => said.push(run.notes.at(-1)?.about))
      expect(said).toEqual(['reality', 'supplies'])
    }
  })

  it('warns before supplies run out, from what the map says, without nagging', () => {
    let runs = 0
    for (const seed of seeds) {
      let warned = 0, steps = 0
      const end = replay(seed, play(new Run(seed), NERVES.reckless), (run) => {
        steps++
        const note = run.notes.find((n) => / left\b.*map says/.test(n.text))
        if (!note) return
        warned++
        expect(note.text).toContain(`${run.supplies} suppl`)
        expect(note.text).toContain(`home is ${run.mappedWayHome} room`)
      })
      if (end.status === 'starved' && end.open) {
        runs++
        expect(warned).toBeGreaterThan(0)
      }
      expect(warned).toBeLessThan(steps / 3)
    }
    expect(runs).toBeGreaterThan(3)
  })

  it('warns about low health and failing reality', () => {
    const run = new Run('test 4')
    for (const d of 'xx') { void d; run.move([...run.room.exits][0]) }
    run.health = 3
    run.supplies = 50
    run.move([...run.room.exits][0])
    if (run.status === 'active') expect(run.notes.at(-1)!.about).toBe('health')
    run.health = 10
    run.reality = 25
    run.move([...run.room.exits][0])
    expect(run.notes.at(-1)!.about).toBe('reality')
    run.move([...run.room.exits][0])
    expect(run.notes.some((n) => n.about === 'reality')).toBe(false)
  })
})
