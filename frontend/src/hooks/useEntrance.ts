import { useEffect, useRef } from "react";
import { prefersReducedMotion } from "../utils/tokens";

const EASE = "cubic-bezier(.2,.7,.2,1)";

/**
 * Replays the screen entrance (rise + stint grow) when the race context changes.
 *
 * A new screen gets its entrance from CSS (`.enter > *` animates on mount). A race or driver
 * change keeps the same page mounted — remounting would reset its state (e.g. strategy plans) —
 * so the same animation is replayed here with the Web Animations API. It is tied to the
 * context key only, never to data, so re-renders and slider drags do not replay it.
 */
export function useEntrance<T extends HTMLElement>(contextKey: string, routeKey: string) {
  const ref = useRef<T>(null);
  const last = useRef({ contextKey, routeKey });

  useEffect(() => {
    const prev = last.current;
    last.current = { contextKey, routeKey };
    // First render, or a route change (the new page animates itself on mount).
    // Also skip while the context is still being filled in on first load.
    if (prev.contextKey === contextKey || prev.routeKey !== routeKey || prev.contextKey.includes("null")) return;
    const page = ref.current?.firstElementChild;
    if (!page || prefersReducedMotion() || typeof page.animate !== "function") return;

    Array.from(page.children).forEach((el, i) =>
      el.animate(
        [{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }],
        { duration: 400, easing: EASE, delay: Math.min(i * 60, 240), fill: "backwards" },
      ),
    );
    page.querySelectorAll(".sbar > div").forEach((el) =>
      el.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: 600, easing: EASE, delay: 200, fill: "backwards" }),
    );
  }, [contextKey, routeKey]);

  return ref;
}
