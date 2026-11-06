// L'orchestrateur de l'onglet Pistes : choisit une piste au cœur (ou en démo), tient les retours d'artefacts et dit le résultat par un toast.
// Les règles (verrouillage, retours par piste, notes) sont dans utils/pistesView, pur et testé ; le présentateur (components/card/PistesView.vue) n'a ni passerelle ni toast.
import { useCardPistes } from "~/composables/card-detail/slices";
import type { Card, CardDetail, Piste } from "~/data/types";
import { chosenNote, presentPistes, sentNote } from "~/utils/pistesView";

export function usePistesOrchestrator(card: () => Card, detail: () => CardDetail) {
  const cd = useCardPistes(card().task);
  const toast = useToast();
  const err = ref("");
  const vm = computed(() => presentPistes({
    set: detail().pistes, demo: cd.demo.value, canPick: cd.can.value.piste, sending: cd.isSending("piste"), comments: cd.artComments.value, draftCount: cd.artDraftCount.value,
  }));

  async function choose(p: Piste) {
    if (vm.value.sending) return;
    err.value = "";
    const r = await cd.choosePiste(p.id);
    if (!r.ok) { err.value = r.message; toast.add({ title: "Choix non pris en compte", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
    toast.add({ title: `Piste choisie : ${p.title}`, description: chosenNote(cd.demo.value), color: "success", icon: "i-lucide-check" });
  }
  const addComment = (piste: string, text: string) => cd.addArtComment("piste", piste, text);
  const removeComment = (id: string) => cd.removeArtComment(id);
  function sendAll() {
    const n = cd.artDraftCount.value;
    cd.sendArtComments();
    toast.add({ title: sentNote(n), color: "success", icon: "i-lucide-send" });
  }
  return { vm, err, choose, addComment, removeComment, sendAll };
}
