<script setup lang="ts">
// Orchestrator: the Observabilité page's tab File, the line of the long commands: what runs (its wait, its run, the time it has left), what waits
// (its place, why), what ended lately (the gateway bounds it), and « Annuler » (confirmed). A job chosen opens its panel beside the list (a bottom sheet on a
// narrow screen), its number in the address (`?job=N`: it survives a reload; × or Échap close it): its facts and its output, followed
// while it runs. The list is read again every few seconds and an answer that says the same is not drawn again; the output is read when
// a job is chosen, when its state changes, and while it runs. In its rail, the instance's settings: the cap, the default timeout, the level of the machine that holds the
// line, read by everyone and set by the Director. In its actions, the switch of the line (« Mettre la file en pause » / « Relancer la file », key shift+p). It alone speaks to the queue's composables; the queue/ components show.
definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("queue.title") }], observability: { label: tk("queue.title"), order: 30 }, commands: QUEUE_COMMANDS });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("queue.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();
const now = useNow();
const { zone } = useFormat();
const tongue = useTongue();

const { ready, jobs, error, cancel, cancelling, failure } = useQueueJobs();
await ready;
const { id: chosenId, job: chosen, missing, choose, close } = useQueueChosen(jobs);
const { text, truncated, failed } = useQueueOutput(chosen);
const closeOnEscape = (e: KeyboardEvent) => { if (e.key === "Escape" && chosenId.value !== null) void close(); };
onMounted(() => window.addEventListener("keydown", closeOnEscape));
onBeforeUnmount(() => window.removeEventListener("keydown", closeOnEscape));
const toast = useToast();
const copy = async (out: string) => {
  const done = await copyText(out);
  toast.add(done ? { title: t("queue.copied") } : { title: t("queue.copyFailed"), color: "error" });
};
const ceilings = useQueueCeilings();
await ceilings.ready;
const pausedAt = computed(() => ceilings.ceilings.value?.paused_at ?? null);
const togglePause = () => (pausedAt.value ? ceilings.resume() : ceilings.pause());
useCommands(() => ({ "queue.pause": togglePause }));
const working = computed(() => queueWorking(jobs.value ?? []));
const waiting = computed(() => queueWaiting(jobs.value ?? []));
const recent = computed(() => queueRecent(jobs.value ?? []));
</script>

<template>
  <AppPage :rail-label="t('queue.title')">
    <template #title>{{ t("shell.observability.label") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("queue.meta") }}</span></BaseMeta></template>
    <template #actions><QueuePause :paused-at="pausedAt" :busy="ceilings.busy.value" @pause="ceilings.pause" @resume="ceilings.resume" /></template>
    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <BaseNotice v-if="error && !jobs" tone="bad" icon="i-lucide-unplug">{{ t("queue.gatewayDown") }}</BaseNotice>
    <template v-else>
      <BaseNotice v-if="pausedAt" tone="warn" icon="i-lucide-circle-pause" data-test="queue-paused">{{ queuePausedSince(pausedAt, zone, tongue) }}</BaseNotice>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="queue-failure">{{ failure }}</BaseNotice>
      <BaseNotice v-if="missing" tone="warn" icon="i-lucide-search-x" data-test="queue-job-missing">{{ t("queue.jobMissing", { id: chosenId }) }}</BaseNotice>
      <div class="queue-layout" :data-open="chosen ? '' : undefined">
        <div class="queue-layout__list">
          <QueueJobs :working="working" :waiting="waiting" :now="now" :chosen="chosenId" :busy="cancelling" @choose="choose" @cancel="cancel" />
          <QueueHistory :jobs="recent" :chosen="chosenId" :now="now" @choose="choose" />
        </div>
        <QueueResult v-if="chosen" :job="chosen" :text="text" :failed="failed" :truncated="truncated" :now="now" @close="close" @copy="copy" />
      </div>
    </template>
    <template #rail>
      <QueueRail :ceilings="ceilings.ceilings.value ?? null" :busy="ceilings.busy.value" :failure="ceilings.failure.value" @set="ceilings.set" @reset="ceilings.reset" />
    </template>
  </AppPage>
</template>
