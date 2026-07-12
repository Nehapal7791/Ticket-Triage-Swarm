// Mirrors the backend BatchReport shape (app/models.py).

export type Category = "billing" | "network" | "retention";
export type Status = "resolved" | "escalated";

export interface TriageResult {
  ticket_id: string;
  customer_id: string;
  category: Category;
  status: Status;
  rationale: string;
  evidence: Record<string, unknown>;
}

export interface CategoryCount {
  resolved: number;
  escalated: number;
}

export interface Summary {
  total: number;
  resolved: number;
  escalated: number;
  by_category: Record<Category, CategoryCount>;
}

export interface BatchReport {
  results: TriageResult[];
  summary: Summary;
}
