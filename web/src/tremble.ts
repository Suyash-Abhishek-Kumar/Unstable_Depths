// The clue: ink that is no longer true trembles now and then. Nothing else on the page does.
import { drawPage } from './draw'
import { random } from './random'
import type { Run } from './run'

/** How often a changed room trembles and for how long, in milliseconds. */
const EVERY = 3600
const LASTS = 900
const REDRAW = 90
/** The first change of a run is easy to see, to teach what to look for. */
const LESSON = 6000

export function startTrembling(getRun: () => Run | null) {
  const still = matchMedia('(prefers-reduced-motion: reduce)')
  const since = new Map<string, number>()
  let run: Run | null = null
  const settle = (el: Element, id: string) => {
    el.innerHTML = drawPage(run!.pages.get(id)!, run!.seed)
    el.classList.remove('trembling')
  }
  return setInterval(() => {
    const current = getRun()
    if (current !== run) since.clear()
    run = current
    if (!run) return
    const now = performance.now()
    const over = run.status !== 'active'
    const lessonRooms = run.changes[0]?.rooms ?? []
    for (const el of document.querySelectorAll('[data-ink]')) {
      const id = (el as HTMLElement | SVGElement).dataset.ink!
      const lies = !over && run.lies(id)
      el.classList.toggle('smeared', lies)
      if (!lies) {
        since.delete(id)
        if (el.classList.contains('trembling')) settle(el, id)
        continue
      }
      if (!since.has(id)) since.set(id, now)
      const age = now - since.get(id)!
      const lesson = lessonRooms.includes(id) && age < LESSON
      const phase = random(id, run.changes.length)() * EVERY
      const on = !still.matches && (lesson || (age + phase) % EVERY < LASTS)
      if (on) {
        el.innerHTML = drawPage(run.pages.get(id)!, run.seed, Math.floor(now / REDRAW), lesson ? 5 : 2.6)
        el.classList.add('trembling')
      } else if (el.classList.contains('trembling')) settle(el, id)
    }
  }, REDRAW)
}
