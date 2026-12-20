/** Race-clock helpers for the replay: where each car is at a given race time. */
import type { RaceReplay } from "../types/api";

/**
 * Race time (s) at the end of each lap for every driver: ends[0] = 0 (start), ends[k] = end of lap k.
 * Taken from the recorded cumulative lap times, so gaps, pit stops and lapping come straight from the data.
 */
export function lapEndTimes(replay: RaceReplay): Record<string, number[]> {
  const out: Record<string, number[]> = {};
  for (const lap of [...replay.laps].sort((a, b) => a.lap - b.lap)) {
    for (const car of lap.order) {
      const ends = (out[car.driver_code] ??= [0]);
      // Keep the series increasing even if a value is missing or out of order in the data.
      ends.push(Math.max(car.cumulative_seconds, ends[ends.length - 1] + 1e-3));
    }
  }
  return out;
}

/** Laps completed at race time t, with the current lap interpolated (2.5 = halfway round lap 3). */
export function progressAt(ends: number[], t: number): number {
  const last = ends.length - 1;
  if (last <= 0 || t <= 0) return 0;
  if (t >= ends[last]) return last;
  let lo = 1, hi = last; // first k with ends[k] > t
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (ends[mid] > t) hi = mid;
    else lo = mid + 1;
  }
  return lo - 1 + (t - ends[lo - 1]) / (ends[lo] - ends[lo - 1]);
}

export function leaderProgress(timelines: number[][], t: number): number {
  return timelines.reduce((best, ends) => Math.max(best, progressAt(ends, t)), 0);
}

/** Earliest race time at which the leading car has completed `laps` laps. */
export function timeForLeaderProgress(timelines: number[][], raceEnd: number, laps: number): number {
  let lo = 0, hi = raceEnd;
  for (let i = 0; i < 50; i++) {
    const mid = (lo + hi) / 2;
    if (leaderProgress(timelines, mid) >= laps) hi = mid; // hi always has the leader at or past `laps`
    else lo = mid;
  }
  return hi;
}

export function median(values: number[]): number {
  const v = values.filter((x) => Number.isFinite(x) && x > 0).sort((a, b) => a - b);
  return v.length ? v[Math.floor(v.length / 2)] : 90;
}

export function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return `${h ? `${h}:${String(m).padStart(2, "0")}` : m}:${String(r).padStart(2, "0")}`;
}
