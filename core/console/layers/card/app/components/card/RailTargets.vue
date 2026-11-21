<script setup lang="ts">
// The targets its board sets a card (ADR 0077) and where it stands: a row each, its value, its target and its gap, signed or « dans la cible »; the row over its
// target takes `data-miss` and the target icon, never colour alone. The brick judged it; the time of a card under way is its elapsed time when it was read. Presenter.
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ targets: CardDetail["targets"] }>();
const rows = computed(() => cardRailTargets(props.targets).rows);
const columns: TableColumn[] = [
  { id: "label", label: "Mesure" }, { id: "value", label: "Valeur", align: "end" }, { id: "target", label: "Cible", align: "end" }, { id: "gap", label: "Écart", align: "end" },
];
</script>

<template>
  <BaseTable :rows="rows" :columns="columns" :row-key="(r) => r.key" :row-attrs="(r) => ({ 'data-miss': r.over || undefined })" data-test="rail-targets">
    <template #cell-gap="{ row }"><UIcon v-if="row.over" name="i-lucide-target" class="icon-s" />{{ row.gap }}</template>
  </BaseTable>
</template>
