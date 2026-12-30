import '@fontsource-variable/alegreya'
import '@fontsource/caveat-brush'
import './style.css'
import { afterMove, afterRest, remember } from './cues'
import { drawNotebook, drawRoom, LEGEND } from './draw'
import { SPENT, type Direction } from './dungeon'
import { RULES } from './rules'
import { Run, type Stat, type Status } from './run'
import { play, soundOn, toggleSound } from './sound'
import { startTrembling } from './tremble'

const game = document.getElementById('game')!
let run: Run | null = null

const freshSeed = () => Math.random().toString(36).slice(2, 8)

function start(seed: string) {
  run = new Run(seed)
  history.replaceState(null, '', `?seed=${encodeURIComponent(seed)}`)
  render()
  play(['seal'], run.wholeness)
}

// ---------------------------------------------------------------- screens

const soundButton = () => `<button class="sound" data-do="sound" aria-label="Sound: ${soundOn() ? 'on' : 'off'}" title="Sound is ${soundOn() ? 'on' : 'off'} (M)">
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9.5v5h4l5 4.5V5L7 9.5z"/><path d="${soundOn() ? 'M15.5 9c1.6 1.8 1.6 4.2 0 6M18.3 6.5c3 3.3 3 7.7 0 11' : 'M16 9.5l5 5M21 9.5l-5 5'}"/></svg></button>`

/** Changes only the button, so nothing else on the screen restarts. */
function switchSound() {
  toggleSound()
  const old = game.querySelector<HTMLElement>('.sound')!
  const focused = old === document.activeElement
  old.outerHTML = soundButton()
  if (focused) game.querySelector<HTMLElement>('.sound')!.focus()
}

function title() {
  const seed = new URLSearchParams(location.search).get('seed')
  game.innerHTML = `<main class="title">
    <h1>Unstable Depths</h1>
    <p class="lead">Explore the dark. Bring back what you can. Your notebook draws the way home, until it starts to lie.</p>
    <ul>
      <li><b>Explore.</b> Go through doors with the arrow keys, or click them.</li>
      <li><b>Get out.</b> Loot is worth more the deeper you go, but only if you carry it back to the entrance.</li>
      <li><b>Watch the ink.</b> When reality weakens, mapped rooms change. The ink of a changed room trembles.</li>
    </ul>
    <div class="row"><button class="main" data-do="start">${seed ? 'Enter this dungeon' : 'Enter the dungeon'}</button>${soundButton()}</div>
  </main>`
  game.querySelector('button')!.focus()
}

const ENDINGS: Record<Exclude<Status, 'active'>, { title: string; text: string }> = {
  escaped: { title: 'You got out', text: 'Daylight. The stair closes behind you for good.' },
  dead: { title: 'The dungeon keeps you', text: 'Your wounds were too many. The loot stays below.' },
  starved: { title: 'You could go no further', text: 'The supplies ran out before the way home did. The loot stays below.' },
  collapsed: { title: 'Reality gave way', text: 'The rooms folded shut like a book, with you between the pages. The loot is gone.' },
}

function ending(run: Run): string {
  const { title, text } = ENDINGS[run.status as Exclude<Status, 'active'>]
  const wrong = [...run.pages.keys()].filter((id) => run.lies(id)).length
  const out = run.status === 'escaped'
  const facts: [string, string | number][] = [
    [out ? 'Loot brought home' : 'Loot lost', run.loot], ['Rooms explored', run.explored], ['Deepest room', run.deepest],
    ['Times the dungeon changed', run.changes.length], ['Times your notebook fooled you', run.surprises],
  ]
  return `<section class="ending" aria-label="How it ended">
    <h1>${title}</h1><p>${text}</p>
    <dl>${facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>
    ${wrong ? `<p class="truth-note">Red ink shows what your notebook still had wrong: doors that closed, doors that opened, and new dangers.</p>` : ''}
    <div class="row"><button class="main" data-do="new">New dungeon</button><button data-do="again">Same dungeon again</button></div>
  </section>`
}

/** The step last drawn, so the room fades in when you arrive and not when you mark the map. */
let drawn = ''
/** The numbers last shown, and how they have just changed. */
let before: { seed: string; health: number; supplies: number; loot: number; percent: number } | null = null
let changed: { health: number; supplies: number; loot: number; reality: number } | null = null

function render() {
  if (!run) return title()
  const step = `${run.seed} ${run.moves}`
  const arrived = step !== drawn
  const percent = Math.ceil(run.wholeness * 100)
  drawn = step
  const now = { seed: run.seed, health: run.health, supplies: run.supplies, loot: run.loot, percent }
  // Ordinary steps cost 1 supply and a little reality. Only what is out of the ordinary is worth showing.
  if (arrived || run.health !== before?.health) {
    const from = before?.seed === run.seed ? before : now
    changed = {
      health: now.health - from.health,
      supplies: now.supplies - from.supplies === -1 ? 0 : now.supplies - from.supplies + (arrived && now.supplies > from.supplies ? 1 : 0),
      loot: now.loot - from.loot,
      reality: now.percent > from.percent ? now.percent - from.percent : 0,
    }
  } else changed = null
  before = now
  const about = new Set(run.notes.map((n) => n.about))
  const lit = (stat: Stat) => (arrived && about.has(stat) ? ' lit' : '')
  const by = (n = 0) => (n ? `<em class="${n > 0 ? 'up' : 'down'}" aria-hidden="true">${n > 0 ? '+' : '−'}${Math.abs(n)}</em>` : '')
  const { room } = run
  const over = run.status !== 'active'
  const door = run.open ? 'Entrance is open' : `Entrance opens in ${RULES.toOpen - run.explored} room${RULES.toOpen - run.explored === 1 ? '' : 's'}`
  const entrance = room.kind === 'entrance' && run.open
  const focused = (document.activeElement as HTMLElement | null)?.dataset
  const focus = focused?.page ? `[data-page="${focused.page}"]` : focused?.go ? `[data-go="${focused.go}"]` : focused?.do === 'sound' ? '.sound' : null
  game.innerHTML = `<main class="play ${percent < 40 ? 'failing' : ''}">
    <section class="scene">${over ? ending(run) : `
      <div class="stage${arrived ? ' arrived' : ''}">${drawRoom(run)}</div>
      <div class="words"><h1>${entrance ? 'The open entrance' : room.name}</h1>
        <p>${entrance ? 'The stone has split. Daylight falls down the stair.' : (run.returned && SPENT[room.kind]) || room.text}</p>
        <div class="notes" role="status">${run.notes.map((n) => `<p class="${n.tone}">${n.text}</p>`).join('')}</div>
        <div class="row">
          ${run.canEscape ? `<button class="main" data-do="escape">Climb out with ${run.loot} loot <kbd>X</kbd></button>` : ''}
          <button data-do="rest" ${run.canRest ? '' : 'disabled'}>Rest: ${RULES.rest.supplies} supplies for ${RULES.rest.health} health <kbd>R</kbd></button>
        </div>
      </div>`}
    </section>
    <section class="book"><header><h2>My notebook</h2><div class="legend">${LEGEND}</div></header>${drawNotebook(run, over)}
      <p class="hint">${over ? '&nbsp;' : 'Click a room to mark it: danger, not sure, come back.'}</p></section>
    <footer aria-label="Your state">
      <div class="stat ${run.health <= RULES.warn.health ? 'low' : ''}${lit('health')}" title="At 0, you die."><span>Health</span><b>${run.health}</b>${by(changed?.health)}<i class="pips">${Array.from({ length: RULES.health }, (_, i) => `<i class="${i < run!.health ? 'on' : ''}"></i>`).join('')}</i></div>
      <div class="stat ${run.supplies <= 3 ? 'low' : ''}${lit('supplies')}" title="Each step uses 1. Without supplies, each step costs health."><span>Supplies</span><b>${run.supplies}</b>${by(changed?.supplies)}</div>
      <div class="stat"><span>Loot</span><b>${run.loot}</b>${by(changed?.loot)}</div>
      <div class="stat ${percent < 40 ? 'low' : ''}${lit('reality')}" title="At 0, everything collapses. New rooms cost more than known ones."><span>Reality</span><b>${percent}%</b>${by(changed?.reality)}<i class="bar"><i style="width:${percent}%"></i></i></div>
      <div class="stat door-state"><span>${door}</span></div>
      ${soundButton()}
    </footer>
  </main>`
  if (over) game.querySelector<HTMLElement>('[data-do=new]')!.focus()
  else if (focus) game.querySelector<HTMLElement>(focus)?.focus()
}

// ---------------------------------------------------------------- input

let last = -Infinity
/** The hum follows reality, and stops with the run. */
const hum = (run: Run) => (run.status === 'active' ? run.wholeness : null)
function go(d: Direction) {
  // Holding a key down should not race through rooms.
  const now = performance.now()
  if (!run || now - last < 140) return
  const before = remember(run)
  if (!run.move(d)) return
  last = now
  render()
  play(afterMove(before, run), hum(run))
}

function act(what: string) {
  if (what === 'sound') return switchSound()
  if (what === 'start') return start(new URLSearchParams(location.search).get('seed') || freshSeed())
  if (what === 'new') return start(freshSeed())
  if (!run) return
  if (what === 'again') return start(run.seed)
  const before = remember(run)
  if (what === 'rest') run.rest()
  if (what === 'escape') run.escape()
  render()
  play(what === 'rest' ? afterRest(before, run) : ['escaped'], hum(run))
}

function press(target: Element): boolean {
  const el = target.closest<HTMLElement>('[data-do], [data-go], [data-page]')
  if (!el) return false
  if (el.dataset.do) act(el.dataset.do)
  else if (el.dataset.go) go(el.dataset.go as Direction)
  else if (run?.status === 'active') {
    run.mark(el.dataset.page!)
    render()
    play(['mark'], run.wholeness)
  }
  return true
}

const KEYS: Record<string, Direction> = {
  ArrowUp: 'n', ArrowRight: 'e', ArrowDown: 's', ArrowLeft: 'w', w: 'n', d: 'e', s: 's', a: 'w',
}

game.addEventListener('click', (e) => press(e.target as Element))
window.addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return
  const key = e.key.length === 1 ? e.key.toLowerCase() : e.key
  const target = e.target as Element
  if ((key === 'Enter' || key === ' ') && !target.closest('button') && press(target)) e.preventDefault()
  if (key === 'm' && !e.repeat) return switchSound()
  if (run?.status !== 'active') return
  if (KEYS[key]) {
    e.preventDefault() // Inside itch.io, arrow keys would scroll the page.
    go(KEYS[key])
  } else if (key === 'r' && run.canRest) act('rest')
  else if (key === 'x' && run.canEscape) act('escape')
})

startTrembling(() => run)
render()

