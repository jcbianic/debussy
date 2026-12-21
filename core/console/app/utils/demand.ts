import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
import type { Schemas } from "./gateway.gen.ts";
import { nameAndTitle } from "./persona.ts";

export type DemandKind = "board" | "instance" | "learn";
export type DemandAmong = NonNullable<Schemas["Learning"]["among"]>;
export interface DemandForm { kind: DemandKind | ""; board: string; agent: string; among: DemandAmong; last: number; text: string }
export interface DemandChoice { id: DemandKind; label: string; disabled?: boolean; hint?: string }
export interface DemandBoard { id: string; name: string; is_self?: boolean; model?: string; steward?: unknown }
export interface DemandAgent { id: string; label: string }

export const emptyDemand = (): DemandForm => ({ kind: "", board: "", agent: "", among: "version", last: 5, text: "" });

export const demandBoards = <B extends DemandBoard>(boards: readonly B[]): B[] => boards.filter((b) => !b.is_self && b.model !== "poste" && !!b.steward);

export function demandChoices(i: { boards: readonly DemandBoard[]; instance: boolean; agents: number }, { t, label }: Tongue): DemandChoice[] {
  const off = (is: boolean, why: MessageKey) => (is ? {} : { disabled: true, hint: label(why) });
  return [
    { id: "board", label: t("shell.home.demand.board"), ...off(demandBoards(i.boards).length > 0, tk("shell.home.demand.noBoard")) },
    { id: "instance", label: t("shell.home.demand.instance"), ...off(i.instance, tk("shell.home.demand.noInstance")) },
    { id: "learn", label: t("shell.home.demand.learn"), ...off(i.agents > 0, tk("shell.home.demand.noAgent")) },
  ];
}

export const demandKind = (choices: readonly DemandChoice[]): DemandKind | "" => choices.find((c) => !c.disabled)?.id ?? "";

export function demandReady(f: DemandForm): boolean {
  if (f.kind === "board") return !!f.board && !!f.text.trim();
  if (f.kind === "instance") return !!f.text.trim();
  if (f.kind === "learn") return !!f.agent && (f.among !== "last" || f.last >= 1);
  return false;
}

export function demandAgents(listing: readonly { id: string; name: string; shown: string; title: string; error?: string | null }[], tongue: Tongue): DemandAgent[] {
  return listing.filter((a) => !a.error)
    .map((a) => ({ id: a.id, name: a.shown || a.name, label: nameAndTitle({ name: a.shown || a.name, title: a.title }, "option", tongue) }))
    .sort((a, b) => a.name.localeCompare(b.name, tongue.language))
    .map(({ id, label }) => ({ id, label }));
}
