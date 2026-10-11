import { useRaceSelection } from "../hooks/useRaceSelection";
import { ErrorState } from "./States";

/** Season / event / session / driver pickers populated from the API. */
export function RaceSelector({ showDriver = true }: { showDriver?: boolean }) {
  const r = useRaceSelection();
  const { selection: s } = r;

  if (r.error && r.seasons.length === 0) return <ErrorState error={r.error} onRetry={r.reload} />;

  return (
    <div className="selector" aria-busy={r.loading}>
      <label>
        <span>Season</span>
        <select
          value={s.season ?? ""}
          onChange={(e) => r.setSeason(Number(e.target.value))}
          disabled={r.seasons.length === 0}
        >
          {r.seasons.map((x) => (
            <option key={x} value={x}>
              {x}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span>Event</span>
        <select value={s.event ?? ""} onChange={(e) => r.setEvent(e.target.value)} disabled={r.events.length === 0}>
          {r.events.map((e) => (
            <option key={e.event_name} value={e.event_name}>
              {e.round ? `R${e.round} · ` : ""}
              {e.event_name}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span>Session</span>
        <select
          value={s.session ?? ""}
          onChange={(e) => r.setSession(e.target.value)}
          disabled={r.sessions.length === 0}
        >
          {r.sessions.map((x) => (
            <option key={x.session_name} value={x.session_name}>
              {x.session_name} ({x.total_laps} laps)
            </option>
          ))}
        </select>
      </label>
      {showDriver && (
        <label>
          <span>Driver</span>
          <select value={s.driver ?? ""} onChange={(e) => r.setDriver(e.target.value)} disabled={r.drivers.length === 0}>
            {r.drivers.map((d) => (
              <option key={d.driver_code} value={d.driver_code}>
                {d.driver_code}
                {d.team ? ` · ${d.team}` : ""} ({d.valid_lap_count} valid laps)
              </option>
            ))}
          </select>
        </label>
      )}
      {r.loading && <span className="spinner small-spinner" role="status" aria-label="Loading options" />}
    </div>
  );
}
