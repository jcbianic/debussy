// Arming a card from a pull request, without Vue or Nuxt (card 442): what the list of a pull group and a pull read by its address say,
// which rows may be chosen, the type offered first and the state each type is born in. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";

/** A pull request of the board's repository as GitHub told it, and what arming it would meet (`refusal`: ARMED, HELD, FORK…; empty: it may). */
export type BoardPull = Schemas["ArmablePull"];
/** The pull requests of one of the board's pull groups (GET /cards/board/{id}/pulls). */
export type BoardPulls = Schemas["ArmablePulls"];
/** What the gateway receives (POST /cards/arm) for a pull request: the address as typed, the card type and the text added to the brief. */
export const boardPullRequest = (board: string, address: string, type: string, brief: string): Schemas["Pulled"] => ({ board, pull: address.trim(), type, brief });
/** Whether a row may be chosen: one a card arms or holds, or a fork's, may not (a draft may). */
export const boardPullChoosable = (p: Pick<BoardPull, "refusal">): boolean => !p.refusal;
/** The type offered first: the last one armed from a pull request on the board, if the board still has it, else its first. */
export const boardPullTypeChosen = (types: readonly { id: string }[], last: string): string => (types.some((t) => t.id === last) ? last : (types[0]?.id ?? ""));
/** The state a card of this type is born in, in words (its id when the board no longer names it). */
export const boardPullBirth = (states: readonly { id: string; label: string }[], type: { birth: string }): string => states.find((s) => s.id === type.birth)?.label ?? type.birth;
/** Whether the address typed holds something to read. */
export const boardPullAddressReadable = (address: string): boolean => address.trim() !== "";
