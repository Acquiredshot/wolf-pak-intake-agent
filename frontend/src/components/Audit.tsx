import { useEffect, useMemo, useState } from "react";
import { cx, when } from "../format";
import type { AuditEvent } from "../types";

const STEPS = ["all", "ingest", "classify", "extract", "route", "draft", "review"];

export function Audit({ events, preset }: { events: AuditEvent[]; preset: string }) {
  const [query, setQuery] = useState(preset);
  const [step, setStep] = useState("all");
  const [openId, setOpenId] = useState<number | null>(null);

  useEffect(() => {
    if (preset) setQuery(preset);
  }, [preset]);

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return events.filter((event) => {
      if (step !== "all" && event.step !== step) return false;
      if (!needle) return true;
      const haystack = [event.item_ref, event.item_subject, event.decision, event.reasoning, event.provider, event.step]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return haystack.includes(needle);
    });
  }, [events, query, step]);

  return (
    <div>
      <header>
        <p className="text-[11px] uppercase tracking-[0.18em] text-[#93a4b8]">Trust record</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight">Audit log</h1>
        <p className="mt-2 max-w-2xl text-sm text-[#93a4b8]">
          Every agent step and every human decision, with the reason written down. This is what a buyer can ask to see.
        </p>
      </header>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search a ref, subject, or reason"
          aria-label="Search the audit log"
          className="w-full max-w-sm rounded-xl border border-white/10 bg-[#0c1422] px-3 py-2 text-sm"
        />
        {STEPS.map((name) => (
          <button
            key={name}
            type="button"
            onClick={() => setStep(name)}
            className={cx(
              "rounded-full border px-3 py-1 text-xs uppercase tracking-[0.12em]",
              step === name ? "border-[#e0b15a] text-[#f3d7a1]" : "border-white/10 text-[#93a4b8]",
            )}
          >
            {name}
          </button>
        ))}
      </div>

      <p className="mt-3 text-xs text-[#93a4b8]">{visible.length} events</p>

      <ul className="mt-3 space-y-2">
        {visible.map((event) => {
          const open = openId === event.id;
          return (
            <li key={event.id} className="rounded-2xl border border-white/10 bg-[#10192a]/90">
              <button type="button" onClick={() => setOpenId(open ? null : event.id)} className="w-full px-4 py-3 text-left">
                <div className="flex flex-wrap items-center gap-2 text-xs text-[#93a4b8]">
                  <span className="nums">{when(event.created_at)}</span>
                  <span className="text-[#e0b15a]">{event.item_ref}</span>
                  <span className="uppercase tracking-[0.12em]">{event.step}</span>
                  <span className="rounded-full border border-white/10 px-2 py-0.5">{event.provider}</span>
                </div>
                <div className="mt-1 text-sm font-medium">{event.decision}</div>
                <div className="mt-1 line-clamp-1 text-sm text-[#93a4b8]">{event.item_subject}</div>
              </button>
              {open && <p className="border-t border-white/10 px-4 py-3 text-sm leading-6 text-[#c5d2e0]">{event.reasoning}</p>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
