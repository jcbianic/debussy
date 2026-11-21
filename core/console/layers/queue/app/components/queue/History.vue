<script setup lang="ts">
// The jobs that ended, the latest first (the gateway bounds them): how each ended, who asked, when, how long it waited and ran, the most it weighed. A row chosen shows its
// output. Presenter.
import type { QueueJob } from "../../utils/queue";
const { shortTime } = useFormat();

defineProps<{ jobs: readonly QueueJob[]; chosen: number | null; now: number }>();
const emit = defineEmits<{ choose: [id: number] }>();
const COLUMNS: TableColumn[] = [
  { id: "ended", label: "Issue" }, { id: "command", label: "Commande" }, { id: "owner", label: "Pour" }, { id: "asked", label: "Demandé" }, { id: "waited", label: "Attente" }, { id: "ran", label: "Exécution" }, { id: "peak", label: "Pic" },
];
</script>

<template>
  <section class="queue-section" data-test="queue-history">
    <h2>Terminés récemment <span class="queue-count num" data-test="queue-history-count">{{ jobs.length }}</span></h2>
    <BaseTable v-if="jobs.length" :rows="jobs" :columns="COLUMNS" :row-key="(j) => j.id" selectable
               :row-attrs="(j) => ({ 'data-test': `queue-job-${j.id}`, 'data-chosen': chosen === j.id || undefined })" @select="(j) => emit('choose', j.id)">
      <template #cell-ended="{ row }"><BasePill :tone="queueTone(row)" data-test="queue-ended">{{ queueEnded(row) }}</BasePill></template>
      <template #cell-command="{ row }"><code class="queue-command">{{ row.command }}</code></template>
      <template #cell-owner="{ row }"><QueueWho :job="row" /></template>
      <template #cell-asked="{ row }">{{ shortTime(row.requested_at) }}</template>
      <template #cell-waited="{ row }"><span class="num" data-test="queue-waited">{{ queueWaited(row, now) }}</span></template>
      <template #cell-ran="{ row }"><span class="num" data-test="queue-ran">{{ queueRan(row, now) }}</span></template>
      <template #cell-peak="{ row }"><span class="num" data-test="queue-peak">{{ queuePeak(row) }}</span></template>
    </BaseTable>
    <BaseEmpty v-else data-test="queue-history-empty">Aucun job terminé pour l'instant.</BaseEmpty>
  </section>
</template>
