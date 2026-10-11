import { useEffect, useState } from "react";
import { ApiError, toApiError } from "../api/client";
import { api } from "../api/endpoints";
import { CompoundBadge, MetricCard } from "../components/Race";
import { RaceSelector } from "../components/RaceSelector";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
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
    <div className="page">
      <h1>Lap-time prediction</h1>
      <p className="lead">
        The GRU sees the driver's previous 5 representative laps plus the target lap's tyre compound and age, and
        predicts the next lap time. Only laps <em>before</em> the target are used.
      </p>

      <section className="card">
        <RaceSelector />
        {laps.loading && <LoadingState label="Loading eligible laps…" />}
        {laps.error && <ErrorState error={laps.error} onRetry={laps.reload} />}
        {laps.data && eligible.length === 0 && (
          <EmptyState title="No predictable laps">This driver has no lap with 5 preceding representative laps.</EmptyState>
        )}
        {eligible.length > 0 && (
          <form
            className="form-row"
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
              {tyreInvalid && <small className="error-text">Enter 1–80 laps</small>}
            </label>
            <button type="submit" className="btn btn-primary" disabled={busy || tyreInvalid}>
              {busy ? "Predicting…" : "Predict lap time"}
            </button>
          </form>
        )}
      </section>

      {error && <ErrorState error={error} onRetry={predict} />}

      {result && (
        <>
          <section className="grid-4">
            <MetricCard label={`Predicted lap ${result.target.lap_number}`} value={formatLapTime(result.predicted_lap_time_seconds)}
              sub={`${formatSeconds(result.predicted_lap_time_seconds)} · ${result.model_version}`} />
            <MetricCard label="Context reference" value={formatLapTime(result.reference_seconds)} sub="mean of the 5 input laps" />
            <MetricCard label="Actual (retrospective)" value={formatLapTime(result.actual_lap_time_seconds)}
              sub={result.actual_is_representative === false ? "not a representative lap" : "historical lap time"} />
            <MetricCard label="Prediction error" value={formatDelta(result.error_seconds)} sub="predicted − actual" />
          </section>

          <section className="card">
            <h2>Neural model vs baselines</h2>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Method</th><th>Prediction</th><th>Error vs actual</th></tr></thead>
                <tbody>
                  <tr>
                    <td><strong>GRU neural network</strong></td>
                    <td>{formatLapTime(result.predicted_lap_time_seconds)}</td>
                    <td>{formatDelta(result.error_seconds)}</td>
                  </tr>
                  {Object.entries(result.baselines).map(([k, v]) => (
                    <tr key={k}>
                      <td>{BASELINE_LABELS[k] ?? k}</td>
                      <td>{formatLapTime(v)}</td>
                      <td>{result.actual_lap_time_seconds === null ? "—" : formatDelta(v - result.actual_lap_time_seconds)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">
              Target context: <CompoundBadge compound={result.target.compound} /> tyre age {result.target.tyre_life ?? "unknown"}
              {(result.target.compound_overridden || result.target.tyre_life_overridden) && " (user override — hypothetical scenario)"}.
            </p>
          </section>

          <section className="card">
            <h2>Input laps used</h2>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Lap</th><th>Time</th><th>Compound</th><th>Tyre age</th></tr></thead>
                <tbody>
                  {result.context.map((c) => (
                    <tr key={c.lap_number}>
                      <td>{c.lap_number}</td>
                      <td>{formatLapTime(c.lap_time_seconds)}</td>
                      <td><CompoundBadge compound={c.compound} /></td>
                      <td>{c.tyre_life ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="notes">
              {result.limitations.map((l) => <li key={l}>{l}</li>)}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
