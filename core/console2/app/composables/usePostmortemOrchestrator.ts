// L'orchestrateur de l'onglet Post-mortem (ADR 0005, 0007) : lit le post-mortem du cœur (jamais simulé), tient le brouillon du formulaire, l'enregistre et dit le résultat par un toast.
// Le déterministe vient du cœur (effet attendu du cadrage, délai contre cible, coût) ; l'issue et le constaté ne viennent que de l'humain. Les règles d'affichage sont
// dans utils/postmortemView (pur, testé) ; le présentateur (components/card/PostmortemView.vue) n'a ni passerelle ni toast.
import { useCardPostmortem } from "~/composables/card-detail/slices";
import type { Card, CardDetail } from "~/data/types";
import { draftOf, type PostmortemDraft } from "~/utils/postmortem";
import { postmortemSavedNote, presentPostmortem } from "~/utils/postmortemView";

export function usePostmortemOrchestrator(card: () => Card, detail: () => CardDetail) {
  const cd = useCardPostmortem(card().task);
  const toast = useToast();
  const gateway = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
  const core = computed(() => (cd.mode.value.postmortemFromCore ? cd.detail.value.core?.postmortem ?? detail().core?.postmortem : undefined));
  const draft = ref<PostmortemDraft>(draftOf(core.value));
  const editing = ref(false);
  const problem = ref<string | null>(null);
  const sending = computed(() => cd.isSending("postmortem"));

  const vm = computed(() => presentPostmortem({
    pm: detail().postmortem, core: core.value, canWrite: gateway.can("postmortem"), canEdit: cd.can.value.postmortem, editing: editing.value, sending: sending.value, problem: problem.value,
  }));
  watch(() => card().task, () => { draft.value = draftOf(core.value); editing.value = false; problem.value = null; });

  const edit = () => { draft.value = draftOf(core.value); problem.value = null; editing.value = true; };
  const cancel = () => { editing.value = false; problem.value = null; };
  async function submit() {
    problem.value = null;
    const wrote = draft.value.followups.filter((f) => f.title.trim()).length;
    const r = await cd.recordPostmortem(draft.value);
    if (!r.ok) { problem.value = r.message; return; }
    editing.value = false;
    toast.add({ title: "Post-mortem enregistré", description: postmortemSavedNote(wrote), icon: "i-lucide-clipboard-check", color: "success" });
  }
  return { vm, draft, edit, cancel, submit };
}
