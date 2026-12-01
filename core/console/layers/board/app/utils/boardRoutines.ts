// A board's routines, without Vue or Nuxt: how often one opens a card, what holds it back and when it runs next. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** A routine of the board and where it is (GET /boards/{id}/routines): what it declares, its last card, when it is due, what holds it back. */
export type BoardRoutine = Schemas["RoutineState"];

/** An interval, as a person says it: « 30 min », « 2 h », « 1 j » (the largest unit that divides it). */
export function boardEveryText(minutes: number, { t }: Tongue): string {
  if (minutes % 1440 === 0) return t("board.every.days", { n: minutes / 1440 });
  return minutes % 60 === 0 ? t("board.every.hours", { n: minutes / 60 }) : t("board.every.minutes", { n: minutes });
}

/** The time until an instant of the ledger, as the page says it: « dans moins d'une minute », « dans 12 min », « dans 2 h 05 ». */
export function boardUntilText(at: string, now: number, { t }: Tongue): string {
  const s = Math.ceil((Date.parse(at) - now) / 1000);
  if (Number.isNaN(s) || s <= 0) return t("board.until.pass");
  if (s < 60) return t("board.until.lessThanAMinute");
  const m = Math.ceil(s / 60);
  return m < 60 ? t("board.until.minutes", { n: m }) : t("board.until.hours", { h: Math.floor(m / 60), m: String(m % 60).padStart(2, "0") });
}

/** What holds a routine back, in a word for its pill (the brick says why, in `why`). */
export const BOARD_ROUTINE_HELD: Record<string, MessageKey> = {
  off: tk("board.routines.held.off"),
  paused: tk("board.routines.held.paused"),
  running: tk("board.routines.held.running"),
  waiting: tk("board.routines.held.waiting"),
  nonempty: tk("board.routines.held.nonempty"),
  quota: tk("board.routines.held.quota"),
  places: tk("board.routines.held.places"),
};
/** What holds a routine back, said: the word of the table, or the reason as the brick gives it when the console does not know it. */
export const boardRoutineHeld = (held: string, { label }: Tongue): string => (BOARD_ROUTINE_HELD[held] ? label(BOARD_ROUTINE_HELD[held]) : held);

/** The tone of a routine's pill: neutral for what is the normal state of a board at work (its card in flight, its interval, a board
 * that is not empty), a warning for what stops it (the switch, a pause, the quota, the places). Undefined: the pill's own tone. */
export const boardRoutineTone = (held: string): "warn" | undefined => (["waiting", "running", "nonempty"].includes(held) ? undefined : "warn");

/** When a routine opens its next card, or why not now: « prochaine dans 12 min », what holds it, or « prête : à la prochaine passe ». */
export function boardRoutineNext(r: BoardRoutine, now: number, tongue: Tongue): string {
  const { t } = tongue;
  if (r.held === "waiting") return t("board.routines.next", { until: boardUntilText(r.next_at, now, tongue) });
  return r.held ? r.why : t("board.routines.ready");
}

/** What a routine asks besides its interval, as a person reads it: « quota ok au pire · 2 places libres »; empty when nothing. */
export function boardRoutineAsks(r: BoardRoutine["routine"], { t }: Tongue): string {
  const quota = r.quota ? t("board.routines.asksQuota", { quota: r.quota }) : "";
  const places = r.places ? t("board.routines.asksPlaces", { n: r.places }) : "";
  const empty = r.empty ? t("board.routines.asksEmpty") : "";
  return [quota, places, empty].filter(Boolean).join(" · ");
}
