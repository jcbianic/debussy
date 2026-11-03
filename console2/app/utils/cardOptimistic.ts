// Mise à jour optimiste de la fiche d'une carte (vrai cœur) : ce que le détail montre au geste, avant la réponse du cœur. Fonctions pures sur
// la vue du cœur (`CardDetailView`), rien n'est muté. Chacune rend la MÊME vue quand le geste n'est pas applicable (question déjà répondue,
// piste inconnue) : l'appelant n'a alors rien à retirer. Le retrait d'un refus se fait par identité (`core[id].view === posée`) : si la
// relecture a déjà remplacé la vue, la vraie donnée a la priorité et rien n'est défait.
import type { CardDetailView } from "@contract";

type Question = NonNullable<CardDetailView["questions"]>[number];

function patchQuestion(view: CardDetailView, qid: string, fn: (q: Question) => Question): CardDetailView {
  const list = view.questions;
  if (!list?.some((q) => q.id === qid && q.status === "open")) return view;
  return { ...view, questions: list.map((q) => (q.id === qid ? fn(q) : q)) };
}

// Réponse (une option, un texte, ou les deux) : la question passe à « répondue » tout de suite.
export function withAnswer(view: CardDetailView, qid: string, a: { optionId?: string; text?: string }, nowIso: string): CardDetailView {
  if (!a.optionId && !a.text?.trim()) return view;
  return patchQuestion(view, qid, (q) => ({ ...q, status: "answered", answer: { ...(a.optionId ? { optionId: a.optionId } : {}), ...(a.text?.trim() ? { text: a.text.trim() } : {}), at: nowIso } }));
}

// Demande de précision : la question reste ouverte, son tour de parole est posé (la console attend alors la réponse de l'agent).
export function withClarification(view: CardDetailView, qid: string, text: string, nowIso: string): CardDetailView {
  const t = text.trim();
  if (!t) return view;
  return patchQuestion(view, qid, (q) => ({ ...q, turns: [...(q.turns ?? []), { from: "humain", text: t, at: nowIso }] }));
}

// Choix d'une piste : elle est marquée choisie tout de suite (une piste déjà choisie ou inconnue : rien).
export function withPiste(view: CardDetailView, pisteId: string): CardDetailView {
  const p = view.pistes;
  if (!p || p.chosen || !p.pistes.some((x) => x.id === pisteId)) return view;
  return { ...view, pistes: { ...p, chosen: pisteId } };
}

type ProofKey = NonNullable<CardDetailView["visual"]>["keys"][number];
function patchProof(view: CardDetailView, key: string, fn: (k: ProofKey) => ProofKey): CardDetailView {
  const v = view.visual;
  if (!v?.keys.some((k) => k.id === key)) return view;
  return { ...view, visual: { ...v, keys: v.keys.map((k) => (k.id === key ? fn(k) : k)) } };
}

// Revue d'une capture (« ok » ou « à refaire ») : posée tout de suite.
export function withProofReview(view: CardDetailView, key: string, state: "ok" | "retry", nowIso: string, note?: string): CardDetailView {
  return patchProof(view, key, (k) => ({ ...k, review: { state, at: nowIso, ...(note?.trim() ? { note: note.trim() } : {}) } }));
}

// Un retour ancré sur une capture : il apparaît tout de suite (« envoyé »), sous une marque `pending:` que la relecture remplace par le vrai.
export function withProofComment(view: CardDetailView, key: string, c: { device: ProofKey["comments"][number]["device"]; lang: ProofKey["comments"][number]["lang"]; theme: ProofKey["comments"][number]["theme"]; x?: number; y?: number; text: string }, marker: string, nowIso: string): CardDetailView {
  const text = c.text.trim();
  if (!text) return view;
  return patchProof(view, key, (k) => ({ ...k, comments: [...k.comments, { id: marker, device: c.device, lang: c.lang, theme: c.theme, ...(c.x === undefined || c.y === undefined ? {} : { x: c.x, y: c.y }), text, at: nowIso, status: "sent" }] }));
}

// Un message au fil de la carte : il y est tout de suite (non lu par le moteur : `consumedIteration` absent), sous une marque `pending:`.
export function withThreadMessage(view: CardDetailView, text: string, marker: string, nowIso: string): CardDetailView {
  const t = text.trim();
  if (!t) return view;
  return { ...view, thread: [...(view.thread ?? []), { id: marker, at: nowIso, from: "humain", kind: "message", text: t }] };
}
