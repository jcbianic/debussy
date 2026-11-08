<script setup lang="ts">
// L'échange d'une session, dans l'ordre du temps.
defineProps<{ entries: Entry[] }>();
</script>

<template>
  <ol class="sess-thread" data-test="thread" role="list">
    <SessionMessage v-for="(e, i) in entries" :key="i" :entry="e" />
  </ol>
</template>
