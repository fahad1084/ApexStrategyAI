import { api } from "../api/endpoints";
import { Card, StatStrip } from "../components/Race";
import { PointsRaceChart } from "../components/SeasonCharts";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";

function pts(n: number): string {
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

export function SeasonReviewPage() {
  const race = useRaceSelection();
  const season = race.selection.season;
  const review = useApi((s) => api.seasonReview(season!, s), [season], season !== null);
  const r = review.data && review.data.season === season ? review.data : null;
  const mostWins = r?.drivers.reduce((a, b) => (b.wins > a.wins ? b : a), r.drivers[0]);

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>{season ? `${season} season review` : "Season review"}</h1>
          <p className="lead">Champions, standings, every race winner and how the title fight unfolded. Pick a season in the top bar.</p>
        </div>
      </div>

      {season === null && !race.loading && <EmptyState title="No season selected">Pick a season in the top bar.</EmptyState>}
      {review.loading && !r && <LoadingState label="Loading results…" skeleton={3} />}
      {review.error && <ErrorState error={review.error} onRetry={review.reload} />}

      {r && (
        <>
          {!r.complete && (
            <Note><b>Season in progress.</b> {r.completed_races} of {r.scheduled_races} races have results; standings are provisional.</Note>
          )}
          <StatStrip
            items={[
              r.champion
                ? { label: "Drivers' champion", value: r.champion.code, sub: `${r.champion.driver} · ${pts(r.champion.points)} pts` }
                : { label: "Championship leader", value: r.leader?.code ?? "—", sub: r.leader ? `${r.leader.driver} · ${pts(r.leader.points)} pts` : undefined },
              r.constructors_champion
                ? { label: "Constructors' champion", value: r.constructors_champion.team, sub: `${pts(r.constructors_champion.points)} pts` }
                : { label: "Leading team", value: r.constructors[0]?.team ?? "—" },
              { label: "Races", value: `${r.completed_races}/${r.scheduled_races}` },
              { label: "Different winners", value: r.different_winners },
              { label: "Most wins", value: mostWins ? `${mostWins.code} · ${mostWins.wins}` : "—" },
            ]}
          />

          <Card title="The points race" provenance="actual">
            <PointsRaceChart progression={r.progression} />
          </Card>

          <Card title="Drivers' standings" provenance="actual">
              <div className="tw">
                <table>
                  <thead>
                    <tr><th className="n">Pos</th><th>Driver</th><th>Team</th><th className="n">Pts</th><th className="n">Wins</th>
                      <th className="n">Podiums</th><th className="n">Poles</th><th className="n">DNF</th></tr>
                  </thead>
                  <tbody>
                    {r.drivers.map((d) => (
                      <tr key={d.code} className={d.position === 1 && r.complete ? "row-active" : ""}>
                        <td className="n">{d.position}</td>
                        <td><b className="mono">{d.code}</b> <span className="muted small">{d.driver}</span></td>
                        <td className="small">{d.team}</td>
                        <td className="n"><b>{pts(d.points)}</b></td>
                        <td className="n">{d.wins}</td>
                        <td className="n">{d.podiums}</td>
                        <td className="n">{d.poles}</td>
                        <td className="n">{d.dnfs}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
          </Card>

          <Card title="Constructors' standings" provenance="actual">
              <div className="tw">
                <table>
                  <thead><tr><th className="n">Pos</th><th>Team</th><th className="n">Pts</th><th className="n">Wins</th></tr></thead>
                  <tbody>
                    {r.constructors.map((c) => (
                      <tr key={c.team} className={c.position === 1 && r.complete ? "row-active" : ""}>
                        <td className="n">{c.position}</td>
                        <td>{c.team}</td>
                        <td className="n"><b>{pts(c.points)}</b></td>
                        <td className="n">{c.wins}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
          </Card>

          <Card title="Race by race" provenance="actual">
            <div className="tw tall">
              <table>
                <thead>
                  <tr><th className="n">Rd</th><th>Race</th><th className="n">Date</th><th>Winner</th><th>Team</th>
                    <th>Podium</th><th>Pole</th></tr>
                </thead>
                <tbody>
                  {r.winners.map((w) => (
                    <tr key={w.round}>
                      <td className="n">{w.round}</td>
                      <td>{w.race_name}{w.had_sprint && <span className="tag pit-tag" title="Sprint weekend">Sprint</span>}</td>
                      <td className="n">{w.date}</td>
                      <td><b className="mono">{w.winner}</b></td>
                      <td className="small">{w.team}</td>
                      <td className="mono small">{w.podium.join(" · ")}</td>
                      <td className="mono small">{w.pole ?? "—"}{w.from_pole && <span className="muted"> (won)</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <p className="muted small">
            Results: {r.source}{r.fetched_at && ` Fetched ${r.fetched_at.slice(0, 10)}.`} Poles are counted from starting grid
            position 1; DNF counts any result that was not a classified finish.
          </p>
        </>
      )}
    </div>
  );
}
