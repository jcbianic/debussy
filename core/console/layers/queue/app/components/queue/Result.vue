<script setup lang="ts">
// The panel of a job: its facts (command, where it ran, who asked, how it ended, its peak, how long it waited and ran, the time it has left
// if it runs) and what it wrote, in a window over its end (a banner says when the beginning is not shown, with a link to the whole file).
// « Suivre la fin » is ticked for a job that runs: the output scrolls down at each new text and unticks itself when the reader scrolls up.
// The search (literal, any case) marks what it finds in the window shown, counts it, and Enter / Shift+Enter walk the marks; it suspends the follow.
// « Copier » hands the window shown to the page (the clipboard is an effect); a window cut says it is only the end.
// Presenter: the job and its output come in (the page reads them); × and the copy go out. The follow and the search are its own, on its own DOM.
import { QUEUE_MARKS, queueMatches, type QueueJob } from "../../utils/queue.ts";

const props = defineProps<{ job: QueueJob; text: string; failed: boolean; truncated: boolean; now: number }>();
const emit = defineEmits<{ close: []; copy: [text: string] }>();
const { t } = useI18n();
const tongue = useTongue();

const running = computed(() => props.job.state === "running");
const following = ref(running.value);
const output = ref<HTMLElement | null>(null);
const down = () => { if (output.value) output.value.scrollTop = output.value.scrollHeight; };
watch(() => props.job.id, () => { following.value = running.value; });
watch(running, (now) => { if (!now) following.value = false; });
watch(() => props.text, () => { if (following.value) down(); }, { flush: "post" });
watch(following, (on) => { if (on) down(); }, { flush: "post" });
onMounted(() => { if (following.value) down(); });
const query = ref("");
const current = ref(0);
const found = computed(() => queueMatches(props.text, query.value));
const parts = computed(() => { let n = 0; return found.value.segments.map((p) => ({ ...p, n: p.match ? n++ : -1 })); });
const marked = computed(() => Math.min(found.value.count, QUEUE_MARKS));
const matches = computed(() => t("queue.result.matches", found.value.count));
watch(query, (q) => { current.value = 0; if (q) following.value = false; });
watch(() => props.job.id, () => { query.value = ""; });
const reveal = () => output.value?.querySelectorAll("mark")[current.value]?.scrollIntoView?.({ block: "center" });
watch([query, current], () => reveal(), { flush: "post" });
const step = (by: number) => { if (marked.value) current.value = (current.value + by + marked.value) % marked.value; };
const scrolled = () => {
  const el = output.value;
  if (el && following.value && el.scrollHeight - el.scrollTop - el.clientHeight > 8) following.value = false;  // the reader went up
};
</script>

<template>
  <aside class="queue-result" data-test="queue-result" :aria-label="t('queue.result.chosen')">
    <header class="queue-result__head">
      <h2>{{ t("queue.result.job", { id: job.id }) }} <BasePill :tone="queueTone(job)" data-test="queue-ended">{{ queueEnded(job, tongue) }}</BasePill></h2>
      <button class="queue-result__close" type="button" :aria-label="t('queue.result.close')" data-test="queue-result-close" @click="emit('close')">×</button>
    </header>
    <dl class="facts" data-test="queue-result-facts">
      <dt>{{ t("queue.col.command") }}</dt><dd><code class="queue-command">{{ job.command }}</code></dd>
      <dt>{{ t("queue.result.cwd") }}</dt><dd class="mono">{{ job.cwd }}</dd>
      <dt>{{ t("queue.col.owner") }}</dt><dd><QueueWho :job="job" /></dd>
      <dt>{{ t("queue.col.peak") }}</dt><dd class="num">{{ queuePeak(job, tongue) }}</dd>
      <dt>{{ t("queue.col.waited") }}</dt><dd class="num" data-test="queue-waited">{{ queueWaited(job, now, tongue) }}</dd>
      <dt>{{ t("queue.col.ran") }}</dt><dd class="num" data-test="queue-ran">{{ queueRan(job, now, tongue) }}</dd>
      <template v-if="running"><dt>{{ t("queue.col.left") }}</dt><dd class="num" data-test="queue-left">{{ queueRemaining(job, now, tongue) }}</dd></template>
    </dl>
    <div class="queue-result__bar">
      <h3>{{ t("queue.output") }}</h3>
      <BaseSearch v-model="query" :label="t('queue.result.search')" :placeholder="t('queue.result.search')" data-test="queue-search" @keydown.enter.prevent="step($event.shiftKey ? -1 : 1)" />
      <span v-if="query" class="queue-result__matches" data-test="queue-matches" aria-live="polite">{{ matches }}</span>
      <BaseCheck v-if="running" v-model="following" data-test="queue-follow">{{ t("queue.result.follow") }}</BaseCheck>
      <button type="button" class="queue-result__copy" data-test="queue-copy" :disabled="!text" @click="emit('copy', text)">{{ truncated ? t("queue.result.copyEnd") : t("queue.result.copy") }}</button>
      <a :href="queueRawUrl(job.id)" target="_blank" rel="noopener" data-test="queue-raw">{{ t("queue.result.raw") }}</a>
    </div>
    <BaseNotice v-if="truncated" tone="warn" icon="i-lucide-scissors" data-test="queue-output-cut">{{ t("queue.result.cut") }}</BaseNotice>
    <BaseNotice v-if="failed" tone="warn" icon="i-lucide-file-x" data-test="queue-output-failed">{{ t("queue.outputFailed") }}</BaseNotice>
    <BaseEmpty v-else-if="!text" data-test="queue-output-empty">{{ job.state === "queued" ? t("queue.notStarted") : t("queue.nothingWritten") }}</BaseEmpty>
    <pre v-else ref="output" class="queue-output" tabindex="0" data-test="queue-output-text" @scroll.passive="scrolled"><template v-for="(part, i) in parts" :key="i"><mark v-if="part.match" :data-current="part.n === current ? '' : undefined">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></pre>
  </aside>
</template>
