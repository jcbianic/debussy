// A board's lots, without Vue or Nuxt: the lot as the gateway reads it, the form that declares one (or changes its goal), and what the gateway receives (PUT /boards/{id}/lots).
import type { Schemas } from "~/utils/gateway.gen";

/** A lot of the board: its name, its goal, its state (`open` or `landed`) and the cards it carries. */
export type BoardLot = Schemas["LotView"];
/** The form of a lot: its name, and the goal it is given (the Director's own words). */
export interface BoardLotForm { name: string; goal: string }

export const emptyBoardLot = (): BoardLotForm => ({ name: "", goal: "" });
/** A lot's form filled from the lot, to change its goal. */
export const boardLotForm = (l: Pick<BoardLot, "name" | "goal">): BoardLotForm => ({ name: l.name, goal: l.goal });
/** What the gateway receives to declare a lot or change its goal: both trimmed. */
export const toBoardLotRequest = (f: BoardLotForm): Schemas["SetLot"] => ({ name: f.name.trim(), goal: f.goal.trim() });
/** What it receives to land one: the name alone, its goal kept. */
export const toBoardLandRequest = (name: string): Schemas["SetLot"] => ({ name, landed: true });
/** What it receives to reopen a landed one (card 598): the name alone, its goal kept. */
export const toBoardOpenRequest = (name: string): Schemas["SetLot"] => ({ name, landed: false });

/** The lot of the board a name folds to (case, accents, blanks), if any.
 *  shortcut: a copy of `fold` in card/change.py (`casefold` there, `toLowerCase` here), so the screen can refuse a taken name, as the domain only updates the goal of the lot it finds.
 *  If review refuses the rule written twice: `SetLot.new`, then a REFUSED `LOT_TAKEN` in `Boards.lot` (an amendment of ADR 0123, so another card). */
const foldLot = (s: string) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().split(/\s+/).filter(Boolean).join(" ");
export const boardLotNamed = (lots: readonly BoardLot[], name: string): BoardLot | undefined => {
  const key = foldLot(name);
  return key ? lots.find((l) => foldLot(l.name) === key) : undefined;
};
