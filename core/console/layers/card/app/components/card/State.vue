<script setup lang="ts">
// L'état d'une carte : un mot que la console montre tel quel, sans teinte, puisque le core ne lui donne pas de sens. « sans état » s'il
// n'y en a pas encore.
defineProps<{ state: string }>();
</script>

<template>
  <BasePill :outline="!state" data-test="card-state">{{ state || "sans état" }}</BasePill>
</template>
