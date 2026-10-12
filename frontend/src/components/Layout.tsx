import { Suspense } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api/endpoints";
import { useApi } from "../hooks/useApi";
import { LoadingState } from "./States";

const NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/races", label: "Race Explorer" },
  { to: "/compare", label: "Driver Comparison" },
  { to: "/predict", label: "Lap Prediction" },
  { to: "/strategy", label: "Strategy Simulator" },
  { to: "/model", label: "Model Evaluation" },
  { to: "/about", label: "About" },
];

function StatusPill() {
  const { data, error, loading } = useApi((s) => api.health(s), []);
  if (loading) return <span className="pill pill-neutral">Checking API…</span>;
  if (error || !data) return <span className="pill pill-bad" title={error?.hint}>● API offline</span>;
  const tone = data.status === "ok" ? "pill-good" : "pill-warn";
  const label = data.status === "ok" ? "Data + model ready" : !data.data.available ? "No data" : "Model unavailable";
  return (
    <span className={`pill ${tone}`} title={`${data.data.description} · model: ${data.model.detail}`}>
      ● {label}
      {data.data.is_sample && " · SAMPLE DATA"}
    </span>
  );
}

export function Layout() {
  return (
    <div className="app">
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          <span>
            ApexStrategy <strong>AI</strong>
          </span>
        </div>
        <nav aria-label="Main">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => (isActive ? "active" : undefined)}>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <StatusPill />
      </header>
      <main id="main" className="content">
        <Suspense fallback={<LoadingState label="Loading page…" />}>
          <Outlet />
        </Suspense>
      </main>
      <footer className="footer">
        Independent educational project using historical timing data via FastF1. Not affiliated with Formula 1.
        Predictions and strategies are estimates, not team recommendations.
      </footer>
    </div>
  );
}
