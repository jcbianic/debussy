// What a board's stewards look like on its page (the Veille): the gateway's `Stewards` (GET /boards/{id}/stewards), found by their key and
// worded. The Card brick decides everything (who is in charge, which card is next, when): this words it. Without Vue or Nuxt: tested by
// `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import { boardUntilText } from "./boards.ts";
import { lasting } from "../../../../app/utils/format.ts";

/** A steward the board declares and where it is: its post, its status, the cards told to it (`kind` `task`: the guard; `stage`: a state's). */
export type BoardStewardState = Schemas["StewardState"];
export type BoardStewardCard = Schemas["StewardCard"];
export type BoardStewards = Schemas["Stewards"];

export type BoardKeeper = Schemas["Keeper"];
export type BoardHandled = Schemas["Handled"];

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
export const boardMinutesText = (m: number): string => (m < 60 ? `${m} min` : m % 60 ? `${Math.floor(m / 60)} h ${m % 60}` : `${m / 60} h`);

/** What a task steward or a stage steward does, in a sentence turned from the fields of its entry (`stateLabel`: its state's label). */
export function boardStewardDoes(m: BoardStewardState, stateLabel: string): string {
  if (m.kind === "task") {
    return `Prévenu de chaque carte arrêtée sans un mot depuis plus de ${boardMinutesText(m.stalled)} ; il demande à son handler de dire pourquoi. ${m.pool} carte${m.pool > 1 ? "s" : ""} au plus par agent.`;
  }
  if (m.archiving) return `Archiviste : prévenu de chaque carte qui atteint l'état de fin ${stateLabel}${m.after ? `, une fois qu'elle y est restée ${boardMinutesText(m.after)}` : ", à son entrée"} ; il écrit ce qu'elle garde d'elle-même.`;
  return `Prévenu de chaque carte qui entre en ${stateLabel}${m.after ? `, une fois qu'elle y est restée ${boardMinutesText(m.after)}` : ", à son entrée"}, une fois par entrée.`;
}

/** The next card to tell: « n° 57 dans 4 min », « n° 57 · due », or « à la prochaine entrée » when the brick knows none. */
export function boardStewardNext(m: BoardStewardState, now: number): string {
  if (!m.next_card) return "à la prochaine entrée";
  return Date.parse(m.next_at) <= now ? `n° ${m.next_card} · due` : `n° ${m.next_card} ${boardUntilText(m.next_at, now)}`;
}

/** A steward's status as a word (the brick's: `unborn`, `idle`, `running`, `failed`). */
export const BOARD_STEWARD_STATUS: Record<string, string> = { running: "en cours", idle: "au repos", unborn: "pas encore né", failed: "en échec", off: "suspendu" };

/** The minute an instant fell in, « 09:05 » (UTC, as the console's day times); nothing for an instant that is not one. */
export const boardClock = (at: string): string => (Number.isNaN(Date.parse(at)) ? "" : new Date(at).toISOString().slice(11, 16));

/** What a switched-off steward's mark says: « suspendu depuis 09:05 ». */
export const boardOffText = (m: Pick<BoardStewardState, "off_since">): string => `suspendu depuis ${boardClock(m.off_since ?? "")}`;

/** The keeper a panel is about: the one chosen (`name`), else the one at work, else the one that failed, else the first; undefined while there is none. */
export const boardKeeperShown = (m: BoardStewardState, name: string): BoardKeeper | undefined =>
  m.keepers.find((k) => k.name === name) ?? m.keepers.find((k) => k.status === "running") ?? m.keepers.find((k) => k.status === "failed") ?? m.keepers[0];

/** What a post's status is for one of its keepers, a suspended post's keepers resting with it: the word of `BOARD_STEWARD_STATUS`. */
export const boardKeeperStatus = (m: BoardStewardState, k: BoardKeeper): string => (m.status === "off" ? "off" : k.status || "idle");

/** The sessions a post has had, its reliefs included, and what they cost: « 3 sessions, relèves comprises ». */
export const boardSessionsText = (m: BoardStewardState): string => {
  const n = m.agents.reduce((sum, a) => sum + a.sessions, 0);
  return m.status === "unborn" || !n ? "rien dépensé" : `${n} session${n > 1 ? "s" : ""}, relèves comprises`;
};

/** The session of a keeper as its assignment holds it (its current one), for its times. */
export const boardKeeperSession = (m: BoardStewardState, k: BoardKeeper) => m.agents.find((a) => a.name === k.name)?.current ?? null;

/** Where the state line of the header stands: since when a steward is off, how many keepers work, fail or rest, or since when the one keeper has. */
export function boardSinceText(m: BoardStewardState, now: number): string {
  if (m.status === "off") return `depuis ${boardClock(m.off_since ?? "")} · sur cette machine`;
  if (m.status === "unborn") return "naîtra au premier avis";
  if (m.kind === "task") {
    const n = (status: string) => m.keepers.filter((k) => k.status === status).length;
    return [[n("running"), "au travail"], [n("failed"), "en échec"], [n("idle"), "au repos"]].filter(([c]) => c).map(([c, w]) => `${c} ${w}`).join(" · ");
  }
  const s = m.keepers[0] ? boardKeeperSession(m, m.keepers[0]) : null;
  return s ? `depuis ${lasting((now - Date.parse(s.ended_at ?? s.started_at)) / 1000)}` : "";
}

/** A card of the queue: its number and title, and what the right of its row says (a pill, `tone` and `label`) under its own line. */
export interface BoardQueueRow { card: number; title: string; sub: string; tone: Tone; label: string; outline: boolean; due?: string }

/** The word and tone of a handled card's outcome. */
export function boardIssue(h: BoardHandled, label: (state: string) => string): { label: string; tone: Tone } {
  switch (h.outcome) {
    case "lifted": return { label: "levé", tone: "ok" };
    case "raised": return { label: "remonté au Directeur", tone: "neutral" };
    case "ongoing": return { label: "pas encore levé", tone: "warn" };
    case "left": return { label: `a quitté → ${label(h.to)}`, tone: "ok" };
    default: return { label: "encore là", tone: "warn" };
  }
}

/** A title of a card the entry knows: told, to tell or kept; none when it does not. */
const titleOf = (m: BoardStewardState, card: number): string =>
  m.cards.find((c) => c.card === card)?.title ?? m.keepers.flatMap((k) => k.cards).find((c) => c.id === card)?.title ?? "";

/** The queue of a steward, filtered to a keeper's when one is chosen: the cards at work (those a keeper at work or failed was told of last), the cards to tell, the cards handled with their outcome. */
export function boardQueue(m: BoardStewardState, keeper: string, now: number, label: (state: string) => string) {
  const mine = (name: string) => !keeper || name === keeper;
  const current = m.keepers.filter((k) => mine(k.name) && (k.status === "running" || k.status === "failed") && k.last_card && m.status !== "off").map((k): BoardQueueRow => ({
    card: k.last_card, title: titleOf(m, k.last_card), sub: m.kind === "task" && !keeper ? k.name : "",
    tone: k.status === "failed" ? "bad" : "active", label: k.status === "failed" ? "run en échec" : "en cours", outline: true,
  }));
  const held = m.status === "off";
  const upcoming = keeper ? [] : m.cards.filter((c) => !c.told).map((c): BoardQueueRow => ({
    card: c.card, title: c.title, sub: held ? "due, retenue par la suspension" : `${m.kind === "task" ? "arrêtée depuis" : "dans l'état depuis"} ${lasting((now - Date.parse(c.since)) / 1000)}`,
    tone: held ? "warn" : "active", label: held ? "retenu" : boardUntilText(c.at, now), outline: true, due: c.at,
  }));
  const handled = m.handled.filter((h) => mine(h.keeper)).map((h): BoardQueueRow => {
    const issue = boardIssue(h, label);
    return { card: h.card, title: h.title, sub: `dite à ${boardClock(h.at)}${m.kind === "task" && !keeper && h.keeper ? ` · ${h.keeper}` : ""}`, tone: issue.tone, label: issue.label, outline: false };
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
export function boardReliefRefusal(m: BoardStewardState, k: BoardKeeper | undefined, now: number): string {
  if (m.status === "off") return "Refusé : le poste est suspendu. Reprenez-le d'abord.";
  if (!k) return "Personne à relever : il n'est pas encore né.";
  if (boardKeeperStatus(m, k) !== "running") return "";
  const s = boardKeeperSession(m, k);
  return `Refusé pendant qu'il travaille${s ? ` (run en cours depuis ${lasting(Math.max(0, now - Date.parse(s.started_at)) / 1000)})` : ""}. Réessayez à son repos.`;
}

/** The cards a keeper keeps, which its relief is told as data: « n° 57, n° 61 ». */
export const boardKeptText = (k: BoardKeeper): string => k.cards.map((c) => `n° ${c.id}`).join(", ");

/** The cards held back by a suspension, to be told at once on resume: those not told yet, « n° 61 « Titre » ». */
export const boardHeldCards = (m: BoardStewardState): BoardStewardCard[] => m.cards.filter((c) => !c.told);

/** The cards that fall due within the hour: what a suspension would hold back first. */
export const boardDueSoon = (m: BoardStewardState, now: number): BoardStewardCard[] => boardHeldCards(m).filter((c) => Date.parse(c.at) - now < 3_600_000);

/** The last relief of a post, said in « Maintenant » while its panel is open: the keeper relieved, when, its former session's name and the reason it was told. */
export interface BoardRelief { keeper: string; at: string; from: string; reason: string }
