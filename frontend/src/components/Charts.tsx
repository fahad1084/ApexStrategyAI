import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Lap, PlanResult, TestPredictions, TrainingHistory } from "../types/api";
import { formatLapTime, formatLapTimeAxis } from "../utils/format";
import { prefersReducedMotion, seriesColor, tokenColor } from "../utils/tokens";

/* Shared chart styling (docs/ui-handoff §4 "Charts"). All colours come from tokens. */

export const AXIS_TOKEN = "--ink2";
export const GRID_TOKEN = "--line";

export function axisProps() {
  const ink2 = tokenColor(AXIS_TOKEN);
  return {
    stroke: tokenColor(GRID_TOKEN),
    tick: { fill: ink2, fontSize: 11, fontFamily: "var(--mono)" },
    tickLine: false,
    axisLine: false,
  } as const;
}

export function axisLabel(value: string, angle = 0) {
  return angle
    ? { value, angle: -90, position: "insideLeft" as const, fill: tokenColor(AXIS_TOKEN), fontSize: 11 }
    : { value, position: "insideBottom" as const, offset: -12, fill: tokenColor(AXIS_TOKEN), fontSize: 11 };
}

/** Animation props: Recharts draws lines in and fades dots on mount and when data changes; off with reduced motion. */
export function anim(delay = 150) {
  const on = !prefersReducedMotion();
  return { isAnimationActive: on, animationDuration: 1000, animationBegin: delay, animationEasing: "ease-out" as const };
}

export function domainPadding([min, max]: [number, number], pad = 0.5): [number, number] {
  return [Math.floor((min - pad) * 2) / 2, Math.ceil((max + pad) * 2) / 2];
}

export const cursor = () => ({ stroke: tokenColor(AXIS_TOKEN), strokeWidth: 1 });

/** Chart frame: legend row above, accessible label on the plot. */
export function ChartFrame({ label, legend, children }: { label: string; legend?: ReactNode; children: ReactNode }) {
  return (
    <div className="chart">
      {legend}
      <div role="img" aria-label={label}>
        {children}
      </div>
    </div>
  );
}

export interface LegendItem {
  label: string;
  color: string;
  kind?: "line" | "dash" | "dot" | "hollow";
}

/** Legend row of line or dot swatches with labels; series identity never relies on colour alone. */
export function ChartLegend({ items, note }: { items: LegendItem[]; note?: ReactNode }) {
  return (
    <div className="leg">
      {items.map((it) => (
        <span key={it.label}>
          {it.kind === "dot" || it.kind === "hollow" ? (
            <svg width="12" height="12" aria-hidden="true">
              <circle cx="6" cy="6" r="4" stroke={it.color} strokeWidth="2" fill={it.kind === "hollow" ? tokenColor("--surface") : it.color} />
            </svg>
          ) : (
            <svg width="26" height="8" aria-hidden="true">
              <line x1="0" y1="4" x2="26" y2="4" stroke={it.color} strokeWidth="2.5" strokeDasharray={it.kind === "dash" ? "5 4" : undefined} />
            </svg>
          )}
          {it.label}
        </span>
      ))}
      {note && <span className="muted">{note}</span>}
    </div>
  );
}

/** Tooltip box (ink background, mono). */
export function TipBox({ title, rows }: { title: ReactNode; rows: { key: string; color?: string; text: ReactNode }[] }) {
  return (
    <div className="chart-tip">
      <b>{title}</b>
      {rows.map((r) => (
        <div key={r.key}>
          {r.color && <span className="swatch" style={{ background: r.color }} aria-hidden="true" />}
          {r.text}
        </div>
      ))}
    </div>
  );
}

type TipPayload = readonly { name?: string | number; value?: unknown; color?: string; stroke?: string; payload?: Record<string, unknown> }[];

/** Lap time vs lap number for one driver. Excluded laps are hollow markers; gaps mark pit and missing laps. */
export function LapTimeChart({ laps, pitLaps }: { laps: Lap[]; pitLaps: number[] }) {
  const data = laps
    .filter((l) => l.lap_time_seconds !== null)
    .map((l) => ({
      lap: l.lap_number,
      valid: l.is_valid ? l.lap_time_seconds : null,
      excluded: l.is_valid ? null : l.lap_time_seconds,
      reason: l.exclusion_reason,
      compound: l.compound,
    }));
  const valid = data.map((d) => d.valid).filter((v): v is number => v !== null);
  if (valid.length === 0) return null;
  const [lo, hi] = domainPadding([Math.min(...valid), Math.max(...valid)], 1);
  const c1 = seriesColor(0);
  const ink2 = tokenColor("--ink2");
  return (
    <ChartFrame
      label="Lap time by lap for the selected driver"
      legend={
        <ChartLegend
          items={[{ label: "Representative lap", color: c1 }, { label: "Excluded lap", color: ink2, kind: "hollow" }]}
          note="Gaps: pit and missing laps"
        />
      }
    >
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={data} margin={{ top: 10, right: 12, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey="lap" type="number" domain={[1, "dataMax"]} {...axisProps()} label={axisLabel("Lap")} />
          <YAxis domain={[lo, hi]} allowDataOverflow width={64} {...axisProps()} tickFormatter={formatLapTimeAxis}
            label={axisLabel("Lap time", 1)} />
          <Tooltip
            cursor={cursor()}
            content={({ active, label, payload }) => {
              if (!active || !payload?.length) return null;
              const p = (payload as TipPayload)[0]?.payload as { valid: number | null; excluded: number | null; reason: string | null; compound: string | null };
              const t = p.valid ?? p.excluded;
              return (
                <TipBox title={`Lap ${label}`} rows={[{
                  key: "t",
                  text: `${formatLapTime(t)}${p.valid === null && p.reason ? ` · excluded (${p.reason.replaceAll("_", " ")})` : ""}${p.compound ? ` · ${p.compound}` : ""}`,
                }]} />
              );
            }}
          />
          {pitLaps.map((p) => (
            <ReferenceLine key={p} x={p} stroke={ink2} strokeWidth={1} strokeDasharray="2 3"
              label={{ value: "pit", position: "top", fill: ink2, fontSize: 11 }} />
          ))}
          <Line dataKey="valid" name="Representative lap" stroke={c1} strokeWidth={2} strokeLinejoin="round" dot={false}
            activeDot={{ r: 4 }} connectNulls={false} {...anim()} />
          <Line dataKey="excluded" name="Excluded lap" stroke="none" legendType="none" {...anim(300)}
            dot={{ r: 3.5, fill: tokenColor("--surface"), stroke: ink2, strokeWidth: 1.5 }} activeDot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Simulated lap-by-lap times for the best candidate of each plan (plan colours --c1…--c4). */
export function StrategyLapChart({ plans, colorOf }: { plans: PlanResult[]; colorOf?: (index: number) => string }) {
  if (plans.length === 0) return null;
  const color = colorOf ?? ((i: number) => seriesColor(i));
  const first = plans[0].first_simulated_lap;
  const n = plans[0].lap_times_seconds.length;
  const data = Array.from({ length: n }, (_, i) => {
    const row: Record<string, number> = { lap: first + i };
    plans.forEach((p) => (row[p.name] = p.lap_times_seconds[i]));
    return row;
  });
  const all = plans.flatMap((p) => p.lap_times_seconds);
  const [lo, hi] = domainPadding([Math.min(...all), Math.max(...all)], 0.3);
  return (
    <ChartFrame
      label="Simulated lap times per plan"
      legend={<ChartLegend items={plans.map((p, i) => ({ label: p.name, color: color(i) }))} note="Lines mark each plan's pit laps" />}
    >
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={data} margin={{ top: 10, right: 12, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey="lap" type="number" domain={["dataMin", "dataMax"]} {...axisProps()} label={axisLabel("Lap")} />
          <YAxis domain={[lo, hi]} width={64} {...axisProps()} tickFormatter={formatLapTimeAxis} label={axisLabel("Lap time", 1)} />
          <Tooltip
            cursor={cursor()}
            content={({ active, label, payload }) =>
              active && payload?.length ? (
                <TipBox title={`Lap ${label}`} rows={(payload as TipPayload).map((p, i) => ({
                  key: String(p.name), color: p.stroke ?? p.color ?? color(i), text: `${p.name}: ${formatLapTime(Number(p.value))}`,
                }))} />
              ) : null
            }
          />
          {plans.flatMap((p, i) =>
            p.pit_laps.map((lap) => (
              <ReferenceLine key={`${p.name}-${lap}`} x={lap} stroke={color(i)} strokeOpacity={0.6} strokeDasharray="2 3" />
            )),
          )}
          {plans.map((p, i) => (
            <Line key={p.name} dataKey={p.name} stroke={color(i)} strokeWidth={2} strokeLinejoin="round" dot={false}
              activeDot={{ r: 4 }} {...anim()} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function LossChart({ history }: { history: TrainingHistory }) {
  const c1 = seriesColor(0);
  const c2 = seriesColor(1);
  return (
    <ChartFrame
      label="Training and validation loss by epoch"
      legend={<ChartLegend items={[{ label: "Training loss", color: c1 }, { label: "Validation loss", color: c2 }]} />}
    >
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={history.epochs} margin={{ top: 10, right: 12, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey="epoch" {...axisProps()} label={axisLabel("Epoch")} />
          <YAxis width={52} {...axisProps()} tickFormatter={(v) => Number(v).toFixed(2)} label={axisLabel("Loss", 1)} />
          <Tooltip
            cursor={cursor()}
            content={({ active, label, payload }) =>
              active && payload?.length ? (
                <TipBox title={`Epoch ${label}`} rows={(payload as TipPayload).map((p) => ({
                  key: String(p.name), color: p.stroke, text: `${p.name}: ${Number(p.value).toFixed(4)}`,
                }))} />
              ) : null
            }
          />
          <Line dataKey="loss" name="Training loss" stroke={c1} strokeWidth={2} strokeLinejoin="round" dot={false} {...anim()} />
          <Line dataKey="val_loss" name="Validation loss" stroke={c2} strokeWidth={2} strokeLinejoin="round" dot={false} {...anim()} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Test-split predictions: hollow --pred dots against the perfect-prediction line. */
export function ActualVsPredictedChart({ preds }: { preds: TestPredictions }) {
  const data = preds.rows.map((r) => ({ actual: r.actual, predicted: r.gru, label: `${r.driver_code} L${r.lap_number} · ${r.event_id.replace(" (Race)", "")}` }));
  const vals = data.flatMap((d) => [d.actual, d.predicted]);
  const [lo, hi] = domainPadding([Math.min(...vals), Math.max(...vals)], 1);
  const pred = tokenColor("--pred");
  const ink2 = tokenColor("--ink2");
  return (
    <ChartFrame
      label="Predicted versus actual lap times on the test races"
      legend={<ChartLegend items={[{ label: "One test lap", color: pred, kind: "hollow" }, { label: "Perfect prediction", color: ink2 }]} />}
    >
      <ResponsiveContainer width="100%" height={320}>
        <ScatterChart margin={{ top: 10, right: 12, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} />
          <XAxis type="number" dataKey="actual" name="Actual" domain={[lo, hi]} {...axisProps()} tickFormatter={formatLapTimeAxis}
            label={axisLabel("Actual lap time")} />
          <YAxis type="number" dataKey="predicted" name="Predicted" domain={[lo, hi]} width={64} {...axisProps()}
            tickFormatter={formatLapTimeAxis} label={axisLabel("Predicted lap time", 1)} />
          <ReferenceLine segment={[{ x: lo, y: lo }, { x: hi, y: hi }]} stroke={ink2} strokeWidth={1.5} />
          <Tooltip
            cursor={cursor()}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = (payload as TipPayload)[0]?.payload as { actual: number; predicted: number; label: string };
              return (
                <TipBox title={p.label} rows={[
                  { key: "a", text: `Actual ${formatLapTime(p.actual)}` },
                  { key: "p", text: `Predicted ${formatLapTime(p.predicted)}` },
                ]} />
              );
            }}
          />
          <Scatter data={data} fill={tokenColor("--surface")} stroke={pred} strokeWidth={1.2} {...anim(300)} />
        </ScatterChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Grouped bars of an error metric. `series` lists [dataKey, label]; colours follow --c1…--c4. */
export function ErrorBarChart({ data, xKey, series, height = 280, label }: {
  data: Record<string, string | number>[];
  xKey: string;
  series: [string, string][];
  height?: number;
  label: string;
}) {
  return (
    <ChartFrame label={label} legend={<ChartLegend items={series.map(([, l], i) => ({ label: l, color: seriesColor(i), kind: "dot" as const }))} />}>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} margin={{ top: 10, right: 12, bottom: 40, left: 8 }} barGap={2} barCategoryGap="25%">
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey={xKey} {...axisProps()} interval={0} angle={-20} textAnchor="end" height={56} />
          <YAxis width={52} {...axisProps()} tickFormatter={(v) => Number(v).toFixed(2)} label={axisLabel("Error (s)", 1)} />
          <Tooltip
            cursor={{ fill: tokenColor("--sunk") }}
            content={({ active, label: l, payload }) =>
              active && payload?.length ? (
                <TipBox title={String(l)} rows={(payload as TipPayload).map((p, i) => ({
                  key: String(p.name), color: seriesColor(i), text: `${p.name}: ${Number(p.value).toFixed(3)} s`,
                }))} />
              ) : null
            }
          />
          {series.map(([key, name], i) => (
            <Bar key={key} dataKey={key} name={name} fill={seriesColor(i)} radius={[4, 4, 0, 0]} {...anim(0)} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
