<script setup lang="ts">
// A thread's row among many: the first of the list are drawn whole, each other (`far`) light until it comes near the screen, then whole for good (utils/near.ts).
// Light, it says all it says whole, for the page's search, the keyboard and a screen reader, at the same height; what it leaves out, whose place the stylesheet
// keeps, is the icons of its state and its type, its closing, its menu and its reply's field. Its element and its title's button stay the same: the focus stays.
import type { HomeFailed, HomeGestureKind, HomeThread, ThreadAct, ThreadState, ThreadType } from "~/utils/home";

const props = withDefaults(defineProps<{ thread: HomeThread; far?: boolean; composing?: boolean; fresh?: boolean; pull?: string; draft?: string; busy?: boolean; failed?: HomeFailed | null; current?: boolean }>(), { far: false, current: false, composing: false, fresh: false, pull: undefined, draft: "", busy: false, failed: null });
const emit = defineEmits<{ open: [thread: HomeThread]; page: [thread: HomeThread]; act: [a: ThreadAct] }>();
const root = useTemplateRef<HTMLElement>("root");
const near = ref(!props.far);
let wait: (() => void) | undefined;
onMounted(() => { if (!near.value && root.value) wait = whenNear(root.value, () => { near.value = true; }); });
onBeforeUnmount(() => wait?.());
const replying = computed(() => homeCanReply(props.thread) && (props.composing || props.thread.state === "director"));
const { t } = useI18n();
const { lasting } = useFormat();
const label = useLabel();
const tongue = useTongue();
const ICONS: Record<ThreadState, string> = { director: "i-lucide-hand", agent: "i-lucide-play", queued: "i-lucide-pause", failed: "i-lucide-circle-alert", idle: "i-lucide-moon", closed: "i-lucide-check" };
const TYPES: Record<ThreadType, string> = { conversation: "i-lucide-message-circle", board: "i-lucide-layout-dashboard", instance: "i-lucide-landmark", learning: "i-lucide-graduation-cap", request: "i-lucide-inbox", card: "i-lucide-square-kanban" };
const state = computed(() => label(THREAD_STATE_WORDS[props.thread.state]));
const closed = computed(() => props.thread.state === "closed");
const ended = computed(() => (closed.value && props.thread.outcome ? label(THREAD_OUTCOME_WORDS[props.thread.outcome]) : ""));
const told = computed(() => (ended.value ? `${state.value}, ${ended.value}` : state.value));
const GESTURES: Record<HomeGestureKind, string> = { asks: "i-lucide-hand", awaits: "i-lucide-gavel", failed: "i-lucide-circle-alert", resume: "i-lucide-message-circle" };
const gesture = computed(() => homeThreadGesture(props.thread));
const gestureWord = computed(() => label(HOME_GESTURE_WORDS[gesture.value]));
const turn = computed(() => !!props.thread.card && props.thread.state === "director");   // a card that awaits the Director draws the gesture it asks, any other row its state
const go = computed(() => (turn.value && !replying.value ? gestureWord.value : ""));
const icon = computed(() => (turn.value ? GESTURES[gesture.value] : closed.value && (props.thread.outcome === "failure" || props.thread.outcome === "dropped") ? "i-lucide-x" : ICONS[props.thread.state]));
const dots = computed(() => { const s = props.thread.step; return s ? Array.from({ length: s.of }, (_, i) => ({ done: i < s.at || (closed.value && props.thread.outcome === "success"), now: i === s.at && !closed.value })) : []; });
const place = computed(() => homePlaceSaid(props.thread));
const type = computed(() => label(THREAD_TYPE_WORDS[props.thread.type]));
const closable = computed(() => homeCanClose(props.thread));
const working = computed(() => !!props.thread.working && !["agent", "closed"].includes(props.thread.state));
const refusal = computed(() => (props.failed?.key === props.thread.key ? props.failed : null));
// A conversation's send says its refusal above its field; a closing, or the answer to a card's question, under the row.
const sendRefusal = computed(() => (refusal.value?.act === "send" && !props.thread.card ? refusal.value.why : ""));
const rowRefusal = computed(() => {
  const r = refusal.value;
  if (!r || (r.act === "send" && !props.thread.card)) return "";
  return r.act === "close" ? t("shell.home.threads.closing.refusedBecause", { why: r.why }) : t("shell.home.answers.refusedBecause", { why: r.why });
});
const click = (e: MouseEvent) => {
  if (!(e.metaKey || e.ctrlKey)) return emit("open", props.thread);
  if (props.thread.session || props.thread.card) emit("page", props.thread);
};
</script>

<template>
  <li ref="root" class="thread" :data-far="!near || undefined" :data-state="thread.state" data-test="thread" :data-key="thread.key" :aria-current="current || undefined" :data-fresh="fresh || undefined" :data-outcome="(closed && thread.outcome) || undefined" :data-trace="thread.trace">
    <div class="thread__line">
      <span class="thread__state" :data-s="thread.state" :title="turn ? gestureWord : told" data-test="thread-state"><UIcon v-if="near" :name="icon" class="icon-s" /><span v-if="turn" class="sr-only">{{ gestureWord }}</span></span>
      <span class="thread__type" :title="type" data-test="thread-type"><UIcon v-if="near" :name="TYPES[thread.type]" class="icon-s" /></span>
      <span class="thread__main">
        <span v-if="thread.agent" class="thread__agent" data-test="thread-agent">{{ thread.agent }}</span>
        <button type="button" class="thread__open" :title="t('shell.home.threads.page')" data-test="thread-open" @click="click">{{ thread.title }}<span class="sr-only">{{ t('shell.home.threads.tell', { type, state: told }) }}</span></button>
      </span>
      <span v-if="thread.step" class="thread__step" :title="t('shell.home.threads.step', { at: thread.step.at + 1, of: thread.step.of, label: thread.step.label })" data-test="thread-step">
        <span class="steps" aria-hidden="true"><i v-for="(d, i) in dots" :key="i" :data-done="d.done || undefined" :data-now="d.now || undefined" /></span>
        <span class="thread__step-name">{{ thread.step.label }}</span>
        <span class="sr-only">{{ t('shell.home.threads.step', { at: thread.step.at + 1, of: thread.step.of, label: thread.step.label }) }}</span>
      </span>
      <span v-if="ended" class="thread__outcome" aria-hidden="true" data-test="thread-outcome">{{ ended }}</span>
      <span v-else-if="thread.trace === 'said'" class="thread__outcome" data-test="thread-outcome">{{ t('shell.home.threads.said') }}</span>
      <span v-else-if="working" class="thread__outcome thread__working" :title="t('shell.home.threads.working')" data-test="thread-working"><UIcon name="i-lucide-play" class="icon-s" /><span class="sr-only">{{ t('shell.home.threads.working') }}</span></span>
      <span v-if="place && !thread.board" class="thread__place" :title="place" data-test="thread-place"><span>{{ place }}</span></span>
      <span v-if="thread.direct" class="thread__direct" data-test="thread-direct">{{ t('shell.home.threads.direct') }}</span>
      <span v-if="thread.why" class="thread__why" :title="thread.why" data-test="thread-why">{{ thread.why }}</span>
      <span v-if="thread.unblocks?.length" class="thread__frees" :title="tileFrees(thread.unblocks, tongue)" data-test="thread-frees">
        <UIcon name="i-lucide-lock-open" class="icon-s" /><span>{{ t('shell.tile.frees.label') }}</span>
        <BaseDep v-for="u in thread.unblocks" :id="u.id" :key="u.id" :to="cardPath(u)" :partial="u.still.length > 0" />
      </span>
      <button v-if="go" type="button" class="thread__go" data-test="thread-go" @click="emit('page', thread)">{{ go }} →</button>
      <span v-if="closable && !near" class="thread__close" />
      <HomeThreadClose v-else-if="closable" :busy="busy" :about="thread.title" @close="(outcome) => emit('act', { act: 'close', thread, outcome })" />
      <span v-if="thread.late" class="thread__late" :title="t('shell.home.threads.late')" data-test="thread-late"><UIcon name="i-lucide-alarm-clock" class="icon-s" /></span>
      <time class="thread__age num" :title="t('shell.home.threads.age')" data-test="thread-age">{{ t('shell.home.threads.since', { span: lasting(Math.max(60, thread.minutes * 60)) }) }}</time>
      <span v-if="!near" class="thread__menu" />
      <HomeThreadMenu v-else :thread="thread" :pull="pull" @open="emit('open', thread)" @page="emit('page', thread)" @opened="emit('act', { act: 'opened', thread })" @relaunch="emit('act', { act: 'relaunch', thread })" @pull="emit('act', { act: 'pull', thread })" @decide="emit('act', { act: 'decide', thread })" />
    </div>
    <p v-if="rowRefusal" class="thread__refused" role="alert" data-test="thread-refused"><UIcon name="i-lucide-circle-alert" class="icon-s" />{{ rowRefusal }}</p>
    <HomeThreadReply v-if="replying" :thread="thread" :far="!near" :draft="draft" :busy="busy" :failure="sendRefusal" :cancellable="composing" :compact="!!thread.card" @draft="(text) => emit('act', { act: 'draft', thread, text })" @send="(text) => emit('act', { act: 'send', thread, text })" @answer="(card, reply) => emit('act', { act: 'answer', card, reply })" @cancel="emit('act', { act: 'cancel', thread })" />
  </li>
</template>
