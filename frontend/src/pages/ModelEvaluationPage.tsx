import { api } from "../api/endpoints";
import { ActualVsPredictedChart, ErrorBarChart, LossChart } from "../components/Charts";
import { Card, CompoundBadge, StatStrip } from "../components/Race";
import { ErrorState, LoadingState, Note } from "../components/States";
import { useApi } from "../hooks/useApi";
import { formatDelta, formatSeconds } from "../utils/format";

/** Short lists are shown in full; long ones are grouped as "2023: 12 races · 2024: 5 races". */
function summariseEvents(events: string[]): string {
  if (events.length <= 8) return events.map((e) => e.replace(" (Race)", "")).join(", ");
  const bySeason = new Map<string, number>();
  for (const e of events) bySeason.set(e.slice(0, 4), (bySeason.get(e.slice(0, 4)) ?? 0) + 1);
  return [...bySeason].map(([s, n]) => `${s}: ${n} races`).join(" · ");
}

function CoverageTable() {
  const rep = useApi((s) => api.datasetReport(s), []);
  const seasons = rep.data?.report?.seasons;
  if (rep.loading || !seasons?.length) return null;
  return (
    <Card title="Dataset coverage by season" provenance="actual">
      <div className="tw">
        <table>
          <thead>
            <tr>
              <th className="n">Season</th><th className="n">Races</th><th className="n">Raw laps</th><th className="n">Usable laps</th>
              <th className="n">Excluded</th><th className="n">Usable %</th><th className="n">Tyre data</th><th className="n">Weather</th>
              <th className="n">Failed sessions</th><th className="wrap">Regulation era</th>
            </tr>
          </thead>
          <tbody>
            {seasons.map((s) => (
              <tr key={s.season}>
                <td className="n">{s.season}</td>
                <td className="n">{s.races}</td>
                <td className="n">{s.raw_laps.toLocaleString()}</td>
                <td className="n">{s.usable_laps.toLocaleString()}</td>
                <td className="n">{s.excluded_laps.toLocaleString()}</td>
                <td className="n">{(s.usable_fraction * 100).toFixed(1)}%</td>
                <td className="n">{((s.feature_availability.compound ?? 0) * 100).toFixed(1)}%</td>
                <td className="n">{((s.feature_availability.track_temp ?? 0) * 100).toFixed(1)}%</td>
                <td className="n">{s.sessions_failed_or_missing.length}</td>
                <td className="wrap">{s.regulation_era}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">From <code>data/processed/dataset_report.json</code>. Tyre data / weather = share of laps with a compound / track temperature.</p>
    </Card>
  );
}

export function ModelEvaluationPage() {
  const m = useApi((s) => api.modelMetrics(s), []);
  const hist = useApi((s) => api.trainingHistory(s), []);
  const preds = useApi((s) => api.testPredictions(s), []);

  if (m.loading) return <div className="page enter"><h1>Model evaluation</h1><LoadingState label="Loading evaluation artifacts…" skeleton={3} /></div>;
  if (m.error || !m.data)
    return (
      <div className="page enter">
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
  const best = metrics.comparison.best_simple_baseline;

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Model evaluation</h1>
          <p className="lead">
            All numbers below are read from <code>ml/artifacts/metrics.json</code>, produced by{" "}
            <code>ml/scripts/evaluate_model.py</code> on races the model never saw during training or model selection.
          </p>
        </div>
      </div>

      <Note>
        <b>Held-out test set: {metrics.split.test.length} races, {metrics.n_samples.test.toLocaleString()} lap predictions.</b>
        <span>Split by whole race and in time order, so no test lap leaks into training. Model {metrics.model_version}.</span>
      </Note>

      <StatStrip
        items={[
          { label: "GRU · MAE", value: formatSeconds(metrics.test.gru.mae_s), tone: "pred" },
          { label: "GRU · RMSE", value: formatSeconds(metrics.test.gru.rmse_s), tone: "pred" },
          { label: `${best.replaceAll("_", " ")} · MAE`, value: formatSeconds(metrics.test[best]?.mae_s) },
          { label: `${best.replaceAll("_", " ")} · RMSE`, value: formatSeconds(metrics.test[best]?.rmse_s) },
          {
            label: "MAE vs best simple baseline",
            value: formatDelta(metrics.comparison.gru_mae_minus_baseline_mae_s),
            tone: gruBetter ? "good" : "bad",
            sub: gruBetter ? "GRU has lower MAE on test" : "GRU does NOT beat this baseline",
          },
          { label: "R² on lap-time delta", value: metrics.test.gru.r2_delta?.toFixed(3) ?? "—", sub: "vs. mean of previous 5 laps" },
        ]}
      />

      <div className="g2">
        <Card title="Predicted vs actual" provenance="predicted">
          {preds.loading && <LoadingState />}
          {preds.error && <ErrorState error={preds.error} onRetry={preds.reload} />}
          {preds.data && <ActualVsPredictedChart preds={preds.data} />}
          {preds.data && (
            <p className="muted small">
              Deterministic sample of {preds.data.returned} of {preds.data.total.toLocaleString()} test predictions.
            </p>
          )}
        </Card>
        <Card title="Training and validation loss">
          {hist.loading && <LoadingState />}
          {hist.error && <ErrorState error={hist.error} onRetry={hist.reload} />}
          {hist.data && <LossChart history={hist.data} />}
          <p className="muted small">
            {hist.data?.loss_name}. Early stopping restored epoch {metadata.best_epoch} of {metadata.epochs_trained}.
          </p>
        </Card>
      </div>

      <Card title="Test error by model" provenance="predicted">
        <ErrorBarChart data={comparisonData} xKey="model" series={[["mae", "MAE"], ["rmse", "RMSE"]]} label="Test-split MAE and RMSE by model" />
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Model</th><th className="n">MAE</th><th className="n">RMSE</th><th className="n">Median |error|</th>
                <th className="n">R² (delta)</th><th className="n">n</th><th className="n">Val MAE</th>
              </tr>
            </thead>
            <tbody>
              {models.map((k) => (
                <tr key={k}>
                  <td>{metrics.model_labels[k]}</td>
                  <td className="n">{formatSeconds(metrics.test[k].mae_s)}</td>
                  <td className="n">{formatSeconds(metrics.test[k].rmse_s)}</td>
                  <td className="n">{formatSeconds(metrics.test[k].median_abs_error_s)}</td>
                  <td className="n">{metrics.test[k].r2_delta?.toFixed(3) ?? "—"}</td>
                  <td className="n">{metrics.test[k].n.toLocaleString()}</td>
                  <td className="n">{formatSeconds(metrics.validation[k].mae_s)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Test MAE by race" provenance="predicted">
        <ErrorBarChart data={eventData} xKey="event" series={[["gru", "GRU"], ["previous_lap", "Previous-lap baseline"]]} label="Test MAE by race for the GRU and the previous-lap baseline" />
      </Card>

      <div className="g2">
        <Card title="Error by compound" provenance="predicted">
          <div className="tw">
            <table>
              <thead><tr><th>Tyre</th><th className="n">Laps</th><th className="n">GRU MAE</th><th className="n">Previous-lap MAE</th></tr></thead>
              <tbody>
                {metrics.test_by_compound.map((c) => (
                  <tr key={c.compound}>
                    <td><CompoundBadge compound={c.compound} /></td>
                    <td className="n">{c.n.toLocaleString()}</td>
                    <td className="n">{formatSeconds(Number(c.gru_mae_s))}</td>
                    <td className="n">{formatSeconds(Number(c.previous_lap_mae_s))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Card title="Limitations and notes">
          <ul className="notes">{metrics.notes.map((n) => <li key={n}>{n}</li>)}</ul>
        </Card>
      </div>

      <div className="g2">
        <Card title="Data split (event-grouped, chronological)">
          <dl className="split-list">
            {([
              ["Train", metadata.training_events, metrics.n_samples.train],
              ["Validation", metadata.validation_events, metrics.n_samples.val],
              ["Test", metadata.test_events, metrics.n_samples.test],
            ] as [string, string[], number][]).map(([label, events, n]) => (
              <div key={label}>
                <dt>{label} ({events.length} races, {n.toLocaleString()} sequences)</dt>
                <dd>{summariseEvents(events)}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <Card title="Model details">
          <ul className="notes">
            <li>Version <code>{metadata.model_version}</code>, trained {new Date(metadata.created_at).toLocaleString()}</li>
            <li>{metadata.model_type} · {metadata.trainable_params.toLocaleString()} parameters · seed {metadata.seed}</li>
            <li>
              Hyperparameters:{" "}
              {Object.entries(metadata.hyperparameters).map(([k, v]) => `${k}=${v}`).join(", ")}
            </li>
            <li>Framework: {Object.entries(metadata.framework).map(([k, v]) => `${k} ${v}`).join(", ")}</li>
          </ul>
        </Card>
      </div>

      <CoverageTable />

      {deg && (
        <Card title="Linear degradation model (strategy estimator)" provenance="simulated">
          <p className="muted small">
            Fitted on {deg.n_laps.toLocaleString()} training laps. Fuel-burn trend {formatSeconds(deg.fuel_progress_coef_s, 2)} over
            a full race distance; residual std {formatSeconds(deg.residual_std_s, 2)}. Compound offsets are confounded by circuit
            and stint mix — treat them with caution.
          </p>
          <div className="tw">
            <table>
              <thead><tr><th>Tyre</th><th className="n">Offset</th><th className="n">Wear per lap</th><th className="n">Laps</th><th className="n">Max tyre age seen</th></tr></thead>
              <tbody>
                {Object.entries(deg.compounds).map(([c, v]) => (
                  <tr key={c}>
                    <td><CompoundBadge compound={c} /></td>
                    <td className="n">{formatSeconds(v.offset_s, 3)}</td>
                    <td className="n">{formatSeconds(v.deg_per_lap_s, 4)}</td>
                    <td className="n">{v.n_laps.toLocaleString()}</td>
                    <td className="n">{v.max_tyre_life_observed}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
