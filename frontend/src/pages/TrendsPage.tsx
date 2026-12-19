import { api } from "../api/endpoints";
import { Card, StatStrip, TyreChip } from "../components/Race";
import { StopsPerRaceChart, TyreUsageChart } from "../components/SeasonCharts";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";

const COMPOUND: Record<string, string> = { S: "SOFT", M: "MEDIUM", H: "HARD", I: "INTERMEDIATE", W: "WET" };

/** "M-H" -> tyre chips in stint order. */
export function OrderChips({ order }: { order: string | null }) {
  if (!order) return <span className="muted">—</span>;
  return (
    <span className="row" style={{ gap: 3, flexWrap: "nowrap" }} title={order}>
      {order.split("-").map((l, i) => <TyreChip key={i} compound={COMPOUND[l] ?? null} />)}
    </span>
  );
}

function pct(x: number | null | undefined): string {
  return x === null || x === undefined ? "—" : `${Math.round(x * 100)}%`;
}

export function TrendsPage() {
  const race = useRaceSelection();
  const season = race.selection.season;
  const trends = useApi((s) => api.trends(season!, s), [season], season !== null);
  const t = trends.data && trends.data.season === season ? trends.data : null;

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>{season ? `${season} strategy trends` : "Strategy trends"}</h1>
          <p className="lead">How the season was actually raced: pit stops, tyre choices, safety cars and teammate pace, from the recorded laps.</p>
        </div>
      </div>

      {season === null && !race.loading && <EmptyState title="No season selected">Pick a season in the top bar.</EmptyState>}
      {trends.loading && !t && <LoadingState label="Analysing the season…" skeleton={3} />}
      {trends.error && <ErrorState error={trends.error} onRetry={trends.reload} />}

      {t && (
        <>
          <StatStrip
            items={[
              { label: "Races with lap data", value: t.summary.races },
              { label: "Average stops", value: t.summary.average_stops ?? "—" },
              { label: "One-stop finishes", value: pct(t.summary.stop_share["1"]) },
              { label: "Races with a safety car", value: `${t.summary.races_with_safety_car}/${t.summary.races}` },
              { label: "Races with a VSC", value: `${t.summary.races_with_vsc}/${t.summary.races}` },
            ]}
          />

          <Card title="Pit stops per race" provenance="actual">
            <StopsPerRaceChart races={t.races} />
          </Card>

          <Card title="Tyre usage" provenance="actual">
              <TyreUsageChart usage={t.tyre_usage} />
              <p className="muted small">Share of all recorded laps run on each compound across the season.</p>
            </Card>

            <Card title="Teammate pace" provenance="actual">
              <div className="tw">
                <table>
                  <thead>
                    <tr><th>Team</th><th>Head-to-head</th><th className="n">Races</th><th className="n">Faster in</th><th className="n">Median gap</th></tr>
                  </thead>
                  <tbody>
                    {t.teammates.map((p) => {
                      const aAhead = p.median_gap_seconds < 0;
                      return (
                        <tr key={`${p.team}-${p.driver_a}-${p.driver_b}`}>
                          <td className="small">{p.team}</td>
                          <td className="mono"><b>{aAhead ? p.driver_a : p.driver_b}</b> vs {aAhead ? p.driver_b : p.driver_a}</td>
                          <td className="n">{p.races}</td>
                          <td className="n">{aAhead ? `${p.a_faster}–${p.b_faster}` : `${p.b_faster}–${p.a_faster}`}</td>
                          <td className="n">{Math.abs(p.median_gap_seconds).toFixed(3)} s</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="muted small">Faster driver first. Gap = median of each race's difference in median representative lap.</p>
            </Card>

          <Card title="Race by race" provenance="actual">
            <div className="tw tall">
              <table>
                <thead>
                  <tr><th className="n">Rd</th><th>Race</th><th>Most common strategy</th><th className="n">1 / 2 / 3+ stops</th>
                    <th className="n">First stop</th><th className="n">SC laps</th><th className="n">VSC laps</th></tr>
                </thead>
                <tbody>
                  {t.races.map((r) => (
                    <tr key={r.event_name}>
                      <td className="n">{r.round}</td>
                      <td>{r.event_name}{r.red_flag && <span className="tag pit-tag">Red flag</span>}</td>
                      <td><OrderChips order={r.most_common_order} /></td>
                      <td className="n">{r.stops["1"]} / {r.stops["2"]} / {r.stops["3+"]}</td>
                      <td className="n" title="Median first stop, as a share of race distance">{pct(r.median_first_stop_share)}</td>
                      <td className="n">{r.sc_laps || "—"}</td>
                      <td className="n">{r.vsc_laps || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Note>{t.notes.join(" ")}</Note>
        </>
      )}
    </div>
  );
}
