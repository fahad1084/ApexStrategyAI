import { lazy } from "react";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { EmptyState } from "./components/States";
import { RaceSelectionProvider } from "./hooks/useRaceSelection";
import { OverviewPage } from "./pages/OverviewPage";

// Chart-heavy pages are code-split so the first load stays small.
const RaceExplorerPage = lazy(() => import("./pages/RaceExplorerPage").then((m) => ({ default: m.RaceExplorerPage })));
const DriverComparisonPage = lazy(() =>
  import("./pages/DriverComparisonPage").then((m) => ({ default: m.DriverComparisonPage })),
);
const PredictionPage = lazy(() => import("./pages/PredictionPage").then((m) => ({ default: m.PredictionPage })));
const StrategyPage = lazy(() => import("./pages/StrategyPage").then((m) => ({ default: m.StrategyPage })));
const ModelEvaluationPage = lazy(() => import("./pages/ModelEvaluationPage").then((m) => ({ default: m.ModelEvaluationPage })));
const WelcomePage = lazy(() => import("./pages/WelcomePage").then((m) => ({ default: m.WelcomePage })));
const AboutPage = lazy(() => import("./pages/AboutPage").then((m) => ({ default: m.AboutPage })));
const ReplayPage = lazy(() => import("./pages/ReplayPage").then((m) => ({ default: m.ReplayPage })));
const SeasonReviewPage = lazy(() => import("./pages/SeasonReviewPage").then((m) => ({ default: m.SeasonReviewPage })));
const TrendsPage = lazy(() => import("./pages/TrendsPage").then((m) => ({ default: m.TrendsPage })));
const CircuitsPage = lazy(() => import("./pages/CircuitsPage").then((m) => ({ default: m.CircuitsPage })));
const BrandPage = lazy(() => import("./pages/BrandPage").then((m) => ({ default: m.BrandPage })));

export default function App() {
  return (
    <BrowserRouter>
      <RaceSelectionProvider>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<OverviewPage />} />
              <Route path="races" element={<RaceExplorerPage />} />
              <Route path="compare" element={<DriverComparisonPage />} />
              <Route path="replay" element={<ReplayPage />} />
              <Route path="predict" element={<PredictionPage />} />
              <Route path="strategy" element={<StrategyPage />} />
              <Route path="season" element={<SeasonReviewPage />} />
              <Route path="trends" element={<TrendsPage />} />
              <Route path="circuits" element={<CircuitsPage />} />
              <Route path="model" element={<ModelEvaluationPage />} />
              <Route path="about" element={<AboutPage />} />
              <Route path="welcome" element={<WelcomePage />} />
              <Route path="brand" element={<BrandPage />} />
              <Route path="*" element={<EmptyState title="Page not found"><Link to="/">Back to overview</Link></EmptyState>} />
            </Route>
          </Routes>
      </RaceSelectionProvider>
    </BrowserRouter>
  );
}
