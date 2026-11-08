<script setup lang="ts">
// Les boards en tableau : id, nom, ses états dans l'ordre, la dernière définition adoptée. Toute la ligne mène à la configuration du
// board : un clic émet `select` (la page navigue), et l'id reste un lien. Présentateur.
import type { BoardView } from "../../utils/boards";

defineProps<{ boards: BoardView[] }>();
const emit = defineEmits<{ select: [id: string] }>();
const COLUMNS: TableColumn[] = [
  { id: "id", label: "Board" }, { id: "name", label: "Nom" }, { id: "states", label: "États" }, { id: "updated", label: "Définition", class: "num" },
];
const rowAttrs = () => ({ "data-test": "board-row" });
</script>

<template>
  <BaseTable :rows="boards" :columns="COLUMNS" :row-key="(b) => b.id" :row-attrs="rowAttrs" selectable data-test="boards" @select="(b) => emit('select', b.id)">
    <template #cell-id="{ row }"><NuxtLink :to="boardConfigPath(row.id)" class="board-link" @click.stop>{{ row.id }}</NuxtLink></template>
    <template #cell-states="{ row }"><span class="board-states">{{ row.states.map((s) => s.label).join(" → ") }}</span></template>
    <template #cell-updated="{ row }">{{ shortTime(row.updated_at) }}</template>
  </BaseTable>
</template>
