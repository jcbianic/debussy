// L'orchestrateur de l'onglet Questions : le seul endroit qui lit la fiche (`useCardDetail`), envoie les réponses, dit le résultat par un toast et écoute le clavier.
// Il donne au présentateur (components/card/QuestionsView.vue) un `vm` (utils/questionsView, pur) et des gestes ; le présentateur ne sait rien d'autre.
import { useCardQuestions } from "~/composables/card-detail/slices";
import type { Card, CardDetail, QuestionOption } from "~/data/types";
import { nextUndrafted, optionForKey, presentQuestions } from "~/utils/questionsView";

export type QuestionsOrchestrator = ReturnType<typeof useQuestionsOrchestrator>;

export function useQuestionsOrchestrator(card: () => Card, fallback: () => CardDetail) {
  const cd = useCardQuestions(card().task);
  const toast = useToast();

  const pos = ref(0);
  const free = ref("");
  const ask = ref("");
  const err = ref("");

  // L'état vivant vient du composable (tours, réponses) ; le détail passé en paramètre sert de repli.
  const vm = computed(() => presentQuestions({
    questions: cd.detail.value.questions.length ? cd.detail.value.questions : fallback().questions,
    pos: pos.value,
    drafts: cd.answerDrafts.value,
    mode: cd.mode.value,
    orchestrated: !!card().orchestrated,
    canAnswers: cd.can.value.answers,
    canClarify: cd.can.value.clarify,
    closed: cd.closed.value,
    framing: card().framing,
    cardSinceMin: card().sinceMin,
    sending: cd.isSending,
  }));

  const fail = (title: string, message: string) => {
    err.value = message;
    toast.add({ title, description: message, color: "error", icon: "i-lucide-circle-alert" });
  };
  const sent = (title: string, description?: string) => toast.add({ title, description, color: "success", icon: "i-lucide-send", duration: 5000 });

  // Changer de question remet les champs à zéro.
  watch(() => vm.value.current?.q.id, () => { free.value = ""; ask.value = ""; err.value = ""; });
  watch(() => vm.value.pos, (p) => { if (p !== pos.value) pos.value = p; });

  const go = (delta: number) => { pos.value = Math.max(0, vm.value.pos + delta); };

  function afterDraft() {
    const next = nextUndrafted(vm.value.open.map((x) => x.id), vm.value.pos, new Set(vm.value.pending.map((r) => r.question)));
    if (next !== undefined) pos.value = next;
  }

  async function pick(o: QuestionOption) {
    const c = vm.value.current;
    if (!c || vm.value.busy) return;
    err.value = "";
    if (vm.value.batch) {
      // Reprendre l'option déjà choisie retire le brouillon.
      if (c.draft?.optionId === o.id) cd.setAnswerDraft(c.q.id, {});
      else { cd.setAnswerDraft(c.q.id, { optionId: o.id }); afterDraft(); }
      return;
    }
    const r = await cd.answer(c.q.id, { optionId: o.id });
    if (!r.ok) return fail("Réponse non prise en compte", r.message);
    sent(cd.mode.value.namesSessions ? `Réponse envoyée à ${c.q.from}` : "Réponse enregistrée", cd.mode.value.answerReframes ? `${o.label} · AIOps recadre la carte avec elle` : o.label);
  }

  async function sendFree() {
    const t = free.value.trim();
    const c = vm.value.current;
    if (!t || !c || vm.value.busy) return;
    err.value = "";
    if (vm.value.batch) { cd.setAnswerDraft(c.q.id, { text: t }); free.value = ""; afterDraft(); return; }
    const r = await cd.answer(c.q.id, { text: t });
    if (!r.ok) return fail("Réponse non prise en compte", r.message);
    free.value = "";
    sent(cd.mode.value.namesSessions ? `Réponse envoyée à ${c.q.from}` : "Réponse enregistrée", t);
  }

  async function sendBatch() {
    const rows = vm.value.pending;
    if (!rows.length || vm.value.sendingBatch) return;
    err.value = "";
    const r = await cd.sendAnswers(rows);
    if (!r.ok) return fail("Réponses non prises en compte", r.message);
    cd.clearAnswerDrafts();
    sent(rows.length === 1 ? "1 réponse envoyée à l'orchestrateur" : `${rows.length} réponses envoyées à l'orchestrateur`);
  }

  async function sendAsk() {
    const t = ask.value.trim();
    const c = vm.value.current;
    if (!t || !c || (c.waiting && !c.stalled)) return;
    err.value = "";
    const r = await cd.askClarification(c.q.id, t);
    if (!r.ok) return fail("Précision non envoyée", r.message);
    ask.value = "";
  }

  const dropDraft = () => { const c = vm.value.current; if (c) cd.setAnswerDraft(c.q.id, {}); };

  // Touches 1-9 : la réponse de ce rang, hors d'un champ de saisie.
  function onKey(e: KeyboardEvent) {
    if (!/^[1-9]$/.test(e.key) || e.metaKey || e.ctrlKey || e.altKey) return;
    if ((e.target as HTMLElement).closest("input, textarea, [contenteditable]")) return;
    const o = optionForKey(vm.value, Number(e.key));
    if (o) { e.preventDefault(); pick(o); }
  }
  onMounted(() => window.addEventListener("keydown", onKey));
  onBeforeUnmount(() => window.removeEventListener("keydown", onKey));

  return { vm, free, ask, err, go, pick, sendFree, sendBatch, sendAsk, dropDraft };
}
