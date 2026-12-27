// Draws the room you stand in, and the notebook, as SVG.
import { beyond, DIRECTIONS, idOf, STEP, type Direction, type Kind } from './dungeon'
import { circle, hatch, stroke, strokes } from './ink'
import { random, type Random } from './random'
import type { Mark, Page, Run } from './run'

export const WORDS: Record<Direction, string> = { n: 'north', e: 'east', s: 'south', w: 'west' }
export const KINDS: Record<Kind, string> = {
  entrance: 'entrance', empty: 'empty', supplies: 'supplies', hazard: 'danger', loot: 'loot', anchor: 'anchor',
}
const line = (d: string, name = '') => `<path d="${d}"${name && ` class="${name}"`}/>`

// ---------------------------------------------------------------- the room

/** With this many supplies or more, the lantern is at its brightest. */
const LANTERN = 10
const LOW = 120, HIGH = 480, MID = 300, GAP = 46

export function drawRoom(run: Run): string {
  const { room } = run
  const r = random(run.seed, room.x, room.y, 'room')
  const wall = (d: Direction) => {
    const [dx, dy] = STEP[d]
    /** A point `along` the wall and `out` from it. */
    const p = (along: number, out: number): readonly [number, number] => {
      const edge = (dx + dy > 0 ? HIGH : LOW) + (dx + dy) * out
      return dx ? [edge, along] : [along, edge]
    }
    const run2 = (points: (readonly [number, number])[]) => strokes(r, points, 1.6)
    if (!room.exits.has(d)) return line(run2([p(LOW, 0), p(HIGH, 0)]) + run2([p(LOW + 4, 5), p(HIGH - 6, 6)]))
    return line(run2([p(LOW, 0), p(MID - GAP, 0), p(MID - GAP, 70)]) + run2([p(HIGH, 0), p(MID + GAP, 0), p(MID + GAP, 70)])
      + run2([p(LOW + 4, 5), p(MID - GAP - 6, 6)]) + run2([p(HIGH - 4, 5), p(MID + GAP + 6, 6)]))
  }
  const door = (d: Direction) => {
    const [dx, dy] = STEP[d]
    const x = MID + dx * 218, y = MID + dy * 218
    const known = run.pages.has(beyond(room, d))
    const tip = [x + dx * 15, y + dy * 15] as const
    const arrow = strokes(r, [[x - dx * 15, y - dy * 15], tip], 1)
      + strokes(r, [[x + dy * 11, y + dx * 11], tip, [x - dy * 11, y - dx * 11]], 1)
    return `<g class="door${known ? ' known' : ''}" data-go="${d}" role="button" tabindex="0" aria-label="Go ${WORDS[d]}">
      <rect x="${x - 48}" y="${y - 48}" width="96" height="96"/>${line(arrow)}</g>`
  }
  let cracks = ''
  for (let i = 0; i < 9; i++) {
    const x = LOW + 25 + r() * 300, y = LOW + 25 + r() * 300
    cracks += strokes(r, [[x, y], [x + r() * 34 - 6, y + r() * 26 - 6], [x + r() * 48, y + r() * 44 - 10]], 2)
  }
  // The lantern burns lower as supplies run out. Doors stay bright, whatever happens.
  const fuel = Math.min(1, run.supplies / LANTERN)
  const reach = Math.round(170 + 230 * fuel), dark = (0.88 * (1 - fuel)).toFixed(2)
  const corners = [[LOW - 86, LOW - 86], [HIGH + 14, LOW - 86], [LOW - 86, HIGH + 14], [HIGH + 14, HIGH + 14]] as const
  return `<svg viewBox="26 26 548 548" class="room" role="group" aria-label="${room.name}">
    <defs><radialGradient id="light" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#4a4334"/><stop offset=".55" stop-color="#2a2a28"/><stop offset="1" stop-color="#151a21" stop-opacity="0"/></radialGradient>
      <radialGradient id="dark" gradientUnits="userSpaceOnUse" cx="300" cy="300" r="${reach}"><stop offset=".25" stop-color="#151a21" stop-opacity="0"/><stop offset="1" stop-color="#151a21" stop-opacity="${dark}"/></radialGradient></defs>
    <circle cx="300" cy="300" r="290" fill="url(#light)"/>
    <g class="shade">${corners.map(([x, y]) => line(hatch(r, x, y, 72, 72, 11))).join('')}${line(cracks)}</g>
    <g class="walls">${DIRECTIONS.map(wall).join('')}</g>
    <g class="thing ${room.kind}${run.returned ? ' gone' : ''}">${thing(room.kind, r, run.open)}</g>
    <rect class="gloom" x="0" y="0" width="600" height="600" fill="url(#dark)"/>
    <g class="you">${line(strokes(r, [[284, 334], [290, 300], [300, 288], [312, 300], [318, 334], [284, 334]], 1.2), 'cloak')}${line(circle(r, 300, 280, 9))}${line(stroke(r, 314, 306, 328, 302))}${line(circle(r, 332, 310, 6), 'lamp')}</g>
    ${[...room.exits].map(door).join('')}
  </svg>`
}

/** What stands in the room, up and to the left of you. */
function thing(kind: Kind, r: Random, open: boolean): string {
  const x = 205, y = 205
  switch (kind) {
    case 'entrance': {
      const steps = Array.from({ length: 5 }, (_, i) => stroke(r, x - 40 + i * 7, y + 32 - i * 15, x + 40 - i * 7, y + 32 - i * 15)).join('')
      const sides = stroke(r, x - 44, y + 38, x - 10, y - 38) + stroke(r, x + 44, y + 38, x + 10, y - 38)
      return line(steps + sides) + (open ? line(strokes(r, [[x - 8, y - 42], [x - 22, y - 62]]) + stroke(r, x, y - 46, x, y - 70) + strokes(r, [[x + 8, y - 42], [x + 22, y - 62]]), 'glow')
        : line(hatch(r, x - 24, y - 40, 48, 34, 7)))
    }
    case 'supplies':
      return line(strokes(r, [[x - 34, y - 14], [x + 34, y - 14], [x + 34, y + 30], [x - 34, y + 30], [x - 34, y - 14]])
        + stroke(r, x - 34, y + 8, x + 34, y + 8) + stroke(r, x - 10, y - 14, x - 10, y + 30) + stroke(r, x + 12, y - 14, x + 12, y + 30)
        + strokes(r, [[x - 34, y - 14], [x - 20, y - 32], [x + 46, y - 32], [x + 34, y - 14]]))
    case 'loot':
      return line(strokes(r, [[x - 34, y - 4], [x + 34, y - 4], [x + 34, y + 30], [x - 34, y + 30], [x - 34, y - 4]])
        + strokes(r, [[x - 34, y - 4], [x - 28, y - 26], [x, y - 33], [x + 28, y - 26], [x + 34, y - 4]]) + circle(r, x, y + 7, 6)
        + circle(r, x + 50, y + 26, 5) + circle(r, x + 61, y + 31, 4))
    case 'hazard': {
      let d = ''
      for (let i = 0; i < 6; i++) {
        const px = x - 44 + (i % 3) * 38 + r() * 10, py = y + (i < 3 ? -8 : 28)
        d += strokes(r, [[px, py], [px + 9, py - 30 - r() * 12], [px + 19, py]])
      }
      return line(d)
    }
    case 'anchor':
      return line(strokes(r, [[x, y - 42], [x + 20, y - 8], [x, y + 30], [x - 20, y - 8], [x, y - 42]]) + stroke(r, x - 20, y - 8, x + 20, y - 8)
        + stroke(r, x, y - 42, x, y + 30)) + line(circle(r, x, y - 6, 48, 2), 'glow')
    case 'empty':
      return line(circle(r, x + 6, y + 14, 7) + circle(r, x + 24, y + 22, 4) + strokes(r, [[x - 26, y + 18], [x - 14, y + 8], [x - 4, y + 20]]))
  }
}

// ---------------------------------------------------------------- the notebook

export const CELL = 100
const HALF = 31

/** Which part of the grid the notebook shows: everything mapped, never closer than five rooms across. */
export function frame(run: Run) {
  const pages = [...run.pages.values()]
  const span = (v: number[]) => {
    const low = Math.min(...v), high = Math.max(...v)
    const size = Math.max(5, high - low + 2)
    return { start: (low + high - size) / 2, size }
  }
  const x = span(pages.map((p) => p.x)), y = span(pages.map((p) => p.y))
  const size = Math.max(x.size, y.size)
  return { x: (x.start - (size - x.size) / 2) * CELL, y: (y.start - (size - y.size) / 2) * CELL, size: size * CELL }
}

/** One room as drawn in the notebook. `turn` picks the hand: the same turn always draws the same lines. */
export function drawPage(page: Page, seed: string, turn = 0, shake = 0): string {
  const r = random(seed, page.x, page.y, 'page', turn)
  const wobble = 1.6 + shake
  const cx = page.x * CELL + (shake ? (r() - 0.5) * 2 * shake : 0)
  const cy = page.y * CELL + (shake ? (r() - 0.5) * 2 * shake : 0)
  let d = ''
  for (const e of DIRECTIONS) {
    const [dx, dy] = STEP[e]
    const p = (along: number, out: number): readonly [number, number] =>
      dx ? [cx + dx * (HALF + out), cy + along] : [cx + along, cy + dy * (HALF + out)]
    if (!page.exits.has(e)) d += strokes(r, [p(-HALF, 0), p(HALF, 0)], wobble)
    else d += strokes(r, [p(-HALF, 0), p(-9, 0), p(-9, 20)], wobble) + strokes(r, [p(HALF, 0), p(9, 0), p(9, 20)], wobble)
  }
  return line(d) + sign(page.kind, r, cx, cy, wobble)
}

/** Only what the notebook got wrong: doors that closed are crossed out, new doors and new dangers are drawn in. */
function drawTruth(run: Run, id: string, page: Page): string {
  const room = run.dungeon.get(id)!
  const r = random(run.seed, id, 'truth')
  const cx = page.x * CELL, cy = page.y * CELL
  let d = ''
  for (const e of DIRECTIONS) {
    if (page.exits.has(e) === room.exits.has(e)) continue
    const [dx, dy] = STEP[e]
    const x = cx + dx * 50, y = cy + dy * 50
    if (room.exits.has(e)) d += stroke(r, x - dx * 22 - dy * 8, y - dy * 22 - dx * 8, x - dy * 8, y - dx * 8) + stroke(r, x - dx * 22 + dy * 8, y - dy * 22 + dx * 8, x + dy * 8, y + dx * 8)
    else d += stroke(r, x - 11, y - 11, x + 11, y + 11) + stroke(r, x + 11, y - 11, x - 11, y + 11)
  }
  return line(d) + (page.kind === room.kind ? '' : sign(room.kind, r, cx, cy, 1.6))
}

/** The symbols the notebook uses, explained. */
export const LEGEND = (['loot', 'supplies', 'hazard', 'anchor'] as const)
  .map((kind) => `<span><svg viewBox="-19 -19 38 38" class="map" aria-hidden="true">${sign(kind, random(kind, 'legend'), 0, 0, 1)}</svg>${KINDS[kind]}</span>`).join('')

function sign(kind: Kind, r: Random, x: number, y: number, w: number): string {
  switch (kind) {
    case 'entrance':
      return line(strokes(r, [[x - 13, y + 13], [x - 13, y - 5], [x, y - 16], [x + 13, y - 5], [x + 13, y + 13], [x - 13, y + 13]], w), 'heavy')
    case 'supplies':
      return line(strokes(r, [[x - 12, y - 8], [x + 12, y - 8], [x + 12, y + 11], [x - 12, y + 11], [x - 12, y - 8]], w) + stroke(r, x - 12, y - 8, x + 12, y + 11, w))
    case 'loot':
      return line(circle(r, x, y, 11, w * 0.5) + stroke(r, x, y - 6, x, y + 6, w))
    case 'hazard':
      return line(strokes(r, [[x - 14, y + 11], [x - 7, y - 11], [x, y + 11], [x + 7, y - 11], [x + 14, y + 11]], w))
    case 'anchor':
      return line(strokes(r, [[x, y - 15], [x + 9, y], [x, y + 14], [x - 9, y], [x, y - 15]], w))
    case 'empty':
      return ''
  }
}

const MARK_PATHS: Record<Mark, string> = {
  danger: 'M-13 -13L13 13M13 -12L-12 13',
  doubt: 'M-8 -8C-7 -19 10 -18 8 -7C7 0 0 0 0 7M0 14L0 15',
  return: 'M0 -16L5 -5L16 -5L7 3L11 15L0 8L-11 15L-7 3L-16 -5L-5 -5Z',
}
export const MARK_WORDS: Record<Mark, string> = { danger: 'danger', doubt: 'not sure', return: 'come back' }

export function drawNotebook(run: Run, reveal: boolean): string {
  const f = frame(run)
  const dots: string[] = []
  for (let x = Math.ceil(f.x / CELL); x * CELL <= f.x + f.size; x++) {
    for (let y = Math.ceil(f.y / CELL); y * CELL <= f.y + f.size; y++) dots.push(`<circle cx="${x * CELL}" cy="${y * CELL}" r="1.6"/>`)
  }
  const rooms = [...run.pages].map(([id, page]) => {
    const here = id === run.here
    const lies = run.lies(id)
    const label = [here ? 'You are here' : '', KINDS[page.kind], page.mark ? `marked ${MARK_WORDS[page.mark]}` : '', reveal && lies ? 'changed' : ''].filter(Boolean).join(', ')
    return `<g class="page${here ? ' here' : ''}" data-page="${id}" role="button" tabindex="0" aria-label="${label}">
      <rect x="${page.x * CELL - 44}" y="${page.y * CELL - 44}" width="88" height="88"/>
      <g class="ink" data-ink="${id}">${drawPage(page, run.seed)}</g>
      ${reveal && lies ? `<g class="truth">${drawTruth(run, id, page)}</g>` : ''}
      ${page.mark ? `<path class="mark ${page.mark}" transform="translate(${page.x * CELL + 25} ${page.y * CELL - 27})" d="${MARK_PATHS[page.mark]}"/>` : ''}
    </g>`
  })
  const { room } = run
  const you = circle(random(run.seed, idOf(room), 'you'), room.x * CELL, room.y * CELL, 23, 1.5)
  return `<svg viewBox="${f.x} ${f.y} ${f.size} ${f.size}" class="map" role="group" aria-label="Your notebook, north is up">
    <g class="dots">${dots.join('')}</g>${rooms.join('')}<path class="you-ring" d="${you}"/></svg>`
}

