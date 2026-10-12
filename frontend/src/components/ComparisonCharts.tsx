import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DriverComparison } from "../types/api";
import { EXCLUSION_LABELS, formatDelta, formatLapTime } from "../utils/format";
import { AXIS, GRID, axisProps, domainPadding, tooltipStyle } from "./Charts";

const SURFACE = "#161b21";

/** Contiguous lap ranges, e.g. [6,7,8,12] -> [[6,8],[12,12]] */
export function lapRanges(laps: number[]): [number, number][] {
  const out: [number, number][] = [];
  for (const n of [...laps].sort((a, b) => a - b)) {
    const last = out.at(-1);
    if (last && n === last[1] + 1) last[1] = n;
    else out.push([n, n]);
  }
  return out;
}

type Row = Record<string, number | null> & { lap: number };

/** Rows keyed by driver code (representative laps) and `${code}__x` (excluded laps). */
export function buildLapRows(data: DriverComparison, codes: string[]): Row[] {
  return data.laps.map((l) => {
    const row: Row = { lap: l.lap_number };
    for (const c of codes) {
      const p = l.drivers[c];
      const t = p?.lap_time_seconds ?? null;
      row[c] = p?.is_valid ? t : null;
      row[`${c}__x`] = p && !p.is_valid ? t : null;
    }
    return row;
  });
}

interface TipProps {
  active?: boolean;
  label?: number;
  data: DriverComparison;
  codes: string[];
  colors: Record<string, string>;
}

function LapTooltip({ active, label, data, codes, colors }: TipProps) {
  if (!active || label === undefined) return null;
  const lap = data.laps[label - 1];
  if (!lap) return null;
  const neutral = data.neutralised_laps.includes(label);
  return (
    <div className="chart-tip" style={tooltipStyle.contentStyle}>
      <strong>Lap {label}</strong>
      {neutral && <span className="muted small"> · SC/VSC/red flag</span>}
      {codes.map((c) => {
        const p = lap.drivers[c];
        let text: string;
        if (!p) text = "no lap (not reached)";
        else if (p.lap_time_seconds === null) text = "no time recorded";
        else
          text = `${formatLapTime(p.lap_time_seconds)}${
            p.is_valid ? "" : ` · excluded: ${EXCLUSION_LABELS[p.exclusion_reason ?? ""] ?? p.exclusion_reason}`
          }${p.compound ? ` · ${p.compound[0]}${p.tyre_life ? `${p.tyre_life}` : ""}` : ""}`;
        return (
          <div key={c}>
            <span className="swatch" style={{ background: colors[c] }} aria-hidden="true" />
            {c}: {text}
          </div>
        );
      })}
    </div>
  );
}

export function DriverLapChart({ data, codes, colors, showExcluded }: {
  data: DriverComparison;
  codes: string[];
  colors: Record<string, string>;
  showExcluded: boolean;
}) {
  const rows = buildLapRows(data, codes);
  const valid = rows.flatMap((r) => codes.map((c) => r[c])).filter((v): v is number => v !== null);
  if (valid.length === 0) return null;
  const [lo, hi] = domainPadding([Math.min(...valid), Math.max(...valid)], 1);
  return (
    <ResponsiveContainer width="100%" height={340}>
      <LineChart data={rows} margin={{ top: 10, right: 16, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="lap" type="number" domain={[1, data.total_laps]} {...axisProps}
          label={{ value: "Lap number", position: "insideBottom", offset: -12, fill: AXIS, fontSize: 12 }} />
        <YAxis domain={[lo, hi]} allowDataOverflow width={70} {...axisProps} tickFormatter={(v) => formatLapTime(v)}
          label={{ value: "Lap time", angle: -90, position: "insideLeft", fill: AXIS, fontSize: 12 }} />
        {lapRanges(data.neutralised_laps).map(([a, b]) => (
          <ReferenceArea key={a} x1={a - 0.5} x2={b + 0.5} fill="#ffffff" fillOpacity={0.05} stroke="none"
            label={{ value: "SC/VSC", position: "insideTop", fill: AXIS, fontSize: 11 }} />
        ))}
        <Tooltip content={<LapTooltip data={data} codes={codes} colors={colors} />} cursor={{ stroke: AXIS, strokeWidth: 1 }} />
        <Legend verticalAlign="top" height={28} wrapperStyle={{ color: AXIS, fontSize: 12 }} />
        {codes.map((c) => (
          <Line key={c} dataKey={c} name={c} stroke={colors[c]} strokeWidth={2} dot={false}
            activeDot={{ r: 4 }} connectNulls={false} isAnimationActive={false} />
        ))}
        {showExcluded &&
          codes.map((c) => (
            <Line key={`${c}__x`} dataKey={`${c}__x`} name={`${c} excluded`} stroke="none" legendType="none"
              dot={{ r: 3.5, fill: SURFACE, stroke: colors[c], strokeWidth: 1.5 }} activeDot={false}
              isAnimationActive={false} />
          ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function PaceDeltaChart({ data, codes, colors }: {
  data: DriverComparison;
  codes: string[];
  colors: Record<string, string>;
}) {
  const others = codes.filter((c) => c !== data.reference_driver);
  const rows = data.pace_delta.map((r) => ({ lap: r.lap_number, ...r.deltas }));
  const vals = rows.flatMap((r) => others.map((c) => (r as Record<string, number | null>)[c]))
    .filter((v): v is number => v !== null && v !== undefined);
  if (vals.length === 0) return null;
  const bound = Math.min(Math.max(Math.abs(Math.min(...vals)), Math.abs(Math.max(...vals)), 0.5), 6);
  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={rows} margin={{ top: 10, right: 16, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="lap" type="number" domain={[1, data.total_laps]} {...axisProps}
          label={{ value: "Lap number", position: "insideBottom", offset: -12, fill: AXIS, fontSize: 12 }} />
        <YAxis domain={[-Math.ceil(bound), Math.ceil(bound)]} allowDataOverflow width={60} {...axisProps}
          tickFormatter={(v) => `${v > 0 ? "+" : ""}${Number(v).toFixed(1)}`}
          label={{ value: `Δ vs ${data.reference_driver} (s)`, angle: -90, position: "insideLeft", fill: AXIS, fontSize: 12 }} />
        <ReferenceLine y={0} stroke={AXIS} strokeWidth={1}
          label={{ value: `${data.reference_driver} (reference)`, position: "insideTopRight", fill: AXIS, fontSize: 11 }} />
        <Tooltip {...tooltipStyle} labelFormatter={(l) => `Lap ${l}`}
          formatter={(v, name) => [v === null || v === undefined ? "not comparable" : `${formatDelta(Number(v))} (${Number(v) > 0 ? "slower" : "faster"})`, name]} />
        {others.length > 1 && <Legend verticalAlign="top" height={28} wrapperStyle={{ color: AXIS, fontSize: 12 }} />}
        {others.map((c) => (
          <Line key={c} dataKey={c} name={c} stroke={colors[c]} strokeWidth={2} dot={false}
            activeDot={{ r: 4 }} connectNulls={false} isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
