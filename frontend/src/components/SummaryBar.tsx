import type { Summary } from "../types";

export function SummaryBar({ summary }: { summary: Summary }) {
  return (
    <div className="summary">
      <div className="stat">
        <span className="stat-num">{summary.total}</span>
        <span className="stat-label">Tickets</span>
      </div>
      <div className="stat stat-resolved">
        <span className="stat-num">{summary.resolved}</span>
        <span className="stat-label">Resolved</span>
      </div>
      <div className="stat stat-escalated">
        <span className="stat-num">{summary.escalated}</span>
        <span className="stat-label">Escalated</span>
      </div>
      <div className="by-category">
        {Object.entries(summary.by_category).map(([cat, c]) => (
          <div key={cat} className="cat-chip">
            <strong>{cat}</strong> {c.resolved}✓ / {c.escalated}⚑
          </div>
        ))}
      </div>
    </div>
  );
}
