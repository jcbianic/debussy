<script setup lang="ts">
// Region (ADR 0104 D3). « Citer » goes up: the host decides where a quotation goes.
const props = defineProps<{ card: string; type: string; label: string }>();
const emit = defineEmits<{ quote: [text: string] }>();
const { server, url, copy, busy, failure, full, start, stop, stopOther } = useCardServer(() => props.card, () => props.type);
const now = useNow();
</script>

<template>
  <CardServer v-if="server" :server="server" :type="label" :url="url" :busy="busy" :failure="failure" :now="now" @start="start" @stop="stop" @copy="copy" @quote="(text) => emit('quote', text)">
    <template #below>
      <CardServerFull v-if="full.length" :servers="full" :busy="busy" :now="now" @stop="stopOther" />
    </template>
  </CardServer>
</template>
