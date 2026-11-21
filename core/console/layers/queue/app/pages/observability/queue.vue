<script setup lang="ts">
// Orchestrator: the Observabilité page's tab File, the line of the long commands: what runs (its wait, its run, the time it has left), what waits
// (its place, why), what ended lately (the gateway bounds it), and « Annuler » (confirmed). A job chosen opens its panel beside the list (a bottom sheet on a
// narrow screen), its number in the address (`?job=N`: it survives a reload; × or Échap close it): its facts and its output, followed
// while it runs. The list is read again every few seconds and an answer that says the same is not drawn again; the output is read when
// a job is chosen, when its state changes, and while it runs. In its rail, the instance's settings: the cap, the default timeout, the level of the machine that holds the
// line, read by everyone and set by the Director. In its actions, the switch of the line (« Mettre la file en pause » / « Relancer la file », key shift+p). It alone speaks to the queue's composables; the queue/ components show.
definePageMeta({ crumbs: [{ label: "Observabilité", to: "/observability" }, { label: "File" }], observability: { label: "File", order: 30 }, commands: QUEUE_COMMANDS });
useHead({ title: "File · Observabilité" });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();
const now = useNow();
const { zone } = useFormat();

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
  toast.add(done ? { title: "Sortie copiée" } : { title: "Copie impossible", color: "error" });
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
  <AppPage rail-label="File">
    <template #title>Observabilité</template>
    <template #meta><BaseMeta class="meta--fixed"><span>La file des commandes longues : ce qui tourne, ce qui attend et ce qui s'est terminé.</span></BaseMeta></template>
    <template #actions><QueuePause :paused-at="pausedAt" :busy="ceilings.busy.value" @pause="ceilings.pause" @resume="ceilings.resume" /></template>
    <BaseTabs :tabs="tabs" label="Observabilité" :counts="counts" />
    <BaseNotice v-if="error && !jobs" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else>
      <BaseNotice v-if="pausedAt" tone="warn" icon="i-lucide-circle-pause" data-test="queue-paused">{{ queuePausedSince(pausedAt, zone) }}</BaseNotice>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="queue-failure">{{ failure }}</BaseNotice>
      <BaseNotice v-if="missing" tone="warn" icon="i-lucide-search-x" data-test="queue-job-missing">Le job {{ chosenId }} n'existe pas.</BaseNotice>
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
