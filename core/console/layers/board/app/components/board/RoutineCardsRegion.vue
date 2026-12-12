<script setup lang="ts">
// The region of a routine's cards (ADR 0104 D3): given a board and a routine (ids alone), it reads the cards the routine opened (the 10 most recent, archived ones too, and their
// total) and gives them to its slot, which the panel, its owner, draws with the states it holds. It reads nothing without a routine.
const props = defineProps<{ board: string; routine: string }>();
const { cards, total, activity, failure } = useBoardRoutineCards(() => props.board, () => props.routine);
</script>

<template>
  <slot :cards="cards" :total="total" :activity="activity" :failure="failure" />
</template>
