// What a board's stewards look like on its page (the Veille): the gateway's `Stewards` (GET /boards/{id}/stewards), found by their key and
// worded. The Card brick decides everything (who is in charge, which card is next, when): this words it. Without Vue or Nuxt: tested by
// `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { FRENCH, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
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

/** A duration of minutes: « 5 min », « 1 h », « 1 h 30 ». */
export const boardMinutesText = (m: number, { t }: Tongue = FRENCH): string =>
  m < 60 ? t("board.minutes.minutes", { n: m }) : m % 60 ? t("board.minutes.hoursMinutes", { h: Math.floor(m / 60), m: m % 60 }) : t("board.minutes.hours", { n: m / 60 });

/** What a task steward or a stage steward does, in a sentence turned from the fields of its entry (`stateLabel`: its state's label). */
export function boardStewardDoes(m: BoardStewardState, stateLabel: string, tongue: Tongue = FRENCH): string {
  const { t } = tongue;
  if (m.kind === "task") return t("board.stewards.doesTask", { stalled: boardMinutesText(m.stalled, tongue), n: m.pool });
  const when = m.after ? t("board.stewards.afterStay", { after: boardMinutesText(m.after, tongue) }) : t("board.stewards.atEntry");
  if (m.archiving) return t("board.stewards.doesArchive", { state: stateLabel, when });
  return t("board.stewards.doesStage", { state: stateLabel, when });
}

/** The next card to tell: « n° 57 dans 4 min », « n° 57 · due », or « à la prochaine entrée » when the brick knows none. */
export function boardStewardNext(m: BoardStewardState, now: number, tongue: Tongue = FRENCH): string {
  const { t } = tongue;
  if (!m.next_card) return t("board.stewards.nextEntry");
  return Date.parse(m.next_at) <= now ? t("board.stewards.nextDue", { card: m.next_card }) : t("board.stewards.nextAt", { card: m.next_card, until: boardUntilText(m.next_at, now, tongue) });
}

/** A steward's status as a word (the brick's: `unborn`, `idle`, `running`, `failed`). */
export const BOARD_STEWARD_STATUS: Record<string, MessageKey> = {
  running: tk("board.stewards.status.running"), idle: tk("board.stewards.status.idle"), unborn: tk("board.stewards.status.unborn"), failed: tk("board.stewards.status.failed"), off: tk("board.stewards.status.off"),
};
/** A status said: the word of the table, or the brick's own when the console does not know it. */
export const boardStewardStatus = (status: string, { label }: Tongue = FRENCH): string => (BOARD_STEWARD_STATUS[status] ? label(BOARD_STEWARD_STATUS[status]) : status);

/** The minute an instant fell in, « 09:05 » (UTC, as the console's day times). */
const clock = (at: string): string => new Date(at).toISOString().slice(11, 16);

/** What a switched-off steward's mark says: « suspendu depuis 09:05 ». */
export const boardOffText = (m: Pick<BoardStewardState, "off_since">, { t }: Tongue = FRENCH): string => t("board.stewards.offText", { at: clock(m.off_since ?? "") });

/** The banner of a steward switched off on this machine: the two effects, and, for the guard, that task stewards may be born (the brick's pool, no count). */
export function boardOffBanner(m: BoardStewardState, { t }: Tongue = FRENCH): string {
  const back = m.kind === "task" ? t("board.stewards.backTask", { pool: m.pool }) : t("board.stewards.backAll");
  return t("board.stewards.offBanner", { at: clock(m.off_since ?? ""), back });
}
