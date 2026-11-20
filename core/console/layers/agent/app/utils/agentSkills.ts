// An agent's skills in the console, without Vue or Nuxt (ADR 0066): the gateway's shapes, and how a skill's use and a library's source are said.
import type { Schemas } from "~/utils/gateway.gen";
import { dayOf } from "../../../../app/utils/format.ts";

export type SkillUsage = Schemas["SkillUsage"];
export type LibrarySkill = Schemas["LibrarySkill"];
export type SkillDetail = Schemas["SkillDetail"];
export type SkillSource = Schemas["SkillSource"];
export type Installed = Schemas["Installed"];

/** How much an agent used a skill: « jamais utilisé », or its calls and when the last one was. */
export const skillUse = (u: Pick<SkillUsage, "calls" | "never_used" | "last_used">, zone: string): string =>
  u.never_used ? "jamais utilisé" : `${u.calls} appel${u.calls > 1 ? "s" : ""} · dernier ${u.last_used ? dayOf(u.last_used, zone) : "—"}`;

/** What is wrong with an installed skill, if anything: no library holds it any more, so a session of the agent no longer has it. */
export const skillProblem = (u: Pick<SkillUsage, "installed" | "in_catalogue">): string =>
  u.installed && !u.in_catalogue ? "plus dans aucune bibliothèque : une session n'en dispose plus" : "";

/** The skills of the catalogue not installed yet: what the Director may install. */
export const installable = (catalogue: readonly LibrarySkill[]): LibrarySkill[] => catalogue.filter((s) => !s.installed);

/** A source as the Director wrote it, trimmed; empty when there is nothing to plug. */
export const toSourceRequest = (text: string): string => text.trim();

/** A library in a line: its source, what kind it is, how many skills it holds. */
export const sourceLine = (s: Pick<SkillSource, "source" | "kind" | "skills">): string =>
  `${s.source} · ${s.kind === "remote" ? "dépôt Git" : "dossier"} · ${s.skills} skill${s.skills > 1 ? "s" : ""}`;
