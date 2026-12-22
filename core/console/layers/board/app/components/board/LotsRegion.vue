<script setup lang="ts">
const props = defineProps<{ id: string }>();
const l = useBoardLots(() => props.id);
</script>

<template>
  <BoardLots v-model:form="l.form.value" :board="id" :lots="l.lots.value" :busy="l.acting.busy.value" :failure="l.acting.failure.value" @set="l.set" @land="l.land" @remove="l.remove" />
</template>
