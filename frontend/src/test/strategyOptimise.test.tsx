import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RaceSelectionProvider } from "../hooks/useRaceSelection";
import { StrategyPage } from "../pages/StrategyPage";
import type { PlanResult, StrategyOptimisation } from "../types/api";

function json(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) } as Response);
}

function plan(name: string, compounds: string[], pitLaps: number[], total: number, rank: number): PlanResult {
  const ends = [...pitLaps, 57];
  return {
    name, stops: pitLaps.length, compounds, pit_laps: pitLaps, pit_laps_mode: "searched", candidates_evaluated: 21,
    stints: compounds.map((c, i) => ({ stint_number: i + 1, compound: c, start_lap: i ? ends[i - 1] + 1 : 1, end_lap: ends[i], laps: ends[i] - (i ? ends[i - 1] : 0) })),
    predicted_driving_time_seconds: total - 22 * pitLaps.length, total_pit_loss_seconds: 22 * pitLaps.length,
    estimated_total_time_seconds: total, first_simulated_lap: 2, lap_times_seconds: [], dry_plan: true,
    alternatives: [], candidate_spread_seconds: 4, rank, delta_to_best_seconds: total - 5000,
  };
}

const OPTIMISED: StrategyOptimisation = {
  season: 2023, event_name: "Bahrain Grand Prix", session_name: "Race", driver_code: "VER", total_laps: 57,
  estimator: { name: "neural", description: "GRU rollout" }, pit_loss_seconds: 22, min_stint_laps: 8,
  base_pace: { seconds: 96, laps_used: [2, 3, 4], compound: "SOFT", mean_tyre_life: 3, track_temp_c: 30, note: "" },
  plans: [plan("Hard → Medium", ["HARD", "MEDIUM"], [38], 5000, 1), plan("Medium → Hard", ["MEDIUM", "HARD"], [20], 5003.4, 2)],
  best_plan: "Hard → Medium", best_plan_label: "Fastest plan found by the search under these assumptions",
  historical_reference: { label: "", stints: [], pit_laps: [] }, assumptions: [], warnings: [], run_id: null,
  search: { stops: [1, 2], compound_orders_evaluated: 30, candidates_evaluated: 4236, candidate_step: 2 },
};

function mockApi() {
  return vi.fn((url: string, init?: RequestInit) => {
    const u = new URL(url);
    if (u.pathname.endsWith("/seasons")) return json({ seasons: [2023], source: { name: "sample", description: "", is_sample: true, lap_count: 1, available: true } });
    if (u.pathname.endsWith("/events")) return json({ season: 2023, events: [{ season: 2023, round: 1, event_name: "Bahrain Grand Prix", event_date: null }] });
    if (u.pathname.endsWith("/sessions")) return json({ sessions: [{ session_name: "Race", total_laps: 57, drivers: 1, weather_available: true, compound_data_available: true }] });
    if (u.pathname.endsWith("/drivers")) return json({ drivers: [{ driver_code: "VER", team: null, lap_count: 57, valid_lap_count: 50 }] });
    if (u.pathname.endsWith("/strategies/optimise") && init?.method === "POST") return json(OPTIMISED);
    if (u.pathname.endsWith("/strategies")) return json({ total: 0, limit: 50, offset: 0, runs: [] });
    return json({ error: { code: "not_found", message: "unexpected" } }, 404);
  });
}

describe("StrategyPage: Find fastest plan", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  });
  afterEach(() => vi.unstubAllGlobals());

  it("searches with the current assumptions, shows the winner and adds it to the plans", async () => {
    const fetchMock = mockApi();
    vi.stubGlobal("fetch", fetchMock);
    render(
      <MemoryRouter initialEntries={["/strategy"]}>
        <RaceSelectionProvider>
          <StrategyPage />
        </RaceSelectionProvider>
      </MemoryRouter>,
    );

    const button = await screen.findByRole("button", { name: "Find fastest plan" });
    await waitFor(() => expect(button).toBeEnabled()); // enabled once the race context has loaded
    await userEvent.click(button);

    const card = (await screen.findByText("Fastest plan found")).closest("section")!;
    expect(within(card).getAllByText("Hard → Medium").length).toBeGreaterThan(0);
    expect(within(card).getByText(/Searched 4,236 1- and 2-stop plans across 30 dry compound orders/)).toBeInTheDocument();

    const call = fetchMock.mock.calls.find(([url]) => String(url).includes("/strategies/optimise"))!;
    const body = JSON.parse(String(call[1]!.body));
    expect(body).toMatchObject({ driver_code: "VER", stops: [1, 2], candidate_step: 2, pit_loss_seconds: 22 });

    // With a safety-car scenario, the search request carries it.
    await userEvent.click(screen.getByRole("checkbox", { name: /Add a safety-car period/ }));
    const start = screen.getByRole("spinbutton", { name: "Starts on lap" });
    await userEvent.clear(start);
    await userEvent.type(start, "30");
    await userEvent.click(screen.getByRole("button", { name: "Find fastest plan" }));
    await waitFor(() => expect(fetchMock.mock.calls.filter(([u]) => String(u).includes("/strategies/optimise")).length).toBe(2));
    const second = fetchMock.mock.calls.filter(([u]) => String(u).includes("/strategies/optimise"))[1];
    expect(JSON.parse(String(second[1]!.body)).safety_car).toEqual({ start_lap: 30, laps: 4, pit_loss_factor: 0.5 });

    await userEvent.click(within(card).getByRole("button", { name: "Add to my plans" }));
    const added = screen.getByRole("textbox", { name: "Plan 3 name" }) as HTMLInputElement;
    expect(added.value).toBe("Hard → Medium");
    expect(screen.getAllByDisplayValue("38").length).toBeGreaterThan(0);
  });
});
