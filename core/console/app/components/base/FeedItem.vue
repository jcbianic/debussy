<script setup lang="ts">
// Une entrée d'un BaseFeed : une ligne d'en-tête (qui, quand, un état) et son texte. `emphasis` la distingue (une réponse, un résultat).
defineProps<{ head: string; emphasis?: boolean }>();
</script>

<template>
  <li class="feed__item" :data-emphasis="emphasis || undefined">
    <div class="feed__head">{{ head }}</div>
    <div class="feed__body"><slot /></div>
  </li>
</template>
