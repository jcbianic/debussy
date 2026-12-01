<script setup lang="ts">
// « Par type » of a board's stats (ADR 0078): a block per type, its cost and its lead each a cell (`BoardTypeSpread`): the median, the range in words and a
// point per card (a table would cut at the rail's width). Drawn alike in the rail's fold and on the stats page; nothing when the board has no type. Presenter.
import type { BoardStats } from "../../utils/boardStats";

const props = defineProps<{ types: BoardStats["by_type"] }>();
const tongue = useTongue();
const rows = computed(() => boardTypeCells(props.types, tongue.value));
</script>

<template>
  <ul v-if="rows.length" class="board-types" data-test="board-stats-types">
    <li v-for="row in rows" :key="row.type" :data-type="row.type">
      <b>{{ row.label }}</b>
      <BoardTypeSpread v-for="c in row.cells" :key="c.measure" :cell="c" />
    </li>
  </ul>
</template>
