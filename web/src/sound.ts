// Every sound is made here from noise and simple tones, so there are no sound files.
import type { Cue } from './cues'

/** When each sound starts, in seconds after the step, so a turn is heard in order and not all at once. */
const AT: Partial<Record<Cue, number>> = {
  pen: 0.14, correct: 0.14, loot: 0.24, supplies: 0.24, hazard: 0.16, anchor: 0.24, hungry: 0.12,
  gate: 0.6, shift: 0.7, warning: 0.75, escaped: 0.1, dead: 0.4, starved: 0.4, collapsed: 0.3,
}
const vary = (n: number, by = 0.12) => n * (1 + (Math.random() * 2 - 1) * by)

/** Somewhere to play sounds: `out` is heard as it is, and `hall` echoes like stone. */
export type Stage = { ctx: BaseAudioContext; out: AudioNode; hall: AudioNode; hiss: AudioBuffer }

export function buildStage(ctx: BaseAudioContext): Stage {
  const out = ctx.createGain()
  out.gain.value = 0.8
  const limit = ctx.createDynamicsCompressor()
  limit.threshold.value = -10
  limit.ratio.value = 8
  out.connect(limit).connect(ctx.destination)
  const noise = (seconds: number, channels: number, shape: (t: number) => number) => {
    const buffer = ctx.createBuffer(channels, Math.ceil(seconds * ctx.sampleRate), ctx.sampleRate)
    for (let c = 0; c < channels; c++) {
      const data = buffer.getChannelData(c)
      for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * shape(i / data.length)
    }
    return buffer
  }
  const echo = ctx.createConvolver()
  echo.buffer = noise(1.8, 2, (t) => (1 - t) ** 3)
  const wet = ctx.createGain()
  wet.gain.value = 0.35
  const hall = ctx.createGain()
  hall.connect(out)
  hall.connect(echo).connect(wet).connect(out)
  return { ctx, out, hall, hiss: noise(2, 1, () => 1) }
}

type Shape = { at?: number; lasts: number; loud: number; from: number; to?: number; rise?: number; dry?: boolean }

function envelope({ ctx, out, hall }: Stage, t: number, { lasts, loud, rise = 0.005, dry }: Shape) {
  const gain = ctx.createGain()
  gain.gain.setValueAtTime(0.0001, t)
  gain.gain.exponentialRampToValueAtTime(loud, t + rise)
  gain.gain.exponentialRampToValueAtTime(0.0001, t + Math.max(lasts, rise + 0.01))
  gain.connect(dry ? out : hall)
  return gain
}
function slide(p: AudioParam, t: number, { from, to, lasts }: Shape) {
  p.setValueAtTime(from, t)
  if (to) p.exponentialRampToValueAtTime(to, t + lasts)
}
function tone(stage: Stage, start: number, s: Shape & { type?: OscillatorType }) {
  const t = start + (s.at ?? 0)
  const osc = stage.ctx.createOscillator()
  osc.type = s.type ?? 'sine'
  slide(osc.frequency, t, s)
  osc.connect(envelope(stage, t, s))
  osc.start(t)
  osc.stop(t + s.lasts + 0.05)
}
function hiss(stage: Stage, start: number, s: Shape & { type?: BiquadFilterType; q?: number }) {
  const t = start + (s.at ?? 0)
  const source = stage.ctx.createBufferSource()
  source.buffer = stage.hiss
  source.loop = true
  const filter = stage.ctx.createBiquadFilter()
  filter.type = s.type ?? 'bandpass'
  filter.Q.value = s.q ?? 1
  slide(filter.frequency, t, s)
  source.connect(filter).connect(envelope(stage, t, s))
  source.start(t, Math.random() * 1.5)
  source.stop(t + s.lasts + 0.05)
}
/** Pen strokes on paper: short, close by, without echo. */
function strokes(stage: Stage, t: number, count: number, loud: number, gap = 0.1) {
  let at = 0
  for (let i = 0; i < count; i++) {
    const lasts = vary(0.08, 0.35)
    const from = vary(2600, 0.25)
    hiss(stage, t, { at, lasts, loud: vary(loud, 0.3) * 2, from, to: from * vary(1.35, 0.2), rise: lasts * 0.4, q: 1.4, dry: true })
    at += vary(gap, 0.3)
  }
}

const SOUNDS: Record<Cue, (stage: Stage, t: number) => void> = {
  step(s, t) {
    for (const at of [0, 0.13]) {
      tone(s, t, { at, lasts: 0.09, loud: 0.28, from: vary(150), to: 70 })
      hiss(s, t, { at, lasts: 0.07, loud: 0.3, from: vary(750, 0.25), q: 0.8 })
    }
  },
  pen: (s, t) => strokes(s, t, 4, 0.3),
  mark: (s, t) => strokes(s, t, 2, 0.35, 0.09),
  correct(s, t) {
    // Two hard strokes through the old lines, then the new ones.
    for (const at of [0, 0.15]) hiss(s, t, { at, lasts: 0.13, loud: 0.5, from: 1500, to: 3200, rise: 0.05, dry: true })
    strokes(s, t + 0.36, 3, 0.3)
  },
  loot(s, t) {
    for (let i = 0; i < 4; i++) {
      const from = vary(2300 + i * 260, 0.06)
      tone(s, t, { at: i * 0.065, lasts: 0.28, loud: 0.09, from })
      tone(s, t, { at: i * 0.065, lasts: 0.14, loud: 0.05, from: from * 1.52 })
    }
  },
  supplies(s, t) {
    hiss(s, t, { lasts: 0.2, loud: 0.35, from: 900, to: 500, rise: 0.06 })
    tone(s, t, { at: 0.18, lasts: 0.14, loud: 0.35, from: 190, to: 95 })
  },
  hazard(s, t) {
    hiss(s, t, { lasts: 0.3, loud: 0.9, from: 2400, to: 250, type: 'lowpass' })
    tone(s, t, { lasts: 0.35, loud: 0.5, from: 210, to: 60, type: 'triangle' })
  },
  anchor(s, t) {
    for (const [i, from] of [293.7, 440, 587.3, 880].entries()) tone(s, t, { at: i * 0.09, lasts: 1.8 - i * 0.2, loud: 0.15 - i * 0.025, from, rise: 0.02 })
  },
  hungry: (s, t) => tone(s, t, { lasts: 0.3, loud: 0.3, from: 170, to: 105, type: 'triangle', rise: 0.05 }),
  rest(s, t) {
    hiss(s, t, { lasts: 0.8, loud: 0.45, from: 420, to: 900, rise: 0.4 })
    hiss(s, t, { at: 0.85, lasts: 0.9, loud: 0.4, from: 800, to: 300, rise: 0.25 })
  },
  seal(s, t) {
    hiss(s, t, { lasts: 0.8, loud: 0.5, from: 320, to: 180, type: 'lowpass', rise: 0.3 })
    tone(s, t, { at: 0.75, lasts: 0.5, loud: 0.55, from: 130, to: 48 })
    hiss(s, t, { at: 0.75, lasts: 0.18, loud: 0.5, from: 700, type: 'lowpass' })
  },
  gate(s, t) {
    for (let i = 0; i < 7; i++) hiss(s, t, { at: i * 0.17, lasts: 0.24, loud: vary(0.5, 0.3), from: vary(330, 0.3), rise: 0.08, q: 2.5 })
    tone(s, t, { at: 1.25, lasts: 0.45, loud: 0.35, from: 120, to: 55 })
  },
  shift(s, t) {
    // The pen writes by itself, over two notes that do not agree.
    strokes(s, t, 17, 0.34, 0.1)
    tone(s, t, { lasts: 2.4, loud: 0.13, from: 233, to: 220, rise: 0.7 })
    tone(s, t, { lasts: 2.4, loud: 0.13, from: 247, to: 262, rise: 0.7 })
  },
  warning(s, t) {
    for (const at of [0, 0.24]) tone(s, t, { at, lasts: 0.2, loud: 0.3, from: 220, to: 196, type: 'triangle', rise: 0.01 })
  },
  escaped(s, t) {
    for (const [i, from] of [293.7, 370, 440, 587.3, 740].entries()) tone(s, t, { at: i * 0.15, lasts: 2 - i * 0.15, loud: 0.13, from, type: 'triangle', rise: 0.03 })
    hiss(s, t, { lasts: 2, loud: 0.1, from: 700, to: 3000, rise: 0.9 })
  },
  dead(s, t) {
    for (const [at, from] of [[0, 220], [0.35, 174.6], [0.75, 130.8]]) tone(s, t, { at, lasts: 1.1, loud: 0.25, from, to: from * 0.97, type: 'triangle', rise: 0.02 })
  },
  starved(s, t) {
    for (const [at, from] of [[0, 196], [0.5, 164.8]]) tone(s, t, { at, lasts: 1.4, loud: 0.24, from, to: from * 0.94, type: 'triangle', rise: 0.12 })
  },
  collapsed(s, t) {
    hiss(s, t, { lasts: 2.4, loud: 0.9, from: 1800, to: 90, type: 'lowpass', rise: 0.5 })
    tone(s, t, { lasts: 2.2, loud: 0.3, from: 330, to: 45, type: 'triangle', rise: 0.2 })
    tone(s, t, { lasts: 2.2, loud: 0.25, from: 349, to: 41, type: 'triangle', rise: 0.2 })
  },
}

export function playCue(stage: Stage, cue: Cue, t: number) { SOUNDS[cue](stage, t + (AT[cue] ?? 0)) }

/** The dungeon itself: a hum and moving air. As reality fails, the hum drifts out of tune. */
export function startHum(stage: Stage) {
  const { ctx, out } = stage
  const level = ctx.createGain()
  level.gain.value = 0
  level.connect(out)
  const voice = (hz: number, loud: number) => {
    const osc = ctx.createOscillator()
    osc.type = 'triangle'
    osc.frequency.value = hz
    const gain = ctx.createGain()
    gain.gain.value = loud
    osc.connect(gain).connect(level)
    osc.start()
    return { osc, gain }
  }
  voice(110, 0.05)
  const fifth = voice(165, 0.03)
  const sour = voice(116.5, 0)
  const air = ctx.createBufferSource()
  air.buffer = stage.hiss
  air.loop = true
  const filter = ctx.createBiquadFilter()
  filter.type = 'bandpass'
  filter.frequency.value = 300
  const breeze = ctx.createGain()
  breeze.gain.value = 0.045
  air.connect(filter).connect(breeze).connect(level)
  air.start()
  /** `wholeness` from 0 to 1, or null for silence. */
  return (wholeness: number | null) => {
    const ease = (p: AudioParam, to: number) => p.setTargetAtTime(to, ctx.currentTime, 0.8)
    ease(level.gain, wholeness === null ? 0 : 1)
    if (wholeness === null) return
    const wrong = Math.max(0, Math.min(1, (0.75 - wholeness) / 0.75))
    ease(sour.gain.gain, 0.055 * wrong)
    ease(fifth.osc.detune, -90 * wrong)
    ease(filter.frequency, 300 + 500 * wrong)
    ease(breeze.gain, 0.045 + 0.05 * wrong)
  }
}

// ---------------------------------------------------------------- playing them

const KEY = 'unstable-depths-sound'
// Inside another site's page, such as on itch.io, a browser may refuse to store anything.
const stored = () => { try { return localStorage.getItem(KEY) } catch { return null } }

let on = stored() !== 'off'
let ctx: AudioContext | null = null
let stage: Stage | null = null
let hum: ReturnType<typeof startHum> | null = null
let mood: number | null = null

export const soundOn = () => on

/** Browsers allow sound only after a click or a key, so call this from one. */
function wake(then?: () => void) {
  if (!on || document.hidden || typeof AudioContext === 'undefined') return
  if (!ctx) {
    ctx = new AudioContext()
    stage = buildStage(ctx)
    hum = startHum(stage)
    hum(mood)
  }
  if (ctx.state === 'running') return then?.()
  const asked = performance.now()
  // A sound that comes late is worse than none.
  ctx.resume().then(() => { if (on && performance.now() - asked < 400) then?.() }, () => {})
}

/** Plays a turn's sounds, and sets the hum to how whole reality is (null when no run is on). */
export function play(cues: Cue[], wholeness: number | null) {
  mood = wholeness
  wake(() => {
    hum!(mood)
    for (const cue of cues) playCue(stage!, cue, ctx!.currentTime + 0.01)
  })
}

export function toggleSound() {
  on = !on
  try { localStorage.setItem(KEY, on ? 'on' : 'off') } catch { /* It still works until the page closes. */ }
  if (on) play(['mark'], mood)
  else ctx?.suspend()
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden) ctx?.suspend()
  else if (ctx) wake()
})
