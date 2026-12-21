import { Analytics } from "@vercel/analytics/react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";

// Vercel Web Analytics (cookieless page views) only in the Vercel build, which sets this flag in vercel.json.
const vercelAnalytics = import.meta.env.VITE_VERCEL_ANALYTICS === "1";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
    {vercelAnalytics && <Analytics />}
  </StrictMode>,
);
