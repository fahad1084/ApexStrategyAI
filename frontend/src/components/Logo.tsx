/** "Circuit A" logo, loader and lockups — exact geometry from docs/ui-handoff/UI_MIGRATION.md §7. */
import { useEffect, useState } from "react";
import { prefersReducedMotion } from "../utils/tokens";

/** Circuit path; starts at the start line. */
export const LP = "M60 91L36 101C24 106 13 98 19 84L41 35C45 25 51 18 60 18C69 18 75 25 79 35L101 84C107 98 96 106 84 101Z";

/** Gradient definition, rendered once in the app shell. */
export function LogoDefs() {
  return (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="gLogo" gradientUnits="userSpaceOnUse" x1="0" y1="120" x2="120" y2="0">
          <stop offset="0" style={{ stopColor: "var(--accent)" }} />
          <stop offset="1" style={{ stopColor: "var(--accent2)" }} />
        </linearGradient>
      </defs>
    </svg>
  );
}

export function LogoMark({ size = 30, mono = false }: { size?: number; mono?: boolean }) {
  return (
    <svg width={size} height={size} viewBox="0 0 120 120" fill="none" aria-hidden="true" focusable="false">
      <path d={LP} stroke={mono ? "currentColor" : "url(#gLogo)"} strokeWidth={mono ? 12 : 11} strokeLinejoin="round" />
      {mono ? (
        <circle cx="60" cy="18" r="9" fill="currentColor" />
      ) : (
        <path d="M60 81V101" stroke="currentColor" strokeWidth="6" strokeLinecap="round" />
      )}
    </svg>
  );
}

export function Wordmark() {
  return (
    <>
      Apex <span>Strategy</span> AI
    </>
  );
}

/** Animated mark: circuit draws, start line pops, a car laps forever (static with reduced motion). */
export function LogoAnimated({ size = 56 }: { size?: number }) {
  const motion = !prefersReducedMotion();
  return (
    <svg width={size} height={size} viewBox="0 0 120 120" fill="none" role="img" aria-label="ApexStrategy AI logo">
      <path className="ldraw" pathLength={1} d={LP} stroke="url(#gLogo)" strokeWidth="11" strokeLinejoin="round" />
      <path className="lpop" d="M60 81V101" stroke="currentColor" strokeWidth="6" strokeLinecap="round" />
      {motion && (
        <circle r="5" style={{ fill: "var(--ink)" }}>
          <animateMotion dur="3s" begin="2.2s" repeatCount="indefinite" path={LP} />
        </circle>
      )}
    </svg>
  );
}

/** Loader used wherever the app waits on the API. */
export function CircuitLoader({ size = 48, label, inline = false }: { size?: number; label?: string; inline?: boolean }) {
  const motion = !prefersReducedMotion();
  const small = size < 40;
  return (
    <div className={`ldr${inline ? " inline" : ""}`} role="status" aria-live="polite">
      <svg width={size} height={size} viewBox="0 0 120 120" fill="none" aria-hidden="true" focusable="false">
        <path d={LP} style={{ stroke: "var(--line)" }} strokeWidth={small ? 14 : 11} strokeLinejoin="round" />
        <circle r={small ? 13 : 9} {...(motion ? {} : { cx: 60, cy: 18 })} style={{ fill: "var(--accent2)" }}>
          {motion && <animateMotion dur="1.4s" repeatCount="indefinite" path={LP} />}
        </circle>
      </svg>
      {label && <span>{label}</span>}
    </div>
  );
}

let splashShown = false;

/** First-load splash: animated logo over the page, fades at 1.7 s, removed at 2.2 s.
 *  Overlay only (pointer-events: none) so data loading underneath is never delayed; skipped with reduced motion. */
export function Splash() {
  const [phase, setPhase] = useState<"in" | "out" | "gone">(() => (splashShown || prefersReducedMotion() ? "gone" : "in"));

  useEffect(() => {
    if (phase === "gone") return;
    splashShown = true;
    const fade = setTimeout(() => setPhase("out"), 1700);
    const remove = setTimeout(() => setPhase("gone"), 2200);
    return () => {
      clearTimeout(fade);
      clearTimeout(remove);
    };
  }, []); // timers run once per page load

  if (phase === "gone") return null;
  return (
    <div className={`splash${phase === "out" ? " out" : ""}`} aria-hidden="true">
      <LogoAnimated size={150} />
      <div className="lock" style={{ fontSize: 34 }}>
        <Wordmark />
      </div>
    </div>
  );
}

/** App-icon tile: gold rounded square with the mono mark at 72 %. */
export function AppTile({ size, radius }: { size: number; radius: number }) {
  return (
    <span className="tile" style={{ width: size, height: size, borderRadius: radius }}>
      <LogoMark size={Math.round(size * 0.72)} mono />
    </span>
  );
}
