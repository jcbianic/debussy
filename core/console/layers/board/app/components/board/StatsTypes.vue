<script setup lang="ts">
import type { BoardStats } from "../../utils/boardStats";

const props = defineProps<{ types: BoardStats["by_type"]; board: string }>();
const tongue = useTongue();
const rows = computed(() => boardTypeCells(props.types, tongue.value));
</script>

<template>
  <ul v-if="rows.length" class="board-types" data-test="board-stats-types">
    <li v-for="row in rows" :key="row.type" :data-type="row.type">
      <b>{{ row.label }}</b>
      <BoardTypeSpread v-for="c in row.cells" :key="c.measure" :cell="c" :targets-to="boardTargetsPath(board)" />
    </li>
  </ul>
</template>
