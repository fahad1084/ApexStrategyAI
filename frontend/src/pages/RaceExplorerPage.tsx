import { useState } from "react";
import { api } from "../api/endpoints";
import { LapTimeChart } from "../components/Charts";
import { CompoundBadge, MetricCard, StintBar } from "../components/Race";
import { RaceSelector } from "../components/RaceSelector";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import { EXCLUSION_LABELS, formatLapTime, formatSeconds } from "../utils/format";

export function RaceExplorerPage() {
  const race = useRaceSelection();
  const { season, event, session, driver } = race.selection;
  const laps = useApi((s) => api.laps(season!, event!, session!, driver!, s), [season, event, session, driver], race.isComplete);
  const [onlyValid, setOnlyValid] = useState(false);

  const d = laps.data;
  const pitLaps = d ? d.laps.filter((l) => l.pit_in).map((l) => l.lap_number) : [];
  const tableLaps = d ? d.laps.filter((l) => !onlyValid || l.is_valid) : [];

  return (
    <div className="page">
      <h1>Race explorer</h1>
      <section className="card">
        <RaceSelector />
        {race.source && (
          <p className="muted small">
            Source: {race.source.description}
            {race.source.is_sample && <strong className="warn-text"> — sample subset, not the full dataset</strong>}
          </p>
        )}
      </section>

      {!race.isComplete && !race.loading && !race.error && (
        <EmptyState title="No race selected">Pick a season, event, session and driver.</EmptyState>
      )}
      {laps.loading && <LoadingState label="Loading laps…" />}
      {laps.error && <ErrorState error={laps.error} onRetry={laps.reload} />}

      {d && d.laps.length === 0 && <EmptyState title="No laps for this driver" />}
      {d && d.laps.length > 0 && (
        <>
          <section className="grid-4">
            <MetricCard label="Laps recorded" value={`${d.total} / ${d.total_session_laps}`} />
            <MetricCard label="Representative laps" value={d.summary.valid_laps} sub="used by the model" />
            <MetricCard label="Median representative lap" value={formatLapTime(d.summary.median_valid_lap_seconds)} sub="seconds (m:ss.sss)" />
            <MetricCard label="Best representative lap" value={formatLapTime(d.summary.best_valid_lap_seconds)} />
          </section>

          <section className="card">
            <h2>
              Lap times — {d.driver_code}, {d.season} {d.event_name}
            </h2>
            <LapTimeChart laps={d.laps} pitLaps={pitLaps} />
            <p className="muted small">
              Grey points are laps excluded from modelling. Vertical lines mark pit (in-)laps. Y-axis is fitted to
              representative laps, so very slow excluded laps may be clipped.
            </p>
          </section>

          <section className="card">
            <h2>Tyre stints</h2>
            <StintBar stints={d.stints} totalLaps={d.total_session_laps} />
            {d.stints.length > 0 && (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Stint</th><th>Compound</th><th>Laps</th><th>Range</th><th>Tyre age at start</th><th>Median rep. lap</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.stints.map((s) => (
                      <tr key={s.stint_number}>
                        <td>{s.stint_number}</td>
                        <td><CompoundBadge compound={s.compound} /></td>
                        <td>{s.laps}</td>
                        <td>{s.start_lap}–{s.end_lap}</td>
                        <td>{s.start_tyre_life ?? "—"}</td>
                        <td>{formatLapTime(s.median_valid_lap_seconds)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {Object.keys(d.summary.exclusions).length > 0 && (
              <p className="muted small">
                Excluded laps:{" "}
                {Object.entries(d.summary.exclusions).map(([k, v]) => `${EXCLUSION_LABELS[k] ?? k} ×${v}`).join(" · ")}
              </p>
            )}
          </section>

          <section className="card">
            <div className="card-head">
              <h2>Lap table</h2>
              <label className="checkbox">
                <input type="checkbox" checked={onlyValid} onChange={(e) => setOnlyValid(e.target.checked)} />
                Representative laps only
              </label>
            </div>
            <div className="table-wrap tall">
              <table>
                <thead>
                  <tr>
                    <th>Lap</th><th>Time</th><th>Seconds</th><th>Compound</th><th>Tyre age</th><th>Track °C</th><th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {tableLaps.map((l) => (
                    <tr key={l.lap_number} className={l.is_valid ? "" : "row-muted"}>
                      <td>{l.lap_number}</td>
                      <td>{formatLapTime(l.lap_time_seconds)}</td>
                      <td>{formatSeconds(l.lap_time_seconds)}</td>
                      <td><CompoundBadge compound={l.compound} /></td>
                      <td>{l.tyre_life ?? "—"}</td>
                      <td>{l.track_temp?.toFixed(1) ?? "—"}</td>
                      <td>{l.is_valid ? "Representative" : EXCLUSION_LABELS[l.exclusion_reason ?? ""] ?? l.exclusion_reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
