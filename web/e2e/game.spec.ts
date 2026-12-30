import { expect, test, type Page } from '@playwright/test'
import { NERVES, play } from '../src/bots'
import { Run } from '../src/run'

const KEY: Record<string, string> = { n: 'ArrowUp', e: 'ArrowRight', s: 'ArrowDown', w: 'ArrowLeft', r: 'r' }
const shot = async (page: Page, name: string) => {
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name}.png` })
}
/** Finds a run by a bot that fits, and gives its seed and moves. */
function find(nerve: keyof typeof NERVES, fits: (run: Run) => boolean) {
  for (let i = 0; i < 500; i++) {
    const run = new Run(`e2e${i}`)
    const moves = play(run, NERVES[nerve])
    if (fits(run)) return { seed: run.seed, moves, run }
  }
  throw new Error('no such run')
}
/** Plays the moves until something happens, and says how many it took. */
function until(run: Run, moves: string, happened: (run: Run) => boolean): number {
  for (let i = 0; i < moves.length; i++) {
    if (moves[i] === 'r') run.rest()
    else run.move(moves[i] as 'n')
    if (happened(run)) return i + 1
  }
  throw new Error('it never happened')
}
async function enter(page: Page, seed: string) {
  await page.goto(`/?seed=${seed}`)
  await page.getByRole('button', { name: 'Enter this dungeon' }).click()
}
async function press(page: Page, moves: string) {
  for (const m of moves) {
    await page.waitForTimeout(145)
    await page.keyboard.press(KEY[m])
  }
}
let errors: string[]
test.beforeEach(({ page }) => {
  errors = []
  page.on('pageerror', (e) => errors.push(e.message))
})
test.afterEach(() => expect(errors).toEqual([]))

test('a whole run can be played with the keyboard, out and back', async ({ page }) => {
  const { seed, moves, run } = find('bold', (r) => r.status === 'escaped' && r.surprises > 1 && r.moves < 40 && [...r.pages.keys()].some((id) => r.lies(id)))
  await page.goto('/')
  await expect(page.getByRole('button', { name: 'Enter the dungeon' })).toBeFocused()
  await shot(page, '1-title')
  await enter(page, seed)
  await expect(page.getByText('will open again')).toBeVisible()
  await shot(page, '2-start')
  await press(page, moves.slice(0, 8))
  await shot(page, '3-exploring')
  await press(page, moves.slice(8, -6))
  await shot(page, '4-deep')
  await press(page, moves.slice(-6))
  await expect(page.getByRole('button', { name: /Climb out/ })).toBeVisible()
  await shot(page, '5-way-out')
  await page.keyboard.press('x')
  const ending = page.getByRole('region', { name: 'How it ended' })
  await expect(ending).toContainText('You got out')
  await expect(ending).toContainText(`Loot brought home${run.loot}`)
  await expect(page.locator('.truth')).not.toHaveCount(0)
  await shot(page, '6-escaped')
  await page.keyboard.press('Enter')
  await expect(page.getByText('will open again')).toBeVisible()
})

test('only the ink of changed rooms trembles', async ({ page }) => {
  const { seed, moves } = find('reckless', (r) => r.changes.length > 3)
  const run = new Run(seed)
  const upTo = until(run, moves, (r) => r.changes.length > 0)
  await enter(page, seed)
  await press(page, moves.slice(0, upTo))
  await expect(page.getByText('The ink in your notebook is moving')).toBeVisible()
  const wrong = [...run.pages.keys()].filter((id) => run.lies(id)).sort()
  const ids = (selector: string) => page.locator(selector).evaluateAll((els) => els.map((e) => (e as SVGElement).dataset.ink!).sort())
  await expect.poll(() => ids('.trembling')).toEqual(wrong)
  await expect.poll(() => ids('.smeared')).toEqual(wrong)
  await shot(page, '7-trembling')
  await expect(page.locator('.trembling')).toHaveCount(0, { timeout: 12_000 })
})

test('doors and marks work with the mouse', async ({ page }) => {
  await enter(page, 'e2e1')
  const door = page.getByRole('button', { name: /^Go / }).first()
  await door.click()
  await expect(page.getByText('Entrance opens in 5 rooms')).toBeVisible()
  const home = page.getByRole('button', { name: /^entrance/ })
  await home.click()
  await expect(page.getByRole('button', { name: 'entrance, marked danger' })).toBeFocused()
  await expect(page.locator('.arrived')).toHaveCount(0) // the room must not fade in again
  await page.keyboard.press('Enter')
  await expect(page.getByRole('button', { name: 'entrance, marked not sure' })).toBeVisible()
  await shot(page, '8-marked')
})

test('losing says why and shows the truth', async ({ page }) => {
  const { seed, moves, run } = find('reckless', (r) => r.status === 'collapsed')
  await enter(page, seed)
  await press(page, moves)
  await expect(page.getByText('Reality gave way')).toBeVisible()
  await expect(page.getByText(`Loot lost${run.loot}`)).toBeVisible()
  await shot(page, '9-collapsed')
  await page.getByRole('button', { name: 'Same dungeon again' }).click()
  await expect(page).toHaveURL(new RegExp(`seed=${seed}`))
})

test('nothing scrolls or is cut off at the sizes itch.io uses', async ({ page }) => {
  for (const [width, height] of [[960, 600], [1280, 720], [1920, 1080]]) {
    await page.setViewportSize({ width, height })
    await enter(page, 'e2e1')
    await page.getByRole('button', { name: /^Go / }).first().click()
    for (const part of [page.getByRole('button', { name: /^Rest/ }), page.getByRole('button', { name: /^Sound/ }), page.locator('footer'), page.locator('.book > .map'), page.locator('.room')]) {
      await expect(part).toBeInViewport({ ratio: 1 })
    }
    expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight)).toBe(true)
    await shot(page, `size-${width}`)
  }
})

test('warnings light up the number they are about, and the lantern dims', async ({ page }) => {
  const { seed, moves } = find('reckless', (r) => r.status === 'starved' && r.open)
  const run = new Run(seed)
  const upTo = until(run, moves, (r) => r.notes.some((n) => n.text.includes('map says')))
  await enter(page, seed)
  await press(page, moves[0])
  await expect(page.getByText('At 0%, everything collapses')).toBeVisible()
  await expect(page.locator('.stat.lit')).toContainText('Reality')
  await page.waitForTimeout(400)
  await shot(page, '10-first-step')
  const gloom = () => page.locator('#dark stop').last().getAttribute('stop-opacity').then(Number)
  expect(await gloom()).toBe(0)
  await press(page, moves.slice(1, upTo))
  await expect(page.getByText(/left.*your map says/i)).toBeVisible()
  await expect(page.locator('.stat.lit')).toContainText('Supplies')
  expect(await gloom()).toBeGreaterThan(0)
  await page.waitForTimeout(400)
  await shot(page, '11-warning')
})

/** Counts every sound the page starts, and whether the sound is running. */
async function listen(page: Page) {
  await page.addInitScript(() => {
    const heard = { count: 0, contexts: [] as AudioContext[] }
    Object.assign(window, { heard })
    for (const kind of [OscillatorNode, AudioBufferSourceNode]) {
      const start = kind.prototype.start
      kind.prototype.start = function (this: AudioScheduledSourceNode, ...args: number[]) {
        heard.count++
        if (!heard.contexts.includes(this.context as AudioContext)) heard.contexts.push(this.context as AudioContext)
        return start.apply(this as never, args as never)
      } as never
    }
  })
  return () => page.evaluate(() => {
    const { heard } = window as unknown as { heard: { count: number; contexts: AudioContext[] } }
    return { count: heard.count, states: heard.contexts.map((c) => c.state) }
  })
}

test('sound plays, can be turned off anywhere, and stays off', async ({ page }) => {
  const heard = await listen(page)
  await page.goto('/?seed=e2e1')
  expect((await heard()).count).toBe(0)
  await page.getByRole('button', { name: 'Enter this dungeon' }).click()
  await expect.poll(async () => (await heard()).states).toEqual(['running'])
  const door = page.getByRole('button', { name: /^Go / }).first()
  const start = (await heard()).count
  await door.click()
  await expect.poll(async () => (await heard()).count).toBeGreaterThan(start)

  await page.getByRole('button', { name: 'Sound: on' }).click()
  await expect(page.getByRole('button', { name: 'Sound: off' })).toBeFocused()
  await expect.poll(async () => (await heard()).states).toEqual(['suspended'])
  const off = (await heard()).count
  const supplies = page.locator('.stat', { hasText: 'Supplies' }).locator('b')
  const had = await supplies.innerText()
  await page.waitForTimeout(145)
  await door.click()
  await expect(supplies).not.toHaveText(had)
  expect((await heard()).count).toBe(off)
  await page.keyboard.press('m')
  await expect.poll(async () => (await heard()).states).toEqual(['running'])
  await page.keyboard.press('m')
  await page.reload()
  await expect(page.getByRole('button', { name: 'Sound: off' })).toBeVisible()
  await page.keyboard.press('m')
  await expect(page.getByRole('button', { name: 'Sound: on' })).toBeVisible()
  await shot(page, '12-title-sound')
})

test('the game still works where the browser refuses storage and sound', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, 'localStorage', { get() { throw new Error('refused') } })
    Object.defineProperty(window, 'AudioContext', { value: undefined })
  })
  await enter(page, 'e2e1')
  await page.keyboard.press('m')
  await expect(page.getByRole('button', { name: 'Sound: off' })).toBeVisible()
  await page.getByRole('button', { name: /^Go / }).first().click()
  await expect(page.getByText('Entrance opens in 5 rooms')).toBeVisible()
})
