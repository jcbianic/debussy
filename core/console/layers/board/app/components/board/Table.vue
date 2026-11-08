<script setup lang="ts">
// Les boards en tableau : id (qui mène au board), nom, ses états dans l'ordre, celui où une carte naît, la dernière définition adoptée.
import type { BoardView } from "../../utils/boards";

defineProps<{ boards: BoardView[] }>();
const COLUMNS: TableColumn[] = [
  { id: "id", label: "Board" }, { id: "name", label: "Nom" }, { id: "states", label: "États" }, { id: "updated", label: "Définition", class: "num" },
];
const rowAttrs = () => ({ "data-test": "board-row" });
</script>

<template>
  <BaseTable :rows="boards" :columns="COLUMNS" :row-key="(b) => b.id" :row-attrs="rowAttrs" data-test="boards">
    <template #cell-id="{ row }"><NuxtLink :to="`/boards/${encodeURIComponent(row.id)}`" class="board-link">{{ row.id }}</NuxtLink></template>
    <template #cell-states="{ row }"><span class="board-states">{{ row.states.map((s) => s.label).join(" → ") }}</span></template>
    <template #cell-updated="{ row }">{{ shortTime(row.updated_at) }}</template>
  </BaseTable>
</template>
