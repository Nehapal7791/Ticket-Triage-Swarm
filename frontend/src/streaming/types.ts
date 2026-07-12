// Mirrors the backend streaming models (app/streaming/models.py).

export type IncidentStatus = "resolved" | "escalated";

export interface Incident {
  incident_id: string;
  stream_id: string;
  issue_tag: string;
  category: string;
  status: IncidentStatus;
  message: string;
  affected_count: number;
  first_seen: string;
  resolved_at: string | null;
}

export interface Stats {
  reports: number;
  triaged: number;
  incidents: number;
  viewers_online: number;
  work_saved_pct: number;
}

export interface Reply {
  incident_id: string;
  stream_id: string;
  issue_tag: string;
  category: string;
  status: IncidentStatus;
  message: string;
  affected_count: number;
  new_incident: boolean;
}

// Messages pushed to a viewer socket.
export type ViewerMessage =
  | ({ type: "reply" } & Reply)
  | { type: "resolution"; incident: Incident };

// Messages pushed to the ops socket.
export type OpsMessage =
  | { type: "snapshot"; incidents: Incident[]; stats: Stats }
  | { type: "incident"; incident: Incident; stats: Stats };
