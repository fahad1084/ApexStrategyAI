import { Link } from "react-router-dom";
import { api } from "../api/endpoints";
import { LogoAnimated, Wordmark } from "../components/Logo";
import { Card, StatStrip } from "../components/Race";
import { ErrorState, LoadingState } from "../components/States";
import { useApi } from "../hooks/useApi";

const STACK = ["React", "TypeScript", "Vite", "Recharts", "FastAPI", "Pydantic", "SQLAlchemy", "SQLite", "TensorFlow / Keras", "FastF1"];

/** Dataset coverage from the real report (no illustrative numbers). */
function DatasetCard() {
  const rep = useApi((s) => api.datasetReport(s), []);
  const health = useApi((s) => api.health(s), []);
  const seasons = rep.data?.report?.seasons ?? [];
  const races = seasons.reduce((a, s) => a + s.races, 0);
  return (
    <Card title="The data behind it" provenance="actual">
      {(rep.loading || health.loading) && <LoadingState label="Loading dataset summary…" />}
      {rep.error && <ErrorState error={rep.error} onRetry={rep.reload} />}
      {rep.data && !rep.data.available && (
        <p className="muted">No processed dataset report yet. Run the data preparation steps in the README.</p>
      )}
      {seasons.length > 0 && (
        <>
          <StatStrip
            columns={2}
            items={[
              { label: "Seasons", value: `${seasons[0].season}–${seasons.at(-1)!.season}` },
              { label: "Races", value: races },
              { label: "Laps", value: rep.data!.report!.total_laps.toLocaleString() },
              { label: "Usable laps", value: rep.data!.report!.valid_laps.toLocaleString() },
            ]}
          />
          <p className="muted small">
            Every completed Grand Prix race from FastF1, cached locally. {health.data?.data.is_sample && "The app is currently serving the bundled sample."}
          </p>
        </>
      )}
    </Card>
  );
}

export function WelcomePage() {
  return (
    <div className="stack enter" style={{ gap: 34 }}>
      <section className="hero">
        <div className="stack">
          <div className="lock">
            <LogoAnimated size={56} />
            <span style={{ color: "var(--ink)" }}>
              <Wordmark />
            </span>
          </div>
          <span className="lbl">F1 race strategy simulator · university project</span>
          <h1>
            Find the fastest way <em>to the flag.</em>
          </h1>
          <p className="lead">
            ApexStrategy AI brings together historical race data, a GRU sequence model that estimates lap times, and a
            pit-stop simulator. Compare strategies and see why one comes out ahead.
          </p>
          <div className="row">
            <Link className="btn btn-primary btn-lg" to="/strategy">Open the simulator</Link>
            <Link className="btn btn-lg" to="/races">Explore a race</Link>
          </div>
        </div>
        <DatasetCard />
      </section>

      <section className="feat" aria-label="Features">
        <Link className="card" to="/races">
          <span className="lbl">Historical analytics</span>
          <h2>Explore a race</h2>
          <p className="muted">Lap times, stints and tyre compounds for each driver, lap by lap — or compare up to four drivers.</p>
          <span className="go">Open race explorer →</span>
        </Link>
        <Link className="card" to="/predict">
          <span className="lbl">Deep learning</span>
          <h2>Estimate a lap time</h2>
          <p className="muted">A GRU regression model, shown next to simple baselines and the actual lap.</p>
          <span className="go">Try a prediction →</span>
        </Link>
        <Link className="card" to="/strategy">
          <span className="lbl">Simulation</span>
          <h2>Compare pit strategies</h2>
          <p className="muted">Set compounds and pit laps, change the pit-loss assumption and read the result.</p>
          <span className="go">Open the simulator →</span>
        </Link>
      </section>

      <section className="stack">
        <h2>How it works</h2>
        <ol className="pipe">
          <li><b>Collect</b>Historical race laps downloaded through FastF1 and cached locally.</li>
          <li><b>Prepare</b>Exclude pit, safety-car and unusual laps; build five-lap sequences.</li>
          <li><b>Learn</b>Train the GRU and score it with MAE and RMSE on unseen races.</li>
          <li><b>Simulate</b>Roll lap times through each plan and add the pit-lane loss.</li>
          <li><b>Explain</b>Show the gap between plans and the assumptions behind it.</li>
        </ol>
        <div className="chips" aria-label="Technology">
          {STACK.map((x) => (
            <span key={x}>{x}</span>
          ))}
        </div>
      </section>

      <p className="muted small">
        Independent educational project for Deep Learning and Software Architecture &amp; Design. Not affiliated with
        Formula 1. Predictions and strategies are estimates, not team recommendations. <Link to="/about">Methodology →</Link>
      </p>
    </div>
  );
}
