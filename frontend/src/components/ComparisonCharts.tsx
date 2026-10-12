import {
  CartesianGrid,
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
import { EXCLUSION_LABELS, formatDelta, formatLapTime, formatLapTimeAxis } from "../utils/format";
import { tokenColor } from "../utils/tokens";
import { ChartFrame, ChartLegend, GRID_TOKEN, TipBox, anim, axisLabel, axisProps, cursor, domainPadding } from "./Charts";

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

function lapTip(data: DriverComparison, codes: string[], colors: Record<string, string>, label: number) {
  const lap = data.laps[label - 1];
  if (!lap) return null;
  const neutral = data.neutralised_laps.includes(label);
  return (
    <TipBox
      title={`Lap ${label}${neutral ? " · SC/VSC/red flag" : ""}`}
      rows={codes.map((c) => {
        const p = lap.drivers[c];
        let text: string;
        if (!p) text = "no lap (not reached)";
        else if (p.lap_time_seconds === null) text = "no time recorded";
        else
          text = `${formatLapTime(p.lap_time_seconds)}${
            p.is_valid ? "" : ` · excluded: ${EXCLUSION_LABELS[p.exclusion_reason ?? ""] ?? p.exclusion_reason}`
          }${p.compound ? ` · ${p.compound[0]}${p.tyre_life ? `${p.tyre_life}` : ""}` : ""}`;
        return { key: c, color: colors[c], text: `${c}: ${text}` };
      })}
    />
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
  const ink2 = tokenColor("--ink2");
  return (
    <ChartFrame
      label={`Lap times by lap for ${codes.join(", ")}`}
      legend={
        <ChartLegend
          items={[
            ...codes.map((c) => ({ label: c, color: colors[c] })),
            ...(showExcluded ? [{ label: "Excluded lap", color: ink2, kind: "hollow" as const }] : []),
          ]}
          note={data.neutralised_laps.length ? "Shaded: SC/VSC laps" : undefined}
        />
      }
    >
      <ResponsiveContainer width="100%" height={320}>
        <LineChart data={rows} margin={{ top: 10, right: 12, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey="lap" type="number" domain={[1, data.total_laps]} {...axisProps()} label={axisLabel("Lap")} />
          <YAxis domain={[lo, hi]} allowDataOverflow width={64} {...axisProps()} tickFormatter={formatLapTimeAxis}
            label={axisLabel("Lap time", 1)} />
          {lapRanges(data.neutralised_laps).map(([a, b]) => (
            <ReferenceArea key={a} x1={a - 0.5} x2={b + 0.5} fill={tokenColor("--band")} stroke="none"
              label={{ value: "SC/VSC", position: "insideTop", fill: ink2, fontSize: 11 }} />
          ))}
          <Tooltip cursor={cursor()}
            content={({ active, label }) => (active && label !== undefined ? lapTip(data, codes, colors, Number(label)) : null)} />
          {codes.map((c) => (
            <Line key={c} dataKey={c} name={c} stroke={colors[c]} strokeWidth={2} strokeLinejoin="round" dot={false}
              activeDot={{ r: 4 }} connectNulls={false} {...anim()} />
          ))}
          {showExcluded &&
            codes.map((c) => (
              <Line key={`${c}__x`} dataKey={`${c}__x`} name={`${c} excluded`} stroke="none" legendType="none"
                dot={{ r: 3.5, fill: tokenColor("--surface"), stroke: colors[c], strokeWidth: 1.5 }} activeDot={false} {...anim(300)} />
            ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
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
  const ink2 = tokenColor("--ink2");
  return (
    <ChartFrame
      label={`Lap-time difference to ${data.reference_driver} by lap`}
      legend={<ChartLegend items={others.map((c) => ({ label: c, color: colors[c] }))} note={`Above zero = slower than ${data.reference_driver}`} />}
    >
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={rows} margin={{ top: 10, right: 12, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey="lap" type="number" domain={[1, data.total_laps]} {...axisProps()} label={axisLabel("Lap")} />
          <YAxis domain={[-Math.ceil(bound), Math.ceil(bound)]} allowDataOverflow width={52} {...axisProps()}
            tickFormatter={(v) => `${v > 0 ? "+" : ""}${Number(v).toFixed(1)}`} label={axisLabel("Gap (s)", 1)} />
          <ReferenceLine y={0} stroke={ink2} strokeWidth={1.5}
            label={{ value: `${data.reference_driver} (reference)`, position: "insideTopRight", fill: ink2, fontSize: 11 }} />
          <Tooltip
            cursor={cursor()}
            content={({ active, label, payload }) =>
              active && payload?.length ? (
                <TipBox title={`Lap ${label}`} rows={payload.map((p) => {
                  const v = p.value as number | null | undefined;
                  return {
                    key: String(p.name), color: colors[String(p.name)],
                    text: `${p.name}: ${v === null || v === undefined ? "not comparable" : `${formatDelta(Number(v))} (${Number(v) > 0 ? "slower" : "faster"})`}`,
                  };
                })} />
              ) : null
            }
          />
          {others.map((c) => (
            <Line key={c} dataKey={c} name={c} stroke={colors[c]} strokeWidth={2} strokeLinejoin="round" dot={false}
              activeDot={{ r: 4 }} connectNulls={false} {...anim()} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
