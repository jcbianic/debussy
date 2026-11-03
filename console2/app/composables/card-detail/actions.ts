// Les actions de la fiche : sur un vrai cœur, une commande de la passerelle (`useGateway().send`), le reçu dit ce qui s'est passé ; en démo mock,
// le geste local de `useCardOverlays`. Les pages ne voient que `ActionResult`, un message déjà en français.
import type { ComputedRef, Ref } from "vue";
import { MAX_COMMENTS, type CardDetailView, type Command } from "@contract";
import { withAnswer, withClarification, withPiste, withProofComment, withProofReview, withThreadMessage } from "~/utils/cardOptimistic";
import { refusal } from "~/utils/refusal";
import { buildPostmortem, type PostmortemDraft } from "~/utils/postmortem";
import type { Device, DiffComment, Lang, ThemeMode } from "~/data/types";
import type { CoreEntry } from "./load";
import type { useCardOverlays } from "./overlays";

// Résultat d'une action sur le cœur : le message d'un refus est déjà en français, prêt à afficher.
export type ActionResult = { ok: true; note?: string } | { ok: false; message: string };
// Un retour sur une capture, en brouillon local avant l'envoi au cœur (un `proof-comment` par brouillon).
export type ProofDraft = { id: string; key: string; device: Device; lang: Lang; theme: ThemeMode; x?: number; y?: number; text: string };

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

type Overlays = ReturnType<typeof useCardOverlays>;

export function useCardActions(id: ComputedRef<string>, gw: ReturnType<typeof useGateway>, full: ComputedRef<boolean>, core: Ref<Record<string, CoreEntry>>, reloadNow: () => Promise<unknown>, o: Pick<Overlays, "local" | "setComments" | "answerLocal" | "askLocal" | "chooseLocal" | "sendLocalComments">) {
  const { local, setComments, answerLocal, askLocal, chooseLocal, sendLocalComments } = o;
  const proofDraftState = useState<Record<string, ProofDraft[]>>("card-proof-drafts", () => ({}));
  // ─── Actions réelles (vrai cœur) : une commande de la passerelle, le reçu dit ce qui s'est passé ───────────
  // Mise à jour optimiste (MAPPING § 27) : le détail montre l'effet au geste ; un refus le retire (la relecture qui suit un succès, ou un conflit, le
  // remplace par l'état réel). L'état d'envoi ne sert plus qu'à ne pas doubler un geste.
  const sending = useState<Record<string, boolean>>("card-sending", () => ({}));
  const isSending = (key: string) => !!sending.value[`${id.value}:${key}`];
  // Pose `fn` sur la vue du cœur de cette carte ; rend de quoi la retirer (par identité : une vue déjà relue n'est pas défaite), ou rien si le geste ne s'applique pas.
  function patchView(fn: (v: CardDetailView) => CardDetailView): (() => void) | undefined {
    const task = id.value;
    const entry = core.value[task];
    const before = entry?.view;
    if (!entry || !before) return undefined;
    const after = fn(before);
    if (after === before) return undefined;
    core.value = { ...core.value, [task]: { ...entry, view: after } };
    return () => { const cur = core.value[task]; if (cur?.view === after) core.value = { ...core.value, [task]: { ...cur, view: before } }; };
  }
  const nowIso = () => new Date().toISOString();
  let seq = 0;
  const marker = () => `pending:${Date.now()}-${++seq}`;
  async function act(key: string, command: Command, optimistic?: () => (() => void) | undefined): Promise<ActionResult> {
    const k = `${id.value}:${key}`;
    if (sending.value[k]) return { ok: false, message: "Un envoi est déjà en cours" };
    if (!gw.can(command.kind)) return { ok: false, message: "Ce cœur n'accepte pas cette action" };
    sending.value = { ...sending.value, [k]: true };
    const revert = optimistic?.();
    try {
      const receipt = await gw.send(command);
      // Un conflit veut dire que l'état a changé sous nos pieds : on le relit pour montrer le vrai.
      if (!receipt.ok) { revert?.(); if (receipt.error.code === "conflict") await reloadNow(); return { ok: false, message: refusal(receipt.error) }; }
      await reloadNow();
      return { ok: true };
    } finally {
      sending.value = { ...sending.value, [k]: false };
    }
  }
  const done: Promise<ActionResult> = Promise.resolve({ ok: true });
  const answer = (qid: string, a: { optionId?: string; text?: string }): Promise<ActionResult> => {
    if (full.value) { answerLocal(qid, a); return done; }
    return act(`answer:${qid}`, { kind: "answer", task: id.value, question: qid, ...(a.optionId ? { optionId: a.optionId } : {}), ...(a.text?.trim() ? { text: a.text.trim() } : {}) }, () => patchView((v) => withAnswer(v, qid, a, nowIso())));
  };
  const askClarification = (qid: string, text: string): Promise<ActionResult> => {
    if (full.value) { askLocal(qid, text); return done; }
    return act(`clarify:${qid}`, { kind: "clarify", task: id.value, question: qid, text }, () => patchView((v) => withClarification(v, qid, text, nowIso())));
  };
  const choosePiste = (pisteId: string): Promise<ActionResult> => {
    if (full.value) { chooseLocal(pisteId); return done; }
    return act("piste", { kind: "choose-piste", task: id.value, piste: pisteId }, () => patchView((v) => withPiste(v, pisteId)));
  };
  // Un seul lot : les brouillons partent ensemble, puis le brouillon local est vidé (les retours reviennent du cœur).
  async function sendComments(): Promise<ActionResult> {
    if (full.value) { sendLocalComments(); return { ok: true }; }
    const drafts = local.value.filter((c) => c.status === "draft");
    if (!drafts.length) return { ok: false, message: "Aucun retour en brouillon" };
    if (drafts.length > MAX_COMMENTS) return { ok: false, message: `${MAX_COMMENTS} retours au plus par lot : supprime-en ${drafts.length - MAX_COMMENTS}` };
    // Optimiste : les brouillons passent à « envoyés » au geste (le compteur de brouillons tombe) ; un refus les remet en brouillon.
    const ids = new Set(drafts.map((c) => c.id));
    const mark = (status: "draft" | "sent") => setComments(local.value.map((c) => (ids.has(c.id) ? { ...c, status } : c)));
    const r = await act("comments", { kind: "comment", task: id.value, comments: drafts.map((c) => ({ file: c.file, hunk: c.hunk, line: c.line, text: c.text })) }, () => { mark("sent"); return () => mark("draft"); });
    // Les retours reviennent du cœur (le détail est relu) : les envois locaux n'ont plus lieu d'être.
    if (r.ok) setComments(local.value.filter((c) => !ids.has(c.id)));
    return r;
  }
  // ─── Preuves visuelles réelles (ADR 0006) : revue, commentaires ancrés, régénération ──────────────────────
  // Même convention que les autres actions : un reçu, des erreurs par code, relecture du détail, effet montré d'abord.
  const reviewProof = (key: string, state: "ok" | "retry", note?: string): Promise<ActionResult> =>
    act(`proof-review:${key}`, { kind: "proof-review", task: id.value, key, state, ...(note?.trim() ? { note: note.trim() } : {}) }, () => patchView((v) => withProofReview(v, key, state, nowIso(), note)));
  const commentProof = (d: Omit<ProofDraft, "id">): Promise<ActionResult> =>
    act(`proof-comment:${d.key}`, { kind: "proof-comment", task: id.value, key: d.key, device: d.device, lang: d.lang, theme: d.theme, ...(d.x === undefined || d.y === undefined ? {} : { x: d.x, y: d.y }), text: d.text.trim() }, () => patchView((v) => withProofComment(v, d.key, d, marker(), nowIso())));
  // La régénération est asynchrone côté cœur : le reçu dit « demandée ». On relit le détail jusqu'à ce qu'une nouvelle capture arrive.
  async function regenerateProof(key?: string): Promise<ActionResult> {
    const flag = `${id.value}:proof-regen`;
    if (sending.value[flag]) return { ok: false, message: "Une régénération est déjà en cours" };
    const stamp = () => Object.fromEntries((core.value[id.value]?.view?.visual?.keys ?? []).filter((k) => !key || k.id === key).map((k) => [k.id, k.capturedAt]));
    const before = stamp();
    sending.value = { ...sending.value, [flag]: true };
    try {
      const r = await act("proof-regen-request", { kind: "proof-regenerate", task: id.value, ...(key ? { key } : {}) });
      if (!r.ok) return r;
      for (let i = 0; i < 40; i++) {
        await sleep(1500);
        await reloadNow();
        const now = stamp();
        if (Object.keys(now).length && Object.entries(now).some(([k, at]) => before[k] !== at)) return { ok: true };
      }
      return { ok: true, note: "La régénération est demandée ; les nouvelles captures ne sont pas encore arrivées" };
    } finally {
      sending.value = { ...sending.value, [flag]: false };
    }
  }
  const proofDrafts = computed<ProofDraft[]>(() => proofDraftState.value[id.value] ?? []);
  const setProofDrafts = (l: ProofDraft[]) => { proofDraftState.value = { ...proofDraftState.value, [id.value]: l }; };
  function addProofDraft(d: Omit<ProofDraft, "id">) {
    const text = d.text.trim();
    if (!text) return;
    setProofDrafts([...proofDrafts.value, { ...d, text, id: `pd${Date.now()}${proofDrafts.value.length}` }]);
  }
  const removeProofDraft = (draftId: string) => setProofDrafts(proofDrafts.value.filter((d) => d.id !== draftId));
  // Un commentaire par envoi (le cœur journalise un reçu par `proof-comment`), dans l'ordre. Optimiste : les brouillons quittent la liste au geste (leur
  // retour apparaît, envoyé, sur la capture). Un échec est signalé et son brouillon revient, avec tous ceux qui n'ont pas pu partir : rien ne se perd.
  async function sendProofDrafts(): Promise<{ sent: number; failures: { draft: ProofDraft; message: string }[] }> {
    const queue = [...proofDrafts.value];
    const sentIds = new Set(queue.map((d) => d.id));
    setProofDrafts(proofDrafts.value.filter((d) => !sentIds.has(d.id)));
    const failures: { draft: ProofDraft; message: string }[] = [];
    let sent = 0;
    for (const draft of queue) {
      const r = await commentProof(draft);
      if (r.ok) sent += 1;
      else failures.push({ draft, message: r.message });
    }
    if (failures.length) setProofDrafts([...failures.map((f) => f.draft), ...proofDrafts.value]);
    return { sent, failures };
  }
  // Le post-mortem (ADR 0007) : validé ici (obligatoire, bornes), puis une commande `postmortem` ; le détail est relu au cœur.
  // Le dernier enregistrement fait foi : renvoyer le formulaire remplace l'écrit précédent.
  function recordPostmortem(draft: PostmortemDraft): Promise<ActionResult> {
    const built = buildPostmortem(id.value, draft);
    if (!built.ok) return Promise.resolve({ ok: false, message: built.message });
    return act("postmortem", built.command);
  }
  const askStatus = (text?: string): Promise<ActionResult> => act("ask", { kind: "ask", task: id.value, ...(text?.trim() ? { text: text.trim() } : {}) });
  const sendMessage = (text: string): Promise<ActionResult> => act("message", { kind: "message", task: id.value, text }, () => patchView((v) => withThreadMessage(v, text, marker(), nowIso())));
  // Ce que l'interface peut offrir : tout en démo mock ; sur un cœur, seulement ce que `capabilities` annonce (`clarify` demande l'effet).
  const can = computed(() => ({
    answer: full.value || gw.can("answer"), clarify: full.value || gw.can("clarify"), piste: full.value || gw.can("choose-piste"),
    comment: full.value || gw.can("comment"), message: !full.value && gw.can("message"), ask: !full.value && gw.can("ask"), postmortem: !full.value && gw.can("postmortem"),
    proofReview: !full.value && gw.can("proof-review"), proofComment: !full.value && gw.can("proof-comment"), proofRegenerate: !full.value && gw.can("proof-regenerate"),
  }));

  return {
    can, recordPostmortem, isSending, answer, askClarification, askStatus, sendMessage, sendComments, choosePiste, reviewProof, commentProof, regenerateProof,
    proofDrafts, addProofDraft, removeProofDraft, sendProofDrafts,
  };
}
