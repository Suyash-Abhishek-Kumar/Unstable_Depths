// Builds a whole dungeon from a seed, so everyone with the same seed explores the same one.
import { between, pick, random, shuffle } from './random'
import { RULES } from './rules'

export type Direction = 'n' | 'e' | 's' | 'w'
export type Kind = 'entrance' | 'empty' | 'supplies' | 'hazard' | 'loot' | 'anchor'
export type Room = {
  x: number
  y: number
  kind: Kind
  name: string
  text: string
  exits: Set<Direction>
  /** Loot or supplies waiting here, or the damage of a hazard. */
  amount: number
  /** Whatever was here has been taken or has happened. */
  spent: boolean
}
export type Dungeon = Map<string, Room>

export const DIRECTIONS: readonly Direction[] = ['n', 'e', 's', 'w']
/** North is up the page. */
export const STEP: Record<Direction, readonly [number, number]> = { n: [0, -1], e: [1, 0], s: [0, 1], w: [-1, 0] }
export const BACK: Record<Direction, Direction> = { n: 's', s: 'n', e: 'w', w: 'e' }

export const at = (x: number, y: number) => `${x},${y}`
export const HOME = at(0, 0)
export const idOf = (r: { x: number; y: number }) => at(r.x, r.y)
export const beyond = (r: { x: number; y: number }, d: Direction) => at(r.x + STEP[d][0], r.y + STEP[d][1])
export const depth = (r: { x: number; y: number }) => Math.abs(r.x) + Math.abs(r.y)

const ROOMS: Record<Kind, [string, string][]> = {
  entrance: [['The entrance', 'Cold stone seals the stair you came down.']],
  empty: [
    ['Damp cellar', 'Water pools between rotting barrels. The air tastes of iron.'],
    ['Quiet nook', 'A shallow alcove shelters a nest of long-dead candles.'],
    ['Stone passage', 'Old mortar flakes from the walls in small, patient drifts.'],
    ['Bare vault', 'Four hooks in the ceiling, and nothing hanging from them.'],
    ['Echo room', 'Your footsteps come back a moment later than they should.'],
  ],
  supplies: [
    ['Provision store', 'A waxed crate holds travel bread and a half-full canteen.'],
    ["Hunter's cache", 'Someone left dry rations beneath a loose flagstone.'],
  ],
  hazard: [
    ['Bone hall', 'Loose ceiling stones shift above a floor bright with pale splinters.'],
    ['Flooded step', 'Black water hides a jagged run of broken masonry.'],
    ['Leaning gallery', 'The pillars have given up. The ceiling is thinking about it.'],
  ],
  loot: [
    ['Forgotten strongbox', 'A small iron chest waits beneath a cloth gone green with mildew.'],
    ["Tax collector's room", 'Coin glints under a collapsed writing desk.'],
  ],
  anchor: [
    ['Glowing alcove', 'A steady blue seam in the wall makes the air feel solid.'],
    ["Surveyor's shrine", 'A brass compass hums on a stone plinth. It points at you.'],
  ],
}

/** What a room says once its contents are gone. */
export const SPENT: Partial<Record<Kind, string>> = {
  supplies: 'The crate is empty. You took what was good.',
  hazard: 'The danger here has passed, and left a sour smell behind.',
  loot: 'Only dust where the valuables were. You took them.',
  anchor: 'The glow has faded. It has no strength left to give.',
}

/** The mix of rooms in every band of distance, so luck can't leave a whole region empty or deadly. */
const MIX: [Kind, number][] = [['supplies', 0.2], ['hazard', 0.2], ['loot', 0.2], ['anchor', 0.07]]
const BANDS = [[1, 2], [3, 4], [5, 6], [7, 99]]

export function furnish(room: Room, kind: Kind, r: () => number) {
  const [name, text] = pick(r, ROOMS[kind])
  room.kind = kind
  room.name = name
  room.text = text
  room.spent = kind === 'empty' || kind === 'entrance'
  room.amount = kind === 'supplies' ? pick(r, [4, 8, 8, 12])
    : kind === 'hazard' ? between(r, RULES.hazard[0], RULES.hazard[1])
    : kind === 'loot' ? Math.round(between(r, RULES.loot[0], RULES.loot[1]) * (1 + RULES.deeper * depth(room)))
    : 0
}

export function buildDungeon(seed: string): Dungeon {
  const r = random(seed, 'dungeon')
  const rooms: Dungeon = new Map()
  const { reach } = RULES
  for (let y = -reach; y <= reach; y++) {
    for (let x = -reach; x <= reach; x++) {
      const room: Room = { x, y, kind: 'empty', name: '', text: '', exits: new Set(), amount: 0, spent: true }
      rooms.set(at(x, y), room)
    }
  }
  const join = (room: Room, d: Direction) => {
    room.exits.add(d)
    rooms.get(beyond(room, d))!.exits.add(BACK[d])
  }

  // Connect every room: mostly long winding halls, sometimes a fork further back.
  const reached = new Set([HOME])
  const open = [rooms.get(HOME)!]
  while (open.length) {
    const i = r() < 0.6 ? open.length - 1 : Math.floor(r() * open.length)
    const fresh = DIRECTIONS.filter((d) => rooms.has(beyond(open[i], d)) && !reached.has(beyond(open[i], d)))
    if (!fresh.length) {
      open.splice(i, 1)
      continue
    }
    const d = pick(r, fresh)
    join(open[i], d)
    reached.add(beyond(open[i], d))
    open.push(rooms.get(beyond(open[i], d))!)
  }
  // Then add loops, so there is more than one way home.
  for (const room of rooms.values()) {
    for (const d of ['e', 's'] as const) if (rooms.has(beyond(room, d)) && !room.exits.has(d) && r() < RULES.loops) join(room, d)
  }
  // The entrance always offers a real choice.
  const home = rooms.get(HOME)!
  for (const d of shuffle(r, [...DIRECTIONS])) if (home.exits.size < 3) join(home, d)

  furnish(home, 'entrance', r)
  for (const [low, high] of BANDS) {
    const band = shuffle(r, [...rooms.values()].filter((room) => depth(room) >= low && depth(room) <= high))
    let i = 0
    for (const [kind, share] of MIX) {
      if (kind === 'anchor' && low === 1) continue
      for (let n = Math.max(1, Math.round(share * band.length)); n > 0; n--) furnish(band[i++], kind, r)
    }
    while (i < band.length) furnish(band[i++], 'empty', r)
  }
  return rooms
}
