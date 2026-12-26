// Lines that look drawn by hand. Everything returns SVG path data.
import type { Random } from './random'

const n = (v: number) => v.toFixed(1)

/** One pen stroke: not quite straight, and it misses its ends a little. */
export function stroke(r: Random, x1: number, y1: number, x2: number, y2: number, wobble = 1): string {
  const off = () => (r() - 0.5) * 2 * wobble
  const bend = Math.min(2.5, Math.hypot(x2 - x1, y2 - y1) / 40) * wobble
  const mx = (x1 + x2) / 2 + (r() - 0.5) * 2 * bend
  const my = (y1 + y2) / 2 + (r() - 0.5) * 2 * bend
  return `M${n(x1 + off())} ${n(y1 + off())}Q${n(mx)} ${n(my)} ${n(x2 + off())} ${n(y2 + off())}`
}

export const strokes = (r: Random, points: readonly (readonly [number, number])[], wobble = 1) =>
  points.slice(1).map(([x, y], i) => stroke(r, points[i][0], points[i][1], x, y, wobble)).join('')

/** Short parallel strokes filling a box, for shadow. */
export function hatch(r: Random, x: number, y: number, w: number, h: number, gap: number): string {
  let d = ''
  for (let t = gap / 2; t < w + h; t += gap * (0.75 + r() * 0.5)) {
    const x1 = Math.max(0, t - h), y1 = Math.min(h, t)
    const x2 = Math.min(w, t), y2 = Math.max(0, t - w)
    d += stroke(r, x + x1, y + y1, x + x2, y + y2, 1.2)
  }
  return d
}

export function circle(r: Random, x: number, y: number, radius: number, wobble = 0.6): string {
  const points = Array.from({ length: 9 }, (_, i) => {
    const a = (i / 8) * Math.PI * 2 + 0.3
    const s = radius + (r() - 0.5) * 2 * wobble
    return [x + Math.cos(a) * s, y + Math.sin(a) * s] as const
  })
  return points.slice(1).reduce((d, [px, py], i) => {
    const a = (i / 8) * Math.PI * 2 + 0.3 + Math.PI / 8
    const s = radius * 1.08
    return `${d}Q${n(x + Math.cos(a) * s)} ${n(y + Math.sin(a) * s)} ${n(px)} ${n(py)}`
  }, `M${n(points[0][0])} ${n(points[0][1])}`)
}
