// A board's routines, without Vue or Nuxt: how often one opens a card, what holds it back and when it runs next. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { tileActivity } from "../../../../app/utils/tile.ts";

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

/** What stops a routine, as the section's alert counts it: the switch, the quota, the places. Not `paused` (the board's header says it already, and every
 * routine would alert at once), nor what is the normal state of a board at work (`waiting`, `running`, `nonempty`). Not `boardRoutineTone`, whose pill warns of a pause too. */
export const BOARD_ROUTINE_BLOCKING = ["off", "quota", "places"];

/** How many routines are stopped by something that asks the Director to act. */
export const boardRoutinesBlocked = (routines: readonly BoardRoutine[]): number => routines.filter((r) => BOARD_ROUTINE_BLOCKING.includes(r.held)).length;

/** The one line of a routine's state: its next pass (`next`), its card still at work (`running`: the card), what a board that must be empty waits for (`empty`),
 * nothing holding it (`ready`), or an alert pill with the brick's reason (`held`). */
export type BoardRoutineLine =
  | { kind: "next" | "empty" | "ready"; text: string }
  | { kind: "running"; card: number }
  | { kind: "held"; pill: string; tone: "warn" | undefined; text: string };

export function boardRoutineLine(r: BoardRoutine, now: number, tongue: Tongue): BoardRoutineLine {
  const { t } = tongue;
  if (r.held === "waiting") return { kind: "next", text: t("board.routines.next", { until: boardUntilText(r.next_at, now, tongue) }) };
  if (r.held === "running") return { kind: "running", card: r.card };
  if (r.held === "nonempty") return { kind: "empty", text: r.why };
  if (!r.held) return { kind: "ready", text: t("board.routines.ready") };
  return { kind: "held", pill: boardRoutineHeld(r.held, tongue), tone: boardRoutineTone(r.held), text: r.why };
}

/** What a routine asks besides its interval, as a person reads it: « quota ok au pire · 2 places libres »; empty when nothing. */
export function boardRoutineAsks(r: BoardRoutine["routine"], { t }: Tongue): string {
  const quota = r.quota ? t("board.routines.asksQuota", { quota: r.quota }) : "";
  const places = r.places ? t("board.routines.asksPlaces", { n: r.places }) : "";
  const empty = r.empty ? t("board.routines.asksEmpty") : "";
  return [quota, places, empty].filter(Boolean).join(" · ");
}

/** How many of a routine's cards the panel lists, the most recent (GET /cards `limit`). */
export const BOARD_ROUTINE_CARDS = 10;

/** A card a routine opened, as the panel lists it, and what the page knows of what it does (CardListing). */
export type BoardRoutineCard = Schemas["CardView"];
export type BoardRoutineCardsRead = { cards: BoardRoutineCard[]; total: number; activity: Schemas["CardListing"]["activity"] };

/** The state of a card of a routine as its board words it, and, while the card lives, what it does (« En cours », « Verdict attendu »: the tiles' words). An archived
 * card or one at an end state shows its state alone; a state the board no longer declares shows its id. */
export function boardRoutineCardState(card: Pick<BoardRoutineCard, "state" | "archived_at">, activity: Pick<Schemas["CardActivity"], "word"> | undefined, states: readonly { id: string; label: string; end: string }[], tongue: Tongue): string {
  const state = states.find((s) => s.id === card.state);
  const label = state?.label ?? card.state;
  if (card.archived_at || state?.end || !activity || activity.word === "done") return label;
  const doing = tileActivity(activity.word, tongue).label;
  return doing ? `${label} · ${doing}` : label;
}

/** The count of the list: « 10 sur 47 » when the page is cut, the number alone when everything is shown. */
export const boardRoutineCardsCount = (shown: number, total: number, { t }: Tongue): string => (total > shown ? t("board.routines.cardsCount", { shown, total }) : String(total));

/** A routine's label for a card's mark; the id when the board's file no longer declares the routine (its cards keep their mark). */
export const boardRoutineLabel = (routines: readonly BoardRoutine[], id: string): string => routines.find((r) => r.routine.id === id)?.routine.label ?? id;
