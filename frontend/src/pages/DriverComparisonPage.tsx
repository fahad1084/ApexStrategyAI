import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { seriesColor } from "../utils/tokens";
import { DriverLapChart, PaceDeltaChart } from "../components/ComparisonCharts";
import { Card, CompoundBadge, StintTimeline } from "../components/Race";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import { EXCLUSION_LABELS, formatDelta, formatLapTime, formatSeconds } from "../utils/format";
import { MAX_COMPARE, MIN_COMPARE, assignSlots, reconcileSelection, toggleDriver } from "../utils/driverSelection";

export function DriverComparisonPage() {
  const race = useRaceSelection();
  const { season, event, session } = race.selection;
  const [params, setParams] = useSearchParams();
  const available = useMemo(() => race.drivers.map((d) => d.driver_code), [race.drivers]);

  const [selected, setSelected] = useState<string[]>(() => (params.get("drivers") ?? "").split(",").filter(Boolean));
  const [slots, setSlots] = useState<Record<string, number>>({});
  const [reference, setReference] = useState<string | null>(params.get("reference"));
  const [showExcluded, setShowExcluded] = useState(true);

  // Drop drivers not in the newly selected session; top up to two.
  useEffect(() => {
    if (available.length) setSelected((s) => reconcileSelection(s, available));
  }, [available]);
  useEffect(() => setSlots((p) => assignSlots(p, selected)), [selected]);

  const ref = reference && selected.includes(reference) ? reference : (selected[0] ?? null);
  useEffect(() => {
    if (selected.length) setParams({ drivers: selected.join(","), ...(ref ? { reference: ref } : {}) }, { replace: true });
  }, [selected, ref, setParams]);

  const ready = season !== null && !!event && !!session && selected.length >= MIN_COMPARE && !!ref;
  const cmp = useApi(
    (s) => api.compareDrivers(season!, event!, session!, selected, ref!, s),
    [season, event, session, selected.join(","), ref],
    ready,
  );
  const colors = useMemo(
    () => Object.fromEntries(selected.map((d) => [d, seriesColor(slots[d] ?? 0)])),
    [selected, slots],
  );
  // While a new request runs, keep showing the previous result for drivers still selected
  // (adding/removing a driver does not blank the page) — but never data from another race.
  const sameRace = cmp.data && cmp.data.season === season && cmp.data.event_name === event && cmp.data.session_name === session;
  const codes = sameRace ? selected.filter((d) => cmp.data!.drivers.some((x) => x.driver_code === d)) : [];
  const data = sameRace && codes.length >= MIN_COMPARE ? cmp.data : null;
  const shownDrivers = data ? data.drivers.filter((d) => codes.includes(d.driver_code)) : [];

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Driver comparison</h1>
          <p className="lead">
            Compare 2–4 drivers in one session: lap-time progression, race-pace statistics, tyre stints and pace relative
            to a reference driver. All values come from the historical timing data.
          </p>
        </div>
      </div>

      <Card title="Drivers">
        {race.drivers.length > 0 && (
          <fieldset className="bare">
            <legend className="lbl">
              {selected.length}/{MAX_COMPARE} selected, minimum {MIN_COMPARE}
            </legend>
            <div className="chip-row">
              {race.drivers.map((d) => {
                const on = selected.includes(d.driver_code);
                const blocked = (!on && selected.length >= MAX_COMPARE) || (on && selected.length <= MIN_COMPARE);
                return (
                  <button key={d.driver_code} type="button" className="chip"
                    aria-pressed={on} disabled={blocked && !on}
                    title={blocked ? (on ? `Keep at least ${MIN_COMPARE} drivers` : `Maximum ${MAX_COMPARE} drivers`) : d.team ?? ""}
                    onClick={() => setSelected((s) => toggleDriver(s, d.driver_code))}
                    style={on ? { ["--chip" as string]: colors[d.driver_code] } : undefined}>
                    {on && <span className="swatch" style={{ background: colors[d.driver_code] }} aria-hidden="true" />}
                    {d.driver_code}
                    <small>{d.valid_lap_count} valid</small>
                  </button>
                );
              })}
            </div>
          </fieldset>
        )}
        <div className="form-row">
          <label>
            <span>Reference driver (pace delta)</span>
            <select value={ref ?? ""} onChange={(e) => setReference(e.target.value)} disabled={selected.length < MIN_COMPARE}>
              {selected.map((d) => <option key={d}>{d}</option>)}
            </select>
          </label>
          <label className="check">
            <input type="checkbox" checked={showExcluded} onChange={(e) => setShowExcluded(e.target.checked)} />
            <span>Show excluded laps (hollow markers)</span>
          </label>
        </div>
      </Card>

      {!ready && !race.loading && !race.error && (
        <EmptyState title="Select at least two drivers">Pick a session and two to four drivers to compare.</EmptyState>
      )}
      {cmp.loading && <LoadingState label="Comparing drivers…" />}
      {cmp.error && <ErrorState error={cmp.error} onRetry={cmp.reload} />}

      {data && (
        <>
          {data.warnings.length > 0 && (
            <Note>
              <b>Data gaps</b>
              <ul className="notes warn-list">{data.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
            </Note>
          )}

          <Card title={`Lap-time progression — ${data.season} ${data.event_name}`} provenance="actual">
            <DriverLapChart data={data} codes={codes} colors={colors} showExcluded={showExcluded} />
            <StintTimeline
              totalLaps={data.total_laps}
              rows={shownDrivers.map((d) => ({
                key: d.driver_code,
                label: d.driver_code,
                color: colors[d.driver_code],
                stints: d.stints,
                note: `${d.compound_data_complete ? "" : "Compound missing on some laps. "}${d.tyre_life_data_complete ? "" : "Tyre age missing on some laps."}`,
              }))}
            />
            <p className="muted small">
              Lines join representative laps. Hollow markers are excluded laps (in/out-laps, SC/VSC, lap 1…); gaps with no
              marker are laps with no recorded time or laps a driver never reached. Shaded bands are SC/VSC/red-flag laps.
              The y-axis is fitted to representative laps, so very slow excluded laps may sit above the plot.
            </p>
          </Card>

          <Card title="Driver statistics" provenance="actual">
            <div className="tw">
              <table>
                <thead>
                  <tr>
                    <th>Driver</th><th className="n">Laps done</th><th className="n">Valid laps</th><th className="n">Excluded</th>
                    <th className="n">Median (race pace)</th><th className="n">Mean</th><th className="n">Best valid lap</th>
                    <th className="n">Std dev</th><th className="n">Pit stops</th>
                  </tr>
                </thead>
                <tbody>
                  {shownDrivers.map((d) => (
                    <tr key={d.driver_code}>
                      <td><b className="mono" style={{ color: colors[d.driver_code] }}>{d.driver_code}</b> <span className="muted small">{d.team}</span></td>
                      <td className="n">{d.laps_completed}/{data.total_laps}{!d.finished_all_laps && <span className="warn-text"> (DNF/lapped)</span>}</td>
                      <td className="n">{d.valid_laps}</td>
                      <td className="n" title={Object.entries(d.exclusions).map(([k, v]) => `${EXCLUSION_LABELS[k] ?? k}: ${v}`).join(", ")}>
                        {d.excluded_laps}{d.missing_lap_times > 0 && <span className="muted small"> ({d.missing_lap_times} no time)</span>}
                      </td>
                      <td className="n">{formatLapTime(d.median_lap_seconds)}</td>
                      <td className="n">{formatLapTime(d.mean_lap_seconds)}</td>
                      <td className="n">{formatLapTime(d.best_lap_seconds)}</td>
                      <td className="n">{formatSeconds(d.std_lap_seconds)}</td>
                      <td className="n">
                        {d.pit_stop_count}{d.pit_laps.length > 0 && <span className="muted small"> (lap {d.pit_laps.join(", ")})</span>}
                        {!d.pit_count_reliable && <span className="warn-text" title="Disagrees with recorded stints"> ≈</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="notes small">
              <li>{data.definitions.statistics}</li>
              <li>{data.definitions.best_lap}</li>
              <li>{data.definitions.pit_stops}</li>
            </ul>
          </Card>

          <div className="g2">
            <Card title="Tyre stints" provenance="actual">
              <div className="tw tall">
                <table>
                  <thead><tr><th>Driver</th><th className="n">Stint</th><th>Tyre</th><th className="n">Laps</th><th className="n">Age at start</th><th className="n">Median valid lap</th></tr></thead>
                  <tbody>
                    {shownDrivers.flatMap((d) =>
                      d.stints.map((s) => (
                        <tr key={`${d.driver_code}-${s.stint_number}`}>
                          <td><b className="mono" style={{ color: colors[d.driver_code] }}>{d.driver_code}</b></td>
                          <td className="n">{s.stint_number}</td>
                          <td><CompoundBadge compound={s.compound} /></td>
                          <td className="n">{s.start_lap}–{s.end_lap} ({s.laps})</td>
                          <td className="n">{s.start_tyre_life ?? <span className="muted">unknown</span>}</td>
                          <td className="n">{formatLapTime(s.median_valid_lap_seconds)}</td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </div>
              {shownDrivers.some((d) => !d.compound_data_complete || !d.tyre_life_data_complete) && (
                <p className="muted small">
                  {shownDrivers
                    .filter((d) => !d.compound_data_complete || !d.tyre_life_data_complete)
                    .map((d) => `${d.driver_code}: ${[!d.compound_data_complete && "compound", !d.tyre_life_data_complete && "tyre age"].filter(Boolean).join(" and ")} missing on some laps`)
                    .join(" · ")}
                </p>
              )}
            </Card>

            <Card title={`Pace difference vs ${data.reference_driver}`} provenance="actual">
              <PaceDeltaChart data={data} codes={codes} colors={colors} />
              <div className="tw">
                <table>
                  <thead><tr><th>Driver</th><th className="n">Comparable laps</th><th className="n">Median Δ</th><th className="n">Mean Δ</th></tr></thead>
                  <tbody>
                    {Object.entries(data.pace_delta_summary).filter(([c]) => codes.includes(c)).map(([c, s]) => (
                      <tr key={c}>
                        <td><b className="mono" style={{ color: colors[c] }}>{c}</b></td>
                        <td className="n">{s.comparable_laps}</td>
                        <td className="n">{formatDelta(s.median_delta_seconds)}</td>
                        <td className="n">{formatDelta(s.mean_delta_seconds)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="muted small">{data.definitions.pace_delta} Laps where either driver's lap is excluded or missing are skipped (gaps in the chart).</p>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
