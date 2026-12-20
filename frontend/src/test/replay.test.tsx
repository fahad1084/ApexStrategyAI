import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RaceSelectionProvider } from "../hooks/useRaceSelection";
import { ReplayPage } from "../pages/ReplayPage";
import type { RaceReplay, ReplayCar } from "../types/api";
import { lapEndTimes, progressAt, timeForLeaderProgress } from "../utils/replay";

function car(code: string, position: number, cumulative: number, gap: number, extra: Partial<ReplayCar> = {}): ReplayCar {
  return {
    driver_code: code, position, cumulative_seconds: cumulative, gap_to_leader_seconds: gap,
    interval_seconds: position === 1 ? null : 1, lap_time_seconds: 90, lap_time_estimated: false,
    compound: "MEDIUM", tyre_life: 2, pit_in: false, pit_out: false, ...extra,
  };
}

const REPLAY: RaceReplay = {
  season: 2023, event_name: "Bahrain Grand Prix", session_name: "Race", total_laps: 3,
  drivers: [
    { driver_code: "VER", team: "Red Bull", laps_completed: 3, status: "finished", estimated_laps: [] },
    { driver_code: "HAM", team: "Mercedes", laps_completed: 3, status: "finished", estimated_laps: [2] },
    { driver_code: "ALO", team: "Aston Martin", laps_completed: 1, status: "retired", estimated_laps: [] },
  ],
  laps: [
    { lap: 1, track_state: "green", leader_lap_time_seconds: 95,
      order: [car("VER", 1, 95, 0), car("ALO", 2, 95.8, 0.8), car("HAM", 3, 96.5, 1.5)] },
    { lap: 2, track_state: "sc", leader_lap_time_seconds: 120,
      order: [car("VER", 1, 215, 0, { pit_in: true }), car("HAM", 2, 217.1, 2.1, { lap_time_estimated: true })] },
    { lap: 3, track_state: "green", leader_lap_time_seconds: 92,
      order: [car("HAM", 1, 307, 0), car("VER", 2, 311.25, 4.25, { compound: "HARD", pit_out: true, tyre_life: 1 })] },
  ],
  estimated_lap_times: 1,
  notes: ["No circuit geometry is in the dataset: the track view is a schematic, not the real layout."],
};

function json(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) } as Response);
}

function mockApi() {
  return vi.fn((url: string) => {
    const u = new URL(url);
    if (u.pathname.endsWith("/seasons")) return json({ seasons: [2023], source: { name: "sample", description: "", is_sample: true, lap_count: 1, available: true } });
    if (u.pathname.endsWith("/events")) return json({ season: 2023, events: [{ season: 2023, round: 1, event_name: "Bahrain Grand Prix", event_date: null }] });
    if (u.pathname.endsWith("/sessions")) return json({ sessions: [{ session_name: "Race", total_laps: 3, drivers: 3, weather_available: true, compound_data_available: true }] });
    if (u.pathname.endsWith("/drivers")) return json({ drivers: ["VER", "HAM", "ALO"].map((d) => ({ driver_code: d, team: null, lap_count: 3, valid_lap_count: 2 })) });
    if (u.pathname.endsWith("/replay")) return json(REPLAY);
    return json({ error: { code: "not_found", message: "unexpected" } }, 404);
  });
}

describe("ReplayPage", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal("fetch", mockApi());
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows the running order for the chosen lap, retirements and track state", async () => {
    render(
      <MemoryRouter initialEntries={["/replay"]}>
        <RaceSelectionProvider>
          <ReplayPage />
        </RaceSelectionProvider>
      </MemoryRouter>,
    );

    const order = (await screen.findByText("Running order · lap 1/3")).closest("section")!;
    let rows = within(order).getAllByRole("row").slice(1);
    expect(rows.map((r) => within(r).getAllByRole("cell")[1].textContent)).toEqual(["VER", "ALO", "HAM"]);
    expect(screen.getByText("Green flag")).toBeInTheDocument();

    fireEvent.change(screen.getByRole("slider", { name: "Replay lap" }), { target: { value: "2" } });
    expect(screen.getByText("Running order · lap 2/3")).toBeInTheDocument();
    expect(screen.getByText("Safety car")).toBeInTheDocument();
    expect(within(order).getByText("Pit")).toBeInTheDocument();
    expect(within(order).getByText(/Retired after lap 1/)).toBeInTheDocument();
    expect(within(order).getByText(/^~/)).toBeInTheDocument(); // estimated lap time is marked

    fireEvent.change(screen.getByRole("slider", { name: "Replay lap" }), { target: { value: "3" } });
    rows = within(order).getAllByRole("row").slice(1);
    expect(within(rows[0]).getAllByRole("cell")[1].textContent).toBe("HAM");
    expect(within(rows[1]).getByText("+4.250")).toBeInTheDocument();
    expect(screen.getAllByText(/schematic, not the real/i).length).toBeGreaterThan(0);
  });

  it("moves cars on their own lap times and takes retired cars off the track", async () => {
    const { container } = render(
      <MemoryRouter initialEntries={["/replay"]}>
        <RaceSelectionProvider>
          <ReplayPage />
        </RaceSelectionProvider>
      </MemoryRouter>,
    );
    await screen.findByText("Running order · lap 1/3");
    const drawn = () => Array.from(container.querySelectorAll("g.car")).map((g) => g.getAttribute("data-driver"));
    const where = (code: string) => container.querySelector(`g.car[data-driver="${code}"]`)!.getAttribute("transform");
    expect(drawn().sort()).toEqual(["ALO", "HAM", "VER"]); // all on the grid at the start

    const slider = screen.getByRole("slider", { name: "Replay lap" });
    fireEvent.change(slider, { target: { value: "1.5" } });
    const halfway = where("VER");
    expect(screen.getByText(/Lap 2\/3/)).toBeInTheDocument();
    fireEvent.change(slider, { target: { value: "1.75" } });
    expect(where("VER")).not.toBe(halfway); // the leader drives round the track
    expect(drawn()).not.toContain("ALO"); // retired after lap 1
  });
});

describe("replay race clock", () => {
  const ends = lapEndTimes(REPLAY);

  it("builds each driver's lap end times from the cumulative times", () => {
    expect(ends.VER).toEqual([0, 95, 215, 311.25]);
    expect(ends.ALO).toEqual([0, 95.8]);
  });

  it("interpolates progress within a lap and stops at the last lap", () => {
    expect(progressAt(ends.VER, 0)).toBe(0);
    expect(progressAt(ends.VER, 47.5)).toBeCloseTo(0.5);
    expect(progressAt(ends.VER, 155)).toBeCloseTo(1.5);
    expect(progressAt(ends.VER, 1000)).toBe(3);
  });

  it("finds the race time at which the leader reaches a lap", () => {
    const timelines = Object.values(ends);
    expect(timeForLeaderProgress(timelines, 311.25, 2)).toBeCloseTo(215, 3); // VER finishes lap 2 first
    expect(timeForLeaderProgress(timelines, 311.25, 3)).toBeCloseTo(307, 3); // HAM finishes first
  });
});
