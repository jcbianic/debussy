<script setup lang="ts">
// calls `follow` when the tail grew, so that the thread stays stuck to the bottom
import type { StepRead } from "../../composables/useSessionVerbatim";
import type { Chat } from "../../utils/chat";
import type { InForceTab } from "../../utils/sessionInForce";

const props = defineProps<{ chat: Chat; session: string; now: number; reads?: Record<string, Pick<StepRead, "state" | "step">> }>();
defineEmits<{ unfold: [n: number, i: number]; retry: [n: number, i: number] }>();
const scroller = ref<HTMLElement>();
const { atBottom, measure, toBottom, follow, leave } = useStickyScroll(scroller);
// The server draws the thread from its first message, and the page would live before it jumps to the last: the browser goes there as it reads the page.
onPrehydrate((el) => { const thread = el.querySelector(".chat__scroll")!; thread.scrollTop = thread.scrollHeight; });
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
  if (n !== props.chat.runs.length) leave();  // a read arriving before the scroll is heard of must not pull it back to the bottom
  scroller.value?.scrollTo({ top: top - 8 });
}
watch(() => props.chat, () => { follow(); void nextTick(onScroll); }, { flush: "post" });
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
      <UButton v-if="!atBottom" class="chat__down" size="sm" variant="outline" color="neutral" icon="i-lucide-arrow-down" :label="$t('session.chat.recent')" @click="toBottom()" />
      <slot name="footer" />
    </div>
  </section>
</template>
