// The words of a column's drain (card 175, ADR 0078 D11): the brick computed the seconds a column would take to empty (its cards times the median
// of the active time of a pass, over the places); this says them in hours, in days from 48 h, and words the tooltip. Pure.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";

export type BoardDrain = Schemas["ColumnDrain"];

const HOUR = 3_600;
/** From this many hours a figure is said in days: « ≈ 312 h » does not read. */
const DAYS_FROM = 48;
/** The exits over 30 days the brick asks for before it estimates (its own threshold, said here only to tell the reader). */
const MIN_EXITS = 5;

/** A duration in hours alone, « 3 h », « < 1 h » under an hour. */
function hoursText(seconds: number, { t }: Tongue): string {
  return seconds < HOUR ? t("board.drain.under") : t("board.drain.hour", { n: Math.round(seconds / HOUR) });
}

/** « ≈ 18 h », « ≈ 2 j » from 48 h, « < 1 h » under an hour, « 0 h » when no card stands in the column, « — » when the brick could not estimate. */
export function boardDrainText(drain: BoardDrain, { t }: Tongue): string {
  const { seconds } = drain;
  if (seconds === null) return t("board.drain.unknown");
  if (drain.cards === 0) return t("board.drain.zero");
  if (seconds < HOUR) return t("board.drain.under");
  const hours = Math.round(seconds / HOUR);
  return hours < DAYS_FROM ? t("board.drain.hours", { n: hours }) : t("board.drain.days", { n: Math.round(seconds / (24 * HOUR)) });
}

/** What the head draws and the tooltip says: the figure, its title, the cards, the places and the median of a pass over the exits, the caveat (none for an empty or unknown drain), and the whole as one label. */
export function boardDrain(drain: BoardDrain, tongue: Tongue) {
  const { t } = tongue;
  const unknown = drain.seconds === null;
  const value = boardDrainText(drain, tongue);
  const head = unknown ? t("board.drain.headUnknown") : t("board.drain.head", { value });
  const exits = t("board.drain.exits", { n: drain.exits });
  const cards = t("board.drain.cards", { n: drain.cards });
  const body = unknown
    ? t("board.drain.few", { exits, min: t("board.drain.atLeast", { n: MIN_EXITS }) })
    : drain.median === null
      ? `${cards} · ${exits}`
      : `${cards} · ${t("board.drain.places", { n: drain.places })} · ${t("board.drain.median", { value: hoursText(drain.median, tongue), exits })}`;
  const note = unknown || drain.cards === 0 ? "" : t("board.drain.caveat");
  return { value, unknown, head, body, note, label: `${head} : ${body}.${note ? ` ${note}` : ""}` };
}
