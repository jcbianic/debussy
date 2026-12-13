<script setup lang="ts">
// The region of a card's server, wherever its page puts it (ADR 0104 D3): the full page of the artifact, the card's tab. It reads the server's state, launches it and stops it, draws the servers that
// live when the ceiling is reached, and copies the log (useCardServer); CardServer presents. The page names the card, the type and its label; « Citer » goes up, for the host decides where a quotation goes.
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
