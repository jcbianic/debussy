// What a board's stewards look like on its page (the Veille): the gateway's `Stewards` (GET /boards/{id}/stewards), found by their key and
// worded. The Card brick decides everything (who is in charge, which card is next, when): this words it. Without Vue or Nuxt: tested by
// `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { boardUntilText } from "./boards.ts";

/** A steward the board declares and where it is: its post, its status, the cards told to it (`kind` `task`: the guard; `stage`: a state's). */
export type BoardStewardState = Schemas["StewardState"];
export type BoardStewardCard = Schemas["StewardCard"];
export type BoardStewards = Schemas["Stewards"];

/** The tabs of a steward's panel. */
export type BoardStewardsTab = "overview" | "cards" | "sessions" | "brief";

/** The key of a state's stage steward, the one the brick gives its entry. */
export const boardStageKey = (state: string) => `stage:${state}`;

/** The entry of a state's stage steward (the archivist's included), if the board declares one: a search by key, nothing more. */
export const boardStewardFor = (stewards: readonly BoardStewardState[] | undefined, state: string): BoardStewardState | undefined =>
  stewards?.find((m) => m.id === boardStageKey(state));

/** The agent that holds a steward's post (its first holder), or the post's function when none is named: who the Director talks to. */
export const boardStewardAgent = (m: Pick<BoardStewardState, "post">): string => m.post.agents[0]?.agent ?? m.post.function ?? "";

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

/** The minute an instant fell in, « 09:05 » (UTC, as the console's day times). */
const clock = (at: string): string => new Date(at).toISOString().slice(11, 16);

/** What a switched-off steward's mark says: « suspendu depuis 09:05 ». */
export const boardOffText = (m: Pick<BoardStewardState, "off_since">): string => `suspendu depuis ${clock(m.off_since ?? "")}`;

/** The banner of a steward switched off on this machine: the two effects, and, for the guard, that task stewards may be born (the brick's pool, no count). */
export function boardOffBanner(m: BoardStewardState): string {
  const back = m.kind === "task" ? `tout ce qui est dû part d'un coup, et de nouveaux task stewards peuvent naître, un par tranche de ${m.pool} cartes` : "tout ce qui est dû part d'un coup";
  return `Suspendu sur cette machine depuis ${clock(m.off_since ?? "")} : rien ne lui est dit. Une session déjà au travail continue. À la reprise, ${back}.`;
}
