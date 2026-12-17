<script setup lang="ts">
// A session's conversation: the run navigation, then the thread that scrolls (the most recent at the bottom, stuck to the bottom while
// one is there): each run (SessionRun), then the messages no run has read yet (SessionQueue), then the `tail` slot (what a page puts at the end of
// the thread: it knows nothing of it, and calls `follow` when the tail grew so that the thread stays stuck to the bottom). The slots `lead` (the head of the thread), `during` and `beneath` (SessionRun's) are relayed as they come. The input is the
// `footer` slot. Presenter: the read and the acts are the page's.
import type { StepRead } from "../../composables/useSessionVerbatim";
import type { Chat } from "../../utils/chat";
import type { InForceTab } from "../../utils/sessionInForce";

const props = defineProps<{ chat: Chat; session: string; now: number; reads?: Record<string, Pick<StepRead, "state" | "step">> }>();
defineEmits<{ unfold: [n: number, i: number]; retry: [n: number, i: number] }>();
const scroller = ref<HTMLElement>();
const { atBottom, measure, toBottom, follow, leave } = useStickyScroll(scroller);
const current = ref(props.chat.runs.length);
const anchors = () => [...(scroller.value?.querySelectorAll<HTMLElement>("[data-run]") ?? [])].map((el) => ({ n: Number(el.dataset.run), top: el.offsetTop }));
function onScroll() {
  measure();
  current.value = currentRun(anchors(), scroller.value?.scrollTop ?? 0, atBottom.value);
}
function jump(n: number) {
  current.value = n;  // right away: a thread too short to scroll would never change it
  const top = anchors().find((a) => a.n === n)?.top;
  if (top === undefined) return;
  if (n !== props.chat.runs.length) leave();  // a read arriving while it scrolls must not pull it back to the bottom
  scroller.value?.scrollTo({ top: top - 8, behavior: "smooth" });
}
// Something new (a read of the gateway): it stays stuck to the bottom if it was there, and the current run
// follows.
watch(() => props.chat, () => { follow(); void nextTick(onScroll); }, { flush: "post" });
// The cartouche: open or not, and its tab; the mark of a run that was given a text it did not apply opens it on the Instructions.
const inForceOpen = ref(false);
const inForceTab = ref<InForceTab>("instructions");
const voice = computed(() => agentVoice(props.chat.persona, props.chat.harness));
const unapplied = computed(() => props.chat.last?.applied === false);
function showInForce() { inForceTab.value = "instructions"; inForceOpen.value = true; }
const empty = computed(() => !props.chat.runs.length && !props.chat.queue.length);
defineExpose({ follow: () => { follow(); void nextTick(onScroll); } });
</script>

<template>
  <section class="chat" data-test="thread">
    <SessionRunNav :runs="chat.runs" :current="current" :now="now" @jump="jump">
      <template v-if="chat.inForce" #end>
        <SessionInForce v-model:open="inForceOpen" v-model:tab="inForceTab" :in-force="chat.inForce" :voice="voice" :started="chat.started" :unapplied="unapplied" />
      </template>
    </SessionRunNav>
    <div ref="scroller" class="chat__scroll" data-test="chat" @scroll="onScroll">
      <slot name="lead" />
      <BaseEmpty v-if="empty">{{ $t('session.chat.empty') }}</BaseEmpty>
      <SessionRun v-for="r in chat.runs" :key="r.id" :run="r" :session="session" :now="now" :persona="chat.persona" :harness="chat.harness" :who="chat.who" :reads="reads" @in-force="showInForce" @unfold="(n, i) => $emit('unfold', n, i)" @retry="(n, i) => $emit('retry', n, i)">
        <template v-if="$slots.during" #during="p"><slot name="during" v-bind="p" /></template>
        <template v-if="$slots.beneath" #beneath="p"><slot name="beneath" v-bind="p" /></template>
      </SessionRun>
      <SessionQueue :queue="chat.queue" :session="session" :who="chat.who" :waiting="chat.waiting" :persona="chat.persona" :harness="chat.harness" />
      <slot name="tail" />
    </div>
    <div class="chat__footer">
      <UButton v-if="!atBottom" class="chat__down" size="sm" variant="outline" color="neutral" icon="i-lucide-arrow-down" :label="$t('session.chat.recent')" @click="toBottom(true)" />
      <slot name="footer" />
    </div>
  </section>
</template>
