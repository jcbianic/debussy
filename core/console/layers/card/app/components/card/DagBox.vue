<script setup lang="ts">
// A box open, in the rail: its head (its state, its title, how many questions are answered, or « Brouillon a/N » once one is begun), what
// it decides (`context`, in Markdown), the follow-up of its last send, then its questions by `CardQuestionSteps`, mounted with the box's id
// as `:key` (one box's steps never carry over to another's). A box that cannot be answered yet (blocked, dashed) says what it waits for.
// It keeps nothing: the drafts (`v-model:drafts`, those of this box) and the wider contexts unfolded are the page's, and the send goes up.
import type { CardAnswerDraft } from "../../utils/cards";
import type { CardDagNode } from "../../utils/dag";

const props = defineProps<{ node: CardDagNode; nodes?: readonly CardDagNode[]; deposit: { id: number }; shortcut?: boolean; busy: boolean; failure: string }>();
const emit = defineEmits<{ send: [answers: { question: string; option: string; note: string }[], closing: string] }>();
const drafts = defineModel<Record<string, CardAnswerDraft>>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const bar = computed(() => cardDagBar(props.node, drafts.value));
const answered = computed(() => bar.value.filter(Boolean).length);
const progress = computed(() => {
  const N = props.node.questions.length;
  if (props.node.state === "done") return `${N} réponse${N > 1 ? "s" : ""} envoyée${N > 1 ? "s" : ""}`;
  return Object.keys(drafts.value).length ? `Brouillon ${answered.value}/${N}` : `${answered.value}/${N} répondues`;
});
const waits = computed(() => cardDagWaits(props.node, props.nodes ?? []));
const track = computed(() => cardDagTrack(props.node));
</script>

<template>
  <section class="card-dag__rail" data-test="card-dag-box">
    <header class="card-dag__box-head" data-test="card-dag-box-head">
      <span class="card-dag__pill" :data-state="node.state">{{ CARD_DAG_STATES[node.state] }}</span>
      <h2>{{ node.label }}</h2>
      <p v-if="node.questions.length" class="card-dag__progress">
        <span class="card-dag__bar" aria-hidden="true"><i v-for="(on, i) in bar" :key="i" :data-on="on || undefined" /></span>{{ progress }}
      </p>
    </header>
    <ol v-if="track.length" class="card-dag__track" aria-label="Suivi de l'envoi" data-test="card-dag-track">
      <li v-for="s in track" :key="s.text" :data-on="s.on">{{ s.text }}</li>
    </ol>
    <div v-if="node.context" class="card-dag__context" data-test="card-dag-context"><BaseMarkdown :text="node.context" :under="2" /></div>
    <BaseNotice v-if="waits" icon="i-lucide-lock" data-test="card-dag-waits">{{ waits }}</BaseNotice>
    <CardQuestionSteps
      v-else :key="node.id" v-model:drafts="drafts" v-model:contexts="contexts" :questions="node.questions" :deposit="deposit" :shortcut="shortcut" :busy="busy"
      send-label="Envoyer la boîte" done-label="Boîte traitée" @send="(a, c) => emit('send', a, c)"
    />
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="card-dag-failure">{{ failure }}</BaseNotice>
  </section>
</template>
