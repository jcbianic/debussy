<script setup lang="ts">
const props = defineProps<{ board: string; group: string }>();
const { left, label, failure } = useBoardRoutineIssues(() => props.board, () => props.group);
</script>

<template>
  <slot :left="left" :label="label" :failure="failure" />
</template>
