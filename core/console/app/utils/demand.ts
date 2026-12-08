// « + Demande » of the Home, without Vue or Nuxt: what the Director may ask from there (the three choices of the card: a board's steward, the
// instance's, an agent's learning), which of them is on, and whether a form holds what its choice needs. The doors that carry each one are the layout's
// (`useHomeDemand`): the shell names no brick. Tested by `pnpm test`.
import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
import type { Schemas } from "./gateway.gen.ts";
import { nameAndTitle } from "./persona.ts";

export type DemandKind = "board" | "instance" | "learn";
export type DemandAmong = NonNullable<Schemas["Learning"]["among"]>;
/** What the dialog holds: the choice (empty when none is on), its board or agent, the learning's missions (`among`, and how many when it is `last`) and the text. */
export interface DemandForm { kind: DemandKind | ""; board: string; agent: string; among: DemandAmong; last: number; text: string }
export interface DemandChoice { id: DemandKind; label: string; disabled?: boolean; hint?: string }
export interface DemandBoard { id: string; name: string; is_self?: boolean; model?: string; steward?: unknown }
/** An agent a learning may be asked of, as the dialog lists it. */
export interface DemandAgent { id: string; label: string }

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

/** The agents a learning may be asked of, as the dialog's options: « name — title » (the name alone without a title), by the name a person reads, in the reader's collation; a file in error is left out. */
export function demandAgents(listing: readonly { id: string; name: string; shown: string; title: string; error?: string | null }[], tongue: Tongue): DemandAgent[] {
  return listing.filter((a) => !a.error)
    .map((a) => ({ id: a.id, name: a.shown || a.name, label: nameAndTitle({ name: a.shown || a.name, title: a.title }, "option", tongue) }))
    .sort((a, b) => a.name.localeCompare(b.name, tongue.language))
    .map(({ id, label }) => ({ id, label }));
}
