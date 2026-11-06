// Les preuves visuelles d'un cœur (ADR 0006) : revue d'un écran, commentaires ancrés en brouillon, régénération des captures. Cœur seulement : la démo a ses écrans
// simulés (screens.ts), et `can` est faux chez elle. Même convention que les autres envois : un reçu, des erreurs par code, relecture du détail, aucun état optimiste.
import type { CardAct } from "./act";
import type { CardCtx } from "./context";
import type { ActionResult, ProofDraft } from "./types";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export function useProofs(ctx: CardCtx, a: CardAct) {
  const { id, gw, demo, core } = ctx;
  const draftState = useState<Record<string, ProofDraft[]>>("card-proof-drafts", () => ({}));
  const proofDrafts = computed<ProofDraft[]>(() => draftState.value[id.value] ?? []);
  const setDrafts = (l: ProofDraft[]) => { draftState.value = { ...draftState.value, [id.value]: l }; };

  const reviewProof = (key: string, state: "ok" | "retry", note?: string): Promise<ActionResult> =>
    a.act(`proof-review:${key}`, { kind: "proof-review", task: id.value, key, state, ...(note?.trim() ? { note: note.trim() } : {}) });
  const commentProof = (d: Omit<ProofDraft, "id">): Promise<ActionResult> =>
    a.act(`proof-comment:${d.key}`, { kind: "proof-comment", task: id.value, key: d.key, device: d.device, lang: d.lang, theme: d.theme, ...(d.x === undefined || d.y === undefined ? {} : { x: d.x, y: d.y }), text: d.text.trim() });

  // La régénération est asynchrone côté cœur : le reçu dit « demandée ». On relit le détail jusqu'à ce qu'une nouvelle capture arrive.
  async function regenerateProof(key?: string): Promise<ActionResult> {
    if (a.isSending("proof-regen")) return { ok: false, message: "Une régénération est déjà en cours" };
    const stamp = () => Object.fromEntries((core.value[id.value]?.view?.visual?.keys ?? []).filter((k) => !key || k.id === key).map((k) => [k.id, k.capturedAt]));
    const before = stamp();
    a.hold("proof-regen", true);
    try {
      const r = await a.act("proof-regen-request", { kind: "proof-regenerate", task: id.value, ...(key ? { key } : {}) });
      if (!r.ok) return r;
      for (let i = 0; i < 40; i++) {
        await sleep(1500);
        await ctx.reloadNow();
        const now = stamp();
        if (Object.keys(now).length && Object.entries(now).some(([k, at]) => before[k] !== at)) return { ok: true };
      }
      return { ok: true, note: "La régénération est demandée ; les nouvelles captures ne sont pas encore arrivées" };
    } finally {
      a.hold("proof-regen", false);
    }
  }
  function addProofDraft(d: Omit<ProofDraft, "id">) {
    const text = d.text.trim();
    if (!text) return;
    setDrafts([...proofDrafts.value, { ...d, text, id: `pd${Date.now()}${proofDrafts.value.length}` }]);
  }
  const removeProofDraft = (draftId: string) => setDrafts(proofDrafts.value.filter((d) => d.id !== draftId));
  // Un commentaire par envoi (le cœur journalise un reçu par `proof-comment`), dans l'ordre. Un échec est signalé et son brouillon reste,
  // avec tous ceux qui n'ont pas été envoyés : rien ne se perd.
  async function sendProofDrafts(): Promise<{ sent: number; failures: { draft: ProofDraft; message: string }[] }> {
    const queue = [...proofDrafts.value];
    const failures: { draft: ProofDraft; message: string }[] = [];
    let sent = 0;
    for (const draft of queue) {
      const r = await commentProof(draft);
      if (r.ok) { sent += 1; setDrafts(proofDrafts.value.filter((d) => d.id !== draft.id)); }
      else failures.push({ draft, message: r.message });
    }
    return { sent, failures };
  }
  const can = computed(() => ({
    proofReview: !demo.value && gw.can("proof-review"), proofComment: !demo.value && gw.can("proof-comment"), proofRegenerate: !demo.value && gw.can("proof-regenerate"),
  }));
  return { can, reviewProof, regenerateProof, proofDrafts, addProofDraft, removeProofDraft, sendProofDrafts };
}
