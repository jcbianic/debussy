<script setup lang="ts">
// A questionnaire on a card: the questions of its newest deposit, drawn by `CardQuestionSteps` (one by one, a recap, one send, read only once
// answered: see there), under the deposit's name, time and actor. This page keeps what is the questionnaire's: the current deposit, the older
// ones below, as they were answered, the refusal, and the `artifact` added to each answer at the send; an answer is told to the handler and
// moves nothing. The steps are mounted with the deposit's id as `:key`: a new deposit shows the answers that stand on it
// (an unchanged question keeps its answer). The drafts are the page's to keep
// (`v-model:drafts`, by deposit: the card's tab and the artifact's page draw the same ones); a question with no draft starts from the answer
// the deposit already has. The wider contexts unfolded are the page's too (`v-model:contexts`, keys of deposit and question: nothing is kept
// past the visit); only the questions of the current deposit name the key that unfolds them all.
import type { CardAnswerDraft as Draft, CardAnswerDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardShelf } from "../../utils/cards";
const { t } = useI18n();
const { shortTime } = useFormat();

const props = defineProps<{ shelf: CardShelf; busy: boolean; failure: string }>();
const emit = defineEmits<{ answer: [a: CardAnswers] }>();
const deposits = computed(() => [...props.shelf.versions].reverse().flatMap((v) => [...v.deposits].reverse()));
const current = computed(() => deposits.value[0]);
const past = computed(() => deposits.value.slice(1));

const kept = defineModel<CardAnswerDrafts>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const unfolded = (deposit: { id: number }, q: { id: string }) => contexts.value.has(cardContextKey(deposit, q));
const unfold = (deposit: { id: number }, q: { id: string }, open: boolean) => {
  const next = new Set(contexts.value);
  if (open) next.add(cardContextKey(deposit, q)); else next.delete(cardContextKey(deposit, q));
  contexts.value = next;
};
/** The drafts of the current deposit alone; none left drops its key. */
const drafts = (): Record<string, Draft> => kept.value[String(current.value?.id)] ?? {};
const keep = (d: Record<string, Draft>) => {
  const { [String(current.value?.id)]: _dropped, ...rest } = kept.value;
  kept.value = Object.keys(d).length ? { ...rest, [String(current.value?.id)]: d } : rest;
};
function send(answers: { question: string; option: string; note: string }[], closing: string, files: File[]) {
  const artifact = current.value!.id;
  const all = answers.map((a) => ({ artifact, ...a }));
  emit("answer", { answers: all, ...(closing ? { closing } : {}), ...(files.length ? { files } : {}) });
}
</script>

<template>
  <div class="card-questionnaire" data-test="card-questionnaire">
    <BaseEmpty v-if="!current">{{ t("card.questionnaire.none") }}</BaseEmpty>
    <section v-else class="card-questions">
      <p class="card-questions__head">{{ current.name }} · {{ shortTime(current.at) }} · {{ current.actor_name }}</p>
      <CardQuestionSteps
        :key="current.id" :questions="current.questions" :deposit="current" shortcut column :busy="busy" :send-label="t('card.questionnaire.send')" :done-label="t('card.questionnaire.done')"
        :drafts="drafts()" :contexts="contexts" @update:drafts="keep" @update:contexts="(c) => (contexts = c)" @send="send"
      />
    </section>
    <section v-for="d in past" :key="d.id" class="card-questions" :data-test="`card-past-${d.id}`">
      <p class="card-questions__head">{{ d.name }} · {{ shortTime(d.at) }} · {{ d.actor_name }}</p>
      <CardQuestionAnswered v-for="q in d.questions" :key="q.id" :question="q" :open="unfolded(d, q)" @update:open="(o) => unfold(d, q, o)" />
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </div>
</template>
