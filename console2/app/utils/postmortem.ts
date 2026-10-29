// Le formulaire du post-mortem : du brouillon à la commande `postmortem` du contrat. Pur, testé.
// Les bornes sont celles du cœur (`MAX_TEXT`, `MAX_LIST_ITEMS`, `MAX_FOLLOWUPS`) : on les dit avant l'envoi, le cœur les refuse de toute façon.
import { FOLLOWUP_KINDS, MAX_FOLLOWUPS, MAX_LIST_ITEMS, MAX_TEXT, POSTMORTEM_OUTCOMES, type Command, type FollowupKind, type PostmortemOutcome } from "../../contract/contract.ts";
import type { PostmortemDisplay } from "../data/types.ts";

export type PostmortemDraft = {
  outcome: PostmortemOutcome | "";
  observed: string;
  wentWell: string[];
  toImprove: string[];
  followups: { title: string; kind: FollowupKind }[];
};

export const OUTCOMES = POSTMORTEM_OUTCOMES;
export const LIMITS = { text: MAX_TEXT, items: MAX_LIST_ITEMS, followups: MAX_FOLLOWUPS } as const;
export const emptyDraft = (): PostmortemDraft => ({ outcome: "", observed: "", wentWell: [], toImprove: [], followups: [] });

// « Modifier » rouvre le formulaire sur le post-mortem écrit, suites comprises : le cœur reconnaît une suite déjà créée (même type, même titre)
// et la relie à sa carte sans en ouvrir une seconde. Une suite retirée disparaît de l'écrit, mais sa carte reste.
export const draftOf = (p: PostmortemDisplay | undefined): PostmortemDraft =>
  p?.status === "écrit" ? { outcome: p.outcome ?? "", observed: p.observed ?? "", wentWell: [...p.wentWell], toImprove: [...p.toImprove], followups: p.followups.map((f) => ({ title: f.title, kind: f.kind })) } : emptyDraft();

export type BuiltCommand = { ok: true; command: Extract<Command, { kind: "postmortem" }> } | { ok: false; field: "outcome" | "observed" | "wentWell" | "toImprove" | "followups"; message: string };

export function buildPostmortem(task: string, draft: PostmortemDraft): BuiltCommand {
  if (!draft.outcome) return { ok: false, field: "outcome", message: "Choisis l'issue : atteint, partiel ou manqué" };
  const observed = draft.observed.trim();
  if (!observed) return { ok: false, field: "observed", message: "« Ce qu'on constate » est obligatoire" };
  if (observed.length > MAX_TEXT) return { ok: false, field: "observed", message: `« Ce qu'on constate » : ${MAX_TEXT} caractères au plus` };
  const clean = (list: string[]) => list.map((t) => t.trim()).filter(Boolean);
  const wentWell = clean(draft.wentWell);
  const toImprove = clean(draft.toImprove);
  const followups = draft.followups.map((f) => ({ title: f.title.trim(), kind: f.kind })).filter((f) => f.title);
  if (wentWell.length > MAX_LIST_ITEMS) return { ok: false, field: "wentWell", message: `${MAX_LIST_ITEMS} éléments au plus dans « Ce qui a bien marché »` };
  if (toImprove.length > MAX_LIST_ITEMS) return { ok: false, field: "toImprove", message: `${MAX_LIST_ITEMS} éléments au plus dans « À améliorer »` };
  if (followups.length > MAX_FOLLOWUPS) return { ok: false, field: "followups", message: `${MAX_FOLLOWUPS} suites au plus` };
  for (const [field, list] of [["wentWell", wentWell], ["toImprove", toImprove]] as const) if (list.some((t) => t.length > MAX_TEXT)) return { ok: false, field, message: `Un élément dépasse ${MAX_TEXT} caractères` };
  if (followups.some((f) => f.title.length > MAX_TEXT || !(FOLLOWUP_KINDS as readonly string[]).includes(f.kind))) return { ok: false, field: "followups", message: "Une suite est invalide" };
  return { ok: true, command: { kind: "postmortem", task, outcome: draft.outcome, observed, ...(wentWell.length ? { wentWell } : {}), ...(toImprove.length ? { toImprove } : {}), ...(followups.length ? { followups } : {}) } };
}
