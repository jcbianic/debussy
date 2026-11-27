<script setup lang="ts">
// The run navigation: one bar of fixed size whatever the volume: previous / next, the current run (« run 14 / 20 ») which opens the list
// of every run, and, for a long thread alone, a timeline with a tick per run. A click on a run emits `jump`. The slot `end` is the bar's
// last place (the cartouche of what the session was given).
import type { ChatRun } from "../../utils/chat";

const props = defineProps<{ runs: ChatRun[]; current: number; now: number }>();
const emit = defineEmits<{ jump: [n: number] }>();
const { t } = useI18n();
const { duration } = useFormat();
const ticks = computed(() => ticksShown(props.runs.length));
const open = ref(false);
const root = ref<HTMLElement>();
const list = ref<HTMLElement>();
const asked = (r: ChatRun) => r.asked[0]?.body ?? "";
const price = (r: ChatRun) => (r.cost === null ? t("session.live") : usd(r.cost));
const step = (d: number) => emit("jump", Math.min(props.runs.length, Math.max(1, props.current + d)));
const pick = (n: number) => { open.value = false; emit("jump", n); };
function outside(e: MouseEvent) { if (open.value && root.value && !root.value.contains(e.target as Node)) open.value = false; }
watch(open, (o) => { if (o) void nextTick(() => list.value?.querySelector<HTMLElement>("[aria-current]")?.scrollIntoView({ block: "center" })); });
onMounted(() => { document.addEventListener("click", outside); onBeforeUnmount(() => document.removeEventListener("click", outside)); });
</script>

<template>
  <div v-if="runs.length" ref="root" class="runnav" data-test="runnav" @keydown.esc="open = false">
    <div class="runnav__bar">
      <button type="button" class="runnav__step" :aria-label="t('session.runNav.previous')" :disabled="current <= 1" @click="step(-1)"><UIcon name="i-lucide-chevron-left" class="icon-m" /></button>
      <button type="button" class="runnav__now" aria-haspopup="listbox" :aria-expanded="open" @click="open = !open">
        <b>{{ t('session.run', { n: current }) }}</b><span class="num">/ {{ runs.length }}</span><UIcon name="i-lucide-chevrons-up-down" class="icon-s" />
      </button>
      <button type="button" class="runnav__step" :aria-label="t('session.runNav.next')" :disabled="current >= runs.length" @click="step(1)"><UIcon name="i-lucide-chevron-right" class="icon-m" /></button>
      <ol v-if="ticks" class="runnav__ticks" :aria-label="t('session.runNav.ticks')">
        <li v-for="r in runs" :key="r.id">
          <button type="button" :aria-current="current === r.n ? 'true' : undefined" :data-live="r.live || undefined" :title="t('session.runNav.tick', { n: r.n, duration: duration(r.start, r.end, now), price: price(r) })" @click="emit('jump', r.n)"><i /></button>
        </li>
      </ol>
      <slot name="end" />
    </div>
    <div v-if="open" ref="list" class="runnav__list" role="listbox" :aria-label="t('session.runNav.all')">
      <button v-for="r in [...runs].reverse()" :key="r.id" type="button" role="option" :aria-selected="current === r.n" :aria-current="current === r.n ? 'true' : undefined" @click="pick(r.n)">
        <b class="num">{{ r.n }}</b><span class="runnav__ask">{{ asked(r) }}</span><small class="num">{{ duration(r.start, r.end, now) }} · {{ price(r) }}</small>
      </button>
    </div>
  </div>
</template>
