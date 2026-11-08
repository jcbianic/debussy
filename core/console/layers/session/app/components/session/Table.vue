<script setup lang="ts">
// Les sessions en tableau : statut, nom, ID, owner, fil, dossier · modèle, coût, départ.
import type { SessionView } from "../../utils/sessions";

defineProps<{ sessions: SessionView[] }>();
const COLUMNS: TableColumn[] = [
  { id: "status", label: "Statut" }, { id: "name", label: "Nom" }, { id: "id", label: "ID" },
  { id: "owner", label: "Owner" }, { id: "thread", label: "Fil" }, { id: "cwd", label: "Dossier · modèle", class: "sess-cwd" },
  { id: "cost", label: "Coût", align: "end", class: "num" }, { id: "started", label: "Démarrée", class: "num" },
];
const rowAttrs = (s: SessionView) => ({ "data-test": "session-row", "data-dim": s.archived || undefined });
</script>

<template>
  <BaseTable :rows="sessions" :columns="COLUMNS" :row-key="(s) => s.id" :row-attrs="rowAttrs" data-test="sessions">
    <template #cell-status="{ row }"><SessionStatus :status="row.status" :pending="row.pending" /></template>
    <template #cell-name="{ row }"><SessionLink :session="row" /></template>
    <template #cell-id="{ row }"><BaseShortId :id="row.id" data-test="id" /></template>
    <template #cell-thread="{ row }">{{ row.thread || "—" }}</template>
    <template #cell-cwd="{ row }"><span :title="row.cwd">{{ row.cwd || "—" }}</span><small>{{ modelLabel(row) }}</small></template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
    <template #cell-started="{ row }">{{ shortTime(row.started_at) }}</template>
  </BaseTable>
</template>
