<script setup lang="ts">
// The cards as a table: number, title (which leads to the card, in its board), state, board, creation.
import type { CardView } from "../../utils/cards";
const { shortTime } = useFormat();

defineProps<{ cards: CardView[] }>();
const COLUMNS: TableColumn[] = [
  { id: "id", label: "N°", class: "num" }, { id: "title", label: "Titre" }, { id: "state", label: "État" },
  { id: "board", label: "Board" }, { id: "created", label: "Créée", class: "num" },
];
const rowAttrs = () => ({ "data-test": "card-row" });
</script>

<template>
  <BaseTable :rows="cards" :columns="COLUMNS" :row-key="(c) => c.id" :row-attrs="rowAttrs" data-test="cards">
    <template #cell-title="{ row }"><NuxtLink :to="cardPath(row)" class="card-link">{{ row.title }}</NuxtLink></template>
    <template #cell-state="{ row }"><CardState :state="row.state" /></template>
    <template #cell-board="{ row }">{{ row.board || "—" }}</template>
    <template #cell-created="{ row }">{{ shortTime(row.created_at) }}</template>
  </BaseTable>
</template>
