import { Suspense } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { api } from "../api/endpoints";
import { useApi } from "../hooks/useApi";
import { useEntrance } from "../hooks/useEntrance";
import { useRaceSelection } from "../hooks/useRaceSelection";
import { LogoDefs, LogoMark, Splash, Wordmark } from "./Logo";
import { RaceSelector } from "./RaceSelector";
import { ErrorState, LoadingState } from "./States";

const NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/races", label: "Race explorer" },
  { to: "/compare", label: "Driver comparison" },
  { to: "/replay", label: "Race replay" },
  { to: "/predict", label: "Lap-time prediction" },
  { to: "/strategy", label: "Strategy simulator" },
  { to: "/season", label: "Season review" },
  { to: "/trends", label: "Strategy trends" },
  { to: "/circuits", label: "Circuit guide" },
  { to: "/model", label: "Model evaluation" },
  { to: "/about", label: "About" },
  { to: "/brand", label: "Brand" },
];

// Screens that use the race context selectors; the driver selector is hidden where a page picks drivers itself.
const NO_CONTEXT = new Set(["/welcome", "/model", "/about", "/brand", "/circuits"]);
const NO_DRIVER = new Set(["/compare", "/season", "/trends"]);

function StatusPill() {
  const { data, error, loading } = useApi((s) => api.health(s), []);
  if (loading) return <span className="pill wt">Checking API</span>;
  if (error || !data) return <span className="pill no" title={error?.hint}>API offline</span>;
  if (data.status === "ok")
    return (
      <span className={`pill ${data.data.is_sample ? "sample" : "ok"}`} title={`${data.data.description} · model: ${data.model.detail}`}>
        {data.data.is_sample ? "Sample data" : "Data + model ready"}
      </span>
    );
  return (
    <span className="pill no" title={data.model.detail}>
      {!data.data.available ? "No data" : "Model unavailable"}
    </span>
  );
}

export function Layout() {
  const { pathname } = useLocation();
  const race = useRaceSelection();
  const landing = pathname === "/welcome";
  const showContext = !NO_CONTEXT.has(pathname);
  const { season, event, session, driver } = race.selection;
  const screen = useEntrance<HTMLDivElement>(`${season}|${event}|${session}|${driver}`, pathname);

  return (
    <>
      <LogoDefs />
      <Splash />
      <a className="skip-link" href="#main">Skip to content</a>
      <div className="wrap">
        <header className="top">
          <Link className="brand" to="/welcome" aria-label="ApexStrategy AI home">
            <LogoMark size={30} />
            <Wordmark />
          </Link>
          {!landing && <StatusPill />}
          {showContext && <RaceSelector showDriver={!NO_DRIVER.has(pathname)} />}
        </header>
        {!landing && (
          <nav className="tabs" aria-label="Main">
            {NAV.map((n) => (
              <NavLink key={n.to} to={n.to} end={n.end}>
                {n.label}
              </NavLink>
            ))}
          </nav>
        )}
        <main id="main">
          {showContext && race.error && race.seasons.length === 0 && (
            <div style={{ marginBottom: 18 }}>
              <ErrorState error={race.error} onRetry={race.reload} title="Race data could not be loaded" />
            </div>
          )}
          <div ref={screen}>
            <Suspense fallback={<LoadingState label="Loading page…" />}>
              <Outlet />
            </Suspense>
          </div>
        </main>
      </div>
      <footer className="footer">
        Independent, non-commercial project using historical timing data via FastF1. Not affiliated with Formula 1.
        Predictions and strategies are estimates, not team recommendations.
      </footer>
    </>
  );
}
