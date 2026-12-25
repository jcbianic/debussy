// A board's routines, without Vue or Nuxt: how often one opens a card, what holds it back and when it runs next. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { tileActivity } from "../../../../app/utils/tile.ts";

export type BoardRoutine = Schemas["RoutineState"];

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

export const BOARD_ROUTINE_HELD: Record<string, MessageKey> = {
  off: tk("board.routines.held.off"),
  group: tk("board.routines.held.group"),
  live: tk("board.routines.held.live"),
  paused: tk("board.routines.held.paused"),
  running: tk("board.routines.held.running"),
  waiting: tk("board.routines.held.waiting"),
  nonempty: tk("board.routines.held.nonempty"),
  quota: tk("board.routines.held.quota"),
  places: tk("board.routines.held.places"),
};
export const boardRoutineHeld = (held: string, { label }: Tongue): string => (BOARD_ROUTINE_HELD[held] ? label(BOARD_ROUTINE_HELD[held]) : held);

export const boardRoutineTone = (held: string): "warn" | undefined => (["waiting", "running", "nonempty"].includes(held) ? undefined : "warn");

export const BOARD_ROUTINE_BLOCKING = ["off", "group", "live", "quota", "places"];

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

export function boardRoutineAsks(r: BoardRoutine["routine"], { t }: Tongue): string {
  const quota = r.quota ? t("board.routines.asksQuota", { quota: r.quota }) : "";
  const places = r.places ? t("board.routines.asksPlaces", { n: r.places }) : "";
  const empty = r.empty ? t("board.routines.asksEmpty") : "";
  return [quota, places, empty].filter(Boolean).join(" · ");
}

export const BOARD_ROUTINE_CARDS = 10;

export type BoardRoutineCard = Schemas["CardView"];
export type BoardRoutineCardsRead = { cards: BoardRoutineCard[]; total: number; activity: Schemas["CardListing"]["activity"] };

export function boardRoutineCardState(card: Pick<BoardRoutineCard, "state" | "archived_at">, activity: Pick<Schemas["CardActivity"], "word"> | undefined, states: readonly { id: string; label: string; end: string }[], tongue: Tongue): string {
  const state = states.find((s) => s.id === card.state);
  const label = state?.label ?? card.state;
  if (card.archived_at || state?.end || !activity || activity.word === "done") return label;
  const doing = tileActivity(activity.word, tongue).label;
  return doing ? `${label} · ${doing}` : label;
}

/** The count of « Ses cartes »: `lines` drawn from the `read` cards of `total`. Cut short, lines that group two cards are not counted
 * against cards: how many lines the unread ones would make is unknown, so it says the latest lines alone. */
export function boardRoutineCardsCount(lines: number, read: number, total: number, { t }: Tongue): string {
  if (total <= read) return String(lines);
  return lines < read ? t("board.routines.cardsLatest", { n: lines }) : t("board.routines.cardsCount", { shown: read, total });
}

export const boardRoutineLabel = (routines: readonly BoardRoutine[], id: string): string => routines.find((r) => r.routine.id === id)?.routine.label ?? id;

/** What the routine may still arm before the bound (card 670): the fewer of the room under it and the issues left, at the mean cost of a card of the board. Null when one of the three is not read. */
export function boardRoutineReach(live: { have: number | null; need: number | null } | undefined, left: number | null, mean: number | null): { cards: number; usd: number } | null {
  if (live?.have == null || live.need == null || left === null || mean === null) return null;
  const cards = Math.max(0, Math.min(live.need - live.have, left));
  return { cards, usd: cards * mean };
}

/** « Ses cartes » (card 670): a card that picked an issue and the card it armed make one row, numbered by the one that picked (`n`) and drawn from the armed one. */
export function boardRoutineRows<C extends { id: number; picked_by: number }>(cards: readonly C[]): { n: number; card: C; armed: boolean }[] {
  const armed = new Set(cards.map((c) => c.picked_by).filter(Boolean));
  return cards.filter((c) => c.picked_by || !armed.has(c.id)).map((c) => ({ n: c.picked_by || c.id, card: c, armed: !!c.picked_by }));
}
