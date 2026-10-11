import { api } from "../api/endpoints";
import { ActualVsPredictedChart, ErrorBarChart, LossChart } from "../components/Charts";
import { MetricCard } from "../components/Race";
import { ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { formatDelta, formatSeconds } from "../utils/format";

export function ModelEvaluationPage() {
  const m = useApi((s) => api.modelMetrics(s), []);
  const hist = useApi((s) => api.trainingHistory(s), []);
  const preds = useApi((s) => api.testPredictions(s), []);

  if (m.loading) return <div className="page"><h1>Model evaluation</h1><LoadingState label="Loading evaluation artifacts…" /></div>;
  if (m.error || !m.data)
    return (
      <div className="page">
        <h1>Model evaluation</h1>
        {m.error && <ErrorState error={m.error} onRetry={m.reload} />}
      </div>
    );

  const { metrics, metadata, degradation_model: deg } = m.data;
  const models = Object.keys(metrics.model_labels);
  const comparisonData = models.map((k) => ({
    model: metrics.model_labels[k].replace("Baseline: ", "").replace(" (non-neural)", ""),
    mae: metrics.test[k].mae_s,
    rmse: metrics.test[k].rmse_s,
  }));
  const eventData = metrics.test_by_event.map((e) => ({
    event: String(e.event_id).replace(" (Race)", "").replace("Grand Prix", "GP"),
    gru: Number(e.gru_mae_s),
    previous_lap: Number(e.previous_lap_mae_s),
  }));
  const gruBetter = metrics.comparison.gru_beats_best_simple_baseline_on_test;

  return (
    <div className="page">
      <h1>Model evaluation</h1>
      <p className="lead">
        All numbers below are read from <code>ml/artifacts/metrics.json</code>, produced by{" "}
        <code>ml/scripts/evaluate_model.py</code> on races the model never saw during training or model selection.
      </p>

      <section className="grid-4">
        <MetricCard label="GRU test MAE" value={formatSeconds(metrics.test.gru.mae_s)} />
        <MetricCard label="GRU test RMSE" value={formatSeconds(metrics.test.gru.rmse_s)} />
        <MetricCard label="R² on lap-time delta" value={metrics.test.gru.r2_delta?.toFixed(3) ?? "—"}
          sub="vs. mean of previous 5 laps (see note)" />
        <MetricCard label={`vs ${metrics.comparison.best_simple_baseline.replaceAll("_", " ")}`}
          value={formatDelta(metrics.comparison.gru_mae_minus_baseline_mae_s)}
          sub={gruBetter ? "GRU has lower MAE on test" : "GRU does NOT beat this baseline"} tone={gruBetter ? "good" : "warn"} />
      </section>

      <section className="card">
        <h2>Test-split error by model</h2>
        <ErrorBarChart data={comparisonData} xKey="model" series={[["mae", "MAE"], ["rmse", "RMSE"]]} />
        <div className="table-wrap">
          <table>
            <thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>Median |error|</th><th>R² (delta)</th><th>n</th><th>Val MAE</th></tr></thead>
            <tbody>
              {models.map((k) => (
                <tr key={k}>
                  <td>{metrics.model_labels[k]}</td>
                  <td>{formatSeconds(metrics.test[k].mae_s)}</td>
                  <td>{formatSeconds(metrics.test[k].rmse_s)}</td>
                  <td>{formatSeconds(metrics.test[k].median_abs_error_s)}</td>
                  <td>{metrics.test[k].r2_delta?.toFixed(3) ?? "—"}</td>
                  <td>{metrics.test[k].n.toLocaleString()}</td>
                  <td>{formatSeconds(metrics.validation[k].mae_s)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="two-col">
        <section className="card">
          <h2>Training / validation loss</h2>
          {hist.loading && <LoadingState />}
          {hist.error && <ErrorState error={hist.error} onRetry={hist.reload} />}
          {hist.data && <LossChart history={hist.data} />}
          <p className="muted small">
            {hist.data?.loss_name}. Early stopping restored epoch {metadata.best_epoch} of {metadata.epochs_trained}.
          </p>
        </section>
        <section className="card">
          <h2>Actual vs predicted (test split)</h2>
          {preds.loading && <LoadingState />}
          {preds.error && <ErrorState error={preds.error} onRetry={preds.reload} />}
          {preds.data && <ActualVsPredictedChart preds={preds.data} />}
          {preds.data && (
            <p className="muted small">
              Deterministic sample of {preds.data.returned} of {preds.data.total.toLocaleString()} test predictions.
            </p>
          )}
        </section>
      </div>

      <section className="card">
        <h2>Test MAE by race</h2>
        <ErrorBarChart data={eventData} xKey="event" series={[["gru", "GRU"], ["previous_lap", "Previous-lap baseline"]]} />
      </section>

      <div className="two-col">
        <section className="card">
          <h2>Data split (event-grouped, chronological)</h2>
          <dl className="split-list">
            <dt>Train ({metadata.training_events.length} races, {metrics.n_samples.train.toLocaleString()} sequences)</dt>
            <dd>{metadata.training_events.join(", ")}</dd>
            <dt>Validation ({metadata.validation_events.length} races, {metrics.n_samples.val.toLocaleString()} sequences)</dt>
            <dd>{metadata.validation_events.join(", ")}</dd>
            <dt>Test ({metadata.test_events.length} races, {metrics.n_samples.test.toLocaleString()} sequences)</dt>
            <dd>{metadata.test_events.join(", ")}</dd>
          </dl>
        </section>
        <section className="card">
          <h2>Model details</h2>
          <ul className="notes">
            <li>Version <code>{metadata.model_version}</code>, trained {new Date(metadata.created_at).toLocaleString()}</li>
            <li>{metadata.model_type} · {metadata.trainable_params.toLocaleString()} parameters · seed {metadata.seed}</li>
            <li>
              Hyperparameters:{" "}
              {Object.entries(metadata.hyperparameters).map(([k, v]) => `${k}=${v}`).join(", ")}
            </li>
            <li>Framework: {Object.entries(metadata.framework).map(([k, v]) => `${k} ${v}`).join(", ")}</li>
          </ul>
          <h3>Notes</h3>
          <ul className="notes">{metrics.notes.map((n) => <li key={n}>{n}</li>)}</ul>
        </section>
      </div>

      {deg && (
        <section className="card">
          <h2>Linear degradation model (strategy estimator)</h2>
          <p className="muted small">
            Fitted on {deg.n_laps.toLocaleString()} training laps. Fuel-burn trend {formatSeconds(deg.fuel_progress_coef_s, 2)} over
            a full race distance; residual std {formatSeconds(deg.residual_std_s, 2)}. Compound offsets are confounded by circuit
            and stint mix in this small dataset — treat them with caution.
          </p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Compound</th><th>Offset</th><th>Wear per lap</th><th>Laps</th><th>Max tyre age seen</th></tr></thead>
              <tbody>
                {Object.entries(deg.compounds).map(([c, v]) => (
                  <tr key={c}>
                    <td>{c}</td>
                    <td>{formatSeconds(v.offset_s, 3)}</td>
                    <td>{formatSeconds(v.deg_per_lap_s, 4)}</td>
                    <td>{v.n_laps.toLocaleString()}</td>
                    <td>{v.max_tyre_life_observed}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
