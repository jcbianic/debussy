import type { ReleaseCommand } from "../../contract-guildery/releases";

// « Nouvelle release » en direct (commande `release-new`, = /api/release/new de la v1) : le formulaire -> la commande, ou le champ à corriger.
// Les mêmes bornes que le contrat et la v1 : nom provisoire <nature>-<mot>, direction d'une ligne de 200 caractères, douze pistes au plus.
export const NEW_NATURES = ["patch", "mineure", "majeure"] as const;
export type NewNature = (typeof NEW_NATURES)[number];
export type NewReleaseForm = { nature: NewNature; word: string; text: string; issues: string; note: string };
export type NewReleaseField = "word" | "text" | "issues" | "note";
export const NEW_TEXT_MAX = 200;
export const NEW_NOTE_MAX = 3000;
export const NEW_ISSUES_MAX = 12;
const WORD = /^[a-z0-9](?:[a-z0-9-]{0,22}[a-z0-9])$/;

// « 12, 7 #9 » -> [12, 7, 9] ; null si un morceau n'est pas un numéro d'issue.
export function parseIssues(raw: string): number[] | null {
  const parts = raw.split(/[\s,;#]+/).filter(Boolean);
  const out: number[] = [];
  for (const p of parts) {
    if (!/^\d{1,9}$/.test(p) || +p < 1) return null;
    if (!out.includes(+p)) out.push(+p);
  }
  return out;
}

export function newReleaseCommand(f: NewReleaseForm): { command: Extract<ReleaseCommand, { kind: "release-new" }> } | { field: NewReleaseField } {
  const word = f.word.trim().toLowerCase(), text = f.text.trim(), note = f.note.trim();
  if (!WORD.test(word)) return { field: "word" };
  if (text.length > NEW_TEXT_MAX || /[\r\n]/.test(text)) return { field: "text" };
  const issues = parseIssues(f.issues);
  if (!issues || issues.length > NEW_ISSUES_MAX) return { field: "issues" };
  if (note.length > NEW_NOTE_MAX) return { field: "note" };
  return { command: { kind: "release-new", version: `${f.nature}-${word}`, text, ...issues.length ? { issues } : {}, ...note ? { note } : {} } };
}
