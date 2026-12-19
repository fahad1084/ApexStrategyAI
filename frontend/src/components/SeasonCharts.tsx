import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { SeasonReview, SeasonTrends } from "../types/api";
import { seriesColor, tokenColor } from "../utils/tokens";
import { anim, axisLabel, axisProps, ChartFrame, ChartLegend, cursor, GRID_TOKEN, TipBox } from "./Charts";

type TipPayload = readonly { name?: string | number; value?: unknown; color?: string; fill?: string; stroke?: string; dataKey?: unknown }[];

const COMPOUND_TOKEN: Record<string, string> = {
  SOFT: "--soft", MEDIUM: "--med", HARD: "--hard", INTERMEDIATE: "--inter", WET: "--wet",
};
const COMPOUND_NAME: Record<string, string> = {
  SOFT: "Soft", MEDIUM: "Medium", HARD: "Hard", INTERMEDIATE: "Intermediate", WET: "Wet",
};

/** Cumulative championship points by round for the top drivers. */
export function PointsRaceChart({ progression }: { progression: SeasonReview["progression"] }) {
  const { drivers, names, rounds } = progression;
  if (!rounds.length) return null;
  return (
    <ChartFrame
      label={`Cumulative points by round for ${drivers.join(", ")}`}
      legend={<ChartLegend items={drivers.map((d, i) => ({ label: `${d} · ${names[d] ?? d}`, color: seriesColor(i) }))} note="Race and sprint points" />}
    >
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={rounds} margin={{ top: 10, right: 12, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey="round" type="number" domain={[1, "dataMax"]} {...axisProps()} label={axisLabel("Round")} allowDecimals={false} />
          <YAxis width={48} {...axisProps()} label={axisLabel("Points", 1)} />
          <Tooltip
            cursor={cursor()}
            content={({ active, label, payload }) =>
              active && payload?.length ? (
                <TipBox title={`After round ${label}`} rows={[...(payload as TipPayload)]
                  .sort((a, b) => Number(b.value) - Number(a.value))
                  .map((p) => ({ key: String(p.name), color: p.stroke, text: `${p.name}: ${Number(p.value)} pts` }))} />
              ) : null
            }
          />
          {drivers.map((d, i) => (
            <Line key={d} dataKey={d} name={d} stroke={seriesColor(i)} strokeWidth={2} strokeLinejoin="round" dot={false}
              activeDot={{ r: 4 }} {...anim()} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Stacked bars: how many classified drivers made 1, 2 or 3+ stops in each race. */
export function StopsPerRaceChart({ races }: { races: SeasonTrends["races"] }) {
  const data = races.map((r) => ({ round: r.round ?? 0, race: r.event_name.replace(" Grand Prix", ""), ...r.stops }));
  const series: [string, string][] = [["1", "One stop"], ["2", "Two stops"], ["3+", "Three or more"]];
  return (
    <ChartFrame
      label="Number of pit stops made by classified drivers in each race"
      legend={<ChartLegend items={series.map(([, l], i) => ({ label: l, color: seriesColor(i), kind: "dot" as const }))} />}
    >
      <ResponsiveContainer width="100%" height={280}>
        <BarChart data={data} margin={{ top: 10, right: 12, bottom: 24, left: 8 }} barCategoryGap="20%">
          <CartesianGrid stroke={tokenColor(GRID_TOKEN)} vertical={false} />
          <XAxis dataKey="round" {...axisProps()} label={axisLabel("Round")} />
          <YAxis width={40} allowDecimals={false} {...axisProps()} label={axisLabel("Drivers", 1)} />
          <Tooltip
            cursor={{ fill: tokenColor("--sunk") }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const row = (payload[0] as unknown as { payload: { race: string; round: number } }).payload;
              return (
                <TipBox title={`R${row.round} · ${row.race}`} rows={(payload as TipPayload).map((p) => ({
                  key: String(p.dataKey), color: p.fill, text: `${p.name}: ${Number(p.value)}`,
                }))} />
              );
            }}
          />
          {series.map(([key, name], i) => (
            <Bar key={key} dataKey={key} name={name} stackId="stops" fill={seriesColor(i)}
              radius={i === series.length - 1 ? [4, 4, 0, 0] : undefined} {...anim(0)} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Horizontal bars: share of all laps run on each compound, in compound colours. */
export function TyreUsageChart({ usage }: { usage: SeasonTrends["tyre_usage"] }) {
  const data = usage.map((u) => ({ name: COMPOUND_NAME[u.compound] ?? u.compound, compound: u.compound, share: u.share * 100, laps: u.laps }));
  return (
    <div className="tyre-usage" role="img" aria-label={`Share of laps per compound: ${data.map((d) => `${d.name} ${d.share.toFixed(1)}%`).join(", ")}`}>
      {data.map((d) => (
        <div key={d.compound} className="tyre-usage-row">
          <span className="tyre-usage-label">{d.name}</span>
          <div className="tyre-usage-track">
            <i style={{ width: `${d.share}%`, background: `var(${COMPOUND_TOKEN[d.compound] ?? "--ink2"})` }} />
          </div>
          <span className="mono small">{d.share.toFixed(1)}%</span>
        </div>
      ))}
    </div>
  );
}
