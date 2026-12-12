// Arming a card from a pull request, without Vue or Nuxt (card 442): what the list of a pull group and a pull read by its address say,
// which rows may be chosen, the type offered first and the state each type is born in. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";

/** A pull request of the board's repository as GitHub told it, and what arming it would meet (`refusal`: ARMED, HELD, FORK…; empty: it may). */
export type BoardPull = Schemas["ArmablePull"];
/** The pull requests of one of the board's pull groups (GET /cards/board/{id}/pulls). */
export type BoardPulls = Schemas["ArmablePulls"];
/** What the gateway receives (POST /cards/arm) for a pull request: the address as typed, the card type and the text added to the brief. */
export const boardPullRequest = (board: string, address: string, type: string, brief: string, state = ""): Schemas["Pulled"] => ({ board, pull: address.trim(), type, brief, ...(state ? { state } : {}) });
/** A state a card of the type may be born at (the core left out the ends), what it is called and what a card born there still owes (card 473). */
export type BoardPullEntry = Schemas["BirthView"];
/** The states offered for a type, as the core gives them: the first is the type's birth. No path rule is written here. */
export const boardPullEntries = (type: { births?: readonly BoardPullEntry[] }): readonly BoardPullEntry[] => type.births ?? [];
/** What a card born at this state still owes, as the core says it, with the gate that asks it ("" when nothing). */
export const boardPullOwedText = (entry: Pick<BoardPullEntry, "owes">, { t }: Tongue): string =>
  entry.owes.map((o) => t("board.arm.pull.owed", { decision: o.label, gate: o.gate_label })).join(" ; ");
/** Whether a row may be chosen: one a card arms or holds, or a fork's, may not (a draft may). */
export const boardPullChoosable = (p: Pick<BoardPull, "refusal">): boolean => !p.refusal;
/** The type offered first: the last one armed from a pull request on the board, if the board still has it, else its first. */
export const boardPullTypeChosen = (types: readonly { id: string }[], last: string): string => (types.some((t) => t.id === last) ? last : (types[0]?.id ?? ""));
/** The state a card of this type is born in, in words (its id when the board no longer names it). */
export const boardPullBirth = (states: readonly { id: string; label: string }[], type: { birth: string }): string => states.find((s) => s.id === type.birth)?.label ?? type.birth;
/** Whether the address typed holds something to read. */
export const boardPullAddressReadable = (address: string): boolean => address.trim() !== "";
const STATES = { open: tk("board.arm.pull.state.open"), draft: tk("board.arm.pull.state.draft"), merged: tk("board.arm.pull.state.merged"), closed: tk("board.arm.pull.state.closed") };
/** The word of a pull request's state (a draft is an open one that says so). */
export const boardPullStateText = (p: Pick<BoardPull, "state" | "draft">, { label }: Tongue): string => label(STATES[p.draft ? "draft" : (p.state as keyof typeof STATES)] ?? STATES.open);
/** Its state as a style hook: `draft`, `open`, `merged` or `closed`. */
export const boardPullStateOf = (p: Pick<BoardPull, "state" | "draft">): string => (p.draft ? "draft" : p.state);
