import { Link } from "react-router-dom";
import { api } from "../api/endpoints";
import { Card, StatStrip } from "../components/Race";
import { ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import { formatDelta, formatSeconds } from "../utils/format";

export function OverviewPage() {
  const health = useApi((s) => api.health(s), []);
  const metrics = useApi((s) => api.modelMetrics(s), []);
  const race = useRaceSelection();
  const info = race.sessionInfo;

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>{race.selection.event ? `${race.selection.season} ${race.selection.event}` : "Formula 1 race-strategy simulator"}</h1>
          <p className="muted">
            {info
              ? `${info.session_name} · ${race.selection.driver ?? "no driver selected"}`
              : "Explore historical lap data, predict lap times with a GRU neural network, and compare one- and two-stop plans."}
          </p>
        </div>
        <Link className="btn btn-primary" to="/strategy">Compare pit strategies for this race</Link>
      </div>

      {info && (
        <StatStrip
          items={[
            { label: "Race distance", value: `${info.total_laps} laps` },
            { label: "Drivers", value: info.drivers },
            { label: "Tyre data", value: info.compound_data_available ? "Available" : "Missing" },
            { label: "Weather data", value: info.weather_available ? "Available" : "Missing" },
          ]}
        />
      )}

      <div className="g2">
        <Card title="System status">
          {health.loading && <LoadingState label="Checking backend…" />}
          {health.error && <ErrorState error={health.error} onRetry={health.reload} />}
          {health.data && (
            <>
              <StatStrip
                columns={2}
                items={[
                  {
                    label: "API",
                    value: health.data.status === "ok" ? "Ready" : "Degraded",
                    tone: health.data.status === "ok" ? "good" : "bad",
                    sub: `API ${health.data.api_version}`,
                  },
                  {
                    label: "Data source",
                    value: health.data.data.is_sample ? "Sample" : health.data.data.available ? "FastF1" : "Missing",
                    tone: health.data.data.available && !health.data.data.is_sample ? "good" : "bad",
                    sub: `${health.data.data.lap_count.toLocaleString()} laps loaded`,
                  },
                  {
                    label: "Lap-time model",
                    value: health.data.model.loaded ? "Loaded" : "Unavailable",
                    tone: health.data.model.loaded ? "good" : "bad",
                    sub: health.data.model.version ?? health.data.model.detail,
                  },
                  {
                    label: "Evaluation",
                    value: health.data.model.metrics_available ? "Available" : "Not run",
                    tone: health.data.model.metrics_available ? "good" : "bad",
                    sub: "ml/artifacts/metrics.json",
                  },
                ]}
              />
              <p className="muted small">{health.data.data.description}</p>
            </>
          )}
        </Card>

        <Card title="Model performance" provenance="predicted">
          {metrics.loading && <LoadingState label="Loading metrics…" />}
          {metrics.error && <ErrorState error={metrics.error} onRetry={metrics.reload} />}
          {metrics.data && (
            <>
              <StatStrip
                columns={2}
                items={[
                  { label: "GRU MAE", value: formatSeconds(metrics.data.metrics.test.gru.mae_s), tone: "pred" },
                  { label: "GRU RMSE", value: formatSeconds(metrics.data.metrics.test.gru.rmse_s), tone: "pred" },
                  { label: "Previous-lap baseline MAE", value: formatSeconds(metrics.data.metrics.test.previous_lap.mae_s) },
                  {
                    label: "GRU vs best simple baseline",
                    value: formatDelta(metrics.data.metrics.comparison.gru_mae_minus_baseline_mae_s),
                    sub: "MAE difference (negative = GRU better)",
                  },
                ]}
              />
              <p className="muted small">
                Held-out test set: {metrics.data.metrics.split.test.length} races,{" "}
                {metrics.data.metrics.n_samples.test.toLocaleString()} lap predictions · model{" "}
                {metrics.data.metrics.model_version}. <Link to="/model">Full evaluation →</Link>
              </p>
            </>
          )}
        </Card>
      </div>

      <Card title="Where to go next">
        <p>
          <Link to="/races">Race explorer</Link> shows one driver's laps and stints. <Link to="/compare">Driver comparison</Link>{" "}
          lines up two to four drivers. <Link to="/predict">Lap-time prediction</Link> runs the GRU on a single lap.{" "}
          <Link to="/strategy">Strategy simulator</Link> compares pit plans. <Link to="/model">Model evaluation</Link> shows
          how far the estimates sit from actual laps.
        </p>
        <p className="note">
          Educational estimates only: traffic and weather changes are not modelled, and safety cars only as an optional what-if scenario.
        </p>
      </Card>
    </div>
  );
}
