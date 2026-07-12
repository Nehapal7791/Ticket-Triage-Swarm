// REST calls for the streaming ops actions. WebSocket URLs are built here too so
// the ws:// vs wss:// choice lives in one place.

function wsUrl(path: string): string {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}${path}`;
}

export const viewerSocketUrl = (viewerId: string) => wsUrl(`/ws/viewer/${viewerId}`);
export const opsSocketUrl = () => wsUrl(`/ws/ops`);

export async function simulateBurst(streamId: string, count: number): Promise<void> {
  await fetch("/api/v1/stream/simulate", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ stream_id: streamId, count }),
  });
}

export async function resolveIncident(incidentId: string, message: string): Promise<void> {
  await fetch(`/api/v1/stream/incidents/${incidentId}/resolve`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ message }),
  });
}
