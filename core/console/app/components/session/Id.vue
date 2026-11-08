<script setup lang="ts">
// L'identifiant d'une session : abrégé à huit caractères, entier en infobulle (`full` l'affiche en entier).
defineProps<{ id: string; full?: boolean }>();
</script>

<template>
  <span class="mono sess-id" :title="id" data-test="id">{{ full ? id : shortId(id) }}</span>
</template>
