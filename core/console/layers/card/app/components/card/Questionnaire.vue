<script setup lang="ts">
// A questionnaire on a card: the questions of its newest deposit, asked one by one (previous, next, « n / N »), then a recap. The
// Director composes a draft here: an option, a free text (« Autre… », which is an answer on its own: no option, a note), or an option
// with a note. A click on an option moves on to the next question (the last one opens the recap); a text typed with no option chosen
// chooses « Autre… », and « Valider » moves on. Nothing leaves before the recap: one send (`answer`) carries every answer, once all the
// questions have one, and an optional closing word for the orchestrator. Older deposits stay below, as they were answered. An answer is
// told to the orchestrator and moves nothing. Once every question asked has an answer on the card, it is read only (« Questionnaire
// terminé »); « Modifier mes réponses » reopens the steps, the only way to send again. The drafts are the page's to keep (`v-model:drafts`, by
// deposit: the card's tab and the artifact's page draw the same ones); a question with no draft starts from the answer the deposit already has.
// A question is its head (`CardQuestionHead`: title, description, folded wider context), then its options; the recap keeps the title alone. The wider
// contexts unfolded are the page's too (`v-model:contexts`, keys of deposit and question: nothing is kept past the visit); only the questions of the
// current deposit name the key that unfolds them all.
import type { CardAnswerDraft as Draft, CardAnswerDrafts, CardAnswers, CardShelf } from "../../utils/cards";
const { shortTime } = useFormat();

const props = defineProps<{ shelf: CardShelf; busy: boolean; failure: string }>();
const emit = defineEmits<{ answer: [a: CardAnswers] }>();
const deposits = computed(() => [...props.shelf.versions].reverse().flatMap((v) => [...v.deposits].reverse()));
const current = computed(() => deposits.value[0]);
const past = computed(() => deposits.value.slice(1));
const every = computed(() => current.value?.questions ?? []);

const kept = defineModel<CardAnswerDrafts>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const unfolded = (deposit: { id: number }, q: { id: string }) => contexts.value.has(cardContextKey(deposit, q));
const unfold = (deposit: { id: number }, q: { id: string }, open: boolean) => {
  const next = new Set(contexts.value);
  if (open) next.add(cardContextKey(deposit, q)); else next.delete(cardContextKey(deposit, q));
  contexts.value = next;
};
const drafts = computed(() => kept.value[String(current.value?.id)] ?? {});
const step = ref(0);
const editing = ref(false);
const closing = ref("");
// Set when a question is reached from the recap (« Modifier »): once it is answered, the Director goes back to the recap.
const fromRecap = ref(false);
// Finished: the card says every question asked has an answer (never a draft's say).
const asked = computed(() => every.value.filter((q) => q.asked));
const finished = computed(() => asked.value.length > 0 && asked.value.every((q) => q.answer));
const readOnly = computed(() => finished.value && !editing.value);
// A question with no draft starts from the answer the deposit already has (an answer with no option is a free text); the drafts of a deposit are dropped to start again from its answers.
function clear() {
  const { [String(current.value?.id)]: _dropped, ...rest } = kept.value;
  kept.value = rest;
}
function restart() {
  step.value = 0;
  closing.value = "";
  fromRecap.value = false;
}
// A new deposit starts a new draft, read only if it is finished.
watch(() => current.value?.id, () => { editing.value = false; restart(); }, { immediate: true });
// The card read again with other answers ends the editing: what was sent is shown (a refusal changes none and keeps it).
const answersSeen = computed(() => JSON.stringify(every.value.map((q) => [q.id, q.answer?.option, q.answer?.note])));
watch(answersSeen, () => { if (finished.value) { editing.value = false; clear(); } });
function reopen() { clear(); restart(); editing.value = true; }
function cancel() { editing.value = false; clear(); restart(); }

const draftOf = (id: string): Draft => {
  const answer = every.value.find((q) => q.id === id)?.answer;
  return drafts.value[id] ?? { option: answer?.option ?? "", other: !!answer && !answer.option, note: answer?.note ?? "" };
};
const patch = (id: string, more: Partial<Draft>) => { kept.value = { ...kept.value, [String(current.value?.id)]: { ...drafts.value, [id]: { ...draftOf(id), ...more } } }; };
/** Moves on once a question is answered: the question after it, the recap after the last one, or back to the recap it came from. Read after the patch: an option may open a question that follows it. */
function advance() {
  step.value = fromRecap.value ? questions.value.length : Math.min(step.value + 1, questions.value.length);
  fromRecap.value = false;
}
const choose = (id: string, option: string) => { patch(id, { option, other: false }); advance(); };
/** A text typed with no option chosen (or after « Autre… ») is the free answer; after an option, it stays that option's note. */
const type = (id: string, note: string) => {
  const d = draftOf(id);
  patch(id, d.option && !d.other ? { note } : { note, other: true, option: "" });
};
const edit = (i: number) => { fromRecap.value = true; step.value = i; };
const answered = (id: string) => { const d = draftOf(id); return d.other ? !!d.note.trim() : !!d.option; };
// The questions asked by the draft: one that follows an option (`after`) is there only when that question is asked and the draft chose it
// (a free « Autre… » chooses none). Progress, recap and send read these alone.
const questions = computed(() => {
  const shown = new Set<string>();
  for (const q of every.value) {
    const d = q.after ? draftOf(q.after.question) : null;
    if (!q.after || (shown.has(q.after.question) && !d!.other && d!.option === q.after.option)) shown.add(q.id);
  }
  return every.value.filter((q) => shown.has(q.id));
});
const complete = computed(() => questions.value.length > 0 && questions.value.every((q) => answered(q.id)));
const recap = computed(() => step.value >= questions.value.length);
const shown = computed(() => questions.value[step.value]);
const shownAnswer = (id: string) => {
  const q = questions.value.find((x) => x.id === id);
  const d = draftOf(id);
  const label = d.other ? "Autre" : (q?.options.find((o) => o.id === d.option)?.label ?? "");
  return [label, d.note.trim() && (d.other ? `« ${d.note.trim()} »` : `(${d.note.trim()})`)].filter(Boolean).join(" ");
};
function send() {
  if (!current.value || !complete.value) return;
  const artifact = current.value.id;
  const answers = questions.value.map((q) => { const d = draftOf(q.id); return { artifact, question: q.id, option: d.other ? "" : d.option, note: d.note.trim() }; });
  emit("answer", closing.value.trim() ? { answers, closing: closing.value.trim() } : { answers });
}
</script>

<template>
  <div class="card-questionnaire" data-test="card-questionnaire">
    <BaseEmpty v-if="!current">Aucune question n'est posée.</BaseEmpty>
    <section v-else-if="readOnly" class="card-questions">
      <p class="card-questions__head">{{ current.name }} · {{ shortTime(current.at) }} · {{ current.actor_name }}</p>
      <BaseNotice tone="info" icon="i-lucide-circle-check" data-test="card-done">Questionnaire terminé · {{ asked.length }} {{ asked.length > 1 ? "réponses" : "réponse" }}</BaseNotice>
      <CardQuestionAnswered v-for="q in asked" :key="q.id" :question="q" shortcut :open="unfolded(current, q)" @update:open="(o) => unfold(current!, q, o)" />
      <div class="card-steps">
        <UButton size="sm" color="neutral" variant="outline" label="Modifier mes réponses" data-test="card-edit" @click="reopen" />
      </div>
    </section>
    <section v-else class="card-questions">
      <p class="card-questions__head">{{ current.name }} · {{ shortTime(current.at) }} · {{ current.actor_name }}</p>
      <p class="card-questions__progress" data-test="card-progress">{{ recap ? "Récapitulatif" : `Question ${step + 1} / ${questions.length}` }}</p>
      <article v-if="shown" :key="shown.id" class="card-question" :data-open="!answered(shown.id) || undefined" :data-test="`card-question-${shown.id}`">
        <CardQuestionHead :question="shown" shortcut :open="unfolded(current, shown)" @update:open="(o) => unfold(current!, shown!, o)" />
        <div class="card-options">
          <UButton
            v-for="o in shown.options" :key="o.id" size="sm" :color="!draftOf(shown.id).other && draftOf(shown.id).option === o.id ? 'primary' : 'neutral'" :variant="!draftOf(shown.id).other && draftOf(shown.id).option === o.id ? 'solid' : 'outline'"
            :label="o.id === shown.recommend ? `${o.label} (conseillée)` : o.label" :data-test="`card-answer-${shown.id}-${o.id}`" @click="choose(shown.id, o.id)"
          />
          <UButton
            size="sm" :color="draftOf(shown.id).other ? 'primary' : 'neutral'" :variant="draftOf(shown.id).other ? 'solid' : 'outline'" label="Autre…"
            :data-test="`card-answer-other-${shown.id}`" @click="patch(shown.id, { other: true, option: '' })"
          />
        </div>
        <p v-if="shown.recommend && shown.why" class="card-question__why">Conseillée : {{ shown.why }}</p>
        <UTextarea
          :model-value="draftOf(shown.id).note" class="field-wide" :rows="draftOf(shown.id).other ? 3 : 1"
          :placeholder="draftOf(shown.id).other ? 'Votre réponse' : 'Une note, pour l\'orchestrateur (facultative)'" :data-test="`card-answer-note-${shown.id}`"
          @update:model-value="(v: string) => type(shown!.id, v)"
        />
        <UButton v-if="draftOf(shown.id).other" size="sm" color="primary" label="Valider" :disabled="!answered(shown.id)" :data-test="`card-answer-validate-${shown.id}`" @click="advance" />
      </article>
      <article v-else class="card-question" data-test="card-recap">
        <h3>Vos réponses</h3>
        <ol class="card-recap">
          <li v-for="(q, i) in questions" :key="q.id" :data-open="!answered(q.id) || undefined" :data-test="`card-recap-${q.id}`">
            <b>{{ q.text }}</b>
            <span>{{ answered(q.id) ? shownAnswer(q.id) : "Sans réponse" }}</span>
            <UButton size="xs" color="neutral" variant="ghost" label="Modifier" @click="edit(i)" />
          </li>
        </ol>
        <UTextarea v-model="closing" class="field-wide" :rows="2" placeholder="Un mot de clôture, pour l'orchestrateur (facultatif)" data-test="card-closing" />
      </article>
      <div class="card-steps">
        <UButton size="sm" color="neutral" variant="outline" label="Précédent" :disabled="step === 0" data-test="card-prev" @click="step--" />
        <UButton v-if="!recap" size="sm" color="neutral" variant="outline" :label="step === questions.length - 1 ? 'Récapitulatif' : 'Suivant'" data-test="card-next" @click="step++" />
        <UButton v-else size="sm" color="primary" label="Envoyer les réponses" :disabled="!complete" :loading="busy" data-test="card-send" @click="send" />
        <UButton v-if="editing" size="sm" color="neutral" variant="ghost" label="Annuler" data-test="card-cancel" @click="cancel" />
      </div>
    </section>
    <section v-for="d in past" :key="d.id" class="card-questions" :data-test="`card-past-${d.id}`">
      <p class="card-questions__head">{{ d.name }} · {{ shortTime(d.at) }} · {{ d.actor_name }}</p>
      <CardQuestionAnswered v-for="q in d.questions" :key="q.id" :question="q" :open="unfolded(d, q)" @update:open="(o) => unfold(d, q, o)" />
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </div>
</template>
