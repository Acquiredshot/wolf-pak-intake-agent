import type { Category, Source, Status, Urgency } from "./types";

export const CATEGORY_STYLE: Record<Category, { label: string; color: string; soft: string }> = {
  new_lead: { label: "New lead", color: "#e0b15a", soft: "rgba(224,177,90,0.14)" },
  support: { label: "Support", color: "#8eb8dc", soft: "rgba(142,184,220,0.16)" },
  invoice: { label: "Invoice / billing", color: "#8fbfa8", soft: "rgba(143,191,168,0.16)" },
  scheduling: { label: "Scheduling", color: "#e09a72", soft: "rgba(224,154,114,0.16)" },
  spam: { label: "Spam", color: "#9aa6b6", soft: "rgba(154,166,182,0.16)" },
};

export const SOURCE_LABEL: Record<Source, string> = {
  email: "Email",
  web_form: "Web form",
  invoice: "Invoice",
};

export const STATUS_LABEL: Record<Status, string> = {
  pending: "Pending",
  ready: "Needs review",
  approved: "Approved",
  rejected: "Rejected",
};

export const URGENCY_RANK: Record<Urgency, number> = {
  critical: 0,
  high: 1,
  medium: 2,
  low: 3,
};

export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

export function money(value: number): string {
  return value.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

export function hours(value: number): string {
  return value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function ago(iso: string): string {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hrs = Math.round(minutes / 60);
  if (hrs < 36) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
}

export function when(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function handling(ms: number | null): string {
  if (ms == null) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export function providerLabel(active: string, model: string | null): string {
  if (active === "fallback") return "On-device rules";
  return model || active;
}
