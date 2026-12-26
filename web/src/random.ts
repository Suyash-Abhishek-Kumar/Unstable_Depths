/** A stream of numbers from 0 to 1 that is always the same for the same words. */
export type Random = () => number

export function random(...words: (string | number)[]): Random {
  let h = 2166136261
  for (const c of words.join('|')) h = Math.imul(h ^ c.charCodeAt(0), 16777619)
  return () => {
    h = (h + 0x6d2b79f5) | 0
    let t = Math.imul(h ^ (h >>> 15), 1 | h)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export const between = (r: Random, low: number, high: number) => low + Math.floor(r() * (high - low + 1))
export const pick = <T>(r: Random, list: readonly T[]): T => list[Math.floor(r() * list.length)]

export function shuffle<T>(r: Random, list: T[]): T[] {
  for (let i = list.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1))
    ;[list[i], list[j]] = [list[j], list[i]]
  }
  return list
}
