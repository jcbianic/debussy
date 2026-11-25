// The words of a column's drain (card 175, ADR 0078 D11): the brick computed the seconds a column would take to empty at its pace of the last
// 30 days; this says them in whole days and words the tooltip. Pure.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";

export type BoardDrain = Schemas["ColumnDrain"];

const DAY = 86_400;
/** The exits over 30 days the brick asks for before it estimates (its own threshold, said here only to tell the reader). */
const MIN_EXITS = 5;

/** « ≈ 12 j »; « < 1 j » under a day, « 0 j » for an empty column, « — » when the brick could not estimate. */
export function boardDrainText(seconds: number | null, { t }: Tongue): string {
  if (seconds === null) return t("board.drain.unknown");
  if (seconds === 0) return t("board.drain.zero");
  return seconds < DAY ? t("board.drain.under") : t("board.drain.days", { n: Math.round(seconds / DAY) });
}

/** What the head draws and the tooltip says: the figure, its title, the stock and the exits, the caveat (none for an empty or unknown drain), and the whole as one label. */
export function boardDrain(drain: BoardDrain, column: string, tongue: Tongue) {
  const { t } = tongue;
  const unknown = drain.seconds === null;
  const value = boardDrainText(drain.seconds, tongue);
  const head = unknown ? t("board.drain.headUnknown") : t("board.drain.head", { value });
  const exits = t("board.drain.exits", { n: drain.exits });
  const body = unknown
    ? t("board.drain.few", { exits, min: t("board.drain.atLeast", { n: MIN_EXITS }) })
    : `${t("board.drain.cards", { n: drain.cards, column })} · ${exits}.`;
  const note = unknown || drain.seconds === 0 ? "" : t("board.drain.caveat");
  return { value, unknown, head, body, note, label: `${head} : ${body}${note ? ` ${note}` : ""}` };
}
