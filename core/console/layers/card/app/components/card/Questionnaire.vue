<script setup lang="ts">
// A questionnaire on a card: the questions of its newest deposit, asked one by one (previous, next, « n / N »), then a recap. The
// Director composes a draft here: an option, a free text (« Autre… », which is an answer on its own: no option, a note), or an option
// with a note. A click on an option moves on to the next question (the last one opens the recap); a text typed with no option chosen
// chooses « Autre… », and « Valider » moves on. Nothing leaves before the recap: one send (`answer`) carries every answer, once all the
// questions have one, and an optional closing word for the orchestrator. Older
// deposits stay below, as they were answered. An answer is told to the orchestrator and moves nothing.
import type { CardAnswers, CardShelf } from "../../utils/cards";

type Draft = { option: string; other: boolean; note: string };

const props = defineProps<{ shelf: CardShelf; busy: boolean; failure: string }>();
const emit = defineEmits<{ answer: [a: CardAnswers] }>();
const deposits = computed(() => [...props.shelf.versions].reverse().flatMap((v) => [...v.deposits].reverse()));
const current = computed(() => deposits.value[0]);
const past = computed(() => deposits.value.slice(1));
const every = computed(() => current.value?.questions ?? []);

const drafts = ref<Record<string, Draft>>({});
const step = ref(0);
const closing = ref("");
// Set when a question is reached from the recap (« Modifier »): once it is answered, the Director goes back to the recap.
const fromRecap = ref(false);
// A new deposit starts a new draft, from the answers it already has (an answer with no option is a free text).
watch(() => current.value?.id, () => {
  drafts.value = Object.fromEntries(every.value.map((q) => [q.id, { option: q.answer?.option ?? "", other: !!q.answer && !q.answer.option, note: q.answer?.note ?? "" }]));
  step.value = 0;
  closing.value = "";
  fromRecap.value = false;
}, { immediate: true });

const draftOf = (id: string): Draft => drafts.value[id] ?? { option: "", other: false, note: "" };
const patch = (id: string, more: Partial<Draft>) => { drafts.value = { ...drafts.value, [id]: { ...draftOf(id), ...more } }; };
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
const asked = computed(() => questions.value[step.value]);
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
    <section v-else class="card-questions">
      <p class="card-questions__head">{{ current.name }} · {{ shortTime(current.at) }} · {{ current.actor_name }}</p>
      <p class="card-questions__progress" data-test="card-progress">{{ recap ? "Récapitulatif" : `Question ${step + 1} / ${questions.length}` }}</p>
      <article v-if="asked" :key="asked.id" class="card-question" :data-open="!answered(asked.id) || undefined" :data-test="`card-question-${asked.id}`">
        <h3>{{ asked.text }}</h3>
        <p v-if="asked.context" class="card-question__context">{{ asked.context }}</p>
        <div class="card-options">
          <UButton
            v-for="o in asked.options" :key="o.id" size="sm" :color="!draftOf(asked.id).other && draftOf(asked.id).option === o.id ? 'primary' : 'neutral'" :variant="!draftOf(asked.id).other && draftOf(asked.id).option === o.id ? 'solid' : 'outline'"
            :label="o.id === asked.recommend ? `${o.label} (conseillée)` : o.label" :data-test="`card-answer-${asked.id}-${o.id}`" @click="choose(asked.id, o.id)"
          />
          <UButton
            size="sm" :color="draftOf(asked.id).other ? 'primary' : 'neutral'" :variant="draftOf(asked.id).other ? 'solid' : 'outline'" label="Autre…"
            :data-test="`card-answer-other-${asked.id}`" @click="patch(asked.id, { other: true, option: '' })"
          />
        </div>
        <p v-if="asked.recommend && asked.why" class="card-question__why">Conseillée : {{ asked.why }}</p>
        <UTextarea
          :model-value="draftOf(asked.id).note" class="field-wide" :rows="draftOf(asked.id).other ? 3 : 1"
          :placeholder="draftOf(asked.id).other ? 'Votre réponse' : 'Une note, pour l\'orchestrateur (facultative)'" :data-test="`card-answer-note-${asked.id}`"
          @update:model-value="(v: string) => type(asked!.id, v)"
        />
        <UButton v-if="draftOf(asked.id).other" size="sm" color="primary" label="Valider" :disabled="!answered(asked.id)" :data-test="`card-answer-validate-${asked.id}`" @click="advance" />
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
      </div>
    </section>
    <section v-for="d in past" :key="d.id" class="card-questions" :data-test="`card-past-${d.id}`">
      <p class="card-questions__head">{{ d.name }} · {{ shortTime(d.at) }} · {{ d.actor_name }}</p>
      <article v-for="q in d.questions" :key="q.id" class="card-question">
        <h3>{{ q.text }}</h3>
        <p v-if="q.answer" class="card-question__answer">
          <UIcon name="i-lucide-message-circle-reply" />
          <span><b>{{ q.answer.actor_name }}</b> a répondu<template v-if="q.answer.label"> : {{ q.answer.label }}</template></span>
        </p>
        <blockquote v-if="q.answer?.note" class="card-line__note">{{ q.answer.note }}</blockquote>
      </article>
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </div>
</template>
