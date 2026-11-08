<script setup lang="ts">
// Une liste de lignes brèves : un genre en étiquette, un texte coupé à la largeur. Pour des pas, des événements, une trace.
defineProps<{ entries: readonly { kind: string; text: string }[] }>();
</script>

<template>
  <ul class="log" role="list"><li v-for="(e, i) in entries" :key="i"><code>{{ e.kind }}</code>{{ e.text }}</li></ul>
</template>
