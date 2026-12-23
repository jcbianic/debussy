<script setup lang="ts">
import type { QueueJob } from "../../utils/queue";
const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();

defineProps<{ jobs: readonly QueueJob[]; chosen: number | null; now: number }>();
const emit = defineEmits<{ choose: [id: number] }>();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "ended", label: t("queue.col.ended") }, { id: "command", label: t("queue.col.command") }, { id: "owner", label: t("queue.col.owner") }, { id: "at", label: t("queue.col.at") }, { id: "waited", label: t("queue.col.waited") }, { id: "ran", label: t("queue.col.ran") }, { id: "peak", label: t("queue.col.peak") },
]);
</script>

<template>
  <section class="queue-section" data-test="queue-history">
    <h2>{{ t("queue.recent") }} <span class="queue-count num" data-test="queue-history-count">{{ jobs.length }}</span></h2>
    <BaseTable v-if="jobs.length" :rows="jobs" :columns="COLUMNS" :row-key="(j) => j.id" selectable
               :row-attrs="(j) => ({ 'data-test': `queue-job-${j.id}`, 'data-chosen': chosen === j.id || undefined })" @select="(j) => emit('choose', j.id)">
      <template #cell-ended="{ row }"><BasePill :tone="queueTone(row)" data-test="queue-ended">{{ queueEnded(row, tongue) }}</BasePill></template>
      <template #cell-command="{ row }"><code class="queue-command queue-command--cut" :title="row.command">{{ row.command }}</code></template>
      <template #cell-owner="{ row }"><QueueWho :job="row" /></template>
      <template #cell-at="{ row }"><span class="num" data-test="queue-at">{{ shortTime(row.ended_at, now) }}</span></template>
      <template #cell-waited="{ row }"><span class="num" data-test="queue-waited">{{ queueWaited(row, now, tongue) }}</span></template>
      <template #cell-ran="{ row }"><span class="num" data-test="queue-ran">{{ queueRan(row, now, tongue) }}</span></template>
      <template #cell-peak="{ row }"><span class="num" data-test="queue-peak">{{ queuePeak(row, tongue) }}</span></template>
    </BaseTable>
    <BaseEmpty v-else data-test="queue-history-empty">{{ t("queue.noneDone") }}</BaseEmpty>
  </section>
</template>
