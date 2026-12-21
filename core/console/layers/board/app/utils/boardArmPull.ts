import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";

export type BoardPull = Schemas["ArmablePull"];
export type BoardPulls = Schemas["ArmablePulls"];
export const boardPullRequest = (board: string, address: string, type: string, brief: string, state = ""): Schemas["Pulled"] => ({ board, pull: address.trim(), type, brief, ...(state ? { state } : {}) });
export type BoardPullEntry = Schemas["BirthView"];
export const boardPullEntries = (type: { births?: readonly BoardPullEntry[] }): readonly BoardPullEntry[] => type.births ?? [];
export const boardPullOwedText = (entry: Pick<BoardPullEntry, "owes">, { t }: Tongue): string =>
  entry.owes.map((o) => t("board.arm.pull.owed", { decision: o.label, gate: o.gate_label })).join(" ; ");
export const boardPullChoosable = (p: Pick<BoardPull, "refusal">): boolean => !p.refusal;
/** The type offered first: the last one armed from a pull request on the board, if the board still has it, else its first. */
export const boardPullTypeChosen = (types: readonly { id: string }[], last: string): string => (types.some((t) => t.id === last) ? last : (types[0]?.id ?? ""));
export const boardPullBirth = (states: readonly { id: string; label: string }[], type: { birth: string }): string => states.find((s) => s.id === type.birth)?.label ?? type.birth;
export const boardPullAddressReadable = (address: string): boolean => address.trim() !== "";
const STATES = { open: tk("board.arm.pull.state.open"), draft: tk("board.arm.pull.state.draft"), merged: tk("board.arm.pull.state.merged"), closed: tk("board.arm.pull.state.closed") };
export const boardPullStateText = (p: Pick<BoardPull, "state" | "draft">, { label }: Tongue): string => label(STATES[p.draft ? "draft" : (p.state as keyof typeof STATES)] ?? STATES.open);
export const boardPullStateOf = (p: Pick<BoardPull, "state" | "draft">): string => (p.draft ? "draft" : p.state);
