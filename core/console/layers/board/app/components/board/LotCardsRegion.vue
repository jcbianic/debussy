<script setup lang="ts">
// The cards of a lot, whole (ADR 0104 D3, card 598): given a board and a lot (ids alone), it reads what the board's page reads under `?lot=` and gives it to the presenter.
const props = defineProps<{ board: string; lot: string }>();
const { columns, failure, read } = useBoardLotCards(() => props.board, () => props.lot);
</script>

<template>
  <BoardLotCards :board="board" :lot="lot" :columns="columns" :failure="failure" :read="read" />
</template>
