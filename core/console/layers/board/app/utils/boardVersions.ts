import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { ownerShown, requesterShown, type Owners } from "../../../../app/utils/owner.ts";
import { engineVoice, type Persona } from "../../../../app/utils/persona.ts";
import { isDirectorKey } from "../../../../app/utils/role.ts";

/** A board's versions, newest first, or why there is none (card 677). */
export type BoardVersionsView = Schemas["BoardVersions"];
export type BoardVersionView = Schemas["BoardVersion"];
export type BoardAuthorView = Schemas["VersionAuthor"];

/** Who signed a version, as it is drawn: a name, never a key; a face when it is an agent's (`persona`), the card it works for; `unknown`: nobody this machine knows. */
export interface BoardAuthorShown { name: string; persona?: Persona; unknown?: true; card?: { n: string; title: string; to?: string } }

export function boardVersionAuthor(a: BoardAuthorView, owners: Owners, tongue: Tongue): BoardAuthorShown {
  const { t } = tongue;
  if (a.persona) {
    const [kind, n = ""] = a.place.split(":");
    const { to } = ownerShown(owners, a.place, a.place_name, tongue);
    return { name: a.persona.name, persona: a.persona, ...(kind === "card" ? { card: { n, title: a.place_name, ...(to ? { to } : {}) } } : {}) };
  }
  if (isDirectorKey(a.author)) return { name: requesterShown(a.author, a.author_name, tongue) };
  if (a.author === "engine" || a.author.startsWith("engine:")) return { name: engineVoice(tongue).name };
  // a name that is its own key says nothing to a person
  return a.author_name && a.author_name !== a.author ? { name: a.author_name } : { name: t("board.versions.unknown"), unknown: true };
}
