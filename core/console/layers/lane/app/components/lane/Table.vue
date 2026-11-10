<script setup lang="ts">
// A board's lanes as a table: id and title (which lead to the lane's page), type, state (as its board calls it; an archived lane says
// so), where it lands, creation. Presenter: it takes the lanes, it draws them.
import type { LaneView } from "../../utils/lanes";

defineProps<{ lanes: LaneView[] }>();
const COLUMNS: TableColumn[] = [
  { id: "id", label: "Lane" }, { id: "title", label: "Titre" }, { id: "type", label: "Type" }, { id: "state", label: "État" },
  { id: "lands", label: "Atterrit dans" }, { id: "created", label: "Ouverte", class: "num" },
];
const rowAttrs = () => ({ "data-test": "lane-row" });
</script>

<template>
  <BaseTable :rows="lanes" :columns="COLUMNS" :row-key="(l) => l.id" :row-attrs="rowAttrs" data-test="lanes">
    <template #cell-id="{ row }"><NuxtLink :to="lanePath(row)" class="lane-link">{{ row.id }}</NuxtLink></template>
    <template #cell-state="{ row }">{{ row.state_label }} <BasePill v-if="row.archived_at" outline data-test="lane-archived">archivée</BasePill></template>
    <template #cell-lands="{ row }">{{ laneLandsText(row) }}</template>
    <template #cell-created="{ row }">{{ shortTime(row.created_at) }}</template>
  </BaseTable>
</template>
