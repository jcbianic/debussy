<script setup lang="ts">
// A box open, in the rail: its head (its state, its title, how many questions are answered, or « Brouillon a/N » once one is begun), what
// it decides (`context`, in Markdown), the follow-up of its last send, then its questions by `CardQuestionSteps`, mounted with the box's id
// as `:key` (one box's steps never carry over to another's). A box that cannot be answered yet says what it waits for: blocked, its questions
// are read (`locked`); dashed, it has none yet. Beside, its thread (the send and the Director's comments) and the comment, which any box takes
// and which sends nothing of the box. It keeps nothing but the text being written: the drafts (`v-model:drafts`, those of this box) and the wider
// contexts unfolded are the page's, and the send and the comment go up.
import type { CardAnswerDraft } from "../../utils/cards";
import type { CardDagNode } from "../../utils/dag";

const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const props = defineProps<{ node: CardDagNode; nodes?: readonly CardDagNode[]; deposit: { id: number }; shortcut?: boolean; busy: boolean; failure: string; commenting?: boolean; commentFailure?: string }>();
const emit = defineEmits<{ send: [answers: { question: string; option: string; note: string }[], closing: string, files: File[]]; comment: [text: string, files: File[]] }>();
const drafts = defineModel<Record<string, CardAnswerDraft>>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const bar = computed(() => cardDagBar(props.node, drafts.value));
const answered = computed(() => bar.value.filter(Boolean).length);
const progress = computed(() => {
  const N = props.node.questions.length;
  if (props.node.state === "done") return t("card.dag.answersSent", { n: N });
  return Object.keys(drafts.value).length ? t("card.dag.draft", { answered: answered.value, n: N }) : t("card.dag.answered", { answered: answered.value, n: N });
});
const waits = computed(() => cardDagWaits(props.node, props.nodes ?? [], tongue.value));
const track = computed(() => cardDagTrack(props.node, zone.value, tongue.value));
const thread = computed(() => cardDagThread(props.node, zone.value, tongue.value));
const said = ref("");   // the comment being written
const saidFiles = ref<File[]>([]);   // and its files
const asking = computed(() => (props.node.state === "dashed" ? t("card.dag.askDashed") : t("card.dag.askComment")));
function comment() {
  if (said.value.trim() && !props.commenting) emit("comment", said.value.trim(), saidFiles.value);
}
// Sent, the text is cleared; refused, it stays with its why.
watch(() => props.commenting, (now, was) => { if (was && !now && !props.commentFailure) said.value = ""; saidFiles.value = []; });
</script>

<template>
  <section class="card-dag__rail" data-test="card-dag-box">
    <header class="card-dag__box-head" data-test="card-dag-box-head">
      <span class="card-dag__pill" :data-state="node.state">{{ tongue.label(CARD_DAG_STATES[node.state]!) }}</span>
      <h2>{{ node.label }}</h2>
      <p v-if="node.questions.length" class="card-dag__progress">
        <span class="card-dag__bar" aria-hidden="true"><i v-for="(on, i) in bar" :key="i" :data-on="on || undefined" /></span>{{ progress }}
      </p>
    </header>
    <ol v-if="track.length" class="card-dag__track" :aria-label="t('card.dag.track')" data-test="card-dag-track">
      <li v-for="s in track" :key="s.text" :data-on="s.on">{{ s.text }}</li>
    </ol>
    <div class="card-dag__main">
      <div v-if="node.context" class="card-dag__context" data-test="card-dag-context"><BaseMarkdown :text="node.context" :under="2" /></div>
      <BaseNotice v-if="waits" icon="i-lucide-lock" data-test="card-dag-waits">{{ waits }}</BaseNotice>
      <CardQuestionSteps
        v-if="node.questions.length && node.state !== 'dashed'" :key="node.id" v-model:drafts="drafts" v-model:contexts="contexts" :questions="node.questions" :deposit="deposit" :shortcut="shortcut" :busy="busy"
        :locked="node.state === 'blocked'" list column compact :send-label="t('card.dag.send')" :done-label="t('card.dag.boxDone')" @send="(a, c, f) => emit('send', a, c, f)"
      />
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="card-dag-failure">{{ failure }}</BaseNotice>
    </div>
    <aside class="card-dag__side" :aria-label="t('card.dag.thread')" data-test="card-dag-side">
      <p class="card-dag__sect">{{ t("card.dag.threadHead") }}</p>
      <ol v-if="thread.length" class="card-dag__thread" data-test="card-dag-thread">
        <li v-for="(m, i) in thread" :key="i" class="card-dag__msg" :data-kind="m.kind"><small>{{ t("card.dag.you", { hour: m.hour }) }}</small>{{ m.text }}</li>
      </ol>
      <p v-else class="card-dag__empty" data-test="card-dag-thread-empty">{{ t("card.dag.threadEmpty") }}</p>
      <div class="card-dag__composer" data-test="card-dag-comment">
        <p class="card-dag__ask" data-test="card-dag-comment-label">{{ asking }}</p>
        <BaseComposer v-model="said" v-model:files="saidFiles" surface="dag-box" mode="form" :aria-label="asking" @submit="comment" />
        <BaseNotice v-if="commentFailure" tone="bad" icon="i-lucide-circle-alert" data-test="card-dag-comment-failure">{{ commentFailure }}</BaseNotice>
        <UButton size="sm" color="neutral" variant="outline" :label="t('card.dag.commentSend')" :disabled="!said.trim()" :loading="commenting" data-test="card-dag-comment-send" @click="comment" />
      </div>
    </aside>
  </section>
</template>
