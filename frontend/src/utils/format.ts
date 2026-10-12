/** 95.608 -> "1:35.608" */
export function formatLapTime(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "—";
  const m = Math.floor(seconds / 60);
  const s = seconds - m * 60;
  return m > 0 ? `${m}:${s.toFixed(3).padStart(6, "0")}` : s.toFixed(3);
}

/** Axis label with one decimal: 95.608 -> "1:35.6" */
export function formatLapTimeAxis(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "";
  const m = Math.floor(seconds / 60);
  const s = seconds - m * 60;
  return m > 0 ? `${m}:${s.toFixed(1).padStart(4, "0")}` : s.toFixed(1);
}

/** 5460.036 -> "1:31:00.036" */
export function formatRaceTime(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "—";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds - h * 3600) / 60);
  const s = seconds - h * 3600 - m * 60;
  const ss = s.toFixed(3).padStart(6, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

/** Signed seconds with unit: "+0.412 s" / "−1.200 s" */
export function formatDelta(seconds: number | null | undefined, digits = 3): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "—";
  const sign = seconds > 0 ? "+" : seconds < 0 ? "−" : "±";
  return `${sign}${Math.abs(seconds).toFixed(digits)} s`;
}

export function formatSeconds(seconds: number | null | undefined, digits = 3): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "—";
  return `${seconds.toFixed(digits)} s`;
}

export const EXCLUSION_LABELS: Record<string, string> = {
  missing_lap_time: "No lap time",
  first_lap: "Lap 1 (start)",
  pit_in_lap: "In-lap",
  pit_out_lap: "Out-lap",
  neutralised: "SC / VSC / red flag",
  deleted: "Deleted",
  inaccurate: "Inaccurate timing",
  slow_outlier: "Slow outlier (>107%)",
};

export const COMPOUND_COLORS: Record<string, string> = {
  SOFT: "#ff4d5a",
  MEDIUM: "#ffd23f",
  HARD: "#e8ecef",
  INTERMEDIATE: "#3ecf6e",
  WET: "#3d9bff",
};

export const DRY_COMPOUNDS = ["SOFT", "MEDIUM", "HARD"];
