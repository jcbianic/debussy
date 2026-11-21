<script setup lang="ts">
// The cards as a table: number, title (which leads to the card, in its board), state, what it is doing (`activity`, by card; none: a dash,
// as for an archived card), board (by its name), creation.
import type { PlacedActivityWord } from "../../../../../app/utils/tile";
import type { CardView } from "../../utils/cards";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = defineProps<{ cards: CardView[]; activity?: Record<number, { word: PlacedActivityWord }> }>();
const doing = (id: number) => (props.activity?.[id] ? tileActivity(props.activity[id].word, tongue.value) : undefined);
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "id", label: t("card.table.number"), class: "num" }, { id: "title", label: t("card.table.title") }, { id: "state", label: t("card.table.state") }, { id: "activity", label: t("card.table.activity") },
  { id: "board", label: t("card.table.board") }, { id: "created", label: t("card.table.created"), class: "num" },
]);
const rowAttrs = () => ({ "data-test": "card-row" });
</script>

<template>
  <BaseTable :rows="cards" :columns="COLUMNS" :row-key="(c) => c.id" :row-attrs="rowAttrs" data-test="cards">
    <template #cell-title="{ row }"><NuxtLink :to="cardPath(row)" class="card-link">{{ row.title }}</NuxtLink></template>
    <template #cell-state="{ row }"><CardState :state="row.state" /></template>
    <template #cell-activity="{ row }">
      <span v-if="doing(row.id)" class="card-activity" :data-word="activity![row.id]!.word"><UIcon :name="doing(row.id)!.icon" />{{ doing(row.id)!.label || t("card.table.done") }}</span>
      <template v-else>—</template>
    </template>
    <template #cell-board="{ row }">{{ row.board_name || "—" }}</template>
    <template #cell-created="{ row }">{{ shortTime(row.created_at) }}</template>
  </BaseTable>
</template>
