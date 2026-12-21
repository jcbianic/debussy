<script setup lang="ts">
const props = defineProps<{ board: string; routine: string }>();
const { cards, total, activity, failure } = useBoardRoutineCards(() => props.board, () => props.routine);
</script>

<template>
  <slot :cards="cards" :total="total" :activity="activity" :failure="failure" />
</template>
