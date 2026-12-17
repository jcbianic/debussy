<script setup lang="ts">
// A thread as a row of 44 px: the state (the border and an icon), the type, its agent and title (the whole row opens it), a card's stage (dots and its name), its place, and its age. A click opens the
// thread; a click with ⌘ or Ctrl asks for its page instead (only when there is a session or a card to lead to). Its menu ⋯ holds the other gestures (`ThreadMenu`), and under it a reply in place
// (`ThreadReply`) when the thread is at the Director's hand and can be replied to (`homeCanReply`), or when its composer was asked (`composing`: « Relancer » on a conversation). The gestures
// other than opening leave as one `act` (`ThreadAct`). Presenter: the Home gives the thread, already worked out, and acts.
import type { HomeGestureKind, HomeThread, ThreadAct, ThreadState, ThreadType } from "~/utils/home";

const props = withDefaults(defineProps<{ thread: HomeThread; composing?: boolean; fresh?: boolean; pull?: string; busy?: boolean; failure?: string; grouped?: boolean }>(), { grouped: false, composing: false, fresh: false, pull: undefined, busy: false, failure: "" });
const emit = defineEmits<{ open: [thread: HomeThread]; page: [thread: HomeThread]; act: [a: ThreadAct] }>();
const replying = computed(() => homeCanReply(props.thread) && (props.composing || props.thread.state === "director"));
const { t } = useI18n();
const { lasting } = useFormat();
const label = useLabel();
const ICONS: Record<ThreadState, string> = { director: "i-lucide-hand", agent: "i-lucide-play", queued: "i-lucide-pause", failed: "i-lucide-circle-alert", idle: "i-lucide-moon", closed: "i-lucide-check" };
const TYPES: Record<ThreadType, string> = { conversation: "i-lucide-message-circle", board: "i-lucide-layout-dashboard", instance: "i-lucide-landmark", learning: "i-lucide-graduation-cap", request: "i-lucide-inbox", card: "i-lucide-square-kanban" };
// A closed thread says how it ended after its state (« Clos, abouti », « Clos, fait »), by its icon and a short word before its place; an open one is never given an outcome.
const state = computed(() => label(THREAD_STATE_WORDS[props.thread.state]));
const closed = computed(() => props.thread.state === "closed");
const ended = computed(() => (closed.value && props.thread.outcome ? label(THREAD_OUTCOME_WORDS[props.thread.outcome]) : ""));
const told = computed(() => (ended.value ? `${state.value}, ${ended.value}` : state.value));
// A thread that ended without success (a card in a failure state, a conversation dropped) is crossed; any other end is checked.
// In a group of « À toi » (card 563) the first icon is the gesture the row waits for, and a card that leads to its page says that gesture's word (a card with a question is answered in place).
const GESTURES: Record<HomeGestureKind, string> = { asks: "i-lucide-hand", awaits: "i-lucide-gavel", failed: "i-lucide-circle-alert", resume: "i-lucide-message-circle" };
const gesture = computed(() => homeThreadGesture(props.thread));
const gestureWord = computed(() => label(HOME_GESTURE_WORDS[gesture.value]));
const go = computed(() => (props.grouped && props.thread.card && !replying.value ? gestureWord.value : ""));
const icon = computed(() => (props.grouped ? GESTURES[gesture.value] : closed.value && (props.thread.outcome === "failure" || props.thread.outcome === "dropped") ? "i-lucide-x" : ICONS[props.thread.state]));
// All the dots of a card closed with success are done; the stage a card is at is the one marked now.
const dots = computed(() => { const s = props.thread.step; return s ? Array.from({ length: s.of }, (_, i) => ({ done: i < s.at || (closed.value && props.thread.outcome === "success"), now: i === s.at && !closed.value })) : []; });
const type = computed(() => label(THREAD_TYPE_WORDS[props.thread.type]));
const click = (e: MouseEvent) => {
  if (!(e.metaKey || e.ctrlKey)) return emit("open", props.thread);
  if (props.thread.session || props.thread.card) emit("page", props.thread);
};
</script>

<template>
  <li class="thread" :data-state="thread.state" data-test="thread" :data-key="thread.key" :data-fresh="fresh || undefined" :data-outcome="(closed && thread.outcome) || undefined" :data-grouped="grouped || undefined">
    <div class="thread__line">
      <span class="thread__state" :data-s="thread.state" :title="grouped ? gestureWord : told" data-test="thread-state"><UIcon :name="icon" class="icon-s" /><span v-if="grouped" class="sr-only">{{ gestureWord }}</span></span>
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
      <span v-if="ended" class="thread__outcome" aria-hidden="true" data-test="thread-outcome">{{ ended }}</span>
      <span v-if="thread.place" class="thread__place" :title="thread.place" data-test="thread-place"><span>{{ thread.place }}</span></span>
      <span v-if="grouped && thread.why" class="thread__why" :title="thread.why" data-test="thread-why">{{ thread.why }}</span>
      <button v-if="go" type="button" class="thread__go" data-test="thread-go" @click="emit('page', thread)">{{ go }} →</button>
      <span v-if="grouped && thread.late" class="thread__late" :title="t('shell.home.threads.late')" data-test="thread-late"><UIcon name="i-lucide-alarm-clock" class="icon-s" /></span>
      <time class="thread__age num" :title="t('shell.home.threads.age')" data-test="thread-age">{{ lasting(Math.max(60, thread.minutes * 60)) }}</time>
      <HomeThreadMenu :thread="thread" :pull="pull" @open="emit('open', thread)" @page="emit('page', thread)" @opened="emit('act', { act: 'opened', thread })" @relaunch="emit('act', { act: 'relaunch', thread })" @pull="emit('act', { act: 'pull', thread })" @decide="emit('act', { act: 'decide', thread })" @close="(outcome) => emit('act', { act: 'close', thread, outcome })" />
    </div>
    <HomeThreadReply v-if="replying" :thread="thread" :busy="busy" :failure="failure" :cancellable="composing" :compact="grouped" @send="(text) => emit('act', { act: 'send', thread, text })" @answer="(card, reply) => emit('act', { act: 'answer', card, reply })" @cancel="emit('act', { act: 'cancel', thread })" />
  </li>
</template>
