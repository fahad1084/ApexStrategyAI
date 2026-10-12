import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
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
import { formatLapTime } from "../utils/format";

// Categorical slots validated (dataviz validator) against the dark surface #161b21:
// blue, orange, aqua — all checks pass. Fixed order; colour follows the entity.
export const SERIES = ["#3987e5", "#d95926", "#199e70", "#c98500"];
export const GRID = "#2a323b";
export const AXIS = "#9aa5b1";
export const MUTED_MARK = "#6b7682";

export const axisProps = { stroke: GRID, tick: { fill: AXIS, fontSize: 12 }, tickLine: false } as const;
export const tooltipStyle = {
  contentStyle: { background: "#1d242c", border: "1px solid #33404c", borderRadius: 8, color: "#e8ecef" },
  labelStyle: { color: "#e8ecef" },
  itemStyle: { color: "#e8ecef" },
};

export function domainPadding([min, max]: [number, number], pad = 0.5): [number, number] {
  return [Math.floor((min - pad) * 2) / 2, Math.ceil((max + pad) * 2) / 2];
}

/** Lap time vs lap number for one driver. Excluded laps are shown as muted points. */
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
  // Y-range fitted to representative laps; slower excluded laps are clipped at the top.
  const [lo, hi] = domainPadding([Math.min(...valid), Math.max(...valid)], 1);
  return (
    <ResponsiveContainer width="100%" height={320}>
      <LineChart data={data} margin={{ top: 10, right: 16, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="lap" type="number" domain={[1, "dataMax"]} {...axisProps}
          label={{ value: "Lap number", position: "insideBottom", offset: -12, fill: AXIS, fontSize: 12 }} />
        <YAxis domain={[lo, hi]} allowDataOverflow width={70} {...axisProps} tickFormatter={(v) => formatLapTime(v)}
          label={{ value: "Lap time", angle: -90, position: "insideLeft", fill: AXIS, fontSize: 12 }} />
        <Tooltip {...tooltipStyle}
          labelFormatter={(l) => `Lap ${l}`}
          formatter={(v, name, item) => {
            const p = item.payload as { reason: string | null; compound: string | null };
            const extra = name === "Excluded lap" && p.reason ? ` (${p.reason.replaceAll("_", " ")})` : "";
            return [`${formatLapTime(Number(v))} s${extra}`, name];
          }} />
        <Legend verticalAlign="top" height={28} wrapperStyle={{ color: AXIS, fontSize: 12 }} />
        {pitLaps.map((p) => (
          <ReferenceLine key={p} x={p} stroke={MUTED_MARK} strokeWidth={1}
            label={{ value: "pit", position: "top", fill: AXIS, fontSize: 11 }} />
        ))}
        <Line dataKey="valid" name="Representative lap" stroke={SERIES[0]} strokeWidth={2}
          dot={false} activeDot={{ r: 5 }} connectNulls={false} isAnimationActive={false} />
        <Line dataKey="excluded" name="Excluded lap" stroke="none" legendType="circle" isAnimationActive={false}
          dot={{ r: 4, fill: MUTED_MARK, stroke: "#161b21", strokeWidth: 2 }} activeDot={{ r: 5 }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

/** Simulated lap-by-lap times for the best candidate of each plan. */
export function StrategyLapChart({ plans }: { plans: PlanResult[] }) {
  if (plans.length === 0) return null;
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
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data} margin={{ top: 10, right: 16, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="lap" type="number" domain={["dataMin", "dataMax"]} {...axisProps}
          label={{ value: "Lap number", position: "insideBottom", offset: -12, fill: AXIS, fontSize: 12 }} />
        <YAxis domain={[lo, hi]} width={70} {...axisProps} tickFormatter={(v) => formatLapTime(v)}
          label={{ value: "Simulated lap time", angle: -90, position: "insideLeft", fill: AXIS, fontSize: 12 }} />
        <Tooltip {...tooltipStyle} labelFormatter={(l) => `Lap ${l}`}
          formatter={(v, name) => [`${formatLapTime(Number(v))} s`, name]} />
        {plans.length > 1 && <Legend verticalAlign="top" height={28} wrapperStyle={{ color: AXIS, fontSize: 12 }} />}
        {plans.flatMap((p, i) =>
          p.pit_laps.map((lap) => (
            <ReferenceLine key={`${p.name}-${lap}`} x={lap} stroke={SERIES[i % SERIES.length]} strokeOpacity={0.5} />
          )),
        )}
        {plans.map((p, i) => (
          <Line key={p.name} dataKey={p.name} stroke={SERIES[i % SERIES.length]} strokeWidth={2}
            dot={false} activeDot={{ r: 5 }} isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function LossChart({ history }: { history: TrainingHistory }) {
  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={history.epochs} margin={{ top: 10, right: 16, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="epoch" {...axisProps}
          label={{ value: "Epoch", position: "insideBottom", offset: -12, fill: AXIS, fontSize: 12 }} />
        <YAxis width={56} {...axisProps} tickFormatter={(v) => Number(v).toFixed(2)}
          label={{ value: "Loss", angle: -90, position: "insideLeft", fill: AXIS, fontSize: 12 }} />
        <Tooltip {...tooltipStyle} labelFormatter={(l) => `Epoch ${l}`}
          formatter={(v, name) => [Number(v).toFixed(4), name]} />
        <Legend verticalAlign="top" height={28} wrapperStyle={{ color: AXIS, fontSize: 12 }} />
        <Line dataKey="loss" name="Training loss" stroke={SERIES[0]} strokeWidth={2} dot={false} isAnimationActive={false} />
        <Line dataKey="val_loss" name="Validation loss" stroke={SERIES[1]} strokeWidth={2} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function ActualVsPredictedChart({ preds }: { preds: TestPredictions }) {
  const data = preds.rows.map((r) => ({ actual: r.actual, predicted: r.gru, label: `${r.driver_code} L${r.lap_number} · ${r.event_id}` }));
  const vals = data.flatMap((d) => [d.actual, d.predicted]);
  const [lo, hi] = domainPadding([Math.min(...vals), Math.max(...vals)], 1);
  return (
    <ResponsiveContainer width="100%" height={340}>
      <ScatterChart margin={{ top: 10, right: 16, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} />
        <XAxis type="number" dataKey="actual" name="Actual" domain={[lo, hi]} {...axisProps} tickFormatter={(v) => formatLapTime(v)}
          label={{ value: "Actual lap time", position: "insideBottom", offset: -12, fill: AXIS, fontSize: 12 }} />
        <YAxis type="number" dataKey="predicted" name="Predicted" domain={[lo, hi]} width={70} {...axisProps} tickFormatter={(v) => formatLapTime(v)}
          label={{ value: "GRU predicted", angle: -90, position: "insideLeft", fill: AXIS, fontSize: 12 }} />
        <ReferenceLine segment={[{ x: lo, y: lo }, { x: hi, y: hi }]} stroke={AXIS} strokeWidth={1}
          label={{ value: "perfect prediction", position: "insideTopLeft", fill: AXIS, fontSize: 11 }} />
        <Tooltip {...tooltipStyle} cursor={{ stroke: GRID }}
          formatter={(v, name) => [`${formatLapTime(Number(v))} s`, name]}
          labelFormatter={() => ""} />
        <Scatter data={data} fill={SERIES[0]} fillOpacity={0.55} isAnimationActive={false} />
      </ScatterChart>
    </ResponsiveContainer>
  );
}

/** Grouped bars of an error metric. `series` lists [dataKey, label]. */
export function ErrorBarChart({ data, xKey, series, height = 280 }: {
  data: Record<string, string | number>[];
  xKey: string;
  series: [string, string][];
  height?: number;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 10, right: 16, bottom: 40, left: 8 }} barGap={2} barCategoryGap="25%">
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey={xKey} {...axisProps} interval={0} angle={-12} textAnchor="end" height={50} />
        <YAxis width={56} {...axisProps} tickFormatter={(v) => `${Number(v).toFixed(2)}`}
          label={{ value: "Error (s)", angle: -90, position: "insideLeft", fill: AXIS, fontSize: 12 }} />
        <Tooltip {...tooltipStyle} cursor={{ fill: "rgba(255,255,255,0.04)" }}
          formatter={(v, name) => [`${Number(v).toFixed(3)} s`, name]} />
        {series.length > 1 && <Legend verticalAlign="top" height={28} wrapperStyle={{ color: AXIS, fontSize: 12 }} />}
        {series.map(([key, label], i) => (
          <Bar key={key} dataKey={key} name={label} fill={SERIES[i % SERIES.length]} radius={[4, 4, 0, 0]} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
