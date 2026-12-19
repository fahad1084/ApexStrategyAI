import { useEffect, useMemo, useState } from "react";
import { api } from "../api/endpoints";
import { Card, LapAxis, StintBar, TyreChip } from "../components/Race";
import { outlineLengths as measureOutline, pointAlong, TrackOutline } from "../components/Track";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import type { RaceReplay, TrackState } from "../types/api";
import { formatLapTime } from "../utils/format";
import { prefersReducedMotion } from "../utils/tokens";

const SPEEDS = [0.5, 1, 2, 4]; // laps per second
const STATE_LABEL: Record<TrackState, string> = {
  green: "Green flag", yellow: "Yellow flag", vsc: "Virtual safety car", sc: "Safety car", red: "Red flag",
};

// Schematic track: an ellipse in a 400 x 240 box, start/finish line at the bottom centre.
const CX = 200, CY = 120, RX = 170, RY = 92;
function pointOnTrack(fraction: number): { x: number; y: number } {
  // fraction 0 = start/finish line, increasing in the direction of travel (clockwise on screen).
  const a = Math.PI / 2 - 2 * Math.PI * fraction;
  return { x: CX + RX * Math.cos(a), y: CY + RY * Math.sin(a) };
}

type Stint = { stint_number: number; compound: string | null; start_lap: number; end_lap: number };

/** Each driver's stints, rebuilt from the per-lap compound and pit flags in the replay. */
function stintsByDriver(replay: RaceReplay): Record<string, Stint[]> {
  const out: Record<string, Stint[]> = {};
  for (const lap of replay.laps) {
    for (const car of lap.order) {
      const list = (out[car.driver_code] ??= []);
      const cur = list.at(-1);
      const newStint = !cur || car.pit_out || (car.compound && cur.compound && car.compound !== cur.compound);
      if (newStint) list.push({ stint_number: list.length + 1, compound: car.compound, start_lap: lap.lap, end_lap: lap.lap });
      else {
        cur!.end_lap = lap.lap;
        cur!.compound ??= car.compound;
      }
    }
  }
  return out;
}

function gapText(seconds: number | null, leaderLap: number): string {
  if (seconds === null) return "—";
  if (seconds >= leaderLap) return `+${Math.floor(seconds / leaderLap)} lap${seconds >= 2 * leaderLap ? "s" : ""}`;
  return `+${seconds.toFixed(3)}`;
}

export function ReplayPage() {
  const race = useRaceSelection();
  const { season, event, session, driver } = race.selection;
  const ready = season !== null && !!event && !!session;
  const replay = useApi((s) => api.replay(season!, event!, session!, s), [season, event, session], ready);
  const data = replay.data && replay.data.season === season && replay.data.event_name === event ? replay.data : null;

  const [lap, setLap] = useState(1);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const motion = !prefersReducedMotion();

  // New race: back to lap 1, paused.
  useEffect(() => {
    setLap(1);
    setPlaying(false);
  }, [season, event, session]);

  const total = data?.total_laps ?? 0;
  useEffect(() => {
    if (!playing || !total) return;
    const id = setInterval(() => setLap((l) => (l >= total ? l : l + 1)), 1000 / speed);
    return () => clearInterval(id);
  }, [playing, speed, total]);
  useEffect(() => {
    if (playing && lap >= total) setPlaying(false);
  }, [lap, total, playing]);

  const stints = useMemo(() => (data ? stintsByDriver(data) : {}), [data]);
  const outlineLengths = useMemo(() => (data?.circuit ? measureOutline(data.circuit.outline) : null), [data]);
  const current = data?.laps[Math.min(lap, data.laps.length) - 1];
  const retired = data && current
    ? data.drivers.filter((d) => d.status === "retired" && d.laps_completed < current.lap)
    : [];
  const stepMs = 1000 / speed;

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Race replay</h1>
          <p className="lead">
            The running order after every lap, rebuilt from the recorded lap times. Press play or drag the lap slider.
          </p>
        </div>
      </div>

      {!ready && !race.loading && !race.error && <EmptyState title="No race selected">Pick a season, race and session in the top bar.</EmptyState>}
      {replay.loading && !data && <LoadingState label="Rebuilding the running order…" skeleton={3} />}
      {replay.error && <ErrorState error={replay.error} onRetry={replay.reload} />}

      {data && current && (
        <>
          <div className="replay-grid">
            <Card title="Track" provenance="actual"
              actions={<span className={`pill state-${current.track_state}`}>{STATE_LABEL[current.track_state]}</span>}>
              {data.circuit && outlineLengths ? (
                <TrackOutline outline={data.circuit.outline} className="track"
                  label={`${data.circuit.name}, lap ${current.lap}: ${current.order.slice(0, 3).map((c) => c.driver_code).join(", ")} leading`}>
                  {[...current.order].reverse().map((car) => {
                    const behind = (car.gap_to_leader_seconds % current.leader_lap_time_seconds) / current.leader_lap_time_seconds;
                    const p = pointAlong(data.circuit!.outline, outlineLengths, -behind);
                    const me = car.driver_code === driver;
                    const top = car.position <= 3;
                    return (
                      <g key={car.driver_code} className={`car${me ? " me" : ""}${top ? " top" : ""}`}
                        style={{ transform: `translate(${p.x}px, ${p.y}px)`, transition: motion ? `transform ${Math.min(stepMs, 900)}ms linear` : undefined }}>
                        <circle r={me ? 0.024 : 0.018} />
                        {(me || top) && <text y={-0.035}>{car.driver_code}</text>}
                      </g>
                    );
                  })}
                </TrackOutline>
              ) : (
                <svg className="track" viewBox="0 0 400 240" role="img"
                  aria-label={`Schematic track, lap ${current.lap}: ${current.order.slice(0, 3).map((c) => c.driver_code).join(", ")} leading`}>
                  <ellipse cx={CX} cy={CY} rx={RX} ry={RY} className="track-line" />
                  <line x1={CX} y1={CY + RY - 12} x2={CX} y2={CY + RY + 12} className="track-start" />
                  {[...current.order].reverse().map((car) => {
                    const behind = (car.gap_to_leader_seconds % current.leader_lap_time_seconds) / current.leader_lap_time_seconds;
                    const p = pointOnTrack(-behind);
                    const me = car.driver_code === driver;
                    const top = car.position <= 3;
                    return (
                      <g key={car.driver_code} className={`car${me ? " me" : ""}${top ? " top" : ""}`}
                        style={{ transform: `translate(${p.x}px, ${p.y}px)`, transition: motion ? `transform ${Math.min(stepMs, 900)}ms linear` : undefined }}>
                        <circle r={me ? 7 : 5.5} />
                        {(me || top) && <text y={-10}>{car.driver_code}</text>}
                      </g>
                    );
                  })}
                </svg>
              )}
              <p className="muted small">
                {data.circuit
                  ? `${data.circuit.name}. Cars are placed along the real outline by their time gap to the leader at the end of the lap; the start point and direction are approximate. Outline: bacinger/f1-circuits (MIT).`
                  : "Schematic, not the real circuit layout. Cars are placed by their time gap to the leader at the end of the lap."}
              </p>
            </Card>

            <Card title={`Running order · lap ${current.lap}/${data.total_laps}`} provenance="actual">
              <div className="row replay-controls">
                <button type="button" className="btn btn-primary btn-sm" onClick={() => {
                  if (!playing && lap >= total) setLap(1);
                  setPlaying((p) => !p);
                }}>
                  {playing ? "Pause" : lap >= total ? "Replay" : "Play"}
                </button>
                <label className="check">
                  <span>Speed</span>
                  <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label="Replay speed">
                    {SPEEDS.map((s) => <option key={s} value={s}>{s} lap{s === 1 ? "" : "s"}/s</option>)}
                  </select>
                </label>
                <span className="mono small muted">Leader lap {formatLapTime(current.leader_lap_time_seconds)}</span>
              </div>
              <div className="tw tall">
                <table>
                  <thead>
                    <tr><th className="n">Pos</th><th>Driver</th><th className="n">Gap</th><th className="n">Int.</th>
                      <th>Tyre</th><th className="n">Last lap</th></tr>
                  </thead>
                  <tbody>
                    {current.order.map((c) => (
                      <tr key={c.driver_code} className={c.driver_code === driver ? "row-active" : ""}>
                        <td className="n">{c.position}</td>
                        <td>
                          <b className="mono">{c.driver_code}</b>
                          {c.pit_in && <span className="tag pit-tag">Pit</span>}
                        </td>
                        <td className="n">{c.position === 1 ? "Leader" : gapText(c.gap_to_leader_seconds, current.leader_lap_time_seconds)}</td>
                        <td className="n">{c.interval_seconds === null ? "—" : `+${c.interval_seconds.toFixed(3)}`}</td>
                        <td><span className="tyre-label"><TyreChip compound={c.compound} />{c.tyre_life ?? ""}</span></td>
                        <td className="n" title={c.lap_time_estimated ? "Lap time missing in the data; estimated from the field" : undefined}>
                          {c.lap_time_estimated ? "~" : ""}{formatLapTime(c.lap_time_seconds)}
                        </td>
                      </tr>
                    ))}
                    {retired.map((d) => (
                      <tr key={d.driver_code} className="row-muted">
                        <td className="n">—</td><td><b className="mono">{d.driver_code}</b></td>
                        <td className="n" colSpan={4}>Retired after lap {d.laps_completed}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>

          <Card title="Lap axis" provenance="actual">
            <label>
              <span>Lap {current.lap}</span>
              <input type="range" min={1} max={data.total_laps} value={lap}
                onChange={(e) => { setPlaying(false); setLap(Number(e.target.value)); }} aria-label="Replay lap" />
            </label>
            <div className="statebar" role="img" aria-label="Neutralised laps">
              {data.laps.filter((l) => l.track_state !== "green").map((l) => (
                <i key={l.lap} className={`state-${l.track_state}`} title={`Lap ${l.lap}: ${STATE_LABEL[l.track_state]}`}
                  style={{ left: `${((l.lap - 1) / data.total_laps) * 100}%`, width: `${100 / data.total_laps}%` }} />
              ))}
            </div>
            <div className="replay-stints" style={{ ["--cursor" as string]: String((current.lap - 0.5) / data.total_laps) }}>
              {data.drivers.map((d) => (
                <div key={d.driver_code} className="tl">
                  <span className={`tl-label${d.driver_code === driver ? " me" : ""}`}>{d.driver_code}</span>
                  {stints[d.driver_code]?.length
                    ? <StintBar stints={stints[d.driver_code]} totalLaps={data.total_laps} axis={false} />
                    : <span className="muted small">No laps</span>}
                </div>
              ))}
              <div className="tl"><span /><LapAxis totalLaps={data.total_laps} /></div>
            </div>
            <p className="muted small">
              Hatched marks above the bars: yellow, VSC, safety-car and red-flag laps recorded in the timing data.
              {data.estimated_lap_times > 0 && ` ${data.estimated_lap_times} missing lap times were estimated from the field (shown with ~).`}
            </p>
          </Card>

          {data.notes.length > 0 && <Note>{data.notes.join(" ")}</Note>}
        </>
      )}
    </div>
  );
}
