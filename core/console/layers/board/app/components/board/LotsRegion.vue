<script setup lang="ts">
// The lots of a board, whole (ADR 0104 D3, card 568): given the board's id and nothing else, it reads them (`useBoardLots`: the board's own read, so one), declares, lands and removes,
// and gives the table and its form to the presenter.
const props = defineProps<{ id: string }>();
const l = useBoardLots(() => props.id);
</script>

<template>
  <BoardLots :board="id" v-model:form="l.form.value" :lots="l.lots.value" :busy="l.acting.busy.value" :failure="l.acting.failure.value" @set="l.set" @land="l.land" @remove="l.remove" />
</template>
