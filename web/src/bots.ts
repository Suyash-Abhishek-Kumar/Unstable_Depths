// Simple players for checking the balance. Like people, they only know what the notebook says.
import { beyond, HOME, type Direction } from './dungeon'
import { pick, random } from './random'
import { route, type Run } from './run'

/** Decides whether to turn back. */
export type Nerve = (run: Run, home: number) => boolean

export const NERVES: Record<string, Nerve> = {
  /** Leaves as soon as the door opens. */
  careful: (run) => run.open,
  /** Turns back with a few steps to spare. */
  bold: (run, home) => run.open && (run.supplies + run.health - 4 <= home + 3 || run.wholeness < 0.35),
  /** Never thinks about the way home until it is late. */
  reckless: (run, home) => run.open && (run.supplies + run.health <= home + 1 || run.wholeness < 0.15),
}

/** Plays a whole run and returns the moves: a direction, or r for rest. */
export function play(run: Run, turnBack: Nerve): string {
  const luck = random(run.seed, 'bot')
  let moves = ''
  let leaving = false
  while (run.status === 'active' && moves.length < 500) {
    const known = (id: string) => (id === run.here ? run.room : run.pages.get(id) ?? null)
    const home = route(run.here, HOME, known)
    leaving ||= turnBack(run, home?.length ?? 99)
    if (leaving && run.canEscape) {
      run.escape()
      break
    }
    if (run.canRest && run.health <= 4 && run.supplies > (home?.length ?? 9) + 2) {
      run.rest()
      moves += 'r'
      continue
    }
    let next: Direction | undefined = leaving ? home?.[0] : undefined
    if (!next) {
      const exits = [...run.room.exits]
      const fresh = exits.filter((d) => !run.pages.has(beyond(run.room, d)))
      next = fresh.length ? pick(luck, fresh) : towardsNew(run, known) ?? pick(luck, exits)
    }
    run.move(next)
    moves += next
  }
  return moves
}

/** The first step towards the nearest mapped room with an unexplored exit. */
function towardsNew(run: Run, known: (id: string) => { x: number; y: number; exits: Set<Direction> } | null) {
  let best: Direction[] | null = null
  for (const [id, page] of run.pages) {
    if (![...page.exits].some((d) => !run.pages.has(beyond(page, d)))) continue
    const path = route(run.here, id, known)
    if (path?.length && (!best || path.length < best.length)) best = path
  }
  return best?.[0]
}
