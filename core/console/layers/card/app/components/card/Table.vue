<script setup lang="ts">
// The figures out of range the brick names (`outs`) stand beside the activity, never in its place: nothing is counted or compared here.
import type { PlacedActivityWord } from "../../../../../app/utils/tile.ts";
import type { CardListed } from "../../utils/cardLists";
import type { Tracked } from "../../utils/cardMeasure";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = defineProps<{ cards: CardListed[]; activity?: Record<number, { word: PlacedActivityWord }>; outs?: Record<number, Tracked[]>; more?: boolean }>();
defineEmits<{ further: [] }>();
const out = (id: number) => cardOutside(props.outs?.[id] ?? [], tongue.value);
const doing = (id: number) => (props.activity?.[id] ? tileActivity(props.activity[id].word, tongue.value) : undefined);
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "id", label: t("card.table.number"), class: "num" }, { id: "title", label: t("card.table.title") }, { id: "state", label: t("card.table.state") }, { id: "activity", label: t("card.table.activity") },
  { id: "board", label: t("card.table.board") }, { id: "created", label: t("card.table.created"), class: "num" },
]);
const rowAttrs = () => ({ "data-test": "card-row" });
</script>

<template>
  <BaseTable :rows="cards" :columns="COLUMNS" :row-key="(c) => c.id" :row-attrs="rowAttrs" :more="more" data-test="cards" @further="$emit('further')">
    <template #cell-title="{ row }"><NuxtLink :to="cardPath(row)" class="card-link">{{ row.title }}</NuxtLink></template>
    <template #cell-state="{ row }"><CardState :state="row.state" /></template>
    <template #cell-activity="{ row }">
      <span v-if="doing(row.id)" class="card-activity" :data-word="activity![row.id]!.word"><UIcon :name="doing(row.id)!.icon" />{{ doing(row.id)!.label || t("card.table.done") }}</span>
      <template v-else>—</template>
      <span v-if="out(row.id)" class="card-activity__out" role="img" :title="out(row.id)!.title" :aria-label="out(row.id)!.title" data-out data-test="card-out"><UIcon name="i-lucide-triangle-alert" class="icon-s" />{{ out(row.id)!.label }}</span>
    </template>
    <template #cell-board="{ row }">{{ row.board_name || "—" }}</template>
    <template #cell-created="{ row }">{{ shortTime(row.created_at) }}</template>
  </BaseTable>
</template>
