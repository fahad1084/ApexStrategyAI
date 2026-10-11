import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { CompoundBadge, StintBar } from "../components/Race";
import { EmptyState, ErrorState } from "../components/States";
import { formatDelta, formatLapTime, formatRaceTime } from "../utils/format";

describe("ErrorState", () => {
  it("shows setup instructions for 503 errors and retries", async () => {
    const onRetry = vi.fn();
    const err = new ApiError(503, { code: "model_unavailable", message: "Model artifacts missing", hint: "Run train_model.py", request_id: "r1" });
    render(<ErrorState error={err} onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Setup required");
    expect(screen.getByText(/Run train_model.py/)).toBeInTheDocument();
    expect(screen.getByText(/Request ID: r1/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("uses a generic heading for other errors", () => {
    render(<ErrorState error={new ApiError(404, { message: "Driver not found" })} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("Race components", () => {
  it("renders stint segments proportional to laps with accessible label", () => {
    render(
      <StintBar
        totalLaps={50}
        stints={[
          { stint_number: 1, compound: "MEDIUM", start_lap: 1, end_lap: 20 },
          { stint_number: 2, compound: "HARD", start_lap: 21, end_lap: 50 },
        ]}
      />,
    );
    const bar = screen.getByRole("img");
    expect(bar).toHaveAttribute("aria-label", "MEDIUM laps 1-20, HARD laps 21-50");
    const segs = bar.querySelectorAll<HTMLElement>(".stint-seg");
    expect(segs[0].style.width).toBe("40%");
    expect(segs[1].style.width).toBe("60%");
  });

  it("shows an empty message when no stints exist", () => {
    render(<StintBar totalLaps={50} stints={[]} />);
    expect(screen.getByText(/No stint information/)).toBeInTheDocument();
  });

  it("labels unknown compounds explicitly", () => {
    render(<CompoundBadge compound={null} />);
    expect(screen.getByText("Unknown")).toBeInTheDocument();
  });

  it("renders empty state children", () => {
    render(<EmptyState title="No laps">Pick a driver</EmptyState>);
    expect(screen.getByText("No laps")).toBeInTheDocument();
  });
});

describe("formatting", () => {
  it("formats lap and race times with units", () => {
    expect(formatLapTime(95.608)).toBe("1:35.608");
    expect(formatLapTime(null)).toBe("—");
    expect(formatRaceTime(5460.036)).toBe("1:31:00.036");
    expect(formatDelta(0.4123)).toBe("+0.412 s");
    expect(formatDelta(-1.2)).toBe("−1.200 s");
  });
});
