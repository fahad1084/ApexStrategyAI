/**
 * Read design tokens at runtime. SVG presentation attributes (which Recharts uses for
 * stroke/fill) cannot resolve `var(--x)`, so charts read the computed token value here.
 * Values come only from src/styles/tokens.css — no colours are defined in components.
 */
const cache = new Map<string, string>();

export function tokenColor(name: string): string {
  const key = name.startsWith("--") ? name : `--${name}`;
  const hit = cache.get(key);
  if (hit) return hit;
  let value = "";
  try {
    value = getComputedStyle(document.documentElement).getPropertyValue(key).trim();
  } catch {
    value = "";
  }
  if (value) cache.set(key, value);
  return value || "currentColor";
}

export const SERIES_TOKENS = ["--c1", "--c2", "--c3", "--c4"] as const;

/** Series colour by slot (drivers, plans), fixed order. */
export function seriesColor(slot: number): string {
  return tokenColor(SERIES_TOKENS[slot % SERIES_TOKENS.length]);
}

export const COMPOUND_TOKENS: Record<string, string> = {
  SOFT: "--soft",
  MEDIUM: "--med",
  HARD: "--hard",
  INTERMEDIATE: "--inter",
  WET: "--wet",
};

export function prefersReducedMotion(): boolean {
  try {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch {
    return false;
  }
}
