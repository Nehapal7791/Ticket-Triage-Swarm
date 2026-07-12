import { useState } from "react";
import { runTriage } from "../api/triageClient";
import type { ApiError } from "../api/errors";
import type { BatchReport } from "../types";
import { ResultsTable } from "./ResultsTable";
import { SummaryBar } from "./SummaryBar";
import { ErrorPanel } from "./ErrorPanel";

// Explicit state machine: idle -> loading -> (success | error).
type View =
  | { phase: "idle" }
  | { phase: "loading" }
  | { phase: "success"; report: BatchReport }
  | { phase: "error"; error: ApiError };

export function BatchView() {
  const [view, setView] = useState<View>({ phase: "idle" });

  async function onRun() {
    setView({ phase: "loading" });
    const result = await runTriage();
    setView(
      result.ok
        ? { phase: "success", report: result.data }
        : { phase: "error", error: result.error },
    );
  }

  return (
    <div>
      <header>
        <h1>🎫 Batch Ticket Triage</h1>
        <p className="subtitle">
          A LangGraph supervisor routes each ticket to a bounded specialist agent
          (billing · network · retention) that resolves or escalates it.
        </p>
        <button className="btn-primary" onClick={onRun} disabled={view.phase === "loading"}>
          {view.phase === "loading" ? "Running…" : "Run Triage"}
        </button>
      </header>

      {view.phase === "error" && <ErrorPanel error={view.error} onRetry={onRun} />}

      {view.phase === "success" && (
        <>
          <SummaryBar summary={view.report.summary} />
          <ResultsTable results={view.report.results} />
        </>
      )}

      {view.phase === "idle" && (
        <p className="hint">
          Click <strong>Run Triage</strong> to process all tickets.
        </p>
      )}
    </div>
  );
}
