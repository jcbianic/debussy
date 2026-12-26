// A board's lots, without Vue or Nuxt: the lot as the gateway reads it, the form that declares one (or changes its goal), and what the gateway receives (PUT /boards/{id}/lots).
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";

export type BoardLot = Schemas["LotView"];
export interface BoardLotForm { name: string; goal: string }

/** The word of a lot's state (card 647), said here alone: a state the gateway adds and this table lacks fails the typecheck. */
const WORDS: Record<BoardLot["state"], ReturnType<typeof tk>> = { open: tk("board.lots.state.open"), landed: tk("board.lots.state.landed"), abandoned: tk("board.lots.state.abandoned") };
export const boardLotWord = (state: BoardLot["state"], { label }: Pick<Tongue, "label">): string => label(WORDS[state]);

export const emptyBoardLot = (): BoardLotForm => ({ name: "", goal: "" });
export const boardLotForm = (l: Pick<BoardLot, "name" | "goal">): BoardLotForm => ({ name: l.name, goal: l.goal });
export const toBoardLotRequest = (f: BoardLotForm): Schemas["SetLot"] => ({ name: f.name.trim(), goal: f.goal.trim() });
export const toBoardLandRequest = (name: string): Schemas["SetLot"] => ({ name, state: "landed" });
export const toBoardAbandonRequest = (name: string): Schemas["SetLot"] => ({ name, state: "abandoned" });
/** What it receives to reopen a closed one (card 598): the name alone, its goal kept. */
export const toBoardOpenRequest = (name: string): Schemas["SetLot"] => ({ name, state: "open" });

/** The lot of the board a name folds to (case, accents, blanks), if any.
 *  shortcut: a copy of `fold` in card/change.py (`casefold` there, `toLowerCase` here), so the screen can refuse a taken name, as the domain only updates the goal of the lot it finds.
 *  If review refuses the rule written twice: `SetLot.new`, then a REFUSED `LOT_TAKEN` in `BoardLots.set` (an amendment of ADR 0123, so another card). */
const foldLot = (s: string) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().split(/\s+/).filter(Boolean).join(" ");
export const boardLotNamed = (lots: readonly BoardLot[], name: string): BoardLot | undefined => {
  const key = foldLot(name);
  return key ? lots.find((l) => foldLot(l.name) === key) : undefined;
};

/** A lot's name as the domain writes it: its blanks folded. */
export const boardLotTidy = (name: string) => name.split(/\s+/).filter(Boolean).join(" ");
/** The most a lot's name holds, in whole characters (`checked_lot`). */
export const BOARD_LOT_MAX = 40;
/** Why `lot` cannot take the name `text`, or "" when it can: the domain's rules (`checked_lot`, `LOT_TAKEN`), said as the name is typed; the domain keeps the last word. */
export function boardLotRefusal(text: string, lots: readonly BoardLot[], lot: string, { t, label }: Pick<Tongue, "t" | "label">): string {
  const name = boardLotTidy(text);
  if (!name) return t("board.lotPage.rename.blank");
  if (name.includes("/")) return t("board.lotPage.rename.slash");
  if ([...name].length > BOARD_LOT_MAX) return t("board.lotPage.rename.long", { n: BOARD_LOT_MAX });
  const taken = boardLotNamed(lots, name);
  return taken && taken.name !== lot ? t("board.lotPage.rename.taken", { name: taken.name, state: boardLotWord(taken.state, { label }), cards: t("board.lotStrip.cards", { n: taken.cards }) }) : "";
}

/** The id of the button that opens a lot's conversation on the board (card 637): the focus comes back to it. */
export const boardLotTalkId = (lot: string) => `board-lot-talk-${lot}`;
