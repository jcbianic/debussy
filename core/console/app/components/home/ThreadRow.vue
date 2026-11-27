<script setup lang="ts">
// A thread as a row of 44 px: the state (the border and an icon), the type, its agent and title (the whole row opens it), its place, and its age. A click opens the
// thread; a click with ⌘ or Ctrl asks for its page instead (only when there is a session to lead to). When the turn is the Director's, what the agent last said
// is shown under the row. Presenter: the Home gives the thread, already worked out.
import type { HomeThread, ThreadState, ThreadType } from "~/utils/home";

const props = defineProps<{ thread: HomeThread }>();
const emit = defineEmits<{ open: [thread: HomeThread]; page: [thread: HomeThread] }>();
const { t } = useI18n();
const { lasting } = useFormat();
const STATES: Record<ThreadState, { icon: string; word: string }> = {
  director: { icon: "i-lucide-hand", word: "hand" }, agent: { icon: "i-lucide-play", word: "agent" }, queued: { icon: "i-lucide-pause", word: "queued" },
  failed: { icon: "i-lucide-circle-alert", word: "failed" }, idle: { icon: "i-lucide-moon", word: "idle" }, closed: { icon: "i-lucide-check", word: "closed" },
};
const TYPES: Record<ThreadType, string> = { conversation: "i-lucide-message-circle", board: "i-lucide-layout-dashboard", instance: "i-lucide-landmark" };
const state = computed(() => t(`shell.home.threads.${STATES[props.thread.state].word}` as never));
const type = computed(() => t(`shell.home.threads.types.${props.thread.type}` as never));
const click = (e: MouseEvent) => {
  if (!(e.metaKey || e.ctrlKey)) return emit("open", props.thread);
  if (props.thread.session) emit("page", props.thread);
};
</script>

<template>
  <li class="thread" :data-state="thread.state" data-test="thread" :data-key="thread.key">
    <div class="thread__line">
      <span class="thread__state" :data-s="thread.state" :title="state" data-test="thread-state"><UIcon :name="STATES[thread.state].icon" class="icon-s" /></span>
      <span class="thread__type" :title="type" data-test="thread-type"><UIcon :name="TYPES[thread.type]" class="icon-s" /></span>
      <span class="thread__main">
        <span class="thread__agent" data-test="thread-agent">{{ thread.agent }} ·</span>
        <button type="button" class="thread__open" :title="t('shell.home.threads.page')" data-test="thread-open" @click="click">{{ thread.title }}<span class="sr-only">{{ t('shell.home.threads.tell', { type, state }) }}</span></button>
      </span>
      <span v-if="thread.place" class="thread__place" :title="thread.place" data-test="thread-place"><span>{{ thread.place }}</span></span>
      <time class="thread__age num" :title="t('shell.home.threads.age')" data-test="thread-age">{{ lasting(Math.max(60, thread.minutes * 60)) }}</time>
    </div>
    <p v-if="thread.state === 'director' && thread.said" class="thread__said" data-test="thread-said">{{ thread.said }}</p>
  </li>
</template>
