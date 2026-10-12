import type { ReactNode } from "react";
import type { Stint } from "../types/api";

/* ── Card & data provenance ─────────────────────────────────────────── */

export type Provenance = "actual" | "predicted" | "simulated";

const BADGE: Record<Provenance, { cls: string; text: string }> = {
  actual: { cls: "act", text: "Actual" },
  predicted: { cls: "prd", text: "Predicted" },
  simulated: { cls: "sim", text: "Simulated" },
};

/** Marks where the numbers in a panel come from. Shape and text, not just colour. */
export function ProvenanceBadge({ kind }: { kind: Provenance }) {
  const b = BADGE[kind];
  return (
    <span className={`badge ${b.cls}`} title={`${b.text} data`}>
      {b.text}
    </span>
  );
}

/** Card with a header row: h2 (gold underline) on the left, provenance badge(s) and actions on the right. */
export function Card({
  title,
  provenance,
  actions,
  children,
  className,
  label,
}: {
  title?: ReactNode;
  provenance?: Provenance | Provenance[];
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  label?: string;
}) {
  const kinds = provenance === undefined ? [] : Array.isArray(provenance) ? provenance : [provenance];
  return (
    <section className={`card${className ? ` ${className}` : ""}`} aria-label={label}>
      {(title || kinds.length > 0 || actions) && (
        <div className="chead">
          {title ? <h2>{title}</h2> : <span />}
          {(kinds.length > 0 || actions) && (
            <span className="badges">
              {kinds.map((k) => (
                <ProvenanceBadge key={k} kind={k} />
              ))}
              {actions}
            </span>
          )}
        </div>
      )}
      {children}
    </section>
  );
}

/** Stat strip: a grid of label/value cells sharing 1px separators. */
export function StatStrip({ items, columns }: {
  items: { label: string; value: ReactNode; sub?: ReactNode; tone?: "pred" | "good" | "bad" }[];
  /** Fixed column count (otherwise cells auto-fit at 140px). */
  columns?: number;
}) {
  return (
    <div className="stats" style={columns ? { gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` } : undefined}>
      {items.map((it) => (
        <div key={it.label}>
          <span className="lbl">{it.label}</span>
          <b className={it.tone}>{it.value}</b>
          {it.sub && <small>{it.sub}</small>}
        </div>
      ))}
    </div>
  );
}

/* ── Tyres & stints ─────────────────────────────────────────────────── */

const LETTER: Record<string, string> = { SOFT: "S", MEDIUM: "M", HARD: "H", INTERMEDIATE: "I", WET: "W" };
const NAME: Record<string, string> = { SOFT: "Soft", MEDIUM: "Medium", HARD: "Hard", INTERMEDIATE: "Intermediate", WET: "Wet" };

export function compoundLetter(compound: string | null | undefined): string {
  return compound ? (LETTER[compound] ?? "?") : "?";
}

/** 22px tyre ring in the compound colour with its letter. */
export function TyreChip({ compound }: { compound: string | null | undefined }) {
  const letter = compoundLetter(compound);
  const name = compound ? (NAME[compound] ?? compound) : "Unknown compound";
  return (
    <span className={`tyre ${letter === "?" ? "U" : letter}`} title={name} aria-label={name} role="img">
      {letter}
    </span>
  );
}

/** Tyre chip plus the compound name (explicit "Unknown" when missing). */
export function CompoundBadge({ compound }: { compound: string | null | undefined }) {
  return (
    <span className="tyre-label">
      <TyreChip compound={compound} />
      {compound ? (NAME[compound] ?? compound) : <span className="muted">Unknown</span>}
    </span>
  );
}

type BarStint = Pick<Stint, "stint_number" | "compound" | "start_lap" | "end_lap">;

/** Five evenly spaced lap labels under a stint bar: Lap 1, ¼, ½, ¾, last lap. */
export function LapAxis({ totalLaps }: { totalLaps: number }) {
  const q = (f: number) => Math.max(1, Math.round(totalLaps * f));
  return (
    <div className="axis" aria-hidden="true">
      <span>Lap 1</span>
      <span>{q(0.25)}</span>
      <span>{q(0.5)}</span>
      <span>{q(0.75)}</span>
      <span>{totalLaps}</span>
    </div>
  );
}

/** Horizontal stint bar; segment width proportional to stint length. Missing compounds are hatched and labelled "?". */
export function StintBar({ stints, totalLaps, label, axis = true }: {
  stints: BarStint[];
  totalLaps: number;
  label?: string;
  axis?: boolean;
}) {
  if (stints.length === 0) return <p className="muted">No stint information in the data.</p>;
  return (
    <figure className="stint-fig" style={{ margin: 0 }}>
      {label && <figcaption className="lbl" style={{ marginBottom: 4 }}>{label}</figcaption>}
      <div
        className="sbar"
        role="img"
        aria-label={stints.map((s) => `${s.compound ?? "unknown"} laps ${s.start_lap}-${s.end_lap}`).join(", ")}
      >
        {stints.map((s) => {
          const laps = s.end_lap - s.start_lap + 1;
          const letter = compoundLetter(s.compound);
          return (
            <div
              key={s.stint_number}
              className={`stint-seg ${letter === "?" ? "U" : letter}`}
              style={{ width: `${(laps / totalLaps) * 100}%` }}
              title={`Stint ${s.stint_number}: ${s.compound ? NAME[s.compound] ?? s.compound : "compound unknown"}, laps ${s.start_lap}–${s.end_lap}`}
            >
              {letter} {laps}
            </div>
          );
        })}
      </div>
      {axis && <LapAxis totalLaps={totalLaps} />}
    </figure>
  );
}

/** Several stint bars stacked on one shared lap axis (drivers or plans). */
export function StintTimeline({ rows, totalLaps }: {
  rows: { key: string; label: ReactNode; color?: string; stints: BarStint[]; note?: string }[];
  totalLaps: number;
}) {
  return (
    <div className="tl">
      {rows.map((r) => (
        <div key={r.key} style={{ display: "contents" }}>
          <span className="tl-label" style={r.color ? { color: r.color } : undefined} title={r.note}>
            {r.label}
          </span>
          {r.stints.length ? (
            <StintBar stints={r.stints} totalLaps={totalLaps} axis={false} />
          ) : (
            <span className="muted small">No stint data</span>
          )}
        </div>
      ))}
      <span />
      <LapAxis totalLaps={totalLaps} />
    </div>
  );
}

/** Legacy metric card (kept until every screen uses StatStrip). */
export function MetricCard({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: ReactNode; tone?: "good" | "warn" }) {
  return (
    <div className={`metric-card ${tone ? `tone-${tone}` : ""}`}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {sub && <div className="metric-sub">{sub}</div>}
    </div>
  );
}
