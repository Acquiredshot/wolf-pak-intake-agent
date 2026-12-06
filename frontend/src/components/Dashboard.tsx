import { useEffect, useState } from "react";
import { api } from "../api";
import { CATEGORY_STYLE, handling, hours, money, when } from "../format";
import type { Category, Dashboard as Dash, ManualMinutes } from "../types";

const MINUTE_FIELDS: { key: Category; label: string }[] = [
  { key: "new_lead", label: "Lead" },
  { key: "support", label: "Support" },
  { key: "invoice", label: "Invoice" },
  { key: "scheduling", label: "Schedule" },
  { key: "spam", label: "Spam" },
];

export function Dashboard({
  dash,
  onDash,
  onToast,
}: {
  dash: Dash;
  onDash: (next: Dash) => void;
  onToast: (message: string) => void;
}) {
  const [rate, setRate] = useState(String(dash.hourly_rate));
  const [reviewSeconds, setReviewSeconds] = useState(String(dash.review_seconds));
  const [minutes, setMinutes] = useState<Record<Category, string>>(textMinutes(dash.manual_minutes));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setRate(String(dash.hourly_rate));
    setReviewSeconds(String(dash.review_seconds));
    setMinutes(textMinutes(dash.manual_minutes));
  }, [dash]);

  const maxCount = Math.max(1, ...dash.by_category.map((row) => row.count));
  const totalCounted = dash.by_category.reduce((sum, row) => sum + row.count, 0) || 1;

  async function commit(next: { hourly_rate: number; review_seconds: number; manual_minutes: ManualMinutes }) {
    setSaving(true);
    try {
      const updated = await api.saveSettings(next);
      onDash(updated);
    } catch (error) {
      onToast(error instanceof Error ? error.message : "Could not save the rate.");
    } finally {
      setSaving(false);
    }
  }

  function saveFrom(rateText: string, secondsText: string, minuteMap: Record<Category, string>) {
    const hourly = Number(rateText);
    const seconds = Math.round(Number(secondsText));
    const parsed = parseMinutes(minuteMap);
    if (!Number.isFinite(hourly) || hourly < 0 || hourly > 1000 || parsed == null) return;
    if (!Number.isFinite(seconds) || seconds < 0 || seconds > 3600) return;
    void commit({ hourly_rate: hourly, review_seconds: seconds, manual_minutes: parsed });
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="text-[11px] uppercase tracking-[0.18em] text-[#93a4b8]">Sample inbox · Lakeshore Comfort HVAC</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight">What this pile is worth</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-[#93a4b8]">
          The agent reads every message. A person still approves every draft. The hours below are the reading they no
          longer have to do from scratch.
        </p>
      </header>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Processed" value={String(dash.processed)} hint="Classified and drafted" />
        <Stat label="Awaiting review" value={String(dash.awaiting_review)} hint="Nothing sent yet" />
        <Stat label="Approved" value={String(dash.approved)} hint={`${dash.rejected} rejected`} />
        <Stat label="Avg. agent time" value={handling(dash.avg_handling_ms)} hint="Wall clock on this machine" />
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.25fr_0.9fr]">
        <article className="rounded-2xl border border-white/10 bg-[#10192a]/90 p-5">
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-lg font-semibold">By category</h2>
            <p className="text-xs text-[#93a4b8]">{dash.pending} still in the inbox</p>
          </div>
          <div className="mt-4 flex h-2.5 overflow-hidden rounded-full bg-white/5">
            {dash.by_category.map((row) => (
              <div
                key={row.category}
                style={{
                  width: `${(row.count / totalCounted) * 100}%`,
                  background: CATEGORY_STYLE[row.category].color,
                }}
                title={`${row.label}: ${row.count}`}
              />
            ))}
          </div>
          <ul className="mt-5 space-y-3">
            {dash.by_category.map((row) => {
              const style = CATEGORY_STYLE[row.category];
              const manualHours = (row.count * numberOr(minutes[row.category], dash.manual_minutes[row.category])) / 60;
              return (
                <li key={row.category} className="grid grid-cols-1 items-center gap-1 text-sm sm:grid-cols-[140px_1fr_auto] sm:gap-3">
                  <span className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: style.color }} />
                    {style.label}
                  </span>
                  <span className="h-1.5 overflow-hidden rounded-full bg-white/5">
                    <span
                      className="block h-full rounded-full"
                      style={{ width: `${(row.count / maxCount) * 100}%`, background: style.color }}
                    />
                  </span>
                  <span className="nums text-right text-[#c5d2e0]">
                    {row.count}
                    <span className="ml-2 text-xs text-[#93a4b8]">{hours(manualHours)} hrs</span>
                  </span>
                </li>
              );
            })}
          </ul>
        </article>

        <article className="relative overflow-hidden rounded-2xl border border-[#e0b15a]/40 bg-[#141b16] p-5 shadow-[0_0_80px_rgba(224,177,90,0.06)]">
          <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#e0b15a] to-transparent" />
          <p className="text-[11px] uppercase tracking-[0.18em] text-[#e0b15a]">Estimated value</p>
          <div className="mt-3 flex flex-wrap items-end gap-x-8 gap-y-2">
            <div>
              <div className="serif nums text-5xl text-[#f3d7a1]">{hours(dash.hours_saved)}</div>
              <div className="mt-1 text-sm text-[#c5d2e0]">hours saved</div>
            </div>
            <div>
              <div className="serif nums text-5xl text-[#f3d7a1]">{money(dash.cost_saved)}</div>
              <div className="mt-1 text-sm text-[#c5d2e0]">labor cost avoided</div>
            </div>
          </div>

          <label className="mt-6 block text-sm">
            <span className="text-[#c5d2e0]">Loaded hourly rate</span>
            <span className="mt-1 flex items-center gap-2">
              <span className="text-[#e0b15a]">$</span>
              <input
                aria-label="Loaded hourly rate"
                inputMode="decimal"
                value={rate}
                onChange={(event) => setRate(event.target.value)}
                onBlur={() => saveFrom(rate, reviewSeconds, minutes)}
                className="nums w-28 rounded-xl border border-[#e0b15a]/40 bg-[#0c1422] px-3 py-2 text-lg text-[#f3d7a1]"
              />
              <span className="text-xs text-[#93a4b8]">{saving ? "Saving…" : "per hour"}</span>
            </span>
          </label>

          <dl className="mt-5 space-y-1.5 text-sm">
            <Row label="Manual triage" value={`${hours(dash.manual_minutes_total / 60)} hrs`} />
            <Row label="Human review" value={`− ${hours(dash.review_minutes_total / 60)} hrs`} />
            <Row label="Net saved" value={`${hours(dash.hours_saved)} hrs`} strong />
          </dl>

          <div className="mt-5 border-t border-white/10 pt-4">
            <p className="text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]">Planning assumptions</p>
            <div className="mt-3 grid grid-cols-5 gap-2">
              {MINUTE_FIELDS.map(({ key, label }) => (
                <label key={key} className="text-[11px] text-[#93a4b8]">
                  {label}
                  <input
                    aria-label={`${label} minutes`}
                    inputMode="decimal"
                    value={minutes[key]}
                    onChange={(event) => setMinutes({ ...minutes, [key]: event.target.value })}
                    onBlur={() => saveFrom(rate, reviewSeconds, minutes)}
                    className="nums mt-1 w-full rounded-lg border border-white/10 bg-[#0c1422] px-2 py-1.5 text-sm text-[#e8eef6]"
                  />
                  <span className="mt-1 block">min</span>
                </label>
              ))}
            </div>
            <label className="mt-3 block text-[11px] text-[#93a4b8]">
              Seconds to approve one draft
              <input
                aria-label="Seconds to approve one draft"
                inputMode="numeric"
                value={reviewSeconds}
                onChange={(event) => setReviewSeconds(event.target.value)}
                onBlur={() => saveFrom(rate, reviewSeconds, minutes)}
                className="nums mt-1 w-24 rounded-lg border border-white/10 bg-[#0c1422] px-2 py-1.5 text-sm text-[#e8eef6]"
              />
            </label>
            <p className="mt-3 text-xs leading-5 text-[#93a4b8]">
              Planning estimate for the sales conversation, not a time study. Change the rate and the minute
              assumptions live while you talk.
            </p>
          </div>
        </article>
      </section>

      <article className="rounded-2xl border border-white/10 bg-[#10192a]/90 p-5">
        <h2 className="text-lg font-semibold">Recently approved</h2>
        <p className="mt-1 text-xs text-[#93a4b8]">Logged as sent. No message left this machine.</p>
        <ul className="mt-4 divide-y divide-white/5">
          {dash.recent_sends.length === 0 && <li className="py-3 text-sm text-[#93a4b8]">Nothing approved yet.</li>}
          {dash.recent_sends.map((send) => (
            <li key={send.id} className="flex flex-wrap items-baseline justify-between gap-2 py-3 text-sm">
              <div>
                <span className="text-[#93a4b8]">{send.external_ref}</span>
                <span className="ml-2">{send.subject}</span>
              </div>
              <div className="text-xs text-[#93a4b8]">
                {send.destination} · {when(send.reviewed_at)}
              </div>
            </li>
          ))}
        </ul>
      </article>
    </div>
  );
}

function textMinutes(map: ManualMinutes): Record<Category, string> {
  return {
    new_lead: String(map.new_lead),
    support: String(map.support),
    invoice: String(map.invoice),
    scheduling: String(map.scheduling),
    spam: String(map.spam),
  };
}

function parseMinutes(map: Record<Category, string>): ManualMinutes | null {
  const next = {} as ManualMinutes;
  for (const key of Object.keys(map) as Category[]) {
    const value = Number(map[key]);
    if (!Number.isFinite(value) || value < 0 || value > 180) return null;
    next[key] = value;
  }
  return next;
}

function numberOr(text: string, fallback: number): number {
  const value = Number(text);
  return Number.isFinite(value) ? value : fallback;
}

function Stat({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <article className="rounded-2xl border border-white/10 bg-[#10192a]/90 px-4 py-4">
      <p className="text-[11px] uppercase tracking-[0.16em] text-[#93a4b8]">{label}</p>
      <p className="serif nums mt-2 text-4xl text-[#f4f7fb]">{value}</p>
      <p className="mt-1 text-xs text-[#93a4b8]">{hint}</p>
    </article>
  );
}

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={strong ? "flex justify-between border-t border-white/10 pt-1.5 font-medium text-[#f3d7a1]" : "flex justify-between text-[#c5d2e0]"}>
      <span>{label}</span>
      <span className="nums">{value}</span>
    </div>
  );
}
