import type { AuditEvent, Dashboard, Item, ManualMinutes } from "./types";

async function fail(response: Response): Promise<never> {
  let detail = `Request failed (${response.status})`;
  try {
    const body = (await response.json()) as { detail?: string };
    if (typeof body.detail === "string" && body.detail) detail = body.detail;
  } catch {
    /* The body was not JSON. */
  }
  throw new Error(detail);
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) return fail(response);
  return (await response.json()) as T;
}

export const api = {
  items: () => get<Item[]>("/api/items"),
  dashboard: () => get<Dashboard>("/api/dashboard"),
  audit: (itemId?: number) => get<AuditEvent[]>(itemId ? `/api/audit?item_id=${itemId}` : "/api/audit"),
  process: async (id: number) => {
    const response = await fetch(`/api/items/${id}/process`, { method: "POST" });
    if (!response.ok) return fail(response);
    return (await response.json()) as Item;
  },
  review: async (id: number, action: "approve" | "reject", reply: string, note: string) => {
    const response = await fetch(`/api/items/${id}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, reply, note: note || null }),
    });
    if (!response.ok) return fail(response);
    return (await response.json()) as { item: Item; receipt: string };
  },
  saveSettings: async (input: { hourly_rate: number; review_seconds: number; manual_minutes: ManualMinutes }) => {
    const response = await fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    if (!response.ok) return fail(response);
    return (await response.json()) as Dashboard;
  },
  reset: async () => {
    const response = await fetch("/api/demo/reset", { method: "POST" });
    if (!response.ok) return fail(response);
  },
};
