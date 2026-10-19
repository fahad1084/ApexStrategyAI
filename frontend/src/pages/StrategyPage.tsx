import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, toApiError } from "../api/client";
import { api } from "../api/endpoints";
import { StrategyLapChart } from "../components/Charts";
import { seriesColor } from "../utils/tokens";
import { Card, StintBar, StintTimeline, TyreChip } from "../components/Race";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import type { CompareRequest, EstimatorName, SafetyCarInput, SafetyCarResult, StrategyComparison, StrategyOptimisation } from "../types/api";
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
  const [scOn, setScOn] = useState(false);
  const [scStart, setScStart] = useState(20);
  const [scLaps, setScLaps] = useState(4);
  const [scPitFactor, setScPitFactor] = useState(0.5);

  const [result, setResult] = useState<StrategyComparison | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState<"compare" | "save" | "optimise" | null>(null);
  const [fastest, setFastest] = useState<StrategyOptimisation | null>(null);
  const [fastestError, setFastestError] = useState<ApiError | null>(null);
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
      setScOn(!!r.safety_car);
      if (r.safety_car) {
        setScStart(r.safety_car.start_lap);
        setScLaps(r.safety_car.laps);
        setScPitFactor(r.safety_car.pit_loss_factor ?? 0.5);
      }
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
  const totalLaps = race.sessionInfo?.total_laps ?? null;
  const scErrors: string[] = [];
  if (scOn) {
    if (!(Number.isInteger(scLaps) && scLaps >= 1 && scLaps <= 15)) scErrors.push("Safety car must last 1–15 laps.");
    if (!(Number.isInteger(scStart) && scStart >= 2)) scErrors.push("Safety car can start on lap 2 at the earliest.");
    else if (totalLaps !== null && scStart + scLaps - 1 > totalLaps)
      scErrors.push(`Safety car must end by the last lap (${totalLaps}).`);
  }
  validation.push(...scErrors);
  const safetyCar: SafetyCarInput | null = scOn ? { start_lap: scStart, laps: scLaps, pit_loss_factor: scPitFactor } : null;

  function buildRequest(save: boolean): CompareRequest {
    return {
      season: season!, event_name: event!, session_name: session!, driver_code: driver!,
      plans: plans.map((p) => ({ name: p.name.trim(), compounds: p.compounds, pit_laps: parsePitLaps(p.pitLaps) })),
      pit_loss_seconds: pitLoss, min_stint_laps: minStint, candidate_step: step, estimator, safety_car: safetyCar,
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

  // Search every dry compound order and pit lap under the current assumptions. Pit laps are tried at
  // least every 2 laps: every lap takes ~8x longer with the GRU for practically the same answer.
  async function findFastest() {
    if (!race.isComplete || !(pitLoss >= 0 && pitLoss <= 60) || scErrors.length) return;
    setBusy("optimise");
    setFastestError(null);
    try {
      setFastest(
        await api.optimiseStrategy({
          season: season!, event_name: event!, session_name: session!, driver_code: driver!,
          stops: [1, 2], pit_loss_seconds: pitLoss, min_stint_laps: minStint,
          candidate_step: Math.max(step, 2), estimator, safety_car: safetyCar,
        }),
      );
    } catch (e) {
      setFastest(null);
      setFastestError(toApiError(e));
    } finally {
      setBusy(null);
    }
  }

  function addFastestToPlans(f: StrategyOptimisation) {
    const best = f.plans[0];
    setPlans((ps) => [...ps, { name: uniqueName(best.name, ps), compounds: best.compounds, pitLaps: best.pit_laps.join(", ") }]);
  }

  const updatePlan = (i: number, patch: Partial<PlanDraft>) =>
    setPlans((ps) => ps.map((p, j) => (j === i ? { ...p, ...patch } : p)));

  const showingSaved = !!openRunId && result?.run_id === openRunId;
  const blocked = !race.isComplete || !!busy || validation.length > 0;
  const fastestForThisRace = fastest && fastest.season === season && fastest.event_name === event
    && fastest.session_name === session && fastest.driver_code === driver?.toUpperCase() ? fastest : null;

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Strategy simulator</h1>
          <p className="lead">
            Compare simplified one- and two-stop plans by projected race time. Results are the best among the simulated
            candidates <em>under the stated assumptions</em> — not a real-world optimal strategy.
          </p>
        </div>
      </div>

      <div className="split">
        <div className="stack">
          <Card
            title="Plans"
            actions={
              plans.length < 4 && (
                <button type="button" className="btn btn-sm"
                  onClick={() => setPlans((ps) => [...ps, { name: `Plan ${ps.length + 1}`, compounds: ["MEDIUM", "HARD"], pitLaps: "" }])}>
                  Add plan
                </button>
              )
            }
          >
            {plans.map((p, i) => (
              <fieldset key={i} className="plan" style={{ ["--plan" as string]: seriesColor(i) }}>
                <legend className="sr-only">Plan {i + 1}</legend>
                <div className="plan-name">
                  <span className="swatch" style={{ background: seriesColor(i) }} aria-hidden="true" />
                  <input aria-label={`Plan ${i + 1} name`} value={p.name} maxLength={40}
                    onChange={(e) => updatePlan(i, { name: e.target.value })} />
                </div>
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
                  <div>
                    <button type="button" className="btn btn-sm" onClick={() => setPlans((ps) => ps.filter((_, j) => j !== i))}>
                      Remove plan
                    </button>
                  </div>
                )}
              </fieldset>
            ))}
          </Card>

          <Card title="Assumptions">
            <label>
              <span className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                <span className="lbl">Pit-lane time loss per stop <em className="tag">assumption</em></span>
                <span className="mono">{pitLoss.toFixed(1)} s</span>
              </span>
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
            <fieldset className="bare sc-box">
              <legend className="sr-only">Safety-car scenario</legend>
              <label className="check">
                <input type="checkbox" checked={scOn} onChange={(e) => {
                  setScOn(e.target.checked);
                  if (e.target.checked && totalLaps) setScStart((v) => Math.min(Math.max(v, 2), totalLaps - scLaps + 1));
                }} />
                <span>Add a safety-car period <em className="tag">scenario</em></span>
              </label>
              {scOn && (
                <>
                  <div className="form-row">
                    <label>
                      <span>Starts on lap</span>
                      <input type="number" min={2} max={totalLaps ?? undefined} value={scStart}
                        onChange={(e) => setScStart(Number(e.target.value))} aria-invalid={scErrors.length > 0} />
                    </label>
                    <label>
                      <span>Lasts (laps)</span>
                      <input type="number" min={1} max={15} value={scLaps}
                        onChange={(e) => setScLaps(Number(e.target.value))} aria-invalid={scErrors.length > 0} />
                    </label>
                  </div>
                  <label>
                    <span className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                      <span className="lbl">Pit loss under the safety car <em className="tag">assumption</em></span>
                      <span className="mono">{Math.round(scPitFactor * 100)}% · {(pitLoss * scPitFactor).toFixed(1)} s</span>
                    </span>
                    <input type="range" min={0.2} max={1} step={0.05} value={scPitFactor}
                      onChange={(e) => setScPitFactor(Number(e.target.value))} />
                    <small className="muted">
                      Laps {scStart}–{scStart + scLaps - 1} run 40% slower for everyone; a stop whose in-lap falls in that
                      window loses less time because the field is slow.
                    </small>
                  </label>
                </>
              )}
            </fieldset>
            {validation.length > 0 && (
              <div className="err" role="alert">
                <b>Check the plans.</b>
                <ul className="notes">{validation.map((v) => <li key={v}>{v}</li>)}</ul>
              </div>
            )}
            <div className="row" style={{ gap: 8 }}>
              <button className="btn btn-primary" disabled={blocked} onClick={() => void run(false)}>
                {busy === "compare" ? "Simulating…" : "Compare strategies"}
              </button>
              <button className="btn" disabled={!race.isComplete || !!busy || !(pitLoss >= 0 && pitLoss <= 60) || scErrors.length > 0}
                onClick={() => void findFastest()}
                title="Search every dry compound order and pit lap for one- and two-stop plans">
                {busy === "optimise" ? "Searching…" : "Find fastest plan"}
              </button>
            </div>
            <div className="form-row">
              <label>
                <span>Run name (optional)</span>
                <input value={runName} maxLength={120} onChange={(e) => setRunName(e.target.value)} placeholder="e.g. VER Bahrain baseline" />
              </label>
              <button className="btn" disabled={blocked} onClick={() => void run(true)}>
                {busy === "save" ? "Saving…" : "Simulate & save run"}
              </button>
            </div>
            <p className="muted small">
              {scOn
                ? "The safety car is a what-if scenario. Not modelled: traffic, weather, tyre warm-up and how the field bunches up."
                : "Not modelled: safety cars (unless you add one above), traffic, weather and tyre warm-up. Every lap is run in clear air."}
            </p>
          </Card>
        </div>

        <div className="stack">
          {busy === "optimise" && <LoadingState label="Searching every compound order and pit lap…" />}
          {busy && busy !== "optimise" && <LoadingState label="Running simulation — evaluating every candidate pit lap…" />}
          {fastestError && <ErrorState error={fastestError} title="The search could not run" onRetry={() => void findFastest()} />}
          {fastestForThisRace && (
            <FastestPlanCard result={fastestForThisRace} yourBest={result} canAdd={plans.length < 4}
              onAdd={() => addFastestToPlans(fastestForThisRace)} />
          )}
          {error && <ErrorState error={error} onRetry={() => void run(false)} />}
          {openedRun.loading && <LoadingState label="Opening saved run…" />}
          {openedRun.error && <ErrorState error={openedRun.error} title="Could not open saved run" />}
          {!result && !fastestForThisRace && !busy && !error && !openedRun.loading && (
            <EmptyState title="No comparison yet">
              Set up two or more plans and select Compare strategies. The timeline, projected result and lap chart appear here.
            </EmptyState>
          )}
          {result && <ComparisonView result={result} saved={showingSaved} />}
        </div>
      </div>

      <Card title="Saved runs" provenance="simulated">
        {runs.loading && <LoadingState />}
        {runs.error && <ErrorState error={runs.error} onRetry={runs.reload} />}
        {runs.data && runs.data.runs.length === 0 && (
          <EmptyState title="No saved runs yet">Use “Simulate & save run” to keep a comparison and reopen it later.</EmptyState>
        )}
        {runs.data && runs.data.runs.length > 0 && (
          <div className="tw">
            <table>
              <thead><tr><th>Name</th><th>Race</th><th>Driver</th><th>Best plan</th><th>Estimator</th><th>Saved</th><th /></tr></thead>
              <tbody>
                {runs.data.runs.map((r) => (
                  <tr key={r.id} className={r.id === openRunId ? "row-active" : ""}>
                    <td>{r.name}</td>
                    <td>{r.season} {r.event_name}</td>
                    <td className="mono">{r.driver_code}</td>
                    <td>{r.best_plan}</td>
                    <td>{r.estimator}</td>
                    <td className="n">{new Date(r.created_at).toLocaleString()}</td>
                    <td className="actions">
                      <button className="btn btn-sm" onClick={() => setParams({ run: r.id })}>Open</button>
                      <a className="btn btn-sm" href={api.runCsvUrl(r.id)} download>CSV</a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

function uniqueName(base: string, plans: PlanDraft[]): string {
  const taken = new Set(plans.map((p) => p.name));
  const name = base.slice(0, 40);
  if (!taken.has(name)) return name;
  for (let i = 2; ; i++) {
    const candidate = `${name.slice(0, 35)} (${i})`;
    if (!taken.has(candidate)) return candidate;
  }
}

function sameSafetyCar(a?: SafetyCarResult | null, b?: SafetyCarResult | null): boolean {
  if (!a || !b) return !a && !b;
  return a.start_lap === b.start_lap && a.laps === b.laps && a.pit_loss_factor === b.pit_loss_factor
    && a.lap_time_factor === b.lap_time_factor;
}

/** Hatched band marking the safety-car laps on the same lap scale as the stint bars. */
function SafetyCarBand({ sc, totalLaps, label = true }: { sc: SafetyCarResult; totalLaps: number; label?: boolean }) {
  return (
    <div className="scrow">
      {label && <span className="lbl">Safety car</span>}
      <div className="scband" role="img" aria-label={`Safety car on laps ${sc.start_lap} to ${sc.end_lap}`}>
        <i style={{ left: `${((sc.start_lap - 1) / totalLaps) * 100}%`, width: `${(sc.laps / totalLaps) * 100}%` }}
          title={`Safety car, laps ${sc.start_lap}–${sc.end_lap}`} />
      </div>
    </div>
  );
}

function FastestPlanCard({ result, yourBest, canAdd, onAdd }: {
  result: StrategyOptimisation;
  yourBest: StrategyComparison | null;
  canAdd: boolean;
  onAdd: () => void;
}) {
  const best = result.plans[0];
  const s = result.search;
  // Only compare against your plans when they were simulated for the same race and assumptions.
  const mine = yourBest && yourBest.plans.length > 0 && yourBest.driver_code === result.driver_code
    && yourBest.event_name === result.event_name && yourBest.season === result.season
    && yourBest.pit_loss_seconds === result.pit_loss_seconds && yourBest.estimator.name === result.estimator.name
    && sameSafetyCar(yourBest.safety_car, result.safety_car)
    ? yourBest.plans[0] : null;
  const gap = mine ? mine.estimated_total_time_seconds - best.estimated_total_time_seconds : null;

  return (
    <Card title="Fastest plan found" provenance="simulated"
      actions={<button type="button" className="btn btn-sm" disabled={!canAdd} onClick={onAdd}
        title={canAdd ? "Copy this plan into the plan editor" : "Remove a plan first (maximum 4)"}>Add to my plans</button>}>
      <p>
        <b>{best.name}</b>, pitting on lap {best.pit_laps.join(" and ")}. Projected race time{" "}
        <b className="mono">{formatRaceTime(best.estimated_total_time_seconds)}</b>.
        {mine && gap !== null && (gap > 0.05
          ? <> That is {formatSeconds(gap, 1)} faster than your best plan ({mine.name}).</>
          : <> Your {mine.name} already matches it.</>)}
      </p>
      <StintBar stints={best.stints} totalLaps={result.total_laps} />
      {result.safety_car && <SafetyCarBand sc={result.safety_car} totalLaps={result.total_laps} />}
      <div className="tw">
        <table>
          <thead>
            <tr><th className="n">Rank</th><th>Compound order</th><th>Tyres</th><th className="n">Pit lap(s)</th>
              <th className="n">Race time</th><th className="n">Gap</th></tr>
          </thead>
          <tbody>
            {result.plans.map((p) => (
              <tr key={p.name}>
                <td className="n">{p.rank}</td>
                <td>{p.name}</td>
                <td><span className="row" style={{ gap: 4, flexWrap: "nowrap" }}>{p.compounds.map((c, k) => <TyreChip key={k} compound={c} />)}</span></td>
                <td className="n">{p.pit_laps.join(", ")}</td>
                <td className="n">{formatRaceTime(p.estimated_total_time_seconds)}</td>
                <td className="n">{p.rank === 1 ? "fastest" : formatDelta(p.delta_to_best_seconds, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Searched {s.candidates_evaluated.toLocaleString()} {s.stops.join("- and ")}-stop plans across{" "}
        {s.compound_orders_evaluated} dry compound orders: pit laps every {s.candidate_step} laps, stints of{" "}
        {result.min_stint_laps}+ laps, {formatSeconds(result.pit_loss_seconds, 1)} pit loss,{" "}
        {result.estimator.name === "neural" ? "GRU rollout" : "linear degradation model"}
        {result.safety_car && `, safety car on laps ${result.safety_car.start_lap}–${result.safety_car.end_lap}`}. Best under these
        assumptions, not a guaranteed optimum.
      </p>
      {result.warnings.map((w) => <Note key={w}>{w}</Note>)}
    </Card>
  );
}

function ComparisonView({ result, saved }: { result: StrategyComparison; saved: boolean }) {
  const best = result.plans[0];
  const sc = result.safety_car ?? null;
  const scSaving = sc ? result.pit_loss_seconds - sc.pit_loss_under_safety_car_seconds : 0;
  const pittedUnderSc = sc ? result.plans.filter((p) => (p.stops_under_safety_car ?? 0) > 0) : [];

  // Flash the verdict only when the fastest plan changes, not on every new result.
  const prevBest = useRef(best?.name);
  const [flash, setFlash] = useState(0);
  useEffect(() => {
    if (prevBest.current !== best?.name) setFlash((n) => n + 1);
    prevBest.current = best?.name;
  }, [best?.name]);

  if (result.plans.length === 0) return <EmptyState title="No plans evaluated">Check the plans and run the comparison again.</EmptyState>;

  return (
    <>
      <Card title={`Strategy timeline · ${result.season} ${result.event_name}`} provenance={["simulated", "actual"]}>
        <StintTimeline
          totalLaps={result.total_laps}
          rows={[
            ...result.plans.map((p) => {
              const i = result.plans.findIndex((x) => x.name === p.name);
              return { key: p.name, label: p.name, color: seriesColor(i), stints: p.stints, note: `${p.name} (simulated)` };
            }),
            { key: "__actual", label: "Actual", stints: result.historical_reference.stints, note: result.historical_reference.label },
          ]}
        />
        {result.safety_car && <SafetyCarBand sc={result.safety_car} totalLaps={result.total_laps} />}
        <p className="muted small">Bottom row: {result.historical_reference.label}.</p>
      </Card>

      <Card
        title={`Projected result · ${result.driver_code}, ${result.total_laps} laps`}
        provenance="simulated"
        actions={saved && result.run_id && <span className="pill ok">Saved run {result.run_id.slice(0, 8)}</span>}
      >
        <p>
          <b key={flash} className={flash ? "flash" : undefined}>
            {best.name} is the {result.best_plan_label.toLowerCase()}
          </b>
          {result.plans.length > 1 && <> — projected {formatSeconds(result.plans[1].delta_to_best_seconds, 1)} ahead of {result.plans[1].name}</>}.
        </p>
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th className="n">Rank</th><th>Plan</th><th>Tyres</th><th className="n">Pit lap(s)</th><th className="n">Driving time</th>
                <th className="n">Pit loss</th><th className="n">Estimated total</th><th className="n">Δ to best</th>{sc && <th className="n">Stops under SC</th>}<th className="n">Candidates</th>
              </tr>
            </thead>
            <tbody>
              {result.plans.map((p, i) => (
                <tr key={p.name}>
                  <td className="n">{p.rank}</td>
                  <td><b style={{ color: seriesColor(i) }}>{p.name}</b></td>
                  <td><span className="row" style={{ gap: 4, flexWrap: "nowrap" }}>{p.compounds.map((c, k) => <TyreChip key={k} compound={c} />)}</span></td>
                  <td className="n">{p.pit_laps.join(", ")} <span className="muted small">({p.pit_laps_mode})</span></td>
                  <td className="n">{formatRaceTime(p.predicted_driving_time_seconds)}</td>
                  <td className="n">{formatSeconds(p.total_pit_loss_seconds, 1)}</td>
                  <td className="n"><strong>{formatRaceTime(p.estimated_total_time_seconds)}</strong></td>
                  <td className="n">{formatDelta(p.delta_to_best_seconds, 1)}</td>
                  {sc && <td className="n">{p.stops_under_safety_car ?? 0}</td>}
                  <td className="n">{p.candidates_evaluated}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small">
          Times cover laps {best.first_simulated_lap}–{result.total_laps} (h:mm:ss.sss). Estimator: {result.estimator.description}
        </p>
        {sc && (
          <Note>
            <b>Safety car, laps {sc.start_lap}–{sc.end_lap}.</b>{" "}
            {pittedUnderSc.length
              ? pittedUnderSc.map((p) => `${p.name} pits under it and saves ${formatSeconds(scSaving * (p.stops_under_safety_car ?? 0), 1)}.`).join(" ")
              : "No plan pits in that window, so none gets the cheaper stop."}
          </Note>
        )}
        {result.warnings.map((w) => <Note key={w}>{w}</Note>)}
      </Card>

      <Card title="Simulated lap times" provenance="simulated">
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
      </Card>

      <Card title="Assumptions">
        <ul className="notes">
          {result.assumptions.map((a) => <li key={a}>{a}</li>)}
          <li>
            Base pace {formatSeconds(result.base_pace.seconds)} from laps {result.base_pace.laps_used.join(", ")}
            {result.base_pace.compound && <> on {result.base_pace.compound}</>}. {result.base_pace.note}
          </li>
        </ul>
      </Card>
    </>
  );
}
