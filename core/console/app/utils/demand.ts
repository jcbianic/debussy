// « + Demande » of the Home, without Vue or Nuxt: what the Director may ask from there (the three choices of the card: a board's steward, the
// instance's, an agent's learning), which of them is on, and whether a form holds what its choice needs. The doors that carry each one are the layout's
// (`useHomeDemand`): the shell names no brick. Tested by `pnpm test`.
import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
import type { Schemas } from "./gateway.gen.ts";

export type DemandKind = "board" | "instance" | "learn";
export type DemandAmong = NonNullable<Schemas["Learning"]["among"]>;
/** What the dialog holds: the choice (empty when none is on), its board or agent, the learning's missions (`among`, and how many when it is `last`) and the text. */
export interface DemandForm { kind: DemandKind | ""; board: string; agent: string; among: DemandAmong; last: number; text: string }
export interface DemandChoice { id: DemandKind; label: string; disabled?: boolean; hint?: string }
export interface DemandBoard { id: string; name: string; is_self?: boolean; model?: string; steward?: unknown }

export const emptyDemand = (): DemandForm => ({ kind: "", board: "", agent: "", among: "version", last: 5, text: "" });

/** The boards a demand may go to: those that do work (neither the instance's own nor a post's) and have a Board Steward. */
export const demandBoards = <B extends DemandBoard>(boards: readonly B[]): B[] => boards.filter((b) => !b.is_self && b.model !== "poste" && !!b.steward);

/** The three choices in order, each off with its reason when it cannot be made: no board with a steward, Debussy running without an instance, no agent to learn. */
export function demandChoices(i: { boards: readonly DemandBoard[]; instance: boolean; agents: number }, { t, label }: Tongue): DemandChoice[] {
  const off = (is: boolean, why: MessageKey) => (is ? {} : { disabled: true, hint: label(why) });
  return [
    { id: "board", label: t("shell.home.demand.board"), ...off(demandBoards(i.boards).length > 0, tk("shell.home.demand.noBoard")) },
    { id: "instance", label: t("shell.home.demand.instance"), ...off(i.instance, tk("shell.home.demand.noInstance")) },
    { id: "learn", label: t("shell.home.demand.learn"), ...off(i.agents > 0, tk("shell.home.demand.noAgent")) },
  ];
}

/** The choice the dialog opens on: the first that is on; empty when none is. */
export const demandKind = (choices: readonly DemandChoice[]): DemandKind | "" => choices.find((c) => !c.disabled)?.id ?? "";

/** Whether the form holds what its choice needs (the brick judges the rest and says why it refuses). */
export function demandReady(f: DemandForm): boolean {
  if (f.kind === "board") return !!f.board && !!f.text.trim();
  if (f.kind === "instance") return !!f.text.trim();
  if (f.kind === "learn") return !!f.agent && (f.among !== "last" || f.last >= 1);
  return false;
}
