import { useMemo, type ReactNode } from "react";

export type Outline = [number, number][];

const PAD = 0.06; // margin around the outline, in unit-box coordinates

/** Cumulative distance along a closed outline, normalised to 0..1 (the last point joins the first). */
export function outlineLengths(outline: Outline): number[] {
  const cum = [0];
  for (let i = 1; i <= outline.length; i++) {
    const [x0, y0] = outline[i - 1];
    const [x1, y1] = outline[i % outline.length];
    cum.push(cum[i - 1] + Math.hypot(x1 - x0, y1 - y0));
  }
  const total = cum[cum.length - 1] || 1;
  return cum.map((d) => d / total);
}

/** Point at a fraction of the lap (0 = first outline point, wraps around). */
export function pointAlong(outline: Outline, lengths: number[], fraction: number): { x: number; y: number } {
  const f = ((fraction % 1) + 1) % 1;
  let i = 1;
  while (i < lengths.length - 1 && lengths[i] < f) i++;
  const t = (f - lengths[i - 1]) / (lengths[i] - lengths[i - 1] || 1);
  const [x0, y0] = outline[i - 1];
  const [x1, y1] = outline[i % outline.length];
  return { x: x0 + (x1 - x0) * t, y: y0 + (y1 - y0) * t };
}

/** SVG drawing of a real circuit outline. Children are drawn on top in the same coordinate space. */
export function TrackOutline({ outline, label, className, children, startLine = true }: {
  outline: Outline;
  label: string;
  className?: string;
  children?: ReactNode;
  startLine?: boolean;
}) {
  const box = useMemo(() => {
    const xs = outline.map((p) => p[0]);
    const ys = outline.map((p) => p[1]);
    return { w: Math.max(...xs) + 2 * PAD, h: Math.max(...ys) + 2 * PAD };
  }, [outline]);
  const d = useMemo(() => `M${outline.map(([x, y]) => `${(x + PAD).toFixed(4)},${(y + PAD).toFixed(4)}`).join("L")}Z`, [outline]);
  const [sx, sy] = outline[0];

  return (
    <svg className={`track-map${className ? ` ${className}` : ""}`} viewBox={`0 0 ${box.w} ${box.h}`} role="img" aria-label={label}>
      <path d={d} className="track-map-line" />
      {startLine && <circle cx={sx + PAD} cy={sy + PAD} r={0.018} className="track-map-start" />}
      <g transform={`translate(${PAD} ${PAD})`}>{children}</g>
    </svg>
  );
}
