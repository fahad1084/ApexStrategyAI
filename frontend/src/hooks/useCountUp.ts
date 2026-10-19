import { useEffect, useState } from "react";
import { prefersReducedMotion } from "../utils/tokens";

/**
 * Display value that counts up to `target` (from target − 1.2 s, 600 ms, ease-out cubic)
 * whenever `runKey` changes. Purely presentational; the real value is shown instantly with reduced motion.
 */
export function useCountUp(target: number | null, runKey: unknown): number | null {
  const [shown, setShown] = useState(target);

  useEffect(() => {
    if (target === null || prefersReducedMotion()) {
      setShown(target);
      return;
    }
    const from = target - 1.2;
    const start = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 600);
      setShown(from + (target - from) * (1 - (1 - t) ** 3));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [runKey]); // target belongs to the result that runKey identifies

  return shown;
}
