export type Category = "new_lead" | "support" | "invoice" | "scheduling" | "spam";
export type Source = "email" | "web_form" | "invoice";
export type Status = "pending" | "ready" | "approved" | "rejected";
export type Urgency = "low" | "medium" | "high" | "critical";

export interface Extracted {
  name: string | null;
  email: string | null;
  phone: string | null;
  company: string | null;
  amount: number | null;
  due_date: string | null;
  requested_service: string | null;
  location: string | null;
}

export interface Item {
  id: number;
  external_ref: string;
  source: Source;
  subject: string;
  body: string;
  pdf_name: string | null;
  sender_name: string | null;
  sender_email: string | null;
  received_at: string;
  status: Status;
  category: Category | null;
  confidence: number | null;
  urgency: Urgency | null;
  extracted: Extracted | null;
  queue: string | null;
  suggested_reply: string | null;
  next_action: string | null;
  final_reply: string | null;
  handling_ms: number | null;
  highlight: boolean;
  reviewer_note: string | null;
  reviewed_at: string | null;
}

export interface AuditEvent {
  id: number;
  item_id: number;
  step: string;
  decision: string;
  reasoning: string;
  provider: string;
  created_at: string;
  item_ref: string | null;
  item_subject: string | null;
}

export interface ManualMinutes {
  new_lead: number;
  support: number;
  invoice: number;
  scheduling: number;
  spam: number;
}

export interface ProviderInfo {
  configured: string;
  active: string;
  model: string | null;
  detail: string;
}

export interface Dashboard {
  processed: number;
  pending: number;
  awaiting_review: number;
  approved: number;
  rejected: number;
  by_category: { category: Category; label: string; count: number }[];
  avg_handling_ms: number | null;
  manual_minutes_total: number;
  review_minutes_total: number;
  hours_saved: number;
  cost_saved: number;
  hourly_rate: number;
  review_seconds: number;
  manual_minutes: ManualMinutes;
  provider: ProviderInfo;
  recent_sends: {
    id: number;
    external_ref: string;
    subject: string;
    reviewed_at: string | null;
    destination: string;
    status: string;
  }[];
}

export type View = "dashboard" | "queue" | "inbox" | "audit";
