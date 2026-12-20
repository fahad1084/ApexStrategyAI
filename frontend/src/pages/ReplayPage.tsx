import { useEffect, useMemo, useState } from "react";
import { api } from "../api/endpoints";
import { Card, LapAxis, StintBar, TyreChip } from "../components/Race";
import { outlineLengths as measureOutline, pointAlong, TrackOutline } from "../components/Track";
import { EmptyState, ErrorState, LoadingState, Note } from "../components/States";
import { useApi } from "../hooks/useApi";
import { useRaceSelection } from "../hooks/useRaceSelection";
import type { RaceReplay, TrackState } from "../types/api";
import { formatLapTime } from "../utils/format";
import { clock, lapEndTimes, leaderProgress, median, progressAt, timeForLeaderProgress } from "../utils/replay";

const SPEEDS = [0.1, 0.25, 0.5, 1, 2]; // laps of a typical leader lap per real second
const DEFAULT_SPEED = 0.25;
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

  // Race clock in seconds since the start; every car's position is derived from it.
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(DEFAULT_SPEED);

  // New race: back to the start, paused.
  useEffect(() => {
    setT(0);
    setPlaying(false);
  }, [season, event, session]);

  const total = data?.total_laps ?? 0;
  const ends = useMemo(() => (data ? lapEndTimes(data) : {}), [data]);
  const timelines = useMemo(() => Object.values(ends), [ends]);
  const raceEnd = useMemo(() => timelines.reduce((m, e) => Math.max(m, e[e.length - 1]), 0), [timelines]);
  const refLap = useMemo(() => (data ? median(data.laps.map((l) => l.leader_lap_time_seconds)) : 90), [data]);

  // Smooth playback: advance the race clock every animation frame.
  useEffect(() => {
    if (!playing || raceEnd <= 0) return;
    const rate = refLap * speed; // race seconds per real second
    let last = performance.now();
    let frame = requestAnimationFrame(function step(now) {
      const dt = Math.min((now - last) / 1000, 0.25); // ignore long pauses (hidden tab)
      last = now;
      setT((prev) => Math.min(raceEnd, prev + dt * rate));
      frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
  }, [playing, speed, refLap, raceEnd]);
  useEffect(() => {
    if (playing && t >= raceEnd) setPlaying(false);
  }, [t, raceEnd, playing]);

  const stints = useMemo(() => (data ? stintsByDriver(data) : {}), [data]);
  const outlineLengths = useMemo(() => (data?.circuit ? measureOutline(data.circuit.outline) : null), [data]);

  const leader = leaderProgress(timelines, t);
  // Lap the leader is driving; on the line itself it still counts as the lap just finished.
  const onLap = Math.min(Math.max(Math.ceil(leader - 1e-6), 1), total || 1);
  const completed = Math.min(Math.max(Math.floor(leader), 1), data?.laps.length || 1); // last finished lap
  const current = data?.laps[completed - 1];
  const live = data?.laps[Math.min(onLap, data.laps.length) - 1] ?? current;
  const retired = data && current
    ? data.drivers.filter((d) => d.status === "retired" && d.laps_completed < current.lap)
    : [];

  // Cars on track now: retired cars leave after their last lap; finishers park on the line.
  const cars = data
    ? data.drivers
      .filter((d) => (ends[d.driver_code]?.length ?? 0) > 1)
      .map((d) => {
        const e = ends[d.driver_code];
        const gone = d.status === "retired" && t > e[e.length - 1];
        return { code: d.driver_code, progress: progressAt(e, t), gone };
      })
      .filter((c) => !c.gone)
      .sort((a, b) => a.progress - b.progress) // leaders drawn last, on top
    : [];
  const topThree = new Set(cars.slice(-3).map((c) => c.code));

  return (
    <div className="page enter">
      <div className="title-row">
        <div>
          <h1>Race replay</h1>
          <p className="lead">
            Every car moves round the circuit on its own recorded lap times, with the running order after each lap.
            Press play or drag the race slider.
          </p>
        </div>
      </div>

      {!ready && !race.loading && !race.error && <EmptyState title="No race selected">Pick a season, race and session in the top bar.</EmptyState>}
      {replay.loading && !data && <LoadingState label="Rebuilding the running order…" skeleton={3} />}
      {replay.error && <ErrorState error={replay.error} onRetry={replay.reload} />}

      {data && current && live && (
        <>
          <div className="replay-grid">
            <Card title="Track" provenance="actual"
              actions={<span className={`pill state-${live.track_state}`}>{STATE_LABEL[live.track_state]}</span>}>
              {data.circuit && outlineLengths ? (
                <TrackOutline outline={data.circuit.outline} className="track"
                  label={`${data.circuit.name}, lap ${onLap}: ${[...topThree].reverse().join(", ")} leading`}>
                  {cars.map((car) => {
                    const p = pointAlong(data.circuit!.outline, outlineLengths, car.progress);
                    const me = car.code === driver;
                    return (
                      <g key={car.code} data-driver={car.code} className={`car${me ? " me" : ""}${topThree.has(car.code) ? " top" : ""}`}
                        transform={`translate(${p.x.toFixed(4)} ${p.y.toFixed(4)})`}>
                        <circle r={me ? 0.024 : 0.018} />
                        {(me || topThree.has(car.code)) && <text y={-0.035}>{car.code}</text>}
                      </g>
                    );
                  })}
                </TrackOutline>
              ) : (
                <svg className="track" viewBox="0 0 400 240" role="img"
                  aria-label={`Schematic track, lap ${onLap}: ${[...topThree].reverse().join(", ")} leading`}>
                  <ellipse cx={CX} cy={CY} rx={RX} ry={RY} className="track-line" />
                  <line x1={CX} y1={CY + RY - 12} x2={CX} y2={CY + RY + 12} className="track-start" />
                  {cars.map((car) => {
                    const p = pointOnTrack(car.progress);
                    const me = car.code === driver;
                    return (
                      <g key={car.code} data-driver={car.code} className={`car${me ? " me" : ""}${topThree.has(car.code) ? " top" : ""}`}
                        transform={`translate(${p.x.toFixed(2)} ${p.y.toFixed(2)})`}>
                        <circle r={me ? 7 : 5.5} />
                        {(me || topThree.has(car.code)) && <text y={-10}>{car.code}</text>}
                      </g>
                    );
                  })}
                </svg>
              )}
              <p className="muted small">
                {data.circuit
                  ? `${data.circuit.name}. Each car moves along the real outline on its own recorded lap times (position within a lap is interpolated, so pit stops show as a slower lap). ${data.circuit.oriented
                    ? "Cars start at the start/finish line (white dot) and run in the real racing direction, taken from the track as driven on a lap (MultiViewer circuit data)."
                    : "The start point and direction are approximate for this circuit."} Outline: bacinger/f1-circuits (MIT).`
                  : "Schematic, not the real circuit layout. Each car moves on its own recorded lap times."}
              </p>
            </Card>

            <Card title={`Running order · lap ${current.lap}/${data.total_laps}`} provenance="actual">
              <div className="row replay-controls">
                <button type="button" className="btn btn-primary btn-sm" onClick={() => {
                  if (!playing && t >= raceEnd) setT(0);
                  setPlaying((p) => !p);
                }}>
                  {playing ? "Pause" : t >= raceEnd ? "Replay" : "Play"}
                </button>
                <label className="check">
                  <span>Speed</span>
                  <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label="Replay speed">
                    {SPEEDS.map((s) => <option key={s} value={s}>{s} lap{s === 1 ? "" : "s"}/s</option>)}
                  </select>
                </label>
                <span className="mono small muted">Race time {clock(t)} · leader lap {formatLapTime(current.leader_lap_time_seconds)}</span>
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
              <span>Lap {onLap}/{data.total_laps} · race time {clock(t)}</span>
              <input type="range" min={0} max={total} step={0.01} value={Math.min(leader, total)}
                onChange={(e) => {
                  setPlaying(false);
                  setT(timeForLeaderProgress(timelines, raceEnd, Number(e.target.value)));
                }} aria-label="Replay lap" />
            </label>
            <div className="statebar" role="img" aria-label="Neutralised laps">
              {data.laps.filter((l) => l.track_state !== "green").map((l) => (
                <i key={l.lap} className={`state-${l.track_state}`} title={`Lap ${l.lap}: ${STATE_LABEL[l.track_state]}`}
                  style={{ left: `${((l.lap - 1) / data.total_laps) * 100}%`, width: `${100 / data.total_laps}%` }} />
              ))}
            </div>
            <div className="replay-stints" style={{ ["--cursor" as string]: String(Math.min(leader, total) / data.total_laps) }}>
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
