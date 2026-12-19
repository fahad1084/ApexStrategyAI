import type {
  CircuitGuide,
  SeasonReview,
  SeasonTrends,
  CompareRequest,
  DatasetReport,
  DriverComparison,
  DriverInfo,
  EventInfo,
  Health,
  LapsResponse,
  ModelMetrics,
  OptimiseRequest,
  PredictionRequest,
  PredictionResponse,
  RaceReplay,
  SeasonsResponse,
  SessionInfo,
  StrategyComparison,
  StrategyOptimisation,
  StrategyRunDetail,
  StrategyRunList,
  TestPredictions,
  TrainingHistory,
} from "../types/api";
import { API_BASE_URL, request } from "./client";

type Sig = AbortSignal | undefined;

export const api = {
  health: (signal?: Sig) => request<Health>("/health", { signal }),
  seasons: (signal?: Sig) => request<SeasonsResponse>("/seasons", { signal }),
  events: (season: number, signal?: Sig) =>
    request<{ season: number; events: EventInfo[] }>("/events", { query: { season }, signal }),
  sessions: (season: number, event: string, signal?: Sig) =>
    request<{ sessions: SessionInfo[] }>("/sessions", { query: { season, event }, signal }),
  drivers: (season: number, event: string, session: string, signal?: Sig) =>
    request<{ drivers: DriverInfo[] }>("/drivers", { query: { season, event, session }, signal }),
  laps: (season: number, event: string, session: string, driver: string, signal?: Sig) =>
    request<LapsResponse>("/laps", { query: { season, event, session, driver, limit: 500 }, signal }),
  trends: (season: number, signal?: Sig) => request<SeasonTrends>("/trends", { query: { season }, signal }),
  seasonReview: (season: number, signal?: Sig) =>
    request<SeasonReview>("/season/review", { query: { season }, signal }),
  circuits: (signal?: Sig) => request<CircuitGuide>("/circuits", { signal }),
  replay: (season: number, event: string, session: string, signal?: Sig) =>
    request<RaceReplay>("/replay", { query: { season, event, session }, signal }),
  compareDrivers: (season: number, event: string, session: string, drivers: string[], reference: string, signal?: Sig) =>
    request<DriverComparison>("/drivers/compare", {
      query: { season, event, session, drivers: drivers.join(","), reference },
      signal,
    }),
  predictLapTime: (body: PredictionRequest) =>
    request<PredictionResponse>("/predictions/lap-time", { method: "POST", body }),
  compareStrategies: (body: CompareRequest) =>
    request<StrategyComparison>("/strategies/compare", { method: "POST", body }),
  optimiseStrategy: (body: OptimiseRequest) =>
    request<StrategyOptimisation>("/strategies/optimise", { method: "POST", body }),
  listRuns: (signal?: Sig) => request<StrategyRunList>("/strategies", { query: { limit: 50 }, signal }),
  getRun: (id: string, signal?: Sig) => request<StrategyRunDetail>(`/strategies/${id}`, { signal }),
  runCsvUrl: (id: string) => `${API_BASE_URL.replace(/\/$/, "")}/strategies/${id}/export.csv`,
  datasetReport: (signal?: Sig) => request<DatasetReport>("/dataset/report", { signal }),
  modelMetrics: (signal?: Sig) => request<ModelMetrics>("/model/metrics", { signal }),
  trainingHistory: (signal?: Sig) => request<TrainingHistory>("/model/training-history", { signal }),
  testPredictions: (signal?: Sig) =>
    request<TestPredictions>("/model/test-predictions", { query: { limit: 600 }, signal }),
};
