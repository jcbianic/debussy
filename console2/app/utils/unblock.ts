// « Débloquer » sur une carte (proposition 2026-11-03-d2) : la conversation du Directeur avec le maestro sur ce qui coince sur CETTE
// carte, fil `unblock-card-<kind>-<ref>` (kind : issue, pr, proposal, ask, release). Une issue ou une PR d'un contexte de production
// (une carte `gh-<n>` du tableau) a pour ref `<contexte>-<n>` : bin/converse y lit le dépôt du contexte et n'y propose que des gestes
// que le Directeur fait lui-même. Chaque tour reçoit un extrait vivant de la carte ; le maestro ferme le fil d'une ligne de bilan dès
// que la carte avance (operating/prompts/governor.md § « Unblocking a card »).
export type UnblockKind = "issue" | "pr" | "proposal" | "ask" | "release";
export const UNBLOCK_PREFIX = "unblock-card-";
const REF = /^[\w.-]{1,50}$/;
const CTX = /^[a-z][a-z0-9_]*$/;

export function unblockThread(kind: UnblockKind, ref: string): string | null {
  return ref && REF.test(ref) ? `${UNBLOCK_PREFIX}${kind}-${ref}` : null;
}

// Le fil d'une carte du tableau : une carte `gh-<n>` d'un contexte de production (sa PR si elle en a une, sinon son issue), une carte
// d'Auto-amélioration (`self`) par l'id de sa proposition ; aucune autre.
export function cardUnblock(c: { task: string; context: string; publishPr?: { url: string } }): string | null {
  const gh = /^gh-(\d+)$/.exec(c.task);
  if (gh) return CTX.test(c.context) ? unblockThread(c.publishPr ? "pr" : "issue", `${c.context}-${gh[1]}`) : null;
  return c.context === "self" ? unblockThread("proposal", c.task) : null;
}

export const isUnblock = (id: string) => id.startsWith(UNBLOCK_PREFIX);
// Où mène le bouton : la page Conversations, sur ce fil (ouvert s'il existe, sinon prêt à naître avec le premier message).
export const unblockLink = (thread: string, about: string) => ({ path: "/conversations", query: { t: thread, about } });
// Le premier message porte la carte, pour que le fil se nomme d'après elle dans la liste.
export const unblockFirst = (about: string, text: string) => `[Débloquer · ${about}] ${text.trim()}`;
