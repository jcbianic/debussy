<script setup lang="ts">
// The steps of a set of questions, drawn wherever a questionnaire is: the questions asked one by one (previous, next, « n / N »), then a recap.
// The Director composes a draft here: an option, a free text (« Autre… », which is an answer on its own: no option, its own field below it, the caret in it), or an option
// with its own note (folded until asked, below the option). The text of « Autre » and each option's note are three drafts that never share: choosing moves none. A click on an option ticks it and stays on the question (the bubble, `inline`, still moves on at once); the footer's button moves on (« Suivant », « Récapitulatif » on the last question or when the question was reached from the recap: it is named for where it leads). Nothing leaves before the recap: one `send` carries every answer, once all the questions have
// one, and the closing word (empty if none) with the files that go with the send (one list, the closing composer's). Once every question asked has an answer, it is read only (`doneLabel`); « Modifier mes réponses »
// reopens the steps, the only way to send again. `locked`: the questions are read and nothing is answered or sent (a box of a dag that waits for another). The drafts (`v-model:drafts`, those of one container, by question) and the wider contexts
// unfolded (`v-model:contexts`, keys of `deposit` and question) are the parent's to keep; a question with no draft starts from the answer it
// already has. Starting again from zero is the parent's choice, by `:key`. It sends no artifact: the parent adds it.
// The options are a list of radios, the advised one tagged « Conseillée » with its reason in its row (the look of a dag's box). Two optional looks, off by default:
// `column` lists the questions beside the card (numbered, ticked once answered, the current one marked; a click goes to it); `compact` words the way on (« ‹ Précédente », « Suivante · i/N › ») to fit one line; `inline` is the look of the conversation's bubble: no note field and no closing word (the thread's field writes the free text, « Autre… » emits `other` to ask for it).
import type { CardAnswerDraft as Draft } from "../../utils/cardDrafts";
import type { CardQuestion } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ questions: readonly CardQuestion[]; deposit: { id: number }; shortcut?: boolean; busy: boolean; sendLabel: string; doneLabel: string; locked?: boolean; column?: boolean; compact?: boolean; inline?: boolean }>();
const emit = defineEmits<{ send: [answers: { question: string; option: string; note: string }[], closing: string, files: File[]]; other: [question: CardQuestion] }>();
const every = computed(() => props.questions);

const drafts = defineModel<Record<string, Draft>>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const unfolded = (q: { id: string }) => contexts.value.has(cardContextKey(props.deposit, q));
const unfold = (q: { id: string }, open: boolean) => {
  const next = new Set(contexts.value);
  if (open) next.add(cardContextKey(props.deposit, q)); else next.delete(cardContextKey(props.deposit, q));
  contexts.value = next;
};
const step = ref(0);
const editing = ref(false);
const closing = ref("");
const closingFiles = ref<File[]>([]);   // the send's one list of files, carried by the closing word (ADR 0080)
// Set when a question is reached from the recap (« Modifier »): once it is answered, the Director goes back to the recap.
const fromRecap = ref(false);
// Finished: the questions say every one asked has an answer (never a draft's say).
const asked = computed(() => every.value.filter((q) => q.asked));
const finished = computed(() => asked.value.length > 0 && asked.value.every((q) => q.answer));
const readOnly = computed(() => finished.value && !editing.value);
// A question with no draft starts from the answer it already has (an answer with no option is a free text); the drafts are dropped to start again from the answers.
const clear = () => { drafts.value = {}; };
function restart() {
  step.value = 0;
  closing.value = "";
  closingFiles.value = [];
  fromRecap.value = false;
}
// The questions read again with other answers end the editing: what was sent is shown (a refusal changes none and keeps it).
const answersSeen = computed(() => JSON.stringify(every.value.map((q) => [q.id, q.answer?.option, q.answer?.note])));
watch(answersSeen, () => { if (finished.value) { editing.value = false; clear(); } });
function reopen() { clear(); restart(); editing.value = true; }
function cancel() { editing.value = false; clear(); restart(); }

const draftOf = (id: string): Draft => drafts.value[id] ?? cardDraftFrom(every.value.find((q) => q.id === id)?.answer);
const patch = (id: string, more: Partial<Draft>) => { drafts.value = { ...drafts.value, [id]: { ...draftOf(id), ...more } }; };
/** Moves on once a question is answered: the question after it, the recap after the last one, or back to the recap it came from. Read after the patch: an option may open a question that follows it. */
function advance() {
  step.value = fromRecap.value ? steps.value.length : Math.min(step.value + 1, steps.value.length);
  fromRecap.value = false;
}
const choose = (id: string, option: string) => { patch(id, { option, other: false }); if (props.inline) advance(); };
// The three places of a draft are never shared: « Autre » has its text (`free`), each option its note. Choosing moves none of them.
const typeFree = (id: string, free: string) => patch(id, { free });
const typeNote = (id: string, option: string, text: string) => patch(id, { notes: { ...draftOf(id).notes, [option]: text } });
// The notes opened and still empty are the component's alone (a folded note and an empty one are the same to the draft), keyed by question and option.
const opened = ref(new Set<string>());
const noteKey = (id: string, option: string) => `${id}\n${option}`;
const noteShown = (id: string, option: string) => opened.value.has(noteKey(id, option)) || !!draftOf(id).notes[option]?.trim();
/** The field of a question's draft, to put the caret in once it is drawn. */
const fields = ref(new Map<string, { focus: () => void }>());
const aim = (key: string) => nextTick(() => fields.value.get(key)?.focus());
const bind = (key: string) => (el: unknown) => { if (el) fields.value.set(key, el as { focus: () => void }); else fields.value.delete(key); };
function addNote(id: string, option: string) { opened.value = new Set(opened.value).add(noteKey(id, option)); aim(noteKey(id, option)); }
function removeNote(id: string, option: string) {
  const next = new Set(opened.value); next.delete(noteKey(id, option)); opened.value = next;
  const { [option]: _gone, ...notes } = draftOf(id).notes;
  patch(id, { notes });
}
/** « Autre… »: inline, the field below the thread writes the text (`other`); elsewhere its own field opens below it, with the caret. */
const pickOther = (q: CardQuestion, e?: Event) => { if (props.inline) { e?.preventDefault(); emit("other", q); } else { patch(q.id, { other: true }); aim(`free\n${q.id}`); } };
const edit = (i: number) => { fromRecap.value = true; step.value = i; };
const state = (id: string) => cardDraftState(draftOf(id));
const stateLabel = (id: string) => (state(id) === "done" ? t("card.steps.stateDone") : state(id) === "todo" ? t("card.steps.stateTodo") : t("card.steps.unanswered"));
const answered = (id: string) => state(id) === "done";
// The questions asked by the draft: one that follows an option (`after`) is there only when that question is asked and the draft chose it
// (a free « Autre… » chooses none). Progress, recap and send read these alone.
const steps = computed(() => {
  const shown = new Set<string>();
  for (const q of every.value) {
    const d = q.after ? draftOf(q.after.question) : null;
    if (!q.after || (shown.has(q.after.question) && !d!.other && d!.option === q.after.option)) shown.add(q.id);
  }
  return every.value.filter((q) => shown.has(q.id));
});
const complete = computed(() => steps.value.length > 0 && steps.value.every((q) => answered(q.id)));
const recap = computed(() => step.value >= steps.value.length);
const shown = computed(() => steps.value[step.value]);
const shownAnswer = (id: string) => {
  const q = steps.value.find((x) => x.id === id);
  const d = draftOf(id);
  if (state(id) === "todo") return t("card.steps.otherPending");
  const { option, note } = cardDraftSent(d);
  const label = d.other ? t("card.steps.otherShort") : (q?.options.find((o) => o.id === option)?.label ?? "");
  return [label, note && (d.other ? `« ${note} »` : `(${note})`)].filter(Boolean).join(" ");
};
const nextLabel = computed(() => {
  const compact = props.compact;
  const last = step.value === steps.value.length - 1 || fromRecap.value;
  return compact ? (last ? t("card.steps.reviewCompact") : t("card.steps.nextCompact", { n: step.value + 2, of: steps.value.length })) : last ? t("card.steps.recap") : t("card.steps.next");
});
const goto = (i: number) => { fromRecap.value = false; step.value = i; };
function send() {
  if (!complete.value) return;
  emit("send", steps.value.map((q) => ({ question: q.id, ...cardDraftSent(draftOf(q.id)) })), closing.value.trim(), closingFiles.value);
  emitConsoleEvent({ type: "compose", surface: "answers", outcome: "sent", files: closingFiles.value.length });   // the button sends what the fields of every step hold: no Composer says it (ADR 0086 D11)
}
</script>

<template>
  <template v-if="readOnly">
    <BaseNotice tone="info" icon="i-lucide-circle-check" data-test="card-done">{{ t("card.steps.done", { label: doneLabel, n: asked.length }) }}</BaseNotice>
    <CardQuestionAnswered v-for="q in asked" :key="q.id" :question="q" :shortcut="shortcut" :open="unfolded(q)" @update:open="(o) => unfold(q, o)" />
    <div class="card-steps">
      <UButton size="sm" color="neutral" variant="outline" :label="t('card.steps.edit')" data-test="card-edit" @click="reopen" />
    </div>
  </template>
  <div v-else class="card-stepper" :data-column="column || undefined">
    <ol v-if="column" class="card-stepcol" :aria-label="t('card.steps.list')" data-test="card-steps-col">
      <li v-for="(q, i) in steps" :key="q.id">
        <button type="button" :aria-current="i === step ? 'step' : undefined" :data-done="answered(q.id) || undefined" @click="goto(i)">
          <span class="card-stepcol__n">{{ answered(q.id) ? "✓" : i + 1 }}</span><span>{{ q.text }}</span><span v-if="state(q.id) !== 'none'" class="card-stepcol__a">{{ shownAnswer(q.id) }}</span>
        </button>
      </li>
      <li><button type="button" class="card-stepcol__send" :aria-current="recap ? 'step' : undefined" @click="goto(steps.length)"><span class="card-stepcol__n">→</span><span>{{ t("card.steps.review") }}</span></button></li>
    </ol>
    <div class="card-stepper__main">
    <p class="card-questions__progress" data-test="card-progress">{{ recap ? t("card.steps.recap") : t("card.steps.progress", { n: step + 1, of: steps.length }) }}</p>
    <article v-if="shown" :key="shown.id" class="card-question" :data-open="!answered(shown.id) || undefined" :data-test="`card-question-${shown.id}`">
      <CardQuestionHead :question="shown" :shortcut="shortcut" :open="unfolded(shown)" @update:open="(o) => unfold(shown!, o)" />
      <fieldset class="card-opts" :aria-label="shown.text">
        <legend class="card-question__state" :data-state="state(shown.id)" :data-test="`card-state-${shown.id}`">{{ stateLabel(shown.id) }}</legend>
        <template v-for="o in shown.options" :key="o.id">
          <label class="card-opt" :data-chosen="(!draftOf(shown.id).other && draftOf(shown.id).option === o.id) || undefined">
            <input type="radio" :name="`opt-${shown.id}`" :checked="!draftOf(shown.id).other && draftOf(shown.id).option === o.id" :disabled="locked" :data-test="`card-answer-${shown.id}-${o.id}`" @click="choose(shown.id, o.id)">
            <span>{{ o.label }}</span><em v-if="o.id === shown.recommend" class="card-opt__rec">{{ t("card.steps.advised") }}</em>
            <small v-if="o.id === shown.recommend && shown.why" class="card-opt__why">{{ shown.why }}</small>
          </label>
          <div v-if="!inline && !draftOf(shown.id).other && draftOf(shown.id).option === o.id && (noteShown(shown.id, o.id) || !locked)" class="card-opt__under">
            <div v-if="noteShown(shown.id, o.id)" class="card-opt__note">
              <BaseComposer :ref="bind(noteKey(shown.id, o.id))" surface="answers" mode="form" :model-value="draftOf(shown.id).notes[o.id] ?? ''"
                :placeholder="t('card.steps.notePlaceholder')" :disabled="locked" :data-test="`card-answer-note-${shown.id}-${o.id}`"
                @update:model-value="(v: string) => typeNote(shown!.id, o.id, v)"
              />
              <UButton v-if="!locked" size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="t('card.steps.noteRemove')" :title="t('card.steps.noteRemove')" :data-test="`card-answer-rmnote-${shown.id}-${o.id}`" @click="removeNote(shown.id, o.id)" />
            </div>
            <UButton v-else size="xs" color="neutral" variant="link" icon="i-lucide-plus" :label="t('card.steps.addNote')" :data-test="`card-answer-addnote-${shown.id}-${o.id}`" @click="addNote(shown.id, o.id)" />
          </div>
        </template>
        <label class="card-opt" :data-chosen="draftOf(shown.id).other || undefined">
          <input type="radio" :name="`opt-${shown.id}`" :checked="draftOf(shown.id).other" :disabled="locked" :data-test="`card-answer-other-${shown.id}`" @click="pickOther(shown, $event)">
          <span>{{ t("card.steps.other") }}</span>
        </label>
        <div v-if="!inline && draftOf(shown.id).other && !locked" class="card-opt__under">
          <BaseComposer :ref="bind(`free\n${shown.id}`)" surface="answers" mode="form" :model-value="draftOf(shown.id).free"
            :placeholder="t('card.steps.otherPlaceholder')" :aria-describedby="`other-hint-${shown.id}`" :data-test="`card-answer-free-${shown.id}`"
            @update:model-value="(v: string) => typeFree(shown!.id, v)" @submit="answered(shown!.id) && advance()"
          />
          <p :id="`other-hint-${shown.id}`" class="card-opt__hint" :data-state="state(shown.id)" :data-test="`card-other-hint-${shown.id}`">{{ state(shown.id) === "done" ? t("card.steps.otherDone") : t("card.steps.otherTodo") }}</p>
        </div>
      </fieldset>
      <p v-if="inline && draftOf(shown.id).other && draftOf(shown.id).free" class="card-question__why" data-test="card-other-note">« {{ draftOf(shown.id).free }} »</p>
    </article>
    <article v-else class="card-question" data-test="card-recap">
      <h3>{{ t("card.steps.yours") }}</h3>
      <ol class="card-recap">
        <li v-for="(q, i) in steps" :key="q.id" :data-open="!answered(q.id) || undefined" :data-test="`card-recap-${q.id}`">
          <b>{{ q.text }}</b>
          <span>{{ state(q.id) !== "none" ? shownAnswer(q.id) : t("card.steps.unanswered") }}</span>
          <UButton size="xs" color="neutral" variant="ghost" :label="t('card.steps.modify')" @click="edit(i)" />
        </li>
      </ol>
      <BaseComposer v-if="!locked && !inline" v-model="closing" v-model:files="closingFiles" surface="answers" mode="form" :placeholder="t('card.steps.closing')" data-test="card-closing" @submit="!busy && send()" />
    </article>
    <div class="card-steps">
      <UButton size="sm" color="neutral" variant="outline" 
        :label="compact ? t('card.steps.previousCompact') : t('card.steps.previous')" :disabled="step === 0" data-test="card-prev" @click="step--" />
      <UButton v-if="!recap" size="sm" color="neutral" variant="outline" :label="nextLabel" data-test="card-next" @click="advance" />
      <UButton v-else-if="!locked" size="sm" color="primary" :label="sendLabel" :disabled="!complete" :loading="busy" data-test="card-send" @click="send" />
      <UButton v-if="editing" size="sm" color="neutral" variant="ghost" :label="t('card.cancel')" data-test="card-cancel" @click="cancel" />
    </div>
    </div>
  </div>
</template>
