import { Card } from "../components/Race";

export function AboutPage() {
  return (
    <div className="page enter">
      <h1>About &amp; methodology</h1>

      <Card title="Data source & attribution">
        <p>
          Historical timing data comes from the Formula 1 live-timing archive, accessed through the open-source{" "}
          <a href="https://docs.fastf1.dev/" target="_blank" rel="noreferrer">FastF1</a> Python package and cached locally.
          The full dataset covers every completed Grand Prix race from 2020 to the latest completed 2026 race (per-season
          coverage is shown on the Model Evaluation page). A small sample (2023 Bahrain GP, six
          drivers) is bundled so the app can be demonstrated offline; it is labelled as sample data wherever it is used.
        </p>
        <p>
          This is an independent, non-commercial project. It is not affiliated with, endorsed by or connected to Formula 1,
          the FIA or any team. Data rights remain with their owners; use is non-commercial.
        </p>
      </Card>

      <Card title="Data cleaning">
        <p>Only <em>representative</em> laps feed the model. A lap is excluded if it is:</p>
        <ul className="notes">
          <li>lap 1 (standing start), an in-lap or an out-lap;</li>
          <li>run under safety car, virtual safety car or red flag;</li>
          <li>deleted by the stewards, flagged inaccurate by FastF1, or missing a time;</li>
          <li>slower than 107 % of the driver's median representative lap in that race.</li>
        </ul>
        <p>Missing values (e.g. tyre age, track temperature) stay missing and are flagged — they are never silently set to zero.</p>
      </Card>

      <Card title="Lap-time model">
        <p>
          A small GRU network reads the driver's previous five representative laps (lap-time deltas, tyre compound and age,
          race progress, track temperature) and a context vector for the target lap (planned compound and tyre age, race
          progress). It predicts the difference between the next lap and the mean of those five laps, which makes one
          model usable across circuits with very different lap times.
        </p>
        <p>
          Races are split chronologically by whole season (train: 2020–2024, validation: 2025, test: the 2026 races
          so far — a new regulation era the model never saw), and scalers are fitted on training data only. The model is compared with previous-lap and rolling-mean baselines and
          a gradient-boosting model on the same features.
        </p>
      </Card>

      <Card title="Strategy simulator">
        <p>
          The simulator is a deterministic calculation, not a neural network. For each plan it enumerates pit laps that
          respect a minimum stint length, estimates every lap with the chosen estimator, adds the user's pit-loss
          assumption per stop and ranks plans by projected total time. Base pace is taken from the driver's opening laps
          in the historical race (retrospective analysis); later actual lap times are never used.
        </p>
        <p>
          An optional safety-car scenario is a what-if, not data: the chosen laps run 40% slower for every plan, and a
          stop whose in-lap falls in the window costs only a share of the normal pit loss. Search mode
          (&ldquo;Find fastest plan&rdquo;) tries every dry compound order and pit lap under the same assumptions.
        </p>
      </Card>

      <Card title="Race replay">
        <p>
          The dataset has lap times but no position or GPS data, so the replay rebuilds the running order after each lap
          from every driver&rsquo;s cumulative race time, the way a lap chart is drawn. Missing lap times (about 1.8%) are
          filled with the field&rsquo;s median for that lap and marked. The track view uses the circuit&rsquo;s real outline
          (bacinger/f1-circuits, MIT licence); cars are placed by time gap, so the start line and direction are approximate.
        </p>
      </Card>

      <Card title="Limitations">
        <ul className="notes">
          <li>Traffic, overtaking, weather changes, damage and team orders are not modelled; a safety car is only an optional what-if scenario.</li>
          <li>Tyre compound effects are estimated from a small dataset and are confounded by circuit and stint choice.</li>
          <li>The autoregressive rollout can drift over many laps; large per-lap jumps are clamped and reported.</li>
          <li>“Best plan” means best among the simulated candidates under these assumptions — never truly optimal.</li>
          <li>No confidence percentages are shown: this is a regression task and the test MAE/RMSE are the honest error measure.</li>
        </ul>
      </Card>

      <Card title="Reproduce the results">
        <pre>{`python ml/scripts/download_data.py      # FastF1 → data/interim (cached)
python ml/scripts/prepare_dataset.py    # → data/processed/laps.csv
python ml/scripts/train_model.py        # → ml/artifacts/model.keras …
python ml/scripts/evaluate_model.py     # → metrics.json + docs/results/*.png`}</pre>
      </Card>
    </div>
  );
}
