import { useState } from "react";
import { api } from "../api/endpoints";
import { LapTimeChart } from "../components/Charts";
import { Card, CompoundBadge, StatStrip, StintBar } from "../components/Race";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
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
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Race explorer</h1>
          {race.source && <p className="muted small">Source: {race.source.description}</p>}
        </div>
      </div>
      {race.source?.is_sample && <Note><b>Sample data.</b> This is a bundled subset, not the full dataset.</Note>}

      {!race.isComplete && !race.loading && !race.error && (
        <EmptyState title="No race selected">Pick a season, race, session and driver in the top bar.</EmptyState>
      )}
      {laps.loading && <LoadingState label="Loading laps…" skeleton={3} />}
      {laps.error && <ErrorState error={laps.error} onRetry={laps.reload} />}

      {d && d.laps.length === 0 && <EmptyState title="No laps for this driver">Choose another driver in the top bar.</EmptyState>}
      {d && d.laps.length > 0 && (
        <>
          <StatStrip
            items={[
              { label: "Laps recorded", value: `${d.total} / ${d.total_session_laps}` },
              { label: "Representative laps", value: d.summary.valid_laps, sub: "used by the model" },
              { label: "Median representative lap", value: formatLapTime(d.summary.median_valid_lap_seconds) },
              { label: "Best representative lap", value: formatLapTime(d.summary.best_valid_lap_seconds) },
            ]}
          />

          <Card title={`Lap times · ${d.driver_code}, ${d.season} ${d.event_name}`} provenance="actual">
            <LapTimeChart laps={d.laps} pitLaps={pitLaps} />
            <StintBar stints={d.stints} totalLaps={d.total_session_laps} label="Tyre stints" />
            <p className="muted small">
              Hollow points are laps excluded from modelling. Dotted vertical lines mark pit (in-)laps. The y-axis is fitted
              to representative laps, so very slow excluded laps may be clipped.
            </p>
          </Card>

          <div className="g2">
            <Card title="Stint summary" provenance="actual">
              {d.stints.length > 0 ? (
                <div className="tw">
                  <table>
                    <thead>
                      <tr>
                        <th className="n">Stint</th><th>Tyre</th><th className="n">Laps</th><th className="n">Range</th>
                        <th className="n">Age at start</th><th className="n">Median rep. lap</th>
                      </tr>
                    </thead>
                    <tbody>
                      {d.stints.map((s) => (
                        <tr key={s.stint_number}>
                          <td className="n">{s.stint_number}</td>
                          <td><CompoundBadge compound={s.compound} /></td>
                          <td className="n">{s.laps}</td>
                          <td className="n">{s.start_lap}–{s.end_lap}</td>
                          <td className="n">{s.start_tyre_life ?? "—"}</td>
                          <td className="n">{formatLapTime(s.median_valid_lap_seconds)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState title="No stint information">This session has no tyre stint data for the driver.</EmptyState>
              )}
              {Object.keys(d.summary.exclusions).length > 0 && (
                <p className="muted small">
                  Excluded laps:{" "}
                  {Object.entries(d.summary.exclusions).map(([k, v]) => `${EXCLUSION_LABELS[k] ?? k} ×${v}`).join(" · ")}
                </p>
              )}
            </Card>

            <Card
              title="Lap table"
              provenance="actual"
              actions={
                <label className="check">
                  <input type="checkbox" checked={onlyValid} onChange={(e) => setOnlyValid(e.target.checked)} />
                  <span>Representative laps only</span>
                </label>
              }
            >
              <div className="tw tall">
                <table>
                  <thead>
                    <tr>
                      <th className="n">Lap</th><th className="n">Time</th><th className="n">Seconds</th><th>Tyre</th>
                      <th className="n">Tyre age</th><th className="n">Track °C</th><th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tableLaps.map((l) => (
                      <tr key={l.lap_number} className={l.is_valid ? "" : "row-muted"}>
                        <td className="n">{l.lap_number}</td>
                        <td className="n">{formatLapTime(l.lap_time_seconds)}</td>
                        <td className="n">{formatSeconds(l.lap_time_seconds)}</td>
                        <td><CompoundBadge compound={l.compound} /></td>
                        <td className="n">{l.tyre_life ?? "—"}</td>
                        <td className="n">{l.track_temp?.toFixed(1) ?? "—"}</td>
                        <td>{l.is_valid ? "Representative" : EXCLUSION_LABELS[l.exclusion_reason ?? ""] ?? l.exclusion_reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
