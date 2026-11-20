// The documents an agent keeps (`owns`, ADR 0068) in the console, without Vue or Nuxt: the gateway's shapes, how the paths are grouped
// and how a mode, a path and an edit are said.
import type { Schemas } from "~/utils/gateway.gen";
import { dayOf, FRENCH, hour, type Tongue } from "../../../../app/utils/format.ts";

export type DocumentList = Schemas["DocumentList"];
export type DocumentRead = Schemas["DocumentRead"];
export type DocumentEntry = Schemas["DocumentEntry"];
export type OwnedPath = Schemas["OwnedPath"];

/** What the mode of a kept path means for the others (the agents other than its keeper). */
export const modeLabel = (mode: string, { t }: Tongue = FRENCH): string => (mode === "strict" ? t("agent.doc.strict") : t("agent.doc.shared"));
export const modeHint = (mode: string, { t }: Tongue = FRENCH): string => (mode === "strict" ? t("agent.doc.strictHint") : t("agent.doc.sharedHint"));

/** A kept path with the documents under it, in the order the agent declares them. */
export type DocumentGroup = { owned: OwnedPath; documents: DocumentEntry[] };

/** The documents of a listing under the path each belongs to (a document belongs to the first kept path that holds it). */
export function documentGroups(list: Pick<DocumentList, "owns" | "documents">): DocumentGroup[] {
  const left = [...list.documents];
  return list.owns.map((owned) => {
    const mine = left.filter((d) => d.path === owned.path || d.path.startsWith(`${owned.path}/`));
    for (const d of mine) left.splice(left.indexOf(d), 1);
    return { owned, documents: mine };
  });
}

/** A document's path from the path of the kept folder it is under: `adr/0001.md` under `repo:docs/architecture`; the whole path when it is the kept file. */
export const documentRelative = (d: Pick<DocumentEntry, "path">, owned: Pick<OwnedPath, "path">): string =>
  d.path === owned.path ? d.path : d.path.slice(owned.path.length + 1);

/** How big a document is, in a word. */
export const documentSize = (bytes: number, { t }: Tongue = FRENCH): string =>
  bytes < 1024 ? t("agent.doc.bytes", { n: bytes }) : t("agent.doc.kilobytes", { n: (bytes / 1024).toFixed(1).replace(/\.0$/, "") });

/** The Director's last edit of a document, in a line; empty when there is none. */
export const lastEdit = (edits: readonly { at: string }[], zone: string, { t }: Tongue = FRENCH): string =>
  edits[0] ? t("agent.doc.edited", { day: dayOf(edits[0].at, zone), time: hour(edits[0].at, zone) }) : "";

/** What the question zone is for: the document open, or the agent in general. */
export const askLabel = (doc: Pick<DocumentRead, "name"> | null, { t }: Tongue = FRENCH): string => (doc ? t("agent.doc.askAbout", { name: doc.name }) : t("agent.doc.askAgent"));
