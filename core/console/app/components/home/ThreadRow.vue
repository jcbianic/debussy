<script setup lang="ts">
// A thread as a row of 44 px: the state (the border and an icon), the type, its agent and title (the whole row opens it), a card's stage (dots and its name), its place, and its age. A click opens the
// thread; a click with ⌘ or Ctrl asks for its page instead (only when there is a session or a card to lead to). Presenter: the Home gives the thread, already worked out.
import type { HomeThread, ThreadState, ThreadType } from "~/utils/home";

const props = defineProps<{ thread: HomeThread }>();
const emit = defineEmits<{ open: [thread: HomeThread]; page: [thread: HomeThread] }>();
const { t } = useI18n();
const { lasting } = useFormat();
const label = useLabel();
const ICONS: Record<ThreadState, string> = { director: "i-lucide-hand", agent: "i-lucide-play", queued: "i-lucide-pause", failed: "i-lucide-circle-alert", idle: "i-lucide-moon", closed: "i-lucide-check" };
const TYPES: Record<ThreadType, string> = { conversation: "i-lucide-message-circle", board: "i-lucide-layout-dashboard", instance: "i-lucide-landmark", learning: "i-lucide-graduation-cap", request: "i-lucide-inbox" };
// A closed card says how it ended after its state (« Clos, abouti »); an open one is never given an outcome.
const state = computed(() => label(THREAD_STATE_WORDS[props.thread.state]));
const told = computed(() => (props.thread.state === "closed" && props.thread.outcome ? `${state.value}, ${label(THREAD_OUTCOME_WORDS[props.thread.outcome])}` : state.value));
const closed = computed(() => props.thread.state === "closed");
// All the dots of a card closed with success are done; the stage a card is at is the one marked now.
const dots = computed(() => { const s = props.thread.step; return s ? Array.from({ length: s.of }, (_, i) => ({ done: i < s.at || (closed.value && props.thread.outcome === "success"), now: i === s.at && !closed.value })) : []; });
const type = computed(() => label(THREAD_TYPE_WORDS[props.thread.type]));
const click = (e: MouseEvent) => {
  if (!(e.metaKey || e.ctrlKey)) return emit("open", props.thread);
  if (props.thread.session || props.thread.card) emit("page", props.thread);
};
</script>

<template>
  <li class="thread" :data-state="thread.state" data-test="thread" :data-key="thread.key">
    <div class="thread__line">
      <span class="thread__state" :data-s="thread.state" :title="state" data-test="thread-state"><UIcon :name="ICONS[thread.state]" class="icon-s" /></span>
      <span class="thread__type" :title="type" data-test="thread-type"><UIcon :name="TYPES[thread.type]" class="icon-s" /></span>
      <span class="thread__main">
        <span v-if="thread.agent" class="thread__agent" data-test="thread-agent">{{ thread.agent }} ·</span>
        <button type="button" class="thread__open" :title="t('shell.home.threads.page')" data-test="thread-open" @click="click">{{ thread.title }}<span class="sr-only">{{ t('shell.home.threads.tell', { type, state: told }) }}</span></button>
      </span>
      <span v-if="thread.step" class="thread__step" :title="t('shell.home.threads.step', { at: thread.step.at + 1, of: thread.step.of, label: thread.step.label })" data-test="thread-step">
        <span class="steps" aria-hidden="true"><i v-for="(d, i) in dots" :key="i" :data-done="d.done || undefined" :data-now="d.now || undefined" /></span>
        <span class="thread__step-name">{{ thread.step.label }}</span>
        <span class="sr-only">{{ t('shell.home.threads.step', { at: thread.step.at + 1, of: thread.step.of, label: thread.step.label }) }}</span>
      </span>
      <span v-if="thread.place" class="thread__place" :title="thread.place" data-test="thread-place"><span>{{ thread.place }}</span></span>
      <time class="thread__age num" :title="t('shell.home.threads.age')" data-test="thread-age">{{ lasting(Math.max(60, thread.minutes * 60)) }}</time>
    </div>
  </li>
</template>
