<script setup lang="ts">
const { runners, ready } = useSessionRunners();
await ready;   // the server draws what it read (ADR 0104 D3)
const { copy } = useNotify();
</script>

<template>
  <SessionRunners :runners="runners" @copy="copy" />
</template>
