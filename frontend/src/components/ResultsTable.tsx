import type { TriageResult } from "../types";

export function ResultsTable({ results }: { results: TriageResult[] }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Ticket</th>
            <th>Customer</th>
            <th>Category</th>
            <th>Status</th>
            <th>Rationale</th>
          </tr>
        </thead>
        <tbody>
          {results.map((r) => (
            <tr key={r.ticket_id}>
              <td className="mono">{r.ticket_id}</td>
              <td className="mono">{r.customer_id}</td>
              <td>
                <span className={`cat cat-${r.category}`}>{r.category}</span>
              </td>
              <td>
                <span className={`badge badge-${r.status}`}>{r.status}</span>
              </td>
              <td className="rationale">{r.rationale}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
