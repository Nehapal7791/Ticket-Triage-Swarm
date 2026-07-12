import { useState } from "react";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { BatchView } from "./components/BatchView";
import { ViewerView } from "./streaming/ViewerView";
import { OpsView } from "./streaming/OpsView";

type Tab = "live" | "ops" | "batch";

const TABS: { id: Tab; label: string }[] = [
  { id: "live", label: "Live Viewer" },
  { id: "ops", label: "Ops Dashboard" },
  { id: "batch", label: "Batch Triage" },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("live");

  return (
    <ErrorBoundary>
      <nav className="topnav">
        <span className="brand">🛰 DTDL Live Support</span>
        <div className="tabs">
          {TABS.map((t) => (
            <button
              key={t.id}
              className={`tab ${tab === t.id ? "tab-on" : ""}`}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </nav>

      <main className="container">
        {tab === "live" && <ViewerView />}
        {tab === "ops" && <OpsView />}
        {tab === "batch" && <BatchView />}
      </main>
    </ErrorBoundary>
  );
}
