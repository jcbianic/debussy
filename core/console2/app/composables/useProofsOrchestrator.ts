// L'orchestrateur de l'onglet Écrans d'un vrai cœur : valider ou renvoyer un écran, régénérer les captures, tenir les retours en brouillon et les envoyer,
// avec le toast de chaque résultat. Ce qui se lit d'un écran est dans utils/proofsView (pur, testé) ; le présentateur (components/card/ProofImagesView.vue)
// garde la sélection et n'a ni passerelle ni toast.
import { useCardProofs } from "~/composables/card-detail/slices";
import type { CardDetail, ProofsDisplay } from "~/data/types";
import { proofsFailedNote, proofsSentNote, type ProofDraftLike } from "~/utils/proofsView";

export type ProofsView = {
  proofs: ProofsDisplay | undefined;
  drafts: ProofDraftLike[];
  can: { proofReview: boolean; proofComment: boolean; proofRegenerate: boolean };
  regenerating: boolean;
  sendingDrafts: boolean;
  reviewError: string;
  sendingReview: (keyId: string) => boolean;
};

export function useProofsOrchestrator(detail: () => CardDetail) {
  const cd = useCardProofs(detail().task);
  const toast = useToast();
  const sendingDrafts = ref(false);
  const reviewError = ref("");

  const vm = computed<ProofsView>(() => ({
    proofs: detail().proofs, drafts: cd.proofDrafts.value, can: cd.can.value, regenerating: cd.isSending("proof-regen"),
    sendingDrafts: sendingDrafts.value, reviewError: reviewError.value, sendingReview: (k) => cd.isSending(`proof-review:${k}`),
  }));
  const nameOf = (keyId: string) => detail().proofs?.keys.find((k) => k.id === keyId)?.name ?? keyId;

  async function review(keyId: string, state: "ok" | "retry") {
    reviewError.value = "";
    const r = await cd.reviewProof(keyId, state);
    if (!r.ok) { reviewError.value = r.message; toast.add({ title: "Revue refusée", description: r.message, color: "warning", icon: "i-lucide-triangle-alert" }); return; }
    toast.add({ title: state === "ok" ? "Écran validé" : "Écran à revoir", description: `${nameOf(keyId)} : ${state === "ok" ? "la capture est validée" : "retour demandé à la session"}.`, color: "success", icon: "i-lucide-circle-check" });
  }
  async function regen(keyId?: string) {
    const r = await cd.regenerateProof(keyId);
    toast.add(r.ok ? { title: r.note ? "Régénération demandée" : "Captures régénérées", description: r.note ?? "Les nouvelles captures sont arrivées.", color: r.note ? "info" : "success", icon: "i-lucide-refresh-cw" } : { title: "Régénération impossible", description: r.message, color: "warning", icon: "i-lucide-triangle-alert" });
  }
  async function sendAll() {
    sendingDrafts.value = true;
    try {
      const { sent, failures } = await cd.sendProofDrafts();
      if (sent) toast.add({ title: proofsSentNote(sent), description: "Lu à la prochaine itération de build.", color: "success", icon: "i-lucide-send" });
      if (failures.length) toast.add({ title: proofsFailedNote(failures.length), description: `${failures[0]!.message}. Les brouillons restent là.`, color: "error", icon: "i-lucide-triangle-alert" });
    } finally { sendingDrafts.value = false; }
  }
  return {
    vm, review, regen, sendAll,
    addDraft: cd.addProofDraft, removeDraft: cd.removeProofDraft, clearError: () => { reviewError.value = ""; },
  };
}
