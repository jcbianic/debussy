<script setup lang="ts">
// Une étiquette arrondie ; la teinte vient du thème (`data-tone`), pas du composant.
defineProps<{ tone?: Tone; outline?: boolean }>();
</script>

<template>
  <span class="pill" :data-tone="tone" :data-outline="outline || undefined"><slot /></span>
</template>
