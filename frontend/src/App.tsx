import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { Audit } from "./components/Audit";
import { Dashboard } from "./components/Dashboard";
import { Inbox } from "./components/Inbox";
import { Mark } from "./components/Logo";
import { Queue } from "./components/Queue";
import { cx, providerLabel } from "./format";
import type { AuditEvent, Dashboard as Dash, Item, View } from "./types";

const NAV: { id: View; label: string }[] = [
  { id: "dashboard", label: "Dashboard" },
  { id: "inbox", label: "Inbox" },
  { id: "queue", label: "Review queue" },
  { id: "audit", label: "Audit log" },
];

function readView(): View {
  const hash = window.location.hash.replace("#", "");
  if (hash === "inbox" || hash === "queue" || hash === "audit" || hash === "dashboard") return hash;
  return "dashboard";
}

export function App() {
  const [view, setView] = useState<View>(readView);
  const [items, setItems] = useState<Item[]>([]);
  const [dash, setDash] = useState<Dash | null>(null);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [focusId, setFocusId] = useState<number | null>(null);
  const [auditPreset, setAuditPreset] = useState("");

  const reload = useCallback(async () => {
    const [nextItems, nextDash, nextEvents] = await Promise.all([api.items(), api.dashboard(), api.audit()]);
    setItems(nextItems);
    setDash(nextDash);
    setEvents(nextEvents);
  }, []);

  useEffect(() => {
    reload()
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "The API is not reachable.");
      })
      .finally(() => setLoading(false));
  }, [reload]);

  useEffect(() => {
    const onHash = () => setView(readView());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 5200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function go(next: View) {
    window.location.hash = next;
    setView(next);
  }

  async function reset() {
    if (!window.confirm("Reset the sample inbox? The hourly rate you typed stays.")) return;
    try {
      await api.reset();
      await reload();
      setToast("Sample inbox restored.");
      go("dashboard");
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Reset failed.");
    }
  }

  const ready = items.filter((item) => item.status === "ready").length;
  const pending = items.filter((item) => item.status === "pending").length;

  return (
    <div className="min-h-screen md:grid md:grid-cols-[260px_1fr]">
      <aside className="flex flex-col gap-6 border-b border-white/10 bg-[#0a101b]/95 px-4 py-5 md:min-h-screen md:border-b-0 md:border-r">
        <div className="flex items-center gap-3">
          <Mark />
          <div>
            <div className="serif text-lg leading-none tracking-wide text-[#f3d7a1]">WOLF-PAK</div>
            <div className="mt-1 text-[11px] uppercase tracking-[0.18em] text-[#93a4b8]">Innovations LLC</div>
          </div>
        </div>
        <div>
          <div className="text-sm font-medium">Intake Agent</div>
          <div className="mt-1 text-xs leading-5 text-[#93a4b8]">Lakeshore Comfort HVAC · sample tenant · Grand Rapids</div>
        </div>
        <nav className="flex gap-2 overflow-auto md:flex-col">
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => go(item.id)}
              aria-current={view === item.id ? "page" : undefined}
              className={cx(
                "rounded-xl px-3 py-2 text-left text-sm whitespace-nowrap",
                view === item.id ? "bg-[#e0b15a]/15 text-[#f3d7a1]" : "text-[#c5d2e0] hover:bg-white/5",
              )}
            >
              <span>{item.label}</span>
              {item.id === "queue" && ready > 0 && <span className="nums ml-2 text-xs text-[#93a4b8]">{ready}</span>}
              {item.id === "inbox" && pending > 0 && <span className="nums ml-2 text-xs text-[#93a4b8]">{pending}</span>}
            </button>
          ))}
        </nav>
        <div className="mt-auto hidden rounded-2xl border border-white/10 bg-[#10192a] p-3 md:block">
          <div className="text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]">Reviewer</div>
          <div className="mt-1 text-sm font-medium">Maya Chen</div>
          <div className="text-xs text-[#93a4b8]">Office manager · approves every draft</div>
          <div className="mt-3 text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]">Agent</div>
          <div className="mt-1 text-sm" title={dash?.provider.detail}>
            {dash ? providerLabel(dash.provider.active, dash.provider.model) : "…"}
          </div>
        </div>
        <button type="button" onClick={() => void reset()} className="text-left text-xs text-[#93a4b8] underline-offset-2 hover:underline">
          Reset sample inbox
        </button>
        <p className="text-[11px] leading-5 text-[#6f8094]">Wolf-Pak Innovations LLC · Michigan. A person approves every send.</p>
      </aside>

      <main className="px-4 py-6 md:px-8 md:py-8">
        <div className="mx-auto max-w-[1120px]">
          {loading && <p className="text-sm text-[#93a4b8]">Loading the sample inbox…</p>}
          {error && (
            <div className="rounded-2xl border border-[#e07a7a]/40 bg-[#e07a7a]/10 p-4 text-sm">
              {error}. Start the API with <span className="font-medium">make demo</span> and reload this page.
            </div>
          )}
          {!loading && !error && view === "dashboard" && dash && (
            <Dashboard dash={dash} onDash={setDash} onToast={setToast} />
          )}
          {!loading && !error && view === "inbox" && (
            <Inbox
              items={items}
              reload={reload}
              onToast={setToast}
              onOpenQueue={(id) => {
                setFocusId(id);
                go("queue");
              }}
            />
          )}
          {!loading && !error && view === "queue" && (
            <Queue
              items={items}
              focusId={focusId}
              reload={reload}
              onToast={setToast}
              onAudit={(ref) => {
                setAuditPreset(ref);
                go("audit");
              }}
            />
          )}
          {!loading && !error && view === "audit" && <Audit events={events} preset={auditPreset} />}
        </div>
      </main>

      {toast && (
        <div role="status" className="fixed bottom-4 left-1/2 z-20 w-[min(520px,calc(100%-2rem))] -translate-x-1/2 rounded-2xl border border-[#e0b15a]/40 bg-[#141b16] px-4 py-3 text-sm leading-6 shadow-2xl">
          {toast}
        </div>
      )}
    </div>
  );
}
