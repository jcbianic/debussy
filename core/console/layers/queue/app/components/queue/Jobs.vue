<script setup lang="ts">
// What runs and what waits in the line: for each job how long it waited and ran (both move while it waits or runs); for one that runs, the
// time it has left before its timeout; for one that waits, its place in line and why, as the brick said it. A row chosen shows its output;
// « Annuler » asks to cancel it (confirmed).
// Presenter: the jobs, sorted by the page, come in; the choice and the cancelling go out.
import type { QueueJob } from "../../utils/queue";

defineProps<{ working: readonly QueueJob[]; waiting: readonly QueueJob[]; now: number; chosen: number | null; busy: boolean }>();
const emit = defineEmits<{ choose: [id: number]; cancel: [id: number] }>();
const RUNNING: TableColumn[] = [
  { id: "command", label: "Commande" }, { id: "owner", label: "Pour" }, { id: "waited", label: "Attente" }, { id: "ran", label: "Exécution" }, { id: "left", label: "Délai" }, { id: "act", label: "", align: "end" },
];
const WAITING: TableColumn[] = [
  { id: "place", label: "Rang" }, { id: "command", label: "Commande" }, { id: "owner", label: "Pour" }, { id: "waited", label: "Attente" }, { id: "ran", label: "Exécution" }, { id: "why", label: "Il attend parce que" }, { id: "act", label: "", align: "end" },
];
</script>

<template>
  <section class="queue-section" data-test="queue-jobs">
    <h2>En cours <span class="queue-count num" data-test="queue-working-count">{{ working.length }}</span></h2>
    <BaseTable v-if="working.length" :rows="working" :columns="RUNNING" :row-key="(j) => j.id" selectable data-test="queue-working"
               :row-attrs="(j) => ({ 'data-test': `queue-job-${j.id}`, 'data-chosen': chosen === j.id || undefined })" @select="(j) => emit('choose', j.id)">
      <template #cell-command="{ row }"><code class="queue-command">{{ row.command }}</code></template>
      <template #cell-owner="{ row }"><QueueWho :job="row" /></template>
      <template #cell-waited="{ row }"><span class="num" data-test="queue-waited">{{ queueWaited(row, now) }}</span></template>
      <template #cell-ran="{ row }"><span class="num" data-test="queue-ran">{{ queueRan(row, now) }}</span></template>
      <template #cell-left="{ row }"><span class="num" data-test="queue-left">{{ queueRemaining(row, now) }}</span></template>
      <template #cell-act="{ row }"><QueueCancel :busy="busy" @cancel="emit('cancel', row.id)" /></template>
    </BaseTable>
    <BaseEmpty v-else data-test="queue-idle">Rien ne tourne.</BaseEmpty>

    <h2>En attente <span class="queue-count num" data-test="queue-waiting-count">{{ waiting.length }}</span></h2>
    <BaseTable v-if="waiting.length" :rows="waiting" :columns="WAITING" :row-key="(j) => j.id" selectable data-test="queue-waiting"
               :row-attrs="(j) => ({ 'data-test': `queue-job-${j.id}`, 'data-chosen': chosen === j.id || undefined })" @select="(j) => emit('choose', j.id)">
      <template #cell-place="{ row }"><span class="num" data-test="queue-place">{{ row.place }}</span></template>
      <template #cell-command="{ row }"><code class="queue-command">{{ row.command }}</code></template>
      <template #cell-owner="{ row }"><QueueWho :job="row" /></template>
      <template #cell-waited="{ row }"><span class="num" data-test="queue-waited">{{ queueWaited(row, now) }}</span></template>
      <template #cell-ran="{ row }"><span class="num" data-test="queue-ran">{{ queueRan(row, now) }}</span></template>
      <template #cell-why="{ row }"><span data-test="queue-why">{{ row.held_by }}</span></template>
      <template #cell-act="{ row }"><QueueCancel :busy="busy" @cancel="emit('cancel', row.id)" /></template>
    </BaseTable>
    <BaseEmpty v-else data-test="queue-empty">Rien n'attend.</BaseEmpty>
  </section>
</template>
