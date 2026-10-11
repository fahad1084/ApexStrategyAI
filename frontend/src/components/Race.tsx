import type { ReactNode } from "react";
import type { Stint } from "../types/api";
import { COMPOUND_COLORS } from "../utils/format";

export function CompoundBadge({ compound }: { compound: string | null | undefined }) {
  if (!compound) return <span className="compound compound-unknown">Unknown</span>;
  return (
    <span className="compound" style={{ ["--c" as string]: COMPOUND_COLORS[compound] ?? "#888" }}>
      <span className="compound-dot" aria-hidden="true" />
      {compound.charAt(0) + compound.slice(1).toLowerCase()}
    </span>
  );
}

type BarStint = Pick<Stint, "stint_number" | "compound" | "start_lap" | "end_lap">;

/** Horizontal stint bar; segment width proportional to stint length. */
export function StintBar({ stints, totalLaps, label }: { stints: BarStint[]; totalLaps: number; label?: string }) {
  if (stints.length === 0) return <p className="muted">No stint information in the data.</p>;
  return (
    <figure className="stint-bar-wrap">
      {label && <figcaption className="muted small">{label}</figcaption>}
      <div className="stint-bar" role="img" aria-label={stints.map((s) => `${s.compound ?? "unknown"} laps ${s.start_lap}-${s.end_lap}`).join(", ")}>
        {stints.map((s) => {
          const laps = s.end_lap - s.start_lap + 1;
          return (
            <div
              key={s.stint_number}
              className="stint-seg"
              style={{
                width: `${(laps / totalLaps) * 100}%`,
                background: s.compound ? COMPOUND_COLORS[s.compound] : "#5b6570",
              }}
              title={`Stint ${s.stint_number}: ${s.compound ?? "unknown"}, laps ${s.start_lap}–${s.end_lap}`}
            >
              <span>{s.compound ? s.compound[0] : "?"}</span>
            </div>
          );
        })}
      </div>
      <div className="stint-axis small muted">
        <span>Lap 1</span>
        <span>Lap {totalLaps}</span>
      </div>
    </figure>
  );
}

export function MetricCard({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: ReactNode; tone?: "good" | "warn" }) {
  return (
    <div className={`metric-card ${tone ? `tone-${tone}` : ""}`}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {sub && <div className="metric-sub">{sub}</div>}
    </div>
  );
}
