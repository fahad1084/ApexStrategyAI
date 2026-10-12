import type { ReactNode } from "react";
import type { ApiError } from "../api/client";
import { CircuitLoader } from "./Logo";

/** Waiting on the API: circuit loader plus optional skeleton lines. */
export function LoadingState({ label = "Loading…", skeleton = 0 }: { label?: string; skeleton?: number }) {
  return (
    <div className="stack" aria-busy="true" style={{ gap: 10 }}>
      <CircuitLoader size={48} label={label} />
      {Array.from({ length: skeleton }, (_, i) => (
        <div key={i} className="skel" style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  );
}

/** Error panel: first line says what went wrong, the hint says what to do. */
export function ErrorState({ error, onRetry, title }: { error: ApiError; onRetry?: () => void; title?: string }) {
  const heading = title ?? (error.isSetupProblem ? "Setup required" : "Something went wrong");
  return (
    <div className="err" role="alert">
      <b>{heading}</b>
      <span>{error.message}</span>
      {error.hint && (
        <span className="muted">
          <b>How to fix:</b> {error.hint}
        </span>
      )}
      {(onRetry || error.requestId) && (
        <div className="actions">
          {onRetry && (
            <button type="button" className="btn btn-sm" onClick={onRetry}>
              Retry
            </button>
          )}
          {error.requestId && <span className="muted small mono">Request ID: {error.requestId}</span>}
        </div>
      )}
    </div>
  );
}

/** Empty state: what will appear here and how to make it appear. */
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <b>{title}</b>
      {children && <div>{children}</div>}
    </div>
  );
}

/** Assumptions, sample-data notices and other context. */
export function Note({ children }: { children: ReactNode }) {
  return <div className="note">{children}</div>;
}
