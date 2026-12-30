# Unstable Depths, browser version

Explore a dark dungeon and get out before reality collapses. Your notebook draws the way home, until it starts to lie.

The terminal prototype in the folder above came first. This version keeps its exploring, supplies, anchors and Reality, and is made for short runs in a browser.

## Run it

Everything installs inside the project folder:

```bash
cd RougeLite
python3 -m venv .venv
source .venv/bin/activate
pip install nodeenv
nodeenv --python-virtualenv --node=lts
cd web
npm install
npm run dev
```

Then open http://localhost:5180. After the first time, only `source .venv/bin/activate`, `cd web` and `npm run dev` are needed.

| Command | What it does |
|---|---|
| `npm test` | Checks the rules |
| `npm run test:browser` | Plays the built game in a real browser (first time: `npx playwright install chromium`) |
| `npm run balance` | Lets three kinds of bots play 600 runs each and prints how they did |
| `npm run build` | Writes the finished game to `dist` |

## How a run works

- The entrance seals behind you, and opens again after 6 rooms.
- Each step uses 1 supply. Without supplies, each step costs 1 health.
- New rooms cost more Reality than known ones. Anchors give some back. At 0, everything collapses.
- Loot is worth more further from the entrance, and counts only if you climb out.
- Below 70% Reality, rooms you have mapped can change: a door closes, a door opens, or a danger moves in. The notebook doesn't tell you, but the ink of a changed room trembles and smears.
- The game explains Reality and supplies on your first two steps, and warns you when supplies, health or Reality run low. Supply warnings trust your map, so they can be wrong too.
- Sound: press M or the speaker button to turn it off. The hum drifts out of tune as Reality fails. Only the first map change is heard; later ones are silent, so you still have to read the ink.
- Fairness: a few rooms at most are wrong at once, and there is always a way home through rooms you have seen.

## Where things are

| File | What it holds |
|---|---|
| `src/rules.ts` | Every number worth tuning |
| `src/dungeon.ts` | Builds a dungeon from a seed |
| `src/run.ts` | The rules of a run, without any drawing |
| `src/ink.ts`, `src/draw.ts` | Hand-drawn lines, the room and the notebook |
| `src/tremble.ts` | The clue: when changed ink moves |
| `src/cues.ts`, `src/sound.ts` | Which sounds a turn makes, and how each is made (no sound files) |
| `src/bots.ts`, `src/balance.ts` | Bots for checking the balance |

A dungeon's seed is in the address, such as `?seed=abc`, so a link opens the same dungeon.
