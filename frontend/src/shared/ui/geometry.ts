/** The only place a response `value` becomes a number: to place a mark. Text beside a mark is always the server's `display`. */

export const toCoordinate = (value: string): number => Number(value);

/** Position of `value` between `lo` and `hi`, 0..width. */
export function place(value: string, lo: string, hi: string, width: number): number {
  const a = toCoordinate(lo);
  const span = toCoordinate(hi) - a;
  return span === 0 ? 0 : ((toCoordinate(value) - a) / span) * width;
}

/** Bar height for a count, 0..max height. */
export const barHeight = (count: number, maxCount: number, maxHeight: number): number => (maxCount === 0 ? 0 : (count / maxCount) * maxHeight);

export interface BandSegments {
  low: [number, number];
  normal: [number, number];
  high: [number, number];
  marker: number;
}

/** Volatility band layout: LOW below the low threshold, HIGH above the high one; the scale ends at 1.5x the high threshold. */
export function band(volatility: string, low: string, high: string, width: number): BandSegments {
  const top = toCoordinate(high) * 1.5;
  const x = (v: number) => (Math.min(v, top) / top) * width;
  const lo = x(toCoordinate(low));
  const hi = x(toCoordinate(high));
  return { low: [0, lo], normal: [lo, hi], high: [hi, width], marker: x(toCoordinate(volatility)) };
}

/** Signed bar size as a fraction (-1..1) of the largest magnitude among the available values; null where the value is unavailable. */
export function signedFractions(values: readonly (string | null)[]): (number | null)[] {
  const nums = values.map((v) => (v === null ? null : toCoordinate(v)));
  const top = Math.max(0, ...nums.map((n) => (n === null ? 0 : Math.abs(n))));
  return nums.map((n) => (n === null ? null : top === 0 ? 0 : n / top));
}

/** Each non-negative value's share of the total, 0..1, in order. All zero when the total is zero. */
export function shares(values: readonly string[]): number[] {
  const nums = values.map((v) => Math.max(0, toCoordinate(v)));
  const total = nums.reduce((a, b) => a + b, 0);
  return nums.map((n) => (total === 0 ? 0 : n / total));
}

/** Whole days since 1970-01-01 for an ISO date (YYYY-MM-DD), to place a date on a timeline. */
export const dayNumber = (iso: string): number => Math.floor(Date.parse(`${iso}T00:00:00Z`) / 86_400_000);

/** Left offset and width, as percentages of the whole span, for date ranges drawn on one timeline. ISO dates in, no text out. */
export function timeline<T extends { from: string; to: string }>(items: readonly T[]): { item: T; left: number; width: number }[] {
  const days = items.flatMap((i) => [dayNumber(i.from), dayNumber(i.to)]);
  const lo = Math.min(...days);
  const span = Math.max(...days) - lo || 1;
  return items.map((item) => {
    const width = Math.max(((dayNumber(item.to) - dayNumber(item.from)) / span) * 100, 1.5);
    return { item, left: Math.min(((dayNumber(item.from) - lo) / span) * 100, 100 - width), width };  // a short range at the end stays inside the track
  });
}

/** Where each value sits between the smallest (0) and the largest (1) of the available values, where zero falls on that scale, and whether every value is a loss.
 * Null stays null. This only places marks; the words beside a mark are the server's. */
export function spread(values: readonly (string | null)[]): { pos: (number | null)[]; zero: number | null; allNegative: boolean } {
  const nums = values.map((v) => (v === null ? null : toCoordinate(v)));
  const have = nums.filter((n): n is number => n !== null);
  if (have.length === 0) return { pos: nums.map(() => null), zero: null, allNegative: false };
  const lo = have.reduce((a, b) => Math.min(a, b));
  const hi = have.reduce((a, b) => Math.max(a, b));
  const span = hi - lo;
  return {
    pos: nums.map((n) => (n === null ? null : span === 0 ? 0.5 : (n - lo) / span)),
    zero: lo < 0 && hi > 0 ? (0 - lo) / span : null,
    allNegative: hi <= 0,
  };
}

/** Trips per equal-width bin across 0..1 positions. */
export function histogram(pos: readonly (number | null)[], bins: number): number[] {
  const counts = Array<number>(bins).fill(0);
  for (const p of pos) if (p !== null) { const i = Math.min(bins - 1, Math.floor(p * bins)); counts[i] = (counts[i] ?? 0) + 1; }
  return counts;
}

/** How many values are below zero, and how many are zero or above. */
export function splitAtZero(values: readonly (string | null)[]): { below: number; atOrAbove: number } {
  let below = 0;
  let atOrAbove = 0;
  for (const v of values) { if (v === null) continue; if (toCoordinate(v) < 0) below += 1; else atOrAbove += 1; }
  return { below, atOrAbove };
}

/** Indices of the `n` lowest values that are below zero, lowest first. */
export function worstBelowZero(values: readonly (string | null)[], n: number): number[] {
  return values
    .map((v, i) => ({ i, n: v === null ? null : toCoordinate(v) }))
    .filter((x): x is { i: number; n: number } => x.n !== null && x.n < 0)
    .sort((a, b) => a.n - b.n)
    .slice(0, n)
    .map((x) => x.i);
}

/** Each ISO date as a 0..1 position between the earliest and latest of them. */
export function along(isos: readonly string[]): number[] {
  const days = isos.map(dayNumber);
  const lo = days.reduce((a, b) => Math.min(a, b), Infinity);
  const span = days.reduce((a, b) => Math.max(a, b), -Infinity) - lo || 1;
  return days.map((d) => (d - lo) / span);
}
