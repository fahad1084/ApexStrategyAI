import { useMemo, useState } from "react";
import { api } from "../api/endpoints";
import { Card } from "../components/Race";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
import { TrackOutline } from "../components/Track";
import { useApi } from "../hooks/useApi";
import type { CircuitProfile } from "../types/api";
import { OrderChips } from "./TrendsPage";

function pct(x: number | null): string {
  return x === null ? "—" : `${Math.round(x * 100)}%`;
}

function CircuitCard({ c, round }: { c: CircuitProfile; round?: number }) {
  return (
    <Card title={c.name} provenance="actual" className="circuit-card"
      actions={round !== undefined ? <span className="pill wt">Round {round}</span> : undefined}>
      <p className="muted small">
        {c.locality}, {c.country}{c.length_m ? ` · ${(c.length_m / 1000).toFixed(3)} km` : ""} · {c.typical_laps} laps
      </p>
      {c.outline ? <TrackOutline outline={c.outline} label={`Outline of ${c.name}`} className="circuit-thumb" />
        : <p className="muted small">No outline available.</p>}
      <dl className="circuit-stats">
        <div><dt>Races in data</dt><dd>{c.races} <span className="muted small">({c.seasons[0]}–{c.seasons[c.seasons.length - 1]})</span></dd></div>
        <div><dt>Typical strategy</dt><dd><OrderChips order={c.common_orders[0]?.order ?? null} /></dd></div>
        <div><dt>Average stops</dt><dd className="mono">{c.average_stops ?? "—"}</dd></div>
        <div><dt>One-stop finishes</dt><dd className="mono">{pct(c.one_stop_share)}</dd></div>
        <div><dt>First stop (of race)</dt><dd className="mono">{c.median_first_stop_share === null ? "—" : `~${pct(c.median_first_stop_share)}`}</dd></div>
        <div><dt>Races with SC / VSC</dt><dd className="mono">{pct(c.safety_car_rate)} / {pct(c.vsc_rate)}</dd></div>
      </dl>
    </Card>
  );
}

export function CircuitsPage() {
  const guide = useApi((s) => api.circuits(s), []);
  const [query, setQuery] = useState("");
  const g = guide.data;

  const byId = useMemo(() => Object.fromEntries((g?.circuits ?? []).map((c) => [c.circuit_id, c])), [g]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (g?.circuits ?? []).filter((c) => !q || `${c.name} ${c.locality} ${c.country}`.toLowerCase().includes(q));
  }, [g, query]);
  const next = g?.next_season;

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Circuit guide</h1>
          <p className="lead">
            Every track raced since 2020: its layout, how races there usually unfold and how often the safety car comes out.
            A preview of what to expect next season.
          </p>
        </div>
      </div>

      {guide.loading && <LoadingState label="Building the circuit guide…" skeleton={3} />}
      {guide.error && <ErrorState error={guide.error} onRetry={guide.reload} />}

      {g && next && (
        <>
          {next.published ? (
            <Card title={`${next.season} calendar`} provenance="actual">
              <div className="tw">
                <table>
                  <thead><tr><th className="n">Rd</th><th>Race</th><th className="n">Date</th><th>Circuit</th><th>History</th></tr></thead>
                  <tbody>
                    {next.calendar.map((r) => (
                      <tr key={r.round}>
                        <td className="n">{r.round}</td><td>{r.race_name}</td><td className="n">{r.date}</td>
                        <td>{r.circuit_name ?? r.circuit_id}</td>
                        <td>{r.has_history ? "In the guide below" : <span className="warn-text">New to the data</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ) : (
            <Note>
              <b>The {next.season} calendar isn&rsquo;t published yet.</b> The guide lists every circuit raced in the data; once the
              calendar is out, re-run <code>ml/scripts/fetch_open_data.py</code> and this page will follow its order.
            </Note>
          )}

          <label className="circuit-search">
            <span>Find a circuit</span>
            <input type="search" value={query} placeholder="Name, city or country" onChange={(e) => setQuery(e.target.value)} />
          </label>

          {shown.length === 0 ? (
            <EmptyState title="No circuit matches">Try a different name, city or country.</EmptyState>
          ) : (
            <div className="circuit-grid">
              {next.published
                ? next.calendar.filter((r) => byId[r.circuit_id] && shown.includes(byId[r.circuit_id]))
                    .map((r) => <CircuitCard key={r.round} c={byId[r.circuit_id]} round={r.round} />)
                : shown.map((c) => <CircuitCard key={c.circuit_id} c={c} />)}
            </div>
          )}

          <p className="muted small">{g.notes.join(" ")}</p>
        </>
      )}
    </div>
  );
}
