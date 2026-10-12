export const MIN_COMPARE = 2;
export const MAX_COMPARE = 4;

/** Keep selected drivers that exist in the session; top up to MIN_COMPARE from `available`. */
export function reconcileSelection(selected: string[], available: string[]): string[] {
  const kept = selected.filter((d) => available.includes(d)).slice(0, MAX_COMPARE);
  for (const d of available) {
    if (kept.length >= MIN_COMPARE) break;
    if (!kept.includes(d)) kept.push(d);
  }
  return kept;
}

/** Add or remove one driver, respecting the 2–4 limits. Returns the same array if not allowed. */
export function toggleDriver(selected: string[], code: string): string[] {
  if (selected.includes(code)) {
    return selected.length > MIN_COMPARE ? selected.filter((d) => d !== code) : selected;
  }
  return selected.length < MAX_COMPARE ? [...selected, code] : selected;
}

/**
 * Colour slot per driver. Colour follows the driver, not its position: removing a
 * driver frees its slot without repainting the others; a new driver takes the lowest free slot.
 */
export function assignSlots(prev: Record<string, number>, selected: string[]): Record<string, number> {
  const next: Record<string, number> = {};
  for (const d of selected) if (prev[d] !== undefined) next[d] = prev[d];
  const used = new Set(Object.values(next));
  for (const d of selected) {
    if (next[d] !== undefined) continue;
    let slot = 0;
    while (used.has(slot)) slot++;
    next[d] = slot;
    used.add(slot);
  }
  return next;
}
