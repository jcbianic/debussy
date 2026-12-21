<script setup lang="ts">
// The lots strip of a board's page (ADR 0104 D3, card 584): `useBoardLots` as the configuration page uses it, under the same key as the page (`board-<id>`), so one read, and a declaration refreshes the page too.
const props = defineProps<{ board: string }>();
const lot = defineModel<string>("lot", { default: "" });
const l = useBoardLots(() => props.board);
</script>

<template>
  <BoardLotsStrip :board="board" v-model:form="l.form.value" v-model:lot="lot" :lots="l.lots.value" :busy="l.acting.busy.value" :failure="l.acting.failure.value" :to="boardConfigPath(board)" @set="l.set" />
</template>
