import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { CATEGORY_STYLE, SOURCE_LABEL, STATUS_LABEL, URGENCY_RANK, ago, cx, money } from "../format";
import type { AuditEvent, Category, Item, Urgency } from "../types";

const FILTERS: Array<{ id: "all" | Category; label: string }> = [
  { id: "all", label: "All" },
  { id: "new_lead", label: "Leads" },
  { id: "support", label: "Support" },
  { id: "invoice", label: "Billing" },
  { id: "scheduling", label: "Scheduling" },
  { id: "spam", label: "Spam" },
];

export function Queue({
  items,
  focusId,
  reload,
  onToast,
  onAudit,
}: {
  items: Item[];
  focusId: number | null;
  reload: () => Promise<void>;
  onToast: (message: string) => void;
  onAudit: (ref: string) => void;
}) {
  const [filter, setFilter] = useState<"all" | Category>("all");
  const [showResolved, setShowResolved] = useState(false);
  const [selectedId, setSelectedId] = useState<number | null>(focusId);
  const [draft, setDraft] = useState("");
  const [note, setNote] = useState("");
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [busy, setBusy] = useState(false);

  const visible = useMemo(() => {
    return items
      .filter((item) => (showResolved ? item.status !== "pending" : item.status === "ready"))
      .filter((item) => filter === "all" || item.category === filter)
      .sort((a, b) => {
        const urgency = URGENCY_RANK[(a.urgency as Urgency) || "low"] - URGENCY_RANK[(b.urgency as Urgency) || "low"];
        if (urgency !== 0) return urgency;
        return +new Date(b.received_at) - +new Date(a.received_at);
      });
  }, [items, filter, showResolved]);

  const selected = items.find((item) => item.id === selectedId) ?? visible[0] ?? null;
  const listed = selected && !visible.some((item) => item.id === selected.id) ? [selected, ...visible] : visible;

  useEffect(() => {
    if (focusId) setSelectedId(focusId);
  }, [focusId]);

  useEffect(() => {
    if (selectedId == null && visible[0]) setSelectedId(visible[0].id);
  }, [selectedId, visible]);

  useEffect(() => {
    setDraft(selected?.suggested_reply ?? "");
    setNote("");
  }, [selected?.id, selected?.status, selected?.suggested_reply]);

  useEffect(() => {
    if (!selected) {
      setEvents([]);
      return;
    }
    let cancel = false;
    api.audit(selected.id).then((rows) => {
      if (!cancel) setEvents([...rows].reverse());
    }).catch(() => {
      if (!cancel) setEvents([]);
    });
    return () => {
      cancel = true;
    };
  }, [selected?.id, selected?.status]);

  const dirty = selected ? draft.trim() !== (selected.suggested_reply ?? "").trim() : false;
  const internal = (selected?.suggested_reply ?? "").startsWith("Internal note") || (selected?.suggested_reply ?? "").startsWith("No reply");
  const approveLabel = selected?.category === "spam"
    ? "Approve archive"
    : dirty
      ? "Approve edited reply"
      : internal
        ? "Approve & log"
        : "Approve & log send";

  async function decide(action: "approve" | "reject") {
    if (!selected) return;
    setBusy(true);
    try {
      const result = await api.review(selected.id, action, draft, note);
      await reload();
      onToast(result.receipt);
    } catch (error) {
      onToast(error instanceof Error ? error.message : "Review failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.18em] text-[#93a4b8]">Human in the loop</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight">Review queue</h1>
          <p className="mt-2 max-w-2xl text-sm text-[#93a4b8]">
            Maya approves, edits, or rejects. Approved customer replies are logged as sent. Nothing is delivered for real.
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm text-[#c5d2e0]">
          <input type="checkbox" checked={showResolved} onChange={(event) => setShowResolved(event.target.checked)} />
          Show resolved
        </label>
      </header>

      <div className="mt-4 flex flex-wrap gap-2">
        {FILTERS.map((chip) => (
          <button
            key={chip.id}
            type="button"
            onClick={() => setFilter(chip.id)}
            className={cx(
              "rounded-full border px-3 py-1 text-sm",
              filter === chip.id ? "border-[#e0b15a] bg-[#e0b15a]/15 text-[#f3d7a1]" : "border-white/10 text-[#c5d2e0]",
            )}
          >
            {chip.label}
          </button>
        ))}
      </div>

      <div className="mt-4 grid items-start gap-4 lg:grid-cols-[320px_1fr]">
        <ul className="max-h-[720px] space-y-2 overflow-auto pr-1">
          {listed.length === 0 && <li className="rounded-2xl border border-white/10 p-4 text-sm text-[#93a4b8]">Nothing in this view.</li>}
          {listed.map((item) => {
            const style = item.category ? CATEGORY_STYLE[item.category] : null;
            const active = selected?.id === item.id;
            return (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(item.id)}
                  className={cx(
                    "w-full rounded-2xl border px-3 py-3 text-left",
                    active ? "border-[#e0b15a]/70 bg-[#e0b15a]/10" : "border-white/10 bg-[#10192a]/80",
                  )}
                >
                  <div className="flex items-center justify-between gap-2 text-[11px] uppercase tracking-[0.14em] text-[#93a4b8]">
                    <span>{item.external_ref}</span>
                    <span>{ago(item.received_at)}</span>
                  </div>
                  <div className="mt-1 line-clamp-2 text-sm font-medium">{item.subject}</div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {style && <Pill color={style.color} soft={style.soft} text={style.label} />}
                    {item.urgency && <Pill color={urgencyColor(item.urgency)} soft="transparent" text={item.urgency} />}
                  </div>
                </button>
              </li>
            );
          })}
        </ul>

        {selected ? (
          <article className="rounded-2xl border border-white/10 bg-[#10192a]/90 p-5">
            <div className="flex flex-wrap items-center gap-2 text-xs text-[#93a4b8]">
              <span>{selected.external_ref}</span>
              <span>·</span>
              <span>{SOURCE_LABEL[selected.source]}</span>
              {selected.pdf_name && <span>· {selected.pdf_name}</span>}
              <span>·</span>
              <span>{ago(selected.received_at)}</span>
              <span className="rounded-full border border-white/10 px-2 py-0.5">{STATUS_LABEL[selected.status]}</span>
            </div>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight">{selected.subject}</h2>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {selected.category && (
                <Pill color={CATEGORY_STYLE[selected.category].color} soft={CATEGORY_STYLE[selected.category].soft} text={CATEGORY_STYLE[selected.category].label} />
              )}
              {selected.queue && <span className="text-sm text-[#c5d2e0]">Queue · {selected.queue}</span>}
              {selected.urgency && <span className="text-sm capitalize text-[#c5d2e0]">Urgency · {selected.urgency}</span>}
              {selected.confidence != null && (
                <span className="nums text-sm text-[#93a4b8]">{Math.round(selected.confidence * 100)}% confidence</span>
              )}
            </div>

            <div className="mt-5 grid gap-4 xl:grid-cols-2">
              <section>
                <h3 className="text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]">Original message</h3>
                <p className="mt-2 text-sm text-[#c5d2e0]">
                  {selected.sender_name || "Unknown sender"}
                  {selected.sender_email ? ` · ${selected.sender_email}` : ""}
                </p>
                <pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-[#0c1422] p-3 text-sm leading-6 text-[#e8eef6]">
                  {selected.body}
                </pre>
              </section>

              <section className="space-y-4">
                <h3 className="text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]">Extracted fields</h3>
                <dl className="grid grid-cols-2 gap-3">
                  <Field label="Name" value={selected.extracted?.name} />
                  <Field label="Company" value={selected.extracted?.company} />
                  <Field label="Email" value={selected.extracted?.email} />
                  <Field label="Phone" value={selected.extracted?.phone} />
                  <Field label="Service" value={selected.extracted?.requested_service} />
                  <Field label="Location" value={selected.extracted?.location} />
                  <Field label="Amount" value={selected.extracted?.amount != null ? money(selected.extracted.amount) : null} />
                  <Field label="Due date" value={selected.extracted?.due_date} />
                </dl>
                {selected.next_action && (
                  <div className="rounded-xl border border-[#8eb8dc]/30 bg-[#8eb8dc]/10 px-3 py-3">
                    <div className="text-[11px] uppercase tracking-[0.16em] text-[#8eb8dc]">Next action</div>
                    <p className="mt-1 text-sm leading-6">{selected.next_action}</p>
                  </div>
                )}
              </section>
            </div>

            <section className="mt-5">
              <label className="text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]" htmlFor="draft">
                {internal ? "Suggested next step" : "Suggested reply"}
              </label>
              {selected.status === "ready" ? (
                <>
                  <textarea
                    id="draft"
                    value={draft}
                    onChange={(event) => setDraft(event.target.value)}
                    rows={9}
                    className="mt-2 w-full rounded-xl border border-white/10 bg-[#0c1422] p-3 text-sm leading-6"
                  />
                  <label className="mt-3 block text-sm text-[#c5d2e0]" htmlFor="note">
                    Note for the audit log
                    <input
                      id="note"
                      value={note}
                      onChange={(event) => setNote(event.target.value)}
                      placeholder="Optional. Example: Called the customer first."
                      className="mt-1 w-full rounded-xl border border-white/10 bg-[#0c1422] px-3 py-2 text-sm"
                    />
                  </label>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busy || !draft.trim()}
                      onClick={() => decide("approve")}
                      className="whitespace-nowrap rounded-xl bg-[#e0b15a] px-4 py-2 text-sm font-semibold text-[#1a1408] disabled:opacity-50"
                    >
                      {busy ? "Saving…" : approveLabel}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => decide("reject")}
                      className="rounded-xl border border-[#e07a7a]/50 px-4 py-2 text-sm text-[#f0b4b4]"
                    >
                      Reject
                    </button>
                  </div>
                </>
              ) : (
                <div className={cx("mt-2 rounded-xl border p-3 text-sm leading-6 whitespace-pre-wrap", selected.status === "approved" ? "border-[#8fbfa8]/40 bg-[#8fbfa8]/10" : "border-[#e07a7a]/40 bg-[#e07a7a]/10")}>
                  <p className="mb-2 text-[11px] uppercase tracking-[0.16em]">
                    {selected.status === "approved" ? "Logged. Nothing left this machine." : "Rejected. Nothing was sent."}
                  </p>
                  {selected.final_reply || selected.suggested_reply}
                  {selected.reviewer_note && <p className="mt-3 text-[#c5d2e0]">Note: {selected.reviewer_note}</p>}
                </div>
              )}
            </section>

            <section className="mt-5">
              <div className="flex items-center justify-between">
                <h3 className="text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]">Why the agent decided this</h3>
                <button type="button" className="text-xs text-[#e0b15a]" onClick={() => onAudit(selected.external_ref)}>
                  Open in audit log
                </button>
              </div>
              <ol className="mt-3 space-y-2">
                {events.map((event) => (
                  <li key={event.id} className="rounded-xl border border-white/10 bg-[#0c1422] px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="uppercase tracking-[0.14em] text-[#e0b15a]">{event.step}</span>
                      <span className="text-[#e8eef6]">{event.decision}</span>
                      <span className="rounded-full border border-white/10 px-2 py-0.5 text-[#93a4b8]">{event.provider}</span>
                    </div>
                    <p className="mt-1 text-sm leading-6 text-[#c5d2e0]">{event.reasoning}</p>
                  </li>
                ))}
              </ol>
            </section>
          </article>
        ) : (
          <div className="rounded-2xl border border-dashed border-white/15 p-8 text-sm text-[#93a4b8]">
            The review queue is clear. Process something from the inbox, or show resolved items.
          </div>
        )}
      </div>
    </div>
  );
}

function Field({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <div>
      <dt className="text-[11px] uppercase tracking-[0.14em] text-[#93a4b8]">{label}</dt>
      <dd className="mt-1 text-sm">{value || "—"}</dd>
    </div>
  );
}

function Pill({ color, soft, text }: { color: string; soft: string; text: string }) {
  return (
    <span className="rounded-full px-2 py-0.5 text-[11px] uppercase tracking-[0.12em]" style={{ color, background: soft, border: `1px solid ${color}55` }}>
      {text}
    </span>
  );
}

function urgencyColor(urgency: Urgency): string {
  if (urgency === "critical") return "#e07a7a";
  if (urgency === "high") return "#e09a72";
  if (urgency === "medium") return "#8eb8dc";
  return "#9aa6b6";
}
