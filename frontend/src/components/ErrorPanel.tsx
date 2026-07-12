import { type ApiError, treatmentFor } from "../api/errors";

// Renders the UI treatment mapped from the error code (docs/ERROR-HANDLING.md).
export function ErrorPanel({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  const treatment = treatmentFor(error.code);

  return (
    <div className="error-panel">
      <div className="error-title">⚠ {error.message}</div>

      {treatment === "fields" && error.details && (
        <ul className="error-fields">
          {error.details.map((d, i) => (
            <li key={i}>
              <code>{d.field}</code>: {d.issue}
            </li>
          ))}
        </ul>
      )}

      {treatment === "config" && (
        <p className="error-hint">
          Check <code>LLM_PROVIDER</code> and the matching API key in your{" "}
          <code>.env</code>. The default <code>LLM_PROVIDER=ollama</code> runs a
          local model with no key.
        </p>
      )}

      {(treatment === "retry" || treatment === "generic") && (
        <button className="btn-secondary" onClick={onRetry}>
          Try again
        </button>
      )}

      <div className="error-meta">
        <span>code: {error.code}</span>
        {error.requestId && <span>request id: {error.requestId}</span>}
      </div>
    </div>
  );
}
