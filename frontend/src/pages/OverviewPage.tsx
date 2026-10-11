import { Link } from "react-router-dom";
import { api } from "../api/endpoints";
import { MetricCard } from "../components/Race";
import { RaceSelector } from "../components/RaceSelector";
import { ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import { formatDelta, formatSeconds } from "../utils/format";

export function OverviewPage() {
  const health = useApi((s) => api.health(s), []);
  const metrics = useApi((s) => api.modelMetrics(s), []);
  const race = useRaceSelection();

  return (
    <div className="page">
      <section className="hero">
        <h1>Formula 1 race-strategy simulator</h1>
        <p className="lead">
          Explore historical lap data, predict lap times with a GRU neural network, and compare simplified one-stop and
          two-stop plans. <strong>Educational estimates only</strong> — safety cars, traffic and weather changes are not
          modelled.
        </p>
      </section>

      <section className="card">
        <h2>System status</h2>
        {health.loading && <LoadingState label="Checking backend…" />}
        {health.error && <ErrorState error={health.error} onRetry={health.reload} />}
        {health.data && (
          <div className="grid-4">
            <MetricCard
              label="API"
              value={health.data.status === "ok" ? "Ready" : "Degraded"}
              tone={health.data.status === "ok" ? "good" : "warn"}
              sub={`API ${health.data.api_version}`}
            />
            <MetricCard
              label="Data source"
              value={health.data.data.is_sample ? "Sample" : health.data.data.available ? "FastF1" : "Missing"}
              tone={health.data.data.available && !health.data.data.is_sample ? "good" : "warn"}
              sub={`${health.data.data.lap_count.toLocaleString()} laps loaded`}
            />
            <MetricCard
              label="Lap-time model"
              value={health.data.model.loaded ? "Loaded" : "Unavailable"}
              tone={health.data.model.loaded ? "good" : "warn"}
              sub={health.data.model.version ?? health.data.model.detail}
            />
            <MetricCard
              label="Evaluation"
              value={health.data.model.metrics_available ? "Available" : "Not run"}
              tone={health.data.model.metrics_available ? "good" : "warn"}
              sub="ml/artifacts/metrics.json"
            />
          </div>
        )}
        {health.data && <p className="muted small">{health.data.data.description}</p>}
      </section>

      <section className="card">
        <h2>Selected race</h2>
        <RaceSelector />
        {race.sessionInfo && (
          <p className="muted">
            {race.selection.season} {race.selection.event} · {race.sessionInfo.session_name} ·{" "}
            {race.sessionInfo.total_laps} laps · {race.sessionInfo.drivers} drivers · weather data{" "}
            {race.sessionInfo.weather_available ? "available" : "not available"} · tyre data{" "}
            {race.sessionInfo.compound_data_available ? "available" : "not available"}
          </p>
        )}
        <div className="link-row">
          <Link className="btn" to="/races">Explore laps →</Link>
          <Link className="btn" to="/predict">Predict a lap →</Link>
          <Link className="btn btn-primary" to="/strategy">Simulate strategies →</Link>
        </div>
      </section>

      <section className="card">
        <h2>Model performance (held-out test races)</h2>
        {metrics.loading && <LoadingState label="Loading metrics…" />}
        {metrics.error && <ErrorState error={metrics.error} onRetry={metrics.reload} />}
        {metrics.data && (
          <>
            <div className="grid-4">
              <MetricCard label="GRU MAE" value={formatSeconds(metrics.data.metrics.test.gru.mae_s)} />
              <MetricCard label="GRU RMSE" value={formatSeconds(metrics.data.metrics.test.gru.rmse_s)} />
              <MetricCard
                label="Previous-lap baseline MAE"
                value={formatSeconds(metrics.data.metrics.test.previous_lap.mae_s)}
              />
              <MetricCard
                label="GRU vs best simple baseline"
                value={formatDelta(metrics.data.metrics.comparison.gru_mae_minus_baseline_mae_s)}
                sub="MAE difference (negative = GRU better)"
              />
            </div>
            <p className="muted small">
              Test set: {metrics.data.metrics.split.test.length} races, {metrics.data.metrics.n_samples.test.toLocaleString()}{" "}
              lap predictions · model {metrics.data.metrics.model_version}. <Link to="/model">Full evaluation →</Link>
            </p>
          </>
        )}
      </section>
    </div>
  );
}
