import { useEffect, useState } from "react";
import { ApiError, toApiError } from "../api/client";
import { api } from "../api/endpoints";
import { Card, CompoundBadge, StatStrip } from "../components/Race";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useCountUp } from "../hooks/useCountUp";
import { useRaceSelection } from "../hooks/useRaceSelection";
import type { PredictionResponse } from "../types/api";
import { formatDelta, formatLapTime, formatSeconds } from "../utils/format";

const BASELINE_LABELS: Record<string, string> = {
  previous_lap: "Baseline: previous lap",
  rolling_mean_3: "Baseline: mean of last 3 laps",
};

export function PredictionPage() {
  const race = useRaceSelection();
  const { season, event, session, driver } = race.selection;
  const laps = useApi((s) => api.laps(season!, event!, session!, driver!, s), [season, event, session, driver], race.isComplete);
  const eligible = laps.data?.laps.filter((l) => l.prediction_eligible) ?? [];

  const [targetLap, setTargetLap] = useState<number | null>(null);
  const [compound, setCompound] = useState("");
  const [tyreLife, setTyreLife] = useState("");
  const [result, setResult] = useState<PredictionResponse | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const readout = useCountUp(result?.predicted_lap_time_seconds ?? null, result);

  // Reset the chosen lap when the driver/race changes.
  useEffect(() => {
    setTargetLap(null);
    setResult(null);
    setError(null);
  }, [season, event, session, driver]);

  const lap = targetLap ?? eligible[Math.floor(eligible.length / 2)]?.lap_number ?? null;
  const tyreLifeNum = tyreLife === "" ? null : Number(tyreLife);
  const tyreInvalid = tyreLifeNum !== null && (!Number.isFinite(tyreLifeNum) || tyreLifeNum <= 0 || tyreLifeNum > 80);

  async function predict() {
    if (!race.isComplete || lap === null || tyreInvalid) return;
    setBusy(true);
    setError(null);
    try {
      setResult(
        await api.predictLapTime({
          season: season!, event_name: event!, session_name: session!, driver_code: driver!,
          target_lap: lap, compound: compound || null, tyre_life: tyreLifeNum,
        }),
      );
    } catch (e) {
      setResult(null);
      setError(toApiError(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Lap-time prediction</h1>
          <p className="lead">
            The GRU sees the driver's previous 5 representative laps plus the target lap's tyre compound and age, and
            predicts the next lap time. Only laps <em>before</em> the target are used.
          </p>
        </div>
      </div>

      <div className="split">
        <Card title="Prediction inputs">
          {race.selection.event && (
            <p className="muted">
              {race.selection.season} {race.selection.event} · {race.selection.driver}
            </p>
          )}
          {laps.loading && <LoadingState label="Loading eligible laps…" />}
          {laps.error && <ErrorState error={laps.error} onRetry={laps.reload} />}
          {laps.data && eligible.length === 0 && (
            <EmptyState title="No predictable laps">
              This driver has no lap with 5 preceding representative laps. Pick another driver in the top bar.
            </EmptyState>
          )}
          {eligible.length > 0 && (
            <form
              className="stack"
              style={{ gap: 12 }}
              onSubmit={(e) => {
                e.preventDefault();
                void predict();
              }}
            >
              <label>
                <span>Target lap</span>
                <select value={lap ?? ""} onChange={(e) => { setTargetLap(Number(e.target.value)); setResult(null); }}>
                  {eligible.map((l) => (
                    <option key={l.lap_number} value={l.lap_number}>
                      Lap {l.lap_number} {l.compound ? `· ${l.compound}` : ""} {l.tyre_life ? `· age ${l.tyre_life}` : ""}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span>Compound (optional override)</span>
                <select value={compound} onChange={(e) => setCompound(e.target.value)}>
                  <option value="">As recorded</option>
                  {["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"].map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
              <label>
                <span>Tyre age, laps (optional)</span>
                <input type="number" min={1} max={80} step={1} value={tyreLife} placeholder="As recorded"
                  onChange={(e) => setTyreLife(e.target.value)} aria-invalid={tyreInvalid} />
                {tyreInvalid && <small className="field-error">Enter 1–80 laps</small>}
              </label>
              <div>
                <button type="submit" className="btn btn-primary" disabled={busy || tyreInvalid}>
                  {busy ? "Predicting…" : "Predict lap time"}
                </button>
              </div>
            </form>
          )}
        </Card>

        <Card title="Result" provenance="predicted">
          {busy && (
            <div className="stack" aria-busy="true" style={{ gap: 10 }}>
              <LoadingState label="Estimating lap time…" />
              <div className="skel" style={{ height: 56, width: "60%" }} />
              <div className="skel" />
              <div className="skel" style={{ width: "80%" }} />
            </div>
          )}
          {!busy && error && <ErrorState error={error} onRetry={predict} />}
          {!busy && !error && !result && (
            <EmptyState title="No prediction yet">
              Choose a target lap and select Predict lap time. The estimate appears here with the baselines and the
              actual lap.
            </EmptyState>
          )}
          {!busy && result && (
            <>
              <div className="row" style={{ alignItems: "end", gap: "10px 28px" }}>
                <div>
                  <span className="lbl">Predicted lap {result.target.lap_number}</span>
                  <div className="big">{formatLapTime(readout)}</div>
                </div>
                <div>
                  <span className="lbl">Prediction error</span>
                  <div className="mono" style={{ fontSize: 20 }}>{formatDelta(result.error_seconds)}</div>
                </div>
              </div>
              <p className="muted">
                <CompoundBadge compound={result.target.compound} /> · tyre age {result.target.tyre_life ?? "unknown"}
                {(result.target.compound_overridden || result.target.tyre_life_overridden) && " (user override — hypothetical scenario)"}
                {" "}· {formatSeconds(result.predicted_lap_time_seconds)} · model {result.model_version}
              </p>
              <StatStrip
                items={[
                  { label: "Context reference", value: formatLapTime(result.reference_seconds), sub: "mean of the 5 input laps" },
                  {
                    label: "Actual (retrospective)",
                    value: formatLapTime(result.actual_lap_time_seconds),
                    sub: result.actual_is_representative === false ? "not a representative lap" : "historical lap time",
                  },
                ]}
              />
            </>
          )}
        </Card>
      </div>

      {result && !busy && (
        <div className="g2">
          <Card title="Neural model vs baselines" provenance="predicted">
            <div className="tw">
              <table>
                <thead><tr><th>Method</th><th className="n">Prediction</th><th className="n">Error vs actual</th></tr></thead>
                <tbody>
                  <tr>
                    <td><strong>GRU neural network</strong></td>
                    <td className="n">{formatLapTime(result.predicted_lap_time_seconds)}</td>
                    <td className="n">{formatDelta(result.error_seconds)}</td>
                  </tr>
                  {Object.entries(result.baselines).map(([k, v]) => (
                    <tr key={k}>
                      <td>{BASELINE_LABELS[k] ?? k}</td>
                      <td className="n">{formatLapTime(v)}</td>
                      <td className="n">{result.actual_lap_time_seconds === null ? "—" : formatDelta(v - result.actual_lap_time_seconds)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Input laps used" provenance="actual">
            <div className="tw">
              <table>
                <thead><tr><th className="n">Lap</th><th className="n">Time</th><th>Tyre</th><th className="n">Tyre age</th></tr></thead>
                <tbody>
                  {result.context.map((c) => (
                    <tr key={c.lap_number}>
                      <td className="n">{c.lap_number}</td>
                      <td className="n">{formatLapTime(c.lap_time_seconds)}</td>
                      <td><CompoundBadge compound={c.compound} /></td>
                      <td className="n">{c.tyre_life ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="notes">
              {result.limitations.map((l) => <li key={l}>{l}</li>)}
            </ul>
          </Card>
        </div>
      )}
    </div>
  );
}
