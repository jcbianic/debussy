// What a board's masters look like on its page (the Veille): the gateway's `Masters` (GET /boards/{id}/masters), found by their key and
// worded. The Card brick decides everything (who is in charge, which card is next, when): this words it. Without Vue or Nuxt: tested by
// `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { boardUntilText } from "./boards.ts";

/** A master the board declares and where it is: its post, its status, the cards told to it (`kind` `task`: the guard; `stage`: a state's). */
export type BoardMasterState = Schemas["MasterState"];
export type BoardMasterCard = Schemas["MasterCard"];
export type BoardMasters = Schemas["Masters"];

/** The tabs of a master's panel. */
export type BoardMastersTab = "overview" | "cards" | "sessions" | "brief";

/** The key of a state's stage master, the one the brick gives its entry. */
export const boardStageKey = (state: string) => `stage:${state}`;

/** The entry of a state's stage master (the archivist's included), if the board declares one: a search by key, nothing more. */
export const boardMasterFor = (masters: readonly BoardMasterState[] | undefined, state: string): BoardMasterState | undefined =>
  masters?.find((m) => m.id === boardStageKey(state));

/** A duration of minutes: « 5 min », « 1 h », « 1 h 30 ». */
export const boardMinutesText = (m: number): string => (m < 60 ? `${m} min` : m % 60 ? `${Math.floor(m / 60)} h ${m % 60}` : `${m / 60} h`);

/** What a task master or a stage master does, in a sentence turned from the fields of its entry (`stateLabel`: its state's label). */
export function boardMasterDoes(m: BoardMasterState, stateLabel: string): string {
  if (m.kind === "task") {
    return `Prévenu de chaque carte arrêtée sans un mot depuis plus de ${boardMinutesText(m.stalled)} ; il demande à son orchestrateur de dire pourquoi. ${m.pool} carte${m.pool > 1 ? "s" : ""} au plus par agent.`;
  }
  if (m.archiving) return `Archiviste : prévenu de chaque carte qui atteint l'état de fin ${stateLabel}${m.after ? `, une fois qu'elle y est restée ${boardMinutesText(m.after)}` : ", à son entrée"} ; il écrit ce qu'elle garde d'elle-même.`;
  return `Prévenu de chaque carte qui entre en ${stateLabel}${m.after ? `, une fois qu'elle y est restée ${boardMinutesText(m.after)}` : ", à son entrée"}, une fois par entrée.`;
}

/** The next card to tell: « n° 57 dans 4 min », « n° 57 · due », or « à la prochaine entrée » when the brick knows none. */
export function boardMasterNext(m: BoardMasterState, now: number): string {
  if (!m.next_card) return "à la prochaine entrée";
  return Date.parse(m.next_at) <= now ? `n° ${m.next_card} · due` : `n° ${m.next_card} ${boardUntilText(m.next_at, now)}`;
}

/** A master's status as a word (the brick's: `unborn`, `idle`, `running`, `failed`). */
export const BOARD_MASTER_STATUS: Record<string, string> = { running: "en cours", idle: "au repos", unborn: "pas encore né", failed: "en échec", off: "suspendu" };
