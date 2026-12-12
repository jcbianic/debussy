// What the block of delegations at the end of a card's conversation says (card 453), without Vue: whom a delegation works for, how long it has, its state in a word and
// an icon, whom a delegation that gave back still waits for, the head that counts them, and what its owner will do. The rules (which delegation is shown, in what order, whom it waits for) are the domain's (`Cards.delegations`).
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

/** Who a delegation is, as a person reads it: its persona, else its name. */
export const delegationName = (d: Delegation): string => d.persona || d.name;

/** « pour Farrenc » for a delegation another delegation gave; nothing for one the handler gave (the block is its own). */
export const delegationFor = (d: Delegation, { t }: Tongue): string => (d.depth > 1 ? t("card.delegations.for", { name: d.by_name }) : "");

/** How long it works, until `now`; once it gave back, how long it worked. */
export const delegationTime = (d: Delegation, now: number, tongue: Tongue): string => duration(d.since, d.state === "running" ? null : d.ended_at ?? null, now, tongue);

/** Its state in a word and an icon: the colour is never alone. */
export const delegationState = (d: Delegation, { label }: Tongue): { word: string; icon: string } => ({ word: label(WORDS[d.state]), icon: ICONS[d.state] });

const RESUMED = { sleep: tk("card.delegations.resumed.sleep"), quota: tk("card.delegations.resumed.quota") } as const;

/** « coupée par la veille, reprise »: the brick says why the run was cut and the delegation goes on (`resumed`); nothing when it was not. */
export const delegationResumed = (d: Delegation, { label }: Tongue): string => (d.resumed ? label(RESUMED[d.resumed]) : "");

/** « attend X »: the brick says whom the delegation waits for (`waits`), the console only writes it. */
export const delegationWaiting = (d: Delegation, { t }: Tongue): string => (d.waits ? t("card.delegations.waits", { name: d.waits }) : "");

/** The head's counts, the ones that work first: « 2 travaillent », « 1 a rendu »; none for a state nobody is in. */
export function delegationsHead(all: readonly Delegation[], { label }: Tongue): string[] {
  return (["running", "done", "failed"] as const).flatMap((state) => {
    const n = all.filter((d) => d.state === state).length;
    return n ? [label(HEADS[state], { n })] : [];
  });
}

/** What the owner does with it, once it is over: nothing while it works. */
export const delegationAfter = (d: Delegation, { label }: Tongue): string => (d.state === "running" ? "" : label(AFTER[d.state], { name: d.by_name }));

/** What the live status says when it comes or changes state: « Clara Schumann travaille ». Never the time. */
export const delegationAnnounce = (d: Delegation, { label }: Tongue): string => label(ANNOUNCED[d.state], { name: delegationName(d) });

/** What a delegation at work is doing: « Travaille… » and its last step's line. */
export const delegationDoing = (d: Delegation, { label }: Tongue): string => (d.step?.line ? label(DOING_LINE, { line: d.step.line }) : label(DOING));

/** Nothing happened for a minute: the last step is that old, or, with no step yet, its run. A step with no time (its harness dates nothing) says nothing, it is never made up. */
export function delegationQuiet(d: Delegation, now: number): boolean {
  const at = d.state !== "running" ? NaN : d.step ? (d.step.at ? Date.parse(d.step.at) : NaN) : Date.parse(d.since);
  return !Number.isNaN(at) && now - at >= QUIET_MS;
}

/** The hint under a delegation that is over: its last word when it gave back, its error when it failed. */
export function delegationHint(d: Delegation): string {
  const text = d.state === "done" ? d.said : d.state === "failed" ? d.failure : "";
  return text.split("\n").find((l) => l.trim())?.trim() ?? "";
}
