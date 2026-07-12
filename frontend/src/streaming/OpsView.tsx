import { useState } from "react";
import { useWebSocket } from "./useWebSocket";
import { opsSocketUrl, resolveIncident, simulateBurst } from "./streamClient";
import type { Incident, OpsMessage, Stats } from "./types";

function Stat({ label, value, highlight }: { label: string; value: string | number; highlight?: boolean }) {
  return (
    <div className={`stat ${highlight ? "stat-hi" : ""}`}>
      <span className="stat-num">{value}</span>
      <span className="stat-label">{label}</span>
    </div>
  );
}

export function OpsView() {
  const [incidents, setIncidents] = useState<Record<string, Incident>>({});
  const [stats, setStats] = useState<Stats | null>(null);
  const [busy, setBusy] = useState(false);

  const { status } = useWebSocket<OpsMessage>(opsSocketUrl(), (msg) => {
    if (msg.type === "snapshot") {
      const map: Record<string, Incident> = {};
      for (const incident of msg.incidents) map[incident.incident_id] = incident;
      setIncidents(map);
    } else {
      setIncidents((prev) => ({ ...prev, [msg.incident.incident_id]: msg.incident }));
    }
    setStats(msg.stats);
  });

  async function onSimulate() {
    setBusy(true);
    try {
      await simulateBurst("fifa-final", 20000);
    } finally {
      setBusy(false);
    }
  }

  const RESOLVE_MESSAGE: Record<string, string> = {
    playback: "Our engineers have restored the stream — thanks for your patience!",
    access: "This has been resolved on our end — please try logging in again.",
    billing: "We've reviewed and corrected this on your account — thanks for your patience.",
    other: "This has been resolved — thanks for your patience!",
  };

  function onResolve(id: string, category: string) {
    void resolveIncident(id, RESOLVE_MESSAGE[category] ?? RESOLVE_MESSAGE.other);
  }

  const rows = Object.values(incidents).sort((a, b) => b.affected_count - a.affected_count);

  return (
    <div className="ops">
      <div className="ops-head">
        <div className="ops-title">
          🛰 Live Ops · Incident Correlation
          <span className={`dot dot-${status}`} title={status} />
        </div>
        <button className="btn-primary" onClick={onSimulate} disabled={busy}>
          {busy ? "Simulating…" : "Simulate 20k reports"}
        </button>
      </div>

      {stats && (
        <div className="statgrid">
          <Stat label="Reports" value={stats.reports.toLocaleString()} />
          <Stat label="Distinct incidents" value={stats.incidents} />
          <Stat label="Times triaged" value={stats.triaged} />
          <Stat label="Work saved" value={`${stats.work_saved_pct}%`} highlight />
          <Stat label="Viewers online" value={stats.viewers_online} />
        </div>
      )}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Issue</th>
              <th>Category</th>
              <th>Status</th>
              <th className="num">Affected</th>
              <th>Message</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} className="hint">
                  No incidents yet — click <strong>Simulate 20k reports</strong> or report one from the Live Viewer tab.
                </td>
              </tr>
            )}
            {rows.map((i) => (
              <tr key={i.incident_id}>
                <td className="mono">{i.issue_tag}</td>
                <td>{i.category}</td>
                <td>
                  <span className={`badge badge-${i.status}`}>{i.status}</span>
                </td>
                <td className="num">{i.affected_count.toLocaleString()}</td>
                <td className="rationale">{i.message}</td>
                <td>
                  {i.status === "escalated" && (
                    <button className="btn-secondary" onClick={() => onResolve(i.incident_id, i.category)}>
                      Resolve
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
