<script setup lang="ts">
// Bandeau d'une porte pas encore ouverte : l'écran reste lisible en aperçu.
defineProps<{ text: string }>();
</script>
<template><div class="r-lock"><UIcon name="i-lucide-lock" class="size-4" aria-hidden="true" />{{ text }}</div></template>
