// L'orchestrateur de l'onglet Tests : lit le détail passé en paramètre et les capacités du cœur, relance un run en démo. Les règles d'affichage sont dans
// utils/testsView (pur, testé) ; le présentateur (components/card/TestsView.vue) n'a ni passerelle ni capacités.
import { useCardRuns } from "~/composables/card-detail/slices";
import type { CardDetail } from "~/data/types";
import { presentTests } from "~/utils/testsView";

export function useTestsOrchestrator(detail: () => CardDetail) {
  const runs = useCardRuns(detail().task);
  const { has } = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
  // Détail réel du cœur : un résumé par itération de build (pas de commit, de fichier ni de trace), sans relance possible.
  const real = computed(() => !!detail().core);
  const vm = computed(() => presentTests({
    runs: detail().runs ?? [], captures: detail().evidence?.captures ?? [], real: real.value, summaryOnly: !has("card-runs"),
  }));
  return { vm, real, rerun: (id: string) => runs.rerun(id) };
}
