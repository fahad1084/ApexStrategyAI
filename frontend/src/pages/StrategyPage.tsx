import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, toApiError } from "../api/client";
import { api } from "../api/endpoints";
import { StrategyLapChart, SERIES } from "../components/Charts";
import { CompoundBadge, StintBar } from "../components/Race";
import { RaceSelector } from "../components/RaceSelector";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import type { CompareRequest, EstimatorName, StrategyComparison } from "../types/api";
import { formatDelta, formatRaceTime, formatSeconds } from "../utils/format";

const COMPOUNDS = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"];

interface PlanDraft {
  name: string;
  compounds: string[];
  pitLaps: string; // comma separated; empty = search all candidates
}

const DEFAULT_PLANS: PlanDraft[] = [
  { name: "One-stop", compounds: ["MEDIUM", "HARD"], pitLaps: "" },
  { name: "Two-stop", compounds: ["SOFT", "HARD", "MEDIUM"], pitLaps: "" },
];

function parsePitLaps(s: string): number[] | null {
  const t = s.trim();
  if (!t) return null;
  return t.split(/[\s,]+/).map(Number);
}

export function StrategyPage() {
  const race = useRaceSelection();
  const { season, event, session, driver } = race.selection;
  const [params, setParams] = useSearchParams();
  const openRunId = params.get("run");

  const [plans, setPlans] = useState<PlanDraft[]>(DEFAULT_PLANS);
  const [pitLoss, setPitLoss] = useState(22);
  const [minStint, setMinStint] = useState(8);
  const [step, setStep] = useState(1);
  const [estimator, setEstimator] = useState<EstimatorName>("neural");
  const [runName, setRunName] = useState("");

  const [result, setResult] = useState<StrategyComparison | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState<"compare" | "save" | null>(null);
  const runs = useApi((s) => api.listRuns(s), []);
  const openedRun = useApi((s) => api.getRun(openRunId!, s), [openRunId], !!openRunId);

  useEffect(() => {
    if (openedRun.data) {
      const r = openedRun.data.request;
      setResult(openedRun.data.result);
      setPlans(r.plans.map((p) => ({ name: p.name, compounds: p.compounds, pitLaps: p.pit_laps?.join(", ") ?? "" })));
      setPitLoss(r.pit_loss_seconds);
      setMinStint(r.min_stint_laps);
      setStep(r.candidate_step);
      setEstimator(r.estimator);
    }
  }, [openedRun.data]);

  const validation = plans.flatMap((p) => {
    const errs: string[] = [];
    const pits = parsePitLaps(p.pitLaps);
    if (!p.name.trim()) errs.push("Each plan needs a name.");
    if (pits && (pits.some((x) => !Number.isInteger(x)) || pits.length !== p.compounds.length - 1))
      errs.push(`${p.name}: enter ${p.compounds.length - 1} whole-number pit lap(s) or leave blank to search.`);
    return errs;
  });
  if (new Set(plans.map((p) => p.name)).size !== plans.length) validation.push("Plan names must be unique.");
  if (!(pitLoss >= 0 && pitLoss <= 60)) validation.push("Pit loss must be between 0 and 60 s.");

  function buildRequest(save: boolean): CompareRequest {
    return {
      season: season!, event_name: event!, session_name: session!, driver_code: driver!,
      plans: plans.map((p) => ({ name: p.name.trim(), compounds: p.compounds, pit_laps: parsePitLaps(p.pitLaps) })),
      pit_loss_seconds: pitLoss, min_stint_laps: minStint, candidate_step: step, estimator,
      save, run_name: save && runName.trim() ? runName.trim() : null,
    };
  }

  async function run(save: boolean) {
    if (!race.isComplete || validation.length) return;
    setBusy(save ? "save" : "compare");
    setError(null);
    try {
      const r = await api.compareStrategies(buildRequest(save));
      setResult(r);
      if (save && r.run_id) {
        runs.reload();
        setParams({ run: r.run_id });
      } else if (openRunId) {
        setParams({});
      }
    } catch (e) {
      setError(toApiError(e));
    } finally {
      setBusy(null);
    }
  }

  const updatePlan = (i: number, patch: Partial<PlanDraft>) =>
    setPlans((ps) => ps.map((p, j) => (j === i ? { ...p, ...patch } : p)));

  const showingSaved = !!openRunId && result?.run_id === openRunId;

  return (
    <div className="page">
      <h1>Strategy simulator</h1>
      <p className="lead">
        Compare simplified one- and two-stop plans by projected race time. Results are the best among the simulated
        candidates <em>under the stated assumptions</em> — not a real-world optimal strategy.
      </p>

      <section className="card">
        <RaceSelector />
      </section>

      <div className="two-col">
        <section className="card">
          <h2>Plans</h2>
          {plans.map((p, i) => (
            <fieldset key={i} className="plan-editor" style={{ ["--accent" as string]: SERIES[i % SERIES.length] }}>
              <legend>
                <input aria-label={`Plan ${i + 1} name`} value={p.name} maxLength={40}
                  onChange={(e) => updatePlan(i, { name: e.target.value })} />
              </legend>
              <div className="form-row">
                <label>
                  <span>Stops</span>
                  <select value={p.compounds.length - 1}
                    onChange={(e) => {
                      const stops = Number(e.target.value);
                      const comps = stops === 1 ? p.compounds.slice(0, 2) : [...p.compounds.slice(0, 2), p.compounds[2] ?? "MEDIUM"];
                      updatePlan(i, { compounds: comps, pitLaps: "" });
                    }}>
                    <option value={1}>One-stop</option>
                    <option value={2}>Two-stop</option>
                  </select>
                </label>
                {p.compounds.map((c, k) => (
                  <label key={k}>
                    <span>Stint {k + 1}</span>
                    <select value={c} onChange={(e) => updatePlan(i, { compounds: p.compounds.map((x, j) => (j === k ? e.target.value : x)) })}>
                      {COMPOUNDS.map((x) => <option key={x}>{x}</option>)}
                    </select>
                  </label>
                ))}
                <label>
                  <span>Pit lap(s)</span>
                  <input value={p.pitLaps} placeholder="blank = search all" onChange={(e) => updatePlan(i, { pitLaps: e.target.value })} />
                </label>
              </div>
              {plans.length > 1 && (
                <button type="button" className="btn btn-link" onClick={() => setPlans((ps) => ps.filter((_, j) => j !== i))}>
                  Remove plan
                </button>
              )}
            </fieldset>
          ))}
          {plans.length < 4 && (
            <button type="button" className="btn btn-secondary"
              onClick={() => setPlans((ps) => [...ps, { name: `Plan ${ps.length + 1}`, compounds: ["MEDIUM", "HARD"], pitLaps: "" }])}>
              + Add plan
            </button>
          )}
        </section>

        <section className="card">
          <h2>Assumptions</h2>
          <label className="stacked">
            <span>Pit-lane time loss per stop: <strong>{pitLoss.toFixed(1)} s</strong> <em className="tag">assumption</em></span>
            <input type="range" min={10} max={40} step={0.5} value={pitLoss} onChange={(e) => setPitLoss(Number(e.target.value))} />
            <small className="muted">Default 22 s is a typical figure; real values vary by circuit (~18–30 s).</small>
          </label>
          <div className="form-row">
            <label>
              <span>Min stint (laps)</span>
              <input type="number" min={7} max={30} value={minStint} onChange={(e) => setMinStint(Number(e.target.value))} />
            </label>
            <label>
              <span>Candidate step (laps)</span>
              <input type="number" min={1} max={10} value={step} onChange={(e) => setStep(Number(e.target.value))} />
            </label>
            <label>
              <span>Lap-time estimator</span>
              <select value={estimator} onChange={(e) => setEstimator(e.target.value as EstimatorName)}>
                <option value="neural">GRU neural rollout</option>
                <option value="degradation">Linear degradation model</option>
              </select>
            </label>
          </div>
          {validation.length > 0 && (
            <ul className="error-list" role="alert">{validation.map((v) => <li key={v}>{v}</li>)}</ul>
          )}
          <div className="link-row">
            <button className="btn btn-primary" disabled={!race.isComplete || !!busy || validation.length > 0} onClick={() => void run(false)}>
              {busy === "compare" ? "Simulating…" : "Compare strategies"}
            </button>
          </div>
          <div className="form-row save-row">
            <label>
              <span>Run name (optional)</span>
              <input value={runName} maxLength={120} onChange={(e) => setRunName(e.target.value)} placeholder="e.g. VER Bahrain baseline" />
            </label>
            <button className="btn btn-secondary" disabled={!race.isComplete || !!busy || validation.length > 0} onClick={() => void run(true)}>
              {busy === "save" ? "Saving…" : "Simulate & save run"}
            </button>
          </div>
        </section>
      </div>

      {busy && <LoadingState label="Running simulation — evaluating every candidate pit lap…" />}
      {error && <ErrorState error={error} onRetry={() => void run(false)} />}
      {openedRun.loading && <LoadingState label="Opening saved run…" />}
      {openedRun.error && <ErrorState error={openedRun.error} title="Could not open saved run" />}

      {result && <ComparisonView result={result} saved={showingSaved} />}

      <section className="card">
        <h2>Saved runs</h2>
        {runs.loading && <LoadingState />}
        {runs.error && <ErrorState error={runs.error} onRetry={runs.reload} />}
        {runs.data && runs.data.runs.length === 0 && <EmptyState title="No saved runs yet">Use “Simulate & save run”.</EmptyState>}
        {runs.data && runs.data.runs.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Race</th><th>Driver</th><th>Best plan</th><th>Estimator</th><th>Saved</th><th /></tr></thead>
              <tbody>
                {runs.data.runs.map((r) => (
                  <tr key={r.id} className={r.id === openRunId ? "row-active" : ""}>
                    <td>{r.name}</td>
                    <td>{r.season} {r.event_name}</td>
                    <td>{r.driver_code}</td>
                    <td>{r.best_plan}</td>
                    <td>{r.estimator}</td>
                    <td>{new Date(r.created_at).toLocaleString()}</td>
                    <td className="actions">
                      <button className="btn btn-link" onClick={() => setParams({ run: r.id })}>Open</button>
                      <a className="btn btn-link" href={api.runCsvUrl(r.id)} download>CSV</a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function ComparisonView({ result, saved }: { result: StrategyComparison; saved: boolean }) {
  const best = result.plans[0];
  return (
    <>
      <section className="card highlight">
        <div className="card-head">
          <h2>
            Results — {result.driver_code}, {result.season} {result.event_name} ({result.total_laps} laps)
          </h2>
          {saved && result.run_id && <span className="pill pill-good">Saved run {result.run_id.slice(0, 8)}</span>}
        </div>
        <p>
          <strong>{best.name}</strong> is the {result.best_plan_label.toLowerCase()}
          {result.plans.length > 1 && <> — projected {formatSeconds(result.plans[1].delta_to_best_seconds, 1)} ahead of {result.plans[1].name}</>}.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Rank</th><th>Plan</th><th>Compounds</th><th>Pit lap(s)</th><th>Driving time</th>
                <th>Pit loss</th><th>Estimated total</th><th>Δ to best</th><th>Candidates</th>
              </tr>
            </thead>
            <tbody>
              {result.plans.map((p, i) => (
                <tr key={p.name}>
                  <td>{p.rank}</td>
                  <td><span className="swatch" style={{ background: SERIES[i % SERIES.length] }} aria-hidden="true" /> {p.name}</td>
                  <td>{p.compounds.map((c, k) => <CompoundBadge key={k} compound={c} />)}</td>
                  <td>{p.pit_laps.join(", ")} <span className="muted small">({p.pit_laps_mode})</span></td>
                  <td>{formatRaceTime(p.predicted_driving_time_seconds)}</td>
                  <td>{formatSeconds(p.total_pit_loss_seconds, 1)}</td>
                  <td><strong>{formatRaceTime(p.estimated_total_time_seconds)}</strong></td>
                  <td>{formatDelta(p.delta_to_best_seconds, 1)}</td>
                  <td>{p.candidates_evaluated}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small">
          Times cover laps {best.first_simulated_lap}–{result.total_laps} (h:mm:ss.sss). Estimator: {result.estimator.description}
        </p>
      </section>

      <section className="card">
        <h2>Stints</h2>
        {result.plans.map((p) => (
          <StintBar key={p.name} stints={p.stints} totalLaps={result.total_laps} label={`${p.name} (simulated)`} />
        ))}
        <StintBar stints={result.historical_reference.stints} totalLaps={result.total_laps} label={result.historical_reference.label} />
      </section>

      <section className="card">
        <h2>Simulated lap times (best candidate per plan)</h2>
        <StrategyLapChart plans={result.plans} />
        {result.plans.some((p) => p.alternatives.length > 0) && (
          <details>
            <summary>Next-best pit laps within each plan</summary>
            <ul className="notes">
              {result.plans.map((p) => (
                <li key={p.name}>
                  <strong>{p.name}:</strong>{" "}
                  {p.alternatives.map((a) => `lap ${a.pit_laps.join("/")} (${formatDelta(a.delta_to_plan_best_seconds, 2)})`).join(" · ") || "—"}
                  {" "}· spread across all candidates {formatSeconds(p.candidate_spread_seconds, 1)}
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>

      <div className="two-col">
        <section className="card">
          <h2>Assumptions</h2>
          <ul className="notes">
            {result.assumptions.map((a) => <li key={a}>{a}</li>)}
            <li>
              Base pace {formatSeconds(result.base_pace.seconds)} from laps {result.base_pace.laps_used.join(", ")}
              {result.base_pace.compound && <> on {result.base_pace.compound}</>}. {result.base_pace.note}
            </li>
          </ul>
        </section>
        <section className="card">
          <h2>Warnings</h2>
          {result.warnings.length === 0 ? <p className="muted">No additional warnings.</p> : (
            <ul className="notes warn-list">{result.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
          )}
        </section>
      </div>
      {result.plans.length === 0 && <EmptyState title="No plans evaluated" />}
    </>
  );
}
