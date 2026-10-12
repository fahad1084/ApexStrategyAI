import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RaceSelectionProvider } from "../hooks/useRaceSelection";
import { DriverComparisonPage } from "../pages/DriverComparisonPage";
import { buildLapRows, lapRanges } from "../components/ComparisonCharts";
import type { DriverComparison } from "../types/api";
import { assignSlots, reconcileSelection, toggleDriver } from "../utils/driverSelection";

describe("driver selection helpers", () => {
  it("toggles within the 2-4 limits", () => {
    expect(toggleDriver(["VER", "NOR"], "LEC")).toEqual(["VER", "NOR", "LEC"]);
    expect(toggleDriver(["VER", "NOR"], "NOR")).toEqual(["VER", "NOR"]); // cannot go below 2
    expect(toggleDriver(["A", "B", "C", "D"], "E")).toEqual(["A", "B", "C", "D"]); // cannot exceed 4
    expect(toggleDriver(["A", "B", "C"], "B")).toEqual(["A", "C"]);
  });

  it("reconciles with the drivers available in a new session", () => {
    expect(reconcileSelection(["VER", "XXX"], ["HAM", "VER", "NOR"])).toEqual(["VER", "HAM"]);
    expect(reconcileSelection([], ["HAM", "VER"])).toEqual(["HAM", "VER"]);
  });

  it("keeps colours attached to drivers when others are removed", () => {
    const a = assignSlots({}, ["VER", "NOR", "LEC"]);
    expect(a).toEqual({ VER: 0, NOR: 1, LEC: 2 });
    const b = assignSlots(a, ["VER", "LEC"]);
    expect(b).toEqual({ VER: 0, LEC: 2 }); // LEC not repainted
    expect(assignSlots(b, ["VER", "LEC", "HAM"]).HAM).toBe(1); // takes freed slot
  });
});

const COMPARISON: DriverComparison = {
  season: 2023, event_name: "Bahrain Grand Prix", session_name: "Race", total_laps: 3, reference_driver: "VER",
  drivers: ["VER", "HAM"].map((c, i) => ({
    driver_code: c, team: null, laps_completed: 3, laps_with_time: 3, missing_lap_times: 0, laps_not_completed: 0,
    valid_laps: 2 - i, excluded_laps: 1 + i, exclusions: { first_lap: 1 }, mean_lap_seconds: 95 + i,
    median_lap_seconds: 95 + i, best_lap_seconds: 94.5 + i, std_lap_seconds: null, pit_stop_count: 0, pit_laps: [],
    pit_count_reliable: true, finished_all_laps: true, compound_data_complete: i === 0, tyre_life_data_complete: true,
    stints: [{ stint_number: 1, compound: i === 0 ? "SOFT" : null, start_lap: 1, end_lap: 3, laps: 3, valid_laps: 2,
      start_tyre_life: 1, median_valid_lap_seconds: 95 }],
  })),
  laps: [1, 2, 3].map((n) => ({
    lap_number: n,
    drivers: {
      VER: { lap_time_seconds: 95 + n * 0.1, is_valid: n > 1, exclusion_reason: n > 1 ? null : "first_lap", compound: "SOFT", tyre_life: n, pit_in: false, pit_out: false },
      HAM: n === 3 ? null : { lap_time_seconds: 96, is_valid: n === 2, exclusion_reason: n === 2 ? null : "first_lap", compound: null, tyre_life: null, pit_in: false, pit_out: false },
    },
  })),
  pace_delta: [{ lap_number: 2, deltas: { HAM: 0.8 } }],
  pace_delta_summary: { HAM: { comparable_laps: 1, mean_delta_seconds: 0.8, median_delta_seconds: 0.8 } },
  neutralised_laps: [],
  definitions: { statistics: "Representative laps only.", best_lap: "Best is not race pace.", pit_stops: "Completed stops.", pace_delta: "Positive = slower." },
  warnings: ["HAM: tyre compound missing on some laps."],
};

describe("comparison chart data", () => {
  it("separates representative, excluded and missing laps", () => {
    const rows = buildLapRows(COMPARISON, ["VER", "HAM"]);
    expect(rows[0].VER).toBeNull(); // lap 1 excluded -> not on the line
    expect(rows[0]["VER__x"]).toBeCloseTo(95.1); // ...but shown as excluded marker
    expect(rows[1].HAM).toBe(96);
    expect(rows[2].HAM).toBeNull(); // missing lap -> neither line nor marker
    expect(rows[2]["HAM__x"]).toBeNull();
  });

  it("groups contiguous neutralised laps", () => {
    expect(lapRanges([8, 6, 7, 12])).toEqual([[6, 8], [12, 12]]);
  });
});

function json(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) } as Response);
}

function mockApi(compare: () => Promise<Response>) {
  return vi.fn((url: string) => {
    const u = new URL(url);
    if (u.pathname.endsWith("/seasons")) return json({ seasons: [2023], source: { name: "sample", description: "", is_sample: true, lap_count: 1, available: true } });
    if (u.pathname.endsWith("/events")) return json({ season: 2023, events: [{ season: 2023, round: 1, event_name: "Bahrain Grand Prix", event_date: null }] });
    if (u.pathname.endsWith("/sessions")) return json({ sessions: [{ session_name: "Race", total_laps: 3, drivers: 3, weather_available: true, compound_data_available: true }] });
    if (u.pathname.endsWith("/drivers/compare")) return compare();
    if (u.pathname.endsWith("/drivers"))
      return json({ drivers: ["VER", "HAM", "ALO"].map((d) => ({ driver_code: d, team: null, lap_count: 3, valid_lap_count: 2 })) });
    return json({ error: { code: "not_found", message: "unexpected" } }, 404);
  });
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/compare?drivers=VER,HAM"]}>
      <RaceSelectionProvider>
        <DriverComparisonPage />
      </RaceSelectionProvider>
    </MemoryRouter>,
  );
}

describe("DriverComparisonPage", () => {
  beforeEach(() => {
    localStorage.clear();
    // Recharts' ResponsiveContainer needs ResizeObserver, which jsdom lacks.
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  });
  afterEach(() => vi.unstubAllGlobals());

  it("renders statistics, stints, warnings and charts from the API response", async () => {
    const fetchMock = mockApi(() => json(COMPARISON));
    vi.stubGlobal("fetch", fetchMock);
    renderPage();
    expect(await screen.findByText("Driver statistics")).toBeInTheDocument();
    const call = fetchMock.mock.calls.map((c) => String(c[0])).find((u) => u.includes("/drivers/compare"))!;
    expect(call).toContain("drivers=VER%2CHAM");
    expect(call).toContain("reference=VER");
    expect(screen.getByText(/tyre compound missing/)).toBeInTheDocument();
    expect(screen.getByText("Lap-time progression — 2023 Bahrain Grand Prix")).toBeInTheDocument();
    expect(document.querySelectorAll(".recharts-responsive-container").length).toBe(2);
    expect(screen.getAllByText("Unknown").length).toBeGreaterThan(0); // missing compound labelled
    const stats = screen.getByText("Driver statistics").closest("section")!;
    expect(within(stats).getAllByText("1:35.000")).toHaveLength(2); // VER median + mean
    expect(within(stats).getByText("1:34.500")).toBeInTheDocument(); // VER best valid lap
  });

  it("adds a driver and refetches without clearing the page", async () => {
    const fetchMock = mockApi(() => json(COMPARISON));
    vi.stubGlobal("fetch", fetchMock);
    renderPage();
    await screen.findByText("Driver statistics");
    await userEvent.click(screen.getByRole("button", { name: /ALO/ }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.some((c) => String(c[0]).includes("drivers=VER%2CHAM%2CALO"))).toBe(true),
    );
    expect(screen.getByText("Driver statistics")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /ALO/ })).toHaveAttribute("aria-pressed", "true");
  });

  it("shows an actionable error when the comparison request fails", async () => {
    vi.stubGlobal("fetch", mockApi(() => json({ error: { code: "not_found", message: "Driver(s) ['HAM'] not found", hint: "Available drivers: VER", request_id: "x1" } }, 404)));
    renderPage();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("not found");
    expect(alert).toHaveTextContent("Available drivers: VER");
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
