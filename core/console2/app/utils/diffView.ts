// L'onglet Diff d'une carte tel qu'il se montre : la numérotation des lignes, les retours par ligne et par fichier, le statut d'un retour, ce que dit le toast d'un envoi.
// Sans Vue ni passerelle (composables/useDiffOrchestrator donne les faits, components/card/DiffView.vue affiche).
import type { CardMode } from "./cardMode.ts";
import type { Diff, DiffComment, DiffFile } from "../data/types.ts";

export const DIFF_FILE_STATUS = {
  modified: { l: "modifié", i: "i-lucide-file-pen" }, renamed: { l: "renommé", i: "i-lucide-file-symlink" },
  added: { l: "ajouté", i: "i-lucide-file-plus" }, deleted: { l: "supprimé", i: "i-lucide-file-minus" },
} as const;

export type DiffRow = { kind: "hunk" | "line"; t: string; n?: number; text: string; h: number; l: number };

// Numérotation : l'ancien côté compte ctx+del, le nouveau ctx+add ; on affiche la ligne du nouveau côté (ou de l'ancien pour une suppression).
export function diffRows(file: DiffFile | undefined): DiffRow[] {
  if (!file) return [];
  const out: DiffRow[] = [];
  for (const [hi, h] of file.hunks.entries()) {
    out.push({ kind: "hunk", t: "hunk", text: h.header, h: hi, l: -1 });
    const m = /@@ -(\d+)(?:,\d+)? \+(\d+)/.exec(h.header);
    let o = m ? +m[1]! : 1, n = m ? +m[2]! : 1;
    for (const [li, l] of h.lines.entries()) {
      if (l.t === "del") out.push({ kind: "line", t: "del", n: o++, text: l.text, h: hi, l: li });
      else if (l.t === "add") out.push({ kind: "line", t: "add", n: n++, text: l.text, h: hi, l: li });
      else { out.push({ kind: "line", t: "ctx", n: n, text: l.text, h: hi, l: li }); o++; n++; }
    }
  }
  return out;
}

export const diffTotals = (files: DiffFile[]): { add: number; del: number } => files.reduce((a, f) => ({ add: a.add + f.add, del: a.del + f.del }), { add: 0, del: 0 });
export const diffDirOf = (p: string): string => (p.includes("/") ? p.slice(0, p.lastIndexOf("/") + 1) : "");
export const diffBaseOf = (p: string): string => p.slice(p.lastIndexOf("/") + 1);
export const commentsOnLine = (comments: DiffComment[], path: string | undefined, h: number, l: number): DiffComment[] => comments.filter((c) => c.file === path && c.hunk === h && c.line === l);
export const commentsOnFile = (comments: DiffComment[], path: string): number => comments.filter((c) => c.file === path).length;

// Statut d'un retour : brouillon local, envoyé à la session de la carte, ou pris en compte par une session finie après lui.
export function commentStatus(c: { status: string; consumedIteration?: number }, mode: CardMode): string {
  if (c.status === "draft") return "brouillon";
  if (c.status === "considered") return c.consumedIteration === undefined ? "pris en compte" : `pris en compte à l'itération ${c.consumedIteration}`;
  return mode.feedbackToSession ? "envoyé" : "envoyé à la session";
}

// Le toast d'un envoi réussi : la démo « renvoie » les retours à la session, un cœur les envoie et dit ce qui se passe ensuite.
export function sentFeedbackToast(n: number, mode: CardMode, source: string | undefined): { title: string; description: string | undefined } {
  const s = n > 1 ? "s" : "";
  return {
    title: `${n} retour${s} ${mode.feedbackToSession ? `renvoyé${s} à la session` : `envoyé${s}`}`,
    description: mode.feedbackToSession ? source : "La session de la carte reprend avec ces retours, puis la carte repasse « À valider »",
  };
}

export type DiffFacts = {
  diff: Diff | undefined;
  comments: DiffComment[];
  draftCount: number;
  hasCommentsFeature: boolean;            // le cœur sait recevoir des retours (`card-comments`)
  delivered: boolean;                     // la carte est livrée : son post-mortem existe
  mode: CardMode;
  sending: boolean;
  err: string;
};
export type DiffVM = {
  diff: Diff | undefined;
  files: DiffFile[];
  total: { add: number; del: number };
  comments: DiffComment[];
  draftCount: number;
  // Lecture seule tant que le cœur ne sait pas recevoir de commentaires : pas de « + », pas de barre « Renvoyer », pas de brouillons.
  // Une carte livrée aussi : un retour sur son diff ouvre un correctif, pas une reprise (le cœur le refuse).
  readonly: boolean;
  delivered: boolean;
  mode: CardMode;
  sending: boolean;
  err: string;
};
export function presentDiff(f: DiffFacts): DiffVM {
  const files = f.diff?.files ?? [];
  return {
    diff: f.diff, files, total: diffTotals(files), comments: f.comments, draftCount: f.draftCount,
    readonly: !f.hasCommentsFeature || f.delivered, delivered: f.delivered, mode: f.mode, sending: f.sending, err: f.err,
  };
}
