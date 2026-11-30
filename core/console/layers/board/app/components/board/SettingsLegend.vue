<script setup lang="ts">
// The legend of the tiles' statuses: the ones the page wears, each said once in words, beside its pastille, in a fixed order. Presenter.
import type { BoardFamilyStatus } from "../../utils/boardSettings";

const props = defineProps<{ statuses: readonly BoardFamilyStatus[] }>();
const label = useLabel();
const ORDER: BoardFamilyStatus[] = ["set", "default", "warn", "bad", "unchecked"];
const shown = computed(() => ORDER.filter((s) => props.statuses.includes(s)));
</script>

<template>
  <span v-if="shown.length" class="board-legend" data-test="board-legend">
    <span v-for="s in shown" :key="s" class="board-legend__item" :data-status="s" data-test="board-legend-item"><i class="board-tile__dot" aria-hidden="true" />{{ label(BOARD_STATUS_LABEL[s]) }}</span>
  </span>
</template>
