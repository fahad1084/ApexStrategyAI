// Types mirror backend/app/schemas/*.py (FastAPI OpenAPI at /docs).

export interface ApiErrorBody {
  code: string;
  message: string;
  hint?: string | null;
  request_id?: string | null;
  details?: { loc: (string | number)[]; msg: string }[] | null;
}

export interface Health {
  status: "ok" | "degraded";
  app: string;
  api_version: string;
  data: {
    available: boolean;
    source: string;
    description: string;
    is_sample: boolean;
    lap_count: number;
  };
  model: { loaded: boolean; version: string | null; detail: string; metrics_available: boolean };
  disclaimer: string;
}

export interface DataSource {
  name: string;
  description: string;
  is_sample: boolean;
  lap_count: number;
  available: boolean;
}

export interface SeasonsResponse {
  seasons: number[];
  source: DataSource;
}

export interface EventInfo {
  season: number;
  round: number | null;
  event_name: string;
  event_date: string | null;
}

export interface SessionInfo {
  session_name: string;
  total_laps: number;
  drivers: number;
  weather_available: boolean;
  compound_data_available: boolean;
}

export interface DriverInfo {
  driver_code: string;
  team: string | null;
  lap_count: number;
  valid_lap_count: number;
}

export interface Lap {
  lap_number: number;
  lap_time_seconds: number | null;
  stint_number: number | null;
  compound: string | null;
  tyre_life: number | null;
  pit_in: boolean | null;
  pit_out: boolean | null;
  track_status: string | null;
  air_temp: number | null;
  track_temp: number | null;
  rainfall: boolean | null;
  is_valid: boolean;
  exclusion_reason: string | null;
  prediction_eligible: boolean;
}

export interface Stint {
  stint_number: number;
  compound: string | null;
  start_lap: number;
  end_lap: number;
  laps: number;
  valid_laps: number;
  start_tyre_life: number | null;
  median_valid_lap_seconds: number | null;
}

export interface LapsResponse {
  season: number;
  event_name: string;
  session_name: string;
  driver_code: string;
  total_session_laps: number;
  total: number;
  limit: number;
  offset: number;
  laps: Lap[];
  stints: Stint[];
  summary: {
    valid_laps: number;
    median_valid_lap_seconds: number | null;
    best_valid_lap_seconds: number | null;
    exclusions: Record<string, number>;
  };
}

export interface PredictionRequest {
  season: number;
  event_name: string;
  session_name: string;
  driver_code: string;
  target_lap: number;
  compound?: string | null;
  tyre_life?: number | null;
}

export interface PredictionResponse {
  predicted_lap_time_seconds: number;
  model_version: string;
  reference_seconds: number;
  baselines: Record<string, number>;
  actual_lap_time_seconds: number | null;
  actual_is_representative: boolean | null;
  error_seconds: number | null;
  target: {
    lap_number: number;
    compound: string | null;
    tyre_life: number | null;
    stint_number: number | null;
    compound_overridden: boolean;
    tyre_life_overridden: boolean;
  };
  context: { lap_number: number; lap_time_seconds: number; compound: string | null; tyre_life: number | null }[];
  total_laps: number;
  limitations: string[];
}

export interface PlanSpec {
  name: string;
  compounds: string[];
  pit_laps?: number[] | null;
}

export type EstimatorName = "neural" | "degradation";

/** Hypothetical safety-car period for the simulator (a what-if scenario, not data). */
export interface SafetyCarInput {
  start_lap: number;
  laps: number;
  lap_time_factor?: number;
  pit_loss_factor?: number;
}

export interface CompareRequest {
  season: number;
  event_name: string;
  session_name: string;
  driver_code: string;
  plans: PlanSpec[];
  pit_loss_seconds: number;
  min_stint_laps: number;
  candidate_step: number;
  estimator: EstimatorName;
  safety_car?: SafetyCarInput | null;
  save?: boolean;
  run_name?: string | null;
}

export interface OptimiseRequest {
  season: number;
  event_name: string;
  session_name: string;
  driver_code: string;
  stops: (1 | 2)[];
  pit_loss_seconds: number;
  min_stint_laps: number;
  candidate_step: number;
  estimator: EstimatorName;
  top_n?: number;
  safety_car?: SafetyCarInput | null;
}

export interface PlanResult {
  name: string;
  stops: number;
  compounds: string[];
  pit_laps: number[];
  pit_laps_mode: "fixed" | "searched";
  candidates_evaluated: number;
  stints: { stint_number: number; compound: string; start_lap: number; end_lap: number; laps: number }[];
  predicted_driving_time_seconds: number;
  total_pit_loss_seconds: number;
  estimated_total_time_seconds: number;
  first_simulated_lap: number;
  lap_times_seconds: number[];
  dry_plan: boolean;
  alternatives: { pit_laps: number[]; estimated_total_time_seconds: number; delta_to_plan_best_seconds: number }[];
  candidate_spread_seconds: number;
  rank: number;
  delta_to_best_seconds: number;
  /** Stops whose in-lap falls in the safety-car window (0 without a scenario). */
  stops_under_safety_car?: number;
}

export interface SafetyCarResult {
  start_lap: number;
  end_lap: number;
  laps: number;
  lap_time_factor: number;
  pit_loss_factor: number;
  pit_loss_under_safety_car_seconds: number;
}

export interface StrategyComparison {
  season: number;
  event_name: string;
  session_name: string;
  driver_code: string;
  total_laps: number;
  estimator: { name: string; description: string };
  pit_loss_seconds: number;
  min_stint_laps: number;
  base_pace: {
    seconds: number;
    laps_used: number[];
    compound: string | null;
    mean_tyre_life: number | null;
    track_temp_c: number | null;
    note: string;
  };
  plans: PlanResult[];
  /** null/absent when no safety-car scenario was simulated (and for older saved runs). */
  safety_car?: SafetyCarResult | null;
  best_plan: string;
  best_plan_label: string;
  historical_reference: { label: string; stints: Stint[]; pit_laps: number[] };
  assumptions: string[];
  warnings: string[];
  run_id: string | null;
}

export interface StrategyRunSummary {
  id: string;
  created_at: string;
  name: string | null;
  season: number;
  event_name: string;
  session_name: string;
  driver_code: string;
  best_plan: string | null;
  estimator: string | null;
}

export interface StrategyRunList {
  total: number;
  limit: number;
  offset: number;
  runs: StrategyRunSummary[];
}

export interface StrategyRunDetail extends StrategyRunSummary {
  request: CompareRequest;
  result: StrategyComparison;
}

export interface ModelMetricSet {
  mae_s: number;
  rmse_s: number;
  median_abs_error_s: number;
  r2_delta: number | null;
  n: number;
}

export interface ModelMetrics {
  metrics: {
    generated_at: string;
    model_version: string;
    model_labels: Record<string, string>;
    split: { train: string[]; val: string[]; test: string[] };
    n_samples: { train: number; val: number; test: number };
    validation: Record<string, ModelMetricSet>;
    test: Record<string, ModelMetricSet>;
    comparison: {
      best_simple_baseline: string;
      gru_mae_minus_baseline_mae_s: number;
      gru_beats_best_simple_baseline_on_test: boolean;
    };
    test_by_event: (Record<string, number | string> & { event_id: string; n: number })[];
    test_by_compound: (Record<string, number | string> & { compound: string; n: number })[];
    notes: string[];
  };
  metadata: {
    model_version: string;
    model_type: string;
    created_at: string;
    framework: Record<string, string>;
    seed: number;
    hyperparameters: Record<string, string | number>;
    epochs_trained: number;
    best_epoch: number;
    trainable_params: number;
    training_events: string[];
    validation_events: string[];
    test_events: string[];
  };
  degradation_model: {
    fuel_progress_coef_s: number;
    residual_std_s: number;
    n_laps: number;
    compounds: Record<string, { offset_s: number; deg_per_lap_s: number; n_laps: number; max_tyre_life_observed: number }>;
  } | null;
}

export interface TrainingHistory {
  epochs: { epoch: number; loss: number; val_loss: number; mae: number | null; val_mae: number | null }[];
  loss_name: string;
}

export interface TestPredictions {
  total: number;
  returned: number;
  rows: { event_id: string; driver_code: string; lap_number: number; actual: number; gru: number; previous_lap: number }[];
}

export interface ComparisonLapPoint {
  lap_time_seconds: number | null;
  is_valid: boolean;
  exclusion_reason: string | null;
  compound: string | null;
  tyre_life: number | null;
  pit_in: boolean | null;
  pit_out: boolean | null;
}

export interface DriverSummary {
  driver_code: string;
  team: string | null;
  laps_completed: number;
  laps_with_time: number;
  missing_lap_times: number;
  laps_not_completed: number;
  valid_laps: number;
  excluded_laps: number;
  exclusions: Record<string, number>;
  mean_lap_seconds: number | null;
  median_lap_seconds: number | null;
  best_lap_seconds: number | null;
  std_lap_seconds: number | null;
  pit_stop_count: number;
  pit_laps: number[];
  pit_count_reliable: boolean;
  finished_all_laps: boolean;
  compound_data_complete: boolean;
  tyre_life_data_complete: boolean;
  stints: Stint[];
}

export interface DriverComparison {
  season: number;
  event_name: string;
  session_name: string;
  total_laps: number;
  reference_driver: string;
  drivers: DriverSummary[];
  laps: { lap_number: number; drivers: Record<string, ComparisonLapPoint | null> }[];
  pace_delta: { lap_number: number; deltas: Record<string, number | null> }[];
  pace_delta_summary: Record<string, { comparable_laps: number; mean_delta_seconds: number | null; median_delta_seconds: number | null }>;
  neutralised_laps: number[];
  definitions: Record<string, string>;
  warnings: string[];
}

export interface SeasonCoverage {
  season: number;
  regulation_era: string;
  races: number;
  sessions: number;
  sessions_failed_or_missing: { key: string; error: string | null }[];
  drivers: number;
  raw_laps: number;
  usable_laps: number;
  excluded_laps: number;
  usable_fraction: number;
  rain_laps: number;
  feature_availability: Record<string, number>;
}

export interface DatasetReport {
  available: boolean;
  report: { total_laps: number; valid_laps: number; duplicates_removed: number; seasons?: SeasonCoverage[] } | null;
}

/** POST /strategies/optimise: a comparison of the fastest compound orders, plus the search size. */
export interface StrategyOptimisation extends StrategyComparison {
  search: {
    stops: number[];
    compound_orders_evaluated: number;
    candidates_evaluated: number;
    candidate_step: number;
  };
}

export type TrackState = "green" | "yellow" | "vsc" | "sc" | "red";

export interface ReplayCar {
  driver_code: string;
  position: number;
  cumulative_seconds: number;
  gap_to_leader_seconds: number;
  interval_seconds: number | null;
  lap_time_seconds: number | null;
  lap_time_estimated: boolean;
  compound: string | null;
  tyre_life: number | null;
  pit_in: boolean;
  pit_out: boolean;
}

/** GET /replay: running order after every lap, rebuilt from cumulative lap times. */
export interface RaceReplay {
  season: number;
  event_name: string;
  session_name: string;
  total_laps: number;
  /** Real circuit outline ([x, y] in a unit box, y down), when one is available. */
  /** `oriented`: the outline starts at the start/finish line and runs in racing direction. */
  circuit?: { circuit_id: string; name: string; length_m: number | null; outline: [number, number][]; oriented?: boolean } | null;
  drivers: { driver_code: string; team: string | null; laps_completed: number; status: "finished" | "retired"; estimated_laps: number[] }[];
  laps: { lap: number; track_state: TrackState; leader_lap_time_seconds: number; order: ReplayCar[] }[];
  estimated_lap_times: number;
  notes: string[];
}

/** GET /trends: how a season's races were run, from recorded laps. */
export interface SeasonTrends {
  season: number;
  races: {
    round: number | null;
    event_name: string;
    event_date: string | null;
    total_laps: number;
    classified_drivers: number;
    stops: Record<"0" | "1" | "2" | "3+", number>;
    most_common_order: string | null;
    orders: { order: string; drivers: number }[];
    median_first_stop_share: number | null;
    sc_laps: number;
    vsc_laps: number;
    red_flag: boolean;
  }[];
  summary: {
    races: number;
    classified_starts: number;
    stop_share: Record<string, number>;
    average_stops: number | null;
    races_with_safety_car: number;
    races_with_vsc: number;
  };
  tyre_usage: { compound: string; laps: number; share: number }[];
  teammates: { team: string; driver_a: string; driver_b: string; races: number; a_faster: number; b_faster: number; median_gap_seconds: number }[];
  notes: string[];
}

export interface Standing { position: number; code: string; driver: string; team: string | null; points: number; wins: number }
export interface ConstructorStanding { position: number; team: string; points: number; wins: number }

/** GET /season/review: champions, standings, winners and the points race (results data). */
export interface SeasonReview {
  season: number;
  scheduled_races: number;
  completed_races: number;
  complete: boolean;
  champion: Standing | null;
  constructors_champion: ConstructorStanding | null;
  leader: Standing | null;
  drivers: (Standing & { podiums: number; poles: number; dnfs: number; starts: number; sprint_wins: number; best_finish: number | null })[];
  constructors: ConstructorStanding[];
  winners: { round: number; race_name: string; date: string; winner: string; winner_name: string; team: string; podium: string[]; pole: string | null; from_pole: boolean; had_sprint: boolean }[];
  different_winners: number;
  progression: { drivers: string[]; names: Record<string, string>; rounds: Record<string, number>[] };
  source: string;
  fetched_at: string | null;
}

export interface CircuitProfile {
  circuit_id: string;
  name: string;
  locality: string | null;
  country: string | null;
  length_m: number | null;
  outline: [number, number][] | null;
  seasons: number[];
  last_season: number;
  races: number;
  typical_laps: number;
  average_stops: number | null;
  one_stop_share: number | null;
  common_orders: { order: string; drivers: number }[];
  median_first_stop_share: number | null;
  safety_car_rate: number;
  vsc_rate: number;
  red_flags: number;
}

/** GET /circuits: a profile of every circuit in the data, plus the next season's calendar if published. */
export interface CircuitGuide {
  circuits: CircuitProfile[];
  next_season: {
    season: number | null;
    published: boolean;
    calendar: { round: number; race_name: string; date: string; circuit_id: string; circuit_name: string | null; has_history: boolean }[];
  };
  notes: string[];
}
