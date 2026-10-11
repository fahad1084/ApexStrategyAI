import type { ReactNode } from "react";
import type { ApiError } from "../api/client";

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="state state-loading" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ error, onRetry, title }: { error: ApiError; onRetry?: () => void; title?: string }) {
  const heading = title ?? (error.isSetupProblem ? "Setup required" : "Something went wrong");
  return (
    <div className={`state state-error ${error.isSetupProblem ? "state-setup" : ""}`} role="alert">
      <strong>{heading}</strong>
      <p>{error.message}</p>
      {error.hint && (
        <p className="hint">
          <span className="hint-label">How to fix:</span> {error.hint}
        </p>
      )}
      <div className="state-actions">
        {onRetry && (
          <button type="button" className="btn btn-secondary" onClick={onRetry}>
            Retry
          </button>
        )}
        {error.requestId && <span className="muted small">Request ID: {error.requestId}</span>}
      </div>
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state state-empty">
      <strong>{title}</strong>
      {children && <div>{children}</div>}
    </div>
  );
}
