// One run: the rules, without any drawing. The same seed and the same moves always give the same run.
import {
  BACK, beyond, buildDungeon, depth, DIRECTIONS, furnish, HOME, idOf, type Direction, type Dungeon, type Kind, type Room,
} from './dungeon'
import { pick, random, type Random } from './random'
import { RULES } from './rules'

export type Mark = 'danger' | 'doubt' | 'return'
export const MARKS: readonly (Mark | null)[] = [null, 'danger', 'doubt', 'return']

/** A room as the notebook has it, which may no longer be true. */
export type Page = { x: number; y: number; kind: Kind; exits: Set<Direction>; mark: Mark | null }
export type Status = 'active' | 'escaped' | 'dead' | 'starved' | 'collapsed'
/** What the dungeon did behind your back. */
export type Change = { type: 'shut' | 'opened' | 'hazard'; rooms: string[] }
export type Stat = 'health' | 'supplies' | 'reality'
/** `about` points at the number this is about, so the screen can light it up. */
export type Note = { text: string; tone: 'plain' | 'good' | 'bad' | 'strange'; about?: Stat }

export class Run {
  readonly dungeon: Dungeon
  readonly pages = new Map<string, Page>()
  readonly changes: Change[] = []
  health: number = RULES.health
  supplies: number = RULES.supplies
  reality: number = RULES.reality
  loot = 0
  explored = 0
  deepest = 0
  moves = 0
  /** Times you walked into a room the notebook was wrong about. */
  surprises = 0
  status: Status = 'active'
  /** You have been in this room before. */
  returned = false
  here = HOME
  /** What happened in the last turn. */
  notes: Note[] = []
  private readonly luck: Random
  /** Warnings already given, so none repeats until things have got better. */
  private readonly warned = new Set<string>()

  constructor(readonly seed: string) {
    this.dungeon = buildDungeon(seed)
    this.luck = random(seed, 'changes')
    this.write(this.room)
    this.say(`The way out has sealed behind you. Explore ${RULES.toOpen} rooms and it will open again.`)
  }

  get room(): Room { return this.dungeon.get(this.here)! }
  get open(): boolean { return this.explored >= RULES.toOpen }
  /** How whole reality is, from 0 to 1. */
  get wholeness(): number { return this.reality / RULES.reality }
  get canEscape(): boolean { return this.status === 'active' && this.here === HOME && this.open }
  get canRest(): boolean {
    return this.status === 'active' && this.supplies >= RULES.rest.supplies && this.health < RULES.health
  }

  /** Is the notebook wrong about this room? */
  lies(id: string): boolean {
    const page = this.pages.get(id)
    const room = this.dungeon.get(id)!
    return !!page && (page.kind !== room.kind || page.exits.size !== room.exits.size || [...page.exits].some((d) => !room.exits.has(d)))
  }

  move(d: Direction): boolean {
    if (this.status !== 'active' || !this.room.exits.has(d)) return false
    this.notes = []
    this.moves++
    if (this.supplies > 0) {
      this.supplies--
      if (this.supplies === 0) this.say('That was the last of your supplies. Every step now costs health.', 'bad', 'supplies')
    } else {
      this.say('No supplies left. The step costs 1 health.', 'bad')
      this.hurt(1, 'starved')
      if (this.status !== 'active') return true
    }
    this.here = beyond(this.room, d)
    const room = this.room
    const fresh = !this.pages.has(this.here)
    this.returned = !fresh && room.spent
    if (fresh) {
      this.explored++
      this.deepest = Math.max(this.deepest, depth(room))
    } else if (this.lies(this.here)) {
      this.surprises++
      this.say('Your notebook was wrong about this room. You correct it.', 'strange')
    }
    this.write(room)
    this.resolve(room)
    if (this.status !== 'active') return true
    if (fresh && this.explored === RULES.toOpen) this.say('Far away, stone grinds on stone. The entrance is open.', 'good')
    this.drain(fresh ? RULES.newRoom : RULES.knownRoom)
    if (this.status === 'active') this.unsettle()
    if (this.status === 'active') this.advise()
    return true
  }

  rest() {
    if (!this.canRest) return
    this.notes = []
    this.supplies -= RULES.rest.supplies
    const healed = Math.min(RULES.rest.health, RULES.health - this.health)
    this.health += healed
    this.say(`You rest and eat. Health +${healed}, supplies −${RULES.rest.supplies}.`, 'good')
    this.drain(RULES.rest.reality)
    if (this.status === 'active') this.unsettle()
  }

  escape() {
    if (!this.canEscape) return
    this.status = 'escaped'
    this.notes = []
  }

  /** The next mark on a mapped room: danger, doubt, come back, none. */
  mark(id: string) {
    const page = this.pages.get(id)
    if (page) page.mark = MARKS[(MARKS.indexOf(page.mark) + 1) % MARKS.length]
  }

  /** Steps to the entrance if the notebook is right. */
  get mappedWayHome(): number | null {
    return route(this.here, HOME, (id) => this.pages.get(id) ?? null)?.length ?? null
  }

  private say(text: string, tone: Note['tone'] = 'plain', about?: Stat) { this.notes.push({ text, tone, about }) }

  /** Explains each number the first time it matters, and warns before it is too late. One line a turn at most. */
  private advise() {
    if (this.moves === 1) return this.say('New rooms wear reality thin. At 0%, everything collapses.', 'plain', 'reality')
    if (this.moves === 2) return this.say('Each step uses 1 supply. Without any, each step costs health.', 'plain', 'supplies')

    const home = this.mappedWayHome
    const spare = this.supplies - (home ?? 0)
    const percent = Math.ceil(this.wholeness * 100)
    const { warn } = RULES
    /** Most urgent first. Each is ready to be given again once its trouble has passed. */
    const warnings: { id: string; now: boolean; over: boolean; text: string; about: Stat }[] = [
      { id: 'health', now: this.health <= warn.health, over: this.health > warn.health + 1, about: 'health',
        text: `You are badly hurt. ${this.health} health left.` },
      { id: 'reality', now: percent <= warn.reality, over: percent > warn.reality + 10, about: 'reality',
        text: `Reality is down to ${percent}%. Get out while there is a way out.` },
      { id: 'short', now: this.open && this.supplies > 0 && spare < 0, over: spare >= 0, about: 'supplies',
        text: `${count(this.supplies)} left, and your map says home is ${home} rooms away. The rest will cost health.` },
      { id: 'tight', now: this.open && this.supplies > 0 && spare >= 0 && spare <= warn.spare && home !== null && home > 0, over: spare > warn.spare + 2, about: 'supplies',
        text: `${count(this.supplies)} left. Your map says home is ${home} room${home === 1 ? '' : 's'} away.` },
      { id: 'few', now: !this.open && this.supplies > 0 && this.supplies <= 3, over: this.supplies > 5, about: 'supplies',
        text: `Only ${count(this.supplies)} left, and the entrance is still sealed.` },
    ]
    for (const w of warnings) if (w.over) this.warned.delete(w.id)
    const next = warnings.find((w) => w.now && !this.warned.has(w.id))
    if (!next) return
    this.warned.add(next.id)
    // Being short of supplies already says more than being close to it.
    if (next.id === 'short') this.warned.add('tight')
    this.say(next.text, 'bad', next.about)
  }

  private write(room: Room) {
    const id = idOf(room)
    this.pages.set(id, { x: room.x, y: room.y, kind: room.kind, exits: new Set(room.exits), mark: this.pages.get(id)?.mark ?? null })
    // A passage has two ends: what you see from here corrects the page next door too.
    for (const d of DIRECTIONS) {
      const next = this.pages.get(beyond(room, d))
      if (room.exits.has(d)) next?.exits.add(BACK[d])
      else next?.exits.delete(BACK[d])
    }
  }

  private resolve(room: Room) {
    if (room.spent) return
    room.spent = true
    if (room.kind === 'supplies') {
      this.supplies += room.amount
      this.say(`You pack what is still good. Supplies +${room.amount}.`, 'good')
    } else if (room.kind === 'loot') {
      this.loot += room.amount
      this.say(`Loot +${room.amount}. It only counts if you get out.`, 'good')
    } else if (room.kind === 'hazard') {
      this.say(`The room bites. Health −${room.amount}.`, 'bad')
      this.hurt(room.amount, 'dead')
    } else if (room.kind === 'anchor') {
      this.reality = Math.min(RULES.reality, this.reality + RULES.anchor)
      this.say('The world steadies around you. Reality is stronger.', 'good')
    }
  }

  private hurt(amount: number, cause: 'dead' | 'starved') {
    this.health = Math.max(0, this.health - amount)
    if (this.health === 0) this.status = cause
  }

  private drain(amount: number) {
    this.reality = Math.max(0, this.reality - amount)
    if (this.reality === 0) this.status = 'collapsed'
  }

  /** When reality is weak, a room you have mapped may change while you are elsewhere. */
  private unsettle() {
    const { chance, atOnce } = RULES.changes.find((c) => this.wholeness < c.below) ?? { chance: 0, atOnce: 0 }
    if ([...this.pages.keys()].filter((id) => this.lies(id)).length >= atOnce) return
    const first = chance > 0 && !this.changes.length
    if (this.luck() >= (first ? 1 : chance)) return
    const change = this.possibleChanges()
    if (!change) return
    this.changes.push(change)
    if (first) this.say('The ink in your notebook is moving. A room you mapped is no longer true.', 'strange')
  }

  private possibleChanges(): Change | null {
    const known = [...this.pages.keys()].filter((id) => id !== this.here && id !== HOME && !this.lies(id)).map((id) => this.dungeon.get(id)!)
    const seen = (id: string) => this.pages.has(id) && id !== this.here
    // The passages between two mapped rooms, counted once.
    const pairs = known.flatMap((room) => (['n', 'e', 's', 'w'] as const)
      .filter((d) => seen(beyond(room, d)) && !this.lies(beyond(room, d)))
      .map((d) => ({ room, d, other: this.dungeon.get(beyond(room, d))! })))
    const kinds: Change['type'][] = ['shut', 'shut', 'hazard', 'hazard', 'opened']
    while (kinds.length) {
      const type = pick(this.luck, kinds)
      if (type === 'hazard') {
        const calm = known.filter((room) => room.spent && room.kind !== 'hazard')
        if (calm.length) {
          const room = pick(this.luck, calm)
          furnish(room, 'hazard', this.luck)
          return { type, rooms: [idOf(room)] }
        }
      } else {
        const list = pairs.filter(({ room, d }) => room.exits.has(d) === (type === 'shut'))
          .filter(({ room, d }) => type !== 'shut' || this.stillHome(room, d))
        if (list.length) {
          const { room, d, other } = pick(this.luck, list)
          if (type === 'shut') {
            room.exits.delete(d)
            other.exits.delete(BACK[d])
          } else {
            room.exits.add(d)
            other.exits.add(BACK[d])
          }
          return { type, rooms: [idOf(room), idOf(other)] }
        }
      }
      for (let i = kinds.length - 1; i >= 0; i--) if (kinds[i] === type) kinds.splice(i, 1)
    }
    return null
  }

  /** Would there still be a fair way home, through rooms already seen, if this passage closed? */
  private stillHome(room: Room, d: Direction): boolean {
    const before = this.wayHome()
    const other = this.dungeon.get(beyond(room, d))!
    room.exits.delete(d)
    other.exits.delete(BACK[d])
    const after = this.wayHome()
    room.exits.add(d)
    other.exits.add(BACK[d])
    return after !== null && after <= (before ?? 0) + RULES.detour
  }

  /** Steps to the entrance through rooms already seen, as the dungeon really is. */
  wayHome(): number | null {
    return route(this.here, HOME, (id) => (this.pages.has(id) ? this.dungeon.get(id)! : null))?.length ?? null
  }
}

const count = (supplies: number) => `${supplies} ${supplies === 1 ? 'supply' : 'supplies'}`

/** The shortest way between two rooms, for whichever rooms `look` knows. */
export function route(from: string, to: string, look: (id: string) => { x: number; y: number; exits: Set<Direction> } | null): Direction[] | null {
  const queue: [string, Direction[]][] = [[from, []]]
  const done = new Set([from])
  for (const [id, path] of queue) {
    if (id === to) return path
    const room = look(id)
    if (!room) continue
    for (const d of DIRECTIONS) {
      const next = beyond(room, d)
      if (!room.exits.has(d) || done.has(next) || !look(next)) continue
      done.add(next)
      queue.push([next, [...path, d]])
    }
  }
  return null
}
