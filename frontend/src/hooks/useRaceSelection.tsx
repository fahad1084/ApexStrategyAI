import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../api/endpoints";
import type { ApiError } from "../api/client";
import type { DataSource, DriverInfo, EventInfo, SessionInfo } from "../types/api";
import { useApi } from "./useApi";

export interface Selection {
  season: number | null;
  event: string | null;
  session: string | null;
  driver: string | null;
}

interface RaceSelectionValue {
  selection: Selection;
  setSeason: (s: number) => void;
  setEvent: (e: string) => void;
  setSession: (s: string) => void;
  setDriver: (d: string) => void;
  seasons: number[];
  events: EventInfo[];
  sessions: SessionInfo[];
  drivers: DriverInfo[];
  source: DataSource | null;
  loading: boolean;
  error: ApiError | null;
  reload: () => void;
  isComplete: boolean;
  sessionInfo: SessionInfo | null;
}

const STORAGE_KEY = "apex.selection";
const EMPTY: Selection = { season: null, event: null, session: null, driver: null };

function loadStored(): Selection {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? { ...EMPTY, ...JSON.parse(raw) } : EMPTY;
  } catch {
    return EMPTY;
  }
}

const Ctx = createContext<RaceSelectionValue | null>(null);

/** Cascading season → event → session → driver selection shared by all pages.
 *  Options always come from the API, so only combinations that exist in the data are selectable. */
export function RaceSelectionProvider({ children }: { children: ReactNode }) {
  const [sel, setSel] = useState<Selection>(loadStored);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sel));
    } catch {
      /* storage unavailable: selection just isn't remembered */
    }
  }, [sel]);

  const seasonsQ = useApi((s) => api.seasons(s), []);
  const seasons = seasonsQ.data?.seasons ?? [];
  const season = sel.season !== null && seasons.includes(sel.season) ? sel.season : (seasons.at(-1) ?? null);

  const eventsQ = useApi((s) => api.events(season!, s), [season], season !== null);
  const events = eventsQ.data?.events ?? [];
  const event = events.some((e) => e.event_name === sel.event) ? sel.event : (events[0]?.event_name ?? null);

  const sessionsQ = useApi((s) => api.sessions(season!, event!, s), [season, event], season !== null && !!event);
  const sessions = sessionsQ.data?.sessions ?? [];
  const session = sessions.some((x) => x.session_name === sel.session)
    ? sel.session
    : (sessions[0]?.session_name ?? null);

  const driversQ = useApi(
    (s) => api.drivers(season!, event!, session!, s),
    [season, event, session],
    season !== null && !!event && !!session,
  );
  const drivers = driversQ.data?.drivers ?? [];
  const driver = drivers.some((d) => d.driver_code === sel.driver) ? sel.driver : (drivers[0]?.driver_code ?? null);

  const setSeason = useCallback((s: number) => setSel({ ...EMPTY, season: s }), []);
  const setEvent = useCallback((e: string) => setSel((p) => ({ ...p, event: e, session: null, driver: null })), []);
  const setSession = useCallback((x: string) => setSel((p) => ({ ...p, session: x })), []);
  const setDriver = useCallback((d: string) => setSel((p) => ({ ...p, driver: d })), []);

  const queries = [seasonsQ, eventsQ, sessionsQ, driversQ];
  const value = useMemo<RaceSelectionValue>(
    () => ({
      selection: { season, event, session, driver },
      setSeason,
      setEvent,
      setSession,
      setDriver,
      seasons,
      events,
      sessions,
      drivers,
      source: seasonsQ.data?.source ?? null,
      loading: queries.some((q) => q.loading),
      error: queries.find((q) => q.error)?.error ?? null,
      reload: () => queries.forEach((q) => q.reload()),
      isComplete: season !== null && !!event && !!session && !!driver,
      sessionInfo: sessions.find((x) => x.session_name === session) ?? null,
    }),
    [season, event, session, driver, seasonsQ, eventsQ, sessionsQ, driversQ],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useRaceSelection(): RaceSelectionValue {
  const v = useContext(Ctx);
  if (!v) throw new Error("useRaceSelection must be used inside RaceSelectionProvider");
  return v;
}
