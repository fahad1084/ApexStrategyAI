import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RaceSelectionProvider } from "../hooks/useRaceSelection";
import { CircuitsPage } from "../pages/CircuitsPage";
import { SeasonReviewPage } from "../pages/SeasonReviewPage";
import { TrendsPage } from "../pages/TrendsPage";
import type { CircuitGuide, CircuitProfile, SeasonReview, SeasonTrends } from "../types/api";

const REVIEW: SeasonReview = {
  season: 2023, scheduled_races: 2, completed_races: 2, complete: true,
  champion: { position: 1, code: "VER", driver: "Max Verstappen", team: "Red Bull", points: 50, wins: 2 },
  constructors_champion: { position: 1, team: "Red Bull", points: 86, wins: 2 },
  leader: { position: 1, code: "VER", driver: "Max Verstappen", team: "Red Bull", points: 50, wins: 2 },
  drivers: [
    { position: 1, code: "VER", driver: "Max Verstappen", team: "Red Bull", points: 50, wins: 2, podiums: 2, poles: 1, dnfs: 0, starts: 2, sprint_wins: 0, best_finish: 1 },
    { position: 2, code: "PER", driver: "Sergio Pérez", team: "Red Bull", points: 36, wins: 0, podiums: 2, poles: 1, dnfs: 0, starts: 2, sprint_wins: 0, best_finish: 2 },
  ],
  constructors: [{ position: 1, team: "Red Bull", points: 86, wins: 2 }],
  winners: [
    { round: 1, race_name: "Bahrain Grand Prix", date: "2023-03-05", winner: "VER", winner_name: "Max Verstappen", team: "Red Bull", podium: ["VER", "PER", "ALO"], pole: "VER", from_pole: true, had_sprint: false },
    { round: 2, race_name: "Saudi Arabian Grand Prix", date: "2023-03-19", winner: "PER", winner_name: "Sergio Pérez", team: "Red Bull", podium: ["PER", "VER", "ALO"], pole: "PER", from_pole: true, had_sprint: false },
  ],
  different_winners: 2,
  progression: { drivers: ["VER", "PER"], names: { VER: "Max Verstappen", PER: "Sergio Pérez" }, rounds: [{ round: 1, VER: 25, PER: 18 }, { round: 2, VER: 50, PER: 36 }] },
  source: "Jolpica F1 API.", fetched_at: "2026-12-20T00:00:00+00:00",
};

const TRENDS: SeasonTrends = {
  season: 2023,
  races: [{
    round: 1, event_name: "Bahrain Grand Prix", event_date: "2023-03-05", total_laps: 57, classified_drivers: 6,
    stops: { "0": 0, "1": 1, "2": 4, "3+": 1 }, most_common_order: "S-H-H", orders: [{ order: "S-H-H", drivers: 3 }],
    median_first_stop_share: 0.25, sc_laps: 0, vsc_laps: 2, red_flag: false,
  }],
  summary: { races: 1, classified_starts: 6, stop_share: { "0": 0, "1": 0.167, "2": 0.667, "3+": 0.167 }, average_stops: 2, races_with_safety_car: 0, races_with_vsc: 1 },
  tyre_usage: [{ compound: "HARD", laps: 200, share: 0.6 }, { compound: "SOFT", laps: 134, share: 0.4 }],
  teammates: [{ team: "Red Bull", driver_a: "PER", driver_b: "VER", races: 1, a_faster: 0, b_faster: 1, median_gap_seconds: 0.4 }],
  notes: ["Strategy counts use drivers who completed at least 90% of the race distance."],
};

const OUTLINE: [number, number][] = [[0, 0], [1, 0], [1, 0.5], [0, 0.5]];
function circuit(id: string, name: string, country: string): CircuitProfile {
  return {
    circuit_id: id, name, locality: name.split(" ")[0], country, length_m: 5000, outline: OUTLINE, seasons: [2022, 2023],
    last_season: 2023, races: 2, typical_laps: 57, average_stops: 1.8, one_stop_share: 0.3,
    common_orders: [{ order: "M-H", drivers: 10 }], median_first_stop_share: 0.3, safety_car_rate: 0.5, vsc_rate: 0, red_flags: 0,
  };
}
const GUIDE: CircuitGuide = {
  circuits: [circuit("bahrain", "Bahrain International Circuit", "Bahrain"), circuit("monza", "Monza Circuit", "Italy")],
  next_season: { season: 2027, published: false, calendar: [] },
  notes: ["Outlines: bacinger/f1-circuits (MIT licence)."],
};

function json(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) } as Response);
}

function mockApi() {
  return vi.fn((url: string) => {
    const u = new URL(url);
    if (u.pathname.endsWith("/seasons")) return json({ seasons: [2023], source: { name: "sample", description: "", is_sample: true, lap_count: 1, available: true } });
    if (u.pathname.endsWith("/events")) return json({ season: 2023, events: [{ season: 2023, round: 1, event_name: "Bahrain Grand Prix", event_date: null }] });
    if (u.pathname.endsWith("/sessions")) return json({ sessions: [{ session_name: "Race", total_laps: 57, drivers: 2, weather_available: true, compound_data_available: true }] });
    if (u.pathname.endsWith("/drivers")) return json({ drivers: [{ driver_code: "VER", team: null, lap_count: 57, valid_lap_count: 50 }] });
    if (u.pathname.endsWith("/season/review")) return json(REVIEW);
    if (u.pathname.endsWith("/trends")) return json(TRENDS);
    if (u.pathname.endsWith("/circuits")) return json(GUIDE);
    return json({ error: { code: "not_found", message: "unexpected" } }, 404);
  });
}

function renderPage(page: React.ReactNode, path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <RaceSelectionProvider>{page}</RaceSelectionProvider>
    </MemoryRouter>,
  );
}

describe("season pages", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal("fetch", mockApi());
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  });
  afterEach(() => vi.unstubAllGlobals());

  it("season review shows the champions, standings and every winner", async () => {
    renderPage(<SeasonReviewPage />, "/season");
    expect(await screen.findByText("2023 season review")).toBeInTheDocument();
    expect(await screen.findByText("Drivers' champion")).toBeInTheDocument();
    expect(screen.getByText("Max Verstappen · 50 pts")).toBeInTheDocument();
    const drivers = screen.getByText("Drivers' standings").closest("section")!;
    expect(within(drivers).getAllByRole("row")).toHaveLength(3); // header + 2 drivers
    const races = screen.getByText("Race by race").closest("section")!;
    expect(within(races).getByText("Saudi Arabian Grand Prix")).toBeInTheDocument();
    expect(within(races).getByText("PER · VER · ALO")).toBeInTheDocument();
    expect(screen.queryByText(/Season in progress/)).not.toBeInTheDocument();
  });

  it("strategy trends shows stops, tyre usage and teammate pace", async () => {
    renderPage(<TrendsPage />, "/trends");
    expect(await screen.findByText("2023 strategy trends")).toBeInTheDocument();
    expect(await screen.findByText("Average stops")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Hard 60\.0%, Soft 40\.0%/ })).toBeInTheDocument();
    const mates = screen.getByText("Teammate pace").closest("section")!;
    // The faster driver (VER, median gap +0.4 s for PER) is listed first.
    expect(within(mates).getByText("VER")).toBeInTheDocument();
    expect(within(mates).getByText("0.400 s")).toBeInTheDocument();
    const races = screen.getByText("Race by race").closest("section")!;
    expect(within(races).getByText("1 / 4 / 1")).toBeInTheDocument();
  });

  it("circuit guide shows a map per circuit and filters by name", async () => {
    renderPage(<CircuitsPage />, "/circuits");
    expect(await screen.findByText("Bahrain International Circuit")).toBeInTheDocument();
    expect(screen.getByText(/The 2027 calendar isn/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Outline of Monza Circuit" })).toBeInTheDocument();

    await userEvent.type(screen.getByRole("searchbox"), "italy");
    expect(screen.queryByText("Bahrain International Circuit")).not.toBeInTheDocument();
    expect(screen.getByText("Monza Circuit")).toBeInTheDocument();

    await userEvent.clear(screen.getByRole("searchbox"));
    await userEvent.type(screen.getByRole("searchbox"), "nowhere");
    expect(screen.getByText("No circuit matches")).toBeInTheDocument();
  });
});
