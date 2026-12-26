// Without Vue. The rules (which delegation is shown, in what order, whom it waits for) are the domain's (`CardTrace.delegations`).
import type { Schemas } from "~/utils/gateway.gen";
import { duration, type Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";

export type Delegation = Schemas["CardDelegation"];

const WORDS = { running: tk("card.delegations.state.running"), done: tk("card.delegations.state.done"), failed: tk("card.delegations.state.failed") } as const;
const HEADS = { running: tk("card.delegations.head.running"), done: tk("card.delegations.head.done"), failed: tk("card.delegations.head.failed") } as const;
const ANNOUNCED = { running: tk("card.delegations.announce.running"), done: tk("card.delegations.announce.done"), failed: tk("card.delegations.announce.failed") } as const;
const AFTER = { done: tk("card.delegations.after.done"), failed: tk("card.delegations.after.failed") } as const;
const DOING = tk("card.delegations.doing");
const DOING_LINE = tk("card.delegations.doingLine");
const QUIET_MS = 60_000;
const ICONS = { running: "i-lucide-loader-circle", done: "i-lucide-check", failed: "i-lucide-triangle-alert" } as const;

export const delegationName = (d: Delegation): string => d.persona || d.name;

export const delegationFor = (d: Delegation, { t }: Tongue): string => (d.depth > 1 ? t("card.delegations.for", { name: d.by_name }) : "");

export const delegationTime = (d: Delegation, now: number, tongue: Tongue): string => duration(d.since, d.state === "running" ? null : d.ended_at ?? null, now, tongue);

export const delegationState = (d: Delegation, { label }: Tongue): { word: string; icon: string } => ({ word: label(WORDS[d.state]), icon: ICONS[d.state] });

const RESUMED = { sleep: tk("card.delegations.resumed.sleep"), quota: tk("card.delegations.resumed.quota") } as const;

export const delegationResumed = (d: Delegation, { label }: Tongue): string => (d.resumed ? label(RESUMED[d.resumed]) : "");

export const delegationWaiting = (d: Delegation, { t }: Tongue): string => (d.waits ? t("card.delegations.waits", { name: d.waits }) : "");

export function delegationsHead(all: readonly Delegation[], { label }: Tongue): string[] {
  return (["running", "done", "failed"] as const).flatMap((state) => {
    const n = all.filter((d) => d.state === state).length;
    return n ? [label(HEADS[state], { n })] : [];
  });
}

export const delegationAfter = (d: Delegation, { label }: Tongue): string => (d.state === "running" ? "" : label(AFTER[d.state], { name: d.by_name }));

/** Never the time. */
export const delegationAnnounce = (d: Delegation, { label }: Tongue): string => label(ANNOUNCED[d.state], { name: delegationName(d) });

export const delegationDoing = (d: Delegation, { label }: Tongue): string => (d.step?.line ? label(DOING_LINE, { line: d.step.line }) : label(DOING));

/** Nothing happened for a minute: the last step is that old, or, with no step yet, its run. A step with no time (its harness dates nothing) says nothing, it is never made up. */
export function delegationQuiet(d: Delegation, now: number): boolean {
  const at = d.state !== "running" ? NaN : d.step ? (d.step.at ? Date.parse(d.step.at) : NaN) : Date.parse(d.since);
  return !Number.isNaN(at) && now - at >= QUIET_MS;
}

export function delegationHint(d: Delegation): string {
  const text = d.state === "done" ? d.said : d.state === "failed" ? d.failure : "";
  return text.split("\n").find((l) => l.trim())?.trim() ?? "";
}
