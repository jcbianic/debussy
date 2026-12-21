import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";

export type BoardDrain = Schemas["ColumnDrain"];

const HOUR = 3_600;
/** The exits over 30 days the brick asks for before it estimates (its own threshold, said here only to tell the reader). */
const MIN_EXITS = 5;

function hoursText(seconds: number, { t }: Tongue): string {
  return seconds < HOUR ? t("board.drain.under") : t("board.drain.hour", { n: Math.round(seconds / HOUR) });
}

export function boardDrainText(drain: BoardDrain, { t }: Tongue): string {
  const { seconds } = drain;
  if (seconds === null) return t("board.drain.unknown");
  if (drain.cards === 0) return t("board.drain.zero");
  if (seconds < HOUR) return t("board.drain.under");
  return t("board.drain.hours", { n: Math.round(seconds / HOUR) });
}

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
