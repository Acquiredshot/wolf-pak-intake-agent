import { useEffect, useState } from "react";
import { api } from "../api";
import { CATEGORY_STYLE, SOURCE_LABEL, ago, cx } from "../format";
import type { AuditEvent, Item } from "../types";

const STEPS = ["Ingest", "Classify", "Extract", "Route", "Draft"];

export function Inbox({
  items,
  reload,
  onToast,
  onOpenQueue,
}: {
  items: Item[];
  reload: () => Promise<void>;
  onToast: (message: string) => void;
  onOpenQueue: (id: number) => void;
}) {
  const pending = items
    .filter((item) => item.status === "pending")
    .sort((a, b) => +new Date(b.received_at) - +new Date(a.received_at));
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [running, setRunning] = useState(false);
  const [phase, setPhase] = useState(-1);
  const [progress, setProgress] = useState<string | null>(null);
  const [done, setDone] = useState<{ item: Item; trace: AuditEvent[] } | null>(null);

  const selected = pending.find((item) => item.id === selectedId) ?? pending.find((item) => item.highlight) ?? pending[0] ?? null;

  useEffect(() => {
    if (selected && selectedId == null) setSelectedId(selected.id);
  }, [selected, selectedId]);

  async function runOne(item: Item) {
    setRunning(true);
    setDone(null);
    setPhase(0);
    const timer = window.setInterval(() => setPhase((current) => Math.min(4, current + 1)), 280);
    try {
      const processed = await api.process(item.id);
      const trace = [...(await api.audit(item.id))].reverse();
      window.clearInterval(timer);
      setPhase(5);
      setDone({ item: processed, trace });
      await reload();
    } catch (error) {
      window.clearInterval(timer);
      setPhase(-1);
      onToast(error instanceof Error ? error.message : "The agent could not process that message.");
    } finally {
      setRunning(false);
    }
  }

  async function runAll() {
    const queue = [...pending];
    setRunning(true);
    setDone(null);
    try {
      for (let index = 0; index < queue.length; index += 1) {
        setSelectedId(queue[index].id);
        setProgress(`${index + 1} of ${queue.length}`);
        setPhase(1);
        await api.process(queue[index].id);
        await reload();
      }
      setPhase(5);
      onToast(`Processed ${queue.length} messages. They are waiting in the review queue.`);
    } catch (error) {
      onToast(error instanceof Error ? error.message : "Processing stopped.");
    } finally {
      setProgress(null);
      setRunning(false);
    }
  }

  return (
    <div>
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.18em] text-[#93a4b8]">Unprocessed</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight">Inbox</h1>
          <p className="mt-2 max-w-2xl text-sm text-[#93a4b8]">
            {pending.length} messages have not been read by the agent. Start with the no-heat call in Ada.
          </p>
        </div>
        <button
          type="button"
          disabled={running || pending.length === 0}
          onClick={() => void runAll()}
          className="rounded-xl border border-white/15 px-4 py-2 text-sm disabled:opacity-40"
        >
          {progress ? `Processing ${progress}` : "Process all pending"}
        </button>
      </header>

      <div className="mt-4 grid items-start gap-4 lg:grid-cols-[320px_1fr]">
        <ul className="space-y-2">
          {pending.length === 0 && <li className="rounded-2xl border border-white/10 p-4 text-sm text-[#93a4b8]">Inbox clear.</li>}
          {pending.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => {
                  setSelectedId(item.id);
                  setDone(null);
                  setPhase(-1);
                }}
                className={cx(
                  "w-full rounded-2xl border px-3 py-3 text-left",
                  selected?.id === item.id && !done ? "border-[#e0b15a]/70 bg-[#e0b15a]/10" : "border-white/10 bg-[#10192a]/80",
                )}
              >
                <div className="flex items-center justify-between text-[11px] uppercase tracking-[0.14em] text-[#93a4b8]">
                  <span>{SOURCE_LABEL[item.source]}</span>
                  <span>{ago(item.received_at)}</span>
                </div>
                <div className="mt-1 text-sm font-medium">{item.subject}</div>
                {item.highlight && (
                  <div className="mt-2 text-[11px] uppercase tracking-[0.16em] text-[#e0b15a]">Walkthrough</div>
                )}
              </button>
            </li>
          ))}
        </ul>

        <article className="rounded-2xl border border-white/10 bg-[#10192a]/90 p-5">
          {done ? (
            <div>
              <p className="text-[11px] uppercase tracking-[0.16em] text-[#8fbfa8]">Draft ready for review</p>
              <h2 className="mt-2 text-2xl font-semibold">{done.item.subject}</h2>
              <p className="mt-2 text-sm text-[#c5d2e0]">
                Filed as {done.item.category ? CATEGORY_STYLE[done.item.category].label : "unclassified"} · {done.item.queue} · {done.item.urgency} urgency.
                Handling time {done.item.handling_ms} ms.
              </p>
              <ol className="mt-4 space-y-2">
                {done.trace.map((event) => (
                  <li key={event.id} className="rounded-xl border border-white/10 bg-[#0c1422] px-3 py-2">
                    <div className="text-xs uppercase tracking-[0.14em] text-[#e0b15a]">{event.step}</div>
                    <div className="mt-1 text-sm">{event.decision}</div>
                    <p className="mt-1 text-sm leading-6 text-[#c5d2e0]">{event.reasoning}</p>
                  </li>
                ))}
              </ol>
              <button
                type="button"
                onClick={() => onOpenQueue(done.item.id)}
                className="mt-4 rounded-xl bg-[#e0b15a] px-4 py-2 text-sm font-semibold text-[#1a1408]"
              >
                Open in review queue
              </button>
            </div>
          ) : selected ? (
            <div>
              <div className="text-xs uppercase tracking-[0.14em] text-[#93a4b8]">
                {selected.external_ref} · {SOURCE_LABEL[selected.source]}
                {selected.pdf_name ? ` · ${selected.pdf_name}` : ""}
              </div>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight">{selected.subject}</h2>
              <p className="mt-1 text-sm text-[#93a4b8]">
                {selected.sender_name}
                {selected.sender_email ? ` · ${selected.sender_email}` : ""}
              </p>
              <pre className="mt-4 max-h-80 overflow-auto whitespace-pre-wrap rounded-xl border border-white/10 bg-[#0c1422] p-3 text-sm leading-6">
                {selected.body}
              </pre>
              {phase >= 0 && (
                <ol className="mt-4 grid gap-2 sm:grid-cols-5">
                  {STEPS.map((step, index) => (
                    <li
                      key={step}
                      className={cx(
                        "rounded-xl border px-2 py-2 text-center text-xs uppercase tracking-[0.12em]",
                        index <= phase ? "border-[#e0b15a]/50 text-[#f3d7a1]" : "border-white/10 text-[#93a4b8]",
                      )}
                    >
                      {step}
                    </li>
                  ))}
                </ol>
              )}
              <button
                type="button"
                disabled={running}
                onClick={() => void runOne(selected)}
                className="mt-4 rounded-xl bg-[#e0b15a] px-4 py-2 text-sm font-semibold text-[#1a1408] disabled:opacity-50"
              >
                {running ? "Reading…" : "Process with agent"}
              </button>
            </div>
          ) : (
            <p className="text-sm text-[#93a4b8]">The sample inbox has been fully read. Review the drafts, or reset the demo from the sidebar.</p>
          )}
        </article>
      </div>
    </div>
  );
}
