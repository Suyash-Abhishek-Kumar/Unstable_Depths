// Plays many runs and prints how they went: npm run balance
import { NERVES, play } from './bots'
import { Run } from './run'

const RUNS = 600
for (const [name, nerve] of Object.entries(NERVES)) {
  const runs = Array.from({ length: RUNS }, (_, i) => {
    const run = new Run(`balance ${i}`)
    play(run, nerve)
    return run
  })
  const share = (f: (r: Run) => boolean) => `${Math.round((100 * runs.filter(f).length) / RUNS)}%`
  const mean = (f: (r: Run) => number, of = runs) => (of.reduce((sum, r) => sum + f(r), 0) / Math.max(1, of.length)).toFixed(1)
  console.log(name.padEnd(9), JSON.stringify({
    escaped: share((r) => r.status === 'escaped'), dead: share((r) => r.status === 'dead'),
    starved: share((r) => r.status === 'starved'), collapsed: share((r) => r.status === 'collapsed'),
    rooms: mean((r) => r.explored), moves: mean((r) => r.moves), deepest: mean((r) => r.deepest),
    reality: mean((r) => r.wholeness * 100), changes: mean((r) => r.changes.length), surprises: mean((r) => r.surprises),
    wrongAtEnd: mean((r) => [...r.pages.keys()].filter((id) => r.lies(id)).length), suppliesLeft: mean((r) => r.supplies),
    lootIfOut: mean((r) => r.loot, runs.filter((r) => r.status === 'escaped')),
    average: mean((r) => (r.status === 'escaped' ? r.loot : 0)),
  }))
}
