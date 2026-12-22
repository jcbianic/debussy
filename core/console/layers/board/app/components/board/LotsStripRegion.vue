<script setup lang="ts">
// same key as the configuration page (`board-<id>`): one read, and a declaration refreshes the page too
const props = defineProps<{ board: string; talking?: string }>();
defineEmits<{ talk: [lot: string] }>();
const lot = defineModel<string>("lot", { default: "" });
const l = useBoardLots(() => props.board);
</script>

<template>
  <BoardLotsStrip v-model:form="l.form.value" v-model:lot="lot" :board="board" :lots="l.lots.value" :busy="l.acting.busy.value" :failure="l.acting.failure.value" :to="boardConfigPath(board)" :talking="talking" @set="l.set" @talk="$emit('talk', $event)" />
</template>
