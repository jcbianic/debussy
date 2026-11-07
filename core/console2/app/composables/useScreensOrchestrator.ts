// L'orchestrateur de l'onglet Écrans de la démo : régénérer une capture, valider ou renvoyer un écran, tenir les retours ancrés et les renvoyer à la session, avec le toast
// de chaque résultat. Les règles d'affichage sont dans utils/screensView (pur, testé) ; le présentateur (components/card/ScreensView.vue) n'a ni état partagé ni toast.
import { useCardScreens } from "~/composables/card-detail/slices";
import type { CardDetail } from "~/data/types";
import { presentScreens, toggledReview } from "~/utils/screensView";

export function useScreensOrchestrator(detail: () => CardDetail) {
  const cd = useCardScreens(detail().task);
  const toast = useToast();
  const vm = computed(() => presentScreens({ visual: detail().visual, comments: cd.artComments.value, draftCount: cd.artDraftCount.value, reviews: cd.shotReview.value }));

  function regen(keyId: string) {
    const key = detail().visual?.keys.find((k) => k.id === keyId);
    if (!key) return;
    cd.regenShots(keyId);
    toast.add({ title: "Captures régénérées", description: `${key.name} est à jour avec la branche.`, color: "success", icon: "i-lucide-refresh-cw" });
  }
  function review(keyId: string, v: "ok" | "retry") {
    const ok = cd.setShotReview(keyId, toggledReview(cd.shotReview.value[keyId], v));
    if (ok === false) toast.add({ title: "Capture périmée", description: "Régénère les captures avant de valider.", color: "warning", icon: "i-lucide-triangle-alert" });
  }
  function sendAll() {
    const n = cd.artDraftCount.value;
    cd.sendArtComments();
    toast.add({ title: `${n} retour${n > 1 ? "s" : ""} renvoyé${n > 1 ? "s" : ""} à la session`, color: "success", icon: "i-lucide-send" });
  }
  return { vm, mode: cd.mode, regen, review, addNote: (target: string, text: string) => cd.addArtComment("screen", target, text), removeNote: cd.removeArtComment, sendAll };
}
