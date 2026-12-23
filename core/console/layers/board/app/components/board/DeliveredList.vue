<script setup lang="ts">
// The cards a board delivered, the latest first (the brick's order): each by its title, a link to its page, when it was delivered and what it cost.
const props = defineProps<{ cards: DeliveredCard[] }>();
const { t } = useI18n();
const { dayTime, usd } = useFormat();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "title", label: t("board.delivered.column.card"), class: "delivered-list__title" },
  { id: "delivered", label: t("board.delivered.column.delivered"), class: "num" },
  { id: "cost", label: t("board.delivered.column.cost"), class: "num" },
]);
const rowAttrs = () => ({ "data-test": "delivered-row" });
</script>

<template>
  <BaseTable :rows="props.cards" :columns="COLUMNS" :row-key="(c) => c.id" :row-attrs="rowAttrs" data-test="board-delivered-list">
    <template #cell-title="{ row }"><NuxtLink :to="cardPath(row)" class="card-link">{{ row.title }}</NuxtLink></template>
    <template #cell-delivered="{ row }">{{ dayTime(row.delivered_at) }}</template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
