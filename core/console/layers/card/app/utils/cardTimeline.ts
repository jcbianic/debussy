// Without Vue or Nuxt.
import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { dayOf, hour, lasting, shortTime, usd, type Tongue } from "../../../../app/utils/format.ts";
import { journalLineIcon, journalLineText } from "../../../../app/utils/journal.ts";

export type CardTimelineView = Schemas["Timeline"];
export type CardPhase = Schemas["TimelinePhase"];
export type CardRow = Schemas["TimelineRow"];
export type CardSplit = Schemas["TimeSplit"];


export const CARD_PARTS = [
  { key: "wait_s", label: tk("card.timeline.wait"), hint: tk("card.timeline.waitPartHint") },
  { key: "work_s", label: tk("card.timeline.work"), hint: tk("card.timeline.workHint") },
  { key: "job_run_s", label: tk("card.timeline.jobRun"), hint: tk("card.timeline.jobRunHint") },
  { key: "job_queued_s", label: tk("card.timeline.jobQueued"), hint: tk("card.timeline.jobQueuedHint") },
  { key: "system_s", label: tk("card.timeline.system"), hint: tk("card.timeline.systemHint") },
] as const;
export type CardPart = (typeof CARD_PARTS)[number]["key"];

/** Whole percents that add up to 100 (the largest remainders round up). */
export function cardSplitPct(x: CardSplit): Record<CardPart, number> {
  const keys = CARD_PARTS.map((p) => p.key);
  const total = keys.reduce((a, k) => a + x[k], 0);
  const out = Object.fromEntries(keys.map((k) => [k, 0])) as Record<CardPart, number>;
  if (total <= 0) return out;
  const raw = keys.map((k) => (x[k] * 100) / total);
  const floor = raw.map(Math.floor);
  let rest = 100 - floor.reduce((a, n) => a + n, 0);
  for (const i of keys.keys().toArray().sort((a, b) => raw[b]! - floor[b]! - (raw[a]! - floor[a]!) || a - b)) if (rest > 0 && x[keys[i]!] > 0) { floor[i]!++; rest--; }
  keys.forEach((k, i) => (out[k] = floor[i]!));
  return out;
}

/** Never under 2 %, to stay seen. */
export const cardPhaseWidth = (s: number, longest: number): number => (longest > 0 && s > 0 ? Math.min(100, Math.max(2, Math.round((s * 100) / longest))) : 0);

export type CardSaid = { text: string; bold?: boolean }[];

export function cardTimelineSummary(tl: CardTimelineView, outcome = "", tongue: Tongue): CardSaid {
  const { t } = tongue;
  const head = outcome === "success" ? t("card.timeline.delivered") : outcome === "failure" ? t("card.timeline.closed") : tl.live ? t("card.timeline.going") : t("card.timeline.archived");
  const out: CardSaid = [{ text: head }, { text: lasting(tl.total_s, tongue), bold: true }];
  if (tl.cost_usd > 0) out.push({ text: ", " }, { text: usd(tl.cost_usd, tongue), bold: true });
  out.push({ text: "." });
  if (tl.after_s > 0) out.push({ text: t("card.timeline.then") }, { text: lasting(tl.after_s, tongue), bold: true }, { text: outcome === "failure" ? t("card.timeline.afterClosed") : t("card.timeline.afterDelivered") });
  if (tl.waiting_s > 0) out.push({ text: t("card.timeline.awaitsYou") }, { text: lasting(tl.waiting_s, tongue), bold: true }, { text: "." });
  if (!outcome && tl.live) return out;
  const pct = cardSplitPct(tl.split);
  const bits = ([[t("card.timeline.worked"), "work_s"], [t("card.timeline.ranJobs"), "job_run_s"], [t("card.timeline.waitedJobs"), "job_queued_s"], [t("card.timeline.waitedYou"), "wait_s"], [t("card.timeline.waitedSystem"), "system_s"]] as const).filter(([, k]) => tl.split[k] > 0);
  if (!bits.length) return out;
  out.push({ text: t("card.timeline.it") });
  bits.forEach(([text, k], i) => out.push({ text: i === 0 ? text : i === bits.length - 1 ? `${t("card.timeline.and")}${text}` : `, ${text}` }, { text: lasting(tl.split[k], tongue), bold: true }, { text: ` (${pct[k]} %)` }));
  out.push({ text: "." });
  return out;
}

export function cardWaitHint(tl: CardTimelineView, tongue: Tongue): string {
  const { t } = tongue;
  const waits = tl.phases.flatMap((p) => p.rows).filter((r) => r.kind === "wait");
  if (!waits.length) return "";
  return t("card.timeline.waitHint", { n: waits.length, longest: lasting(Math.max(...waits.map((r) => r.seconds)), tongue) });
}

export type CardFrictionChip = { kind: string; text: string; tone: "bad" | "warn"; icon: string };
const FRICTION: Record<string, Omit<CardFrictionChip, "kind" | "text"> & { text: MessageKey }> = {
  failed: { tone: "bad", icon: "i-lucide-circle-x", text: tk("card.timeline.friction.failed") },
  long_wait: { tone: "warn", icon: "i-lucide-clock", text: tk("card.timeline.friction.longWait") },
  not_green: { tone: "warn", icon: "i-lucide-undo-2", text: tk("card.timeline.friction.notGreen") },
  job_failed: { tone: "bad", icon: "i-lucide-circle-x", text: tk("card.timeline.friction.jobFailed") },
  long_queue: { tone: "warn", icon: "i-lucide-clock", text: tk("card.timeline.friction.longQueue") },
};
export const cardFrictionChips = (t: CardTimelineView, { label }: Tongue): CardFrictionChip[] =>
  t.friction.map((f) => ({ kind: f.kind, tone: FRICTION[f.kind]!.tone, icon: FRICTION[f.kind]!.icon, text: label(FRICTION[f.kind]!.text, { n: f.count }) }));

export const cardPhaseLabel = (p: CardPhase, { t }: Tongue): string => (p.state ? p.label : t("card.timeline.beforeFirst"));

export function cardPhaseWindow(p: CardPhase, zone: string, tongue: Tongue): string {
  const { t } = tongue;
  const start = shortTime(p.start, zone, tongue);
  if (p.open) return `${start} → ${t("card.timeline.nowWord")}`;
  return `${start} → ${dayOf(p.end, zone) === dayOf(p.start, zone) ? hour(p.end, zone) : shortTime(p.end, zone, tongue)}`;
}

export const cardPhaseUnfolded = (p: CardPhase, last: boolean): boolean => last || p.rows.some((r) => r.friction || r.long_queue);

export function cardRowText(r: CardRow, tongue: Tongue): string {
  const { t, label } = tongue;
  if (r.kind === "run") return t("card.timeline.runRow", { session: r.session_name, run: r.run, status: CARD_RUN[r.status] ? label(CARD_RUN[r.status]!) : r.status });
  if (r.kind === "wait") return `${t("card.timeline.waitRow", { text: r.text })}${r.open ? t("card.timeline.waitOpen") : ""}`;
  if (r.kind === "job") return `${t("card.timeline.job.label", { id: r.job })} ${r.text} · ${cardJobWord(r, tongue)}`;
  return `${r.actor_name} ${journalLineText(r, tongue)}`;
}
/** The card's layer copies the queue tab's words: it uses no `queue.*` key. */
const CARD_JOB: Record<string, MessageKey> = {
  queued: tk("card.timeline.job.queued"), running: tk("card.timeline.job.running"), ok: tk("card.timeline.job.ok"), expired: tk("card.timeline.job.expired"),
  memory: tk("card.timeline.job.memory"), lost: tk("card.timeline.job.lost"), cancelled: tk("card.timeline.job.cancelled"),
};
export const cardJobWord = (r: CardRow, { t, label }: Tongue): string =>
  r.status === "failed" ? t("card.timeline.job.failed", { code: r.code ?? "?" }) : CARD_JOB[r.status] ? label(CARD_JOB[r.status]!) : r.status;
/** The wait is long past 20 minutes. */
export const cardJobCells = (r: CardRow, tongue: Tongue): { queued: string; ran: string; long: boolean } => ({
  queued: lasting(r.queued_s, tongue), ran: r.seconds || r.status === "running" ? lasting(r.seconds, tongue) : "", long: r.long_queue,
});
const CARD_RUN: Record<string, MessageKey> = { starting: tk("card.timeline.run.starting"), running: tk("card.timeline.run.running"), done: tk("card.timeline.run.done"), failed: tk("card.timeline.run.failed"), stopped: tk("card.timeline.run.stopped"), lost: tk("card.timeline.run.lost") };

export function cardRowIcon(r: CardRow): string {
  if (r.kind === "run") return r.friction ? "i-lucide-circle-x" : "i-lucide-terminal";
  if (r.kind === "wait") return "i-lucide-hourglass";
  if (r.kind === "job") return r.friction ? "i-lucide-circle-x" : "i-lucide-cog";
  return journalLineIcon(r);
}
