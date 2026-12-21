<script setup lang="ts">
// The lots strip of a board's page (ADR 0104 D3, card 584): `useBoardLots` as the configuration page uses it, under the same key as the page (`board-<id>`), so one read, and a declaration refreshes the page too.
const props = defineProps<{ board: string }>();
const l = useBoardLots(() => props.board);
</script>

<template>
  <BoardLotsStrip v-model:form="l.form.value" :lots="l.lots.value" :busy="l.acting.busy.value" :failure="l.acting.failure.value" :to="boardConfigPath(board)" @set="l.set" />
</template>
