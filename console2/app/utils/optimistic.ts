// Verdict optimiste : au clic, la carte change d'étape tout de suite ; la passerelle confirme ensuite. Aucune dépendance Nuxt ni Vue : testé
// par node --test (optimistic.test.ts). Le branchement (état partagé, flux, toasts) est dans composables/useGateway.ts.
//
// Règle d'affichage (`applyPending`) : la surcouche est posée sur le snapshot reçu, jamais écrite dedans. Elle tient jusqu'à ce qu'un snapshot
// de `rev` >= celui du reçu de la commande arrive (un snapshot déjà en vol, plus ancien, ne remet donc pas la carte à l'ancienne étape).
// Erreur de la commande : la surcouche est retirée. Aucun snapshot confirmant dans le délai : elle est retirée et on le signale.
// Les transitions sont celles de la passerelle Guildery (MAPPING.md § 4 et steps.py) : Go -> « go-sent » (Go transmis), Rejeter -> « closed »,
// Ajuster -> la carte reste à l'étape du verdict, son cadrage passe à « adjusting » (la v1 : « recadrage demandé à AIOps »).
import type { Receipt, Snapshot } from "@contract";

export type VerdictKind = "validate" | "adjust" | "reject" | "later";
// `close` n'est pas un verdict mais suit la même surcouche : la carte quitte son étape pour « closed » (le cœur interrompt ce qui tourne pour elle).
// `held` : posée au geste, avant l'envoi (le différé annulable du toast) ; elle n'a ni reçu ni délai, elle sera remplacée par l'envoi ou levée par l'annulation.
export type OverlayKind = VerdictKind | "close";
export type Pending = { task: string; verdict: OverlayKind; note?: string; sentAt: string; rev?: number; held?: boolean };

export const SAFETY_MS = 15_000;
const VERDICT_STEP = "awaiting-verdict";
const TARGET: Record<"validate" | "reject", string> = { validate: "go-sent", reject: "closed" };
const FRAMING: Record<Exclude<VerdictKind, "later">, "validated" | "adjusting" | "rejected"> = { validate: "validated", adjust: "adjusting", reject: "rejected" };

type Card = Snapshot["cards"][number];

// La carte telle que le verdict la mettra, ou `undefined` quand le verdict n'est pas applicable à son étape (la passerelle le refusera : rien à montrer).
function overlaid(card: Card, p: Pending, steps: Snapshot["steps"]): Card | undefined {
  // Fermer : la carte passe à « closed », son cadrage ne change pas (rien n'est rejeté). Sans objet sur une carte déjà fermée ou livrée.
  if (p.verdict === "close") {
    if (!steps.some((s) => s.id === "closed") || card.step === "closed" || card.step === "delivered" || card.step === "rejected") return undefined;
    return { ...card, step: "closed", since: p.sentAt };
  }
  if (p.verdict === "adjust") {
    if (card.step !== VERDICT_STEP || !card.framing) return undefined;
    return { ...card, framing: { ...card.framing, status: FRAMING.adjust, ...(p.note ? { note: p.note } : {}) } };
  }
  // « Pas maintenant » : la carte reste à décider, le contrat n'a aucun champ « reportée » à lui poser (LOCAL-PATCHES.md) : rien à montrer d'avance,
  // la confirmation est un toast (Verdict.vue) ; la surcouche ne sert qu'à garder les boutons occupés jusqu'au snapshot.
  if (p.verdict === "later") return undefined;
  const step = TARGET[p.verdict as "validate" | "reject"];
  if (!steps.some((s) => s.id === step)) return undefined;
  if (p.verdict === "validate" && card.step !== VERDICT_STEP) return undefined;
  if (p.verdict === "reject" && (card.step === "closed" || card.step === "delivered")) return undefined;
  return { ...card, step, since: p.sentAt, framing: card.framing && { ...card.framing, status: FRAMING[p.verdict as Exclude<VerdictKind, "later">], ...(p.note ? { note: p.note } : {}) } };
}

// Le snapshot avec les verdicts en cours posés dessus. Sans surcouche applicable : le même objet (l'identité garde les rendus au repos).
export function applyPending(snap: Snapshot | null, pending: readonly Pending[]): Snapshot | null {
  if (!snap || pending.length === 0) return snap;
  const by = new Map(pending.map((p) => [p.task, p]));
  let changed = false;
  const cards = snap.cards.map((c) => {
    const p = by.get(c.task);
    const next = p && overlaid(c, p, snap.steps);
    if (next) changed = true;
    return next ?? c;
  });
  return changed ? { ...snap, cards } : snap;
}

export type OptimisticDeps = {
  // La surcouche a changé (état partagé de l'interface).
  onChange(pending: Pending[]): void;
  // La rev du dernier snapshot adopté (-1 sans snapshot).
  currentRev(): number;
  // Relit l'état directement (un flux coupé n'empêche pas la réconciliation).
  refresh(): Promise<void>;
  // Un verdict n'a pas été confirmé dans le délai : la surcouche est retirée, à signaler.
  onTimeout(p: Pending): void;
  now(): string;
  setTimer(fn: () => void, ms: number): unknown;
  clearTimer(handle: unknown): void;
  safetyMs?: number;
};

export function createOptimistic(deps: OptimisticDeps) {
  let pending: Pending[] = [];
  const timers = new Map<string, unknown>();
  const set = (next: Pending[]) => { pending = next; deps.onChange(next); };
  const drop = (task: string) => { if (timers.has(task)) deps.clearTimer(timers.get(task)); timers.delete(task); set(pending.filter((p) => p.task !== task)); };
  const confirmed = (p: Pending) => p.rev !== undefined && deps.currentRev() >= p.rev;

  // Un snapshot (entier ou différence appliquée) vient d'être adopté : les verdicts qu'il confirme sortent de la surcouche.
  function observe() {
    for (const p of pending) if (confirmed(p)) drop(p.task);
  }

  function arm(p: Pending) {
    timers.set(p.task, deps.setTimer(async () => {
      if (!pending.includes(p)) return;
      // Dernière chance : relire l'état (le flux a pu se couper pendant ce temps) avant de renoncer.
      try { await deps.refresh(); } catch { /* le délai a le dernier mot */ }
      if (!pending.includes(p) || confirmed(p)) return observe();
      drop(p.task);
      deps.onTimeout(p);
    }, deps.safetyMs ?? SAFETY_MS));
  }

  // Pose la surcouche au geste, avant l'envoi (un geste différé : le toast « Annuler »). Rend de quoi la lever ; sans effet si elle a déjà été
  // remplacée par l'envoi (`run`) ou levée. Rien n'est confirmé ici : pas de reçu, pas de délai.
  function hold(task: string, verdict: OverlayKind): () => void {
    if (pending.some((p) => p.task === task)) return () => {};
    const p: Pending = { task, verdict, sentAt: deps.now(), held: true };
    set([...pending, p]);
    return () => { if (pending.includes(p)) set(pending.filter((x) => x !== p)); };
  }

  // Applique tout de suite, envoie, puis réconcilie. Un verdict déjà en vol pour la carte n'est pas doublé (une surcouche seulement « tenue » est remplacée).
  async function run(task: string, verdict: OverlayKind, note: string | undefined, send: () => Promise<Receipt>): Promise<Receipt> {
    if (pending.some((p) => p.task === task && !p.held)) return { ok: false, error: { code: "conflict", message: "Un verdict est déjà en cours d'envoi pour cette carte." } };
    pending = pending.filter((p) => p.task !== task);
    const p: Pending = { task, verdict, ...(note ? { note } : {}), sentAt: deps.now() };
    set([...pending, p]);
    let receipt: Receipt;
    try { receipt = await send(); } catch (e) { receipt = { ok: false, error: { code: "unavailable", message: (e as Error).message } }; }
    if (!receipt.ok) { if (pending.includes(p)) drop(task); return receipt; }
    const live = pending.find((x) => x.task === task);
    if (!live) return receipt;
    // Le reçu fixe la rev à atteindre ; le snapshot de cette rev a pu arriver avant lui.
    const withRev = { ...live, rev: receipt.rev };
    set(pending.map((x) => (x === live ? withRev : x)));
    if (confirmed(withRev)) drop(task); else arm(withRev);
    return receipt;
  }

  return { run, hold, observe, pending: () => pending, isPending: (task: string) => pending.some((p) => p.task === task) };
}
