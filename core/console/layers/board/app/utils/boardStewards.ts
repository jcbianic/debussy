// What a board's stewards look like on its page (the Veille): the gateway's `Stewards` (GET /boards/{id}/stewards), found by their key and
// worded. The Card brick decides everything (who is in charge, which card is next, when): this words it. Without Vue or Nuxt: tested by
// `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { boardUntilText } from "./boards.ts";
import { dayOf, hour, lasting } from "../../../../app/utils/format.ts";

/** A steward the board declares and where it is: its post, its status, the cards told to it (`kind` `task`: the guard; `stage`: a state's). */
export type BoardStewardState = Schemas["StewardState"];
export type BoardStewardCard = Schemas["StewardCard"];
export type BoardStewards = Schemas["Stewards"];

export type BoardKeeper = Schemas["Keeper"];
export type BoardHandled = Schemas["Handled"];
export type BoardReliefOf = Schemas["debussy__card__views__Relief"];

/** The two views of a steward's panel: what it does, or the conversation with it. */
export type BoardStewardsView = "activity" | "talk";

/** The key of a state's stage steward, the one the brick gives its entry. */
export const boardStageKey = (state: string) => `stage:${state}`;

/** The entry of a state's stage steward (the archivist's included), if the board declares one: a search by key, nothing more. */
export const boardStewardFor = (stewards: readonly BoardStewardState[] | undefined, state: string): BoardStewardState | undefined =>
  stewards?.find((m) => m.id === boardStageKey(state));

/** The agent that holds a steward's post (its first holder), or the post's function when none is named: who the Director talks to. */
export const boardStewardAgent = (m: Pick<BoardStewardState, "post">): string => m.post.agents[0]?.agent ?? m.post.function ?? "";

/** The name of that agent, as a person reads it (the function when no holder is named). */
export const boardStewardAgentName = (m: Pick<BoardStewardState, "post">): string => m.post.agents[0]?.agent_name ?? m.post.function ?? "";

/** A duration of minutes: « 5 min », « 1 h », « 1 h 30 ». */
export const boardMinutesText = (m: number, { t }: Tongue): string =>
  m < 60 ? t("board.minutes.minutes", { n: m }) : m % 60 ? t("board.minutes.hoursMinutes", { h: Math.floor(m / 60), m: m % 60 }) : t("board.minutes.hours", { n: m / 60 });

/** What a task steward or a stage steward does, in a sentence turned from the fields of its entry (`stateLabel`: its state's label). */
export function boardStewardDoes(m: BoardStewardState, stateLabel: string, tongue: Tongue): string {
  const { t } = tongue;
  if (m.kind === "task") return t("board.stewards.doesTask", { stalled: boardMinutesText(m.stalled, tongue), n: m.pool });
  const when = m.after ? t("board.stewards.afterStay", { after: boardMinutesText(m.after, tongue) }) : t("board.stewards.atEntry");
  if (m.archiving) return t("board.stewards.doesArchive", { state: stateLabel, when });
  return t("board.stewards.doesStage", { state: stateLabel, when });
}

/** The next card to tell: « n° 57 dans 4 min », « n° 57 · due », or « à la prochaine entrée » when the brick knows none. */
export function boardStewardNext(m: BoardStewardState, now: number, tongue: Tongue): string {
  const { t } = tongue;
  if (!m.next_card) return t("board.stewards.nextEntry");
  return Date.parse(m.next_at) <= now ? t("board.stewards.nextDue", { card: m.next_card }) : t("board.stewards.nextAt", { card: m.next_card, until: boardUntilText(m.next_at, now, tongue) });
}

/** A steward's status as a word (the brick's: `unborn`, `idle`, `running`, `failed`). */
export const BOARD_STEWARD_STATUS: Record<string, MessageKey> = {
  running: tk("board.stewards.status.running"), idle: tk("board.stewards.status.idle"), unborn: tk("board.stewards.status.unborn"), failed: tk("board.stewards.status.failed"), off: tk("board.stewards.status.off"),
};
/** A status said: the word of the table, or the brick's own when the console does not know it. */
export const boardStewardStatus = (status: string, { label }: Tongue): string => (BOARD_STEWARD_STATUS[status] ? label(BOARD_STEWARD_STATUS[status]) : status);

/** The minute an instant fell in, « 09:05 » (UTC, as the console's day times); nothing for an instant that is not one. */
export const boardClock = (at: string): string => (Number.isNaN(Date.parse(at)) ? "" : new Date(at).toISOString().slice(11, 16));

/** What a switched-off steward's mark says: « suspendu depuis 09:05 ». */
export const boardOffText = (m: Pick<BoardStewardState, "off_since">, { t }: Tongue): string => t("board.stewards.offText", { at: boardClock(m.off_since ?? "") });

/** The keeper a panel is about: the one chosen (`name`), else the one at work, else the one that failed, else the first; undefined while there is none. */
export const boardKeeperShown = (m: BoardStewardState, name: string): BoardKeeper | undefined =>
  m.keepers.find((k) => k.name === name) ?? m.keepers.find((k) => k.status === "running") ?? m.keepers.find((k) => k.status === "failed") ?? m.keepers[0];

/** What a post's status is for one of its keepers, a suspended post's keepers resting with it: the word of `BOARD_STEWARD_STATUS`. */
export const boardKeeperStatus = (m: BoardStewardState, k: BoardKeeper): string => (m.status === "off" ? "off" : k.status || "idle");

/** The sessions a post has had, its reliefs included, and what they cost: « 3 sessions, relèves comprises ». */
export const boardSessionsText = (m: BoardStewardState, { t }: Tongue): string => {
  const n = m.agents.reduce((sum, a) => sum + a.sessions, 0);
  return m.status === "unborn" || !n ? t("board.stewards.spentNone") : t("board.stewards.sessions", { n });
};

/** The session of a keeper as its assignment holds it (its current one), for its times. */
export const boardKeeperSession = (m: BoardStewardState, k: BoardKeeper) => m.agents.find((a) => a.name === k.name)?.current ?? null;

/** Where the state line of the header stands: since when a steward is off, how many keepers work, fail or rest, or since when the one keeper has. */
export function boardSinceText(m: BoardStewardState, now: number, tongue: Tongue): string {
  const { t } = tongue;
  if (m.status === "off") return t("board.stewards.offHere", { at: boardClock(m.off_since ?? "") });
  if (m.status === "unborn") return t("board.stewards.bornAtFirst");
  if (m.kind === "task") {
    const n = (status: string) => m.keepers.filter((k) => k.status === status).length;
    return [[n("running"), t("board.stewards.count.working", { n: n("running") })], [n("failed"), t("board.stewards.count.failed", { n: n("failed") })], [n("idle"), t("board.stewards.count.idle", { n: n("idle") })]].filter(([c]) => c).map(([, w]) => w).join(" · ");
  }
  const s = m.keepers[0] ? boardKeeperSession(m, m.keepers[0]) : null;
  return s ? t("board.stewards.since", { span: lasting((now - Date.parse(s.ended_at ?? s.started_at)) / 1000, tongue) }) : "";
}

/** A card of the queue: its number and title, and what the right of its row says (a pill, `tone` and `label`) under its own line. */
export interface BoardQueueRow { card: number; title: string; sub: string; tone: Tone; label: string; outline: boolean; due?: string }

/** The word and tone of a handled card's outcome. */
export function boardIssue(h: BoardHandled, label: (state: string) => string, { t }: Tongue): { label: string; tone: Tone } {
  switch (h.outcome) {
    case "lifted": return { label: t("board.stewards.issue.lifted"), tone: "ok" };
    case "raised": return { label: t("board.stewards.issue.raised"), tone: "neutral" };
    case "ongoing": return { label: t("board.stewards.issue.ongoing"), tone: "warn" };
    case "left": return { label: t("board.stewards.issue.left", { state: label(h.to) }), tone: "ok" };
    default: return { label: t("board.stewards.issue.still"), tone: "warn" };
  }
}

/** A title of a card the entry knows: told, to tell or kept; none when it does not. */
const titleOf = (m: BoardStewardState, card: number): string =>
  m.cards.find((c) => c.card === card)?.title ?? m.keepers.flatMap((k) => k.cards).find((c) => c.id === card)?.title ?? "";

/** The queue of a steward, filtered to a keeper's when one is chosen: the cards at work (those a keeper at work or failed was told of last), the cards to tell, the cards handled with their outcome. */
export function boardQueue(m: BoardStewardState, keeper: string, now: number, label: (state: string) => string, tongue: Tongue) {
  const { t } = tongue;
  const mine = (name: string) => !keeper || name === keeper;
  const current = m.keepers.filter((k) => mine(k.name) && (k.status === "running" || k.status === "failed") && k.last_card && m.status !== "off").map((k): BoardQueueRow => ({
    card: k.last_card, title: titleOf(m, k.last_card), sub: m.kind === "task" && !keeper ? k.name : "",
    tone: k.status === "failed" ? "bad" : "active", label: k.status === "failed" ? t("board.stewards.queue.runFailed") : t("board.stewards.status.running"), outline: true,
  }));
  const held = m.status === "off";
  const upcoming = keeper ? [] : m.cards.filter((c) => !c.told).map((c): BoardQueueRow => ({
    card: c.card, title: c.title, sub: held ? t("board.stewards.queue.held") : (m.kind === "task" ? t("board.stewards.queue.stalledFor", { span: lasting((now - Date.parse(c.since)) / 1000, tongue) }) : t("board.stewards.queue.inStateFor", { span: lasting((now - Date.parse(c.since)) / 1000, tongue) })),
    tone: held ? "warn" : "active", label: held ? t("board.stewards.queue.holding") : boardUntilText(c.at, now, tongue), outline: true, due: c.at,
  }));
  const handled = m.kind === "stage" ? [] : m.handled.filter((h) => mine(h.keeper)).map((h): BoardQueueRow => {
    const issue = boardIssue(h, label, tongue);
    return { card: h.card, title: h.title, sub: `${t("board.stewards.queue.toldAt", { at: boardClock(h.at) })}${m.kind === "task" && !keeper && h.keeper ? ` · ${h.keeper}` : ""}`, tone: issue.tone, label: issue.label, outline: false };
  });
  return { current, upcoming, handled };
}

/** The run of a keeper at work or failed as the panel says it: its duration, the last step of its trace (`steps=1`) and, when it failed, why (the engine's word, else the run's result), from the session read. */
export function boardRunOf(run: Schemas["Detail"] | null | undefined, now: number): { duration: string; step: { kind: string; text: string } | null; error: string } | null {
  const last = run?.runs.at(-1);
  if (!last) return null;
  const s = Math.max(0, Math.floor((now - Date.parse(last.started_at)) / 1000));
  return { duration: `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`, step: run?.steps.at(-1) ?? null, error: run?.session.failure || last.result };
}

/** Why relieving is refused to the Director, or "" when it is offered: the post suspended, nobody born, the keeper at work. The brick decides (409 WORKING, OFF), this only says it before the ask. */
export function boardReliefRefusal(m: BoardStewardState, k: BoardKeeper | undefined, now: number, tongue: Tongue): string {
  const { t } = tongue;
  if (m.status === "off") return t("board.stewards.refusal.off");
  if (!k) return t("board.stewards.refusal.unborn");
  if (boardKeeperStatus(m, k) !== "running") return "";
  const s = boardKeeperSession(m, k);
  return s ? t("board.stewards.refusal.workingSince", { span: lasting(Math.max(0, now - Date.parse(s.started_at)) / 1000, tongue) }) : t("board.stewards.refusal.working");
}

/** The cards a keeper keeps, which its relief is told as data: « n° 57, n° 61 ». */
export const boardKeptText = (k: BoardKeeper, { t }: Tongue): string => k.cards.map((c) => t("board.stewards.cardNo", { n: c.id })).join(", ");

/** The cards held back by a suspension, to be told at once on resume: those not told yet, « n° 61 « Titre » ». */
export const boardHeldCards = (m: BoardStewardState): BoardStewardCard[] => m.cards.filter((c) => !c.told);

/** The cards that fall due within the hour: what a suspension would hold back first. */
export const boardDueSoon = (m: BoardStewardState, now: number): BoardStewardCard[] => boardHeldCards(m).filter((c) => Date.parse(c.at) - now < 3_600_000);

/** The last relief of a post, said in « Maintenant » while its panel is open: the keeper relieved, when, its former session's name and the reason it was told. */
export interface BoardRelief { keeper: string; at: string; from: string; reason: string }

/** The mark of a card under its relief: `passed` on to the next one, `done` (left forward), `back` (left backward), `working` (still in the state under a relief alive), else `stayed` (the card stayed there, or left for a state the board no longer declares). */
export type BoardReliefMarkId = "passed" | "done" | "back" | "working" | "stayed";
export function boardReliefMark(h: BoardHandled, live: boolean): BoardReliefMarkId {
  if (h.passed_to) return "passed";
  if (h.outcome === "left" && h.way === "forward") return "done";
  if (h.outcome === "left" && h.way === "back") return "back";
  return h.outcome === "still" && live ? "working" : "stayed";
}

/** What a card's chip says on hover: « n° 7 « Titre » · a quitté → Fait · dite à 14:05 » (the time in the reader's zone). */
export function boardReliefChipTitle(h: BoardHandled, label: (state: string) => string, zone: string, tongue: Tongue): string {
  const { t } = tongue;
  return `${t("board.stewards.cardNo", { n: h.card })} « ${h.title} » · ${boardIssue(h, label, tongue).label} · ${t("board.stewards.queue.toldAt", { at: hour(h.at, zone) })}`;
}

/** A relief's life as the header says it: « 09:05→11:47 », the end « … » while it lasts (the reader's zone). */
export const boardReliefSpan = (r: Pick<BoardReliefOf, "born_at" | "ended_at">, zone: string): string => `${hour(r.born_at, zone)}→${r.ended_at ? hour(r.ended_at, zone) : "…"}`;

/** The icon of each mark: ✓ done, ↩ back, ● at work, ⏸ passed on or stayed. */
export const BOARD_RELIEF_ICON: Record<BoardReliefMarkId, string> = {
  done: "i-lucide-check", back: "i-lucide-undo-2", working: "i-lucide-circle-dot", passed: "i-lucide-circle-pause", stayed: "i-lucide-circle-pause",
};

/** A row of the reliefs' thread: a day (`2026-11-19`, where the births under it fall), a relief, the button for the `n` older ones, or the note on the `n` out of the window. */
export type BoardReliefRow = { kind: "day"; day: string } | { kind: "relief"; relief: BoardReliefOf } | { kind: "older"; n: number } | { kind: "out"; n: number };

/** Reliefs shown before « n plus anciennes ». */
export const BOARD_RELIEFS_SHOWN = 4;

/** The thread of a stage steward: the known reliefs (latest first) with a day separator where a birth changes day in the reader's zone, folded to the
 *  4 latest unless `all` (then a row `older` says how many), a row `out` when `out` reliefs fell out of the window; the unknown relief (`n` 0) last,
 *  never folded, under no day. */
export function boardReliefRows(reliefs: BoardReliefOf[], zone: string, all: boolean, out = 0): { rows: BoardReliefRow[]; older: number } {
  const known = reliefs.filter((r) => r.n > 0);
  const shown = all ? known : known.slice(0, BOARD_RELIEFS_SHOWN);
  const older = known.length - shown.length;
  const rows: BoardReliefRow[] = [];
  let day = "";
  for (const relief of shown) {
    const d = dayOf(relief.born_at, zone);
    if (d !== day) rows.push({ kind: "day", day: d });
    day = d;
    rows.push({ kind: "relief", relief });
  }
  if (older) rows.push({ kind: "older", n: older });
  if (out) rows.push({ kind: "out", n: out });
  const unknown = reliefs.find((r) => r.n === 0);
  if (unknown) rows.push({ kind: "relief", relief: unknown });
  return { rows, older };
}
