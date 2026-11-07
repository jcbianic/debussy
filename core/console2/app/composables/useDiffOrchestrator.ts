// L'orchestrateur de l'onglet Diff : lit le détail passé en paramètre et les capacités du cœur, tient les retours en brouillon et les envoie, et dit le résultat par un toast.
// Les règles d'affichage sont dans utils/diffView (pur, testé) ; le présentateur (components/card/DiffView.vue) n'a ni passerelle ni toast.
import { useCardReview } from "~/composables/card-detail/slices";
import type { CardDetail } from "~/data/types";
import { presentDiff, sentFeedbackToast } from "~/utils/diffView";

export function useDiffOrchestrator(detail: () => CardDetail) {
  const cd = useCardReview(detail().task);
  const toast = useToast();
  const gateway = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
  const err = ref("");
  const sending = computed(() => cd.isSending("comments"));
  const vm = computed(() => presentDiff({
    diff: detail().diff, comments: cd.comments.value, draftCount: cd.draftCount.value, hasCommentsFeature: gateway.has("card-comments"),
    // Une carte livrée : son post-mortem existe.
    delivered: !!detail().core?.postmortem, mode: cd.mode.value, sending: sending.value, err: err.value,
  }));

  async function sendAll() {
    const n = cd.draftCount.value;
    if (sending.value) return;
    err.value = "";
    const r = await cd.sendComments();
    if (!r.ok) { err.value = r.message; toast.add({ title: "Retours non envoyés", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
    toast.add({ ...sentFeedbackToast(n, cd.mode.value, detail().diff?.source), color: "success", icon: "i-lucide-send" });
  }
  return { vm, addComment: cd.addComment, removeComment: cd.removeComment, sendAll };
}
