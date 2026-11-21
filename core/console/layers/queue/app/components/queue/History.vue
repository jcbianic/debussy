<script setup lang="ts">
// The jobs that ended, the latest first (the gateway bounds them): how each ended, who asked, when, how long it ran, the most it weighed. A row chosen shows its
// output. Presenter.
import type { QueueJob } from "../../utils/queue";
const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();

defineProps<{ jobs: readonly QueueJob[]; chosen: number | null }>();
const emit = defineEmits<{ choose: [id: number] }>();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "ended", label: t("queue.col.ended") }, { id: "command", label: t("queue.col.command") }, { id: "owner", label: t("queue.col.owner") }, { id: "asked", label: t("queue.col.asked") }, { id: "lasted", label: t("queue.col.lasted") }, { id: "peak", label: t("queue.col.peak") },
]);
</script>

<template>
  <section class="queue-section" data-test="queue-history">
    <h2>{{ t("queue.recent") }} <span class="queue-count num" data-test="queue-history-count">{{ jobs.length }}</span></h2>
    <BaseTable v-if="jobs.length" :rows="jobs" :columns="COLUMNS" :row-key="(j) => j.id" selectable
               :row-attrs="(j) => ({ 'data-test': `queue-job-${j.id}`, 'data-chosen': chosen === j.id || undefined })" @select="(j) => emit('choose', j.id)">
      <template #cell-ended="{ row }"><BasePill :tone="queueTone(row)" data-test="queue-ended">{{ queueEnded(row, tongue) }}</BasePill></template>
      <template #cell-command="{ row }"><code class="queue-command">{{ row.command }}</code></template>
      <template #cell-owner="{ row }">{{ row.owner_name }}</template>
      <template #cell-asked="{ row }">{{ shortTime(row.requested_at) }}</template>
      <template #cell-lasted="{ row }"><span class="num">{{ row.started_at ? duration(row.started_at, row.ended_at, undefined, tongue) : "—" }}</span></template>
      <template #cell-peak="{ row }"><span class="num" data-test="queue-peak">{{ queuePeak(row, tongue) }}</span></template>
    </BaseTable>
    <BaseEmpty v-else data-test="queue-history-empty">{{ t("queue.noneDone") }}</BaseEmpty>
  </section>
</template>
