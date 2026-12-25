<script setup lang="ts">
const props = defineProps<{ board: string; group: string }>();
const { left, label, failure } = useBoardRoutineIssues(() => props.board, () => props.group);
const { stats } = useBoardStats(() => props.board);   // what a card of the board costs, for what is left to arm
</script>

<template>
  <slot :left="left" :label="label" :failure="failure" :mean="stats?.budget_per_card_usd ?? null" />
</template>
