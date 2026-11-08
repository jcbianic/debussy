<script setup lang="ts">
// Un identifiant : abrégé à huit caractères, entier en infobulle (`full` l'affiche en entier).
defineProps<{ id: string; full?: boolean }>();
</script>

<template>
  <span class="mono short-id" :title="id">{{ full ? id : shortId(id) }}</span>
</template>
